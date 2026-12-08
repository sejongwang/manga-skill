"""Regression tests for the registration tolerance, brief and leg kind fixes (handoff work item 4)."""

import io
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

SKILL = Path(__file__).resolve().parents[1] / ".agents" / "skills" / "manga"
sys.path.insert(0, str(SKILL / "scripts"))

import check_placement
import plan_placement
from art_sheets import draw_sheet
from cut_art import cut

FRAMES = {"nodes": {
    "route": {"box": [0, 0, 500, 300], "kids": ["a", "b"], "gap": 10},
    "a": {"box": [0, 0, 245, 300]},
    "b": {"box": [255, 0, 245, 300]},
}}
STAGES = {"mac": {
    "props": [{"id": "arm", "name": "Barrier arm", "look": "A thin striped bar.",
               "states": {"blocked": "Horizontal.", "clear": "Raised."}}],
    "cast": [],
}}


def picture(pid, accent=None):
    visual = {"accent": accent} if accent else {}
    return {"id": pid, "route": "mac", "kind": "pic", "direction": "A raised arm.", "speakers": [],
            "avoid": [], "marks": [], "visual": visual}


def jpeg(image, quality=95):
    data = io.BytesIO()
    image.save(data, "JPEG", quality=quality)
    return Image.open(io.BytesIO(data.getvalue())).convert("RGB")


def shifted(image, dx):
    out = Image.new("RGB", image.size, "white")
    out.paste(image, (dx, 0))
    return out


def tinted(image, delta):
    pixels = np.asarray(image).astype(int) + delta
    return Image.fromarray(np.clip(pixels, 0, 255).astype(np.uint8))


class RegistrationToleranceTest(unittest.TestCase):
    """(a) Position stays strict; colour gets a tolerance; the two failures read differently."""

    @classmethod
    def setUpClass(cls):
        by_id = {"a": {"letters": [], "picture": picture("p")}, "b": {"letters": [], "picture": picture("q")}}
        with tempfile.TemporaryDirectory() as tmp:
            reference = Path(tmp) / "sheet.png"
            cls.sheet, _ = draw_sheet("s", "route", FRAMES, by_id, {"a", "b"}, STAGES, reference, integrated=False)
            with Image.open(reference) as ref:
                returned = ref.convert("RGB")
        pen = ImageDraw.Draw(returned)
        for cell in cls.sheet["cells"]:
            x, y, w, h = cell["area"]
            pen.rectangle((x, y, x + w - 1, y + h - 1), fill="white")
            pen.line((x + w * .3, y + h * .3, x + w * .7, y + h * .7), fill="black", width=5)
        cls.returned = returned

    def cut(self, image):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "returned.png"
            image.save(path)
            return cut(self.sheet, path)

    def test_accepts_compression_blur_resampling_and_tint(self):
        base = self.returned
        one_off = base.copy()
        one_off.putpixel(tuple(self.sheet["cells"][0]["guide"][:2]), (254, 0, 0))
        translucent = base.convert("RGBA")
        translucent.putpixel(tuple(self.sheet["cells"][0]["guide"][:2]), (255, 0, 0, 254))
        cases = {
            "jpeg 95": jpeg(base),
            "blur 0.3px": base.filter(ImageFilter.GaussianBlur(0.3)),
            "resampled": base.resize((base.width * 2, base.height * 2), Image.BICUBIC).resize(base.size, Image.BICUBIC),
            "tint": tinted(base, [-20, 18, 12]),
            "jpeg 95 after blur": jpeg(base.filter(ImageFilter.GaussianBlur(0.3))),
            "one pixel 254": one_off,
            "alpha 254": translucent,
            "whole page 1px right": shifted(base, 1),
            "1px right after jpeg": jpeg(shifted(base, 1)),
            "1px inset": self.inset(base),
        }
        for name, image in cases.items():
            with self.subTest(name):
                result, error = self.cut(image)
                self.assertIsNone(error)
                self.assertEqual(set(result), {"p", "q"})
                for crop, _ in result.values():
                    reddish = np.asarray(crop).astype(int)
                    self.assertFalse(((reddish[..., 0] - reddish[..., 1:].max(axis=2)) >= 64).any(),
                                     "guide fringe must not reach the crop")

    def inset(self, image):
        """Redraw each guide's left half 1px right and its right half 1px left, as ImageGen returns do."""
        pixels = np.array(image)
        guide = (pixels == (255, 0, 0)).all(axis=2)
        pixels[guide] = 255
        moved = np.zeros_like(guide)
        for cell in self.sheet["cells"]:
            x, y, w, h = cell["guide"]
            middle = x + w // 2
            moved[:, x:middle + 1] |= np.roll(guide, 1, axis=1)[:, x:middle + 1]
            moved[:, middle:x + w] |= np.roll(guide, -1, axis=1)[:, middle:x + w]
        pixels[moved] = (255, 0, 0)
        return Image.fromarray(pixels)

    def test_refuses_a_two_pixel_shift_as_a_position_error(self):
        for name, image in {"shift": shifted(self.returned, 2), "shift after jpeg": jpeg(shifted(self.returned, 2)),
                            "shift down": self.returned.transform(self.returned.size, Image.AFFINE,
                                                                  (1, 0, 0, 0, 1, -3), fillcolor="white")}.items():
            with self.subTest(name):
                result, error = self.cut(image)
                self.assertIsNone(result)
                self.assertIn("red guide does not align with the fixed frame", error)
                self.assertIn("px from its place", error)

    def test_refuses_part_of_an_edge_drawn_far_off_in_tolerated_red(self):
        pixels = np.array(self.returned)
        x, y, w, h = self.sheet["cells"][0]["guide"]
        part = slice(y + h // 4, y + h // 4 + h * 2 // 5)
        pixels[part, x:x + 5] = 255
        pixels[part, x + 4:x + 9] = (200, 40, 40)
        result, error = self.cut(Image.fromarray(pixels))
        self.assertIsNone(result)
        self.assertIn("lines across its left edge put it more than 2px from its place", error)

    def test_refuses_a_missing_edge_with_its_own_message(self):
        pixels = np.array(self.returned)
        x, y, w, h = self.sheet["cells"][0]["guide"]
        pixels[y:y + 5, x + 20:x + w - 20] = 255
        result, error = self.cut(Image.fromarray(pixels))
        self.assertIsNone(result)
        self.assertIn("lines across its top edge find no red guide", error)

    def test_records_the_largest_edge_offset(self):
        result, error = self.cut(shifted(self.returned, 1))
        self.assertIsNone(error)
        self.assertEqual({row["guideOffsetPx"] for _, row in result.values()}, {1.0})
        result, error = self.cut(self.returned)
        self.assertEqual({row["guideOffsetPx"] for _, row in result.values()}, {0.0})

    def test_keeps_deep_red_drawing_inside_a_picture(self):
        drawn = self.returned.copy()
        x, y, w, h = self.sheet["cells"][0]["area"]
        ImageDraw.Draw(drawn).rectangle((x + w // 3, y + h // 3, x + w // 2, y + h // 2), fill=(200, 40, 40))
        result, error = self.cut(drawn)
        self.assertIsNone(error)
        crop, _ = result["p"]
        self.assertIn((200, 40, 40), [colour for _, colour in crop.getcolors(1 << 16)])

    def test_reports_an_off_colour_guide_separately(self):
        pixels = np.array(self.returned)
        guide = (pixels == (255, 0, 0)).all(axis=2)
        pixels[guide] = (230, 120, 120)
        result, error = self.cut(Image.fromarray(pixels))
        self.assertIsNone(result)
        self.assertIn("is in place but off colour", error)
        self.assertNotIn("does not align", error)

    def test_still_refuses_pure_red_away_from_the_guides(self):
        stray = self.returned.copy()
        stray.putpixel(tuple(self.sheet["cells"][0]["area"][:2]), (255, 0, 0))
        result, error = self.cut(stray)
        self.assertIsNone(result)
        self.assertIn("1 unexpected #FF0000 pixels", error)


class AccentNameTest(unittest.TestCase):
    """(f) An accent that names a prop ID is drawn with the prop's name."""

    def test_accent_prop_id_becomes_its_name(self):
        by_id = {"a": {"letters": [], "picture": picture("p", accent="arm")},
                 "b": {"letters": [], "picture": picture("q", accent="the lowered arm")}}
        with tempfile.TemporaryDirectory() as tmp:
            _, prompt = draw_sheet("s", "route", FRAMES, by_id, {"a", "b"}, STAGES, Path(tmp) / "s.png",
                                   integrated=False)
        self.assertIn("The single orange accent goes on Barrier arm.", prompt)
        self.assertNotIn("goes on arm.", prompt)
        self.assertIn("The single orange accent goes on the lowered arm.", prompt)


class LegKindTableTest(unittest.TestCase):
    """(e) The planner and the independent checker keep one leg kind table, spelled with underscores."""

    def test_planner_and_checker_tables_match(self):
        checker = {kind: {"role": role, "link": "sequence" if kind in check_placement.SEQUENCE else "surface"}
                   for kind, role in check_placement.ROLE.items()}
        self.assertEqual(plan_placement.LEG_KINDS, checker)
        self.assertFalse([kind for kind in checker if "-" in kind])

    def test_hyphenated_spelling_names_the_same_kind(self):
        for kind in plan_placement.LEG_KINDS:
            hyphen = kind.replace("_", "-")
            self.assertEqual(plan_placement.leg_kind(hyphen), plan_placement.LEG_KINDS[kind])
            self.assertEqual(check_placement.role_of(hyphen), check_placement.ROLE[kind])
        self.assertEqual(plan_placement.leg_kind("calls"), plan_placement.UNMAPPED)
        for kind in check_placement.ROLE:
            hyphen = kind.replace("_", "-")
            self.assertEqual(check_placement.is_surface(hyphen), check_placement.is_surface(kind))
            self.assertEqual(check_placement.is_surface(kind), plan_placement.LEG_KINDS[kind]["link"] == "surface")


class FaceCaptionBudgetTest(unittest.TestCase):
    """(b) The face caption the brief asks for matches the shared caption limit that check_script accepts."""

    def test_brief_budget_uses_the_visual_caption_limit(self):
        from lettering import limits
        from scaffold_script import slot_line
        for lang in ("en", "ko"):
            cap = limits(lang)["caption"]
            for budget in (64, 40):
                node = {"budget": {"head": 20, "body": budget},
                        "texts": [{"slot": "body", "needsText": "summary too long", "medium": "caption"}]}
                line = slot_line(node, "body", "e", lang=lang)
                self.assertIn('`events["e"].face.cap`', line)
                self.assertIn(f"at most {cap} code points", line)

    def test_metro_reference_lists_every_kind(self):
        text = (SKILL / "references" / "metro.md").read_text(encoding="utf-8")
        link = {"sequence": "time order", "surface": "same surface"}
        for kind, row in plan_placement.LEG_KINDS.items():
            self.assertIn(f"| `{kind}` | {row['role']} | {link[row['link']]} |", text)


if __name__ == "__main__":
    unittest.main()

"""One lettering system: shared budgets, fixed role sizes, overlay by default, and the reader check."""

import json
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / ".agents" / "skills" / "manga"
sys.path.insert(0, str(SKILL / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import check_reader
import test_pipeline
from lettering import KO_SCALE, LIMITS, limits, scaled, text_width, wrapped_rows
from scaffold_script import limits_text

EN = ("The exporter wrote a whole new page before it touched the old one, "
      "so an interruption left the earlier file safe in the tray for the next run")
KO = "내보내기는 예전 파일을 건드리기 전에 새 페이지를 끝까지 썼고 중간에 끊겨도 이전 파일은 그대로 남았다 다음 실행도 같은 파일을 읽었다"
CAST = [{"id": "A", "look": "A tall figure in a grey coat."}, {"id": "B", "look": "A short figure with round glasses."}]


def full_parts(out, lang, caption=None):
    """Rewrite the pipeline test's parts with captions, a tag and a two-line dialogue at the lang's budgets."""
    cap = limits(lang)
    base = KO if lang == "ko" else EN
    size = caption or cap["caption"]
    for part in (out / "script.parts").glob("*.json"):
        doc = json.loads(part.read_text(encoding="utf-8"))
        for stage in doc["stages"].values():
            stage["cast"] = CAST
        if lang == "ko":
            for key, entry in doc.get("texts", {}).items():
                entry["text"] = "내보내기 저장" if key.endswith("#head") else "변경 하나가 내보내는 동안 기존 파일을 지켰다."
        for event in doc["events"].values():
            facts = event["face"]["facts"]
            event["face"]["cap"] = base[:size].rstrip()
            first, second = event["beats"]
            first["cap"] = base[7:7 + size].rstrip()
            first["tag"] = base[3:3 + cap["tag"]].rstrip()
            event["beats"][1] = {
                "kind": "talk", "pic": second["pic"], "dramatized": True, "facts": facts,
                "cap": base[11:11 + size].rstrip(),
                "visual": {"kind": "dialogue", "props": ["page"], "accent": "The tray edge.",
                           "readWithoutCaption": "Two figures point at the tray."},
                "lines": [{"who": "A", "say": base[2:2 + cap["say"]].rstrip(), "facts": facts},
                          {"who": "B", "say": base[20:20 + cap["say"]].rstrip(), "facts": facts}]}
        part.write_text(json.dumps(doc, ensure_ascii=False), encoding="utf-8", newline="\n")


class Edition:
    """The pipeline test's edition, written by its helpers into a temporary folder."""

    def __init__(self, case):
        self.pipe = test_pipeline.PipelineTest("test_reader_embeds_art_keeps_frames_and_preserves_sources")
        self.pipe.setUp()
        case.addCleanup(self.pipe.doCleanups)
        self.out, self.run = self.pipe.out, self.pipe.run_tool

    def script(self, lang, caption=None, status=0):
        self.pipe.prepare("--lang", lang)
        self.pipe.write_parts()
        full_parts(self.out, lang, caption)
        return self.run("manga.py", "finish", "--out", self.out, status=status)

    def illustrate(self, *args):
        """Prepare the sheets and ingest a plain drawing into every picture area."""
        from PIL import Image, ImageDraw
        art = self.out / "illustration"
        self.run("artwork.py", "prepare", "--edition", self.out, "--out", art, *args)
        for job in json.loads((art / "image-jobs.json").read_text(encoding="utf-8"))["jobs"]:
            layout = json.loads((art / job["layout"]).read_text(encoding="utf-8"))
            with Image.open(art / job["reference"]) as ref:
                page = ref.convert("RGB")
            draw = ImageDraw.Draw(page)
            for idx, cell in enumerate(layout["cells"]):
                if "area" in cell:
                    x, y, w, h = cell["area"]
                    draw.rectangle((x, y, x + w - 1, y + h - 1), fill="white")
                    key = sum(ord(ch) for ch in str(cell.get("picture", idx))) % 4
                    if key == 0:
                        draw.ellipse((x + w * .25, y + h * .25, x + w * .75, y + h * .75), outline="black", width=6)
                    elif key == 1:
                        draw.rectangle((x + w * .2, y + h * .2, x + w * .8, y + h * .8), outline="black", width=6)
                    elif key == 2:
                        draw.polygon([(x + w * .5, y + h * .18), (x + w * .82, y + h * .8), (x + w * .18, y + h * .8)], outline="black", width=6)
                    else:
                        draw.line((x + w * .2, y + h * .2, x + w * .8, y + h * .8), fill="black", width=6)
                        draw.line((x + w * .8, y + h * .2, x + w * .2, y + h * .8), fill="black", width=6)
            raw = self.pipe.root / f"{job['id']}.png"
            page.save(raw)
            self.run("artwork.py", "ingest", "--out", art, "--job", job["id"], "--image", raw)
        return art


class BudgetTest(unittest.TestCase):
    def test_korean_budget_is_a_share_of_the_english_one(self):
        self.assertEqual(limits("en"), LIMITS)
        self.assertEqual(limits("ko")["caption"], round(LIMITS["caption"] * KO_SCALE))
        self.assertEqual(scaled(0, "ko"), 0)
        self.assertEqual(scaled(64, "fr"), 64)

    def test_the_brief_states_the_shared_numbers(self):
        for lang in ("en", "ko"):
            cap = limits(lang)
            text = limits_text(lang)
            self.assertIn(f"Caption: at most {cap['caption']} code points in up to three lines", text)
            self.assertIn(f"up to two lines of {cap['say']} each", text)
            self.assertIn(f"is at most {cap['tag']} code points", text)
            self.assertNotIn("{caption}", text)
        guide = (SKILL / "references" / "script.md").read_text(encoding="utf-8")
        self.assertIn(f"{limits('en')['caption']} code points ({limits('ko')['caption']} in a Korean edition", guide)
        self.assertIn(f"{limits('en')['say']} code points each ({limits('ko')['say']} in Korean)", guide)

    def test_explanatory_korean_caption_fits_within_budget(self):
        # Full cause-and-effect sentence rather than cryptic commit-log shorthand.
        sample = "두 기기에서 고친 메모를 동기화가 덮어쓰지 않도록, 충돌하면 두 사본을 함께 남겼다."
        self.assertGreater(len(sample), 40)
        self.assertLessEqual(len(sample), limits("ko")["caption"])

    def test_wide_text_takes_more_rows(self):
        self.assertAlmostEqual(text_width("가나"), 2 / KO_SCALE)
        self.assertGreater(wrapped_rows(KO[:30], 20), wrapped_rows(EN[:30], 20))

    def test_finish_holds_a_korean_script_to_the_korean_budget(self):
        edition = Edition(self)
        edition.script("ko")
        brief = (edition.out / "briefs" / "export.md").read_text(encoding="utf-8")
        self.assertIn(f"Caption: at most {limits('ko')['caption']} code points", brief)
        failure = Edition(self).script("ko", caption=LIMITS["caption"], status=1)
        self.assertIn(f"over {limits('ko')['caption']}", failure)

    def test_an_english_script_may_use_the_english_budget(self):
        Edition(self).script("en")


class LetteringModeTest(unittest.TestCase):
    def test_overlay_is_the_default(self):
        edition = Edition(self)
        edition.script("en")
        art = edition.out / "illustration"
        edition.run("artwork.py", "prepare", "--edition", edition.out, "--out", art)
        self.assertEqual(json.loads((art / "frames.json").read_text(encoding="utf-8"))["lettering"], "overlay")
        prompts = list(art.glob("**/*.prompt.txt"))
        self.assertTrue(prompts)
        for prompt in prompts:
            self.assertNotIn("measured as font size", prompt.read_text(encoding="utf-8"))

    def test_integrated_prompt_names_one_size_per_role(self):
        edition = Edition(self)
        edition.script("en")
        art = edition.out / "illustration"
        edition.run("artwork.py", "prepare", "--edition", edition.out, "--out", art, "--lettering", "integrated")
        prompts = [p.read_text(encoding="utf-8") for p in art.glob("**/*.prompt.txt")]
        self.assertTrue(prompts)
        for prompt in prompts:
            sizes = re.search(r"caption and dialogue (\d+) px, panel head (\d+) px, date tag (\d+) px", prompt)
            self.assertIsNotNone(sizes, prompt[-600:])
            body, head, tag = map(int, sizes.groups())
            self.assertLess(tag, body)
            self.assertLess(body, head)

    def test_reader_has_no_fit_scaling_and_roles_live_in_css_variables(self):
        js = (SKILL / "assets" / "reader" / "reader.js").read_text(encoding="utf-8")
        css = (SKILL / "assets" / "reader" / "reader.css").read_text(encoding="utf-8")
        self.assertNotRegex(js, r"SHRINK|GROW|f \*= \.92")
        for role in ("sheet", "title", "head", "cap", "say", "tag", "body", "label"):
            self.assertRegex(css, rf"--{role}-size:[\d.]+")
        self.assertIn(':root[data-lettering="overlay"]{--letter-font:Gaegu', css)
        sized = re.findall(r"font-size:([^;}]+)", css.split("/* chrome */")[0])
        self.assertTrue(sized)
        for value in sized:
            self.assertRegex(value, r"^calc\(var\(--b\)\*var\(--[a-z]+-size\)\)$")


def leaf(cell_id, sizes, clipped=False, overflow=(), parent="page"):
    return {"id": cell_id, "parent": parent, "visible": True, "clipped": clipped, "overflow": list(overflow),
            "sizes": sizes}


def view(leaves, fonts=("Gaegu", "system-ui"), open_id=None, header_overflow=False):
    return {"viewport": [1280, 800], "open": open_id, "state": {
        "leaves": leaves, "errors": [], "fonts": list(fonts), "bodyRoles": ["title", "head", "cap", "say", "body"],
        "header": {"overflow": header_overflow, "sizes": {"sheet": [21.8], "body": [13.6]}}}}


class EvaluateTest(unittest.TestCase):
    def test_consistent_page_passes(self):
        problems, _ = check_reader.evaluate([view([leaf("a", {"cap": [13.6], "tag": [10.9]}),
                                                   leaf("b", {"cap": [13.6], "say": [13.6]})])])
        self.assertEqual(problems, [])

    def test_each_rule_reports(self):
        cases = {
            "role cap is 12.5 px in b (1280x800 page fit) but 13.6 px in a": [view([leaf("a", {"cap": [13.6]}), leaf("b", {"cap": [12.5]})])],
            "3 font families": [view([leaf("a", {"cap": [13.6]})], fonts=("Gaegu", "Arial", "system-ui"))],
            "smallest reading text is 11.0 px in a (1280x800 page fit), under 12 px": [view([leaf("a", {"say": [11.0]})])],
            "a does not fit": [view([leaf("a", {"cap": [13.6]}, clipped=True)], open_id="p")],
            "role say is 12.5 px in c (1280x800 with p open)": [
                view([leaf("a", {"say": [13.6]})]), view([leaf("c", {"say": [12.5]}, parent="p")], open_id="p")],
            "header overflows": [view([], header_overflow=True)],
        }
        for expected, views in cases.items():
            with self.subTest(expected):
                problems, _ = check_reader.evaluate(views)
                self.assertTrue(any(expected in line for line in problems), problems)

    def test_an_opened_view_compares_only_the_opened_cuts_children(self):
        problems, summary = check_reader.evaluate([
            view([leaf("a", {"cap": [13.6]})]),
            view([leaf("a", {"cap": [35.0]}), leaf("a/beat0", {"cap": [13.6]}, parent="a")], open_id="a")])
        self.assertEqual(problems, [])
        self.assertEqual(summary[1]["roles"], {"cap": [13.6]})

    def test_the_header_is_reported_once_at_page_fit(self):
        problems, _ = check_reader.evaluate([view([], header_overflow=True),
                                             view([], open_id="a", header_overflow=True)])
        self.assertEqual(len([line for line in problems if "header" in line]), 1)

    def test_a_named_browser_must_exist(self):
        with self.assertRaisesRegex(RuntimeError, "no browser at"):
            check_reader.find_browser(str(ROOT / "no-such-browser.exe"))


class ScriptLangTest(unittest.TestCase):
    def test_a_malformed_lang_reports_instead_of_crashing(self):
        import check_script
        edition = Edition(self)
        edition.script("en")
        script = json.loads((edition.out / "script.json").read_text(encoding="utf-8"))
        plan = json.loads((edition.out / "placement-plan.json").read_text(encoding="utf-8"))
        metro = json.loads((edition.out / "development-metro.json").read_text(encoding="utf-8"))
        script["lang"] = ["ko"]
        result = check_script.check(script, plan, metro, {"plan": "", "metro": ""})
        self.assertFalse(result["ok"])
        self.assertTrue(all("crashed" not in line for check in result["checks"] for line in check["failures"]))


class CoverDialogueTest(unittest.TestCase):
    def test_cover_lines_are_cited_scoped_and_cast_like_event_lines(self):
        edition = Edition(self)
        edition.script("en")
        path = edition.out / "script.parts" / "export.json"
        part = json.loads(path.read_text(encoding="utf-8"))
        cover = part["covers"]["cut:route:export"]
        cover["lines"] = [{"who": "AbsentActor", "say": "Did it ship?", "facts": ["source:does-not-exist"]},
                          {"who": "A", "say": "It held.", "facts": ["source:interrupt-test"]}]
        path.write_text(json.dumps(part), encoding="utf-8")
        failure = edition.run("manga.py", "finish", "--out", edition.out, status=1)
        at = "covers.cut:route:export.lines"
        self.assertIn(f"{at}[0]: source:does-not-exist is not a fact of the plan", failure)
        self.assertIn(f"{at}[1]: source:interrupt-test is housed outside cut:route:export", failure)
        self.assertIn(f"{at}[0].who: 'AbsentActor' is not in stages.export.cast", failure)
        cover["lines"] = [{"who": "A", "say": "It held.", "facts": ["event:safe-write"]}]
        path.write_text(json.dumps(part), encoding="utf-8")
        edition.run("manga.py", "finish", "--out", edition.out)


class BandTest(unittest.TestCase):
    def test_reader_keeps_the_band_the_picture_was_drawn_around(self):
        from build_reader import art_band
        letters = [KO[:29]]
        self.assertEqual(art_band({"band": ["top", 0.3]}, 100, 80, letters, False), ("top", 0.3))
        side, share = art_band({"expectedAspect": 100 / (80 * 0.7)}, 100, 80, letters, False)
        self.assertEqual(side, "top")
        self.assertAlmostEqual(share, 0.3, places=3)
        self.assertEqual(art_band({"expectedAspect": 100 / 80}, 100, 80, [], False), ("top", 0))

    def test_ingest_records_the_band(self):
        edition = Edition(self)
        edition.script("ko")
        art = edition.illustrate()
        manifest = json.loads((art / "art" / "manifest.json").read_text(encoding="utf-8"))
        bands = [entry.get("band") for entry in manifest["pictures"].values()]
        self.assertTrue(bands and all(bands), bands)


BROWSER = check_reader.find_browser()


@unittest.skipUnless(BROWSER and check_reader.node_ready(), "needs Node.js 22 or later and a Chromium browser")
class ReaderCheckTest(unittest.TestCase):
    def build(self, lang):
        edition = Edition(self)
        edition.script(lang)
        edition.illustrate()
        edition.run("build_reader.py", "--edition", edition.out)
        return edition

    def test_full_korean_edition_fits_at_one_size(self):
        edition = self.build("ko")
        result = edition.run("check_reader.py", "--edition", edition.out, "--browser", BROWSER, "--json")
        report = json.loads(result[result.index("{"):])
        self.assertTrue(report["ok"], report["problems"])
        fit = report["views"][0]
        self.assertLessEqual(len(fit["fonts"]), 2)
        self.assertGreaterEqual(fit["smallestBodyPx"], 12)

    def test_drawn_route_covers_keep_their_titles(self):
        edition = self.build("en")
        frames = json.loads((edition.out / "illustration" / "frames.json").read_text(encoding="utf-8"))
        cover = frames["panels"]["cut:route:export"]
        self.assertIn(cover["head"], cover["letters"])
        result = edition.run("check_reader.py", "--edition", edition.out, "--browser", BROWSER, "--json", "--fit-only")
        report = json.loads(result[result.index("{"):])
        self.assertTrue(report["ok"], report["problems"])
        self.assertIn("head", report["views"][0]["roles"])

    def test_a_long_generated_subtitle_keeps_to_one_line(self):
        edition = self.build("en")
        reader = edition.out / "reader" / "index.html"
        html = reader.read_text(encoding="utf-8")
        subtitle = re.search(r'"subtitle": ("[^"]*")', html).group(1)
        long = json.dumps("example-organization/an-ordinary-length-repository  ·  2025-01-01 – 2025-03-31 Asia/Seoul "
                          "and more of the window that a generated subtitle can carry", ensure_ascii=False)
        reader.write_text(html.replace('"subtitle": ' + subtitle, '"subtitle": ' + long), encoding="utf-8", newline="\n")
        result = edition.run("check_reader.py", "--edition", edition.out, "--browser", BROWSER, "--json", "--fit-only")
        self.assertTrue(json.loads(result[result.index("{"):])["ok"])

    def test_overlong_text_is_clipped_and_fails_instead_of_shrinking(self):
        edition = self.build("ko")
        reader = edition.out / "reader" / "index.html"
        html = reader.read_text(encoding="utf-8")
        caption = json.dumps(KO[7:7 + limits("ko")["caption"]].rstrip(), ensure_ascii=False)
        self.assertIn(caption, html)
        overlong = json.dumps(" ".join([KO] * 6), ensure_ascii=False)
        reader.write_text(html.replace(caption, overlong), encoding="utf-8", newline="\n")
        result = edition.run("check_reader.py", "--edition", edition.out, "--browser", BROWSER, "--json", status=1)
        report = json.loads(result[result.index("{"):])
        self.assertTrue(any("does not fit" in line for line in report["problems"]), report["problems"])


class ManifestPathTest(unittest.TestCase):
    def test_windows_separator_in_an_old_manifest_still_loads(self):
        from PIL import Image
        import build_reader

        with tempfile.TemporaryDirectory() as tmp:
            art = Path(tmp)
            (art / "art").mkdir()
            Image.new("RGB", (4, 4), "white").save(art / "art" / "a.png")
            manifest = {"pictures": {"a": {"file": "art\\a.png", "cleanPaper": True}}}
            loaded = build_reader.load_art(art, manifest, "a", False)
            self.assertIsNotNone(loaded)
            self.assertEqual(loaded[0].size, (4, 4))


if __name__ == "__main__":
    unittest.main()

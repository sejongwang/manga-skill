"""D001: the reader's framing and the art's edges, as a blind grader sees them.

"+N" badges sit in the room a cut's lettering leaves at its top right, never over its picture or its words; the cuts
around an opened cut fade further back while the opened cut rides on a ringed mat; a phone gives an opened cut more
of the screen and keeps a tall cut's words on its first focused screen; a link cut is a transfer card that names the
route it changes onto; and the pale pink halo a red guide leaves near a crop's edges is gone from the art."""
import base64
import io
import json
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / ".agents" / "skills" / "manga"
SCRIPTS = SKILL / "scripts"
ASSETS = SKILL / "assets" / "reader"
sys.path.insert(0, str(SCRIPTS))

import build_reader  # noqa: E402
import check_reader  # noqa: E402
from art_sheets import draw_sheet  # noqa: E402
from cut_art import clean, cut, edge_reach, edge_strip, guide_halo  # noqa: E402

NODE = shutil.which("node")
BROWSER = check_reader.find_browser()
READY = bool(NODE and BROWSER and check_reader.node_ready())
VIEWPORTS = [(1280, 800), (1440, 900), (1920, 1080), (390, 844), (320, 568)]
HALO = (255, 232, 232)        # a returned guide's inner edge, as stored returns carry it
DRAWN_RED = (220, 30, 30)
SKIN = (255, 220, 190)


def halo_at_edges(pixels):
    a = np.asarray(pixels)
    return int((guide_halo(a) & edge_strip(a.shape, edge_reach(a.shape[1], a.shape[0]))).sum())


class GuideHaloTest(unittest.TestCase):
    def test_clean_erases_a_detached_halo_line_and_tick_but_keeps_drawn_red_and_skin(self):
        image = Image.new("RGB", (200, 150), "white")
        pen = ImageDraw.Draw(image)
        pen.line((0, 5, 199, 5), fill=HALO)                  # 5px in, apart from the edge
        pen.line((3, 50, 3, 52), fill=(250, 226, 230))       # a 1px tick by the left edge
        pen.point((70, 7), fill=DRAWN_RED)                   # drawn red inside the edge strip
        pen.point((90, 8), fill=SKIN)
        pen.rectangle((30, 100, 50, 120), fill=HALO)         # pale pink drawn well inside the picture
        pen.line((40, 40, 160, 110), fill="black", width=4)
        self.assertGreater(halo_at_edges(image), 150)
        out = clean(image, (0, 0, *image.size))
        self.assertEqual(halo_at_edges(out), 0)
        self.assertEqual(tuple(out[7, 70]), DRAWN_RED)
        self.assertEqual(tuple(out[8, 90]), SKIN)
        self.assertEqual(tuple(out[110, 40]), HALO)

    def test_clean_still_erases_a_tinted_fringe_run_from_the_edge(self):
        image = Image.new("RGB", (200, 150), "white")
        pen = ImageDraw.Draw(image)
        pen.line((60, 0, 60, 3), fill=(255, 250, 232))       # light enough by its mean, tinted at the edge
        pen.point((100, 0), fill=(255, 255, 234))            # pale yellow alone is no halo
        pen.line((40, 40, 160, 110), fill="black", width=4)
        self.assertFalse(guide_halo(np.asarray(image))[0, 100])
        out = clean(image, (0, 0, *image.size))
        self.assertTrue((out[0:4, 60] == 255).all())

    def test_a_registered_cut_drops_the_halo_inside_each_guide(self):
        frames = {"nodes": {"route": {"box": [0, 0, 500, 300], "kids": ["a", "b"], "gap": 10},
                            "a": {"box": [0, 0, 245, 300]}, "b": {"box": [255, 0, 245, 300]}}}
        stages = {"mac": {"props": [], "cast": []}}
        picture = lambda pid: {"id": pid, "route": "mac", "kind": "pic", "direction": "A raised arm.",
                               "speakers": [], "avoid": [], "marks": [], "visual": {}}
        by_id = {"a": {"letters": [], "picture": picture("p")}, "b": {"letters": [], "picture": picture("q")}}
        with tempfile.TemporaryDirectory() as tmp:
            reference = Path(tmp) / "sheet.png"
            sheet, _ = draw_sheet("s", "route", frames, by_id, {"a", "b"}, stages, reference, integrated=False)
            returned = Image.open(reference).convert("RGB")
            pen = ImageDraw.Draw(returned)
            for cell in sheet["cells"]:
                x, y, w, h = cell["area"]
                pen.rectangle((x, y, x + w - 1, y + h - 1), fill="white")
                pen.line((x + w * .3, y + h * .3, x + w * .7, y + h * .7), fill="black", width=5)
                gx, gy, gw, gh = cell["guide"]
                pen.rectangle((gx + 5, gy + 5, gx + gw - 6, gy + gh - 6), outline=HALO)   # just inside the stroke
            path = Path(tmp) / "returned.png"
            returned.save(path)
            result, error = cut(sheet, path)
        self.assertIsNone(error)
        for crop, _ in result.values():
            self.assertEqual(halo_at_edges(crop), 0)

    def test_the_reader_clears_the_halo_from_art_cut_before_the_rule(self):
        with tempfile.TemporaryDirectory() as tmp:
            art = Path(tmp)
            (art / "art").mkdir()
            image = Image.new("RGB", (160, 120), "white")
            pen = ImageDraw.Draw(image)
            pen.line((5, 0, 5, 119), fill=HALO)
            pen.rectangle((20, 80, 40, 100), fill=HALO)
            pen.line((30, 30, 130, 90), fill="black", width=4)
            image.save(art / "art" / "p.png")
            manifest = {"pictures": {"p": {"file": "art/p.png", "cleanPaper": True, "w": 160, "h": 120}}}
            picture, _ = build_reader.load_art(art, manifest, "p", integrated=False)
        self.assertEqual(halo_at_edges(picture), 0)
        self.assertEqual(picture.getpixel((30, 90)), HALO)


def png(w, h, tall):
    image = Image.new("RGB", (w, h), "white")
    pen = ImageDraw.Draw(image)
    pen.rectangle((w * .2, h * .1, w * .8, h * .9) if tall else (w * .1, h * .2, w * .9, h * .8), outline="black", width=6)
    pen.line((w * .2, h * .5, w * .8, h * .5), fill="black", width=6)
    data = io.BytesIO()
    image.save(data, "PNG")
    return {"src": "data:image/png;base64," + base64.b64encode(data.getvalue()).decode("ascii"), "w": w, "h": h}


LONG = ("Every request through the proxy lost its credentials on the way out, and the fix had to keep them on every "
        "redirect, retry and resend without leaking them to a host the session never trusted. ") * 3


def tree():
    """A page with a picture cut lettered above its art and one lettered beside it (both open), a transfer, and a
    small transfer whose summary cannot fit."""
    def beats(parent):
        return [[{"id": f"{parent}/tall", "grade": "large"}, {"id": f"{parent}/note", "grade": "medium"}]]
    return {"id": "cut:root", "bands": [[
        {"id": "cut:root/pic", "grade": "large", "bands": beats("cut:root/pic")},
        {"id": "cut:root/side", "grade": "medium", "bands": beats("cut:root/side")},
        {"id": "cut:root/link", "grade": "medium"},
        {"id": "cut:root/small", "grade": "small"},
    ]]}


CELLS = {
    "cut:root": {"head": "Transfers and badges"},
    "cut:root/pic": {"head": "Above", "cap": "A picture lettered above its art.", "pic": "wide", "letter": .3, "side": "top"},
    "cut:root/side": {"head": "Beside", "cap": "Lettered beside it.", "pic": "wide", "letter": .4, "side": "left"},
    "cut:root/link": {"head": "Lost key", "linkKind": "transfer", "linkRoute": "How the header went missing",
                      "linkSummary": "The send step drops the header.", "linkQuestion": "How did the fix start removing it?"},
    "cut:root/small": {"head": "Onward", "linkKind": "transfer", "linkRoute": "The other line", "linkSummary": LONG},
}


def reader_html(frames, out):
    nodes = frames["nodes"]

    def data(n, depth):
        rec, node_id = nodes[n["id"]], n["id"]
        kids = [kid for band in n.get("bands", []) for kid in band]
        cell = dict(CELLS.get(node_id) or ({"head": "Tall cut", "cap": "Its words stay on the first screen.", "pic": "tall",
                                            "letter": .2, "beat": "pic"} if node_id.endswith("/tall") else
                                           {"head": "Note", "beat": "text", "text": "A text cut."}))
        kind = "root" if depth == 0 else "link" if "linkKind" in cell else "event" if kids else "beat"
        d = {"id": node_id, "kind": kind, "box": rec["box"], "grade": rec["grade"], "pageMode": rec["pageMode"], "cell": cell}
        if kind == "link":
            d["goto"] = "cut:root/pic/tall"
        if kids:
            d["stage"] = rec["stage"]
            d["bands"] = [[data(kid, depth + 1) for kid in kids]]
        return d

    strings = json.loads((ASSETS / "strings.json").read_text(encoding="utf-8"))
    payload = {"lang": "en", "title": "Transfers and badges", "subtitle": "test/repository", "pageMode": frames["pageMode"],
               "reader": {"page": {"w": 276, "h": 400}, "maxDepth": 5}, "root": data(tree(), 0),
               "images": {"wide": png(600, 300, False), "tall": png(300, 760, True)}, "lettering": "overlay",
               "strings": strings}
    css = (ASSETS / "reader.css").read_text(encoding="utf-8")
    font = base64.b64encode((ASSETS / "gaegu-bold.woff2").read_bytes()).decode("ascii")
    css += f'\n@font-face{{font-family:Gaegu;font-weight:700;src:url("data:font/woff2;base64,{font}") format("woff2")}}'
    values = {"lang": "en", "title": "Transfers and badges", "css": css,
              "js": (ASSETS / "reader.js").read_text(encoding="utf-8"),
              "data": json.dumps(payload, ensure_ascii=False).replace("<", "\\u003c")}
    template = (ASSETS / "reader.html").read_text(encoding="utf-8")
    out.write_text(re.sub(r"\{\{(lang|title|css|data|js)\}\}", lambda m: values[m[1]], template), encoding="utf-8")
    return out


@unittest.skipUnless(READY, "needs Node.js 22 or later and a Chromium browser")
class ReaderFramingTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        chosen = subprocess.run([NODE, str(SCRIPTS / "choose_frames.cjs")], input=json.dumps({"root": tree()}),
                                capture_output=True, text=True, encoding="utf-8", check=True)
        cls.frames = json.loads(chosen.stdout)
        cls.reader = reader_html(cls.frames, Path(cls.tmp.name) / "reader.html")
        cls.views = check_reader.measure(cls.reader, BROWSER, VIEWPORTS)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def pages(self):
        return [view for view in self.views if view.get("via") in ("fit", "click")]

    def test_the_reader_passes_the_16px_gate_everywhere(self):
        problems, _ = check_reader.evaluate(self.views, 16)
        self.assertEqual(problems, [])

    def test_badges_sit_top_right_clear_of_the_picture_and_the_lettering(self):
        seen = set()
        for view in self.pages():
            state = view["state"]
            cuts = {leaf["id"]: leaf for leaf in state["leaves"]}
            for badge in state["badges"]:
                cut, pill = cuts[badge["id"]]["rect"], badge["rect"]
                with self.subTest(viewport=view["viewport"], open=view["open"], cut=badge["id"]):
                    self.assertEqual(badge["covers"], [])
                    self.assertGreaterEqual(pill["x"], cut["x"])
                    self.assertGreaterEqual(pill["y"], cut["y"])
                    self.assertLessEqual(pill["x"] + pill["w"], cut["x"] + cut["w"] + .5)
                    self.assertLessEqual(pill["y"] + pill["h"], cut["y"] + cut["h"] / 2)
                    seen.add(badge["id"])
        self.assertEqual(seen, {"cut:root/pic", "cut:root/side"})

    def test_the_page_around_an_opened_cut_fades_and_its_header_further(self):
        for view in self.at_click():
            state = view["state"]
            with self.subTest(viewport=view["viewport"], open=view["open"]):
                dimmed = [leaf["alpha"] for leaf in state["leaves"] if leaf["dimmed"]]
                self.assertTrue(dimmed)
                self.assertTrue(all(abs(alpha - .14) < .005 for alpha in dimmed), dimmed)
                self.assertTrue(all(leaf["alpha"] == 1 for leaf in state["leaves"] if leaf["active"]))
                self.assertGreaterEqual(view["manga"]["dimmedContextCount"], 1)
                self.assertAlmostEqual(state["header"]["opacity"], .12, places=3)

    def test_a_phone_gives_an_opened_cut_most_of_the_screen(self):
        for view in self.at_click():
            if view["viewport"][0] <= check_reader.NARROW_PX:
                with self.subTest(viewport=view["viewport"], open=view["open"]):
                    self.assertAlmostEqual(view["manga"]["focusScreenShare"], .95, delta=.01)

    def test_a_tall_cut_keeps_its_words_on_the_first_focused_screen(self):
        tall = [view for view in self.views if view.get("via") == "focus" and view["focus"].endswith("/tall")]
        self.assertTrue(tall)
        for view in tall:
            card, (_, height) = view["state"]["focusCard"], view["viewport"]
            with self.subTest(viewport=view["viewport"], cut=view["focus"]):
                self.assertFalse(card["clipped"], card["overflow"])
                self.assertLessEqual(card["art"]["h"], .54 * height + 1)
                # the first words after the picture end on the first screen
                self.assertLessEqual(card["words"]["y"] + card["words"]["h"], height)

    def test_a_link_is_a_transfer_card_that_never_clips(self):
        links = [leaf for view in self.pages() for leaf in view["state"]["leaves"]
                 if leaf["kind"] == "link" and leaf["visible"] and leaf["active"]]
        self.assertTrue(links)
        for leaf in links:
            with self.subTest(cut=leaf["id"]):
                self.assertFalse(leaf["clipped"])
                self.assertEqual(leaf["overflow"], [])
                self.assertIn("head", leaf["sizes"])
                if leaf["id"] == "cut:root/link":
                    # the connected station renders cleanly with its connection chip and summary, without a transfer card box
                    self.assertEqual(len(leaf["sizes"]["label"]), 1, "the compact connected-route chip")
                    self.assertTrue(leaf["sizes"].get("body"))
        focused = [view for view in self.views if view.get("via") == "focus" and view["focus"] == "cut:root/link"]
        self.assertTrue(focused)
        for view in focused:
            self.assertFalse(view["state"]["focusCard"]["clipped"])

    def at_click(self):
        return [view for view in self.views if view.get("via") == "click"]


if __name__ == "__main__":
    unittest.main()

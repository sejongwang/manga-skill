"""Phase A.5 contracts at the script, illustration, and published-edition entry points."""

import base64
import io
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from jsonschema import Draft7Validator
from PIL import Image, ImageDraw

import test_phase_a_invariants as fixtures
from test_pipeline import ROOT, SKILL, read, write

SCRIPTS = SKILL / "scripts"
sys.path.insert(0, str(SCRIPTS))
from art_sheets import MARGIN, READER_FONT, area_for, caption_capacity, draw_sheet, letter_px, lettering_band
from build_reader import reader_data
from artwork import choose_frames
from cut_art import cut, ink_fill
from frame_tree import frame_tree, panel_entries, walk
from plan_placement import tree_grades

REQUESTS = ROOT / "examples/requests"


class PhaseA5Tests(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.edition = Path(scratch.name)
        self.art = self.edition / "illustration"
        self.art.mkdir()

    def cli(self, tool, *args, status=0):
        run = subprocess.run([sys.executable, str(SCRIPTS / tool), *args], capture_output=True, text=True)
        self.assertEqual(run.returncode, status, run.stdout + run.stderr)
        return run.stdout

    def test_preferred_shape_schema_and_recursive_tree(self):
        script = read(REQUESTS / "script.json")
        validator = Draft7Validator(read(SKILL / "assets/script.schema.json"))
        event = script["events"]["header-stripped"]
        cover = script["covers"]["cut:route:regression"]
        beat = event["beats"][0]
        beat["beats"] = [{"kind": "text", "text": "How?", "facts": []},
                         {"kind": "pic", "pic": "The header.", "facts": []}]
        targets = [event["face"], beat, beat["beats"][0], cover]
        for target in targets:
            for shape in ("wide", "tall", "square", "any"):
                target["preferShape"] = shape
                validator.validate(script)
            target["preferShape"] = "portrait"
            self.assertFalse(validator.is_valid(script))
            del target["preferShape"]
        for target, shape in zip(targets, ("square", "tall", "wide", "tall")):
            target["preferShape"] = shape
        tree = frame_tree(read(REQUESTS / "placement-plan.json"), script)
        by_id = {node["id"]: node for node in walk(tree)}
        entries = panel_entries(by_id, by_id)
        for key, shape in {"cut:event:header-stripped": "square", "cut:event:header-stripped/beat0": "tall",
                           "cut:event:header-stripped/beat0/beat0": "wide", "cut:route:regression": "tall",
                           "cut:event:header-stripped/beat0/beat1": "any"}.items():
            self.assertEqual(by_id[key]["preferShape"], shape)
            self.assertEqual(entries[key]["preferShape"], shape)

    def test_geometry_before_prepare_cached_prepare_and_ingest(self):
        for name in ("script.json", "placement-plan.json", "development-metro.json"):
            shutil.copy(REQUESTS / name, self.edition / name)
        script = read(self.edition / "script.json")
        cover = "cut:route:regression"
        script["covers"][cover]["preferShape"] = "wide"
        write(self.edition / "script.json", script)
        args = ["--edition", self.edition, "--out", self.art]
        summary = self.cli("artwork.py", "geometry", *args)
        path = self.art / "panel-geometry.json"
        geometry = read(path)
        frames = read(self.art / "frames.json")
        self.assertEqual({row["node"] for row in geometry}, set(frames["panels"]))
        for row in geometry:
            node = row["node"]
            box, panel = frames["nodes"][node]["stageBox"], frames["panels"][node]
            letters = panel["letters"]
            _, _, w, h = area_for(box, letters)
            parent = frames["nodes"][node]["parent"] or node
            pw, ph = frames["nodes"][parent].get("stage", [276, 400])
            self.assertEqual(row, {"node": node, "box": frames["nodes"][node]["box"], "stageBox": box,
                                   "asset": panel.get("asset"),
                                   "parentStage": [pw, ph], "sheetSize": [1536, 1024] if pw > ph * 1.15 else [1024, 1536],
                                   "band": list(lettering_band(*box[2:], letters)), "aw": w, "ah": h,
                                   "art_ar": w / h, "bucket": "tall" if w/h < .7 else "wide" if w/h > 1.4 else "square",
                                   "estMaxChars": caption_capacity(*box[2:], lang="en",
                                                                   has_badge=bool(frames["nodes"][node].get("kids")),
                                                                   has_tag=bool(panel.get("tag"))),
                                   "preferShape": "wide" if node == cover else "any"})
            self.assertTrue(any(line.startswith(node + " ") for line in summary.splitlines()))
        for cached in (False, True):
            path.unlink()
            output = self.cli("artwork.py", "prepare", *args, "--parent", cover)
            self.assertEqual("Using existing image jobs" in output, cached)
            self.assertEqual(read(path), geometry)

        job, = read(self.art / "image-jobs.json")["jobs"]
        sheet = read(self.art / job["layout"])
        pw, ph = frames["nodes"][cover]["stage"]
        with Image.open(self.art / job["reference"]) as ref:
            self.assertEqual(ref.size, (1536, 1024) if pw > ph * 1.15 else (1024, 1536))
            returned = ref.copy()
        draw = ImageDraw.Draw(returned)
        for cell in sheet["cells"]:
            if cell["picture"]:
                x, y, w, h = cell["area"]
                draw.rectangle((x, y, x+w-1, y+h-1), fill="white")
                draw.line((x+w//4, y+h//4, x+3*w//4, y+3*h//4), fill="black", width=3)
        raw = self.edition / "return.png"
        returned.save(raw)
        self.cli("artwork.py", "ingest", "--out", self.art, "--job", job["id"], "--image", raw)
        manifest = read(self.art / "art/manifest.json")
        self.assertEqual(frames["layoutFingerprint"]["pageMode"], "in-place")
        self.cli("build_reader.py", "--edition", self.edition)
        html = (self.edition / "reader/index.html").read_text(encoding="utf-8")
        data, _ = json.JSONDecoder().raw_decode(html.split("window.COMIC_DATA = ", 1)[1])
        reader_cells = {node["id"]: node["cell"] for node in walk(data["root"])}
        for cell in sheet["cells"]:
            if not cell["picture"]:
                continue
            entry = manifest["pictures"][cell["picture"]]
            published = reader_cells[cell["node"]]
            sw, sh = frames["nodes"][cell["node"]]["stageBox"][2:]
            band = lettering_band(sw, sh, frames["panels"][cell["node"]]["letters"])
            self.assertEqual((published["side"], published["letter"]), band)
            image = data["images"][published["pic"]]
            self.assertEqual([image["w"], image["h"]], cell["output"][2:])

            with Image.open(self.art / entry["file"]) as image:
                self.assertEqual(entry["inkFill"], ink_fill(image))

    def test_structural_cover_copy_questions_and_design_subtitle_reach_reader(self):
        plan, script, metro = [read(REQUESTS / name) for name in
                               ("placement-plan.json", "script.json", "development-metro.json")]
        metro["mode"] = "design"
        cover = "cut:route:regression"
        station = "cut:event:header-stripped"
        beat = station + "/beat0"
        cap, tag, line = "전송 때 인증 헤더가 사라진다.", "회귀", "어디서?"
        script["covers"][cover].update(cap=cap, tag=tag, lines=[{"who": "A", "say": line}])
        script["questions"] = [{"cut": station, "question": "어느 헤더가 사라졌나?"}]
        script["events"]["header-stripped"]["beats"][0]["question"] = "트레이에는 무엇이 남았나?"
        legacy_link = "cut:link:repair:header-stripped"
        plan["nodes"][legacy_link]["grade"] = "large"
        tree = frame_tree(plan, script, metro)
        by_id = {node["id"]: node for node in walk(tree)}
        self.assertEqual(by_id[legacy_link]["grade"], "small")
        self.assertEqual(by_id[cover]["letters"], [tag, by_id[cover]["head"], cap, line])
        self.assertTrue(by_id[cover]["head"])
        fallback = by_id["cut:route:repair"]
        self.assertTrue(fallback["caption"])
        self.assertIn(fallback["caption"], fallback["letters"])
        frames = choose_frames(tree)
        frames["panels"] = panel_entries(by_id, frames["nodes"])
        Image.new("RGB", (160, 80), "white").save(self.art / "cover.png")
        cover_image = {"file": "cover.png", "band": ["top", 0]}
        manifest = {"pictures": {cover + "/cover": cover_image}}
        for lang, expected in (("ko", "설계 지도"), ("en", "Architecture")):
            script["lang"] = lang
            data, _ = reader_data(plan, metro, script, frames, manifest, self.art, plan["root"])
            self.assertEqual(data["subtitle"], f"{metro['repository']} · {expected}")
            self.assertEqual(data["metro"]["coverage"]["revision"], metro["revision"]["head"])
            nodes = {node["id"]: node for node in walk(data["root"])}
            self.assertEqual(set(nodes), set(frames["nodes"]))
            for key, node in nodes.items():
                self.assertEqual(node["stage"], frames["nodes"][key].get("stage", [276, 400]))
            self.assertEqual(nodes[cover]["cell"]["cap"], cap)
            self.assertGreater(nodes[cover]["cell"]["letter"], 0)
            self.assertEqual(nodes[station]["question"], script["questions"][0]["question"])
            self.assertEqual(nodes[beat]["cell"]["question"], script["events"]["header-stripped"]["beats"][0]["question"])
            self.assertIn(metro["revision"]["head"], json.dumps(nodes[station]["cell"]["details"]))
            scoped, _ = reader_data(plan, metro, script, frames, manifest, self.art, cover)
            left, top, w, h = frames["nodes"][cover]["box"]
            self.assertEqual(scoped["reader"]["page"], {"w": w, "h": h})
            self.assertEqual(scoped["root"]["box"], [0, 0, w, h])
            for node in walk(scoped["root"]):
                record = frames["nodes"][node["id"]]
                x, y, w, h = record["box"]
                self.assertEqual(node["box"], [round(x-left, 4), round(y-top, 4), w, h])
                self.assertEqual(node["stageBox"], record["stageBox"])
                if record["kids"]:
                    self.assertEqual(node["localGap"], record["localGap"])
        manifest["lettering"] = "integrated"
        for already_lettered in (False, True):
            if already_lettered:
                cover_image["bakedCoverText"] = True
            data, _ = reader_data(plan, metro, script, frames, manifest, self.art, plan["root"])
            cell = next(node["cell"] for node in walk(data["root"]) if node["id"] == cover)
            self.assertEqual(cell["baked"], already_lettered)
            if not already_lettered:
                self.assertGreater(cell["letter"], 0)

    def test_navigation_keeps_small_grade_for_a_tied_sibling(self):
        nodes = {"cut:root": {"children": ["nav", "story"]}, "nav": {"kind": "link", "children": []},
                 "story": {"kind": "event", "children": []}}
        grades, _ = tree_grades(nodes, {"nav": {"value": 0}, "story": {"value": 0}})
        self.assertEqual(grades["nav"]["grade"], "small")

    def test_world_unit_lettering_and_landscape_sheet_crop(self):
        self.assertEqual(lettering_band(134, 296, ["Tag", "First\nSecond"]), ("top", .2044))
        self.assertEqual(lettering_band(276, 96, ["Tag", "Short caption"]), ("top", .4635))
        self.assertEqual(lettering_band(276, 96, [None, ""]), ("top", 0))
        self.assertEqual(lettering_band(276, 400, ["Short"]), ("top", .14))
        self.assertEqual(lettering_band(40, 40, ["가나다라마바사아"]), ("top", .55))
        frames = {"pageMode": "in-place", "nodes": {
            "parent": {"stage": [552, 200], "box": [99, 72, 55.2, 20], "kids": ["cover"]},
            "cover": {"box": [99, 72, 27.6, 9.6], "stageBox": [0, 0, 276, 96]}}}
        nodes = {"cover": {"letters": ["Tag", "Short caption"], "picture": {
            "id": "cover", "route": "repair", "kind": "pic", "speakers": [], "direction": "Show the tray."}}}
        ref = self.art / "landscape.png"
        sheet, prompt = draw_sheet("repair", "parent", frames, nodes, {"cover"}, {"repair": {}}, ref, integrated=False)
        self.assertEqual(sheet["size"], (1536, 1024))
        self.assertIn("landscape canvas", prompt)
        self.assertIn("strict 90-degree axis-aligned rectangle", prompt)
        self.assertIn("NEVER slant, tilt, curve, or taper", prompt)
        self.assertAlmostEqual(letter_px(frames, "parent", sheet["size"]), READER_FONT * (1536-2*MARGIN) / 552)
        cell, = sheet["cells"]
        self.assertEqual(cell["band"], ["top", .4635])
        self.assertEqual(cell["output"][1] - cell["frame"][1], round(cell["frame"][3] * .4635))
        with Image.open(ref) as image:
            self.assertEqual(image.size, sheet["size"])
            returned = image.copy()
        x, y, w, h = cell["area"]
        draw = ImageDraw.Draw(returned)
        draw.rectangle((x,y,x+w-1,y+h-1), fill="white")
        draw.line((x+w//4,y+h//4,x+3*w//4,y+3*h//4), fill="black", width=4)
        raw = self.art / "return.png"
        returned.save(raw)
        pictures, error = cut(sheet, raw)
        self.assertIsNone(error)
        self.assertEqual(pictures["cover"][0].size, tuple(cell["output"][2:]))

    def test_axis_directives_use_art_region_after_lettering(self):
        boxes = {"tall": [0, 0, 50, 180], "wide": [55, 0, 100, 80], "square": [160, 0, 100, 110]}
        frames = {"nodes": {"page": {"box": [0, 0, 276, 400], "kids": list(boxes)},
                            **{name: {"box": box} for name, box in boxes.items()}}}
        nodes = {name: {"letters": ["Caption."], "picture": {"id": name, "route": "repair", "kind": "pic",
                 "speakers": [], "direction": f"Draw {name}."}} for name in boxes}
        _, prompt = draw_sheet("repair", "page", frames, nodes, set(boxes), {"repair": {}},
                               self.art / "sheet.png", integrated=False)
        for name, directive in (("tall", "vertical staging"), ("wide", "horizontal staging"),
                                ("square", "balanced focal composition")):
            line, = [line for line in prompt.splitlines() if f"Draw {name}." in line]
            self.assertIn(f"Art region ({name})", line)
            self.assertIn(directive, line)

    def write_reader_fixture(self):
        frames, metro, payload = fixtures.edition_fixture()
        write(self.art / "frames.json", frames)
        write(self.edition / "development-metro.json", metro)
        write(self.edition / "script.json", {})
        (self.edition / "reader").mkdir()
        data = {"root": fixtures.reader_node("root", frames["nodes"]), "metro": payload,
                "pageMode": frames["pageMode"], "reader": {"page": frames["page"], "pageMode": frames["pageMode"]}}
        self.write_reader(data)
        return data

    def write_reader(self, data):
        html = "<script>window.COMIC_DATA = " + json.dumps(data) + ";</script>"
        (self.edition / "reader/index.html").write_text(html, encoding="utf-8")

    def test_dead_band_cutoffs_on_both_axes(self):
        self.write_reader_fixture()
        folder = self.art / "art"
        folder.mkdir()
        write(folder / "manifest.json", {"pictures": {"panel": {"file": "art/panel.png", "inkFill": {}}}})
        for size, axis in (((67, 100), "height"), ((300, 200), "width")):
            for pct, status, n_warnings in ((20, 1, 0), (30, 0, 1), (40, 0, 1), (48, 0, 1), (65, 0, 0)):
                with self.subTest(size=size, pct=pct):
                    panel = Image.new("RGB", size, "white")
                    w = size[0] * pct // 100 if axis == "width" else size[0]
                    h = size[1] * pct // 100 if axis == "height" else size[1]
                    panel.paste("black", (0, 0, w, h))
                    panel.save(folder / "panel.png")
                    self.assertEqual(ink_fill(panel)["longAxis"], axis)
                    self.assertEqual(ink_fill(panel)["longAxisFill"], pct/100)
                    report = json.loads(self.cli("check_invariants.py", "--edition", self.edition, "--json", status=status))
                    self.assertEqual(len(report["warnings"]), n_warnings)
                    self.assertEqual([issue["invariant"] for issue in report["failures"]], ["DeadBand"] * status)
                    if pct == 40:
                        out = self.cli("check_invariants.py", "--edition", self.edition)
                        self.assertIn("WARN DeadBand", out)

    def test_blank_loose_and_embedded_art(self):
        data = self.write_reader_fixture()
        folder = self.art / "art"
        folder.mkdir()
        blank = Image.new("RGBA", (100, 100), (0, 0, 0, 0))
        blank.save(folder / "blank.png")
        buf = io.BytesIO()
        blank.save(buf, format="PNG")
        data["images"] = {"panel": {"src": "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()}}
        self.write_reader(data)
        result = json.loads(self.cli("check_invariants.py", "--edition", self.edition, "--json", status=1))
        self.assertEqual({x["path"] for x in result["failures"]}, {"illustration/art/blank.png", "reader.images.panel"})
        self.assertTrue(all("blank panel" in x["reason"] for x in result["failures"]))
        blank.paste((255, 231, 255, 255), (24, 20, 75, 80))
        self.assertEqual(ink_fill(blank), {"widthFill": .51, "heightFill": .6, "ar": 1,
                                          "longAxis": None, "longAxisFill": None})

    def test_embedded_fallback_for_a_single_missing_crop(self):
        data = self.write_reader_fixture()
        folder = self.art / "art"
        folder.mkdir()
        Image.new("RGB", (100, 100), "black").save(folder / "station.png")
        write(folder / "manifest.json", {"pictures": {"station/face": {"file": "art/station.png"},
                                                      "station/history": {"file": "art/missing.png"}}})
        station = data["root"]["bands"][0][1]
        station["cell"]["pic"] = "station"
        station["bands"][0][0]["cell"]["pic"] = "history"
        png = io.BytesIO()
        Image.new("RGB", (100, 100), "white").save(png, format="PNG")
        src = "data:image/png;base64," + base64.b64encode(png.getvalue()).decode()
        data["images"] = {key: {"src": src} for key in ("station", "history")}
        self.write_reader(data)
        result = json.loads(self.cli("check_invariants.py", "--edition", self.edition, "--json", status=1))
        self.assertEqual([issue["path"] for issue in result["failures"]], ["reader.images.history"])


if __name__ == "__main__":
    unittest.main()

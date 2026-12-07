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
from art_sheets import area_for, draw_sheet, lettering_band
from cut_art import ink_fill
from frame_tree import frame_tree, panel_entries, walk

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
            box, panel = frames["nodes"][node]["box"], frames["panels"][node]
            letters = panel["letters"]
            _, _, w, h = area_for(box, letters)
            self.assertEqual(row, {"node": node, "box": box, "asset": panel.get("asset"),
                                   "band": list(lettering_band(*box[2:], letters)), "aw": w, "ah": h,
                                   "art_ar": w / h, "bucket": "tall" if w/h < .7 else "wide" if w/h > 1.4 else "square",
                                   "preferShape": "wide" if node == cover else "any"})
            self.assertTrue(any(line.startswith(node + " ") for line in summary.splitlines()))
        for cached in (False, True):
            path.unlink()
            output = self.cli("artwork.py", "prepare", *args, "--parent", "cut:root")
            self.assertEqual("Using existing image jobs" in output, cached)
            self.assertEqual(read(path), geometry)

        job, = read(self.art / "image-jobs.json")["jobs"]
        sheet = read(self.art / job["layout"])
        with Image.open(self.art / job["reference"]) as ref:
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
        for entry in read(self.art / "art/manifest.json")["pictures"].values():
            with Image.open(self.art / entry["file"]) as image:
                self.assertEqual(entry["inkFill"], ink_fill(image))

    def test_axis_directives_use_art_region_after_lettering(self):
        boxes = {"tall": [0, 0, 50, 180], "wide": [55, 0, 100, 80], "square": [160, 0, 100, 95]}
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
        data = {"root": fixtures.reader_node("root", frames["nodes"]), "metro": payload}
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

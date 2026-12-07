import copy
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from PIL import Image, ImageDraw, ImageOps

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / ".agents/skills/manga/scripts"
sys.path.insert(0, str(SCRIPTS))
import check_invariants as gate


def frame(parent, depth, grade, box, **fields):
    return dict(parent=parent, depth=depth, grade=grade, box=box,
                kids=[], pageMode="independent", **fields)


def edition_fixture():
    nodes = {
        "root": frame(None, 0, "medium", [0, 0, 276, 400]),
        "intro": frame("root", 1, "small", [0, 0, 276, 100]),
        "station": frame("root", 1, "large", [0, 100, 276, 300]),
        "history": frame("station", 2, "large", [0, 0, 138, 400]),
        "claim": frame("station", 2, "medium", [138, 0, 138, 200]),
        "question": frame("station", 2, "small", [138, 200, 138, 200]),
    }
    nodes["root"].update(frame="r3(LL)", kids=["intro", "station"], requestedType="gyeol",
                         emphasisType="gyeol", sig="12", marks=[1])
    nodes["station"].update(frame="c0(Lr0(LL))", kids=["history", "claim", "question"],
                            emphasisType="gi", sig="211", marks=[0])
    frames = {"pageMode": "independent", "page": {"w": 276, "h": 400}, "nodes": nodes,
              "panels": {"station": {"asset": "station/face"}, "history": {"asset": "station/history"}}}
    metro = {
        "routes": [
            {"id": "repair", "title": "Repair", "question": "Who changed it?", "stops": ["fix", "ship"],
             "legs": [{"from": "fix", "to": "ship", "kind": "published_in", "question": "When?"}]},
            {"id": "release", "title": "Release", "question": "What shipped?", "stops": ["ship"], "legs": []},
        ],
        "events": {"ship": {"claims": ["released"], "unknown": "Reviewer unknown."}},
        "transfers": {"ship": {"routes": ["repair", "release"]}},
        "claims": {"released": {"text": "Fix shipped.", "level": "observed"}},
        "sources": {"release-note": {"locator": "HEAD:NEWS#L2-L4"}},
        "window": {"through": "2026-12-01"},
        "coverage": {"gap": "Only the public record.", "examined": ["notes"], "omitted": ["private issues"]},
    }
    payload = copy.deepcopy(metro)
    payload["transfers"] = [{"station": "ship", "routes": ["repair", "release"]}]
    payload["coverage"]["window"] = copy.deepcopy(metro["window"])
    payload["unknowns"] = [{"id": "ship", "text": "Reviewer unknown."}]
    return frames, metro, payload


def reader_node(key, nodes):
    row = nodes[key]
    node = {field: row[field] for field in ("box", "grade", "pageMode", "sig", "marks", "emphasisType")
            if field in row}
    node.update(id=key, cell={})
    if row["kids"]:
        node["bands"] = [[reader_node(kid, nodes) for kid in row["kids"]]]
    return node


class EditionGateTests(unittest.TestCase):
    def setUp(self):
        self.scratch = tempfile.TemporaryDirectory()
        self.addCleanup(self.scratch.cleanup)
        self.edition = Path(self.scratch.name)
        (self.edition / "reader").mkdir()
        (self.edition / "illustration/art").mkdir(parents=True)
        self.frames, self.metro, self.payload = edition_fixture()
        self.script = {}

    def save(self, file, value):
        (self.edition / file).write_text(json.dumps(value), encoding="utf-8")

    def run_gate(self, *args, root=None):
        self.save("script.json", self.script)
        self.save("illustration/frames.json", self.frames)
        self.save("development-metro.json", self.metro)
        if root is None:
            root = reader_node("root", self.frames["nodes"])
        html = "<script>window.COMIC_DATA = " + json.dumps({"root": root, "metro": self.payload}) + ";</script>"
        (self.edition / "reader/index.html").write_text(html, encoding="utf-8")
        run = subprocess.run([sys.executable, str(SCRIPTS / "check_invariants.py"), "--edition",
                              str(self.edition), "--json", *args], text=True, capture_output=True)
        self.assertIn(run.returncode, (0, 1), run.stderr)
        result = json.loads(run.stdout)
        self.assertEqual(run.returncode, int(not result["ok"]), result)
        return result

    def assert_failure(self, invariant, text, **kwargs):
        result = self.run_gate(**kwargs)
        self.assertFalse(result["ok"], result)
        failures = [row for row in result["failures"] if row["invariant"] == invariant]
        self.assertIn(text, json.dumps(failures, ensure_ascii=False))

    def add_levels(self, levels):
        nodes = self.frames["nodes"]
        parent = "question"
        for i in range(levels):
            key = f"extra{i}"
            nodes[parent].update(kids=[key], frame="L", emphasisType="flat", marks=[], sig="2")
            nodes[key] = frame(parent, nodes[parent]["depth"] + 1, "medium", [0, 0, 276, 400])
            parent = key

    def test_valid_edition_reaches_depth_five(self):
        self.add_levels(3)
        result = self.run_gate()
        self.assertTrue(result["ok"], result)

    def test_lossless_detects_missing_fields_even_when_text_survives_elsewhere(self):
        for fields in [("coverage", "gap"), ("coverage", "window"), ("coverage", "omitted"),
                       ("coverage", "examined"), ("routes", 0, "title"), ("routes", 0, "question"),
                       ("routes", 0, "legs", 0, "kind"), ("routes", 0, "legs", 0, "from"),
                       ("routes", 0, "legs", 0, "to"), ("routes", 0, "legs", 0, "question"),
                       ("transfers", 0, "routes"), ("claims", "released"), ("unknowns",)]:
            with self.subTest(fields=fields):
                self.payload = edition_fixture()[2]
                target = self.payload
                for field in fields[:-1]:
                    target = target[field]
                self.payload["unrelated"] = target.pop(fields[-1])
                self.assert_failure("MetroLossless", str(fields[-1]))

    def test_rejects_parent_art_cloned_in_resized_padded_child(self):
        art = self.edition / "illustration/art"
        image = Image.new("RGB", (240, 120), "white")
        draw = ImageDraw.Draw(image)
        draw.ellipse((10, 16, 90, 90), fill="black")
        draw.rectangle((96, 40, 224, 92), fill="red")
        image.save(art / "parent.png")
        child = Image.new("RGB", (150, 280), "white")
        resized = ImageOps.contain(image, (130, 140), Image.Resampling.LANCZOS)
        child.paste(resized, (10, 110))
        child.save(art / "child.png")
        self.save("illustration/art/manifest.json", {"pictures": {
            "station/face": {"file": "art/parent.png"}, "station/history": {"file": "art/child.png"}}})
        self.assert_failure("DedicatedReplacement", "32×32 grayscale MAE")
        distinct = Image.new("RGB", (150, 280), "white")
        d = ImageDraw.Draw(distinct)
        d.rectangle((25, 24, 125, 256), outline="black", width=4)
        d.ellipse((45, 70, 105, 210), fill="black")
        distinct.save(art / "child.png")
        result = self.run_gate()
        self.assertTrue(result["ok"], result)

    def test_child_reuses_grandparent_asset(self):
        self.frames["panels"]["root"] = {"asset": "station/history"}
        self.assert_failure("DedicatedReplacement", "ancestor root")

    def test_illegal_nesting_and_ratio(self):
        for code, message in [("r0(r0(LL)L)", "same-direction"), ("c0(r0(LL)L)", "last column"),
                              ("rX(LL)", "RAT"), ("r0(LLL)", "RAT"), ("r0(LL)junk", "trailing")]:
            with self.subTest(code=code):
                self.frames["nodes"]["station"]["frame"] = code
                self.assert_failure("ZOrderPreserved", message)

    def test_gap_overlap_out_of_bounds_and_swapped_reading_order(self):
        for box in ([0, 0, 276, 99], [0, 0, 276, 101], [-2, 0, 276, 100], [0, 100, 276, 300]):
            with self.subTest(box=box):
                self.frames["nodes"]["intro"]["box"] = box
                self.assert_failure("ZOrderPreserved", "intro.box")

    def test_reader_cut_order_must_match_frame(self):
        root = reader_node("root", self.frames["nodes"])
        root["bands"][0].reverse()
        self.assert_failure("ZOrderPreserved", "ordered cuts", root=root)

    def test_inverted_area(self):
        self.frames["nodes"]["intro"]["grade"] = "large"
        self.frames["nodes"]["station"]["grade"] = "small"
        self.assert_failure("SizeMatchesImportance", "higher grade but smaller area")

    def test_emphasis_matches_story_and_dictionary(self):
        for field, value in [("marks", []), ("sig", "222"), ("emphasisType", "multi"), ("requestedType", "gi")]:
            with self.subTest(field=field):
                self.frames = edition_fixture()[0]
                self.frames["nodes"]["root"][field] = value
                self.assert_failure("SizeMatchesImportance", "emphasisType" if field == "requestedType" else field)

    def test_depth_six(self):
        self.add_levels(4)
        self.assert_failure("ZOrderPreserved", "depth 6")

    def test_missing_page_mode(self):
        root = reader_node("root", self.frames["nodes"])
        del root["bands"][0][1]["pageMode"]
        self.assert_failure("DedicatedReplacement", "pageMode", root=root)

    def test_check_tla_tool_failure_sets_cli_exit_status(self):
        with patch.dict(os.environ, {"TLA2TOOLS_JAR": str(self.edition / "absent.jar")}):
            result = self.run_gate("--check-tla")
        self.assertFalse(result["ok"], result)
        self.assertEqual(result["failures"][0]["invariant"], "TLC")

    def test_tlc_green_and_open_counterexample(self):
        try:
            gate.tla_jar()
        except gate.Violation as error:
            self.skipTest(str(error))
        if not shutil.which("java"):
            self.skipTest("TLC requires Java")
        result = self.run_gate("--check-tla")
        self.assertTrue(result["ok"], result)
        self.assertGreater(result["tlc"]["distinct"], 1)
        self.assertEqual(result["tlc"]["queued"], 0)
        spec = Path(self.scratch.name) / "MangaSplit.tla"
        source = (gate.SPEC_DIR / spec.name).read_text()
        clean = "stack' = <<c>> \\o stack /\\ Render(c)"
        self.assertIn(clean, source)
        spec.write_text(source.replace(clean, "stack' = <<c>> \\o stack /\\ Render(Active)"))
        shutil.copy(gate.SPEC_DIR / "MangaSplit.cfg", spec.with_suffix(".cfg"))
        with self.assertRaisesRegex(gate.Violation, "Invariant DedicatedReplacement is violated"):
            gate.check_tla(spec.parent)


if __name__ == "__main__":
    unittest.main()

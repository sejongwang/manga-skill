import copy
import json
import math
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from PIL import Image, ImageDraw, ImageOps

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / ".agents/skills/manga/scripts"
sys.path.insert(0, str(SCRIPTS))
import check_invariants as gate


def frame(parent, depth, grade, box, stage_box):
    return dict(parent=parent, depth=depth, grade=grade, box=box, stageBox=stage_box,
                kids=[], pageMode="in-place")


def split(nodes, parent, code, emphasis, marks, sig, slots):
    """Place explicit (left, top, right, bottom) fractions independently of the checker parser."""
    row = nodes[parent]
    px, py, pw, ph = row["box"]
    aspect = min(3, max(.45, pw/ph))
    sw, sh = round(math.sqrt(110400*aspect), 2), round(math.sqrt(110400/aspect), 2)
    row.update(stage=[sw, sh], gap=8, frame=code, emphasisType=emphasis, marks=marks, sig=sig,
               kids=[key for key, _, _ in slots])
    for key, grade, (left, top, right, bottom) in slots:
        x, y = left*sw + (4 if left else 0), top*sh + (4 if top else 0)
        w, h = right*sw - (4 if right < 1 else 0) - x, bottom*sh - (4 if bottom < 1 else 0) - y
        local = [round(value, 4) for value in (x, y, w, h)]
        world = [round(value, 4) for value in (px+x*pw/sw, py+y*ph/sh, w*pw/sw, h*ph/sh)]
        nodes[key] = frame(parent, row["depth"]+1, grade, world, local)


def edition_fixture():
    page = [0, 0, 276, 400]
    nodes = {"root": frame(None, 0, "medium", page.copy(), page.copy())}
    split(nodes, "root", "r3(LL)", "gyeol", [1], "12",
          [("intro", "small", (0, 0, 1, .25)), ("station", "large", (0, .25, 1, 1))])
    nodes["root"]["requestedType"] = "gyeol"
    split(nodes, "station", "c0(Lr0(LL))", "gi", [0], "211",
          [("history", "large", (0, 0, .5, 1)), ("claim", "medium", (.5, 0, 1, .5)),
           ("question", "medium", (.5, .5, 1, 1))])
    frames = {"pageMode": "in-place", "page": {"w": 276, "h": 400}, "nodes": nodes,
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
    node = {field: row[field] for field in ("box", "stageBox", "stage", "grade", "pageMode", "sig", "marks", "emphasisType")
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
        self.reader = {"page": {"w": 276, "h": 400}, "pageMode": "in-place"}

    def save(self, file, value):
        (self.edition / file).write_text(json.dumps(value), encoding="utf-8")

    def run_gate(self, *args, root=None, art=None):
        self.save("script.json", self.script)
        if art is None:
            self.save("illustration/frames.json", self.frames)
        else:
            (art / "frames.json").write_text(json.dumps(self.frames), encoding="utf-8")
            args = ("--art", str(art), *args)
        self.save("development-metro.json", self.metro)
        if root is None:
            root = reader_node("root", self.frames["nodes"])
        data = {"root": root, "metro": self.payload, "pageMode": "in-place", "reader": self.reader}
        html = "<script>window.COMIC_DATA = " + json.dumps(data) + ";</script>"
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
            split(nodes, parent, "L", "flat", [], "2", [(key, "medium", (0, 0, 1, 1))])
            parent = key

    def test_valid_edition_reaches_depth_five(self):
        self.add_levels(3)
        result = self.run_gate()
        self.assertTrue(result["ok"], result)

    def test_scoped_reader_translates_world_boxes_and_preserves_stage(self):
        nodes = self.frames["nodes"]
        scoped = reader_node("station", nodes)
        x, y, w, h = scoped["box"]
        self.reader["page"] = {"w": w, "h": h}
        for node in [scoped, *scoped["bands"][0]]:
            bx, by, bw, bh = node["box"]
            node["box"] = [bx-x, by-y, bw, bh]
        self.assertTrue(self.run_gate(root=scoped)["ok"])
        scoped["stage"] = [276, 400]
        self.assert_failure("ZOrderPreserved", "reader.station.stage", root=scoped)

    def test_stage_aspect_area_and_missing_stage(self):
        station = self.frames["nodes"]["station"]
        stage = station.pop("stage")
        self.assert_failure("ZOrderPreserved", "positive stage dimensions")
        station["stage"] = [276, 400]
        self.assert_failure("ZOrderPreserved", "clamped cut aspect")
        station["stage"] = [value / 2 for value in stage]
        self.assert_failure("ZOrderPreserved", "expected stage area")

    def test_stage_clamps_extreme_cut_aspects(self):
        for code, aspect, slots in (
                ("c3(LL)", .45, [(0, 0, .25, 1), (.25, 0, 1, 1)]),
                ("r3(LL)", 3, [(0, 0, 1, .25), (0, .25, 1, 1)])):
            with self.subTest(code=code):
                nodes = self.frames["nodes"] = {"root": self.frames["nodes"]["root"]}
                split(nodes, "root", code, "gyeol", [1], "12",
                      [("intro", "small", slots[0]), ("station", "large", slots[1])])
                parent = "intro"
                if code == "r3(LL)":
                    split(nodes, parent, code, "gyeol", [1], "12",
                          [("strip", "small", slots[0]), ("rest", "large", slots[1])])
                    parent = "strip"
                split(nodes, parent, "L", "flat", [], "2", [("detail", "medium", (0, 0, 1, 1))])
                sw, sh = nodes[parent]["stage"]
                self.assertAlmostEqual(sw/sh, aspect, places=3)
                result = self.run_gate()
                self.assertTrue(result["ok"], result)

    def test_nested_world_box_must_stay_inside_parent_on_page(self):
        nodes = self.frames["nodes"]
        nodes["history"]["box"][1] = nodes["station"]["box"][1] - .01
        self.assert_failure("ZOrderPreserved", "outside its parent")

    def test_stage_slot_and_world_mapping_are_checked_independently(self):
        node = self.frames["nodes"]["claim"]
        for field in ("stageBox", "box"):
            with self.subTest(field=field):
                node[field][2] -= .1
                self.assert_failure("ZOrderPreserved", "claim." + field)
                node[field][2] += .1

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

    def test_checks_the_frames_and_artwork_in_a_custom_art_folder(self):
        custom = tempfile.TemporaryDirectory()
        self.addCleanup(custom.cleanup)
        art = Path(custom.name) / "drawn"
        (self.edition / "illustration").rename(art)
        image = Image.new("RGB", (240, 120), "white")
        ImageDraw.Draw(image).ellipse((10, 16, 90, 90), fill="black")
        image.save(art / "art/parent.png")
        image.save(art / "art/child.png")
        (art / "art/manifest.json").write_text(json.dumps({"pictures": {
            "station/face": {"file": "art/parent.png"}, "station/history": {"file": "art/child.png"}}}))
        result = self.run_gate(art=art)
        self.assertFalse((self.edition / "illustration").exists())
        self.assertIn("32×32 grayscale MAE", json.dumps(result["failures"], ensure_ascii=False))
        distinct = Image.new("RGB", (150, 280), "white")
        ImageDraw.Draw(distinct).rectangle((25, 24, 125, 256), outline="black", width=4)
        distinct.save(art / "art/child.png")
        result = self.run_gate(art=art)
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

    def test_a_higher_grade_drawn_at_its_siblings_size_fails_unless_the_parent_asks_for_flat(self):
        nodes = self.frames["nodes"]
        del nodes["question"]
        split(nodes, "station", "c0(LL)", "flat", [], "22",
              [("history", "large", (0, 0, .5, 1)), ("claim", "small", (.5, 0, 1, 1))])
        self.assertEqual(nodes["history"]["box"][2:], nodes["claim"]["box"][2:])
        self.assert_failure("SizeMatchesImportance", "history has a higher grade but is not drawn larger")
        nodes["station"]["requestedType"] = "flat"
        result = self.run_gate()
        self.assertTrue(result["ok"], result)

    def test_a_higher_grade_needs_the_choosers_visible_step(self):
        nodes = self.frames["nodes"]
        del nodes["question"]
        # 0.505 of the width against 0.495: about 2% larger, no more than the chooser's step
        split(nodes, "station", "c0(LL)", "flat", [], "22",
              [("history", "large", (0, 0, .505, 1)), ("claim", "small", (.505, 0, 1, 1))])
        self.assert_failure("SizeMatchesImportance", "history has a higher grade but is not drawn larger")
        chooser = SCRIPTS / "choose_frames.cjs"
        share = subprocess.run(["node", "-e", f"process.stdout.write(String(require({json.dumps(str(chooser))}).TIE_SHARE))"],
                               capture_output=True, text=True, check=True).stdout
        self.assertEqual(gate.TIE_SHARE, float(share))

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

    def test_rejects_independent_edition_and_node_modes(self):
        for record in (self.frames, self.frames["nodes"]["station"], self.reader):
            with self.subTest(record=record):
                record["pageMode"] = "independent"
                self.assert_failure("DedicatedReplacement", "expected in-place")
                record["pageMode"] = "in-place"

    def test_tla_discovery_skips_the_mise_shell_shim(self):
        mise = self.edition / "mise"
        jar = mise / "http-tarballs/build-hash/tla2tools.jar"
        jar.parent.mkdir(parents=True)
        with ZipFile(jar, "w") as archive:
            archive.writestr("tlc2/TLC.class", b"fixture")
        shim = self.edition / "tla2tools.jar"
        shim.write_text("#!/bin/sh\nexit 1\n")
        with patch.dict(os.environ, {"MISE_DATA_DIR": str(mise), "TLA2TOOLS_JAR": ""}):
            with patch.object(shutil, "which", return_value=str(shim)):
                self.assertEqual(gate.tla_jar(), jar.resolve())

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
        shutil.copy(gate.SPEC_DIR / "MangaSplit.cfg", spec.with_suffix(".cfg"))
        transition = "Replace(leaves,c,1,Kids(c))"
        for original, mutation, invariant in (
                (transition, "Replace(leaves,c,1,Append(Kids(c),c))", "DedicatedReplacement"),
                (transition, "Kids(c)", "DedicatedReplacement"),
                (transition, "Replace(leaves,c,1,Tail(Kids(c)) \\o <<Head(Kids(c))>>)", "InPlaceTilingAndZOrder"),
                ("<<14200,0,13400,19600>>", "<<14100,0,13400,19600>>", "InPlaceTilingAndZOrder"),
                ("restored' = prior[Len(prior)]", "restored' = Snapshot(openStack,liveLeaves,zoom)", "DepthAndRoundTrip"),
                ("zoom' = FitZoom(c)", "zoom' = Min(800, FitZoom(c))", "DepthAndRoundTrip")):
            with self.subTest(mutation=mutation):
                self.assertEqual(source.count(original), 1)
                spec.write_text(source.replace(original, mutation))
                with self.assertRaisesRegex(gate.Violation, f"Invariant {invariant} is violated"):
                    gate.check_tla(spec.parent)


if __name__ == "__main__":
    unittest.main()

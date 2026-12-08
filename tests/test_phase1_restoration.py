"""Regression tests for Phase 1 storytelling restoration & pipeline fixes."""

import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / ".agents" / "skills" / "manga"
sys.path.insert(0, str(SKILL / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import build_reader
import check_placement
import plan_placement
import test_pipeline


class Phase1RestorationTest(unittest.TestCase):
    def _edition(self):
        pipe = test_pipeline.PipelineTest("test_shared_station_keeps_one_home_and_finishes")
        pipe.setUp()
        self.addCleanup(pipe.doCleanups)
        return pipe

    def test_change_sentence_is_allowed_as_face_caption_and_talk_allows_labels(self):
        pipe = self._edition()
        pipe.prepare()
        pipe.write_parts()
        path = pipe.out / "script.parts" / "export.json"
        doc = json.loads(path.read_text(encoding="utf-8"))
        doc["stages"]["export"]["cast"] = [
            {"id": "A", "look": "Tall figure."},
            {"id": "B", "look": "Short figure."},
        ]
        ev = doc["events"]["safe-write"]
        ev["change"] = "Writes to a temp file before replacing the destination."
        ev["face"]["cap"] = ev["change"]
        ev["beats"][1] = {
            "kind": "talk",
            "pic": "Two figures compare the temp sheet and destination tray.",
            "dramatized": True,
            "labels": ["temp", "tray"],
            "facts": ["event:safe-write"],
            "visual": {
                "kind": "dialogue",
                "props": ["page", "tray"],
                "accent": "The temp sheet.",
                "readWithoutCaption": "Two figures point between temp sheet and tray.",
            },
            "lines": [
                {"who": "A", "say": "Write the temp file first.", "facts": ["event:safe-write"]},
                {"who": "B", "say": "Then swap it into the tray.", "facts": ["event:safe-write"]},
            ],
        }
        path.write_text(json.dumps(doc, ensure_ascii=False), encoding="utf-8", newline="\n")
        pipe.run_tool("manga.py", "finish", "--out", pipe.out)

    def test_brief_shows_cross_route_overview_previous_summary_and_leg_question(self):
        pipe = self._edition()
        pipe.draft["routes"][0]["legs"][0]["question"] = "How did the atomic write prevent partial files?"
        pipe.prepare()
        brief = (pipe.out / "briefs" / "export.md").read_text(encoding="utf-8")
        self.assertIn("other routes in this comic", brief)
        self.assertIn("`verification`", brief)
        self.assertIn("previous stop summary: Closing the editor mid-export could leave a partial file.", brief)
        self.assertIn("incoming leg question: How did the atomic write prevent partial files?", brief)

    def test_prepare_warns_on_cross_reference_only_route(self):
        pipe = self._edition()
        route = pipe.draft["routes"][0]
        route["stops"].append("verify-save")
        route["legs"][0]["kind"] = "cross_reference"
        route["legs"].append({"from": "safe-write", "to": "verify-save", "kind": "cross_reference", "evidence": ["interrupt-test"]})
        out = pipe.prepare()
        self.assertIn("WARN route 'export' links all 2 leg(s) with bare 'cross_reference'", out)

    def test_design_mode_honors_surface_leg_kinds_in_planner_and_checker(self):
        self.assertEqual(plan_placement.leg_kind("calls")["link"], "sequence")
        self.assertEqual(plan_placement.leg_kind("calls", mode="design")["link"], "surface")
        self.assertEqual(plan_placement.leg_kind("guards", mode="design")["role"], "turn")
        self.assertEqual(plan_placement.leg_kind("contrast", mode="design")["role"], "aside")
        self.assertFalse(check_placement.is_surface("calls"))
        self.assertTrue(check_placement.is_surface("calls", mode="design"))
        self.assertEqual(check_placement.role_of("guards", mode="design"), "turn")
        self.assertEqual(check_placement.role_of("tradeoff", mode="design"), "aside")

    def test_connected_link_keeps_absolute_date_and_drops_relative_gap(self):
        pipe = self._edition()
        pipe.prepare()
        pipe.write_parts()
        pipe.run_tool("manga.py", "finish", "--out", pipe.out)
        plan = json.loads((pipe.out / "placement-plan.json").read_text(encoding="utf-8"))
        metro = json.loads((pipe.out / "development-metro.json").read_text(encoding="utf-8"))
        script = json.loads((pipe.out / "script.json").read_text(encoding="utf-8"))
        frames = build_reader.edition_frames(plan, script, "sha", None, metro=metro, rebuild=True)

        # Case 1: relative time gap on target home cut should NOT leak onto the link cut.
        frames["panels"]["cut:event:safe-write"]["tag"] = "3시간 뒤"
        frames["panels"]["cut:link:verification:safe-write"].pop("tag", None)
        data1, _ = build_reader.reader_data(plan, metro, script, frames, {"pictures": {}}, None, plan["root"])
        link1 = self._find_node(data1["root"], "cut:link:verification:safe-write")
        self.assertIsNone(link1["cell"]["tag"])

        # Case 2: authored absolute date on target home cut IS preserved on the link cut.
        frames["panels"]["cut:event:safe-write"]["tag"] = "Nov 9"
        data2, _ = build_reader.reader_data(plan, metro, script, frames, {"pictures": {}}, None, plan["root"])
        link2 = self._find_node(data2["root"], "cut:link:verification:safe-write")
        self.assertEqual(link2["cell"]["tag"], "Nov 9")

    def test_scene_row_with_list_goto_does_not_crash_build_reader(self):
        pipe = self._edition()
        pipe.prepare()
        pipe.write_parts()
        pipe.run_tool("manga.py", "finish", "--out", pipe.out)
        plan = json.loads((pipe.out / "placement-plan.json").read_text(encoding="utf-8"))
        metro = json.loads((pipe.out / "development-metro.json").read_text(encoding="utf-8"))
        script = json.loads((pipe.out / "script.json").read_text(encoding="utf-8"))
        frames = build_reader.edition_frames(plan, script, "sha", None, metro=metro, rebuild=True)
        # Simulate a scene node whose row element has a list-valued goto (consecutive shared stations).
        target_id = "cut:event:safe-write"
        plan["nodes"][target_id]["elements"] = [{"kind": "row", "event": "safe-write", "goto": [target_id]}]
        frames["panels"][target_id]["kind"] = "scene"
        data, _ = build_reader.reader_data(plan, metro, script, frames, {"pictures": {}}, None, plan["root"])
        node = self._find_node(data["root"], target_id)
        self.assertEqual(node["cell"]["rows"][0]["goto"], target_id)

    def _find_node(self, node, nid):
        if node.get("id") == nid:
            return node
        for band in node.get("bands") or []:
            for child in band:
                found = self._find_node(child, nid)
                if found is not None:
                    return found
        return None


if __name__ == "__main__":
    unittest.main()

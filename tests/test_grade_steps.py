"""A cut graded above a sibling is drawn visibly larger whenever the cut dictionary's ratios can draw it, and the
frame chooser frames every page whatever its grades: `finish` never stops on a grade order."""
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / ".agents" / "skills" / "manga" / "scripts"
sys.path.insert(0, str(SCRIPTS))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from art_sheets import draw_sheet  # noqa: E402
from artwork import choose_frames  # noqa: E402
import test_pipeline  # noqa: E402

NODE = shutil.which("node")
CHOOSER = SCRIPTS / "choose_frames.cjs"
GRADES = ("small", "medium", "large")
# A cut graded above a sibling is drawn more than this many times its area (choose_frames.cjs TIE_SHARE).
STEP = 1.02


def node(script):
    prelude = (f"const CF = require({json.dumps(str(CHOOSER))}); const dict = CF.loadDictionary();\n"
               "const areas = (at, code) => CF.pageCells(at, code).map(c => c.w * c.h);\n")
    result = subprocess.run([NODE, "-e", prelude + script], capture_output=True, text=True, encoding="utf-8", check=True)
    return json.loads(result.stdout)


def page(grades):
    return {"id": "r", "bands": [[{"id": f"k{i}", "grade": grade} for i, grade in enumerate(grades)]]}


def undrawn(frames, parent, letters):
    """The sheet writer's complaint when it cannot draw every child of `parent` with this lettering over it, else None."""
    kids = frames["nodes"][parent]["kids"]
    art = {"route": "r", "kind": "pic", "direction": "A page.", "speakers": [], "avoid": [], "marks": [], "visual": {}}
    by_id = {kid: {"letters": letters, "picture": dict(art, id=kid)} for kid in kids}
    with tempfile.TemporaryDirectory() as tmp:
        try:
            draw_sheet("s", parent, frames, by_id, set(kids), {"r": {"props": []}}, Path(tmp) / "s.png",
                       integrated=False)
        except ValueError as exc:
            return str(exc)
    return None


def unstepped(grades, areas):
    """Pairs of cuts where the higher grade is not drawn more than STEP times the lower one's area."""
    rank = [GRADES.index(g) if isinstance(g, str) else g for g in grades]
    return [(i, j) for i in range(len(rank)) for j in range(len(rank))
            if rank[i] > rank[j] and not areas[i] > areas[j] * STEP]


class ChooserTest(unittest.TestCase):
    def test_every_grade_order_of_two_to_five_cuts_gets_a_visible_step_on_every_stage(self):
        # Stages run from the tallest to the widest the dictionary opens a cut onto; 276 x 400 is the page itself.
        stats = node("""
          const out = {cases: 0, unframed: [], unstepped: []};
          for (const ar of [0.45, 0.6, 276 / 400, 1.0, 1.05, 1.6, 2.2, 3.0]) {
            const at = ar === 276 / 400 ? dict : CF.dictAt(dict, CF.stageOf(dict, {w: ar, h: 1}));
            for (let n = 2; n <= 5; n++) for (let m = 0; m < 3 ** n; m += n === 5 ? 5 : 1) {
              const grades = Array.from({length: n}, (_, i) => Math.floor(m / 3 ** i) % 3);
              const pick = CF.chooseFrame(at, [grades], [Math.max(...grades)]);
              out.cases++;
              if (!pick.frame) { out.unframed.push([ar, grades]); continue; }
              const a = areas(at, pick.frame);
              if (grades.some((g, i) => grades.some((h, j) => g > h && !(a[i] > a[j] * CF.TIE_SHARE))))
                out.unstepped.push([ar, grades, pick.frame]);
            }
          }
          process.stdout.write(JSON.stringify(out));""")
        self.assertEqual(stats["unframed"], [])
        self.assertEqual(stats["unstepped"], [])
        self.assertGreater(stats["cases"], 8 * (9 + 27 + 81 + 48))

    def test_a_featured_scene_on_a_square_stage_is_drawn_larger(self):
        # A station cut of one route's two-station page opens onto a 340.59 x 324.14 stage. No frame within the
        # dictionary's leaf aspect splits that stage unequally into two, or puts the largest of three in the middle.
        for grades in ([2, 1], [1, 2], [1, 2, 1], [2, 1, 1], [1, 1, 2]):
            with self.subTest(grades=grades):
                pick = node(f"""
                  const at = CF.dictAt(dict, [340.59, 324.14]);
                  const pick = CF.chooseFrame(at, [{grades}], [2]);
                  process.stdout.write(JSON.stringify({{frame: pick.frame, areas: pick.frame && areas(at, pick.frame)}}));""")
                self.assertIsNotNone(pick["frame"])
                self.assertEqual(unstepped(grades, pick["areas"]), [], pick)

    def test_medium_large_small_on_the_page_steps_down_from_the_large_cut(self):
        frames = choose_frames(page(["medium", "large", "small"]))
        areas = [frames["nodes"][f"k{i}"]["box"][2] * frames["nodes"][f"k{i}"]["box"][3] for i in range(3)]
        self.assertEqual(unstepped(["medium", "large", "small"], areas), [], areas)
        self.assertEqual(frames["nodes"]["r"]["how"]["ties"], 0)

    def test_an_order_only_the_gutters_separate_gets_its_frame_without_a_warning(self):
        # r3(c0(LL)c3(Lr1(Lc0(Lr4(LL))))) gives the large cut and the first two mediums the same ratio share; the
        # gutters it draws make the large cut over 2% larger than each medium, and every medium larger than each small.
        grades = ["small", "small", "large", "medium", "medium", "medium", "small"]
        frames = choose_frames(page(grades))
        areas = [frames["nodes"][f"k{i}"]["box"][2] * frames["nodes"][f"k{i}"]["box"][3] for i in range(len(grades))]
        self.assertEqual(unstepped(grades, areas), [], frames["nodes"]["r"])
        self.assertEqual(frames["warnings"], [])

    def test_an_order_no_ratio_draws_still_gets_a_frame_and_a_warning(self):
        # Four large cuts after a small and two mediums: no frame the dictionary's ratios write keeps every large cut
        # above both mediums on the page. The chooser frames the page anyway, with the fewest broken pairs, and says so;
        # check_invariants then names the page.
        grades = ["small", "medium", "large", "medium", "large", "large", "large"]
        frames = choose_frames(page(grades))
        self.assertIsNotNone(frames["nodes"]["r"]["frame"])
        how = frames["nodes"]["r"]["how"]
        self.assertGreater(how["inversions"] + how["ties"], 0, how)
        self.assertTrue(any(w["id"] == "r" and "regrade" in w["note"] for w in frames["warnings"]), frames["warnings"])
        self.assertFalse(any(w.get("unframed") for w in frames["warnings"]))

    def test_nine_grouped_cuts_get_a_frame_that_keeps_the_groups_and_steps_every_grade(self):
        # The best nested split draws a large cut of the second group smaller than a medium of the first; a frame
        # the grammar writes beyond the dictionary's leaf aspect keeps all three groups and steps every grade.
        grades = ["medium"] * 5 + ["large", "medium", "small", "large"]
        bands = [[{"id": f"k{i}", "grade": grades[i]} for i in range(j, j + 3)] for j in (0, 3, 6)]
        frames = choose_frames({"id": "r", "bands": bands, "bandGrades": ["medium", "large", "large"]})
        root = frames["nodes"]["r"]
        areas = [frames["nodes"][f"k{i}"]["box"][2] * frames["nodes"][f"k{i}"]["box"][3] for i in range(len(grades))]
        self.assertEqual(unstepped(grades, areas), [], root)
        ranges = node(f"process.stdout.write(JSON.stringify([...CF.subtreeRanges("
                      f"CF.parseCode({json.dumps(root['frame'])}, dict.K.RAT)).ranges]))")
        self.assertLessEqual({"0-2", "3-5", "6-8"}, set(ranges), root["frame"])
        self.assertEqual(frames["warnings"], [])

    def test_grouped_cuts_no_frame_steps_keep_their_groups_and_get_a_warning(self):
        # Four groups of three, each ordering its grades differently: no frame the grammar writes keeps the groups
        # and steps every grade, so the chooser keeps the best nested split and says so.
        orders = [["small", "medium", "large"], ["large", "medium", "small"], ["small", "large", "medium"],
                  ["medium", "small", "large"]]
        bands = [[{"id": f"k{3 * j + i}", "grade": g} for i, g in enumerate(order)] for j, order in enumerate(orders)]
        frames = choose_frames({"id": "r", "bands": bands, "bandGrades": ["large"] * 4})
        root = frames["nodes"]["r"]
        self.assertIsNotNone(root["frame"])
        self.assertEqual(root["how"]["hierarchy"], "kept", root)
        self.assertTrue(any(w["id"] == "r" and "regrade" in w["note"] for w in frames["warnings"]), frames["warnings"])

    def test_a_frame_beyond_the_leaf_aspect_leaves_every_cut_room_to_draw(self):
        # With a date tag and a caption over each cut, the frame beyond the leaf aspect that steps every grade of
        # this order leaves one cut's art too shallow for the sheet writer; a dictionary frame draws them all.
        letters = ["The next day:", "The page is here."]
        tree = page(["small", "medium", "large", "small", "large", "small", "large", "large"])
        for kid in tree["bands"][0]:
            kid["letters"] = letters
        frames = choose_frames(tree)
        self.assertIsNone(undrawn(frames, "r", letters), frames["nodes"]["r"])

    def test_sixteen_grouped_cuts_get_a_drawable_frame_and_a_warning_when_none_steps_every_grade(self):
        # Four groups of four lettered cuts: every frame the grammar writes that steps every grade leaves some cut
        # too small to draw, so the chooser keeps the best nested split, which draws them all, and says so.
        letters = ["The next day:", "The page is here."]
        grades = [GRADES[int(g)] for g in "2111102021022002"]
        bands = [[{"id": f"k{i}", "grade": grades[i], "letters": letters} for i in range(j, j + 4)] for j in range(0, 16, 4)]
        frames = choose_frames({"id": "r", "bands": bands, "bandGrades": ["medium"] * 4})
        self.assertIsNone(undrawn(frames, "r", letters), frames["nodes"]["r"])
        self.assertTrue(any(w["id"] == "r" and "regrade" in w["note"] for w in frames["warnings"]), frames["warnings"])


class FeaturedBeatTest(unittest.TestCase):
    """`featuredBeat` through finish and the illustration layout, on the pipeline test's first route alone: its
    first station opens onto a nearly square stage."""

    def edition(self, featured, extra_beat):
        pipe = test_pipeline.PipelineTest("test_shared_station_keeps_one_home_and_finishes")
        pipe.setUp()
        self.addCleanup(pipe.doCleanups)
        pipe.draft["routes"] = pipe.draft["routes"][:1]
        del pipe.draft["events"]["verify-save"]
        pipe.prepare()
        pipe.write_parts()
        (pipe.out / "script.parts" / "verification.json").unlink()
        for part in (pipe.out / "script.parts").glob("*.json"):
            doc = json.loads(part.read_text(encoding="utf-8"))
            for event in doc["events"].values():
                if extra_beat:
                    event["beats"].append({"kind": "pic", "pic": "A side view of the sheet at rest.",
                                           "facts": event["face"]["facts"]})
                event["featuredBeat"] = featured
            part.write_text(json.dumps(doc), encoding="utf-8")
        pipe.run_tool("manga.py", "finish", "--out", pipe.out)
        art = pipe.out / "illustration"
        pipe.run_tool("artwork.py", "prepare", "--edition", pipe.out, "--out", art)
        return json.loads((art / "frames.json").read_text(encoding="utf-8"))["nodes"]

    def test_the_featured_scene_is_the_largest_of_its_event(self):
        for featured, extra_beat in ((1, False), (2, False), (2, True), (3, True)):
            with self.subTest(featured=featured, scenes=2 + extra_beat):
                nodes = self.edition(featured, extra_beat)
                events = [row for key, row in nodes.items() if key.startswith("cut:event:") and "/" not in key and row["kids"]]
                self.assertTrue(events)
                for row in events:
                    grades = [nodes[kid]["grade"] for kid in row["kids"]]
                    areas = [nodes[kid]["box"][2] * nodes[kid]["box"][3] for kid in row["kids"]]
                    self.assertEqual(grades[featured - 1], "large")
                    self.assertEqual(unstepped(grades, areas), [], (row["frame"], grades, areas))


if __name__ == "__main__":
    unittest.main()

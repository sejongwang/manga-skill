"""What a writer sees: one drawing style on every sheet, covers that explain, and dialogue where it explains."""

import re
import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import test_pipeline
from test_pipeline import picture, read, write

sys.path.insert(0, str(test_pipeline.SKILL / "scripts"))
from lettering import COVER_CAP_MIN, scaled  # noqa: E402

TOPICS = ("sync", "search", "themes", "backup")
CROWDED = re.compile(r"(cut:route:\S+) holds about (\d+) caption code points, fewer than the 30")


def crowd(draft):
    """Add four two-stop routes to the example draft, six routes in all and no chapters."""
    for number, name in enumerate(TOPICS):
        bug, fix = f"{name}-bug", f"{name}-fix"
        day = 10 + 2 * number
        draft["events"][bug] = {"title": f"Lost {name} edit", "label": "Bug", "time": f"2026-06-{day}T12:00:00Z",
                                "summary": f"The {name} step dropped a note's last edit.", "evidence": [f"{name}-report"]}
        draft["events"][fix] = {"title": f"Kept {name} edit", "label": "Fix", "time": f"2026-06-{day + 1}T12:00:00Z",
                                "summary": f"The {name} step keeps the edit.", "evidence": [f"{name}-check"]}
        draft["routes"].append({"id": name, "title": f"{name.title()} edits", "stops": [bug, fix],
                                "question": f"Why did the {name} step lose edits, and what keeps them now?",
                                "legs": [{"from": bug, "to": fix, "kind": "fixes", "evidence": [f"{name}-check"]}]})
        draft["sources"][f"{name}-report"] = {"kind": "issue", "label": "Report", "locator": f"issues/{20 + number}",
                                              "excerpt": f"The {name} step dropped my last edit."}
        draft["sources"][f"{name}-check"] = {"kind": "test", "label": "Check", "locator": f"checks/{20 + number}",
                                             "excerpt": f"The {name} step kept the edit."}


def crowd_parts(out):
    stage = {"props": [{"id": "page", "name": "Note", "look": "A rectangle with three lines.",
                        "states": {"lost": "Two lines.", "kept": "Three lines."}}], "cast": []}
    for name in TOPICS:
        bug, fix = f"{name}-bug", f"{name}-fix"
        write(out / "script.parts" / f"{name}.json", {"stages": {name: stage}, "events": {
            bug: picture("A note loses its last line.", "Three lines to two.", "The last line is gone.",
                         f"event:{bug}", "before-after"),
            fix: picture("The note keeps all three lines.", "Two lines to three.", "All three lines remain.",
                         f"event:{fix}", "comparison"),
        }})


class StoryFixesTest(unittest.TestCase):
    def setUp(self):
        self.pipe = test_pipeline.PipelineTest("test_shared_station_keeps_one_home_and_finishes")
        self.pipe.setUp()
        self.addCleanup(self.pipe.doCleanups)
        self.out, self.run = self.pipe.out, self.pipe.run_tool

    def finish(self, status=0):
        return self.run("manga.py", "finish", "--out", self.out, status=status)

    def set_cover(self, **fields):
        path = self.out / "script.parts" / "export.json"
        part = read(path)
        part["covers"]["cut:route:export"].update(fields)
        write(path, part)

    def test_every_sheet_prompt_forbids_shading_and_names_one_house_style(self):
        self.pipe.prepare()
        self.pipe.write_parts()
        self.finish()
        art = self.out / "illustration"
        self.run("artwork.py", "prepare", "--edition", self.out, "--out", art)
        jobs = read(art / "image-jobs.json")["jobs"]
        self.assertGreater(len(jobs), 1)
        for job in jobs:
            prompt = (art / job["prompt"]).read_text(encoding="utf-8")
            self.assertIn("One house style on every sheet of this comic", prompt)
            self.assertIn("No hatching, cross-hatching, stippling, engraving or woodcut lines", prompt)
            self.assertNotIn("slightly irregular", prompt)

    def test_cover_caption_must_be_a_sentence_and_not_the_heading(self):
        self.pipe.prepare()
        self.pipe.write_parts()
        self.assertIn("PASS cover-room", self.finish())  # no cap: the cover shows the route question

        self.set_cover(cap="Protecting exports.")
        result = self.finish(status=1)
        self.assertIn("covers.cut:route:export.cap: repeats the heading 'Protecting exports'", result)
        self.assertIn("delete cap to show the route question", result)

        self.set_cover(cap="Exports stay whole.")
        result = self.finish(status=1)
        self.assertIn("covers.cut:route:export.cap: 19 code points, under 20", result)
        self.assertIn("a cover caption is a sentence, not a label", result)

        self.set_cover(cap="Closing the editor mid-export left half a file behind. What stopped it?")
        self.finish()
        guide = (test_pipeline.SKILL / "references" / "script.md").read_text(encoding="utf-8")
        self.assertIn(f"at least {COVER_CAP_MIN} code points ({scaled(COVER_CAP_MIN, 'ko')} in Korean)", guide)

    def test_a_crowded_first_page_warns_at_prepare_and_fails_finish_until_chapters_make_room(self):
        crowd(self.pipe.draft)
        warned = CROWDED.findall(self.pipe.prepare())
        self.assertTrue(warned)
        self.assertTrue(all(int(room) < 30 for _, room in warned))
        self.assertIn("its page is too crowded for this cover", self.pipe.prepare())

        self.pipe.write_parts()
        crowd_parts(self.out)
        result = self.finish(status=1)
        self.assertIn("FAIL cover-room", result)
        self.assertTrue(CROWDED.findall(result))
        self.assertIn("Bring sibling cover grades closer together, or group the routes into chapters", result)
        self.assertFalse((self.out / "script.json").exists())

        editorial = self.pipe.root / "editorial.json"
        write(editorial, {"schema": "manga/metro-placement-editorial/v1", "chapters": [
            {"id": "files", "routes": ["export", "verification"]}, {"id": "edits", "routes": ["sync", "search"]},
            {"id": "app", "routes": ["themes", "backup"]}]})
        self.assertNotIn("too crowded", self.pipe.prepare("--editorial", editorial))

    def test_prepare_still_writes_briefs_when_no_layout_can_be_tried_yet(self):
        write(self.pipe.draft_path, self.pipe.draft)
        command = [sys.executable, str(test_pipeline.SKILL / "scripts" / "manga.py"), "prepare",
                   "--draft", str(self.pipe.draft_path), "--out", str(self.out)]
        result = subprocess.run(command, cwd=self.pipe.root, capture_output=True, text=True, env={"PATH": ""})
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("Ready for writing", result.stdout)
        self.assertTrue(list((self.out / "briefs").glob("*.md")))

    def test_finish_suggests_dialogue_until_one_cut_explains_through_an_exchange(self):
        self.pipe.prepare()
        self.pipe.write_parts()
        result = self.finish()
        self.assertIn("WARN dialogue", result)
        self.assertIn('no cut uses dialogue. Where a newcomer\'s question and a short answer', result)
        self.assertIn('write that cut as kind "talk" with dramatized: true', result)

        path = self.out / "script.parts" / "export.json"
        part = read(path)
        part["stages"]["export"]["cast"] = [{"id": "A", "look": "Round bare head."},
                                            {"id": "B", "look": "Round bare head and a lanyard."}]
        cites = ["event:partial-file"]
        part["events"]["partial-file"]["beats"][1] = {
            "kind": "talk", "pic": "A holds a half page up to B beside the editor.", "dramatized": True, "facts": cites,
            "visual": {"kind": "dialogue", "props": ["page"], "accent": "The torn edge.",
                       "readWithoutCaption": "Only half of the held page is there."},
            "lines": [{"who": "A", "say": "Why is half my export missing?", "facts": cites},
                      {"who": "B", "say": "The editor closed before the write finished.", "facts": cites}]}
        write(path, part)
        result = self.finish()
        self.assertIn("PASS dialogue", result)
        self.assertNotIn("no cut uses dialogue", result)


if __name__ == "__main__":
    unittest.main()

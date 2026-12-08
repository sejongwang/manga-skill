"""What a writer sees: one drawing style on every sheet, covers that explain, and dialogue where it explains."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import test_pipeline
from test_pipeline import read


class StoryFixesTest(unittest.TestCase):
    def setUp(self):
        self.pipe = test_pipeline.PipelineTest("test_shared_station_keeps_one_home_and_finishes")
        self.pipe.setUp()
        self.addCleanup(self.pipe.doCleanups)
        self.out, self.run = self.pipe.out, self.pipe.run_tool

    def test_every_sheet_prompt_forbids_shading_and_names_one_house_style(self):
        self.pipe.prepare()
        self.pipe.write_parts()
        self.run("manga.py", "finish", "--out", self.out)
        art = self.out / "illustration"
        self.run("artwork.py", "prepare", "--edition", self.out, "--out", art)
        jobs = read(art / "image-jobs.json")["jobs"]
        self.assertGreater(len(jobs), 1)
        for job in jobs:
            prompt = (art / job["prompt"]).read_text(encoding="utf-8")
            self.assertIn("One house style on every sheet of this comic", prompt)
            self.assertIn("No hatching, cross-hatching, stippling, engraving or woodcut lines", prompt)
            self.assertNotIn("slightly irregular", prompt)


if __name__ == "__main__":
    unittest.main()

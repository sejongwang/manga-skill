"""The fingerprint store keeps what each finished script draws, so artwork recorded only by a script's file hash
still finds it after planning replaces the script, its plan or its metro."""

import shutil
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import test_lettering
from test_pipeline import read, write


class ScriptFingerprintsTest(unittest.TestCase):
    def test_prepare_regenerates_a_missing_plan_or_metro(self):
        ed = test_lettering.Edition(self)
        ed.script("en")
        for name in ("placement-plan.json", "development-metro.json"):
            with self.subTest(missing=name):
                edition = shutil.copytree(ed.out, ed.pipe.root / f"without-{name}")
                (edition / name).unlink()
                ed.run("manga.py", "prepare", "--draft", ed.pipe.draft_path, "--out", edition)
                self.assertTrue((edition / name).is_file())


if __name__ == "__main__":
    unittest.main()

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

    def test_artwork_named_by_its_script_file_survives_planning_outputs_replaced_before_finish(self):
        ed = test_lettering.Edition(self)
        ed.script("en")
        art = ed.illustrate()
        # A run from before visual fingerprints names only the script file it was drawn from.
        for name in ("art/manifest.json", "image-jobs.json", "frames.json"):
            doc = read(art / name)
            doc.pop("visualScriptSha256", None)
            doc.pop("layoutFingerprint", None)
            write(art / name, doc)
        # A separate planning pass over coverage prose supplies the replacement plan, metro and scaffold.
        ed.pipe.draft["coverage"]["examined"] = "Reviewed the same source records again."
        elsewhere = ed.pipe.root / "replacements"
        draft = ed.pipe.root / "edited-draft.json"
        write(draft, ed.pipe.draft)
        ed.run("manga.py", "prepare", "--draft", draft, "--out", elsewhere)
        for name in ("placement-plan.json", "development-metro.json", "script.scaffold.json"):
            shutil.copy2(elsewhere / name, ed.out / name)
        ed.run("manga.py", "finish", "--out", ed.out)
        ed.run("build_reader.py", "--edition", ed.out, "--require-art")


if __name__ == "__main__":
    unittest.main()

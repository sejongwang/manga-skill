"""Editions written before this branch keep working, and the docs' instructions match what the code accepts."""

import json
import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import test_lettering
from test_pipeline import read, write


def reader_images(out):
    html = (out / "reader" / "index.html").read_text(encoding="utf-8")
    return json.loads(re.search(r"window.COMIC_DATA = (.+);</script>", html).group(1))["images"]


class LegacyArtworkTest(unittest.TestCase):
    """An illustration manifest from before visual fingerprints names only the script file's hash."""

    def legacy_edition(self):
        ed = test_lettering.Edition(self)
        ed.script("en")
        art = ed.illustrate()
        for name in ("art/manifest.json", "image-jobs.json"):
            doc = read(art / name)
            doc.pop("visualScriptSha256", None)
            write(art / name, doc)
        return ed

    def rebuild(self, ed, edit_parts=None):
        """Prepare again with a metro change no picture depends on, then finish."""
        ed.pipe.draft["coverage"]["examined"] = "Every commit in the range was read again."
        ed.pipe.prepare("--lang", "en")
        if edit_parts:
            path = ed.out / "script.parts" / "export.json"
            doc = read(path)
            edit_parts(doc)
            write(path, doc)
        ed.run("manga.py", "finish", "--out", ed.out)

    def test_unchanged_pictures_keep_their_artwork(self):
        ed = self.legacy_edition()
        self.rebuild(ed)
        ed.run("build_reader.py", "--edition", ed.out, "--require-art")
        self.assertTrue(reader_images(ed.out))

    def test_changed_picture_is_still_refused(self):
        ed = self.legacy_edition()
        self.rebuild(ed, lambda doc: doc["events"]["safe-write"]["face"].update(pic="An empty desk."))
        err = ed.run("build_reader.py", "--edition", ed.out, "--require-art", status=2)
        self.assertIn("different script", err)


if __name__ == "__main__":
    unittest.main()

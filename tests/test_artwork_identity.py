"""Artwork belongs to the script whose visual fingerprint its illustration run recorded, and to no other."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import test_lettering
from test_pipeline import read, write


def edition(case):
    ed = test_lettering.Edition(case)
    ed.pipe.prepare()
    ed.pipe.write_parts()
    ed.run("manga.py", "finish", "--out", ed.out)
    return ed


def set_face(ed, **fields):
    """Change the safe-write face in the route fragment and finish; return the fields it replaced."""
    path = ed.out / "script.parts" / "export.json"
    parts = read(path)
    face = parts["events"]["safe-write"]["face"]
    old = {key: face.get(key) for key in fields}
    face.update(fields)
    write(path, parts)
    ed.run("manga.py", "finish", "--out", ed.out)
    return old


class ArtworkIdentityTest(unittest.TestCase):
    def test_a_folder_holding_one_run_refuses_a_visually_changed_script_after_a_preview(self):
        ed = edition(self)
        art = ed.out / "illustration"
        ed.run("artwork.py", "prepare", "--edition", ed.out, "--out", art)
        set_face(ed, pic="A box of oranges rests on the scales.")
        ed.run("build_reader.py", "--edition", ed.out)
        error = ed.run("artwork.py", "prepare", "--edition", ed.out, "--out", art, status=2)
        self.assertIn("different illustration run", error)

    def test_the_reader_refuses_artwork_of_another_visual_script_whatever_its_script_hash(self):
        ed = edition(self)
        ed.illustrate()
        sha_a = read(ed.out / "illustration" / "art" / "manifest.json")["scriptSha256"]
        run_a = (ed.out / "illustration").rename(ed.out / "illustration-a")
        old = set_face(ed, pic="A box of oranges rests on the scales.")
        art_b = ed.illustrate()
        manifest = read(art_b / "art" / "manifest.json")
        manifest["scriptSha256"] = sha_a
        write(art_b / "art" / "manifest.json", manifest)
        set_face(ed, **old)
        error = ed.run("build_reader.py", "--edition", ed.out, "--require-art", status=2)
        self.assertIn("different script", error)
        ed.run("build_reader.py", "--edition", ed.out, "--art", run_a, "--require-art")


if __name__ == "__main__":
    unittest.main()

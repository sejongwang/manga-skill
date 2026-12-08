"""Editions written before this branch keep working, and the docs' instructions match what the code accepts."""

import json
import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / ".agents" / "skills" / "manga" / "scripts"))

import test_lettering
from test_pipeline import SKILL, PipelineTest, read, write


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


class GuideColourTest(unittest.TestCase):
    """references/illustration.md accepts a returned guide within 96 per channel of #FF0000."""

    def cut(self, colour):
        from PIL import Image, ImageDraw
        import cut_art
        box = [40, 40, 320, 320]
        sheet = {"sheet": "test", "node": "cut:root", "size": [400, 400], "registration": "red-frames/v1",
                 "lettering": "overlay", "cells": [{"node": "cut:a", "frame": box, "guide": box, "rect": box,
                                                    "output": box, "area": [60, 60, 280, 280], "picture": "a/face",
                                                    "kind": "pic", "speakers": []}]}
        image = Image.new("RGB", (400, 400), "white")
        draw = ImageDraw.Draw(image)
        draw.rectangle((40, 40, 359, 359), outline=colour, width=5)
        draw.ellipse((140, 140, 260, 260), outline="black", width=4)
        return cut_art.registered_cut(sheet, image)[1]

    def test_guide_within_the_documented_tolerance_registers(self):
        guide = (SKILL / "references" / "illustration.md").read_text(encoding="utf-8")
        self.assertIn("within 96 per channel of #FF0000", guide)
        self.assertIsNone(self.cut((170, 80, 80)))

    def test_guide_beyond_the_tolerance_is_a_colour_error(self):
        self.assertIn("per channel of #FF0000", self.cut((150, 40, 40)))


class CoverCaptionTest(unittest.TestCase):
    """A cover caption's length is counted on its words, not on padding."""

    def finish_with_caption(self, caption):
        pipe = PipelineTest("test_shared_station_keeps_one_home_and_finishes")
        pipe.setUp()
        self.addCleanup(pipe.doCleanups)
        pipe.prepare()
        pipe.write_parts()
        path = pipe.out / "script.parts" / "export.json"
        doc = read(path)
        doc["covers"]["cut:route:export"]["cap"] = caption
        write(path, doc)
        return pipe.run_tool("manga.py", "finish", "--out", pipe.out, status=1)

    def test_padded_label_is_too_short(self):
        self.assertIn("2 code points, under 20", self.finish_with_caption("UI" + " " * 18))

    def test_blank_caption_is_rejected(self):
        self.assertIn("0 code points, under 20", self.finish_with_caption(" " * 20))


if __name__ == "__main__":
    unittest.main()

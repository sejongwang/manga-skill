"""Editions written before this branch keep working, and the docs' instructions match what the code accepts."""

import json
import os
import re
import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / ".agents" / "skills" / "manga" / "scripts"))

import test_lettering
import test_pipeline
from test_pipeline import SKILL, read, write


def reader_images(out):
    html = (out / "reader" / "index.html").read_text(encoding="utf-8")
    return json.loads(re.search(r"window.COMIC_DATA = (.+);</script>", html).group(1))["images"]


class LegacyArtworkTest(unittest.TestCase):
    """An illustration manifest from before visual fingerprints names only the script file's hash."""

    def legacy_edition(self, *flags, folder=None):
        """An edition illustrated the way origin/main records a run: the script file's hash, no fingerprints."""
        ed = test_lettering.Edition(self)
        ed.script("en")
        art = ed.illustrate(*flags)
        for name in ("art/manifest.json", "image-jobs.json", "frames.json"):
            doc = read(art / name)
            doc.pop("visualScriptSha256", None)
            doc.pop("layoutFingerprint", None)
            write(art / name, doc)
        if folder:
            art = art.rename(ed.pipe.root / folder)
        return ed, ("--art", art) if folder else ()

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

    def build(self, ed, art, status=0):
        return ed.run("build_reader.py", "--edition", ed.out, *art, "--require-art", status=status)

    def test_unchanged_pictures_keep_their_artwork(self):
        for flags, folder in (((), None), (("--lettering", "integrated"), None), ((), "custom-illustration")):
            with self.subTest(flags=flags, folder=folder):
                ed, art = self.legacy_edition(*flags, folder=folder)
                self.rebuild(ed)
                self.build(ed, art)
                self.assertTrue(reader_images(ed.out))

    def test_changed_picture_is_still_refused(self):
        for flags, folder in (((), None), (("--lettering", "integrated"), None), ((), "custom-illustration")):
            with self.subTest(flags=flags, folder=folder):
                ed, art = self.legacy_edition(*flags, folder=folder)
                self.rebuild(ed, lambda doc: doc["events"]["safe-write"]["face"].update(pic="An empty desk."))
                self.assertIn("different script", self.build(ed, art, status=2))

    def test_changed_words_are_refused_only_where_they_are_drawn(self):
        for flags, status in (((), 0), (("--lettering", "integrated"), 2)):
            with self.subTest(flags=flags):
                ed, art = self.legacy_edition(*flags)
                self.rebuild(ed, lambda doc: doc["events"]["safe-write"]["face"].update(cap="The tray kept a page."))
                self.build(ed, art, status=status)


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
        pipe = test_pipeline.PipelineTest("test_shared_station_keeps_one_home_and_finishes")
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


class WithoutNodeTest(unittest.TestCase):
    """Only the cover-room check needs Node.js; prepare and finish say when they skip it."""

    def run_without_node(self, pipe, *args):
        empty = pipe.root / "no-node"
        empty.mkdir(exist_ok=True)
        command = [sys.executable, str(SKILL / "scripts" / "manga.py"), *map(str, args)]
        return subprocess.run(command, cwd=pipe.root, capture_output=True, text=True,
                              env=dict(os.environ, PATH=str(empty)))

    def test_prepare_and_finish_skip_only_the_cover_room_check(self):
        pipe = test_pipeline.PipelineTest("test_shared_station_keeps_one_home_and_finishes")
        pipe.setUp()
        self.addCleanup(pipe.doCleanups)
        write(pipe.draft_path, pipe.draft)
        skipped = "SKIP cover-room: Node.js is missing"
        prepared = self.run_without_node(pipe, "prepare", "--draft", pipe.draft_path, "--out", pipe.out)
        self.assertEqual(prepared.returncode, 0, prepared.stdout + prepared.stderr)
        self.assertIn(skipped, prepared.stdout)
        pipe.write_parts()
        finished = self.run_without_node(pipe, "finish", "--out", pipe.out)
        self.assertEqual(finished.returncode, 0, finished.stdout + finished.stderr)
        cover_room = [line for line in finished.stdout.splitlines() if "cover-room" in line]
        self.assertEqual(len(cover_room), 1)
        self.assertTrue(cover_room[0].startswith(skipped), cover_room)
        self.assertTrue((pipe.out / "script.json").is_file())


class DocsMatchCodeTest(unittest.TestCase):
    """What SKILL.md and references/script.md tell writers to do is what finish accepts."""

    def schema_places(self):
        schema = read(SKILL / "assets" / "script.schema.json")
        event = schema["properties"]["events"]["additionalProperties"]["properties"]
        return {"events": event, "faces": event["face"]["oneOf"][1]["properties"],
                "beats": schema["definitions"]["beat"]["properties"],
                "covers": schema["definitions"]["cover"]["properties"]}

    def test_pass_one_names_only_places_that_take_each_field(self):
        skill = (SKILL / "SKILL.md").read_text(encoding="utf-8")
        places = self.schema_places()
        for field in ("emphasisType", "preferShape"):
            named = re.search(rf"`{field}` \([^)]*\) on ([a-z, ]+?)(?:,| so)", skill)
            self.assertIsNotNone(named, f"Pass 1 does not say where {field} goes")
            for place in re.split(r", | and ", named[1]):
                self.assertIn(field, places[place], f"SKILL.md puts {field} on {place}")
                if field == "emphasisType":
                    self.assertIn("grade", places[place], f"SKILL.md puts grade on {place}")

    def test_documented_question_places_reach_the_reader(self):
        guide = (SKILL / "references" / "script.md").read_text(encoding="utf-8")
        self.assertIn("`questions` entry in `metro-draft.json`", guide)
        self.assertIn("`question` on its cover", guide)
        pipe = test_pipeline.PipelineTest("test_shared_station_keeps_one_home_and_finishes")
        pipe.setUp()
        self.addCleanup(pipe.doCleanups)
        pipe.draft["questions"] = [{"cut": "cut:event:partial-file", "question": "Why did the export lose the file?"}]
        pipe.prepare()
        pipe.write_parts()
        path = pipe.out / "script.parts" / "export.json"
        doc = read(path)
        doc["covers"]["cut:route:export"]["question"] = "How does an export keep the old file?"
        write(path, doc)
        pipe.run_tool("manga.py", "finish", "--out", pipe.out)
        pipe.run_tool("build_reader.py", "--edition", pipe.out)
        html = (pipe.out / "reader" / "index.html").read_text(encoding="utf-8")
        self.assertIn("Why did the export lose the file?", html)
        self.assertIn("How does an export keep the old file?", html)


if __name__ == "__main__":
    unittest.main()

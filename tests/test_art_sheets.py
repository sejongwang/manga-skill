"""Exercise the restored illustration contract on a fixed sheet."""

import sys
import tempfile
import unittest
from pathlib import Path
from PIL import Image, ImageDraw

SKILL = Path(__file__).resolve().parents[1] / ".agents" / "skills" / "manga"
sys.path.insert(0, str(SKILL / "scripts"))

from art_sheets import EDIT_SIZE, draw_sheet, sheet_geometry
from cut_art import cut, panel_canvas


class ArtSheetTest(unittest.TestCase):
    def test_restores_the_stage_and_boundaries_without_sending_code_lettering(self):
        frames = {"nodes": {
            "route": {"box": [0, 0, 500, 300], "kids": ["a", "b"], "gap": 10},
            "a": {"box": [0, 0, 245, 300]},
            "b": {"box": [255, 0, 245, 300]},
        }}
        picture = {
            "id": "report",
            "route": "mac",
            "kind": "talk",
            "direction": "One figure holds the same notebook.",
            "speakers": ["B", "A"],
            "avoid": ["No repair has been confirmed."],
            "marks": [{"text": "Private marker", "x": 0.18, "y": 0.83}],
            "visual": {
                "kind": "dialogue",
                "props": ["arm"],
                "accent": "the lowered arm",
                "readWithoutCaption": "The arm is horizontal.",
            },
        }
        by_id = {"a": {"letters": ["Private dialogue"], "picture": picture},
                 "b": {"letters": ["Private caption"], "picture": None}}
        stages = {"mac": {
            "props": [{"id": "arm", "name": "Barrier arm", "look": "A thin striped bar.",
                       "states": {"blocked": "Horizontal.", "clear": "Raised."}}],
            "cast": [{"id": "A", "look": "Round bare head."}, {"id": "B", "look": "Ponytail."}],
        }}
        with tempfile.TemporaryDirectory() as tmp:
            reference = Path(tmp) / "sheet.png"
            sheet, prompt = draw_sheet("intro", "route", frames, by_id, {"a"}, stages, reference, integrated=False)
            self.assertTrue(reference.is_file())
        size, outer = sheet_geometry(frames, "route")
        self.assertEqual(sheet["size"], size)
        self.assertEqual(size, EDIT_SIZE)
        expected_outer = (outer["a"][0], outer["a"][1],
                          outer["a"][2] - outer["a"][0], outer["a"][3] - outer["a"][1])
        self.assertIn(f"Cell {tuple(sheet['cells'][0]['guide'])}: picture 1", prompt)
        self.assertEqual(sheet["cells"][0]["frame"], list(expected_outer))
        self.assertGreater(sheet["cells"][0]["guide"][1], expected_outer[1])
        self.assertEqual(sheet["cells"][0]["speakers"], ["A", "B"])
        self.assertIsNone(sheet["cells"][1]["picture"])
        for section in ("[Drawing style]", "[Dialogue cells]", "[Stage]", "[Lettering]", "[Do not assert]"):
            self.assertIn(section, prompt)
        self.assertIn("blocked: Horizontal.", prompt)
        self.assertIn("The single orange accent goes on the lowered arm.", prompt)
        self.assertIn("No repair has been confirmed.", prompt)
        self.assertNotIn("Private dialogue", prompt)
        self.assertNotIn("Private caption", prompt)
        self.assertIn('Object labels or timeline lettering: "Private marker".', prompt)
        self.assertIn("The compositor draws all page titles, panel borders, text-only panels, date tags, captions, dialogue and speech leaders.", prompt)
        self.assertIn("18% across / 83% down", prompt)

        by_id["a"].update(tag="4/27", caption="Then.", dialogue=[{"who": "B", "say": "안 켜져."}])
        with tempfile.TemporaryDirectory() as tmp:
            integrated, order = draw_sheet("intro", "route", frames, by_id, {"a"}, stages, Path(tmp) / "sheet.png")
        self.assertEqual(integrated["lettering"], "integrated")
        self.assertEqual(integrated["cells"][0]["output"], list(expected_outer))
        self.assertEqual(integrated["cells"][0]["frame"], sheet["cells"][0]["frame"])
        self.assertIn('Figure B says "안 켜져."', order)
        self.assertIn('Caption: "Then."', order)
        self.assertIn('Object labels or timeline lettering: "Private marker".', order)
        self.assertIn("connect it to the speaker with a single thin black line", order)
        self.assertNotIn("Draw zero glyphs.", order)

    def test_clean_art_has_a_full_target_canvas_when_used_in_a_tall_cut(self):
        image = Image.new("RGB", (160, 100), (247, 246, 245))
        pen = ImageDraw.Draw(image)
        pen.rectangle((2, 2, 157, 97), outline="black", width=8)
        pen.rectangle((52, 32, 107, 67), outline="black", width=3)
        sheet = {"sheet": "story", "lettering": "integrated", "cells": [
            {"rect": [5, 5, 150, 90], "area": [5, 5, 150, 90], "picture": "face", "kind": "pic"},
        ]}
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "returned.png"
            image.save(source)
            result, error = cut(sheet, source)
        self.assertIsNone(error)
        picture, _ = result["face"]
        for xy in [(0, 0), (0, 30), (30, 0), (picture.width - 1, 30), (30, picture.height - 1)]:
            self.assertEqual(picture.getpixel(xy), (255, 255, 255))
        canvas, anchors = panel_canvas(picture, (74, 146), [(.5, .5)])
        self.assertEqual(canvas.size, (74, 146))
        self.assertEqual(canvas.getpixel((37, 20)), (255, 255, 255))
        self.assertAlmostEqual(anchors[0][0], .5, delta=.01)
        self.assertAlmostEqual(anchors[0][1], .5, delta=.01)

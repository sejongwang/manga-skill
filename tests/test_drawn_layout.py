"""Art fixes the layout it was drawn on. After `artwork.py prepare`, an edit that leaves the visual script unchanged
(captions, dialogue words, cited facts) keeps every cut where its art was drawn, keeps the illustration run's
pictures, and leaves the illustration folder usable; only the words in the reader change."""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / ".agents" / "skills" / "manga" / "scripts"
sys.path.insert(0, str(SCRIPTS))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from artwork import edition_tree, visual_script_sha  # noqa: E402
import test_lettering  # noqa: E402


def run(script, *args, status=0):
    result = subprocess.run([sys.executable, str(SCRIPTS / script), *map(str, args)], capture_output=True, text=True)
    if status is not None and result.returncode != status:
        raise AssertionError(f"{script} exited {result.returncode}:\n{result.stdout}{result.stderr}")
    return result


def illustrate(edition, scratch):
    """Prepare the sheets and ingest a plain drawing into every picture area."""
    art = edition / "illustration"
    run("artwork.py", "prepare", "--edition", edition, "--out", art)
    for job in json.loads((art / "image-jobs.json").read_text(encoding="utf-8"))["jobs"]:
        layout = json.loads((art / job["layout"]).read_text(encoding="utf-8"))
        with Image.open(art / job["reference"]) as ref:
            page = ref.convert("RGB")
        draw = ImageDraw.Draw(page)
        for idx, cell in enumerate(layout["cells"]):
            if "area" in cell:
                x, y, w, h = cell["area"]
                draw.rectangle((x, y, x + w - 1, y + h - 1), fill="white")
                draw.rectangle((x + w * .12, y + h * .15, x + w * .88, y + h * .85), outline="black", width=6)
                if idx % 2:
                    draw.line((x + w * .15, y + h * .15, x + w * .85, y + h * .85), fill="black", width=6)
        raw = scratch / f"{job['id']}.png"
        page.save(raw)
        run("artwork.py", "ingest", "--out", art, "--job", job["id"], "--image", raw)
    return art


def geometry(frames):
    return {key: {field: row.get(field) for field in ("box", "stageBox", "stage", "frame", "kids", "grade")}
            for key, row in frames["nodes"].items()}


class DrawnLayoutTest(unittest.TestCase):
    def assert_layout_kept(self, edition, before, edit):
        """Apply `edit`, finish and rebuild as the illustration guide says, and check the drawn layout held."""
        art = edition / "illustration"
        script_before = json.loads((edition / "script.json").read_text(encoding="utf-8"))
        edit()
        run("manga.py", "finish", "--out", edition)
        script_after = json.loads((edition / "script.json").read_text(encoding="utf-8"))
        self.assertNotEqual(script_after, script_before)
        def fingerprint(script):
            return visual_script_sha(edition_tree(edition, script), script["stages"])
        self.assertEqual(fingerprint(script_after), fingerprint(script_before))
        for flags in ((), ("--rebuild-frames",)):
            with self.subTest(build=flags):
                run("build_reader.py", "--edition", edition, "--require-art", *flags)
                after = json.loads((art / "frames.json").read_text(encoding="utf-8"))
                self.assertEqual(geometry(after), geometry(before))
                self.assertEqual(after.get("pictures"), before["pictures"])
        prepared = run("artwork.py", "prepare", "--edition", edition, "--out", art, status=None)
        self.assertEqual(prepared.returncode, 0, prepared.stdout + prepared.stderr)
        self.assertEqual(geometry(json.loads((art / "frames.json").read_text(encoding="utf-8"))), geometry(before))
        run("build_reader.py", "--edition", edition, "--require-art", "--rebuild-frames")
        run("check_invariants.py", "--edition", edition)
        return (edition / "reader" / "index.html").read_text(encoding="utf-8")

    def test_a_longer_caption_on_a_wide_cut_keeps_the_route_frame(self):
        # The longer caption lowers the wide cut's art aspect under its lettering, so a fresh layout would
        # turn the route's three stacked rows into a grid and drop the illustration run's pictures.
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            edition = td / "ed"
            draft = {
                "repository": "demo/app", "mode": "history",
                "sources": {f"s{i}": {"kind": "note", "label": f"S{i}", "locator": f"doc/{i}", "excerpt": f"Step {i}"}
                            for i in (1, 2, 3)},
                "events": {f"e{i}": {"title": f"Step {i}", "summary": f"Step {i} summary.", "evidence": [f"s{i}"],
                                     "time": f"2026-01-0{i}T00:00:00Z"} for i in (1, 2, 3)},
                "routes": [{"id": "main", "title": "Main Flow", "question": "How did the main flow evolve?",
                            "stops": ["e1", "e2", "e3"],
                            "legs": [{"from": "e1", "to": "e2", "kind": "followup", "evidence": ["s2"]},
                                     {"from": "e2", "to": "e3", "kind": "fixes", "evidence": ["s3"]}]}],
            }
            (td / "draft.json").write_text(json.dumps(draft), encoding="utf-8")
            run("manga.py", "prepare", "--draft", td / "draft.json", "--out", edition)
            part = {
                "stages": {"main": {
                    "props": [{"id": "box", "name": "Box", "look": "Plain square box.",
                               "states": {"a": "Closed.", "b": "Open."}}],
                    "cast": [{"id": "A", "look": "Round bare head."}]}},
                "covers": {"cut:route:main": {"route": "main", "pic": "Overview of box.",
                                              "cap": "How did the main flow evolve over time?", "facts": ["event:e1"]}},
                "events": {
                    "e1": {"grade": "medium", "change": "Box starts closed.", "beats": [],
                           "face": {"pic": "Wide closed box.", "cap": "Short.", "labels": [], "preferShape": "wide",
                                    "facts": ["event:e1"]}},
                    "e2": {"grade": "medium", "change": "Box rattles.", "beats": [],
                           "face": {"pic": "Rattling box.", "cap": "Short.", "labels": [], "facts": ["event:e2"]}},
                    "e3": {"grade": "large", "change": "Box opens.",
                           "face": {"pic": "Open box.", "cap": "Short.", "labels": [], "facts": ["event:e3"]},
                           "beats": [
                               {"kind": "talk", "pic": "A asks about box.", "dramatized": True, "facts": ["event:e3"],
                                "lines": [{"who": "A", "say": "Why did it open?", "facts": ["event:e3"]}]},
                               {"kind": "pic", "pic": "Latch opens.", "cap": "The latch opened cleanly.",
                                "facts": ["event:e3"]}]},
                },
                "texts": {},
            }
            plan = json.loads((edition / "placement-plan.json").read_text(encoding="utf-8"))
            for nid, node in plan["nodes"].items():
                for text in node.get("texts", []):
                    if "needsText" in text and (text["slot"] != "body" or node["kind"] not in ("route", "chapter", "event")):
                        part["texts"][f"{nid}#{text['slot']}"] = {"text": "Demo", "facts": ["event:e1"]}
            part_path = edition / "script.parts" / "main.json"
            part_path.write_text(json.dumps(part), encoding="utf-8")
            run("manga.py", "finish", "--out", edition)
            art = illustrate(edition, td)
            run("build_reader.py", "--edition", edition, "--require-art")
            before = json.loads((art / "frames.json").read_text(encoding="utf-8"))
            self.assertTrue(before["pictures"])

            caption = "A much longer three-line explanation caption that describes the exact setup clearly."

            def edit():
                part["events"]["e1"]["face"]["cap"] = caption
                part_path.write_text(json.dumps(part), encoding="utf-8")

            html = self.assert_layout_kept(edition, before, edit)
            self.assertIn(caption, html)

    def tied_scenes(self):
        """A drawn edition whose partial-file station has two scenes of one grade, and a way to edit that event.
        The build promotes the scene citing more facts, so a fresh layout after a new citation would swap which scene
        is large under the drawn art."""
        edition = test_lettering.Edition(self)
        edition.pipe.prepare()
        edition.pipe.write_parts()
        out = edition.out

        def edit_parts(fn):
            for part in (out / "script.parts").glob("*.json"):
                doc = json.loads(part.read_text(encoding="utf-8"))
                if "partial-file" in doc["events"]:
                    fn(doc["events"]["partial-file"])
                    part.write_text(json.dumps(doc), encoding="utf-8")

        edit_parts(lambda event: event.pop("featuredBeat", None))
        run("manga.py", "finish", "--out", out)
        art = edition.illustrate()
        run("build_reader.py", "--edition", out, "--require-art", "--rebuild-frames")
        before = json.loads((art / "frames.json").read_text(encoding="utf-8"))
        self.assertTrue(before["pictures"])
        self.assertEqual([before["nodes"][f"cut:event:partial-file/beat{i}"]["grade"] for i in (0, 1)],
                         ["large", "medium"])
        return edition, before, edit_parts

    def test_citing_another_fact_keeps_which_scene_is_large(self):
        edition, before, edit_parts = self.tied_scenes()
        self.assert_layout_kept(edition.out, before, lambda: edit_parts(
            lambda event: event["beats"][1]["facts"].append("source:partial-report")))

    def test_a_citation_and_a_metro_coverage_edit_keep_which_scene_is_large(self):
        # Preparing again for the coverage prose records the new metro's hash in the plan.
        edition, before, edit_parts = self.tied_scenes()

        def edit():
            edit_parts(lambda event: event["beats"][1]["facts"].append("source:partial-report"))
            edition.pipe.draft["coverage"]["examined"] = "The patch note and test report were both reviewed."
            edition.pipe.prepare()

        self.assert_layout_kept(edition.out, before, edit)

    def test_writing_the_grade_of_a_promoted_scene_refuses_the_art_drawn_for_its_promotion(self):
        # The build promoted the first scene to large; the author now fixes it at medium, so the second scene takes
        # the focus and a fresh layout draws the first one smaller than its art.
        edition, _, edit_parts = self.tied_scenes()
        edit_parts(lambda event: event["beats"][0].update(grade="medium"))
        run("manga.py", "finish", "--out", edition.out)
        for flags in ((), ("--rebuild-frames",)):
            with self.subTest(build=flags):
                result = run("build_reader.py", "--edition", edition.out, "--require-art", *flags, status=2)
                self.assertIn("different script", result.stderr)

    def test_geometry_right_after_finish_reports_the_current_words_on_the_drawn_layout(self):
        edition = test_lettering.Edition(self)
        edition.script("en")
        path = edition.out / "script.parts" / "verification.json"
        doc = json.loads(path.read_text(encoding="utf-8"))
        doc["events"]["verify-save"]["featuredBeat"] = 1
        talk = doc["events"]["verify-save"]["beats"][1]
        lines = [dict(line) for line in talk["lines"]]
        for line in talk["lines"]:
            line["say"] = "Why?"
        path.write_text(json.dumps(doc), encoding="utf-8")
        run("manga.py", "finish", "--out", edition.out)
        art = edition.illustrate()
        node = "cut:event:verify-save/beat1"

        def capacity():
            run("artwork.py", "geometry", "--edition", edition.out, "--out", art)
            rows = json.loads((art / "panel-geometry.json").read_text(encoding="utf-8"))
            return next(row["estMaxChars"] for row in rows if row["node"] == node)

        short = capacity()
        talk["lines"] = lines
        path.write_text(json.dumps(doc), encoding="utf-8")
        run("manga.py", "finish", "--out", edition.out)
        after_finish = capacity()
        run("build_reader.py", "--edition", edition.out, "--require-art")
        after_build = capacity()
        self.assertLess(after_build, short, "the longer dialogue takes caption room")
        self.assertEqual(after_finish, after_build)


    def test_geometry_reports_the_art_rectangle_a_kept_sheet_was_drawn_for(self):
        edition = test_lettering.Edition(self)
        edition.script("en")
        path = edition.out / "script.parts" / "export.json"
        doc = json.loads(path.read_text(encoding="utf-8"))
        face = doc["events"]["safe-write"]["face"]
        caption, face["cap"] = face["cap"], "Both files fit."
        path.write_text(json.dumps(doc), encoding="utf-8")
        run("manga.py", "finish", "--out", edition.out)
        art = edition.illustrate()
        jobs = json.loads((art / "image-jobs.json").read_text(encoding="utf-8"))["jobs"]
        cells = [cell for job in jobs
                 for cell in json.loads((art / job["layout"]).read_text(encoding="utf-8"))["cells"]]
        drawn = next(cell for cell in cells if cell["picture"] == "safe-write/face")

        def row():
            run("artwork.py", "geometry", "--edition", edition.out, "--out", art)
            rows = json.loads((art / "panel-geometry.json").read_text(encoding="utf-8"))
            return next(row for row in rows if row["asset"] == "safe-write/face")

        short = row()
        face["cap"] = caption
        path.write_text(json.dumps(doc), encoding="utf-8")
        run("manga.py", "finish", "--out", edition.out)
        self.assertIn("Using existing image jobs", run("artwork.py", "prepare", "--edition", edition.out, "--out", art).stdout)
        long = row()
        self.assertEqual(long["band"], drawn["band"])
        self.assertEqual((long["aw"], long["ah"]), (short["aw"], short["ah"]))


if __name__ == "__main__":
    unittest.main()

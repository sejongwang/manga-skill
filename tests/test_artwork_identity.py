"""Artwork belongs to the script whose visual fingerprint its illustration run recorded, and to no other."""

import hashlib
import json
import shutil
import signal
import subprocess
import sys
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / ".agents" / "skills" / "manga" / "scripts"))

import art_sheets
import test_lettering
from artwork import inputs, visual_script_sha
from frame_tree import frame_tree, panel_entries, walk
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

    def test_an_integrated_cover_is_refused_after_the_route_question_it_letters_changes(self):
        # The export cover has no caption of its own, so it letters the route's question from the metro.
        ed = test_lettering.Edition(self)
        ed.script("en")
        art = ed.illustrate("--lettering", "integrated")
        question = ed.pipe.draft["routes"][0]["question"]
        cover = next(job for job in read(art / "image-jobs.json")["jobs"] if question in (art / job["prompt"]).read_text())
        ed.run("build_reader.py", "--edition", ed.out, "--require-art")
        ed.pipe.draft["routes"][0]["question"] = "Which export step preserves the complete file?"
        ed.pipe.prepare("--lang", "en")
        ed.run("manga.py", "finish", "--out", ed.out)
        error = ed.run("build_reader.py", "--edition", ed.out, "--require-art", "--rebuild-frames", status=2)
        self.assertIn("different script", error)
        self.assertTrue((art / cover["prompt"]).is_file())

    def test_a_run_for_one_route_outlives_an_edit_to_a_route_it_does_not_draw(self):
        ed = test_lettering.Edition(self)
        ed.script("en")
        flags = ("--route", "export", "--lettering", "integrated")
        art = ed.illustrate(*flags)
        build = ("build_reader.py", "--edition", ed.out, "--root", "cut:route:export", "--require-art")
        ed.run(*build)
        # The verification cover letters its route's question; this run draws no verification picture.
        ed.pipe.draft["routes"][1]["question"] = "What can the interrupt test verify about saving?"
        ed.pipe.prepare()
        ed.run("manga.py", "finish", "--out", ed.out)
        ed.run(*build)
        ed.run("artwork.py", "prepare", "--edition", ed.out, "--out", art, *flags)
        # The question of the route it draws still belongs to it.
        ed.pipe.draft["routes"][0]["question"] = "Which export step preserves the complete file?"
        ed.pipe.prepare()
        ed.run("manga.py", "finish", "--out", ed.out)
        self.assertIn("different script", ed.run(*build, status=2))

    def test_integrated_art_outlives_an_edit_to_words_no_sheet_letters(self):
        for legacy in (False, True):
            with self.subTest(legacy=legacy):
                ed = test_lettering.Edition(self)
                ed.script("en")
                art = ed.illustrate("--lettering", "integrated")
                if legacy:
                    # A run recorded before visual fingerprints names only the script file it was drawn from.
                    for name in ("art/manifest.json", "image-jobs.json", "frames.json"):
                        doc = read(art / name)
                        doc.pop("visualScriptSha256", None)
                        doc.pop("layoutFingerprint", None)
                        write(art / name, doc)
                prompts = {path.name: path.read_text() for path in art.glob("sheets/*.prompt.txt")}
                path = ed.out / "script.parts" / "export.json"
                parts = read(path)
                body = parts["texts"]["cut:root#body"]
                self.assertFalse(any(body["text"] in prompt for prompt in prompts.values()))
                body["text"] = "A safer export kept the old file intact."
                write(path, parts)
                ed.run("manga.py", "finish", "--out", ed.out)
                ed.run("build_reader.py", "--edition", ed.out, "--require-art")



    def test_a_run_recorded_in_an_older_fingerprint_format_is_judged_by_its_script_file(self):
        older = hashlib.sha256(b"a fingerprint computed the way an earlier release did").hexdigest()
        for lettering in ("overlay", "integrated"):
            ed = test_lettering.Edition(self)
            ed.script("en")
            art = ed.illustrate("--lettering", lettering)
            for name in ("art/manifest.json", "image-jobs.json", "frames.json"):
                doc = read(art / name)
                for record in (doc, doc.get("layoutFingerprint") or {}):
                    if "visualScriptSha256" in record:
                        record["visualScriptSha256"] = older
                write(art / name, doc)
            nodes = read(art / "frames.json")["nodes"]
            for external in (False, True):
                with self.subTest(lettering=lettering, external=external):
                    edition = shutil.copytree(ed.out, ed.pipe.root / f"{lettering}-{external}" / "edition")
                    folder, flags = edition / "illustration", []
                    if external:
                        folder = folder.rename(edition.parent / "separate-art")
                        flags = ["--art", folder]
                    ed.run("build_reader.py", "--edition", edition, *flags, "--require-art")
                    self.assertEqual(read(folder / "frames.json")["nodes"], nodes)
                    ed.run("artwork.py", "prepare", "--edition", edition, "--out", folder, "--lettering", lettering)
                    self.assertEqual(read(folder / "frames.json")["nodes"], nodes)
                    # The same run stops belonging once the script draws something else.
                    path = edition / "script.parts" / "export.json"
                    parts = read(path)
                    parts["events"]["safe-write"]["face"]["pic"] = "A box of oranges rests on the scales."
                    write(path, parts)
                    ed.run("manga.py", "finish", "--out", edition)
                    error = ed.run("build_reader.py", "--edition", edition, *flags, "--require-art", status=2)
                    self.assertIn("different script", error)

    def test_ingest_refuses_to_mix_lettering_modes_in_one_manifest(self):
        for legacy in (False, True):
            with self.subTest(legacy=legacy):
                ed = test_lettering.Edition(self)
                ed.script("en")
                archive = ed.illustrate().rename(ed.pipe.root / "archive")
                # An archive of published overlay crops whose job index is gone, prepared again for integrated
                # lettering. A manifest from before visual fingerprints names only its script file.
                (archive / "image-jobs.json").unlink()
                if legacy:
                    manifest = read(archive / "art" / "manifest.json")
                    del manifest["visualScriptSha256"]
                    write(archive / "art" / "manifest.json", manifest)
                manifest = read(archive / "art" / "manifest.json")
                fresh = ed.illustrate("--lettering", "integrated")
                picture = "cut:route:export/cover"
                raw = fresh / read(fresh / "art" / "manifest.json")["pictures"][picture]["original"]
                ed.run("artwork.py", "prepare", "--edition", ed.out, "--out", archive, "--lettering", "integrated")
                job = next(job["id"] for job in read(archive / "image-jobs.json")["jobs"]
                           if any(cell["picture"] == picture for cell in read(archive / job["layout"])["cells"]))
                error = ed.run("artwork.py", "ingest", "--out", archive, "--job", job, "--image", raw, status=2)
                self.assertIn("--lettering overlay", error)
                self.assertEqual(read(archive / "art" / "manifest.json"), manifest)

    @unittest.skipIf(sys.platform == "win32", "pauses a process with SIGSTOP")
    def test_a_prepare_waits_for_another_prepare_of_the_same_folder(self):
        ed = test_lettering.Edition(self)
        ed.script("en")
        other = ed.pipe.root / "edition-b"
        shutil.copytree(ed.out, other)
        path = other / "script.parts" / "export.json"
        parts = read(path)
        parts["covers"]["cut:route:export"]["pic"] = "A black triangular flag on an otherwise empty rail."
        write(path, parts)
        ed.run("manga.py", "finish", "--out", other)
        art = ed.pipe.root / "shared"
        scripts = Path(__file__).resolve().parents[1] / ".agents" / "skills" / "manga" / "scripts"
        first = subprocess.Popen([sys.executable, str(scripts / "artwork.py"), "prepare", "--edition", str(ed.out),
                                  "--out", str(art)], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        try:
            # Pause the first run between its first prompt and its job index, then start the second.
            deadline = time.monotonic() + 30
            while not any(prompt.stat().st_size for prompt in art.glob("sheets/*.prompt.txt")):
                self.assertTrue(first.poll() is None and time.monotonic() < deadline, "the first prepare finished")
                time.sleep(.0005)
            first.send_signal(signal.SIGSTOP)
            second = subprocess.Popen([sys.executable, str(scripts / "artwork.py"), "prepare", "--edition", str(other),
                                       "--out", str(art), "--parent", "cut:root"],
                                      stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
            try:
                second.wait(timeout=3)
            except subprocess.TimeoutExpired:
                pass
        finally:
            first.send_signal(signal.SIGCONT)
        out, err = first.communicate(timeout=60)
        self.assertEqual(first.returncode, 0, out + err)
        _, err = second.communicate(timeout=60)
        self.assertEqual(second.returncode, 2)
        self.assertIn("different illustration run", err)
        self.assertFalse(any("triangular flag" in prompt.read_text() for prompt in art.glob("sheets/*.prompt.txt")))


# Fields that fix where a cut sits in the tree, and so where its picture is drawn, without changing the prompts of a
# saved layout, and the keys that name a cut, its picture or its stage.
PLACEMENT = {"grade", "emphasisType", "preferShape", "featuredBeat", "id", "route"}


def leaves(value, path=()):
    if isinstance(value, dict):
        for key, item in value.items():
            yield from leaves(item, (*path, key))
    elif isinstance(value, list):
        for index, item in enumerate(value):
            yield from leaves(item, (*path, index))
    elif value is not None:
        yield path, value


def changed(value):
    if isinstance(value, bool):
        return not value
    if isinstance(value, (int, float)):
        return value + (1 if isinstance(value, int) else .01)
    return value[:-1] + ("Y" if value.endswith("X") else "X")


def put(doc, path, value):
    doc = json.loads(json.dumps(doc))
    target = doc
    for key in path[:-1]:
        target = target[key]
    target[path[-1]] = value
    return doc


class FingerprintFieldsTest(unittest.TestCase):
    """For every field of the script, and of the metro's routes and questions, the visual fingerprint for a lettering
    changes exactly when the sheets drawn for that lettering change, apart from the fields that place a cut, which it
    also covers."""

    def test_the_fingerprint_changes_exactly_when_a_sheet_does(self):
        ed = test_lettering.Edition(self)
        ed.script("en")
        path = ed.out / "script.parts" / "export.json"
        parts = read(path)
        face = parts["events"]["safe-write"]["face"]
        face.update(labels=["tray"], marks=[{"text": "v2", "x": .3, "y": .4}])
        write(path, parts)
        ed.run("manga.py", "finish", "--out", ed.out)
        art = ed.out / "illustration"
        ed.run("artwork.py", "prepare", "--edition", ed.out, "--out", art)
        script, plan, _ = inputs(ed.out)
        metro = read(ed.out / "development-metro.json")
        frames = read(art / "frames.json")
        scratch = ed.pipe.root / "sheet.png"

        def sheets(doc, metro_doc, lettering):
            tree = frame_tree(plan, doc, metro_doc)
            by_id = {node["id"]: node for node in walk(tree)}
            saved = dict(frames, panels=panel_entries(by_id, frames["nodes"]))
            groups = {}
            for node_id, node in by_id.items():
                parent = saved["nodes"].get(node_id, {}).get("parent")
                if node["picture"] and parent is not None:
                    groups.setdefault(parent, set()).add(node_id)
            # Overlay art is drawn around a band sized to the words the reader letters; ingest stores that band, so
            # the reader keeps it when the words change. Hold it fixed here.
            with patch.object(Image.Image, "save"), patch.object(art_sheets, "lettering_band", return_value=("top", .2)):
                return [art_sheets.draw_sheet("s", parent, saved, by_id, kids, doc["stages"], scratch,
                                              integrated=lettering == "integrated")
                        for parent, kids in sorted(groups.items())]

        def fingerprint(doc, metro_doc, lettering):
            return visual_script_sha(frame_tree(plan, doc, metro_doc), doc["stages"], lettering)

        letterings = ("overlay", "integrated")
        base = {lettering: sheets(script, metro, lettering) for lettering in letterings}
        self.assertIn("v2", json.dumps(base["overlay"]))
        self.assertIn(metro["routes"][0]["question"], json.dumps(base["integrated"]))
        self.assertTrue(script["events"]["verify-save"]["avoid"])
        edits = [(("script", *at), put(script, at, changed(value)), metro) for at, value in leaves(script)]
        routes = {"routes": metro["routes"], "questions": metro.get("questions", [])}
        edits += [(("metro", *at), script, put(metro, at, changed(value))) for at, value in leaves(routes)]
        checked = 0
        for at, doc, metro_doc in edits:
            try:
                fingerprinted = {lettering: fingerprint(doc, metro_doc, lettering) != fingerprint(script, metro, lettering)
                                 for lettering in letterings}
                drawn = {lettering: sheets(doc, metro_doc, lettering) != base[lettering] for lettering in letterings}
            except (KeyError, ValueError):
                continue  # the edit names a stage, cut or frame that does not exist
            checked += 1
            for lettering in letterings:
                with self.subTest(field=at, lettering=lettering):
                    if at[0] == "script" and at[-1] in PLACEMENT:
                        self.assertTrue(fingerprinted[lettering], "a field that places a cut is left out")
                    elif drawn[lettering]:
                        self.assertTrue(fingerprinted[lettering], "a field the sheet reads is left out of the fingerprint")
                    else:
                        self.assertFalse(fingerprinted[lettering], "a field no sheet reads is in the fingerprint")
        self.assertGreater(checked, len(edits) / 2)


if __name__ == "__main__":
    unittest.main()

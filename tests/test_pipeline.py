"""Exercise the packaged commands in isolated editions."""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / ".agents" / "skills" / "manga"
EXAMPLE = ROOT / "examples" / "metro-draft.json"


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def write(path, doc):
    path.write_text(json.dumps(doc), encoding="utf-8", newline="\n")


def caption(text, *facts):
    return {"text": text, "facts": list(facts)}


def picture(description, change, cue, fact, kind):
    return {
        "change": change,
        "face": {
            "pic": description, "labels": [], "facts": [fact],
            "visual": {"kind": kind, "props": ["page"], "accent": "The folded corner.", "readWithoutCaption": cue},
        },
        "beats": [
            {"kind": "pic", "pic": "Close-up of the fold between the two visible edges.", "facts": [fact]},
            {"kind": "pic", "pic": "An overhead view shows where the sheet comes to rest.", "facts": [fact]},
        ],
        "featuredBeat": 2,
    }


class PipelineTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.out = self.root / "edition"
        self.draft = read(EXAMPLE)
        self.draft_path = self.root / "draft.json"

    def run_tool(self, script, *args, status=0):
        command = [sys.executable, str(SKILL / "scripts" / script), *map(str, args)]
        result = subprocess.run(command, cwd=self.root, capture_output=True, text=True)
        self.assertEqual(result.returncode, status, result.stdout + result.stderr)
        return result.stdout + result.stderr

    def prepare(self, *args, status=0):
        write(self.draft_path, self.draft)
        return self.run_tool("manga.py", "prepare", "--draft", self.draft_path,
                             "--out", self.out, *args, status=status)

    def write_parts(self):
        stage = {"props": [
            {"id": "page", "name": "Page", "look": "One sheet with a folded corner.",
             "states": {"interrupted": "A torn lower edge.", "complete": "Four intact edges."}},
            {"id": "tray", "name": "Tray", "look": "A rectangular desktop tray.",
             "states": {"empty": "Bare bottom.", "full": "The page rests between its sides."}},
            {"id": "window", "name": "Editor", "look": "A plain window with a thick title bar.",
             "states": {"closed": "No content area.", "open": "The working page is visible."}},
        ], "cast": []}
        files = {
            "stages": {"export": stage},
            "covers": {"cut:route:export": {"route": "export", "pic": "Two filing states on a dated rail.",
                                             "facts": ["event:safe-write"]}},
            "events": {
                "partial-file": picture("A page trails out of a closed editor window.", "Writing file to partial file.",
                                        "Only one half of the sheet remains.", "event:partial-file", "structure"),
                "safe-write": picture("A complete page slips into the export tray.", "Early replace to late replace.",
                                      "A full sheet arrives in the tray.", "event:safe-write", "before-after"),
            },
            "texts": {
                "cut:root#head": caption("Saving the export", "event:safe-write"),
                "cut:root#body": caption("One change protected the existing file during export.", "event:safe-write"),
            },
        }
        checks = {
            "stages": {"verification": stage},
            "covers": {"cut:route:verification": {"route": "verification", "pic": "The intact file next to a trace.",
                                                   "facts": ["event:verify-save"]}},
            "events": {
                "verify-save": picture("An interrupted write leaves the old page in the tray.",
                                       "Attempted overwrite to preservation.", "The old folded sheet stays put.",
                                       "event:verify-save", "comparison"),
            },
        }
        write(self.out / "script.parts" / "export.json", files)
        write(self.out / "script.parts" / "verification.json", checks)

    def test_shared_station_keeps_one_home_and_finishes(self):
        self.prepare()
        metro_path = self.out / "development-metro.json"
        metro = read(metro_path)
        plan_path = self.out / "placement-plan.json"
        plan = read(plan_path)
        self.assertEqual(metro["transfers"]["safe-write"]["routes"], ["export", "verification"])
        self.assertEqual(plan["homes"]["safe-write"]["route"], "export")
        self.assertEqual(plan["positions"]["event:safe-write"]["node"], "cut:event:safe-write")
        self.assertIn("cut:link:verification:safe-write", plan["nodes"])
        self.assertEqual(plan["report"]["unplaced"], [])
        self.run_tool("check_placement.py", "--plan", plan_path, "--metro", metro_path)
        self.write_parts()
        self.run_tool("manga.py", "finish", "--out", self.out)
        script = read(self.out / "script.json")
        self.assertEqual(script["events"]["verify-save"]["avoid"], [metro["events"]["verify-save"]["unknown"]])
        self.assertEqual(script["events"]["safe-write"]["beats"][0]["facts"], ["event:safe-write"])

    def test_illustration_keeps_the_frame_and_imports_only_picture_areas(self):
        from PIL import Image, ImageDraw

        self.prepare()
        self.write_parts()
        self.run_tool("manga.py", "finish", "--out", self.out)
        art = self.out / "illustration"
        self.run_tool("artwork.py", "prepare", "--edition", self.out, "--out", art,
                      "--parent", "cut:route:export", "--lettering", "overlay")

        frames_path = art / "frames.json"
        original_frames = frames_path.read_bytes()
        frames = read(frames_path)
        index = read(art / "image-jobs.json")
        self.assertEqual(len(index["jobs"]), 1)
        job = index["jobs"][0]
        # Committed editions are rebuilt on other systems, so stored paths use forward slashes.
        for key in ("reference", "prompt", "layout"):
            self.assertNotIn("\\", job[key])
        layout = read(art / job["layout"])
        expected = ["cut:event:partial-file", "cut:event:safe-write"]
        self.assertEqual([cell["node"] for cell in layout["cells"]], expected)
        self.assertEqual(frames["nodes"][layout["node"]]["kids"], expected)

        raw = self.root / "example-return.png"
        with Image.open(art / job["reference"]) as ref:
            returned = ref.convert("RGB")
        returned.save(raw)
        blank = self.run_tool("artwork.py", "ingest", "--out", art, "--job", job["id"],
                              "--image", raw, status=2)
        self.assertIn("has no visible ink", blank)
        self.assertEqual(len(list((art / "returns").glob("*.png"))), 1)
        manifest_path = art / "art" / "manifest.json"
        self.assertFalse(manifest_path.exists())

        draw = ImageDraw.Draw(returned)
        for item in layout["cells"]:
            x, y, width, height = item["area"]
            draw.rectangle((x, y, x + width - 1, y + height - 1), fill="white")
            draw.line((x + width * 0.4, y + height * 0.4,
                       x + width * 0.6, y + height * 0.6), fill="black", width=5)
        returned.save(raw)
        self.run_tool("artwork.py", "ingest", "--out", art, "--job", job["id"], "--image", raw)
        manifest = read(manifest_path)
        self.assertEqual(set(manifest["pictures"]), {"partial-file/face", "safe-write/face"})
        self.assertEqual(frames_path.read_bytes(), original_frames)
        for item in layout["cells"]:
            picture = manifest["pictures"][item["picture"]]
            self.assertEqual((picture["w"], picture["h"]), tuple(item["output"][2:]))
            self.assertEqual(picture["crop"], item["output"])
            self.assertEqual(picture["guideOffsetPx"], 0)
            self.assertFalse(picture["warnings"])
            self.assertNotIn("\\", picture["file"] + picture["original"])
            with Image.open(art / picture["file"]) as crop:
                self.assertEqual(crop.getpixel((0, 0)), (255, 255, 255))

        packed_manifest = manifest_path.read_bytes()
        returned.resize((1000, 1536)).save(raw)
        wrong_page = self.run_tool("artwork.py", "ingest", "--out", art, "--job", job["id"], "--image", raw, status=2)
        self.assertIn("page size mismatch", wrong_page)
        shifted = Image.new("RGB", returned.size, "white")
        shifted.paste(returned, (2, 0))
        shifted.save(raw)
        wrong_frames = self.run_tool("artwork.py", "ingest", "--out", art, "--job", job["id"], "--image", raw, status=2)
        self.assertIn("red guide does not align", wrong_frames)
        for mode, point, color, diagnostic in (
            ("RGB", tuple(layout["cells"][0]["area"][:2]), (255, 0, 0), "1 unexpected #FF0000 pixels"),
        ):
            with self.subTest(mode=mode, point=point, color=color):
                changed = returned.convert(mode)
                changed.putpixel(point, color)
                changed.save(raw)
                failure = self.run_tool("artwork.py", "ingest", "--out", art, "--job", job["id"],
                                        "--image", raw, status=2)
                self.assertIn(diagnostic, failure)
        draw.rectangle((2, 2, 17, 17), fill="black")
        returned.save(raw)
        overflow = self.run_tool("artwork.py", "ingest", "--out", art, "--job", job["id"], "--image", raw, status=2)
        self.assertIn("visible ink crossed", overflow)
        self.assertEqual(manifest_path.read_bytes(), packed_manifest)
        self.assertEqual(frames_path.read_bytes(), original_frames)

    def test_brief_sends_event_body_to_face_caption_and_skeleton_shows_cap_and_cast(self):
        self.prepare()
        brief = (self.out / "briefs" / "export.md").read_text(encoding="utf-8")
        self.assertIn('write it as the face caption `events["partial-file"].face.cap`', brief)
        self.assertNotRegex(brief, r'texts\[\\?"cut:event:[^"\\]+#body')
        skeleton = brief[brief.index("```json"):]
        self.assertIn('"cap": ""', skeleton)
        self.assertRegex(skeleton, r'"cast": \[\s*\{\s*"id": "A",\s*"look": ""')

        self.write_parts()
        path = self.out / "script.parts" / "export.json"
        part = read(path)
        part["stages"]["export"]["cast"] = [{"id": "A", "look": "Round bare head."}]
        part["events"]["partial-file"]["face"]["cap"] = "Only half the page reached the file."
        write(path, part)
        self.run_tool("manga.py", "finish", "--out", self.out)
        script = read(self.out / "script.json")
        self.assertEqual(script["events"]["partial-file"]["face"]["cap"], "Only half the page reached the file.")

    def test_prepare_warns_about_an_unknown_leg_kind_but_not_a_hyphenated_one(self):
        legs = [leg for route in self.draft["routes"] for leg in route["legs"] if leg["kind"] == "tested_by"]
        self.assertTrue(legs)
        legs[0]["kind"] = "tested-by"
        self.assertNotIn("WARN unknown leg kind", self.prepare())
        legs[0]["kind"] = "calls"
        self.assertIn("WARN unknown leg kind 'calls' on 1 leg(s)", self.prepare())

    def test_prepare_warns_when_a_multi_leg_route_uses_only_bare_chronology(self):
        self.assertNotIn("bare 'chronology'", self.prepare())
        route = self.draft["routes"][0]
        route["stops"].append("verify-save")
        route["legs"][0]["kind"] = "chronology"
        route["legs"].append({"from": "safe-write", "to": "verify-save", "kind": "chronology", "evidence": ["interrupt-test"]})
        self.assertIn("WARN route 'export' links all 2 leg(s) with bare 'chronology'", self.prepare())

    def test_brief_encourages_narrative_bridges_instead_of_forbidding_connectors(self):
        self.prepare()
        brief = (self.out / "briefs" / "export.md").read_text(encoding="utf-8")
        self.assertIn("bridge naturally from `partial-file`", brief)
        self.assertIn("shuffle test", brief.lower())
        self.assertNotIn("(code letters these; do not repeat them)", brief)

    def test_opening_beats_require_new_art(self):
        self.prepare()
        self.write_parts()
        path = self.out / "script.parts" / "export.json"
        part = read(path)
        part["events"]["safe-write"]["beats"] = [{"kind": "pic", "use": "face", "facts": ["event:safe-write"]}]
        write(path, part)
        result = self.run_tool("manga.py", "finish", "--out", self.out, status=1)
        self.assertIn("use two or three ordered scenes for a split", result)
        self.assertIn("write a new evidence-backed detail scene", result)

    def test_reader_embeds_art_keeps_frames_and_preserves_sources(self):
        from PIL import Image

        self.prepare()
        self.write_parts()
        self.run_tool("manga.py", "finish", "--out", self.out)
        art = self.out / "illustration"
        root = "cut:route:export"
        self.run_tool("artwork.py", "prepare", "--edition", self.out, "--out", art, "--parent", root,
                      "--lettering", "integrated")
        frames = read(art / "frames.json")
        frame_bytes = (art / "frames.json").read_bytes()
        self.assertEqual(frames["lettering"], "integrated")
        index = read(art / "image-jobs.json")
        image = art / "art" / "panel.png"
        image.parent.mkdir()
        Image.new("RGB", (40, 24), "white").save(image)
        write(image.parent / "manifest.json", {
            "lettering": "integrated", "scriptSha256": index["scriptSha256"],
            "pictures": {"partial-file/face": {"file": "art/panel.png", "w": 40, "h": 24}},
        })

        result = self.run_tool("build_reader.py", "--edition", self.out, "--root", root)
        self.assertIn("5 pictures use script text while artwork is missing: partial-file/beat0, partial-file/beat1, safe-write/beat0, safe-write/beat1, safe-write/face", result)
        html = (self.out / "reader" / "index.html").read_text(encoding="utf-8")
        payload = re.search(r"window.COMIC_DATA = (.+);</script>", html).group(1)
        data = json.loads(payload)
        first, second = data["root"]["bands"][0]
        left, top, _, _ = frames["nodes"][root]["box"]
        x, y, w, h = frames["nodes"][first["id"]]["box"]
        self.assertEqual(first["box"], [round(x - left, 4), round(y - top, 4), w, h])
        self.assertTrue(first["cell"]["baked"])
        image = data["images"][first["cell"]["pic"]]
        self.assertTrue(image["src"].startswith("data:image/png;base64,"))
        self.assertLessEqual(abs(image["h"] * w / h - image["w"]), 1)
        self.assertNotIn("pic", second["cell"])
        self.assertNotIn("pic", first["bands"][0][0]["cell"])
        self.assertEqual([cut["kind"] for cut in first["bands"][0]], ["beat", "beat"])
        self.assertNotIn("cuts", first)
        self.assertEqual(first["cell"]["details"]["cards"][0]["locator"], "issues/1")
        self.assertEqual((art / "frames.json").read_bytes(), frame_bytes)

    def test_transition_cannot_be_a_text_exception_and_captions_need_a_distinct_job(self):
        self.prepare()
        self.write_parts()
        path = self.out / "script.parts" / "verification.json"
        part = read(path)
        event = part["events"]["verify-save"]
        event["face"]["cap"] = event["face"]["visual"]["readWithoutCaption"]
        event["beats"].append({"kind": "text", "text": "No release record.", "reason": "unknown",
                               "why": "The scene changes.", "facts": ["unknown:verify-save"]})
        write(path, part)
        result = self.run_tool("manga.py", "finish", "--out", self.out, status=1)
        self.assertIn("repeats the picture", result)
        self.assertIn("scene changes belong", result)

    def test_bad_citation_cannot_publish_a_script(self):
        self.prepare()
        self.write_parts()
        path = self.out / "script.parts" / "verification.json"
        part = read(path)
        part["events"]["verify-save"]["beats"][0]["facts"] = ["source:invented"]
        write(path, part)
        result = self.run_tool("manga.py", "finish", "--out", self.out, status=1)
        self.assertIn("source:invented is not a fact of the plan", result)
        self.assertFalse((self.out / "script.json").exists())

    def test_leg_needs_record_and_chronology_needs_known_time_order(self):
        leg = self.draft["routes"][0]["legs"][0]
        leg["evidence"] = []
        self.assertIn("evidence must contain at least one item", self.prepare(status=2))
        leg.update(kind="chronology", evidence=["atomic-change"])
        self.draft["events"]["safe-write"]["time"] = self.draft["events"]["partial-file"]["time"]
        self.assertIn("strictly increasing known times", self.prepare(status=2))
        self.assertFalse((self.out / "development-metro.json").exists())

    def git_checkout(self):
        """A two-commit checkout and its index: (repository, base, head, index). Only head is in the index."""
        repository = self.root / "checkout"
        repository.mkdir()

        def git(*args, date="2026-06-01T12:00:00Z"):
            env = dict(os.environ, GIT_AUTHOR_DATE=date, GIT_COMMITTER_DATE=date)
            return subprocess.check_output(["git", "-C", str(repository), *args], env=env, text=True).strip()

        git("init", "-q")
        git("config", "user.name", "Sample Author")
        git("config", "user.email", "sample@example.test")
        git("commit", "--allow-empty", "-qm", "Base")
        base = git("rev-parse", "HEAD")
        (repository / "export.py").write_text("def route():\n    return 'temporary file'\n", encoding="utf-8",
                                              newline="\n")
        (repository / "docs").mkdir()
        (repository / "docs" / "notes.md").write_text("Notes.\n", encoding="utf-8", newline="\n")
        git("add", "export.py", "docs/notes.md")
        git("commit", "-qm", "Write export to a temporary file", "-m", "Replace the destination only after writing.",
            date="2026-06-02T12:00:00Z")
        head = git("rev-parse", "HEAD")
        index = self.root / "git-index.json"
        self.run_tool("index_git.py", repository, "--base", base, "--head", "HEAD", "--out", index)
        return repository, base, head, index

    def test_indexes_real_git_range_and_rejects_an_out_of_range_source(self):
        repository, base, head, index = self.git_checkout()
        self.assertEqual([row["locator"] for row in read(index)["records"]], [head])
        self.draft["sources"]["atomic-change"].update(kind="git", locator=f"{head}:export.py",
                                                       excerpt="Write export to a temporary file")
        self.prepare("--git-index", index, "--repository", repository)
        metro = read(self.out / "development-metro.json")
        self.assertEqual(metro["revision"]["baseExclusive"], base)
        self.assertTrue(metro["sources"]["atomic-change"]["verified"])
        self.draft["sources"]["atomic-change"]["locator"] = base
        self.assertIn("outside the Git index", self.prepare("--git-index", index, status=2))

    def test_checks_commit_locators_whatever_their_kind(self):
        repository, base, head, index = self.git_checkout()
        source = self.draft["sources"]["atomic-change"]
        source.update(kind="commit", locator=f"git:{head[:7]}", excerpt="Replace the destination only after writing.")
        output = self.prepare("--git-index", index)
        self.assertNotIn("WARN", output)
        compiled = read(self.out / "development-metro.json")["sources"]["atomic-change"]
        self.assertEqual(compiled["locator"], head)
        self.assertTrue(compiled["verified"])
        for locator, message in ((base[:7], f"outside the Git index: {base[:7]}"),
                                 (f"{head}:missing.py", "names missing.py, which commit"),
                                 (f"{head}:export.py#L2-L9", "names lines 2-9 of export.py, which has 2 lines")):
            with self.subTest(locator=locator):
                source["locator"] = locator
                self.assertIn(message, self.prepare("--git-index", index, "--repository", repository, status=2))
        source["locator"] = f"{head}:export.py#L1-L2"
        source["excerpt"] = "return 'temporary file'"
        self.prepare("--git-index", index, "--repository", repository)
        source["locator"] = f"{head}:export.py"
        self.assertIn("no repository is available to check it", self.prepare("--git-index", index, status=2))

    def test_warns_about_a_changed_excerpt_and_respects_a_truncated_one(self):
        repository, _, head, index = self.git_checkout()
        source = self.draft["sources"]["atomic-change"]
        source.update(kind="git", locator=head, excerpt="Rewrote the exporter to be safe.")
        output = self.prepare("--git-index", index, "--repository", repository)
        self.assertIn(f"WARN sources.atomic-change.excerpt does not appear in commit {head[:12]}", output)
        source.update(excerpt="Write export to a temp…", excerptTruncated=True)
        self.assertNotIn("WARN sources", self.prepare("--git-index", index, "--repository", repository))
        source.update(locator=f"{head}:export.py", excerpt="return 'temporary file'")
        del source["excerptTruncated"]
        self.assertNotIn("WARN sources", self.prepare("--git-index", index, "--repository", repository))

    def test_reports_every_source_problem_at_once(self):
        repository, base, head, index = self.git_checkout()
        sources = self.draft["sources"]
        sources["atomic-change"].update(kind="commit", locator=base)
        sources["partial-report"].update(locator=f"{head}:nowhere.py")
        sources["interrupt-test"].update(kind="git", locator="checks/3")
        sources["partial-report"]["url"] = "ftp://example.test/issues/1"
        output = self.prepare("--git-index", index, "--repository", repository, status=2)
        for message in ("sources.atomic-change.locator is outside the Git index",
                        "sources.partial-report.url must be an http or https URL",
                        "sources.partial-report.locator names nowhere.py",
                        "sources.interrupt-test.locator must be a commit ID"):
            self.assertIn(message, output)

    def test_reader_marks_a_linked_source_as_unchecked(self):
        self.draft["sources"]["partial-report"]["url"] = "https://example.test/issues/1"
        self.prepare()
        self.write_parts()
        self.run_tool("manga.py", "finish", "--out", self.out)
        self.run_tool("build_reader.py", "--edition", self.out)
        html = (self.out / "reader" / "index.html").read_text(encoding="utf-8")
        self.assertIn("https://example.test/issues/1", html)
        self.assertIn("Link not checked against the host.", html)
        self.assertIn("if (STR.unverified) h('p', 'source-meta', STR.unverified, item);", html)

    def test_refuses_a_wrong_repository_a_directory_and_an_ambiguous_prefix(self):
        repository, base, head, index = self.git_checkout()
        source = self.draft["sources"]["atomic-change"]
        source.update(kind="git", locator=head, excerpt="Write export to a temporary file")
        elsewhere = self.root / "elsewhere"
        elsewhere.mkdir()
        subprocess.run(["git", "-C", str(elsewhere), "init", "-q"], check=True)
        output = self.prepare("--git-index", index, "--repository", elsewhere, status=2)
        self.assertIn(f"does not contain the Git index head {head}", output)
        source["locator"] = f"{head}:docs"
        self.assertIn("which is a tree, not a file", self.prepare("--git-index", index, "--repository", repository,
                                                                  status=2))
        doc = read(index)
        twin = dict(doc["records"][0], id=f"git:{head[:7]}0" + "0" * 32, locator=f"{head[:7]}0" + "0" * 32)
        doc["records"].append(twin)
        write(index, doc)
        source["locator"] = head[:7]
        self.assertIn("matches 2 commits in the Git index", self.prepare("--git-index", index, status=2))


if __name__ == "__main__":
    unittest.main()

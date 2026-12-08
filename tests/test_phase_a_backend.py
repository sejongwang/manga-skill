"""Phase A pipeline regressions exercised through the edition commands."""

import json
import shutil
import subprocess
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

from PIL import Image, ImageDraw, ImageOps

import test_pipeline

SCRIPTS = test_pipeline.SKILL / "scripts"
sys.path.insert(0, str(SCRIPTS))

import artwork
import build_reader
from art_sheets import BORDER, lettering_band
from comic_lib import sha256_file
from compile_metro import catalog
from cut_art import outer

REQUESTS = test_pipeline.ROOT / "examples" / "requests"
read, write = test_pipeline.read, test_pipeline.write


def read_payload(path):
    html = path.read_text(encoding="utf-8")
    _, script = html.split("window.COMIC_DATA = ", 1)
    return json.JSONDecoder().raw_decode(script)[0]


def panels(node):
    yield node
    for band in node.get("bands", []):
        for child in band:
            yield from panels(child)


class BackendTest(unittest.TestCase):
    def setUp(self):
        self.pipe = test_pipeline.PipelineTest()
        self.pipe.setUp()
        self.addCleanup(self.pipe.doCleanups)
        self.root, self.out = self.pipe.root, self.pipe.out
        self.html = self.out / "reader/index.html"

    def snapshot(self):
        repo = self.root / "checkout"
        repo.mkdir()

        def git(*args):
            return subprocess.check_output(["git", "-C", str(repo), *args], text=True).strip()

        git("init", "-q")
        (repo / "part.txt").write_text("controller\nreads\nmodel\nand\ncache\nlast line\n", encoding="utf-8")
        git("add", "part.txt")
        git("-c", "user.name=Example", "-c", "user.email=author@example.test", "commit", "-qm", "last line")
        return repo, git("rev-parse", "HEAD")

    def test_excerpt_must_be_inside_cited_lines(self):
        repo, sha = self.snapshot()
        row = {"kind": "git", "label": "controller", "locator": sha + ":part.txt#L1-L5", "excerpt": "last line"}
        problems, warnings = [], []
        index = {"head": sha, "records": [{"locator": sha, "subject": "last line"}]}
        sources = catalog({"sources": {"snapshot": row}}, index, repo, problems, warnings)
        self.assertFalse(sources["snapshot"].get("verified"))
        self.assertIn("cited lines 1-5", " ".join(problems))
        self.assertFalse(warnings)
        self.pipe.draft["sources"]["atomic-change"] = row
        self.assertIn("cited lines 1-5", self.pipe.prepare("--repository", repo, status=2))
        self.assertFalse((self.out / "development-metro.json").exists())
        row.update(excerpt="model and cache")
        self.pipe.prepare("--repository", repo)
        self.assertTrue(read(self.out / "development-metro.json")["sources"]["atomic-change"]["verified"])

    def test_design_snapshot_and_structural_legs(self):
        repo, sha = self.snapshot()
        draft = self.pipe.draft
        source = draft["sources"]["atomic-change"]
        source.update(kind="git", locator="HEAD:part.txt#L1-L5", excerpt="reads model")
        for event in draft["events"].values():
            event.pop("time", None)
        draft.update(mode="design", depthProfile="asymmetric", leafGrain="method",
                     questions=[{"question": "Who reads the model?", "cut": "cut:route:export",
                                 "facts": ["source:atomic-change"], "unknown": "Runtime frequency"}])
        kinds = "calls reads writes depends_on guards contrast tradeoff composes triggers implements routes_to".split()
        for kind in kinds:
            with self.subTest(kind=kind):
                draft["routes"][0]["legs"][0]["kind"] = kind
                output = self.pipe.prepare("--repository", repo)
                self.assertNotIn("WARN unknown leg kind", output)
                route = read(self.out / "development-metro.json")["routes"][0]
                self.assertEqual(route["legs"][0]["kind"], kind)
        metro = read(self.out / "development-metro.json")
        self.assertEqual(metro["sources"]["atomic-change"]["locator"], sha + ":part.txt#L1-L5")
        self.assertTrue(metro["sources"]["atomic-change"]["verified"])
        scaffold = read(self.out / "script.scaffold.json")
        for key in ("mode", "depthProfile", "leafGrain", "questions"):
            self.assertEqual(scaffold[key], draft[key])

    def requests_copy(self, *, art=False):
        self.out.mkdir()
        for name in ("development-metro.json", "placement-plan.json", "script.json"):
            shutil.copyfile(REQUESTS / name, self.out / name)
        if art:
            shutil.copytree(REQUESTS / "illustration", self.out / "illustration")

    def test_metro_and_layout_metadata_survive_publication(self):
        self.requests_copy(art=True)
        self.pipe.run_tool("build_reader.py", "--edition", self.out, "--require-art")
        data = read_payload(self.html)
        metro, published = read(self.out / "development-metro.json"), data["metro"]
        for field in ("repository", "routes", "events", "sources", "revision", "window"):
            self.assertEqual(metro[field], published[field])
        self.assertEqual(published["mode"], "history")
        self.assertEqual(published["coverage"], {**metro["coverage"], "window": metro["window"]})
        self.assertEqual(published["claims"], metro.get("claims", {}))
        self.assertEqual(published["unknowns"], [{"id": key, "text": event["unknown"]}
                                                  for key, event in metro["events"].items() if event.get("unknown")])
        self.assertEqual(published["transfers"], [dict(row, station=station) for station, row in metro["transfers"].items()])
        nodes = {node["id"]: node for node in panels(data["root"])}
        for route in metro["routes"]:
            entry = nodes["cut:route:" + route["id"]]
            for row in (entry, entry["cell"]):
                self.assertEqual(row["routeQuestion"], route["question"])
                self.assertEqual(row["legs"], route["legs"])
        self.assertEqual((data["pageMode"], data["reader"]["pageMode"]), ("in-place", "in-place"))
        self.assertTrue(all(node["pageMode"] == "in-place" and
                            {"grade", "emphasisType", "marks", "sig", "stageBox"} <= node.keys() for node in nodes.values()))

    def test_require_art_does_not_publish_incomplete_reader(self):
        self.requests_copy()
        output = self.pipe.run_tool("build_reader.py", "--edition", self.out, "--require-art", status=2)
        self.assertIn("Missing artwork", output)
        self.assertFalse(self.html.exists())

    def test_structured_coverage_and_claim_records_survive_publication(self):
        draft = self.pipe.draft
        draft["routes"][1]["title"] = "Tests"
        draft["coverage"].update(window={"revisions": ["first", "last"]}, examined=["export.py", "test.py"],
                                 omitted=[{"source": "release notes", "reason": "unavailable"}])
        draft["claims"] = {"replacement": {"text": draft["events"]["safe-write"]["summary"],
                                           "level": "observed", "evidence": ["atomic-change"]}}
        draft["events"]["safe-write"]["claims"] = ["replacement"]
        draft["unknowns"] = [{"id": "release-date", "text": "The public release date is unknown."}]
        self.pipe.prepare()
        self.pipe.write_parts()
        self.pipe.run_tool("manga.py", "finish", "--out", self.out)
        self.pipe.run_tool("build_reader.py", "--edition", self.out)
        payload = read_payload(self.html)["metro"]
        for field in ("coverage", "claims", "unknowns"):
            self.assertEqual(payload[field], draft[field])

    def test_cache_rebuilds_when_chooser_changes(self):
        self.requests_copy()
        art = self.out / "illustration"
        art.mkdir()
        cached = art / "frames.json"
        shutil.copyfile(REQUESTS / "illustration" / "frames.json", cached)
        shim = self.root / "choose_frames.cjs"
        chooser = json.dumps(str(artwork.CHOOSER))

        def replace_chooser(gap):
            shim.write_text(
                f"const tree = JSON.parse(require('fs').readFileSync(0, 'utf8'));\n"
                f"const frames = require({chooser}).chooseAll(tree);\n"
                f"frames.nodes[tree.root.id].gap = {gap};\nconsole.log(JSON.stringify(frames));\n", encoding="utf-8")

        with patch.object(artwork, "CHOOSER", shim):
            replace_chooser(21)
            build_reader.build_reader(self.out, self.html)
            self.assertEqual(read(cached)["nodes"]["cut:root"]["gap"], 21)
            replace_chooser(22)
            build_reader.build_reader(self.out, self.html)
            current = read(cached)
            self.assertEqual(current["nodes"]["cut:root"]["gap"], 22)
            self.assertEqual(current["layoutFingerprint"], {
                "chooseFramesSha256": sha256_file(shim), "scriptSha256": sha256_file(self.out / "script.json"),
                "visualScriptSha256": artwork.visual_script_sha(
                    artwork.edition_tree(self.out, read(self.out / "script.json")), read(self.out / "script.json")["stages"]),
                "planSha256": sha256_file(self.out / "placement-plan.json"), "pageMode": "in-place",
            })
            current.update(pageMode="independent", pictures={"stale": {}})
            write(cached, current)
            build_reader.build_reader(self.out, self.html)
            self.assertEqual(read(cached)["pageMode"], "in-place")
            self.assertNotIn("pictures", read(cached))
            with patch.object(build_reader, "choose_frames", side_effect=AssertionError("valid cache was rebuilt")):
                build_reader.build_reader(self.out, self.html)
        self.pipe.run_tool("build_reader.py", "--edition", self.out, "--rebuild-frames")
        current = read(cached)
        self.assertEqual(current["layoutFingerprint"]["chooseFramesSha256"], sha256_file(artwork.CHOOSER))
        actual_gap = current["nodes"]["cut:root"]["gap"]
        current["nodes"]["cut:root"]["gap"] = -1
        write(cached, current)
        self.pipe.run_tool("build_reader.py", "--edition", self.out, "--rebuild-frames")
        self.assertEqual(read(cached)["nodes"]["cut:root"]["gap"], actual_gap)

    def nested_script(self):
        self.pipe.prepare()
        self.pipe.write_parts()
        path = self.out / "script.parts/export.json"
        part = read(path)
        parent = part["events"]["partial-file"]["beats"][0]
        parent.update(id="storage", question="Which file holds the page?", grade="large", emphasisType="ends")
        for level in (4, 5):
            parent["beats"] = [{"id": "contents", "kind": "pic", "grade": "large",
                                "pic": f"File contents at level {level}.", "facts": ["event:partial-file"]},
                               {"kind": "pic", "grade": "small", "pic": f"File edges at level {level}.",
                                "facts": ["event:partial-file"]}]
            parent = parent["beats"][0]
        parent["cap"] = "The label reads 12."
        write(path, part)
        return path, part

    def test_depth_five_builds_and_six_is_rejected(self):
        path, part = self.nested_script()
        self.pipe.run_tool("manga.py", "finish", "--out", self.out)
        self.pipe.run_tool("build_reader.py", "--edition", self.out)
        data = read_payload(self.html)
        self.assertEqual(data["reader"]["maxDepth"], 5)
        by_id = {row["id"]: row for row in panels(data["root"])}
        parent_id = "cut:event:partial-file/storage"
        self.assertEqual(by_id[parent_id]["cell"]["question"], "Which file holds the page?")
        self.assertEqual(by_id[parent_id]["grade"], "large")
        self.assertEqual(by_id[parent_id]["routeQuestion"], self.pipe.draft["routes"][0]["question"])
        leaf_id = parent_id + "/contents/contents"
        frames = read(self.out / "illustration/frames.json")
        panel = frames["panels"][leaf_id]
        self.assertEqual(frames["nodes"][parent_id]["requestedType"], "ends")
        self.assertEqual(frames["nodes"][leaf_id]["depth"], 5)
        child = leaf_id
        for depth in range(5, 0, -1):
            row = frames["nodes"][child]
            self.assertEqual(row["depth"], depth)
            parent = row["parent"]
            px, py, pw, ph = by_id[parent]["box"]
            sw, sh = by_id[parent]["stage"]
            x, y, w, h = by_id[child]["stageBox"]
            self.assertEqual(by_id[child]["box"], row["box"])
            self.assertTrue(0 <= x < x+w <= sw+.0001 and 0 <= y < y+h <= sh+.0001)
            for actual, expected in zip(row["box"], (px+x*pw/sw, py+y*ph/sh, w*pw/sw, h*ph/sh)):
                self.assertAlmostEqual(actual, expected, delta=.00011)
            self.assertEqual(by_id[parent]["gap"], 8)
            self.assertAlmostEqual(by_id[parent]["localGap"], 8*min(pw/sw, ph/sh), delta=.000051)
            child = parent
        self.assertEqual(panel["asset"], "partial-file/storage/contents/contents")
        self.assertEqual(panel["legs"], self.pipe.draft["routes"][0]["legs"])
        self.assertEqual(build_reader.asset_row(panel["asset"], read(self.out / "script.json"))["pic"],
                         "File contents at level 5.")
        # An image without a saved band exercises the reader's lettering fallback at depth five.
        edition_art = self.out / "illustration"
        (edition_art / "art").mkdir()
        Image.new("RGB", (120, 120), "white").save(edition_art / "art/leaf.png")
        write(edition_art / "art/manifest.json", {"pictures": {panel["asset"]: {"file": "art/leaf.png"}}})
        self.pipe.run_tool("build_reader.py", "--edition", self.out)
        data = read_payload(self.html)
        leaf = next(row for row in panels(data["root"]) if row["id"] == leaf_id)
        sw, sh = leaf["stageBox"][2:]
        side, share = lettering_band(sw, sh, panel["letters"])
        self.assertNotEqual(share, lettering_band(*leaf["box"][2:], panel["letters"])[1])
        self.assertEqual((leaf["cell"]["side"], leaf["cell"]["letter"]), (side, share))
        image = data["images"][leaf["cell"]["pic"]]
        self.assertAlmostEqual(image["w"] / image["h"], sw / (sh * (1-share)), delta=.03)
        art = self.root / "deep-art"
        self.pipe.run_tool("artwork.py", "prepare", "--edition", self.out, "--out", art,
                           "--parent", parent_id + "/contents")
        job, = read(art / artwork.INDEX)["jobs"]
        sheet = read(art / job["layout"])
        self.assertEqual(sheet["cells"][0]["picture"], panel["asset"])
        for item in sheet["cells"]:
            x, y, right, bottom = outer(item)
            self.assertTrue(0 <= x < right <= sheet["size"][0] and 0 <= y < bottom <= sheet["size"][1])
        leaf = part["events"]["partial-file"]["beats"][0]["beats"][0]["beats"][0]
        leaf["beats"] = [dict(leaf, id=name, pic=name) for name in ("ink", "paper")]
        write(path, part)
        failure = self.pipe.run_tool("manga.py", "finish", "--out", self.out, status=1)
        self.assertIn("page depth exceeds maximum 5", failure)

    def test_nested_scene_ids_and_sources_are_checked(self):
        path, part = self.nested_script()
        scenes = part["events"]["partial-file"]["beats"][0]["beats"]
        scenes[0].update(id="beat1", facts=["source:absent"])
        write(path, part)
        failure = self.pipe.run_tool("manga.py", "finish", "--out", self.out, status=1)
        self.assertIn("duplicate scene ID 'beat1'", failure)
        self.assertIn("source:absent is not a fact of the plan", failure)

    def returned_sheet(self, art, job, draw_panel, *, color=(255, 0, 0), shift=0):
        layout = read(art / job["layout"])
        image = Image.new("RGB", layout["size"], "white")
        draw = ImageDraw.Draw(image)
        for cell in layout["cells"]:
            x, y, right, bottom = outer(cell)
            draw.rectangle((x + shift, y, right - 1 + shift, bottom - 1), outline=color, width=BORDER)
            if cell["picture"]:
                draw_panel(image, cell["area"])
        path = self.root / "returned.png"
        image.save(path)
        return path

    def test_parent_clone_is_rejected_before_any_picture_changes(self):
        self.requests_copy(art=True)
        art = self.out / "illustration"
        job = next(job for job in read(art / artwork.INDEX)["jobs"] if job["id"].startswith("cut_event_send-"))
        manifest = art / "art/manifest.json"
        parent = read(manifest)["pictures"]["send-rebuilds-proxies/face"]
        before = {p: sha256_file(p) for p in manifest.parent.iterdir()}
        with Image.open(art / parent["file"]) as source:
            for stretch in (False, True):
                with self.subTest(stretch=stretch):
                    def paste(page, area):
                        x, y, w, h = area
                        size = (w - 12, h - 12)
                        copy = source.resize(size) if stretch else ImageOps.contain(source, size)
                        page.paste(copy, (x + (w - copy.width) // 2, y + (h - copy.height) // 2))
                    raw = self.returned_sheet(art, job, paste)
                    failure = self.pipe.run_tool("artwork.py", "ingest", "--out", art, "--job", job["id"],
                                                 "--image", raw, status=2)
                    self.assertIn("duplicates its parent send-rebuilds-proxies/face", failure)
                    self.assertEqual(before, {p: sha256_file(p) for p in manifest.parent.iterdir()})

    def test_recovery_rejects_washed_out_red_but_recovers_shifted_red(self):
        self.requests_copy(art=True)
        art = self.out / "illustration"
        job = next(job for job in read(art / artwork.INDEX)["jobs"] if job["id"].startswith("cut_event_send-"))
        def draw(page, area):
            x, y, w, h = area
            ImageDraw.Draw(page).polygon([(x + 20, y + 20), (x + w // 2, y + h // 3),
                                          (x + 20, y + h // 2)], fill="black")
        for flags in ([], ["--recover-guides"]):
            with self.subTest(flags=flags):
                raw = self.returned_sheet(art, job, draw, color=(150, 40, 40))
                output = self.pipe.run_tool("artwork.py", "ingest", "--out", art, "--job", job["id"],
                                            "--image", raw, *flags, status=2)
                self.assertIn("off colour", output)
        raw = self.returned_sheet(art, job, draw, shift=4)
        output = self.pipe.run_tool("artwork.py", "ingest", "--out", art, "--job", job["id"],
                                    "--image", raw, "--recover-guides")
        self.assertIn("Recovered guides", output)
        for cell in read(art / job["layout"])["cells"]:
            if cell["picture"]:
                entry = read(art / "art/manifest.json")["pictures"][cell["picture"]]
                self.assertTrue((art / entry["registeredSheet"]).is_file())
                self.assertIn("red guide", entry["rawRegistrationError"])


if __name__ == "__main__":
    unittest.main()

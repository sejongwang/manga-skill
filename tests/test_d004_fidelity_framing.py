"""D004: grounded coverage, faithful cut names, a strict size hierarchy, and reader framing a reader can trust.

A window reports its real commit count and author tally; a scene is named by its own caption or its station, and a
transfer by its destination station; a cut graded above a sibling is drawn visibly larger, and equally graded
siblings are told apart unless the script asks for even emphasis; a "+N" badge never covers lettering, a link's
"go there" chip and its sources link never overlap, and the page around an opened cut loses its colour."""
import base64
import copy
import html
import io
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from jsonschema import Draft7Validator
from PIL import Image, ImageDraw

import test_pipeline
from test_pipeline import ROOT, SKILL, read

SCRIPTS = SKILL / "scripts"
ASSETS = SKILL / "assets" / "reader"
sys.path.insert(0, str(SCRIPTS))

import check_reader  # noqa: E402
from artwork import choose_frames  # noqa: E402
from build_reader import get_details, reader_data  # noqa: E402
from check_invariants import comic_data, metro_lossless  # noqa: E402
from compile_metro import compile_metro  # noqa: E402
from frame_tree import frame_tree, panel_entries, walk  # noqa: E402
from merge_script import merge  # noqa: E402

REQUESTS = ROOT / "examples" / "requests"
NODE = shutil.which("node")
BROWSER = check_reader.find_browser()
READY = bool(NODE and BROWSER and check_reader.node_ready())


def area(record):
    return record["box"][2] * record["box"][3]


class GroundedCoverageTest(unittest.TestCase):
    def setUp(self):
        self.pipe = test_pipeline.PipelineTest()
        self.pipe.setUp()
        self.addCleanup(self.pipe.doCleanups)
        # The example's Git source names a commit outside these repositories.
        self.pipe.draft["sources"]["atomic-change"].update(kind="issue", locator="issues/2")

    def repo(self, name):
        path = self.pipe.root / name
        path.mkdir()
        self.git(path, "init", "-b", "main")
        self.git(path, "config", "user.email", "writer@example.invalid")
        self.git(path, "config", "commit.gpgsign", "false")
        return path

    def git(self, repo, *args, author="Rowan Lee"):
        env = dict(os.environ, GIT_AUTHOR_NAME=author, GIT_COMMITTER_NAME=author)
        return subprocess.check_output(["git", "-C", str(repo), *args], text=True, env=env,
                                       stderr=subprocess.PIPE).strip()

    def commit(self, repo, path, author="Rowan Lee"):
        (repo / path).write_text(path, encoding="utf-8")
        self.git(repo, "add", path, author=author)
        self.git(repo, "commit", "-m", f"Add {path}", author=author)

    def test_a_snapshot_with_one_commit_never_reports_zero(self):
        snapshot = self.repo("snapshot")
        self.commit(snapshot, "README.md")
        for written in (0, -3, "many", None, True, 1.5):
            with self.subTest(written=written):
                self.pipe.draft["coverage"]["commitCount"] = written
                self.assertEqual(compile_metro(self.pipe.draft, repository=snapshot)["coverage"]["commitCount"], 1)
        self.pipe.draft["coverage"]["commitCount"] = 4
        self.assertEqual(compile_metro(self.pipe.draft, repository=snapshot)["coverage"]["commitCount"], 4)
        self.pipe.draft["coverage"]["commitCount"] = 0
        index = {"records": [{"locator": "a" * 40}, {"locator": "b" * 40}]}
        self.assertEqual(compile_metro(self.pipe.draft, git_index=index)["coverage"]["commitCount"], 2)
        # Nothing to count from: the written value stays as the draft gave it.
        self.assertEqual(compile_metro(self.pipe.draft)["coverage"]["commitCount"], 0)

    def test_the_author_tally_reaches_the_published_reader(self):
        repo = self.repo("team")
        self.commit(repo, "README.md")
        self.git(repo, "switch", "-c", "topic")
        self.commit(repo, "queue.py", author="Sam Park")
        self.git(repo, "switch", "main")
        self.commit(repo, "check.yml")
        self.git(repo, "merge", "--no-ff", "-m", "Merge queue", "topic")
        index_file = self.pipe.root / "git-index.json"
        self.pipe.run_tool("index_git.py", repo, "--head", "HEAD", "--out", index_file)
        expected = ["Rowan Lee: 3 (1 merge)", "Sam Park: 1 (0 merges)"]
        self.assertEqual(compile_metro(self.pipe.draft, git_index=read(index_file))["coverage"]["authors"], expected)

        self.pipe.prepare("--git-index", index_file, "--repository", repo)
        metro = read(self.pipe.out / "development-metro.json")
        self.assertEqual(metro["coverage"]["authors"], expected)
        self.assertEqual(metro["coverage"]["commitCount"], 4)
        self.pipe.write_parts()
        self.pipe.run_tool("manga.py", "finish", "--out", self.pipe.out)
        self.pipe.run_tool("build_reader.py", "--edition", self.pipe.out)
        data = comic_data(self.pipe.out)
        metro_lossless(metro, data)
        self.assertEqual(data["metro"]["coverage"]["authors"], expected)
        for name, label in (("strings.json", "Authors"), ("strings.ko.json", "작성자 집계")):
            self.assertEqual(read(ASSETS / name)["ui"]["cov_authors"], label)

        self.pipe.draft["coverage"]["authors"] = ["Rowan Lee and Sam Park"]
        kept = compile_metro(self.pipe.draft, git_index=read(index_file))["coverage"]["authors"]
        self.assertEqual(kept, ["Rowan Lee and Sam Park"])


def requests_edition():
    return [read(REQUESTS / name) for name in ("placement-plan.json", "script.json", "development-metro.json")]


def reader_nodes(plan, script, metro):
    tree = frame_tree(plan, script, metro)
    by_id = {node["id"]: node for node in walk(tree)}
    frames = choose_frames(tree)
    frames["panels"] = panel_entries(by_id, frames["nodes"])
    with tempfile.TemporaryDirectory() as art:
        data, _ = reader_data(plan, metro, script, frames, {"pictures": {}}, Path(art), plan["root"])
    return {node["id"]: node for node in walk(data["root"])}


class CutNamesTest(unittest.TestCase):
    def test_scenes_take_their_own_name_and_evidence_and_never_the_route_title(self):
        plan, script, metro = requests_edition()
        nodes = reader_nodes(plan, script, metro)
        station, route = metro["events"]["header-stripped"], metro["routes"][0]
        beats = script["events"]["header-stripped"]["beats"]
        pictured, talk = (nodes[f"cut:event:header-stripped/beat{i}"]["cell"] for i in (0, 1))
        self.assertEqual(pictured["head"], beats[0]["cap"])
        self.assertEqual(talk["head"], station["title"])
        self.assertNotIn(route["title"], (pictured["head"], talk["head"]))
        # Sibling scenes open on the source each one cites, before the station's shared evidence.
        self.assertEqual(pictured["details"]["cards"][0]["title"], metro["sources"]["strip-code"]["label"])
        self.assertEqual(talk["details"]["cards"][0]["title"], metro["sources"]["send-call"]["label"])

    def test_a_transfer_names_its_destination_station_exactly(self):
        plan, script, metro = requests_edition()
        link = "cut:link:repair:header-stripped"
        home = "cut:event:header-stripped"
        self.assertEqual(script["texts"][link + "#head"]["text"], "Lost key")
        nodes = reader_nodes(plan, script, metro)
        cell, home_cell = nodes[link]["cell"], nodes[home]["cell"]
        self.assertEqual(cell["head"], metro["events"]["header-stripped"]["title"])
        self.assertEqual(cell["linkRoute"], metro["routes"][0]["title"])
        self.assertEqual(cell["cap"], home_cell["cap"])
        self.assertEqual(cell["links"], [{"route": metro["routes"][0]["title"], "goto": home}])
        self.assertEqual(home_cell["links"], [{"route": metro["routes"][1]["title"], "goto": link}])

    def test_connected_station_reuses_illustrated_face_without_transfer_card(self):
        plan, script, metro = requests_edition()
        tree = frame_tree(plan, script, metro)
        by_id = {node["id"]: node for node in walk(tree)}
        frames = choose_frames(tree)
        frames["panels"] = panel_entries(by_id, frames["nodes"])
        asset = frames["panels"]["cut:event:header-stripped"]["asset"]
        with tempfile.TemporaryDirectory() as tmp:
            art = Path(tmp)
            Image.new("RGB", (320, 240), "white").save(art / "face.png", format="PNG")
            manifest = {"pictures": {asset: {"file": "face.png"}}}
            data, missing = reader_data(plan, metro, script, frames, manifest, art, plan["root"])
        self.assertNotIn(asset, missing)
        nodes = {node["id"]: node for node in walk(data["root"])}
        link_cell = nodes["cut:link:repair:header-stripped"]["cell"]
        self.assertIn("pic", link_cell)
        self.assertIn(link_cell["pic"], data["images"])
        self.assertGreater(link_cell.get("letter", 0), 0)

    def test_claims_a_scene_cites_come_before_its_stations(self):
        sources = {key: {"label": key, "locator": key, "excerpt": key} for key in ("mine", "shared", "theirs")}
        metro = {"sources": sources, "claims": {
            "own": {"level": "observed", "text": "Scene claim.", "evidence": ["mine"]},
            "station": {"level": "narrated", "text": "Station claim.", "evidence": ["theirs"]}}}
        event = {"evidence": ["shared"], "claims": ["station", "own"], "summary": "Station."}
        details = get_details({"facts": ["claim:own"]}, event, metro)
        self.assertEqual([claim["id"] for claim in details["claims"]], ["own", "station"])
        self.assertEqual([card["title"] for card in details["cards"]], ["mine", "shared", "theirs"])
        self.assertEqual(details["summary"], "Station.")
        plain = get_details({}, event, metro)
        self.assertEqual([claim["id"] for claim in plain["claims"]], ["station", "own"])


SCAFFOLD = {"events": {"step": {"route": "r", "lead": None, "avoid": [], "face": None, "beats": []}},
            "stages": {}, "texts": {}, "covers": {}}


class GradeHierarchyTest(unittest.TestCase):
    def test_schema_accepts_written_grades_and_emphasis_on_covers_and_events(self):
        validator = Draft7Validator(read(SKILL / "assets" / "script.schema.json"))
        _, script, _ = requests_edition()
        cover, event = script["covers"]["cut:route:repair"], script["events"]["header-stripped"]
        for row in (cover, event):
            row.update(grade="large", emphasisType="gyeol")
        validator.validate(script)
        for row, field, bad in ((cover, "grade", "huge"), (event, "grade", "huge"), (cover, "emphasisType", "equal"),
                                (event, "emphasisType", "zigzag")):
            with self.subTest(field=field, bad=bad):
                good, row[field] = row[field], bad
                self.assertFalse(validator.is_valid(script))
                row[field] = good

    def test_merge_keeps_written_grades_and_spells_equal_as_the_dictionary_does(self):
        beats = [{"kind": "pic", "pic": "One.", "facts": [], "emphasisType": "equal",
                  "beats": [{"kind": "pic", "pic": "A.", "facts": []}, {"kind": "pic", "pic": "B.", "facts": []}]},
                 {"kind": "pic", "pic": "Two.", "facts": [], "grade": "small"}]
        fragment = {"events": {"step": {"grade": "large", "emphasisType": "equal", "featuredBeat": 1, "beats": beats}},
                    "covers": {"cut:route:r": {"route": "r", "pic": "Cover.", "facts": [], "grade": "small",
                                               "emphasisType": "equal"}}}
        written = copy.deepcopy(fragment)
        script, errors = merge(SCAFFOLD, [("r.json", fragment)])
        self.assertEqual(errors, [])
        self.assertEqual(fragment, written)
        event, cover = script["events"]["step"], script["covers"]["cut:route:r"]
        self.assertEqual((event["grade"], event["emphasisType"], event["featuredBeat"]), ("large", "flat", 1))
        self.assertEqual((event["beats"][0]["emphasisType"], event["beats"][1]["grade"]), ("flat", "small"))
        self.assertEqual((cover["grade"], cover["emphasisType"]), ("small", "flat"))

    def frames(self, plan, script, metro):
        tree = frame_tree(plan, script, metro)
        return {node["id"]: node for node in walk(tree)}, choose_frames(tree)["nodes"]

    def assert_strictly_larger(self, frames, big, small):
        self.assertGreater(area(frames[big]), area(frames[small]) * 1.02)

    def test_equal_scenes_are_told_apart_and_drawn_visibly_unequal(self):
        plan, script, metro = requests_edition()
        del script["events"]["header-stripped"]["featuredBeat"]
        cells, frames = self.frames(plan, script, metro)
        ids = [f"cut:event:header-stripped/beat{i}" for i in (0, 1)]
        grades = [cells[key]["grade"] for key in ids]
        self.assertEqual(sorted(grades), ["large", "medium"])
        focal, other = ids if grades[0] == "large" else ids[::-1]
        self.assertEqual(cells[focal]["tiedGrade"], "medium")
        self.assertEqual(frames[focal]["grade"], "large")
        self.assert_strictly_larger(frames, focal, other)
        how = frames["cut:event:header-stripped"]["how"]
        self.assertEqual((how["inversions"], how["ties"]), (0, 0))

    def test_tied_routes_on_a_page_are_told_apart_by_what_they_hold(self):
        plan, script, metro = requests_edition()
        cells, frames = self.frames(plan, script, metro)
        routes = ["cut:route:regression", "cut:route:repair"]
        self.assertEqual({plan["nodes"][key]["grade"] for key in routes}, {"medium"})
        counts = [sum(1 for _ in walk(cells[key])) for key in routes]
        heavy, light = routes if counts[0] >= counts[1] else routes[::-1]
        self.assertEqual((cells[heavy]["grade"], cells[light]["grade"]), ("large", "medium"))
        self.assert_strictly_larger(frames, heavy, light)
        # A broken tie is drawn larger by the smallest step a frame allows: two thirds, not three quarters.
        share = area(frames[heavy]) / (area(frames[heavy]) + area(frames[light]))
        self.assertAlmostEqual(share, 2 / 3, delta=.02)

    def test_written_grades_and_even_emphasis_keep_siblings_equal(self):
        plan, script, metro = requests_edition()
        event = script["events"]["header-stripped"]
        del event["featuredBeat"]
        ids = [f"cut:event:header-stripped/beat{i}" for i in (0, 1)]
        for beat in event["beats"]:
            beat["grade"] = "medium"
        cells, frames = self.frames(plan, script, metro)
        self.assertEqual([cells[key]["grade"] for key in ids], ["medium", "medium"])
        self.assertNotIn("tiedGrade", cells[ids[0]])
        for beat in event["beats"]:
            del beat["grade"]
        fragment = {"events": {"header-stripped": {"emphasisType": "equal"}}}
        script, errors = merge(script, [("regression.json", fragment)])
        self.assertEqual(errors, [])
        cells, frames = self.frames(plan, script, metro)
        self.assertEqual([cells[key]["grade"] for key in ids], ["medium", "medium"])
        page = frames["cut:event:header-stripped"]
        self.assertEqual((page["requestedType"], page["emphasisType"]), ("flat", "flat"))
        self.assertAlmostEqual(area(frames[ids[0]]), area(frames[ids[1]]), delta=area(frames[ids[0]]) * .02)

    def test_a_written_cover_grade_outranks_the_plan(self):
        plan, script, metro = requests_edition()
        script["covers"]["cut:route:repair"]["grade"] = "large"
        cells, frames = self.frames(plan, script, metro)
        self.assertEqual(cells["cut:route:repair"]["grade"], "large")
        self.assertEqual(cells["cut:route:regression"]["grade"], "medium")
        self.assert_strictly_larger(frames, "cut:route:repair", "cut:route:regression")

    def choose(self, js):
        run = subprocess.run([NODE, "-e", f"const CF = require({json.dumps(str(SCRIPTS / 'choose_frames.cjs'))});\n{js}"],
                             capture_output=True, text=True, check=True)
        return json.loads(run.stdout)

    @unittest.skipUnless(NODE, "needs Node.js")
    def test_the_chooser_never_draws_a_higher_grade_at_a_lower_grades_size(self):
        result = self.choose("""
const G = {small: 0, medium: 1, large: 2}, pages = [];
for (const grades of [['medium', 'medium', 'large', 'small'], ['medium', 'small', 'large', 'small'], ['large', 'medium']]) {
  const r = CF.chooseAll({root: {id: 'r', bands: [grades.map((g, i) => ({id: 'k' + i, grade: g}))]}});
  const areas = r.nodes.r.kids.map(k => r.nodes[k].box[2] * r.nodes[k].box[3]);
  pages.push({grades, areas, how: r.nodes.r.how});
}
process.stdout.write(JSON.stringify({pages, share: CF.TIE_SHARE}));""")
        self.assertEqual(result["share"], 1.02)
        order = ["small", "medium", "large"]
        for page in result["pages"]:
            with self.subTest(grades=page["grades"]):
                self.assertEqual((page["how"]["inversions"], page["how"]["ties"]), (0, 0))
                for i, a in enumerate(page["grades"]):
                    for j, b in enumerate(page["grades"]):
                        if order.index(a) > order.index(b):
                            self.assertGreater(page["areas"][i], page["areas"][j] * 1.02)


def png(w, h):
    image = Image.new("RGB", (w, h), "white")
    ImageDraw.Draw(image).rectangle((w * .2, h * .2, w * .8, h * .8), outline="black", width=6)
    data = io.BytesIO()
    image.save(data, "PNG")
    return {"src": "data:image/png;base64," + base64.b64encode(data.getvalue()).decode("ascii"), "w": w, "h": h}


def stage_of(w, h):
    """choose_frames.cjs stageOf: the page's area at the cut's aspect, clamped to the dictionary's 0.45..3.0."""
    aspect = min(3.0, max(.45, w / h))
    return [round(math.sqrt(276 * 400 * aspect), 2), round(math.sqrt(276 * 400 / aspect), 2)]


def split(node_id, box, kids):
    """A cut opened into kids stacked in its rectangle, each kid a (suffix, cell) pair."""
    x, y, w, h = box
    gap, step = 4, (h - 4 * (len(kids) - 1)) / len(kids)
    return {"stage": stage_of(w, h), "bands": [[
        {"id": f"{node_id}/{suffix}", "kind": "beat", "box": [x, round(y + i * (step + gap), 4), w, round(step, 4)],
         "grade": "medium", "pageMode": "in-place", "cell": cell} for i, (suffix, cell) in enumerate(kids)]]}


DETAILS = {"unknown": None, "cards": [{"title": "Transfer record", "locator": "notes#2", "excerpt": "It moved."}]}


def framing_page():
    """Narrow cuts with short Korean titles that open (+1), a transfer with a chip and sources, and a plain cut."""
    scenes = [("a", {"beat": "text", "text": "앞 장면."}), ("b", {"beat": "text", "text": "뒤 장면."})]
    pdf = {"id": "cut:root/pdf", "kind": "route", "box": [0, 0, 72, 160], "grade": "large", "pageMode": "in-place",
           "cell": {"head": "PDF 분석", "cap": "표를 읽는다.", "pic": "tall", "letter": .22, "side": "top",
                    "details": DETAILS}}
    pdf.update(split(pdf["id"], pdf["box"], scenes))
    bounds = {"id": "cut:root/bounds", "kind": "group", "box": [78, 0, 72, 160], "grade": "medium",
              "pageMode": "in-place", "cell": {"head": "자료 경계", "body": "밖으로 나가는 것."}}
    bounds.update(split(bounds["id"], bounds["box"], scenes))
    link = {"id": "cut:root/link", "kind": "link", "box": [156, 0, 120, 160], "grade": "small", "pageMode": "in-place",
            "goto": "cut:root/pdf", "cell": {"head": "PDF 분석", "linkKind": "transfer", "linkRoute": "읽기",
                                              "details": DETAILS}}
    note = {"id": "cut:root/note", "kind": "beat", "box": [0, 166, 276, 234], "grade": "medium",
            "pageMode": "in-place", "cell": {"beat": "text", "text": "남은 장면."}}
    return {"id": "cut:root", "kind": "root", "box": [0, 0, 276, 400], "stage": [276, 400], "grade": "large",
            "pageMode": "in-place", "cell": {"head": "자료 읽기"}, "bands": [[pdf, bounds, link, note]]}


def framing_reader(out, probe=""):
    strings = read(ASSETS / "strings.ko.json")
    payload = {"lang": "ko", "title": "자료 읽기", "subtitle": "test/repository", "pageMode": "in-place",
               "reader": {"pageMode": "in-place", "page": {"w": 276, "h": 400}, "maxDepth": 5},
               "root": framing_page(), "images": {"tall": png(300, 900)}, "lettering": "overlay", "strings": strings}
    css = (ASSETS / "reader.css").read_text(encoding="utf-8")
    font = base64.b64encode((ASSETS / "gaegu-bold.woff2").read_bytes()).decode("ascii")
    css += f'\n@font-face{{font-family:Gaegu;font-weight:700;src:url("data:font/woff2;base64,{font}") format("woff2")}}'
    values = {"lang": "ko", "title": "자료 읽기", "css": css, "js": (ASSETS / "reader.js").read_text(encoding="utf-8"),
              "data": json.dumps(payload, ensure_ascii=False).replace("<", "\\u003c")}
    page = re.sub(r"\{\{(lang|title|css|data|js)\}\}", lambda m: values[m[1]],
                  (ASSETS / "reader.html").read_text(encoding="utf-8"))
    out.write_text(page.replace("</body>", probe + "</body>"), encoding="utf-8")
    return out


def overlap(a, b):
    return (min(a["x"] + a["w"], b["x"] + b["w"]) - max(a["x"], b["x"]) > .5 and
            min(a["y"] + a["h"], b["y"] + b["h"]) - max(a["y"], b["y"]) > .5)


@unittest.skipUnless(READY, "needs Node.js 22 or later and a Chromium browser")
class ReaderFramingTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.reader = framing_reader(Path(cls.tmp.name) / "reader.html")
        cls.views = check_reader.measure(cls.reader, BROWSER, [(1280, 800), (390, 844)])

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def pages(self):
        return [view for view in self.views if view.get("via") in ("fit", "click")]

    def test_the_page_passes_the_reader_gate(self):
        problems, _ = check_reader.evaluate(self.views, 16)
        self.assertEqual(problems, [])

    def test_a_badge_never_covers_a_narrow_title_or_its_caption(self):
        seen = set()
        for view in self.pages():
            leaves = {leaf["id"]: leaf for leaf in view["state"]["leaves"]}
            for badge in view["state"]["badges"]:
                with self.subTest(viewport=view["viewport"], open=view["open"], cut=badge["id"]):
                    self.assertEqual(badge["covers"], [])
                    self.assertFalse(leaves[badge["id"]]["clipped"])
                    seen.add(badge["id"])
            if view["open"] is None:
                # Too narrow to keep its title beside the badge, the picture cut letters it under the badge.
                self.assertTrue(leaves["cut:root/pdf"]["badgeAbove"])
        self.assertEqual(seen, {"cut:root/pdf", "cut:root/bounds"})

    def test_the_page_around_an_opened_cut_is_grey(self):
        opened = [view for view in self.views if view.get("via") == "click"]
        self.assertTrue(opened)
        for view in opened:
            leaves = view["state"]["leaves"]
            with self.subTest(viewport=view["viewport"], open=view["open"]):
                self.assertTrue(any(leaf["dimmed"] for leaf in leaves))
                for leaf in leaves:
                    self.assertEqual(leaf["dimmedClass"], leaf["dimmed"], leaf["id"])
                    if leaf["rect"] and leaf["alpha"] >= .01:
                        self.assertEqual(leaf["cellDimmedClass"], leaf["dimmed"], leaf["id"])
        fit = [view for view in self.views if view.get("via") == "fit"]
        for view in fit:
            self.assertFalse(any(leaf["dimmedClass"] for leaf in view["state"]["leaves"]))

    def test_a_transfers_chip_and_sources_link_never_overlap(self):
        probe = """<script>
ComicReader.settle();
const state = ComicReader.state();
const link = state.leaves.find(leaf => leaf.id === 'cut:root/link');
const corner = state.corners.find(c => c.id === 'cut:root/link');
const out = document.createElement('pre'); out.id = 'probe-result';
out.textContent = JSON.stringify({link, corner});
document.body.append(out);
</script>"""
        seen = 0
        for width, height in ((1280, 800), (1920, 1080), (390, 844)):
            with self.subTest(viewport=(width, height)):
                reader = framing_reader(Path(self.tmp.name) / f"live-{width}.html", probe)
                run = subprocess.run([BROWSER, "--headless", "--disable-gpu", "--no-sandbox", "--hide-scrollbars",
                                      f"--window-size={width},{height}", "--user-data-dir=" + str(Path(self.tmp.name) / f"b{width}"),
                                      "--dump-dom", reader.as_uri()], capture_output=True, text=True, timeout=60, check=True)
                match = re.search(r'<pre id="probe-result">(.*?)</pre>', run.stdout, re.S)
                self.assertIsNotNone(match, run.stderr)
                result = json.loads(html.unescape(match[1]))
                chip, corner, cut = result["link"]["chip"], result["corner"], result["link"]["rect"]
                self.assertIsNotNone(chip)
                if corner is None or corner["hidden"]:
                    continue
                seen += 1
                self.assertEqual((corner["kind"], corner["left"]), ("source", True))
                self.assertFalse(overlap(chip, corner["rect"]), (chip, corner))
                self.assertGreaterEqual(corner["rect"]["x"], cut["x"])
                self.assertLessEqual(corner["rect"]["y"] + corner["rect"]["h"], cut["y"] + cut["h"] + .5)
        self.assertGreaterEqual(seen, 2)


if __name__ == "__main__":
    unittest.main()

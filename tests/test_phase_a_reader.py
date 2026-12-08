"""Phase A reader: one 276 x 400 page that splits in place. Every opened cut's children tile the cut's own rectangle
on the page, framed on a stage of the page's area at the cut's aspect; the chooser keeps the dictionary's emphasis
rules on every stage, and the reader gate opens every cut with a real click at every viewport, five levels deep, and
closes each again with Escape."""
import base64
import inspect
import json
import math
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / ".agents" / "skills" / "manga"
SCRIPTS = SKILL / "scripts"
ASSETS = SKILL / "assets" / "reader"
sys.path.insert(0, str(SCRIPTS))

import check_reader  # noqa: E402

NODE = shutil.which("node")
CHOOSER = SCRIPTS / "choose_frames.cjs"
PAGE = (276, 400)
STAGE_AREA = PAGE[0] * PAGE[1]
STAGE_GAP = 8
ROUTE_QUESTION = "How deep does the record go?"
LEG_KINDS = ("fixes", "depends_on", "tested_change_published")
# Every leg kind a Metro record writes, snake_case as metro.md spells them.
ALL_LEG_KINDS = ("calls", "implements", "depends_on", "composes", "reads", "writes", "guards", "contrast", "tradeoff",
                 "triggers", "routes_to", "followup", "same_surface", "tested_by", "fixes", "reverts", "reapplies",
                 "proposes_to_fix", "review_dismissed", "published_in", "cross_reference", "addressed_by", "ported_to",
                 "merge_commit", "chronology", "included_in_merged_pr", "tested_change_published", "alternative",
                 "git_parent", "pr_commit", "reviewed_revision", "audits", "ref_beforeCommit", "ref_afterCommit",
                 "thread_event")
VIEWPORTS = [(1280, 800), (1440, 900), (1920, 1080), (390, 844), (320, 568)]
DESKTOP = [v for v in VIEWPORTS if v[0] > check_reader.NARROW_PX]
GRADES = ("small", "medium", "large")


def choose(root):
    """frames.json for a tree, through the chooser's own command line."""
    result = subprocess.run([NODE, str(CHOOSER)], input=json.dumps({"root": root}), capture_output=True,
                            text=True, encoding="utf-8", check=True)
    return json.loads(result.stdout), result.stderr


def node(script, payload=None):
    """Run a Node snippet with the chooser as CF and its dictionary as dict, L and K; returns its JSON output."""
    prelude = (f"const CF = require({json.dumps(str(CHOOSER))}); const dict = CF.loadDictionary(); const {{L, K}} = dict;\n"
               "const job = JSON.parse(require('fs').readFileSync(0, 'utf8') || 'null');\n"
               "const poolOf = n => n <= 4 ? L.innerOptions(L.PW, L.PH, L.PG[0]).filter(o => o.rc.length === n).map(o => o.t)"
               " : dict.seeds.filter(s => s.n === n).map(s => s.tree);\n")
    result = subprocess.run([NODE, "-e", prelude + script], input=json.dumps(payload), capture_output=True,
                            text=True, encoding="utf-8", check=True)
    return json.loads(result.stdout)


def deep_tree(levels=5):
    """A comic whose last cut opens again in every opened cut, five levels below the page, with mixed grades."""
    def scene(path, depth):
        n = 3 if depth % 2 == 0 else 2
        kids = []
        for i in range(n):
            kid_id = f"{path}/s{i}"
            if i == n - 1 and depth < levels:
                kids.append(scene(kid_id, depth + 1))
            else:
                kids.append({"id": kid_id, "grade": GRADES[i % 3], "head": f"Scene {depth + 1}.{i + 1}",
                             "cap": f"What happens at step {depth + 1}.{i + 1}."})
        node_ = {"id": path, "grade": "medium", "head": f"Level {depth}" if depth else "Five clicks deep",
                 "cap": f"Open level {depth + 1}.", "bands": [kids]}
        if depth == 2:
            node_["emphasisType"] = "gyeol"
        if depth == 3:
            node_["head"] = "Level 2"   # titled like the cut it opens from
        return node_
    return scene("cut:root", 0)


def walk(tree, depth=0):
    yield tree, depth
    for band in tree.get("bands", []):
        for kid in band:
            yield from walk(kid, depth + 1)


def kids_of(n):
    return [kid for band in n.get("bands", []) for kid in band]


def live_leaves(tree, open_ids):
    """The cuts on the page in Z (reading) order with the cuts in open_ids split open."""
    out = []

    def visit(n):
        if kids_of(n) and (n is tree or n["id"] in open_ids):
            for kid in kids_of(n):
                visit(kid)
        else:
            out.append(n["id"])
    visit(tree)
    return out


def question_of(n):
    """The fixture's own questions: every opened level from the second asks one, and so does every first cut."""
    if n.get("bands"):
        level = n["id"].count("/")
        return f"What opens inside level {level}?" if level >= 2 else None
    return f"What is inside {n['head']}?" if n["id"].endswith("/s0") else None


def strings(lang):
    return json.loads((ASSETS / ("strings.ko.json" if lang == "ko" else "strings.json")).read_text(encoding="utf-8"))


def reader_html(tree, frames, out, lang="en"):
    """A reader built from the template the way build_reader.py builds one, over the chooser's frames."""
    nodes = frames["nodes"]
    legs = [{"from": "a", "to": "b", "kind": kind, "question": "What changed?", "evidence": ["src-1"]} for kind in LEG_KINDS]

    def data(n, depth):
        rec = nodes[n["id"]]
        kids = kids_of(n)
        d = {"id": n["id"], "kind": "root" if depth == 0 else "event" if kids else "beat", "box": rec["box"],
             "grade": rec["grade"], "pageMode": rec["pageMode"],
             "cell": {"head": n["head"], "cap": n["cap"], "routeQuestion": ROUTE_QUESTION, "legs": legs}}
        if question_of(n):
            d["cell"]["question"] = question_of(n)
        if kids:
            d["stage"] = rec["stage"]
            d["bands"] = [[data(kid, depth + 1) for kid in kids]]
        else:
            d["cell"]["beat"] = "pic"
        return d

    payload = {
        "lang": lang, "title": "Five clicks deep", "subtitle": "test/repository  ·  synthetic",
        "reader": {"page": {"w": PAGE[0], "h": PAGE[1]}, "maxDepth": 5}, "pageMode": frames["pageMode"],
        "root": data(tree, 0), "images": {}, "lettering": "overlay",
        "strings": strings(lang),
        "metro": {"mode": "history", "repository": "test/repository", "depthProfile": "deep", "leafGrain": "step",
                  "routes": [{"id": "r", "title": "Route", "question": "How deep does the record go?",
                              "stops": ["a", "b"], "legs": legs}],
                  "transfers": [{"station": "b", "routes": ["r"]}],
                  "coverage": {"window": {"from": "2025-01-01"}, "examined": ["a"], "gap": "none", "omitted": []},
                  "claims": {"c1": "A claim."}, "unknowns": [{"id": "u1", "text": "Not known."}]},
    }
    css = (ASSETS / "reader.css").read_text(encoding="utf-8")
    font = base64.b64encode((ASSETS / "gaegu-bold.woff2").read_bytes()).decode("ascii")
    css += f'\n@font-face{{font-family:Gaegu;font-weight:700;src:url("data:font/woff2;base64,{font}") format("woff2")}}'
    values = {"lang": lang, "title": "Five clicks deep", "css": css, "js": (ASSETS / "reader.js").read_text(encoding="utf-8"),
              "data": json.dumps(payload, ensure_ascii=False).replace("<", "\\u003c")}
    template = (ASSETS / "reader.html").read_text(encoding="utf-8")
    out.write_text(re.sub(r"\{\{(lang|title|css|data|js)\}\}", lambda m: values[m[1]], template), encoding="utf-8")
    return out


@unittest.skipUnless(NODE, "needs Node.js")
class ChooserTest(unittest.TestCase):
    def test_finding_2_keeps_importance_order_on_the_page(self):
        grades = ["small", "large", "medium", "small"]
        frames, _ = choose({"id": "cut:root", "bands": [[{"id": f"p{i}", "grade": g} for i, g in enumerate(grades)]]})
        areas = [frames["nodes"][f"p{i}"]["box"][2] * frames["nodes"][f"p{i}"]["box"][3] for i in range(4)]
        rank = [GRADES.index(g) for g in grades]
        inverted = [(i, j) for i in range(4) for j in range(4) if rank[i] > rank[j] and areas[i] < areas[j] - 1e-3]
        self.assertEqual(inverted, [], areas)
        how = frames["nodes"]["cut:root"]["how"]
        self.assertTrue(how["monoOk"])
        self.assertEqual(how["inversions"], 0)

    def test_no_inversion_whenever_any_dictionary_frame_avoids_it(self):
        # A node is framed with an order-keeping frame, or, when no frame in the pool keeps the order, left unframed
        # and reported; the chooser never settles for an inverted layout silently.
        stats = node("""
          const G = ['small', 'medium', 'large'], out = {cases: 0, framed: 0, flagged: [], lies: [], avoidable: [], unframed: [], unframedLies: []};
          for (let n = 2; n <= 5; n++) for (let m = 0; m < 3 ** n; m++) {
            const grades = Array.from({length: n}, (_, i) => Math.floor(m / 3 ** i) % 3);
            const r = CF.chooseAll({root: {id: 'r', bands: [grades.map((g, i) => ({id: 'k' + i, grade: G[g]}))]}}, dict);
            const rec = r.nodes.r;
            const keeps = poolOf(n).some(code => CF.inversions(CF.pageCells(dict, code).map(c => c.w * c.h), grades) === 0);
            out.cases++;
            if (!rec.frame) {
              out.unframed.push(grades);
              if (rec.how.monoOk !== false || keeps || r.nodes.k0) out.unframedLies.push(grades);
              continue;
            }
            out.framed++;
            const inv = CF.inversions(grades.map((_, i) => r.nodes['k' + i].box[2] * r.nodes['k' + i].box[3]), grades);
            if (inv && rec.how.monoOk) out.lies.push(grades);
            if (!inv) continue;
            out.flagged.push(grades);
            if (keeps) out.avoidable.push(grades);
          }
          process.stdout.write(JSON.stringify(out));""")
        self.assertEqual(stats["cases"], 9 + 27 + 81 + 243)
        self.assertEqual(stats["lies"], [])
        self.assertEqual(stats["avoidable"], [])
        self.assertEqual(stats["unframedLies"], [])
        self.assertEqual(stats["flagged"], [], "an inverted layout was chosen instead of leaving the node unframed")
        self.assertEqual(stats["framed"] + len(stats["unframed"]), stats["cases"])
        self.assertGreater(stats["framed"], len(stats["unframed"]))

    def test_a_requested_emphasis_type_wins_whenever_the_dictionary_has_one(self):
        stats = node("""
          const out = {possible: 0, misses: [], unrecorded: []};
          for (const t of L.TYPES.map(x => x.id)) for (let n = 2; n <= 6; n++) {
            const r = CF.chooseAll({root: {id: 'r', emphasisType: t, bands: [Array.from({length: n}, (_, i) => ({id: 'k' + i, grade: 'medium'}))]}}, dict);
            const rec = r.nodes.r;
            if (rec.requestedType !== t || rec.how.typeMatch !== (rec.emphasisType === t)) out.unrecorded.push([t, n]);
            if (!poolOf(n).some(code => CF.emphasisOf(L, CF.pageCells(dict, code)).type === t)) continue;
            out.possible++;
            if (rec.emphasisType !== t) out.misses.push([t, n, rec.emphasisType]);
          }
          process.stdout.write(JSON.stringify(out));""")
        self.assertEqual(stats["unrecorded"], [])
        self.assertEqual(stats["misses"], [])
        self.assertGreaterEqual(stats["possible"], 30)

    def test_an_unknown_emphasis_type_is_reported_not_guessed(self):
        frames, stderr = choose({"id": "cut:root", "emphasisType": "zigzag",
                                 "bands": [[{"id": "a", "grade": "medium"}, {"id": "b", "grade": "medium"}]]})
        self.assertIsNone(frames["nodes"]["cut:root"]["requestedType"])
        self.assertIn('unknown emphasisType "zigzag"', stderr)

    def test_every_opened_cut_is_tiled_in_place_by_its_stage_frame(self):
        tree = deep_tree()
        frames, _ = choose(tree)
        nodes = frames["nodes"]
        self.assertEqual((frames["schema"], frames["pageMode"], frames["page"]),
                         ("manga/metro-comic-frames/v1", "in-place", {"w": PAGE[0], "h": PAGE[1]}))
        self.assertEqual(nodes["cut:root"]["box"], [0, 0, PAGE[0], PAGE[1]])
        self.assertEqual(nodes["cut:root"]["stage"], list(PAGE))
        self.assertEqual(max(rec["depth"] for rec in nodes.values()), 6)
        opened = {node_id: rec for node_id, rec in nodes.items() if rec["kids"]}
        self.assertEqual(sorted(rec["depth"] for rec in opened.values()), [0, 1, 2, 3, 4, 5])
        self.assertTrue(all("stage" not in rec for rec in nodes.values() if not rec["kids"]))
        # each frame is measured on the cut's own stage, with the dictionary drawn at that stage's size
        checked = node("""
          process.stdout.write(JSON.stringify(Object.fromEntries(Object.entries(job).map(([id, rec]) => {
            const at = CF.dictAt(dict, rec.stage), cells = CF.pageCells(at, rec.frame), e = CF.emphasisOf(at.L, cells);
            return [id, {violations: CF.nestingViolations(CF.parseCode(rec.frame, K.RAT)), type: e.type, marks: e.marks, sig: e.sig,
                         cells: cells.map(c => [c.x, c.y, c.w, c.h])}];
          }))));""", opened)
        for node_id, rec in opened.items():
            with self.subTest(node_id):
                px, py, pw, ph = rec["box"]
                stage_w, stage_h = rec["stage"]
                sx, sy = pw / stage_w, ph / stage_h
                self.assertEqual(rec["pageMode"], "in-place")
                self.assertEqual(rec["gap"], STAGE_GAP)
                self.assertAlmostEqual(rec["localGap"], STAGE_GAP * min(sx, sy), places=3)
                self.assertAlmostEqual(sx, sy, delta=1e-3 * sx, msg="the stage has the cut's own shape")
                self.assertEqual(checked[node_id]["violations"], [])
                self.assertEqual((rec["emphasisType"], rec["marks"], rec["sig"]),
                                 (checked[node_id]["type"], checked[node_id]["marks"], checked[node_id]["sig"]))
                self.assertEqual(len(rec["sig"]), len(rec["kids"]))
                for key in ("dist", "cost", "typeMatch", "monoOk"):
                    self.assertIn(key, rec["how"])
                kids = [nodes[kid] for kid in rec["kids"]]
                self.assertTrue(all(kid["depth"] == rec["depth"] + 1 and kid["parent"] == node_id for kid in kids))
                for kid, cell in zip(kids, checked[node_id]["cells"]):
                    # the child's stage box is the frame's cell, and its box is that cell carried onto the page
                    self.assertTrue(all(abs(a - b) <= 1e-2 for a, b in zip(kid["stageBox"], cell)), (kid["stageBox"], cell))
                    sb = kid["stageBox"]
                    want = [px + sb[0] * sx, py + sb[1] * sy, sb[2] * sx, sb[3] * sy]
                    self.assertTrue(all(abs(a - b) <= 1e-2 for a, b in zip(kid["box"], want)), (kid["box"], want))
                # the children tile the cut's own rectangle on the page: every edge of it, all of it but the gutters
                boxes = [kid["box"] for kid in kids]
                self.assertAlmostEqual(min(b[0] for b in boxes), px, delta=1e-2)
                self.assertAlmostEqual(min(b[1] for b in boxes), py, delta=1e-2)
                self.assertAlmostEqual(max(b[0] + b[2] for b in boxes), px + pw, delta=1e-2)
                self.assertAlmostEqual(max(b[1] + b[3] for b in boxes), py + ph, delta=1e-2)
                self.assertGreater(sum(b[2] * b[3] for b in boxes), 0.9 * pw * ph)
                for i, a in enumerate(boxes):
                    for b in boxes[i + 1:]:
                        self.assertFalse(min(a[0] + a[2], b[0] + b[2]) > max(a[0], b[0]) + 1e-3
                                         and min(a[1] + a[3], b[1] + b[3]) > max(a[1], b[1]) + 1e-3, (a, b))
                # non-strict order: a more important child never has less area than a less important sibling
                rank = [GRADES.index(kid["grade"]) for kid in kids]
                area = [b[2] * b[3] for b in boxes]
                inverted = [(i, j) for i in range(len(kids)) for j in range(len(kids)) if rank[i] > rank[j] and area[i] < area[j] - 1e-3]
                self.assertEqual(inverted, [])
        self.assertEqual(nodes["cut:root/s2/s1"]["requestedType"], "gyeol")
        self.assertEqual({rec["grade"] for rec in nodes.values()}, {"small", "medium"})

    def test_every_opened_stage_is_the_page_area_at_its_cuts_own_aspect_five_levels_deep(self):
        frames, _ = choose(deep_tree())
        nodes = frames["nodes"]
        opened = [rec for rec in nodes.values() if rec["kids"] and rec["depth"]]
        self.assertEqual(sorted(rec["depth"] for rec in opened), [1, 2, 3, 4, 5])
        aspects = set()
        for rec in opened:
            with self.subTest(depth=rec["depth"]):
                _, _, w, h = rec["box"]
                stage_w, stage_h = rec["stage"]
                ar = min(3.0, max(0.45, w / h))
                self.assertAlmostEqual(stage_w, math.sqrt(STAGE_AREA * ar), delta=0.0051)
                self.assertAlmostEqual(stage_h, math.sqrt(STAGE_AREA / ar), delta=0.0051)
                self.assertAlmostEqual(stage_w / stage_h, w / h, delta=1e-3 * w / h)
                self.assertAlmostEqual(stage_w * stage_h / STAGE_AREA, 1, places=4)
                aspects.add(round(stage_w / stage_h, 1))
        self.assertGreater(len(aspects), 1, "the fixture opens cuts of more than one shape")


class LegLabelTest(unittest.TestCase):
    def test_every_leg_kind_has_a_plain_label_in_both_languages(self):
        en, ko = strings("en")["legs"], strings("ko")["legs"]
        self.assertEqual(set(en), set(ko))
        for kind in ALL_LEG_KINDS:
            with self.subTest(kind):
                self.assertIn(kind, en)
                self.assertIn(kind, ko)
                self.assertNotIn("_", en[kind] + ko[kind])
                self.assertRegex(ko[kind], "[가-힣]")
        self.assertEqual(strings("en")["ui"]["depthBadge"], "+{n}")
        self.assertEqual(strings("ko")["ui"]["depthBadge"], "+{n}")


def click_view(**manga_overrides):
    """A measured click view of a cut opened in place, healthy unless overridden."""
    manga = {"pageMode": "in-place", "activePageId": "p", "parentVisible": False, "parentFaceVisible": False,
             "activeChildIds": ["p/a", "p/b"], "visibleCutIds": ["p/a", "p/b"], "dimmedContextCount": 2,
             "focusScreenShare": 0.86, "stage": [276, 400]}
    view = {"viewport": [1280, 800], "open": "p", "via": "click", "parent": "root", "depth": 1, "box": [0, 0, 138, 200],
            "kids": ["p/a", "p/b"], "siblings": 1, "clickOpened": True, "escapeOk": True, "faceRestored": True,
            "path": {"segments": 3, "leaves": ["q", "p/a", "p/b", "r"]},
            "state": {"leaves": [{"id": kid, "parent": "p", "visible": True, "clipped": False, "overflow": [],
                                  "sizes": {"cap": [17.2]}, "base": 17.2} for kid in ("p/a", "p/b")],
                      "errors": [], "fonts": ["Gaegu"], "header": {"overflow": False, "sizes": {}},
                      "chrome": {"hudOverlaps": 0, "overlaps": [], "overflowX": 0}},
            "manga": manga}
    for key, value in manga_overrides.items():
        if key in view and key not in manga:
            view[key] = value
        else:
            manga[key] = value
    return view


class InPlaceGateRulesTest(unittest.TestCase):
    """Each in-place rule of check_reader fails the view that breaks it, and only that view."""

    def test_a_healthy_in_place_view_passes(self):
        problems, summary = check_reader.evaluate([click_view()], 16)
        self.assertEqual(problems, [])
        self.assertEqual(summary[0]["focusScreenShare"], 0.86)

    def test_each_in_place_rule_reports(self):
        cases = {
            "did not open it": {"clickOpened": False},
            "not in place": {"pageMode": "independent"},
            "face of an opened cut stays on screen": {"parentFaceVisible": True},
            "in place of its own cuts": {"activeChildIds": ["root/x", "root/y"], "visibleCutIds": ["root/x", "root/y"]},
            "cuts of p are off screen": {"visibleCutIds": ["p/a"]},
            "the zoom stopped short": {"focusScreenShare": 0.051},
            "no dimmed cut stays around p": {"dimmedContextCount": 0},
            "Escape did not return to root": {"escapeOk": False},
            "without bringing its face back": {"faceRestored": False},
            "the reading path draws 2 steps through 4 cuts": {"path": {"segments": 2, "leaves": ["q", "p/a", "p/b", "r"]}},
        }
        for expected, override in cases.items():
            with self.subTest(expected):
                problems, _ = check_reader.evaluate([click_view(**override)], 16)
                self.assertTrue(any(expected in line for line in problems), problems)
                self.assertEqual(len(problems), 1, problems)

    def test_a_cut_alone_in_its_parent_needs_no_dimmed_context(self):
        problems, _ = check_reader.evaluate([click_view(dimmedContextCount=0, siblings=0)], 16)
        self.assertEqual(problems, [])


BROWSER = check_reader.find_browser()
READY = bool(NODE and BROWSER and check_reader.node_ready())


@unittest.skipUnless(READY, "needs Node.js 22 or later and a Chromium browser")
class RealClickGateTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.tree = deep_tree()
        cls.frames, _ = choose(cls.tree)
        cls.reader = reader_html(cls.tree, cls.frames, Path(cls.tmp.name) / "reader.html")
        cls.views = check_reader.measure(cls.reader, BROWSER, VIEWPORTS)
        cls.by_id = {n["id"]: n for n, _ in walk(cls.tree)}
        cls.openable = sorted(n["id"] for n, depth in walk(cls.tree) if depth and n.get("bands"))

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def at(self, viewport, via):
        return [view for view in self.views if tuple(view["viewport"]) == viewport and view.get("via") == via]

    def test_the_clean_reader_passes_the_16px_gate_at_every_viewport(self):
        problems, summary = check_reader.evaluate(self.views, 16)
        self.assertEqual(problems, [])
        for row in summary:
            if row["kind"] != "focus" and int(row["view"].split("x")[0]) > check_reader.NARROW_PX:
                self.assertGreaterEqual(row["smallestBodyPx"], 16, row)

    def test_every_openable_cut_splits_in_place_five_levels_deep_at_every_viewport(self):
        self.assertEqual(len(self.openable), 5)
        for viewport in VIEWPORTS:
            clicks = self.at(viewport, "click")
            with self.subTest(viewport=viewport):
                self.assertEqual(sorted(view["open"] for view in clicks), self.openable)
                self.assertEqual(max(view["depth"] for view in clicks), 5)
                for view in clicks:
                    manga, chrome, cut = view["manga"], view["state"]["chrome"], self.by_id[view["open"]]
                    self.assertTrue(view["clickOpened"], view["open"])
                    self.assertTrue(view["point"]["centre"], view["point"])
                    self.assertEqual(manga["pageMode"], "in-place")
                    self.assertEqual((manga["activePageId"], manga["focusId"]), (view["open"], view["open"]))
                    self.assertEqual(manga["stackIds"][-2], view["parent"])
                    self.assertEqual(manga["depth"], view["depth"])
                    # the cut's face is gone and its own children alone fill its rectangle, all of them on screen
                    self.assertFalse(manga["parentFaceVisible"])
                    self.assertFalse(manga["parentVisible"])
                    self.assertNotIn(view["open"], manga["allLiveLeafIds"])
                    self.assertEqual(manga["activeChildIds"], [kid["id"] for kid in kids_of(cut)])
                    self.assertEqual(manga["visibleCutIds"], manga["activeChildIds"])
                    # the rest of the page stays as dimmed context, in one Z-order reading path
                    self.assertGreaterEqual(manga["dimmedContextCount"], 1)
                    self.assertEqual(manga["allLiveLeafIds"], live_leaves(self.tree, set(manga["stackIds"])))
                    self.assertEqual(view["path"]["segments"], len(manga["allLiveLeafIds"]) - 1)
                    dimmed = [leaf for leaf in view["state"]["leaves"] if leaf["dimmed"]]
                    self.assertEqual({leaf["id"] for leaf in dimmed},
                                     set(manga["allLiveLeafIds"]) - set(manga["activeChildIds"]))
                    self.assertGreaterEqual(manga["focusScreenShare"], check_reader.MIN_SHARE)
                    self.assertEqual(chrome["hudOverlaps"], 0, chrome["overlaps"])
                    self.assertEqual(chrome["overflowX"], 0)
                    self.assertTrue(view["escapeOk"], view["open"])
                    self.assertTrue(view["faceRestored"], view["open"])

    def test_the_zoom_follows_the_cut_down_with_no_cap(self):
        for viewport in DESKTOP:
            clicks = sorted(self.at(viewport, "click"), key=lambda view: view["depth"])
            with self.subTest(viewport=viewport):
                zooms = [view["manga"]["zoomOverPage"] for view in clicks]
                self.assertEqual(zooms, sorted(zooms), "every level zooms in further")
                for view in clicks:
                    # the opened cut fills the view: CONFIG.fill (0.86) of it, more only to keep a tall cut at 16 px
                    self.assertGreaterEqual(view["manga"]["focusScreenShare"], 0.8, view["open"])
                    self.assertLessEqual(view["manga"]["focusScreenShare"], 0.97, view["open"])
                # five levels down the cut is a sliver of the page, and the camera goes all the way in
                self.assertGreater(clicks[-1]["manga"]["zoomOverPage"], 4)
                self.assertGreater(clicks[-1]["manga"]["zoomOverPage"], 2 * clicks[0]["manga"]["zoomOverPage"])

    def test_narrow_viewports_read_each_cut_in_focus_at_16px_without_clipping(self):
        for viewport in VIEWPORTS:
            if viewport[0] > check_reader.NARROW_PX:
                self.assertEqual(self.at(viewport, "focus"), [])
                continue
            with self.subTest(viewport=viewport):
                fit = self.at(viewport, "fit")[0]["state"]["chrome"]
                self.assertEqual((fit["hudOverlaps"], fit["overflowX"]), (0, 0))
                for view in self.at(viewport, "click"):
                    chrome = view["state"]["chrome"]
                    self.assertEqual((chrome["hudOverlaps"], chrome["overflowX"]), (0, 0), view["open"])
                focused = self.at(viewport, "focus")
                pages = 1 + len(self.openable)
                self.assertEqual(len(focused), sum(len(kids_of(n)) for n, _ in walk(self.tree) if n.get("bands")))
                self.assertGreaterEqual(len({view["open"] for view in focused}), pages)
                self.assertTrue(any(view["focusVia"] == "tap" for view in focused))
                for view in focused:
                    card = view["state"]["focusCard"]
                    self.assertTrue(view["focusOpened"] and view["focusClosed"], view["focus"])
                    self.assertFalse(card["clipped"], card["overflow"])
                    self.assertEqual(card["overflowX"], 0)
                    body = [px for role in check_reader.BODY_ROLES for px in card["sizes"].get(role, [])]
                    self.assertTrue(body)
                    self.assertGreaterEqual(min(body), 16)

    def test_each_click_asks_the_cuts_question_over_a_stage_shaped_like_it(self):
        nodes = self.frames["nodes"]
        legs = [strings("en")["legs"][kind] for kind in LEG_KINDS]
        for viewport in VIEWPORTS:
            for view in self.at(viewport, "click"):
                with self.subTest(viewport=viewport, cut=view["open"]):
                    stage, (_, _, w, h) = view["manga"]["stage"], view["box"]
                    self.assertEqual(stage, nodes[view["open"]]["stage"])
                    self.assertEqual(view["state"]["stage"], stage)
                    self.assertAlmostEqual(stage[0] / stage[1], min(3.0, max(0.45, w / h)), delta=0.005 * w / h)
                    asked = question_of(self.by_id[view["open"]]) or ROUTE_QUESTION
                    ask = view["state"]["ask"]
                    self.assertTrue(ask["shown"])
                    self.assertEqual(ask["question"], f"Q. {asked}")
                    self.assertEqual(ask["legs"], legs)
                    if viewport[0] > 760:
                        # the question sits in the top bar, beside the breadcrumb
                        self.assertLess(ask["rect"]["y"], 20)
            fit = self.at(viewport, "fit")[0]["state"]
            self.assertFalse(fit["ask"]["shown"])

    def test_breadcrumbs_never_repeat_a_label_side_by_side(self):
        deepest = None
        for view in self.views:
            if view.get("via") not in ("fit", "click"):
                continue
            crumbs = view["state"]["crumbs"]
            self.assertTrue(all(a != b for a, b in zip(crumbs, crumbs[1:])), crumbs)
            if view.get("depth") == 5:
                deepest = crumbs
        # level 3 is titled like level 2, so its crumb takes its caption
        self.assertEqual(deepest, ["Five clicks deep", "Level 1", "Level 2", "Open level 4.", "Level 4", "Level 5"])

    def test_a_cut_that_opens_wears_a_plus_n_corner_pill(self):
        nodes = self.frames["nodes"]
        for viewport in VIEWPORTS:
            for view in self.at(viewport, "fit") + self.at(viewport, "click"):
                state = view["state"]
                opens = {leaf["id"]: leaf for leaf in state["leaves"] if leaf["opens"] and leaf["active"]}
                with self.subTest(viewport=viewport, cut=view["open"]):
                    self.assertEqual(sorted(badge["id"] for badge in state["badges"]), sorted(opens))
                    for badge in state["badges"]:
                        depth = nodes[badge["id"]]["depth"]
                        self.assertEqual(badge["text"], f"+{6 - depth}")
                        cut, pill = opens[badge["id"]]["rect"], badge["rect"]
                        # inside the cut's top-right corner, clear of the cut's centre where reading numbers sit,
                        # and clear of its lettering
                        self.assertGreaterEqual(pill["x"], cut["x"] + cut["w"] / 2)
                        self.assertGreaterEqual(pill["y"], cut["y"])
                        self.assertLessEqual(pill["x"] + pill["w"], cut["x"] + cut["w"])
                        self.assertLessEqual(pill["y"] + pill["h"], cut["y"] + cut["h"] / 2)
                        self.assertEqual(badge["covers"], [])

    def test_desktop_fits_sit_centred_and_move_only_to_clear_the_mini_map(self):
        for viewport in DESKTOP:
            fit = self.at(viewport, "fit")[0]["state"]
            with self.subTest(viewport=viewport):
                self.assertEqual((fit["insets"]["l"], fit["insets"]["r"]), (20, 20))
                self.assertAlmostEqual(fit["framed"]["x"] + fit["framed"]["w"] / 2, viewport[0] / 2, delta=1)
            for view in self.at(viewport, "click"):
                state = view["state"]
                framed, mini = state["framed"], state["chrome"]["rects"]["mini"]
                right, bottom = framed["x"] + framed["w"], framed["y"] + framed["h"]
                with self.subTest(viewport=viewport, cut=view["open"]):
                    # 8 px clear of the mini-map's columns or of its rows
                    self.assertTrue(right + 8 <= mini["x"] + 1 or bottom + 8 <= mini["y"] + 1, (framed, mini))
                    if state["insets"]["r"] != state["insets"]["l"]:
                        # moved left: centred at this size, it would have run into the mini-map's columns
                        self.assertGreater(viewport[0] / 2 + framed["w"] / 2 + 8, mini["x"] - 1)
                    else:
                        self.assertAlmostEqual(framed["x"] + framed["w"] / 2, viewport[0] / 2, delta=1)

    def test_phones_give_the_page_the_screen_width_under_a_one_row_toolbar(self):
        for viewport, least in (((390, 844), 360), ((320, 568), 250)):
            fit = self.at(viewport, "fit")[0]["state"]
            with self.subTest(viewport=viewport):
                self.assertEqual((fit["insets"]["l"], fit["insets"]["r"]), (8, 8))
                self.assertGreaterEqual(fit["framed"]["w"], least)
                self.assertAlmostEqual(fit["framed"]["x"] + fit["framed"]["w"] / 2, viewport[0] / 2, delta=1)
        for view in self.views:
            if view.get("via") in ("fit", "click"):
                with self.subTest(viewport=view["viewport"], cut=view["open"]):
                    self.assertTrue(view["state"]["chrome"]["hudOneRow"])
                    self.assertLessEqual(view["state"]["chrome"]["rects"]["hud"]["h"], 60)

    def test_focused_reading_asks_the_cuts_question_or_the_opened_cuts(self):
        seen = set()
        for viewport in VIEWPORTS[3:]:
            for view in self.at(viewport, "focus"):
                cut, opened = self.by_id[view["focus"]], self.by_id[view["open"]]
                asked = question_of(cut) or question_of(opened) or ROUTE_QUESTION
                with self.subTest(viewport=viewport, cut=view["focus"]):
                    self.assertEqual(view["state"]["focusCard"]["question"], f"Q. {asked}")
                seen.add("own" if question_of(cut) else "page" if question_of(opened) else "route")
        self.assertEqual(seen, {"own", "page", "route"})

    def test_a_korean_page_labels_its_leg_kinds_in_korean(self):
        reader = reader_html(self.tree, self.frames, Path(self.tmp.name) / "reader-ko.html", lang="ko")
        views = check_reader.measure(reader, BROWSER, [(1280, 800)])
        problems, _ = check_reader.evaluate(views, 16)
        self.assertEqual(problems, [])
        labels = [strings("ko")["legs"][kind] for kind in LEG_KINDS]
        clicks = [view for view in views if view.get("via") == "click"]
        self.assertEqual(len(clicks), 5)
        for view in clicks:
            self.assertEqual(view["state"]["ask"]["legs"], labels)

    def mutant(self, name, old, new, viewports):
        html = self.reader.read_text(encoding="utf-8")
        self.assertEqual(html.count(old), 1, old)
        broken = Path(self.tmp.name) / name
        broken.write_text(html.replace(old, new), encoding="utf-8")
        views = check_reader.measure(broken, BROWSER, viewports, settle_ms=400)
        problems, _ = check_reader.evaluate(views, 16)
        return problems

    def test_a_broken_click_handler_fails_the_gate_at_each_viewport(self):
        viewports = [(1440, 900), (390, 844)]
        problems = self.mutant("no-click.html", "function commit(cut) {", "function commit(cut) { return;", viewports)
        for w, h in viewports:
            self.assertTrue(any(line.startswith(f"{w}x{h}") and "a real click on" in line for line in problems), problems)

    def test_an_opened_cut_that_keeps_its_face_fails_the_gate(self):
        problems = self.mutant(
            "face.html",
            "if (!kids.length || o < .995) { const n = cutOf(node); emit(n, a * (kids.length ? faceAlpha(o) : 1) * dimOf(n, isDim(node) ? 1 : 0), e, now); }",
            "if (node !== ROOT) { const n = cutOf(node); emit(n, a * dimOf(n, isDim(node) ? 1 : 0), e, now); }",
            [(1280, 800)])
        self.assertTrue(any("face of an opened cut stays on screen" in line for line in problems), problems)

    def test_a_capped_zoom_fails_the_gate(self):
        viewports = [(1280, 800), (1920, 1080)]
        problems = self.mutant("cap.html", "sBase = s; frameCam =", "sBase = s = Math.min(s, rootFit() * 1.5); frameCam =",
                               viewports)
        for w, h in viewports:
            self.assertTrue(any(line.startswith(f"{w}x{h}") and "the zoom stopped short" in line for line in problems), problems)

    def test_a_reader_that_drops_the_page_around_an_opened_cut_fails_the_gate(self):
        problems = self.mutant("no-context.html", "  dim: .14,", "  dim: 0,", [(1440, 900)])
        self.assertTrue(any("no dimmed cut stays around" in line for line in problems), problems)

    def test_a_reader_that_frames_every_cut_on_the_first_pages_stage_fails_the_gate(self):
        problems = self.mutant("one-stage.html", "const s = P && P.stage;", "const s = null;", [(1280, 800)])
        self.assertTrue(any("not the shape of its cut" in line for line in problems), problems)


@unittest.skipUnless(READY, "needs Node.js 22 or later and a Chromium browser")
class RequestsExampleTest(unittest.TestCase):
    def test_the_requests_edition_split_in_place_passes_at_16px_everywhere(self):
        import artwork
        import build_reader
        import frame_tree

        edition = ROOT / "examples" / "requests"
        with tempfile.TemporaryDirectory() as tmp:
            art = Path(tmp) / "illustration"
            shutil.copytree(edition / "illustration", art)
            old = json.loads((art / "frames.json").read_text(encoding="utf-8"))
            script, plan, _ = artwork.inputs(edition)
            metro = json.loads((edition / "development-metro.json").read_text(encoding="utf-8"))
            with_metro = "metro" in inspect.signature(frame_tree.frame_tree).parameters
            tree = frame_tree.frame_tree(plan, script, metro) if with_metro else frame_tree.frame_tree(plan, script)
            frames = artwork.choose_frames(tree)
            self.assertEqual(frames.get("pageMode"), "in-place")
            frames["panels"] = frame_tree.panel_entries({n["id"]: n for n in frame_tree.walk(tree)}, frames["nodes"])
            frames.update({key: old[key] for key in ("lettering", "pictures") if key in old})
            (art / "frames.json").write_text(json.dumps(frames), encoding="utf-8")
            reader = Path(tmp) / "reader.html"
            build_reader.build_reader(edition, reader, art)
            views = check_reader.measure(reader, BROWSER, VIEWPORTS)
        problems, _ = check_reader.evaluate(views, 16)
        self.assertEqual(problems, [])
        opened = {tuple(view["viewport"]): sorted(view["opened"]) for view in views if view.get("via") == "coverage"}
        self.assertEqual(len(opened), len(VIEWPORTS))
        self.assertEqual(len({tuple(ids) for ids in opened.values()}), 1)
        self.assertTrue(next(iter(opened.values())))


if __name__ == "__main__":
    unittest.main()

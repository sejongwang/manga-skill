"""Phase A reader: every opened cut gets its own 276 x 400 page, the chooser keeps the dictionary's emphasis
rules, and the reader gate opens every cut with a real click at every viewport."""
import base64
import inspect
import json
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
VIEWPORTS = [(1280, 800), (1440, 900), (1920, 1080), (390, 844), (320, 568)]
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
    """A comic whose last cut opens again on every page, five pages below the first, with mixed grades."""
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
        node_ = {"id": path, "grade": "large" if depth else "medium", "head": f"Level {depth}" if depth else "Five clicks deep",
                 "cap": f"Open level {depth + 1}.", "bands": [kids]}
        if depth == 2:
            node_["emphasisType"] = "gyeol"
        return node_
    return scene("cut:root", 0)


def walk(tree, depth=0):
    yield tree, depth
    for band in tree.get("bands", []):
        for kid in band:
            yield from walk(kid, depth + 1)


def reader_html(tree, frames, out):
    """A reader built from the template the way build_reader.py builds one, over the chooser's frames."""
    nodes = frames["nodes"]
    legs = [{"from": "a", "to": "b", "kind": "fixes", "question": "What changed?", "evidence": ["src-1"]}]

    def data(n, depth):
        rec = nodes[n["id"]]
        kids = [kid for band in n.get("bands", []) for kid in band]
        d = {"id": n["id"], "kind": "root" if depth == 0 else "event" if kids else "beat", "box": rec["box"],
             "grade": rec["grade"], "pageMode": rec["pageMode"],
             "cell": {"head": n["head"], "cap": n["cap"], "routeQuestion": "How deep does the record go?", "legs": legs}}
        if kids:
            d["bands"] = [[data(kid, depth + 1) for kid in kids]]
        else:
            d["cell"]["beat"] = "pic"
            d["cell"]["question"] = f"What is inside {n['head']}?"
        return d

    payload = {
        "lang": "en", "title": "Five clicks deep", "subtitle": "test/repository  ·  synthetic",
        "reader": {"page": {"w": PAGE[0], "h": PAGE[1]}, "maxDepth": 5}, "pageMode": "independent",
        "root": data(tree, 0), "images": {}, "lettering": "overlay",
        "strings": json.loads((ASSETS / "strings.json").read_text(encoding="utf-8")),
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
    values = {"lang": "en", "title": "Five clicks deep", "css": css, "js": (ASSETS / "reader.js").read_text(encoding="utf-8"),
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
        inverted = [(i, j) for i in range(4) for j in range(4) if rank[i] > rank[j] and areas[i] < areas[j] - 1e-6]
        self.assertEqual(inverted, [], areas)
        how = frames["nodes"]["cut:root"]["how"]
        self.assertTrue(how["monoOk"])
        self.assertEqual(how["inversions"], 0)

    def test_no_inversion_whenever_any_dictionary_frame_avoids_it(self):
        stats = node("""
          const G = ['small', 'medium', 'large'], out = {cases: 0, flagged: [], lies: [], avoidable: []};
          for (let n = 2; n <= 5; n++) for (let m = 0; m < 3 ** n; m++) {
            const grades = Array.from({length: n}, (_, i) => Math.floor(m / 3 ** i) % 3);
            const r = CF.chooseAll({root: {id: 'r', bands: [grades.map((g, i) => ({id: 'k' + i, grade: G[g]}))]}}, dict);
            out.cases++;
            const inv = CF.inversions(grades.map((_, i) => r.nodes['k' + i].box[2] * r.nodes['k' + i].box[3]), grades);
            if (inv && r.nodes.r.how.monoOk) out.lies.push(grades);
            if (!inv) continue;
            out.flagged.push(grades);
            if (poolOf(n).some(code => CF.inversions(CF.pageCells(dict, code).map(c => c.w * c.h), grades) === 0)) out.avoidable.push(grades);
          }
          process.stdout.write(JSON.stringify(out));""")
        self.assertEqual(stats["cases"], 9 + 27 + 81 + 243)
        self.assertEqual(stats["lies"], [])
        self.assertEqual(stats["avoidable"], [])
        self.assertTrue(all(len(grades) == 5 for grades in stats["flagged"]), stats["flagged"])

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

    def test_every_opened_level_tiles_its_own_full_page_by_the_dictionary_grammar(self):
        tree = deep_tree()
        frames, _ = choose(tree)
        nodes = frames["nodes"]
        self.assertEqual((frames["schema"], frames["pageMode"], frames["page"]),
                         ("manga/metro-comic-frames/v1", "independent", {"w": PAGE[0], "h": PAGE[1]}))
        self.assertEqual(nodes["cut:root"]["box"], [0, 0, PAGE[0], PAGE[1]])
        self.assertEqual(max(rec["depth"] for rec in nodes.values()), 6)
        pages = {node_id: rec for node_id, rec in nodes.items() if rec["kids"]}
        self.assertEqual(sorted(rec["depth"] for rec in pages.values()), [0, 1, 2, 3, 4, 5])
        checked = node("""
          process.stdout.write(JSON.stringify(Object.fromEntries(Object.entries(job).map(([id, rec]) => {
            const cells = CF.pageCells(dict, rec.frame), e = CF.emphasisOf(L, cells);
            return [id, {violations: CF.nestingViolations(CF.parseCode(rec.frame, K.RAT)), type: e.type, marks: e.marks, sig: e.sig}];
          }))));""", pages)
        for node_id, rec in pages.items():
            with self.subTest(node_id):
                self.assertEqual(rec["pageMode"], "independent")
                self.assertEqual(checked[node_id]["violations"], [])
                self.assertEqual((rec["emphasisType"], rec["marks"], rec["sig"]),
                                 (checked[node_id]["type"], checked[node_id]["marks"], checked[node_id]["sig"]))
                self.assertEqual(len(rec["sig"]), len(rec["kids"]))
                for key in ("dist", "cost", "typeMatch", "monoOk"):
                    self.assertIn(key, rec["how"])
                boxes = [nodes[kid]["box"] for kid in rec["kids"]]
                self.assertTrue(all(nodes[kid]["depth"] == rec["depth"] + 1 and nodes[kid]["parent"] == node_id for kid in rec["kids"]))
                # the children tile a fresh page: they reach every edge of it and cover all of it but the gutters
                self.assertAlmostEqual(min(b[0] for b in boxes), 0, places=3)
                self.assertAlmostEqual(min(b[1] for b in boxes), 0, places=3)
                self.assertAlmostEqual(max(b[0] + b[2] for b in boxes), PAGE[0], places=3)
                self.assertAlmostEqual(max(b[1] + b[3] for b in boxes), PAGE[1], places=3)
                self.assertGreater(sum(b[2] * b[3] for b in boxes), 0.9 * PAGE[0] * PAGE[1])
                for i, a in enumerate(boxes):
                    for b in boxes[i + 1:]:
                        overlap = (min(a[0] + a[2], b[0] + b[2]) - max(a[0], b[0])) * (min(a[1] + a[3], b[1] + b[3]) - max(a[1], b[1]))
                        self.assertFalse(min(a[0] + a[2], b[0] + b[2]) > max(a[0], b[0]) and min(a[1] + a[3], b[1] + b[3]) > max(a[1], b[1]), overlap)
        self.assertEqual(nodes["cut:root/s2/s1"]["requestedType"], "gyeol")
        for rec in nodes.values():
            self.assertIn(rec["grade"], GRADES)


BROWSER = check_reader.find_browser()
READY = bool(NODE and BROWSER and check_reader.node_ready())


@unittest.skipUnless(READY, "needs Node.js 22 or later and a Chromium browser")
class RealClickGateTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.tree = deep_tree()
        frames, _ = choose(cls.tree)
        cls.reader = reader_html(cls.tree, frames, Path(cls.tmp.name) / "reader.html")
        cls.views = check_reader.measure(cls.reader, BROWSER, VIEWPORTS)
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

    def test_every_openable_cut_is_clicked_open_five_levels_deep_at_every_viewport(self):
        self.assertEqual(len(self.openable), 5)
        for viewport in VIEWPORTS:
            clicks = self.at(viewport, "click")
            with self.subTest(viewport=viewport):
                self.assertEqual(sorted(view["open"] for view in clicks), self.openable)
                self.assertEqual(max(view["depth"] for view in clicks), 5)
                for view in clicks:
                    manga, chrome = view["manga"], view["state"]["chrome"]
                    self.assertTrue(view["clickOpened"], view["open"])
                    self.assertTrue(view["point"]["centre"], view["point"])
                    self.assertEqual(manga["activePageId"], view["open"])
                    self.assertEqual(manga["stackIds"][-2], view["parent"])
                    self.assertFalse(manga["parentVisible"])
                    self.assertEqual(manga["neighborCount"], 0)
                    self.assertEqual(manga["pageMode"], "independent")
                    self.assertEqual(chrome["hudOverlaps"], 0, chrome["overlaps"])
                    self.assertEqual(chrome["overflowX"], 0)
                    self.assertTrue(view["escapeOk"], view["open"])
                    self.assertEqual(sorted(manga["visibleCutIds"]),
                                     sorted(leaf["id"] for leaf in view["state"]["leaves"]))

    def test_narrow_viewports_read_each_cut_in_focus_at_16px_without_clipping(self):
        for viewport in VIEWPORTS:
            if viewport[0] > check_reader.NARROW_PX:
                self.assertEqual(self.at(viewport, "focus"), [])
                continue
            with self.subTest(viewport=viewport):
                fit = self.at(viewport, "fit")[0]["state"]["chrome"]
                self.assertEqual((fit["hudOverlaps"], fit["overflowX"]), (0, 0))
                focused = self.at(viewport, "focus")
                pages = 1 + len(self.openable)
                self.assertEqual(len(focused), sum(len(n["bands"][0]) for n, _ in walk(self.tree) if n.get("bands")))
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

    def mutant(self, name, old, new, viewports):
        html = self.reader.read_text(encoding="utf-8")
        self.assertEqual(html.count(old), 1)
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

    def test_an_opened_page_that_keeps_its_parent_on_stage_fails_the_gate(self):
        problems = self.mutant(
            "bleed.html", "view.cuts.forEach(n => emit(n, a, e, now));",
            "view.cuts.forEach(n => emit(n, a, e, now)); if (stack.length > 1) pageCuts(stack[stack.length - 2]).cuts"
            ".forEach(c => emit({...c, owner: null, talk: null}, a, e, now));", [(1920, 1080)])
        self.assertTrue(any("ancestors stays on screen" in line for line in problems), problems)
        self.assertTrue(any("cuts from other pages stay on screen" in line for line in problems), problems)


@unittest.skipUnless(READY, "needs Node.js 22 or later and a Chromium browser")
class RequestsExampleTest(unittest.TestCase):
    def test_the_requests_edition_on_independent_pages_passes_at_16px_everywhere(self):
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
            self.assertEqual(frames.get("pageMode"), "independent")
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

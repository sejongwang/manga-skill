"""Phase A.5 chooser: a cut's `preferShape` steers its art toward wide, tall or square cells, but only among the
dictionary's own frames that already tie on every hard rule (importance order, requested emphasis, grade
distance, group nesting, emphasis marks). Children tile their parent's world box and its full-resolution
illustration stage, with lettering measured on that stage."""
import json
import math
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / ".agents" / "skills" / "manga" / "scripts"
sys.path.insert(0, str(SCRIPTS))

from art_sheets import lettering_band  # noqa: E402
from artwork import choose_frames  # noqa: E402

NODE = shutil.which("node")
CHOOSER = SCRIPTS / "choose_frames.cjs"
GRADES = ("small", "medium", "large")
STAGE_AREA = 276 * 400
F = 12.5  # the reader's lettering size in world units


def choose(root):
    """frames.json for a tree, through the chooser's own command line, and its warnings."""
    result = subprocess.run([NODE, str(CHOOSER)], input=json.dumps({"root": root}), capture_output=True,
                            text=True, encoding="utf-8", check=True)
    return json.loads(result.stdout), result.stderr


def node(script, payload=None):
    """Run a Node snippet with the chooser as CF and its dictionary as dict and L; returns its JSON output."""
    prelude = (f"const CF = require({json.dumps(str(CHOOSER))}); const dict = CF.loadDictionary(); const {{L, K}} = dict;\n"
               "const job = JSON.parse(require('fs').readFileSync(0, 'utf8') || 'null');\n"
               "const G = ['small', 'medium', 'large'];\n"
               "const poolOf = n => n <= 4 ? L.innerOptions(L.PW, L.PH, L.PG[0]).filter(o => o.rc.length === n).map(o => o.t)"
               " : dict.seeds.filter(s => s.n === n).map(s => s.tree);\n")
    result = subprocess.run([NODE, "-e", prelude + script], input=json.dumps(payload), capture_output=True,
                            text=True, encoding="utf-8", check=True)
    return json.loads(result.stdout)


def page(grades, shapes=None, **extra):
    """A root page with one band of cuts at these grades, each preferring the shape at its index if given."""
    kids = []
    for i, grade in enumerate(grades):
        kid = {"id": f"k{i}", "grade": grade}
        if shapes is not None:
            kid["preferShape"] = shapes[i]
        kids.append(kid)
    return {"id": "r", "bands": [kids], **extra}


def area(rec):
    return rec["box"][2] * rec["box"][3]


@unittest.skipUnless(NODE, "needs Node.js")
class PreferShapeTest(unittest.TestCase):
    def test_equal_grades_stack_rows_for_wide_art_and_set_columns_side_by_side_for_tall_art(self):
        grades = ["medium"] * 4
        wide, _ = choose(page(grades, ["wide"] * 4))
        tall, _ = choose(page(grades, ["tall"] * 4))
        self.assertEqual(wide["nodes"]["r"]["frame"], "r9(LLLL)")
        self.assertEqual(tall["nodes"]["r"]["frame"], "r0(c0(LL)c0(LL))")
        self.assertNotIn("c", wide["nodes"]["r"]["frame"])
        for frames, bucket in ((wide, "wide"), (tall, "tall")):
            with self.subTest(bucket):
                self.assertEqual(frames["nodes"]["r"]["how"]["shapePenalty"], 0)
                self.assertEqual(frames["nodes"]["r"]["how"]["dist"], 0)
                self.assertEqual({frames["nodes"][f"k{i}"]["shapeBucket"] for i in range(4)}, {bucket})
                self.assertEqual({frames["nodes"][f"k{i}"]["preferShape"] for i in range(4)}, {bucket})

    def test_tall_art_takes_a_page_of_columns_when_the_dictionary_offers_one(self):
        grades = ["large", "small", "small", "small"]
        wide, _ = choose(page(grades, ["wide"] * 4))
        tall, _ = choose(page(grades, ["tall"] * 4))
        self.assertTrue(wide["nodes"]["r"]["frame"].startswith("r"), wide["nodes"]["r"]["frame"])
        self.assertTrue(tall["nodes"]["r"]["frame"].startswith("c"), tall["nodes"]["r"]["frame"])
        self.assertEqual(tall["nodes"]["r"]["how"]["shapePenalty"], 0)
        for frames in (wide, tall):
            self.assertTrue(frames["nodes"]["r"]["how"]["monoOk"])

    def test_two_equal_cuts_keep_the_dictionary_split_because_it_has_no_two_column_page(self):
        # A column of half the page is 134 x 400, under the dictionary's narrowest legal aspect, so the only
        # legal two-cut pages are rows; a tall wish is reported as unmet, never met by a frame outside the dictionary.
        two = node("process.stdout.write(JSON.stringify(poolOf(2)));")
        self.assertTrue(two and all(code.startswith("r") for code in two), two)
        for shape in ("wide", "tall"):
            frames, _ = choose(page(["medium", "medium"], [shape, shape]))
            with self.subTest(shape):
                self.assertEqual(frames["nodes"]["r"]["frame"], "r0(LL)")
                self.assertIn(frames["nodes"]["r"]["frame"], two)
        tall, _ = choose(page(["medium", "medium"], ["tall", "tall"]))
        self.assertGreater(tall["nodes"]["r"]["how"]["shapePenalty"], 0)
        self.assertEqual({tall["nodes"][k]["shapeBucket"] for k in ("k0", "k1")}, {"wide"})

    def test_a_shape_wish_never_costs_importance_order_on_small_large_medium_small(self):
        grades = ["small", "large", "medium", "small"]
        rank = [GRADES.index(g) for g in grades]
        frames, _ = choose(page(grades, ["wide", "tall", "tall", "wide"]))
        areas = [area(frames["nodes"][f"k{i}"]) for i in range(4)]
        inverted = [(i, j) for i in range(4) for j in range(4) if rank[i] > rank[j] and areas[i] < areas[j] - 1e-6]
        self.assertEqual(inverted, [], areas)
        # Every one of the 256 wishes over these four cuts keeps the order and the shapeless grade distance.
        stats = node("""
          const S = ['wide', 'tall', 'square', 'any'], grades = [0, 2, 1, 0];
          const tree = wish => ({root: {id: 'r', bands: [grades.map((g, i) => ({id: 'k' + i, grade: G[g], ...(wish && {preferShape: wish[i]})}))]}});
          const base = CF.chooseAll(tree(null), dict).nodes.r, out = {wishes: 0, broken: [], refused: 0};
          const penalty = (code, wish) => CF.pageCells(dict, code).reduce((s, c, i) => s + CF.shapePenalty(wish[i], CF.artAspect(c.w, c.h, [])), 0);
          for (let m = 0; m < 4 ** 4; m++) {
            const wish = grades.map((_, i) => S[Math.floor(m / 4 ** i) % 4]), r = CF.chooseAll(tree(wish), dict);
            out.wishes++;
            const inv = CF.inversions(grades.map((_, i) => r.nodes['k' + i].box[2] * r.nodes['k' + i].box[3]), grades);
            if (inv || !r.nodes.r.how.monoOk || r.nodes.r.how.dist !== base.how.dist) out.broken.push([wish, r.nodes.r.frame, inv]);
            // a dictionary frame that would suit the wish better but draws a less important cut larger
            if (poolOf(4).some(code => penalty(code, wish) < r.nodes.r.how.shapePenalty - 1e-3
                && CF.inversions(CF.pageCells(dict, code).map(c => c.w * c.h), grades) > 0)) out.refused++;
          }
          process.stdout.write(JSON.stringify(out));""")
        self.assertEqual(stats["wishes"], 256)
        self.assertEqual(stats["broken"], [])
        self.assertGreater(stats["refused"], 0)

    def test_every_hard_rule_ties_with_the_shapeless_choice_for_every_wish(self):
        # Every single-band page of 2 to 5 cuts and every grouped page below, under four wishes: the chosen frame
        # draws every higher grade visibly larger, is a legal dictionary frame unless no legal frame does that, and
        # matches the shapeless choice on every key ranked above the wish.
        stats = node("""
          const offMark = (marks, want) => {
            const top = Math.max(...want), wanted = top > Math.min(...want) ? want.map((v, i) => (v === top ? i : -1)).filter((i) => i >= 0) : [];
            return wanted.filter((i) => !marks.includes(i)).length + marks.filter((i) => !wanted.includes(i)).length;
          };
          const wishes = {wide: () => 'wide', tall: () => 'tall', square: () => 'square', mixed: i => ['tall', 'wide', 'square'][i % 3]};
          const hard = (rec, grades) => [rec.how.inversions, rec.how.ties, rec.how.stretch, rec.how.typeMatch, rec.how.dist,
            rec.how.hierarchy, rec.emphasisType === rec.how.inferredType, offMark(rec.marks, grades)];
          const steps = (code, grades) => {
            const a = CF.pageCells(dict, code).map(c => c.w * c.h);
            return !CF.inversions(a, grades) && !CF.ties(a, grades);
          };
          const trees = [];
          for (let n = 2; n <= 5; n++) for (let m = 0; m < 3 ** n; m++)
            trees.push([Array.from({length: n}, (_, i) => Math.floor(m / 3 ** i) % 3)]);
          for (const sizes of [[2, 2], [1, 3], [3, 1], [2, 1, 1], [2, 2, 2]]) for (const g of [0, 1, 2]) {
            let i = 0; trees.push(sizes.map((s, j) => Array.from({length: s}, () => (g + j + i++) % 3)));
          }
          const nested = new Set(CF.groupings(5).flatMap(sizes => CF.nestedOptions(L, K, sizes.map(s => Array(s)), L.PW, L.PH, L.PG[0])).map(o => o.code));
          const out = {cases: 0, grouped: 0, changed: 0, illegal: [], harder: []};
          for (const bands of trees) {
            const grades = bands.flat();
            const tree = wish => {
              let i = 0;
              return {root: {id: 'r', bands: bands.map(b => b.map(g => { const k = i++; return {id: 'k' + k, grade: G[g], ...(wish && {preferShape: wish(k)})}; }))}};
            };
            const base = CF.chooseAll(tree(null), dict).nodes.r;
            for (const [name, wish] of Object.entries(wishes)) {
              const rec = CF.chooseAll(tree(wish), dict).nodes.r;
              out.cases++;
              if (bands.length > 1) out.grouped++;
              if (!rec.frame || !base.frame) {
                if (rec.frame !== base.frame || rec.how.source !== 'none') out.harder.push([bands, name, base.frame, rec.frame]);
                continue;
              }
              if (rec.frame !== base.frame) out.changed++;
              const legalPool = poolOf(grades.length).concat([...nested].filter(code => code.split('L').length - 1 === grades.length));
              if (rec.how.inversions !== 0 || rec.how.ties !== 0 || CF.nestingViolations(CF.parseCode(rec.frame, K.RAT)).length ||
                  (bands.length === 1 && !legalPool.includes(rec.frame) && legalPool.some(code => steps(code, grades))))
                out.illegal.push([bands, name, rec.frame]);
              if (JSON.stringify(hard(rec, grades)) !== JSON.stringify(hard(base, grades)))
                out.harder.push([bands, name, base.frame, rec.frame, hard(base, grades), hard(rec, grades)]);
            }
          }
          process.stdout.write(JSON.stringify(out));""")
        self.assertEqual(stats["cases"], 4 * (9 + 27 + 81 + 243 + 15))
        self.assertEqual(stats["grouped"], 4 * 15)
        self.assertEqual(stats["illegal"], [])
        self.assertEqual(stats["harder"], [])
        self.assertGreater(stats["changed"], 100)

    def test_a_requested_emphasis_type_still_wins_under_every_wish(self):
        stats = node("""
          const out = {possible: 0, misses: []};
          for (const shape of ['wide', 'tall', 'square']) for (const t of L.TYPES.map(x => x.id)) for (let n = 2; n <= 6; n++) {
            const r = CF.chooseAll({root: {id: 'r', emphasisType: t, bands: [Array.from({length: n}, (_, i) => ({id: 'k' + i, grade: 'medium', preferShape: shape}))]}}, dict);
            if (!poolOf(n).some(code => CF.emphasisOf(L, CF.pageCells(dict, code)).type === t)) continue;
            out.possible++;
            if (r.nodes.r.emphasisType !== t || !r.nodes.r.how.typeMatch) out.misses.push([shape, t, n, r.nodes.r.emphasisType]);
          }
          process.stdout.write(JSON.stringify(out));""")
        self.assertEqual(stats["misses"], [])
        self.assertGreaterEqual(stats["possible"], 90)

    def test_without_a_wish_the_frames_are_the_shapeless_frames(self):
        grades = ["small", "large", "medium", "small", "medium"]
        tree = page(grades)
        tree["bands"][0][1]["bands"] = [[{"id": "k1/a", "grade": "large"}, {"id": "k1/b", "grade": "small"}]]
        omitted, _ = choose(tree)
        for kid in tree["bands"][0]:
            kid["preferShape"] = "any"
        tree["bands"][0][1]["bands"][0][0]["preferShape"] = "any"
        anyway, _ = choose(tree)
        for node_id, rec in omitted["nodes"].items():
            with self.subTest(node_id):
                self.assertNotIn("preferShape", rec)
                same = dict(anyway["nodes"][node_id])
                same.pop("preferShape", None)
                self.assertEqual(rec, same)
                if rec["kids"]:
                    self.assertEqual(rec["how"]["shapePenalty"], 0)

    def test_every_cut_records_its_art_aspect_and_shape(self):
        tree = page(["large", "small", "medium"])
        tree["bands"][0][0].update(preferShape="tall", letters=["A caption long enough to wrap onto a second row of the strip.", None])
        tree["bands"][0][1]["preferShape"] = "wide"
        frames, _ = choose(tree)
        nodes = frames["nodes"]
        self.assertIn("shapePenalty", nodes["r"]["how"])
        self.assertEqual(nodes["k0"]["preferShape"], "tall")
        self.assertEqual(nodes["k1"]["preferShape"], "wide")
        self.assertNotIn("preferShape", nodes["k2"])
        for node_id in ("k0", "k1", "k2"):
            rec = nodes[node_id]
            with self.subTest(node_id):
                _, _, w, h = rec["stageBox"]
                share = lettering_band(w, h, tree["bands"][0][int(node_id[1])].get("letters", []))[1]
                art_ar = w / (h * (1 - share))
                self.assertAlmostEqual(rec["artAr"], round(art_ar, 3), places=3)
                self.assertEqual(rec["shapeBucket"], "tall" if art_ar < 0.7 else "wide" if art_ar > 1.4 else "square")

    def test_the_art_aspect_takes_off_the_lettering_strip_art_sheets_draws(self):
        letter_sets = [
            [], [None, ""], ["Hello"], ["A caption long enough to wrap onto a second row of the strip."],
            ["Tag", "Two lines\nof copy", None, "Third paragraph after a blank\n\nline"],
            ["요청을 다시 보내기 전에 세션이 헤더를 지웁니다", "Mixed 한글 and English"],
            ["フルワイドの文字：ＡＢＣ", "中文的说明文字"], ["Supercalifragilisticexpialidocious-and-then-some-more"],
        ]
        boxes = [(276, 400), (134, 196), (268, 94), (69, 130), (207, 400), (276, 196), (134, 296), (575.5, 191.83), (276, 592)]
        cases = [(w, h, letters) for w, h in boxes for letters in letter_sets]
        got = node("process.stdout.write(JSON.stringify(job.map(([w, h, letters]) => CF.artAspect(w, h, letters))));", cases)
        for (w, h, letters), art_ar in zip(cases, got):
            with self.subTest(box=(w, h), letters=letters):
                self.assertAlmostEqual(art_ar, w / (h * (1 - lettering_band(w, h, letters)[1])), places=9)
        # A full page reads tall bare, and square once a lettering strip takes its top.
        bare, _ = choose({"id": "r", "bands": [[{"id": "k", "grade": "medium"}]]})
        lettered, _ = choose({"id": "r", "bands": [[{"id": "k", "grade": "medium", "letters": ["Hello"]}]]})
        self.assertEqual((bare["nodes"]["k"]["artAr"], bare["nodes"]["k"]["shapeBucket"]), (0.69, "tall"))
        self.assertEqual((lettered["nodes"]["k"]["artAr"], lettered["nodes"]["k"]["shapeBucket"]), (0.802, "square"))

    def test_the_lettering_strip_is_a_fixed_number_of_world_units_per_row(self):
        def formula(w, h, rows):
            per_row = max(8, math.floor((w - 1.4 * F) / (0.62 * F)))
            return per_row, round(min(0.55, max(0.14, (F + rows * 1.28 * F) / h)), 4)
        cases = [
            # a tall panel with a tag and a two-line caption: three rows, 60.5 world units, not half the panel
            (134, 296, ["TAG", "Caption one\nCaption two"], 3, 0.2044),
            # a wide strip with a tag and one caption line: two rows, 44.5 world units
            (276, 96, ["TAG", "One caption line"], 2, 0.4635),
            # a short band is never under 14% of the panel, a long one never over 55%
            (276, 400, ["Hello"], 1, 0.14),
            (134, 120, ["One", "two", "three", "four", "five"], 5, 0.55),
            # 92.5 / 592 is exactly 0.15625: Python rounds the tie to the even 0.1562, not 0.1563
            (276, 592, ["a", "b", "c", "d", "e"], 5, 0.1562),
            # words wrap at the row width the world units leave
            (69, 130, ["Wrapping words twice"], 3, round((F + 3 * 1.28 * F) / 130, 4)),
        ]
        got = node("process.stdout.write(JSON.stringify(job.map(([w, h, letters]) => CF.letteringShare(w, h, letters))));",
                   [[w, h, letters] for w, h, letters, _, _ in cases])
        for (w, h, letters, rows, share), value in zip(cases, got):
            with self.subTest(box=(w, h), letters=letters):
                self.assertEqual(formula(w, h, rows)[1], share)
                self.assertEqual(value, share)
                self.assertEqual(lettering_band(w, h, letters), ("top", share))
        self.assertEqual(node("process.stdout.write(JSON.stringify([CF.letteringShare(276, 400, []), CF.letteringShare(276, 400, [null, '']), CF.READER_FONT]));"),
                         [0, 0, F])

    def test_every_opened_cut_gets_the_page_area_at_its_own_aspect_five_levels_deep(self):
        # Each level opens a different cut of four, wishing for tall and wide art in turn, so the stages differ.
        def level(path, depth):
            kids = [{"id": f"{path}/{i}", "grade": g, "preferShape": ("tall", "wide")[(i + depth) % 2]}
                    for i, g in enumerate(("large", "small", "medium", "small"))]
            if depth < 4:
                kids[depth % 4] = level(f"{path}/{depth % 4}", depth + 1)
                kids[depth % 4].update(grade=("large", "small", "medium", "small")[depth % 4], preferShape=("tall", "wide")[depth % 2])
            return {"id": path, "grade": "large", "bands": [kids]}
        frames, _ = choose(level("r", 0))
        nodes = frames["nodes"]
        self.assertEqual(frames["pageMode"], "in-place")
        self.assertEqual({rec["pageMode"] for rec in nodes.values()}, {"in-place"})
        self.assertEqual(nodes["r"]["box"], [0, 0, 276, 400])
        self.assertEqual(nodes["r"]["stageBox"], nodes["r"]["box"])
        self.assertEqual(nodes["r"]["stage"], [276, 400])
        self.assertEqual(max(rec["depth"] for rec in nodes.values()), 5)
        opened = sorted((rec for rec in nodes.values() if rec["kids"]), key=lambda rec: rec["depth"])
        self.assertEqual([rec["depth"] for rec in opened], [0, 1, 2, 3, 4])
        for rec in opened:
            px, py, w, h = rec["box"]
            stage_w, stage_h = rec["stage"]
            with self.subTest(depth=rec["depth"]):
                self.assertAlmostEqual(stage_w / stage_h, min(3.0, max(0.45, w / h)), delta=1e-3 * w / h)
                self.assertAlmostEqual(stage_w * stage_h / STAGE_AREA, 1, places=4)
                sx, sy = w / stage_w, h / stage_h
                self.assertEqual(rec["gap"], 8)
                self.assertAlmostEqual(rec["localGap"], 8 * min(sx, sy), delta=.000051)
                boxes = [nodes[kid]["stageBox"] for kid in rec["kids"]]
                for kid, (x, y, cw, ch) in zip(rec["kids"], boxes):
                    self.assertGreaterEqual(min(x, y), 0)
                    self.assertLessEqual(x + cw, stage_w + .0001)
                    self.assertLessEqual(y + ch, stage_h + .0001)
                    world = nodes[kid]["box"]
                    self.assertGreaterEqual(world[0], px)
                    self.assertGreaterEqual(world[1], py)
                    self.assertLessEqual(world[0] + world[2], px + w + .00011)
                    self.assertLessEqual(world[1] + world[3], py + h + .00011)
                    for actual, expected in zip(world, (px + x*sx, py + y*sy, cw*sx, ch*sy)):
                        self.assertAlmostEqual(actual, expected, delta=.00011)
                self.assertAlmostEqual(max(b[0] + b[2] for b in boxes), stage_w, places=3)
                self.assertAlmostEqual(max(b[1] + b[3] for b in boxes), stage_h, places=3)
                self.assertTrue(rec["how"]["monoOk"], rec["how"])
        self.assertGreater(len({round(rec["stage"][0] / rec["stage"][1], 1) for rec in opened}), 2)
        # a cut outside the dictionary's leaf aspect opens on a stage at the nearest one it allows
        clamped = node("process.stdout.write(JSON.stringify([CF.stageOf(dict, {w: 400, h: 50}), CF.stageOf(dict, {w: 50, h: 400})]));")
        self.assertEqual(clamped, [[575.5, 191.83], [222.89, 495.31]])

    def test_every_stage_keeps_the_dictionarys_hard_rules(self):
        # On stages from the tallest to the widest the dictionary allows: the frame keeps the dictionary's
        # reading-order grammar and draws every higher grade visibly larger; it is a legal dictionary frame at that
        # stage (every cell within AMIN..AMAX as innerOptions measures cells) whenever one of those does that; and a
        # requested emphasis wins whenever the pool has a frame of it.
        stats = node("""
          const legal = (at, code) => !CF.nestingViolations(CF.parseCode(code, K.RAT)).length
            && at.L.cellsOf(code, at.L.PW, at.L.PH, at.L.PG[0]).every(([, , w, h]) => w / h >= K.AMIN && w / h <= K.AMAX);
          const poolAt = (at, n) => n <= 4 ? at.L.innerOptions(at.L.PW, at.L.PH, at.L.PG[0]).filter(o => o.rc.length === n).map(o => o.t)
            : [...new Set(at.seeds.filter(s => s.n === n).map(s => s.tree).concat(
                CF.groupings(n).flatMap(sizes => CF.nestedOptions(at.L, at.K, sizes.map(s => Array(s).fill(0)), at.L.PW, at.L.PH, at.L.PG[0]).map(o => o.code))))];
          const out = {cases: 0, illegal: [], outside: [], avoidable: [], typeMisses: [], typed: 0};
          for (const ar of [0.45, 0.6, 1.0, 1.6, 2.2, 3.0]) {
            const at = CF.dictAt(dict, CF.stageOf(dict, {w: ar, h: 1})), pools = {};
            for (let n = 2; n <= 5; n++) pools[n] = poolAt(at, n);
            for (let n = 2; n <= 5; n++) for (let m = 0; m < 3 ** n; m += n === 5 ? 37 : 1) {
              const grades = Array.from({length: n}, (_, i) => Math.floor(m / 3 ** i) % 3);
              const pick = CF.chooseFrame(at, [grades], [Math.max(...grades)]);
              out.cases++;
              if (!pick.frame) {
                if (pools[n].some(code => CF.inversions(CF.pageCells(at, code).map(c => c.w * c.h), grades) === 0))
                  out.avoidable.push([ar, grades, pick.how]);
                continue;
              }
              const steps = code => { const a = CF.pageCells(at, code).map(c => c.w * c.h); return !CF.inversions(a, grades) && !CF.ties(a, grades); };
              if (CF.nestingViolations(CF.parseCode(pick.frame, K.RAT)).length || pick.how.inversions || pick.how.ties) out.illegal.push([ar, grades, pick.frame]);
              if ((!pools[n].includes(pick.frame) || !legal(at, pick.frame)) && pools[n].some(steps)) out.outside.push([ar, grades, pick.frame]);
              if (pick.how.inversions && pools[n].some(code => CF.inversions(CF.pageCells(at, code).map(c => c.w * c.h), grades) === 0))
                out.avoidable.push([ar, grades, pick.frame]);
            }
            for (const t of L.TYPES.map(x => x.id)) for (let n = 2; n <= 4; n++) {
              if (!pools[n].some(code => CF.emphasisOf(at.L, CF.pageCells(at, code)).type === t)) continue;
              out.typed++;
              const pick = CF.chooseFrame(at, [Array(n).fill(1)], [1], t);
              if (pick.type !== t) out.typeMisses.push([ar, t, n, pick.type]);
            }
          }
          process.stdout.write(JSON.stringify(out));""")
        self.assertEqual(stats["illegal"], [])
        self.assertEqual(stats["outside"], [])
        self.assertEqual(stats["avoidable"], [])
        self.assertEqual(stats["typeMisses"], [])
        self.assertGreater(stats["cases"], 6 * (9 + 27 + 81))
        self.assertGreaterEqual(stats["typed"], 6 * 10)

    def test_an_order_no_legal_frame_keeps_takes_the_least_stretched_frame_that_does(self):
        # No frame within the dictionary's leaf aspect draws three mediums between a large and a small cut.
        tree = page(["medium", "medium", "medium", "large", "small"])
        frames = choose_frames(tree)
        rec = frames["nodes"]["r"]
        self.assertEqual((rec["how"]["inversions"], rec["how"]["ties"]), (0, 0), rec["how"])
        self.assertGreater(rec["how"]["stretch"], 0)
        self.assertIn("+stretched", rec["how"]["source"])
        self.assertEqual(frames["warnings"], [])

    def test_neighbor_edges_are_scored_in_the_opened_cuts_stage(self):
        # The lower two neighbors meet underneath the open upper cut. Continuing their seam
        # into the new frame loses to an equally graded frame with no aligned edge.
        result = node("""
          const upper = {id: 'upper', grade: 'large', bands: [[
            {id: 'lead', grade: 'medium'}, {id: 'detail', grade: 'small'}, {id: 'tail', grade: 'small'}]]};
          const tree = {root: {id: 'page', bands: [[upper, {id: 'left'}, {id: 'right'}]]}};
          const frames = CF.chooseAll(tree, dict).nodes;
          const at = CF.dictAt(dict, frames.upper.stage), score = at.L.nbPen;
          let neighbors;
          at.L.nbPen = (rect, cuts, others) => { neighbors = others; return score(rect, cuts, others); };
          const pick = CF.chooseAll(tree, dict).nodes.upper;
          const base = CF.chooseFrame(at, [[1, 0, 0]], [1]);
          const [w, h] = pick.stage;
          const cuts = CF.pageCells(at, base.frame).map(c => [c.x, c.y, c.w, c.h]);
          const basePenalty = score({x: 0, y: 0, w, h}, cuts, neighbors);
          process.stdout.write(JSON.stringify({pick, base, basePenalty, neighbors, frames}));
        """)
        pick = result["pick"]
        self.assertNotEqual(result["base"]["frame"], pick["frame"])
        self.assertGreater(result["basePenalty"], pick["how"]["nbPen"])
        self.assertEqual(pick["how"]["nbPen"], 0)
        px, _, pw, ph = pick["box"]
        sw, sh = pick["stage"]
        for key, sibling in zip(("left", "right"), result["neighbors"]):
            x, _, w, h = result["frames"][key]["box"]
            self.assertAlmostEqual(sibling["x"], (x-px)*sw/pw)
            self.assertAlmostEqual(sibling["w"], w*sw/pw)
            self.assertAlmostEqual(sibling["h"], h*sh/ph)
            self.assertAlmostEqual(sibling["y"], sh + pick["gap"])

    def test_the_penalty_is_zero_inside_the_wished_shape_and_grows_with_log_distance(self):
        log = math.log
        expected = {
            "tall": lambda ar: 0 if ar < 0.7 else log(ar / 0.7),
            "wide": lambda ar: 0 if ar > 1.4 else log(1.4 / ar),
            "square": lambda ar: 0 if 0.7 <= ar <= 1.4 else min(abs(log(ar / 0.7)), abs(log(ar / 1.4))),
            "any": lambda ar: 0,
        }
        cases = [[shape, ar] for shape in expected for ar in (0.35, 0.69, 0.7, 1.0, 1.4, 1.41, 2.8)]
        got = node("process.stdout.write(JSON.stringify(job.map(([s, ar]) => CF.shapePenalty(s, ar))));", cases)
        for (shape, ar), value in zip(cases, got):
            with self.subTest(shape=shape, ar=ar):
                self.assertAlmostEqual(value, expected[shape](ar), places=12)

    def test_an_unknown_shape_is_reported_and_treated_as_any(self):
        base, _ = choose(page(["medium"] * 4))
        frames, stderr = choose(page(["medium"] * 4, ["diagonal", "any", "any", "any"]))
        self.assertIn('unknown preferShape "diagonal"', stderr)
        self.assertEqual(frames["nodes"]["k0"]["preferShape"], "any")
        self.assertEqual(frames["nodes"]["r"]["frame"], base["nodes"]["r"]["frame"])
        self.assertEqual(frames["nodes"]["r"]["how"]["shapePenalty"], 0)


if __name__ == "__main__":
    unittest.main()

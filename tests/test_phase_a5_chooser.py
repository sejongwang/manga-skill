"""Phase A.5 chooser: a cut's `preferShape` steers its art toward wide, tall or square cells, but only among the
dictionary's own frames that already tie on every hard rule (importance order, requested emphasis, grade
distance, group nesting, emphasis marks)."""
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

NODE = shutil.which("node")
CHOOSER = SCRIPTS / "choose_frames.cjs"
GRADES = ("small", "medium", "large")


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
        # is a legal dictionary frame and matches the shapeless choice on every key ranked above the wish.
        stats = node("""
          const offMark = (marks, want) => {
            const top = Math.max(...want), wanted = top > Math.min(...want) ? want.map((v, i) => (v === top ? i : -1)).filter((i) => i >= 0) : [];
            return wanted.filter((i) => !marks.includes(i)).length + marks.filter((i) => !wanted.includes(i)).length;
          };
          const wishes = {wide: () => 'wide', tall: () => 'tall', square: () => 'square', mixed: i => ['tall', 'wide', 'square'][i % 3]};
          const hard = (rec, grades) => [rec.how.inversions, rec.how.typeMatch, rec.how.dist, rec.how.hierarchy,
            rec.emphasisType === rec.how.inferredType, offMark(rec.marks, grades)];
          const trees = [];
          for (let n = 2; n <= 5; n++) for (let m = 0; m < 3 ** n; m++)
            trees.push([Array.from({length: n}, (_, i) => Math.floor(m / 3 ** i) % 3)]);
          for (const sizes of [[2, 2], [1, 3], [3, 1], [2, 1, 1], [2, 2, 2]]) for (const g of [0, 1, 2]) {
            let i = 0; trees.push(sizes.map((s, j) => Array.from({length: s}, () => (g + j + i++) % 3)));
          }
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
              if (rec.frame !== base.frame) out.changed++;
              if (CF.nestingViolations(CF.parseCode(rec.frame, K.RAT)).length || (bands.length === 1 && !poolOf(grades.length).includes(rec.frame)))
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
                _, _, w, h = rec["box"]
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
        boxes = [(276, 400), (134, 196), (268, 94), (69, 130), (207, 400), (276, 196)]
        cases = [(w, h, letters) for w, h in boxes for letters in letter_sets]
        got = node("process.stdout.write(JSON.stringify(job.map(([w, h, letters]) => CF.artAspect(w, h, letters))));", cases)
        for (w, h, letters), art_ar in zip(cases, got):
            with self.subTest(box=(w, h), letters=letters):
                self.assertAlmostEqual(art_ar, w / (h * (1 - lettering_band(w, h, letters)[1])), places=9)
        # A full page reads tall bare, and square once a lettering strip takes its top.
        bare, _ = choose({"id": "r", "bands": [[{"id": "k", "grade": "medium"}]]})
        lettered, _ = choose({"id": "r", "bands": [[{"id": "k", "grade": "medium", "letters": ["Hello"]}]]})
        self.assertEqual((bare["nodes"]["k"]["artAr"], bare["nodes"]["k"]["shapeBucket"]), (0.69, "tall"))
        self.assertEqual((lettered["nodes"]["k"]["artAr"], lettered["nodes"]["k"]["shapeBucket"]), (0.873, "square"))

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

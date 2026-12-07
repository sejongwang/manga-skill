#!/usr/bin/env node
'use strict';
// Picks one fixed frame for every cell of the comic that has children, at build time.
//
// Every opened cell gets its own page: its children tile a fresh page of the dictionary's size (276 x 400),
// never the shrunken rectangle the cell occupies on its parent's page. The reader shows one such page at a
// time, so a frame is always a page frame and every split the dictionary allows on a page is legal here.
//
// Every ranking number comes from the cut layout dictionary in assets/cutdict: `innerOptions` and the seed
// list supply candidates, `classify` names the emphasis a frame gives (one of `TYPES`), `dist` compares
// size-grade order, and `shapePen` or the seed's own `score` break ties. Two rules sit above the dictionary:
//   1. a more important child never gets less area than a less important sibling, whenever any candidate
//      allows it (strict area-importance monotonicity), and
//   2. a node that names an `emphasisType` gets a frame of that type, whenever any candidate allows it.
// One wish sits below the dictionary's rules and above its tie-break: a child's `preferShape` (wide, tall or
// square art). It only orders the dictionary's own candidates that tie on every rule above.
// See references/illustration.md.

const fs = require('fs');
const path = require('path');
const vm = require('vm');

const DICT_DIR = path.join(__dirname, '..', 'assets', 'cutdict');
const SCHEMA = 'manga/metro-comic-frames/v1';
const PAGE_MODE = 'independent';
const GRADE = { small: 0, medium: 1, large: 2 };
// Area weights a grade stands for, used only to name the emphasis the grades ask for.
const WEIGHT = [1, 2, 4];
const MAX_DEPTH = 5;
const EPS = 1e-6;
const SHAPES = new Set(['wide', 'tall', 'square', 'any']);
// Art aspect (width over height) below which art reads as tall and above which it reads as wide.
const TALL_AR = 0.7;
const WIDE_AR = 1.4;
// A wide (East Asian) character's width in average Latin letters, lettering.py WIDE.
const WIDE_LETTER = 1 / 0.6;
// Approximates unicodedata.east_asian_width in "WF" for the scripts the comic letters.
const WIDE_CHAR = /[\u1100-\u115F\u2E80-\u303E\u3041-\u33FF\u3400-\u4DBF\u4E00-\u9FFF\uA000-\uA4CF\uA960-\uA97F\uAC00-\uD7A3\uF900-\uFAFF\uFE10-\uFE19\uFE30-\uFE6F\uFF00-\uFF60\uFFE0-\uFFE6\u{1F300}-\u{1F64F}\u{1F900}-\u{1F9FF}\u{20000}-\u{3FFFD}]/u;

function loadDictionary(dir = DICT_DIR) {
  const src = fs.readFileSync(path.join(dir, 'layout-logic.js'), 'utf8');
  const ctx = vm.createContext({ module: { exports: {} } });
  vm.runInContext(src, ctx, { filename: 'layout-logic.js' });
  const L = ctx.module.exports;
  // The ratio table is not exported, so read it from the same scope.
  const K = vm.runInContext('({RAT})', ctx);
  const seeds = JSON.parse(fs.readFileSync(path.join(dir, 'seeds.json'), 'utf8')).map((code) => L.build(code));
  return { L, K, seeds, types: new Set(L.TYPES.map((t) => t.id)), built: new Map() };
}

// "r5(LLc2(Lr0(LL)))" -> {dir, ri, kids:[tpl|null]}; null is a leaf.
function parseCode(code, RAT) {
  let i = 0;
  function node() {
    const ch = code[i++];
    if (ch === 'L') return null;
    if (ch !== 'r' && ch !== 'c') throw new Error(`bad frame code "${code}" at ${i - 1}`);
    const ri = Number(code[i++]);
    if (!RAT[ri] || code[i++] !== '(') throw new Error(`bad frame code "${code}" at ${i - 1}`);
    const kids = [];
    while (code[i] !== ')') {
      if (i >= code.length) throw new Error(`unclosed frame code "${code}"`);
      kids.push(node());
    }
    i++;
    if (kids.length !== RAT[ri].length) throw new Error(`"${code}": ratio ${ri} takes ${RAT[ri].length} children, got ${kids.length}`);
    return { dir: ch, ri, kids };
  }
  const tpl = node();
  if (i !== code.length) throw new Error(`trailing text in frame code "${code}"`);
  return tpl;
}

// The dictionary's reading-order grammar, read off layout-logic.js gen(): a split never nests the same
// direction (`d === last`), and inside a column split only the last cell may hold stacked rows.
function nestingViolations(tpl, parentDir = null, out = []) {
  if (!tpl) return out;
  if (tpl.dir === parentDir) out.push('same-direction');
  tpl.kids.forEach((kid, i) => {
    if (kid && tpl.dir === 'c' && i < tpl.kids.length - 1) out.push('stacked-rows-not-last');
    nestingViolations(kid, tpl.dir, out);
  });
  return out;
}

// Leaf index ranges covered by each split of the frame, as "first-last" strings.
function subtreeRanges(tpl) {
  const ranges = new Set();
  let leaf = 0;
  (function walk(t) {
    if (!t) { leaf++; return; }
    const first = leaf;
    t.kids.forEach(walk);
    ranges.add(`${first}-${leaf - 1}`);
  })(tpl);
  return { ranges, leaves: leaf };
}

// The reader's geometry. A child takes the full fraction of its parent; gutters are drawn by
// insetting each edge by half of its gap, so the children of a cell fill exactly that cell's box.
function cutCells(R, tpl, gap, RAT, out = []) {
  if (!tpl) { out.push(R); return out; }
  const r = RAT[tpl.ri];
  const last = r.length - 1;
  let o = 0;
  tpl.kids.forEach((kid, i) => {
    const c = tpl.dir === 'r'
      ? { x: R.x, y: R.y + o, w: R.w, h: R.h * r[i], eg: [R.eg[0], i ? gap : R.eg[1], R.eg[2], i < last ? gap : R.eg[3]] }
      : { x: R.x + o, y: R.y, w: R.w * r[i], h: R.h, eg: [i ? gap : R.eg[0], R.eg[1], i < last ? gap : R.eg[2], R.eg[3]] };
    o += tpl.dir === 'r' ? c.h : c.w;
    cutCells(c, kid, gap, RAT, out);
  });
  return out;
}
const vis = (c) => ({ x: c.x + c.eg[0] / 2, y: c.y + c.eg[1] / 2, w: c.w - (c.eg[0] + c.eg[2]) / 2, h: c.h - (c.eg[1] + c.eg[3]) / 2 });
const pageRect = (L) => ({ x: 0, y: 0, w: L.PW, h: L.PH, eg: [0, 0, 0, 0] });
// Every page uses the dictionary's page gutter.
const pageGap = (L) => L.PG[0];

// The drawn boxes of a frame's cells on a fresh page, in reading order.
function pageCells(dict, code) {
  const { L, K } = dict;
  return cutCells(pageRect(L), code === 'L' ? null : parseCode(code, K.RAT), pageGap(L), K.RAT).map(vis);
}

// Frames for a page whose children come in groups: `innerOptions` once for the groups, then once more
// inside each group of two or more. This is the dictionary's own nesting, a split inside a cell of a split.
// It keeps the dictionary's reading-order rules: a split never nests the same direction, and inside a row
// only the last cell may be split again.
function nestedOptions(L, K, bands, W, H, gap) {
  const LIMIT = 40000;
  const out = [];
  for (const outer of L.innerOptions(W, H, gap)) {
    if (outer.rc.length !== bands.length) continue;
    const where = [];   // for each leaf of the outer frame: its parent's direction and whether it is the last child
    (function walk(t, dir, last) { if (!t) { where.push({ dir, last }); return; } t.kids.forEach((kid, i) => walk(kid, t.dir, i === t.kids.length - 1)); })(parseCode(outer.t, K.RAT), null, true);
    let partial = [{ inner: [] }];
    for (let i = 0; i < bands.length && partial.length; i++) {
      const [, , w, h] = outer.rc[i], m = bands[i].length;
      let fills;
      if (m === 1) fills = ['L'];
      else if (where[i].dir === 'c' && !where[i].last) fills = [];
      else fills = L.innerOptions(w, h, gap).filter((o) => o.rc.length === m && o.t[0] !== where[i].dir).map((o) => o.t);
      const next = [];
      for (const p of partial) for (const f of fills) {
        if (next.length >= LIMIT) break;
        next.push({ inner: p.inner.concat(f) });
      }
      partial = next;
    }
    for (const p of partial) { let n = 0; out.push({ code: outer.t.replace(/L/g, () => p.inner[n++]), outer: outer.t, inner: p.inner }); }
  }
  return out;
}

const plainFrame = (k) => `r${{ 2: 0, 3: 5, 4: 9 }[k]}(${'L'.repeat(k)})`;

// Pairs (i, j) where child i is graded above child j but drawn smaller.
function inversions(areas, grades) {
  let n = 0;
  for (let i = 0; i < grades.length; i++) for (let j = 0; j < grades.length; j++) {
    if (grades[i] > grades[j] && areas[i] < areas[j] - EPS) n++;
  }
  return n;
}

// The emphasis a frame gives: the dictionary's classification of its cells' shares of the page,
// and the size class (0 small, 1 medium, 2 large) of each cell, as the dictionary grades a page.
function emphasisOf(L, cells) {
  const areas = cells.map((c) => c.w * c.h), tot = areas.reduce((a, b) => a + b, 0);
  const sh = areas.map((a) => a / tot);
  const sig = areas.map((a) => { const u = (12 * a) / (L.PW * L.PH); return u < 1.6 ? 0 : u < 3.4 ? 1 : 2; }).join('');
  const f = areas.length > 1 ? L.classify(sh) : { type: 'flat', marks: [] };
  return { areas, type: f.type, marks: [...f.marks], sig };
}

// The emphasis type the children's grades ask for, by the dictionary's own classifier.
const inferredType = (L, grades) => (grades.length > 1 ? L.classify(grades.map((g) => WEIGHT[g])).type : null);

// Python's str.splitlines: the same breaks, and no empty line after a final break.
function splitLines(text) {
  const lines = text.split(/\r\n|[\n\r\v\f\x1c-\x1e\x85\u2028\u2029]/);
  if (lines[lines.length - 1] === '') lines.pop();
  return lines;
}

// lettering.wrapped_rows for one paragraph: rows it needs at perRow Latin letters, breaking at spaces and inside long words.
function paragraphRows(paragraph, perRow) {
  let rows = 1, line = 0;
  for (const word of paragraph.split(' ')) {
    let width = 0;
    for (const ch of word) width += WIDE_CHAR.test(ch) ? WIDE_LETTER : 1;
    let need = width + (line ? 1 : 0);
    if (line && line + need > perRow) { rows++; line = 0; need = width; }
    while (need > perRow) { rows++; need -= perRow; }
    line += need;
  }
  return rows;
}

// art_sheets.lettering_band: the share of a w x h cell's height the lettering strip takes off its top.
function letteringShare(w, h, letters) {
  const lines = (letters || []).filter(Boolean);
  if (!lines.length) return 0;
  const perRow = Math.max(8, Math.round(w / (h * 0.039)));
  const rows = lines.reduce((n, line) => n + splitLines(line).reduce((m, p) => m + paragraphRows(p, perRow), 0), 0);
  return Math.min(0.58, Math.max(0.21, 0.10 + rows * 0.105));
}

// Width over height of the art a w x h cell keeps under its lettering strip.
const artAspect = (w, h, letters) => w / (h * (1 - letteringShare(w, h, letters)));
const round3 = (v) => Math.round(v * 1000) / 1000;
const shapeBucket = (ar) => (ar < TALL_AR ? 'tall' : ar > WIDE_AR ? 'wide' : 'square');

// How far art of aspect `ar` falls outside the shape a child prefers, on a log scale; 0 inside it.
function shapePenalty(prefer, ar) {
  if (prefer === 'tall') return ar < TALL_AR ? 0 : Math.log(ar / TALL_AR);
  if (prefer === 'wide') return ar > WIDE_AR ? 0 : Math.log(WIDE_AR / ar);
  if (prefer === 'square') return ar >= TALL_AR && ar <= WIDE_AR ? 0 : Math.min(Math.abs(Math.log(ar / TALL_AR)), Math.abs(Math.log(ar / WIDE_AR)));
  return 0;
}

// Picks the frame for one page.
//   bands       the children's size grades in reading order (0 small, 1 medium, 2 large), grouped as the plan grouped them
//   bandGrades  one grade per group
//   requested   an emphasis type id from L.TYPES the node asks for, or null
//   wants       one {shape, letters} per child in reading order: its preferShape and the lettering over its art
function chooseFrame(dict, bands, bandGrades, requested = null, wants = []) {
  const { L, K, seeds, built } = dict;
  const target = bands.flat(), k = target.length;
  if (k === 0) return null;
  const gap = pageGap(L);
  const shapeOff = wants.some((want) => want.shape !== 'any')
    ? (cells) => cells.reduce((s, c, i) => s + (wants[i] ? shapePenalty(wants[i].shape, artAspect(c.w, c.h, wants[i].letters)) : 0), 0)
    : () => 0;
  if (k === 1) {
    const cells = pageCells(dict, 'L'), e = emphasisOf(L, cells);
    return { frame: 'L', gap, type: e.type, marks: e.marks, sig: e.sig,
      how: { source: 'single', dist: 0, cost: 0, shapePenalty: round3(shapeOff(cells)), monoOk: true, inversions: 0, typeMatch: requested ? requested === 'flat' : null } };
  }
  if (k > 8 && !(bands.length > 1 && bands.length <= 4 && bands.every((b) => b.length <= 4))) {
    return { frame: null, how: { source: 'none', reason: `${k} cells; the dictionary covers 2 to 8, or up to 4 groups of up to 4` } };
  }

  const W = L.PW, H = L.PH;
  const grouped = bands.length > 1 && bands.some((b) => b.length > 1);
  const inferred = inferredType(L, target);
  const builtOf = (code) => { let b = built.get(code); if (!b) { b = L.build(code); built.set(code, b); } return b; };
  const sigOf = (code) => [...builtOf(code).sig].map(Number);
  // Where the emphasis sits. The dictionary marks a frame's emphasized cells (`classify`); the plan's are
  // the cells of the highest grade when grades differ. Counts the cells marked on one side only.
  const offMark = (marks, want) => {
    const top = Math.max(...want), wanted = top > Math.min(...want) ? want.map((v, i) => (v === top ? i : -1)).filter((i) => i >= 0) : [];
    return wanted.filter((i) => !marks.includes(i)).length + marks.filter((i) => !wanted.includes(i)).length;
  };
  // The dictionary grades a cell against the whole page (small under 13%, large from 28%).
  // With 2 to 4 cells nothing is small on that scale, so both orders are lowered to start at 0.
  const lowered = (a) => { const m = Math.min(...a); return a.map((v) => v - m); };
  const gradeDist = (sig, want) => (want.length <= 4 ? L.dist(lowered(sig), lowered(want)) : L.dist(sig, want));
  // Everything the ranking needs about one candidate, measured on the geometry the reader draws.
  const measure = (code, i) => {
    const cells = pageCells(dict, code), e = emphasisOf(L, cells);
    return {
      code, i, e,
      inv: inversions(e.areas, target),
      typeMiss: requested ? Number(e.type !== requested) : 0,
      inferredMiss: inferred ? Number(e.type !== inferred) : 0,
      shape: shapeOff(cells),
    };
  };
  const first = (ranked, keys) => ranked.sort((a, b) => keys.reduce((d, key) => d || a[key] - b[key], 0) || a.i - b.i)[0];
  // A frame that inverts importance is only taken when no candidate keeps it.
  const keep = (ranked) => { const mono = ranked.filter((c) => c.inv === 0); return mono.length ? mono : ranked; };
  const done = (best, how) => ({
    frame: best.code, gap, type: best.e.type, marks: best.e.marks, sig: best.e.sig,
    how: { ...how, dist: best.dist, cost: round3(best.cost), shapePenalty: round3(best.shape), monoOk: best.inv === 0, inversions: best.inv,
      typeMatch: requested ? best.e.type === requested : null, inferredType: inferred },
  });

  // Hierarchy first: the groups share the page by their own grades, then each group shares its
  // rectangle among its members.
  if (grouped && bands.length <= 4 && bands.every((b) => b.length <= 4)) {
    const pool = nestedOptions(L, K, bands, W, H, gap);
    if (pool.length) {
      const ranked = keep(pool.map((c, i) => {
        const m = measure(c.code, i);
        const groups = gradeDist(sigOf(c.outer), bandGrades);
        const inside = bands.reduce((d, b, j) => d + (b.length > 1 ? gradeDist(sigOf(c.inner[j]), b) : 0), 0);
        const marks = offMark([...builtOf(c.outer).marks], bandGrades) + bands.reduce((d, b, j) => d + (b.length > 1 ? offMark([...builtOf(c.inner[j]).marks], b) : 0), 0);
        return { ...m, groups, inside, marks, dist: groups + inside, cost: L.shapePen(pageCells(dict, c.code).map((q) => [q.x, q.y, q.w, q.h]), c.code) };
      }));
      return done(first(ranked, ['inv', 'typeMiss', 'groups', 'inside', 'inferredMiss', 'marks', 'shape', 'cost']), { source: 'nested', pool: pool.length, hierarchy: 'kept' });
    }
    if (k > 8) return { frame: null, how: { source: 'none', reason: `${k} cells in groups that no nested split fits` } };
  }

  const how = {};
  let pool;
  if (k <= 4) {
    how.source = 'inner';
    pool = L.innerOptions(W, H, gap).filter((o) => o.rc.length === k).map((o) => ({ code: o.t }));
    if (!pool.length) { how.source = 'plain'; how.reason = 'the dictionary has no split of this page'; pool = [{ code: plainFrame(k) }]; }
  } else {
    how.source = 'seeds';
    pool = seeds.filter((b) => b.n === k).map((b) => ({ code: b.tree, seed: b }));
  }

  // The groups could not be nested (too many, or no nested split fits): keep them together if any frame can.
  let at = 0;
  const together = bands.map((b) => { const r = [at, at + b.length - 1]; at += b.length; return r; }).filter((r) => r[1] > r[0]).map((r) => r.join('-'));
  const ranked = keep(pool.map((c, i) => {
    const m = measure(c.code, i);
    const { ranges } = subtreeRanges(parseCode(c.code, K.RAT));
    const b = c.seed || builtOf(c.code);
    const cost = c.seed ? c.seed.score : L.shapePen(pageCells(dict, c.code).map((q) => [q.x, q.y, q.w, q.h]), c.code);
    return { ...m, split: together.some((r) => !ranges.has(r)) ? 1 : 0, dist: gradeDist([...b.sig].map(Number), target), marks: offMark(m.e.marks, target), cost };
  }));
  const best = first(ranked, ['inv', 'typeMiss', 'split', 'dist', 'inferredMiss', 'marks', 'shape', 'cost']);
  how.pool = pool.length;
  if (grouped) how.hierarchy = best.split ? 'relaxed' : 'kept';
  return done(best, how);
}

const round = (v) => Math.round(v * 1e4) / 1e4;

// tree: {root: {id, grade, emphasisType?, preferShape?, letters?, bands: [[node, ...], ...], bandGrades?: [grade, ...]}}.
// Returns the frames file. Each node's box is its rectangle on its parent's page; the root's is the page itself.
function chooseAll(tree, dict = loadDictionary()) {
  const { L } = dict;
  const nodes = {}, warnings = [];
  const grade = (g) => GRADE[g] ?? 1;
  const shapeOf = (n) => (SHAPES.has(n.preferShape) ? n.preferShape : 'any');
  (function visit(n, box, depth, parent) {
    if (nodes[n.id]) throw new Error(`duplicate node id ${n.id}`);
    if (depth > MAX_DEPTH) warnings.push({ id: n.id, note: `depth ${depth} is below the deepest level the reader opens (${MAX_DEPTH})` });
    let requested = null;
    if (n.emphasisType != null) {
      if (dict.types.has(n.emphasisType)) requested = n.emphasisType;
      else warnings.push({ id: n.id, note: `unknown emphasisType "${n.emphasisType}"; the dictionary names ${[...dict.types].join(', ')}` });
    }
    if (n.preferShape != null && !SHAPES.has(n.preferShape)) {
      warnings.push({ id: n.id, note: `unknown preferShape "${n.preferShape}"; expected ${[...SHAPES].join(', ')}; treated as any` });
    }
    const kept = (n.bands || []).map((b, i) => ({ b, g: (n.bandGrades || [])[i] })).filter((x) => x.b.length);
    const bands = kept.map((x) => x.b);
    const kids = bands.flat();
    const artAr = artAspect(box.w, box.h, n.letters);
    const rec = {
      depth, parent, box: [box.x, box.y, box.w, box.h].map(round), ar: round(box.w / box.h),
      ...(n.preferShape != null && { preferShape: shapeOf(n) }), artAr: round3(artAr), shapeBucket: shapeBucket(artAr),
      pageMode: PAGE_MODE, grade: Object.keys(GRADE).find((g) => GRADE[g] === grade(n.grade)), requestedType: requested, kids: [],
    };
    nodes[n.id] = rec;
    if (!kids.length) return;
    // a group's own grade comes from the plan; without one it is its largest member's
    const bandGrades = kept.map((x) => (x.g != null ? grade(x.g) : Math.max(...x.b.map((c) => grade(c.grade)))));
    const wants = kids.map((kid) => ({ shape: shapeOf(kid), letters: kid.letters }));
    const pick = chooseFrame(dict, bands.map((b) => b.map((c) => grade(c.grade))), bandGrades, requested, wants);
    rec.frame = pick.frame;
    rec.how = pick.how;
    if (!pick.frame) {
      warnings.push({ id: n.id, note: pick.how.reason, unframed: true });
      return;
    }
    Object.assign(rec, { gap: round(pick.gap), emphasisType: pick.type, marks: pick.marks, sig: pick.sig });
    if (pick.how.source === 'plain') warnings.push({ id: n.id, note: pick.how.reason });
    if (pick.how.hierarchy === 'relaxed') warnings.push({ id: n.id, note: 'no frame keeps every group together' });
    if (!pick.how.monoOk) warnings.push({ id: n.id, note: `no frame gives every more important child at least the area of a less important one (${pick.how.inversions} inversions)` });
    if (pick.how.typeMatch === false) warnings.push({ id: n.id, note: `no frame gives the requested emphasis "${requested}"; chose "${pick.type}"` });
    const cells = pageCells(dict, pick.frame);
    rec.kids = kids.map((kid) => kid.id);   // the frame's leaves in reading order
    kids.forEach((kid, i) => visit(kid, cells[i], depth + 1, n.id));
  })(tree.root, vis(pageRect(L)), 0, null);
  return { schema: SCHEMA, pageMode: PAGE_MODE, page: { w: L.PW, h: L.PH }, nodes, warnings };
}

function main(argv) {
  const arg = (name) => { const i = argv.indexOf(name); return i < 0 ? null : argv[i + 1]; };
  if (argv.includes('--help')) {
    console.log('usage: choose_frames.cjs [--in tree.json] [--out frames.json] [--strict]\n  tree.json: {"root": {"id", "grade", "emphasisType"?, "preferShape"?, "letters"?, "bands": [[node, ...], ...], "bandGrades": [grade, ...]}}; stdin and stdout when omitted.\n  Every node with children gets its own 276 x 400 page.\n  preferShape (wide, tall, square or any) only orders frames that tie on every dictionary rule.\n  --strict exits 2 when a cell could not be framed.');
    return 0;
  }
  const tree = JSON.parse(fs.readFileSync(arg('--in') || 0, 'utf8'));
  const result = chooseAll(tree);
  const text = JSON.stringify(result, null, 1) + '\n';
  if (arg('--out')) fs.writeFileSync(arg('--out'), text); else process.stdout.write(text);
  for (const w of result.warnings) console.error(`frames: ${w.id}: ${w.note}`);
  return argv.includes('--strict') && result.warnings.some((w) => w.unframed) ? 2 : 0;
}

module.exports = { SCHEMA, PAGE_MODE, loadDictionary, parseCode, nestingViolations, subtreeRanges, cutCells, vis, pageCells, inversions, emphasisOf, artAspect, shapeBucket, shapePenalty, chooseFrame, chooseAll };
if (require.main === module) process.exitCode = main(process.argv.slice(2));

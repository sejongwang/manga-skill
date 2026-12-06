#!/usr/bin/env node
'use strict';
// Picks one fixed frame for every cell of the comic, at build time.
//
// Every ranking number comes from the cut layout dictionary in assets/cutdict, which is used for its
// original ranking and geometry: `innerOptions` and the seed list supply candidates, `dist` compares size-grade order,
// `shapePen` + `nbPen` (in a cell) or the seed's own `score` (on the page) break ties.
// This file only decides what to ask the dictionary and lays the answer out the way the reader does.
// See references/illustration.md.

const fs = require('fs');
const path = require('path');
const vm = require('vm');

const DICT_DIR = path.join(__dirname, '..', 'assets', 'cutdict');
const SCHEMA = 'manga/metro-comic-frames/v1';
const GRADE = { small: 0, medium: 1, large: 2 };

// Gutter between the cells of a node `depth` levels below the page, in the units where that node
// is as large as a page: the dictionary's page gutter for the page, its in-cell gutter below.
const gapFor = (L, depth) => (depth === 0 ? L.PG[0] : L.gapAt(depth));

function loadDictionary(dir = DICT_DIR) {
  const src = fs.readFileSync(path.join(dir, 'layout-logic.js'), 'utf8');
  const ctx = vm.createContext({ module: { exports: {} } });
  vm.runInContext(src, ctx, { filename: 'layout-logic.js' });
  const L = ctx.module.exports;
  // The ratio table and the in-cell limits are not exported, so read them from the same scope.
  const K = vm.runInContext('({RAT, IN_MINW, IN_MINH, AMIN, AMAX})', ctx);
  const seeds = JSON.parse(fs.readFileSync(path.join(dir, 'seeds.json'), 'utf8')).map((code) => L.build(code));
  return { L, K, seeds, built: new Map() };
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

// Frames for a cell whose children come in groups: `innerOptions` once for the groups, then once more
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
    let partial = [{ inner: [], rc: [] }];
    for (let i = 0; i < bands.length && partial.length; i++) {
      const [x, y, w, h] = outer.rc[i], m = bands[i].length;
      let fills;
      if (m === 1) fills = [{ t: 'L', rc: [[0, 0, w, h]] }];
      else if (where[i].dir === 'c' && !where[i].last) fills = [];
      else fills = L.innerOptions(w, h, gap).filter((o) => o.rc.length === m && o.t[0] !== where[i].dir);
      const next = [];
      for (const p of partial) for (const f of fills) {
        if (next.length >= LIMIT) break;
        next.push({ inner: p.inner.concat(f.t), rc: p.rc.concat(f.rc.map((q) => [q[0] + x, q[1] + y, q[2], q[3]])) });
      }
      partial = next;
    }
    for (const p of partial) { let n = 0; out.push({ code: outer.t.replace(/L/g, () => p.inner[n++]), outer: outer.t, inner: p.inner, rc: p.rc }); }
  }
  return out;
}

function plainFrame(k, box) {
  const dir = box.h >= box.w ? 'r' : 'c';
  return `${dir}${{ 2: 0, 3: 5, 4: 9 }[k]}(${'L'.repeat(k)})`;
}

// Picks the frame for one cell.
//   bands       the children's size grades in reading order (0 small, 1 medium, 2 large), grouped as the plan grouped them
//   bandGrades  one grade per group
//   box         the cell's drawn box in page units {x, y, w, h}
//   others      the drawn boxes of every other cell visible while this one is open
function chooseFrame(dict, bands, bandGrades, box, depth, others) {
  const { L, K, seeds, built } = dict;
  const target = bands.flat(), k = target.length;
  if (k === 0) return null;
  if (k === 1) return { frame: 'L', gap: 0, how: { source: 'single' } };

  // The reader zooms until the opened cell fills the view, so the dictionary is asked about a
  // cell of the same shape scaled to the area of its page. `gap / s` is the gutter on the page.
  const s = Math.sqrt((L.PW * L.PH) / (box.w * box.h));
  const W = box.w * s, H = box.h * s, gap = gapFor(L, depth);
  const onPage = depth === 0;
  const grouped = bands.length > 1 && bands.some((b) => b.length > 1);

  const builtOf = (code) => { let b = built.get(code); if (!b) { b = L.build(code); built.set(code, b); } return b; };
  const sigOf = (code) => [...builtOf(code).sig].map(Number);
  // Where the emphasis sits. The dictionary marks a frame's emphasized cells (`classify`); the plan's are
  // the cells of the highest grade when grades differ. Counts the cells marked on one side only.
  const offMark = (b, want) => {
    const top = Math.max(...want), wanted = top > Math.min(...want) ? want.map((v, i) => (v === top ? i : -1)).filter((i) => i >= 0) : [];
    return wanted.filter((i) => !b.marks.includes(i)).length + [...b.marks].filter((i) => !wanted.includes(i)).length;
  };
  // The dictionary grades a cell against the whole page (small under 13%, large from 28%).
  // With 2 to 4 cells nothing is small on that scale, so both orders are lowered to start at 0.
  const lowered = (a) => { const m = Math.min(...a); return a.map((v) => v - m); };
  const gradeDist = (sig, want) => (want.length <= 4 ? L.dist(lowered(sig), lowered(want)) : L.dist(sig, want));
  const inCell = (rc, code) => L.shapePen(rc, code) + L.nbPen(box, rc.map((q) => q.map((v) => v / s)), others);
  const first = (ranked, keys) => ranked.sort((a, b) => keys.reduce((d, key) => d || a[key] - b[key], 0) || a.i - b.i)[0];
  const done = (best, how) => ({ frame: best.code, gap: gap / s, how: { ...how, dist: best.dist, cost: Math.round(best.cost * 1000) / 1000 } });

  // Hierarchy first: the groups share the cell by their own grades, then each group shares its
  // rectangle among its members. Below the page this is the only way the dictionary splits a cell.
  if (grouped && bands.length <= 4 && bands.every((b) => b.length <= 4)) {
    const pool = nestedOptions(L, K, bands, W, H, gap);
    if (pool.length) {
      const best = first(pool.map((c, i) => {
        const groups = gradeDist(sigOf(c.outer), bandGrades);
        const inside = bands.reduce((d, b, j) => d + (b.length > 1 ? gradeDist(sigOf(c.inner[j]), b) : 0), 0);
        const marks = offMark(builtOf(c.outer), bandGrades) + bands.reduce((d, b, j) => d + (b.length > 1 ? offMark(builtOf(c.inner[j]), b) : 0), 0);
        return { code: c.code, groups, inside, marks, dist: groups + inside, cost: inCell(c.rc, c.code), i };
      }), ['groups', 'inside', 'marks', 'cost']);
      return done(best, { source: 'nested', pool: pool.length, hierarchy: 'kept' });
    }
  }

  const how = {};
  let pool;
  if (k <= 4) {
    how.source = 'inner';
    pool = L.innerOptions(W, H, gap).filter((o) => o.rc.length === k).map((o) => ({ code: o.t, rc: o.rc }));
    if (!pool.length) return { frame: plainFrame(k, box), gap: gap / s, how: { source: 'plain', reason: 'the dictionary has no split of this cell' } };
  } else if (k <= 8) {
    how.source = 'seeds';
    pool = seeds.filter((b) => b.n === k).map((b) => ({ code: b.tree, seed: b, rc: onPage ? null : L.cellsOf(b.tree, W, H, gap) }));
    if (!onPage) {
      const fits = pool.filter((c) => c.rc.every((q) => q[2] >= K.IN_MINW && q[3] >= K.IN_MINH && q[2] / q[3] >= K.AMIN && q[2] / q[3] <= K.AMAX));
      how.limits = fits.length ? 'kept' : 'relaxed';
      if (fits.length) pool = fits;
    }
  } else {
    return { frame: null, how: { source: 'none', reason: `${k} cells; the dictionary covers 2 to 8, or up to 4 groups of up to 4` } };
  }

  // The groups could not be nested (too many, or no nested split fits): keep them together if any frame can.
  let at = 0;
  const together = bands.map((b) => { const r = [at, at + b.length - 1]; at += b.length; return r; }).filter((r) => r[1] > r[0]).map((r) => r.join('-'));
  const best = first(pool.map((c, i) => {
    const { ranges } = subtreeRanges(parseCode(c.code, K.RAT));
    const b = c.seed || builtOf(c.code);
    return { code: c.code, split: together.some((r) => !ranges.has(r)) ? 1 : 0, dist: gradeDist([...b.sig].map(Number), target), marks: offMark(b, target), cost: c.seed && onPage ? c.seed.score : inCell(c.rc, c.code), i };
  }), ['split', 'dist', 'marks', 'cost']);
  how.pool = pool.length;
  if (grouped) how.hierarchy = best.split ? 'relaxed' : 'kept';
  return done(best, how);
}

const round = (v) => Math.round(v * 1e4) / 1e4;

// tree: {root: {id, grade, bands: [[node, ...], ...], bandGrades?: [grade, ...]}}. Returns the frames file.
function chooseAll(tree, dict = loadDictionary()) {
  const { L, K } = dict;
  const nodes = {}, warnings = [];
  (function visit(n, R, depth, others, parent) {
    if (nodes[n.id]) throw new Error(`duplicate node id ${n.id}`);
    const box = vis(R);
    const grade = (g) => GRADE[g] ?? 1;
    const kept = (n.bands || []).map((b, i) => ({ b, g: (n.bandGrades || [])[i] })).filter((x) => x.b.length);
    const bands = kept.map((x) => x.b);
    const kids = bands.flat();
    // a group's own grade comes from the plan; without one it is its largest member's
    const bandGrades = kept.map((x) => (x.g != null ? grade(x.g) : Math.max(...x.b.map((c) => grade(c.grade)))));
    const pick = chooseFrame(dict, bands.map((b) => b.map((c) => grade(c.grade))), bandGrades, box, depth, others);
    const rec = { depth, parent, box: [box.x, box.y, box.w, box.h].map(round), ar: round(box.w / box.h) };
    if (pick) { rec.frame = pick.frame; if (pick.frame) rec.gap = round(pick.gap); rec.how = pick.how; }
    nodes[n.id] = rec;
    if (!pick) return;
    if (pick.how.source === 'plain' || pick.how.hierarchy === 'relaxed' || pick.how.limits === 'relaxed') {
      warnings.push({ id: n.id, note: pick.how.source === 'plain' ? pick.how.reason : pick.how.hierarchy === 'relaxed' ? 'no frame keeps every group together' : 'no frame keeps every cell inside the in-cell limits' });
    }
    if (!pick.frame) {
      warnings.push({ id: n.id, note: pick.how.reason, unframed: true });
      return;
    }
    const cells = cutCells(R, parseCode(pick.frame, K.RAT), pick.gap, K.RAT);
    rec.kids = kids.map((kid) => kid.id);   // the frame's leaves in reading order
    kids.forEach((kid, i) => visit(kid, cells[i], depth + 1, others.concat(cells.filter((_, j) => j !== i).map(vis)), n.id));
  })(tree.root, { x: 0, y: 0, w: L.PW, h: L.PH, eg: [0, 0, 0, 0] }, 0, [], null);
  return { schema: SCHEMA, page: { w: L.PW, h: L.PH }, nodes, warnings };
}

function main(argv) {
  const arg = (name) => { const i = argv.indexOf(name); return i < 0 ? null : argv[i + 1]; };
  if (argv.includes('--help')) {
    console.log('usage: choose_frames.cjs [--in tree.json] [--out frames.json] [--strict]\n  tree.json: {"root": {"id", "grade", "bands": [[node, ...], ...], "bandGrades": [grade, ...]}}; stdin and stdout when omitted.\n  --strict exits 2 when a cell could not be framed.');
    return 0;
  }
  const tree = JSON.parse(fs.readFileSync(arg('--in') || 0, 'utf8'));
  const result = chooseAll(tree);
  const text = JSON.stringify(result, null, 1) + '\n';
  if (arg('--out')) fs.writeFileSync(arg('--out'), text); else process.stdout.write(text);
  for (const w of result.warnings) console.error(`frames: ${w.id}: ${w.note}`);
  return argv.includes('--strict') && result.warnings.some((w) => w.unframed) ? 2 : 0;
}

module.exports = { SCHEMA, loadDictionary, parseCode, subtreeRanges, cutCells, vis, gapFor, chooseFrame, chooseAll };
if (require.main === module) process.exitCode = main(process.argv.slice(2));

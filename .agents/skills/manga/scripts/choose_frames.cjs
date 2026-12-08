#!/usr/bin/env node
'use strict';
// Picks one fixed frame for every cell of the comic that has children, at build time.
//
// Each cut has a world-space box on the 276 x 400 comic page and a stageBox on its parent's
// full-resolution illustration stage. Each openable cut has a stage of its own at its world aspect.
// Rank dictionary frames on that stage, then map the winner's cuts into the parent's world box.
// Grade order, then a visible size step between differently graded siblings, come first. The dictionary's frames
// keep every cell within its leaf aspect; only when none of them draws a higher grade larger does a frame its
// grammar writes beyond those bounds compete, the least stretched first, and only one that leaves each cut's art
// under its lettering at least the dictionary's smallest cell. Requested emphasis, grade distance and marks precede
// the softer art shape and dictionary shape/neighbor costs.

const fs = require('fs');
const path = require('path');
const vm = require('vm');

const DICT_DIR = path.join(__dirname, '..', 'assets', 'cutdict');
const SCHEMA = 'manga/metro-comic-frames/v1';
const PAGE_MODE = 'in-place';
const GRADE = { small: 0, medium: 1, large: 2 };
// Area weights a grade stands for, used only to name the emphasis the grades ask for.
const WEIGHT = [1, 2, 4];
const MAX_DEPTH = 5;
const EPS = 1e-3;
// A cut graded above a sibling is drawn more than this many times its area whenever some legal frame allows it.
const TIE_SHARE = 1.02;
const SHAPES = new Set(['wide', 'tall', 'square', 'any']);
// Art aspect (width over height) below which art reads as tall and above which it reads as wide.
const TALL_AR = 0.7;
const WIDE_AR = 1.4;
// A wide (East Asian) character's width in average Latin letters, lettering.py WIDE.
const WIDE_LETTER = 1 / 0.6;
// Approximates unicodedata.east_asian_width in "WF" for the scripts the comic letters.
const WIDE_CHAR = /[\u1100-\u115F\u2E80-\u303E\u3041-\u33FF\u3400-\u4DBF\u4E00-\u9FFF\uA000-\uA4CF\uA960-\uA97F\uAC00-\uD7A3\uF900-\uFAFF\uFE10-\uFE19\uFE30-\uFE6F\uFF00-\uFF60\uFFE0-\uFFE6\u{1F300}-\u{1F64F}\u{1F900}-\u{1F9FF}\u{20000}-\u{3FFFD}]/u;
// The reader's lettering size in world units (reader.js CONFIG.font, art_sheets.READER_FONT).
const READER_FONT = 12.5;
// The dictionary's page declaration, which a stage of another size replaces.
const PAGE_DECL = /const PW=[\d.]+,PH=[\d.]+/;

// The cut layout dictionary. With a stage [w, h] it is the same dictionary drawn on a page of that size, and its
// seeds are only those whose every cell keeps the dictionary's leaf aspect there, measured as innerOptions measures.
function loadDictionary(dir = DICT_DIR, stage = null) {
  let src = fs.readFileSync(path.join(dir, 'layout-logic.js'), 'utf8');
  if (stage) {
    if (!PAGE_DECL.test(src)) throw new Error('layout-logic.js no longer declares its page as "const PW=..,PH=.."');
    src = src.replace(PAGE_DECL, `const PW=${stage[0]},PH=${stage[1]}`);
  }
  const ctx = vm.createContext({ module: { exports: {} } });
  vm.runInContext(src, ctx, { filename: 'layout-logic.js' });
  const L = ctx.module.exports;
  // The ratio table, the leaf aspect bounds and the smallest cell are not exported, so read them from the same scope.
  const K = vm.runInContext('({RAT, AMIN, AMAX, IN_MINW, IN_MINH})', ctx);
  const legal = (code) => L.cellsOf(code, L.PW, L.PH, L.PG[0]).every(([, , w, h]) => w / h >= K.AMIN && w / h <= K.AMAX);
  const seeds = JSON.parse(fs.readFileSync(path.join(dir, 'seeds.json'), 'utf8')).filter((code) => !stage || legal(code)).map((code) => L.build(code));
  return { L, K, seeds, types: new Set(L.TYPES.map((t) => t.id)), built: new Map(), dir, stage, stages: new Map() };
}

// The stage a cell opens onto: the dictionary page's area at the cell's own aspect, clamped to AMIN..AMAX.
function stageOf(dict, box) {
  const { L, K } = dict, area = L.PW * L.PH, ar = Math.min(K.AMAX, Math.max(K.AMIN, box.w / box.h));
  return [round2(Math.sqrt(area * ar)), round2(Math.sqrt(area / ar))];
}

// The dictionary drawn on a stage; the dictionary itself on its own page.
function dictAt(dict, stage) {
  if (stage[0] === dict.L.PW && stage[1] === dict.L.PH) return dict;
  const key = stage.join('x');
  if (!dict.stages.has(key)) dict.stages.set(key, loadDictionary(dict.dir, stage));
  return dict.stages.get(key);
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

// Frames the dictionary's grammar writes for cuts of these grades (layout-logic.js innerOptions without its size and
// aspect limits: ratios from RAT, a split never nests the same direction, inside a column split only the last cell
// holds stacked rows) whose cells, drawn on L's page with its gutters as cutCells draws them, show every cut graded
// above a sibling more than TIE_SHARE times its area. With `groups`, [first, last] leaf ranges, only frames in which
// every group is one subtree; with `room(i, cell)`, only frames whose every drawn cell it accepts. Walked depth first
// in reading order, a branch dropped as soon as a placed cell or a split breaks that; stops after `limit` frames or
// `budget` placed cells.
function separatingFrames(grades, L, RAT, limit = 2000, budget = 4e6, groups = [], room = () => true) {
  const out = [], areas = [], gap = pageGap(L);
  const fits = () => {
    const j = areas.length - 1, s = areas[j];
    for (let i = 0; i < j; i++) {
      if (grades[i] > grades[j] && !(areas[i] > s * TIE_SHARE)) return false;
      if (grades[i] < grades[j] && !(s > areas[i] * TIE_SHARE)) return false;
    }
    return true;
  };
  // Whether a child of a split over leaves ns..ne may take leaves cs..ce: each group it touches lies inside it, or
  // the whole split lies inside that group.
  const keeps = (cs, ce, ns, ne) => groups.every(([gs, ge]) => ge < cs || gs > ce || (gs >= cs && ge <= ce) || (gs <= ns && ge >= ne));
  // The codes of a subtree of n cells in the cell R under a split in direction `last`; while one is yielded its
  // cells' drawn areas sit on top of `areas`.
  function* tree(n, last, R) {
    if (n === 1) {
      budget--;
      const c = vis(R);
      if (!room(areas.length, c)) return;
      areas.push(c.w * c.h);
      if (fits()) yield 'L';
      areas.pop();
      return;
    }
    for (const d of ['r', 'c']) {
      if (d === last) continue;
      for (let ri = 0; ri < RAT.length; ri++) if (RAT[ri].length <= n) yield* kids(d, ri, 0, n, R, 0, `${d}${ri}(`, areas.length);
    }
  }
  // Child j of R split in direction d by ratio ri onward, the children before it taking `o` of R.
  function* kids(d, ri, j, left, R, o, code, ns) {
    const r = RAT[ri], end = r.length - 1;
    if (j > end) { if (!left) yield `${code})`; return; }
    const c = d === 'r'
      ? { x: R.x, y: R.y + o, w: R.w, h: R.h * r[j], eg: [R.eg[0], j ? gap : R.eg[1], R.eg[2], j < end ? gap : R.eg[3]] }
      : { x: R.x + o, y: R.y, w: R.w * r[j], h: R.h, eg: [j ? gap : R.eg[0], R.eg[1], j < end ? gap : R.eg[2], R.eg[3]] };
    const next = o + (d === 'r' ? c.h : c.w);
    const cs = areas.length, ne = cs + left - 1;
    for (let m = 1; m <= left - (end - j) && budget > 0; m++) {
      if (d === 'c' && m > 1 && j < end) continue;
      if (!keeps(cs, cs + m - 1, ns, ne)) continue;
      for (const sub of tree(m, d, c)) yield* kids(d, ri, j + 1, left - m, R, next, code + sub, ns);
    }
  }
  for (const code of tree(grades.length, null, pageRect(L))) {
    out.push(code);
    if (out.length >= limit || budget <= 0) break;
  }
  return out;
}

// How far a frame's cells fall outside the dictionary's leaf aspect AMIN..AMAX, as innerOptions measures cells, on a
// log scale summed over cells; 0 for a frame the dictionary itself offers.
function stretchOf(L, K, code) {
  return L.cellsOf(code, L.PW, L.PH, L.PG[0]).reduce((s, [, , w, h]) => s + Math.max(0, Math.log(K.AMIN / (w / h)), Math.log((w / h) / K.AMAX)), 0);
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

// The ways to read k cuts in order as 2 to 4 consecutive groups of 1 to 4: the groupings nestedOptions can split.
function groupings(k) {
  const out = [];
  (function grow(left, sizes) {
    if (!left) { if (sizes.length >= 2) out.push(sizes); return; }
    if (sizes.length === 4) return;
    for (let s = 1; s <= Math.min(4, left); s++) grow(left - s, sizes.concat(s));
  })(k, []);
  return out;
}

// Pairs (i, j) where child i is graded above child j but drawn smaller.
function inversions(areas, grades) {
  let n = 0;
  for (let i = 0; i < grades.length; i++) for (let j = 0; j < grades.length; j++) {
    if (grades[i] > grades[j] && areas[i] < areas[j] - EPS) n++;
  }
  return n;
}

// Pairs (i, j) where child i is graded above child j but drawn no more than TIE_SHARE larger, so the two read as
// one size.
function ties(areas, grades) {
  let n = 0;
  for (let i = 0; i < grades.length; i++) for (let j = 0; j < grades.length; j++) {
    if (grades[i] > grades[j] && areas[i] <= areas[j] * TIE_SHARE) n++;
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

// Python's round(v, 4) for a positive v: the nearest multiple of 1e-4 to v's exact value, an exact tie to the
// even digit (toFixed breaks ties upward; 60 digits hold every double in the share's range exactly).
function pyRound4(v) {
  const exact = v.toFixed(60), dot = exact.indexOf('.');
  const tieDown = /^50*$/.test(exact.slice(dot + 5)) && Number(exact[dot + 4]) % 2 === 0;
  return Number(tieDown ? exact.slice(0, dot + 5) : v.toFixed(4));
}

// art_sheets.lettering_band: the share of a w x h cell's height the lettering strip takes off its top, from the
// rows the lettering needs at the reader's fixed size in world units.
function letteringShare(w, h, letters) {
  const lines = (letters || []).filter(Boolean);
  if (!lines.some((line) => typeof line === 'string')) return 0;
  const F = READER_FONT;
  const perRow = Math.max(8, Math.floor((w - 1.4 * F) / (0.62 * F)));
  const rows = lines.reduce((n, line) => n + splitLines(String(line)).reduce((m, p) => m + paragraphRows(p, perRow), 0), 0);
  const bandH = 1.0 * F + rows * (1.28 * F);
  return pyRound4(Math.min(0.55, Math.max(0.14, bandH / h)));
}

// Width over height of the art a w x h cell keeps under its lettering strip.
const artAspect = (w, h, letters) => w / (h * (1 - letteringShare(w, h, letters)));
const round2 = (v) => Math.round(v * 100) / 100;
const round3 = (v) => Math.round(v * 1000) / 1000;
const round4 = (v) => Math.round(v * 1e4) / 1e4;
const rectArray = ({ x, y, w, h }) => [x, y, w, h].map(round4);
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
//   shares      the grades the dictionary's grade distance reads, grouped like bands: a cut whose tie with its
//               siblings the build broke (frame_tree tiedGrade) keeps its shared grade here, so it is drawn larger by
//               the smallest step a frame allows; grade order and the size step still follow bands
function chooseFrame(dict, bands, bandGrades, requested = null, wants = [], neighbors = [], worldScale = [1, 1], shares = bands) {
  const { L, K, seeds, built } = dict;
  const target = bands.flat(), shared = shares.flat(), k = target.length;
  if (k === 0) return null;
  const gap = pageGap(L);
  // A frame beyond the leaf aspect may squeeze a cut the dictionary would never draw. It competes only if the art each
  // cut keeps under its lettering is at least the dictionary's smallest cell, IN_MINW x IN_MINH on this stage; a sheet
  // draws a stage at 2.5 px a unit or more, which leaves that art well over the 32 px art_sheets paints into.
  const room = (i, c) => c.w >= K.IN_MINW && c.h * (1 - letteringShare(c.w, c.h, wants[i] && wants[i].letters)) >= K.IN_MINH;
  const shapeOff = wants.some((want) => want.shape !== 'any')
    ? (cells) => cells.reduce((s, c, i) => s + (wants[i] ? shapePenalty(wants[i].shape, artAspect(round4(c.w), round4(c.h), wants[i].letters)) : 0), 0)
    : () => 0;
  if (k === 1) {
    const cells = pageCells(dict, 'L'), e = emphasisOf(L, cells);
    return { frame: 'L', gap, type: e.type, marks: e.marks, sig: e.sig,
      how: { source: 'single', dist: 0, cost: 0, nbPen: 0, shapePenalty: round3(shapeOff(cells)), monoOk: true, inversions: 0, typeMatch: requested ? requested === 'flat' : null } };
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
  const measure = ({ code, seed }, i) => {
    const cells = pageCells(dict, code), e = emphasisOf(L, cells);
    const rects = cells.map(c => [c.x, c.y, c.w, c.h]);
    const nbPen = neighbors.length ? L.nbPen(pageRect(L), rects, neighbors) : 0;
    // Rounding a width and height independently can change a near-tie in the saved coordinates.
    const areasAt = (sx, sy) => cells.map(c => round4(c.w * sx) * round4(c.h * sy));
    const stage = areasAt(1, 1), world = areasAt(...worldScale);
    return {
      code, i, e, nbPen, cost: (seed ? seed.score : L.shapePen(rects, code)) + nbPen,
      inv: inversions(e.areas, target) || inversions(stage, target) || inversions(world, target),
      // A flat request asks for equal cuts, so equal cuts do not count against it.
      ties: requested === 'flat' ? 0 : Math.max(ties(e.areas, target), ties(stage, target), ties(world, target)),
      stretch: stretchOf(L, K, code),
      typeMiss: requested ? Number(e.type !== requested) : 0,
      inferredMiss: inferred ? Number(e.type !== inferred) : 0,
      shape: shapeOff(cells),
    };
  };
  const first = (ranked, keys) => ranked.sort((a, b) => keys.reduce((d, key) => d || a[key] - b[key], 0) || a.i - b.i)[0];
  const done = (best, how) => ({
    frame: best.code, gap, type: best.e.type, marks: best.e.marks, sig: best.e.sig,
    how: { ...how, dist: best.dist, cost: round3(best.cost), nbPen: round3(best.nbPen), shapePenalty: round3(best.shape), monoOk: best.inv === 0, inversions: best.inv, ties: best.ties,
      stretch: round3(best.stretch),
      typeMatch: requested ? best.e.type === requested : null, inferredType: inferred },
  });

  // Hierarchy first: the groups share the page by their own grades, then each group shares its
  // rectangle among its members.
  // A nested frame that keeps grade order and the size step wins outright; otherwise a flat frame may do better.
  let nested = null, nestedPool = 0;
  if (grouped && bands.length <= 4 && bands.every((b) => b.length <= 4)) {
    const pool = nestedOptions(L, K, bands, W, H, gap);
    nestedPool = pool.length;
    if (pool.length) {
      nested = first(pool.map((c, i) => {
        const m = measure(c, i);
        const groups = gradeDist(sigOf(c.outer), bandGrades);
        const inside = shares.reduce((d, b, j) => d + (b.length > 1 ? gradeDist(sigOf(c.inner[j]), b) : 0), 0);
        const marks = offMark([...builtOf(c.outer).marks], bandGrades) + bands.reduce((d, b, j) => d + (b.length > 1 ? offMark([...builtOf(c.inner[j]).marks], b) : 0), 0);
        return { ...m, groups, inside, marks, dist: groups + inside };
      }), ['inv', 'ties', 'typeMiss', 'groups', 'inside', 'inferredMiss', 'marks', 'shape', 'cost']);
      if (!nested.inv && !nested.ties) return done(nested, { source: 'nested', pool: pool.length, hierarchy: 'kept' });
    }
  }

  // The groups could not be nested (too many, or no nested split fits): keep them together if any frame can.
  let at = 0;
  const spans = bands.map((b) => { const r = [at, at + b.length - 1]; at += b.length; return r; }).filter((r) => r[1] > r[0]);
  const together = spans.map((r) => r.join('-'));
  const rank = (pool, offset = 0) => pool.map((c, i) => {
    const m = measure(c, i + offset);
    const { ranges } = subtreeRanges(parseCode(c.code, K.RAT));
    const b = c.seed || builtOf(c.code);
    return { ...m, split: together.some((r) => !ranges.has(r)) ? 1 : 0, dist: gradeDist([...b.sig].map(Number), shared), marks: offMark(m.e.marks, target) };
  });
  const flatKeys = ['inv', 'ties', 'stretch', 'typeMiss', 'split', 'dist', 'inferredMiss', 'marks', 'shape', 'cost'];
  const better = (a, b) => a.inv - b.inv || a.ties - b.ties;
  // The dictionary has no frames of its own past eight cuts. When no nested split draws every higher grade visibly
  // larger, a frame its grammar writes beyond the leaf aspect that keeps each group in one subtree, and every cut
  // drawable, may.
  if (k > 8) {
    const stretched = rank(separatingFrames(target, L, K.RAT, undefined, undefined, spans, room).map((code) => ({ code, seed: builtOf(code) })));
    const best = stretched.length ? first(stretched, flatKeys) : null;
    if (best && (!nested || better(best, nested) < 0)) return done(best, { source: 'stretched', pool: stretched.length, hierarchy: 'kept' });
    return nested ? done(nested, { source: 'nested', pool: nestedPool, hierarchy: 'kept' })
      : { frame: null, how: { source: 'none', monoOk: false, reason: `${k} cells in groups that no nested split fits` } };
  }
  const how = { source: k <= 4 ? 'inner' : 'seeds' };
  const pool = k <= 4
    ? L.innerOptions(W, H, gap).filter(o => o.rc.length === k).map(o => ({ code: o.t }))
    : seeds.filter(seed => seed.n === k).map(seed => ({ code: seed.tree, seed }));
  const ranked = rank(pool);
  const seen = new Set(pool.map(c => c.code));
  const extend = (codes, source) => {
    const extra = codes.filter((code) => !seen.has(code) && seen.add(code)).map((code) => ({ code, seed: k > 4 ? builtOf(code) : null }));
    ranked.push(...rank(extra, ranked.length));
    how.source += source;
  };
  // The curated seeds cover the canonical page. Include nested alternatives on other stages,
  // or on the canonical page if none of the seeds preserves the requested grades.
  if (k > 4 && (dict.stage || !ranked.some(c => !c.inv))) {
    extend(groupings(k).flatMap((sizes) => nestedOptions(L, K, sizes.map(s => Array(s)), W, H, gap).map((o) => o.code)), '+nested');
  }
  // No frame within the leaf aspect draws every higher grade larger: let the grammar's other frames compete.
  if (!ranked.some(c => !c.inv && !c.ties)) {
    extend(separatingFrames(target, L, K.RAT, undefined, undefined, [], room), '+stretched');
  }
  how.pool = ranked.length;
  const flat = first(ranked, flatKeys);
  if (nested && better(flat, nested) >= 0) return done(nested, { source: 'nested', pool: nestedPool, hierarchy: 'kept' });
  if (grouped) how.hierarchy = flat.split ? 'relaxed' : 'kept';
  return done(flat, how);
}

// Project the surrounding cuts into the opened cut's stage. nbPen recognizes neighbors across
// an 8-unit gutter (<9). Restore that gutter outside each stage edge while preserving positions
// along the edge; a more distant sibling keeps the intervening distance.
function stageNeighbors(box, siblings, parent, sx, sy) {
  if (!parent || siblings.length < 2) return [];
  const worldGapX = parent.gap * parent.box[2] / parent.stage[0];
  const worldGapY = parent.gap * parent.box[3] / parent.stage[1];
  const offset = (start, size, origin, extent, scale, worldGap) => {
    const position = (start - origin) / scale;
    const extraGap = worldGap / scale - parent.gap;
    if (start >= origin + extent) return position - extraGap;
    if (start + size <= origin) return position + extraGap;
    return position;
  };
  return siblings.filter(other => other !== box).map(other => ({
    x: offset(other.x, other.w, box.x, box.w, sx, worldGapX), w: other.w / sx,
    y: offset(other.y, other.h, box.y, box.h, sy, worldGapY), h: other.h / sy,
  }));
}

function chooseAll(tree, dict = loadDictionary()) {
  const { L } = dict;
  const nodes = {}, warnings = [];
  const grade = (g) => GRADE[g] ?? 1;
  const shapeOf = (n) => (SHAPES.has(n.preferShape) ? n.preferShape : 'any');
  (function visit(n, box, stageBox, depth, parent, siblings) {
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
    const artAr = artAspect(round4(stageBox.w), round4(stageBox.h), n.letters);
    const rec = {
      depth, parent, box: rectArray(box), stageBox: rectArray(stageBox), ar: round4(box.w / box.h),
      ...(n.preferShape != null && { preferShape: shapeOf(n) }), artAr: round3(artAr), shapeBucket: shapeBucket(artAr),
      pageMode: PAGE_MODE, grade: Object.keys(GRADE).find((g) => GRADE[g] === grade(n.grade)), requestedType: requested, kids: [],
    };
    nodes[n.id] = rec;
    if (!depth || kids.length) rec.stage = depth === 0 ? [L.PW, L.PH] : stageOf(dict, box);
    if (!kids.length) return;
    const sx = box.w / rec.stage[0], sy = box.h / rec.stage[1];
    const neighbors = stageNeighbors(box, siblings, nodes[parent], sx, sy);
    const at = dictAt(dict, rec.stage);
    // a group's own grade comes from the plan; without one it is its largest member's
    const bandGrades = kept.map((x) => (x.g != null ? grade(x.g) : Math.max(...x.b.map((c) => grade(c.grade)))));
    const wants = kids.map((kid) => ({ shape: shapeOf(kid), letters: kid.letters }));
    const pick = chooseFrame(at, bands.map((b) => b.map((c) => grade(c.grade))), bandGrades, requested, wants, neighbors, [sx, sy],
      bands.map((b) => b.map((c) => grade(c.tiedGrade ?? c.grade))));
    rec.frame = pick.frame;
    rec.how = pick.how;
    if (!pick.frame) {
      warnings.push({ id: n.id, note: pick.how.reason, unframed: true });
      return;
    }
    Object.assign(rec, { gap: pick.gap, localGap: round4(pick.gap * Math.min(sx, sy)), emphasisType: pick.type, marks: pick.marks, sig: pick.sig });
    if (pick.how.hierarchy === 'relaxed') warnings.push({ id: n.id, note: 'no frame keeps every group together' });
    if (pick.how.inversions || pick.how.ties) warnings.push({ id: n.id, note: 'the chooser found no frame that draws every higher grade visibly larger; regrade or regroup these cuts' });
    if (pick.how.typeMatch === false) warnings.push({ id: n.id, note: `no frame gives the requested emphasis "${requested}"; chose "${pick.type}"` });
    const cells = pageCells(at, pick.frame);
    rec.kids = kids.map((kid) => kid.id);   // the frame's leaves in reading order
    const worldBoxes = cells.map(c => ({
      x: round4(box.x + c.x * sx), y: round4(box.y + c.y * sy), w: round4(c.w * sx), h: round4(c.h * sy),
    }));
    kids.forEach((kid, i) => visit(kid, worldBoxes[i], cells[i], depth + 1, n.id, worldBoxes));
  })(tree.root, vis(pageRect(L)), vis(pageRect(L)), 0, null, []);
  return { schema: SCHEMA, pageMode: PAGE_MODE, page: { w: L.PW, h: L.PH }, nodes, warnings };
}

function main(argv) {
  const arg = (name) => { const i = argv.indexOf(name); return i < 0 ? null : argv[i + 1]; };
  if (argv.includes('--help')) {
    console.log('usage: choose_frames.cjs [--in tree.json] [--out frames.json] [--strict]\n  tree.json: {"root": {"id", "grade", "emphasisType"?, "preferShape"?, "letters"?, "bands": [[node, ...], ...], "bandGrades": [grade, ...]}}; stdin and stdout when omitted.\n  The root tiles a 276 x 400 page; children split their parent in place. stageBox gives their full-resolution artwork coordinates.\n  preferShape (wide, tall, square or any) only orders frames that tie on every dictionary rule.\n  --strict exits 2 when a cell could not be framed.');
    return 0;
  }
  const tree = JSON.parse(fs.readFileSync(arg('--in') || 0, 'utf8'));
  const result = chooseAll(tree);
  const text = JSON.stringify(result, null, 1) + '\n';
  if (arg('--out')) fs.writeFileSync(arg('--out'), text); else process.stdout.write(text);
  for (const w of result.warnings) console.error(`frames: ${w.id}: ${w.note}`);
  return argv.includes('--strict') && result.warnings.some((w) => w.unframed) ? 2 : 0;
}

module.exports = { SCHEMA, PAGE_MODE, READER_FONT, TIE_SHARE, loadDictionary, stageOf, dictAt, letteringShare, nestedOptions, groupings, separatingFrames, stretchOf, parseCode, nestingViolations, subtreeRanges, cutCells, vis, pageCells, inversions, ties, emphasisOf, artAspect, shapeBucket, shapePenalty, chooseFrame, chooseAll };
if (require.main === module) process.exitCode = main(process.argv.slice(2));

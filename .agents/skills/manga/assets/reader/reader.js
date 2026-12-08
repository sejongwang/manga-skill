// In-place comic reader: one 276 x 400 page that splits where you click. Opening a cut replaces its face with its
// own children inside the cut's rectangle on the page, and the camera flies in until the cut fills the view. Cuts
// outside the opened cut stay on the page, dimmed, and still open with a click; opening one closes the branch that
// was open before. Esc closes the opened cut, brings its face back and flies out to the cut it sits in.
// Input: window.COMIC_DATA. Every node with children has a stage, [w, h]: the page's area at the node's own aspect,
// on which its children were framed. A child's box is its rectangle on the page ("in-place" frames); boxes on the
// parent's stage (older "independent" frames) are mapped into the parent's rectangle the same way.
(function () {
'use strict';
const DATA = window.COMIC_DATA, STR = DATA.strings, UI = STR.ui;
const Q = new URLSearchParams(location.search), STATIC = Q.get('static') === '1';
const CONFIG = Object.assign({
  page: {w: 276, h: 400},      // the page, world units
  margin: 10, head: 54,        // sheet margin and header band above the page
  maxDepth: 5,                 // levels a cut can open below the page
  fill: .86,                   // an opened cut fills this share of the view along its tighter side
  fillNarrow: .95,             // ...this share on a phone, where every pixel of the screen counts
  fillMax: .98,                // ...or up to this share on a desktop view, where its lettering would read under minPx
  minPx: 16,                   // the smallest lettering base an opened cut's fit gives on a desktop view
  closeZoom: 6,                // zoom stop 3 as a multiple of the opened cut's fit
  font: 12.5,                  // base lettering size in stage units, the same at every level
  dim: .14,                    // opacity of the cuts outside the opened one, which also lose their colour
  headDim: .12,                // opacity of the sheet header while a cut is open
  miniBreak: 1000,             // the mini-map shows above this viewport width
  narrow: 480,                 // at or under this width a tapped cut opens in focused reading
  wide: 760,                   // above this width the status line shares the top bar with the breadcrumb
}, DATA.reader || {});

const fmt = (s, o) => String(s == null ? '' : s).replace(/\{(\w+)\}/g, (_, k) => o && o[k] != null ? o[k] : '');
const clamp = (v, a, b) => Math.max(a, Math.min(b, v)), near = (a, b, e) => Math.abs(Math.log(a / b)) < (e || .03);
const smooth = (a, b, x) => { const t = clamp((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t); };
const NS = 'http://www.w3.org/2000/svg';
const mkEl = (t, c, p) => { const e = document.createElementNS(NS, t); if (c) e.setAttribute('class', c); if (p) p.appendChild(e); return e; };
const h = (tag, cls, text, parent) => { const e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; if (parent) parent.appendChild(e); return e; };
const $ = id => document.getElementById(id);

const M = CONFIG.margin, HEAD = CONFIG.head, MAXD = CONFIG.maxDepth, LAM = 2.4;
const svg = $('stage'), mini = $('mini'), msgEl = $('msg'), hud = $('hud'), depthEl = $('depth'), txtEl = $('txt');
const crumbsEl = $('crumbs'), panelCornersEl = $('panel-corners'), focusEl = $('focus'), focusBody = $('focus-body');
const reduce = STATIC || matchMedia('(prefers-reduced-motion: reduce)').matches;
const errors = [];
function reportError(text) { errors.push(text); console.error('[reader] ' + text); }

// ---------- strings into the static shell ----------
document.documentElement.lang = DATA.lang || 'ko';
document.documentElement.dataset.lettering = DATA.lettering;
document.querySelectorAll('[data-ui]').forEach(e => { e.textContent = UI[e.dataset.ui] || ''; });
document.querySelectorAll('[data-ui-label]').forEach(e => e.setAttribute('aria-label', UI[e.dataset.uiLabel] || ''));
document.querySelectorAll('[data-ui-title]').forEach(e => { e.title = UI[e.dataset.uiTitle] || ''; e.setAttribute('aria-label', e.title); });
for (let i = 0; i < MAXD; i++) h('i', null, null, depthEl);

// ---------- data tree ----------
const bandsOf = d => (d && d.bands || []).filter(b => b && b.length);
const kidsOf = d => bandsOf(d).flat();
const canOpen = d => !!d && kidsOf(d).length > 0;
const splitDepths = new WeakMap();
function splitDepth(node) {
  if (splitDepths.has(node)) return splitDepths.get(node);
  const depth = Math.max(0, ...kidsOf(node).map(child => 1 + splitDepth(child)));
  splitDepths.set(node, depth);
  return depth;
}
function findPath(d, id, acc = []) { acc.push(d); if (d.id === id) return acc; for (const k of kidsOf(d)) if (findPath(k, id, acc)) return acc; acc.pop(); return null; }
const cellOf = d => d.cell || {};
const headOf = d => { const c = cellOf(d); return c.head || c.cap || c.text || d.id; };
// A node's own question; the route's question stands in only where no node on the way asks one.
const ownQuestion = d => !d ? '' : cellOf(d).question || d.question || '';
const questionOf = (d, page) => ownQuestion(d) || ownQuestion(page) || cellOf(d).routeQuestion || (page ? cellOf(page).routeQuestion : '') || '';
// A leg kind is snake_case in the record; the page shows its label in the page language.
const legLabel = k => { const key = String(k).replace(/-/g, '_'); return (STR.legs || {})[key] || key.replace(/_/g, ' '); };
const talks = d => cellOf(d).beat === 'talk' || kidsOf(d).some(talks);
const stageOf = P => { const s = P && P.stage; return Array.isArray(s) && s.length === 2 && s[0] > 0 && s[1] > 0 ? [+s[0], +s[1]] : [CONFIG.page.w, CONFIG.page.h]; };

// ---------- the page: every node's rectangle on it ----------
// The sheet: the page (PCW x PCH) under its header band, inside the sheet margin. World units are sheet units.
const ROOT = DATA.root, [PCW, PCH] = stageOf(ROOT), PW = PCW + 2 * M, PH = PCH + 2 * M + HEAD;
const HEAD_RECT = {x: M, y: M, w: PCW, h: HEAD - 6}, PAGE_RECT = {x: M, y: M + HEAD, w: PCW, h: PCH};
// One cut per node, made once: its rectangle r on the sheet, its parent, its depth, and fw, the world size of the
// lettering base inside it. A node's children letter at CONFIG.font stage units, so at the zoom that fits the node
// every child's base reads at one screen size, whatever the depth.
const CUTS = new Map(), PARENT = new Map(), DEPTH = new Map(), SCALE = new Map();
(function place(P, r, depth) {
  CUTS.set(P, {node: P, r, talk: null, dm: null, solo: P === ROOT && !canOpen(P)});
  DEPTH.set(P, depth);
  const kids = kidsOf(P), stage = stageOf(P);
  SCALE.set(P, Math.min(r.w / stage[0], r.h / stage[1]));   // world units per unit of P's stage
  if (!kids.length) return;
  // the children tile P: their boxes' bounds land on P's rectangle (the identity for in-place boxes)
  const boxes = kids.map(k => Array.isArray(k.box) && k.box.length === 4 ? k.box.map(Number) : [0, 0, stage[0], stage[1]]);
  const x0 = Math.min(...boxes.map(b => b[0])), y0 = Math.min(...boxes.map(b => b[1]));
  const sx = r.w / Math.max(1e-9, Math.max(...boxes.map(b => b[0] + b[2])) - x0);
  const sy = r.h / Math.max(1e-9, Math.max(...boxes.map(b => b[1] + b[3])) - y0);
  kids.forEach((k, i) => {
    const b = boxes[i];
    PARENT.set(k, P);
    place(k, {x: r.x + (b[0] - x0) * sx, y: r.y + (b[1] - y0) * sy, w: b[2] * sx, h: b[3] * sy}, depth + 1);
  });
})(ROOT, {...PAGE_RECT}, 0);
const cutOf = node => CUTS.get(node);
const pathOf = node => { const out = []; for (let n = node; n; n = PARENT.get(n)) out.unshift(n); return out; };
const within = (node, F) => { for (let n = node; n; n = PARENT.get(n)) if (n === F) return true; return false; };
// A cut opens when it has children and its own level is within the depth the reader opens.
const openable = node => canOpen(node) && node !== ROOT && DEPTH.get(node) <= MAXD;

// ---------- state ----------
// stack: the open path from the page to the focus, the cut opened last. Everything open is on it.
let stack = [ROOT], showPath = false, focusCutId = null;
const focus = () => stack[stack.length - 1];
// how far each node on the page is open, 0..1; a closing node animates down to 0 and leaves the map
const openAmt = new Map([[ROOT, 1]]);
const openOf = node => node === ROOT ? 1 : openAmt.get(node) || 0;
// The cuts drawn as faces, in reading (Z) order: a node is split open when it is on the open path.
function liveLeaves(n = ROOT, acc = []) {
  if (canOpen(n) && (n === ROOT || stack.includes(n))) kidsOf(n).forEach(k => liveLeaves(k, acc));
  else acc.push(cutOf(n));
  return acc;
}
const activeCuts = () => { const F = focus(); return canOpen(F) ? kidsOf(F).map(cutOf) : [cutOf(F)]; };
const isDim = node => !within(node, focus());
// CHROME is the room the toolbar, breadcrumb and message leave; INS is that, moved off the mini-map for this focus.
let vw = innerWidth, vh = innerHeight, CHROME = {l: 20, r: 20, t: 46, b: 120}, INS = {...CHROME}, miniBox = null, cam = null, ec = null;
let sAll = .5, sBase = 1, sClose = 4, frameCam = null;
let fly = null, phys = null, raf = 0, last = 0, g = null, wg = null, wT = 0, hov = null, hovLock = null;
let sd = 1, spd = 0, spdAt = 0, shake = null, mouseIn = false, lastPtr = {x: vw / 2, y: vh / 2};
let miniDirty = true, mvEl = null, fr = 0, stopIdx = -1, deskAt = 0, layoutBusy = false, dimBusy = false;
const ptrs = new Map(), rects = new Map(), cells = new Map(), panelCorners = new Map(), nums = new Map();
const narrow = () => vw <= CONFIG.narrow;

// ---------- SVG layers ----------
const gStatic = mkEl('g', null, svg), gPan = mkEl('g', null, svg), pathEl = mkEl('path', 'rp', svg), headEl = mkEl('path', 'ah', svg), gNum = mkEl('g', 'nums', svg);
const sheetEl = mkEl('rect', 'sheet', gStatic);
setRect(sheetEl, 0, 0, PW, PH);
// The opened cut's mat: paper a few px out from its frame, ringed and lifted, under the cuts it splits into.
const matEl = mkEl('rect', 'focus-outline', gStatic);
const MINI_W = 128, MINI_H = 200; // the mini-map's largest box in px
{
  const ar = (PW + 16) / (PH + 16), w = Math.min(MINI_W, MINI_H * ar);
  mini.setAttribute('viewBox', '-8 -8 ' + (PW + 16) + ' ' + (PH + 16)); mini.style.aspectRatio = (PW + 16) + ' / ' + (PH + 16);
  mini.style.width = w.toFixed(1) + 'px';
}

// ---------- camera ----------
// cam = {s, x, y}: s screen px per world unit, (x, y) the world point at the screen's top-left corner.
function avail() { return {aw: Math.max(80, vw - INS.l - INS.r), ah: Math.max(80, vh - INS.t - INS.b)}; }
function fromCenter(cx, cy, s) { const {aw, ah} = avail(); return {s, x: cx - (INS.l + aw / 2) / s, y: cy - (INS.t + ah / 2) / s}; }
function centerOf(c) { const {aw, ah} = avail(); return [c.x + (INS.l + aw / 2) / c.s, c.y + (INS.t + ah / 2) / c.s]; }
// The rectangle the fit frames: the whole sheet with its header at the top level, the opened cut below it.
const focusRect = () => focus() === ROOT ? {x: 0, y: 0, w: PW, h: PH} : cutOf(focus()).r;
function bounds(s) {
  const m = 28; let x0 = -(INS.l + m) / s, x1 = PW + (m - vw + INS.r) / s, y0 = -(INS.t + m) / s, y1 = PH + (m - vh + INS.b) / s;
  if (x0 > x1) x0 = x1 = (x0 + x1) / 2; if (y0 > y1) y0 = y1 = (y0 + y1) / 2;
  // the camera centred on the opened cut is always in bounds, even where the cut sits at the page's edge
  const R = focusRect(), c = fromCenter(R.x + R.w / 2, R.y + R.h / 2, s);
  return {x0: Math.min(x0, c.x), x1: Math.max(x1, c.x), y0: Math.min(y0, c.y), y1: Math.max(y1, c.y)};
}
function clampCam(c) { const b = bounds(c.s); return {s: c.s, x: clamp(c.x, b.x0, b.x1), y: clamp(c.y, b.y0, b.y1)}; }
const rb = (d, D) => (1 - 1 / (d * .55 / D + 1)) * D, urb = (b, D) => { b = Math.min(b, D * .97); return D / .55 * (b / (D - b)); };
const band = (x, lo, hi, D) => x < lo ? lo - rb(lo - x, D) : x > hi ? hi + rb(x - hi, D) : x;
const unband = (x, lo, hi, D) => x < lo ? lo - urb(lo - x, D) : x > hi ? hi + urb(x - hi, D) : x;
const bandZ = z => band(z, Math.log(sAll), Math.log(sClose), .45), unbandZ = z => unband(z, Math.log(sAll), Math.log(sClose), .45);
function effCam() { if (Math.abs(sd - 1) < 1e-4) return cam; const s = cam.s * sd, ax = lastPtr.x, ay = lastPtr.y; return {s, x: cam.x + ax / cam.s - ax / s, y: cam.y + ay / cam.s - ay / s}; }
const wpt = (x, y) => { const e = ec || cam; return [e.x + x / e.s, e.y + y / e.s]; };
// Every cut on the page answers a click, the dimmed ones too.
function cutAt(x, y) { const [wx, wy] = wpt(x, y); return liveLeaves().find(c => wx >= c.r.x && wx <= c.r.x + c.r.w && wy >= c.r.y && wy <= c.r.y + c.r.h) || null; }
// The camera that shows one cut of the opened one as large as it fits, within the zoom stops.
function camFor(cut) {
  const R = cut.r, {aw, ah} = avail();
  let s = clamp(Math.min((aw - 36) / R.w, (ah - 36) / R.h), sBase, sClose);
  if (s < sBase * 1.1) return {...frameCam};
  if (s > sClose * .91) s = sClose;
  return clampCam(fromCenter(R.x + R.w / 2, R.y + R.h / 2, s));
}
function vwn(p0, p1) {
  const rho = Math.SQRT2, [ux0, uy0, w0] = p0, [ux1, uy1, w1] = p1, dx = ux1 - ux0, dy = uy1 - uy0, d1 = Math.hypot(dx, dy); let f, S;
  if (d1 < 1e-3 * Math.min(w0, w1)) { S = Math.log(w1 / w0) / rho; f = t => [ux0 + t * dx, uy0 + t * dy, w0 * Math.exp(rho * t * S)]; }
  else {
    const b0 = (w1 * w1 - w0 * w0 + 4 * d1 * d1) / (4 * w0 * d1), b1 = (w1 * w1 - w0 * w0 - 4 * d1 * d1) / (4 * w1 * d1), r0 = Math.log(Math.sqrt(b0 * b0 + 1) - b0), r1 = Math.log(Math.sqrt(b1 * b1 + 1) - b1);
    S = (r1 - r0) / rho;
    f = t => { const q = t * S, ch = Math.cosh(r0), u = w0 / (2 * d1) * (ch * Math.tanh(rho * q + r0) - Math.sinh(r0)); return [ux0 + u * dx, uy0 + u * dy, w0 * ch / Math.cosh(rho * q + r0)]; };
  }
  f.S = Math.abs(S); return f;
}
function stopCam() { fly = null; phys = null; }
// Fly the camera to t along a smooth zoom-pan; at once when motion is reduced. `dur` caps the flight.
function flyTo(t, dur) {
  phys = null; const d = Math.hypot((t.x - cam.x) * cam.s, (t.y - cam.y) * cam.s) + Math.abs(Math.log(t.s / cam.s)) * 400;
  if (reduce || d < .5) { cam = {...t}; fly = null; kick(); return; }
  const {aw} = avail(), a = centerOf(cam), b = centerOf(t), it = vwn([a[0], a[1], aw / cam.s], [b[0], b[1], aw / t.s]);
  fly = {it, t0: performance.now(), dur: dur || clamp(300 + 200 * it.S, 300, 900), end: {...t}}; kick();
}
function release(vpx, vpy, ax, ay) {
  const z = Math.log(cam.s); let zt = clamp(z, Math.log(sAll), Math.log(sClose));
  for (const st of [sAll, sBase, sClose]) if (Math.abs(zt - Math.log(st)) < .09) zt = Math.log(st);
  const p = {vx: -vpx / cam.s, vy: -vpy / cam.s, vz: 0, tx: null, ty: null, zt: Math.abs(zt - z) > 1e-4 ? zt : null, ax, ay};
  const snap = Math.abs(zt - Math.log(sBase)) < 1e-6;
  if (snap) { p.tx = frameCam.x; p.ty = frameCam.y; }
  if (reduce) { const s = Math.exp(zt), wx = cam.x + ax / cam.s, wy = cam.y + ay / cam.s; cam = snap ? {...frameCam} : clampCam({s, x: wx - ax / s, y: wy - ay / s}); phys = null; kick(); return; }
  phys = p; kick();
}
// Stop 1 shows the whole sheet, stop 2 fits the opened cut, stop 3 is a close-up of it.
function goStop(i) {
  if (i === 0) flyTo(clampCam(fromCenter(PW / 2, PH / 2, sAll)));
  else if (i === 1) flyTo({...frameCam});
  else { const R = hov && !isDim(hov.node) ? hov.r : focusRect(), c = [R.x + R.w / 2, R.y + R.h / 2]; flyTo(clampCam(fromCenter(c[0], c[1], sClose))); }
}
function stepStop(dir) {
  const st = [sAll, sBase, sClose]; let i = dir > 0 ? st.findIndex(v => v > cam.s * 1.03) : -1;
  if (dir < 0) for (let k = 2; k >= 0; k--) if (st[k] < cam.s * .97) { i = k; break; }
  if (i >= 0) goStop(i);
}
const panBy = (dx, dy) => flyTo(clampCam({s: cam.s, x: cam.x + dx * 160 / cam.s, y: cam.y + dy * 160 / cam.s}));

// ---------- animation ----------
function sp(o, k, vo, vk, T, w, z, dt) {
  let x = o[k], v = vo[vk]; const hh = dt / 2;
  for (let i = 0; i < 2; i++) { v += (-w * w * (x - T) - 2 * z * w * v) * hh; x += v * hh; }
  if (Math.abs(x - T) < 4e-4 && Math.abs(v) < 4e-3) { o[k] = T; vo[vk] = 0; return false; }
  o[k] = x; vo[vk] = v; return true;
}
function stepCam(now, dt) {
  if (fly) {
    const u = clamp((now - fly.t0) / fly.dur, 0, 1), e = 1 - Math.pow(1 - u, 3), v = fly.it(e), {aw} = avail();
    if (u >= 1) { cam = fly.end; fly = null; } else cam = fromCenter(v[0], v[1], aw / v[2]);
    return true;
  }
  if (!phys) return false;
  const p = phys; let mv = false;
  if (p.zt != null) {
    const o = {z: Math.log(cam.s)}, wx = cam.x + p.ax / cam.s, wy = cam.y + p.ay / cam.s, m = sp(o, 'z', p, 'vz', p.zt, 15, 1, dt), ns = Math.exp(o.z);
    cam = {s: ns, x: wx - p.ax / ns, y: wy - p.ay / ns}; if (m) mv = true; else p.zt = null;
  }
  const b = bounds(cam.s);
  for (const [k, vk, tk, lo, hi] of [['x', 'vx', 'tx', b.x0, b.x1], ['y', 'vy', 'ty', b.y0, b.y1]]) {
    const sn = p[tk] != null, T = sn ? p[tk] : cam[k] < lo ? lo : cam[k] > hi ? hi : null;
    if (T != null) { if (sp(cam, k, p, vk, T, sn ? 11 : 13, sn ? .86 : 1, dt)) mv = true; }
    else { p[vk] *= Math.exp(-LAM * dt); cam[k] += p[vk] * dt; if (Math.abs(p[vk]) * cam.s > 6) mv = true; else p[vk] = 0; }
  }
  spd = Math.hypot(p.vx, p.vy) * cam.s; spdAt = now;
  if (!phys || !mv) phys = null; return true;
}
// Opening and closing: a node on the open path opens towards 1, any other towards 0, then leaves the map.
function stepLayout(dt) {
  let busy = false;
  for (const [node, o] of openAmt) {
    const t = stack.includes(node) ? 1 : 0, v = reduce || dt < 0 ? t : t > o ? Math.min(t, o + dt / .32) : Math.max(t, o - dt / .32);
    if (!v && !t) openAmt.delete(node); else openAmt.set(node, v);
    if (v !== t) busy = true;
  }
  return layoutBusy = busy;
}
function stepFx(now, dt) {
  const v = now - spdAt > 90 ? 0 : spd, zooming = fly || (phys && phys.zt != null) || (g && g.type === 'pinch') || (wg && wg.zoom);
  const ft = reduce || zooming ? 1 : 1 - .1 * smooth(700, 2600, v);
  sd += (ft - sd) * (1 - Math.exp(-dt / .15)); if (Math.abs(sd - ft) < 4e-4) sd = ft;
  let busy = false;
  if (shake) { if (now - shake.t0 > 300) shake = null; else busy = true; }
  return sd !== 1 || busy;
}
const animating = () => !!fly || layoutBusy || dimBusy;
// A face gives way to its children: the face fades out over the first half of the opening, the children in.
const faceAlpha = o => 1 - smooth(0, .55, o), kidAlpha = o => smooth(.25, 1, o);

// ---------- cell content ----------
const PX = 20; // layout px of the base size inside a cell box; the box is zoomed by transform, never reflowed per frame
// One type system. A cut letters at CONFIG.font units of its parent's stage, so one role reads at one size in
// every cut of one opened cut, and at the fit of any opened cut, at the size it has on the first page. Each role is a
// fixed multiple of the base with its own family (reader.css variables).
// A cell never shrinks or grows its type to fit: text that does not fit loses lines from the end, with an ellipsis,
// and the cell reports clipped, which check_reader.py fails so the script gets shorter text.
const fontWorld = n => CONFIG.font * SCALE.get(PARENT.get(n.node) || n.node);
// A stop time is an ISO stamp; it shows as a short date in the page language. Other text is kept as written.
const shortDate = (() => {
  let f = null; try { f = new Intl.DateTimeFormat(DATA.lang || 'ko', {month: 'short', day: 'numeric', timeZone: 'UTC'}); } catch (_) {}
  return t => {
    const s = String(t || ''), day = /^(\d{4})-(\d\d)-(\d\d)/.exec(s);
    if (!f || !day || isNaN(Date.parse(s))) return s;
    return f.format(new Date(Date.UTC(+day[1], +day[2] - 1, +day[3])));
  };
})();
function addTag(parent, tag) { if (tag) h('span', 'tag', tag, parent); }
function addLettering(parent, text, cls) {
  const lines = String(text || '').split('\n'), box = h('div', 'letter ' + (cls || ''), null, parent);
  lines.forEach((ln, i) => h('p', i === 0 && lines.length > 1 ? 'lead' : null, ln, box));
  return box;
}
function addMetro(parent, c) {
  const row = h('div', 'metro', null, parent);
  row.style.setProperty('--c', c.color || 'var(--ink)');
  let prev = '';
  (c.stops || []).forEach(s => {
    // a date shows once: a stop on the same day as the one before it leaves its date out
    const st = h('div', 'stop', null, row), day = shortDate(s.time), show = day !== prev ? day : ''; prev = day;
    h('span', 'conn', s.connector || '', st); h('span', 'time', show, st); h('i', 'dot', null, st); h('span', 'lab', s.label || '', st);
  });
}
// Connectors and dates are single lines over narrow stop columns. When neighbours collide, connectors go
// (the labels carry the story) and the dates alternate between two rows, so each may use two columns' width.
function metroOk(C) {
  const m = C.body.querySelector('.metro'); if (!m || m.hidden) return true;
  const R = C.el.getBoundingClientRect(), rows = new Map(); // edge dates may hang into the cell's padding
  for (const e of m.querySelectorAll('.conn, .time')) {
    if (!e.textContent || !e.getClientRects().length || getComputedStyle(e).visibility === 'hidden') continue;
    const r = e.getBoundingClientRect(); if (r.left < R.left - 1 || r.right > R.right + 1) return false;
    const k = Math.round(r.top); if (!rows.has(k)) rows.set(k, []); rows.get(k).push(r);
  }
  for (const rs of rows.values()) { rs.sort((a, b) => a.left - b.left); for (let i = 1; i < rs.length; i++) if (rs[i].left < rs[i - 1].right + PX * .6) return false; }
  return true;
}
// A picture cell keeps cell.letter of its height for lettering; the picture gets the rest, at its own aspect.
// When the lettering needs more room at the fixed size, the band grows (up to LETTER_MAX) and the picture
// scales down inside what is left, so words are never shrunk and the drawing is never squeezed.
const letterBand = b => h('div', 'band', null, b);
const letterOf = c => c.letter ?? .25;
const LETTER_MAX = .58, LETTER_STEP = .02;
// How a lettering band keeps clear of a "+N" badge, from the most room beside it to words set under it (reader.css).
const BADGE_STEPS = ['', 'badge-snug', 'badge-above'];
// A cut without a picture first keeps the badge beside its first line, then gives it a strip above its words.
const TEXT_BADGE_STEPS = ['badge-beside', ''];
// The room a "+N" badge takes in its cut's top-right corner, in lettering bases (reader.css .has-badge, drawCorner).
const BADGE_W = 2.7, BADGE_H = 1.7;
const ownText = x => [...x.childNodes].some(t => t.nodeType === 3 && t.textContent.trim());
const goButton = (parent, text, id, cls) => {
  const b = h('button', cls, null, parent); b.type = 'button'; h('span', 'arrow', '→', b); h('span', null, text, b);
  b.addEventListener('click', e => { e.stopPropagation(); jump(id); }); return b;
};
// An illustrated cover of the root, a route, a chapter or a group letters its head above its caption, so no cover
// is silent.
const COVERS = new Set(['root', 'route', 'chapter', 'group']);
// A cover with no caption of its own shows its question instead, and a station whose picture is missing shows its
// summary. That stand-in is "spare": shown whole when it fits, else left out (the opened cut still asks the question,
// the sources still hold the summary), never clipped.
const spare = (c, text) => text && (text === c.routeQuestion || text === c.question) ? ' spare' : '';
function drawPicture(b, c, n) {
  const L = letterBand(b), cover = COVERS.has(n.node.kind);
  addTag(L, c.tag);
  if (cover && c.head && c.head !== c.cap) h('h2', 'head', c.head, L);
  if (c.cap || (n.node.kind === 'link' && c.head)) h('p', 'cap' + (cover ? spare(c, c.cap) : ''), c.cap || c.head, L);
  if (c.beat === 'talk') {
    const say = (c.lines || []).map(l => h('p', 'say who' + l.who, l.say, b));
    n.talk = {say, tails: mkEl('svg', 'tails', b)};
  }
}
// What a cell shows, by kind (contracts.md section 7, "cell by kind").
const DRAW = {
  root: (b, c) => { h('h2', 'head big', c.head, b); if (c.body) h('p', 'body' + spare(c, c.body), c.body, b); },
  chapter: (b, c) => {
    h('h2', 'head big', c.head, b); if (c.body) h('p', 'body' + spare(c, c.body), c.body, b);
    const ul = h('ul', 'routes', null, b);
    (c.routes || []).forEach(r => { const li = h('li', null, null, ul); const sw = h('i', 'sw', null, li); sw.style.background = r.color || 'var(--ink)'; h('b', null, r.title, li); if (r.question) h('span', null, r.question, li); });
  },
  route: (b, c) => { h('h2', 'head', c.head, b); if (c.body) h('p', 'body' + spare(c, c.body), c.body, b); addMetro(b, c); },
  event: (b, c) => {
    addTag(b, c.tag); const L = h('div', 'letter', null, b); h('p', 'lead', c.head, L); if (c.body) h('p', c.body === c.cap ? null : 'spare', c.body, L);
  },
  beat: (b, c, n) => {
    addTag(b, c.tag);
    if (c.beat === 'talk') { b.parentNode.classList.add('script'); if (c.cap) h('p', 'cap', c.cap, b); (c.lines || []).forEach(l => h('p', 'say who' + l.who, l.say, b)); n.talk = null; }
    else addLettering(b, c.beat === 'text' ? c.text : c.cap);
  },
  // A connected station without its own drawing still reads like a regular comic cut; its bottom-right pill
  // links across to the sibling route.
  link: (b, c) => {
    addTag(b, c.tag);
    const L = h('div', 'letter', null, b); h('p', 'lead', c.head, L);
    const copy = c.cap || c.linkSummary;
    if (copy && copy !== c.head) h('p', 'body extra', copy, b);
    if (c.linkQuestion) h('p', 'body extra', fmt(UI.question, {q: c.linkQuestion}), b);
  },
  scene: (b, c) => { h('h2', 'head', c.head || fmt(STR.sceneHead, {n: (c.rows || []).length}), b); const rows = h('div', 'rows', null, b); (c.rows || []).forEach(r => r.goto ? goButton(rows, r.text, r.goto, 'row') : h('p', 'row', r.text, rows)); },
};
function linksOf(node) {
  const c = cellOf(node), list = Array.isArray(c.links) ? c.links.filter(l => l && l.goto) : [];
  if (list.length) return list;
  if (node.goto) return [{route: c.linkRoute || '', goto: node.goto}];
  return [];
}
let chipHov = null;
function linkedIdsOf(cut) {
  const src = cut && cut.node;
  if (!src) return new Set();
  const ids = new Set(linksOf(src).map(l => l.goto));
  CUTS.forEach((_, node) => { if (linksOf(node).some(l => l.goto === src.id)) ids.add(node.id); });
  return ids;
}
function makeCell(n) {
  const d = n.node, c = {...d.cell, pic: DATA.images[(d.cell || {}).pic]}, el = h('div', 'cell k-' + d.kind + (d.kind === 'beat' ? ' b-' + c.beat : ''), null, txtEl), body = h('div', 'in', null, el);
  el.dataset.id = d.id; el.style.setProperty('--b', PX + 'px');
  if (c.pic) drawPicture(body, c, n);
  else (DRAW[d.kind] || DRAW.root)(body, c, n);
  const C = {el, body, n, key: '', chip: null, band: body.querySelector('.band')};
  if (C.band) { el.classList.add('lettered'); el.style.setProperty('--letter', letterOf(c)); if (c.side === 'left' && c.beat !== 'talk') el.classList.add('side-left'); }
  const conns = linksOf(d);
  if (conns.length) {
    const primary = conns[0], label = primary.route ? fmt(UI.connected || '⇄ {route}', {route: primary.route}) : UI.goto;
    const chip = h('button', 'chip conn-chip', conns.length > 1 ? label + ' +' + (conns.length - 1) : label, el);
    chip.type = 'button';
    chip.title = primary.route ? fmt(UI.connectedTitle || UI.goto, {route: primary.route}) : UI.goto;
    chip.setAttribute('aria-label', chip.title);
    chip.addEventListener('pointerdown', e => e.stopPropagation());
    chip.addEventListener('click', e => { e.stopPropagation(); jump(primary.goto); });
    chip.addEventListener('pointerenter', () => { chipHov = n; miniDirty = true; kick(); });
    chip.addEventListener('pointerleave', () => { if (chipHov === n) { chipHov = null; miniDirty = true; kick(); } });
    C.chip = chip;
  }
  return C;
}
// Talk cells: lines sit in the lettering band, under the tag and the caption when the cell has them; each speaker keeps to a lane that no other speaker's line crosses,
// later lines sit lower, and a thin curved line runs from under the speaker's last line to just above the head.
function placeTalk(C, f) {
  const n = C.n, c = n.node.cell, T = n.talk, W = C.lw, fs = PX * f, padx = fs * .7, gapLine = fs * .35, LB = C.lh * C.letter;
  // lines end where the band's right padding starts: it holds the "+N" badge of a cut that opens
  const end = W - Math.max(padx, parseFloat(getComputedStyle(C.band).paddingRight) || 0);
  const pic = DATA.images[c.pic], lines = c.lines || [], who = [...new Set(lines.map(l => l.id))].sort();
  // where the picture sits in its area once fitted at its own aspect
  const A = C.lh - LB, k = pic.w && pic.h ? Math.min(W / pic.w, A / pic.h) : 0, dw = k ? pic.w * k : W, dh = k ? pic.h * k : A;
  const ox = (W - dw) / 2, oy = LB + (A - dh) / 2;
  const lastOf = q => lines.reduce((a, l, j) => l.id === q ? j : a, -1);
  const labels = [...C.band.querySelectorAll('.cap:not([hidden]), .tag')];
  const top = labels.length ? Math.max(...labels.map(el => el.offsetTop + el.offsetHeight)) + fs * .3
    : Math.max(fs * .45, parseFloat(getComputedStyle(C.band).paddingTop) || 0);
  const heads = pic.headAnchors || {};
  const hx = who.map((q, i) => heads[q] ? ox + heads[q][0] * dw : W * (i + 1) / (who.length + 1));
  const hy = who.map(q => heads[q] ? oy + heads[q][1] * dh : LB);
  const lane = i => [i === 0 ? padx : (hx[i - 1] + hx[i]) / 2 + fs * .25,
                      i === who.length - 1 ? end : (hx[i + 1] + hx[i]) / 2 - fs * .25];
  const exchange = lines.length === 2 && who.length === 2;
  let textH = 0; const blocks = [];
  lines.forEach((l, j) => {
    const i = who.indexOf(l.id), narrowLane = exchange || who.some(q => q !== l.id && lastOf(q) < j);
    const [lo, hi] = narrowLane ? lane(i) : [padx, end], el = T.say[j];
    Object.assign(el.style, {left: '0px', top: '0px', width: 'auto', maxWidth: Math.max(fs * 2, (hi - lo) * (narrowLane ? 1 : .92)) + 'px'});
    const rg = document.createRange(); rg.selectNodeContents(el); const rs = [...rg.getClientRects()], base = el.getBoundingClientRect();
    const bw = rs.length ? Math.max(...rs.map(r => r.right)) - Math.min(...rs.map(r => r.left)) : 0;
    const y = exchange ? j * gapLine : textH + (j ? gapLine : 0);
    blocks.push({el, i, lo, hi, bw: Math.ceil(bw) + 2, bh: base.height, y});
    textH = Math.max(textH, y + base.height);
  });
  const room = LB - fs - top - textH;
  const firstY = top + Math.max(0, room) * .5;
  let d = '', ok = room >= -1;
  blocks.forEach((B, j) => {
    const yy = firstY + B.y;
    const x0 = Math.min(Math.max(hx[B.i] - B.bw / 2, B.lo), Math.max(B.lo, B.hi - B.bw));
    Object.assign(B.el.style, {left: x0 + 'px', top: yy + 'px', width: B.bw + 'px', maxWidth: 'none'});
    if (x0 < -1 || x0 + B.bw > W + 1) ok = false;
    const by = yy + B.bh;
    if (heads[who[B.i]] && lastOf(who[B.i]) === j) {
      const ex = hx[B.i], ey = hy[B.i] - fs * .3, sx = Math.min(Math.max(ex, x0 + B.bw * .2), x0 + B.bw * .8), sy = by + fs * .1;
      if (ey - sy > fs * .35) { const cx = (sx + ex) / 2 - (ey - sy) * .05, cy = (sy + ey) / 2 + (ex - sx) * .05; d += 'M' + sx.toFixed(1) + ' ' + sy.toFixed(1) + 'Q' + cx.toFixed(1) + ' ' + cy.toFixed(1) + ' ' + ex.toFixed(1) + ' ' + ey.toFixed(1); }
    }
  });
  T.tails.setAttribute('viewBox', '0 0 ' + W.toFixed(1) + ' ' + C.lh.toFixed(1));
  let p = T.tails.firstChild; if (!p) p = mkEl('path', null, T.tails);
  p.setAttribute('d', d); p.setAttribute('stroke-width', (fs * .085).toFixed(2));
  return ok;
}
const roomy = b => b.scrollHeight <= b.clientHeight + 1 && b.scrollWidth <= b.clientWidth + 1;
function fits(C) { return roomy(C.band || C.body) && metroOk(C); }
// Lines given up, in this order, when a cell does not fit: a chapter's route questions, excerpts and
// bodies may go entirely, the rest keep at least one line. Heads go last.
const CLAMP = [['.routes li span', 0], ['.body', 0], ['.routes li', 1], ['.letter p:not(.lead)', 1], ['.cap', 1], ['.lab', 1], ['.row', 1], ['.lead', 1], ['.head', 1]];
const linesOf = e => { const lh = parseFloat(getComputedStyle(e).lineHeight); return e.offsetHeight && lh > 0 ? Math.round(e.offsetHeight / lh) : 0; };
// Gives up an element's lines from the end, down to `least` (0 hides it), until the cell fits; true when it fits.
function shed(e, least, ok) {
  for (let k = linesOf(e) - 1; k >= least && !ok(); k--) { if (k) { e.classList.add('clamp'); e.style.webkitLineClamp = k; } else e.hidden = true; }
  return ok();
}
function clip(C, ok) {
  for (const [sel, least] of CLAMP) for (const e of [...C.body.querySelectorAll(sel)].reverse()) if (shed(e, least, ok)) return true;
  return false;
}
// Lay a cell out once for its rect; the per-frame transform only zooms it. The layout box is the cut's box on
// its parent's stage at the base size, so a cut letters the same at every depth.
function layoutCell(C, n, T, fw) {
  const el = C.el, K = PX / fw, W = T.w * K, H = T.h * K;
  Object.assign(C, {K, tw: T.w, th: T.h, lw: W, lh: H});
  el.style.transform = 'none'; el.style.width = W.toFixed(2) + 'px'; el.style.height = H.toFixed(2) + 'px';
  el.classList.toggle('has-chip', !!C.chip && !C.chip.hidden);
  C.body.querySelectorAll('.clamp, [hidden]').forEach(e => { e.classList.remove('clamp'); e.style.webkitLineClamp = ''; e.hidden = false; });
  const metro = C.body.querySelector('.metro'), c = n.node.cell || {}, base = C.band ? letterOf(c) : 0;
  const setLetter = s => { C.letter = s; if (C.band) el.style.setProperty('--letter', s); };
  const ok = () => {
    if (metro) { metro.classList.remove('stagger'); if (!metroOk(C)) metro.classList.add('stagger'); }
    return (!n.talk || placeTalk(C, 1)) && fits(C) && badgeRoom() && wholeWords() && besideBadge();
  };
  // a badge beside the first line of a cut without a picture has its corner to itself: no lettering reaches into it
  const besideBadge = () => {
    if (!el.classList.contains('badge-beside')) return true;
    const R = el.getBoundingClientRect(), x0 = R.right - PX * BADGE_W, y1 = R.top + PX * BADGE_H;
    return [...C.body.querySelectorAll('*')].every(x => {
      if (!ownText(x) || x.closest('[hidden]')) return true;
      const b = x.getBoundingClientRect();
      return !b.width || b.right <= x0 + .5 || b.top >= y1 - .5;
    });
  };
  // with words kept whole, a word wider than its line runs out of its own box, into the band's padding and under a
  // badge, where the band's own scroll size does not show it
  const wholeWords = () => !el.classList.contains('whole-words') ||
    [...C.band.querySelectorAll('*')].every(x => x.scrollWidth <= x.clientWidth + 1);
  // a lettering band that holds a "+N" badge is at least the badge's room tall, or wide when it stands beside the picture
  const badgeRoom = () => !C.band || !el.classList.contains('has-badge') ||
    (el.classList.contains('side-left') ? C.band.offsetWidth >= PX * 2.7 : C.band.offsetHeight >= PX * 1.7);
  el.style.fontSize = PX + 'px';
  // Extras (a transfer card's context lines) give way, the last first and line by line, before a cut counts as
  // clipped; then a picture cell's band grows; then what no writer can shorten gives way, never a writer's words: a
  // station strip drops its connector and date rows, then goes (the opened route shows its stations); a chapter's
  // list of routes drops their questions, then goes; a cover's stand-in question goes. True when the cell fits.
  const extras = [...C.body.querySelectorAll('.extra')].reverse();
  const list = C.body.querySelector('.routes'), asks = list ? [...list.querySelectorAll('li span')] : [];
  const spares = [...C.body.querySelectorAll('.spare')], hide = es => () => es.forEach(e => { e.hidden = true; });
  const chrome = [...(metro ? [() => metro.classList.add('lean'), hide([metro])] : []), ...(asks.length ? [hide(asks)] : []),
    ...(list ? [hide([list])] : []), ...spares.map(e => hide([e]))];
  const grow = () => {
    if (ok()) return true;
    if (C.band) for (let s = base + LETTER_STEP; s <= Math.max(LETTER_MAX, base) + 1e-9; s += LETTER_STEP) { setLetter(+s.toFixed(3)); if (ok()) return true; }
    setLetter(base);
    return false;
  };
  const settle = () => {
    extras.forEach(e => { e.classList.remove('clamp'); e.style.webkitLineClamp = ''; e.hidden = false; });
    if (metro) metro.classList.remove('lean');
    [metro, list, ...asks, ...spares].forEach(e => { if (e) e.hidden = false; });
    setLetter(base);
    if (ok() || extras.some(e => shed(e, 0, ok))) return true;
    return grow() || chrome.some(give => { give(); return grow(); });
  };
  // A cut that opens keeps its top-right corner clear for its "+N" badge, growing its lettering band for the room
  // first. A band over its picture that cannot fit its words keeps clear only the badge's own width, then sets the
  // words under the badge. Each step is tried first with every word whole, so a short title in a narrow cut moves
  // under the badge instead of breaking letter by letter beside it. The badge never covers lettering: words that
  // fit no step are clipped.
  const badge = openable(n.node), ladder = badge && !!C.band && !el.classList.contains('side-left');
  el.classList.toggle('has-badge', badge);
  const tries = ladder ? [true, false].flatMap(whole => BADGE_STEPS.map(step => [step, whole]))
    : badge && !C.band ? TEXT_BADGE_STEPS.map(step => [step, false]) : [['', false]];
  C.fit = 1;
  for (const [step, whole] of tries) {
    el.classList.remove(...BADGE_STEPS.filter(Boolean), ...TEXT_BADGE_STEPS.filter(Boolean)); if (step) el.classList.add(step);
    el.classList.toggle('whole-words', whole);
    if (!(C.clipped = !settle())) break;
  }
  if (C.clipped) clip(C, ok);
}
const onScreen = r => !!r && r.right > 0 && r.bottom > 0 && r.left < vw && r.top < vh;
function paint(n, alpha, e) {
  let C = cells.get(n.node.id);
  if (!C) { C = makeCell(n); cells.set(n.node.id, C); }
  C.fr = fr;
  const T = n.r, fw = fontWorld(n);
  if (C.key !== String(fontsReady)) { layoutCell(C, n, T, fw); C.key = String(fontsReady); }
  const k = e.s / C.K, X = (T.x - e.x) * e.s, Y = (T.y - e.y) * e.s;
  const st = C.el.style; C.k = k;
  C.screen = {x: X, y: Y, w: T.w * e.s, h: T.h * e.s};
  // a cell off screen is not drawn at all, so a deep zoom never rasterises the page's far cuts at full size
  const off = !onScreen({left: X, top: Y, right: X + C.screen.w, bottom: Y + C.screen.h});
  st.visibility = alpha < .01 || PX * k < 1.5 || off ? 'hidden' : '';
  if (st.visibility) return C;
  st.transform = 'translate(' + X.toFixed(2) + 'px,' + Y.toFixed(2) + 'px) scale(' + k.toPrecision(6) + ')';
  st.opacity = alpha.toFixed(3);
  return C;
}
// The sheet header (the comic's title, then its subtitle) rides the same zoom as the cells.
const header = (() => {
  const el = h('div', 'cell sheet-head', null, txtEl), body = h('div', 'in', null, el);
  el.style.setProperty('--b', PX + 'px');
  h('h1', null, DATA.title || headOf(ROOT), body);
  if (DATA.subtitle) h('p', 'sub', DATA.subtitle, body).title = DATA.subtitle;
  if (talks(ROOT)) h('p', 'note', STR.dramatized, body);
  return {el, body, key: ''};
})();
function paintHeader(e, alpha) {
  // The header letters at the page's base like every first-page cell. The subtitle keeps to one line;
  // a title too long for the band overflows and is reported.
  const C = header, R = HEAD_RECT, K = PX / CONFIG.font;
  if (C.key !== String(fontsReady)) {
    C.el.style.transform = 'none'; C.el.style.width = R.w * K + 'px'; C.el.style.height = R.h * K + 'px';
    C.el.style.fontSize = PX + 'px';
    C.overflow = !roomy(C.body);
    C.key = String(fontsReady);
  }
  C.el.style.transform = 'translate(' + ((R.x - e.x) * e.s).toFixed(2) + 'px,' + ((R.y - e.y) * e.s).toFixed(2) + 'px) scale(' + (e.s / K).toPrecision(6) + ')';
  C.el.style.opacity = alpha.toFixed(3);
}

// ---------- render ----------
function setRect(el, x, y, w, hh) { el.setAttribute('x', x); el.setAttribute('y', y); el.setAttribute('width', Math.max(0, w)); el.setAttribute('height', Math.max(0, hh)); }
// A cut outside the opened one fades to CONFIG.dim, and back when it is inside again.
function dimOf(n, target) {
  if (n.dm == null || reduce) n.dm = target;
  else if (n.dm !== target) { n.dm += (target - n.dm) * .2; if (Math.abs(target - n.dm) < .02) n.dm = target; else dimBusy = true; }
  return 1 - (1 - CONFIG.dim) * n.dm;
}
function emit(n, a, e, now) {
  const id = n.node.id;
  let r = rects.get(id);
  if (!r) {
    const el = mkEl('g', 'panel', gPan);
    el.dataset.id = id;
    const c = n.node.cell || {};
    let image = null, paper = null;
    if (c.pic && DATA.images[c.pic]) {
      if (!c.baked) paper = mkEl('rect', 'panel-paper', el);
      image = mkEl('image', 'panel-art', el);
      image.setAttribute('href', DATA.images[c.pic].src);
      image.setAttribute('preserveAspectRatio', 'xMidYMid meet');
      image.setAttribute('role', 'img');
      image.setAttribute('aria-label', c.alt || c.head || '');
    }
    const cls = image ? 'pn panel-outline' : 'pn';
    r = {el, n, image, paper, frame: mkEl('rect', cls, el), cls};
    rects.set(id, r);
  }
  r.fr = fr; r.alpha = a; const v = n.r; let dx = 0;
  if (shake && shake.id === id) { const u = (now - shake.t0) / 300; if (u > 0 && u < 1) dx = Math.sin(u * Math.PI * 5) * (1 - u) * 5 / e.s; }
  setRect(r.frame, v.x + dx, v.y, v.w, v.h);
  const linkedSet = linkedIdsOf(chipHov || hov);
  const cls = 'pn' + (r.image ? ' panel-outline' : '') + (openable(n.node) ? ' opens' : '') + (n === hov ? ' hov' : '') + (linkedSet.has(id) ? ' linked-hov' : '');
  if (cls !== r.cls) { r.frame.setAttribute('class', cls); r.cls = cls; }
  r.el.style.opacity = a.toFixed(3);
  const c = n.node.cell || {}, C = c.baked ? null : paint(n, a, e), dimmed = isDim(n.node);
  r.el.classList.toggle('dimmed', dimmed);
  if (C) C.el.classList.toggle('dimmed', dimmed);
  if (r.image) {
    const letter = c.baked ? 0 : C && C.band ? C.letter : c.letter || 0;
    const left = c.side === 'left' ? v.w * letter : 0, top = c.side !== 'left' ? v.h * letter : 0;
    const bottom = !c.baked && C && C.chip && !C.chip.hidden ? Math.min((v.h - top) * .28, fontWorld(n) * 1.7) : 0;
    setRect(r.image, v.x + dx + left, v.y + top, v.w - left, Math.max(0, v.h - top - bottom));
    if (r.paper) setRect(r.paper, v.x + dx, v.y, v.w, v.h);
  }
}
// A cut that opens wears "+N" in its top-right corner, N the levels inside it, so it never reads as a
// reading-order number; a cut that only reads may wear its sources link in its bottom-right corner instead, or in
// its bottom-left corner when its "go there" chip holds the bottom right.
function makeCorner(n, levels) {
  if (levels > 0) {
    const el = h('button', 'panel-corner depth-badge', fmt(UI.depthBadge || '+{n}', {n: levels}), panelCornersEl);
    el.type = 'button';
    el.title = fmt(UI.moreLevels, {n: levels});
    el.setAttribute('aria-label', headOf(n.node) + ' · ' + el.title);
    el.addEventListener('click', () => commit(n));
    return el;
  }
  if (STATIC || !(n.node.cell || {}).details) return null;
  const el = h('a', 'panel-corner source-link', UI.details, panelCornersEl);
  el.href = '#source-dialog';
  el.setAttribute('aria-haspopup', 'dialog');
  el.setAttribute('aria-label', UI.details + ' · ' + headOf(n.node));
  el.addEventListener('click', event => { event.preventDefault(); showSources(n.node); });
  return el;
}
// Corners go only on the opened cut's own cuts: the dimmed context stays quiet.
function drawCorner(n, camera) {
  const r = rects.get(n.node.id);
  if (n.solo || !r || r.alpha < .85) return;
  const v = n.r, s = camera.s;
  if (v.w * s < 50 || v.h * s < 30) return;
  const depth = splitDepth(n.node), levels = depth && openable(n.node) ? Math.min(depth, MAXD + 1 - DEPTH.get(n.node)) : 0;
  // "+N" sits in the room its cut's lettering leaves at the top right (reader.css .has-badge), so it is sized from
  // the cut's lettering base: 0.7 of it, up to 12 px. A cut lettered beside its picture leaves that room at the top
  // right of its lettering column. A picture with its lettering baked in has no such room; its badge keeps to the
  // bottom-right corner its drawing leaves clear.
  const C = cells.get(n.node.id), top = levels > 0 && !!C, left = !levels && !!C && !!C.chip && !C.chip.hidden;
  let x = (v.x + (left ? 0 : v.w) - camera.x) * s, y = (v.y + v.h - camera.y) * s, inset = 6, em = 0;
  if (top) {
    const b = fontWorld(n) * s;
    if (C.el.matches('.side-left.has-badge')) x = (v.x + v.w * C.letter - camera.x) * s;
    y = (v.y - camera.y) * s; inset = Math.min(6, b * .25); em = Math.min(12, b * .7);
    if (x < 28 || x > vw || y < 0 || y > vh - 24) return;
  } else if (left ? x < 0 || x > vw - 28 : x < 28 || x > vw) return;
  else if (y < 24 || y > vh) return;
  let corner = panelCorners.get(n.node.id);
  if (!corner) {
    const el = makeCorner(n, levels);
    if (!el) return;
    el.dataset.id = n.node.id;
    corner = {el};
    panelCorners.set(n.node.id, corner);
  }
  corner.fr = fr;
  corner.el.classList.toggle('top', top);
  corner.el.classList.toggle('left', left);
  corner.el.style.fontSize = em ? em.toFixed(2) + 'px' : '';
  corner.el.style.left = (left ? x + inset : x - inset) + 'px';
  corner.el.style.top = (top ? y + inset : y - inset) + 'px';
  // a cut too narrow for both keeps its chip; its sources stay one tap away in focused reading
  corner.el.hidden = false;
  if (left) corner.el.hidden = x + inset + corner.el.offsetWidth > C.screen.x + C.chip.offsetLeft * C.k - 2;
}
function render(now) {
  const e = ec = effCam(), s = e.s;
  svg.setAttribute('viewBox', e.x + ' ' + e.y + ' ' + vw / s + ' ' + vh / s);
  fr++; dimBusy = false;
  // Draw the page: a node open (or opening, or closing) shows its children inside its rectangle; a node not fully
  // open shows its face under them, fading as they come in. Nothing else is drawn: the opened cut has no face.
  const walk = (node, a) => {
    const o = openOf(node), kids = kidsOf(node);
    // a face fades only as its children come in; the root is always open, so a root without children stays drawn
    if (!kids.length || o < .995) { const n = cutOf(node); emit(n, a * (kids.length ? faceAlpha(o) : 1) * dimOf(n, isDim(node) ? 1 : 0), e, now); }
    if (kids.length && o > .005) kids.forEach(k => walk(k, a * kidAlpha(o)));
  };
  walk(ROOT, 1);
  rects.forEach((r, id) => { if (r.fr !== fr) { r.el.remove(); rects.delete(id); } });
  cells.forEach((C, id) => { if (C.fr !== fr) { C.el.remove(); cells.delete(id); } });
  paintHeader(e, focus() === ROOT ? 1 : CONFIG.headDim);
  const F = focus(), mat = F === ROOT ? 0 : openOf(F);
  matEl.style.display = mat > .01 ? '' : 'none';
  if (mat > .01) { const R = cutOf(F).r, p = 6 / s; setRect(matEl, R.x - p, R.y - p, R.w + 2 * p, R.h + 2 * p); matEl.style.opacity = mat.toFixed(3); }
  const ls = liveLeaves(), act = new Set(activeCuts());
  if (hov && !ls.includes(hov)) hov = null;
  act.forEach(n => drawCorner(n, e));
  panelCorners.forEach((corner, id) => { if (corner.fr !== fr) { corner.el.remove(); panelCorners.delete(id); } });
  // The Z reading path runs through every cut on the page in order, into an opened cut and out to the next one.
  const linkedSetMini = linkedIdsOf(chipHov || hov);
  let d = '', hd = '', pv = null, mh = ''; const gp = 14 / s, ah = 4.5 / s, f = x => x.toFixed(4);
  ls.forEach((n, i) => {
    const v = n.r, cx = v.x + v.w / 2, cy = v.y + v.h / 2, dim = !act.has(n);
    if (showPath && pv) {
      const dx = cx - pv.x, dy = cy - pv.y, len = Math.hypot(dx, dy);
      if (len > gp * 2.6) {
        const ux = dx / len, uy = dy / len, ex = cx - ux * gp, ey = cy - uy * gp;
        d += 'M' + f(pv.x + ux * gp) + ' ' + f(pv.y + uy * gp) + 'L' + f(ex - ux * ah) + ' ' + f(ey - uy * ah);
        hd += 'M' + f(ex) + ' ' + f(ey) + 'L' + f(ex - ux * ah * 2 - uy * ah) + ' ' + f(ey - uy * ah * 2 + ux * ah) + 'L' + f(ex - ux * ah * 2 + uy * ah) + ' ' + f(ey - uy * ah * 2 - ux * ah) + 'Z';
      }
    }
    let t = nums.get(n.node.id);
    if (!t) { const gg = mkEl('g', 'num', gNum); t = {g: gg, c: mkEl('circle', null, gg), tx: mkEl('text', null, gg)}; t.tx.setAttribute('text-anchor', 'middle'); nums.set(n.node.id, t); }
    t.fr = fr; t.g.style.display = showPath && ls.length > 1 && Math.min(v.w, v.h) * s >= 26 ? '' : 'none';
    t.g.style.opacity = dim ? .45 : 1;
    if (t.tx.textContent !== String(i + 1)) t.tx.textContent = String(i + 1);
    t.c.setAttribute('cx', f(cx)); t.c.setAttribute('cy', f(cy)); t.c.setAttribute('r', f(11 / s));
    t.tx.setAttribute('x', f(cx)); t.tx.setAttribute('y', f(cy + 4.5 / s)); t.tx.setAttribute('font-size', f(13 / s));
    pv = {x: cx, y: cy};
    if (miniDirty) mh += '<rect class="mpn' + (dim ? '' : ' on') + (linkedSetMini.has(n.node.id) ? ' linked' : '') + '" x="' + f(v.x) + '" y="' + f(v.y) + '" width="' + f(v.w) + '" height="' + f(v.h) + '"/>';
  });
  nums.forEach((t, id) => { if (t.fr !== fr) { t.g.remove(); nums.delete(id); } });
  pathEl.setAttribute('d', d); headEl.setAttribute('d', hd);
  if (miniDirty || !mvEl) { mini.innerHTML = '<rect class="msheet" x="0" y="0" width="' + PW + '" height="' + PH + '"/>' + mh + '<rect class="mv"/>'; mvEl = mini.querySelector('.mv'); miniDirty = false; }
  setRect(mvEl, e.x, e.y, vw / s, vh / s);
  const si = near(cam.s, sAll, .04) ? 0 : near(cam.s, sBase, .04) ? 1 : near(cam.s, sClose, .04) ? 2 : -1;
  if (si !== stopIdx) { stopIdx = si; [0, 1, 2].forEach(i => $('z' + i).setAttribute('aria-pressed', i === si)); }
  return dimBusy;
}
function tick(now) {
  raf = 0; const dt = clamp((now - last) / 1000, .001, .034); last = now;
  const a = stepLayout(dt), b = stepCam(now, dt), c = stepFx(now, dt), d = render(now);
  if (a) miniDirty = true;
  if (b && mouseIn && !g) hoverAt(lastPtr.x, lastPtr.y);
  if (a || b || c || d || fly) kick();
}
function kick() { if (!raf && !STATIC) raf = requestAnimationFrame(tick); else if (STATIC) settleSoon(); }
let settleQ = false;
function settleSoon() { if (settleQ) return; settleQ = true; queueMicrotask(() => { settleQ = false; settle(); }); }
function settle() { for (let i = 0; i < 60; i++) { const now = performance.now(), a = stepLayout(.034), b = stepCam(now, .034), c = stepFx(now, .034), d = render(now); if (!(a || b || c || d)) break; } }

// ---------- the open path ----------
// Makes `next` the open path: nodes on it open, every other open node closes, and the zoom stops fit the new focus.
function setStack(next) {
  stack = next;
  for (const node of stack) if (!openAmt.has(node)) openAmt.set(node, 0);
  if (reduce) stepLayout(-1);
  hov = null; miniDirty = true;
  fitFocus(); renderCrumbs(); describe();
  if (focusCutId && !activeCuts().some(c => c.node.id === focusCutId)) closeFocus();
}
// One crumb per opened cut. A cut titled like the one before it is named by its own caption or tag; when
// it has neither, the two read as one crumb, the deeper one.
function crumbs() {
  const out = [];
  stack.forEach((P, i) => {
    let label = i ? headOf(P) : (DATA.title || headOf(P));
    const prev = out[out.length - 1];
    if (prev && label === prev.label) {
      const c = cellOf(P), alt = [c.cap, c.tag, c.text].map(s => String(s || '').split('\n')[0].trim()).find(s => s && s !== label);
      if (alt) label = alt; else out.pop();
    }
    out.push({i, label});
  });
  return out;
}
function renderCrumbs() {
  crumbsEl.replaceChildren();
  crumbs().forEach(({i, label}, k) => {
    if (k) h('span', 'crumb-sep', '›', crumbsEl);
    const here = i === stack.length - 1;
    const b = h(here ? 'b' : 'button', here ? 'crumb here' : 'crumb', label, crumbsEl);
    b.title = label;
    if (!here) { b.type = 'button'; b.dataset.depth = i; b.addEventListener('click', () => popTo(i)); }
  });
}
// Ends a running flight and any opening or closing at once, so the next action starts from a settled page.
function finishTransition() {
  if (fly) { cam = fly.end; fly = null; }
  stepLayout(-1);
  CUTS.forEach(n => { if (n.dm != null) n.dm = isDim(n.node) ? 1 : 0; });
}
// Opens a cut in place: its face goes, its children tile its rectangle, every branch off the path to it closes,
// and the camera flies in until the cut fills the view.
function openNode(node) {
  if (!openable(node)) return false;
  finishTransition(); closeFocus();
  setStack(pathOf(node));
  flyTo({...frameCam});
  if (stack.length - 1 === MAXD) { depthEl.classList.add('full'); setTimeout(() => depthEl.classList.remove('full'), 900); }
  kick(); return true;
}
// Closes the open path down to depth i, flying out to the cut at that depth.
function popTo(i) {
  finishTransition();
  if (focusCutId) closeFocus();
  if (i < 0 || i >= stack.length - 1) return false;
  setStack(stack.slice(0, i + 1));
  flyTo({...frameCam});
  say(stack.length > 1 ? fmt(UI.stepOut, {d: stack.length - 1, max: MAXD}) : UI.backToPage);
  kick(); return true;
}
function collapse() {
  if (focusCutId) { closeFocus(); return; }
  if (stack.length < 2) { finishTransition(); say(UI.atTop); return; }
  popTo(stack.length - 2);
}

// ---------- actions ----------
// The status line. Inside an opened cut it asks that cut's own question (its route's when it has none) with the
// kinds of the legs it stands on; a passing message takes the line for a few seconds, then the question is back.
let sayT = 0;
function say(t) {
  clearTimeout(sayT); msgEl.classList.remove('asks'); msgEl.textContent = t;
  if (t && stack.length > 1) sayT = setTimeout(describe, 3500);
}
function ask(F) {
  const q = questionOf(F), kinds = [...new Set((cellOf(F).legs || []).map(l => l && l.kind).filter(Boolean))];
  if (!q && !kinds.length) { say(fmt(UI.status, {head: headOf(F), d: stack.length - 1, max: MAXD})); return; }
  clearTimeout(sayT); msgEl.replaceChildren(); msgEl.classList.add('asks');
  if (q) { const s = h('span', 'q', fmt(UI.question, {q}), msgEl); s.title = q; }
  kinds.forEach(k => h('span', 'leg', legLabel(k), msgEl));
}
function updDepth() { const d = stack.length - 1; [...depthEl.children].forEach((e, i) => e.classList.toggle('on', i < d)); return d; }
function nope(cut, t) { if (!reduce) shake = {id: cut.node.id, t0: performance.now()}; say(t); kick(); }
function describe() { if (updDepth()) ask(focus()); else say(UI.hint); }
function showSources(node) {
  const {summary, detail, claims = [], unknown, cards = []} = node.cell.details;
  $('source-title').textContent = node.cell.head || UI.details;
  const surface = $('source-body');
  surface.replaceChildren();
  if (summary || detail) {
    const note = h('section', 'source-note', null, surface);
    h('h3', null, UI.stationNotes, note);
    if (summary) h('p', null, summary, note);
    if (detail) h('p', null, detail, note);
  }
  if (claims.length) {
    const section = h('section', 'source-claims', null, surface);
    h('h3', null, UI.claims, section);
    const list = h('ul', null, null, section);
    claims.forEach(claim => {
      const item = h('li', null, null, list);
      if (claim.level) h('strong', null, (UI['claim_' + claim.level] || claim.level) + ' · ', item);
      item.append(claim.text);
    });
  }
  if (unknown) {
    const note = h('p', 'source-unknown', null, surface);
    h('strong', null, STR.unknown, note);
    note.append(unknown);
  }
  if (cards.length) {
    const list = h('ul', 'source-list', null, surface);
    cards.forEach(card => {
      const item = h('li', null, null, list);
      if (card.url) {
        const link = h('a', null, card.title, item);
        link.href = card.url;
        link.target = '_blank';
        link.rel = 'noopener noreferrer';
        if (STR.unverified) h('p', 'source-meta', STR.unverified, item);
      } else {
        h('b', null, card.title, item);
        if (card.locator) h('p', 'source-meta', card.locator, item);
      }
      if (card.excerpt) h('p', null, card.excerpt, item);
    });
  }
  $('source-dialog').showModal();
}
// The Metro record behind the comic: routes and their legs, transfers, coverage, claims and unknowns.
function showMetro() {
  const m = DATA.metro; if (!m) return;
  const surface = $('metro-body'); surface.replaceChildren();
  const sec = (title) => { const s = h('section', 'metro-sec', null, surface); h('h3', null, title, s); return s; };
  const text = v => v == null ? '' : typeof v === 'string' ? v : Array.isArray(v) ? v.map(text).join(', ') : typeof v === 'object' ? Object.entries(v).map(([k, x]) => k + ': ' + text(x)).join(' · ') : String(v);
  const meta = [m.mode, m.repository, m.depthProfile, m.leafGrain].filter(Boolean);
  if (meta.length) h('p', 'metro-meta', meta.join('  ·  '), surface);
  if ((m.routes || []).length) {
    const s = sec(UI.routes), list = h('ol', 'metro-routes', null, s);
    m.routes.forEach(r => {
      const li = h('li', null, null, list); h('b', null, r.title || r.id, li);
      if (r.question) h('p', 'metro-q', fmt(UI.question, {q: r.question}), li);
      if ((r.stops || []).length) h('p', 'metro-stops', r.stops.join(' → '), li);
      if ((r.legs || []).length) {
        const legs = h('ul', 'metro-legs', null, li);
        r.legs.forEach(l => {
          const it = h('li', null, null, legs); h('span', 'leg', l.kind ? legLabel(l.kind) : '', it); it.append(' ' + (l.from || '') + ' → ' + (l.to || ''));
          if (l.question) h('p', 'metro-q', l.question, it);
          if ((l.evidence || []).length) h('p', 'metro-ev', text(l.evidence), it);
        });
      }
    });
  }
  if ((m.transfers || []).length) { const s = sec(UI.transfers), ul = h('ul', null, null, s); m.transfers.forEach(t => h('li', null, (t.station || '') + ' · ' + text(t.routes), ul)); }
  if (m.coverage && Object.keys(m.coverage).length) {
    const s = sec(UI.coverage), dl = h('dl', null, null, s);
    Object.entries(m.coverage).forEach(([k, v]) => { h('dt', null, UI['cov_' + k] || k, dl); h('dd', null, text(v) || '—', dl); });
  }
  if (m.claims && Object.keys(m.claims).length) {
    const s = sec(UI.claims), dl = h('dl', null, null, s);
    Object.entries(m.claims).forEach(([k, v]) => { h('dt', null, k, dl); h('dd', null, text(v), dl); });
  }
  if ((m.unknowns || []).length) { const s = sec(UI.unknowns), ul = h('ul', null, null, s); m.unknowns.forEach(u => h('li', null, typeof u === 'string' ? u : (u.text || u.id || text(u)), ul)); }
  $('metro-dialog').showModal();
}
// A click on a cut: one with children opens in place; one that leads elsewhere goes there; a dimmed cut that only
// reads brings its own opened cut back into focus; a cut of the opened one comes closer, or on a phone opens in
// focused reading.
function commit(cut) {
  if (!cut) return;
  if (cut.solo) { if (narrow()) focusCut(cut.node.id); return; }
  const node = cut.node;
  if (openable(node)) { openNode(node); return; }
  if (node.goto) { jump(node.goto); return; }
  if (canOpen(node)) { nope(cut, fmt(UI.maxDepth, {n: MAXD})); return; }
  if (isDim(node)) {
    finishTransition(); closeFocus();
    setStack(pathOf(PARENT.get(node)));
    if (narrow()) focusCut(node.id); else flyTo({...frameCam});
    kick(); return;
  }
  if (narrow()) focusCut(node.id);
  else flyTo(camFor(cut));
}
// Open every cut on the way to a node (and the node itself when it opens), then bring it into view.
function openPath(id) {
  const dp = findPath(ROOT, id);
  if (!dp) { reportError('no node with id ' + id); say(fmt(UI.notFound, {id})); return false; }
  finishTransition(); closeFocus();
  const target = dp[dp.length - 1];
  setStack((openable(target) ? dp : dp.slice(0, -1)).slice(0, MAXD + 1));
  cam = {...frameCam};
  const leaf = liveLeaves().find(c => c.node === target);
  if (leaf && !leaf.solo) flyTo(camFor(leaf));
  kick();
  return focus() === target || !!leaf;
}
function jump(id) {
  if (openPath(id)) {
    const d = findPath(ROOT, id), target = d[d.length - 1];
    say(fmt(UI.jumped, {head: headOf(target)}));
    const r = rects.get(target.id);
    if (r && !reduce) { r.frame.classList.remove('mg'); void r.frame.getBoundingClientRect(); r.frame.classList.add('mg'); }
  }
}
function reset() { finishTransition(); closeFocus(); if (stack.length > 1) popTo(0); else flyTo({...frameCam}); describe(); }
function togglePath() { showPath = !showPath; $('path').setAttribute('aria-pressed', showPath); kick(); }
function fullscreen() {
  const d = document, fail = () => say(UI.fullscreenBlocked);
  try { if (d.fullscreenElement) { d.exitFullscreen(); return; } const r = d.documentElement.requestFullscreen ? d.documentElement.requestFullscreen() : null; if (!r) fail(); else if (r.catch) r.catch(fail); } catch (_) { fail(); }
}

// ---------- focused reading ----------
// One cut at the screen's full width, as flowing text at fixed sizes: nothing is clipped, the card scrolls.
function focusCard(node) {
  const c = {...cellOf(node)}, pic = c.pic && DATA.images[c.pic];
  focusBody.replaceChildren();
  const card = h('article', 'fcard k-' + node.kind, null, focusBody);
  card.dataset.id = node.id;
  if (pic) {
    // at most 54% of the screen's height, so a tall cut leaves its words and actions on the first screen
    const img = h('img', 'fart', null, card); img.src = pic.src; img.alt = c.alt || c.head || '';
    if (pic.w && pic.h) img.style.width = 'min(100%, ' + (54 * pic.w / pic.h).toFixed(3) + 'vh)';
  }
  addTag(card, c.tag);
  const lead = node.kind === 'beat' ? '' : c.head;
  if (lead) h('h2', 'head', lead, card);
  const conns = linksOf(node);
  if (conns.length) {
    const names = conns.map(l => l.route).filter(Boolean);
    if (names.length) h('p', 'body ftransfer', fmt(UI.connectedNote || '⇄ {route}', {route: names.join(', ')}), card);
  }
  // the cut's own question, else the question of the cut it sits in, the one opened last
  const q = questionOf(node, focus());
  if (q) h('p', 'body fq', fmt(UI.question, {q}), card);
  if (c.cap) h('p', 'cap', c.cap, card);
  if (c.beat === 'text' && c.text) h('p', 'cap', c.text, card);
  (c.lines || []).forEach(l => h('p', 'say who' + l.who, l.say, card));
  const body = c.body || c.linkSummary;
  if (body && body !== c.cap && body !== lead) h('p', 'body', body, card);
  if ((c.stops || []).length) { const ol = h('ol', 'fstops', null, card); c.stops.forEach(s => { const li = h('li', null, null, ol); if (s.time) h('span', 'time', shortDate(s.time), li); h('span', 'lab', s.label || '', li); }); }
  if ((c.routes || []).length) { const ul = h('ul', 'routes', null, card); c.routes.forEach(r => { const li = h('li', null, null, ul); h('b', null, r.title, li); if (r.question) h('span', null, ' ' + r.question, li); }); }
  if ((c.rows || []).length) { const rows = h('div', 'rows', null, card); c.rows.forEach(r => r.goto ? goButton(rows, r.text, r.goto, 'row') : h('p', 'row', r.text, rows)); }
  const acts = h('div', 'factions', null, card);
  if (openable(node)) {
    const b = h('button', 'fopen', fmt(UI.openCut, {n: kidsOf(node).length}), acts); b.type = 'button';
    b.addEventListener('click', () => { closeFocus(); openNode(node); });
  }
  conns.forEach(link => {
    const label = link.route ? fmt(UI.viewInRoute || '⇄ {route}', {route: link.route}) : UI.goto;
    const b = h('button', 'fopen', label, acts); b.type = 'button';
    b.addEventListener('click', () => { closeFocus(); jump(link.goto); });
  });
  if (c.details) { const b = h('button', 'fsrc', UI.details, acts); b.type = 'button'; b.addEventListener('click', () => showSources(node)); }
}
// Reads one cut of the opened cut; a cut elsewhere on the page first brings its own opened cut into focus.
function focusCut(id) {
  finishTransition();
  const dp = findPath(ROOT, id), node = dp && dp[dp.length - 1];
  if (!node) { reportError('no node with id ' + id); return false; }
  let cuts = activeCuts();
  if (!cuts.some(c => c.node === node)) {
    const parent = PARENT.get(node);
    if (!parent || DEPTH.get(parent) > MAXD) return false;
    setStack(pathOf(parent)); cam = {...frameCam}; kick();
    cuts = activeCuts();
  }
  const i = cuts.findIndex(c => c.node === node);
  focusCutId = id; focusCard(node);
  $('focus-count').textContent = cuts.length > 1 ? (i + 1) + ' / ' + cuts.length : '';
  $('focus-prev').disabled = i <= 0; $('focus-next').disabled = i >= cuts.length - 1;
  focusEl.hidden = false; document.body.classList.add('focusing');
  focusEl.scrollTop = 0; $('focus-close').focus({preventScroll: true});
  say(''); return true;
}
function closeFocus() {
  if (!focusCutId && focusEl.hidden) return;
  focusCutId = null; focusEl.hidden = true; document.body.classList.remove('focusing'); focusBody.replaceChildren();
  describe();
}
function focusStep(dir) {
  if (!focusCutId) return;
  const cuts = activeCuts(), i = cuts.findIndex(c => c.node.id === focusCutId), n = cuts[i + dir];
  if (n) focusCut(n.node.id);
}
function toggleFocus() {
  if (focusCutId) { closeFocus(); return; }
  const c = hov && !isDim(hov.node) ? hov : activeCuts()[0]; if (c) focusCut(c.node.id);
}

// ---------- viewport ----------
// The whole sheet at the top level's fit, before any room is given to the mini-map.
function rootFit() { const {aw, ah} = avail(); return Math.min(aw / (PW * 1.02), ah / (PH * 1.02)); }
// The fit of the focus: at the top level the whole sheet as large as the room the chrome leaves; an opened cut
// fills CONFIG.fill (CONFIG.fillNarrow on a phone) of that room along its tighter side, at whatever zoom that
// takes, with no cap. On a desktop view a tall cut whose lettering would read under CONFIG.minPx there comes
// closer, up to CONFIG.fillMax. Either sits centred in the view, and gives way only when it would run under the
// mini-map: it stays centred and a little smaller, or moves left just far enough, whichever leaves it larger.
function fitFocus() {
  INS = {...CHROME};
  const F = focus(), R = focusRect(), fill = F === ROOT ? 1 / 1.02 : narrow() ? CONFIG.fillNarrow : CONFIG.fill;
  const {aw, ah} = avail(), cx = INS.l + aw / 2, cy = INS.t + ah / 2;
  sAll = rootFit() * .8;
  let s = Math.min(aw * fill / R.w, ah * fill / R.h);
  const px = CONFIG.font * SCALE.get(F) * s;
  if (F !== ROOT && !narrow() && px < CONFIG.minPx) s = Math.min(s * CONFIG.minPx / px, aw * CONFIG.fillMax / R.w, ah * CONFIG.fillMax / R.h);
  if (miniBox) {
    const mw = parseFloat(mini.style.width), mh = mw * (PH + 16) / (PW + 16), mx = vw - miniBox.right - mw, my = vh - miniBox.bottom - mh;
    if (STATIC) { mini.style.bottom = 'auto'; mini.style.top = my + 'px'; }
    const over = cx + R.w * s / 2 + 8 - mx;   // how far the centred focus reaches into the mini-map's columns
    if (over > 0 && cy + R.h * s / 2 + 8 > my) {
      const centred = Math.max(2 * (mx - 8 - cx) / R.w, 2 * (my - 8 - cy) / R.h);
      const moved = Math.min((aw - 2 * over) * fill / R.w, ah * fill / R.h);
      if (moved > centred) { INS.r += 2 * over; s = moved; } else s = centred;
    }
  }
  sBase = s; frameCam = fromCenter(R.x + R.w / 2, R.y + R.h / 2, sBase);
  sAll = Math.min(sAll, sBase * .8); sClose = sBase * CONFIG.closeZoom;
}
function layout() {
  const c = cam ? centerOf(cam) : null, ob = sBase, os = cam ? cam.s : 0;
  vw = innerWidth; vh = innerHeight; svg.style.width = vw + 'px'; svg.style.height = vh + 'px';
  // a phone keeps 8 px at each side and a compact toolbar 8 px off the bottom, so the page gets the screen
  const wide = vw > CONFIG.wide, hasMini = vw > CONFIG.miniBreak, side = narrow() ? 8 : 20, foot = narrow() ? 8 : 18;
  document.body.classList.toggle('narrow', narrow());
  document.body.classList.toggle('wide', wide);
  mini.style.display = hasMini ? '' : 'none';
  miniBox = hasMini ? {right: 18, bottom: 18} : null;
  if (STATIC) { hud.style.bottom = 'auto'; hud.style.top = '0px'; }
  // A wide view shows the status line beside the breadcrumb; otherwise it sits above the toolbar.
  const hb = hud.getBoundingClientRect(), cb = crumbsEl.getBoundingClientRect(), msgH = narrow() ? 26 : 36, gap = narrow() ? 6 : 8;
  CHROME = {l: side, r: side, t: Math.max(14, cb.bottom + gap), b: hb.height + foot + (wide ? 10 : msgH + 2 * gap)};
  if (wide) { msgEl.style.top = '8px'; msgEl.style.bottom = 'auto'; }
  else if (STATIC) { msgEl.style.bottom = 'auto'; msgEl.style.top = (vh - hb.height - foot - gap - msgH) + 'px'; }
  else { msgEl.style.top = ''; msgEl.style.bottom = (hb.height + foot + gap) + 'px'; }
  if (STATIC) hud.style.top = (vh - foot - hb.height) + 'px'; // headless capture can resize the window after layout; pin bottom-anchored chrome to this layout
  msgEl.style.maxHeight = msgH + 'px';
  fitFocus();
  stopCam(); finishTransition();
  if (c) { const s = clamp(os * sBase / ob, sAll, sClose); cam = near(s, sBase) ? {...frameCam} : clampCam(fromCenter(c[0], c[1], s)); }
  else cam = {...frameCam};
  miniDirty = true; kick();
}

// ---------- input ----------
function hoverAt(x, y) {
  if (g) return;
  if (hovLock) { if (Math.hypot(x - hovLock.x, y - hovLock.y) < 5) return; hovLock = null; }
  const n = cutAt(x, y);
  svg.style.cursor = n ? 'pointer' : '';
  if (n !== hov) {
    const hadLinks = linkedIdsOf(hov).size > 0;
    hov = n;
    if (hadLinks || linkedIdsOf(hov).size > 0) miniDirty = true;
    kick();
  }
}
function toPan() { const b = bounds(cam.s); g.type = 'pan'; g.rx = unband(cam.x, b.x0, b.x1, vw / cam.s); g.ry = unband(cam.y, b.y0, b.y1, vh / cam.s); hov = null; svg.classList.add('grabbing'); }
function startPinch() { const [a, b] = [...ptrs.values()], mx = (a.x + b.x) / 2, my = (a.y + b.y) / 2; g = {type: 'pinch', d0: Math.max(10, Math.hypot(a.x - b.x, a.y - b.y)), z0: unbandZ(Math.log(cam.s)), w: [cam.x + mx / cam.s, cam.y + my / cam.s], mx, my}; svg.classList.remove('grabbing'); }
svg.addEventListener('pointerdown', e => {
  if (e.pointerType === 'mouse' && e.button !== 0) return;
  try { svg.setPointerCapture(e.pointerId); } catch (_) {}
  ptrs.set(e.pointerId, {x: e.clientX, y: e.clientY}); lastPtr = {x: e.clientX, y: e.clientY};
  if (wg) { clearTimeout(wT); wg = null; }
  stopCam();
  if (ptrs.size === 2) { startPinch(); kick(); return; }
  if (ptrs.size > 2) return;
  g = {type: 'press', cut: cutAt(e.clientX, e.clientY), sx: e.clientX, sy: e.clientY, t: performance.now(), vx: 0, vy: 0};
  hovLock = null; kick();
});
svg.addEventListener('pointermove', e => {
  const p = ptrs.get(e.pointerId);
  if (!p) { if (e.pointerType === 'mouse') { mouseIn = true; lastPtr = {x: e.clientX, y: e.clientY}; hoverAt(e.clientX, e.clientY); } return; }
  const dx = e.clientX - p.x, dy = e.clientY - p.y; p.x = e.clientX; p.y = e.clientY;
  if (!g) return;
  if (g.type === 'pinch') {
    if (ptrs.size < 2) return; const [a, b] = [...ptrs.values()], mx = (a.x + b.x) / 2, my = (a.y + b.y) / 2;
    const s = Math.exp(bandZ(g.z0 + Math.log(Math.max(10, Math.hypot(a.x - b.x, a.y - b.y)) / g.d0)));
    cam = {s, x: g.w[0] - mx / s, y: g.w[1] - my / s}; g.mx = mx; g.my = my; lastPtr = {x: mx, y: my}; kick(); return;
  }
  lastPtr = {x: e.clientX, y: e.clientY};
  if (g.type === 'press' && Math.hypot(e.clientX - g.sx, e.clientY - g.sy) > 6) toPan();
  if (g.type === 'pan') {
    const now = performance.now(), dt = Math.max(4, now - g.t), b = bounds(cam.s);
    g.rx -= dx / cam.s; g.ry -= dy / cam.s; cam.x = band(g.rx, b.x0, b.x1, vw / cam.s); cam.y = band(g.ry, b.y0, b.y1, vh / cam.s);
    g.vx = .7 * dx / dt * 1000 + .3 * g.vx; g.vy = .7 * dy / dt * 1000 + .3 * g.vy; g.t = now; spd = Math.hypot(g.vx, g.vy); spdAt = now;
  }
  kick();
});
function endPtr(e) {
  if (!ptrs.has(e.pointerId)) return; ptrs.delete(e.pointerId);
  if (!g) return;
  if (g.type === 'pinch') { if (ptrs.size < 2) { release(0, 0, g.mx, g.my); g = {type: 'done'}; } if (ptrs.size === 0) g = null; return; }
  if (ptrs.size > 0) return;
  const t = g.type, gg = g; g = null; svg.classList.remove('grabbing');
  if (t === 'press' && e.type !== 'pointercancel') {
    if (gg.cut) commit(gg.cut);
    else { const now = performance.now(); if (now - deskAt < 350) { goStop(1); deskAt = 0; } else deskAt = now; }
    if (!fly) release(0, 0, e.clientX, e.clientY);
  } else if (t === 'pan') { const st = performance.now() - gg.t > 90; release(st ? 0 : gg.vx, st ? 0 : gg.vy, e.clientX, e.clientY); }
  else if (!fly) release(0, 0, e.clientX, e.clientY);
  if (e.pointerType === 'mouse' && t !== 'press') hoverAt(e.clientX, e.clientY);
  kick();
}
svg.addEventListener('pointerup', endPtr); svg.addEventListener('pointercancel', endPtr);
svg.addEventListener('pointerleave', e => { if (e.pointerType === 'mouse') { mouseIn = false; if (!g) { hov = null; kick(); } } });
function wheelEnd() { const w = wg; wg = null; if (!w) return; release(0, 0, lastPtr.x, lastPtr.y); }
svg.addEventListener('wheel', e => {
  e.preventDefault(); if (g) return; stopCam();
  const now = performance.now(), u = e.deltaMode === 1 ? 16 : e.deltaMode === 2 ? vh : 1, X = e.clientX, Y = e.clientY; lastPtr = {x: X, y: Y};
  const rs = () => { const b = bounds(cam.s); wg.rx = unband(cam.x, b.x0, b.x1, vw / cam.s); wg.ry = unband(cam.y, b.y0, b.y1, vh / cam.s); };
  if (!wg) { wg = {z: unbandZ(Math.log(cam.s)), tx: 0, ty: 0, zoom: false, t: now}; rs(); }
  if (e.ctrlKey || e.metaKey) {
    wg.zoom = true; wg.z -= clamp(e.deltaY * u, -60, 60) * .009;
    const ns = Math.exp(bandZ(wg.z)), wx = cam.x + X / cam.s, wy = cam.y + Y / cam.s; cam = {s: ns, x: wx - X / ns, y: wy - Y / ns}; rs();
  } else {
    let dx = e.deltaX * u, dy = e.deltaY * u; if (e.shiftKey && !dx) { dx = dy; dy = 0; }
    const b = bounds(cam.s); wg.rx += dx / cam.s; wg.ry += dy / cam.s; wg.tx += dx; wg.ty += dy;
    cam.x = band(wg.rx, b.x0, b.x1, vw / cam.s); cam.y = band(wg.ry, b.y0, b.y1, vh / cam.s);
    spd = .6 * spd + .4 * Math.hypot(dx, dy) / Math.max(8, now - wg.t) * 1000; spdAt = now;
  }
  wg.t = now; clearTimeout(wT); wT = setTimeout(wheelEnd, 130); hovLock = null; hoverAt(X, Y); kick();
}, {passive: false});
let miniDrag = false;
function miniGo(e) { stopCam(); const ctm = mini.getScreenCTM(); if (!ctm) return; const p = new DOMPoint(e.clientX, e.clientY).matrixTransform(ctm.inverse()); cam = clampCam(fromCenter(p.x, p.y, cam.s)); kick(); }
mini.addEventListener('pointerdown', e => { miniDrag = true; try { mini.setPointerCapture(e.pointerId); } catch (_) {} miniGo(e); });
mini.addEventListener('pointermove', e => { if (miniDrag) miniGo(e); });
const miniEnd = () => { if (miniDrag) { miniDrag = false; release(0, 0, vw / 2, vh / 2); } };
mini.addEventListener('pointerup', miniEnd); mini.addEventListener('pointercancel', miniEnd);
$('up').addEventListener('click', collapse);
[0, 1, 2].forEach(i => $('z' + i).addEventListener('click', () => goStop(i)));
$('path').addEventListener('click', togglePath);
$('zoom-in').addEventListener('click', () => stepStop(1));
$('zoom-out').addEventListener('click', () => stepStop(-1));
$('fs').addEventListener('click', fullscreen);
$('reset').addEventListener('click', reset);
$('focus-mode').addEventListener('click', toggleFocus);
$('focus-close').addEventListener('click', closeFocus);
$('focus-prev').addEventListener('click', () => focusStep(-1));
$('focus-next').addEventListener('click', () => focusStep(1));
if (DATA.metro) $('metro').addEventListener('click', showMetro); else $('metro').hidden = true;
document.addEventListener('fullscreenchange', () => { $('fs').firstChild.textContent = document.fullscreenElement ? UI.windowed : UI.fullscreen; });
addEventListener('keydown', e => {
  if ($('source-dialog').open || $('metro-dialog').open || e.metaKey || e.ctrlKey || e.altKey) return; const k = e.key.toLowerCase();
  if (k === 'escape' || k === 'backspace') { e.preventDefault(); collapse(); return; }
  if (focusCutId) {
    if (k === 'arrowleft' || k === 'arrowup') { e.preventDefault(); focusStep(-1); }
    else if (k === 'arrowright' || k === 'arrowdown') { e.preventDefault(); focusStep(1); }
    return;
  }
  if (k === ' ' || k === 'enter') { if (document.activeElement && /^(BUTTON|A)$/.test(document.activeElement.tagName)) return; if (hov && !g) { e.preventDefault(); commit(hov); } }
  else if (k === 'p') togglePath(); else if (k === 'f') fullscreen(); else if (k === 'r') toggleFocus();
  else if (k === '1' || k === '2' || k === '3') goStop(+k - 1);
  else if (k === '=' || k === '+') stepStop(1); else if (k === '-') stepStop(-1);
  else if (k.startsWith('arrow')) { e.preventDefault(); panBy(k === 'arrowleft' ? -1 : k === 'arrowright' ? 1 : 0, k === 'arrowup' ? -1 : k === 'arrowdown' ? 1 : 0); }
});
let rt = 0; addEventListener('resize', () => { clearTimeout(rt); rt = setTimeout(layout, 80); });

// ---------- state for tests and screenshots ----------
// Lettering roles as reader.css sizes them; state() reports each in screen px so siblings can be compared.
// BODY_ROLES are the reading text that check_reader.py holds to its minimum size; tags and labels are metadata.
const ROLES = {title: '.head.big', head: '.head:not(.big), .letter .lead', cap: '.cap, .letter p:not(.lead)', say: '.say',
  body: '.body, .lab, .row, .routes li', tag: '.tag', label: '.chip, .time, .conn'};
const BODY_ROLES = ['title', 'head', 'cap', 'say', 'body'];
// The families the lettering uses: the first name of each element's computed font-family, over all drawn text.
function fontsUsed() {
  const seen = new Set();
  [...txtEl.querySelectorAll('.cell *'), ...focusBody.querySelectorAll('.fcard *')].forEach(x => {
    if (![...x.childNodes].some(t => t.nodeType === 3 && t.textContent.trim()) || x.closest('[hidden]')) return;
    const holder = x.closest('.cell'); if (holder && getComputedStyle(holder).visibility === 'hidden') return;
    seen.add(getComputedStyle(x).fontFamily.split(',')[0].trim().replace(/^["']|["']$/g, ''));
  });
  return [...seen].sort();
}
const shown = el => {
  if (!el || el.hidden || el.closest('[hidden]')) return null;
  const cs = getComputedStyle(el); if (cs.display === 'none' || cs.visibility === 'hidden' || +cs.opacity < .01) return null;
  const r = el.getBoundingClientRect(); return r.width > .5 && r.height > .5 ? r : null;
};
// The cuts drawn on screen, read back from the DOM: every panel and every lettered cell with an id.
function visibleIds() {
  const out = new Set();
  svg.querySelectorAll('.panel[data-id]').forEach(gp => { if (+(gp.style.opacity || 1) > .01 && onScreen(shown(gp.querySelector('.pn')))) out.add(gp.dataset.id); });
  txtEl.querySelectorAll('.cell[data-id]').forEach(el => { if (onScreen(shown(el))) out.add(el.dataset.id); });
  return out;
}
// How much of the view the focus fills: its visible part's share of the room the chrome leaves, along its fuller
// side. An opened cut at its fit fills CONFIG.fill; a capped zoom leaves a deep cut a sliver of the view.
function screenShare(R, e) {
  const {aw, ah} = avail(), x0 = Math.max(INS.l, (R.x - e.x) * e.s), x1 = Math.min(INS.l + aw, (R.x + R.w - e.x) * e.s);
  const y0 = Math.max(INS.t, (R.y - e.y) * e.s), y1 = Math.min(INS.t + ah, (R.y + R.h - e.y) * e.s);
  return x1 <= x0 || y1 <= y0 ? 0 : +Math.max((x1 - x0) / aw, (y1 - y0) / ah).toFixed(4);
}
function mangaState() {
  const ids = visibleIds(), F = focus(), leaves = liveLeaves(), active = activeCuts().map(c => c.node.id);
  const face = stack.slice(1).some(n => ids.has(n.id)), e = ec || cam;
  return {pageMode: 'in-place', activePageId: F.id, focusId: F.id, stackIds: stack.map(d => d.id), depth: stack.length - 1,
    visibleCutIds: active.filter(id => ids.has(id)), activeChildIds: active, allLiveLeafIds: leaves.map(c => c.node.id),
    parentVisible: face, parentFaceVisible: face, dimmedContextCount: leaves.filter(c => isDim(c.node) && ids.has(c.node.id)).length,
    focusScreenShare: screenShare(focusRect(), e), zoom: +e.s.toFixed(4), zoomOverPage: +(e.s / rootFit()).toFixed(3),
    stage: stageOf(F), focusedCutId: focusCutId, animating: animating(), maxDepth: MAXD};
}
// Chrome against the page: the HUD, breadcrumb, status line and mini-map must not cover any cut of the
// opened cut (the dimmed context may run under them) or, at the top level, the page header; nothing may reach past
// the viewport's sides.
function chromeState() {
  const bars = [['hud', hud], ['crumbs', crumbsEl], ['msg', msgEl], ['mini', mini]].map(([k, el]) => [k, el.textContent.trim() || k === 'mini' || k === 'hud' ? shown(el) : null]).filter(x => x[1]);
  const things = activeCuts().map(n => { const C = cells.get(n.node.id), r = rects.get(n.node.id); return [n.node.id, C && C.screen ? {left: C.screen.x, top: C.screen.y, right: C.screen.x + C.screen.w, bottom: C.screen.y + C.screen.h} : r && shown(r.frame)]; }).filter(x => x[1]);
  const hb = focus() === ROOT && shown(header.el); if (hb) things.push(['header', hb]);
  const overlaps = [];
  for (const [k, b] of bars) for (const [id, r] of things) {
    const w = Math.min(b.right, r.right) - Math.max(b.left, r.left), hh = Math.min(b.bottom, r.bottom) - Math.max(b.top, r.top);
    if (w > 1 && hh > 1 && onScreen(r)) overlaps.push(k + '/' + id);
  }
  let overflowX = Math.max(0, document.documentElement.scrollWidth - vw);
  for (const [, b] of bars) overflowX = Math.max(overflowX, b.right - vw, -b.left);
  if (near(cam.s, sBase, .01)) for (const [, r] of things) overflowX = Math.max(overflowX, r.right - vw, -r.left);
  // the toolbar shows every button it keeps on one row, with nothing scrolled out of sight
  const tops = [...hud.querySelectorAll('button')].map(shown).filter(Boolean).map(r => r.top);
  const hudOneRow = hud.scrollWidth <= hud.clientWidth + 1 && Math.max(...tops) - Math.min(...tops) < 2;
  return {overlaps, hudOverlaps: overlaps.length, hudOneRow, overflowX: +Math.max(0, overflowX).toFixed(2), atFit: near(cam.s, sBase, .01),
    rects: Object.fromEntries(bars.map(([k, b]) => [k, {x: b.left, y: b.top, w: b.width, h: b.height}]))};
}
function focusState() {
  if (!focusCutId) return null;
  const card = focusBody.querySelector('.fcard'), box = focusEl.getBoundingClientRect(), sizes = {}, over = [];
  if (card) for (const [role, sel] of Object.entries(ROLES)) card.querySelectorAll(sel).forEach(x => {
    if (!x.textContent.trim() || x.closest('[hidden]')) return;
    (sizes[role] = sizes[role] || []).push(+parseFloat(getComputedStyle(x).fontSize).toFixed(2));
  });
  if (card) card.querySelectorAll('*').forEach(x => {
    if (!x.textContent.trim() || x.closest('[hidden]')) return;
    const r = x.getBoundingClientRect(); if (!r.width && !r.height) return;
    const cs = getComputedStyle(x);
    if (r.left < box.left - 1 || r.right > box.right + 1 || x.scrollWidth > x.clientWidth + 1 && cs.overflowX !== 'visible' || cs.webkitLineClamp !== 'none' && cs.webkitLineClamp && cs.webkitLineClamp !== '') over.push(x.tagName.toLowerCase() + '.' + x.className);
  });
  const rectOf = sel => { const e = card && card.querySelector(sel), r = e && e.getBoundingClientRect(); return r ? {x: r.x, y: r.y, w: r.width, h: r.height} : null; };
  return {id: focusCutId, sizes, overflow: over, clipped: over.length > 0, question: (card && card.querySelector('.fq') || {}).textContent || '',
    art: rectOf('.fart'), words: rectOf('.head, .fq, .cap'),
    overflowX: +Math.max(0, focusEl.scrollWidth - focusEl.clientWidth, document.documentElement.scrollWidth - vw).toFixed(2),
    rect: {x: box.x, y: box.y, w: box.width, h: box.height}};
}
// What a "+N" badge covers in its own cut: the picture's area ("art") or any element that holds lettering.
function badgeCovers(id, b) {
  const hit = r => Math.min(b.right, r.right) - Math.max(b.left, r.left) > .5 && Math.min(b.bottom, r.bottom) - Math.max(b.top, r.top) > .5;
  const image = rects.get(id)?.image, C = cells.get(id), out = [];
  if (image && hit(image.getBoundingClientRect())) out.push('art');
  if (C && !C.el.style.visibility) C.el.querySelectorAll('.in *').forEach(x => {
    if (x.closest('[hidden]') || ![...x.childNodes].some(t => t.nodeType === 3 && t.textContent.trim())) return;
    if (hit(x.getBoundingClientRect())) out.push(x.tagName.toLowerCase() + '.' + x.className);
  });
  return out;
}
function state() {
  const act = new Set(activeCuts());
  const leaves = liveLeaves().map(n => {
    const C = cells.get(n.node.id), frame = rects.get(n.node.id)?.frame;
    let R = C && C.screen;
    if (!R && frame) {
      const {x, y, width, height} = frame.getBoundingClientRect();
      R = {x, y, w: width, h: height};
    }
    const over = [], sizes = {}, drawn = !!C && !C.el.style.visibility;
    let least = Infinity;
    const out = (b, r) => b.left < r.left - 1 || b.top < r.top - 1 || b.right > r.right + 1 || b.bottom > r.bottom + 1;
    // every lettering box stays inside its cell, and inside its band or card when it has one
    if (drawn && R) C.el.querySelectorAll('.in *').forEach(x => {
      if (!x.textContent.trim() || x.closest('[hidden]')) return;
      const b = x.getBoundingClientRect(); if (!b.width && !b.height) return;
      const box = x.parentNode.closest('.band') || (x.classList.contains('say') ? C.band : null);
      if (out(b, {left: R.x, top: R.y, right: R.x + R.w, bottom: R.y + R.h}) || (box && out(b, box.getBoundingClientRect()))) over.push(x.tagName.toLowerCase() + '.' + x.className);
    });
    if (drawn) for (const [role, sel] of Object.entries(ROLES)) C.el.querySelectorAll(sel).forEach(x => {
      if (!x.textContent.trim() || x.closest('[hidden]')) return;
      const px = parseFloat(getComputedStyle(x).fontSize); least = Math.min(least, px / PX);
      (sizes[role] = sizes[role] || []).push(+(px * C.k).toFixed(2));
    });
    const tails = drawn && n.talk ? [...C.el.querySelectorAll('.tails path')].map(p => p.getAttribute('d')) : [];
    const capEl = drawn && n.talk && C.band ? C.band.querySelector('.cap:not([hidden])') : null;   // [caption bottom, first line top]
    const cap = capEl ? [capEl.getBoundingClientRect().bottom, Math.min(...n.talk.say.map(e => e.getBoundingClientRect().top))] : null;
    const parent = PARENT.get(n.node), chip = drawn && C.chip && !C.chip.hidden ? C.chip.getBoundingClientRect() : null;
    return {id: n.node.id, kind: n.node.kind, box: n.node.box, depth: DEPTH.get(n.node), parent: parent ? parent.id : null,
      active: act.has(n), dimmed: !act.has(n), opens: openable(n.node), rect: R, overflow: over,
      dimmedClass: !!rects.get(n.node.id)?.el.classList.contains('dimmed'), cellDimmedClass: !!C && C.el.classList.contains('dimmed'),
      chip: chip && {x: chip.x, y: chip.y, w: chip.width, h: chip.height}, badgeAbove: !!C && C.el.classList.contains('badge-above'),
      clipped: !!(drawn && C.clipped), fit: C && C.fit, alpha: +(rects.get(n.node.id)?.alpha ?? 0).toFixed(3), letter: C && C.band ? {drawn: letterOf(n.node.cell || {}), shown: C.letter} : null, base: drawn ? +(PX * C.k).toFixed(2) : 0, sizes, least: isFinite(least) ? +least.toFixed(3) : null,
      times: drawn ? [...C.el.querySelectorAll('.metro .time')].map(e => e.textContent) : [], tails, cap,
      visible: !!R && R.x < vw && R.y < vh && R.x + R.w > 0 && R.y + R.h > 0};
  });
  const hb = header.el.getBoundingClientRect(), ab = msgEl.getBoundingClientRect(), asking = msgEl.classList.contains('asks');
  const manga = mangaState(), text = sel => [...document.querySelectorAll(sel)].map(e => e.textContent);
  // the focus drawn at its fit, in screen px: centred unless the mini-map pushed it
  const R = focusRect(), framed = {x: (R.x - frameCam.x) * sBase, y: (R.y - frameCam.y) * sBase, w: R.w * sBase, h: R.h * sBase};
  const badges = [...panelCornersEl.querySelectorAll('.depth-badge')].map(e => { const r = e.getBoundingClientRect(); return {id: e.dataset.id, text: e.textContent, rect: {x: r.x, y: r.y, w: r.width, h: r.height}, covers: badgeCovers(e.dataset.id, r)}; });
  const corners = [...panelCornersEl.querySelectorAll('.panel-corner')].map(e => { const r = e.getBoundingClientRect(); return {id: e.dataset.id, kind: e.classList.contains('depth-badge') ? 'badge' : 'source', left: e.classList.contains('left'), hidden: e.hidden, rect: {x: r.x, y: r.y, w: r.width, h: r.height}}; });
  return {focus: stack.length > 1 ? focus().id : null, leaves, errors: errors.slice(), cam: {...cam}, stops: {sAll, sBase, sClose}, stop: stopIdx,
    stage: stageOf(focus()), framed, insets: {...INS}, crumbs: text('#crumbs .crumb'), badges, corners,
    header: {overflow: !!header.overflow, opacity: +header.el.style.opacity, rect: {x: hb.x, y: hb.y, w: hb.width, h: hb.height}, base: +(CONFIG.font * (ec || cam).s).toFixed(2),
      sizes: Object.fromEntries([['sheet', 'h1'], ['label', '.sub, .note']].map(([role, sel]) => [role,
        [...header.el.querySelectorAll(sel)].map(x => +(parseFloat(getComputedStyle(x).fontSize) * hb.width / header.el.offsetWidth).toFixed(2))]))},
    ask: {shown: asking, question: asking && (msgEl.querySelector('.q') || {}).textContent || '', legs: asking ? text('#msg .leg') : [],
      rect: {x: ab.x, y: ab.y, w: ab.width, h: ab.height}},
    fonts: fontsUsed(), bodyRoles: BODY_ROLES, lettering: DATA.lettering,
    showPath, pathD: pathEl.getAttribute('d') || '', msg: msgEl.textContent, fontsReady, fullscreen: !!document.fullscreenElement,
    viewport: {w: vw, h: vh}, narrow: narrow(), manga, chrome: chromeState(), focusCard: focusState()};
}
window.ComicReader = {state, openPath, collapse, settle, focusCut, closeFocus, popTo, togglePath,
  openCut: id => { const dp = findPath(ROOT, id); return !!dp && openNode(dp[dp.length - 1]); }};
window.__MANGA_STATE__ = mangaState;

let fontsReady = false;
renderCrumbs(); describe();
layout();
const target = Q.get('open') || decodeURIComponent((location.hash.match(/#open=(.+)$/) || [])[1] || '');
if (target) openPath(target);
const focusTarget = Q.get('focus');
if (focusTarget) focusCut(focusTarget);
document.fonts.ready.then(() => {
  fontsReady = true;
  kick();
  if (STATIC) {
    settle();
    const pictures = [...svg.querySelectorAll('image'), ...focusBody.querySelectorAll('img')].map(node => {
      const image = new Image();
      image.src = node.getAttribute('href') || node.getAttribute('src');
      return image.decode().catch(() => {});
    });
    Promise.all(pictures).then(() => {
      settle();
      const out = document.createElement('script'); out.type = 'application/json'; out.id = 'reader-state';
      out.textContent = JSON.stringify(state()).replace(/</g, '\\u003c'); document.body.appendChild(out);
      document.documentElement.dataset.ready = '1';
    });
  }
});
})();

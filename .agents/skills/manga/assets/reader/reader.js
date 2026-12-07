// Split comic reader: a cell opens in place into its children, the camera follows, neighbours stay as context.
// Input: window.COMIC_DATA (the fixed reader data); every node references its chosen rectangle.
(function () {
'use strict';
const DATA = window.COMIC_DATA, STR = DATA.strings, UI = STR.ui;
const Q = new URLSearchParams(location.search), STATIC = Q.get('static') === '1';
const CONFIG = Object.assign({
  page: {w: 276, h: 400},      // page cell, world units
  margin: 12, head: 48,        // sheet margin and header band above the page cell
  maxDepth: 5,                 // drill levels below the page
  closeZoom: 8,                // zoom stop 3 as a multiple of the page fit
  legible: {w: 230, h: 160},   // px the smallest child reaches when its parent opens
  font: 10.5,                  // base lettering size in world units for cells framed by the page
  miniBreak: 1000,             // the mini-map shows above this viewport width
}, DATA.reader || {});

const fmt = (s, o) => String(s == null ? '' : s).replace(/\{(\w+)\}/g, (_, k) => o && o[k] != null ? o[k] : '');
const clamp = (v, a, b) => Math.max(a, Math.min(b, v)), near = (a, b, e) => Math.abs(Math.log(a / b)) < (e || .03);
const smooth = (a, b, x) => { const t = clamp((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t); };
const NS = 'http://www.w3.org/2000/svg';
const mkEl = (t, c, p) => { const e = document.createElementNS(NS, t); if (c) e.setAttribute('class', c); if (p) p.appendChild(e); return e; };
const h = (tag, cls, text, parent) => { const e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; if (parent) parent.appendChild(e); return e; };
const $ = id => document.getElementById(id);

const M = CONFIG.margin, HEAD = CONFIG.head, PCW = CONFIG.page.w, PCH = CONFIG.page.h;
const PW = PCW + 2 * M, PH = PCH + 2 * M + HEAD, MAXD = CONFIG.maxDepth, LAM = 2.4;
const HEAD_RECT = {x: M, y: M, w: PCW, h: HEAD - 4};

const svg = $('stage'), mini = $('mini'), msgEl = $('msg'), hud = $('hud'), depthEl = $('depth'), txtEl = $('txt');
const reduce = STATIC || matchMedia('(prefers-reduced-motion: reduce)').matches;
const errors = [];
const panelCornersEl = $('panel-corners');
function reportError(text) { errors.push(text); console.error('[reader] ' + text); }

// ---------- strings into the static shell ----------
document.documentElement.lang = DATA.lang || 'ko';
document.documentElement.dataset.lettering = DATA.lettering;
document.querySelectorAll('[data-ui]').forEach(e => { e.textContent = UI[e.dataset.ui] || ''; });
document.querySelectorAll('[data-ui-label]').forEach(e => e.setAttribute('aria-label', UI[e.dataset.uiLabel] || ''));
for (let i = 0; i < MAXD; i++) h('i', null, null, depthEl);
{ const t = $('title'), c = DATA.root.cell || {}; h('b', null, c.head || DATA.title, t); if (c.body) h('span', null, ' · ' + c.body, t); }

// ---------- state ----------
let uid = 0, page = null, focus = null, showPath = false;
let vw = innerWidth, vh = innerHeight, INS = {l: 20, r: 20, t: 46, b: 120}, cam = null, ec = null;
let sAll = .5, sBase = 1, sClose = 4, frameCam = null;
let fly = null, phys = null, raf = 0, last = 0, g = null, wg = null, wT = 0, hov = null, hovLock = null;
let sd = 1, spd = 0, spdAt = 0, shake = null, mouseIn = false, lastPtr = {x: vw / 2, y: vh / 2}, leafList = [];
let miniDirty = true, mvEl = null, fr = 0, stopIdx = -1, deskAt = 0;
const ptrs = new Map(), rects = new Map(), cells = new Map(), panelCorners = new Map();

// ---------- SVG layers ----------
const gStatic = mkEl('g', null, svg), gPan = mkEl('g', null, svg), pathEl = mkEl('path', 'rp', svg), headEl = mkEl('path', 'ah', svg);
{ const r = mkEl('rect', 'sheet', gStatic); r.setAttribute('width', PW); r.setAttribute('height', PH); }
mini.setAttribute('viewBox', '-8 -8 ' + (PW + 16) + ' ' + (PH + 16)); mini.style.aspectRatio = (PW + 16) + ' / ' + (PH + 16);

// ---------- data tree ----------
const bandsOf = d => (d && d.bands || []).filter(b => b && b.length);
const kidsOf = d => bandsOf(d).flat();
const splitDepths = new WeakMap();
function splitDepth(node) {
  if (splitDepths.has(node)) return splitDepths.get(node);
  const depth = Math.max(0, ...kidsOf(node).map(child => 1 + splitDepth(child)));
  splitDepths.set(node, depth);
  return depth;
}
function findPath(d, id, acc = []) { acc.push(d); if (d.id === id) return acc; for (const k of kidsOf(d)) if (findPath(k, id, acc)) return acc; acc.pop(); return null; }

// ---------- engine tree ----------
const all = (n, acc = []) => { acc.push(n); (n.kids || []).forEach(k => all(k, acc)); return acc; };
function pathTo(n, t, acc = []) { acc.push(n); if (n === t) return acc; for (const k of n.kids || []) if (pathTo(k, t, acc)) return acc; acc.pop(); return null; }
const udepth = p => p.filter(n => n.user && n.kids && !n.dying).length;
function openFrame(n, openness) {
  n.open = openness;
  n.vo = 0;
  n.kids = kidsOf(n.node).map(node => ({id: uid++, node, owner: n}));
  n.leaves = n.kids;
}
function closeFrame(n) { n.kids = null; n.dying = false; n.user = false; n.leaves = null; }
function markDying(n) { n.dying = true; }
const canOpen = n => !!n && !!n.node && kidsOf(n.node).length > 0;
function liveLeaves(n, acc = []) { if (!n.kids || n.dying) { acc.push(n); return acc; } n.kids.forEach(k => liveLeaves(k, acc)); return acc; }

// ---------- layout ----------
const vis = rect => rect;
function place(n, key) {
  const [x, y, w, h] = n.node.box;
  n[key] = {x: x + M, y: y + M + HEAD, w, h};
  if (key !== 't' || !n.dying) (n.kids || []).forEach(child => place(child, key));
}
const placeAll = key => place(page, key);
const retarget = () => placeAll('t');
function plan(n) {
  const path = pathTo(page, n);
  if (!path || !canOpen(n) || path.slice(0, -1).some(k => k.dying)) return null;
  return {full: udepth(path) >= MAXD};
}

// ---------- camera ----------
function avail() { return {aw: Math.max(80, vw - INS.l - INS.r), ah: Math.max(80, vh - INS.t - INS.b)}; }
function fromCenter(cx, cy, s) { const {aw, ah} = avail(); return {s, x: cx - (INS.l + aw / 2) / s, y: cy - (INS.t + ah / 2) / s}; }
function centerOf(c) { const {aw, ah} = avail(); return [c.x + (INS.l + aw / 2) / c.s, c.y + (INS.t + ah / 2) / c.s]; }
function bounds(s) {
  const m = 28; let x0 = -(INS.l + m) / s, x1 = PW + (m - vw + INS.r) / s, y0 = -(INS.t + m) / s, y1 = PH + (m - vh + INS.b) / s;
  if (x0 > x1) x0 = x1 = (x0 + x1) / 2; if (y0 > y1) y0 = y1 = (y0 + y1) / 2; return {x0, x1, y0, y1};
}
function clampCam(c) { const b = bounds(c.s); return {s: c.s, x: clamp(c.x, b.x0, b.x1), y: clamp(c.y, b.y0, b.y1)}; }
const rb = (d, D) => (1 - 1 / (d * .55 / D + 1)) * D, urb = (b, D) => { b = Math.min(b, D * .97); return D / .55 * (b / (D - b)); };
const band = (x, lo, hi, D) => x < lo ? lo - rb(lo - x, D) : x > hi ? hi + rb(x - hi, D) : x;
const unband = (x, lo, hi, D) => x < lo ? lo - urb(lo - x, D) : x > hi ? hi + urb(x - hi, D) : x;
const bandZ = z => band(z, Math.log(sAll), Math.log(sClose), .45), unbandZ = z => unband(z, Math.log(sAll), Math.log(sClose), .45);
function effCam() { if (Math.abs(sd - 1) < 1e-4) return cam; const s = cam.s * sd, ax = lastPtr.x, ay = lastPtr.y; return {s, x: cam.x + ax / cam.s - ax / s, y: cam.y + ay / cam.s - ay / s}; }
const wpt = (x, y) => { const e = ec || cam; return [e.x + x / e.s, e.y + y / e.s]; };
function leafAt(x, y) { const [wx, wy] = wpt(x, y); return leafList.find(n => { const v = vis(n.c); return wx >= v.x && wx <= v.x + v.w && wy >= v.y && wy <= v.y + v.h; }) || null; }
function intoView(R, s, recenter) {
  const {aw, ah} = avail(), pad = 24 / s, c = centerOf(cam), hx = aw / (2 * s), hy = ah / (2 * s);
  const ax = (v0, lo, hi, hh) => recenter || hi - lo > 2 * hh ? (lo + hi) / 2 : clamp(v0, hi - hh, lo + hh);
  return fromCenter(ax(c[0], R.x - pad, R.x + R.w + pad, hx), ax(c[1], R.y - pad, R.y + R.h + pad, hy), s);
}
function needScale(Fn) { let mw = Infinity, mh = Infinity; liveLeaves(Fn).forEach(k => { const q = vis(k.t); mw = Math.min(mw, q.w); mh = Math.min(mh, q.h); }); return Math.max(CONFIG.legible.w / mw, CONFIG.legible.h / mh); }
// mode 'in' only zooms in, 'out' only zooms out, 'fit' goes to the wanted zoom either way.
function camFor(Fn, mode, leaf) {
  let s = cam.s, want = sBase;
  const target = leaf || Fn;
  if (target) { const q = vis(target.t), {aw, ah} = avail(), fit = Math.min((aw - 36) / q.w, (ah - 36) / q.h); want = clamp(leaf ? fit : Math.min(needScale(Fn), fit), sBase, sClose); }
  if (want < sBase * 1.1) want = sBase; else if (want > sClose * .91) want = sClose;
  if (mode === 'fit') s = want; else if (mode === 'in') { if (s < want * .97) s = want; } else if (s > want * 1.03) s = want;
  if (near(s, sBase)) return {...frameCam};
  if (target) { const R = vis(target.t), a = intoView(R, s, false), b = intoView(R, s, true); return clampCam({s, x: (a.x + b.x) / 2, y: (a.y + b.y) / 2}); }
  const c = centerOf(cam); return clampCam(fromCenter(c[0], c[1], s));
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
function flyTo(t) {
  phys = null; const d = Math.hypot((t.x - cam.x) * cam.s, (t.y - cam.y) * cam.s) + Math.abs(Math.log(t.s / cam.s)) * 400;
  if (d < .5) { fly = null; return; }
  if (reduce) { cam = {...t}; fly = null; kick(); return; }
  const {aw} = avail(), a = centerOf(cam), b = centerOf(t), it = vwn([a[0], a[1], aw / cam.s], [b[0], b[1], aw / t.s]);
  fly = {it, t0: performance.now(), dur: clamp(260 + 230 * it.S, 260, 820), end: {...t}}; kick();
}
function release(vpx, vpy, ax, ay, trav) {
  const z = Math.log(cam.s); let zt = clamp(z, Math.log(sAll), Math.log(sClose));
  for (const st of [sAll, sBase, sClose]) if (Math.abs(zt - Math.log(st)) < .09) zt = Math.log(st);
  const p = {vx: -vpx / cam.s, vy: -vpy / cam.s, vz: 0, tx: null, ty: null, zt: Math.abs(zt - z) > 1e-4 ? zt : null, ax, ay};
  const snap = Math.abs(zt - Math.log(sBase)) < 1e-6;
  if (snap) { p.tx = frameCam.x; p.ty = frameCam.y; }
  if (reduce) { const s = Math.exp(zt), wx = cam.x + ax / cam.s, wy = cam.y + ay / cam.s; cam = snap ? {...frameCam} : clampCam({s, x: wx - ax / s, y: wy - ay / s}); phys = null; kick(); return; }
  phys = p; kick();
}
function goStop(i) {
  if (i === 0) flyTo(clampCam(fromCenter(PW / 2, PH / 2, sAll)));
  else if (i === 1) flyTo({...frameCam});
  else { const R = focus ? vis(focus.t) : hov ? vis(hov.c) : null, c = R ? [R.x + R.w / 2, R.y + R.h / 2] : centerOf(cam); flyTo(clampCam(fromCenter(c[0], c[1], sClose))); }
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
function stepLayout(dt) {
  let busy = false;
  for (const n of all(page)) {
    if (!n.kids) continue; const to = n.dying ? 0 : 1;
    if (n.isPage) continue;
    if (reduce) n.open = to; else if (sp(n, 'open', n, 'vo', to, 22, 1, dt)) busy = true;
    if (n.node && n.dying && n.open < .03) {
      closeFrame(n); n.flash = 1; busy = true;
      if (!reduce) setTimeout(() => { n.flash = 0; kick(); }, 900); else n.flash = 0;
    }
  }
  placeAll('c'); return busy;
}
function stepCam(now, dt) {
  if (fly) {
    const u = clamp((now - fly.t0) / fly.dur, 0, 1), e = 1 - Math.pow(1 - u, 3), v = fly.it(e), {aw} = avail();
    if (u >= 1) { cam = fly.end; fly = null; } else cam = fromCenter(v[0], v[1], aw / v[2]); return true;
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
  if (!mv) phys = null; return true;
}
function stepFx(now, dt) {
  const v = now - spdAt > 90 ? 0 : spd, zooming = fly || (phys && phys.zt != null) || (g && g.type === 'pinch') || (wg && wg.zoom);
  const ft = reduce || zooming ? 1 : 1 - .1 * smooth(700, 2600, v);
  sd += (ft - sd) * (1 - Math.exp(-dt / .15)); if (Math.abs(sd - ft) < 4e-4) sd = ft;
  let sh = false; if (shake) { if (now - shake.t0 > 300) shake = null; else sh = true; }
  return sd !== 1 || sh;
}

// ---------- cell content ----------
const PX = 20; // layout px of the base size inside a cell box; the box is zoomed by transform, never reflowed per frame
// One type system. A cell's base size comes from its parent's box: the zoom the camera opens that parent at (camFor's
// rule, over the parent's own children so a sibling opening never changes it). Siblings share one base, and every
// opened parent letters its children at the same screen size as the page at its fit, CONFIG.font * sBase. Each role is a fixed
// multiple of the base with its own family (reader.css variables), so one role reads at one size in every cell.
// A cell never shrinks or grows its type to fit: text that does not fit loses lines from the end, with an ellipsis,
// and the cell reports clipped, which check_reader.py fails so the script gets shorter text.
function openZoom(P) {
  if (!P || P.isPage || !P.t || !P.leaves) return sBase;
  const q = vis(P.t), {aw, ah} = avail(), fit = Math.min((aw - 36) / q.w, (ah - 36) / q.h);
  let mw = Infinity, mh = Infinity; P.leaves.forEach(k => { const v = vis(k.t); mw = Math.min(mw, v.w); mh = Math.min(mh, v.h); });
  const z = clamp(Math.min(Math.max(CONFIG.legible.w / mw, CONFIG.legible.h / mh), fit), sBase, sClose);
  return z < sBase * 1.1 ? sBase : z > sClose * .91 ? sClose : z;
}
const fontWorld = n => CONFIG.font * sBase / openZoom(n.owner);
// A stop time is an ISO stamp; it shows as a short date in the page language. Other text is kept as written.
const shortDate = (() => {
  let f = null; try { f = new Intl.DateTimeFormat(DATA.lang || 'ko', {month: 'short', day: 'numeric', timeZone: 'UTC'}); } catch (_) {}
  return t => { const s = String(t || ''); return f && /^\d{4}-\d\d-\d\d/.test(s) && !isNaN(new Date(s)) ? f.format(new Date(s)) : s; };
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
  const m = C.body.querySelector('.metro'); if (!m) return true;
  const M = C.el.getBoundingClientRect(), rows = new Map(); // edge dates may hang into the cell's padding
  for (const e of m.querySelectorAll('.conn, .time')) {
    if (!e.textContent || getComputedStyle(e).visibility === 'hidden') continue;
    const r = e.getBoundingClientRect(); if (r.left < M.left - 1 || r.right > M.right + 1) return false;
    const k = Math.round(r.top); if (!rows.has(k)) rows.set(k, []); rows.get(k).push(r);
  }
  for (const rs of rows.values()) { rs.sort((a, b) => a.left - b.left); for (let i = 1; i < rs.length; i++) if (rs[i].left < rs[i - 1].right + PX * .6) return false; }
  return true;
}
// A picture cell keeps cell.letter of its height for lettering; the picture gets the rest, at a fixed aspect.
const letterBand = b => h('div', 'band', null, b);
const letterOf = c => c.letter ?? .25;
const goButton = (parent, text, id, cls) => {
  const b = h('button', cls, null, parent); b.type = 'button'; h('span', 'arrow', '→', b); h('span', null, text, b);
  b.addEventListener('click', e => { e.stopPropagation(); jump(id); }); return b;
};
function drawPicture(b, c, n) {
  const L = letterBand(b);
  // A drawn cover of a route, chapter or the root keeps its title in the band; event and scene pictures letter only tags, captions and dialogue.
  if (!['event', 'beat'].includes(n.node.kind) && c.head) h('h2', 'head', c.head, L);
  addTag(L, c.tag);
  if (c.cap) h('p', 'cap', c.cap, L);
  if (c.beat === 'talk') {
    const say = (c.lines || []).map(l => h('p', 'say who' + l.who, l.say, b));
    n.talk = {say, tails: mkEl('svg', 'tails', b)};
  }
}
// What a cell shows, by kind (contracts.md section 7, "cell by kind").
const DRAW = {
  root: (b, c) => { h('h2', 'head big', c.head, b); if (c.body) h('p', 'body', c.body, b); },
  chapter: (b, c) => {
    h('h2', 'head big', c.head, b); if (c.body) h('p', 'body', c.body, b);
    const ul = h('ul', 'routes', null, b);
    (c.routes || []).forEach(r => { const li = h('li', null, null, ul); const sw = h('i', 'sw', null, li); sw.style.background = r.color || 'var(--ink)'; h('b', null, r.title, li); if (r.question) h('span', null, r.question, li); });
  },
  route: (b, c) => { h('h2', 'head', c.head, b); if (c.body) h('p', 'body', c.body, b); addMetro(b, c); },
  event: (b, c) => {
    addTag(b, c.tag); const L = h('div', 'letter', null, b); h('p', 'lead', c.head, L); if (c.body) h('p', null, c.body, L);
  },
  beat: (b, c, n) => {
    addTag(b, c.tag);
    if (c.beat === 'talk') { b.parentNode.classList.add('script'); if (c.cap) h('p', 'cap', c.cap, b); (c.lines || []).forEach(l => h('p', 'say who' + l.who, l.say, b)); n.talk = null; }
    else addLettering(b, c.beat === 'text' ? c.text : c.cap);
  },
  link: (b, c) => { const L = h('div', 'letter', null, b); h('p', 'lead', c.head, L); },
  scene: (b, c) => { h('h2', 'head', c.head || fmt(STR.sceneHead, {n: (c.rows || []).length}), b); const rows = h('div', 'rows', null, b); (c.rows || []).forEach(r => r.goto ? goButton(rows, r.text, r.goto, 'row') : h('p', 'row', r.text, rows)); },
};
function makeCell(n) {
  const d = n.node, c = {...d.cell, pic: DATA.images[d.cell.pic]}, el = h('div', 'cell k-' + d.kind + (d.kind === 'beat' ? ' b-' + c.beat : ''), null, txtEl), body = h('div', 'in', null, el);
  el.dataset.id = d.id; el.style.setProperty('--b', PX + 'px');
  if (c.pic) drawPicture(body, c, n);
  else (DRAW[d.kind] || DRAW.root)(body, c, n);
  const C = {el, body, n, key: '', chip: null, band: body.querySelector('.band')};
  if (C.band) { el.classList.add('lettered'); el.style.setProperty('--letter', letterOf(c)); if (c.side === 'left' && c.beat !== 'talk') el.classList.add('side-left'); }
  if (d.goto && !canOpen(n)) C.chip = h('span', 'chip', UI.goto, el);
  return C;
}
// Talk cells: lines sit in the lettering band, under the tag and the caption when the cell has them; each speaker keeps to a lane that no other speaker's line crosses,
// later lines sit lower, and a thin curved line runs from under the speaker's last line to just above the head.
function placeTalk(C, f) {
  const n = C.n, c = n.node.cell, T = n.talk, W = C.lw, fs = PX * f, padx = fs * .7, gapLine = fs * .35, LB = C.lh * letterOf(c);
  const pic = DATA.images[c.pic], lines = c.lines || [], who = [...new Set(lines.map(l => l.id))].sort();
  const lastOf = q => lines.reduce((a, l, j) => l.id === q ? j : a, -1);
  const labels = [...C.band.querySelectorAll('.cap:not([hidden]), .tag')];
  const top = labels.length ? Math.max(...labels.map(el => el.offsetTop + el.offsetHeight)) + fs * .3 : fs * .45;
  const heads = pic.headAnchors || {};
  const hx = who.map((q, i) => heads[q] ? heads[q][0] * W : W * (i + 1) / (who.length + 1));
  const hy = who.map(q => LB + (heads[q] ? heads[q][1] : 0) * (C.lh - LB));
  const lane = i => [i === 0 ? padx : (hx[i - 1] + hx[i]) / 2 + fs * .25,
                      i === who.length - 1 ? W - padx : (hx[i + 1] + hx[i]) / 2 - fs * .25];
  const exchange = lines.length === 2 && who.length === 2;
  let textH = 0; const blocks = [];
  lines.forEach((l, j) => {
    const i = who.indexOf(l.id), narrow = exchange || who.some(q => q !== l.id && lastOf(q) < j);
    const [lo, hi] = narrow ? lane(i) : [padx, W - padx], el = T.say[j];
    Object.assign(el.style, {left: '0px', top: '0px', width: 'auto', maxWidth: Math.max(fs * 2, (hi - lo) * (narrow ? 1 : .92)) + 'px'});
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
const CLAMP = [['.routes li span', 0], ['.body', 0], ['.routes li', 1], ['.letter p:not(.lead)', 1], ['.lab', 1], ['.row', 1], ['.lead', 1], ['.head', 1]];
const linesOf = e => { const lh = parseFloat(getComputedStyle(e).lineHeight); return e.offsetHeight && lh > 0 ? Math.round(e.offsetHeight / lh) : 0; };
function clip(C, ok) {
  for (const [sel, least] of CLAMP) for (const e of [...C.body.querySelectorAll(sel)].reverse()) {
    for (let k = linesOf(e) - 1; k >= least && !ok(); k--) { if (k) { e.classList.add('clamp'); e.style.webkitLineClamp = k; } else e.hidden = true; }
    if (ok()) return true;
  }
  return false;
}
// Lay a cell out once for its target rect; the per-frame transform only zooms it.
function layoutCell(C, n, T, fw) {
  const el = C.el, K = PX / fw, W = T.w * K, H = T.h * K;
  Object.assign(C, {K, tw: T.w, th: T.h, lw: W, lh: H});
  el.style.transform = 'none'; el.style.width = W.toFixed(2) + 'px'; el.style.height = H.toFixed(2) + 'px';
  el.classList.toggle('has-chip', !!C.chip && !C.chip.hidden);
  C.body.querySelectorAll('.clamp, [hidden]').forEach(e => { e.classList.remove('clamp'); e.style.webkitLineClamp = ''; e.hidden = false; });
  const metro = C.body.querySelector('.metro');
  const ok = () => {
    if (metro) { metro.classList.remove('stagger'); if (!metroOk(C)) metro.classList.add('stagger'); }
    return (!n.talk || placeTalk(C, 1)) && fits(C);
  };
  el.style.fontSize = PX + 'px';
  C.fit = 1; C.clipped = !ok();
  if (C.clipped) clip(C, ok);
}
function paint(n, alpha, e) {
  let C = cells.get(n.id);
  if (!C || C.n !== n) { if (C) C.el.remove(); C = makeCell(n); cells.set(n.id, C); }
  C.fr = fr;
  const T = vis(n.t || n.c), fw = fontWorld(n);
  const key = T.w.toFixed(2) + 'x' + T.h.toFixed(2) + '@' + fw.toFixed(3) + (fontsReady ? 'f' : '');
  if (C.key !== key) { layoutCell(C, n, T, fw); C.key = key; }
  const v = vis(n.c), k = Math.min(v.w / C.tw, v.h / C.th) * e.s / C.K;
  const X = (v.x - e.x) * e.s + (v.w * e.s - C.lw * k) / 2, Y = (v.y - e.y) * e.s + (v.h * e.s - C.lh * k) / 2;
  const st = C.el.style; C.k = k;
  st.transform = 'translate(' + X.toFixed(2) + 'px,' + Y.toFixed(2) + 'px) scale(' + k.toFixed(5) + ')';
  st.opacity = alpha.toFixed(3);
  st.visibility = alpha < .01 || PX * C.fit * k < 1.5 ? 'hidden' : '';
  C.screen = {x: (v.x - e.x) * e.s, y: (v.y - e.y) * e.s, w: v.w * e.s, h: v.h * e.s};
}
// The sheet header (title, subtitle, dramatization note) rides the same zoom as the cells.
const header = (() => {
  const el = h('div', 'cell sheet-head', null, txtEl), body = h('div', 'in', null, el);
  el.style.setProperty('--b', PX + 'px');
  h('h1', null, DATA.title || '', body); if (DATA.subtitle) h('p', 'sub', DATA.subtitle, body).title = DATA.subtitle;
  const talks = d => (d.cell && d.cell.beat === 'talk') || kidsOf(d).some(talks);
  if (talks(DATA.root)) h('p', 'note', STR.dramatized, body);
  return {el, body, key: ''};
})();
function paintHeader(e) {
  // The header letters at the page's base like every cell at the page fit. The subtitle keeps to one line; a title too
// long for the band overflows and is reported.
  const C = header, R = HEAD_RECT, K = PX / CONFIG.font;
  if (C.key !== String(fontsReady)) {
    C.el.style.transform = 'none'; C.el.style.width = R.w * K + 'px'; C.el.style.height = R.h * K + 'px';
    C.el.style.setProperty('--b', PX + 'px'); C.el.style.fontSize = PX + 'px';
    C.overflow = !roomy(C.body);
    C.key = String(fontsReady);
  }
  C.el.style.transform = 'translate(' + ((R.x - e.x) * e.s).toFixed(2) + 'px,' + ((R.y - e.y) * e.s).toFixed(2) + 'px) scale(' + (e.s / K).toFixed(5) + ')';
}

// ---------- render ----------
function setRect(el, x, y, w, hh) { el.setAttribute('x', x); el.setAttribute('y', y); el.setAttribute('width', Math.max(0, w)); el.setAttribute('height', Math.max(0, hh)); }
function emit(n, a, e, now) {
  let r = rects.get(n.id);
  if (!r) {
    const el = mkEl('g', 'panel');
    el.dataset.id = n.node.id;
    const c = n.node.cell;
    let image = null, paper = null;
    if (c.pic) {
      if (!c.baked) paper = mkEl('rect', 'panel-paper', el);
      image = mkEl('image', 'panel-art', el);
      image.setAttribute('href', DATA.images[c.pic].src);
      image.setAttribute('preserveAspectRatio', 'none');
      image.setAttribute('role', 'img');
      image.setAttribute('aria-label', c.alt || c.head);
    }
    const cls = image ? 'pn panel-outline' : 'pn';
    r = {el, image, paper, frame: mkEl('rect', cls, el), cls};
    rects.set(n.id, r);
  }
  if (r.kp !== !!n.kids) { r.kp = !!n.kids; if (n.kids) gPan.insertBefore(r.el, gPan.firstChild); else gPan.appendChild(r.el); }
  r.fr = fr; const v = vis(n.c); let dx = 0;
  if (shake && shake.id === n.id) { const u = (now - shake.t0) / 300; if (u > 0 && u < 1) dx = Math.sin(u * Math.PI * 5) * (1 - u) * 5 / e.s; }
  setRect(r.frame, v.x + dx, v.y, v.w, v.h);
  const cls = 'pn' + (r.image ? ' panel-outline' : '') + (n.flash ? ' mg' : '');
  if (cls !== r.cls) { r.frame.setAttribute('class', cls); r.cls = cls; }
  r.frame.style.opacity = a.toFixed(3);
  // Clear the overview lettering before the detail lettering comes in.
  const own = n.kids ? 1 - smooth(0, .46, n.open) : 1;
  if (r.image) {
    const c = n.node.cell;
    const left = !c.baked && c.side === 'left' ? v.w * c.letter : 0;
    const top = !c.baked && c.side !== 'left' ? v.h * c.letter : 0;
    setRect(r.image, v.x + dx + left, v.y + top, v.w - left, v.h - top);
    if (r.paper) {
      setRect(r.paper, v.x + dx, v.y, v.w, v.h);
      r.paper.style.opacity = (a * own).toFixed(3);
    }
    r.image.style.opacity = (a * own).toFixed(3);
  }
  if (!n.node.cell.baked) paint(n, a * own, e);
}
function drawN(n, a, e, now) {
  if (!n.kids) { emit(n, a, e, now); return; }
  const owner = !!n.node && !n.isPage, o = owner ? clamp(n.open, 0, 1) : 1;
  if (owner && o < .995) emit(n, a, e, now);
  n.kids.forEach(k => drawN(k, a * smooth(.38, .85, o), e, now));
}
function makeCorner(n, levels) {
  if (levels > 0) {
    const el = h('button', 'panel-corner depth-badge', levels, panelCornersEl);
    el.type = 'button';
    el.title = fmt(UI.moreLevels, {n: levels});
    el.setAttribute('aria-label', n.node.cell.head + ' · ' + el.title);
    el.addEventListener('click', () => commit(n));
    return el;
  }
  if (STATIC || !n.node.cell.details) return null;
  const el = h('a', 'panel-corner source-link', UI.details, panelCornersEl);
  el.href = '#source-dialog';
  el.setAttribute('aria-haspopup', 'dialog');
  el.setAttribute('aria-label', UI.details + ' · ' + n.node.cell.head);
  el.addEventListener('click', event => {
    event.preventDefault();
    showSources(n.node);
  });
  return el;
}
function drawCorner(n, camera) {
  if (n.dying || (n.owner && n.owner.open < .85)) return;
  const v = vis(n.c), x = (v.x + v.w - camera.x) * camera.s, y = (v.y + v.h - camera.y) * camera.s;
  if (v.w * camera.s < 50 || v.h * camera.s < 30 || x < 28 || y < 24 || x > vw || y > vh) return;
  let corner = panelCorners.get(n.id);
  if (!corner) {
    const depth = splitDepth(n.node);
    const levels = depth ? Math.min(depth, MAXD - udepth(pathTo(page, n))) : 0;
    const el = makeCorner(n, levels);
    if (!el) return;
    el.dataset.id = n.node.id;
    corner = {el};
    panelCorners.set(n.id, corner);
  }
  corner.fr = fr;
  corner.el.style.left = (x - 5) + 'px';
  corner.el.style.top = (y - 4) + 'px';
}
function render(now) {
  const e = ec = effCam(), s = e.s;
  svg.setAttribute('viewBox', e.x + ' ' + e.y + ' ' + vw / s + ' ' + vh / s);
  fr++;
  const inF = focus && focus.kids && !focus.dying ? new Set(all(focus)) : null;
  drawN(page, 1, e, now);
  rects.forEach((r, id) => { if (r.fr !== fr) { r.el.remove(); rects.delete(id); } });
  cells.forEach((C, id) => { if (C.fr !== fr) { C.el.remove(); cells.delete(id); } });
  paintHeader(e);
  const ls = liveLeaves(page); leafList = ls;
  if (hov && !ls.includes(hov)) hov = null;
  ls.forEach(n => drawCorner(n, e));
  panelCorners.forEach((corner, id) => { if (corner.fr !== fr) { corner.el.remove(); panelCorners.delete(id); } });
  let d = '', hd = '', pv = null, mh = ''; const gp = 14 / s, ah = 4.5 / s, f = x => x.toFixed(2);
  ls.forEach(n => {
    const v = vis(n.c), cx = v.x + v.w / 2, cy = v.y + v.h / 2;
    if (showPath && pv) {
      const dx = cx - pv.x, dy = cy - pv.y, len = Math.hypot(dx, dy);
      if (len > gp * 2.6) {
        const ux = dx / len, uy = dy / len, ex = cx - ux * gp, ey = cy - uy * gp;
        d += 'M' + f(pv.x + ux * gp) + ' ' + f(pv.y + uy * gp) + 'L' + f(ex - ux * ah) + ' ' + f(ey - uy * ah);
        hd += 'M' + f(ex) + ' ' + f(ey) + 'L' + f(ex - ux * ah * 2 - uy * ah) + ' ' + f(ey - uy * ah * 2 + ux * ah) + 'L' + f(ex - ux * ah * 2 + uy * ah) + ' ' + f(ey - uy * ah * 2 - ux * ah) + 'Z';
      }
    }
    pv = {x: cx, y: cy};
    if (miniDirty) mh += '<rect class="mpn' + (inF && inF.has(n) ? ' on' : '') + '" x="' + f(v.x) + '" y="' + f(v.y) + '" width="' + f(v.w) + '" height="' + f(v.h) + '"/>';
  });
  pathEl.setAttribute('d', d); headEl.setAttribute('d', hd);
  pathEl.style.strokeWidth = headEl.style.strokeWidth = '';
  if (miniDirty || !mvEl) { mini.innerHTML = '<rect class="msheet" x="0" y="0" width="' + PW + '" height="' + PH + '"/>' + mh + '<rect class="mv"/>'; mvEl = mini.querySelector('.mv'); miniDirty = false; }
  setRect(mvEl, e.x, e.y, vw / s, vh / s);
  const si = near(cam.s, sAll, .04) ? 0 : near(cam.s, sBase, .04) ? 1 : near(cam.s, sClose, .04) ? 2 : -1;
  if (si !== stopIdx) { stopIdx = si; [0, 1, 2].forEach(i => $('z' + i).setAttribute('aria-pressed', i === si)); }
}
function tick(now) {
  raf = 0; const dt = clamp((now - last) / 1000, .001, .034); last = now;
  const a = stepLayout(dt); if (a) miniDirty = true;
  const b = stepCam(now, dt), c = stepFx(now, dt);
  render(now);
  if ((a || b) && mouseIn && !g) hoverAt(lastPtr.x, lastPtr.y);
  if (a || b || c) kick();
}
function kick() { if (!raf && !STATIC) raf = requestAnimationFrame(tick); else if (STATIC) settleSoon(); }
let settleQ = false;
function settleSoon() { if (settleQ) return; settleQ = true; queueMicrotask(() => { settleQ = false; settle(); }); }
function settle() { for (let i = 0; i < 60; i++) { const now = performance.now(), a = stepLayout(.034), b = stepCam(now, .034), c = stepFx(now, .034); render(now); if (!(a || b || c)) break; } }

// ---------- actions ----------
function say(t) { msgEl.textContent = t; }
function updDepth() { const d = focus ? udepth(pathTo(page, focus) || []) : 0; [...depthEl.children].forEach((e, i) => e.classList.toggle('on', i < d)); return d; }
function nope(leaf, t) { if (!reduce) shake = {id: leaf.id, t0: performance.now()}; say(t); kick(); }
function describe() { const d = updDepth(); say(focus ? fmt(UI.status, {head: focus.node.cell && focus.node.cell.head || '', d, max: MAXD}) : UI.hint); }
function drill(leaf, quiet) {
  if (leaf.dying) closeFrame(leaf);
  if (leaf.kids) return true;
  const p = plan(leaf);
  if (!p) return false;
  if (p.full) { nope(leaf, fmt(UI.maxDepth, {n: MAXD})); return false; }
  const path = pathTo(page, leaf);
  all(page).forEach(n => { if (n.user && n.kids && !n.dying && !path.includes(n)) markDying(n); });
  openFrame(leaf, 0);
  leaf.user = true; focus = leaf; retarget(); hov = null; hovLock = {x: lastPtr.x, y: lastPtr.y}; describe();
  if (udepth(path) === MAXD) { depthEl.classList.add('full'); setTimeout(() => depthEl.classList.remove('full'), 900); }
  miniDirty = true; if (!quiet) flyTo(camFor(focus, 'in')); kick(); return true;
}
function showSources(node) {
  const {unknown, cards} = node.cell.details;
  $('source-title').textContent = node.cell.head || UI.details;
  const surface = $('source-body');
  surface.replaceChildren();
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
function commit(leaf) {
  if (canOpen(leaf)) drill(leaf);
  else if (leaf.node.goto) jump(leaf.node.goto);
  else flyTo(camFor(focus, 'fit', leaf));
}
function collapse() {
  if (!focus) { say(UI.atTop); return; }
  const f = focus; markDying(f);
  focus = (pathTo(page, f) || []).slice(0, -1).reverse().find(n => n.user && n.kids && !n.dying) || null;
  retarget(); const d = updDepth();
  say(focus ? fmt(UI.stepOut, {d, max: MAXD}) : UI.backToPage);
  miniDirty = true; flyTo(camFor(focus, 'out')); kick();
}
// Open every cell on the way to a node (and the node itself when it has children), then bring it into view.
function openPath(id) {
  const dp = findPath(DATA.root, id);
  if (!dp) { reportError('no node with id ' + id); say(fmt(UI.notFound, {id})); return false; }
  let n = page;
  for (let i = 1; i < dp.length; i++) {
    if ((!n.kids || n.dying) && !drill(n, true)) break;
    const next = n.leaves.find(l => l.node === dp[i]); if (!next) break; n = next;
  }
  if (canOpen(n) && (!n.kids || n.dying)) drill(n, true);
  const path = pathTo(page, n);
  all(page).forEach(k => { if (k.user && k.kids && !k.dying && !path.includes(k)) markDying(k); });
  focus = path.slice().reverse().find(k => k.user && k.kids && !k.dying) || null;
  retarget(); describe(); miniDirty = true;
  flyTo(n === focus ? camFor(focus, 'fit') : camFor(focus, 'fit', n)); kick();
  return n.node.id === id;
}
function jump(id) { if (openPath(id)) { const d = findPath(DATA.root, id); const c = d[d.length - 1].cell || {}; say(fmt(UI.jumped, {head: c.head || c.text || id})); } }
function reset() { all(page).forEach(n => { if (n.user && n.kids && !n.dying) markDying(n); }); focus = null; retarget(); describe(); miniDirty = true; flyTo({...frameCam}); kick(); }
function togglePath() { showPath = !showPath; $('path').setAttribute('aria-pressed', showPath); kick(); }
function fullscreen() {
  const d = document, fail = () => say(UI.fullscreenBlocked);
  try { if (d.fullscreenElement) { d.exitFullscreen(); return; } const r = d.documentElement.requestFullscreen ? d.documentElement.requestFullscreen() : null; if (!r) fail(); else if (r.catch) r.catch(fail); } catch (_) { fail(); }
}

// ---------- viewport ----------
function layout() {
  const c = cam ? centerOf(cam) : null, ob = sBase, os = cam ? cam.s : 0;
  vw = innerWidth; vh = innerHeight; svg.style.width = vw + 'px'; svg.style.height = vh + 'px';
  const hb = hud.getBoundingClientRect(), hasMini = vw > CONFIG.miniBreak;
  mini.style.display = hasMini ? '' : 'none';
  INS = {l: 20, r: hasMini ? 164 : 20, t: vw > 760 ? 46 : 14, b: hb.height + 70};
  msgEl.style.bottom = (hb.height + 26) + 'px';
  if (STATIC) { // headless capture can resize the window after layout; pin bottom-anchored chrome to this layout
    hud.style.bottom = 'auto'; hud.style.top = (vh - 18 - hb.height) + 'px';
    msgEl.style.bottom = 'auto'; msgEl.style.top = (vh - hb.height - 26 - 36) + 'px';
    mini.style.bottom = 'auto'; mini.style.top = (vh - 18 - mini.getBoundingClientRect().height) + 'px';
  }
  const {aw, ah} = avail();
  sBase = Math.min(aw / (PW * 1.02), ah / (PH * 1.02)); sAll = sBase * .8; sClose = sBase * CONFIG.closeZoom;
  frameCam = fromCenter(PW / 2, PH / 2, sBase);
  stopCam(); retarget();
  if (c) { const s = clamp(os * sBase / ob, sAll, sClose); cam = near(s, sBase) ? {...frameCam} : clampCam(fromCenter(c[0], c[1], s)); }
  else cam = {...frameCam};
  miniDirty = true; kick();
}
function init() {
  page = {id: uid++, isPage: true, node: DATA.root};
  if (canOpen(page)) openFrame(page, 1);
  focus = null; hov = null;
  layout(); describe();
}

// ---------- input ----------
function hoverAt(x, y) {
  if (g) return;
  if (hovLock) { if (Math.hypot(x - hovLock.x, y - hovLock.y) < 5) return; hovLock = null; }
  const n = leafAt(x, y), act = !!n;
  svg.style.cursor = n ? (act ? 'pointer' : 'default') : '';
  const hv = act ? n : null;
  if (hv !== hov) { hov = hv; kick(); }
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
  g = {type: 'press', leaf: leafAt(e.clientX, e.clientY), sx: e.clientX, sy: e.clientY, t: performance.now(), vx: 0, vy: 0};
  hovLock = null; kick();
});
svg.addEventListener('pointermove', e => {
  const p = ptrs.get(e.pointerId);
  if (!p) { if (e.pointerType === 'mouse') { mouseIn = true; lastPtr = {x: e.clientX, y: e.clientY}; hoverAt(e.clientX, e.clientY); if (hov) kick(); } return; }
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
    if (gg.leaf) commit(gg.leaf);
    else { const now = performance.now(); if (now - deskAt < 350) { goStop(1); deskAt = 0; } else deskAt = now; }
    if (!fly) release(0, 0, e.clientX, e.clientY);
  } else if (t === 'pan') { const st = performance.now() - gg.t > 90; release(st ? 0 : gg.vx, st ? 0 : gg.vy, e.clientX, e.clientY); }
  else if (!fly) release(0, 0, e.clientX, e.clientY);
  if (e.pointerType === 'mouse' && t !== 'press') hoverAt(e.clientX, e.clientY);
  kick();
}
svg.addEventListener('pointerup', endPtr); svg.addEventListener('pointercancel', endPtr);
svg.addEventListener('pointerleave', e => { if (e.pointerType === 'mouse') { mouseIn = false; if (!g) { hov = null; kick(); } } });
function wheelEnd() { const w = wg; wg = null; if (!w) return; release(0, 0, lastPtr.x, lastPtr.y, w.zoom ? null : [w.tx, w.ty]); }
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
document.addEventListener('fullscreenchange', () => { $('fs').firstChild.textContent = document.fullscreenElement ? UI.windowed : UI.fullscreen; });
addEventListener('keydown', e => {
  if ($('source-dialog').open || e.metaKey || e.ctrlKey || e.altKey) return; const k = e.key.toLowerCase();
  if (k === 'escape' || k === 'backspace') { e.preventDefault(); collapse(); }
  else if (k === ' ' || k === 'enter') { if (document.activeElement && /^(BUTTON|A)$/.test(document.activeElement.tagName)) return; if (hov && !g) { e.preventDefault(); commit(hov); } }
  else if (k === 'p') togglePath(); else if (k === 'f') fullscreen();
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
  txtEl.querySelectorAll('.cell *').forEach(x => {
    if (![...x.childNodes].some(t => t.nodeType === 3 && t.textContent.trim()) || x.closest('[hidden]')) return;
    if (getComputedStyle(x.closest('.cell')).visibility === 'hidden') return;
    seen.add(getComputedStyle(x).fontFamily.split(',')[0].trim().replace(/^["']|["']$/g, ''));
  });
  return [...seen].sort();
}
function state() {
  const leaves = leafList.map(n => {
    const C = cells.get(n.id), frame = rects.get(n.id)?.frame;
    let R = C && C.screen;
    if (!R && frame) {
      const {x, y, width, height} = frame.getBoundingClientRect();
      R = {x, y, w: width, h: height};
    }
    const over = [], sizes = {};
    let least = Infinity;
    const out = (b, r) => b.left < r.left - 1 || b.top < r.top - 1 || b.right > r.right + 1 || b.bottom > r.bottom + 1;
    // every lettering box stays inside its cell, and inside its band or card when it has one
    if (C && R) C.el.querySelectorAll('.in *').forEach(x => {
      if (!x.textContent.trim() || x.closest('[hidden]')) return;
      const b = x.getBoundingClientRect(); if (!b.width && !b.height) return;
      const box = x.parentNode.closest('.band') || (x.classList.contains('say') ? C.band : null);
      if (out(b, {left: R.x, top: R.y, right: R.x + R.w, bottom: R.y + R.h}) || (box && out(b, box.getBoundingClientRect()))) over.push(x.tagName.toLowerCase() + '.' + x.className);
    });
    if (C) for (const [role, sel] of Object.entries(ROLES)) C.el.querySelectorAll(sel).forEach(x => {
      if (!x.textContent.trim() || x.closest('[hidden]')) return;
      const px = parseFloat(getComputedStyle(x).fontSize); least = Math.min(least, px / PX);
      (sizes[role] = sizes[role] || []).push(+(px * C.k).toFixed(2));
    });
    const tails = C && n.talk ? [...C.el.querySelectorAll('.tails path')].map(p => p.getAttribute('d')) : [];
    const capEl = C && n.talk && C.band ? C.band.querySelector('.cap:not([hidden])') : null;   // [caption bottom, first line top]
    const cap = capEl ? [capEl.getBoundingClientRect().bottom, Math.min(...n.talk.say.map(e => e.getBoundingClientRect().top))] : null;
    return {id: n.node.id, kind: n.node.kind, box: n.node.box, parent: n.owner && n.owner.node ? n.owner.node.id : null, rect: R, overflow: over,
      clipped: !!(C && C.clipped), fit: C && C.fit, base: C ? +(PX * C.k).toFixed(2) : 0, sizes, least: isFinite(least) ? +least.toFixed(3) : null,
      times: C ? [...C.el.querySelectorAll('.metro .time')].map(e => e.textContent) : [], tails, cap,
      visible: !!R && R.x < vw && R.y < vh && R.x + R.w > 0 && R.y + R.h > 0};
  });
  const hb = header.el.getBoundingClientRect();
  return {focus: focus ? focus.node.id : null, leaves, errors: errors.slice(), cam: {...cam}, stops: {sAll, sBase, sClose}, stop: stopIdx,
    header: {overflow: !!header.overflow, rect: {x: hb.x, y: hb.y, w: hb.width, h: hb.height},
      sizes: Object.fromEntries([['sheet', 'h1'], ['label', '.sub, .note']].map(([role, sel]) => [role,
        [...header.el.querySelectorAll(sel)].map(x => +(parseFloat(getComputedStyle(x).fontSize) * hb.width / header.el.offsetWidth).toFixed(2))]))},
    fonts: fontsUsed(), bodyRoles: BODY_ROLES, lettering: DATA.lettering,
    showPath, pathD: pathEl.getAttribute('d') || '', msg: msgEl.textContent, fontsReady, fullscreen: !!document.fullscreenElement,
    viewport: {w: vw, h: vh}};
}
window.ComicReader = {state, openPath, collapse, settle};

let fontsReady = false;
init();
const target = decodeURIComponent((location.hash.match(/#open=(.+)$/) || [])[1] || '');
if (target) openPath(target);
document.fonts.ready.then(() => {
  fontsReady = true;
  kick();
  if (STATIC) {
    settle();
    const pictures = [...svg.querySelectorAll('image')].map(node => {
      const image = new Image();
      image.src = node.getAttribute('href');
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

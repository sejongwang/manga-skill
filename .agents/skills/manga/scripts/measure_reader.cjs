#!/usr/bin/env node
// Load a built reader in a headless Chromium and print the reader's own state() for each view, as JSON.
// stdin: {"browser": "<executable>", "url": "<reader url>", "viewports": [[w, h], ...], "opens": true,
//         "screenshots": "<folder or empty>", "narrow": 480, "settleMs": 2500}
// The reader is loaded with ?static=1, which writes #reader-state once fonts and pictures are ready.
// At EVERY viewport, "opens" walks the whole comic the way a reader does: it clicks each cut of the opened cut
// that has children with real mouse events at the centre of the cut's drawn rectangle, records the cut that
// splits open in place (with its box on the page, its own children and how many siblings stay around it as
// dimmed context), walks into it the same way down to the deepest level, then presses Escape and records whether
// the reader came back to the parent with the cut's face restored.
// At a narrow viewport (width <= "narrow") it also opens every cut of every opened cut in focused reading.
// Talks to the browser over the DevTools protocol with Node's built-in WebSocket (Node 22 or later).
'use strict';
const {spawn} = require('child_process');
const fs = require('fs');
const os = require('os');
const path = require('path');

const TIMEOUT = 60000;          // one step: the browser port, one DevTools reply, one reader load
const SETTLE = 2500;            // one click or key: the reader must reach the expected page within this (job.settleMs)
const DEADLINE = 540000;        // the whole run; the caller waits 600 s
const sleep = ms => new Promise(r => setTimeout(r, ms));

async function readStdin() {
  let text = '';
  for await (const chunk of process.stdin) text += chunk;
  return JSON.parse(text);
}

async function launch(browser) {
  const profile = fs.mkdtempSync(path.join(os.tmpdir(), 'manga-reader-'));
  const child = spawn(browser, ['--headless', '--disable-gpu', '--hide-scrollbars', '--no-first-run',
    '--no-default-browser-check', '--remote-debugging-port=0', `--user-data-dir=${profile}`, 'about:blank'],
    {stdio: ['ignore', 'ignore', 'pipe']});
  let stderr = '';
  child.stderr.on('data', d => { stderr += d; });
  const portFile = path.join(profile, 'DevToolsActivePort'), start = Date.now();
  // The browser writes the file while we poll; on Windows a read can meet it locked or half written.
  const ports = () => { try { const lines = fs.readFileSync(portFile, 'utf8').split('\n'); return lines.length > 1 && lines[1].trim() ? lines : null; } catch (_) { return null; } };
  let lines;
  while (!(lines = ports())) {
    if (child.exitCode !== null) throw new Error(`the browser exited: ${stderr.trim().split('\n').pop() || child.exitCode}`);
    if (Date.now() - start > TIMEOUT) throw new Error('the browser did not open a DevTools port');
    await sleep(50);
  }
  const [port, wsPath] = lines;
  return {child, profile, endpoint: `ws://127.0.0.1:${port.trim()}${wsPath.trim()}`};
}

function connect(endpoint) {
  const ws = new WebSocket(endpoint), pending = new Map();
  let id = 0;
  ws.onmessage = event => {
    const msg = JSON.parse(event.data);
    if (msg.id && pending.has(msg.id)) {
      const {resolve, reject} = pending.get(msg.id); pending.delete(msg.id);
      if (msg.error) reject(new Error(msg.error.message)); else resolve(msg.result);
    }
  };
  const send = (method, params = {}, sessionId) => new Promise((resolve, reject) => {
    const n = ++id, timer = setTimeout(() => { pending.delete(n); reject(new Error(`no DevTools reply to ${method}`)); }, TIMEOUT);
    pending.set(n, {resolve: v => { clearTimeout(timer); resolve(v); }, reject: e => { clearTimeout(timer); reject(e); }});
    ws.send(JSON.stringify({id: n, method, params, ...(sessionId ? {sessionId} : {})}));
  });
  // A closed connection (the browser died) fails every outstanding request at once.
  ws.onclose = () => { for (const {reject} of pending.values()) reject(new Error('the DevTools connection closed')); pending.clear(); };
  return new Promise((resolve, reject) => { ws.onopen = () => resolve({ws, send}); ws.onerror = () => reject(new Error('DevTools connection failed')); });
}

// Where a real click lands on a cut: the centre of its drawn rectangle, or, when a control (a scene row,
// a corner badge) covers the centre, the nearest point inside the rectangle that hits the stage itself.
const CLICK_POINT = `(id => {
  const sel = '#stage .panel[data-id="' + CSS.escape(id) + '"] .pn';
  const el = document.querySelector(sel); if (!el) return null;
  const r = el.getBoundingClientRect(), W = innerWidth, H = innerHeight;
  const L = Math.max(r.left, 0), T = Math.max(r.top, 0), R = Math.min(r.right, W), B = Math.min(r.bottom, H);
  if (R - L < 2 || B - T < 2) return null;
  const stage = document.getElementById('stage');
  const hits = (x, y) => { const e = document.elementFromPoint(x, y); return e === stage || (e && stage.contains(e)); };
  const cx = (L + R) / 2, cy = (T + B) / 2;
  if (hits(cx, cy)) return {x: cx, y: cy, centre: true, rect: {x: r.left, y: r.top, w: r.width, h: r.height}};
  for (const f of [.3, .7, .15, .85]) for (const g of [.5, .3, .7, .15, .85]) {
    const x = L + (R - L) * g, y = T + (B - T) * f;
    if (hits(x, y)) return {x, y, centre: false, rect: {x: r.left, y: r.top, w: r.width, h: r.height}};
  }
  return null;
})`;

async function main() {
  const job = await readStdin();
  const narrowAt = job.narrow || 480, settle = job.settleMs || SETTLE;
  const {child, profile, endpoint} = await launch(job.browser);
  // Stop the browser on every way out, including a deadline, so no headless process or profile is left behind.
  const cleanup = () => { try { child.kill(); } catch (_) {} try { fs.rmSync(profile, {recursive: true, force: true}); } catch (_) {} };
  const deadline = setTimeout(() => { process.stderr.write('measuring the reader took too long\n'); cleanup(); process.exit(1); }, DEADLINE);
  process.on('SIGTERM', () => { cleanup(); process.exit(1); });
  try {
    const {ws, send} = await connect(endpoint);
    const {targetId} = await send('Target.createTarget', {url: 'about:blank'});
    const {sessionId} = await send('Target.attachToTarget', {targetId, flatten: true});
    await send('Page.enable', {}, sessionId);
    const base = job.url + (job.url.includes('?') ? '&' : '?') + 'static=1';
    const shot = async name => {
      if (!job.screenshots) return;
      const {data} = await send('Page.captureScreenshot', {format: 'png'}, sessionId);
      fs.writeFileSync(path.join(job.screenshots, name.replace(/[^\w.-]+/g, '_') + '.png'), Buffer.from(data, 'base64'));
    };
    const evaluate = async (expression, awaitPromise = false) => {
      const {result, exceptionDetails} = await send('Runtime.evaluate', {expression, returnByValue: true, awaitPromise}, sessionId);
      if (exceptionDetails) throw new Error(`reader script failed: ${exceptionDetails.exception && exceptionDetails.exception.description || exceptionDetails.text}`);
      return result.value;
    };
    // The reader's state once its pictures are decoded.
    const readerState = () => evaluate(`Promise.all([...document.querySelectorAll('#stage image, #focus img')].map(n => { const i = new Image(); i.src = n.getAttribute('href') || n.getAttribute('src'); return i.decode().catch(() => {}); })).then(() => { ComicReader.settle(); return ComicReader.state(); })`, true);
    const manga = () => evaluate('window.__MANGA_STATE__ ? __MANGA_STATE__() : null');
    // Polls until test(state) holds and nothing animates; returns the last state either way.
    const waitFor = async test => {
      const start = Date.now(); let s = null;
      while (Date.now() - start < settle) { s = await manga(); if (s && !s.animating && test(s)) return {ok: true, s}; await sleep(40); }
      return {ok: false, s};
    };
    const click = async (x, y) => {
      await send('Input.dispatchMouseEvent', {type: 'mouseMoved', x, y}, sessionId);
      await send('Input.dispatchMouseEvent', {type: 'mousePressed', x, y, button: 'left', buttons: 1, clickCount: 1}, sessionId);
      await send('Input.dispatchMouseEvent', {type: 'mouseReleased', x, y, button: 'left', buttons: 0, clickCount: 1}, sessionId);
    };
    const escape = async () => {
      for (const type of ['keyDown', 'keyUp']) await send('Input.dispatchKeyEvent', {type, key: 'Escape', code: 'Escape', windowsVirtualKeyCode: 27, nativeVirtualKeyCode: 27}, sessionId);
    };
    const load = async ([width, height]) => {
      await send('Emulation.setDeviceMetricsOverride', {width, height, deviceScaleFactor: 1, mobile: false}, sessionId);
      await send('Page.navigate', {url: 'about:blank'}, sessionId);
      await send('Page.navigate', {url: base}, sessionId);
      const start = Date.now();
      for (;;) {
        const text = await evaluate("(document.getElementById('reader-state') || {}).textContent || ''");
        if (text) return JSON.parse(text);
        if (Date.now() - start > TIMEOUT) throw new Error(`the reader did not report its state: ${base}`);
        await sleep(100);
      }
    };

    const views = [];
    for (const vp of job.viewports) {
      const [w, h] = vp, tag = `${w}x${h}`, narrow = w <= narrowAt;
      const fit = await load(vp);
      views.push({viewport: vp, open: null, via: 'fit', state: fit, manga: await manga()});
      await shot(`fit-${tag}`);
      if (!job.opens) continue;
      const openable = await evaluate("(() => { const out = []; const walk = d => { const kids = (d.bands || []).flat(); if (kids.length) { out.push(d.id); kids.forEach(walk); } }; walk(window.COMIC_DATA.root); return out.slice(1); })()");
      // each node's own children, in reading order, from the reader's data
      const kidsById = await evaluate("(() => { const out = {}; const walk = d => { const kids = (d.bands || []).flat(); out[d.id] = kids.map(k => k.id); kids.forEach(walk); }; walk(window.COMIC_DATA.root); return out; })()");
      const activeLeaves = async () => (await evaluate('ComicReader.state().leaves')).filter(l => l.active);
      const opened = new Set();
      // Focused reading of every cut on the page now shown: a real tap for a cut that only reads, the reader's
      // own focus for a cut whose tap opens a page or jumps elsewhere.
      const focusAll = async pageId => {
        const cuts = (await activeLeaves()).map(l => ({id: l.id, opens: l.opens, kind: l.kind}));
        for (const cut of cuts) {
          const goes = await evaluate(`!!(function f(d){ if (d.id === ${JSON.stringify(cut.id)}) return d.goto; for (const k of (d.bands||[]).flat()) { const g = f(k); if (g !== undefined) return g; } })(window.COMIC_DATA.root)`);
          let via = 'api', point = null;
          if (!cut.opens && !goes) point = await evaluate(`${CLICK_POINT}(${JSON.stringify(cut.id)})`);
          if (point) { via = 'tap'; await click(point.x, point.y); } else await evaluate(`ComicReader.focusCut(${JSON.stringify(cut.id)})`);
          const got = await waitFor(s => s.focusedCutId === cut.id);
          const state = await readerState();
          views.push({viewport: vp, open: pageId, via: 'focus', focus: cut.id, focusVia: via, focusOpened: got.ok, state, manga: got.s});
          await shot(`focus-${tag}-${cut.id}`);
          await escape();
          const back = await waitFor(s => !s.focusedCutId && s.activePageId === pageId);
          views[views.length - 1].focusClosed = back.ok;
          if (!back.ok) await evaluate(`ComicReader.closeFocus(); ComicReader.openPath(${JSON.stringify(pageId)})`);
        }
      };
      const walk = async (pageId, depth) => {
        if (narrow) await focusAll(pageId);
        const cuts = (await activeLeaves()).filter(l => l.opens);
        for (const {id, box} of cuts) {
          const point = await evaluate(`${CLICK_POINT}(${JSON.stringify(id)})`);
          const view = {viewport: vp, open: id, via: 'click', parent: pageId, depth: depth + 1, point, box,
                        kids: kidsById[id] || [], siblings: (kidsById[pageId] || []).length - 1};
          if (point) {
            await click(point.x, point.y);
            const got = await waitFor(s => s.activePageId === id);
            view.clickOpened = got.ok;
          } else view.clickOpened = false;
          view.state = await readerState();
          view.manga = await manga();
          // the reading path with the cut open: one arrow from each cut on the page to the next, in Z order
          view.path = await evaluate(`(() => { ComicReader.togglePath(); ComicReader.settle(); const s = ComicReader.state(); ComicReader.togglePath(); ComicReader.settle(); return {segments: (s.pathD.match(/M/g) || []).length, leaves: s.manga.allLiveLeafIds}; })()`);
          views.push(view);
          await shot(`open-${tag}-${id}`);
          if (!view.clickOpened) {
            // the click did not open it: reach the page another way so the walk can go on
            await evaluate(`ComicReader.openPath(${JSON.stringify(id)})`);
          }
          opened.add(id);
          await walk(id, depth + 1);
          await escape();
          const back = await waitFor(s => s.activePageId === pageId);
          view.escapeOk = back.ok;
          view.escapeTo = back.s && back.s.activePageId;
          // the closed cut wears its own face again, among its parent's cuts
          view.faceRestored = !!back.s && back.s.visibleCutIds.includes(id) && !back.s.allLiveLeafIds.some(x => (kidsById[id] || []).includes(x));
          if (!back.ok) await evaluate(`ComicReader.openPath(${JSON.stringify(pageId)})`);
        }
      };
      const root = await evaluate('window.COMIC_DATA.root.id');
      await walk(root, 0);
      views.push({viewport: vp, open: null, via: 'coverage', openable, opened: [...opened]});
    }
    process.stdout.write(JSON.stringify(views));
    ws.close();
  } finally {
    clearTimeout(deadline);
    child.kill();
    for (let i = 0; i < 20; i++) { try { fs.rmSync(profile, {recursive: true, force: true}); break; } catch (_) { await sleep(100); } }
  }
}

main().catch(err => { process.stderr.write(String(err && err.message || err) + '\n'); process.exit(1); });

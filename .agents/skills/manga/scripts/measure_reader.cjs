#!/usr/bin/env node
// Load a built reader in a headless Chromium and print the reader's own state() for each view, as JSON.
// stdin: {"browser": "<executable>", "url": "<reader url>", "viewports": [[w, h], ...], "opens": true,
//         "screenshots": "<folder or empty>"}
// The reader is loaded with ?static=1, which writes #reader-state once fonts and pictures are ready.
// "opens" also loads every cut that has children opened (#open=<id>) at the first viewport.
// Talks to the browser over the DevTools protocol with Node's built-in WebSocket (Node 22 or later).
'use strict';
const {spawn} = require('child_process');
const fs = require('fs');
const os = require('os');
const path = require('path');

const TIMEOUT = 60000;          // one step: the browser port, one DevTools reply, one reader load
const DEADLINE = 480000;        // the whole run; the caller waits 600 s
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

async function view(send, session, url, [width, height], shot) {
  await send('Emulation.setDeviceMetricsOverride', {width, height, deviceScaleFactor: 1, mobile: false}, session);
  await send('Page.navigate', {url: 'about:blank'}, session);
  await send('Page.navigate', {url}, session);
  const start = Date.now();
  for (;;) {
    const {result} = await send('Runtime.evaluate', {expression: "(document.getElementById('reader-state') || {}).textContent || ''", returnByValue: true}, session);
    if (result.value) {
      const state = JSON.parse(result.value);
      if (shot) {
        const {data} = await send('Page.captureScreenshot', {format: 'png'}, session);
        fs.writeFileSync(shot, Buffer.from(data, 'base64'));
      }
      return state;
    }
    if (Date.now() - start > TIMEOUT) throw new Error(`the reader did not report its state: ${url}`);
    await sleep(100);
  }
}

async function main() {
  const job = await readStdin();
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
    const shot = name => job.screenshots ? path.join(job.screenshots, name + '.png') : null;
    const views = [];
    for (const vp of job.viewports) views.push({viewport: vp, open: null, state: await view(send, sessionId, base, vp, shot(`fit-${vp[0]}x${vp[1]}`))});
    if (job.opens) {
      const {result} = await send('Runtime.evaluate', {returnByValue: true, expression:
        "(() => { const out = []; const walk = d => { const kids = (d.bands || []).flat(); if (kids.length) { out.push(d.id); kids.forEach(walk); } }; walk(window.COMIC_DATA.root); return out.slice(1); })()"}, sessionId);
      for (const id of result.value) {
        const vp = job.viewports[0];
        views.push({viewport: vp, open: id, state: await view(send, sessionId, base + '#open=' + encodeURIComponent(id), vp, shot('open-' + id.replace(/[^\w-]+/g, '_')))});
      }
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

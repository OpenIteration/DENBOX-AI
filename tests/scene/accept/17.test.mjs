// The magnifier: it names the dot under the pointer, its place, its colour and the stage the colour comes from. It must stay right after
// zooming, on sharper screens and in a saved picture.
// Run: node --test tests/scene/accept/17.test.mjs
// The board is made here: 8 x 8 squares, each with a colour of its own, so a shifted, mirrored or scaled answer cannot pass.
// Every square is a flat piece that glows in its own colour, so neither light nor texture filtering has a say.
// What a pixel must be follows from a pinhole camera in front of a flat board, worked out here, or from a photograph of the screen.
// Headless Chrome with a throwaway profile, a server on 127.0.0.1 only; it ends only the browser it started. Nothing is ever skipped.
import { test, before, after } from 'node:test'; import assert from 'node:assert/strict';
import { spawn } from 'node:child_process'; import { createServer } from 'node:http'; import { mkdtemp, readFile, rm } from 'node:fs/promises'; import { existsSync } from 'node:fs';
import { tmpdir } from 'node:os'; import { join, resolve, extname } from 'node:path'; import { inflateSync } from 'node:zlib';
const root = resolve(import.meta.dirname, '../../..'), EXE = process.env.CHROME || '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', wait = (ms) => new Promise((f) => setTimeout(f, ms));

// ---- The board and the arithmetic
const N = 8, FOV = 40, D = 4, SIDE = 2 * D * Math.tan(FOV / 2 * Math.PI / 180); // from D metres away the board is exactly as high as the picture
const square = (i, j) => [...((i + j) % 2 ? [40, 80] : [230, 200]), 60 + (j * N + i) * 3]; // blue is the number of the square
const linear = (v) => { v /= 255; return v <= .04045 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4; };
/** The square at the middle of pixel (x, y) of a w x h picture, 'out' beside the board, null when an edge is within `slack` pixels. */
function squareAt(x, y, w, h, zoom = 1, slack = .02) {
  const s = h * zoom, at = [x + .5 - (w - s) / 2, y + .5 - (h - s) / 2].map((v) => v / s * N), far = slack / s * N;
  if (at.some((v) => v > -far && v < N + far && Math.abs(v - Math.round(v)) < far)) return null;
  return at.some((v) => v < 0 || v > N) ? 'out' : at.map(Math.floor);
}
const wanted = (c) => c === 'out' ? [0, 0, 0] : square(...c);
/** How many pixels of a whole picture are not what the arithmetic says. */
function judge(pic, zoom, slack, tolerance = 1) {
  let wrong = 0, seen = 0, first = ''; const kinds = new Set();
  for (let y = 0; y < pic.h; y++) for (let x = 0; x < pic.w; x++) { const c = squareAt(x, y, pic.w, pic.h, zoom, slack); if (!c) continue; seen++; kinds.add(String(c)); const want = wanted(c), i = (y * pic.w + x) * 4; if (want.some((v, k) => Math.abs(v - pic.data[i + k] * 255 / (pic.max || 255)) > tolerance) || Math.abs(255 - pic.data[i + 3] * 255 / (pic.max || 255)) > tolerance) { wrong++; first ||= `(${x}, ${y}) is ${[...pic.data.slice(i, i + 4)]}, must be ${want}, opaque`; } }
  return { wrong, seen, first, squares: [...kinds].filter((k) => k !== 'out').length };
}

// ---- The pages
const HTML = (script) => `<!doctype html><html lang=en><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><title>Acceptance 17</title><link rel=stylesheet href=/scene/scene.css><link rel=stylesheet href=/page.css><div id=root></div><script type=module src=${script}></script></html>`;
const CSS = 'html,body{margin:0;height:100%}body{--bg:#fbf8f1;--side:#f0eadd;--card:#fff;--text:#1e2126;--muted:#5b5f67;--line:#1e212617;--accent:#ffc53d;--on-accent:#1b1d21;--focus:#00798f;--ok:#1d6b45;--wait:#7a5200;--problem:#a92b26;--accent-edge:#8a5f00;color-scheme:light}#root{height:100vh}#root:empty{display:none}';
const COMMON = `
const T = window.T = { errors: [] }; addEventListener('error', (e) => T.errors.push(String(e.message))); addEventListener('unhandledrejection', (e) => T.errors.push(String(e.reason?.stack || e.reason)));
const need = async (n, ...names) => { let m; try { m = await import('/scene/' + n + '.mjs'); } catch (e) { throw new Error('scene/' + n + '.mjs is missing or cannot be used: ' + e.message); } for (const k of names) if (m[k] === undefined) throw new Error('scene/' + n + '.mjs has no ' + k); return m; };
T.b64 = (a) => { const u = new Uint8Array(a.buffer, a.byteOffset, a.byteLength); let s = ''; for (let i = 0; i < u.length; i += 32768) s += String.fromCharCode(...u.subarray(i, i + 32768)); return btoa(s); };
const N = ${N}, square = ${square}, SIDE = ${SIDE}, D = ${D}, FOV = ${FOV};`;
const ENGINE = COMMON + `
try {
  const { createRenderer } = await need('gl', 'createRenderer'), { encodePNG } = await need('codec', 'encodePNG'), c = SIDE / N, pos = [], nor = [], uv = [], idx = [], groups = [], glow = (alpha) => Object.fromEntries(groups.map((g, k) => [g.mat, { color: square(k % N, Math.floor(k / N)).map((v) => v / 255), emit: 1, rough: 1, metal: 0, alpha, ...(alpha < 1 ? { ior: 1 } : {}) }]));
  for (let j = 0; j < N; j++) for (let i = 0; i < N; i++) { const k = pos.length / 3; for (const [a, b] of [[0, 1], [1, 1], [1, 0], [0, 0]]) { pos.push((i + a - N / 2) * c, (N / 2 - j - b) * c, 0); nor.push(0, 0, 1); uv.push(a, 1 - b); } groups.push({ start: idx.length, count: 6, mat: 's' + (j * N + i) }); idx.push(k, k + 1, k + 2, k, k + 2, k + 3); }
  const sheet = { pos: new Float32Array(pos), nor: new Float32Array(nor), uv: new Float32Array(uv), idx: new Uint32Array(idx), groups };
  const canvas = document.createElement('canvas'); document.body.append(canvas); const R = createRenderer(canvas, {}); if (!R) throw new Error('createRenderer gave nothing: no WebGL2 in this Chrome'); if (typeof R.readPixel !== 'function') throw new Error('the renderer has no readPixel');
  // Only its own light, so that the colour of a square is the colour in the picture
  const O = { mode: 'solid', aa: 'off', skybox: false, shadows: false, effects: false, tone: false, dither: false, background: [0, 0, 0, 1] };
  T.show = ({ w, h, dpr = 1, zoom = 1, options = {}, alpha = 1 }) => { canvas.style.cssText = 'width:' + w + 'px;height:' + h + 'px'; R.resize(w, h, dpr);
    R.setScene([{ id: 'board', mesh: sheet, mat: 's0', matrix: [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1] }], glow(alpha), {}, { intensity: 0, lights: [] }); T.o = { ...O, ...options }; T.cam = { eye: [0, 0, D / zoom], target: [0, 0, 0], up: [0, 1, 0], fov: FOV }; if (R.render(T.cam, T.o) === false) throw new Error('nothing was drawn'); return { w: canvas.width, h: canvas.height }; };
  const plain = (q) => q && { x: q.x, y: q.y, rgba: q.rgba && [...q.rgba], linear: q.linear && [...q.linear], stage: q.stage || null, block: q.block ? { size: q.block.size, data: T.b64(q.block.data) } : null };
  T.read = (places, radius) => places.map(([x, y]) => { try { return plain(R.readPixel(x, y, radius ? { radius } : undefined)); } catch (e) { return { threw: e.message }; } });
  T.canvas = () => { R.render(T.cam, T.o); const k = document.createElement('canvas'); k.width = canvas.width; k.height = canvas.height; const g = k.getContext('2d', { willReadFrequently: true }); g.drawImage(canvas, 0, 0); return { w: k.width, h: k.height, data: T.b64(g.getImageData(0, 0, k.width, k.height).data) }; };
  T.png = async (o) => { const c = R.capture(o); if (!c) throw new Error('capture gave nothing'); return { depth: c.depth, png: T.b64(await encodePNG(c.data, c.width, c.height, { depth: c.depth })) }; };
  T.two = () => { const o = { ...T.o, rect: [0, 0, .5, 1] }; R.render(T.cam, o); R.render({ ...T.cam, eye: [0, 0, D / 2] }, { ...T.o, rect: [.5, 0, .5, 1], keep: true }); };
  T.lose = async () => { const x = canvas.getContext('webgl2').getExtension('WEBGL_lose_context'), on = (n) => new Promise((f, g) => { canvas.addEventListener(n, f, { once: true }); setTimeout(() => g(new Error('no ' + n)), 10000); }); let e = on('webglcontextlost'); x.loseContext(); await e; await new Promise((f) => setTimeout(f, 50)); const away = T.read([[50, 50]])[0]; e = on('webglcontextrestored'); x.restoreContext(); await e; await new Promise((f) => setTimeout(f, 100)); R.render(T.cam, T.o); return { away, back: T.read([[50, 50]])[0] }; };
} catch (e) { T.fatal = e.message; }
T.ready = true;`;
const DESK = COMMON + `
try {
  const { openScene } = await need('ui', 'openScene'), { apply, emptyScene } = await need('model', 'apply', 'emptyScene');
  T.start = async ({ board = true, mirror = false, quality, flat = false } = {}) => {
    if (flat) { const own = HTMLCanvasElement.prototype.getContext; HTMLCanvasElement.prototype.getContext = function (kind, ...a) { return /webgl/.test(kind) ? null : own.call(this, kind, ...a); }; }
    const add = (type, id, value) => ({ op: 'add', type, id, value }), set = (id, path, value) => ({ op: 'set', id, path, value });
    const edits = [
      set('camera', 'eye', [0, 0, D * 1.25]), set('camera', 'target', [0, 0, 0]), set('camera', 'fov', FOV), set('look', 'brightness', board ? 0 : 1), set('look', 'bloom', 0), set('look', 'grain', 0)];
    const sheet = (id, name, mat, side, t) => add('object', id, { name, kind: 'mesh', mat, source: { shape: 'plane', w: side, d: side }, transform: { t, r: [90, 0, 0], s: [1, 1, 1] } }), c = SIDE / N;
    if (board) for (let k = 0; k < N * N; k++) { const i = k % N, j = Math.floor(k / N); edits.push(add('material', 'm' + (10 + k), { name: 'Colour ' + k, color: square(i, j).map((v) => v / 255), emit: 1, rough: 1, metal: 0 }), sheet('o' + (10 + k), 'Square ' + k, 'm' + (10 + k), c, [(i + .5 - N / 2) * c, (N / 2 - j - .5) * c, 0])); }
    else edits.push(add('material', 'm1', { name: 'Sheet', color: [1, 1, 1], rough: 1, metal: 0 }), sheet('o1', 'Board', 'm1', SIDE, [0, 0, 0]));
    // A polished sheet in front of the lower half, a matt one in front of the upper half; a glowing red card behind the camera reaches the picture only by way of them
    if (mirror) edits.push(add('material', 'm2', { name: 'Mirror', color: [1, 1, 1], metal: 1, rough: 0 }), add('material', 'm4', { name: 'Matt', color: [1, 1, 1], metal: 0, rough: 1 }), add('object', 'o4', { name: 'Matt sheet', kind: 'mesh', mat: 'm4', source: { shape: 'plane', w: 1.6, d: 1.2 }, transform: { t: [0, .7, .2], r: [90, 0, 0], s: [1, 1, 1] } }), add('material', 'm3', { name: 'Red', color: [1, 0, 0], emit: 1, rough: 1, double: true }), add('object', 'o2', { name: 'Mirror', kind: 'mesh', mat: 'm2', source: { shape: 'plane', w: 1.6, d: 1.2 }, transform: { t: [0, -.7, .2], r: [90, 0, 0], s: [1, 1, 1] } }), add('object', 'o3', { name: 'Card', kind: 'mesh', mat: 'm3', source: { shape: 'plane', w: 9, d: 9 }, transform: { t: [0, 0, 7], r: [-90, 0, 0], s: [1, 1, 1] } }));
    T.files = []; T.ui = openScene(document.getElementById('root'), { scene: apply(emptyScene('Board'), edits).scene, quality, save: async () => ({ revision: 1 }), exportFile: async (f) => { T.files.push({ name: f.name, b64: T.b64(f.bytes) }); return { name: f.name }; }, importFile: async () => null, artifactTexture: async () => null }); return true; };
} catch (e) { T.fatal = e.message; }
T.ready = true;`;

// ---- A server on this machine only, a browser of our own, PNG reading
let server, base, child, home, sock, send, failed;
before(async () => {
  const own = { '/engine': ['text/html', HTML('/engine.mjs')], '/desk': ['text/html', HTML('/desk.mjs')], '/engine.mjs': ['text/javascript', ENGINE], '/desk.mjs': ['text/javascript', DESK], '/page.css': ['text/css', CSS] }, kinds = { '.mjs': 'text/javascript', '.css': 'text/css' };
  server = createServer(async (q, a) => { const path = new URL(q.url, 'http://x').pathname; try { const o = own[path], kind = o ? o[0] : /^\/scene\/[\w.-]+$/.test(path) && kinds[extname(path)]; if (!kind) throw 0; const body = o ? o[1] : await readFile(join(root, path)); a.writeHead(200, { 'content-type': kind, 'cache-control': 'no-store', 'content-security-policy': "default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self' data: blob:; connect-src 'self'" }); a.end(body); } catch { a.writeHead(404); a.end(); } });
  await new Promise((f) => server.listen(0, '127.0.0.1', f)); base = 'http://127.0.0.1:' + server.address().port;
  try {
    if (!existsSync(EXE)) throw new Error('there is no Chrome at ' + EXE); home = await mkdtemp(join(tmpdir(), 'denbox-a17-'));
    child = spawn(EXE, ['--headless=new', '--use-mock-keychain', '--password-store=basic', '--user-data-dir=' + home, '--remote-debugging-port=0', '--no-first-run', '--no-default-browser-check', '--disable-extensions', '--disable-background-networking', '--disable-component-update', '--disable-sync', '--mute-audio', '--force-color-profile=srgb', '--window-size=1280,800', 'about:blank'], { stdio: ['ignore', 'ignore', 'pipe'] });
    const at = await new Promise((yes, no) => { let s = ''; const late = setTimeout(() => no(new Error('Chrome did not answer: ' + s.slice(-300))), 30000); child.on('error', no); child.stderr.on('data', (d) => { s += d; const m = /ws:\/\/\S+/.exec(s); if (m) { clearTimeout(late); yes(m[0]); } }); child.once('exit', () => { clearTimeout(late); no(new Error('Chrome ended: ' + s.slice(-300))); }); });
    sock = new WebSocket(at); await new Promise((f, g) => { sock.onopen = f; sock.onerror = g; }); let next = 0; const due = new Map();
    sock.onmessage = (e) => { const m = JSON.parse(e.data); if (!m.id || !due.has(m.id)) return; const [yes, no] = due.get(m.id); due.delete(m.id); m.error ? no(new Error(m.error.message)) : yes(m.result); };
    send = (method, params = {}, sessionId) => new Promise((yes, no) => { const id = ++next, late = setTimeout(() => { due.delete(id); no(new Error(method + ' had no answer in 90 s')); }, 90000); due.set(id, [(v) => { clearTimeout(late); yes(v); }, (v) => { clearTimeout(late); no(v); }]); sock.send(JSON.stringify({ id, method, params, sessionId })); });
  } catch (e) { failed = e; }
});
after(async () => {
  sock?.close(); if (child?.pid && child.exitCode === null && child.signalCode === null) { const gone = new Promise((f) => child.once('exit', f)); child.kill('SIGTERM'); await Promise.race([gone, wait(5000)]); if (child.exitCode === null && child.signalCode === null) { child.kill('SIGKILL'); await gone; } }
  if (home) await rm(home, { recursive: true, force: true, maxRetries: 5, retryDelay: 200 }); server?.closeAllConnections(); server?.close();
});
/** Any 8 or 16 bit RGB or RGBA PNG, read without the engine. */
function unpng(b) {
  assert.equal(b.toString('hex', 0, 8), '89504e470d0a1a0a', 'this is not a PNG'); let at = 8, w, h, bits, n; const parts = [];
  while (at < b.length) { const l = b.readUInt32BE(at), k = b.toString('latin1', at + 4, at + 8), d = b.subarray(at + 8, at + 8 + l); if (k === 'IHDR') { w = d.readUInt32BE(0); h = d.readUInt32BE(4); bits = d[8]; n = { 2: 3, 6: 4 }[d[9]]; assert.ok(n && !d[12], 'PNG colour type ' + d[9]); } if (k === 'IDAT') parts.push(d); at += l + 12; }
  const raw = inflateSync(Buffer.concat(parts)), z = bits / 8, B = n * z, row = w * B, p = new Uint8Array(row * h);
  for (let y = 0; y < h; y++) { const f = raw[y * (row + 1)]; for (let x = 0; x < row; x++) { const a = x >= B ? p[y * row + x - B] : 0, u = y ? p[(y - 1) * row + x] : 0, c = x >= B && y ? p[(y - 1) * row + x - B] : 0, q = a + u - c, pa = Math.abs(q - a), pb = Math.abs(q - u), pc = Math.abs(q - c); p[y * row + x] = raw[y * (row + 1) + 1 + x] + [0, a, u, a + u >> 1, pa <= pb && pa <= pc ? a : pb <= pc ? u : c][f]; } }
  const max = bits === 16 ? 65535 : 255, data = new Uint16Array(w * h * 4).fill(max); for (let i = 0; i < w * h; i++) for (let k = 0; k < n; k++) { const o = i * B + k * z; data[i * 4 + k] = z === 2 ? p[o] << 8 | p[o + 1] : p[o]; } return { w, h, bits, max, data };
}
const bytes = (s) => new Uint8Array(Buffer.from(s, 'base64'));
async function open(path, { w = 1280, h = 800, dpr = 1, touch = false } = {}) {
  if (failed) throw new Error('Headless Chrome is needed for this check and did not run: ' + failed.message);
  const { targetId } = await send('Target.createTarget', { url: 'about:blank' }), { sessionId } = await send('Target.attachToTarget', { targetId, flatten: true }), cmd = (m, p) => send(m, p, sessionId);
  await cmd('Page.enable'); await cmd('Runtime.enable');
  const p = { cmd, close: () => send('Target.closeTarget', { targetId }),
    size: async (w, h, dpr, touch = false) => { await cmd('Emulation.setDeviceMetricsOverride', { width: w, height: h, deviceScaleFactor: dpr, mobile: touch }); await cmd('Emulation.setTouchEmulationEnabled', { enabled: touch, maxTouchPoints: touch ? 5 : 1 }); },
    js: async (f, ...a) => { const expression = typeof f === 'string' ? f : `(${f})(${a.map((x) => JSON.stringify(x)).join(',')})`, r = await cmd('Runtime.evaluate', { expression, awaitPromise: true, returnByValue: true }); if (r.exceptionDetails) throw new Error(r.exceptionDetails.exception?.description || r.exceptionDetails.text); return r.result.value; },
    until: async (code, what, ms = 30000) => { const end = Date.now() + ms; while (!await p.js(code).catch(() => false)) { if (Date.now() > end) throw new Error(`Waited ${ms / 1000} s in vain for ${what}; errors on the page: ${await p.js('JSON.stringify(window.T?.errors)').catch(() => '?')}`); await wait(60); } },
    mouse: (type, x, y, more = {}) => cmd('Input.dispatchMouseEvent', { type, x, y, button: type === 'mouseMoved' ? 'none' : 'left', clickCount: type === 'mouseMoved' ? 0 : 1, ...more }),
    move: async (x, y) => { await p.mouse('mouseMoved', x, y); await wait(200); }, click: async (x, y) => { await p.mouse('mouseMoved', x, y); await wait(80); await p.mouse('mousePressed', x, y); await p.mouse('mouseReleased', x, y); await wait(250); },
    tap: async (x, y) => { await cmd('Input.dispatchTouchEvent', { type: 'touchStart', touchPoints: [{ x, y }] }); await cmd('Input.dispatchTouchEvent', { type: 'touchEnd', touchPoints: [] }); await wait(350); },
    key: async (k) => { for (const type of ['keyDown', 'keyUp']) await cmd('Input.dispatchKeyEvent', { type, key: k, code: k }); await wait(120); },
    // The middle of a control with this name or selector; it has to be in sight and not covered
    find: async (name) => { const r = await p.js((n) => { const own = (e) => (e.getAttribute('aria-label') || e.labels?.[0]?.textContent || e.textContent || '').trim(), shown = (e) => { const b = e.getBoundingClientRect(); return b.width > 0 && b.height > 0; }, all = [...document.querySelectorAll(/^[#.[]/.test(n) ? n : 'button,input,select,[role=menuitem]')].filter(shown), e = /^[#.[]/.test(n) ? all[0] : all.find((q) => own(q) === n) || all.find((q) => own(q).startsWith(n)); if (!e) return null; e.scrollIntoView({ block: 'nearest' }); const b = e.getBoundingClientRect(), x = b.x + b.width / 2, y = b.y + b.height / 2, o = document.elementFromPoint(x, y); return { x, y, free: !!o && (e.contains(o) || o.contains(e)) }; }, name); assert.ok(r, `a person cannot find "${name}"`); assert.ok(r.free, `"${name}" is covered`); return r; },
    press: async (name) => { const r = await p.find(name); await (touch ? p.tap : p.click)(r.x, r.y); },
    fill: (name, v) => p.js((n, v) => { const e = [...document.querySelectorAll('input,select')].find((q) => (q.getAttribute('aria-label') || q.dataset.k || q.labels?.[0]?.textContent || '').trim() === n || q.labels?.[0]?.textContent.trim() === n); if (!e) throw new Error('no field called ' + n); if (e.type === 'checkbox') { if (e.checked !== v) e.click(); } else { e.focus(); e.value = v; e.dispatchEvent(new Event('input', { bubbles: true })); e.dispatchEvent(new Event('change', { bubbles: true })); } }, name, v),
    photo: async () => unpng(Buffer.from((await cmd('Page.captureScreenshot', { format: 'png' })).data, 'base64')) };
  await p.size(w, h, dpr, touch); await cmd('Page.navigate', { url: base + path }); await p.until('!!(window.T&&T.ready)', 'the test page'); const bad = await p.js('T.fatal||""'); if (bad) throw new Error(bad); return p;
}
const using = async (path, o, run) => { const p = await open(path, o); try { return await run(p); } finally { await p.close().catch(() => {}); } };
const picture = (c) => ({ w: c.w, h: c.h, data: bytes(c.data) });
const same = (a, b, d) => a.every((v, k) => Math.abs(v - b[k]) <= d);

// ================ The engine: readPixel and capture
// Places in CSS pixels spread over a w x h picture, not on a lattice of the board
const spread = (w, h, n = 40) => Array.from({ length: n }, (_, i) => [((i * .754877 + .11) % 1) * w, ((i * .569840 + .23) % 1) * h]);
async function check(p, set) {
  const size = await p.js((s) => T.show(s), set), label = `${set.w} x ${set.h} at ${set.dpr || 1}x, zoom ${set.zoom || 1}`, places = spread(set.w, set.h), got = await p.js((a) => T.read(a), places), wrong = []; let judged = 0; const squares = new Set();
  places.forEach(([x, y], i) => { const X = Math.floor(x * size.w / set.w), Y = Math.floor(y * size.h / set.h), q = got[i], c = squareAt(X, Y, size.w, size.h, set.zoom); if (!q || q.threw) return wrong.push(`${x},${y}: ${JSON.stringify(q)}`); if (q.x !== X || q.y !== Y) return wrong.push(`(${x.toFixed(2)}, ${y.toFixed(2)}) is pixel ${X}, ${Y}, told ${q.x}, ${q.y}`); if (!c) return; judged++; squares.add(String(c)); const want = [...wanted(c), 255]; if (!same(want, q.rgba, 1)) wrong.push(`pixel ${X}, ${Y} is ${q.rgba}, must be ${want}`); });
  assert.deepEqual(wrong, [], label); assert.ok(judged >= 30, `${label}: only ${judged} places could be judged`); return { size, label, squares };
}

test('engine: the pixel, its place and its colour are right at every zoom', async () => using('/engine', {}, async (p) => {
  for (const zoom of [.25, .5, 1, 2.5, 7]) for (const [w, h] of [[160, 160], [320, 200]]) {
    const { label } = await check(p, { w, h, zoom }), all = judge(picture(await p.js('T.canvas()')), zoom, .03); assert.equal(all.wrong, 0, `${label}, the canvas itself: ${all.wrong} of ${all.seen} pixels are wrong, first ${all.first}`); if (zoom <= 1) assert.equal(all.squares, 64, 'squares seen'); }
}));

test('engine: device scaling changes the pixel count, never which square is under the pointer', async () => using('/engine', {}, async (p) => {
  for (const dpr of [1, 1.25, 1.5, 2, 3]) { const { size, label } = await check(p, { w: 200, h: 160, dpr, zoom: 1 }); assert.deepEqual([size.w, size.h], [200 * dpr, 160 * dpr], label + ': stored pixels'); const all = judge(picture(await p.js('T.canvas()')), 1, .03); assert.equal(all.wrong, 0, `${label}, the canvas: ${all.first}`); }
  await check(p, { w: 333, h: 217, dpr: 1.5, zoom: .8 }); // half pixels: 499.5 x 325.5
}));

test('engine: the magnified neighbourhood is the picture around the pixel, first row on top', async () => using('/engine', {}, async (p) => {
  for (const dpr of [1, 2]) {
    await p.js((s) => T.show(s), { w: 160, h: 160, dpr }); const pic = picture(await p.js('T.canvas()')), places = [[70.2, 39.7], [20, 20], [159.9, 80], [0, 0]], got = await p.js((a) => T.read(a, 5), places);
    got.forEach((q, i) => { assert.ok(q?.block, 'no magnified pixels for ' + places[i]); assert.equal(q.block.size, 11); const b = bytes(q.block.data); for (let j = -5; j <= 5; j++) for (let k = -5; k <= 5; k++) { const X = q.x + k, Y = q.y + j, v = [...b.subarray(((j + 5) * 11 + k + 5) * 4, ((j + 5) * 11 + k + 5) * 4 + 4)], inside = X >= 0 && Y >= 0 && X < pic.w && Y < pic.h, want = inside ? [...pic.data.subarray((Y * pic.w + X) * 4, (Y * pic.w + X) * 4 + 4)] : [0, 0, 0, 0]; assert.ok(same(want, v, 1), `${places[i]} at ${dpr}x, ${k}, ${j} from the middle: ${v}, the picture has ${want}`); } });
  }
}));

test('engine: stage information is true for what is stored and what is shown', async () => using('/engine', {}, async (p) => {
  const at = [[70, 50]], c = squareAt(70, 50, 160, 160), want = square(...c), seen = {};
  for (const target of ['8', '16f']) { await p.js((s) => T.show(s), { w: 160, h: 160, options: { target } }); const [q] = await p.js((a) => T.read(a), at), s = q.stage; assert.ok(s, 'no stage information'); seen[target] = s; assert.equal(s.bits, target === '8' ? 8 : 16, `bits a channel with target ${target}: ${JSON.stringify(s)}`); assert.match(String(s.output), /srgb/i, 'what goes to the screen'); assert.ok(same(want.map(linear), q.linear, target === '8' ? .005 : .002), `stored linear ${q.linear}, must be ${want.map(linear)}`); assert.ok(same(want, q.rgba, 1)); }
  assert.notEqual(seen['8'].target, seen['16f'].target, 'both targets have the same name');
  for (const [aa, ok] of [['off', (s) => !(s.samples > 1) && !(s.supersample > 1)], ['msaa', (s) => s.samples > 1], ['supersample', (s) => s.supersample > 1]]) { await p.js((s) => T.show(s), { w: 160, h: 160, options: { aa } }); const [q] = await p.js((a) => T.read(a), at); assert.ok(ok(q.stage), `edge smoothing ${aa} is told as ${JSON.stringify(q.stage)}`); assert.ok(same(want, q.rgba, 1), `${aa}: ${q.rgba}`); }
  // Half see-through on nothing: stored colour is premultiplied and linear, shown colour is straight and sRGB. How much a half clear thing glows is not judged here.
  await p.js((s) => T.show(s), { w: 160, h: 160, alpha: .5, options: { background: null, target: '16f' } }); const [q] = await p.js((a) => T.read(a), at), srgb = (v) => 255 * (v <= .0031308 ? v * 12.92 : 1.055 * v ** (1 / 2.4) - .055), a = q.linear[3]; assert.ok(Math.abs(q.rgba[3] - 127.5) <= 1.5 && Math.abs(a - .5) < .004, `half see-through: alpha shown ${q.rgba[3]}, stored ${a}`); const straight = q.linear.slice(0, 3).map((v) => srgb(v / a)); assert.ok(same(straight, q.rgba, 2.5), `half see-through: shown ${q.rgba}, the stored colour ${q.linear} means ${straight}`);
}));

test('engine: beside the picture, in a split picture and while the chip is away', async () => using('/engine', {}, async (p) => {
  await p.js((s) => T.show(s), { w: 160, h: 160 }); const out = await p.js(() => T.read([[-1, 5], [5, -.01], [160, 5], [5, 160], [NaN, 5], [1e9, 1e9], [undefined, 3]])); assert.deepEqual(out, Array(7).fill(null), 'a place outside has no pixel');
  await p.js((s) => T.show(s), { w: 320, h: 160 }); await p.js('T.two()'); // left at zoom 1, right at zoom 2, each 160 x 160
  const [a, b] = await p.js(() => T.read([[70, 50], [230, 50]])); assert.deepEqual([a.x, a.y, b.x, b.y], [70, 50, 230, 50]); assert.ok(same(square(...squareAt(70, 50, 160, 160, 1)), a.rgba, 1), 'left ' + a.rgba); assert.ok(same(square(...squareAt(70, 50, 160, 160, 2)), b.rgba, 1), `right ${b.rgba}, must be ${square(...squareAt(70, 50, 160, 160, 2))}`);
  await p.js((s) => T.show(s), { w: 160, h: 160 }); const r = await p.js('T.lose()'); assert.equal(r.away, null, 'a pixel while there is no picture'); assert.ok(r.back && same(square(...squareAt(50, 50, 160, 160)), r.back.rgba, 1), 'after recovery ' + JSON.stringify(r.back));
}));

test('export: the PNG holds the same board at its own size, 8 and 16 bits, any device scale', async () => using('/engine', {}, async (p) => {
  for (const dpr of [1, 2]) for (const [w, h] of [[160, 160], [320, 320], [801, 533], [64, 64]]) for (const depth of [8, 16]) {
    await p.js((s) => T.show(s), { w: 200, h: 160, dpr, zoom: .9 }); const e = await p.js((o) => T.png(o), { w, h, depth }), pic = unpng(Buffer.from(e.png, 'base64')), label = `${w} x ${h}, ${depth} bits, screen at ${dpr}x`;
    assert.deepEqual([pic.w, pic.h, pic.bits], [w, h, depth], label); const r = judge(pic, .9, .03); assert.equal(r.wrong, 0, `${label}: ${r.wrong} of ${r.seen} pixels are wrong, first ${r.first}`); assert.equal(r.squares, 64, label); }
}));

// ================ The workspace, used like a person: tabs, pointer, keys and the export window. The screen is photographed by the browser.
const desk = (o, run) => using('/desk', o, async (p) => { await p.js((s) => T.start(s), { board: o.board, mirror: o.mirror, quality: o.quality, flat: o.flat }); await p.until('document.querySelector(".sc-root")?.dataset.ready==="1"', 'the first picture'); await wait(700); await run(p); const e = await p.js('T.errors'); assert.deepEqual(e, [], 'errors on the page'); });
const magnifier = async (p) => { await p.press('Tools'); await p.press('Pixel magnifier'); await p.until('!!document.querySelector(".sc-loupe")', 'the magnifier', 5000); await wait(300); };
/** What the magnifier says, and the magnified picture. */
const said = async (p) => { const r = await p.js(() => { const f = {}; for (const d of document.querySelectorAll('.sc-facts dt')) f[d.textContent] = d.nextElementSibling.textContent; const c = document.querySelector('.sc-loupe'), b = document.querySelector('.sc-canvas').getBoundingClientRect(), k = document.querySelector('.sc-canvas'); return { f, loupe: c && { w: c.width, h: c.height, data: T.b64(c.getContext('2d').getImageData(0, 0, c.width, c.height).data) }, box: [b.x, b.y, b.width, b.height], px: [k.width, k.height] }; }); const n = (s) => (String(s ?? '').match(/-?[\d.]+/g) || []).map(Number); return { ...r, at: n(r.f['Column, row']), shown: n(r.f.Shown), stored: n(r.f['Stored, linear']) }; };
const place = (s, x, y) => [Math.floor((x - s.box[0]) * s.px[0] / s.box[2]), Math.floor((y - s.box[1]) * s.px[1] / s.box[3])];
const dot = (pic, x, y) => [...pic.data.subarray((y * pic.w + x) * 4, (y * pic.w + x) * 4 + 3)];
/** The pixel the magnifier names, as it is on the photographed screen. */
const onScreen = (s, pic, dpr, dx = 0, dy = 0) => dot(pic, Math.round(s.box[0] * dpr) + s.at[0] + dx, Math.round(s.box[1] * dpr) + s.at[1] + dy);
async function agrees(p, dpr, what, d = 2) {
  const s = await said(p), pic = await p.photo(); assert.equal(s.at.length, 2, `${what}: no coordinates, the panel says ${JSON.stringify(s.f)}`); const real = onScreen(s, pic, dpr); assert.ok(same(real, s.shown, d), `${what}: the magnifier says pixel ${s.at} is ${s.shown}, on the screen it is ${real}`); return { s, pic };
}
/** The loupe is an even grid; every magnified pixel is one flat patch with the colour of the screen. */
function magnified(s, pic, dpr, what) {
  const { w, h } = s.loupe, L = { w, h, data: bytes(s.loupe.data) }, n = 11, k = w / n; assert.equal(w, h); assert.ok(k >= 8, `one pixel is only ${k} wide`); let wrong = 0, first = '', kinds = new Set();
  for (let j = 0; j < n; j++) for (let i = 0; i < n; i++) { const mid = i === 5 && j === 5, real = onScreen(s, pic, dpr, i - 5, j - 5); kinds.add(String(real)); for (const [a, b] of mid ? [[.5, .5]] : [[.5, .5], [.25, .25], [.75, .75]]) { // a mark may sit round the chosen pixel, never on it
      const got = dot(L, Math.floor((i + a) * k), Math.floor((j + b) * k)); if (!same(real, got, 3)) { wrong++; first ||= `${i - 5}, ${j - 5} from the middle is ${got}, on the screen ${real}`; } } }
  assert.equal(wrong, 0, `${what}: ${wrong} of 361 places in the loupe differ, first ${first}`); return kinds.size;
}

for (const dpr of [1, 1.5, 2]) test(`workspace: the magnifier shows the board as it is on the screen, ${dpr}x`, async () => desk({ dpr }, async (p) => {
  await magnifier(p); const { box } = await said(p), cx = box[0] + box[2] / 2, cy = box[1] + box[3] / 2, cell = box[3] / 1.25 / N; // from 1.25 times the distance
  for (const [i, j] of [[3, 3], [4, 3], [1, 6], [6, 2]]) {
    const x = cx + (i - 4 + .4) * cell, y = cy + (j - 4 + .6) * cell; await p.move(x, y); const { s } = await agrees(p, dpr, `square ${i}, ${j}`); assert.deepEqual(s.px, [Math.round(box[2] * dpr), Math.round(box[3] * dpr)], 'pixels of the picture'); assert.deepEqual(s.at, place(s, x, y), 'column and row');
    const want = square(i, j).map(linear); assert.ok(same(want, s.stored, .006), `square ${i}, ${j}: stored ${s.stored}, the board has ${want.map((v) => v.toFixed(4))}`); assert.equal(s.stored.length, 4, 'four channels');
    const stage = Object.values(s.f).join(' | '); assert.match(stage, /16 bits/, 'stage'); assert.match(stage, /sRGB/i, 'stage'); }
  // On a corner of four squares the loupe shows more than one colour, and one press of an arrow key is one pixel
  await p.move(cx + 1, cy + 1); let r = await agrees(p, dpr, 'the middle of the board'); assert.ok(magnified(r.s, r.pic, dpr, 'the middle') >= 4, 'the loupe shows fewer than four colours');
  await p.click(cx + 1, cy + 1); const held = (await said(p)).at; await p.move(cx + 3 * cell, cy); assert.deepEqual((await said(p)).at, held, 'a held pixel stays when the pointer goes on');
  await p.click(cx + 3 * cell, cy + .4 * cell); await p.move(cx + 1.5 * cell, cy + .5 * cell); r = await agrees(p, dpr, 'let go'); assert.deepEqual(r.s.at, place(r.s, cx + 1.5 * cell, cy + .5 * cell), 'after a second click the magnifier follows again');
  await p.click(cx + 1, cy + 1); assert.deepEqual((await said(p)).at, held, 'held again');
  await p.js('document.querySelector(".sc-loupe").focus()'); let at = held; for (const [k, dx, dy] of [['ArrowRight', 1, 0], ['ArrowDown', 0, 1], ['ArrowLeft', -1, 0], ['ArrowLeft', -1, 0], ['ArrowUp', 0, -1]]) { await p.key(k); at = [at[0] + dx, at[1] + dy]; r = await agrees(p, dpr, 'after ' + k); assert.deepEqual(r.s.at, at, k + ' goes one pixel'); } magnified(r.s, r.pic, dpr, 'after the keys');
}));

test('workspace: after zooming with the wheel the magnifier tells the new picture, also for a held pixel', async () => desk({ dpr: 2 }, async (p) => {
  await magnifier(p); const { box } = await said(p), cx = box[0] + box[2] / 2, cy = box[1] + box[3] / 2, cell = box[3] / 1.25 / N, x = cx + 1.4 * cell, y = cy + .6 * cell; await p.click(x, y); const a = await agrees(p, 2, 'before');
  const wide = ({ s, pic }) => { const Y = Math.round((s.box[1] + s.box[3] / 2 + 3) * 2), X = Math.round((s.box[0] + s.box[2] / 2) * 2); let n = 0; while (same(dot(pic, X + 6, Y), dot(pic, X + 6 + n, Y), 6)) n++; return n; }, w0 = wide(a);
  await p.cmd('Input.dispatchMouseEvent', { type: 'mouseWheel', x, y, deltaX: 0, deltaY: -300, modifiers: 2 }); await wait(1200); const pic = await p.photo(), s = await said(p), w1 = wide({ s, pic }); assert.ok(w1 > w0 * 1.15, `the wheel did not zoom: a square was ${w0} pixels wide and is ${w1}`);
  assert.ok(a.s.shown.some((v, i) => Math.abs(v - onScreen({ ...s, at: a.s.at }, pic, 2)[i]) > 6), 'this test needs another square under the pixel after the zoom'); 
  const b = await agrees(p, 2, 'held through the zoom'); magnified(b.s, b.pic, 2, 'held through the zoom');
}));

test('workspace: zoomed in, a new pixel is right', async () => desk({ dpr: 2 }, async (p) => {
  await magnifier(p); const { box } = await said(p), x = box[0] + box[2] * .6, y = box[1] + box[3] * .55; await p.cmd('Input.dispatchMouseEvent', { type: 'mouseWheel', x, y, deltaX: 0, deltaY: -400, modifiers: 2 }); await wait(1200);
  for (const [dx, dy] of [[0, 0], [37, 21], [-80, 60]]) { await p.move(x + dx, y + dy); const r = await agrees(p, 2, 'zoomed in'); assert.deepEqual(r.s.at, place(r.s, x + dx, y + dy)); magnified(r.s, r.pic, 2, 'zoomed in'); }
  // The nearest edge between two squares to the right: there the loupe has to show both
  const { s, pic } = await agrees(p, 2, 'zoomed in'), Y = Math.round(s.box[1] * 2) + s.at[1], X = Math.round(s.box[0] * 2) + s.at[0]; let n = 1; while (n < 900 && same(dot(pic, X, Y), dot(pic, X + n, Y), 6)) n++; assert.ok(n < 900, 'no edge found');
  await p.move((X + n + .5) / 2, (Y + .5) / 2); const e = await agrees(p, 2, 'at an edge'); assert.ok(magnified(e.s, e.pic, 2, 'at an edge') >= 2, 'the loupe shows one colour at an edge');
}));

test('workspace: the stage the magnifier tells is the one in use, not a fixed text', async () => desk({}, async (p) => {
  const kept = {}; for (const [bits, name] of [['8', '8 bits'], ['16f', '16 bits']]) {
    await p.press('Tools'); if (await p.js('!!document.querySelector("[data-k=toolback]")')) await p.press('All tools'); await p.press('Advanced'); await p.fill('Colour depth', bits); await wait(500); await p.press('All tools'); await p.press('Pixel magnifier'); await wait(400);
    const { s } = await agrees(p, 1, 'colour depth ' + name); kept[bits] = s.f['Kept as']; assert.match(kept[bits] || '', new RegExp('\\b' + name), `the colour depth was set to ${name}, the magnifier says ${JSON.stringify(s.f)}`); }
  assert.notEqual(kept['8'], kept['16f']);
}));

test('workspace: without WebGL the magnifier tells the drawing that replaces it, and names it', async () => desk({ flat: true }, async (p) => {
  await magnifier(p); const { box } = await said(p), cell = box[3] / 1.25 / N, seen = new Set(); for (const [i, j] of [[2, 3], [5, 3], [4, 6]]) { const x = box[0] + box[2] / 2 + (i - 4 + .5) * cell, y = box[1] + box[3] / 2 + (j - 4 + .5) * cell; await p.move(x, y); const { s, pic } = await agrees(p, 1, `square ${i}, ${j}`); assert.deepEqual(s.at, place(s, x, y)); magnified(s, pic, 1, 'without WebGL'); seen.add(String(s.shown)); assert.match(s.f['Kept as'] || '', /2D/, 'the stage has to say that this is the 2D drawing'); assert.match(s.f['Kept as'], /\b8 bits/); }
  assert.equal(seen.size, 3, 'three squares, three colours: ' + [...seen]);
}));

test('workspace: a picture exported from the window has the pixels the magnifier told', async () => desk({ dpr: 2 }, async (p) => {
  await magnifier(p); const { box, px } = await said(p), cx = box[0] + box[2] / 2, cy = box[1] + box[3] / 2, cell = box[3] / 1.25 / N, told = []; for (const [i, j] of [[0, 0], [3, 4], [4, 4], [7, 1], [2, 7]]) { await p.move(cx + (i - 4 + .5) * cell, cy + (j - 4 + .5) * cell); told.push(await said(p)); }
  // The middle of every square that nothing covers, from a photograph of the screen
  await p.move(2, 2); await wait(300); const pic0 = await p.photo(), all = []; for (let k = 0; k < N * N; k++) { const x = cx + (k % N - 4 + .5) * cell, y = cy + (Math.floor(k / N) - 4 + .5) * cell; if (await p.js((x, y) => !!document.elementFromPoint(x, y)?.closest('.sc-canvas'), x, y)) all.push({ k, u: (x - box[0]) / box[2], v: (y - box[1]) / box[3], real: dot(pic0, Math.floor(x * 2), Math.floor(y * 2)) }); } assert.ok(all.length >= 48, `only ${all.length} squares are in sight`);
  const bad = []; for (const [deep, scale] of [[false, 1], [true, 1], [false, .5]]) {
    const W = Math.round(px[0] * scale), H = Math.round(px[1] * scale); await p.press('Export'); await p.press('Picture'); await wait(300); await p.fill('Width', W); await p.fill('Height', H); await p.fill('Transparent background', false); await p.fill('16 bits a channel', deep); const n = await p.js('T.files.length'); await p.press('.sc-dialog .sc-main'); await p.until(`T.files.length>${n}`, 'the exported file', 20000);
    const f = await p.js('T.files.at(-1)'), pic = unpng(Buffer.from(f.b64, 'base64')), label = `${pic.bits} bits, ${W} x ${H}`, at = (x, y) => dot(pic, x, y).map((v) => v * 255 / pic.max); assert.match(f.name, /\.png$/); assert.deepEqual([pic.w, pic.h, pic.bits], [W, H, deep ? 16 : 8]);
    for (let i = 3; i < pic.data.length; i += 4) if (pic.data[i] !== pic.max) { bad.push(`${label}: not opaque at ${i >> 2}`); break; }
    if (scale === 1) for (const s of told) { const got = at(...s.at); if (!same(got, s.shown, 2)) bad.push(`${label}, pixel ${s.at}: exported ${got.map((v) => v.toFixed(2))}, the magnifier said ${s.shown}`); }
    for (const q of all) { const got = at(Math.floor(q.u * W), Math.floor(q.v * H)); if (!same(got, q.real, 2)) bad.push(`${label}, square ${q.k}: exported ${got.map((v) => v.toFixed(2))}, on the screen ${q.real}`);
      // Rounding and half a step of dither lie between 8 and 16 bits of one picture: never a whole step
      if (scale === 1 && !deep) q.eight = got; if (deep && !same(got, q.eight, 1)) bad.push(`${label}, square ${q.k}: exported ${got.map((v) => v.toFixed(2))}, with 8 bits ${q.eight}`); } await wait(300); }
  assert.deepEqual(bad, []);
}));

test('workspace: with ray tracing on, the magnifier tells the picture that is on the screen, and that it was traced', async (c) => desk({ dpr: 1, mirror: true, quality: 'high' }, async (p) => {
  await wait(4000); await magnifier(p); const { box } = await said(p), wrong = [];
  await p.until('/ray traced/i.test(document.querySelector(".sc-root").innerText)', 'the workspace to say that the picture is ray traced', 20000);
  for (const [what, up] of [['in the mirror', -.75], ['on the matt sheet', .75]]) {
    await p.move(box[0] + box[2] / 2, box[1] + box[3] / 2 - box[3] / 1.25 / SIDE * up); await wait(4000); const s = await said(p), pic = await p.photo(), real = onScreen(s, pic, 1); c.diagnostic(`${what}: on the screen ${real}, told ${s.shown}, ${JSON.stringify(s.f)}`);
    assert.ok(real[0] > 60 && real[0] > 2 * real[2], `this check needs the light of the red card ${what}; the screen shows ${real}`); if (!same(real, s.shown, 12)) wrong.push(`${what}: the magnifier says ${s.shown}, on the screen it is ${real}`); if (!/\b(ray|rays|traced|tracing|tracer|path)\b/i.test(Object.entries(s.f).flat().join(' | '))) wrong.push(`${what}: the stage does not say that the picture is traced: ${JSON.stringify(s.f)}`); }
  assert.deepEqual(wrong, []);
}));

for (const dpr of [1, 2]) test(`workspace: a person can put a checkerboard on a thing, magnify, zoom and export it, ${dpr}x`, async () => desk({ board: false, dpr }, async (p) => {
  const row = await p.js(() => { const e = [...document.querySelectorAll('.sc-tree .sc-row')].find((q) => q.textContent.trim() === 'Board'); if (!e) return null; const b = e.getBoundingClientRect(); return [b.x + b.width / 3, b.y + b.height / 2]; }); assert.ok(row, 'the thing is not in the list'); await p.click(...row);
  let there = false; for (let i = 0; i < 6 && !there; i++) { there = await p.js(() => { for (const d of document.querySelectorAll('details:not([open])>summary')) d.click(); return [...document.querySelectorAll('#sc-panel option,#sc-panel button')].some((e) => /Checkerboard/.test(e.textContent)); }); if (!there) { const more = await p.js(() => { const e = [...document.querySelectorAll('#sc-panel button')].find((q) => /^(Shade|Finish|Material|More settings)/.test(q.textContent.trim()) && q.getAttribute('aria-expanded') !== 'true'); if (e) e.click(); return !!e; }); if (!more) break; await wait(200); } }
  assert.ok(there, 'no Checkerboard among the settings: ' + await p.js('document.getElementById("sc-panel").innerText.slice(0,600)'));
  await p.js(() => { const o = [...document.querySelectorAll('#sc-panel option')].find((e) => /Checkerboard/.test(e.textContent)); if (o) { const s = o.closest('select'); s.value = o.value; s.dispatchEvent(new Event('change', { bubbles: true })); } else [...document.querySelectorAll('#sc-panel button')].find((e) => /Checkerboard/.test(e.textContent)).click(); }); await wait(1200);
  await magnifier(p); const { box } = await said(p), cell = box[3] / 1.25 / N, seen = []; for (const [i, j] of [[3, 3], [4, 3], [3, 4], [4, 4]]) { await p.move(box[0] + box[2] / 2 + (i - 4 + .5) * cell, box[1] + box[3] / 2 + (j - 4 + .5) * cell); seen.push((await agrees(p, dpr, `square ${i}, ${j}`)).s.shown[0]); }
  assert.ok(seen[0] > seen[1] + 60 && seen[3] > seen[2] + 60 && Math.abs(seen[0] - seen[3]) < 4 && Math.abs(seen[1] - seen[2]) < 4, 'not a checkerboard: ' + seen);
  // The same textured board zoomed in with the wheel and exported: light and dark take turns in all of them
  const turns = (v, what) => assert.ok(Math.min(v[0], v[3]) > Math.max(v[1], v[2]) + 60, `${what}: light and dark do not take turns: ${v}`), four = [[-.5, -.5], [.5, -.5], [-.5, .5], [.5, .5]];
  let s = await said(p);
  { const step = 'zoomed', mx = s.box[0] + s.box[2] / 2, my = s.box[1] + s.box[3] / 2; await p.cmd('Input.dispatchMouseEvent', { type: 'mouseWheel', x: mx, y: my, deltaX: 0, deltaY: -300, modifiers: 2 }); await wait(1200);
    const v = []; for (const [a, b] of four) { const x = mx + a * cell, y = my + b * cell; await p.move(x, y); const r = await agrees(p, dpr, `${step}, ${a}, ${b}`); assert.deepEqual(r.s.at, place(r.s, x, y)); v.push(r.s.shown[0]); s = r.s; } turns(v, step); }
  const spots = []; for (const [a, b] of four) { await p.move(s.box[0] + s.box[2] / 2 + a * cell, s.box[1] + s.box[3] / 2 + b * cell); spots.push(await said(p)); }
  await p.press('Export'); await p.press('Picture'); await wait(300); await p.fill('Width', s.px[0]); await p.fill('Height', s.px[1]); await p.fill('Transparent background', false); await p.fill('16 bits a channel', false); await p.press('.sc-dialog .sc-main'); await p.until('T.files.length>0', 'the exported file', 20000);
  const pic = unpng(Buffer.from((await p.js('T.files.at(-1)')).b64, 'base64')); assert.deepEqual([pic.w, pic.h], s.px); turns(spots.map((q) => dot(pic, ...q.at)[0]), 'exported'); for (const q of spots) assert.ok(same(dot(pic, ...q.at), q.shown, 3), `exported ${dot(pic, ...q.at)} at ${q.at}, the magnifier said ${q.shown}`);
}));

test('workspace: on another screen the picture and the magnifier take its pixels', async () => desk({ dpr: 1 }, async (p) => {
  await magnifier(p); await p.size(1280, 800, 2); await wait(1500); const { box } = await said(p); await p.move(box[0] + box[2] * .4, box[1] + box[3] * .45); await wait(500); const s = await said(p);
  assert.deepEqual(s.px, [Math.round(s.box[2] * 2), Math.round(s.box[3] * 2)], 'pixels of the picture after going from 1x to 2x'); assert.deepEqual(s.at, place(s, box[0] + box[2] * .4, box[1] + box[3] * .45)); await agrees(p, 2, 'after going from 1x to 2x');
}));

test('workspace: on a phone a finger can choose a pixel', async () => desk({ w: 390, h: 844, dpr: 3, touch: true }, async (p) => {
  await magnifier(p); const { box } = await said(p), spot = [box[0] + box[2] / 2 + 7, box[1] + box[3] * .55]; assert.ok(await p.js((x, y) => !!document.elementFromPoint(x, y)?.closest('.sc-canvas'), ...spot), 'the picture is covered while the magnifier is open');
  await p.tap(...spot); await wait(500); const s = await said(p); assert.deepEqual(s.at, place(s, ...spot), 'the pixel under the finger'); // The canvas may hold fewer pixels than a 3x phone has, so the place on the photograph is worked out from both sizes
  const pic = await p.photo(), real = dot(pic, ...[0, 1].map((k) => Math.floor((s.box[k] + (s.at[k] + .5) * s.box[k + 2] / s.px[k]) * 3))), L = { ...s.loupe, data: bytes(s.loupe.data) }, mid = dot(L, L.w >> 1, L.h >> 1); assert.ok(same(real, s.shown, 3), `under the finger: the magnifier says ${s.shown}, on the screen it is ${real}`); assert.ok(same(mid, s.shown, 1), `the middle of the loupe is ${mid}, the pixel ${s.shown}`); const seen = await p.js(() => { const b = document.querySelector('.sc-loupe').getBoundingClientRect(); return b.width > 0 && b.top < innerHeight && b.bottom > 0; }); assert.ok(seen, 'the loupe is out of sight');
}));

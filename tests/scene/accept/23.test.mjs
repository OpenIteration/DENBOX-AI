// Smaller copies of a picture for far away: each copy is a true average, a view of its own shows which one is used, and a patterned floor
// that runs into the distance flickers less.
// Run: node --test tests/scene/accept/23.test.mjs
// What must come out follows from arithmetic: a level is the average, in linear light, of the dots it stands for; the level for a
// pixel is log2 of the dots it covers. The page watches which texture the engine fills, reads every level back from the chip, and can
// paint each level in a grey of its own, so that the picture itself tells which level the chip really took.
// Headless Chrome with a throwaway profile, a server on 127.0.0.1 only; it ends only the browser it started. Nothing is ever skipped.
import { test, before, after } from 'node:test'; import assert from 'node:assert/strict';
import { spawn } from 'node:child_process'; import { createServer } from 'node:http'; import { mkdtemp, readFile, rm } from 'node:fs/promises'; import { existsSync } from 'node:fs';
import { tmpdir } from 'node:os'; import { join, resolve, extname } from 'node:path'; import { inflateSync } from 'node:zlib';
const root = resolve(import.meta.dirname, '../../..'), EXE = process.env.CHROME || '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', wait = (ms) => new Promise((f) => setTimeout(f, ms));

// ---- Arithmetic
const linear = (v) => v <= .04045 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4, display = (v) => v <= .0031308 ? v * 12.92 : 1.055 * v ** (1 / 2.4) - .055;
const levelsOf = (w, h) => Math.floor(Math.log2(Math.max(w, h))) + 1, b64 = (a) => Buffer.from(a.buffer, a.byteOffset, a.byteLength).toString('base64');
const paint = (w, h, f) => { const d = new Uint8Array(w * h * 4); for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) d.set(f(x, y), (y * w + x) * 4); return { w, h, d }; };
const checker = (n, side, a = 255, b = 0) => paint(n, n, (x, y) => { const v = (Math.floor(x / side) + Math.floor(y / side)) % 2 ? a : b; return [v, v, v, 255]; }), plain = (n, v) => paint(n, n, () => [v, v, v, 255]);
const mean = (p) => [0, 1, 2].map((k) => { let s = 0; for (let i = k; i < p.d.length; i += 4) s += linear(p.d[i] / 255); return s / (p.w * p.h); });
/** The next smaller level of a picture whose sides are powers of two, as linear floats. */
const half = (p) => { const w = Math.max(1, p.w >> 1), h = Math.max(1, p.h >> 1), d = new Float64Array(w * h * 3), sx = p.w > 1 ? 2 : 1, sy = p.h > 1 ? 2 : 1; for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) for (let k = 0; k < 3; k++) { let s = 0; for (let j = 0; j < sy; j++) for (let i = 0; i < sx; i++) s += p.d[((y * sy + j) * p.w + x * sx + i) * 3 + k]; d[(y * w + x) * 3 + k] = s / sx / sy; } return { w, h, d }; };
const median = (a) => a.slice().sort((x, y) => x - y)[a.length >> 1];

// The wall: 4 m wide, looked at straight from 4 m, 128 pixels wide. A picture of 256 dots repeated u times gives 2u dots a pixel.
const WALL = { eye: [0, 0, 4], target: [0, 0, 0], up: [0, 1, 0], fov: 2 * Math.atan(.5) * 180 / Math.PI }, repeatFor = (level, size = 256, px = 128) => 2 ** level * px / size;
// The floor: y = 0, 24 dots a metre, looked at from 1 m above, up to 80 m away.
const DOTS = 24, W = 320, H = 200, eyeAt = (dx = 0, dz = 0) => ({ eye: [dx, 1, dz], target: [dx, .6, dz - 3], up: [0, 1, 0], fov: 50 });
/** log2 of the dots under each floor pixel, by the longer side of its footprint (`short`: by the shorter side), null for the sky or less than 6 pixels under the horizon. */
function footprint(cam, short = false, w = W, h = H) {
  const sub = (a, b) => a.map((v, i) => v - b[i]), unit = (a) => { const l = Math.hypot(...a); return a.map((v) => v / l); }, cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
  const f = unit(sub(cam.target, cam.eye)), r = unit(cross(f, cam.up)), u = cross(r, f), t = Math.tan(cam.fov * Math.PI / 360), out = Array(w * h).fill(null);
  const ground = (x, y) => { const a = (x / w * 2 - 1) * t * w / h, b = (1 - y / h * 2) * t, d = f.map((v, i) => v + r[i] * a + u[i] * b); if (d[1] >= 0) return null; const k = -cam.eye[1] / d[1]; return [(cam.eye[0] + d[0] * k) * DOTS, (cam.eye[2] + d[2] * k) * DOTS]; };
  for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) { if (!ground(x + .5, y - 5.5)) continue; const [a, b, c, d, at] = [ground(x, y + .5), ground(x + 1, y + .5), ground(x + .5, y), ground(x + .5, y + 1), ground(x + .5, y + .5)]; if (Math.abs(at[0]) > 38 * DOTS || at[1] < -78 * DOTS) continue; out[y * w + x] = Math.log2((short ? Math.min : Math.max)(Math.hypot(b[0] - a[0], b[1] - a[1]), Math.hypot(d[0] - c[0], d[1] - c[1]))); }
  return out;
}

/** What a perfect picture of the checker floor shows: the share of white under every wanted pixel, from 8 x 16 places in it. */
function perfect(cam, side, want, inside, w = W, h = H) {
  const t = Math.tan(cam.fov * Math.PI / 360), q = Math.atan2(cam.target[1] - cam.eye[1], 3), c = Math.cos(q), s = Math.sin(q), out = new Float64Array(w * h); // looks along -z, tipped by q
  want.forEach((l, i) => { if (l === null || !inside(l)) return; const x = i % w, y = Math.floor(i / w); let on = 0; for (let j = 0; j < 16; j++) for (let k = 0; k < 8; k++) { const a = ((x + (k + .5) / 8) / w * 2 - 1) * t * w / h, b = (1 - (y + (j + .5) / 16) / h * 2) * t, down = -(s + b * c), far = cam.eye[1] / down, X = (cam.eye[0] + a * far + 40) * DOTS, Z = (2 - (cam.eye[2] - (c - b * s) * far)) * DOTS; on += (Math.floor(X / side) + Math.floor(-Z / side)) & 1; } out[i] = on / 128; }); return out;
}

// ---- The pages
const HTML = (script) => `<!doctype html><html lang=en><meta charset=utf-8><title>Acceptance 23</title><link rel=stylesheet href=/scene/scene.css><link rel=stylesheet href=/page.css><div id=root></div><script type=module src=${script}></script></html>`;
const CSS = 'html,body{margin:0;height:100%}body{--bg:#fbf8f1;--side:#f0eadd;--card:#fff;--text:#1e2126;--muted:#5b5f67;--line:#1e212617;--accent:#ffc53d;--on-accent:#1b1d21;--focus:#00798f;--ok:#1d6b45;--wait:#7a5200;--problem:#a92b26;--accent-edge:#8a5f00;color-scheme:light}#root{height:100vh}#root:empty{display:none}';
const COMMON = `
const T = window.T = { errors: [] }; addEventListener('error', (e) => T.errors.push(String(e.message))); addEventListener('unhandledrejection', (e) => T.errors.push(String(e.reason?.stack || e.reason)));
const need = async (n, ...names) => { let m; try { m = await import('/scene/' + n + '.mjs'); } catch (e) { throw new Error('scene/' + n + '.mjs is missing or cannot be used: ' + e.message); } for (const k of names) if (m[k] === undefined) throw new Error('scene/' + n + '.mjs has no ' + k); return m; };
const b64 = (a) => { const u = new Uint8Array(a.buffer, a.byteOffset, a.byteLength); let s = ''; for (let i = 0; i < u.length; i += 32768) s += String.fromCharCode(...u.subarray(i, i + 32768)); return btoa(s); }, raw = (s) => Uint8Array.from(atob(s), (c) => c.charCodeAt(0));`;
const ENGINE = COMMON + `
try {
  // Remembers every flat texture that is filled from memory or from a picture
  const filled = [], proto = WebGL2RenderingContext.prototype;
  for (const [n, at] of [['texSubImage2D', 4], ['texImage2D', 3]]) { const old = proto[n]; proto[n] = function (...a) { old.apply(this, a); const s = a[a.length - 1]; if (T.own || a[0] !== this.TEXTURE_2D || a[1] !== 0 || !s || typeof s !== 'object') return; const wh = a.length >= 9 ? [a[at], a[at + 1]] : [s.width, s.height]; filled.push({ t: this.getParameter(this.TEXTURE_BINDING_2D), w: wh[0], h: wh[1] }); }; }
  const { createRenderer } = await need('gl', 'createRenderer'), canvas = document.createElement('canvas'); document.body.append(canvas);
  const R = createRenderer(canvas, {}); if (!R) throw new Error('createRenderer gave nothing: no WebGL2 in this Chrome'); const gl = canvas.getContext('webgl2');
  const quad = (p, n, uv) => ({ pos: new Float32Array(p.flat()), nor: new Float32Array([...n, ...n, ...n, ...n]), uv: new Float32Array(uv), idx: new Uint32Array([0, 1, 2, 0, 2, 3]), groups: [{ start: 0, count: 6, mat: 'm' }] }), I = [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1];
  T.size = (w, h, dpr = 1) => { canvas.style.cssText = 'width:' + w + 'px;height:' + h + 'px'; R.resize(w, h, dpr); };
  T.show = ({ shape = 'wall', u = 1, v = u, pic, filter = 'mip' }) => {
    const mesh = shape === 'wall' ? quad([[-2, -2, 0], [2, -2, 0], [2, 2, 0], [-2, 2, 0]], [0, 0, 1], [0, 0, u, 0, u, v, 0, v]) : quad([[-40, 0, 2], [40, 0, 2], [40, 0, -80], [-40, 0, -80]], [0, 1, 0], [0, 0, 80 * u, 0, 80 * u, 82 * u, 0, 82 * u]);
    if (pic && pic.d) T.pic = { width: pic.w, height: pic.h, data: raw(pic.d) }; const on = pic !== null;
    R.setScene([{ id: 'q', mesh, mat: 'm', matrix: I }], { m: { color: [1, 1, 1], alpha: 1, metal: 0, rough: 1, emit: 0, double: true, wrap: 'repeat', filter, map: on ? 'p' : null } }, on ? { p: T.pic } : {}, { intensity: 0, lights: [{ type: 'sun', direction: shape === 'wall' ? [0, 0, -1] : [0, -1, 0], color: [1, 1, 1], intensity: 2 }] }); };
  const O = { mode: 'solid', aa: 'off', skybox: false, shadows: false, effects: false, tone: false, dither: false, background: [0, 0, 0, 1] };
  T.take = (cam, o = {}, c = {}) => { if (R.render(cam, { ...O, ...o }) === false) throw new Error('nothing was drawn'); const p = R.capture({ w: canvas.width, h: canvas.height, depth: 16, ...c }); if (!p) throw new Error('capture gave nothing'); return { w: p.width, h: p.height, max: p.data.BYTES_PER_ELEMENT === 2 ? 65535 : 255, data: b64(p.data), error: gl.getError() }; };
  const find = (w, h) => { const x = filled.filter((f) => f.w === w && f.h === h && gl.isTexture(f.t)).at(-1); if (!x) throw new Error('the engine filled no texture of ' + w + ' x ' + h + '; it filled ' + JSON.stringify(filled.map((f) => [f.w, f.h]))); return x.t; };
  /** Every level as the chip holds it, with its true size: dots outside a level stay as they were in the buffer. */
  T.levels = (w, h) => { const t = find(w, h), f = gl.createFramebuffer(), was = gl.getParameter(gl.FRAMEBUFFER_BINDING), out = []; gl.bindFramebuffer(gl.FRAMEBUFFER, f); gl.pixelStorei(gl.PACK_ALIGNMENT, 1);
    for (let l = 0; l < 16; l++) { gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, t, l); if (gl.checkFramebufferStatus(gl.FRAMEBUFFER) !== gl.FRAMEBUFFER_COMPLETE) break;
      const W = Math.max(1, w >> l) + 2, H = Math.max(1, h >> l) + 2, a = new Uint8Array(W * H * 4).fill(7), b = new Uint8Array(W * H * 4).fill(9); gl.readPixels(0, 0, W, H, gl.RGBA, gl.UNSIGNED_BYTE, a); gl.readPixels(0, 0, W, H, gl.RGBA, gl.UNSIGNED_BYTE, b); const real = (x, y) => { const i = (y * W + x) * 4; return a[i] === b[i]; }; let rw = 0, rh = 0; while (rw < W && real(rw, 0)) rw++; while (rh < H && real(0, rh)) rh++;
      const d = new Uint8Array(rw * rh * 4); for (let y = 0; y < rh; y++) d.set(a.subarray(y * W * 4, (y * W + rw) * 4), y * rw * 4); out.push({ w: rw, h: rh, data: b64(d) }); }
    gl.bindFramebuffer(gl.FRAMEBUFFER, was); gl.deleteFramebuffer(f); while (gl.getError()); return out; };
  /** Paints level l in one grey. Only the texture on the chip changes; the engine does not know. */
  T.stain = (w, h, greys) => { const t = find(w, h), unit = gl.getParameter(gl.ACTIVE_TEXTURE); gl.activeTexture(gl.TEXTURE0); const was = gl.getParameter(gl.TEXTURE_BINDING_2D), al = gl.getParameter(gl.UNPACK_ALIGNMENT); gl.bindTexture(gl.TEXTURE_2D, t); gl.pixelStorei(gl.UNPACK_ALIGNMENT, 1); T.own = true;
    try { greys.forEach((g, l) => { const a = Math.max(1, w >> l), b = Math.max(1, h >> l), d = new Uint8Array(a * b * 4).fill(g); for (let i = 3; i < d.length; i += 4) d[i] = 255; gl.texSubImage2D(gl.TEXTURE_2D, l, 0, 0, a, b, gl.RGBA, gl.UNSIGNED_BYTE, d); }); } finally { T.own = false; } gl.bindTexture(gl.TEXTURE_2D, was); gl.pixelStorei(gl.UNPACK_ALIGNMENT, al); gl.activeTexture(unit); const e = gl.getError(); if (e) throw new Error('the levels could not be painted: WebGL error ' + e); };
  T.lose = async () => { const x = gl.getExtension('WEBGL_lose_context'), on = (n) => new Promise((f, g) => { canvas.addEventListener(n, f, { once: true }); setTimeout(() => g(new Error('no ' + n)), 10000); }); let e = on('webglcontextlost'); x.loseContext(); await e; filled.length = 0; await new Promise((f) => setTimeout(f, 50)); e = on('webglcontextrestored'); x.restoreContext(); await e; await new Promise((f) => setTimeout(f, 100)); };
} catch (e) { T.fatal = e.message; }
T.ready = true;`;
const DESK = COMMON + `
try {
  const { openScene } = await need('ui', 'openScene'), { apply, emptyScene, makeAsset } = await need('model', 'apply', 'emptyScene', 'makeAsset'), { encodePNG } = await need('codec', 'encodePNG');
  T.start = async (pic) => { const set = (id, path, value) => ({ op: 'set', id, path, value }), add = (type, id, value) => ({ op: 'add', type, id, value });
    const edits = [set('camera', 'eye', [0, 1, 0]), set('camera', 'target', [0, .6, -3]), set('camera', 'fov', 50), set('look', 'bloom', 0), set('look', 'grain', 0), add('asset', 'tiles', makeAsset('image/png', await encodePNG(raw(pic.d), pic.w, pic.h))), add('material', 'm1', { name: 'Tiles', color: [1, 1, 1], rough: 1, metal: 0, map: 'tiles' }), add('object', 'o1', { name: 'Floor', kind: 'mesh', mat: 'm1', source: { shape: 'plane', w: 60, d: 60 }, transform: { t: [0, 0, -28], r: [0, 0, 0], s: [1, 1, 1] } })];
    T.ui = openScene(document.getElementById('root'), { scene: apply(emptyScene('Floor'), edits).scene, save: async () => ({ revision: 1 }), exportFile: async () => ({}), importFile: async () => null, artifactTexture: async () => null }); };
  const seen = (e) => e.getClientRects().length > 0, name = (e) => (e.getAttribute('aria-label') || e.labels?.[0]?.textContent || e.textContent || '').trim();
  T.press = (n) => { const e = [...document.querySelectorAll('button,summary,[role=tab],[role=menuitem],[role=treeitem],.sc-row')].filter(seen).find((x) => name(x) === n || x.textContent.trim() === n); if (!e) return false; e.scrollIntoView({ block: 'nearest' }); const b = e.getBoundingClientRect(), x = b.x + b.width / 2, y = b.y + b.height / 2, top = document.elementFromPoint(x, y); return top && (e.contains(top) || top.contains(e)) ? { x, y } : { covered: top?.outerHTML.slice(0, 120) || 'outside the window' }; };
  const select = (n) => [...document.querySelectorAll('select')].filter(seen).find((e) => name(e).startsWith(n));
  T.options = (n) => { const e = select(n); return e ? { value: e.value, all: [...e.options].map((o) => [o.value, o.textContent]) } : null; };
  T.choose = (n, v) => { const e = select(n); e.value = v; e.dispatchEvent(new Event('change', { bubbles: true })); };
  T.box = () => { const b = document.querySelector('#root canvas').getBoundingClientRect(); return { x: b.x, y: b.y, w: b.width, h: b.height }; };
  T.words = () => document.getElementById('root').innerText;
} catch (e) { T.fatal = e.message; }
T.ready = true;`;

// ---- A server on this machine only, a browser of our own
let server, base, child, home, sock, send, failed;
before(async () => {
  const own = { '/engine': ['text/html', HTML('/engine.mjs')], '/desk': ['text/html', HTML('/desk.mjs')], '/engine.mjs': ['text/javascript', ENGINE], '/desk.mjs': ['text/javascript', DESK], '/page.css': ['text/css', CSS] }, kinds = { '.mjs': 'text/javascript', '.css': 'text/css' };
  try {
    server = createServer(async (q, a) => { const path = new URL(q.url, 'http://x').pathname; try { const o = own[path], kind = o ? o[0] : /^\/scene\/[\w.-]+$/.test(path) && kinds[extname(path)]; if (!kind) throw 0; const body = o ? o[1] : await readFile(join(root, path)); a.writeHead(200, { 'content-type': kind, 'cache-control': 'no-store' }); a.end(body); } catch { a.writeHead(404); a.end(); } });
    await new Promise((f) => server.listen(0, '127.0.0.1', f)); base = 'http://127.0.0.1:' + server.address().port;
    if (!existsSync(EXE)) throw new Error('there is no Chrome at ' + EXE); home = await mkdtemp(join(tmpdir(), 'denbox-a23-'));
    child = spawn(EXE, ['--headless=new', '--use-mock-keychain', '--password-store=basic', '--user-data-dir=' + home, '--remote-debugging-port=0', '--no-first-run', '--no-default-browser-check', '--disable-extensions', '--disable-background-networking', '--disable-component-update', '--disable-sync', '--mute-audio', '--force-color-profile=srgb', '--window-size=1280,800', 'about:blank'], { stdio: ['ignore', 'ignore', 'pipe'] });
    const at = await new Promise((yes, no) => { let s = ''; const late = setTimeout(() => no(new Error('Chrome did not answer: ' + s.slice(-300))), 30000); child.on('error', no); child.stderr.on('data', (d) => { s += d; const m = /ws:\/\/\S+/.exec(s); if (m) { clearTimeout(late); yes(m[0]); } }); child.once('exit', () => { clearTimeout(late); no(new Error('Chrome ended: ' + s.slice(-300))); }); });
    sock = new WebSocket(at); await new Promise((f, g) => { sock.onopen = f; sock.onerror = () => g(new Error('no connection to Chrome')); }); let next = 0; const due = new Map();
    sock.onmessage = (e) => { const m = JSON.parse(e.data); if (!m.id || !due.has(m.id)) return; const [yes, no] = due.get(m.id); due.delete(m.id); m.error ? no(new Error(m.error.message)) : yes(m.result); };
    send = (method, params = {}, sessionId) => new Promise((yes, no) => { const id = ++next, late = setTimeout(() => { due.delete(id); no(new Error(method + ' had no answer in 90 s')); }, 90000); due.set(id, [(v) => { clearTimeout(late); yes(v); }, (v) => { clearTimeout(late); no(v); }]); sock.send(JSON.stringify({ id, method, params, sessionId })); });
  } catch (e) { failed = e; }
});
after(async () => {
  sock?.close(); if (child?.pid && child.exitCode === null && child.signalCode === null) { const gone = new Promise((f) => child.once('exit', f)); child.kill('SIGTERM'); await Promise.race([gone, wait(5000)]); if (child.exitCode === null && child.signalCode === null) { child.kill('SIGKILL'); await gone; } }
  if (home) await rm(home, { recursive: true, force: true, maxRetries: 5, retryDelay: 200 }); server?.closeAllConnections(); server?.close();
});
async function open(path) {
  if (failed) throw new Error('Headless Chrome is needed for this check and did not run: ' + failed.message);
  const { targetId } = await send('Target.createTarget', { url: 'about:blank' }), { sessionId } = await send('Target.attachToTarget', { targetId, flatten: true }), cmd = (m, p) => send(m, p, sessionId); await cmd('Page.enable'); await cmd('Runtime.enable');
  const p = { close: () => send('Target.closeTarget', { targetId }), cmd,
    js: async (code, ...a) => { const expression = a.length ? `(${code})(${a.map((x) => JSON.stringify(x)).join(',')})` : code, r = await cmd('Runtime.evaluate', { expression, awaitPromise: true, returnByValue: true }); if (r.exceptionDetails) throw new Error(r.exceptionDetails.exception?.description || r.exceptionDetails.text); return r.result.value; },
    until: async (code, what, ms = 30000) => { const end = Date.now() + ms; while (!await p.js(code).catch(() => false)) { if (Date.now() > end) throw new Error(`Waited ${ms / 1000} s in vain for ${what}; errors on the page: ${await p.js('JSON.stringify(window.T?.errors)').catch(() => '?')}`); await wait(60); } } };
  await cmd('Emulation.setDeviceMetricsOverride', { width: 1280, height: 800, deviceScaleFactor: 1, mobile: false }); await cmd('Page.navigate', { url: base + path }); await p.until('!!(window.T&&T.ready)', 'the test page'); const bad = await p.js('T.fatal||""'); if (bad) throw new Error(bad); return p;
}
const using = async (path, run) => { const p = await open(path); try { const r = await run(p); assert.deepEqual(await p.js('T.errors'), [], 'errors on the page'); return r; } finally { await p.close().catch(() => {}); } };

// ---- What the page gives, as linear numbers
const send_ = (pic) => pic && { w: pic.w, h: pic.h, d: b64(pic.d) }, show = (p, o) => p.js('T.show', { ...o, ...(o.pic ? { pic: send_(o.pic) } : {}) });
async function take(p, cam, o = {}, c = {}) { const r = await p.js('T.take', cam, o, c), b = Buffer.from(r.data, 'base64'), v = r.max === 65535 ? new Uint16Array(new Uint8Array(b).buffer) : b; assert.equal(r.error, 0, 'WebGL error ' + r.error); return { w: r.w, h: r.h, v: Float64Array.from(v, (x, i) => i % 4 === 3 ? x / r.max : linear(x / r.max)) }; }
/** How bright the picture on a surface is, 0 to 1, free of light and lens: measured against the same view with a white and a black picture. */
async function scale(p, o, cam) { const [w, b] = [await (await show(p, { ...o, pic: plain(2, 255) }), take(p, cam)), await (await show(p, { ...o, pic: plain(2, 0) }), take(p, cam))]; const mid = ((w.h * .75 | 0) * w.w + (w.w >> 1)) * 4; assert.ok(w.v[mid] - b.v[mid] > .1 && w.v[mid] < .999, `the light does not suit this check: white ${w.v[mid]}, black ${b.v[mid]}`); return (q, i, k = 0) => (q.v[i * 4 + k] - b.v[i * 4 + k]) / (w.v[i * 4 + k] - b.v[i * 4 + k]); }
const middle = (p) => (p.h >> 1) * p.w + (p.w >> 1), GREYS = (n) => Array.from({ length: n }, (_, i) => Math.round(display(i / (n - 1)) * 255));
const hue = (q, i) => { const c = [0, 1, 2].map((k) => q.v[i * 4 + k]), m = Math.max(...c); return m < 1e-4 ? [0, 0, 0] : c.map((x) => x / m); }, far = (a, b) => Math.hypot(...a.map((v, k) => v - b[k]));
/** The colour of every level in the debug view, learned from a white wall whose dots per pixel are exactly 1, 2, 4 ... */
async function palette(p, n = 9) { const out = []; for (let l = 0; l < n; l++) { await show(p, { u: repeatFor(l), pic: l ? undefined : plain(256, 255) }); const q = await take(p, WALL, { mode: 'mip' }); out.push(hue(q, middle(q))); } return out; }
const levelIn = (colours, c) => { let best = 0; colours.forEach((x, i) => { if (far(x, c) < far(colours[best], c) - 1e-3) best = i; }); return far(colours[best], c) < .06 ? best : null; };

// ================ The smaller copies themselves
async function chain(p, pic, exact) {
  const n = levelsOf(pic.w, pic.h), got = await p.js('T.levels', pic.w, pic.h), name = `${pic.w} x ${pic.h}`; assert.deepEqual(got.map((l) => [l.w, l.h]), Array.from({ length: n }, (_, l) => [Math.max(1, pic.w >> l), Math.max(1, pic.h >> l)]), `${name}: the sizes of the levels`);
  let want = { w: pic.w, h: pic.h, d: Float64Array.from({ length: pic.w * pic.h * 3 }, (_, i) => linear(pic.d[Math.floor(i / 3) * 4 + i % 3] / 255)) }, worst = 0; const all = mean(pic), drift = [];
  got.forEach((l, k) => { const d = new Uint8Array(Buffer.from(l.data, 'base64')); if (exact) { if (k) want = half(want); for (let i = 0; i < l.w * l.h; i++) for (let c = 0; c < 3; c++) worst = Math.max(worst, Math.abs(d[i * 4 + c] - display(want.d[i * 3 + c]) * 255)); } drift.push(Math.max(...mean({ w: l.w, h: l.h, d }).map((v, c) => Math.abs(v - all[c])))); });
  return { n, worst, drift: Math.max(...drift), last: [...Buffer.from(got.at(-1).data, 'base64')], all };
}
const noise = (w, h) => { let s = 12345; const r = () => (s = (s * 1103515245 + 12345) % 2147483648) / 2147483648; return paint(w, h, (x, y) => [r() * 255, x < w / 2 ? 255 : r() * 60, (x + y) % 2 ? 255 : 0, 255]); };

test('chain: every level down to one dot exists and is the average of the dots it stands for, in linear light', async (c) => using('/engine', async (p) => {
  await p.js('T.size', 128, 128); for (const [w, h] of [[256, 256], [512, 64], [1, 32], [2, 2], [1, 1]]) { const pic = noise(w, h); await show(p, { pic }); await take(p, WALL); const r = await chain(p, pic, true); c.diagnostic(`${w} x ${h}: ${r.n} levels, worst dot ${r.worst.toFixed(1)} of 255 away, average drifts ${r.drift.toFixed(4)}`); assert.ok(r.worst <= 4, `${w} x ${h}: a dot is ${r.worst.toFixed(1)} of 255 away from the average`); assert.ok(r.drift < .015, `${w} x ${h}: the average drifts by ${r.drift}`); }
  // A fine black and white pattern averages to 188 on the screen; 128 would mean that screen values were averaged
  const pic = checker(256, 1); await show(p, { pic }); await take(p, WALL); const r = await chain(p, pic, true); assert.ok(Math.abs(r.last[0] - 188) <= 2, `black and white average to ${r.last[0]}, must be 188`);
}));

test('chain: pictures whose sides are no powers of two get a whole chain too', async (c) => using('/engine', async (p) => {
  await p.js('T.size', 128, 128); for (const [w, h] of [[300, 140], [640, 427], [100, 6]]) { const pic = noise(w, h); await show(p, { pic }); await take(p, WALL); const r = await chain(p, pic, false); c.diagnostic(`${w} x ${h}: ${r.n} levels, average drifts ${r.drift.toFixed(4)}`); assert.ok(r.drift < .06, `${w} x ${h}: the average drifts by ${r.drift}`);
    // The average alone would let a scrambled or flat level pass: every dot of a slow ramp must be the average of its own part of the picture
    const ramp = paint(w, h, (x, y) => [display((x + .5) / w) * 255, display((y + .5) / h) * 255, 0, 255].map(Math.round)); await show(p, { pic: ramp }); await take(p, WALL); const got = await p.js('T.levels', w, h); let worst = 0;
    got.forEach((l) => { const d = Buffer.from(l.data, 'base64'); for (let y = 0; y < l.h; y++) for (let x = 0; x < l.w; x++) { const i = (y * l.w + x) * 4; worst = Math.max(worst, (Math.abs(linear(d[i] / 255) - (x + .5) / l.w) - .01) * l.w, (Math.abs(linear(d[i + 1] / 255) - (y + .5) / l.h) - .01) * l.h); } });
    c.diagnostic(`${w} x ${h}: a ramp is at most ${worst.toFixed(2)} dots of its level out of place`); assert.ok(worst < 1, `${w} x ${h}: a dot stands ${worst.toFixed(2)} dots from its place`); }
}));

test('chain: an odd side (255, 511, 1023) must not lose part of the picture from afar', async (c) => using('/engine', async (p) => {
  await p.js('T.size', 128, 128); const bad = []; for (const n of [255, 511, 1023]) { const pic = paint(n, n, (x) => { const v = x < n / 2 ? 255 : 0; return [v, v, v, 255]; }); await show(p, { pic }); await take(p, WALL); const r = await chain(p, pic, false), v = linear(r.last[0] / 255); c.diagnostic(`${n} x ${n}, left half white, right half black: the last level is ${v.toFixed(2)}, the picture ${r.all[0].toFixed(2)}`); if (Math.abs(v - r.all[0]) > .1) bad.push(n); }
  assert.deepEqual(bad, [], 'sides for which a picture that is half white and half black does not become grey from afar');
}));

test('chain: a new picture and a lost graphics chip both give a new chain, never an old one', async () => using('/engine', async (p) => {
  await p.js('T.size', 128, 128); const o = { u: repeatFor(9) }, bright = await scale(p, o, WALL), seen = async () => { const q = await take(p, WALL); return bright(q, middle(q)); };
  await show(p, { ...o, pic: plain(256, 255) }); assert.ok(Math.abs(await seen() - 1) < .02, 'white from afar'); await show(p, { ...o, pic: checker(256, 2) }); const v = await seen(); assert.ok(Math.abs(v - .5) < .02, `after changing the picture the distance shows ${v.toFixed(3)}, must be .5`);
  await p.js('T.lose()'); await show(p, o); const w = await seen(); assert.ok(Math.abs(w - .5) < .02, `after losing the chip the distance shows ${w.toFixed(3)}, must be .5`); const r = await chain(p, checker(256, 2), true); assert.ok(r.worst <= 4, 'the chain after recovery is wrong by ' + r.worst);
}));

test('chain: see-through dots do not bleed their hidden colour into the distance', async (c) => using('/engine', async (p) => {
  await p.js('T.size', 128, 128); await show(p, { u: repeatFor(4), pic: paint(256, 256, (x, y) => (x + y) % 2 ? [255, 0, 0, 255] : [0, 255, 0, 0]) }); const q = await take(p, WALL, { background: null }, { transparent: true, depth: 8 }), i = middle(q) * 4, [r, g, , a] = q.v.slice(i, i + 4);
  c.diagnostic(`red ${r.toFixed(3)}, green ${g.toFixed(3)}, opacity ${a.toFixed(3)}`); assert.ok(r > .1, 'nothing red is left'); assert.ok(g < r * .03, `hidden green shows: ${g.toFixed(3)} beside red ${r.toFixed(3)}`); assert.ok(Math.abs(a - .5) < .03, `opacity ${a.toFixed(3)}, must be .5`);
}));

// ================ Which copy is used
/** Which level the chip took, from levels painted in greys: a number with a fraction when two levels are mixed. */
async function stained(p, o, cam, size = [256, 256], opts = {}) { const n = levelsOf(...size), bright = await scale(p, o, cam), pic = plain(1, 255); await show(p, { ...o, pic: paint(...size, () => [...pic.d]) }); await take(p, cam); await p.js('T.stain', ...size, GREYS(n)); const q = await take(p, cam, opts); return { q, at: (i) => bright(q, i) * (n - 1) }; }

test('levels: 1, 2, 4 ... dots a pixel take level 0, 1, 2 ..., and each has a colour of its own', async (c) => using('/engine', async (p) => {
  await p.js('T.size', 128, 128); const colours = await palette(p), same = []; for (let i = 0; i < 9; i++) for (let j = 0; j < i; j++) if (far(colours[i], colours[j]) < .1) same.push([j, i]);
  c.diagnostic('levels with one colour between them: ' + JSON.stringify(same)); assert.deepEqual(same.filter(([, i]) => i < 7), [], 'levels 0 to 6 must be told apart');
  for (let l = 0; l < 9; l++) { const s = await stained(p, { u: repeatFor(l) }, WALL), v = s.at(middle(s.q)); assert.ok(Math.abs(v - l) < .15, `${2 ** l} dots a pixel must take level ${l}, the chip took ${v.toFixed(2)}`); }
  for (const l of [-3, -1, 12]) { const s = await stained(p, { u: repeatFor(l) }, WALL), v = s.at(middle(s.q)), want = Math.max(0, Math.min(8, l)); assert.ok(Math.abs(v - want) < .15, `2^${l} dots a pixel must take level ${want}, the chip took ${v.toFixed(2)}`); await show(p, { u: repeatFor(l) }); const q = await take(p, WALL, { mode: 'mip' }); assert.ok(far(hue(q, middle(q)), colours[want]) < .06, `the debug view does not show level ${want} for 2^${l} dots a pixel`); }
  // Between two levels: any valid filter takes one of the two or a mixture
  for (const l of [1.5, 3.25, 4.75]) { const s = await stained(p, { u: repeatFor(l) }, WALL), v = s.at(middle(s.q)); c.diagnostic(`2^${l} dots a pixel: the chip took ${v.toFixed(2)}`); assert.ok(v > Math.floor(l) - .15 && v < Math.ceil(l) + .15, `2^${l} dots a pixel must take level ${Math.floor(l)} or ${Math.ceil(l)}, the chip took ${v.toFixed(2)}`); }
}));

test('levels: the size of the picture counts, and a small picture ends at its own last level', async (c) => using('/engine', async (p) => {
  await p.js('T.size', 128, 128); const colours = await palette(p), bad = [];
  for (const [w, h, l, want] of [[64, 64, 2, 2], [64, 64, 5, 5], [1024, 1024, 3, 3], [1024, 1024, 1, 1], [16, 16, 7, 4], [4, 4, 5, 2], [512, 128, 3, 3]]) {
    const o = { u: repeatFor(l, w), v: repeatFor(l, h) }, s = await stained(p, o, WALL, [w, h]), v = s.at(middle(s.q)); assert.ok(Math.abs(v - want) < .15, `${w} x ${h}, 2^${l} dots a pixel: the chip took ${v.toFixed(2)}, must be ${want}`);
    await show(p, { ...o, pic: paint(w, h, () => [255, 255, 255, 255]) }); const q = await take(p, WALL, { mode: 'mip' }), shown = levelIn(colours, hue(q, middle(q))); if (shown !== want) bad.push(`${w} x ${h}: shown ${shown}, must be ${want}`); }
  assert.deepEqual(bad, []);
}));

test('levels: on a picture squeezed in one direction the debug view names the level the chip really took', async (c) => using('/engine', async (p) => {
  // Filtering along the slope (anisotropic) may take any level from the shorter to the longer side; the view must show that one, not the longer side
  await p.js('T.size', 128, 128); const colours = await palette(p), bad = [];
  for (const [a, b] of [[1, 4], [5, 2], [0, 6]]) { const o = { u: repeatFor(a), v: repeatFor(b) }, s = await stained(p, o, WALL), v = s.at(middle(s.q)); assert.ok(v > Math.min(a, b) - .15 && v < Math.max(a, b) + .15, `the chip took ${v.toFixed(2)}, outside ${a} to ${b}`);
    await show(p, { ...o, pic: plain(256, 255) }); const q = await take(p, WALL, { mode: 'mip' }), l = levelIn(colours, hue(q, middle(q))); c.diagnostic(`2^${a} by 2^${b} dots a pixel: taken ${v.toFixed(2)}, shown ${l}`); if (l === null || Math.abs(l - v) > 1) bad.push(`2^${a} by 2^${b}: shown ${l}, taken ${v.toFixed(2)}`); }
  assert.deepEqual(bad, []);
}));

test('levels: twice the display scale takes one level finer, and the debug view says so', async () => using('/engine', async (p) => {
  await p.js('T.size', 128, 128); const colours = await palette(p); for (const l of [2, 5]) { await p.js('T.size', 128, 128, 2); const s = await stained(p, { u: repeatFor(l) }, WALL), v = s.at(middle(s.q)); assert.equal(s.q.w, 256); assert.ok(Math.abs(v - (l - 1)) < .15, `at 2x the chip took ${v.toFixed(2)}, must be ${l - 1}`); const q = await take(p, WALL, { mode: 'mip' }); assert.equal(levelIn(colours, hue(q, middle(q))), l - 1); }
}));

test('levels: on a receding floor the debug view names the level the chip really took at every pixel', async (c) => using('/engine', async (p) => {
  await p.js('T.size', 128, 128); const colours = await palette(p); await p.js('T.size', W, H); const cam = eyeAt(), want = footprint(cam), least = footprint(cam, true), o = { shape: 'floor', u: DOTS / 256 }, s = await stained(p, o, cam);
  await show(p, { ...o, pic: plain(256, 255) }); const d = await take(p, cam, { mode: 'mip' }), off = [], wrong = []; let judged = 0; const kinds = new Set(), real = new Set(), unknown = [];
  want.forEach((w, i) => { if (w === null) return; const took = s.at(i), clip = (v) => Math.max(0, Math.min(8, v)), l = levelIn(colours, hue(d, i)); off.push(Math.max(0, clip(least[i]) - took, took - clip(w))); judged++; if (l === null) return unknown.push(i); kinds.add(l); if (Math.abs(took - Math.round(took)) < .1) real.add(Math.min(7, Math.round(took))); if (Math.abs(l - took) > 1 && !(l >= 7 && took > 6)) wrong.push(`${i % W}, ${Math.floor(i / W)}: shown ${l}, taken ${took.toFixed(2)}`); });
  // Filtering along the slope (anisotropic) may take any level between the shorter and the longer side of the footprint
  off.sort((a, b) => a - b); c.diagnostic(`${judged} floor pixels; taken level outside what arithmetic allows: 95% within ${off[Math.floor(off.length * .95)].toFixed(2)}; ${wrong.length} shown more than one level wrong, first ${wrong[0]}; shown levels ${[...kinds].sort()}`);
  assert.ok(judged > 15000); assert.ok(off[Math.floor(off.length * .95)] < .3, 'the chip does not take the levels that arithmetic asks for'); assert.ok(unknown.length < judged * .005, `${unknown.length} floor pixels have the colour of no level`); assert.ok(wrong.length < judged * .005, `${wrong.length} of ${judged} pixels show a wrong level, first ${wrong[0]}`); assert.ok(real.size >= 4, 'levels taken: ' + [...real]); assert.deepEqual([...real].filter((l) => !kinds.has(l)), [], 'levels the chip took that the view never shows');
  let before = 9; for (let y = 0; y < H; y++) { const i = y * W + (W >> 1), l = want[i] === null ? null : levelIn(colours, hue(d, i)); if (l === null) continue; assert.ok(l <= before, `the level rises towards the viewer in row ${y}`); before = l; }
}));

for (const filter of ['linear', 'nearest']) test(`levels: with filtering "${filter}" only level 0 is used, and the debug view must not claim others`, async () => using('/engine', async (p) => {
  await p.js('T.size', 128, 128); const colours = await palette(p), o = { u: repeatFor(4), filter }, s = await stained(p, o, WALL), v = s.at(middle(s.q)); assert.ok(Math.abs(v) < .15, `the chip took level ${v.toFixed(2)}`);
  await show(p, { ...o, pic: plain(256, 255) }); const q = await take(p, WALL, { mode: 'mip' }), l = levelIn(colours, hue(q, middle(q))); assert.equal(l, 0, `the chip took level 0, the debug view shows level ${l}`);
}));

test('levels: a surface without a picture claims no level', async () => using('/engine', async (p) => {
  await p.js('T.size', 128, 128); const colours = await palette(p); await show(p, { pic: null }); const q = await take(p, WALL, { mode: 'mip' }), l = levelIn(colours.slice(0, 7), hue(q, middle(q))); assert.equal(l, null, `it is shown as level ${l}`);
}));

// ================ Less flicker far away
test('shimmer: small steps of the camera make the far pattern flicker without the chain and leave it calm with it', async (c) => using('/engine', async (p) => {
  await p.js('T.size', W, H); const o = { shape: 'floor', u: DOTS / 256 }, cam0 = eyeAt(), want = footprint(cam0), bright = await scale(p, o, cam0), pic = checker(256, 4), frames = 12, res = {}; // squares of 4 dots: gone from level 3 on
  const bands = { near: (l) => l < -.2, middle: (l) => l > 1 && l <= 3, far: (l) => l > 3.6 };
  const ideal = Array.from({ length: frames }, (_, k) => perfect(eyeAt(k * .0137, -k * .0091), 4, want, () => true)), still = {};
  for (const [name, inside] of Object.entries(bands)) { let sum = 0, n = 0; want.forEach((l, i) => { if (l === null || !inside(l)) return; const a = ideal.reduce((x, f) => x + f[i], 0) / frames; sum += ideal.reduce((x, f) => x + (f[i] - a) ** 2, 0) / frames; n++; }); still[name] = Math.sqrt(sum / n); }
  c.diagnostic(`the perfect picture itself: flicker near ${still.near.toFixed(3)}, middle ${still.middle.toFixed(3)}, far ${still.far.toFixed(4)}`);
  for (const filter of ['nearest', 'linear', 'mip']) {
    await show(p, { ...o, pic, filter }); const shots = []; for (let k = 0; k < frames; k++) { const q = await take(p, eyeAt(k * .0137, -k * .0091)); shots.push(Float64Array.from({ length: W * H }, (_, i) => want[i] === null ? 0 : bright(q, i))); }
    const r = res[filter] = { first: shots[0], off: 0 }; { let n = 0; ideal.forEach((d, k) => want.forEach((l, i) => { if (l !== null && bands.far(l)) { r.off += (shots[k][i] - d[i]) ** 2; n++; } })); r.off = Math.sqrt(r.off / n); } for (const [name, inside] of Object.entries(bands)) { let e = 0, k_ = 0; ideal.forEach((d, k) => want.forEach((l, i) => { if (l !== null && inside(l)) { e += (shots[k][i] - d[i]) ** 2; k_++; } })); r[name + 'Off'] = Math.sqrt(e / k_); let sum = 0, m = 0, n = 0; want.forEach((l, i) => { if (l === null || !inside(l)) return; const a = shots.reduce((x, f) => x + f[i], 0) / frames; sum += shots.reduce((x, f) => x + (f[i] - a) ** 2, 0) / frames; m += a; n++; }); assert.ok(n > 1500, `${name}: only ${n} pixels`); r[name] = { flicker: Math.sqrt(sum / n), mean: m / n }; }
    c.diagnostic(`${filter}: flicker near ${r.near.flicker.toFixed(3)}, middle ${r.middle.flicker.toFixed(3)}, far ${r.far.flicker.toFixed(4)}; far brightness ${r.far.mean.toFixed(3)}, away from the perfect picture near ${r.nearOff.toFixed(3)}, middle ${r.middleOff.toFixed(3)}, far ${r.off.toFixed(3)}`); }
  assert.ok(res.linear.far.flicker > .15 && res.nearest.far.flicker > .15, 'without the chain the far floor should flicker, or the test proves nothing');
  assert.ok(res.mip.far.flicker < .06 && res.mip.far.flicker < res.linear.far.flicker * .25, `the far floor still flickers: ${res.mip.far.flicker}`); assert.ok(res.mip.middle.flicker < res.linear.middle.flicker * .75, 'the middle is not calmer');
  assert.ok(Math.abs(res.mip.far.mean - .5) < .02, `far away black and white must become their average .5 in linear light, it is ${res.mip.far.mean}`);
  assert.ok(res.mip.off < .1 && res.mip.off < res.linear.off * .3, `far away the picture is ${res.mip.off.toFixed(3)} from the perfect one, without the chain ${res.linear.off.toFixed(3)}`);
  assert.ok(res.mip.nearOff < .25, `near the viewer the squares themselves are not drawn where they belong: ${res.mip.nearOff.toFixed(3)}`); assert.ok(res.mip.middleOff < .1 && res.mip.middleOff < res.linear.middleOff * .5, `in the middle the picture is ${res.mip.middleOff.toFixed(3)} from the perfect one, without the chain ${res.linear.middleOff.toFixed(3)}`);
  let blur = 0, n = 0; want.forEach((l, i) => { if (l !== null && l < -.2) { blur = Math.max(blur, Math.abs(res.mip.first[i] - res.linear.first[i])); n++; } }); assert.ok(blur < .02, `near the viewer the chain changes the picture by ${blur.toFixed(3)}; it must stay sharp`);
}));

// ================ The workspace, used like a person
function unpng(b) {
  let at = 8, w, h, n; const parts = []; while (at < b.length) { const l = b.readUInt32BE(at), k = b.toString('latin1', at + 4, at + 8), d = b.subarray(at + 8, at + 8 + l); if (k === 'IHDR') { w = d.readUInt32BE(0); h = d.readUInt32BE(4); n = { 2: 3, 6: 4 }[d[9]]; assert.ok(n && d[8] === 8 && !d[12], 'an unexpected kind of PNG'); } if (k === 'IDAT') parts.push(d); at += l + 12; }
  const r = inflateSync(Buffer.concat(parts)), row = w * n, p = new Uint8Array(row * h); for (let y = 0; y < h; y++) { const f = r[y * (row + 1)]; for (let x = 0; x < row; x++) { const a = x >= n ? p[y * row + x - n] : 0, u = y ? p[(y - 1) * row + x] : 0, c = x >= n && y ? p[(y - 1) * row + x - n] : 0, q = a + u - c, pa = Math.abs(q - a), pb = Math.abs(q - u), pc = Math.abs(q - c); p[y * row + x] = r[y * (row + 1) + 1 + x] + [0, a, u, a + u >> 1, pa <= pb && pa <= pc ? a : pb <= pc ? u : c][f]; } }
  return { w, h, at: (x, y) => [0, 1, 2].map((k) => p[(Math.floor(y) * w + Math.floor(x)) * n + k]) };
}
test('workspace: a person can see the chosen levels and switch the smoothing at a distance', async (c) => using('/desk', async (p) => {
  // One picture, 2048 dots wide with squares of 4 dots, over the 60 m floor: 34 dots a metre
  await p.js('T.start', send_(checker(2048, 4))); await p.until('document.querySelector(".sc-root")?.dataset.ready==="1"', 'the first picture'); await wait(1200);
  const photo = async () => { await wait(900); return unpng(Buffer.from((await p.cmd('Page.captureScreenshot', { format: 'png' })).data, 'base64')); }, box = await p.js('T.box()'), press = async (n) => { const at = await p.js('T.press', n); assert.ok(at, `a person cannot find "${n}"`); assert.ok(!at.covered, `"${n}" cannot be clicked, in front of it is ${at.covered}`); for (const type of ['mouseMoved', 'mousePressed', 'mouseReleased']) await p.cmd('Input.dispatchMouseEvent', { type, x: at.x, y: at.y, button: type === 'mouseMoved' ? 'none' : 'left', clickCount: type === 'mouseMoved' ? 0 : 1 }); await wait(350); };
  const escape = async () => { for (const type of ['keyDown', 'keyUp']) await p.cmd('Input.dispatchKeyEvent', { type, key: 'Escape', code: 'Escape', windowsVirtualKeyCode: 27 }); await wait(300); };
  // A column of the floor, from just under the horizon to near the lower edge, and how rough the far part is from dot to dot
  const f = box.h / 2 / Math.tan(25 * Math.PI / 180), horizon = box.y + box.h / 2 - f * (.4 / 3), x0 = box.x + box.w * .4, rough = (q) => { let s = 0, n = 0; for (let y = horizon + 8; y < horizon + 24; y++) for (let x = x0; x < x0 + box.w * .2; x++) { s += Math.abs(q.at(x, y)[1] - q.at(x + 1, y)[1]); n++; } return s / n; };
  // Calm must not mean empty: near the viewer the squares are still there, and far away the brightness is that of the unsmoothed floor
  const part = (q, a, b) => { let m = 0, s = 0, n = 0; for (let y = a; y < b; y++) for (let x = x0; x < x0 + box.w * .2; x++) { const v = linear(q.at(x, y)[1] / 255); m += v; s += v * v; n++; } m /= n; return { mean: m, spread: Math.sqrt(Math.max(0, s / n - m * m)) }; }, still = await photo(), calm = rough(still);
  await press('View'); const as = await p.js('T.options', 'Show as'); assert.ok(as, 'the View menu has no "Show as"'); const mip = as.all.find(([v]) => v === 'mip'); assert.ok(mip, 'the View menu offers no view of the levels: ' + JSON.stringify(as.all)); await p.js('T.choose', 'Show as', 'mip'); await escape();
  const q = await photo(), seen = []; for (let y = horizon + 8; y < box.y + box.h * .7; y += 1) { const v = q.at(x0, y).map((u) => linear(u / 255)), m = Math.max(...v), h = v.map((u) => u / m); if (!seen.some((s) => far(s, h) < .12)) seen.push(h); }
  c.diagnostic(`"${mip[1]}": ${seen.length} colours down one column of the floor; the words "level" or a key beside the picture: ${/level\s*\d|\b0\b.*\b1\b.*\b2\b/i.test(await p.js('T.words()'))}`); assert.ok(seen.length >= 3, `only ${seen.length} level colours on the floor`);
  await press('View'); await p.js('T.choose', 'Show as', 'solid'); await escape();
  await press('Floor'); if (!await p.js('T.options', 'Filtering')) await press('More settings'); const fl = await p.js('T.options', 'Filtering'); assert.ok(fl, 'the finish has no choice of filtering'); assert.equal(fl.value, 'mip', 'a new finish starts with the chain'); await p.js('T.choose', 'Filtering', 'linear');
  const loose = await photo(), wild = rough(loose), nearBy = part(still, box.y + box.h * .55, box.y + box.h * .7), a = part(still, horizon + 8, horizon + 24), b = part(loose, horizon + 8, horizon + 24); c.diagnostic(`near the viewer: mean ${nearBy.mean.toFixed(3)}, spread ${nearBy.spread.toFixed(3)}; far mean ${a.mean.toFixed(3)} with the chain, ${b.mean.toFixed(3)} without`); assert.ok(nearBy.spread > .2, 'near the viewer no squares are left'); assert.ok(Math.abs(a.mean - b.mean) < .15, 'far away the floor changes its brightness'); c.diagnostic(`roughness of the far floor from dot to dot: ${calm.toFixed(1)} with the chain, ${wild.toFixed(1)} without`); assert.ok(wild > 8 && calm < wild * .4, `far floor: ${calm.toFixed(1)} with the chain, ${wild.toFixed(1)} without`);
}));

// Smooth edges: they can be switched on and off, only the dots along an edge change, text stays sharp, and the cost of a frame is measured.
// Run: node --test tests/scene/accept/07.test.mjs
// Expected values come from geometry: how much of each pixel an exact polygon covers. Nothing is taken from the engine.
// A missing module or a missing Chrome is a failure, never a skip.
import test, { before, after } from 'node:test'; import assert from 'node:assert/strict';
import { spawn } from 'node:child_process'; import { createServer } from 'node:http';
import { mkdtemp, readFile, rm } from 'node:fs/promises'; import { tmpdir } from 'node:os'; import { join, resolve, sep } from 'node:path';

const ROOT = resolve(import.meta.dirname, '../../..'), SCENE = join(ROOT, 'scene') + sep;
const N = 256, UNIT = 64;   // picture of N x N; eye 4 m away and 4 m of height in view, so 1 m = 64 pixels in the plane z = 0
const MODES = ['off', 'msaa', 'supersample'], SMOOTH = ['msaa', 'supersample'];

// ---- The pages under test
const PAGE = `
const canvas = document.getElementById('c'); let R, gl;
const T = globalThis.T = { errors: [] }; addEventListener('error', (e) => T.errors.push(e.message)); addEventListener('unhandledrejection', (e) => T.errors.push(String(e.reason)));
const b64 = (a) => { let s = ''; for (let i = 0; i < a.length; i += 32768) s += String.fromCharCode(...a.subarray(i, i + 32768)); return btoa(s); };
const quad = (p, uv = [0, 0, 1, 0, 1, 1, 0, 1]) => ({ pos: new Float32Array(p.flatMap(([x, y]) => [x, y, 0])), nor: new Float32Array([0, 0, 1, 0, 0, 1, 0, 0, 1, 0, 0, 1]), uv: new Float32Array(uv), idx: new Uint32Array([0, 1, 2, 0, 2, 3]), groups: [{ start: 0, count: 6, mat: 'm' }] });
const ID = [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1], CAM = { eye: [0, 0, 4], target: [0, 0, 0], up: [0, 1, 0], fov: 2 * Math.atan(.5) };
T.start = async () => { const { createRenderer } = await import('/scene/gl.mjs'); R = createRenderer(canvas, {}); if (!R) throw new Error('createRenderer gave no renderer: no WebGL2'); gl = canvas.getContext('webgl2'); T.size(${N}, ${N}, 1); return R.capabilities ? R.capabilities() : null; };
T.size = (w, h, dpr) => { canvas.style.width = w + 'px'; canvas.style.height = h + 'px'; if (R.resize) R.resize(w, h, dpr); else { canvas.width = w * dpr; canvas.height = h * dpr; } };
T.shape = (polys, emit = .4) => R.setScene(polys.map((p, i) => ({ id: 'q' + i, mesh: quad(p), mat: 'm', matrix: ID })), { m: { color: [1, 1, 1], alpha: 1, metal: 0, rough: 1, emit, double: true } }, {}, { lights: [], intensity: 0 });
T.text = (size, half, rgba) => R.setScene([{ id: 'paper', mesh: quad([[-half, -half], [half, -half], [half, half], [-half, half]]), mat: 'm', matrix: ID }], { m: { color: [1, 1, 1], alpha: 1, metal: 0, rough: 1, emit: 0, map: 'words', wrap: 'clamp', filter: 'mip', double: true } }, { words: { width: size, height: size, data: rgba } }, { lights: [{ type: 'sun', direction: [0, 0, -1], color: [1, 1, 1], intensity: 2 }], intensity: 0 });
// a front shape before a plate that fills the view, so far behind it that nearness cannot shade it: this edge lies between two things, not between a thing and nothing
T.pair = (front) => R.setScene([{ id: 'back', mesh: quad([[-15, -15], [15, -15], [15, 15], [-15, 15]]), mat: 'b', matrix: [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, -20, 1] }, { id: 'front', mesh: quad(front), mat: 'f', matrix: ID }], Object.fromEntries([['b', .05], ['f', .6]].map(([k, emit]) => [k, { color: [1, 1, 1], alpha: 1, metal: 0, rough: 1, emit, double: true }])), {}, { lights: [], intensity: 0 });
// The stated time must contain what really happened: one draw call is held up for a known time.
T.held = (o, hold) => { const real = gl.drawElements; let calls = 0; const go = () => { const t = performance.now(); R.render(CAM, { mode: 'solid', background: [0, 0, 0, 1], ...o }); const wall = performance.now() - t; return { wall, cpu: R.stats().cpuMs }; }; go(); const free = go(); gl.drawElements = function (...a) { if (!calls++) { const end = performance.now() + hold; while (performance.now() < end); } return real.apply(gl, a); }; try { return { free, held: go(), calls }; } finally { delete gl.drawElements; } };
T.words = (size) => { const c = document.createElement('canvas'); c.width = c.height = size; const x = c.getContext('2d', { willReadFrequently: true }); x.fillStyle = '#fff'; x.fillRect(0, 0, size, size); x.fillStyle = '#000'; x.font = '600 18px Helvetica, Arial, sans-serif'; ['Moonrise Supper', 'Saturday 14 June', 'The Glass House', 'Tickets $18.00', '24 places, $432', 'illicit Will 1lI|', 'Surplus $174.00'].forEach((t, i) => x.fillText(t, 12, 30 + i * 24)); return new Uint8Array(x.getImageData(0, 0, size, size).data.buffer); };
// what the person sees: the canvas itself, read in the task that drew it
T.seen = (o) => { R.render(CAM, { mode: 'solid', background: [0, 0, 0, 1], ...o }); const c = document.createElement('canvas'); c.width = canvas.width; c.height = canvas.height; const x = c.getContext('2d', { willReadFrequently: true }); x.drawImage(canvas, 0, 0); return { w: c.width, h: c.height, data: b64(new Uint8Array(x.getImageData(0, 0, c.width, c.height).data.buffer)), error: gl.getError() }; };
T.taken = (o, c) => { R.render(CAM, { mode: 'solid', background: null, ...o }); const p = R.capture(c); return { w: p.width, h: p.height, bits: p.data.BYTES_PER_ELEMENT * 8, data: b64(new Uint8Array(p.data.buffer, p.data.byteOffset, p.data.byteLength)) }; };
T.wide = (o, w, n) => { R.render(CAM, { mode: 'solid', background: null, ...o }); const p = R.capture({ w, h: n, transparent: true }), d = new Uint8Array(n * n * 4), x = (w - n) / 2; if (p.width !== w || p.height !== n) throw new Error('the picture is ' + p.width + ' x ' + p.height); for (let y = 0; y < n; y++) d.set(p.data.subarray((y * w + x) * 4, (y * w + x + n) * 4), y * n * 4); return { w: n, h: n, bits: 8, data: b64(d) }; };
T.wordsOn = (size) => { const d = T.words(size); T.text(size, size / ${2 * UNIT}, d); return b64(d); };
T.cost = async (o, frames) => { const ms = [], one = new Uint8Array(4); let gpu = null; for (let i = 0; i < frames; i++) { const t = performance.now(); R.render(CAM, { mode: 'solid', background: [0, 0, 0, 1], ...o }); gl.readPixels(0, 0, 1, 1, gl.RGBA, gl.UNSIGNED_BYTE, one); ms.push(performance.now() - t); await new Promise((f) => setTimeout(f, 4)); } ms.sort((a, b) => a - b); const s = R.stats(); return { median: ms[ms.length >> 1], cpuMs: s.cpuMs, gpuMs: s.gpuMs, bytes: s.bytes }; };
T.lose = async () => { const e = gl.getExtension('WEBGL_lose_context'); if (!e) throw new Error('no way to lose the context'); const wait = (n) => new Promise((f) => canvas.addEventListener(n, f, { once: true })); let w = wait('webglcontextlost'); e.loseContext(); await w; await new Promise((f) => setTimeout(f, 50)); w = wait('webglcontextrestored'); e.restoreContext(); await w; await new Promise((f) => setTimeout(f, 50)); };
T.ready = true;`;
const UI = `
const T = globalThis.T = { errors: [] }; addEventListener('error', (e) => T.errors.push(e.message)); addEventListener('unhandledrejection', (e) => T.errors.push(String(e.reason && e.reason.stack || e.reason)));
if (location.search.includes('nogl')) { const g = HTMLCanvasElement.prototype.getContext; HTMLCanvasElement.prototype.getContext = function (k, ...a) { return /webgl/.test(k) ? null : g.call(this, k, ...a); }; }
T.start = async () => { const { openScene } = await import('/scene/ui.mjs'), { lamp } = await import('/scene/model.mjs'); const scene = structuredClone(lamp()); scene.look = { ...(scene.look || {}), grain: 0, bloom: 0 }; const named = Object.values(scene.objects).find((o) => o.name === 'Shade'); if (!named) throw new Error('the lamp has no Shade to label'); named.label = true;
  T.ui = openScene(document.getElementById('root'), { scene, save: async () => ({ revision: 1 }), exportFile: async () => ({}), importFile: async () => null, artifactTexture: async () => null }); return true; };
const shown = (e) => e && e.getClientRects().length > 0, named = (e) => (e.getAttribute('aria-label') || e.textContent || '').trim();
T.press = (name) => { const b = [...document.querySelectorAll('button')].filter((e) => shown(e) && named(e) === name); if (!b.length) throw new Error('no visible button called "' + name + '"'); b[0].click(); };
T.edges = () => [...document.querySelectorAll('select')].find((e) => shown(e) && /edge|alias/i.test(named(e.closest('label') || e) + ' ' + (e.labels?.[0]?.textContent || '')));
T.edgeInfo = () => { const e = T.edges(); return e ? { value: e.value, disabled: e.disabled, options: [...e.options].map((o) => [o.value, o.textContent]), near: (e.closest('[role=dialog]') || e.parentNode).textContent } : null; };
T.setEdges = (v) => { const e = T.edges(); e.value = v; e.dispatchEvent(new Event('change', { bubbles: true })); };
T.quality = (v) => { const e = document.querySelector('input[type=radio][value=' + v + ']'); if (!e) throw new Error('no quality choice ' + v); e.click(); };
T.box = () => { const r = document.querySelector('#root canvas').getBoundingClientRect(); return { x: r.x, y: r.y, width: r.width, height: r.height }; };
T.label = () => { const e = [...document.querySelectorAll('#root svg text')].filter((x) => x.textContent.trim() && shown(x)); return e.map((x) => x.textContent); };
T.ready = true;`;
const html = (js, body) => `<!doctype html><html lang="en"><meta charset="utf-8"><title>07</title><link rel="stylesheet" href="/scene/scene.css"><link rel="stylesheet" href="/page.css"><body>${body}<script type="module" src="${js}"></script></body></html>`;
const FILES = { '/': [html('/page.mjs', '<canvas id="c"></canvas>'), 'text/html'], '/ui': [html('/ui.mjs', '<div id="root"></div>'), 'text/html'], '/page.mjs': [PAGE, 'text/javascript'], '/ui.mjs': [UI, 'text/javascript'],
  '/page.css': ['html,body{margin:0;height:100%}#root{height:100vh}body.bare *{visibility:hidden!important}body.bare canvas.under{visibility:visible!important}body{--bg:#fbf8f1;--side:#f0eadd;--card:#fff;--text:#1e2126;--muted:#5b5f67;--line:#1e212617;--accent:#ffc53d;--on-accent:#1b1d21;--focus:#00798f}', 'text/css'] };

let server, base, chrome, home, tabs = [], failed = null;
async function begin() {
  server = createServer(async (q, a) => { const path = decodeURIComponent(new URL(q.url, 'http://x').pathname); try { if (FILES[path]) { a.writeHead(200, { 'content-type': FILES[path][1], 'cache-control': 'no-store' }); a.end(FILES[path][0]); return; } const f = resolve(ROOT, '.' + path); if (!f.startsWith(SCENE) || !/\.(mjs|css)$/.test(f)) throw 0; const b = await readFile(f); a.writeHead(200, { 'content-type': f.endsWith('.css') ? 'text/css' : 'text/javascript', 'cache-control': 'no-store' }); a.end(b); } catch { a.writeHead(404); a.end(); } });
  await new Promise((f) => server.listen(0, '127.0.0.1', f)); base = `http://127.0.0.1:${server.address().port}`;
  home = await mkdtemp(join(tmpdir(), 'denbox-accept07-'));
  chrome = spawn(process.env.CHROME || '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', ['--headless=new', '--use-mock-keychain', '--password-store=basic', `--user-data-dir=${home}`, '--remote-debugging-port=0', '--no-first-run', '--no-default-browser-check', '--disable-background-networking', '--disable-sync', '--disable-extensions', '--force-device-scale-factor=1', '--window-size=1280,860', 'about:blank'], { stdio: ['ignore', 'ignore', 'pipe'] });
  const ws = await new Promise((ok, no) => { let t = ''; const late = setTimeout(() => no(new Error('Chrome did not start: ' + t)), 30000); chrome.on('error', no); chrome.stderr.on('data', (d) => { t += d; const m = /ws:\/\/\S+/.exec(t); if (m) { clearTimeout(late); ok(m[0]); } }); chrome.once('exit', () => no(new Error('Chrome ended: ' + t))); });
  chrome.at = `http://${new URL(ws).host}`;
}
async function tab(path) {
  const x = await (await fetch(chrome.at + '/json/new?' + encodeURIComponent('about:blank'), { method: 'PUT' })).json(), sock = new WebSocket(x.webSocketDebuggerUrl); await new Promise((f, g) => { sock.onopen = f; sock.onerror = () => g(new Error('no connection to the tab')); });
  let id = 0; const wait = new Map(), said = []; sock.onmessage = (e) => { const m = JSON.parse(e.data); if (m.id) { wait.get(m.id)?.(m); wait.delete(m.id); } else if (m.method === 'Runtime.exceptionThrown') said.push(m.params.exceptionDetails.exception?.description || m.params.exceptionDetails.text); };
  const send = (method, params = {}) => new Promise((f, g) => { const n = ++id, late = setTimeout(() => { wait.delete(n); g(new Error(method + ' had no answer in 60 s')); }, 60000); wait.set(n, (m) => { clearTimeout(late); f(m); }); sock.send(JSON.stringify({ id: n, method, params })); });
  const js = async (code) => { const m = await send('Runtime.evaluate', { expression: code, awaitPromise: true, returnByValue: true }); if (m.error || m.result.exceptionDetails) throw new Error((m.error?.message || m.result.exceptionDetails.exception?.description || m.result.exceptionDetails.text) + (said.length ? '\n' + said.join('\n') : '')); return m.result.result.value; };
  await send('Runtime.enable'); await send('Page.enable'); await send('Emulation.setEmulatedMedia', { features: [{ name: 'prefers-reduced-motion', value: 'reduce' }] }); await send('Page.navigate', { url: base + path });
  const end = Date.now() + 20000; while (!(await js('!!(globalThis.T && T.ready)').catch(() => false))) { if (Date.now() > end) throw new Error('The test page did not start: ' + said.join('\n')); await rest(50); }
  const t = { js, send, said, close: () => sock.close() }; tabs.push(t); return t;
}
const rest = (ms) => new Promise((f) => setTimeout(f, ms));
before(async () => { try { await begin(); } catch (e) { failed = e; } });
after(async () => {
  tabs.forEach((t) => t.close()); server?.closeAllConnections(); server?.close();
  if (chrome?.pid && chrome.exitCode === null && chrome.signalCode === null) { const gone = new Promise((f) => chrome.once('exit', f)); chrome.kill('SIGTERM'); await Promise.race([gone, rest(5000)]); if (chrome.exitCode === null && chrome.signalCode === null) { chrome.kill('SIGKILL'); await gone; } }
  if (home && home.startsWith(tmpdir()) && home.includes('denbox-accept07-')) await rm(home, { recursive: true, force: true, maxRetries: 5, retryDelay: 200 });
});
let raw; const page = () => { if (failed) throw new Error('Headless Chrome is needed for this test and did not run: ' + failed.message); return raw ||= tab('/').then(async (t) => { try { t.cap = await t.js('T.start()'); } catch (e) { throw new Error('scene/gl.mjs with createRenderer(canvas, opts) is missing or does not start: ' + e.message); } return t; }); };
const open = async (path) => { if (failed) throw new Error('Headless Chrome is needed for this test and did not run: ' + failed.message); const t = await tab(path); try { await t.js('T.start()'); } catch (e) { throw new Error('scene/ui.mjs with openScene is missing or does not start: ' + e.message); } await rest(800); return t; };
const px = (p) => ({ w: p.w, h: p.h, bits: p.bits || 8, d: p.bits === 16 ? new Uint16Array(new Uint8Array(Buffer.from(p.data, 'base64')).buffer) : new Uint8Array(Buffer.from(p.data, 'base64')), error: p.error });
const seen = async (t, o) => px(await t.js(`T.seen(${JSON.stringify(o)})`)), taken = async (t, o, c) => px(await t.js(`T.taken(${JSON.stringify(o)},${JSON.stringify(c)})`));

// ---- Geometry: the exact share of every pixel that polygons cover
const square = (half, deg, x = .0137, y = -.0211) => { const a = deg * Math.PI / 180, c = Math.cos(a), s = Math.sin(a); return [[-half, -half], [half, -half], [half, half], [-half, half]].map(([u, v]) => [x + u * c - v * s, y + u * s + v * c]); };
const bar = (long, thick, deg, x = .0137, y = -.0211) => { const a = deg * Math.PI / 180, c = Math.cos(a), s = Math.sin(a); return [[-long, -thick], [long, -thick], [long, thick], [-long, thick]].map(([u, v]) => [x + u * c - v * s, y + u * s + v * c]); };
const toPixels = (poly, w) => poly.map(([x, y]) => [w / 2 + x * UNIT * w / N, w / 2 - y * UNIT * w / N]);
const areaOf = (p) => { let s = 0; for (let i = 0; i < p.length; i++) { const a = p[i], b = p[(i + 1) % p.length]; s += a[0] * b[1] - b[0] * a[1]; } return Math.abs(s) / 2; };
const cut = (p, k, at, up) => { const out = []; for (let i = 0; i < p.length; i++) { const a = p[i], b = p[(i + 1) % p.length], da = up ? a[k] - at : at - a[k], db = up ? b[k] - at : at - b[k]; if (da >= 0) out.push(a); if (da > 0 && db < 0 || da < 0 && db > 0) { const t = da / (da - db); out.push([a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t]); } } return out; };
/** cover: share 0..1. centre: 1 when the middle is inside, 0 outside, -1 when it lies on the edge within .02 pixel. */
function truth(poly, w) {
  const p = toPixels(poly, w), cover = new Float64Array(w * w), centre = new Int8Array(w * w);
  let turn = 0; for (let i = 0; i < p.length; i++) { const a = p[i], b = p[(i + 1) % p.length]; turn += a[0] * b[1] - b[0] * a[1]; }
  for (let y = 0; y < w; y++) { let row = cut(cut(p, 1, y, true), 1, y + 1, false); for (let x = 0; x < w; x++) {
    let q = row.length > 2 ? cut(cut(row, 0, x, true), 0, x + 1, false) : []; cover[y * w + x] = q.length > 2 ? areaOf(q) : 0;
    let inside = Infinity; for (let i = 0; i < p.length; i++) { const a = p[i], b = p[(i + 1) % p.length]; inside = Math.min(inside, Math.sign(turn) * ((b[0] - a[0]) * (y + .5 - a[1]) - (b[1] - a[1]) * (x + .5 - a[0])) / Math.hypot(b[0] - a[0], b[1] - a[1])); } centre[y * w + x] = Math.abs(inside) < .02 ? -1 : inside > 0 ? 1 : 0;
  } } return { cover, centre };
}
/** The largest step between the colour of a half covered pixel and the colour of the shape, as far as its cover lets it show (one stored step of premultiplied colour
 *  is 1 / cover steps of straight colour). With straight alpha there is none; a dark or light seam shows here. */
const seam = (p, w) => { const mid = (w / 2 * w + w / 2) * 4, most = p.bits === 16 ? 65535 : 255; let far = 0; for (let i = 0; i < p.d.length; i += 4) if (p.d[i + 3] > most * .2) for (let k = 0; k < 3; k++) far = Math.max(far, Math.abs(p.d[i + k] - p.d[mid + k]) / most * 255 * p.d[i + 3] / most); return far; };
const toLight = (v) => (v /= 255) <= .04045 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4, toScreen = (v) => 255 * (v <= .0031308 ? v * 12.92 : 1.055 * v ** (1 / 2.4) - .055), mixed = (a, b) => toScreen((toLight(a) + toLight(b)) / 2);
/** The mean error of the plainest four samples, a 2 x 2 grid: worked out from the exact polygon, not from the engine.
 *  A sample that lies on the edge itself may fall to either side; the worse one counts. */
function gridError(poly, w, want) { const g = truth(poly, w * 2).centre; let sum = 0, n = 0; for (let y = 0; y < w; y++) for (let x = 0; x < w; x++) { const c = want.cover[y * w + x]; if (c <= 1e-6 || c >= 1 - 1e-6) continue; let q = 0, tie = 0; for (const [a, b] of [[0, 0], [1, 0], [0, 1], [1, 1]]) { const v = g[(y * 2 + b) * w * 2 + x * 2 + a]; if (v < 0) tie++; else q += v; } sum += Math.max(Math.abs(q / 4 - c), Math.abs((q + tie) / 4 - c)); n++; } return sum / n; }
function judge(p, want) { const most = p.bits === 16 ? 65535 : 255; let sum = 0, exact = 0, err = 0, worst = 0, edge = 0, outside = 0, part = 0, wrong = 0; const levels = new Set(); for (let i = 0; i < want.cover.length; i++) { const a = p.d[i * 4 + 3] / most, c = want.cover[i]; sum += a; exact += c; if (a > .01 && a < .99) { part++; levels.add(Math.round(a * 255)); } if (c > 1e-6 && c < 1 - 1e-6) { edge++; err += Math.abs(a - c); worst = Math.max(worst, Math.abs(a - c)); } else if (Math.abs(a - c) > 1.5 / 255) outside++; if (want.centre[i] >= 0 && Math.abs(a - want.centre[i]) > 1.5 / 255) wrong++; } return { sum, exact, err: err / edge, worst, edge, outside, part, wrong, levels: levels.size }; }
/** The tones of a picture; values one step apart are one tone, because a screen picture may be dithered by one step. */
const tones = (p) => { const v = [...new Set(p.d.filter((_, i) => i % 4 === 0))].sort((a, b) => a - b), out = []; for (const x of v) if (!out.length || x - out.at(-1).at(-1) > 1) out.push([x]); else out.at(-1).push(x); return out; };
const say = (j) => `mean error ${j.err.toFixed(3)}, worst ${j.worst.toFixed(2)}, ${j.part} half pixels in ${j.levels} levels, area ${j.sum.toFixed(1)} of ${j.exact.toFixed(1)}`;

for (const deg of [3, 17, 45]) test(`matched captures of a ${deg} degree edge: off is hard, both smooth modes follow the exact coverage`, async (c) => {
  const t = await page(), poly = square(1.21, deg), want = truth(poly, N); await t.js(`T.shape(${JSON.stringify([poly])})`); const j = {}, grid = gridError(poly, N, want); c.diagnostic(`a plain 2 x 2 grid has a mean error of ${grid.toFixed(3)}`);
  for (const aa of MODES) { const p = await taken(t, { aa }, { w: N, h: N, transparent: true }), fringe = seam(p, N); j[aa] = judge(p, want); c.diagnostic(`${aa}: ${say(j[aa])}, seam ${fringe.toFixed(1)}`); assert.ok(p.d[(N / 2 * N + N / 2) * 4] > 40, `${aa}: the shape is black, so a seam could not show`); assert.ok(fringe <= 2, `${aa}: half covered pixels have another colour than the shape, by ${fringe.toFixed(1)} steps`); }
  assert.equal(j.off.part, 0, `off leaves ${j.off.part} half covered pixels; it must have none`); assert.equal(j.off.wrong, 0, `off: ${j.off.wrong} pixels differ from the pixel-centre rule`);
  for (const aa of SMOOTH) { const s = j[aa]; assert.ok(s.levels >= 2 && s.part > s.edge * .3, `${aa} is not smooth: ${say(s)}`); assert.equal(s.outside, 0, `${aa}: ${s.outside} pixels away from any edge changed`); assert.ok(s.err < .15 && s.worst < .5 && s.err < j.off.err * .65 && s.err < grid * 1.4, `${aa} does not follow the edge: ${say(s)}; off ${j.off.err.toFixed(3)}, 2 x 2 grid ${grid.toFixed(3)}`); assert.ok(Math.abs(s.sum - s.exact) < s.exact * .005, `${aa} makes the shape larger or smaller: ${say(s)}`); }
});

test('on the canvas itself: only edge pixels differ, and they lie between the two sides, blended in linear light', async (c) => {
  const t = await page(), poly = square(1.21, 17), want = truth(poly, N); await t.js(`T.shape(${JSON.stringify([poly])})`);
  for (const [ground, lo] of [['dark', 0], ['light', 1]]) {
    const o = { background: [lo, lo, lo, 1] }, off = await seen(t, { ...o, aa: 'off' }), mid = (N / 2 * N + N / 2) * 4, V = off.d[mid], B = off.d[0]; assert.ok(Math.abs(V - B) > 40, `the shape (${V}) does not stand out from its ground (${B})`); assert.equal(tones(off).length, 2, 'off shows more than two tones for a flat shape on a flat ground: ' + JSON.stringify(tones(off))); assert.ok(tones(off).every((x) => x.length <= 2), 'a flat tone is not flat: ' + JSON.stringify(tones(off)));
    for (const aa of SMOOTH) { const p = await seen(t, { ...o, aa }); assert.equal(p.error, 0, 'WebGL error ' + p.error); let far = 0, halo = 0, soft = 0; const half = [];
      for (let i = 0; i < want.cover.length; i++) { const v = p.d[i * 4], k = want.cover[i]; if (k === 0 || k > 1 - 1e-6) { if (Math.abs(v - off.d[i * 4]) > 1) far++; } else { if (v < Math.min(V, B) - 1 || v > Math.max(V, B) + 1) halo++; if (Math.abs(v - V) > 2 && Math.abs(v - B) > 2) soft++; if (Math.abs(k - .5) < .03) half.push(v); } }
      half.sort((a, b) => a - b); const h = half[half.length >> 1]; c.diagnostic(`${ground} ground, ${aa}: ${soft} soft pixels, half covered ${h} between ${B} and ${V}`);
      assert.equal(far, 0, `${aa} on ${ground}: ${far} pixels away from edges changed`); assert.equal(halo, 0, `${aa} on ${ground}: ${halo} halo pixels`); assert.ok(soft > 100, `${aa} on ${ground}: only ${soft} soft pixels`);
      const light = mixed(V, B); assert.ok(Math.abs(h - light) <= 4, `${aa} on ${ground}: a half covered pixel is ${h}; linear light gives ${light.toFixed(1)}, a blend of screen values ${(V + B) / 2}`); }
  }
});

test('an edge between two things is smoothed as well as one against the empty ground', async (c) => {
  const t = await page(), poly = square(1.21, 17), want = truth(poly, N); await t.js(`T.pair(${JSON.stringify(poly)})`); const off = await seen(t, { aa: 'off' }), V = off.d[(N / 2 * N + N / 2) * 4], B = off.d[0];
  assert.ok(V - B > 60, `the shape (${V}) does not stand out from the plate (${B})`); c.diagnostic('tones of off: ' + JSON.stringify(tones(off))); let wrong = 0; for (let i = 0; i < want.centre.length; i++) if (want.centre[i] >= 0 && Math.abs(off.d[i * 4] - (want.centre[i] ? V : B)) > 1) wrong++; assert.equal(wrong, 0, `off: ${wrong} pixels differ from the pixel-centre rule`);
  for (const aa of SMOOTH) { const p = await seen(t, { aa }); let far = 0, sum = 0, hard = 0, n = 0; for (let i = 0; i < want.cover.length; i++) { const k = want.cover[i], share = (toLight(p.d[i * 4]) - toLight(B)) / (toLight(V) - toLight(B)), was = off.d[i * 4] > (V + B) / 2 ? 1 : 0; if (k < 1e-6 || k > 1 - 1e-6) { if (Math.abs(p.d[i * 4] - off.d[i * 4]) > 1) far++; } else { n++; sum += Math.abs(share - k); hard += Math.abs(was - k); } }
    c.diagnostic(`${aa}: mean error ${(sum / n).toFixed(3)}, off ${(hard / n).toFixed(3)}`); assert.equal(far, 0, `${aa}: ${far} pixels away from the edge changed`); assert.ok(sum / n < .15 && sum < hard * .65, `${aa} does not smooth an edge between two things: ${(sum / n).toFixed(3)}, off ${(hard / n).toFixed(3)}`); }
});

test('a line thinner than a pixel does not break into dashes', async (c) => {
  const t = await page(), poly = bar(1.6, .3 / UNIT / 2 * 1.6, 11), want = truth(poly, N); await t.js(`T.shape(${JSON.stringify([poly])})`); const gaps = {}, ink = {}, [a, b] = [N / 2 - 90, N / 2 + 90]; let must = 0, unsure = 0; for (let x = a; x < b; x++) { let hit = 0, near = 0; for (let y = 0; y < N; y++) { hit += want.centre[y * N + x] === 1; near += want.centre[y * N + x] === -1; } if (!hit) near ? unsure++ : must++; }
  for (const aa of MODES) { const p = await taken(t, { aa }, { w: N, h: N, transparent: true }); gaps[aa] = 0; for (let x = a; x < b; x++) { let m = 0; for (let y = 0; y < N; y++) m = Math.max(m, p.d[(y * N + x) * 4 + 3]); if (m < 20) gaps[aa]++; } ink[aa] = judge(p, want); }
  c.diagnostic(`empty columns of 180: ${JSON.stringify(gaps)}; ink ${MODES.map((m) => ink[m].sum.toFixed(1)).join(' / ')} of ${ink.off.exact.toFixed(1)}`);
  assert.ok(must > 30, 'this line has no gaps by the pixel-centre rule, so the test proves nothing'); assert.ok(gaps.off >= must && gaps.off <= must + unsure, `off leaves ${gaps.off} gaps; the pixel-centre rule gives ${must} to ${must + unsure}`); for (const aa of SMOOTH) { assert.ok(gaps[aa] <= gaps.off * .4, `${aa} still leaves ${gaps[aa]} gaps; off ${gaps.off}`); assert.ok(Math.abs(ink[aa].sum / ink[aa].exact - 1) < .15, `${aa}: ${ink[aa].sum.toFixed(1)} instead of ${ink[aa].exact.toFixed(1)} of ink`); }
});

test('it holds at 2x display scale, after a resize, in 8 bits and in a 16-bit capture', async (c) => {
  const t = await page(), poly = square(1.21, 17), look = async (name, w, o, cap) => { const want = truth(poly, w); for (const aa of MODES) { const p = await taken(t, { ...o, aa }, { w, h: w, transparent: true, ...cap }); assert.equal(p.w, w); const j = judge(p, want); c.diagnostic(`${name}, ${aa}: ${say(j)}`); if (aa === 'off') assert.ok(!j.part && !j.wrong, `${name}: off is not hard: ${say(j)}`); else assert.ok(j.err < .15 && j.levels >= 2 && !j.outside, `${name}: ${aa} is wrong: ${say(j)}`); } };
  await t.js(`T.shape(${JSON.stringify([poly])})`); await look('8-bit target', N, { target: '8' }); await look('16-bit capture', N, {}, { depth: 16 });
  try { await t.js(`T.size(${N},${N},2)`); await look('2x', N * 2, {}); const s = await seen(t, { aa: 'off' }), m = await seen(t, { aa: 'msaa' }); assert.equal(s.w, N * 2, 'the canvas does not have twice the pixels'); assert.equal(tones(s).length, 2, 'off is not hard on the canvas at 2x: ' + JSON.stringify(tones(s))); assert.ok(tones(m).length > 3, 'msaa is not smooth on the canvas at 2x');
    await t.js('T.size(180,180,1)'); const p = await seen(t, { aa: 'msaa' }); assert.equal(p.w, 180); assert.ok(tones(p).length > 3, 'not smooth after a resize'); } finally { await t.js(`T.size(${N},${N},1)`); }
});

// The workspace offers pictures up to 8192 on a side. The middle N columns of a wide picture must show the same edge as a small one.
test('a large saved picture keeps its smooth edges', async (c) => {
  const t = await page(), poly = square(1.21, 17), want = truth(poly, N), bad = []; await t.js(`T.shape(${JSON.stringify([poly])})`);
  for (const W of [4096, 5120, 8192]) for (const aa of SMOOTH) { const p = px(await t.js(`T.wide(${JSON.stringify({ aa })},${W},${N})`)); const j = judge(p, want); c.diagnostic(`${W} wide, ${aa}: ${say(j)}`); if (!(j.err < .15 && j.levels >= 2 && !j.outside)) bad.push(`${W} wide, ${aa}: ${say(j)}`); }
  assert.deepEqual(bad, [], 'the edges are not smooth in a large picture');
});

test('switching is clean: the same mode gives the same bytes again, a wrong value breaks nothing, a lost device keeps the modes', async () => {
  const t = await page(); await t.js(`T.shape(${JSON.stringify([square(1.21, 17)])})`); const first = {}; for (const aa of MODES) first[aa] = await seen(t, { aa }); assert.notDeepEqual(first.off.d, first.msaa.d, 'off and msaa are the same picture'); assert.notDeepEqual(first.off.d, first.supersample.d, 'off and supersample are the same picture'); assert.notDeepEqual(first.msaa.d, first.supersample.d, 'msaa and supersample are the same picture under two names');
  for (const aa of ['supersample', 'off', 'msaa', 'off']) assert.deepEqual((await seen(t, { aa })).d, first[aa].d, `${aa} is another picture the second time`);
  for (const aa of ['banana', null, 16, -1, {}, undefined]) { const p = await seen(t, { aa }); assert.equal(p.error, 0); assert.ok(MODES.some((m) => Buffer.compare(p.d, first[m].d) === 0), `aa ${JSON.stringify(aa)} gives none of the three pictures`); }
  await t.js('T.lose()'); for (const aa of MODES) { const p = await seen(t, { aa }); let n = 0; for (let i = 0; i < p.d.length; i++) n += Math.abs(p.d[i] - first[aa].d[i]) > 1; assert.equal(n, 0, `${aa}: ${n} values differ after the device was lost and came back`); }
});

test('text on a page stays clear', async (c) => {
  const t = await page(), S = 200, src = new Uint8Array(Buffer.from(await t.js(`T.wordsOn(${S})`), 'base64')), g = (N - S) / 2, lum = {};   // one texel on one pixel
  for (const aa of MODES) { const p = await seen(t, { aa, background: [1, 1, 1, 1] }), a = lum[aa] = new Float64Array((S - 4) ** 2); for (let y = 2; y < S - 2; y++) for (let x = 2; x < S - 2; x++) a[(y - 2) * (S - 4) + x - 2] = p.d[((y + g) * N + x + g) * 4 + 1]; }
  const orig = [false, true].map((flip) => { const a = new Float64Array((S - 4) ** 2); for (let y = 2; y < S - 2; y++) for (let x = 2; x < S - 2; x++) a[(y - 2) * (S - 4) + x - 2] = src[((flip ? S - 1 - y : y) * S + x) * 4 + 1]; return a; });
  const like = (a, b) => { const m = (v) => v.reduce((s, x) => s + x, 0) / v.length, A = m(a), B = m(b); let ab = 0, aa = 0, bb = 0; for (let i = 0; i < a.length; i++) { ab += (a[i] - A) * (b[i] - B); aa += (a[i] - A) ** 2; bb += (b[i] - B) ** 2; } return ab / Math.sqrt(aa * bb || 1); };
  const ink = (a) => { const s = [...a].sort((p, q) => p - q); return s[Math.floor(s.length * .9)] - s[Math.floor(s.length * .03)]; }, sharp = (a) => { let s = 0; for (let y = 0; y < S - 4; y++) for (let x = 1; x < S - 4; x++) s += (a[y * (S - 4) + x] - a[y * (S - 4) + x - 1]) ** 2; return s; }, m = {}; let up = 0;   // whichever way up Off shows the page, the other modes must show it the same way
  for (const aa of MODES) { m[aa] = { like: Math.max(...orig.map((o) => like(lum[aa], o))), ink: ink(lum[aa]), sharp: sharp(lum[aa]) / sharp(lum.off) }; if (aa === 'off') up = like(lum.off, orig[0]) > like(lum.off, orig[1]) ? 0 : 1; m[aa].like = like(lum[aa], orig[up]); c.diagnostic(`${aa}: ${m[aa].like.toFixed(3)} like the drawn page, contrast ${m[aa].ink}, stroke sharpness ${(m[aa].sharp * 100).toFixed(0)}% of off`); }
  assert.ok(m.off.ink > 100, `the words do not show at all: contrast ${m.off.ink}`); let moved = 0; for (let i = 0; i < lum.off.length; i++) moved += Math.abs(lum.off[i] - lum.msaa[i]) > 1; assert.equal(moved, 0, `msaa changes ${moved} pixels inside a flat page; it may only touch edges`);
  // Four evenly spread bilinear samples in a pixel weigh its neighbours 1/8, 3/4, 1/8 each way. That much softness is the mathematics of 2 x 2
  // samples; anything beyond it is blur. So the sharpness such a filter leaves of this very page is worked out here, in linear light.
  const W = S - 4, dec = (v) => (v /= 255) <= .04045 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4, enc = (v) => 255 * (v <= .0031308 ? v * 12.92 : 1.055 * v ** (1 / 2.4) - .055), pass = (a, dx, dy) => a.map((v, i) => { const x = i % W, y = (i - x) / W, q = (k) => { const X = Math.min(W - 1, Math.max(0, x + k * dx)), Y = Math.min(W - 1, Math.max(0, y + k * dy)); return a[Y * W + X]; }; return .125 * q(-1) + .75 * v + .125 * q(1); });
  const ideal = sharp(pass(pass(lum.off.map(dec), 1, 0), 0, 1).map(enc)) / sharp(lum.off); c.diagnostic(`an ideal 2 x 2 filter keeps ${(ideal * 100).toFixed(1)}% of the stroke sharpness`);
  for (const aa of MODES) { assert.ok(m[aa].like > .95, `${aa}: only ${m[aa].like.toFixed(3)} like the page`); assert.ok(m[aa].ink > m.off.ink * .85, `${aa} greys the words: ${m[aa].ink} against ${m.off.ink}`); assert.ok(m[aa].sharp > ideal * .95, `${aa} blurs the words: ${(m[aa].sharp * 100).toFixed(1)}% of the sharpness, an ideal filter keeps ${(ideal * 100).toFixed(1)}%`); }
});

test('the cost of a frame is measured for each mode', async (c) => {
  const t = await page(); await t.js('T.size(1024,768,1)'); try { await t.js(`T.shape(${JSON.stringify([3, 17, 45, 71].map((d) => square(1.1, d)))})`); const r = {};
    for (const aa of MODES) { r[aa] = await t.js(`T.cost(${JSON.stringify({ aa })},40)`); c.diagnostic(`${aa}: median frame with the wait for the chip ${r[aa].median.toFixed(2)} ms, stats cpu ${r[aa].cpuMs?.toFixed?.(2)} ms, chip ${r[aa].gpuMs?.toFixed?.(2) ?? 'not measured'} ms, memory ${(r[aa].bytes / 1e6).toFixed(1)} MB`); }
    // Speed is not judged here because other work shares the chip. Only that there is a real number.
    for (const aa of MODES) { assert.ok(r[aa].median > 0); assert.ok([r[aa].cpuMs, r[aa].gpuMs].some((x) => Number.isFinite(x) && x > 0), `stats() has no measured time in mode ${aa}`); }
    for (const aa of MODES) { const x = await t.js(`T.held(${JSON.stringify({ aa })},60)`); c.diagnostic(`${aa}: stats say ${x.free.cpu.toFixed(1)} ms, and ${x.held.cpu.toFixed(1)} ms when one draw call is held up for 60 ms`); assert.ok(x.calls > 0, 'no draw call was made'); assert.ok(x.held.cpu >= 59 && x.held.cpu <= x.held.wall + 1, `${aa}: the stated time ${x.held.cpu} ms does not contain the 60 ms that the frame really took longer (${x.held.wall} ms)`); }
    if (t.cap?.gpuTimer) for (const aa of MODES) assert.ok(r[aa].gpuMs > 0, `this browser can time the chip, but stats().gpuMs is ${r[aa].gpuMs} in mode ${aa}`);
    for (const aa of SMOOTH) assert.ok(r[aa].bytes > 0, 'stats().bytes is missing'); assert.deepEqual(await t.js('T.errors'), []); } finally { await t.js(`T.size(${N},${N},1)`); }
});

// ---- As a person meets it in the workspace
const CHOICE = 'a choice for smooth edges in the View menu';
// The picture alone: everything that lies over it is hidden, so that a button or a notice cannot count as a changed edge.
async function shot(t) { await t.js(`document.querySelector('#root canvas').classList.add('under');document.body.classList.add('bare')`); try { return await bare(t); } finally { await t.js(`document.body.classList.remove('bare')`); } }
async function bare(t) { const clip = { ...(await t.js('T.box()')), scale: 1 }; let last = ''; for (let i = 0; i < 40; i++) { const r = await t.send('Page.captureScreenshot', { format: 'png', clip }); if (r.error) throw new Error(r.error.message); if (r.result.data === last) break; last = r.result.data; await rest(350); }
  return px(await t.js(`(async()=>{const i=new Image();i.src='data:image/png;base64,${last}';await i.decode();const c=document.createElement('canvas');c.width=i.width;c.height=i.height;const x=c.getContext('2d');x.drawImage(i,0,0);const d=new Uint8Array(x.getImageData(0,0,c.width,c.height).data.buffer);let s='';for(let k=0;k<d.length;k+=32768)s+=String.fromCharCode(...d.subarray(k,k+32768));return{w:c.width,h:c.height,data:btoa(s)}})()`)); }
const menu = async (t) => { if (!(await t.js('T.edgeInfo()'))) { await t.js(`T.press('View')`); await rest(200); } return t.js('T.edgeInfo()'); };
const pick = async (t, v) => { const i = await menu(t); assert.ok(i, 'there is no ' + CHOICE); assert.ok(i.options.some((o) => o[0] === v), `${CHOICE} has no "${v}"`); await t.js(`T.setEdges(${JSON.stringify(v)})`); await t.send('Input.dispatchKeyEvent', { type: 'keyDown', key: 'Escape', code: 'Escape', windowsVirtualKeyCode: 27 }); await t.send('Input.dispatchKeyEvent', { type: 'keyUp', key: 'Escape', code: 'Escape', windowsVirtualKeyCode: 27 }); await rest(500); };
const apart = (a, b) => { let n = 0, sum = 0; for (let i = 0; i < a.d.length; i += 4) { const e = Math.max(...[0, 1, 2].map((k) => Math.abs(a.d[i + k] - b.d[i + k]))); if (e > 6) n++; sum += e; } return { n, mean: sum / (a.d.length / 4) }; };

test('workspace: a person can choose On, Finest and Off, sees the edges change, and the labels stay real text', async (c) => {
  const t = await open('/ui'), s = {}, words = {}; for (const aa of [...MODES, 'off']) { await pick(t, aa); const p = await shot(t), l = await t.js('T.label()'); if (s[aa]) { assert.equal(apart(s[aa], p).n, 0, 'Off is another picture the second time'); continue; } s[aa] = p; words[aa] = l; }
  const on = apart(s.off, s.msaa), left = { off: apart(s.off, s.supersample), msaa: apart(s.msaa, s.supersample) }; c.diagnostic(`Off to On changes ${on.n} pixels; mean distance to Finest: Off ${left.off.mean.toFixed(3)}, On ${left.msaa.mean.toFixed(3)}`);
  assert.ok(on.n > 200, `Off and On differ in only ${on.n} pixels`); assert.ok(on.n < s.off.w * s.off.h * .1, `Off to On changes ${on.n} pixels, far more than edges`); assert.ok(left.msaa.mean < left.off.mean * .8, 'On is hardly closer to Finest than Off');
  assert.ok(words.off.length > 0, 'no label is drawn as text over the picture'); for (const aa of SMOOTH) assert.deepEqual(words[aa], words.off, 'labels change with the edge mode'); assert.deepEqual(await t.js('T.errors'), []);
});

test('workspace: the measured cost of each mode can be read under Advanced', async (c) => {
  const t = await open('/ui'); await rest(300); const read = {};
  for (const aa of MODES) { await pick(t, aa); const at = await t.js(`(async()=>{const w=()=>new Promise(f=>setTimeout(f,300)),names=()=>[...document.querySelectorAll('button')].filter(e=>e.getClientRects().length).map(e=>(e.getAttribute('aria-label')||e.textContent||'').trim());const back=[...document.querySelectorAll('button')].find(e=>e.getClientRects().length&&(e.getAttribute('aria-label')||'')==='All tools');if(back){back.click();await w();}let b=()=>[...document.querySelectorAll('button')].find(e=>e.getClientRects().length&&/^Advanced/.test((e.getAttribute('aria-label')||e.textContent||'').trim()));if(!b()){const tools=[...document.querySelectorAll('button,[role=tab]')].find(e=>e.getClientRects().length&&/^(All )?Tools$/.test((e.getAttribute('aria-label')||e.textContent||'').trim()));if(tools){tools.click();await w();}}if(!b())return{missing:names()};b().click();await w();return{text:document.getElementById('root').innerText};})()`);
    assert.ok(!at.missing, 'no way to Advanced; the buttons are: ' + (at.missing || []).join(', ')); const row = (n) => new RegExp(n + '\\s*([^\\n]+)').exec(at.text)?.[1]?.trim(); read[aa] = { work: row('Work to draw'), chip: row('On the chip'), edges: at.text.match(/Edges\s*\n?\s*((?:off|\d+ per pixel)[^\n]*)/)?.[1] }; }
  c.diagnostic(JSON.stringify(read)); for (const aa of MODES) assert.ok([read[aa].work, read[aa].chip].some((x) => /^\d+(\.\d+)? ms/.test(x || '')), `no measured time for ${aa}: ${JSON.stringify(read[aa])}`); assert.equal(new Set(MODES.map((m) => read[m].edges)).size, 3, 'the measurements do not tell the three modes apart: ' + JSON.stringify(read));
});

// A switch that is shown, can be moved and does nothing would mislead: it has to work or stay away.
const honest = async (t, where, c) => { const i = await menu(t); if (!i || i.disabled) { c.diagnostic(where + ': the choice is not offered'); return; } await pick(t, 'off'); const a = await shot(t); await pick(t, 'msaa'); const b = await shot(t), d = apart(a, b); await pick(t, 'off'); assert.equal(apart(a, await shot(t)).n, 0, where + ': the picture moves by itself, so nothing can be compared'); c.diagnostic(`${where}: Off to On changes ${d.n} pixels`); assert.ok(d.n > 200, `${where}: "Smooth edges" is offered and enabled, but Off and On differ in ${d.n} pixels. It should work, be disabled, or not be there.`); };
test('workspace, Lightweight: the choice works or is not offered', async (c) => { const t = await open('/ui'); await menu(t); await t.js(`T.quality('light')`); await rest(600); await honest(t, 'Lightweight', c); });
test('workspace without WebGL: the choice works or is not offered', async (c) => { const t = await open('/ui?nogl'); await honest(t, 'Simple picture', c); });

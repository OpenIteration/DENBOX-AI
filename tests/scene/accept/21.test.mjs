// Reflected surroundings made of six pictures: a mirror shows the right side the right way round, also after the camera has turned.
// Run: node --test tests/scene/accept/21.test.mjs
// Expected colours come from the mirror law r = d - 2(d.n)n and from the cube map table of the OpenGL ES 3.0 specification (3.8.10), both
// worked out here and not taken from the engine. The picture is read from the canvas itself. Two cubes: a labelled one, where every side has a
// colour of its own and different marks in two corners, and a compass, where every dot stores its own direction, so a dot tells where it came from.
// A missing module or a missing Chrome is a failure, never a skip.
import test, { before, after } from 'node:test'; import assert from 'node:assert/strict';
import { spawn } from 'node:child_process'; import { createServer } from 'node:http';
import { mkdtemp, readFile, rm } from 'node:fs/promises'; import { tmpdir } from 'node:os'; import { join, resolve, sep } from 'node:path';

const ROOT = resolve(import.meta.dirname, '../../..'), SCENE = join(ROOT, 'scene') + sep, rest = (ms) => new Promise((f) => setTimeout(f, ms)), J = JSON.stringify;
const W = 200, AXES = ['+X', '-X', '+Y', '-Y', '+Z', '-Z'], DIRS = [[1, 0, 0], [-1, 0, 0], [0, 1, 0], [0, -1, 0], [0, 0, 1], [0, 0, -1]];

// ---- Mathematics of this test
const dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2], add = (a, b, k = 1) => a.map((x, i) => x + b[i] * k), mul = (a, k) => a.map((x) => x * k), cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]], unit = (a) => mul(a, 1 / Math.hypot(...a));
const mirror = (d, n) => add(d, n, -2 * dot(d, n)), linear = (c) => c <= .04045 ? c / 12.92 : ((c + .055) / 1.055) ** 2.4, encoded = (v) => v <= .0031308 ? v * 12.92 : 1.055 * v ** (1 / 2.4) - .055;
/** Side and place (0..1, first row on top) of a direction, by the table of the specification. */
function cubeAt([x, y, z]) {
  const a = Math.abs(x), b = Math.abs(y), c = Math.abs(z), [f, s, t, m] = a >= b && a >= c ? x > 0 ? [0, -z, -y, a] : [1, z, -y, a] : b >= c ? y > 0 ? [2, x, z, b] : [3, x, -z, b] : z > 0 ? [4, x, -y, c] : [5, -x, -y, c];
  return { f, s: (s / m + 1) / 2, t: (t / m + 1) / 2 };
}
/** The direction of a dot of a side: the same table the other way round. */
const dirOf = (f, s, t) => { const a = s * 2 - 1, b = t * 2 - 1; return unit([[1, -b, -a], [-1, -b, a], [a, 1, b], [a, -1, -b], [a, -b, 1], [-a, -b, -1]][f]); };
const PAINT = [[.8, .08, .08], [.06, .6, .65], [.1, .65, .1], [.6, .08, .6], [.08, .12, .8], [.7, .65, .06]];
const labelled = (f, s, t) => t < .5 ? s < .5 ? mul(PAINT[f], .3) : PAINT[f].map((c) => .5 * c + .5) : PAINT[f]; // top left dark, top right pale
const compass = (f, s, t) => dirOf(f, s, t).map((x) => .5 + .4 * x), compassOf = (r) => unit(r).map((x) => .5 + .4 * x);
// 150 fields, 5 by 5 on every side, with colours drawn anew in every run: nothing learned by heart and no smooth formula can show them.
const CELLS = 5, seed = Number(process.env.SEED) || Date.now() % 1e9 | 1, FIELDS = (() => { let k = seed; const next = () => { k = Math.imul(k ^ k >>> 15, 0x2c1b3c6d) + 0x9e3779b9 | 0; k = Math.imul(k ^ k >>> 12, 0x297a2d39); return ((k ^ k >>> 15) >>> 0) / 2 ** 32; }; return Array.from({ length: 6 * CELLS * CELLS }, () => [0, 1, 2].map(() => .03 + .8 * next())); })();
const fieldOf = (f, s, t) => (f * CELLS + Math.min(CELLS - 1, Math.floor(t * CELLS))) * CELLS + Math.min(CELLS - 1, Math.floor(s * CELLS)), fields = (f, s, t) => FIELDS[fieldOf(f, s, t)];
/** The field in a direction, or null close to its border. */
const field = (r, edge = .28) => { const { f, s, t } = cubeAt(r), a = s * CELLS % 1, b = t * CELLS % 1; return Math.min(a, 1 - a, b, 1 - b) < edge ? null : fieldOf(f, s, t); };
const cube = (paint, n = 128) => ({ size: n, faces: AXES.map((_, f) => Array.from({ length: n * n }, (_, i) => paint(f, (i % n + .5) / n, (Math.floor(i / n) + .5) / n)).flat()) });
/** The labelled colour in a direction, or null close to a border of two colours. */
function label(r, edge = .05) { const { f, s, t } = cubeAt(r); return s < edge || s > 1 - edge || t < edge || t > 1 - edge || t < .5 + edge && Math.abs(s - .5) < edge || Math.abs(t - .5) < edge ? null : { f, mark: t < .5 ? s < .5 ? 'dark' : 'pale' : 'plain', c: labelled(f, s, t) }; }
const camera = (eye, target = [0, 0, 0], up = [0, 1, 0], fov = .6) => ({ eye, target, up, fov });
function rayOf(cam, x, y) { const f = unit(add(cam.target, cam.eye, -1)), r = unit(cross(f, cam.up)), u = cross(r, f), k = Math.tan(cam.fov / 2); return unit(add(add(f, r, ((x + .5) / W * 2 - 1) * k), u, (1 - (y + .5) / W * 2) * k)); }
/** Direction seen in a mirror ball of radius 1 around at, or null. */
function ball(cam, x, y, at = [0, 0, 0]) { const d = rayOf(cam, x, y), o = add(cam.eye, at, -1), b = dot(o, d), q = b * b - dot(o, o) + 1; if (q < 0) return null; const n = add(o, d, -b - Math.sqrt(q)); return -dot(d, n) < .4 ? null : mirror(d, unit(n)); }
const grid = (step = 9) => { const out = []; for (let y = 4; y < W; y += step) for (let x = 4; x < W; x += step) out.push([x, y]); return out; }, far = (a, b) => Math.max(...a.map((x, i) => Math.abs(x - b[i]))), say = (c) => '[' + c.map((x) => x.toFixed(3)).join(' ') + ']';
const matrix = (x, y, z, t = [0, 0, 0]) => [...x, 0, ...y, 0, ...z, 0, ...t, 1];

// ---- The pages
const WATCH = `
const T = globalThis.T = { errors: [] }; addEventListener('error', (e) => T.errors.push(e.message)); addEventListener('unhandledrejection', (e) => T.errors.push(String(e.reason && e.reason.stack || e.reason)));
if (location.search.includes('nofloat')) { const G = WebGL2RenderingContext.prototype, g = G.getExtension, gone = /^(EXT_color_buffer_float|EXT_color_buffer_half_float|EXT_float_blend)$/i; G.getExtension = function (n) { return gone.test(n) ? null : g.call(this, n); }; }
T.made = 0; { const G = WebGL2RenderingContext.prototype, make = G.createTexture, drop = G.deleteTexture, live = new Set(); G.createTexture = function () { const t = make.call(this); if (t) live.add(t); T.made = live.size; return t; }; G.deleteTexture = function (t) { live.delete(t); T.made = live.size; return drop.call(this, t); }; }
T.b64 = (a) => { let s = ''; for (let i = 0; i < a.length; i += 32768) s += String.fromCharCode(...a.subarray(i, i + 32768)); return btoa(s); };`;
const PAGE = WATCH + `
const canvas = document.getElementById('c'), cubes = {}; let R, gl;
T.start = async () => { const { createRenderer } = await import('/scene/gl.mjs'); R = createRenderer(canvas, { preserve: true }); if (!R) throw new Error('createRenderer gave no renderer: no WebGL2'); gl = canvas.getContext('webgl2'); canvas.style.width = canvas.style.height = '${W}px'; R.resize(${W}, ${W}, 1); return R.capabilities(); };
T.cube = (name, c) => { cubes[name] = { size: c.size, faces: c.faces.map((f) => Float32Array.from(f)) }; };
T.looks = async (name, n) => { const { environment } = await import('/scene/looks.mjs'), e = environment(name, n); cubes[name] = e; return { size: e.size, count: e.faces.length, finite: e.faces.every((f) => f instanceof Float32Array && f.length === n * n * 3 && f.every((x) => Number.isFinite(x) && x >= 0)), faces: e.faces.map((f) => [...f]) }; };
// a ball of radius 1 with exact normals, and a flat square across x and y that looks along z
const ball = () => { const pos = [], uv = [], idx = [], a = 192, b = 96; for (let j = 0; j <= b; j++) for (let i = 0; i <= a; i++) { const p = Math.PI * j / b, q = 2 * Math.PI * i / a; pos.push(Math.sin(p) * Math.sin(q), Math.cos(p), Math.sin(p) * Math.cos(q)); uv.push(i / a, 1 - j / b); } for (let j = 0; j < b; j++) for (let i = 0; i < a; i++) { const k = j * (a + 1) + i, m = k + a + 1; if (j) idx.push(k, m, k + 1); if (j < b - 1) idx.push(k + 1, m, m + 1); } return { pos: new Float32Array(pos), nor: new Float32Array(pos), uv: new Float32Array(uv), idx: new Uint32Array(idx), groups: [{ start: 0, count: idx.length, mat: 'm' }] }; };
const flat = (n = [0, 0, 1]) => { const p = [-3, -3, 3, -3, 3, 3, -3, 3], pos = []; for (let i = 0; i < 4; i++) { const x = p[i * 2], y = p[i * 2 + 1]; pos.push(x, y, -(n[0] * x + n[1] * y) / n[2]); } return { pos: new Float32Array(pos), nor: new Float32Array([...n, ...n, ...n, ...n]), uv: new Float32Array([0, 0, 1, 0, 1, 1, 0, 1]), idx: new Uint32Array([0, 1, 2, 0, 2, 3]), groups: [{ start: 0, count: 6, mat: 'm' }] }; };
const kept = {}, meshOf = (s) => kept[JSON.stringify(s)] ||= s === 'ball' ? ball() : flat(s.flat), ID = [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1];
T.set = (s) => { const c = s.raw ? eval_(s.raw) : s.cube ? cubes[s.cube] : undefined; R.setScene(s.shape ? [{ id: 'o', mesh: meshOf(s.shape), mat: 'm', matrix: s.matrix || ID }] : [], { m: { color: [1, 1, 1], alpha: 1, metal: 1, rough: 0, ior: 1.5, emit: 0, double: false, ...s.mat } }, {}, { lights: [], ...(c === undefined ? {} : { cube: c }), intensity: s.intensity ?? 1 }); };
T.shot = (cam, o) => { R.render(cam, { mode: 'solid', aa: 'off', tone: false, dither: false, exposure: 1, background: [0, 0, 0, 1], ...o }); const c = document.createElement('canvas'); c.width = c.height = ${W}; const x = c.getContext('2d', { willReadFrequently: true }); x.drawImage(canvas, 0, 0); return T.b64(x.getImageData(0, 0, ${W}, ${W}).data); };
// wrong environments, by name
const eval_ = (n) => { const L = cubes.labelled, f = L.faces; return { none: null, five: { size: L.size, faces: f.slice(0, 5) }, empty: { size: 0, faces: [] }, short: { size: L.size, faces: f.map((x) => x.subarray(0, 30)) }, nan: { size: L.size, faces: f.map((x) => x.map(() => NaN)) }, infinite: { size: L.size, faces: f.map((x) => x.map((y, i) => i % 2 ? Infinity : -5)) }, hole: { size: L.size, faces: [f[0], f[1], null, f[3], f[4], f[5]] }, huge: { size: 1e6, faces: f }, nosize: { faces: f }, text: 'softbox' }[n]; };
T.err = () => { const all = []; for (let e; (e = gl.getError()) && all.length < 9;) all.push(e); return all; }; T.stats = () => R.stats();
T.lose = async () => { const e = gl.getExtension('WEBGL_lose_context'), wait = (n) => new Promise((f) => canvas.addEventListener(n, f, { once: true })), nap = () => new Promise((f) => setTimeout(f, 60)); let w = wait('webglcontextlost'); e.loseContext(); await w; await nap(); w = wait('webglcontextrestored'); e.restoreContext(); await w; await nap(); };
T.ready = true;`;
const UI = WATCH + `
T.start = async () => { const { openScene } = await import('/scene/ui.mjs'), { load } = await import('/scene/model.mjs'); T.openScene = openScene; T.load = load; return true; };
const nap = (ms = 300) => new Promise((f) => setTimeout(f, ms)), shown = (e) => e.getClientRects().length > 0, named = (e) => (e.getAttribute('aria-label') || e.textContent || '').trim();
T.open = async (scene) => { T.ui?.close?.(); const old = document.getElementById('root'), root = document.createElement('div'); root.id = 'root'; old.replaceWith(root); T.ui = T.openScene(root, { scene: T.load(JSON.stringify(scene)), save: async () => ({ revision: 1 }), exportFile: async () => true, importFile: async () => null, artifactTexture: async () => null }); await nap(1200); return true; };
T.middle = () => { const c = [...document.querySelectorAll('#root canvas')].filter(shown).sort((a, b) => b.clientWidth * b.clientHeight - a.clientWidth * a.clientHeight)[0], r = c.getBoundingClientRect(); return { x: r.x + r.width / 2, y: r.y + r.height / 2, h: r.height }; };
T.press = async (re) => { const b = [...document.querySelectorAll('button,[role=tab]')].find((e) => shown(e) && re.test(named(e))); if (!b) throw new Error('no visible button ' + re + '; there are: ' + [...document.querySelectorAll('button')].filter(shown).map(named).join(', ')); b.click(); await nap(); };
T.tool = async (re) => { const has = () => [...document.querySelectorAll('button')].some((e) => shown(e) && re.test(named(e))); if (!has() && [...document.querySelectorAll('button')].some((e) => shown(e) && /^All tools$/.test(named(e)))) await T.press(/^All tools$/); if (!has()) await T.press(/^Tools$/); await T.press(re); };
const radio = (re) => [...document.querySelectorAll('input[type=radio],input[type=checkbox]')].find((e) => shown(e.closest('label') || e) && re.test((e.closest('label') || e).textContent));
T.has = (re) => !!radio(re); T.tick = async (re) => { const e = radio(re); if (!e) throw new Error('no choice ' + re); e.click(); await nap(700); }; T.look = () => T.ui.getScene().look;
T.colour = async (b) => { const i = new Image(); i.src = 'data:image/png;base64,' + b; await i.decode(); const c = document.createElement('canvas'); c.width = i.width; c.height = i.height; const x = c.getContext('2d'); x.drawImage(i, 0, 0); const d = x.getImageData(0, 0, c.width, c.height).data, s = [0, 0, 0]; for (let k = 0; k < d.length; k++) if (k % 4 < 3) s[k % 4] += d[k]; return s.map((v) => v / (d.length / 4) / 255); };
T.ready = true;`;
const html = (js, body) => `<!doctype html><html lang="en"><meta charset="utf-8"><title>21</title><link rel="stylesheet" href="/scene/scene.css"><link rel="stylesheet" href="/page.css"><body>${body}<script type="module" src="${js}"></script></body></html>`;
const FILES = { '/': [html('/page.mjs', '<canvas id="c"></canvas>'), 'text/html'], '/ui': [html('/ui.mjs', '<div id="root"></div>'), 'text/html'], '/page.mjs': [PAGE, 'text/javascript'], '/ui.mjs': [UI, 'text/javascript'],
  '/page.css': ['html,body{margin:0;height:100%}#root{height:100vh}body{--bg:#fbf8f1;--side:#f0eadd;--card:#fff;--text:#1e2126;--muted:#5b5f67;--line:#1e212617;--accent:#ffc53d;--on-accent:#1b1d21;--focus:#00798f}', 'text/css'] };

let server, base, chrome, home, failed = null; const tabs = [];
async function begin() {
  server = createServer(async (q, a) => { const path = decodeURIComponent(new URL(q.url, 'http://x').pathname); try { if (FILES[path]) { a.writeHead(200, { 'content-type': FILES[path][1], 'cache-control': 'no-store' }); a.end(FILES[path][0]); return; } const f = resolve(ROOT, '.' + path); if (!f.startsWith(SCENE) || !/\.(mjs|css)$/.test(f)) throw 0; const b = await readFile(f); a.writeHead(200, { 'content-type': f.endsWith('.css') ? 'text/css' : 'text/javascript', 'cache-control': 'no-store' }); a.end(b); } catch { a.writeHead(404); a.end(); } });
  await new Promise((f) => server.listen(0, '127.0.0.1', f)); base = `http://127.0.0.1:${server.address().port}`;
  home = await mkdtemp(join(tmpdir(), 'denbox-accept21-'));
  chrome = spawn(process.env.CHROME || '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', ['--headless=new', '--use-mock-keychain', '--password-store=basic', `--user-data-dir=${home}`, '--remote-debugging-port=0', '--no-first-run', '--no-default-browser-check', '--disable-background-networking', '--disable-sync', '--disable-extensions', '--force-color-profile=srgb', '--force-device-scale-factor=1', '--window-size=1280,860', 'about:blank'], { stdio: ['ignore', 'ignore', 'pipe'] });
  const ws = await new Promise((ok, no) => { let t = ''; const late = setTimeout(() => no(new Error('Chrome did not start: ' + t)), 30000); chrome.on('error', no); chrome.stderr.on('data', (d) => { t += d; const m = /ws:\/\/\S+/.exec(t); if (m) { clearTimeout(late); ok(m[0]); } }); chrome.once('exit', () => no(new Error('Chrome ended: ' + t))); });
  chrome.at = `http://${new URL(ws).host}`;
}
async function tab(path) {
  if (failed) throw new Error('Headless Chrome is needed for this test and did not run: ' + failed.message);
  const x = await (await fetch(chrome.at + '/json/new?' + encodeURIComponent('about:blank'), { method: 'PUT' })).json(), sock = new WebSocket(x.webSocketDebuggerUrl); await new Promise((f, g) => { sock.onopen = f; sock.onerror = () => g(new Error('no connection to the tab')); }); tabs.push(sock);
  let id = 0; const wait = new Map(), said = []; sock.onmessage = (e) => { const m = JSON.parse(e.data); if (m.id) { wait.get(m.id)?.(m); wait.delete(m.id); } else if (m.method === 'Runtime.exceptionThrown') said.push(m.params.exceptionDetails.exception?.description || m.params.exceptionDetails.text); };
  const send = (method, params = {}) => new Promise((f, g) => { const n = ++id, late = setTimeout(() => { wait.delete(n); g(new Error(method + ' had no answer in 90 s')); }, 90000); wait.set(n, (m) => { clearTimeout(late); f(m); }); sock.send(JSON.stringify({ id: n, method, params })); });
  const js = async (code) => { const m = await send('Runtime.evaluate', { expression: code, awaitPromise: true, returnByValue: true }); if (m.error || m.result.exceptionDetails) throw new Error((m.error?.message || m.result.exceptionDetails.exception?.description || m.result.exceptionDetails.text) + (said.length ? '\n' + said.join('\n') : '')); return m.result.result.value; };
  await send('Runtime.enable'); await send('Page.enable'); await send('Emulation.setEmulatedMedia', { features: [{ name: 'prefers-reduced-motion', value: 'reduce' }] }); await send('Page.navigate', { url: base + path });
  const end = Date.now() + 20000; while (!(await js('!!(globalThis.T && T.ready)').catch(() => false))) { if (Date.now() > end) throw new Error('The test page did not start: ' + said.join('\n')); await rest(50); }
  const t = { js, send }; try { t.cap = await js('T.start()'); } catch (e) { throw new Error((path.startsWith('/ui') ? 'scene/ui.mjs with openScene' : 'scene/gl.mjs with createRenderer(canvas, opts)') + ' is missing or does not start: ' + e.message); }
  if (!path.startsWith('/ui')) { await js(`T.cube('labelled',${J(cube(labelled))})`); await js(`T.cube('compass',${J(cube(compass))})`); await js(`T.cube('half',${J(cube(() => [.4, .4, .4], 16))})`); await js(`T.cube('fields',${J(cube(fields, 160))})`); }
  /** Sets the scene (when given), draws it and reads the canvas: at(x, y) is linear light. */
  t.draw = async (scene, cam, o = {}) => { if (scene) await js(`T.set(${J(scene)})`); const d = Buffer.from(await js(`T.shot(${J(cam)},${J(o)})`), 'base64'); assert.equal(d.length, W * W * 4); return { d, at: (x, y) => [0, 1, 2].map((k) => linear(d[(y * W + x) * 4 + k] / 255)) }; };
  return t;
}
before(async () => { try { await begin(); } catch (e) { failed = e; } });
after(async () => {
  tabs.forEach((s) => s.close()); server?.closeAllConnections(); server?.close();
  if (chrome?.pid && chrome.exitCode === null && chrome.signalCode === null) { const end = new Promise((f) => chrome.once('exit', f)); chrome.kill('SIGTERM'); await Promise.race([end, rest(5000)]); if (chrome.exitCode === null && chrome.signalCode === null) { chrome.kill('SIGKILL'); await end; } }
  if (home && home.startsWith(tmpdir()) && home.includes('denbox-accept21-')) await rm(home, { recursive: true, force: true, maxRetries: 5, retryDelay: 200 });
});
const pages = {}, page = (path = '/') => pages[path] ||= tab(path);
/** Compares many dots with what they must show. want(x, y) gives a colour or null. */
function compare(p, want, limit, what, least = 60) {
  let n = 0, worst = { e: -1 }; for (const [x, y] of grid()) { const w = want(x, y); if (!w) continue; n++; const got = p.at(x, y), e = far(got, w); if (e > worst.e) worst = { e, x, y, got, w }; }
  assert.ok(n >= least, `${what}: only ${n} dots could be compared`); assert.ok(worst.e <= limit, `${what}: at dot ${worst.x},${worst.y} the mirror shows ${say(worst.got)}, it should show ${say(worst.w)} (off by ${worst.e.toFixed(3)}, allowed ${limit})`); return { n, worst: worst.e };
}
const ballShows = (cam, at) => (x, y) => { const r = ball(cam, x, y, at); return r && compassOf(r); }, labelShows = (cam, at) => (x, y) => { const r = ball(cam, x, y, at); return r && label(r)?.c; };

test('the table of this test agrees with itself, so that a failure below is not its own', () => {
  for (let f = 0; f < 6; f++) { assert.deepEqual(dirOf(f, .5, .5).map((x) => Math.round(x) + 0), DIRS[f]); for (const [s, t] of [[.1, .2], [.8, .3], [.6, .9]]) { const q = cubeAt(dirOf(f, s, t)); assert.equal(q.f, f); assert.ok(Math.abs(q.s - s) + Math.abs(q.t - t) < 1e-9); } }
  // Worked by hand from the table (sc, tc, ma), one direction for each side.
  for (const [r, f, s, u] of [[[4, 2, -1], 0, .625, .25], [[-4, 2, -1], 1, .375, .25], [[1, 4, 2], 2, .625, .75], [[1, -4, 2], 3, .625, .25], [[1, 2, 4], 4, .625, .25], [[1, 2, -4], 5, .375, .25]]) assert.deepEqual(cubeAt(r), { f, s, t: u });
});

test('six cardinal directions: a flat mirror turned to each side of the labelled cube shows that side, the right way round', async (c) => {
  const t = await page();
  for (let f = 0; f < 6; f++) {
    const to = DIRS[f], d = unit(add(DIRS[(f + 2) % 6], DIRS[(f + 4) % 6], .5)), n = unit(add(to, d, -1)), up = Math.abs(n[1]) > .9 ? [0, 0, 1] : [0, 1, 0], x = unit(cross(up, n)), y = cross(n, x), cam = camera(mul(d, -4), [0, 0, 0], Math.abs(d[1]) > .8 ? [1, 0, 0] : [0, 1, 0], .7);
    const p = await t.draw({ shape: { flat: [0, 0, 1] }, matrix: matrix(x, y, n), cube: 'labelled' }, cam), seen = new Set(), sides = new Set();
    const r = compare(p, (px, py) => { const e = rayOf(cam, px, py), h = add(cam.eye, e, -dot(cam.eye, n) / dot(e, n)); if (Math.abs(dot(h, x)) > 2.9 || Math.abs(dot(h, y)) > 2.9) return null; const l = label(mirror(e, n)); // only where the ray meets the square
      if (l) { seen.add(l.mark); sides.add(l.f); } return l?.c; }, .06, `mirror towards ${AXES[f]}`);
    assert.deepEqual([...sides], [f]); assert.equal(seen.size, 3, 'the marks of the side were not all in the picture'); c.diagnostic(`${AXES[f]}: ${r.n} dots, worst ${r.worst.toFixed(3)}`);
  }
});

test('after camera rotation: the reflection in a ball stays fixed to the world, all around, from above and below, and rolled', async (c) => {
  const t = await page(); await t.js(`T.set(${J({ shape: 'ball', cube: 'compass' })})`); let all = 0, worst = 0;
  const cams = []; for (const high of [-60, 0, 35]) for (let turn = 0; turn < 360; turn += 45) { const a = turn * Math.PI / 180, b = high * Math.PI / 180; cams.push([`turned ${turn}, raised ${high}`, camera([5 * Math.sin(a) * Math.cos(b), 5 * Math.sin(b), 5 * Math.cos(a) * Math.cos(b)])]); }
  for (const roll of [45, 90, 180]) { const a = roll * Math.PI / 180; cams.push([`rolled ${roll}`, camera([0, 0, 5], [0, 0, 0], [Math.sin(a), Math.cos(a), 0])]); } cams.push(['straight down', camera([0, 5, 0], [0, 0, 0], [0, 0, -1])], ['straight up', camera([0, -5, 0], [0, 0, 0], [0, 0, 1])]);
  for (const [name, cam] of cams) { const r = compare(await t.draw(null, cam), ballShows(cam), .045, name); all += r.n; worst = Math.max(worst, r.worst); }
  c.diagnostic(`${cams.length} cameras, ${all} dots, worst ${worst.toFixed(3)}`);
  // The comparison can tell a picture that turns with the camera from one that does not.
  const front = camera([0, 0, 5]), side = camera([5, 0, 0]), p = await t.draw(null, side); assert.throws(() => compare(p, ballShows(front), .045, 'control'), /control: at dot/);
  // and the same with the labels: from each of six sides the middle of the ball shows the side that is behind the camera
  await t.js(`T.set(${J({ shape: 'ball', cube: 'labelled' })})`); for (let f = 0; f < 6; f++) { const cam = camera(mul(DIRS[f], 5), [0, 0, 0], f === 2 || f === 3 ? [0, 0, 1] : [0, 1, 0]), q = await t.draw(null, cam); compare(q, labelShows(cam), .08, `labels seen from ${AXES[f]}`); }
});

test('150 fields of chance colours: every one is found where the mirror law puts it, in a ball, in a flat mirror and in the sky', async (c) => {
  const t = await page(), found = new Set(); c.diagnostic('SEED=' + seed);
  for (let f = 0; f < 6; f++) { const cam = camera(mul(DIRS[f], 5), [0, 0, 0], f === 2 || f === 3 ? [0, 0, 1] : [0, 1, 0]), p = await t.draw({ shape: 'ball', cube: 'fields' }, cam); let n = 0, worst = { e: -1 };
    for (let y = 0; y < W; y++) for (let x = 0; x < W; x++) { const r = ball(cam, x, y), k = r && field(r); if (k == null) continue; n++; found.add(k); const e = far(p.at(x, y), FIELDS[k]); if (e > worst.e) worst = { e, x, y, k, got: p.at(x, y) }; }
    c.diagnostic(`ball from ${AXES[f]}: ${n} dots, worst ${worst.e.toFixed(3)}`); assert.ok(n > 1000 && worst.e < .1, `ball from ${AXES[f]}: dot ${worst.x},${worst.y} shows ${say(worst.got)}, field ${worst.k} is ${say(FIELDS[worst.k])}`); }
  assert.equal(found.size, 150, 'not every field was seen');
  for (let f = 0; f < 6; f++) { const up = f === 2 || f === 3 ? [0, 0, 1] : [0, 1, 0], n = DIRS[f], x = unit(cross(up, n)), cam = camera(mul(n, 2), [0, 0, 0], up, 1.2);
    compare(await t.draw({ shape: { flat: [0, 0, 1] }, matrix: matrix(x, cross(n, x), n), cube: 'fields' }, cam), (px, py) => { const k = field(mirror(rayOf(cam, px, py), n)); return k == null ? null : FIELDS[k]; }, .1, 'flat mirror towards ' + AXES[f]);
    const look = camera([0, 0, 0], n, up, 1.2); compare(await t.draw({ shape: 'ball', matrix: matrix([.01, 0, 0], [0, .01, 0], [0, 0, .01], mul(n, -3)), cube: 'fields' }, look, { skybox: true }), (px, py) => { const k = field(rayOf(look, px, py)); return k == null ? null : FIELDS[k]; }, .04, 'sky towards ' + AXES[f]); }
});

test('a camera that turns in place, tilts and zooms: the ball moves in the picture, what it reflects stays right', async () => {
  const t = await page(), eye = [1, 2, 5]; await t.js(`T.set(${J({ shape: 'ball', cube: 'compass' })})`);
  for (const [name, target, up, fov] of [['left', [-.8, 0, 0], [0, 1, 0], .6], ['right', [.8, 0, 0], [0, 1, 0], .6], ['high', [0, .8, 0], [0, 1, 0], .6], ['tilted', [.4, -.5, 0], [.6, .8, 0], .7], ['wide', [0, 0, 0], [0, 1, 0], 1.1]]) { const cam = camera(eye, target, up, fov); compare(await t.draw(null, cam), ballShows(cam), .045, name, 30); }
});

test('all edge modes show the same reflection, and no seam or dark line runs where two sides meet', async () => {
  const t = await page(), cam = camera([3, 2.4, 3.2]); await t.js(`T.set(${J({ shape: 'ball', cube: 'compass' })})`);
  for (const aa of ['off', 'msaa', 'supersample']) { const p = await t.draw(null, cam, { aa }); compare(p, ballShows(cam), .045, 'edges ' + aa); let worst = 0, at = null, n = 0; for (let y = 0; y < W; y++) for (let x = 0; x < W; x++) { const r = ball(cam, x, y); if (!r) continue; n++; const e = far(p.at(x, y), compassOf(r)); if (e > worst) { worst = e; at = [x, y, cubeAt(r)]; } } assert.ok(n > 5000 && worst < .06, `edges ${aa}: a dot is off by ${worst.toFixed(3)} at ${J(at)}`); }
});

test('a cube environment is far away: moving the ball and the camera together changes nothing', async () => {
  const t = await page(), by = [30, -7, 12], a = camera([3, 1, 4]), b = camera(add(a.eye, by), by);
  const p = await t.draw({ shape: 'ball', cube: 'compass' }, a), q = await t.draw({ shape: 'ball', cube: 'compass', matrix: matrix([1, 0, 0], [0, 1, 0], [0, 0, 1], by) }, b); compare(q, ballShows(b, by), .045, 'moved'); let worst = 0; for (const [x, y] of grid()) if (ball(a, x, y)) worst = Math.max(worst, far(p.at(x, y), q.at(x, y))); assert.ok(worst < .02, 'the reflection moved by ' + worst.toFixed(3));
});

test('turning, mirroring and stretching the object: the reflection follows its real surface, not its own axes', async () => {
  const t = await page(), cam = camera([.6, .5, 4.5]), a = .5, s = Math.sin(a), k = Math.cos(a);
  const turned = await t.draw({ shape: 'ball', cube: 'compass', matrix: matrix([k, 0, -s], [0, 1, 0], [s, 0, k]) }, cam); compare(turned, ballShows(cam), .045, 'a ball turned in place must look the same');
  const law = (n) => (x, y) => { const d = rayOf(cam, x, y); return compassOf(mirror(d, n)); };
  compare(await t.draw({ shape: { flat: [0, 0, 1] }, cube: 'compass', matrix: matrix([k, 0, -s], [0, 1, 0], [s, 0, k]) }, cam), law([s, 0, k]), .045, 'turned mirror');
  const n = unit([.2, .5, 1]); compare(await t.draw({ shape: { flat: n }, cube: 'compass' }, cam), law(n), .045, 'slanted mirror');
  compare(await t.draw({ shape: { flat: n }, cube: 'compass', matrix: matrix([-1, 0, 0], [0, 1, 0], [0, 0, 1]) }, cam), law(unit([-n[0], n[1], n[2]])), .045, 'mirrored with scale -1');
  compare(await t.draw({ shape: { flat: n }, cube: 'compass', matrix: matrix([1, 0, 0], [0, 3, 0], [0, 0, 1]) }, cam), law(unit([n[0], n[1] / 3, n[2]])), .045, 'stretched three times');
});

test('the surroundings behind the scene and the mirror agree on every direction', async () => {
  const t = await page(); for (let f = 0; f < 6; f++) { const cam = camera([0, 0, 0], DIRS[f], f === 2 || f === 3 ? [0, 0, 1] : [0, 1, 0], 1.2), p = await t.draw({ shape: 'ball', matrix: matrix([.01, 0, 0], [0, .01, 0], [0, 0, .01], mul(DIRS[f], -3)), cube: 'labelled' }, cam, { skybox: true }); compare(p, (x, y) => label(rayOf(cam, x, y))?.c, .03, 'looking at ' + AXES[f]); }
});

test('a brighter environment is brighter in the mirror and in the sky alike', async (c) => {
  // A perfect mirror shows what is there, so both must be the stored colour times the brightness.
  const t = await page(), wrong = []; for (const k of [.5, 1, 2]) { const at = camera([0, 0, 5]), m = (await t.draw({ shape: 'ball', cube: 'half', intensity: k }, at)).at(W / 2, W / 2)[1], sky = (await t.draw({ shape: 'ball', cube: 'half', intensity: k }, at, { skybox: true })).at(3, 3)[1]; c.diagnostic(`brightness ${k}: mirror ${m.toFixed(3)}, sky ${sky.toFixed(3)}, both should be ${(.4 * k).toFixed(3)}`); if (Math.abs(m - .4 * k) > .03) wrong.push(`mirror at ${k}: ${m.toFixed(3)}`); if (Math.abs(sky - .4 * k) > .03) wrong.push(`sky at ${k}: ${sky.toFixed(3)}, not ${(.4 * k).toFixed(3)}`); }
  assert.deepEqual(wrong, []);
});

test('a flat mirror gives back the same light whichever way it faces, also straight down', async (c) => {
  // Nothing else is in the scene and the light is even, so every direction must show .8.
  const t = await page(), got = []; await t.js(`T.cube('even',${J(cube(() => [.8, .8, .8], 16))})`); for (let f = 0; f < 6; f++) { const up = f === 2 || f === 3 ? [0, 0, 1] : [0, 1, 0], n = DIRS[f], x = unit(cross(up, n)); got.push((await t.draw({ shape: { flat: [0, 0, 1] }, matrix: matrix(x, cross(n, x), n), cube: 'even' }, camera(mul(n, 2), [0, 0, 0], up, 1.2))).at(W / 2, W / 2)[1]); }
  c.diagnostic('facing ' + got.map((x, f) => `${AXES[f]} ${x.toFixed(3)}`).join(', ')); assert.deepEqual(got.map((x, f) => Math.abs(x - .8) > .03 ? `${AXES[f]} ${x.toFixed(3)}, not .800` : '').filter(Boolean), []);
});

test('strength: white metal gives all of the light back, black gloss 4 percent, brightness multiplies, and light above 1 is kept', async (c) => {
  const t = await page(), cam = camera([0, 0, 5]), M = W / 2, even = (v) => cube(() => [v, v, v], 16); for (const [n, v] of [['one', 1], ['bright', 6]]) await t.js(`T.cube('${n}',${J(even(v))})`);
  compare(await t.draw({ shape: 'ball', cube: 'half' }, cam), (x, y) => ball(cam, x, y) && [.4, .4, .4], .03, 'white metal in even light');
  const black = (await t.draw({ shape: 'ball', cube: 'one', mat: { color: [0, 0, 0], metal: 0 } }, cam)).at(M, M)[1]; c.diagnostic('black gloss gives back ' + black.toFixed(4)); assert.ok(Math.abs(black - .04) < .012, `((1.5-1)/(1.5+1))^2 = 0.04 of the light, got ${black.toFixed(4)}`);
  // Fresnel, unpolarised, worked out in full; the usual short formula of Schlick stays within .01 of it at this angle.
  const fresnel = (k, n) => { const q = Math.sqrt(1 - (1 - k * k) / (n * n)), a = (k - n * q) / (k + n * q), b = (n * k - q) / (n * k + q); return (a * a + b * b) / 2; }, spot = Array.from({ length: M }, (_, i) => i).map((x) => { const d = rayOf(cam, x, M), b = dot(cam.eye, d), q = b * b - 24; return q < 0 ? null : [x, -dot(d, unit(add(cam.eye, d, -b - Math.sqrt(q))))]; }).filter(Boolean).sort((a, b) => Math.abs(a[1] - .3) - Math.abs(b[1] - .3))[0];
  const rim = (await t.draw({ shape: 'ball', cube: 'one', mat: { color: [0, 0, 0], metal: 0 } }, cam)).at(spot[0], M)[1]; c.diagnostic(`at a slant (cosine ${spot[1].toFixed(3)}) ${rim.toFixed(3)}, Fresnel says ${fresnel(spot[1], 1.5).toFixed(3)}`); assert.ok(Math.abs(rim - fresnel(spot[1], 1.5)) < .05, `black gloss at cosine ${spot[1].toFixed(3)} gives ${rim.toFixed(3)}`);
  const dense = (await t.draw({ shape: 'ball', cube: 'one', mat: { color: [0, 0, 0], metal: 0, ior: 2 } }, cam)).at(M, M)[1]; assert.ok(Math.abs(dense - 1 / 9) < .02, `index 2 gives back 1/9, got ${dense.toFixed(4)}`);
  const red = (await t.draw({ shape: 'ball', cube: 'half', mat: { color: [1, 0, 0] } }, cam)).at(M, M); assert.ok(far(red, [.4, 0, 0]) < .03, 'red metal colours the reflection: ' + say(red));
  const dull = (await t.draw({ shape: 'ball', cube: 'half', mat: { rough: 1 } }, cam)).at(M, M)[1]; assert.ok(dull > .15 && dull < .42, `rough metal in even light .4 gives ${dull.toFixed(3)}, never more than it gets and not black`);
  const twice = (await t.draw({ shape: 'ball', cube: 'half', intensity: 2 }, cam)).at(M, M)[1]; assert.ok(Math.abs(twice - .8) < .05, `brightness 2 of .4 is .8, got ${twice.toFixed(3)}`);
  const none = (await t.draw({ shape: 'ball', cube: 'half', intensity: 0 }, cam)).at(M, M)[1]; assert.ok(none < .01, `brightness 0 leaves ${none.toFixed(3)}`);
  const high = (await t.draw({ shape: 'ball', cube: 'bright' }, cam, { exposure: .125 })).at(M, M)[1]; assert.ok(Math.abs(high - .75) < .05, `light 6 at exposure 1/8 is .75, got ${high.toFixed(3)}`);
});

test('roughness blurs the reflected cube step by step without turning it', async (c) => {
  const t = await page(), cam = camera([4, 2, 3]), spread = []; for (const rough of [0, .3, .6, 1]) { const p = await t.draw({ shape: 'ball', cube: 'labelled', mat: { rough } }, cam); let sum = 0, n = 0; for (let y = 0; y < W; y++) for (let x = 1; x < W; x++) if (ball(cam, x, y) && ball(cam, x - 1, y)) { sum += far(p.at(x, y), p.at(x - 1, y)); n++; } spread.push(sum / n); }
  c.diagnostic('mean step between neighbours: ' + spread.map((x) => x.toFixed(4)).join(', ')); for (let i = 1; i < 4; i++) assert.ok(spread[i] < spread[i - 1], 'more roughness must not be sharper: ' + spread); assert.ok(spread[3] < spread[0] * .5, 'full roughness hardly blurs');
  for (let f = 0; f < 6; f++) { const q = camera(mul(DIRS[f], 5), [0, 0, 0], f === 2 || f === 3 ? [0, 0, 1] : [0, 1, 0]), m = (await t.draw({ shape: 'ball', cube: 'compass', mat: { rough: .7 } }, q)).at(W / 2, W / 2), k = f >> 1, other = [0, 1, 2].filter((x) => x !== k); // A rough metal may give back less light, so only the balance of the colours counts: more of this axis on its + side, less on its - side, the other two equal.
    const mean = (m[other[0]] + m[other[1]]) / 2, much = m[k] / mean; assert.ok((f % 2 ? much < .75 : much > 1.25) && Math.abs(m[other[0]] - m[other[1]]) < .1 * mean, `rough ball seen from ${AXES[f]} shows ${say(m)}`); }
});

test('another cube replaces the first at once, and changing it many times gives the memory back', async (c) => {
  const t = await page(), cam = camera([5, 0, 0]), swapped = cube((f, s, u) => mul(labelled(f ^ 1, s, u), 1)); await t.js(`T.cube('swapped',${J(swapped)})`);
  compare(await t.draw({ shape: 'ball', cube: 'labelled' }, cam), labelShows(cam), .08, 'first'); const p = await t.draw({ shape: 'ball', cube: 'swapped' }, cam); compare(p, (x, y) => { const r = ball(cam, x, y), l = r && label(r); if (!l) return null; const q = cubeAt(r); return labelled(l.f ^ 1, q.s, q.t); }, .08, 'second');
  const own = await t.js('T.made'), a = await t.js('T.stats()'); for (let i = 0; i < 20; i++) await t.draw({ shape: 'ball', cube: i % 2 ? 'swapped' : 'labelled' }, cam); const b = await t.js('T.stats()'); c.diagnostic(`things on the chip ${a.objects} then ${b.objects}, bytes ${a.bytes} then ${b.bytes}`); const later = await t.js('T.made'); c.diagnostic(`textures counted by the test ${own} then ${later}`); assert.ok(own > 0); assert.equal(later, own); assert.equal(b.objects, a.objects); assert.equal(b.bytes, a.bytes); assert.deepEqual(await t.js('T.err()'), []);
});

const ACCIDENT = /TypeError|RangeError|undefined|null|not a function|is not iterable/;
test('a cube with one side missing is refused in words or replaced, and does not stop the drawing with a program error', async () => {
  const t = await page(), cam = camera([2, 1, 5]); let said = ''; try { await t.draw({ shape: 'ball', raw: 'hole' }, cam); } catch (e) { said = e.message.split('\n')[0]; }
  compare(await t.draw({ shape: 'ball', cube: 'compass' }, cam), ballShows(cam), .045, 'a good cube afterwards'); assert.doesNotMatch(said, ACCIDENT, 'one side is null: ' + said);
});

test('wrong or missing environments: a clear refusal or a calm picture, never a broken one, and the next good cube works', async (c) => {
  const t = await page(), cam = camera([2, 1, 5]); await t.js('T.err()');
  for (const raw of [undefined, 'none', 'five', 'empty', 'short', 'nan', 'infinite', 'huge', 'nosize', 'text']) {
    let said = null, p = null; try { p = await t.draw(raw ? { shape: 'ball', raw } : { shape: 'ball' }, cam); } catch (e) { said = e.message.split('\n')[0]; } const errors = await t.js('T.err()'); c.diagnostic(`${raw || 'no cube'}: ${said ? 'refused: ' + said : 'drawn, middle ' + say(p.at(W / 2, W / 2))}`);
    if (said) assert.doesNotMatch(said, ACCIDENT, `${raw}: ${said}`); assert.deepEqual(errors, [], `${raw}: WebGL reports errors ${errors}`);
    if (!raw || raw === 'none') { assert.ok(p, 'a scene without a cube must still be drawn'); assert.ok(Math.max(...p.at(W / 2, W / 2)) > .02, 'without a cube the ball is black'); }
    compare(await t.draw({ shape: 'ball', cube: 'compass' }, cam), ballShows(cam), .045, `a good cube after ${raw || 'no cube'}`);
  }
});

test('sides that are too short, not a number or infinite are refused in words or replaced, never silently a black mirror', async (c) => {
  const t = await page(), cam = camera([2, 1, 5]), black = []; for (const raw of ['short', 'nan', 'infinite']) { let p; try { p = await t.draw({ shape: 'ball', raw }, cam); } catch (e) { c.diagnostic(`${raw}: ${e.message.split('\n')[0]}`); continue; } const top = Math.max(...grid().filter(([x, y]) => ball(cam, x, y)).map(([x, y]) => Math.max(...p.at(x, y)))); if (top < .02) black.push(`${raw}: brightest dot ${top.toFixed(3)}`); }
  assert.deepEqual(black, []);
});

test('after the graphics chip was lost and came back, the same reflection is there', async () => {
  const t = await page(), cam = camera([-3, 2, 3]); compare(await t.draw({ shape: 'ball', cube: 'compass' }, cam), ballShows(cam), .045, 'before'); await t.js('T.lose()'); compare(await t.draw(null, cam), ballShows(cam), .045, 'after');
});

test('a device that cannot draw into float pictures still reflects the six sides it was given', async (c) => {
  const t = await page('/?nofloat'), cam = camera([3, 1.5, 4]); assert.equal(t.cap.floatTargets, false, 'the weaker device was not simulated'); const p = await t.draw({ shape: 'ball', cube: 'labelled' }, cam); c.diagnostic('middle of the ball ' + say(p.at(W / 2, W / 2))); compare(p, labelShows(cam), .09, 'without float targets');
});

const lum = (c) => .2126 * c[0] + .7152 * c[1] + .0722 * c[2];
test('the light sets of looks.mjs: six finite sides each, an unknown name is refused, and the labelled one reads +X, -X, +Z, -Z in the sky and reversed in a mirror', async (c) => {
  const t = await page(), n = 128; for (const name of ['softbox', 'window', 'evening', 'neutral', 'directions']) { const e = await t.js(`T.looks('${name}',${n}).then((e)=>({...e,faces:${name === 'directions'}?e.faces:null}))`); assert.equal(e.count, 6, name); assert.equal(e.size, n); assert.ok(e.finite, name + ' has a wrong value or length'); }
  await assert.rejects(t.js(`T.looks('nowhere',${n})`), /nowhere/);
  // The sign stands left of the letter and has less ink than it; the small arrow points up, so it is in the upper half.
  const ink = (p) => { let left = 0, right = 0, top = 0, low = 0; const base_ = Math.max(...grid(3).filter(([x, y]) => Math.hypot(x - W / 2, y - W / 2) < W * .45).map(([x, y]) => lum(p.at(x, y)))); for (let y = 0; y < W; y++) for (let x = 0; x < W; x++) { const u = (x + .5) / W, v = (y + .5) / W; if (lum(p.at(x, y)) > base_ * .5) continue; if (v > .38 && v < .7) u < .45 ? left++ : u > .55 ? right++ : 0; if (u > .4 && u < .6) v < .32 && v > .1 ? top++ : v > .77 && v < .9 ? low++ : 0; } return { left, right, top, low }; };
  for (const f of [0, 1, 4, 5]) { const cam = camera([0, 0, 0], DIRS[f], [0, 1, 0], Math.PI / 2 * .95), sky = ink(await t.draw({ shape: 'ball', matrix: matrix([.01, 0, 0], [0, .01, 0], [0, 0, .01], mul(DIRS[f], -3)), cube: 'directions' }, cam, { skybox: true })), back = camera(mul(DIRS[f], 2), [0, 0, 0], [0, 1, 0], Math.PI / 2 * .95), x = unit(cross([0, 1, 0], DIRS[f])), m = ink(await t.draw({ shape: { flat: [0, 0, 1] }, matrix: matrix(x, [0, 1, 0], DIRS[f]), cube: 'directions' }, back));
    c.diagnostic(`${AXES[f]} sky ${J(sky)} mirror ${J(m)}`); assert.ok(sky.left > 20 && sky.right > sky.left * 1.2, `${AXES[f]} is not readable in the sky: ${J(sky)}`); assert.ok(sky.top > 20 && sky.low === 0, `${AXES[f]} stands on its head in the sky`); assert.ok(m.right > 20 && m.left > m.right * 1.2, `${AXES[f]} is not reversed in the mirror: ${J(m)}`); assert.ok(m.top > 20 && m.low === 0, `${AXES[f]} stands on its head in the mirror`); }
});

test('the names on the six sides of the labelled light set are the right ones, read as letters from the picture', async (c) => {
  // X is the same after a mirror left-right and top-bottom, Y only left-right, Z after neither. A plus has more ink than a minus.
  const t = await page(), sign = []; await t.js(`T.looks('directions',128).then(() => 1)`);
  for (let f = 0; f < 6; f++) { const up = f === 2 ? [0, 0, -1] : f === 3 ? [0, 0, 1] : [0, 1, 0], p = await t.draw({ shape: 'ball', matrix: matrix([.01, 0, 0], [0, .01, 0], [0, 0, .01], mul(DIRS[f], -3)), cube: 'directions' }, camera([0, 0, 0], DIRS[f], up, Math.PI / 2 * .95), { skybox: true });
    const top = Math.max(...grid(3).filter(([x, y]) => Math.hypot(x - W / 2, y - W / 2) < W * .45).map(([x, y]) => lum(p.at(x, y)))), dark = (x, y) => lum(p.at(x, y)) < top * .5, all = []; for (let y = Math.ceil(W * .34); y < W * .74; y++) for (let x = Math.ceil(W * .1); x < W * .9; x++) if (dark(x, y)) all.push([x, y]);
    // Two groups of ink side by side: cut at the widest empty gap between columns.
    const cols = [...new Set(all.map((q) => q[0]))].sort((a, b) => a - b); let cut = 0, gap = 1; for (let i = 1; i < cols.length; i++) if (cols[i] - cols[i - 1] > gap) { gap = cols[i] - cols[i - 1]; cut = cols[i]; } assert.ok(cut, `${AXES[f]}: no gap between sign and letter`);
    const letter = all.filter((q) => q[0] >= cut), xs = letter.map((q) => q[0]), ys = letter.map((q) => q[1]), x0 = Math.min(...xs), x1 = Math.max(...xs), y0 = Math.min(...ys), y1 = Math.max(...ys), has = new Set(letter.map(String)), same = (g) => letter.filter((q) => has.has(String(g(q)))).length / letter.length, wide = same(([x, y]) => [x0 + x1 - x, y]), high = same(([x, y]) => [x, y0 + y1 - y]);
    const read = wide > .8 ? high > .8 ? 'X' : 'Y' : 'Z'; sign.push(all.length - letter.length); c.diagnostic(`${AXES[f]}: read ${read}, left-right ${wide.toFixed(2)}, top-bottom ${high.toFixed(2)}, sign ${sign[f]} dots`); assert.equal(read, AXES[f][1], 'letter on side ' + AXES[f]); }
  for (const f of [0, 2, 4]) assert.ok(sign[f] > sign[f + 1] * 1.2, `${AXES[f]} and ${AXES[f + 1]} have the same sign: ${sign}`);
});

// ---- The workspace
const chromeBall = (eye, environment) => ({ schema: 1, name: 'Mirror ball', units: 'm', next: 2, objects: { o1: { id: 'o1', name: 'Ball', kind: 'mesh', parent: null, visible: true, transform: { t: [0, 0, 0], r: [0, 0, 0], s: [1, 1, 1] }, mat: 'm1', source: { shape: 'sphere', radius: .1, segs: 96 } } }, materials: { m1: { name: 'Chrome', color: [1, 1, 1], alpha: 1, metal: 1, rough: 0, ior: 1.5, emit: 0, double: false, map: null, wrap: 'repeat', filter: 'mip' } }, lights: {}, camera: { eye, target: [0, 0, 0], up: [0, 1, 0], fov: 35 }, anim: { length: 2, fps: 30, tracks: [] }, links: [], assets: {}, look: { environment, brightness: 1, exposure: 1, bloom: 0, grain: 0, sky: false, backdrop: null, focus: null } });
const middle = async (t) => { const m = await t.js('T.middle()'), s = await t.send('Page.captureScreenshot', { format: 'png', clip: { x: Math.round(m.x) - 3, y: Math.round(m.y) - 3, width: 6, height: 6, scale: 1 } }); return t.js(`T.colour(${J(s.result.data)})`); };

test('in the workspace the labelled cube can be chosen by a person, and the picture changes', async (c) => {
  const t = await page('/ui'); await t.js(`T.open(${J(chromeBall([.25, .1, .3], 'softbox'))})`); const was = await middle(t);
  await t.js('T.tool(/^Light and lens/)'); const plain = await t.js('T.has(/Labelled directions/)'); c.diagnostic('Labelled directions offered without the advanced measurements: ' + plain);
  if (!plain) { await t.js('T.tool(/^Advanced/)'); await t.js('T.tick(/Show them over the picture/)'); await t.js('T.tool(/^Light and lens/)'); }
  assert.ok(await t.js('T.has(/Labelled directions/)'), 'the labelled cube cannot be reached, not even with Advanced on'); await t.js('T.tick(/Labelled directions/)'); assert.equal((await t.js('T.look()')).environment, 'directions'); await rest(600);
  const now = await middle(t); c.diagnostic(`middle of the ball ${say(was)} then ${say(now)}`); assert.ok(far(was, now) > .05, 'the reflection did not change'); assert.deepEqual(await t.js('T.errors'), []);
});

test('in the workspace the ball shows the side behind the camera from six directions', async (c) => {
  const g = await page(), e = await g.js(`T.looks('directions',64)`), t = await page('/ui'), got = [], want = [];
  // The film look bends the tones but keeps their order, so the order of the six sides is compared in every colour, away from the letters.
  for (let f = 0; f < 6; f++) { const d = dirOf(f, .84, .84), q = cubeAt(d), i = (Math.floor(q.t * 64) * 64 + Math.floor(q.s * 64)) * 3; want.push(e.faces[f].slice(i, i + 3)); await t.js(`T.open(${J(chromeBall(mul(d, .4), 'directions'))})`); got.push(await middle(t)); }
  c.diagnostic('seen ' + got.map((x, f) => AXES[f] + say(x)).join(' ')); c.diagnostic('cube, sRGB ' + want.map((x, f) => AXES[f] + say(x.map(encoded))).join(' '));
  let n = 0; for (let k = 0; k < 3; k++) for (let a = 0; a < 6; a++) for (let b = 0; b < 6; b++) if (encoded(want[a][k]) - encoded(want[b][k]) > .1) { n++; assert.ok(got[a][k] > got[b][k], `${'red green blue'.split(' ')[k]}: ${AXES[a]} must be brighter than ${AXES[b]}, seen ${say(got[a])} and ${say(got[b])}`); } assert.ok(n > 20);
});

test('in the workspace, dragging the camera round by a quarter brings the neighbouring side into the ball', async (c) => {
  const t = await page('/ui'), from = mul(dirOf(4, .84, .84), .4); await t.js(`T.open(${J(chromeBall(from, 'directions'))})`); const was = await middle(t), eye = () => t.js('(() => { const k = T.ui.view.camera(); return k.eye.map((x, i) => x - k.target[i]); })()'), angle = (e) => Math.atan2(e[0], e[2]) * 180 / Math.PI, start = await eye(), m = await t.js('T.middle()'), mouse = (type, x, y, buttons) => t.send('Input.dispatchMouseEvent', { type, x, y, button: type === 'mouseMoved' && !buttons ? 'none' : 'left', buttons, clickCount: 1 });
  // Start on empty ground beside the ball, so that the camera is dragged and not the ball.
  const x0 = m.x - m.h * .42, y0 = m.y - m.h * .3; let turned = 0, x = x0; await mouse('mouseMoved', x0, y0, 0); await mouse('mousePressed', x0, y0, 1);
  for (let i = 0; i < 400 && Math.abs(turned) < 89; i++) { x += 3; await mouse('mouseMoved', x, y0, 1); await rest(16); turned = ((angle(await eye()) - angle(start) + 540) % 360) - 180; } await mouse('mouseReleased', x, y0, 0); await rest(700);
  const e = await eye(), q = cubeAt(e); c.diagnostic(`dragged ${x - x0} px, turned ${turned.toFixed(1)} degrees, now ${AXES[q.f]} at ${q.s.toFixed(2)}, ${q.t.toFixed(2)}`); assert.ok(Math.abs(Math.abs(turned) - 90) < 6, `the camera turned by ${turned.toFixed(1)} degrees`); assert.ok(q.f !== 4, 'still the same side');
  const now = await middle(t); await t.js(`T.open(${J(chromeBall(e, 'directions'))})`); const fresh = await middle(t); c.diagnostic(`after the drag ${say(now)}, opened there anew ${say(fresh)}, before ${say(was)}`);
  assert.ok(far(now, fresh) < .03, 'after a drag the ball does not show what the same view shows when it is opened anew'); assert.ok(far(now, was) > .05, 'the reflection did not follow the camera');
});

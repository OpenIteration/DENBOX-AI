// Weights inside a triangle: they say where a hit lies between the three corners, and mix normals and picture places. The main example is
// worked out by hand, and a triangle without area has no weights.
// Run: node --test tests/scene/accept/15.test.mjs
// Expected weights, rays and colours are worked out in this file (areas and a pinhole camera), never by the engine.
import {test, before, after} from 'node:test';
import assert from 'node:assert/strict';
import {createServer} from 'node:http';
import {spawn} from 'node:child_process';
import {existsSync} from 'node:fs';
import {readFile, mkdtemp, rm} from 'node:fs/promises';
import {inflateSync} from 'node:zlib';
import {tmpdir} from 'node:os';
import {join, extname, resolve} from 'node:path';

const top = resolve(import.meta.dirname, '../../..'), wait = (ms) => new Promise((f) => setTimeout(f, ms));
const EXE = process.env.CHROME || '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome';
const W = 480, H = 360, FOV = 40, TRI = [[0, 0, 0], [4, 0, 0], [0, 4, 0]];

// ---- Mathematics of this file
const add = (a, b) => a.map((x, i) => x + b[i]), sub = (a, b) => a.map((x, i) => x - b[i]), mul = (a, s) => a.map((x) => x * s), dot = (a, b) => a.reduce((s, x, i) => s + x * b[i], 0);
const cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]], len = (a) => Math.sqrt(dot(a, a)), unit = (a) => mul(a, 1 / len(a));
const blend = (w, l) => l[0].map((_, k) => w[0] * l[0][k] + w[1] * l[1][k] + w[2] * l[2][k]);
/** Weights as ratios of signed areas, seen along the axis where the triangle is largest. */
function areas(p, a, b, c) { const n = cross(sub(b, a), sub(c, a)).map(Math.abs), k = n.indexOf(Math.max(...n)), i = (k + 1) % 3, j = (k + 2) % 3, s = (u, v, w) => (v[i] - u[i]) * (w[j] - u[j]) - (v[j] - u[j]) * (w[i] - u[i]), all = s(a, b, c); return [s(p, b, c) / all, s(a, p, c) / all, s(a, b, p) / all]; }
/** A pinhole camera: from a place in the picture to a ray, and from a place in space to the picture. */
function pinhole({eye, target, up = [0, 1, 0]}) {
  const f = unit(sub(target, eye)), r = unit(cross(f, up)), u = cross(r, f), k = H / 2 / Math.tan(FOV * Math.PI / 360);
  return {eye, ray: (x, y) => add(add(mul(f, k), mul(r, x - W / 2)), mul(u, H / 2 - y)), at: (p) => { const d = sub(p, eye), z = dot(d, f); return [W / 2 + dot(d, r) / z * k, H / 2 - dot(d, u) / z * k]; }};
}
/** Where the ray through a place meets the plane of a triangle, and the weights there. */
function meet(cam, x, y, t) { const d = cam.ray(x, y), n = cross(sub(t[1], t[0]), sub(t[2], t[0])), s = dot(sub(t[0], cam.eye), n) / dot(d, n), p = add(cam.eye, mul(d, s)); return {p, s, w: areas(p, ...t)}; }
const dice = (s) => () => { s = s + 0x6D2B79F5 | 0; let t = Math.imul(s ^ s >>> 15, 1 | s); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; };
const close = (got, want, by, what) => { assert.ok(Array.isArray(got) && got.length === want.length, `${what}: ${JSON.stringify(got)} instead of ${JSON.stringify(want)}`); got.forEach((x, i) => assert.ok(Math.abs(x - want[i]) <= by, `${what}: ${JSON.stringify(got)} instead of ${JSON.stringify(want)} (allowed: ${by})`)); };
const need = (...names) => { for (const n of names) assert.ok(existsSync(join(top, 'scene', n)), `scene/${n} does not exist yet, so check 15 cannot pass`); };
const math = async () => { need('math.mjs'); const m = await import('../../../scene/math.mjs'); for (const n of ['bary', 'rayTri']) assert.equal(typeof m[n], 'function', `scene/math.mjs has no ${n}(), which this test calls`); return m; };

// ---- The numbers
test('the example worked out by hand: one half and two quarters', async () => {
  const {bary} = await math(); assert.deepEqual([...bary([1, 1, 0], ...TRI)], [.5, .25, .25]);
  close([...bary([1, 1, 0], TRI[1], TRI[2], TRI[0])], [.25, .25, .5], 1e-15, 'the weights follow the order of the corners'); close([...bary([1, 1, 0], TRI[0], TRI[2], TRI[1])], [.5, .25, .25], 1e-15, 'clockwise');
});
test('corners, middles of edges, the centre and places outside', async () => {
  const {bary} = await math();
  for (const [p, w] of [[[0, 0, 0], [1, 0, 0]], [[4, 0, 0], [0, 1, 0]], [[0, 4, 0], [0, 0, 1]], [[2, 0, 0], [.5, .5, 0]], [[2, 2, 0], [0, .5, .5]], [[0, 2, 0], [.5, 0, .5]], [[4 / 3, 4 / 3, 0], [1 / 3, 1 / 3, 1 / 3]], [[4, 4, 0], [-1, 1, 1]], [[-1, 0, 0], [1.25, -.25, 0]], [[0, -1, 0], [1.25, 0, -.25]]]) close([...bary(p, ...TRI)], w, 1e-15, `at ${p}`);
});
test('2000 triangles of all sizes and places: areas, sum and the way back', async () => {
  const {bary} = await math(), r = dice(15); let tried = 0;
  for (let n = 0; n < 2000; n++) {
    const size = 10 ** (r() * 8 - 5), off = [0, 1, 2].map(() => (r() - .5) * size * 20), t = [0, 1, 2].map(() => off.map((o) => o + (r() - .5) * size)), e = [sub(t[1], t[0]), sub(t[2], t[0]), sub(t[2], t[1])].map(len); if (len(cross(sub(t[1], t[0]), sub(t[2], t[0]))) < .02 * Math.max(...e) ** 2) continue;
    tried++; const v = r() * 3 - 1, w = r() * 3 - 1, want = [1 - v - w, v, w], p = blend(want, t), got = bary(p, ...t); assert.ok(got, `triangle ${n} of size ${size} is called degenerate`);
    close([...got], want, 1e-9, `triangle ${n}`); close([...got], areas(p, ...t), 1e-9, `triangle ${n}, areas`); assert.ok(Math.abs(got[0] + got[1] + got[2] - 1) < 1e-12, 'sum'); close(blend(got, t), p, size * 1e-9, `way back ${n}`);
  }
  assert.ok(tried > 1500, `only ${tried} triangles were tried`);
});
test('a triangle without area has no weights', async () => {
  const {bary, rayTri} = await math();
  const bad = {'on one line': [[0, 0, 0], [2, 2, 0], [4, 4, 0]], 'on one line, tenths': [[.1, .1, .1], [.2, .2, .2], [.3, .3, .3]], 'on one line, thirds': [[1 / 3, 1 / 7, 0], [2 / 3, 2 / 7, 0], [1, 3 / 7, 0]], 'two equal corners': [[0, 0, 0], [0, 0, 0], [0, 4, 0]], 'last two equal': [[0, 0, 0], [4, 0, 0], [4, 0, 0]], 'first and last equal': [[1, 2, 3], [4, 0, 0], [1, 2, 3]], 'one point': [[1, 1, 0], [1, 1, 0], [1, 1, 0]], 'far away, one line': [[1000.1, 0, 0], [1000.2, 0, 0], [1000.3, 0, 0]]};
  for (const [name, t] of Object.entries(bad)) { for (const p of [[1, 1, 0], t[0], t[1], [0, 0, 0]]) assert.equal(bary(p, ...t), null, `${name}, point ${p}`); assert.equal(rayTri([t[1][0], t[1][1], 9], [0, 0, -1], ...t), null, `a ray hits the triangle "${name}"`); }
  for (const x of [NaN, Infinity]) assert.equal(bary([1, 1, 0], [0, 0, 0], [x, 0, 0], [0, 4, 0]), null, `a corner at ${x}`);
});
test('small, large and thin triangles are not degenerate', async () => {
  const {bary} = await math(); for (const s of [1e-6, 1e-3, 1e3, 1e6]) close([...(bary([s, s, 0], ...TRI.map((p) => mul(p, s))) || [])], [.5, .25, .25], 1e-12, `scale ${s}`);
  close([...(bary([.5, 2.5e-6, 0], [0, 0, 0], [1, 0, 0], [0, 1e-5, 0]) || [])], [.25, .5, .25], 1e-9, 'one metre long and a hundredth of a millimetre wide');
});
test('a ray reports the same weights', async () => {
  const {rayTri} = await math(), r = dice(7), g = (h) => [h.u, h.v, h.w]; close(g(rayTri([1, 1, 5], [0, 0, -1], ...TRI)), [.5, .25, .25], 1e-15, 'straight down at (1,1)');
  assert.equal(rayTri([2.1, 2, 5], [0, 0, -1], ...TRI), null, 'beside it'); assert.equal(rayTri([1, 1, 5], [1, 0, 0], ...TRI), null, 'along it');
  const far = rayTri([2, .8, 5], [0, 0, -2], ...TRI); close(g(far), [.3, .5, .2], 1e-15, 'three different weights at (2,0.8)'); close([far.t], [2.5], 1e-15, 'five metres at two metres a step'); assert.equal(rayTri([1, 1, 5], [0, 0, 1], ...TRI), null, 'the triangle is behind the ray'); assert.equal(rayTri([-.1, 1, 5], [0, 0, -1], ...TRI), null, 'left of it'); assert.equal(rayTri([1, -.1, 5], [0, 0, -1], ...TRI), null, 'below it');
  let hits = 0, misses = 0;
  for (let n = 0; n < 1500; n++) { const t = [0, 1, 2].map(() => [r() * 4, r() * 4, r() * 4]); const v = r() * 2 - .5, w = r() * 2 - .5, want = [1 - v - w, v, w], p = blend(want, t), o = [r() * 9 - 3, r() * 9 - 3, 9 + r()], d = sub(p, o); if (Math.abs(dot(unit(cross(sub(t[1], t[0]), sub(t[2], t[0]))), unit(d))) < .05 || Math.abs(Math.min(...want)) < 1e-6) continue; const h = rayTri(o, d, ...t); if (Math.min(...want) < 0) { misses++; assert.equal(h, null, `ray ${n} hits outside, at ${want}`); continue; } hits++; assert.ok(h, `ray ${n} misses`); close(g(h), want, 1e-9, `ray ${n}`); close([h.t], [1], 1e-9, `ray ${n}, distance`); }
  assert.ok(hits > 100 && misses > 500, `${hits} hits and ${misses} misses tried`);
});

// ---- A page of its own on this machine, and a headless Chrome
const HTML = (page) => `<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><link rel="stylesheet" href="/scene/scene.css"><style>html,body{margin:0;height:100%;background:#fff}</style><body><div id="el"></div><script type="module" src="/${page}.mjs"></script>`;
const CATCH = `const T = window.T = {errors: []}; addEventListener('error', (e) => T.errors.push(e.message)); addEventListener('unhandledrejection', (e) => T.errors.push(String(e.reason?.stack || e.reason)));`;
const GPU_PAGE = `${CATCH}
T.start = async () => { const {createRenderer} = await import('/scene/gl.mjs'), c = document.createElement('canvas'); c.width = ${W}; c.height = ${H}; c.style.cssText = 'display:block;width:${W}px;height:${H}px'; document.body.prepend(c); T.canvas = c; T.R = createRenderer(c); return !!T.R; };
T.set = (items, mats, tex) => { T.R.setScene(items.map((x) => ({...x, mesh: {pos: Float32Array.from(x.mesh.pos), nor: Float32Array.from(x.mesh.nor), uv: Float32Array.from(x.mesh.uv), idx: Uint32Array.from(x.mesh.idx), groups: x.mesh.groups}})), mats, tex ? {t: T.grid()} : {}, {}); };
T.grid = () => { const n = 256, data = new Uint8Array(n * n * 4); for (let y = 0; y < n; y++) for (let x = 0; x < n; x++) data.set([x, y, 0, 255], (y * n + x) * 4); return {width: n, height: n, data}; };
T.draw = (cam, o) => { T.R.render(cam, {aa: 'off', dither: false, tone: false, background: [0, 0, 0, 1], ...o}); const c = document.createElement('canvas'); c.width = ${W}; c.height = ${H}; const g = c.getContext('2d', {willReadFrequently: true}); g.drawImage(T.canvas, 0, 0); const d = g.getImageData(0, 0, ${W}, ${H}).data; let s = ''; for (let i = 0; i < d.length; i += 8192) s += String.fromCharCode(...d.subarray(i, i + 8192)); return btoa(s); };
T.picks = (l) => l.map(([x, y]) => { const h = T.R.pick(x, y); return h && {object: h.object, face: h.face, bary: h.bary && [...h.bary], point: h.point && [...h.point], uv: h.uv && [...h.uv]}; });
T.ready = true;`;
const DESK_PAGE = `${CATCH}
Object.assign(document.getElementById('el').style, {position: 'absolute', inset: 0});
T.start = async (glb) => { const {openScene} = await import('/scene/ui.mjs'), {emptyScene, apply} = await import('/scene/model.mjs');
  const s = apply(emptyScene('Weights'), [{op: 'set', id: 'camera', path: 'eye', value: [1.5, 1.5, 12]}, {op: 'set', id: 'camera', path: 'target', value: [1.5, 1.5, 0]}]).scene;
  T.ui = openScene(document.getElementById('el'), {scene: s, time: 0, save: async () => ({revision: 1}), exportFile: async () => ({}), importFile: async () => ({name: 'triangle.glb', bytes: Uint8Array.from(atob(glb), (c) => c.charCodeAt(0))}), artifactTexture: async () => null, askModel: async () => ''}); };
T.ready = true;`;
let server, base, child, home, sock, send;
before(async () => {
  assert.ok(existsSync(EXE), 'Google Chrome is needed to read real pixels: ' + EXE);
  const own = {'/gpu.html': ['text/html', HTML('gpu')], '/desk.html': ['text/html', HTML('desk')], '/gpu.mjs': ['text/javascript', GPU_PAGE], '/desk.mjs': ['text/javascript', DESK_PAGE]}, types = {'.mjs': 'text/javascript', '.css': 'text/css'};
  server = createServer(async (q, a) => { const path = new URL(q.url, 'http://x').pathname; try { if (own[path]) { a.writeHead(200, {'content-type': own[path][0], 'cache-control': 'no-store'}); return a.end(own[path][1]); } if (!/^\/scene\/[\w.-]+$/.test(path) || !types[extname(path)]) throw 0; const b = await readFile(join(top, path)); a.writeHead(200, {'content-type': types[extname(path)], 'cache-control': 'no-store'}); a.end(b); } catch { a.writeHead(404); a.end(); } });
  await new Promise((f) => server.listen(0, '127.0.0.1', f)); base = `http://127.0.0.1:${server.address().port}`;
  home = await mkdtemp(join(tmpdir(), 'denbox-accept15-'));
  child = spawn(EXE, ['--headless=new', '--use-mock-keychain', '--password-store=basic', '--remote-debugging-port=0', `--user-data-dir=${home}`, '--no-first-run', '--no-default-browser-check', '--disable-extensions', '--disable-background-networking', '--disable-component-update', '--disable-sync', '--mute-audio', '--window-size=1200,900', 'about:blank'], {stdio: ['ignore', 'ignore', 'pipe']});
  const ws = await new Promise((yes, no) => { let s = ''; child.stderr.on('data', (d) => { s += d; const m = /ws:\/\/\S+/.exec(s); if (m) yes(m[0]); }); child.once('exit', () => no(new Error('Chrome ended: ' + s.slice(-400)))); setTimeout(() => no(new Error('Chrome did not start: ' + s.slice(-400))), 30000).unref(); });
  sock = new WebSocket(ws); await new Promise((f, g) => { sock.onopen = f; sock.onerror = g; });
  let id = 0; const waiting = new Map(); sock.onmessage = (e) => { const m = JSON.parse(e.data), w = waiting.get(m.id); if (w) { waiting.delete(m.id); m.error ? w[1](new Error(m.error.message)) : w[0](m.result); } };
  send = (method, params = {}, sessionId) => new Promise((yes, no) => { waiting.set(++id, [yes, no]); sock.send(JSON.stringify({id, method, params, sessionId})); });
});
after(async () => {
  sock?.close(); if (child && child.exitCode === null) { const gone = new Promise((f) => child.once('exit', f)); child.kill('SIGTERM'); await Promise.race([gone, wait(5000)]); if (child.exitCode === null && child.signalCode === null) child.kill('SIGKILL'); }
  server?.closeAllConnections(); server?.close(); if (home?.includes('denbox-accept15-')) await rm(home, {recursive: true, force: true, maxRetries: 5, retryDelay: 200}).catch(() => {});
});
function readPNG(b) {
  let p = 8, w = 0, h = 0, n = 0; const parts = []; while (p < b.length) { const l = b.readUInt32BE(p), k = b.toString('latin1', p + 4, p + 8), d = b.subarray(p + 8, p + 8 + l); if (k === 'IHDR') { w = d.readUInt32BE(0); h = d.readUInt32BE(4); assert.equal(d[8], 8); n = {2: 3, 6: 4}[d[9]]; assert.ok(n, 'colour type'); } if (k === 'IDAT') parts.push(d); p += 12 + l; }
  const raw = inflateSync(Buffer.concat(parts)), s = w * n, out = new Uint8Array(s * h);
  for (let y = 0; y < h; y++) { const f = raw[y * (s + 1)]; for (let x = 0; x < s; x++) { const a = x >= n ? out[y * s + x - n] : 0, u = y ? out[(y - 1) * s + x] : 0, c = x >= n && y ? out[(y - 1) * s + x - n] : 0, q = a + u - c, pa = Math.abs(q - a), pb = Math.abs(q - u), pc = Math.abs(q - c); out[y * s + x] = raw[y * (s + 1) + 1 + x] + [0, a, u, a + u >> 1, pa <= pb && pa <= pc ? a : pb <= pc ? u : c][f]; } }
  return {w, h, at: (x, y) => [...out.subarray((y * w + x) * n, (y * w + x) * n + 3)]};
}
async function withPage(page, f) {
  const {targetId} = await send('Target.createTarget', {url: 'about:blank'}), {sessionId} = await send('Target.attachToTarget', {targetId, flatten: true}), cmd = (m, q) => send(m, q, sessionId);
  const p = {
    async js(code) { const r = await cmd('Runtime.evaluate', {expression: code, awaitPromise: true, returnByValue: true}); if (r.exceptionDetails) throw new Error(r.exceptionDetails.exception?.description || r.exceptionDetails.text); return r.result.value; },
    call: (name, ...a) => p.js(`T.${name}(${a.map((x) => JSON.stringify(x) ?? 'undefined').join(',')})`),
    async shot() { return readPNG(Buffer.from((await cmd('Page.captureScreenshot', {format: 'png'})).data, 'base64')); },
    async click(x, y) { for (const type of ['mouseMoved', 'mousePressed', 'mouseReleased']) await cmd('Input.dispatchMouseEvent', {type, x, y, button: type === 'mouseMoved' ? 'none' : 'left', clickCount: type === 'mouseMoved' ? 0 : 1}); await wait(150); },
    /** A real click on the middle of a control, which must be in sight and not covered. */
    async press(sel, what) { const r = await p.js(`(() => { const e = ${sel}; if (!e) return null; e.scrollIntoView({block: 'nearest'}); const b = e.getBoundingClientRect(), x = b.x + b.width / 2, y = b.y + b.height / 2, h = document.elementFromPoint(x, y); return {x, y, free: b.width > 0 && !!h && (e.contains(h) || h.contains(e))}; })()`); assert.ok(r, `there is no ${what} in the workspace`); assert.ok(r.free, `${what} is covered or hidden`); await p.click(r.x, r.y); },
  };
  try {
    await cmd('Page.enable'); await cmd('Runtime.enable'); await cmd('Page.bringToFront'); await cmd('Emulation.setDeviceMetricsOverride', {width: 1280, height: 860, deviceScaleFactor: 1, mobile: false});
    await cmd('Page.navigate', {url: `${base}/${page}.html`}); const end = Date.now() + 15000; while (!(await p.js('!!window.T?.ready').catch(() => false))) { assert.ok(Date.now() < end, 'the page did not load'); await wait(40); }
    await f(p); assert.deepEqual(await p.js('T.errors'), [], 'errors in the page');
  } finally { await send('Target.closeTarget', {targetId}).catch(() => {}); }
}
const gpu = (f) => withPage('gpu', async (p) => { need('math.mjs', 'gl.mjs'); assert.equal(await p.call('start'), true, 'no WebGL2 renderer'); p.draw = async (cam, o) => { const d = Buffer.from(await p.call('draw', {...cam, fov: FOV}, o), 'base64'); assert.equal(d.length, W * H * 4); return {d, at: (x, y) => [...d.subarray((y * W + x) * 4, (y * W + x) * 4 + 3)]}; }; await f(p); });
const PLAIN = {mode: 'plain'};   // the bare colour of the surface, without light
const mesh = (pos, idx, {uv, nor, groups} = {}) => ({pos: pos.flat(), nor: (nor || pos.map(() => [0, 0, 1])).flat(), uv: (uv || pos.map((p) => [p[0] / 4, p[1] / 4])).flat(), idx, groups: groups || [{start: 0, count: idx.length, mat: 'm'}]});
const RED = {m: {color: [1, 0, 0], rough: 1, double: true}}, AHEAD = {eye: [1, 1, 12], target: [1, 1, 0]};

// ---- Selection
test('a click on the same place in the picture gives one half and two quarters', () => gpu(async (p) => {
  await p.call('set', [{id: 'tri', mesh: mesh(TRI, [0, 1, 2]), mat: 'm'}], RED); const img = await p.draw(AHEAD, PLAIN); assert.ok(img.at(W / 2, H / 2)[0] > 200, 'the triangle is not in the middle of the picture');
  const [h] = await p.call('picks', [[W / 2, H / 2]]); assert.ok(h, 'nothing is hit'); assert.equal(h.object, 'tri'); assert.equal(h.face, 0); close(h.bary, [.5, .25, .25], 1e-6, 'weights'); close(h.point, [1, 1, 0], 1e-5, 'place'); close(h.uv, [.25, .25], 1e-6, 'picture place, mixed from the corners');
  await p.call('set', [{id: 'tri', mesh: mesh(TRI, [2, 0, 1]), mat: 'm'}], RED); await p.draw(AHEAD, PLAIN); const [k] = await p.call('picks', [[W / 2, H / 2]]); close(k.bary, [.25, .5, .25], 1e-6, 'weights in the order of the index list'); close(k.uv, [.25, .25], 1e-6, 'picture place, looked up through the index list'); close(k.point, [1, 1, 0], 1e-5, 'place with another order');
  // A place with three different weights, on a face that is not the first and does not start at the first corner
  const pos = [[9, 9, 0], [8, 9, 0], [9, 8, 0], ...TRI], uv = [[.9, .9], [.8, .9], [.9, .8], [.1, .2], [.7, .3], [.4, .9]], spot = pinhole(AHEAD).at([2, .8, 0]); await p.call('set', [{id: 'two', mesh: mesh(pos, [0, 1, 2, 4, 5, 3], {uv}), mat: 'm'}], RED); await p.draw(AHEAD, PLAIN);
  const [q] = await p.call('picks', [spot]); assert.ok(q, 'nothing is hit at (2,0.8)'); assert.equal(q.face, 1); close(q.bary, [.5, .2, .3], 1e-6, 'weights at (2,0.8)'); close(q.point, [2, .8, 0], 1e-5, 'place at (2,0.8)'); close(q.uv, [.46, .39], 1e-6, 'picture place at (2,0.8)');
}));
test('the picked face is the drawn face, all over a heap of triangles', () => gpu(async (p) => {
  const r = dice(3), n = 40, pos = [], groups = [], mats = {}; for (let i = 0; i < n; i++) { const c = [r() * 5 - 2.5, r() * 3.6 - 1.8, r() * 3 - 1.5]; for (let k = 0; k < 3; k++) pos.push(c.map((x) => x + (r() - .5) * 2.4)); groups.push({start: i * 3, count: 3, mat: 'c' + i}); mats['c' + i] = {color: [(i * 6 + 10) / 255, .5, 0], rough: 1, double: true}; }
  const cam = {eye: [.8, .6, 7], target: [0, 0, 0]}, eye = pinhole(cam), idx = pos.map((_, i) => i); await p.call('set', [{id: 'heap', mesh: mesh(pos, idx, {groups})}], mats); const img = await p.draw(cam, PLAIN), spots = [];
  for (let y = 3; y < H - 3; y += 5) for (let x = 3; x < W - 3; x += 5) { const c = img.at(x, y); if ([[1, 0], [-1, 0], [0, 1], [0, -1]].every(([a, b]) => img.at(x + a, y + b).join() === c.join())) spots.push([x + .5, y + .5, c]); }
  assert.ok(spots.length > 4000, 'too few places away from edges: ' + spots.length); const got = await p.call('picks', spots); let hits = 0; const seen = new Set();
  got.forEach((h, k) => { const [x, y, c] = spots[k], where = `at ${x},${y} (drawn colour ${c})`; if (c[1] < 60) return assert.equal(h, null, `${where} nothing is drawn but face ${h?.face} is picked`); const face = Math.round((c[0] - 10) / 6); assert.ok(h, `${where} face ${face} is drawn and nothing is picked`); assert.equal(h.face, face, where); const w = meet(eye, x, y, pos.slice(face * 3, face * 3 + 3)).w; close(h.bary, w, 1e-4, `${where} weights`); assert.ok(Math.min(...h.bary) >= -1e-6, `${where} a weight below zero inside`); hits++; seen.add(face); });
  assert.ok(hits > 2000 && seen.size > 25, `${hits} hits on ${seen.size} faces`);
}));
test('the chosen face, and only that one, is marked', () => gpu(async (p) => {
  const things = {left: [[-2.1, 0, 0], [-.1, 0, 0], [-.1, 2, 0], [-2.1, 2, 0]], right: [[.1, 0, 0], [2.1, 0, 0], [2.1, 2, 0], [.1, 2, 0]]}, idx = [0, 1, 2, 0, 2, 3], cam = {eye: [0, 1, 6], target: [0, 1, 0]}, eye = pinhole(cam);
  await p.call('set', Object.entries(things).map(([id, pos]) => ({id, mesh: mesh(pos, idx), mat: 'm'})), {m: {color: [.4, .4, .4], rough: 1, double: true}}); const a = await p.draw(cam, PLAIN);
  for (const [id, pos] of Object.entries(things)) for (const face of [0, 1]) {
    const T = [0, 1, 2].map((k) => pos[idx[face * 3 + k]]), [h] = await p.call('picks', [eye.at(blend([.2, .3, .5], T))]); assert.ok(h, `nothing is hit on ${id}, face ${face}`); assert.deepEqual([h.object, h.face], [id, face]); close(h.bary, [.2, .3, .5], 1e-6, `weights on ${id}, face ${face}`);
    const b = await p.draw(cam, {...PLAIN, face: {object: h.object, face: h.face}}); let inside = 0, changed = 0, wrong = 0; for (let j = 0; j < H; j++) for (let i = 0; i < W; i++) { const m = Math.min(...meet(eye, i + .5, j + .5, T).w), diff = a.at(i, j).some((v, k) => Math.abs(v - b.at(i, j)[k]) > 4); if (m > .04) { inside++; changed += diff; } else if (m < -.04 && diff) wrong++; }
    assert.ok(inside > 3000, inside + ' dots'); assert.ok(changed > .98 * inside, `${id}, face ${face}: ${changed} of ${inside} dots of the face are marked`); assert.equal(wrong, 0, `${id}, face ${face}: ${wrong} dots outside the face are marked`);
  }
}));
test('weights stay true on turned, stretched and mirrored things, also exactly on an edge between two faces', () => gpu(async (p) => {
  const r = dice(99), pos = [[-1, -1, 0], [1, -1, 0], [1, 1, 0], [-1, 1, 0]], idx = [0, 1, 2, 0, 2, 3], cam = {eye: [.3, .4, 6], target: [0, 0, 0]}, eye = pinhole(cam); let wrong = 0, gaps = 0, all = 0, first = '';
  for (let n = 0; n < 40; n++) {
    const q = unit([r() - .5, r() - .5, r() - .5, 1 + r()]), [x, y, z, w] = q, s = [(n % 2 ? -1 : 1) * (.4 + r()), .4 + r(), .4 + r()], t = [r() - .5, r() - .5, r() - .5], R = [[1 - 2 * (y * y + z * z), 2 * (x * y + z * w), 2 * (x * z - y * w)], [2 * (x * y - z * w), 1 - 2 * (x * x + z * z), 2 * (y * z + x * w)], [2 * (x * z + y * w), 2 * (y * z - x * w), 1 - 2 * (x * x + y * y)]].map((c, i) => mul(c, s[i]));
    const matrix = [...R[0], 0, ...R[1], 0, ...R[2], 0, ...t, 1], V = pos.map((v) => add(t, add(add(mul(R[0], v[0]), mul(R[1], v[1])), mul(R[2], v[2])))), nn = unit(cross(sub(V[1], V[0]), sub(V[2], V[0]))); if (Math.abs(dot(nn, unit(sub(cam.eye, V[0])))) < .15) continue;
    await p.call('set', [{id: 'q', mesh: mesh(pos, idx), mat: 'm', matrix}], RED); await p.draw(cam, PLAIN); const spots = []; for (let k = 1; k < 60; k++) spots.push(eye.at(add(mul(V[0], 1 - k / 60), mul(V[2], k / 60)))); for (let k = 0; k < 30; k++) { const a = r() * .96 + .02, b = r() * .96 + .02; spots.push(eye.at(add(mul(add(mul(V[0], 1 - a), mul(V[1], a)), 1 - b), mul(add(mul(V[3], 1 - a), mul(V[2], a)), b)))); }
    (await p.call('picks', spots)).forEach((h, k) => { all++; if (!h) { gaps++; first ||= `thing ${n}, spot ${k}: nothing hit`; return; } const T = [0, 1, 2].map((i) => V[idx[h.face * 3 + i]]), m = meet(eye, ...spots[k], T); if (!h.bary || h.bary.some((b, i) => !(Math.abs(b - m.w[i]) < 1e-4)) || len(sub(blend(h.bary, T), h.point)) > 1e-3) { wrong++; first ||= `thing ${n}, spot ${k}, face ${h.face}: weights ${h.bary?.map((b) => +b.toFixed(5))} instead of ${m.w.map((b) => +b.toFixed(5))}`; } });
  }
  assert.ok(all > 2000, `only ${all} places on turned things were tried`); const turned = all;
  // Looking straight at a place on the shared edge and asking for the middle of the picture, as the Enter key does
  const jobs = []; for (let n = 0; n < 4000; n++) { const u = r() * 6.28, c = Math.cos(u), s = Math.sin(u), k = .4 + r(), M = [c * k, 0, -s * k, 0, 0, k, 0, 0, s * k, 0, c * k, 0, r() - .5, r() - .5, r() - .5, 1], V = pos.map((v) => [M[0] * v[0] + M[12], k * v[1] + M[13], M[2] * v[0] + M[14]]), e = r() * .9 + .05, to = add(mul(V[0], 1 - e), mul(V[2], e)), nn = [s, 0, c], from = add(to, add(mul(nn, 3), [r() - .5, r() - .5, r() - .5])); jobs.push({M, V, cam: {eye: from, target: to, up: [0, 1, 0], fov: FOV}}); }
  const mids = await p.js(`(${JSON.stringify(jobs.map((j) => [j.M, j.cam]))}).map(([matrix, cam], i) => { T.set([{id: 'q', mesh: T.quad, mat: 'm', matrix}], ${JSON.stringify(RED)}); T.R.render(cam, {aa: 'off', mode: 'plain'}); return T.picks([[${W / 2}, ${H / 2}]])[0]; })`.replace(/^/, `T.quad = ${JSON.stringify(mesh(pos, idx))};`));
  mids.forEach((h, k) => { all++; const {V, cam} = jobs[k]; if (!h) { gaps++; first ||= `middle ${k}: nothing hit`; return; } const T = [0, 1, 2].map((i) => V[idx[h.face * 3 + i]]), want = areas(cam.target, ...T); if (h.bary.some((b, i) => !(Math.abs(b - want[i]) < 1e-4))) { wrong++; first ||= `middle ${k}, face ${h.face}: weights ${h.bary.map((b) => +b.toFixed(5))} instead of ${want.map((b) => +b.toFixed(5))}`; } });
  assert.equal(all - turned, 4000); assert.equal(wrong + gaps, 0, `${wrong} of ${all} hits carry wrong weights and ${gaps} fall through; the first: ${first}`);
}));

test('straight on at an edge or corner between faces: a hit with its true weights, never a made-up middle', () => gpu(async (p) => {
  const r = dice(99); let wrong = 0, gaps = 0, all = 0, thirds = 0, astray = 0, first = '';
  // At things that are only moved and resized by round numbers, at an edge and at the corner where four faces meet
  const four = [[-1, -1, 0], [1, -1, 0], [1, 1, 0], [-1, 1, 0], [0, 0, 0]], fan = [0, 1, 4, 1, 2, 4, 2, 3, 4, 3, 0, 4], straight = []; for (let n = 0; n < 4000; n++) { const g = () => Math.round(r() * 40 - 20) / 10, k = Math.round(r() * 19 + 1) / 10, t = [g(), g(), g()], M = [k, 0, 0, 0, 0, k, 0, 0, 0, 0, k, 0, ...t, 1], V = four.map((v) => add(mul(v, k), t)), to = n % 2 ? V[4] : add(V[4], [k / 4, k / 4, 0]); straight.push({M, V, cam: {eye: add(to, [0, 0, 3 + n % 5]), target: to, up: [0, 1, 0], fov: FOV}}); }
  const ends = await p.js(`T.fan = ${JSON.stringify(mesh(four, fan))};(${JSON.stringify(straight.map((j) => [j.M, j.cam]))}).map(([matrix, cam]) => { T.set([{id: 'q', mesh: T.fan, mat: 'm', matrix}], ${JSON.stringify(RED)}); T.R.render(cam, {aa: 'off', mode: 'plain'}); return T.picks([[${W / 2}, ${H / 2}]])[0]; })`);
  ends.forEach((h, k) => { all++; const {V, cam, M} = straight[k], say = `a thing at ${M.slice(12, 15)} of size ${M[0]}, seen straight on at ${cam.target}`; if (!h) { gaps++; first ||= `${say}: nothing hit`; return; } const T = [0, 1, 2].map((i) => V[fan[h.face * 3 + i]]), want = areas(cam.target, ...T); astray += !(len(sub(h.point, cam.target)) < 1e-4); if (h.bary.some((b, i) => !(Math.abs(b - want[i]) < 1e-4))) { wrong++; thirds += h.bary.every((b) => Math.abs(b - 1 / 3) < 1e-9); first ||= `${say}, face ${h.face}: weights ${h.bary.map((b) => +b.toFixed(5))} instead of ${want.map((b) => +b.toFixed(5))}`; } });
  assert.equal(all, 4000); assert.equal(astray, 0, `${astray} hits are in another place than the one looked at`); assert.equal(wrong + gaps, 0, `${wrong} of ${all} hits carry wrong weights (${thirds} of them say 1/3, 1/3, 1/3) and ${gaps} find nothing in the middle of the thing; the first: ${first}`);
}));

// ---- Attributes
const LEAN = [[-1.5, -1, 1.5], [1.5, -1, 1], [.2, 2.4, -6]], LEANCAM = {eye: [0, .4, 6], target: [0, 0, 0]};
/** Every drawn dot at least a little inside the triangle, with the weights that belong there. */
const inside = (img, cam, t) => { const eye = pinhole(cam), l = []; for (let y = 0; y < H; y += 2) for (let x = 0; x < W; x += 2) { const {w} = meet(eye, x + .5, y + .5, t); if (Math.min(...w) > .01) l.push({x, y, w, c: img.at(x, y)}); } return l; };
test('picture places are mixed by the weights, right in perspective, in every dot and in every pick', () => gpu(async (p) => {
  const uv = [[.1, .1], [.9, .2], [.3, .9]]; await p.call('set', [{id: 't', mesh: mesh(LEAN, [0, 1, 2], {uv}), mat: 'm'}], {m: {color: [1, 1, 1], rough: 1, double: true, map: 't', wrap: 'clamp', filter: 'nearest'}}, true); const img = await p.draw(LEANCAM, PLAIN), l = inside(img, LEANCAM, LEAN), eye = pinhole(LEANCAM), flat = LEAN.map((v) => [...eye.at(v), 0]); assert.ok(l.length > 2000, l.length + ' dots');
  // Red is the column of the picture and green its row. Which end is up is not the subject here, so either is right as long as it holds everywhere.
  const worst = (weights, up) => Math.max(...l.map((q) => { const [u, v] = blend(weights(q), uv); return Math.max(Math.abs(q.c[0] - Math.min(255, u * 256 - .5)), Math.abs(q.c[1] - Math.min(255, (up ? 1 - v : v) * 256 - .5))); })), good = Math.min(worst((q) => q.w, false), worst((q) => q.w, true)), naive = Math.min(...[false, true].map((up) => worst((q) => areas([q.x + .5, q.y + .5, 0], ...flat), up)));
  assert.ok(naive > 20, `this fixture must tell perspective from flat mixing, but flat mixing is only ${naive} off`); assert.ok(good <= 2, `drawn colours are up to ${good.toFixed(1)} of 255 away from the weighted mix`);
  const some = l.filter((_, i) => i % 37 === 0), got = await p.call('picks', some.map((q) => [q.x + .5, q.y + .5])); got.forEach((h, i) => { assert.ok(h, 'no hit'); close(h.bary, some[i].w, 1e-4, 'weights'); close(h.uv, blend(some[i].w, uv), 1e-4, 'picture place of the hit'); });
}));
test('normals are mixed by the weights', () => gpu(async (p) => {
  const nor = [[-.7, -.3, .6], [.8, 0, .6], [0, .7, .7]].map(unit); await p.call('set', [{id: 't', mesh: mesh(LEAN, [0, 1, 2], {nor}), mat: 'm'}], RED); const img = await p.draw(LEANCAM, {mode: 'normals'}), l = inside(img, LEANCAM, LEAN); let worst = 0, first = ''; assert.ok(l.length > 2000); const shade = (w) => unit(blend(w, nor)).map((x) => (x * .5 + .5) * 255), eye = pinhole(LEANCAM), flat = LEAN.map((v) => [...eye.at(v), 0]), naive = Math.max(...l.map((q) => len(sub(shade(q.w), shade(areas([q.x + .5, q.y + .5, 0], ...flat)))))); assert.ok(naive > 20, `this fixture must tell perspective from flat mixing, but flat mixing is only ${naive} off`);
  for (const q of l) { const want = shade(q.w), e = Math.max(...want.map((x, i) => Math.abs(x - q.c[i]))); if (e > worst) { worst = e; first = `at ${q.x},${q.y} ${q.c} instead of ${want.map(Math.round)}`; } } assert.ok(worst <= 6, `off by ${worst.toFixed(1)} of 255: ${first}`);
}));

// ---- A degenerate triangle in a mesh
test('faces without area are neither hit nor drawn and do not disturb their neighbours', () => gpu(async (p) => {
  const pos = [...TRI, [0, 0, .5], [1, 1, .5], [3, 3, .5], [1, 1, 1]], flat = [3, 4, 5, 6, 6, 6, 3, 3, 5]; await p.call('set', [{id: 'clean', mesh: mesh(TRI, [0, 1, 2]), mat: 'm'}], RED); const a = await p.draw(AHEAD, PLAIN);
  await p.call('set', [{id: 'dirty', mesh: mesh(pos, [...flat, 0, 1, 2]), mat: 'm'}], RED); const b = await p.draw(AHEAD, PLAIN); assert.ok(a.d.equals(b.d), 'the picture changed'); const [h] = await p.call('picks', [[W / 2, H / 2]]); assert.ok(h, 'nothing is hit'); assert.equal(h.face, 3, 'a face without area is chosen'); close(h.bary, [.5, .25, .25], 1e-6, 'weights');
  await p.call('set', [{id: 'only', mesh: mesh(pos, flat), mat: 'm'}], RED); const c = await p.draw(AHEAD, PLAIN); assert.ok([...c.d].every((v, i) => i % 4 === 3 || v === 0), 'something is drawn'); const eye = pinhole(AHEAD); assert.deepEqual(await p.call('picks', [[W / 2, H / 2], eye.at([1, 1, .5]), eye.at([2, 2, .5]), eye.at([0, 0, .5]), eye.at([1, 1, 1])]), [null, null, null, null, null], 'a face without area is hit');
}));

// ---- A person in the workspace: brings in a file with this very triangle (and a flat one across it) and clicks
function glb() {
  const pos = new Float32Array([...TRI, [.5, .5, 0], [1, 1, 0], [1.5, 1.5, 0]].flat()), nor = new Float32Array(18).map((_, i) => i % 3 === 2 ? 1 : 0), idx = new Uint32Array([0, 1, 2, 3, 4, 5]), bin = Buffer.concat([pos, nor, idx].map((a) => Buffer.from(a.buffer)));
  const json = {asset: {version: '2.0'}, scene: 0, scenes: [{nodes: [0]}], nodes: [{name: 'Triangle', mesh: 0}], materials: [{name: 'Red', emissiveFactor: [1, 0, 0], doubleSided: true, pbrMetallicRoughness: {baseColorFactor: [1, 0, 0, 1], metallicFactor: 0, roughnessFactor: 1}}], meshes: [{name: 'Triangle', primitives: [{attributes: {POSITION: 0, NORMAL: 1}, indices: 2, material: 0}]}], buffers: [{byteLength: bin.length}], bufferViews: [{buffer: 0, byteOffset: 0, byteLength: 72}, {buffer: 0, byteOffset: 72, byteLength: 72}, {buffer: 0, byteOffset: 144, byteLength: 24}], accessors: [{bufferView: 0, componentType: 5126, count: 6, type: 'VEC3', min: [0, 0, 0], max: [4, 4, 0]}, {bufferView: 1, componentType: 5126, count: 6, type: 'VEC3'}, {bufferView: 2, componentType: 5125, count: 6, type: 'SCALAR'}]};
  let j = Buffer.from(JSON.stringify(json)); j = Buffer.concat([j, Buffer.alloc((4 - j.length % 4) % 4, 32)]); const head = (l, k) => { const b = Buffer.alloc(8); b.writeUInt32LE(l, 0); b.write(k, 4, 'latin1'); return b; }, h = Buffer.alloc(12); h.write('glTF', 0); h.writeUInt32LE(2, 4); h.writeUInt32LE(28 + j.length + bin.length, 8); return Buffer.concat([h, head(j.length, 'JSON'), j, head(bin.length, 'BIN\0'), bin]);
}
test('in the workspace a click at (1,1) shows 0.500 0.250 0.250, and one at (2,0.8) shows 0.300 0.500 0.200', () => withPage('desk', async (p) => {
  need('ui.mjs', 'model.mjs', 'codec.mjs', 'view.mjs', 'scene.css'); await p.js(`T.start('${glb().toString('base64')}')`); await wait(1200);
  await p.press(`[...document.querySelectorAll('button')].find((b) => /^Import a file/.test((b.getAttribute('aria-label') || b.textContent).trim()) && b.getBoundingClientRect().width)`, 'button "Import a file"'); await wait(1800);
  const box = await p.js(`(() => { const b = T.ui.view.canvas.getBoundingClientRect(); return [b.x, b.y, b.width, b.height]; })()`), img = await p.shot(); let x0 = 1e9, x1 = -1, y0 = 1e9, y1 = -1; const red = (x, y) => { const [r, g, b] = img.at(x, y); return r > 110 && r > 1.7 * g && r > 1.7 * b; };
  for (let y = Math.ceil(box[1]); y < box[1] + box[3] - 1; y++) for (let x = Math.ceil(box[0]); x < box[0] + box[2] - 1; x++) if (red(x, y) && red(x + 1, y) && red(x, y + 1)) { x0 = Math.min(x0, x); x1 = Math.max(x1, x + 2); y0 = Math.min(y0, y); y1 = Math.max(y1, y + 2); }
  const w = x1 - x0, h = y1 - y0; assert.ok(w > 80, `the brought-in triangle is not in the picture (${JSON.stringify(await p.js(`document.getElementById('el').innerText.slice(0, 600)`))})`); assert.ok(Math.abs(w - h) < 6, `the triangle is not seen from the front: ${w} x ${h} dots`);
  // (1,1) is a quarter of the way along both legs. The right angle is at the lower left. (2,0.8) has three different weights, so their order shows.
  const open = async (k, what) => { if (!(await p.js(`!!document.querySelector('[data-k=${k}]')?.parentElement.open`))) await p.press(`document.querySelector('[data-k=${k}]')`, what); };
  for (const [at, want] of [[[1, 1, 0], [.5, .25, .25]], [[2, .8, 0], [.3, .5, .2]]]) {
    assert.deepEqual(await p.js(`(() => { const b = T.ui.view.canvas.getBoundingClientRect(); return [b.x, b.y, b.width, b.height]; })()`), box, 'the picture moved in the window');
    const x = Math.round(x0 + w * at[0] / 4), y = Math.round(y1 - h * at[1] / 4); await p.click(x, y); await wait(500); if (!(await p.js(`!!document.querySelector('[data-k=face]')`))) { await p.click(x, y); await wait(300); }
    await open('face', 'part "The side you touched"'); await open('facefacts', 'part "Advanced" with the facts of the face'); await wait(200);
    const said = await p.js(`document.getElementById('el').innerText`), m = /Corner weights\s+(-?[\d.]+)\s+(-?[\d.]+)\s+(-?[\d.]+)/.exec(said), place = /Place\s+(-?[\d.]+)\s+(-?[\d.]+)\s+(-?[\d.]+) m/.exec(said); assert.ok(m, 'no corner weights in the panel: ' + said.slice(-700)); assert.ok(place, 'the panel does not say where');
    const by = 1.5 / w + .001, got = m.slice(1).map(Number), q = place.slice(1).map(Number); close(got, want, 2 * by, `weights in the panel at ${at}`); close(q, at, 4 * by, `place in the panel at ${at}`); close(got, areas(q, ...TRI), .002, `weights that belong to the place in the panel at ${at}`);
  }
}));

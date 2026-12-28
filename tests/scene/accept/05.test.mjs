// Depth: the nearest surface is the one that is seen, whichever is drawn first, and a view of its own shows the distances.
// Run: node --test tests/scene/accept/05.test.mjs
// What must be visible is worked out here with rays against triangles, never with the engine. Pixels come from a headless Chrome with a page of this file.
import {test, before, after} from 'node:test'; import assert from 'node:assert/strict'; import {spawn} from 'node:child_process'; import {createServer} from 'node:http';
import {mkdtemp, readFile, rm} from 'node:fs/promises'; import {tmpdir} from 'node:os'; import {join, resolve} from 'node:path'; import {inflateSync} from 'node:zlib';

const top = resolve(import.meta.dirname, '../../..'), wait = (ms) => new Promise((r) => setTimeout(r, ms));

// ---- Mathematics of its own
const add = (a, b) => a.map((x, i) => x + b[i]), sub = (a, b) => a.map((x, i) => x - b[i]), mul = (a, k) => a.map((x) => x * k), dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
const cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]], unit = (a) => mul(a, 1 / Math.hypot(...a));
/** A flat sheet around c with the half sides u and v, cut into n x n fields, so that each thing has its own number of indices (6 n n). */
function sheet(c, u, v, n = 1) {
  const pos = [], nor = [], uv = [], idx = [], N = unit(cross(u, v));
  for (let j = 0; j <= n; j++) for (let i = 0; i <= n; i++) { const a = 2 * i / n - 1, b = 2 * j / n - 1; pos.push(...add(c, add(mul(u, a), mul(v, b)))); nor.push(...N); uv.push(i / n, j / n); }
  for (let j = 0; j < n; j++) for (let i = 0; i < n; i++) { const a = j * (n + 1) + i, b = a + 1, d = a + n + 1, e = d + 1; idx.push(a, b, e, a, e, d); }
  return {pos, nor, uv, idx};
}
const join_ = (list) => { const o = {pos: [], nor: [], uv: [], idx: []}; for (const m of list) { const k = o.pos.length / 3; for (const f of ['pos', 'nor', 'uv']) o[f].push(...m[f]); o.idx.push(...m.idx.map((i) => i + k)); } return o; };
function block(c, [x, y, z], n = 1) { const X = [x / 2, 0, 0], Y = [0, y / 2, 0], Z = [0, 0, z / 2], no = (a) => mul(a, -1); return join_([[X, Y, Z], [no(X), Z, Y], [Y, Z, X], [no(Y), X, Z], [Z, X, Y], [no(Z), Y, X]].map(([o, u, v]) => sheet(add(c, o), u, v, n))); }
const frameOf = (cam) => { const f = unit(sub(cam.target, cam.eye)), r = unit(cross(f, cam.up || [0, 1, 0])); return {f, r, u: cross(r, f)}; };
/** For every pixel the nearest thing (-1: nothing) and its distance along the direction of view, first row on top. */
function truth(meshes, cam, w, h) {
  const {f, r, u} = frameOf(cam), k = Math.tan(cam.fov * Math.PI / 360), who = new Int8Array(w * h).fill(-1), z = new Float64Array(w * h).fill(Infinity);
  const tris = meshes.flatMap((m, id) => { const p = (i) => m.pos.slice(i * 3, i * 3 + 3), out = []; for (let i = 0; i < m.idx.length; i += 3) { const a = p(m.idx[i]), e = sub(p(m.idx[i + 1]), a), g = sub(p(m.idx[i + 2]), a), s = sub(cam.eye, a), q = cross(s, e); out.push({id, e, g, s, q, t: dot(g, q)}); } return out; });
  for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) {
    const d = add(f, add(mul(r, ((x + .5) / w * 2 - 1) * k * w / h), mul(u, (1 - (y + .5) / h * 2) * k))), i = y * w + x;
    for (const T of tris) { const p = cross(d, T.g), det = dot(T.e, p); if (Math.abs(det) < 1e-14) continue; const a = dot(T.s, p) / det, b = dot(d, T.q) / det, t = T.t / det; if (a >= -1e-9 && b >= -1e-9 && a + b <= 1 + 1e-9 && t > 1e-6 && t < z[i]) { z[i] = t; who[i] = T.id; } }
  }
  // Pixels whose neighbours show the same thing. Pictures compared with this are drawn without smoothing, so one ray through the middle of a pixel is exact.
  const sure = new Uint8Array(w * h); for (let y = 1; y < h - 1; y++) for (let x = 1; x < w - 1; x++) { const i = y * w + x; sure[i] = [-1, 0, 1].every((a) => [-1, 0, 1].every((b) => who[i + a * w + b] === who[i])) ? 1 : 0; }
  return {who, z, sure};
}
const INK = [[1, 0, 0], [0, 1, 0], [0, 0, 1]];
/** Which of the red, green and blue things a shown colour is; -1 nothing drawn; -2 none of these. */
const nameOf = (c) => { if (c[3] < 128) return -1; const k = [0, 1, 2].sort((a, b) => c[b] - c[a]); return c[k[0]] > 24 && c[k[0]] > 1.25 * c[k[1]] ? k[0] : -2; };
const LIT = {lights: [{type: 'sun', direction: [-.3, -.5, -.8], color: [1, 1, 1], intensity: 2}], intensity: 1};
const items = (meshes, order = meshes.map((_, i) => i)) => order.map((i) => ({id: 'thing' + i, mesh: meshes[i], mat: 'm' + i}));
const mats = (n, more = {}) => Object.fromEntries(Array.from({length: n}, (_, i) => ['m' + i, {name: 'm' + i, color: INK[i], alpha: 1, metal: 0, rough: 1, ior: 1.5, emit: 0, double: true, map: null, ...more[i]}]));

// ---- Scenes. Numbers are uneven on purpose, so that no two surfaces have the same distance along a whole line of pixels.
const turn = (a, [x, y]) => [x * Math.cos(a) - y * Math.sin(a), x * Math.sin(a) + y * Math.cos(a)];
// Three planks, each over the next one: no order of drawing whole things can show this rightly.
const ring = [0, 1, 2].map((i) => { const a = i * 2 * Math.PI / 3, c = turn(a, [0, -.42]), l = turn(a, [1.05, 0]), s = turn(a, [0, .17]); return sheet([c[0], c[1], 0], [l[0], l[1], .33], [s[0], s[1], 0], [1, 2, 3][i]); });
const SCENES = {
  'things one behind the other': {meshes: [block([-.31, .12, .83], [.9, .8, .3], 1), block([.17, -.11, 0], [1.1, 1.2, .4], 2), block([.04, .23, -1.07], [2.3, 1.7, .5], 3)], cams: [{eye: [.2, .3, 4.1], target: [0, 0, 0], fov: 40}, {eye: [-3.4, 2.3, -2.1], target: [0, 0, 0], fov: 40}, {eye: [3.6, 1.9, 1.1], target: [0, 0, 0], fov: 40}]},
  'things that go through each other': {meshes: [sheet([.03, .02, .01], [.93, .11, .61], [-.07, .81, .13], 1), sheet([-.05, .04, .07], [.83, -.09, -.71], [.05, .73, -.17], 2), block([.09, -.13, .02], [.71, .47, .63], 3)], cams: [{eye: [.21, .37, 3.9], target: [0, 0, 0], fov: 38}, {eye: [2.7, 1.6, -2.2], target: [0, 0, 0], fov: 38}]},
  'a ring of planks, each over the next': {meshes: ring, cams: [{eye: [.07, .11, 4.3], target: [0, 0, 0], fov: 36}, {eye: [.23, -.31, -4.2], target: [0, 0, 0], fov: 36}]},
};

// ---- The page
const PAGE = `
const T = window.T = {said: []}; addEventListener('error', (e) => T.said.push(String(e.message))); addEventListener('unhandledrejection', (e) => T.said.push(String(e.reason && e.reason.stack || e.reason)));
const G = WebGL2RenderingContext.prototype, enable = G.enable, draw = G.drawElements; let blind = false, log = null;
G.enable = function (c) { return blind && c === 2929 ? this.disable(c) : enable.call(this, c); };
G.drawElements = function (m, n, t, o) { if (log) log.push(n); return draw.call(this, m, n, t, o); };
const b64 = (a) => { let s = ''; for (let i = 0; i < a.length; i += 32768) s += String.fromCharCode(...a.subarray(i, i + 32768)); return btoa(s); };
const real = (l) => l.map((x) => x.mesh && Array.isArray(x.mesh.pos) ? {...x, mesh: {pos: Float32Array.from(x.mesh.pos), nor: Float32Array.from(x.mesh.nor), uv: Float32Array.from(x.mesh.uv), idx: Uint32Array.from(x.mesh.idx), groups: [{start: 0, count: x.mesh.idx.length, mat: x.mat}]}} : x);
T.start = async () => {
  const m = await import('/scene/gl.mjs'); if (typeof m.createRenderer !== 'function') throw new Error('scene/gl.mjs has no createRenderer');
  T.canvas = document.createElement('canvas'); document.body.append(T.canvas); T.R = m.createRenderer(T.canvas, {}); if (!T.R) throw new Error('createRenderer gave nothing: no WebGL2 here');
  T.gl = T.canvas.getContext('webgl2'); return T.R.capabilities ? T.R.capabilities() : null; };
T.set = (list, materials, env) => { T.R.setScene(real(list), materials, {}, env || {}); };
// Draws and reads the canvas itself in the same task. First row on top.
T.shoot = (cam, o, w, h, {times = 1, blindly = false, listen = false} = {}) => {
  if (T.R.resize) T.R.resize(w, h, 1); else { T.canvas.width = w; T.canvas.height = h; } blind = blindly; let calls = null;
  try { for (let i = 0; i < times; i++) { if (listen) log = []; if (T.R.render(cam, o) === false) throw new Error('render said false'); calls = log; log = null; } } finally { blind = false; log = null; }
  const gl = T.gl, a = new Uint8Array(w * h * 4), out = new Uint8Array(w * h * 4); gl.bindFramebuffer(gl.FRAMEBUFFER, null); gl.pixelStorei(gl.PACK_ALIGNMENT, 1); gl.readPixels(0, 0, w, h, gl.RGBA, gl.UNSIGNED_BYTE, a);
  for (let y = 0; y < h; y++) out.set(a.subarray((h - 1 - y) * w * 4, (h - y) * w * 4), y * w * 4); const e = gl.getError(); if (e) throw new Error('WebGL error ' + e);
  return {data: b64(out), calls}; };
T.places = (list) => list.map(([x, y]) => { const p = T.R.pick(x, y), q = T.R.readPixel(x, y); return {object: p && p.object, depth: p && p.depth, linear: q && q.linear && q.linear[0], shown: q && q.rgba && q.rgba[0]}; });
T.starter = async (time) => { const m = await import('/scene/model.mjs'), s = m.lamp(), b = m.buildMeshes(s, time); T.R.setScene(b.items, b.materials, {}, {lights: b.lights, intensity: 1}); return {camera: b.camera, parts: b.items.length}; };
T.app = async (state) => { const [u, m] = await Promise.all([import('/scene/ui.mjs'), import('/scene/model.mjs')]); if (typeof u.openScene !== 'function') throw new Error('scene/ui.mjs has no openScene'); T.ui = u.openScene(document.getElementById('root'), {scene: m.load(JSON.stringify(state)), save: async () => ({revision: 1}), askModel: async () => '', exportFile: async () => ({}), importFile: async () => null, artifactTexture: async () => null}); };
T.ready = true;`;
const HTML = '<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>05</title><link rel="stylesheet" href="/scene/scene.css"><style>html,body{margin:0;height:100%}#root{height:100vh}body{--bg:#fbf8f1;--side:#f0eadd;--card:#fff;--text:#1e2126;--muted:#5b5f67;--line:#ddd;--accent:#ffc53d;--on-accent:#1b1d21;--focus:#00798f}</style>';

// ---- Chrome
let profile, server, child, socket, base; const open_ = new Map(); let next = 0;
const send = (method, params = {}, sessionId) => new Promise((yes, no) => { const id = ++next, late = setTimeout(() => { open_.delete(id); no(new Error(method + ' had no answer in 90 s')); }, 90000); open_.set(id, (m) => { clearTimeout(late); m.error ? no(new Error(m.error.message)) : yes(m.result); }); socket.send(JSON.stringify({id, method, params, sessionId})); });
async function page(path, w = 1000, h = 700) {
  const {targetId} = await send('Target.createTarget', {url: 'about:blank'}), {sessionId} = await send('Target.attachToTarget', {targetId, flatten: true}), cmd = (m, p) => send(m, p, sessionId);
  await cmd('Page.enable'); await cmd('Runtime.enable'); await cmd('Emulation.setDeviceMetricsOverride', {width: w, height: h, deviceScaleFactor: 1, mobile: false});
  const js = async (code) => { const r = await cmd('Runtime.evaluate', {expression: code, awaitPromise: true, returnByValue: true}); if (r.exceptionDetails) throw new Error(r.exceptionDetails.exception?.description || r.exceptionDetails.text); return r.result.value; };
  const until = async (code, what) => { const end = Date.now() + 25000; for (;;) { const v = await js(code).catch(() => null); if (v) return v; if (Date.now() > end) throw new Error('Waited in vain for ' + what + '. The page said: ' + JSON.stringify(await js('window.T&&T.said'))); await wait(60); } };
  await cmd('Page.navigate', {url: base + path}); await until('window.T&&T.ready', 'the page');
  return {cmd, js, until, call: (name, ...a) => js(`T.${name}(${a.map((x) => JSON.stringify(x)).join(',')})`), click: async (x, y) => { for (const type of ['mouseMoved', 'mousePressed', 'mouseReleased']) await cmd('Input.dispatchMouseEvent', {type, x, y, button: type === 'mouseMoved' ? 'none' : 'left', clickCount: type === 'mouseMoved' ? 0 : 1}); await wait(150); }, close: () => send('Target.closeTarget', {targetId})};
}
let p, broken = null; const W = 240, H = 180;
before(async () => {
  server = createServer(async (q, a) => { const path = new URL(q.url, 'http://x').pathname; try {
    if (path === '/' || path === '/app') { a.writeHead(200, {'content-type': 'text/html'}); return a.end(HTML + (path === '/app' ? '<div id="root"></div>' : '') + '<script type="module" src="/page.mjs"></script></html>'); }
    if (path === '/page.mjs') { a.writeHead(200, {'content-type': 'text/javascript'}); return a.end(PAGE); }
    if (!/^\/scene\/[\w-]+\.(mjs|css)$/.test(path)) throw 0; const b = await readFile(join(top, path)); a.writeHead(200, {'content-type': path.endsWith('css') ? 'text/css' : 'text/javascript', 'cache-control': 'no-store'}); a.end(b);
  } catch { a.writeHead(404); a.end(); } });
  await new Promise((r) => server.listen(0, '127.0.0.1', r)); base = `http://127.0.0.1:${server.address().port}`;
  profile = await mkdtemp(join(tmpdir(), 'denbox-accept05-'));
  child = spawn(process.env.CHROME || '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', ['--headless=new', '--use-mock-keychain', '--password-store=basic', '--remote-debugging-port=0', '--user-data-dir=' + profile, '--no-first-run', '--no-default-browser-check', '--disable-extensions', '--disable-sync', '--disable-background-networking', '--disable-component-update', '--mute-audio', 'about:blank'], {stdio: ['ignore', 'ignore', 'pipe']});
  const address = await new Promise((yes, no) => { let s = ''; child.stderr.on('data', (d) => { s += d; const m = /ws:\/\/\S+/.exec(s); if (m) yes(m[0]); }); child.once('exit', () => no(new Error('Chrome ended: ' + s.slice(-400)))); setTimeout(() => no(new Error('Chrome did not start: ' + s.slice(-400))), 30000).unref(); });
  socket = new WebSocket(address); await new Promise((r, n) => { socket.onopen = r; socket.onerror = n; }); socket.onmessage = (e) => { const m = JSON.parse(e.data); if (m.id && open_.has(m.id)) { const f = open_.get(m.id); open_.delete(m.id); f(m); } };
  p = await page('/'); try { console.log('Renderer: ' + JSON.stringify(await p.call('start')).slice(0, 220)); } catch (e) { broken = e; }
});
// The folder of the browser goes when the browser has gone
after(async () => { socket?.close(); if (child && child.exitCode === null) { const gone = new Promise((r) => child.once('exit', r)); child.kill('SIGTERM'); await Promise.race([gone, wait(5000)]); if (child.exitCode === null && child.signalCode === null) child.kill('SIGKILL'); } server?.closeAllConnections(); server?.close(); if (profile?.includes('denbox-accept05-')) await rm(profile, { recursive: true, force: true, maxRetries: 5, retryDelay: 200 }).catch(() => {}); });

const need = () => { if (broken) assert.fail('The renderer of scene/gl.mjs cannot be used: ' + broken.message); };
const shoot = async (cam, o = {}, more = {}, w = W, h = H) => { const r = await p.call('shoot', cam, o, w, h, more); return {...r, px: Buffer.from(r.data, 'base64')}; };
const differ = (a, b) => { let n = 0, most = 0; for (let i = 0; i < a.length; i += 4) { const d = Math.max(...[0, 1, 2, 3].map((k) => Math.abs(a[i + k] - b[i + k]))); if (d) n++; most = Math.max(most, d); } return {n, most}; };
const wrong = (px, t) => { let bad = 0, all = 0, first = ''; for (let i = 0; i < t.who.length; i++) if (t.sure[i]) { all++; const c = [...px.subarray(i * 4, i * 4 + 4)], got = nameOf(c); if (got !== t.who[i]) { bad++; first ||= `first at column ${i % W}, row ${Math.floor(i / W)}: thing ${t.who[i]} is in front, the picture has ${c}`; } } assert.ok(all > W * H / 2, 'too few pixels to judge: ' + all); return {bad, all, first}; };
/** The pixels on edges, which wrong() leaves out: without smoothing each must show a thing that is in front there or in one of the eight pixels around it. */
const strays = (px, t) => { let bad = 0, all = 0; for (let y = 1; y < H - 1; y++) for (let x = 1; x < W - 1; x++) { const i = y * W + x; if (t.sure[i]) continue; all++; const got = nameOf([...px.subarray(i * 4, i * 4 + 4)]); if (![-1, 0, 1].some((a) => [-1, 0, 1].some((b) => t.who[i + a * W + b] === got))) bad++; } assert.ok(all > 50, 'no edges in this picture'); return {bad, all}; };
/** The last three opaque draws, as numbers of the things. */
const drawn = (calls, sizes) => calls.filter((x) => sizes.includes(x)).slice(-3).map((x) => sizes.indexOf(x));

for (const [name, {meshes, cams}] of Object.entries(SCENES)) test('depth testing: ' + name + ' show the nearest surface in every pixel, whatever the order', async (t) => {
  need(); const n = meshes.length, sizes = meshes.map((m) => m.idx.length), orders = [[0, 1, 2], [2, 1, 0], [1, 2, 0], [0, 2, 1]];
  for (const [ci, cam] of cams.entries()) {
    const real = truth(meshes, cam, W, H), seen = [0, 1, 2].map((i) => real.who.filter((x) => x === i).length); assert.ok(seen.every((x) => x > 200), 'the fixture itself must show all three things: ' + seen);
    for (const order of orders) { let forward; for (const reverse of [false, true]) {
      await p.call('set', items(meshes, order), mats(n), LIT); const {px, calls} = await shoot(cam, {reverse, aa: 'off'}, {times: 4, listen: true}), r = wrong(px, real), e = strays(px, real), seq = drawn(calls, sizes);
      assert.equal(new Set(seq).size, 3, 'the last three draws are not the three things: ' + seq); if (reverse) assert.deepEqual(seq, forward.reverse(), `camera ${ci}, order ${order}: reverse:true did not reverse the opaque draws`); else forward = seq;
      assert.equal(e.bad, 0, `camera ${ci}, order ${order}, reverse ${reverse}: ${e.bad} of ${e.all} pixels on edges show a thing that is nowhere near`);
      assert.equal(r.bad, 0, `camera ${ci}, order ${order}, reverse ${reverse}: ${r.bad} of ${r.all} pixels show the wrong surface; ${r.first}`);
    } }
    t.diagnostic(`camera ${ci}: ${seen.join(' / ')} pixels of the three things, all right in 8 orders`);
  }
});

test('drawn the other way round: the draws really come in the other order and the picture has the same bytes', async (t) => {
  need(); const {meshes, cams} = SCENES['things one behind the other'], sizes = meshes.map((m) => m.idx.length);
  await p.call('set', items(meshes), mats(3), LIT); const real = truth(meshes, cams[0], W, H);
  for (const mode of ['solid', 'depth']) for (const aa of ['off', 'msaa', 'supersample']) for (const target of ['8', '16f']) {
    const a = await shoot(cams[0], {mode, aa, target}, {times: 4, listen: true}), b = await shoot(cams[0], {mode, aa, target, reverse: true}, {times: 4, listen: true}), last = (c) => c.filter((x) => sizes.includes(x)).slice(-3).map((x) => sizes.indexOf(x));
    assert.equal(new Set(last(a.calls)).size, 3, 'the last three draws are not the three things: ' + last(a.calls)); assert.deepEqual(last(b.calls), last(a.calls).reverse(), `${mode} ${aa} ${target}: reverse:true did not reverse the opaque draws`);
    if (mode === 'solid') { const x = wrong(a.px, real); assert.equal(x.bad, 0, `${aa} ${target}: ${x.bad} of ${x.all} pixels show the wrong surface; ${x.first}`); }
    const d = differ(a.px, b.px); assert.equal(d.n, 0, `${mode} ${aa} ${target}: ${d.n} pixels differ, by up to ${d.most}`); if (aa === 'off' && target === '8') t.diagnostic(`${mode}: drawn ${last(a.calls)} and ${last(b.calls)}, same bytes`);
  }
});

test('control: without depth testing the same reversal does change the picture', async (t) => {
  need(); const {meshes, cams} = SCENES['things one behind the other']; await p.call('set', items(meshes), mats(3), LIT); const real = truth(meshes, cams[0], W, H);
  const a = await shoot(cams[0], {}, {blindly: true}), b = await shoot(cams[0], {reverse: true}, {blindly: true}), d = differ(a.px, b.px); assert.ok(d.n > 1000, 'only ' + d.n + ' pixels differ, so this test could not see a missing depth test'); assert.ok(wrong(a.px, real).bad + wrong(b.px, real).bad > 1000);
  t.diagnostic(`depth test switched off from outside: ${d.n} pixels differ between the two orders`);
  const c = await shoot(cams[0]); assert.equal(wrong(c.px, real).bad, 0, 'the picture is not right again afterwards');
});

test('reversed draw order also reaches a table under a thing', async () => {
  need(); const meshes = [sheet([0, -.5, 0], [1.6, 0, 0], [0, 0, -1.4], 1), block([.1, -.1, .1], [.6, .8, .6], 2), block([-.5, -.25, -.5], [.5, .5, .5], 3)], sizes = meshes.map((m) => m.idx.length), cam = {eye: [.6, 1.4, 3.6], target: [0, -.2, 0], fov: 40}, real = truth(meshes, cam, W, H);
  await p.call('set', items(meshes), mats(3), LIT); const seq = {};
  for (const mode of ['solid', 'depth']) { const got = []; for (const reverse of [false, true]) { const r = await shoot(cam, {mode, reverse, aa: 'off'}, {times: 4, listen: true}); got.push(r); if (mode === 'solid') { const x = wrong(r.px, real); assert.equal(x.bad, 0, `reverse ${reverse}: ${x.bad} of ${x.all} wrong; ${x.first}`); } } assert.equal(differ(got[0].px, got[1].px).n, 0, mode + ': pixels differ'); seq[mode] = got.map((r) => r.calls.filter((x) => sizes.includes(x)).slice(-3).map((x) => sizes.indexOf(x)).join()); }
  assert.equal(seq.depth[1], seq.depth[0].split(',').reverse().join(), `the pictures are the same, but the order was not fully reversed (0 is the table): depth view ${seq.depth.join(' then ')}, finished view ${seq.solid.join(' then ')}`);
});

test('a lamp from the starter scenes looks the same with the order reversed at 0, 1 and 2 seconds', async (t) => {
  need(); const w = 640, h = 400;
  const bad = []; for (const time of [0, 1, 2]) { const s = await p.call('starter', time); for (const mode of ['solid', 'depth']) { const a = await shoot(s.camera, {mode}, {}, w, h), again = await shoot(s.camera, {mode}, {}, w, h), b = await shoot(s.camera, {mode, reverse: true}, {}, w, h), d = differ(a.px, b.px); assert.ok(new Set(a.px).size > 20, 'the picture is empty'); assert.equal(differ(a.px, again.px).n, 0, `${time} s, ${mode}: the same order drawn twice differs`); if (d.n) bad.push(`${time} s, ${mode}: ${d.n} of ${w * h} pixels differ, by up to ${d.most}`); } if (!time) t.diagnostic(s.parts + ' parts'); }
  assert.deepEqual(bad, []);
});

test('depth inspection view: nearer and farther can be read off, by distance and nothing else', async (t) => {
  need(); const meshes = [sheet([-.9, 0, 1.5], [.45, 0, 0], [0, 1, 0]), sheet([.1, 0, 0], [.6, 0, 0], [0, 1.2, 0]), sheet([1.5, 0, -2], [.9, 0, 0], [0, 1.5, 0])], cam = {eye: [0, 0, 5], target: [0, 0, 0], fov: 50, near: 1, far: 10}, real = truth(meshes, cam, W, H);
  await p.call('set', items(meshes), mats(3), LIT); const {px} = await shoot(cam, {mode: 'depth', aa: 'off'}), lo = [255, 255, 255], hi = [0, 0, 0];
  for (let i = 0; i < W * H; i++) if (real.sure[i] && real.who[i] >= 0) { const c = px.subarray(i * 4, i * 4 + 4), k = real.who[i]; assert.ok(c[0] === c[1] && c[1] === c[2], 'the depth view has colours of the material: ' + [...c]); lo[k] = Math.min(lo[k], c[0]); hi[k] = Math.max(hi[k], c[0]); }
  t.diagnostic(`distances 3.5, 5 and 7 m are shown as ${lo.map((x, i) => x + '..' + hi[i]).join(', ')}`);
  for (let k = 0; k < 3; k++) assert.ok(hi[k] - lo[k] <= 2, `a sheet square to the view must be one grey, it goes from ${lo[k]} to ${hi[k]}`);
  const up = lo[2] > lo[0]; assert.ok(up ? lo[1] > hi[0] + 8 && lo[2] > hi[1] + 8 : hi[1] < lo[0] - 8 && hi[2] < lo[1] - 8, 'the greys do not follow the distances 3.5, 5, 7');
  // The stored value has to be a true measure: the same step for the same z-buffer rule, either even in distance or even in 1 / distance.
  const at = [[-.9, 3.5], [.1, 5], [1.5, 7]].map(([x, z]) => [W / 2 + x / z / Math.tan(25 * Math.PI / 180) * H / 2, H / 2 + .5]), got = await p.call('places', at), v = got.map((x) => x.linear), r = (v[1] - v[0]) / (v[2] - v[0]), even = 1.5 / 3.5, inverse = (1 / 3.5 - 1 / 5) / (1 / 3.5 - 1 / 7);
  assert.ok(Math.min(Math.abs(r - even), Math.abs(r - inverse)) < .003, `stored ${v}: the middle one lies at ${r}, expected ${even} (even in metres) or ${inverse} (even in 1 / metres)`);
  const full = [3.5, 5, 7].map((z) => Math.abs(r - even) < .003 ? (z - 1) / 9 : (1 - 1 / z) / (1 - 1 / 10)), off = (q) => Math.max(...v.map((x, i) => Math.abs(x - (q ? 1 - full[i] : full[i])))); assert.ok(Math.min(off(0), off(1)) < .001, `stored ${v}: with near 1 m and far 10 m given it must be ${full} (or 1 minus that)`);
  got.forEach((x, i) => { assert.equal(x.object, 'thing' + i); assert.ok(Math.abs(x.depth - [3.5, 5, 7][i]) < 1e-4, 'pick says ' + x.depth); }); t.diagnostic('stored ' + v.map((x) => x.toFixed(5)) + ', near 1 m and far 10 m given');
});

test('depth inspection view: on surfaces that cut each other it shows the nearest distance, and the material does not matter', async (t) => {
  need(); const {meshes, cams} = SCENES['things that go through each other'], cam = cams[0], real = truth(meshes, cam, W, H), dark = {0: {color: [0, 0, 0]}, 1: {color: [1, 1, 1], emit: 3}, 2: {metal: 1, rough: .1}};
  await p.call('set', items(meshes), mats(3), LIT); const a = await shoot(cam, {mode: 'depth', aa: 'off'}); await p.call('set', items(meshes), mats(3, dark), {lights: []}); const b = await shoot(cam, {mode: 'depth', aa: 'off'}); assert.equal(differ(a.px, b.px).n, 0, 'the depth view changes with material or light');
  const list = []; for (let i = 0; i < W * H; i++) if (real.sure[i] && real.who[i] >= 0) list.push([real.z[i], a.px[i * 4]]); list.sort((x, y) => x[0] - y[0]);
  // Along rising distance the grey may never step back by more than rounding.
  const sign = Math.sign(list.at(-1)[1] - list[0][1]); let far = -Infinity, back = 0; for (const [, g] of list) { back = Math.max(back, far - sign * g); far = Math.max(far, sign * g); } assert.ok(sign && back <= 1, `the grey steps back by ${back}`); assert.ok(new Set(list.map((x) => x[1])).size > 40, 'too few steps of grey');
  t.diagnostic(`${list.length} pixels from ${list[0][0].toFixed(2)} m (${list[0][1]}) to ${list.at(-1)[0].toFixed(2)} m (${list.at(-1)[1]}), largest step back ${back}`);
});

test('depth inspection view: on slanted surfaces every measured place holds its own distance, from two cameras and in both orders', async (t) => {
  need(); const {meshes, cams} = SCENES['things that go through each other']; await p.call('set', items(meshes), mats(3), LIT);
  for (const [ci, c] of cams.entries()) { const cam = {...c, near: 1, far: 10}, real = truth(meshes, cam, W, H), at = []; for (let y = 4; y < H; y += 9) for (let x = 4; x < W; x += 9) if (real.sure[y * W + x] && real.who[y * W + x] >= 0) at.push([x, y]);
    const z = at.map(([x, y]) => real.z[y * W + x]), who = at.map(([x, y]) => real.who[y * W + x]); assert.ok(at.length > 80 && new Set(who).size === 3 && Math.max(...z) - Math.min(...z) > .8, 'the fixture has too little depth: ' + at.length);
    for (const reverse of [false, true]) { await shoot(cam, {mode: 'depth', aa: 'off', reverse}); const got = await p.call('places', at.map(([x, y]) => [x + .5, y + .5]));
      // The four honest measures between near 1 m and far 10 m: even in metres or in 1 / metres, dark or light near by.
      const rules = {metres: (q) => (q - 1) / 9, 'metres, light near by': (q) => 1 - (q - 1) / 9, '1 / metres': (q) => (1 - 1 / q) / .9, '1 / metres, light near by': (q) => 1 - (1 - 1 / q) / .9}, off = Object.entries(rules).map(([k, f]) => [k, Math.max(...got.map((x, i) => Math.abs(x.linear - f(z[i]))))]).sort((a, b) => a[1] - b[1])[0];
      assert.ok(off[1] < .001, `camera ${ci}, reverse ${reverse}: the best rule (${off[0]}) is wrong by up to ${off[1]}`);
      got.forEach((x, i) => { assert.equal(x.object, 'thing' + who[i]); assert.ok(Math.abs(x.depth - z[i]) < 1e-3, `pick says ${x.depth} m, the ray ${z[i]} m`); });
      if (!reverse) t.diagnostic(`camera ${ci}: ${at.length} places, ${Math.min(...z).toFixed(2)} to ${Math.max(...z).toFixed(2)} m, even in ${off[0]}, largest error ${off[1].toFixed(5)}`); } }
});

test('thin gaps: a sheet half a millimetre above a table in a room of ten metres does not flicker through', async (t) => {
  need(); const meshes = [sheet([.02, .0005, .01], [.11, 0, .01], [.01, 0, -.15], 1), sheet([0, 0, 0], [.8, 0, 0], [0, 0, -.6], 2), sheet([0, 1, -5], [5, 0, 0], [0, 3, 0], 3)];
  for (const eye of [[.1, .35, .9], [.2, .9, 2.4], [-.9, .25, 1.1]]) { const cam = {eye, target: [0, 0, 0], fov: 30}, real = truth(meshes, cam, W, H); assert.ok(real.who.filter((x, i) => x === 0 && real.sure[i]).length > 150, 'the sheet is too small in the picture'); await p.call('set', items(meshes), mats(3), LIT); for (const reverse of [false, true]) { const r = wrong((await shoot(cam, {reverse, aa: 'off'})).px, real); assert.equal(r.bad, 0, `eye ${eye}, reverse ${reverse}: ${r.bad} of ${r.all}; ${r.first}`); } t.diagnostic(`eye ${eye}: ${real.who.filter((x) => x === 0).length} pixels of the sheet, none wrong`); }
});

test('see-through things obey the depth too: hidden behind something solid, and never hiding it', async () => {
  need(); const wall = sheet([0, 0, 0], [.7, 0, 0], [0, .7, 0], 1), glass = (z) => sheet([.35, 0, z], [.6, 0, 0], [0, .5, 0], 2), cam = {eye: [0, 0, 4], target: [0, 0, 0], fov: 40}, px = (d, x, y) => [...d.px.subarray((y * W + x) * 4, (y * W + x) * 4 + 4)], m = mats(2, {1: {alpha: .5, ior: 1}});
  const x = Math.round(W / 2 + .35 / 4 / Math.tan(20 * Math.PI / 180) * H / 2), y = H / 2, look = async (z, list) => { await p.call('set', list || items([wall, glass(z)]), m, LIT); return px(await shoot(cam, {}), x, y); };
  for (const order of [[0, 1], [1, 0]]) { const only = await look(0, [{id: 'thing0', mesh: wall, mat: 'm0'}]), behind = await look(-1, items([wall, glass(-1)], order)), front = await look(1, items([wall, glass(1)], order)); assert.equal(nameOf(behind), 0, 'glass behind the wall is seen: ' + behind); assert.ok(behind[1] <= only[1] + 12, `green of the glass behind comes through: ${only} and ${behind}`); assert.ok(front[0] > 24 && front[1] > only[1] + 24, `the wall must stay visible through the glass in front: ${front}`); }
});

test('surfaces at exactly the same place (note only: either one may win)', async (t) => {
  need(); const meshes = [sheet([0, 0, 0], [.8, 0, 0], [0, .8, 0]), sheet([0, 0, 0], [.8, 0, 0], [0, .8, 0]), sheet([0, 0, -1], [.8, 0, 0], [0, .8, 0])], cam = {eye: [.1, .1, 4], target: [0, 0, 0], fov: 40}; await p.call('set', items(meshes), mats(3), LIT);
  const a = await shoot(cam), b = await shoot(cam, {reverse: true}), again = await shoot(cam); assert.equal(differ(a.px, again.px).n, 0, 'the same frame drawn twice differs'); t.diagnostic(`two sheets in one plane: ${differ(a.px, b.px).n} pixels change when the order is reversed`);
});

// ---- A person in the workspace
function readPNG(b) {
  let at = 8, w, h, type; const parts = []; while (at < b.length) { const n = b.readUInt32BE(at), k = b.toString('latin1', at + 4, at + 8), d = b.subarray(at + 8, at + 8 + n); if (k === 'IHDR') { w = d.readUInt32BE(0); h = d.readUInt32BE(4); type = d[9]; assert.equal(d[8], 8); } if (k === 'IDAT') parts.push(d); at += n + 12; }
  const c = type === 6 ? 4 : 3, raw = inflateSync(Buffer.concat(parts)), s = w * c, o = Buffer.alloc(s * h);
  for (let y = 0; y < h; y++) { const f = raw[y * (s + 1)]; for (let x = 0; x < s; x++) { const l = x >= c ? o[y * s + x - c] : 0, u = y ? o[(y - 1) * s + x] : 0, q = y && x >= c ? o[(y - 1) * s + x - c] : 0, e = l + u - q, pa = Math.abs(e - l), pb = Math.abs(e - u), pc = Math.abs(e - q); o[y * s + x] = raw[y * (s + 1) + 1 + x] + [0, l, u, l + u >> 1, pa <= pb && pa <= pc ? l : pb <= pc ? u : q][f]; } }
  return (x, y) => [...o.subarray(Math.round(y) * s + Math.round(x) * c, Math.round(y) * s + Math.round(x) * c + 3)];
}
for (const [w, h] of [[1280, 800], [390, 844]]) test(`a person reaches the depth view in the workspace at ${w} x ${h}`, async (t) => {
  const {lamp} = await import(join(top, 'scene/model.mjs')).catch((e) => assert.fail('scene/model.mjs is needed for this: ' + e.message)), s = structuredClone(lamp()), thing = (id, t_, [a, b, c], mat) => ({id, name: 'Thing ' + id, kind: 'mesh', parent: null, visible: true, transform: {t: t_, r: [0, 0, 0], s: [1, 1, 1]}, mat, source: {shape: 'box', w: a, h: b, d: c}});
  Object.assign(s, {name: 'Three things', next: 50, objects: {o1: thing('o1', [0, 0, .5], [.25, .25, .1], 'm1'), o2: thing('o2', [0, 0, -1], [6, 6, .1], 'm2'), o3: thing('o3', [0, -.45, -.2], [.3, .3, .1], 'm3')}, materials: {m1: {...s.materials.m1, color: [1, 0, 0], map: null}, m2: {...s.materials.m1, color: [0, 0, 1], map: null}, m3: {...s.materials.m1, color: [0, 1, 0], map: null}}, lights: {}, camera: {eye: [0, 0, 2], target: [0, 0, 0], up: [0, 1, 0], fov: 40}, anim: {length: 2, fps: 30, tracks: []}, links: [], assets: {}}); delete s.look;
  const q = await page('/app', w, h); try {
    await q.call('app', s); const box = await q.until("(()=>{const c=[...document.querySelectorAll('#root canvas')].map(c=>c.getBoundingClientRect()).sort((a,b)=>b.width*b.height-a.width*a.height)[0];return c&&c.width>100?{x:c.x,y:c.y,w:c.width,h:c.height}:null})()", 'the picture'); await wait(1500);
    const shot = async () => readPNG(Buffer.from((await q.cmd('Page.captureScreenshot', {format: 'png'})).data, 'base64')), cx = box.x + box.w / 2, cy = box.y + box.h / 2, wallAt = [box.x + box.w * .5, box.y + box.h * .25], read = async () => { const g = await shot(); return {near: g(cx + 3, cy + 3), far: g(...wallAt), far2: g(box.x + box.w * .3, box.y + box.h * .3), mid: g(cx, cy + .45 / (2.15 * Math.tan(20 * Math.PI / 180)) * box.h / 2)}; };
    const first = await read(); assert.ok(first.near[0] > first.near[2] && first.far[2] > first.far[0] && first.mid[1] > first.mid[0] && first.mid[1] > first.mid[2], 'the finished picture must show red and green in front of blue: ' + JSON.stringify(first));
    const view = await q.js("(()=>{const b=[...document.querySelectorAll('#root button')].find(b=>/^view$/i.test((b.getAttribute('aria-label')||b.textContent).trim())&&b.getBoundingClientRect().width);if(!b)return null;const r=b.getBoundingClientRect();return[r.x+r.width/2,r.y+r.height/2]})()"); assert.ok(view, 'no View button'); await q.click(...view);
    // The choice is made with real key presses: Tab until the list has the focus, then the first letters of the wanted word.
    const key = (k, code, n) => q.cmd('Input.dispatchKeyEvent', {type: 'keyDown', key: k, code, windowsVirtualKeyCode: n}).then(() => q.cmd('Input.dispatchKeyEvent', {type: 'keyUp', key: k, code, windowsVirtualKeyCode: n}));
    const pickMode = async (re) => { let word = null; for (let i = 0; i < 80 && !word; i++) { word = await q.js(`(()=>{const s=document.activeElement;if(!s||s.tagName!=='SELECT'||!s.getBoundingClientRect().width)return null;const o=[...s.options].find(o=>${re}.test(o.value+' '+o.textContent));return o?o.textContent:null})()`); if (!word) await key('Tab', 'Tab', 9); }
      if (!word) return null; for (const c of word.slice(0, 5)) await q.cmd('Input.dispatchKeyEvent', {type: 'keyDown', key: c, text: c, unmodifiedText: c}); await wait(200); const now = await q.js("(()=>{const s=document.activeElement;return s&&s.tagName==='SELECT'?s.selectedOptions[0].textContent:null})()"); assert.equal(now, word, 'typing the word in the list does not choose it'); return word; };
    const word = await pickMode('/^depth\\b|distance/i'); assert.ok(word, 'the View menu offers no depth view'); await q.cmd('Input.dispatchKeyEvent', {type: 'keyDown', key: 'Escape', code: 'Escape', windowsVirtualKeyCode: 27}); await wait(700);
    const d = await read(), said = await q.js("document.getElementById('root').innerText.match(/[^\\n]*(distance|depth)[^\\n]*/i)?.[0]||''"); t.diagnostic(`View, "${word}": near ${d.near}, far ${d.far}; words on the page: "${said}"`);
    for (const c of [d.near, d.far]) assert.ok(Math.max(...c) - Math.min(...c) <= 3, 'not a depth view: ' + c); assert.ok(Math.abs(d.near[0] - d.far[0]) > 25, `near ${d.near} and far ${d.far} cannot be told apart`);
    // The wall is square to the view: one grey. Shown greys are sRGB; the faces are 1.45, 2.15 and 2.95 m away, so the middle one has one right place between the others.
    assert.ok(Math.abs(d.far[0] - d.far2[0]) <= 1, `one flat wall has two greys: ${d.far} and ${d.far2}`); const lin = (c) => { c /= 255; return c <= .04045 ? c / 12.92 : ((c + .055) / 1.055) ** 2.4; }, at = (lin(d.mid[0]) - lin(d.near[0])) / (lin(d.far[0]) - lin(d.near[0])), metres = .7 / 1.5, inverse = (1 / 1.45 - 1 / 2.15) / (1 / 1.45 - 1 / 2.95);
    t.diagnostic(`middle ${d.mid}: at ${at.toFixed(3)} between the others; even in metres is ${metres.toFixed(3)}, even in 1 / metres ${inverse.toFixed(3)}`); assert.ok(Math.min(Math.abs(at - metres), Math.abs(at - inverse)) < .04, `the middle block is shown at ${at}, expected ${metres} or ${inverse}`);
    if (!(await q.js("[...document.querySelectorAll('#root select')].some(s=>s.getBoundingClientRect().width&&[...s.options].some(o=>o.value==='solid'))"))) await q.click(...view); assert.ok(await pickMode('/^solid|finished/i'), 'no way back'); await wait(700); const last = await read(); assert.ok(last.near[0] > last.near[2] && last.far[2] > last.far[0], 'the finished picture does not come back: ' + JSON.stringify(last));
    const errors = await q.js('T.said'); assert.deepEqual(errors, []);
  } finally { await q.close(); }
});

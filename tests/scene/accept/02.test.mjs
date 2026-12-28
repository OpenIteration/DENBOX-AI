// Drawing triangles: meshes with an index list, seen in perspective. Outlines, what covers what, and faces that run past the eye must be right.
// Run: node --test tests/scene/accept/02.test.mjs
// The reference frames are made here, by casting one ray per pixel at the plain triangles with doubles. Nothing of the engine is used for them.
// A pixel counts only when the reference is the same a little (.03 px) to each side; there the engine has to agree exactly.
import { test, before, after } from 'node:test'; import assert from 'node:assert/strict';
import { spawn } from 'node:child_process'; import { createServer } from 'node:http'; import { mkdtemp, readFile, rm, access } from 'node:fs/promises';
import { tmpdir } from 'node:os'; import { join, resolve, extname } from 'node:path';
const root = resolve(import.meta.dirname, '../../..'), SHIFT = .03;

// ---------------------------------------------------------------- mathematics of the test itself
const sub = (a, b) => [a[0] - b[0], a[1] - b[1], a[2] - b[2]], dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
const cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]], unit = (a) => { const l = Math.hypot(...a); return a.map((x) => x / l); };
/** Column-major place: turn about X, then Y, then Z (degrees), size first, shift last. */
function place(t = [0, 0, 0], r = [0, 0, 0], s = [1, 1, 1]) {
  const turn = (p) => { let [x, y, z] = p; const [a, b, c] = r.map((d) => d * Math.PI / 180); [y, z] = [y * Math.cos(a) - z * Math.sin(a), y * Math.sin(a) + z * Math.cos(a)]; [x, z] = [x * Math.cos(b) + z * Math.sin(b), -x * Math.sin(b) + z * Math.cos(b)]; [x, y] = [x * Math.cos(c) - y * Math.sin(c), x * Math.sin(c) + y * Math.cos(c)]; return [x, y, z]; };
  return [...turn([s[0], 0, 0]), 0, ...turn([0, s[1], 0]), 0, ...turn([0, 0, s[2]]), 0, ...t, 1];
}
const move = (m, p) => [0, 1, 2].map((k) => m[k] * p[0] + m[4 + k] * p[1] + m[8 + k] * p[2] + m[12 + k]);
const mirrored = (m) => dot(cross([m[0], m[1], m[2]], [m[4], m[5], m[6]]), [m[8], m[9], m[10]]) < 0;
const one = place();

// Meshes: every corner is stored once and used by several faces, so the indices are really needed. Outside is counter-clockwise.
const block = (w, h = w, d = w) => ({ pos: [[-1, -1, -1], [1, -1, -1], [1, 1, -1], [-1, 1, -1], [-1, -1, 1], [1, -1, 1], [1, 1, 1], [-1, 1, 1]].flatMap((p) => [p[0] * w / 2, p[1] * h / 2, p[2] * d / 2]), idx: [4, 5, 6, 4, 6, 7, 1, 0, 3, 1, 3, 2, 5, 1, 2, 5, 2, 6, 0, 4, 7, 0, 7, 3, 7, 6, 2, 7, 2, 3, 0, 1, 5, 0, 5, 4] });
const faces = (points, idx = points.map((_, i) => i)) => ({ pos: points.flat(), idx });
function ball(r, n = 20, m = 12) { const pos = [0, r, 0], idx = []; for (let j = 1; j < m; j++) for (let i = 0; i < n; i++) { const a = j / m * Math.PI, b = i / n * 2 * Math.PI; pos.push(r * Math.sin(a) * Math.sin(b), r * Math.cos(a), r * Math.sin(a) * Math.cos(b)); } pos.push(0, -r, 0); const at = (j, i) => 1 + (j - 1) * n + i % n, end = pos.length / 3 - 1; for (let i = 0; i < n; i++) { idx.push(0, at(1, i), at(1, i + 1), end, at(m - 1, i + 1), at(m - 1, i)); for (let j = 1; j < m - 1; j++) idx.push(at(j, i), at(j + 1, i), at(j + 1, i + 1), at(j, i), at(j + 1, i + 1), at(j, i + 1)); } return { pos, idx }; }
const floor = (size, y) => faces([[-size, y, size], [size, y, size], [size, y, -size], [-size, y, -size]], [0, 1, 2, 0, 2, 3]);

/** For every pixel the letter of the colour in front, '.' for nothing, '?' where the exact edge passes. */
function reference(items, cam, w, h, { near = 1e-9, far = Infinity, paint } = {}) {
  const f = unit(sub(cam.target, cam.eye)), r = unit(cross(f, cam.up || [0, 1, 0])), u = cross(r, f), k = Math.tan(cam.fov * Math.PI / 360), tris = [];
  for (const it of items) {
    const m = it.m || one, P = []; for (let i = 0; i < it.mesh.pos.length; i += 3) P.push(sub(move(m, it.mesh.pos.slice(i, i + 3)), cam.eye));
    for (let i = 0; i < it.mesh.idx.length; i += 3) {
      const [a, b, c] = [0, 1, 2].map((q) => P[it.mesh.idx[i + q]]); let n = cross(sub(b, a), sub(c, a)); if (mirrored(m)) n = n.map((x) => -x); const away = dot(n, a); // away < 0: the eye is in front
      if (!(Math.hypot(...n) > 0) || !it.double && away >= 0) continue; const g = it.mesh.groups?.find((q) => i >= q.start && i < q.start + q.count);
      // o = 0: the ray d hits when it is on the same side of the three planes through the eye and an edge
      tris.push({ n, away, e: [cross(b, c), cross(c, a), cross(a, b)], c: g ? g.mat : it.c, it, i });
    }
  }
  const at = (x, y) => {
    const sx = (x / w * 2 - 1) * k * w / h, sy = (1 - y / h * 2) * k, d = [0, 1, 2].map((q) => f[q] + r[q] * sx + u[q] * sy); let best = far, name = '.';
    for (const t of tris) { const a = dot(d, t.e[0]), b = dot(d, t.e[1]), c = dot(d, t.e[2]); if (!(a >= 0 && b >= 0 && c >= 0 || a <= 0 && b <= 0 && c <= 0)) continue; const z = t.away / dot(t.n, d); if (z > near && z < best) { best = z; name = paint ? paint(t, d.map((q, j) => q * z + cam.eye[j]), [a, b, c].map((q) => q / (a + b + c))) : t.c; } }
    return name;
  };
  const out = new Array(w * h); for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) { const c = at(x + .5, y + .5); out[y * w + x] = [[-SHIFT, 0], [SHIFT, 0], [0, -SHIFT], [0, SHIFT]].every(([p, q]) => at(x + .5 + p, y + .5 + q) === c) ? c : '?'; }
  return out;
}
const count = (map, c) => map.reduce((n, x) => n + (c ? x === c : x !== '.' && x !== '?'), 0);
function same(got, ref, w, what, edges = .1) {
  let bad = 0, first = null, unsure = 0; ref.forEach((c, i) => { if (c === '?') unsure++; else if (got[i] !== c && !bad++) first = `first at ${i % w},${Math.floor(i / w)}: expected ${c}, got ${got[i]}`; });
  assert.ok(unsure < ref.length * edges, `${what}: the reference is unsure at ${unsure} pixels, the test is of no use`); assert.equal(bad, 0, `${what}: ${bad} of ${ref.length - unsure} sure pixels are wrong (${first}). Covered: expected ${count(ref)}, got ${count(got)}`);
}
function box2(map, w, c) { let a = [1e9, 1e9, -1, -1]; map.forEach((q, i) => { if (q !== c) return; const x = i % w, y = Math.floor(i / w); a = [Math.min(a[0], x), Math.min(a[1], y), Math.max(a[2], x), Math.max(a[3], y)]; }); return a; }

// ---------------------------------------------------------------- the page and headless Chrome
const PAGE = `<!doctype html><meta charset=utf-8><link rel=stylesheet href=/scene/scene.css><style>html,body{margin:0;height:100%}body{--bg:#fff;--side:#eee;--card:#fff;--text:#111;--muted:#555;--line:#ccc;--accent:#fc3;--on-accent:#111;--focus:#078;--ok:#165;--wait:#750;--problem:#a22;--accent-edge:#850}#root{height:100vh}</style><div id=root></div><script type=module src=/page.mjs></script>`;
const SCRIPT = `
const why = {}, get = async (n) => { try { return await import('/scene/' + n + '.mjs'); } catch (e) { why[n] = String(e && e.message || e); return null; } };
const COLORS = {R:[1,0,0],G:[0,1,0],B:[0,0,1],Y:[1,1,0],C:[0,1,1],M:[1,0,1]};
let calls = []; { const P = WebGL2RenderingContext.prototype; for (const n of ['drawElements','drawElementsInstanced','drawRangeElements']) { const was = P[n]; P[n] = function (...a) { const c = n === 'drawRangeElements' ? a.slice(3, 5) : [a[1], a[2]]; calls.push({triangles: a[0] === this.TRIANGLES, count: c[0], indexed: true}); return was.apply(this, a); }; } }
let sent = 0; { const P = WebGL2RenderingContext.prototype; for (const n of ['bufferData','bufferSubData']) { const was = P[n]; P[n] = function (...a) { const d = a[n === 'bufferData' ? 1 : 2]; sent += typeof d === 'number' ? d : d?.byteLength || 0; return was.apply(this, a); }; } }
let R, canvas, gl;
const start = async () => { const G = await get('gl'); if (!G) throw new Error('scene/gl.mjs cannot be loaded: ' + why.gl); if (typeof G.createRenderer !== 'function') throw new Error('scene/gl.mjs has no createRenderer'); canvas = document.createElement('canvas'); R = G.createRenderer(canvas, {}); if (!R) throw new Error('createRenderer gave nothing: no WebGL2 in this Chrome'); gl = canvas.getContext('webgl2'); };
const b64 = (a) => { let s = ''; for (let i = 0; i < a.length; i += 32768) s += String.fromCharCode(...a.subarray(i, i + 32768)); return btoa(s); };
function put(items, extra = {}) {
  const mats = {}; for (const c in COLORS) for (const d of ['', '2']) for (const h of ['', 'h']) mats[c + d + h] = {color: COLORS[c], emit: 1, metal: 0, rough: 1, alpha: h ? .5 : 1, double: !!d};
  mats.pic = {color: [1,1,1], emit: 0, metal: 0, rough: 1, alpha: 1, double: true, map: 'pic', wrap: 'clamp', filter: 'nearest'};
  return R.setScene(items.map((it, i) => { const n = it.mesh.pos.length, tail = (it.double ? '2' : '') + (it.half ? 'h' : ''), mesh = {pos: Float32Array.from(it.mesh.pos, (x) => x === null ? NaN : x), nor: new Float32Array(n).map((_, k) => k % 3 === 1 ? 1 : 0), uv: Float32Array.from(it.mesh.uv || new Array(n / 3 * 2).fill(0)), idx: Uint32Array.from(it.mesh.idx), groups: it.mesh.groups ? it.mesh.groups.map((g) => ({...g, mat: g.mat + tail})) : [{start: 0, count: it.mesh.idx.length, mat: it.pic ? 'pic' : it.c + tail}]}; return {id: 'part' + i, mesh, mat: it.pic ? 'pic' : it.c + tail, matrix: it.m || undefined}; }), mats, extra.textures || {}, extra.env || {lights: [], intensity: 0});
}
function look(cam, o = {}) { calls = []; sent = 0; const ok = R.render(cam, {mode: 'solid', aa: 'off', ...o}); const w = canvas.width, h = canvas.height, a = new Uint8Array(w * h * 4), t = new Uint8Array(w * h * 4); gl.bindFramebuffer(gl.FRAMEBUFFER, null); gl.readPixels(0, 0, w, h, gl.RGBA, gl.UNSIGNED_BYTE, a); for (let y = 0; y < h; y++) t.set(a.subarray((h - 1 - y) * w * 4, (h - y) * w * 4), y * w * 4); return {ok, w, h, data: b64(t), calls, sent, error: gl.getError(), stats: R.stats && R.stats()}; }
const size = (w, h) => R.resize(w, h, 1);
const said = []; addEventListener('error', (e) => said.push(e.message)); addEventListener('unhandledrejection', (e) => said.push(String(e.reason)));
let ui; const open = async (scene) => { const U = await get('ui'), M = await get('model'); if (!U || !M) throw new Error('the workspace cannot be loaded: ' + JSON.stringify(why)); ui = U.openScene(document.getElementById('root'), {scene: M.load(JSON.stringify(scene)), save: async () => ({revision: 1})}); };
const where = () => { const c = document.querySelector('#root canvas'); if (!c) return null; const r = c.getBoundingClientRect(); return {x: r.x, y: r.y, w: r.width, h: r.height}; };
const shown = async (png) => { const i = new Image(); i.src = 'data:image/png;base64,' + png; await i.decode(); const c = document.createElement('canvas'); c.width = i.width; c.height = i.height; const x = c.getContext('2d'); x.drawImage(i, 0, 0); return {w: i.width, h: i.height, data: b64(new Uint8Array(x.getImageData(0, 0, i.width, i.height).data.buffer))}; };
globalThis.A = {start, put, look, size, open, where, shown, said, get R() { return R; }, get ui() { return ui; }};
`;
let server, chrome, home, sock, send, js, trouble = 'the browser was not started';
const NEEDED = ['gl', 'math', 'mesh'];
before(async () => {
  try {
    for (const n of NEEDED) await access(join(root, 'scene', n + '.mjs')).catch(() => { throw new Error(`scene/${n}.mjs does not exist yet`); });
    server = createServer(async (q, a) => { const p = new URL(q.url, 'http://x').pathname, kind = { '.mjs': 'text/javascript', '.css': 'text/css' }[extname(p)]; try { const body = p === '/' ? PAGE : p === '/page.mjs' ? SCRIPT : /^\/scene\/[\w.-]+$/.test(p) && kind ? await readFile(join(root, p)) : null; if (body === null) throw 0; a.writeHead(200, { 'content-type': p === '/' ? 'text/html' : kind, 'cache-control': 'no-store' }); a.end(body); } catch { a.writeHead(404); a.end(); } });
    await new Promise((f) => server.listen(0, '127.0.0.1', f)); home = await mkdtemp(join(tmpdir(), 'denbox-accept02-'));
    chrome = spawn(process.env.CHROME || '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', ['--headless=new', '--use-mock-keychain', '--password-store=basic', `--user-data-dir=${home}`, '--remote-debugging-port=0', '--no-first-run', '--no-default-browser-check', '--disable-background-networking', '--disable-sync', '--disable-extensions', '--force-device-scale-factor=1', '--window-size=1200,800', 'about:blank'], { stdio: ['ignore', 'ignore', 'pipe'] });
    const ws = await new Promise((ok, no) => { let t = ''; const late = setTimeout(() => no(new Error('Chrome did not start: ' + t)), 40000); chrome.stderr.on('data', (d) => { t += d; const m = /ws:\/\/\S+/.exec(t); if (m) { clearTimeout(late); ok(m[0]); } }); chrome.once('error', no); chrome.once('exit', () => no(new Error('Chrome ended: ' + t))); });
    const tab = (await (await fetch(`http://${new URL(ws).host}/json/list`)).json()).find((x) => x.type === 'page'); sock = new WebSocket(tab.webSocketDebuggerUrl); await new Promise((f, g) => { sock.onopen = f; sock.onerror = g; });
    let id = 0; const wait = new Map(); sock.onmessage = (e) => { const m = JSON.parse(e.data); wait.get(m.id)?.(m); wait.delete(m.id); }; send = (method, params = {}) => new Promise((f) => { wait.set(++id, f); sock.send(JSON.stringify({ id, method, params })); });
    js = async (code) => { const m = await send('Runtime.evaluate', { expression: code, awaitPromise: true, returnByValue: true }); if (m.error || m.result.exceptionDetails) throw new Error(m.error?.message || m.result.exceptionDetails.exception?.description || m.result.exceptionDetails.text); return m.result.result.value; };
    await send('Page.enable'); await send('Page.navigate', { url: `http://127.0.0.1:${server.address().port}/` }); const end = Date.now() + 30000; while (!(await js('!!globalThis.A').catch(() => false))) { if (Date.now() > end) throw new Error('the page did not start'); await new Promise((f) => setTimeout(f, 50)); }
    await js('A.start()'); trouble = null;
  } catch (e) { trouble = e.message; }
});
after(async () => { try { sock?.close(); } catch { /* gone */ } if (chrome && chrome.exitCode === null && chrome.signalCode === null) { const gone = new Promise((f) => chrome.once('exit', f)); chrome.kill('SIGTERM'); await Promise.race([gone, new Promise((f) => setTimeout(f, 5000))]); if (chrome.exitCode === null && chrome.signalCode === null) { chrome.kill('SIGKILL'); await gone; } } server?.closeAllConnections(); server?.close(); if (home?.includes('denbox-accept02-')) await rm(home, { recursive: true, force: true, maxRetries: 5, retryDelay: 200 }); });

const ready = () => { if (trouble) assert.fail('Rasterization cannot be tested: ' + trouble); }, S = JSON.stringify;
const letter = (r, g, b, a) => { if (a < 128) return '.'; const t = Math.max(r, g, b); if (t < 40) return 'x'; return { 4: 'R', 2: 'G', 1: 'B', 6: 'Y', 3: 'C', 5: 'M', 7: 'W' }[(r > t * .6) * 4 + (g > t * .6) * 2 + (b > t * .6)]; };
function letters(p) { const d = Buffer.from(p.data, 'base64'), out = new Array(p.w * p.h); for (let i = 0; i < out.length; i++) out[i] = letter(d[i * 4], d[i * 4 + 1], d[i * 4 + 2], d[i * 4 + 3]); return out; }
async function frame(items, cam, w, h, o = {}, extra = {}) { ready(); const p = await js(`(A.size(${w},${h}),A.put(${S(items)},${S(extra)}),A.look(${S(cam)},${S(o)}))`); assert.equal(p.ok, true, 'render() did not say that it drew'); assert.deepEqual([p.w, p.h], [w, h], 'the canvas has another size'); assert.equal(p.error, 0, 'WebGL error ' + p.error); return { ...p, raw: Buffer.from(p.data, 'base64'), map: letters(p) }; }
const FRONT = { eye: [0, 0, 2.5], target: [0, 0, 0], up: [0, 1, 0], fov: 90 };

// ---------------------------------------------------------------- the reference is checked by numbers worked out by hand
test('02 the reference frame itself agrees with numbers worked out by hand', () => {
  // The front of a 1 m block is 2 m away; at 90 degrees 2 m are 100 px, so the face is 50 px wide: columns and rows 75 to 124.
  const a = reference([{ mesh: block(1), c: 'R' }], FRONT, 200, 200); assert.equal(count(a, 'R'), 2500); assert.deepEqual(box2(a, 200, 'R'), [75, 75, 124, 124]);
  // A ball of radius 1 seen from 3 m covers a disc of tan(asin(1/3)) = 1/sqrt(8).
  const b = reference([{ mesh: ball(1, 96, 48), c: 'G' }], { ...FRONT, eye: [0, 0, 3] }, 100, 100), area = Math.PI * 50 * 50 / 8; assert.ok(Math.abs(count(b, 'G') - area) < area * .02, `${count(b, 'G')} instead of ${area}`);
});

test('02 the triangle pass: an indexed mesh is drawn by the graphics chip from its indices', async () => {
  const p = await frame([{ mesh: block(1), c: 'R' }], FRONT, 200, 200); assert.ok(p.calls.some((c) => c.triangles && c.count === 36), `no indexed triangle call with the 36 indices of the block: ${S(p.calls)}`);
  assert.equal(count(p.map, 'R'), 2500, 'the front of the block has to cover exactly 50 by 50 pixels'); assert.deepEqual(box2(p.map, 200, 'R'), [75, 75, 124, 124]); assert.equal(p.stats.triangles, 12, 'the reported number of triangles');
  assert.equal(p.map.filter((c, i) => p.raw[i * 4 + 3] !== (c === 'R' ? 255 : 0)).length, 0, 'full material has to be fully dense and the rest fully empty');
});
test('02 perspective: right is right and up is up, by numbers worked out by hand', async () => {
  // Fronts 2 m away, 50 px to the metre, reaching from the middle 1 m to the right and 1 m up: columns 100 to 149, rows 50 to 99.
  // Looking along -x, right is -z. This does not lean on the ray caster, which is held to the same numbers.
  for (const [cam, t] of [[FRONT, [.5, .5, 0]], [{ ...FRONT, eye: [2.5, 0, 0] }, [0, .5, -.5]]]) { const items = [{ mesh: block(1), m: place(t), c: 'R' }]; for (const map of [reference(items, cam, 200, 200), (await frame(items, cam, 200, 200)).map]) { let R = 0; for (let y = 50; y < 100; y++) for (let x = 100; x < 150; x++) if (map[y * 200 + x] === 'R') R++; assert.equal(R, 2500, 'the front from ' + cam.eye); assert.equal(map.slice(100 * 200).filter((c) => c === 'R').length, 0, 'something below the middle'); } }
});
test('02 the triangle pass: 72,900 corners need long indices, and a moving eye does not send the mesh again', async () => {
  // The sheet of 270 by 270 corners is red below and green above; every corner from 65,536 on lies in the green part. The reference is made from two plain rectangles.
  const n = 270, pos = [], idx = [], half = (n - 1) * 135 * 6, y0 = 135 / (n - 1) * 2 - 1; for (let j = 0; j < n; j++) for (let i = 0; i < n; i++) pos.push(i / (n - 1) * 2 - 1, j / (n - 1) * 2 - 1, 0); for (let j = 0; j < n - 1; j++) for (let i = 0; i < n - 1; i++) { const k = j * n + i; idx.push(k, k + 1, k + n + 1, k, k + n + 1, k + n); }
  const m = place([0, 0, 0], [15, 25, 8]), sheet = [{ mesh: { pos, idx, groups: [{ start: 0, count: half, mat: 'R' }, { start: half, count: idx.length - half, mat: 'G' }] }, c: 'R', m }], plain = [[-1, y0, 'R'], [y0, 1, 'G']].map(([a, b, c]) => ({ mesh: faces([[-1, a, 0], [1, a, 0], [1, b, 0], [-1, b, 0]], [0, 1, 2, 0, 2, 3]), m, c })), cam = { ...FRONT, eye: [0, 0, 3], fov: 50 };
  const p = await frame(sheet, cam, 200, 200), ref = reference(plain, cam, 200, 200); for (const c of 'RG') assert.ok(count(ref, c) > 5000, c); same(p.map, ref, 200, 'sheet of 72,900 corners'); assert.ok(p.calls.filter((c) => c.triangles).reduce((a, c) => a + c.count, 0) >= idx.length, 'not all indices were drawn');
  for (const x of [.2, .5, -.6]) { const c = { ...cam, eye: [x, .1, 2.8] }, q = await js(`A.look(${S(c)})`); same(letters(q), reference(plain, c, 200, 200), 200, 'eye at ' + x); assert.ok(q.sent < pos.length * 4 / 10, `${q.sent} bytes were sent for a frame in which only the eye moved; the corners alone are ${pos.length * 4}`); }
});
test('02 the triangle pass: parts of the index list keep their own material', async () => {
  const mesh = { ...block(1), groups: ['R', 'G', 'B', 'Y', 'C', 'M'].map((mat, i) => ({ start: i * 6, count: 6, mat })) };
  for (const eye of [[1.5, 1.2, 2], [-1.5, -1.2, -2]]) { const items = [{ mesh, c: 'R' }], cam = { ...FRONT, eye, fov: 40 }, ref = reference(items, cam, 220, 160), p = await frame(items, cam, 220, 160); assert.equal(new Set(ref.filter((x) => !'.?'.includes(x))).size, 3, 'three sides must be seen'); same(p.map, ref, 220, 'six colours from ' + eye); }
});
test('02 the triangle pass: corners that share an edge leave no gap and are not drawn twice', async () => {
  // Half clear, so a pixel drawn twice would be too dense and a missed one empty. How dense half clear is, is the business of the material (it may grow
  // towards the side); but one flat sheet has to look the same whether it is made of 2 triangles or of 128.
  const pts = []; for (let j = 0; j <= 8; j++) for (let i = 0; i <= 8; i++) pts.push([(i + .37 * Math.sin(i * 3 + j * 5) * (i % 8 && j % 8 ? 1 : 0)) / 4 - 1, (j + .37 * Math.cos(i * 7 + j * 2) * (i % 8 && j % 8 ? 1 : 0)) / 4 - 1, 0]);
  const idx = []; for (let j = 0; j < 8; j++) for (let i = 0; i < 8; i++) { const k = j * 9 + i; idx.push(k, k + 1, k + 10, k, k + 10, k + 9); }
  const m = place([0, 0, 0], [20, 30, 17]), sheet = (mesh) => [{ mesh, c: 'R', half: true, m }], cam = { ...FRONT, eye: [0, 0, 3.1], fov: 50 }, many = faces(pts, idx), two = faces([[-1, -1, 0], [1, -1, 0], [1, 1, 0], [-1, 1, 0]], [0, 1, 2, 0, 2, 3]), ref = reference(sheet(many), cam, 240, 240);
  const dense = async (mesh) => { const p = await frame(sheet(mesh), cam, 240, 240); return ref.map((_, i) => p.raw[i * 4 + 3]); }, off = (p, q) => ref.filter((c, i) => c === 'R' && Math.abs(p[i] - q[i]) > 2).length, a = await dense(two), b = await dense(many);
  assert.ok(count(ref, 'R') > 9000); const inside = b.filter((_, i) => ref[i] === 'R'); assert.ok(Math.min(...inside) > 100 && Math.max(...inside) < 250, `half clear has a density of ${Math.min(...inside)} to ${Math.max(...inside)}`); assert.equal(off(a, b), 0, 'pixels that differ between 2 and 128 triangles');
  const twice = await dense(faces(pts, [...idx, ...idx.slice(150, 153)])); assert.ok(off(a, twice) > 50, 'the test would not notice a triangle that is drawn twice');
});

test('02 silhouettes: turned, stretched and mirrored meshes in wide, tall and tiny pictures', async () => {
  const shapes = [['block', block(1, .6, 1.4), place([.1, -.05, 0], [25, 40, 10])], ['ball', ball(.7), place([0, .1, 0], [15, 0, 30], [1.3, .5, 1])], ['mirrored', { ...block(1), idx: block(1).idx.slice(0, 30) }, place([0, 0, 0], [35, 20, 0], [-1, 1, 1])], ['wedge', faces([[-.8, -.5, .3], [.9, -.4, 0], [0, .7, -.2], [.1, -.1, .9]], [0, 3, 2, 3, 1, 2, 0, 1, 3, 0, 2, 1]), one]];
  for (const [w, h] of [[260, 120], [110, 230], [64, 64], [7, 5]]) for (const [name, mesh, m] of shapes) { const items = [{ mesh, m, c: 'G' }], cam = { eye: [.4, .8, 3], target: [0, 0, 0], up: [.2, 1, 0], fov: 45 }, ref = reference(items, cam, w, h); if (w > 7) assert.ok(count(ref, 'G') > 100); same((await frame(items, cam, w, h)).map, ref, w, `${name} at ${w} by ${h}`, w > 7 ? .1 : .5); }
});
test('02 silhouettes: smooth edges change only the edge', async () => {
  const items = [{ mesh: block(1), m: place([0, 0, 0], [25, 40, 10]), c: 'R' }], cam = { ...FRONT, fov: 50 }, ref = reference(items, cam, 200, 150);
  for (const aa of ['msaa', 'supersample']) { const p = await frame(items, cam, 200, 150, { aa }); let bad = 0, part = 0; const flat = (i) => [-201, -200, -199, -1, 0, 1, 199, 200, 201].every((d) => ref[i + d] === ref[i]); ref.forEach((c, i) => { const a = p.raw[i * 4 + 3]; if (a > 8 && a < 247) part++; if (c !== '?' && flat(i) && p.map[i] !== c) bad++; }); assert.equal(bad, 0, `${aa}: ${bad} pixels away from the edge are wrong`); assert.ok(part > 40, `${aa}: only ${part} soft pixels at the edge`); }
});
test('02 silhouettes: back sides are not drawn, unless the material has two sides', async () => {
  const t = faces([[-1, -1, 0], [1, -1, 0], [0, 1, 0]]), behind = { ...FRONT, eye: [0, 0, -2.5] };
  for (const [cam, double, some] of [[FRONT, false, true], [behind, false, false], [behind, true, true], [FRONT, true, true]]) { const items = [{ mesh: t, c: 'B', double }], ref = reference(items, cam, 150, 150); assert.equal(count(ref, 'B') > 1000, some); same((await frame(items, cam, 150, 150)).map, ref, 150, `eye ${cam.eye}, two sides ${double}`); }
});

test('02 perspective: twice as far is half as large, also in a wide picture', async () => {
  // Fronts at 2 m and at 5 m: 50 px and 20 px of 200 at 90 degrees.
  const near = await frame([{ mesh: block(1), c: 'R' }], FRONT, 300, 200), far = await frame([{ mesh: block(1), m: place([0, 0, -3]), c: 'R' }], FRONT, 300, 200);
  assert.deepEqual(box2(near.map, 300, 'R'), [125, 75, 174, 124]); assert.deepEqual(box2(far.map, 300, 'R'), [140, 90, 159, 109]); assert.deepEqual([count(near.map), count(far.map)], [2500, 400]);
});
test('02 perspective: a picture on a receding surface is spread by distance, not evenly', async () => {
  const w = 160, h = 160, mesh = { ...faces([[-2, -1, 1], [2, -1, 1], [2, -1, -9], [-2, -1, -9]], [0, 1, 2, 0, 2, 3]), uv: [0, .5, 0, .5, 1, .5, 1, .5] }, cam = { eye: [0, .2, 2], target: [0, -.6, -2], up: [0, 1, 0], fov: 60 };
  const data = []; for (let i = 0; i < 16; i++) data.push(...(i % 2 ? [255, 0, 0, 255] : [0, 0, 255, 255])); const ref = reference([{ mesh, double: true }], cam, w, h, { paint: (t, p) => (Math.min(15, Math.floor((1 - p[2]) / 10 * 16)) % 2 ? 'R' : 'B') });
  assert.ok(count(ref, 'R') > 1500 && count(ref, 'B') > 1500); ready(); const p = await js(`(A.size(${w},${h}),A.put(${S([{ mesh, pic: true }])},{textures:{pic:{w:16,h:1,rgba:Uint8Array.from(${S(data)})}},env:{lights:[],intensity:1}}),A.look(${S(cam)}))`);
  const got = letters(p).map((c, i) => { const d = Buffer.from(p.data, 'base64'); return c === '.' ? c : d[i * 4] > d[i * 4 + 2] ? 'R' : 'B'; }); same(got, ref, w, 'sixteen stripes along a floor');
});

test('02 overlap: the nearer thing wins at every pixel, whatever is drawn first', async () => {
  const cam = { eye: [.3, .6, 3], target: [0, 0, 0], up: [0, 1, 0], fov: 50 }, items = [{ mesh: block(1), m: place([-.2, 0, -.6], [0, 30, 0]), c: 'R' }, { mesh: block(.7), m: place([.25, .1, .3], [20, 10, 40]), c: 'G' }, { mesh: ball(.45), m: place([-.35, -.2, .5]), c: 'B' }], ref = reference(items, cam, 240, 180);
  for (const c of 'RGB') assert.ok(count(ref, c) > 500, c); let first; for (const order of [[0, 1, 2], [2, 1, 0], [1, 2, 0], [1, 0, 2]]) { const p = await frame(order.map((i) => items[i]), cam, 240, 180); same(p.map, ref, 240, 'order ' + order); first ||= p.map; assert.deepEqual(p.map, first, 'the order changed the picture'); }
});
test('02 overlap: things that go through each other meet at the right line', async () => {
  const cam = { eye: [1, 1.1, 2.6], target: [0, 0, 0], up: [0, 1, 0], fov: 45 }, items = [{ mesh: block(1), c: 'R' }, { mesh: block(1.4, .3, .5), m: place([.1, .1, .1], [10, 35, 20]), c: 'G' }, { mesh: ball(.62, 24, 14), c: 'B' }], ref = reference(items, cam, 240, 200); for (const c of 'RGB') assert.ok(count(ref, c) > 300, c);
  for (const list of [items, [...items].reverse()]) same((await frame(list, cam, 240, 200)).map, ref, 240, 'three bodies in one another');
});
test('02 overlap: three bars that each lie over the next (no order of drawing is right)', async () => {
  const P = [90, 210, 330].map((a) => [Math.cos(a * Math.PI / 180), Math.sin(a * Math.PI / 180), 0]), cam = { ...FRONT, eye: [0, 0, 4], fov: 50 };
  const bars = [0, 1, 2].map((i) => { const a = P[i], b = P[(i + 1) % 3], d = unit(sub(b, a)), s = [-d[1] * .14, d[0] * .14, 0], A = a.map((x, k) => x - d[k] * .4 + (k === 2 ? .3 : 0)), B = b.map((x, k) => x + d[k] * .4 - (k === 2 ? .3 : 0)); return { mesh: faces([sub(A, s), sub(B, s), B.map((x, k) => x + s[k]), A.map((x, k) => x + s[k])], [0, 1, 2, 0, 2, 3]), c: 'RGB'[i], double: true }; });
  const w = 240, ref = reference(bars, cam, w, w), corner = P.map((p) => { const k = w / 2 / Math.tan(25 * Math.PI / 180) / 4; return Math.floor(w / 2 - p[1] * k) * w + Math.floor(w / 2 + p[0] * k); }); assert.deepEqual(corner.map((i) => ref[i]), ['R', 'G', 'B'], 'by hand: at each corner the bar that starts there is on top');
  for (const list of [bars, [...bars].reverse(), [bars[1], bars[0], bars[2]]]) same((await frame(list, cam, w, w)).map, ref, w, 'cycle of bars');
});
test('02 overlap: a millimetre apart on a desk, seen inside a 200 m scene', async () => {
  const cam = { eye: [0, .4, 1], target: [0, 0, 0], up: [0, 1, 0], fov: 40 }, items = [{ mesh: floor(100, -.001), c: 'G' }, { mesh: floor(.2, 0), c: 'R' }], ref = reference(items, cam, 200, 150); assert.ok(count(ref, 'R') > 1000 && count(ref, 'G') > 5000); same((await frame(items, cam, 200, 150)).map, ref, 200, 'a sheet 1 mm above the ground');
});

test('02 clipping: triangles far larger than the picture, and things outside it', async () => {
  const big = [{ mesh: faces([[-900, -700, -1], [800, -650, -1], [30, 990, -1]]), c: 'G' }], p = await frame(big, FRONT, 160, 120); assert.equal(count(p.map, 'G'), 160 * 120, 'a triangle around the whole view has to fill it');
  const sides = [[-2.2, 0], [2.2, 0], [0, 2], [0, -2], [-2.2, 2]].map(([x, y], i) => ({ mesh: block(1), m: place([x, y, .4], [15, 25, 5]), c: 'RGBYC'[i] })), ref = reference(sides, FRONT, 160, 120); assert.ok(new Set(ref).size >= 5); same((await frame(sides, FRONT, 160, 120)).map, ref, 160, 'five blocks across the edges of the picture');
  const out = await frame([{ mesh: block(1), m: place([40, 0, 0]), c: 'R' }, { mesh: block(1), m: place([0, 0, 30]), c: 'R', double: true }], FRONT, 160, 120); assert.equal(count(out.map), 0, 'things beside and behind the eye have to leave the picture empty');
});
test('02 near plane: a floor that runs under and behind the eye ends at the horizon', async () => {
  // Eye 1 m above the floor, level, 90 degrees: row 101 lies 66.7 m away, row 100 lies 200 m away and the floor ends after 100 m.
  const cam = { eye: [0, 0, 0], target: [0, 0, -1], up: [0, 1, 0], fov: 90 }; for (const cull of [true, false]) { const p = await frame([{ mesh: floor(100, -1), c: 'G' }], cam, 200, 200, { cull }); assert.equal(p.map.slice(0, 101 * 200).filter((c) => c !== '.').length, 0, 'floor above the horizon'); assert.equal(count(p.map, 'G'), 99 * 200, 'the rows 101 to 199 have to be full'); }
});
test('02 near plane: one corner, two corners or a corner exactly beside the eye', async () => {
  const cam = { eye: [0, 0, 0], target: [0, 0, -1], up: [0, 1, 0], fov: 70 };
  for (const [name, pts] of [['one behind', [[-1, -.6, -2], [1.4, -.4, -3], [.3, .8, 2]]], ['two behind', [[.2, .3, -3], [-2, -1, 1.5], [2.5, -.9, 2]]], ['level with the eye', [[-1, -.6, -2], [1, -.7, -2], [0, .9, 0]]], ['skewed', [[-6, .5, 4], [.1, -.4, -1.2], [5, 1, -7]]]]) {
    const items = [{ mesh: faces(pts), c: 'M', double: true }], ref = reference(items, cam, 180, 140); assert.ok(count(ref, 'M') > 300, `${name}: ${count(ref, 'M')} in the reference`); same((await frame(items, cam, 180, 140)).map, ref, 180, name);
  }
  const gone = await frame([{ mesh: faces([[-1, -1, 1], [1, -1, 1], [0, 1, 2]]), c: 'M', double: true }], cam, 180, 140); assert.equal(count(gone.map), 0, 'a triangle behind the eye came back upside down');
});
test('02 near plane: a small thing close to the eye is there although the ground is 200 m wide', async () => {
  // No near distance is given, so the engine has to choose one that does not cut this away.
  const cam = { eye: [0, 1, 0], target: [0, 1, -1], up: [0, 1, 0], fov: 50 }, items = [{ mesh: floor(100, 0), c: 'G' }, { mesh: block(.1), m: place([0, 1, -.2], [10, 20, 0]), c: 'R' }], ref = reference(items, cam, 160, 120); assert.ok(count(ref, 'R') > 3000 && count(ref, 'G') > 3000); same((await frame(items, cam, 160, 120)).map, ref, 160, 'a 10 cm block 15 cm from the eye');
});
test('02 near plane: a chosen near and far distance cut the mesh open there', async () => {
  const items = [{ mesh: block(1), m: place([0, 0, 0], [20, 30, 0]), c: 'R' }, { mesh: block(1), m: place([.3, .2, 0], [50, 10, 0]), c: 'G', double: true }, { mesh: block(3), m: place([0, 0, -6]), c: 'B' }]; let full;
  for (const [near, far] of [[.5, 50], [2.2, 50], [2.5, 50], [2.5, 6], [4, 50]]) { const cam = { ...FRONT, fov: 50, near, far }, ref = reference(items, cam, 200, 200, { near, far }); same((await frame(items, cam, 200, 200)).map, ref, 200, `near ${near}, far ${far}`); if (full) assert.notDeepEqual(ref, full); else full = ref; }
});
test('02 interactive: the eye flies through a block, every frame is the right one at once', async () => {
  const items = [{ mesh: block(1), c: 'R', double: true }, { mesh: ball(.2), m: place([.1, 0, -.1]), c: 'G' }, { mesh: floor(6, -.8), c: 'B' }], w = 120, h = 90, cams = []; for (let i = 0; i <= 24; i++) cams.push({ eye: [.05 + i * .004, .1, 2.2 - i * .11], target: [.02, .02, -4], up: [0, 1, 0], fov: 60 }); ready();
  const got = await js(`(A.size(${w},${h}),A.put(${S(items)}),${S(cams)}.map((c)=>A.look(c)))`), seen = new Set(); got.forEach((p, i) => { assert.equal(p.error, 0); const ref = reference(items, cams[i], w, h); same(letters(p), ref, w, `frame ${i}, eye at ${cams[i].eye.map((x) => +x.toFixed(3))}`, .2); seen.add(p.data); }); assert.equal(seen.size, cams.length, 'some frames did not change while the eye moved');
});

test('02 careful user: empty, flat and broken meshes do not spoil the others', async () => {
  const good = { mesh: block(1), c: 'G' }, ref = reference([good], FRONT, 100, 100), bad = [['no triangles', { pos: [], idx: [] }], ['a face without area', faces([[0, 0, 1], [0, 0, 1], [0, 0, 1]])], ['a line', faces([[-1, 0, 1], [0, 0, 1], [1, 0, 1]])], ['a corner that is not a number', { pos: [null, 0, 1, 1, 0, 1, 0, 1, 1], idx: [0, 1, 2] }]]; ready();
  for (const [name, mesh] of bad) { let p; try { p = await frame([{ mesh, c: 'R', double: true }, good], FRONT, 100, 100); } catch (e) { if (/render\(\) did not|WebGL error|another size/.test(e.message)) throw e; /* refused with a reason, not by an accident */ assert.ok(e.message.length > 10 && !/TypeError|ReferenceError|SyntaxError|Maximum call/.test(e.message), `${name}: ${e.message}`); p = await frame([good], FRONT, 100, 100); } same(p.map, ref, 100, name); }
});
test('02 careful user: an index without a corner is refused and the last picture stays', async () => {
  const good = [{ mesh: block(1), c: 'G' }], before_ = await frame(good, FRONT, 100, 100); const said = await js(`(()=>{try{A.put(${S([{ mesh: { ...block(1), idx: [0, 1, 8] }, c: 'R' }])});return ''}catch(e){return e instanceof TypeError||e instanceof ReferenceError?'':e.message||'?'}})()`); assert.ok(said.length > 10, 'index 8 of a mesh with corners 0 to 7 was taken without a word'); const p = await js(`A.look(${S(FRONT)})`); assert.equal(p.error, 0); assert.deepEqual(letters(p), before_.map, 'the good scene was lost');
});
test('02 careful user: an eye in its own target or looking straight down still gives a picture', async () => {
  const items = [{ mesh: floor(1, 0), c: 'Y' }]; const down = await frame(items, { eye: [0, 2, 0], target: [0, 0, 0], up: [0, 1, 0], fov: 60 }, 100, 100); const half = 50 / Math.tan(Math.PI / 6) / 2, [a, b, c, d] = box2(down.map, 100, 'Y'); for (const [x, y] of [[a, 50 - half], [b, 50 - half], [c + 1, 50 + half], [d + 1, 50 + half]]) assert.ok(Math.abs(x - y) <= 1, `straight down: ${[a, b, c, d]}, expected ${(50 - half).toFixed(1)} to ${(50 + half).toFixed(1)}`);
  await frame(items, { eye: [0, 0, 0], target: [0, 0, 0], up: [0, 1, 0], fov: 60 }, 100, 100); same((await frame([{ mesh: block(1), c: 'G' }], FRONT, 100, 100)).map, reference([{ mesh: block(1), c: 'G' }], FRONT, 100, 100), 100, 'after a camera without a direction');
});

// ---------------------------------------------------------------- what a person does in the workspace
test('02 workspace: a mesh is seen where it should be, turns with a drag, and the wheel goes through its front', async () => {
  ready(); const missing = []; for (const n of ['ui', 'view', 'model']) await access(join(root, 'scene', n + '.mjs')).catch(() => missing.push(n)); assert.deepEqual(missing, [], 'modules of the workspace that do not exist yet');
  const camera = { eye: [0, 0, 4], target: [0, 0, 0], up: [0, 1, 0], fov: 40 }, scene = { schema: 1, name: 'Block', units: 'm', next: 4, objects: { o1: { id: 'o1', name: 'Block', kind: 'mesh', parent: null, visible: true, transform: { t: [0, 0, 0], r: [0, 0, 0], s: [1, 1, 1] }, mat: 'm2', source: { shape: 'box', w: 1.6, h: .8, d: .8 } }, o2: { id: 'o2', name: 'Core', kind: 'mesh', parent: null, visible: true, transform: { t: [0, 0, 0], r: [0, 0, 0], s: [1, 1, 1] }, mat: 'm3', source: { shape: 'box', w: .2, h: .2, d: .2 } } }, materials: { m3: { name: 'Blue', color: [0, 0, 1], alpha: 1, metal: 0, rough: 1, ior: 1.5, emit: 1, double: true, map: null, wrap: 'repeat', filter: 'mip' }, m2: { name: 'Red', color: [1, 0, 0], alpha: 1, metal: 0, rough: 1, ior: 1.5, emit: 1, double: true, map: null, wrap: 'repeat', filter: 'mip' } }, lights: {}, camera, anim: { length: 2, fps: 30, tracks: [] }, links: [], assets: {} };
  await js(`A.open(${S(scene)})`); const rest = () => new Promise((f) => setTimeout(f, 900)); await rest(); const r = await js('A.where()'); assert.ok(r && r.w > 200 && r.h > 200, 'the workspace shows no picture');
  const red = async () => { const s = await send('Page.captureScreenshot', { format: 'png' }), p = await js(`A.shown(${S(s.result.data)})`), d = Buffer.from(p.data, 'base64'); return { w: p.w, h: p.h, map: Array.from({ length: p.w * p.h }, (_, i) => d[i * 4] > 120 && d[i * 4 + 1] < d[i * 4] * .55 && d[i * 4 + 2] < d[i * 4] * .55 ? 'R' : d[i * 4 + 2] > 120 && d[i * 4] < d[i * 4 + 2] * .55 && d[i * 4 + 1] < d[i * 4 + 2] * .55 ? 'B' : '.') }; };
  const mouse = (type, x, y, more = {}) => send('Input.dispatchMouseEvent', { type, x, y, button: 'left', buttons: type === 'mouseReleased' ? 0 : 1, clickCount: 1, ...more }), mx = r.x + r.w / 2, my = r.y + r.h / 2;
  const a = await red(), got = box2(a.map, a.w, 'R'), k = r.h / 2 / Math.tan(20 * Math.PI / 180) / 3.6, want = [mx - .8 * k, my - .4 * k, mx + .8 * k - 1, my + .4 * k - 1]; assert.ok(got.every((x, i) => Math.abs(x - want[i]) <= 3), `the block covers ${got}, by the saved camera it should cover ${want.map(Math.round)}; picture ${S(r)}`);
  // How far a drag turns is free; but a clear turn has to change the outline.
  const x0 = r.x + r.w / 2, y0 = r.y + r.h * .85; await mouse('mousePressed', x0, y0); for (let i = 1; i <= 10; i++) await mouse('mouseMoved', x0 + i * 12, y0); await mouse('mouseReleased', x0 + 120, y0); await rest(); const b = await red(), turned = box2(b.map, b.w, 'R'); assert.ok(count(b.map, 'R') > 1000, 'the block is gone after a drag'); assert.ok(Math.abs((turned[2] - turned[0]) - (got[2] - got[0])) > 8, `the outline did not change with the drag: ${got} then ${turned}`);
  // A blue core is shut inside the red block. It can only be seen once the eye has gone through the front, so a wheel that is dead or too weak fails here.
  const spot = Math.round(my) * b.w + Math.round(mx), hidden = (q) => { let n = 0; for (let y = -80; y <= 80; y++) for (let x = -80; x <= 80; x++) if (q.map[(Math.round(my) + y) * q.w + Math.round(mx) + x] === 'B') n++; return n; }; assert.equal(hidden(a) + hidden(b), 0, 'the core shows through the closed block');
  const way = []; let last, before_ = count(b.map, 'R'); for (let i = 0; i < 40; i++) { await send('Input.dispatchMouseEvent', { type: 'mouseWheel', x: mx, y: my, deltaX: 0, deltaY: -120 }); if (i % 4 === 3) { await rest(); last = await red(); way.push(last.map[spot]); if (i === 3) assert.ok(count(last.map, 'R') > before_ * 1.1, `the block did not grow with the wheel: ${before_} then ${count(last.map, 'R')} pixels`); } }
  assert.match(way.join(''), /^R+B+$/, 'the middle, every four steps of the wheel: first the red front, then the blue core');
  // Both have two sides, so a square around the middle must be full to the end.
  let holes = 0; for (let y = -80; y <= 80; y++) for (let x = -80; x <= 80; x++) if (last.map[(Math.round(my) + y) * last.w + Math.round(mx) + x] === '.') holes++; assert.equal(holes, 0, 'holes in the walls seen from inside'); assert.deepEqual(await js('A.said'), [], 'errors on the page');
});

// The picture in its window: it can change size, sit on a sharper screen, be split in two and be moved with fingers, and a click still
// finds the same thing every time.
// Run: node --test tests/scene/accept/09.test.mjs
// The landmark is a red square on a blue board. Where it must be comes from perspective arithmetic in this file, and where it
// really is comes from the pixels of a screenshot. Clicks and fingers are real input events of a headless Chrome.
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

// ---- The fixture. Metres; the camera stands 4 m in front of the plane z = 0 and looks straight at its middle.
const MARK = {x0: .5, y0: .3, x1: .7, y1: .5}, AWAY = 4, FOV = 40, SHIFT = -.9;   // on the right half the mark stands 0.9 m further left
const HTML = `<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><link rel="stylesheet" href="/scene/scene.css"><style>html,body{margin:0;background:#fff}#el{position:absolute;overflow:hidden}</style><body><div id="el"></div><script type="module" src="PAGE"></script>`;
const VIEW_PAGE = `
const T = window.T = {errors: [], heard: []}; addEventListener('error', (e) => T.errors.push(e.message)); addEventListener('unhandledrejection', (e) => T.errors.push(String(e.reason?.stack || e.reason)));
const el = document.getElementById('el');
T.place = (x, y, w, h) => Object.assign(el.style, {left: x + 'px', top: y + 'px', width: w + 'px', height: h + 'px', display: 'block'});
const quad = (x0, y0, x1, y1) => ({pos: new Float32Array([x0,y0,0, x1,y0,0, x1,y1,0, x0,y1,0]), nor: new Float32Array([0,0,1,0,0,1,0,0,1,0,0,1]), uv: new Float32Array([0,0,1,0,1,1,0,1]), idx: new Uint32Array([0,1,2,0,2,3]), groups: [{start: 0, count: 6, mat: 0}]});
const at = (x, y, z) => [1,0,0,0, 0,1,0,0, 0,0,1,0, x,y,z,1];
const M = ${JSON.stringify(MARK)};
const thing = (id, name) => ({id, name, kind: 'mesh', parent: null, visible: true, transform: {t: [0,0,0], r: [0,0,0], s: [1,1,1]}, mat: null, source: {}});
T.camera = {eye: [0,0,${AWAY}], target: [0,0,0], up: [0,1,0], fov: ${FOV}};
T.scene = {schema: 1, name: 'Mark', units: 'm', next: 9, objects: {mark: thing('mark', 'Mark'), board: thing('board', 'Board')}, materials: {}, lights: {}, camera: T.camera, anim: {length: 2, fps: 30, tracks: []}, links: [], assets: {}};
T.materials = {red: {color: [1,0,0], rough: 1, metal: 0, emit: 1}, blue: {color: [0,0,.6], rough: 1, metal: 0, emit: .3}};
T.parts = (dx, mark, board) => [{id: mark, mesh: quad(M.x0, M.y0, M.x1, M.y1), mat: 'red', matrix: at(dx, 0, 0)}, {id: board, mesh: quad(-1.1, -.7, 1.1, .7), mat: 'blue', matrix: at(0, 0, -.05)}];
T.left = T.parts(0, 'mark', 'board'); T.right = {parts: T.parts(${SHIFT}, 'mark-then', 'board-then'), materials: T.materials};
T.start = async (box) => { T.place(...box); const {createViewport} = await import('/scene/view.mjs');
  T.view = createViewport(el, T.scene, {quality: 'auto', on: (n, d) => { if (n !== 'frame') T.heard.push([n, n === 'pick' ? d.hit && {object: d.hit.object, face: d.hit.face, bary: [...d.hit.bary], point: [...d.hit.point]} : n === 'edit' ? {t: d.transform?.t, done: d.done, cancelled: d.cancelled} : null]); }});
  T.view.show({parts: T.left, materials: T.materials, textures: {}, env: {}, scene: T.scene, other: null}); };
T.ready = true;`;
const DESK_PAGE = `
const T = window.T = {errors: []}; addEventListener('error', (e) => T.errors.push(e.message)); addEventListener('unhandledrejection', (e) => T.errors.push(String(e.reason?.stack || e.reason)));
Object.assign(document.getElementById('el').style, {inset: 0});
T.start = async () => { const {openScene} = await import('/scene/ui.mjs'), {emptyScene, apply} = await import('/scene/model.mjs');
  const box = (width, height, depth) => ({shape: 'box', width, height, depth, w: width, h: height, d: depth});
  const add = (type, id, value) => ({op: 'add', type, id, value});
  let s = apply(emptyScene('Fixture'), [add('material', 'm1', {name: 'Red', color: [1,0,0], rough: 1, emit: 1}), add('material', 'm2', {name: 'Blue', color: [0,0,.6], rough: 1, emit: .3}),
    add('object', 'o1', {name: 'Landmark', kind: 'mesh', parent: null, mat: 'm1', source: T.box, transform: {t: [.3,.25,.1], r: [0,0,0], s: [.2,.2,.02]}}),
    add('object', 'o2', {name: 'Board', kind: 'mesh', parent: null, mat: 'm2', source: T.box, transform: {t: [0,0,0], r: [0,0,0], s: [1.8,1.2,.02]}}),
    {op: 'set', id: 'camera', path: 'eye', value: [0,0,4]}, {op: 'set', id: 'camera', path: 'target', value: [0,0,0]}, {op: 'set', id: 'camera', path: 'fov', value: 40},
    {op: 'keyframe', id: 'o1', path: 'transform.t.x', t: 0, value: .3, ease: 'linear'}, {op: 'keyframe', id: 'o1', path: 'transform.t.x', t: 1, value: -.6, ease: 'linear'}]).scene;
  T.ui = openScene(document.getElementById('el'), {scene: s, time: 0, save: async () => ({revision: 1}), exportFile: async () => ({}), importFile: async () => null, artifactTexture: async () => null, askModel: async () => ''}); };
T.ready = true;`;

// ---- Tools: a server on this machine only, a browser of its own, PNG reading
const types = {'.mjs': 'text/javascript', '.css': 'text/css'};
let server, base, child, home, sock, send;
const need = (...names) => { for (const n of names) assert.ok(existsSync(join(top, 'scene', n)), `scene/${n} does not exist yet, so check 09 cannot pass`); };
before(async () => {
  assert.ok(existsSync(EXE), 'Google Chrome is needed to read real pixels: ' + EXE);
  server = createServer(async (q, a) => {
    const path = new URL(q.url, 'http://x').pathname, own = {'/view.html': ['text/html', HTML.replace('PAGE', '/view-page.mjs')], '/desk.html': ['text/html', HTML.replace('PAGE', '/desk-page.mjs')], '/view-page.mjs': ['text/javascript', VIEW_PAGE], '/desk-page.mjs': ['text/javascript', DESK_PAGE]}[path];
    try { if (own) { a.writeHead(200, {'content-type': own[0], 'cache-control': 'no-store'}); return a.end(own[1]); } if (!/^\/scene\/[\w.-]+$/.test(path) || !types[extname(path)]) throw 0; const b = await readFile(join(top, path)); a.writeHead(200, {'content-type': types[extname(path)], 'cache-control': 'no-store'}); a.end(b); } catch { a.writeHead(404); a.end(); }
  });
  await new Promise((f) => server.listen(0, '127.0.0.1', f)); base = `http://127.0.0.1:${server.address().port}`;
  home = await mkdtemp(join(tmpdir(), 'denbox-accept09-'));
  child = spawn(EXE, ['--headless=new', '--use-mock-keychain', '--password-store=basic', '--remote-debugging-port=0', `--user-data-dir=${home}`, '--no-first-run', '--no-default-browser-check', '--disable-extensions', '--disable-background-networking', '--disable-component-update', '--disable-sync', '--mute-audio', '--window-size=1200,900', '--screen-info={1600x1200}{1600x1200 devicePixelRatio=2.0}', 'about:blank'], {stdio: ['ignore', 'ignore', 'pipe']});
  const ws = await new Promise((yes, no) => { let s = ''; child.stderr.on('data', (d) => { s += d; const m = /ws:\/\/\S+/.exec(s); if (m) yes(m[0]); }); child.once('exit', () => no(new Error('Chrome ended: ' + s.slice(-400)))); setTimeout(() => no(new Error('Chrome did not start: ' + s.slice(-400))), 30000).unref(); });
  sock = new WebSocket(ws); await new Promise((f, g) => { sock.onopen = f; sock.onerror = g; });
  let id = 0; const waiting = new Map(); sock.onmessage = (e) => { const m = JSON.parse(e.data), w = waiting.get(m.id); if (w) { waiting.delete(m.id); m.error ? w[1](new Error(m.error.message)) : w[0](m.result); } };
  send = (method, params = {}, sessionId) => new Promise((yes, no) => { waiting.set(++id, [yes, no]); sock.send(JSON.stringify({id, method, params, sessionId})); });
});
after(async () => {
  sock?.close(); if (child && child.exitCode === null) { const gone = new Promise((f) => child.once('exit', f)); child.kill('SIGTERM'); await Promise.race([gone, wait(5000)]); if (child.exitCode === null && child.signalCode === null) child.kill('SIGKILL'); }
  server?.closeAllConnections(); server?.close(); if (home?.includes('denbox-accept09-')) await rm(home, {recursive: true, force: true, maxRetries: 5, retryDelay: 200}).catch(() => {});
});

function readPNG(b) {
  let p = 8, w = 0, h = 0, n = 0; const parts = []; while (p < b.length) { const l = b.readUInt32BE(p), k = b.toString('latin1', p + 4, p + 8), d = b.subarray(p + 8, p + 8 + l); if (k === 'IHDR') { w = d.readUInt32BE(0); h = d.readUInt32BE(4); assert.equal(d[8], 8); n = {2: 3, 6: 4}[d[9]]; assert.ok(n, 'colour type'); } if (k === 'IDAT') parts.push(d); p += 12 + l; }
  const raw = inflateSync(Buffer.concat(parts)), s = w * n, out = new Uint8Array(s * h);
  for (let y = 0; y < h; y++) { const f = raw[y * (s + 1)]; for (let x = 0; x < s; x++) { const a = x >= n ? out[y * s + x - n] : 0, u = y ? out[(y - 1) * s + x] : 0, c = x >= n && y ? out[(y - 1) * s + x - n] : 0, q = a + u - c, pa = Math.abs(q - a), pb = Math.abs(q - u), pc = Math.abs(q - c); out[y * s + x] = raw[y * (s + 1) + 1 + x] + [0, a, u, a + u >> 1, pa <= pb && pa <= pc ? a : pb <= pc ? u : c][f]; } }
  return {w, h, at: (x, y) => [...out.subarray((y * w + x) * n, (y * w + x) * n + 3)]};
}
const isRed = ([r, g, b]) => r > 120 && r > 1.8 * g && r > 1.8 * b;
/** The red dots inside a box of the page: edges, middle and count, all in CSS pixels (count in dots of the screen). */
function red(img, dpr, [x, y, w, h]) {
  let n = 0, a = Infinity, b = Infinity, c = -1, d = -1, sx = 0, sy = 0; const X0 = Math.ceil(x * dpr), Y0 = Math.ceil(y * dpr), X1 = Math.min(img.w, Math.floor((x + w) * dpr)), Y1 = Math.min(img.h, Math.floor((y + h) * dpr));
  for (let j = Y0; j < Y1; j++) for (let i = X0; i < X1; i++) if (isRed(img.at(i, j))) { n++; sx += i + .5; sy += j + .5; if (i < a) a = i; if (i > c) c = i; if (j < b) b = j; if (j > d) d = j; }
  return n ? {n, full: n / ((c - a + 1) * (d - b + 1)), x0: a / dpr, y0: b / dpr, x1: (c + 1) / dpr, y1: (d + 1) / dpr, x: sx / n / dpr, y: sy / n / dpr} : null;
}
// Perspective by hand: a point of the plane z = 0, seen from AWAY metres, in a picture of w x h that lies at left, top
const where = (X, Y, [left, top_, w, h]) => { const k = h / 2 / Math.tan(FOV / 2 * Math.PI / 180) / AWAY; return [left + w / 2 + X * k, top_ + h / 2 - Y * k]; };
const expected = (box, dx = 0) => { const [x0, y0] = where(MARK.x0 + dx, MARK.y1, box), [x1, y1] = where(MARK.x1 + dx, MARK.y0, box); return {x0, y0, x1, y1, x: (x0 + x1) / 2, y: (y0 + y1) / 2}; };
const minus = (a, b) => a.map((v, i) => v - b[i]), times = (a, b) => a.reduce((n, v, i) => n + v * b[i], 0), unit = (a) => a.map((v) => v / Math.hypot(...a)), over = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
// A drag on the table: what was taken hold of on the plane z = 0 stays under the pointer while it slides at its own height.
// focal is in CSS pixels and measured from the picture; the picture's middle is mx, my.
const slide = (c, focal, [mx, my], from, to) => { const f = unit(minus(c.target, c.eye)), r = unit(over(f, c.up)), u = over(r, f), ray = ([x, y]) => f.map((v, i) => v + r[i] * (x - mx) / focal + u[i] * (my - y) / focal), meet = (d, axis, v) => c.eye.map((e, i) => e + d[i] * (v - c.eye[axis]) / d[axis]), a = meet(ray(from), 2, 0); return minus(meet(ray(to), 1, a[1]), a); };
const seenBy = (c, P, [left, top_, w, h]) => { const f = unit(minus(c.target, c.eye)), r = unit(over(f, c.up)), u = over(r, f), d = minus(P, c.eye), k = h / 2 / Math.tan(c.fov / 2 * Math.PI / 180) / times(d, f); return [left + w / 2 + times(d, r) * k, top_ + h / 2 - times(d, u) * k]; };
const near = (a, b, by, what) => assert.ok(Math.abs(a - b) <= by, `${what}: ${a} instead of ${b} (allowed: ${by})`);
const sameBox = (got, want, by, what) => { assert.ok(got, what + ': no red dots at all'); assert.ok(got.full > .95, `${what}: only ${got.full} of the square is filled`); for (const k of ['x0', 'y0', 'x1', 'y1']) near(got[k], want[k], by, `${what}, edge ${k}`); };

async function open(page, {w = 1000, h = 800, dpr = 1, touch = false} = {}) {
  const {targetId} = await send('Target.createTarget', {url: 'about:blank'}), {sessionId} = await send('Target.attachToTarget', {targetId, flatten: true}), cmd = (m, q) => send(m, q, sessionId);
  await cmd('Page.enable'); await cmd('Runtime.enable'); await cmd('Page.bringToFront');
  const p = {
    cmd, dpr,
    async js(code) { const r = await cmd('Runtime.evaluate', {expression: code, awaitPromise: true, returnByValue: true}); if (r.exceptionDetails) throw new Error(r.exceptionDetails.exception?.description || r.exceptionDetails.text); return r.result.value; },
    async screen(w, h, dpr = 1, touch = false) { p.dpr = dpr; await cmd('Emulation.setDeviceMetricsOverride', {width: w, height: h, deviceScaleFactor: dpr, mobile: touch}); await cmd('Emulation.setTouchEmulationEnabled', {enabled: touch, maxTouchPoints: touch ? 5 : 1}); },
    async shot() { return readPNG(Buffer.from((await cmd('Page.captureScreenshot', {format: 'png'})).data, 'base64')); },
    /** The red mark once the picture stands still: two equal answers in a row after the full picture is back. */
    async mark(box, tries = 14) { await wait(420); let was = '', got = null; for (let i = 0; i < tries; i++) { got = red(await p.shot(), p.dpr, box); const now = JSON.stringify(got); if (got && now === was) return got; was = now; await wait(150); } assert.ok(!got, 'the picture never came to rest: ' + was); return null; },
    async mouse(type, x, y, more = {}) { await cmd('Input.dispatchMouseEvent', {type, x, y, button: type === 'mouseMoved' && !more.buttons ? 'none' : 'left', clickCount: type === 'mouseMoved' ? 0 : 1, ...more}); },
    async click(x, y) { await p.mouse('mouseMoved', x, y); await p.mouse('mousePressed', x, y); await p.mouse('mouseReleased', x, y); await wait(40); },
    async drag(x, y, x2, y2) { await p.mouse('mouseMoved', x, y); await p.mouse('mousePressed', x, y); for (let i = 1; i <= 8; i++) { await p.mouse('mouseMoved', x + (x2 - x) * i / 8, y + (y2 - y) * i / 8, {buttons: 1, button: 'left'}); await wait(12); } await p.mouse('mouseReleased', x2, y2); await wait(60); },
    async touch(type, points) { await cmd('Input.dispatchTouchEvent', {type, touchPoints: points.map(([x, y, id], i) => ({x, y, id: id ?? i}))}); await wait(14); },
    /** Fingers going from places to other places in even steps. */
    async fingers(from, to, steps = 10, end = 'touchEnd') { await p.touch('touchStart', from.slice(0, 1)); if (from.length > 1) await p.touch('touchStart', from); for (let i = 1; i <= steps; i++) await p.touch('touchMove', from.map((a, k) => a.map((v, j) => v + (to[k][j] - v) * i / steps))); if (end) await p.touch(end, []); await wait(60); },
    async tap(x, y) { await p.touch('touchStart', [[x, y]]); await p.touch('touchEnd', []); await wait(60); },
    /** What a click or tap is told to have hit. null = nothing there; undefined = no pick was reported. */
    async hit(x, y, how = 'click') { await p.js('T.heard.length=0'); await p[how](x, y); const l = (await p.js('T.heard')).filter(([n]) => n === 'pick'); assert.ok(l.length < 2, `one ${how} reported ${l.length} picks`); return l.length ? l[0][1] : undefined; },
    camera: () => p.js('T.view.camera()'),
    async close() { const e = await p.js('T.errors').catch(() => []); await send('Target.closeTarget', {targetId}).catch(() => {}); assert.deepEqual(e, [], 'errors in the page'); },
  };
  await p.screen(w, h, dpr, touch); await cmd('Page.navigate', {url: `${base}/${page}.html`}); const end = Date.now() + 15000; while (!(await p.js('!!window.T?.ready').catch(() => false))) { assert.ok(Date.now() < end, 'the page did not load'); await wait(40); }
  return p;
}
const BOX = [37, 23, 800, 600];   // not in the corner of the page, so that a mix-up of page and picture shows
async function viewport(o = {}, box = BOX) { need('view.mjs', 'gl.mjs', 'math.mjs'); const p = await open('view', o); await p.js(`T.start(${JSON.stringify(box)})`); assert.equal(await p.js('T.view.flat'), false, 'this must be the WebGL picture, not the flat stand-in'); assert.equal(await p.js(`T.view.canvas.isConnected&&T.view.canvas.getContext('webgl2') instanceof WebGL2RenderingContext`), true, 'the canvas on the page has no WebGL2'); return p; }
const compare = (p, on) => p.js(`T.view.show({other: ${on ? 'T.right' : 'null'}})`);

/** Every side of the mark: just inside hits it, just outside hits the board behind it. */
async function exactly(p, m, mark, board, how = 'click') {
  const X = Math.round(m.x), Y = Math.round(m.y), inn = 2, out = 2, spots = [[X, Y, mark], [Math.ceil(m.x0) + inn, Y, mark], [Math.floor(m.x1) - inn, Y, mark], [X, Math.ceil(m.y0) + inn, mark], [X, Math.floor(m.y1) - inn, mark], [Math.floor(m.x0) - out, Y, board], [Math.ceil(m.x1) + out, Y, board], [X, Math.floor(m.y0) - out, board], [X, Math.ceil(m.y1) + out, board]];
  for (const [x, y, id] of spots) { const h = await p.hit(x, y, how); assert.ok(h !== undefined, `${how} at ${x},${y}: no pick was reported`); assert.equal(h?.object ?? null, id, `${how} at ${x},${y}; the red square is seen from ${m.x0},${m.y0} to ${m.x1},${m.y1}`); }
}

// ---- Same landmark at every scale
for (const dpr of [1, 1.25, 2, 3]) test(`the landmark is drawn and hit at ${dpr}x`, async () => {
  const p = await viewport({dpr}); try {
    const want = expected(BOX), got = await p.mark(BOX); sameBox(got, want, dpr === 1 ? 1 : .8, `the red square at ${dpr}x`); await exactly(p, got, 'mark', 'board');
    const x = Math.round(want.x) + 7, y = Math.round(want.y) - 5, h = await p.hit(x, y), k = BOX[3] / 2 / Math.tan(FOV / 2 * Math.PI / 180) / AWAY, P = [(x - BOX[0] - BOX[2] / 2) / k, (BOX[1] + BOX[3] / 2 - y) / k, 0];
    P.forEach((v, i) => near(h.point[i], v, .5 / k, `place of the hit, axis ${i}`));
    const u = (P[0] - MARK.x0) / .2, v = (P[1] - MARK.y0) / .2, first = u >= v; assert.equal(h.face, first ? 0 : 1, 'which triangle'); (first ? [1 - u, u - v, v] : [1 - v, u, v - u]).forEach((b, i) => near(h.bary[i], b, .02, `weight ${i} of the triangle`));
    assert.equal(await p.hit(BOX[0] + 6, BOX[1] + 6), null, 'beside everything there is nothing to hit');
  } finally { await p.close(); }
});
for (const [when, late] of [['opened as soon as the page loads', 0], ['opened in a page that is already there', 1200]]) test(`2x has really twice the dots, not a stretched picture: ${when}`, async () => {
  need('view.mjs', 'gl.mjs'); const p = await open('view', {dpr: 2}); try { await wait(late); if (!late) await p.js('{const real=performance.now.bind(performance),born=real()-50;performance.now=()=>real()-born}');   /* a page 50 ms old, however slow this machine is */ await p.js(`T.start(${JSON.stringify(BOX)})`); await wait(1500);
    await p.mark(BOX); assert.deepEqual(await p.js('[T.view.canvas.width,T.view.canvas.height]'), [1600, 1200]);
    const img = await p.shot(), y = Math.round(expected(BOX).y * 2), e = Math.round(expected(BOX).x0 * 2); let soft = 0; const L = img.at(e - 12, y), R = img.at(e + 12, y); for (let x = e - 10; x <= e + 10; x++) { const c = img.at(x, y)[0]; if (c > L[0] + 20 && c < R[0] - 20) soft++; } assert.ok(R[0] - L[0] > 100, 'the edge is not where it belongs'); assert.ok(soft <= 1, `the edge of the square is ${soft} dots soft`);
  } finally { await p.close(); }
});
test('moving the window to a 2x screen sharpens the picture without being touched', async () => {
  // Two screens side by side, both without a window anyone sees. (Chrome's emulated scale changes the number but tells the page nothing, which would be unfair.)
  const p = await viewport({dpr: 1}); let id, was; try {
    await p.cmd('Emulation.clearDeviceMetricsOverride'); await wait(300); ({windowId: id, bounds: was} = await p.cmd('Browser.getWindowForTarget')); await p.mark(BOX); assert.deepEqual(await p.js('[devicePixelRatio,T.view.canvas.width]'), [1, 800]);
    await p.js(`T.told=0;matchMedia('(resolution: 1dppx)').addEventListener('change',()=>T.told++)`); await p.cmd('Browser.setWindowBounds', {windowId: id, bounds: {left: 1700, top: 50}}); p.dpr = 2; await wait(1500);
    assert.deepEqual(await p.js('[devicePixelRatio,T.told]'), [2, 1], 'the browser did not move to the 2x screen or did not tell the page'); const dots = await p.js('[T.view.canvas.width,T.view.canvas.height]'), got = await p.mark(BOX);
    sameBox(got, expected(BOX), 1, 'on the other screen'); await exactly(p, got, 'mark', 'board'); assert.deepEqual(dots, [1600, 1200], 'dots of the picture on the 2x screen, nothing touched');
  } finally { if (was) await p.cmd('Browser.setWindowBounds', {windowId: id, bounds: {left: was.left, top: was.top}}).catch(() => {}); await p.close(); }
});

// ---- Resizing
test('the landmark is hit after every resize, at 1x and 2x, and stays square', async () => {
  for (const dpr of [1, 2]) { const p = await viewport({dpr}); try {
    await p.mark(BOX); for (const box of [[10, 40, 960, 420], [60, 15, 500, 380], [0, 0, 1000, 800], [37, 23, 801, 599], BOX]) {
      await p.js(`T.place(${box})`); const got = await p.mark(box); sameBox(got, expected(box), 1, `${box} at ${dpr}x`); near(got.x1 - got.x0, got.y1 - got.y0, 1.1, 'width and height of the square'); await exactly(p, got, 'mark', 'board'); assert.deepEqual(await p.js('[T.view.canvas.width,T.view.canvas.height]'), [box[2] * dpr, box[3] * dpr], 'dots of the picture');
    }
  } finally { await p.close(); } }
});
test('a tall narrow picture keeps the landmark in sight, square and hittable', async () => {
  const p = await viewport({w: 390, h: 844, dpr: 2}, [15, 20, 360, 700]); try { const box = [15, 20, 360, 700], got = await p.mark(box); assert.ok(got, 'the landmark left the picture'); assert.ok(got.x0 > 15 && got.x1 < 375, `cut off: ${JSON.stringify(got)}`); near(got.x1 - got.x0, got.y1 - got.y0, 1.1, 'width and height of the square'); await exactly(p, got, 'mark', 'board'); } finally { await p.close(); }
});
test('a panel folded to nothing and opened again shows the landmark', async () => {
  const p = await viewport({dpr: 2}); try { await p.mark(BOX); await p.js(`document.getElementById('el').style.display='none'`); await wait(300); await p.js(`T.place(${BOX})`); let got = await p.mark(BOX); sameBox(got, expected(BOX), 1, 'after hiding'); await p.js(`T.place(37,23,0,0)`); await wait(300); await p.js(`T.place(${BOX})`); got = await p.mark(BOX); sameBox(got, expected(BOX), 1, 'after no size'); await exactly(p, got, 'mark', 'board'); } finally { await p.close(); }
});
test('a scrolled page and a turned view do not shift the hits', async () => {
  const p = await viewport({dpr: 2}); try {
    await p.js(`document.body.style.height='2400px';scrollTo(0,17)`); assert.equal(await p.js('scrollY'), 17); const seen = [BOX[0], BOX[1] - 17, BOX[2], BOX[3]]; let got = await p.mark([37, 6, 800, 600]); sameBox(got, expected(seen), 1, 'scrolled by 17'); await exactly(p, got, 'mark', 'board');
    await p.js('T.view.orbit(.5,.3)'); got = await p.mark([37, 6, 800, 600]); assert.equal((await p.hit(Math.round(got.x), Math.round(got.y)))?.object, 'mark', 'after turning'); const c = await p.camera(), [X, Y] = seenBy(c, [.6, .4, 0], seen); assert.ok(Math.hypot(...minus(c.eye, [0, 0, AWAY])) > 1, 'the view did not turn'); near(got.x, X, 1.5, 'across, after turning'); near(got.y, Y, 1.5, 'down, after turning');
  } finally { await p.close(); }
});
test('the keyboard picks the middle of the picture, and of the left half in a comparison', async () => {
  const p = await viewport({}); try {
    await p.mark(BOX); const enter = async (x, y) => { await p.js(`T.view.setCamera({eye:[${x},${y},4],target:[${x},${y},0],up:[0,1,0],fov:40});T.view.canvas.focus();T.heard.length=0`); await wait(400); for (const type of ['keyDown', 'keyUp']) await p.cmd('Input.dispatchKeyEvent', {type, key: 'Enter', code: 'Enter', windowsVirtualKeyCode: 13}); await wait(60); return (await p.js('T.heard')).filter(([n]) => n === 'pick').map(([, d]) => d && d.object); };
    assert.deepEqual(await enter(.6, .4), ['mark']); assert.deepEqual(await enter(.6, .1), ['board']); assert.deepEqual(await enter(3, 0), [null]); await compare(p, true); assert.deepEqual(await enter(.6, .4), ['mark'], 'in a comparison'); assert.deepEqual(await enter(-.3, .4), ['board'], 'in a comparison, where only the right half has its mark');
  } finally { await p.close(); }
});

// ---- Split comparison
for (const dpr of [1, 2]) test(`split comparison at ${dpr}x: each half has its own landmark, also after resize`, async () => {
  const p = await viewport({dpr}); try {
    await p.mark(BOX); await compare(p, true);
    for (const [x, y, w, h] of [BOX, [20, 30, 960, 420]]) {
      await p.js(`T.place(${[x, y, w, h]})`); const L = [x, y, w / 2, h], R = [x + w / 2, y, w / 2, h], a = await p.mark(L), b = await p.mark(R); assert.ok(a && b, 'a half without its red square');
      if (w / 2 / h >= 1.1) { sameBox(a, expected(L), 1, 'left'); sameBox(b, expected(R, SHIFT), 1, 'right'); }
      // whatever lens a narrow half gets: one scale k (pixels for a metre), found from the left square, must explain all the rest
      const k = (a.x - x - w / 4) / .6, mid = x + w * 3 / 4, half = y + h / 2; assert.ok(k > 0, 'the left square stands on the wrong side'); sameBox(a, {x0: x + w / 4 + .5 * k, x1: x + w / 4 + .7 * k, y0: half - .5 * k, y1: half - .3 * k}, 1, 'left by its own scale'); sameBox(b, {x0: mid - .4 * k, x1: mid - .2 * k, y0: half - .5 * k, y1: half - .3 * k}, 1, 'right by the scale of the left');
      for (const [m, c, id] of [[a, x + w / 4, 'mark'], [b, mid, 'mark-then']]) { const X = Math.round(m.x) + 5, Y = Math.round(m.y) - 4, t = await p.hit(X, Y); assert.equal(t?.object, id); [(X - c) / k, (half - Y) / k, 0].forEach((v, i) => near(t.point[i], v, 1 / k, `place of the hit on ${id}, axis ${i}`)); }
      await exactly(p, a, 'mark', 'board'); await exactly(p, b, 'mark-then', 'board-then');
    }
    await p.js('T.view.orbit(.3,.1)'); const L = [20, 30, 480, 420], a = await p.mark(L), b = await p.mark([500, 30, 480, 420]); assert.equal((await p.hit(Math.round(a.x), Math.round(a.y)))?.object, 'mark'); assert.equal((await p.hit(Math.round(b.x), Math.round(b.y)))?.object, 'mark-then', 'both sides turn together');
    await compare(p, false); await p.js(`T.view.setCamera(T.camera);T.place(${BOX})`); const one = await p.mark(BOX); sameBox(one, expected(BOX), 1, 'one picture again'); await exactly(p, one, 'mark', 'board');
  } finally { await p.close(); }
});
for (const [name, half] of [['left', 0], ['right', 400]]) test(`dragging a thing in the ${name} half keeps it under the pointer`, async () => {
  const p = await viewport({}); try {
    const box = [BOX[0] + half, BOX[1], 400, 600], mid = [box[0] + 200, box[1] + 300], c = {eye: [0, 2.4, 3.2], target: [0, 0, 0], up: [0, 1, 0], fov: 40};
    await p.js(`T.right={parts:T.parts(0,'mark','board'),materials:T.materials};T.view.show({other:T.right})`); const flat = await p.mark(box); assert.ok(flat, 'no landmark in this half'); const focal = (flat.x - mid[0]) / .6 * AWAY;
    await p.js(`T.view.setCamera(${JSON.stringify(c)})`); const got = await p.mark(box); assert.ok(got, 'no landmark in this half'); await p.js(`T.view.select({object:'mark'});T.view.set({tool:'move',snap:false});T.heard.length=0`);   /* only now: one handle is red too */ await wait(100);
    const x = Math.round(got.x), y = Math.round(got.y), want = slide(c, focal, mid, [x, y], [x - 60, y + 40]); await p.drag(x, y, x - 60, y + 40); const e = (await p.js('T.heard')).filter(([n]) => n === 'edit').at(-1)?.[1]; assert.ok(e?.t && e.done && !e.cancelled, 'the drag moved nothing');
    want.forEach((v, i) => near(e.t[i], v, .02, `metres along axis ${i}, moved by ${e.t}, the pointer asks for ${want.map((n) => n.toFixed(4))}`));
  } finally { await p.close(); }
});

// ---- Fingers
for (const dpr of [2, 3]) test(`touch at ${dpr}x: tap, turn, pinch, shift, and the landmark is still hit`, async () => {
  const box = [10, 60, 370, 330], p = await viewport({w: 390, h: 844, dpr, touch: true}, box); try {
    const got = await p.mark(box); sameBox(got, expected(box), 1, 'on the phone'); await exactly(p, got, 'mark', 'board', 'tap'); const mid = [195, 225], c0 = await p.camera();
    const reset = async () => { await p.js('T.view.setCamera(T.camera)'); return p.mark(box); };
    await p.js('T.heard.length=0'); await p.fingers([[mid[0], mid[1]]], [[mid[0] + 60, mid[1] + 20]]); let c = await p.camera(); assert.ok(Math.hypot(...c.eye.map((v, i) => v - c0.eye[i])) > .2, 'one finger does not turn the view'); near(Math.hypot(...c.eye.map((v, i) => v - c.target[i])), AWAY, 1e-3, 'distance while turning'); c.target.forEach((v) => near(v, 0, 1e-6, 'turning moves what is looked at')); assert.ok(!(await p.js('T.heard')).some(([n]) => n === 'pick'), 'turning also picked something'); let m = await p.mark(box); assert.equal((await p.hit(Math.round(m.x), Math.round(m.y), 'tap'))?.object, 'mark', 'after turning');
    let was = await reset(); await p.js('T.heard.length=0'); await p.fingers([[mid[0] - 40, mid[1]], [mid[0] + 40, mid[1]]], [[mid[0] - 60, mid[1]], [mid[0] + 60, mid[1]]]); assert.ok(!(await p.js('T.heard')).some(([n]) => n === 'pick'), 'a pinch also picked something'); m = await p.mark(box); near((m.x1 - m.x0) / (was.x1 - was.x0), 1.5, .08, 'fingers 1.5 times as far apart: size of the square'); near(m.x - mid[0], (was.x - mid[0]) * 1.5, 2, 'place after the pinch'); await exactly(p, m, 'mark', 'board', 'tap');
    was = await reset(); await p.fingers([[mid[0] - 40, mid[1]], [mid[0] + 40, mid[1]]], [[mid[0] - 80, mid[1] + 30], [mid[0], mid[1] + 30]]); m = await p.mark(box); near(m.x - was.x, -40, 2, 'two fingers 40 to the left'); near(m.y - was.y, 30, 2, 'two fingers 30 down'); near(m.x1 - m.x0, was.x1 - was.x0, 1, 'shifting changed the size'); await exactly(p, m, 'mark', 'board', 'tap');
    assert.deepEqual(await p.js('[visualViewport.scale,scrollX,scrollY]'), [1, 0, 0], 'the page itself moved under the fingers');
  } finally { await p.close(); }
});
test('touch in a comparison: a tap hits in both halves, fingers in the right half move both', async () => {
  const box = [10, 60, 370, 330], L = [10, 60, 185, 330], R = [195, 60, 185, 330], p = await viewport({w: 390, h: 844, dpr: 2, touch: true}, box); try {
    await p.mark(box); await compare(p, true); const a = await p.mark(L), b = await p.mark(R); assert.ok(a && b, 'a half without its red square'); assert.equal((await p.hit(Math.round(a.x), Math.round(a.y), 'tap'))?.object, 'mark'); assert.equal((await p.hit(Math.round(b.x), Math.round(b.y), 'tap'))?.object, 'mark-then');
    await p.fingers([[262, 225], [312, 225]], [[267, 225], [307, 225]]); const a2 = await p.mark(L), b2 = await p.mark(R); for (const [n, o, t] of [['left', a, a2], ['right', b, b2]]) { assert.ok(t, `the ${n} square is gone`); near((t.y1 - t.y0) / (o.y1 - o.y0), .8, .06, `fingers .8 as far apart, ${n} half`); }
    assert.equal((await p.hit(Math.round(a2.x), Math.round(a2.y), 'tap'))?.object, 'mark'); assert.equal((await p.hit(Math.round(b2.x), Math.round(b2.y), 'tap'))?.object, 'mark-then');
  } finally { await p.close(); }
});
test('touch: lifting one of two fingers does not jump, a system interruption leaves nothing held', async () => {
  const box = [10, 60, 370, 330], p = await viewport({w: 390, h: 844, dpr: 2, touch: true}, box); try {
    await p.mark(box); await p.touch('touchStart', [[150, 200, 0]]); await p.touch('touchStart', [[150, 200, 0], [240, 200, 1]]); await p.touch('touchMove', [[140, 200, 0], [250, 200, 1]]); const c1 = await p.camera(); await p.touch('touchEnd', [[140, 200, 0]]); await p.touch('touchMove', [[141, 200, 0]]); const c2 = await p.camera(); assert.ok(Math.hypot(...c1.eye.map((v, i) => v - c2.eye[i])) < .06, `the view jumped: ${c1.eye} to ${c2.eye}`); await p.touch('touchEnd', []);
    await p.js('T.heard.length=0'); await p.fingers([[195, 225]], [[215, 225]], 4, 'touchCancel'); assert.ok(!(await p.js('T.heard')).some(([n]) => n === 'pick'), 'an interrupted touch picked something'); const c3 = await p.camera(); await p.fingers([[195, 225]], [[225, 225]]); const c4 = await p.camera(); near(Math.hypot(...c4.eye.map((v, i) => v - c4.target[i])), Math.hypot(...c3.eye.map((v, i) => v - c3.target[i])), 1e-3, 'one finger after an interruption must turn, not zoom'); assert.ok(Math.hypot(...c4.eye.map((v, i) => v - c3.eye[i])) > .05, 'one finger does nothing after an interruption');
  } finally { await p.close(); }
});

// ---- The same in the workspace, only with what a person can reach
async function desk(o) {
  need('ui.mjs', 'model.mjs', 'view.mjs', 'scene.css'); const p = await open('desk', o);
  // the shape of a plain box, taken from the document itself so that this test does not depend on its spelling
  await p.js(`(async()=>{const m=await import('/scene/model.mjs');for(const box of [{shape:'box',size:[1,1,1]},{shape:'box',width:1,height:1,depth:1},{shape:'box',w:1,h:1,d:1}]){try{T.box=box;m.buildMeshes(m.apply(m.emptyScene('x'),[{op:'add',type:'object',id:'o1',value:{name:'a',kind:'mesh',source:box}}]).scene,0);return}catch(e){T.why=e.message}}throw new Error('no plain box: '+T.why)})()`);
  await p.js('T.start()'); await wait(500);
  p.area = () => p.js(`(()=>{const b=document.querySelector('canvas.sc-canvas')?.getBoundingClientRect();return b&&[b.x,b.y,b.width,b.height]})()`);
  p.chosen = () => p.js(`[...document.querySelectorAll('.sc-row[data-type=object][aria-current=true]')].map(e=>e.textContent.trim())`);
  p.button = async (name, how = 'click') => { const at = await p.js(`(()=>{const e=[...document.querySelectorAll('.sc-root button')].find(e=>(e.getAttribute('aria-label')||e.textContent).trim().startsWith(${JSON.stringify(name)})&&e.checkVisibility());if(!e)return null;const b=e.getBoundingClientRect(),x=b.x+b.width/2,y=b.y+b.height/2,h=document.elementFromPoint(x,y);return e.contains(h)?[x,y,b.width,b.height]:'covered'})()`); assert.ok(Array.isArray(at), `the button "${name}" ${at ? 'is covered' : 'is not there'}`); await p[how](at[0], at[1]); await wait(250); return at; };
  /** Nothing chosen any more, so that an old choice cannot pass for a new one. */
  p.none = async () => { await p.js('T.ui.select(null)'); await wait(150); assert.deepEqual(await p.chosen(), [], 'nothing should be chosen now'); };
  /** Where the front of the landmark must be: its middle at x, .25 and .11 m in front of the plane, seen from 4 m. */
  p.front = (x, [l, t, w, h], k = h / 2 / Math.tan(20 * Math.PI / 180) / (4 - .11)) => ({x0: l + w / 2 + (x - .1) * k, x1: l + w / 2 + (x + .1) * k, y0: t + h / 2 - .35 * k, y1: t + h / 2 - .15 * k});
  return p;
}
test('workspace: a click on the landmark selects it at 1x, at 2x and after the window changed size', async () => {
  for (const dpr of [1, 2]) { const p = await desk({w: 1280, h: 800, dpr}); try { for (const [w, h] of [[1280, 800], [1000, 640], [1280, 800]]) { await p.screen(w, h, dpr); await wait(300); const box = await p.area(); assert.ok(box, 'no picture in the workspace'); const m = await p.mark(box); assert.ok(m, `the landmark is not in the picture at ${w}x${h}`); /* a narrow picture may open its lens: then its own scale must explain place and size */ const wide = box[2] / box[3] >= 1.1, k = wide ? undefined : (m.x - box[0] - box[2] / 2) / .3; sameBox(m, p.front(.3, box, k), 1.5, `the landmark at ${w}x${h}, ${dpr}x`); await p.none(); await p.click(Math.round(m.x), Math.ceil(m.y1) + 3); await wait(150); assert.deepEqual(await p.chosen(), ['Board'], 'a click 3 pixels below the landmark'); await p.none(); await p.click(Math.round(m.x), Math.round(m.y)); await wait(150); assert.deepEqual(await p.chosen(), ['Landmark'], `chosen in the list at ${w}x${h}, ${dpr}x`); } } finally { await p.close(); } }
});
test('workspace: Compare is one button and shows the landmark at two times', async () => {
  const p = await desk({w: 1280, h: 800, dpr: 2}); try {
    const box = await p.area(), before_ = await p.mark(box); await p.button('Compare'); const [x, y, w, h] = await p.area(), a = await p.mark([x, y, w / 2, h]), b = await p.mark([x + w / 2, y, w / 2, h]); assert.ok(a && b, 'the two halves do not both show the landmark'); const k = (a.x - x - w / 4) / .3; assert.ok(k > 0, 'at 0 s it stands right of the middle'); near(b.x - x - w * 3 / 4, -.6 * k, 2, 'at the other time it stands .6 m left of the middle'); for (const m of [a, b]) { near(m.y, y + h / 2 - .25 * k, 2, 'height'); near(m.x1 - m.x0, .2 * k, 2, 'width'); }
    await p.none(); await p.click(Math.round(b.x), Math.round(b.y)); await wait(150); assert.deepEqual(await p.chosen(), ['Landmark'], 'a click in the right half'); await p.button('Compare'); await p.none(); const again = await p.mark(box); near(again.x, before_.x, 1, 'one picture again');
  } finally { await p.close(); }
});
test('workspace on a phone: tap, one finger, pinch and Compare work', async () => {
  const p = await desk({w: 390, h: 844, dpr: 3, touch: true}); try {
    const box = await p.area(); let m = await p.mark(box); assert.ok(m, 'the landmark is not in the picture'); await p.tap(Math.round(m.x), Math.round(m.y)); await wait(150); assert.deepEqual(await p.chosen(), ['Landmark'], 'chosen by a tap');
    await p.none(); await p.tap(Math.round(m.x), Math.ceil(m.y1) + 4); await wait(150); assert.deepEqual(await p.chosen(), ['Board'], 'chosen by a tap just below'); await p.none(); m = await p.mark(box); const mid = [box[0] + box[2] / 2, box[1] + box[3] / 2].map(Math.round); await p.fingers([[mid[0] - 40, mid[1]], [mid[0] + 40, mid[1]]], [[mid[0] - 28, mid[1]], [mid[0] + 28, mid[1]]]); const s = await p.mark(box); near((s.x1 - s.x0) / (m.x1 - m.x0), .7, .06, 'pinch in the workspace');
    await p.fingers([mid], [[mid[0] - 110, mid[1]]]); const t = await p.mark(box); assert.ok(t && (t.x1 - t.x0) / (t.y1 - t.y0) < .85, `one finger does not turn the view: ${JSON.stringify([s, t])}`);
    if (await p.js(`!![...document.querySelectorAll('.sc-root button')].find(e=>(e.getAttribute('aria-label')||'').startsWith('More about time')&&e.checkVisibility())`)) await p.button('More about time', 'tap'); const at = await p.button('Compare', 'tap'); assert.ok(at[2] >= 44 && at[3] >= 44, `the button for a finger is ${at[2]} x ${at[3]}`); assert.equal(await p.js(`!document.querySelector('.sc-divide')?.hidden`), true, 'no second picture'); const [x, y, w, h] = await p.area(), l = await p.mark([x, y, w / 2, h]), r = await p.mark([x + w / 2, y, w / 2, h]); assert.ok(l && r, `the two halves do not both show the landmark: ${JSON.stringify([l, r])}`); await p.none(); await p.tap(Math.round(r.x), Math.round(r.y)); await wait(150); assert.deepEqual(await p.chosen(), ['Landmark'], 'a tap in the right half');
  } finally { await p.close(); }
});

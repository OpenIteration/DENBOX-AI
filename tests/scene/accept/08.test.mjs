// Layers of the picture: solid things, clear things, light effects, the selection outline and the handles always lie over each other in the same
// order, and clear sheets that overlap show no rim on a light or a dark ground.
// Run: node --test tests/scene/accept/08.test.mjs
// Expected colours come from the "over" formula in linear light (linear inside, sRGB at the edges, premultiplied when blending), worked out here
// in Node. Pixels are read from the canvas through a 2D canvas, or from a screenshot of the page; the engine's own read-back is not trusted for the proof.
import { test, before, after } from 'node:test'; import assert from 'node:assert/strict';
import { spawn } from 'node:child_process'; import { createServer } from 'node:http'; import { mkdtemp, readFile, rm, access } from 'node:fs/promises'; import { tmpdir } from 'node:os'; import { join, resolve, normalize } from 'node:path';

const ROOT = resolve(import.meta.dirname, '../../..'), NEEDED = ['math', 'gl', 'post', 'model', 'view'];
const CHROME = process.env.CHROME || '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome';

// ---- The page. Things are described as plain data, so that every shape and matrix is this test's own.
const HTML = '<!doctype html><html lang=en><meta charset=utf-8><title>08</title><link rel=stylesheet href="/scene/scene.css"><style>html,body{margin:0;background:#fff}#c{display:block;position:absolute;left:0;top:0}#v{position:absolute;left:0;top:0;width:600px;height:400px;display:none}</style><canvas id=c width=300 height=300></canvas><div id=v class="sc-view"></div><script type=module src="/page.mjs"></script></html>';
const PAGE = `
const out = globalThis.out = { ready: false, error: '' };
try {
  const { createRenderer } = await import('/scene/gl.mjs'), { createPost } = await import('/scene/post.mjs');
  const canvas = document.getElementById('c'), R = createRenderer(canvas, { post: createPost }); if (!R) throw new Error('createRenderer gave nothing: no WebGL2 here');
  const quad = (w, h) => ({ pos: new Float32Array([-w/2,-h/2,0, w/2,-h/2,0, w/2,h/2,0, -w/2,h/2,0]), nor: new Float32Array([0,0,1,0,0,1,0,0,1,0,0,1]), uv: new Float32Array([0,0,1,0,1,1,0,1]), idx: new Uint32Array([0,1,2,0,2,3]), groups: [] });
  const cube = (w, open) => { const p = [], n = [], u = [], x = [], h = w / 2; for (const [N, U, V] of [[[0,0,1],[1,0,0],[0,1,0]],[[0,0,-1],[-1,0,0],[0,1,0]],[[1,0,0],[0,0,-1],[0,1,0]],[[-1,0,0],[0,0,1],[0,1,0]],[[0,1,0],[1,0,0],[0,0,-1]],[[0,-1,0],[1,0,0],[0,0,1]]].slice(0, open ? 4 : 6)) { const b = p.length / 3; for (const [s, t] of [[-1,-1],[1,-1],[1,1],[-1,1]]) { for (let k = 0; k < 3; k++) p.push((N[k] + U[k] * s + V[k] * t) * h); n.push(...N); u.push((s + 1) / 2, (t + 1) / 2); } x.push(b, b+1, b+2, b, b+2, b+3); } return { pos: new Float32Array(p), nor: new Float32Array(n), uv: new Float32Array(u), idx: new Uint32Array(x), groups: [] }; };
  const place = ([x, y, z] = [0,0,0], [rx, ry, rz] = [0,0,0]) => { const d = Math.PI / 180, [a, b, c] = [rx*d, ry*d, rz*d], A = Math.cos(a), B = Math.sin(a), C = Math.cos(b), D = Math.sin(b), E = Math.cos(c), F = Math.sin(c); // Rz * Ry * Rx, column by column
    return [E*C, F*C, -D, 0, E*D*B - F*A, F*D*B + E*A, C*B, 0, E*D*A + F*B, F*D*A - E*B, C*A, 0, x, y, z, 1]; };
  const b64 = (a) => { let s = ''; for (let i = 0; i < a.length; i += 32768) s += String.fromCharCode(...a.subarray(i, i + 32768)); return btoa(s); };
  const read = (c) => { const k = document.createElement('canvas'); k.width = c.width; k.height = c.height; const g = k.getContext('2d', { willReadFrequently: true }); g.drawImage(c, 0, 0); return { w: k.width, h: k.height, data: b64(new Uint8Array(g.getImageData(0, 0, k.width, k.height).data.buffer)) }; };
  const setup = (s) => { R.resize(s.w || 300, s.h || 300, 1); const tex = {}; for (const [k, t] of Object.entries(s.textures || {})) tex[k] = { width: t.width, height: t.height, data: new Uint8Array(t.data) };
    R.setScene(s.items.map((i) => ({ id: i.id, mat: i.mat, mesh: i.cube ? cube(i.cube, i.open) : quad(...i.quad), matrix: place(i.t, i.r) })), s.mats, tex, s.env || { intensity: 0, lights: [] }); };
  out.draw = (s) => { setup(s); if (R.render(s.camera, s.options) === false) throw new Error('render() drew nothing'); return read(canvas); };
  out.info = () => R.capabilities();
  // The app's own viewport over the real canvas, so that its handles are tested too
  out.view = async () => {
    const [{ createViewport }, model] = await Promise.all([import('/scene/view.mjs'), import('/scene/model.mjs')]); canvas.style.display = 'none'; const el = document.getElementById('v'); el.style.display = 'block';
    const doc = model.lamp(), b = model.meshBuilder().build(doc, 2), v = createViewport(el, doc, {}); out.v = v;
    v.show({ parts: b.items, materials: b.materials, textures: {}, env: { lights: b.lights, intensity: .75 }, scene: doc, time: 2 }); out.ids = b.items.map((x) => x.id); out.clear = b.items.filter((x) => (b.materials[x.mat]?.alpha ?? 1) < 1).map((x) => x.id); await out.rest(); return { flat: v.flat, ids: out.ids, clear: out.clear }; };
  out.rest = () => new Promise((f) => setTimeout(() => requestAnimationFrame(() => requestAnimationFrame(f)), 450));
  out.raw = (c) => { const g = c && new Uint8Array(c.data.buffer, c.data.byteOffset, c.data.byteLength); return g && { w: c.width, h: c.height, data: b64(g) }; };
  out.ready = true;
} catch (e) { out.error = String(e && e.stack || e); }`;

let home, server, chrome, sock, js, shoot, broken = ''; const said = [];
before(async () => {
  const gone = []; for (const n of NEEDED) await access(join(ROOT, 'scene', n + '.mjs')).catch(() => gone.push(`scene/${n}.mjs`)); if (gone.length) { broken = 'Not built yet: ' + gone.join(', '); return; }
  try {
    server = createServer(async (q, a) => { const p = normalize(decodeURIComponent(new URL(q.url, 'http://x').pathname)), send = (type, body) => { a.writeHead(200, { 'content-type': type, 'cache-control': 'no-store' }); a.end(body); };
      if (p === '/') return send('text/html', HTML); if (p === '/page.mjs') return send('text/javascript', PAGE);
      if (/^\/scene\/[\w-]+\.(mjs|css)$/.test(p)) { try { return send(p.endsWith('css') ? 'text/css' : 'text/javascript', await readFile(join(ROOT, p))); } catch { /* 404 below */ } } a.writeHead(404); a.end(); });
    await new Promise((f) => server.listen(0, '127.0.0.1', f));
    home = await mkdtemp(join(tmpdir(), 'denbox-accept08-'));
    chrome = spawn(CHROME, ['--headless=new', '--use-mock-keychain', '--password-store=basic', `--user-data-dir=${home}`, '--remote-debugging-port=0', '--no-first-run', '--no-default-browser-check', '--disable-background-networking', '--disable-sync', '--disable-extensions', '--disk-cache-size=1', '--force-color-profile=srgb', '--force-device-scale-factor=1', '--window-size=900,700', 'about:blank'], { stdio: ['ignore', 'ignore', 'pipe'] });
    const ws = await new Promise((ok, no) => { let t = ''; const late = setTimeout(() => no(new Error('Chrome did not start: ' + t)), 30000); chrome.on('error', no); chrome.once('exit', () => no(new Error('Chrome ended: ' + t))); chrome.stderr.on('data', (d) => { t += d; const m = /ws:\/\/\S+/.exec(t); if (m) { clearTimeout(late); ok(m[0]); } }); });
    const tab = (await (await fetch(`http://${new URL(ws).host}/json/list`)).json()).find((x) => x.type === 'page'); sock = new WebSocket(tab.webSocketDebuggerUrl); await new Promise((f, g) => { sock.onopen = f; sock.onerror = g; });
    let id = 0; const wait = new Map(); sock.onmessage = (e) => { const m = JSON.parse(e.data); if (m.id) { wait.get(m.id)?.(m); wait.delete(m.id); } else if (m.method === 'Runtime.exceptionThrown') said.push(m.params.exceptionDetails.exception?.description || m.params.exceptionDetails.text); };
    const send = (method, params = {}) => new Promise((f) => { wait.set(++id, f); sock.send(JSON.stringify({ id, method, params })); });
    js = async (code) => { const m = await send('Runtime.evaluate', { expression: code, awaitPromise: true, returnByValue: true }), x = m.result?.exceptionDetails; if (m.error || x) throw new Error([m.error?.message || x.exception?.description || x.text, ...said].join('\n')); return m.result.result.value; };
    // A screenshot of the page as a person sees it, decoded by the browser itself
    shoot = async (w, h) => { const m = await send('Page.captureScreenshot', { format: 'png', clip: { x: 0, y: 0, width: w, height: h, scale: 1 } }); if (!m.result?.data) throw new Error('no screenshot'); return picture(await js(`(async()=>{const i=new Image();i.src='data:image/png;base64,${m.result.data}';await i.decode();const k=document.createElement('canvas');k.width=i.width;k.height=i.height;const g=k.getContext('2d');g.drawImage(i,0,0);const d=new Uint8Array(g.getImageData(0,0,k.width,k.height).data.buffer);let s='';for(let j=0;j<d.length;j+=32768)s+=String.fromCharCode(...d.subarray(j,j+32768));return{w:k.width,h:k.height,data:btoa(s)};})()`)); };
    await send('Runtime.enable'); await send('Page.enable'); await send('Page.navigate', { url: `http://127.0.0.1:${server.address().port}/` });
    const end = Date.now() + 40000; for (;;) { const s = await js('globalThis.out ? {ready: out.ready, error: out.error} : null').catch(() => null); if (s?.ready) break; if (s?.error) throw new Error('The engine did not load: ' + s.error); if (Date.now() > end) throw new Error('The page did not start: ' + said.join('\n')); await new Promise((f) => setTimeout(f, 60)); }
  } catch (e) { broken = e.message || String(e); }
}, { timeout: 90000 });
// The folder of the browser goes when the browser has gone
after(async () => { try { sock?.close(); } catch { /* already closed */ } if (chrome && chrome.exitCode === null && chrome.signalCode === null) { const end = new Promise((f) => chrome.once('exit', f)); chrome.kill('SIGTERM'); const late = setTimeout(() => chrome.kill('SIGKILL'), 4000); await end; clearTimeout(late); } server?.closeAllConnections(); server?.close(); if (home?.includes('denbox-accept08-')) await rm(home, { recursive: true, force: true, maxRetries: 5, retryDelay: 200 }).catch(() => {}); });
/** Each check fails, never skips, when the engine or the browser is not there. */
const check = (name, f) => test(name, { timeout: 60000 }, async (t) => { if (broken) assert.fail(broken); await f(t); });

// ---- Mathematics, in linear light
const lin = (x) => x <= .04045 ? x / 12.92 : ((x + .055) / 1.055) ** 2.4, enc = (x) => 255 * (x <= .0031308 ? 12.92 * x : 1.055 * x ** (1 / 2.4) - .055);
/** Layers of [r, g, b, alpha] (sRGB, straight alpha), from the farthest to the nearest, over an opaque ground: sRGB steps 0..255. */
const stack = (ground, ...layers) => layers.reduce((c, l) => c.map((x, k) => x * (1 - l[3]) + lin(l[k]) * l[3]), ground.slice(0, 3).map(lin)).map(enc);
const picture = (r) => ({ w: r.w, h: r.h, d: Buffer.from(r.data, 'base64') }), draw = async (s) => picture(await js(`out.draw(${JSON.stringify(s)})`));
const at = (p, x, y) => [...p.d.subarray((y * p.w + x) * 4, (y * p.w + x) * 4 + 4)], off = (a, b) => Math.max(...[0, 1, 2].map((k) => Math.abs(a[k] - b[k]))), say = (c) => '(' + [...c].map((x) => +(+x).toFixed(1)).join(', ') + ')';
const is = (got, want, slack, why) => assert.ok(off(got, want) <= slack, `${why}: the picture shows ${say(got.slice(0, 3))}, the formula gives ${say(want)}`);
const SIZE = 300, FRONT = { eye: [0, 0, 4], target: [0, 0, 0], up: [0, 1, 0], fov: 40 }, HALF = Math.tan(20 * Math.PI / 180);
/** Where a point of the world falls, for any camera: [x, y] in dots. */
const spot = (cam, p) => { const sub = (a, b) => a.map((x, i) => x - b[i]), dot = (a, b) => a.reduce((s, x, i) => s + x * b[i], 0), cross = (a, b) => [a[1]*b[2]-a[2]*b[1], a[2]*b[0]-a[0]*b[2], a[0]*b[1]-a[1]*b[0]], unit = (a) => a.map((x) => x / Math.hypot(...a)); const f = unit(sub(cam.target, cam.eye)), r = unit(cross(f, cam.up)), u = cross(r, f), d = sub(p, cam.eye), z = dot(d, f) * Math.tan(cam.fov * Math.PI / 360); return [(1 + dot(d, r) / z) * SIZE / 2, (1 - dot(d, u) / z) * SIZE / 2].map(Math.floor); };
/** Dots per metre at the distance of the origin, seen from FRONT. */
const K = SIZE / 2 / (4 * HALF);
const A = [1, .2, .1, .5], B = [.1, .3, 1, .5], C = [.2, .9, .3, .35], WHITE = [1, 1, 1, 1], DARK = [.05, .05, .05, 1], GROUNDS = { white: WHITE, dark: DARK, black: [0, 0, 0, 1], grey: [.5, .5, .5, 1], orange: [.95, .55, .1, 1] };
const mat = (c, more) => ({ color: c.slice(0, 3), alpha: c[3] ?? 1, rough: 1, metal: 0, ior: 1, ...more });
// 'plain' shows the colour of the material without lamps, so that the numbers are known; the checks marked "lit" use the mode 'solid'.
const PLAIN = { mode: 'plain', aa: 'off', dither: false, tone: false, background: WHITE }, LIT = { mode: 'solid', aa: 'msaa', dither: false, background: WHITE };
const quad = (id, m, w, h, t, r) => ({ id, mat: m, quad: [w, h], t, r });
const PAIR = { items: [quad('a', 'a', 1.4, 1.4, [-.3, 0, 0]), quad('b', 'b', 1.4, 1.4, [.3, 0, .3])], mats: { a: mat(A), b: mat(B) }, camera: FRONT };

// ---- Transparency
check('overlapping clear sheets are "over" in linear light on light, dark and coloured grounds, whatever order they are listed in', async () => {
  for (const [name, ground] of Object.entries(GROUNDS)) for (const flip of [false, true]) {
    const p = await draw({ ...PAIR, items: flip ? [...PAIR.items].reverse() : PAIR.items, options: { ...PLAIN, background: ground } }), w = `${name} ground${flip ? ', listed the other way' : ''}`;
    is(at(p, 5, 5), stack(ground), 1, w + ', ground'); is(at(p, 60, 150), stack(ground, A), 1, w + ', far sheet alone'); is(at(p, 240, 150), stack(ground, B), 1, w + ', near sheet alone'); is(at(p, 150, 150), stack(ground, A, B), 1, w + ', overlap'); assert.equal(at(p, 150, 150)[3], 255, w + ': a hole in the picture');
  }
});
check('the order turns round when the camera goes to the other side', async () => {
  const s = { ...PAIR, mats: { a: mat(A, { double: true }), b: mat(B, { double: true }) } }; for (const [n, g] of [['white', WHITE], ['dark', DARK]]) { const p = await draw({ ...s, camera: { ...FRONT, eye: [0, 0, -4] }, options: { ...PLAIN, background: g } }); is(at(p, 150, 150), stack(g, B, A), 1, 'from behind on ' + n); }
});
check('three clear sheets and full, empty and nearly full opacity', async () => {
  const s = (a) => ({ items: [quad('c', 'c', 1, 1, [0, 0, .5]), quad('a', 'a', 1, 1, [0, 0, -.5]), quad('b', 'b', 1, 1, [0, 0, 0])], mats: { a: mat([...A.slice(0, 3), a[0]]), b: mat([...B.slice(0, 3), a[1]]), c: mat([...C.slice(0, 3), a[2]]) }, camera: FRONT });
  for (const a of [[.5, .5, .35], [0, .5, .35], [.5, 1, .35], [.5, .5, 0], [.99, .01, .5], [1, 1, 1]]) for (const g of [WHITE, DARK]) is(at(await draw({ ...s(a), options: { ...PLAIN, background: g } }), 150, 150), stack(g, [...A.slice(0, 3), a[0]], [...B.slice(0, 3), a[1]], [...C.slice(0, 3), a[2]]), 1, `opacities ${a} on ${g[0] ? 'ground ' + g[0] : 'black'}`);
});
check('opaque and clear things together: in front hides, behind shines through, and clear things do not hide each other', async () => {
  const solid = [.2, .7, .3, 1], s = (z) => ({ items: [quad('b', 'b', 1.4, 1.4, [0, 0, .2]), quad('s', 's', .8, .8, [0, 0, z]), quad('a', 'a', 1.4, 1.4, [0, 0, -.2])], mats: { a: mat(A), b: mat(B), s: mat(solid) }, camera: FRONT });
  for (const g of [WHITE, DARK]) for (const [z, want] of [[.6, stack(g, solid)], [0, stack(g, solid, B)], [-.6, stack(g, solid, A, B)]]) { const p = await draw({ ...s(z), options: { ...PLAIN, background: g } }); is(at(p, 150, 150), want, 1, `solid thing at depth ${z}`); is(at(p, 90, 90), stack(g, A, B), 1, 'beside it'); }
  // a solid wall that cuts through a clear sheet: the depth decides dot by dot
  const cut = await draw({ items: [quad('b', 'b', 1.6, 1, [0, 0, 0]), quad('s', 's', 1.6, 1, [0, 0, 0], [0, 40, 0])], mats: { b: mat(B), s: mat(solid) }, camera: FRONT, options: PLAIN }), l = at(cut, 115, 150), r = at(cut, 185, 150), both = [stack(WHITE, solid), stack(WHITE, solid, B)];
  is(l, both[0], 1, 'left, where the wall comes forward'); is(r, both[1], 1, 'right, where it goes back');
});
check('a clear pane in front of a long clear floor is mixed after the floor, though its middle is farther away', async () => {
  const cam = { eye: [0, 1.5, 3], target: [0, .3, 0], up: [0, 1, 0], fov: 40 }, floor = [1, .2, .1, .6], pane = [.1, .3, 1, .6]; // from the eye through the middle of the pane (0, .5, -1) the floor is met behind it, at z = -3
  const s = { items: [quad('floor', 'f', 4, 12, [0, 0, 0], [-90, 0, 0]), quad('pane', 'p', 1, 1, [0, .5, -1])], mats: { f: mat(floor), p: mat(pane) }, camera: cam }, [x, y] = spot(cam, [0, .5, -1]), wrong = [];
  for (const [n, g] of [['white', WHITE], ['dark', DARK]]) { const c = at(await draw({ ...s, options: { ...PLAIN, background: g } }), x, y), right = stack(g, floor, pane), other = stack(g, pane, floor); if (off(c, right) > 1) wrong.push(`${n} ground: ${say(c.slice(0, 3))}, should be ${say(right)}${off(c, other) <= 1 ? '; this is exactly the wrong order, floor over pane ' + say(other) : ''}`); }
  assert.deepEqual(wrong, []);
});
check('a clear sleeve (four sides, open above and below) that is visible from both sides shows its far and its near side', async () => { for (const g of [WHITE, DARK]) { const p = await draw({ items: [{ id: 'x', mat: 'x', cube: 1, open: true }], mats: { x: mat(B, { double: true }) }, camera: FRONT, options: { ...PLAIN, background: g } }); is(at(p, 150, 150), stack(g, B, B), 1, 'two sides'); } });
check('in the ordinary lit picture too the near sheet lies over the far one, with the right strength', async (t) => {
  // Each sheet alone on black gives its own light P. The pair on a ground g must then be Pb + (1 - b)(Pa + (1 - a) g). Uses only mode 'solid', no shadows and no lamps, so that the sheets cannot change each other.
  const o = { ...LIT, aa: 'off', shadows: false, occlusion: false, effects: false }, env = { intensity: .7, lights: [] }, flat = { ior: 1, rough: 1 }, mats = { a: mat(A, flat), b: mat(B, flat) }, seen = async (items, g) => at(await draw({ items, mats, camera: FRONT, env, options: { ...o, background: g } }), 150, 150), L = (c) => [0, 1, 2].map((k) => lin(c[k] / 255));
  const [a, b] = PAIR.items, Pa = L(await seen([a], GROUNDS.black)), Pb = L(await seen([b], GROUNDS.black)); assert.ok(Math.max(...Pa) > .02 && Math.max(...Pb) > .02, 'the sheets are not lit');
  for (const [n, g] of Object.entries(GROUNDS)) { const G = g.slice(0, 3).map(lin), over = (P, q, Q, r) => [0, 1, 2].map((k) => Math.min(255, enc(Q[k] + (1 - r) * (P[k] + (1 - q) * G[k])))), right = over(Pa, A[3], Pb, B[3]), wrong = over(Pb, B[3], Pa, A[3]); assert.ok(off(right, wrong) > 12, 'this check could not tell the orders apart'); for (const items of [[a, b], [b, a]]) is(await seen(items, g), right, 3, `${n} ground, listed ${items.map((x) => x.id)} (wrong order would give ${say(wrong)})`); }
});
check('a closed clear body leaves no hole and shows what is behind it, solid and clear, and is itself seen through a sheet in front', async (t) => {
  const mats = { x: mat([1, 1, 1, .2], { ior: 1.5, rough: .05 }), red: mat([.9, .1, .1, 1]), green: mat([.1, .8, .1, 1]), veil: mat([.1, .8, .1, .6]) }, body = { id: 'x', mat: 'x', cube: .8 }, env = { intensity: .6, lights: [] }, see = async (...more) => at(await draw({ items: [body, ...more], mats, camera: FRONT, env, options: { ...LIT, background: [.5, .5, .5, 1] } }), 150, 150);
  const [none, red, green, veil, front] = [await see(), await see(quad('q', 'red', 2, 2, [0, 0, -1])), await see(quad('q', 'green', 2, 2, [0, 0, -1])), await see(quad('q', 'veil', 2, 2, [0, 0, -1])), await see(quad('q', 'veil', 2, 2, [0, 0, 1]))], tint = (c) => c[1] - c[0]; t.diagnostic(`alone ${say(none)}, red behind ${say(red)}, green behind ${say(green)}, clear green behind ${say(veil)}, clear green in front ${say(front)}`);
  for (const c of [none, red, green, veil, front]) assert.equal(c[3], 255, 'a hole in the picture: ' + say(c)); assert.ok(tint(red) < -30 && tint(green) > 30, 'solid things behind do not show through'); assert.ok(tint(veil) > tint(none) + 15, 'a clear sheet behind does not show through'); assert.ok(tint(front) > tint(none) + 15, 'a clear sheet in front does not colour it');
});
check('the same scene twice gives the same dots', async () => { const s = { ...PAIR, items: [PAIR.items[0], { ...PAIR.items[1], t: [.3, 0, 0] }], options: { ...LIT, background: DARK }, env: { intensity: 1, lights: [] } }, a = await draw(s), b = await draw(s); assert.ok(a.d.equals(b.d), 'sheets at the same depth flicker'); });

// ---- Halos
const TILT = [0, 0, 17];
check('edges of a clear sheet have no halo: every dot is a mix of its two neighbours', async (t) => {
  for (const aa of ['off', 'msaa', 'supersample']) for (const [name, g] of Object.entries(GROUNDS)) for (const c of [A, [1, 1, 1, .5], [0, 0, 0, .5], [1, 1, 1, .08]]) {
    const p = await draw({ items: [quad('a', 'a', 1.4, 1.4, [0, 0, 0], TILT)], mats: { a: mat(c) }, camera: FRONT, options: { ...PLAIN, aa, background: g } }), lo = stack(g), hi = stack(g, c), L = lo.map((x) => lin(x / 255)), H = hi.map((x) => lin(x / 255)); let mixed = 0, sum = 0, worst = 0, where = '';
    const most = [0, 1, 2].reduce((b, k) => Math.abs(hi[k] - lo[k]) > Math.abs(hi[b] - lo[b]) ? k : b, 0);
    for (let y = 0; y < p.h; y++) for (let x = 0; x < p.w; x++) { const q = at(p, x, y); let k = Math.abs(H[most] - L[most]) < 1e-6 ? 0 : (lin(q[most] / 255) - L[most]) / (H[most] - L[most]); k = Math.min(1, Math.max(0, k)); const want = [0, 1, 2].map((i) => enc(L[i] + (H[i] - L[i]) * k)), e = off(q, want); sum += off(q, hi) <= 1 ? 1 : off(q, lo) <= 1 ? 0 : k; /* whole dots count as whole, or rounding to 8 bits would add up over the sheet */ if (k > .1 && k < .9) mixed++; if (e > worst) { worst = e; where = `dot ${x},${y}: ${say(q)} between ${say(lo)} and ${say(hi)}`; } }
    assert.ok(worst <= 2, `halo of ${worst.toFixed(1)} steps, ${aa}, ${name} ground, ${where}`); if (Math.max(...[0, 1, 2].map((i) => Math.abs(hi[i] - lo[i]))) > 30) { assert.ok(aa === 'off' ? mixed === 0 : mixed > 100, `${aa}: ${mixed} mixed dots at the edge`);
      // The shares of all dots add up to the area of the sheet, whatever the ground. Mixing in sRGB would shift them by up to about .2 dot along the 4 x 144 dots of edge.
      const area = (1.4 * K) ** 2; assert.ok(Math.abs(sum - area) < 4 * 1.4 * K * .05, `${aa}, ${name} ground, sheet ${c}: the sheet covers ${sum.toFixed(0)} dots, geometry gives ${area.toFixed(0)}: its edge is too light or too dark`); }
  }
});
check('where two clear sheets cross there is no light or dark seam', async () => {
  for (const aa of ['msaa', 'supersample']) for (const [name, g] of Object.entries(GROUNDS)) { const p = await draw({ items: [quad('a', 'a', 1.4, 1.4, [-.3, 0, 0], TILT), quad('b', 'b', 1.4, 1.4, [.3, 0, .3], [0, 0, -11])], mats: { a: mat(A), b: mat(B) }, camera: FRONT, options: { ...PLAIN, aa, background: g } });
    const four = [stack(g), stack(g, A), stack(g, B), stack(g, A, B)]; let worst = 0, where = ''; for (let y = 1; y < p.h - 1; y++) for (let x = 1; x < p.w - 1; x++) { const q = at(p, x, y), near = []; for (let j = -1; j < 2; j++) for (let i = -1; i < 2; i++) if (i || j) near.push(at(p, x + i, y + j)); const flat = four.filter((f) => near.some((n) => off(n, f) <= 1)); const pool = flat.length ? [...flat, ...near] : near; for (let k = 0; k < 3; k++) { const e = Math.max(Math.min(...pool.map((n) => n[k])) - q[k], q[k] - Math.max(...pool.map((n) => n[k]))); if (e > worst) { worst = e; where = `${x},${y} ${say(q)}`; } } }
    assert.ok(worst <= 2, `a seam of ${worst.toFixed(1)} steps, ${aa}, ${name} ground, at ${where}`); }
});
check('lit clear things: a picture on black and one on white foretell the picture on any ground, edges included', async (t) => {
  // over is linear in the ground: seen(g) = P + g * (1 - alpha). P and 1 - alpha come from black and white, then grey and orange must follow.
  const s = { items: [quad('w', 'w', .9, .9, [0, -.3, -.6], [0, 20, 9]), quad('a', 'a', 1.3, 1.1, [-.3, 0, 0], TILT), quad('b', 'b', 1.3, 1.1, [.3, .1, .3], [0, -25, -11])], mats: { w: mat([.8, .7, .5, 1], { ior: 1.45, rough: .5 }), a: mat(A, { ior: 1.45, rough: .4, double: true }), b: mat(B, { ior: 1.45, rough: .4, double: true }) }, camera: FRONT, env: { intensity: .8, lights: [{ type: 'sun', direction: [.3, -.6, -.8], dir: [.3, -.6, -.8], intensity: 2, color: [1, 1, 1], size: .03 }] } };
  const on = (g) => draw({ ...s, options: { ...LIT, background: g } }), black = await on(GROUNDS.black), white = await on(WHITE); let part = 0;
  for (const n of ['grey', 'orange', 'dark']) { const g = GROUNDS[n], p = await on(g); let bad = 0, worst = 0, where = ''; for (let y = 0; y < p.h; y++) for (let x = 0; x < p.w; x++) { const b = at(black, x, y), w = at(white, x, y), q = at(p, x, y); for (let k = 0; k < 3; k++) { if (w[k] > 253 && b[k] > 1) continue; /* cut off at white, nothing to foretell */ const P = lin(b[k] / 255), T = lin(w[k] / 255) - P; if (T > .1 && T < .9) part++; const e = Math.abs(enc(P + lin(g[k]) * T) - q[k]); if (e > 3) bad++; if (e > worst) { worst = e; where = `${x},${y} channel ${k}: ${q[k]}`; } } }
    t.diagnostic(`${n}: largest difference ${worst.toFixed(1)} of 255, ${bad} values over 3`); assert.ok(bad === 0, `${n} ground: ${bad} values are off, the worst by ${worst.toFixed(1)} at ${where}`); }
  assert.ok(part > 3000, 'nothing clear in the picture: ' + part);
});
check('a picture with clear parts brings no fringe from the colour hidden in its clear dots', async () => {
  const n = 32, disc = (hidden) => { const d = []; for (let y = 0; y < n; y++) for (let x = 0; x < n; x++) d.push(...(Math.hypot(x - 15.5, y - 15.5) < 10 ? [255, 255, 255, 255] : [...hidden, 0])); return { width: n, height: n, data: d }; };
  for (const [what, hidden] of [['black', [0, 0, 0]], ['green', [0, 255, 0]]]) for (const filter of ['linear', 'mip', 'nearest']) for (const size of [2, .22]) for (const [name, g] of [['white', WHITE], ['dark', DARK]]) {
    const p = await draw({ items: [quad('t', 't', size, size)], mats: { t: mat([1, 1, 1, 1], { map: 'd', filter, wrap: 'clamp' }) }, textures: { d: disc(hidden) }, camera: FRONT, options: { ...PLAIN, aa: 'msaa', background: g } }); let low = 255, tint = 0; for (let i = 0; i < p.d.length; i += 4) { low = Math.min(low, p.d[i], p.d[i + 1], p.d[i + 2]); tint = Math.max(tint, Math.abs(p.d[i] - p.d[i + 1]), Math.abs(p.d[i + 2] - p.d[i + 1])); }
    const w = `${what} in the clear dots, ${filter}, size ${size}, ${name} ground`; assert.ok(low >= Math.round(g[0] * 255) - 1, `${w}: a dark fringe down to ${low}`); assert.ok(tint <= 1, `${w}: a coloured fringe of ${tint}`); is(at(p, 150, 150), [255, 255, 255], 1, w + ', middle');
  }
});
check('without a background the canvas lies on a light or a dark page without a halo', async () => {
  const s = { items: [quad('a', 'a', 1.4, 1.4, [0, 0, 0], TILT)], mats: { a: mat(A) }, camera: FRONT, options: { ...PLAIN, aa: 'msaa', background: null } }, c = await draw(s); assert.equal(at(c, 3, 3)[3], 0, 'the empty part is not clear'); assert.ok(Math.abs(at(c, 150, 150)[3] - 127.5) <= 1.5, 'alpha ' + at(c, 150, 150)[3]); is(at(c, 150, 150), [255, 51, 25.5], 2, 'straight colour');
  for (const page of [[255, 255, 255], [13, 13, 13], [128, 128, 128]]) { await js(`document.documentElement.style.background = 'rgb(${page})'; out.draw(${JSON.stringify(s)}); out.rest()`); const p = await shoot(SIZE, SIZE), inside = page.map((x, k) => x * .5 + A[k] * 255 * .5); is(at(p, 3, 3), page, 1, 'page'); is(at(p, 150, 150), inside, 2, 'sheet on the page (browsers mix in sRGB)'); let worst = 0; for (let y = 0; y < p.h; y++) for (let x = 0; x < p.w; x++) { const q = at(p, x, y); for (let k = 0; k < 3; k++) worst = Math.max(worst, Math.min(page[k], inside[k]) - q[k], q[k] - Math.max(page[k], inside[k])); } assert.ok(worst <= 2, `halo of ${worst} on a page of ${page}`); }
});

// ---- Light effects
const HALO = { type: 'point', position: [0, 0, 0], pos: [0, 0, 0], intensity: 1, color: [1, .9, .7], size: .05, glow: 3, shadow: false }, light = (c) => c[0] + c[1] + c[2];
const brighter = (a, b) => { let up = 0, down = 0, n = 0; for (let i = 0; i < a.d.length; i += 4) { const e = light(a.d.subarray(i, i + 3)) - light(b.d.subarray(i, i + 3)); if (e > 3) n++; up = Math.max(up, e); down = Math.max(down, -e); } return { n, up, down }; };
check('light effects come after clear things: they add light on every ground, never a dark ring', async (t) => {
  const s = { items: [quad('a', 'a', 1.4, 1.4, [-.4, 0, -.5]), quad('b', 'b', 1.4, 1.4, [.4, 0, -.3])], mats: { a: mat(A), b: mat(B) }, camera: FRONT, env: { intensity: .5, lights: [HALO] } };
  for (const [n, g] of [['dark', DARK], ['grey', GROUNDS.grey], ['white', WHITE]]) { const on = await draw({ ...s, options: { ...LIT, background: g } }), no = await draw({ ...s, options: { ...LIT, background: g, effects: false } }), r = brighter(on, no); t.diagnostic(`${n}: ${r.n} dots brighter, by up to ${r.up}; darker by up to ${r.down} (sum of three channels)`); assert.ok(r.n > 50, `no light effect over the clear sheets on ${n}: ${r.n} dots`); assert.ok(r.down <= 3, `a dark ring of ${r.down} on ${n}`); }
});
check('lit air and dust below a spot light add light over clear things on every ground, and a wall in front hides them', async (t) => {
  const spotLight = { type: 'spot', position: [0, 1.2, 0], pos: [0, 1.2, 0], direction: [0, -1, 0], dir: [0, -1, 0], angle: .5, intensity: 2, color: [1, .9, .7], size: .05, shadow: false }, s = (z, m) => ({ items: [quad('a', m, 2.6, 2.6, [0, 0, z])], mats: { a: mat(A), w: mat([.3, .3, .3, 1]) }, camera: FRONT, env: { intensity: .5, lights: [spotLight] } }), diff = async (x, g) => brighter(await draw({ ...x, options: { ...LIT, background: g, fx: { cone: 1, dust: 1, caustics: 0 } } }), await draw({ ...x, options: { ...LIT, background: g } }));
  for (const [n, g] of [['dark', DARK], ['grey', GROUNDS.grey], ['white', WHITE]]) { const r = await diff(s(-.8, 'a'), g); t.diagnostic(`${n}: ${r.n} dots brighter, by up to ${r.up}; darker by up to ${r.down}`); assert.ok(r.n > 200, `no lit air on ${n}: ${r.n} dots`); assert.ok(r.down <= 3, `darker by ${r.down} on ${n}`); }
  const wall = await diff(s(1.4, 'w'), DARK); assert.equal(wall.n, 0, `lit air shines through a wall on ${wall.n} dots`);
});
check('a solid thing in front hides a light effect, one behind does not', async () => {
  const s = (z) => ({ items: [quad('s', 's', 3, 3, [0, 0, z])], mats: { s: mat([.3, .3, .3, 1]) }, camera: FRONT, env: { intensity: .5, lights: [HALO] } }), diff = async (z) => brighter(await draw({ ...s(z), options: { ...LIT, background: DARK } }), await draw({ ...s(z), options: { ...LIT, background: DARK, effects: false } }));
  const front = await diff(1), back = await diff(-1); assert.equal(front.n, 0, `the effect shines through a wall on ${front.n} dots`); assert.ok(back.n > 50, `no effect in front of a wall: ${back.n}`);
});
check('light effects are added after clear things: a nearly solid pane does not dim them', async (t) => {
  const s = (o) => ({ items: [quad('p', 'p', 2, 2, [0, 0, .5])], mats: { p: mat([.3, .3, .3, .95]) }, camera: FRONT, env: { intensity: .5, lights: [HALO] }, options: { ...LIT, background: DARK, effects: o } }), r = brighter(await draw(s(true)), await draw(s(false))), free = { ...s(true), items: [quad('far', 'p', .01, .01, [1.2, 1.2, 0])] }, f = brighter(await draw(free), await draw({ ...free, options: { ...free.options, effects: false } }));
  t.diagnostic(`behind a pane of 95% opacity the effect adds up to ${r.up}, without the pane up to ${f.up} (sum of three channels)`); assert.ok(f.n > 50, 'no light effect at all');
  // Drawn before the pane, the effect could add at most 5% of full light to what is there. The unlit pane is the darkest place it can start from, where a step in sRGB is largest.
  const most = 3 * (enc(.05) - enc(0)); assert.ok(r.up > most * 1.3, `the effect adds ${r.up}; drawn under the pane it could add ${most.toFixed(0)} at most`);
});

// ---- Selection outline
const INK = [.05, .5, .62, 1], ink = INK.slice(0, 3).map((x) => x * 255), OUT = { outline: ['b'], outlineColor: INK, outlineWidth: 3 };
/** Looks at the dots just outside the straight left and right edge of a box of dots, and at the middle. */
const ring = (p, plain, l, r, y0, y1, why) => { for (let y = y0; y <= y1; y += 7) for (const x of [l - 2, r + 2]) is(at(p, x, y), ink, 2, `${why}, outline at ${x},${y}`); const m = [Math.round((l + r) / 2), Math.round((y0 + y1) / 2)]; is(at(p, ...m), at(plain, ...m), 0, `${why}, inside the selected thing`); };
const side = (w) => [Math.round(150 - w / 2 * K), Math.round(150 + w / 2 * K) - 1];
check('the selection outline lies over solid, clear and lit things, in its own colour on every ground', async () => {
  const [l, r] = side(.8), items = [quad('b', 'b', .8, .8, [0, 0, 0]), quad('a', 'a', 2, 2, [0, 0, .4]), quad('s', 's', 2, .3, [0, 0, .8])], mats = { a: mat(A), b: mat(B), s: mat([.9, .8, .2, 1]) };
  for (const [n, g] of Object.entries(GROUNDS)) for (const [what, list] of [['alone', items.slice(0, 1)], ['behind a clear sheet', items.slice(0, 2)], ['behind a solid bar too', items]]) for (const effects of [false, true]) { const s = { items: list, mats, camera: FRONT, env: { intensity: .5, lights: [HALO] } }, o = { ...LIT, background: g, effects }; ring(await draw({ ...s, options: { ...o, ...OUT } }), await draw({ ...s, options: o }), l, r, 115, 185, `${n} ground, ${what}, effects ${effects}`); }
});
check('the outline makes no halo of its own, has no gaps, and the finishing glow does not wash it out', async () => {
  const s = { items: [quad('b', 'b', 1, 1, [0, 0, 0], TILT)], mats: { b: mat(B, { emit: 6 }) }, camera: FRONT };
  for (const [n, g] of [['white', WHITE], ['dark', DARK]]) for (const post of [null, { bloom: 1, grain: 0 }]) { const o = { ...LIT, background: g, post }, plain = await draw({ ...s, options: o }), p = await draw({ ...s, options: { ...o, ...OUT } }), w = `${n} ground, ${post ? 'with' : 'without'} glow`; let full = 0, worst = 0;
    for (let i = 0; i < p.d.length; i += 4) { let e = 0; for (let k = 0; k < 3; k++) { const a = plain.d[i + k], q = p.d[i + k]; worst = Math.max(worst, Math.min(a, ink[k]) - q, q - Math.max(a, ink[k])); e = Math.max(e, Math.abs(q - ink[k])); } if (e <= 2) full++; }
    assert.ok(worst <= 2, `${w}: halo of ${worst.toFixed(1)} beside the outline`); const far = 4 * K; assert.ok(full > far * 1.5, `${w}: only ${full} dots have the outline colour, its length is ${far.toFixed(0)}`);
    for (let d = 0; d < 360; d += 3) { let hit = false; for (let q = 30; q < 90 && !hit; q += .5) hit = off(at(p, Math.round(150 + q * Math.cos(d * Math.PI / 180)), Math.round(150 + q * Math.sin(d * Math.PI / 180))), ink) <= 2; assert.ok(hit, `${w}: a gap in the outline at ${d} degrees`); } }
});
check('on a canvas without a background the outline is solid and keeps its colour', async () => {
  const [l, r] = side(.8), p = await draw({ items: [quad('b', 'b', .8, .8, [0, 0, 0])], mats: { b: mat(B) }, camera: FRONT, options: { ...PLAIN, background: null, ...OUT } });
  for (let y = 115; y <= 185; y += 7) for (const x of [l - 2, r + 2]) { is(at(p, x, y), ink, 2, `outline at ${x},${y}`); assert.ok(at(p, x, y)[3] >= 254, `the outline lets the page through at ${x},${y}: alpha ${at(p, x, y)[3]}`); } assert.equal(at(p, 5, 5)[3], 0, 'the empty part is not clear');
});
check('an outline for a thing that is not there, or for none, changes nothing', async () => { const o = { ...LIT }, a = await draw({ ...PAIR, options: o }); for (const outline of [null, [], ['gone'], 'gone']) assert.ok(a.d.equals((await draw({ ...PAIR, options: { ...o, outline } })).d), 'outline ' + JSON.stringify(outline)); });

// ---- UI: the app's own viewport with handles over the picture
check('the handles of the app lie over the picture and its outline, and a picture taken out has neither', async (t) => {
  const v = await js('out.view()'); assert.ok(!v.flat, 'the viewport fell back to its picture without a graphics chip'); assert.ok(v.clear.length > 0, 'the lamp has no clear part'); await js(`document.documentElement.style.background = '#fff'`);
  const none = await shoot(600, 400), bare = picture(await js('out.raw(out.v.capture({ w: 600, h: 400 }))'));
  await js(`out.v.set({ tool: 'move' }); out.v.select({ object: ${JSON.stringify(v.clear[0])} }); out.rest()`); const some = await shoot(600, 400), held = picture(await js('out.raw(out.v.capture({ w: 600, h: 400 }))'));
  assert.ok(brighterOrNot(none, some) > 100, 'selecting shows nothing'); assert.equal(brighterOrNot(bare, held), 0, 'the picture that is taken out shows the selection');
  // Without the layer of the handles, what is left of the selection is the outline that the engine draws.
  await js(`document.querySelector('#v .sc-over').style.visibility = 'hidden'; out.rest()`); const line = await shoot(600, 400); await js(`document.querySelector('#v .sc-over').style.visibility = ''; out.rest()`); const outlined = brighterOrNot(none, line), handles = brighterOrNot(line, some);
  assert.ok(outlined > 60, `the app shows no outline around the selected thing: ${outlined} dots differ`); assert.ok(handles > 60, `the handles add only ${handles} dots over the outline`);
  const dots = await js(`[...document.querySelectorAll('#v .sc-over .sc-dot')].map((d) => { const r = d.getBoundingClientRect(), x = r.x + r.width / 2, y = r.y + r.height / 2, c = getComputedStyle(d), top = document.elementFromPoint(x, y); return { x, y, w: r.width, fill: c.fill, clear: +c.opacity * +c.fillOpacity, over: !!top && !!top.closest('.sc-over') }; })`);
  const seen = dots.filter((d) => d.w > 6 && d.x > 10 && d.x < 590 && d.y > 10 && d.y < 390); assert.ok(seen.length >= 3, 'fewer than three handles in view: ' + JSON.stringify(dots));
  for (const d of seen) { assert.ok(d.over, `the picture lies over the handle at ${d.x},${d.y}`); const want = (d.fill.match(/[\d.]+/g) || []).slice(0, 3).map(Number); let best = 999; for (let j = -5; j <= 5; j++) for (let i = -5; i <= 5; i++) best = Math.min(best, off(at(some, Math.round(d.x) + i, Math.round(d.y) + j), want)); assert.equal(d.clear, 1, 'a handle is not solid'); assert.ok(best <= 2, `the handle at ${d.x.toFixed()},${d.y.toFixed()} does not show its colour ${want}: nearest differs by ${best}`); }
  t.diagnostic(`${seen.length} handles in view over ${v.clear[0]}; outline ${outlined} dots, handles ${handles} dots`);
});
function brighterOrNot(a, b) { let n = 0; assert.equal(a.d.length, b.d.length, `pictures of ${a.w}x${a.h} and ${b.w}x${b.h}`); for (let i = 0; i < a.d.length; i += 4) if (off(a.d.subarray(i, i + 3), b.d.subarray(i, i + 3)) > 2) n++; return n; }

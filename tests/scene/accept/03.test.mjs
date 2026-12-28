// Ray tracing: soft shadows and mirrors are worked out from the real triangles. A thing that has left the picture still shows in a mirror that
// faces it, and a shadow moves when its lamp moves.
// Run: node --test tests/scene/accept/03.test.mjs
// Every expected number comes from geometry worked out here (similar triangles, mirror images, a pinhole camera, a disc cut by an edge), never from
// the engine. Pictures are real pixels from headless Chrome. A missing module fails with its name; nothing is skipped.
import test, { before, after } from 'node:test'; import assert from 'node:assert/strict';
import { spawn } from 'node:child_process'; import { createServer } from 'node:http'; import { mkdtemp, readFile, rm, writeFile } from 'node:fs/promises'; import { tmpdir } from 'node:os'; import { join, resolve } from 'node:path';
const root = resolve(import.meta.dirname, '../../..');

// ---- The page. It only passes scenes in and pixels out; all judging happens below, in Node.
const PAGE = `
const why = {}, mod = async (n) => { try { return await import('/scene/' + n + '.mjs'); } catch (e) { why[n] = String(e && e.message || e); return null; } };
const [math, mesh, gl, trace, model] = [await mod('math'), await mod('mesh'), await mod('gl'), await mod('trace'), await mod('model')];
const b64 = (a) => { const u = new Uint8Array(a.buffer, a.byteOffset, a.byteLength); let s = ''; for (let i = 0; i < u.length; i += 32768) s += String.fromCharCode(...u.subarray(i, i + 32768)); return btoa(s); };
let R, T, canvas;
const start = () => { canvas = document.createElement('canvas'); canvas.width = 480; canvas.height = 300; document.body.append(canvas); R = gl.createRenderer(canvas, {}); if (!R) throw new Error('createRenderer gave nothing: no WebGL2 here'); T = trace.createTracer(R); };
const shape = (s) => { if (Array.isArray(s)) return mesh[s[0]](...s.slice(1)); return { pos: new Float32Array(s.pos), nor: new Float32Array(s.nor), uv: new Float32Array(s.pos.length / 3 * 2), idx: Uint32Array.from({ length: s.pos.length / 3 }, (_, i) => i), groups: [{ start: 0, count: s.pos.length / 3, mat: 0 }] }; };
const put = (s) => R.setScene(s.items.map((x) => ({ id: x.id, mesh: shape(x.shape), mat: x.mat, matrix: math.compose(x.t || [0, 0, 0], (x.r || [0, 0, 0]).map((v) => v * Math.PI / 180), x.s || [1, 1, 1]) })), s.mats, {}, { intensity: 0, lights: s.lights || [] });
const base = { w: 480, h: 300, tolerance: 0, tone: false, background: [0, 0, 0, 1], depth: 16 };
globalThis.A = {
  why, exports: () => ({ gl: Object.keys(gl || {}), trace: Object.keys(trace || {}) }),
  label: () => { if (!R) start(); return { label: trace.LABEL, own: T.label, supported: T.supported(), reason: T.reason?.() }; },
  async shot(s) { if (!R) start(); put(s); const r = await T.still(s.camera, { ...base, samples: 64, ...s.options }); if (!r || !r.data) throw new Error('No picture: ' + JSON.stringify(r)); return { w: r.width, h: r.height, max: r.depth === 16 ? 65535 : 255, samples: r.samples, state: r.state, data: b64(r.data), wide: r.data.BYTES_PER_ELEMENT }; },
  asked(s) { if (!R) start(); put(s); const r = T.frame(s.camera, { ...base, samples: 2, ms: 5, ...s.options }); return { state: r && r.state, reason: r && r.reason, samples: r && r.samples }; },
  steps(s, other, moved) { if (!R) start(); put(s); const o = { ...base, samples: 64, ms: 1 }, seen = []; let r; for (let i = 0; i < 20000; i++) { r = T.frame(s.camera, o); seen.push(r.samples); if (r.state !== 'tracing') break; }
    const idle = T.frame(s.camera, o); put(other); const light = T.frame(s.camera, o); while (T.frame(s.camera, o).state === 'tracing'); const camera = T.frame(moved, o); while (T.frame(moved, o).state === 'tracing'); put({ ...other, items: s.shifted }); const thing = T.frame(moved, o); return { seen, thing: thing.samples, end: r.state, idle: [idle.state, idle.samples, idle.rows], light: light.samples, camera: camera.samples }; },
  async lose(s) { const kept = [R, T, canvas]; start(); try { put(s); const o = { ...base, samples: 16 }, a = await T.still(s.camera, o), x = canvas.getContext('webgl2').getExtension('WEBGL_lose_context'); const lost = new Promise((f) => canvas.addEventListener('webglcontextlost', f, { once: true })); x.loseContext(); await lost; await new Promise((f) => setTimeout(f, 50)); const gone = T.frame(s.camera, o), back = new Promise((f) => canvas.addEventListener('webglcontextrestored', f, { once: true })); x.restoreContext(); await back; await new Promise((f) => setTimeout(f, 200)); const b = await T.still(s.camera, o); let most = 0, sum = 0; if (b && b.data) for (let i = 0; i < a.data.length; i++) { most = Math.max(most, Math.abs(a.data[i] - b.data[i])); sum += a.data[i]; } return { gone: gone && gone.state, again: !!(b && b.data), most, sum }; } finally { T.dispose(); R.dispose(); canvas.remove(); [R, T, canvas] = kept; } },
  // The workspace itself, opened with a scene made of ordinary edits
  async open(edits) { const ui = await mod('ui'); if (!ui || !model) throw new Error('missing module: ' + JSON.stringify(why)); if (A.ui) A.ui.close(); const r = document.getElementById('root'); r.replaceChildren(); r.hidden = false; const made = model.apply(model.emptyScene('Mirror room'), edits).scene; A.ui = ui.openScene(r, { scene: made, save: async () => ({ revision: 1 }), quality: 'auto' }); return true; },
  // The picture of the page itself (a PNG taken from outside), as dots
  async dots(png) { const i = new Image(); i.src = 'data:image/png;base64,' + png; await i.decode(); const c = document.createElement('canvas'); c.width = i.width; c.height = i.height; const x = c.getContext('2d'); x.drawImage(i, 0, 0); return { w: i.width, h: i.height, data: b64(x.getImageData(0, 0, i.width, i.height).data) }; },
};`;
const HTML = '<!doctype html><html lang=en><meta charset=utf-8><title>Acceptance 03</title><link rel=stylesheet href=/scene/scene.css><style>html,body{margin:0;height:100%}body{--bg:#fbf8f1;--side:#f0eadd;--card:#fff;--text:#1e2126;--muted:#5b5f67;--line:#ddd;--accent:#ffc53d;--on-accent:#1b1d21;--focus:#00798f}#root{height:100vh}#root[hidden]{display:none}</style><div id=root hidden></div><script type=module src=/accept03.js></script></html>';

let browser, server, js, send, stopping;
before(async () => {
  server = createServer(async (q, a) => { const p = new URL(q.url, 'http://x').pathname, give = (t, b) => { a.writeHead(200, { 'content-type': t, 'cache-control': 'no-store' }); a.end(b); }; try { if (p === '/') give('text/html', HTML); else if (p === '/accept03.js') give('text/javascript', PAGE); else if (/^\/scene\/[\w-]+\.(mjs|css)$/.test(p)) give(p.endsWith('css') ? 'text/css' : 'text/javascript', await readFile(join(root, p))); else throw 0; } catch { a.writeHead(404); a.end(); } });
  await new Promise((f) => server.listen(0, '127.0.0.1', f));
  const home = await mkdtemp(join(tmpdir(), 'denbox-accept03-'));
  browser = spawn('/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', ['--headless=new', '--use-mock-keychain', '--password-store=basic', `--user-data-dir=${home}`, '--remote-debugging-port=0', '--no-first-run', '--no-default-browser-check', '--disable-background-networking', '--disable-sync', '--disable-extensions', '--force-device-scale-factor=1', '--window-size=1200,800', 'about:blank'], { stdio: ['ignore', 'ignore', 'pipe'] });
  stopping = async () => { if (browser.exitCode === null && browser.signalCode === null) { const gone = new Promise((f) => browser.once('exit', f)); browser.kill('SIGTERM'); await Promise.race([gone, new Promise((f) => setTimeout(f, 5000))]); if (browser.exitCode === null && browser.signalCode === null) browser.kill('SIGKILL'); } await rm(home, { recursive: true, force: true, maxRetries: 5, retryDelay: 200 }); };
  const at = await new Promise((ok, no) => { let t = ''; const late = setTimeout(() => no(new Error('Chrome did not start: ' + t)), 30000); browser.stderr.on('data', (d) => { t += d; const m = /ws:\/\/[^\s]+/.exec(t); if (m) { clearTimeout(late); ok(new URL(m[0]).host); } }); browser.once('exit', () => { clearTimeout(late); no(new Error('Chrome ended: ' + t)); }); });
  const tab = (await (await fetch(`http://${at}/json/list`)).json()).find((x) => x.type === 'page'), sock = new WebSocket(tab.webSocketDebuggerUrl); await new Promise((f, g) => { sock.onopen = f; sock.onerror = g; });
  let id = 0; const wait = new Map(); sock.onmessage = (e) => { const m = JSON.parse(e.data); if (m.id) { wait.get(m.id)?.(m); wait.delete(m.id); } };
  send = (method, params = {}) => new Promise((f) => { wait.set(++id, f); sock.send(JSON.stringify({ id, method, params })); });
  js = async (code) => { const m = await send('Runtime.evaluate', { expression: code, awaitPromise: true, returnByValue: true }); if (m.error || m.result.exceptionDetails) throw new Error(m.error?.message || m.result.exceptionDetails.exception?.description || m.result.exceptionDetails.text); return m.result.result.value; };
  await send('Page.enable'); await send('Page.navigate', { url: `http://127.0.0.1:${server.address().port}/` });
  for (const end = Date.now() + 30000; !(await js('!!globalThis.A').catch(() => false));) { if (Date.now() > end) throw new Error('The test page did not start.'); await new Promise((f) => setTimeout(f, 50)); }
});
after(async () => { await stopping?.(); server?.closeAllConnections(); server?.close(); });

// ---- What the pixels say
const call = (name, ...args) => js(`A.${name}(${args.map((a) => JSON.stringify(a)).join(',')})`);
const linear = (v) => v <= .04045 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4, srgb = (v) => v <= .0031308 ? v * 12.92 : 1.055 * v ** (1 / 2.4) - .055;
/** A traced picture as linear light: at(x, y) -> [r, g, b], first row on top. */
async function shot(s) { const r = await call('shot', s), b = Buffer.from(r.data, 'base64'), raw = r.wide === 2 ? new Uint16Array(b.buffer.slice(b.byteOffset, b.byteOffset + b.length)) : b; return { ...r, at: (x, y) => { const i = (y * r.w + x) * 4; return [0, 1, 2].map((k) => linear(raw[i + k] / r.max)); } }; }
const V = { sub: (a, b) => a.map((x, i) => x - b[i]), dot: (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2], cross: (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]], unit: (a) => { const l = Math.hypot(...a); return a.map((x) => x / l); } };
/** A pinhole camera: where a point of the world lands, in dots from the top left. */
const eyes = (c) => { const f = V.unit(V.sub(c.target, c.eye)), r = V.unit(V.cross(f, [0, 1, 0])), u = V.cross(r, f); return { f, r, u, k: 1 / Math.tan(c.fov * Math.PI / 360) }; };
const lands = (c, p, w = 480, h = 300) => { const { f, r, u, k } = eyes(c), d = V.sub(p, c.eye), z = V.dot(d, f); return { x: w / 2 + V.dot(d, r) / z * k * h / 2, y: h / 2 - V.dot(d, u) / z * k * h / 2, z }; };
/** Mean light of a few dots around a point of the world */
const around = (p, c, at, n = 1) => { const q = lands(c, at), x0 = Math.floor(q.x), y0 = Math.floor(q.y); let s = 0, k = 0; for (let y = -n; y <= n; y++) for (let x = -n; x <= n; x++) { const v = p.at(x0 + x, y0 + y); s += (v[0] + v[1] + v[2]) / 3; k++; } return s / k; };
/** The red blob in a part of the picture: middle, number of dots, brightness of its middle */
const red = (p, from = 0, to = p.w, least = .1) => { let n = 0, sx = 0, sy = 0; for (let y = 0; y < p.h; y++) for (let x = from; x < to; x++) { const [r, g, b] = p.at(x, y); if (r > least && r > 3 * g && r > 3 * b) { n++; sx += x + .5; sy += y + .5; } } return { n, x: sx / n, y: sy / n }; };
const need = async () => { const why = await js('A.why'); for (const n of ['math', 'mesh', 'gl', 'trace']) assert.ok(!why[n], `scene/${n}.mjs is missing or broken: ${why[n]}`); };
const says = (t, ...x) => t.diagnostic(x.join(' '));

const MATS = { floor: { color: [.9, .9, .9], metal: 0, rough: 1 }, dark: { color: [0, 0, 0], metal: 0, rough: 1 }, mirror: { color: [1, 1, 1], metal: 1, rough: 0 }, red: { color: [srgb(.5), 0, 0], metal: 0, rough: 1, emit: 1 } };
const bulb = (x, y, z, size, more = {}) => ({ type: 'point', pos: [x, y, z], color: [1, 1, 1], intensity: 3, size, ...more });
const FLOOR = { id: 'floor', shape: ['plane', 12, 12], mat: 'floor' };

test('it is there, works here, and says honestly what it is', async (t) => {
  await need(); const x = await call('label'); says(t, JSON.stringify(x)); assert.equal(x.supported, true, x.reason);
  for (const l of [x.label, x.own]) assert.match(l, /ray tracing in GPU shaders, no RT hardware/i);
});

test('rays meet the real triangles: 240 loose triangles as in a plain calculation of my own', async (t) => {
  await need(); let s = 12345; const rnd = () => (s = s * 1103515245 + 12345 & 0x7fffffff) / 0x7fffffff, tris = [], lists = [[], [], []];
  for (let i = 0; i < 240; i++) { const c = [rnd() * 3 - 1.5, rnd() * 2 - 1, rnd() * 2 - 1], q = [0, 1, 2].map(() => c.map((v) => v + (rnd() - .5) * .7)); tris.push({ q, k: i % 3 }); lists[i % 3].push(q); }
  const one = srgb(.5), camera = { eye: [0, 0, 4], target: [0, 0, 0], fov: 40 }, mats = Object.fromEntries([0, 1, 2].map((k) => ['m' + k, { color: [0, 1, 2].map((j) => j === k ? one : 0), emit: 1, rough: 1, double: true }]));
  const p = await shot({ camera, mats, options: { samples: 16, bounces: 1 }, items: lists.map((l, k) => ({ id: 'soup' + k, mat: 'm' + k, shape: { pos: l.flat(2), nor: l.flatMap((q) => { const n = V.unit(V.cross(V.sub(q[1], q[0]), V.sub(q[2], q[0]))); return [...n, ...n, ...n]; }) } })) });
  const { f, r, u, k } = eyes(camera), hit = (x, y) => { const d = f.map((_, i) => f[i] + r[i] * (x - 240) / 150 / k + u[i] * (150 - y) / 150 / k); let best = 1e9, who = -1; for (const g of tris) { const [a, b, c] = g.q, e = V.sub(b, a), h = V.sub(c, a), pv = V.cross(d, h), det = V.dot(e, pv); if (Math.abs(det) < 1e-12) continue; const o = V.sub(camera.eye, a), m = V.dot(o, pv) / det, qv = V.cross(o, e), n = V.dot(d, qv) / det, far = V.dot(h, qv) / det; if (m >= 0 && n >= 0 && m + n <= 1 && far > 0 && far < best) { best = far; who = g.k; } } return who; };
  let sure = 0, wrong = 0, open = 0; for (let y = 3; y < 297; y += 3) for (let x = 3; x < 477; x += 3) { const w = hit(x + .5, y + .5); let same = true; for (const a of [-1.1, -.5, 0, .5, 1.1]) for (const b of [-1.1, -.5, 0, .5, 1.1]) if (same && hit(x + .5 + a, y + .5 + b) !== w) same = false; if (!same) continue; sure++; const c = p.at(x, y); if (w < 0) { open++; if (Math.max(...c) > .002) wrong++; } else if (c[w] < .48 || c[w] < Math.max(...c) - .001) wrong++; }
  says(t, `${sure} dots away from edges compared, ${open} of them empty, ${wrong} wrong`); assert.ok(sure > 3000 && open > 500 && sure - open > 1500, 'the fixture must cover both'); assert.equal(wrong, 0);
});

test('light is counted linearly (twice the light, twice the brightness), so the shadow numbers below mean something', async (t) => {
  await need(); const camera = { eye: [0, 3, 4.5], target: [0, 0, 0], fov: 40 }, on = async (intensity) => around(await shot({ camera, mats: MATS, items: [FLOOR], lights: [bulb(0, 2, 0, .05, { intensity })] }), camera, [.5, 0, 0], 3), a = await on(1), b = await on(2), none = await on(0); says(t, `intensity 1: ${a.toFixed(4)}, 2: ${b.toFixed(4)}, 0: ${none}`); assert.ok(a > .01); assert.ok(Math.abs(b / a - 2) < .03, 'ratio ' + b / a); assert.ok(none < 1e-4);
  // A lamp of I candela at height 2 gives I * 2 / d³ lux on the floor; a matt floor of reflectance q sends q / π of it to every side. A few hundredths go to the sheen.
  const p = await shot({ camera, mats: MATS, items: [FLOOR], lights: [bulb(0, 2, 0, .005)], options: { bounces: 1 } }), out = [0, .5, -1, 1.5].map((x) => [around(p, camera, [x, 0, 0]), linear(.9) / Math.PI * 3 * 2 / Math.hypot(x, 2) ** 3]); says(t, 'brightness measured (expected): ' + out.map(([g, w]) => `${g.toFixed(4)} (${w.toFixed(4)})`).join(', ')); for (const [g, w] of out) assert.ok(Math.abs(g / w - 1) < .08, `${g} against ${w}`);
});

// A straight edge at x = 0, H over the floor, under a round light of radius R at 2 m. The point x of the floor sees the part of the light beyond -x (2 - H) / H:
// a disc cut by a straight line, .5 + (u sqrt(1 - u²) + asin u) / π with u = x (2 - H) / (H R). A lower edge gives a narrower half shadow, which a fixed blur does not.
const sees = (u) => u <= -1 ? 0 : u >= 1 ? 1 : .5 + (u * Math.sqrt(1 - u * u) + Math.asin(u)) / Math.PI;
for (const [R, H] of [[.05, 1], [.2, 1], [.2, .5]]) test(`soft shadow: a light of radius ${R} m and an edge at ${H} m give the half shadow of the disc formula`, async (t) => {
  await need(); const camera = { eye: [0, .8 * H, 1.5], target: [0, 0, 0], fov: 30 }, half = { id: 'edge', shape: ['box', 4, .002, 8], t: [-2, H + .001, 0], mat: 'dark' }, wide = R * H / (2 - H), make = (items) => shot({ camera, mats: MATS, items, lights: [bulb(0, 2, 0, R)], options: { samples: 512, bounces: 1 } });
  const free = await make([FLOOR]), shut = await make([FLOOR, half]), out = []; let worst = 0;
  for (const u of [-1.6, -1.2, -.8, -.5, -.25, 0, .25, .5, .8, 1.2, 1.6]) { let got = 0; for (const z of [-.04, 0, .04]) got += around(shut, camera, [u * wide, 0, z]) / around(free, camera, [u * wide, 0, z]) / 3; worst = Math.max(worst, Math.abs(got - sees(u))); out.push(`${u}: ${got.toFixed(3)} (${sees(u).toFixed(3)})`); }
  says(t, 'u: measured (expected) ' + out.join(', ')); assert.ok(worst < (wide < .1 ? .06 : .03), 'largest error ' + worst.toFixed(3));
});

test('move the light: the shadow moves to where straight lines put it, and the old place is lit again', async (t) => {
  await need(); const camera = { eye: [0, 3, 4.5], target: [0, 0, 0], fov: 40 }, ball = { id: 'ball', shape: ['sphere', .15, 64], t: [0, 1, 0], mat: 'dark' };
  // From (L, 2) the ball fills 45° ± asin(.15 / √2)
  const off = Math.asin(.15 / Math.SQRT2), far = 2 * Math.tan(Math.PI / 4 + off) - 1, near = 2 * Math.tan(Math.PI / 4 - off) - 1;
  for (const L of [1, -1]) { const lights = [bulb(L, 2, 0, .005)], free = await shot({ camera, mats: MATS, items: [FLOOR], lights }), p = await shot({ camera, mats: MATS, items: [FLOOR, ball], lights }), dark = []; for (let x = -2; x <= 2; x += .01) if (around(p, camera, [x, 0, 0], 0) / around(free, camera, [x, 0, 0], 0) < .5) dark.push(x);
    const want = [near, far].map((v) => -L * v).sort((a, b) => a - b), got = [dark[0], dark.at(-1)], other = around(p, camera, [L, 0, 0]) / around(free, camera, [L, 0, 0]), core = around(p, camera, [-L, 0, 0]) / around(free, camera, [-L, 0, 0]);
    says(t, `light x=${L}: shadow ${got.map((v) => v?.toFixed(3))}, expected ${want.map((v) => v.toFixed(3))}; core ${core.toFixed(3)}, mirrored place ${other.toFixed(3)}`); assert.ok(dark.length, 'no shadow'); got.forEach((v, i) => assert.ok(Math.abs(v - want[i]) < .035, `edge ${v} against ${want[i]}`)); assert.ok(core < .03); assert.ok(other > .97 && other < 1.03); }
});

test('sun and spot lights cast traced shadows too, where straight lines put them', async (t) => {
  await need(); const camera = { eye: [0, 3, 4.5], target: [0, 0, 0], fov: 40 }, ball = { id: 'ball', shape: ['sphere', .15, 64], t: [0, 1, 0], mat: 'dark' }, off = Math.asin(.15 / Math.SQRT2), slant = .15 * Math.SQRT2;
  // Light falling at 45°: the sun's rays are parallel (1 ± .15 √2), those of the spot come from (L, 2) as from a bulb.
  for (const [type, near, far] of [['sun', 1 - slant, 1 + slant], ['spot', 2 * Math.tan(Math.PI / 4 - off) - 1, 2 * Math.tan(Math.PI / 4 + off) - 1]]) for (const L of [1, -1]) {
    const lights = [{ type, pos: [L, 2, 0], dir: [-L * Math.SQRT1_2, -Math.SQRT1_2, 0], color: [1, 1, 1], intensity: 3, size: .002, angle: .6 }], free = await shot({ camera, mats: MATS, items: [FLOOR], lights }), p = await shot({ camera, mats: MATS, items: [FLOOR, ball], lights }), dark = []; for (let x = .4; x <= 1.7; x += .01) if (around(p, camera, [-L * x, 0, 0], 0) / around(free, camera, [-L * x, 0, 0], 0) < .5) dark.push(x);
    says(t, `${type} from x=${L}: shadow ${dark[0]?.toFixed(3)} to ${dark.at(-1)?.toFixed(3)}, expected ${near.toFixed(3)} to ${far.toFixed(3)}`); assert.ok(dark.length, type + ' casts no shadow'); assert.ok(Math.abs(dark[0] - near) < .035 && Math.abs(dark.at(-1) - far) < .035, 'the shadow is in the wrong place'); }
});

const frameMesh = () => { const pos = [], nor = [], quad = (a, b, c, d, n) => { for (const p of [a, b, c, a, c, d]) { pos.push(...p); nor.push(...n); } }, bar = (x0, x1, z0, z1) => { for (const [y, n] of [[0, 1], [-.004, -1]]) { const q = [[x0, y, z1], [x1, y, z1], [x1, y, z0], [x0, y, z0]]; if (n < 0) q.reverse(); quad(...q, [0, n, 0]); } }; bar(-.4, .4, .2, .4); bar(-.4, .4, -.4, -.2); bar(-.4, -.2, -.2, .2); bar(.2, .4, -.2, .2); return { pos, nor }; };
test('the shadow has the shape of the mesh, not of its box: light falls through the hole of a frame', async (t) => {
  await need(); const camera = { eye: [0, 3, 4.5], target: [0, 0, 0], fov: 40 }, lights = [bulb(0, 2, 0, .005)], free = await shot({ camera, mats: MATS, items: [FLOOR], lights }), p = await shot({ camera, mats: MATS, items: [FLOOR, { id: 'frame', shape: frameMesh(), t: [0, 1, 0], mat: 'dark' }], lights }), at = (x, z) => around(p, camera, [x, 0, z]) / around(free, camera, [x, 0, z]);
  const hole = [at(0, 0), at(.3, 0), at(-.3, 0)], bars = [at(.6, 0), at(-.6, 0), at(0, .6)], out = [at(1, 0), at(-1, 0)]; says(t, `hole ${hole.map((v) => v.toFixed(3))}; bars ${bars.map((v) => v.toFixed(3))}; outside ${out.map((v) => v.toFixed(3))}`); for (const v of [...hole, ...out]) assert.ok(v > .97, 'lit ' + v); for (const v of bars) assert.ok(v < .03, 'dark ' + v);
});

// The mirror stands at z = -2 and looks at the camera at (0, 1, 2). A thing at (x, y, z) is seen in it at (x, y, -4 - z).
const CAM = { eye: [0, 1, 2], target: [0, 1, -2], fov: 40 }, MIRROR = { id: 'mirror', shape: ['plane', 4, 3], t: [0, 1, -2], r: [90, 0, 0], mat: 'mirror' }, ballAt = (t, more = {}) => ({ id: 'ball', shape: ['sphere', .2, 64], t, mat: 'red', ...more }), room = (items, more = {}) => shot({ camera: CAM, mats: MATS, items, ...more });
const outside = (t) => { const q = lands(CAM, t); return q.z < -.3 || q.x < -40 || q.x > 520; };
// A ball of radius r seen by a pinhole camera is an ellipse: half axes F r √(D² - r²) / (z² - r²) and F r / √(z² - r²), its middle z² / (z² - r²) times as far out as the ball's.
function mirrored(t, p, at, from, to) { const image = [at[0], at[1], -4 - at[2]], q = lands(CAM, image), F = eyes(CAM).k * 150, m = q.z * q.z - .04, D2 = V.dot(V.sub(image, CAM.eye), V.sub(image, CAM.eye)), area = Math.PI * F * F * .04 * Math.sqrt(D2 - .04) / m ** 1.5, X = 240 + (q.x - 240) * q.z * q.z / m, Y = 150 + (q.y - 150) * q.z * q.z / m, b = red(p, from, to, .25); says(t, `ball at ${at}: ${b.n} red dots around ${b.x?.toFixed(1)}, ${b.y?.toFixed(1)}; expected ${area.toFixed(0)} around ${X.toFixed(1)}, ${Y.toFixed(1)}`); assert.ok(b.n > 0, 'the ball is not reflected'); assert.ok(Math.abs(b.x - X) < .75 && Math.abs(b.y - Y) < .75, 'the reflection is in the wrong place'); assert.ok(Math.abs(b.n / area - 1) < .06, 'the reflection has the wrong size'); return p.at(Math.round(q.x), Math.round(q.y)); }

test('a thing moved out of the view of the camera stays in the mirror, where its mirror image belongs', async (t) => {
  await need(); const seen = [.6, 1, 0], first = await room([MIRROR, ballAt(seen)]), direct = lands(CAM, seen), cut = Math.round((direct.x + lands(CAM, [.6, 1, -4]).x) / 2) - 10;
  const inView = red(first, cut); says(t, `in view: ${inView.n} red dots around ${inView.x.toFixed(1)}, expected around ${direct.x.toFixed(1)}`); assert.ok(Math.abs(inView.x - direct.x) < 2); mirrored(t, first, seen, 0, cut); const straight = first.at(Math.round(direct.x), Math.round(direct.y)); assert.ok(Math.abs(straight[0] - .5) < .02, 'the ball glows with .5, seen ' + straight[0]);
  for (const at of [[2.2, 1, 0], [1.2, 1.3, 3.5], [-1.6, .7, 5]]) { assert.ok(outside(at), 'the fixture must be out of view'); assert.equal(red(await room([ballAt(at)])).n, 0, 'without the mirror nothing of it may be seen'); const c = mirrored(t, await room([MIRROR, ballAt(at)]), at); assert.ok(Math.abs(c[0] / straight[0] - 1) < .04, `a white mirror keeps the brightness: ${c[0]} against ${straight[0]}`); }
});

test('nothing false in the mirror: gone when out of its view, behind it, removed, or when it is no mirror', async (t) => {
  await need(); const n = async (items) => red(await room(items)).n, got = { behind: await n([MIRROR, ballAt([1.2, 1, -3])]), 'too far aside': await n([MIRROR, ballAt([9, 1, 0])]), removed: await n([MIRROR]), 'hidden behind a wall': await n([MIRROR, ballAt([1.2, 1, 3.5]), { id: 'wall', shape: ['box', 1.4, 1.4, .02], t: [1.1, 1, 3], mat: 'dark' }]) }, control = await n([MIRROR, ballAt([1.2, 1, 3.5])]); says(t, JSON.stringify(got), 'without the wall', control); assert.ok(control > 150, 'the fixture must show the ball when nothing is in the way'); for (const [k, v] of Object.entries(got)) assert.equal(v, 0, k);
  const matt = await room([{ ...MIRROR, mat: 'floor' }, ballAt([1.2, 1.3, 3.5])], { options: { samples: 128 } }), q = lands(CAM, [1.2, 1.3, -7.5]); const a = matt.at(Math.round(q.x), Math.round(q.y))[0]; says(t, 'a matt wall shows ' + a.toFixed(4) + ' where the mirror shows 0.5'); assert.ok(a < .1);
});

// My own small tracer: balls and rectangles, a mirror sends the ray on, red ends it. Returns true where red is seen.
function sight(things, camera) { const { f, r, u, k } = eyes(camera); return (x, y) => { let o = camera.eye, d = V.unit(f.map((_, i) => f[i] + r[i] * (x - 240) / 150 / k + u[i] * (150 - y) / 150 / k));
  for (let n = 0; n < 6; n++) { let far = 1e9, who = null, up = null; for (const g of things) { if (g.r) { const c = V.sub(o, g.c), b = V.dot(c, d), q = b * b - V.dot(c, c) + g.r * g.r; if (q <= 0) continue; const m = -b - Math.sqrt(q); if (m > 1e-6 && m < far) { far = m; who = g; up = V.unit(o.map((v, i) => v + d[i] * m - g.c[i])); } } else { const N = V.cross(g.v, g.u), s = V.dot(d, N); if (s > -1e-9) continue; const m = V.dot(V.sub(g.c, o), N) / s; if (m < 1e-6 || m >= far) continue; const w = V.sub(o.map((v, i) => v + d[i] * m), g.c); if (Math.abs(V.dot(w, g.u)) <= g.a && Math.abs(V.dot(w, g.v)) <= g.b) { far = m; who = g; up = N; } } }
    if (!who) return false; if (who.red) return true; o = o.map((v, i) => v + d[i] * far); const e = V.dot(d, up); d = d.map((v, i) => v - 2 * e * up[i]); } return false; }; }
// A rectangle in the plane of u and v, facing v × u, as two triangles
const pane = (id, g) => { const n = V.cross(g.v, g.u), at = (i, j) => g.c.map((c, k) => c + g.u[k] * g.a * i + g.v[k] * g.b * j), q = [at(-1, -1), at(-1, 1), at(1, 1), at(-1, -1), at(1, 1), at(1, -1)]; return { id, mat: 'mirror', shape: { pos: q.flat(), nor: q.flatMap(() => n) } }; };
// The mirror ball is coarse on purpose (48 sides): its smooth normals must hide the facets.
const orb = (id, g) => ({ id, mat: g.red ? 'red' : 'mirror', shape: ['sphere', g.r, g.red ? 128 : 48], t: g.c }), S2 = Math.SQRT1_2;
for (const [name, things, least] of [
  ['a ball-shaped mirror bends the picture of a thing behind the camera', [{ c: [0, 1, -1], r: .8 }, { c: [1.6, 1.8, 3], r: .9, red: true }], 300],
  // Two mirrors at 45° like a periscope: from the camera down -z, up, then on along -z to a ball above the view
  ['two mirrors in a row, like a periscope', [{ c: [0, 1, -1], u: [-1, 0, 0], v: [0, S2, -S2], a: .8, b: .8 }, { c: [0, 4, -1], u: [1, 0, 0], v: [0, S2, -S2], a: 1.6, b: 1.6 }, { c: [.3, 4.2, -4], r: .5, red: true }], 300],
]) test('reflection, dot by dot against my own tracer: ' + name, async (t) => {
  await need(); const items = things.map((g, i) => g.r ? orb('t' + i, g) : pane('t' + i, g)), ball = things.at(-1), q = lands(CAM, ball.c), R = ball.r * eyes(CAM).k * 150 / Math.abs(q.z); assert.ok(q.z < 0 || q.y < -R - 5 || q.y > 305 + R || q.x < -R - 5 || q.x > 485 + R, 'the ball itself must be out of view');
  const p = await room(items), hit = sight(things, CAM); let yes = 0, no = 0, missing = 0, false_ = 0, off = 0; for (let y = 2; y < 298; y++) for (let x = 2; x < 478; x++) { const w = hit(x + .5, y + .5); let same = true; for (const a of [-1.6, 0, 1.6]) for (const b of [-1.6, 0, 1.6]) if (same && hit(x + .5 + a, y + .5 + b) !== w) same = false; if (!same) continue; const c = p.at(x, y)[0]; off = Math.max(off, Math.abs(c - (w ? .5 : 0))); if (w) { yes++; if (Math.abs(c - .5) > .1) missing++; } else { no++; if (c > .1) false_++; } }
  says(t, `${yes} dots must show the ball, ${missing} do not; ${no} must not, ${false_} do; largest difference from 0.5 or 0: ${off.toFixed(3)}`); assert.ok(yes > least && no > 1e4, 'the fixture must cover both'); assert.equal(missing, 0); assert.equal(false_, 0);
});

test('a thing behind the camera that does not glow is lit in the mirror as the lamp lights it, and changes with the lamp', async (t) => {
  await need(); const B = [.8, 1, 4], Bi = [.8, 1, -8], all = [];
  for (const L of [[-1.5, 2, 2.5], [2.5, 2, 2.5]]) { const p = await room([MIRROR, { id: 'ball', shape: ['sphere', .5, 128], t: B, mat: 'floor' }], { lights: [bulb(...L, .005, { intensity: 20 })], options: { bounces: 2, samples: 64 } }), Li = [L[0], L[1], -4 - L[2]], q = lands(CAM, Bi), { f, r, u, k } = eyes(CAM);
    for (const [dx, dy] of [[0, 0], [-10, 0], [10, 0], [0, -10]]) { const x = Math.floor(q.x + dx), y = Math.floor(q.y + dy), d = V.unit(f.map((_, i) => f[i] + r[i] * (x + .5 - 240) / 150 / k + u[i] * (150 - y - .5) / 150 / k)), c = V.sub(CAM.eye, Bi), b = V.dot(c, d), m = -b - Math.sqrt(b * b - V.dot(c, c) + .25), at = CAM.eye.map((v, i) => v + d[i] * m), n = V.unit(V.sub(at, Bi)), to = V.sub(Li, at), D = Math.hypot(...to), want = linear(.9) / Math.PI * 20 * Math.max(0, V.dot(n, to) / D) / D / D; all.push([around(p, CAM, at), want]); } }
  says(t, 'brightness measured (expected): ' + all.map(([g, w]) => `${g.toFixed(3)} (${w.toFixed(3)})`).join(', ')); for (const [g, w] of all) assert.ok(Math.abs(g - w) < .1 * w + .01, `${g} against ${w}`);
});

test('the mirror also shows a shadow that the camera cannot see, and it follows the light', async (t) => {
  await need(); // A wall behind the camera at z = 6, a ball in front of it at z = 4.5, a bulb behind the camera at z = 3: the shadow lies at x = 2 Bx - Lx.
  const wall = { id: 'wall', shape: ['plane', 12, 8], t: [0, 1, 6], r: [-90, 0, 0], mat: 'floor' }, ball = { id: 'ball', shape: ['sphere', .12, 48], t: [0, 1.4, 4.5], mat: 'dark' }, options = { samples: 128, bounces: 2 };
  for (const L of [1.2, -1.2]) { const lights = [bulb(L, 1.4, 3, .005, { intensity: 20 })], free = await room([MIRROR, wall], { lights, options }), p = await room([MIRROR, wall, ball], { lights, options }), at = (x) => { const q = [x, 1.4, -10]; return around(p, CAM, q) / around(free, CAM, q); }, dark = at(-L), lit = at(L); says(t, `light x=${L}: shadow place ${dark.toFixed(3)}, other side ${lit.toFixed(3)}`); assert.ok(dark < .1, 'no shadow in the mirror'); assert.ok(lit > .93 && lit < 1.07); }
});

// How much of the light arrives in the middle of the shadow of a ball
const core = async (light, mat) => { const camera = { eye: [0, 3, 4.5], target: [0, 0, 0], fov: 40 }, lights = [bulb(1, 2, 0, .005, light)], ball = { id: 'ball', shape: ['sphere', .15, 64], t: [0, 1, 0], mat: 'thing' }, p = await shot({ camera, mats: { ...MATS, thing: mat }, items: [FLOOR, ball], lights }), free = await shot({ camera, mats: MATS, items: [FLOOR], lights }); return around(p, camera, [-1, 0, 0]) / around(free, camera, [-1, 0, 0]); };
test('a light whose "Casts a shadow" is off (light.shadow false) casts none in the traced picture', async (t) => {
  await need(); const v = await core({ shadow: false }, MATS.dark); says(t, `light left behind the ball: ${v.toFixed(3)}, expected 1`); assert.ok(v > .97, `shadow: false is ignored by the ray tracer: ${v.toFixed(3)} of the light arrives, expected 1`);
});
test('a solid thing that glows a little still blocks the light of a lamp', async (t) => {
  await need(); const v = await core({}, { color: [.2, .2, .2], rough: 1, emit: .01 }); says(t, `light left behind a solid ball with emit .01: ${v.toFixed(3)}, expected 0`); assert.ok(v < .05, `a solid ball with emit .01 casts no shadow: ${v.toFixed(3)} of the light passes, expected 0`);
});

test('it works in bounded pieces, stops at the limit, and starts again when the light, the camera or a thing moves', async (t) => {
  await need(); const s = (x) => ({ camera: CAM, mats: MATS, items: [MIRROR, FLOOR, ballAt([2.2, 1, 0])], lights: [bulb(x, 2.4, 1, .1)], shifted: [MIRROR, FLOOR, ballAt([1.2, 1.3, 3.5])] }), r = await call('steps', s(1), s(-1), { ...CAM, eye: [.1, 1, 2] }); says(t, `${r.seen.length} pieces, first ${r.seen[0]}, last ${r.seen.at(-1)}, ${r.end}; once finished ${r.idle}; after the light moved ${r.light}, after the camera moved ${r.camera}, after the ball moved ${r.thing}`);
  assert.ok(r.seen[0] < 64 && r.seen.length > 1, 'one call did everything'); r.seen.forEach((v, i) => assert.ok(!i || v >= r.seen[i - 1], 'samples went down')); assert.equal(r.seen.at(-1), 64); assert.notEqual(r.end, 'tracing'); assert.equal(r.idle[1], 64); assert.equal(r.idle[2], 0, 'a finished picture must cost nothing more'); assert.ok(r.light < 64, 'old light kept'); assert.ok(r.camera < 64, 'old view kept'); assert.ok(r.thing < 64, 'old place of the ball kept');
});

test('the same seed gives the same picture, and more samples give less noise', async (t) => {
  await need(); const make = async (samples, seed) => shot({ camera: { eye: [0, .8, 1.5], target: [0, 0, 0], fov: 30 }, mats: MATS, items: [FLOOR, { id: 'edge', shape: ['box', 4, .002, 8], t: [-2, 1.001, 0], mat: 'dark' }], lights: [bulb(0, 2, 0, .3)], options: { samples, seed, bounces: 1 } }), gap = (a, b) => { let s = 0, n = 0; for (let y = 60; y < 240; y += 2) for (let x = 100; x < 380; x += 2) { s += (a.at(x, y)[0] - b.at(x, y)[0]) ** 2; n++; } return Math.sqrt(s / n); };
  const a = await make(8, 5), b = await make(8, 5), c = await make(8, 6), fine = await make(1024, 9), much = await make(128, 5), n8 = gap(a, fine), n128 = gap(much, fine); says(t, `same seed differs ${gap(a, b)}, other seed ${gap(a, c).toExponential(2)}; noise with 8 samples ${n8.toExponential(2)}, with 128 ${n128.toExponential(2)}`); assert.equal(gap(a, b), 0); assert.ok(gap(a, c) > 0); assert.ok(n128 < n8 / 3, '16 times the samples must give at most a third of the noise');
});

test('awkward input: nothing in the scene, flat triangles, mirrored sizes, too many triangles, a lost graphics chip', async (t) => {
  await need(); const empty = await room([]); assert.equal(red(empty).n, 0);
  const flat = { id: 'flat', shape: { pos: [0, 0, 0, 1, 0, 0, 2, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0], nor: Array(6).fill([0, 1, 0]).flat() }, mat: 'red' }, with_ = red(await room([MIRROR, ballAt([2.2, 1, 0]), flat])), flipped = red(await room([MIRROR, ballAt([2.2, 1, 0], { s: [-1, 1, 1] })])), plain = red(await room([MIRROR, ballAt([2.2, 1, 0])])); says(t, `red dots: plain ${plain.n}, with flat triangles ${with_.n}, mirrored ball ${flipped.n}`); assert.ok(plain.n > 0 && Math.abs(with_.n - plain.n) <= 3 && Math.abs(flipped.n - plain.n) <= plain.n * .03);
  const big = await call('asked', { camera: CAM, mats: MATS, items: [{ id: 'big', shape: ['plane', 4, 4, 512, 512], mat: 'floor' }], lights: [bulb(0, 2, 0, .1)] }); says(t, '524288 triangles: ' + JSON.stringify(big)); if (big.state === 'unsupported') assert.match(big.reason, /\w+ .*\.$/); else assert.ok(['tracing', 'full', 'quiet'].includes(big.state));
  const lost = await call('lose', { camera: CAM, mats: MATS, items: [MIRROR, ballAt([2.2, 1, 0])] }); says(t, 'chip lost: ' + JSON.stringify(lost)); assert.ok(lost.sum > 0); assert.ok(!['full', 'quiet'].includes(lost.gone)); assert.equal(lost.again, true); assert.ok(lost.most <= 700, 'the picture came back different');
});

// ---- The same by hand in the workspace: menus, rows and number fields only, judged on a screenshot of the page
test('by hand in the workspace: switch ray tracing on, make a mirror, move the thing out of view, move the light', async (t) => {
  await need(); const C = { eye: [0, 1.6, 2.4], target: [0, .7, -2], fov: 40 }, set = (id, path, value) => ({ op: 'set', id, path, value }), add = (type, id, value) => ({ op: 'add', type, id, value });
  await call('open', [add('material', 'm1', { name: 'Floor', color: [.8, .8, .8], rough: 1 }), add('material', 'm2', { name: 'Wall', color: [.8, .8, .8], rough: 1 }), add('material', 'm3', { name: 'Red', color: [.8, .02, .02], rough: 1 }), add('object', 'o1', { name: 'Floor', kind: 'mesh', mat: 'm1', source: { shape: 'plane', w: 8, d: 8 } }), add('object', 'o2', { name: 'Wall', kind: 'mesh', mat: 'm2', transform: { t: [0, 1.2, -2], r: [90, 0, 0], s: [1, 1, 1] }, source: { shape: 'plane', w: 5, d: 2.3 } }), add('object', 'o3', { name: 'Ball', kind: 'mesh', mat: 'm3', transform: { t: [0, .6, -.6], r: [0, 0, 0], s: [1, 1, 1] }, source: { shape: 'sphere', radius: .2 } }),
    add('light', 'l1', { name: 'Bulb', type: 'point', pos: [1, 1.8, -.6], intensity: 3, size: .02 }), set('camera', 'eye', C.eye), set('camera', 'target', C.target), set('camera', 'fov', C.fov), set('look', 'brightness', .3), set('look', 'bloom', 0), set('look', 'grain', 0)]);
  let count = 0; const until = async (code, what, ms = 120000) => { const end = Date.now() + ms; for (;;) { const v = await js(code); if (v) return v; if (Date.now() > end) throw new Error(what + '. The picture says: ' + await js(`document.querySelector('.sc-hud')?.textContent`)); await new Promise((f) => setTimeout(f, 100)); } };
  // A real mouse on what is really on top there, and real keys
  const press = async ([x, y], n = 1) => { await send('Input.dispatchMouseEvent', { type: 'mouseMoved', x, y }); for (let i = 1; i <= n; i++) for (const type of ['mousePressed', 'mouseReleased']) await send('Input.dispatchMouseEvent', { type, x, y, button: 'left', clickCount: i }); }, key = async (key, code, n, more = {}) => { for (const type of ['keyDown', 'keyUp']) await send('Input.dispatchKeyEvent', { type, key, code, windowsVirtualKeyCode: n, ...more }); };
  const click = (find, what) => until(`(() => { const e = ${find}; if (!e) return false; e.scrollIntoView({ block: 'center' }); const b = e.getBoundingClientRect(), x = b.x + b.width / 2, y = b.y + b.height / 2, on = document.elementFromPoint(x, y); return on && (e === on || e.contains(on)) && [x, y]; })()`, 'A person cannot reach: ' + what, 8000).then(press), word = (w) => `[...document.querySelectorAll('#root button, #root label')].find((b) => (b.getAttribute('aria-label') || b.textContent).trim() === ${JSON.stringify(w)} && b.getClientRects().length)`, row = (id) => click(`document.querySelector('.sc-row[data-id="${id}"]')`, 'the row of ' + id);
  // A field for a length shows mm, cm or m as it fits, so the unit is typed with the number and the answer is read in metres
  const type = async (label, v) => { const field = `document.querySelector('#root input[aria-label="${label}"]')`; await click(field, 'the field ' + label); await js(`${field}.select()`); await send('Input.insertText', { text: v + (await js(`'length' in ${field}.dataset`) ? ' m' : '') }); await key('Enter', 'Enter', 13, { text: '\r' }); await until(`(() => { const e = ${field}; return !e || Math.abs(parseFloat(e.value) * ({ mm: .001, cm: .01 }[e.dataset.length] || 1) - ${v}) < 1e-6; })()`, `The field ${label} did not take ${v}`, 8000); };
  const look = async () => { await js(`document.querySelector('.sc-tree .sc-row[aria-current]')?.focus()`); await send('Input.dispatchKeyEvent', { type: 'keyDown', key: 'Escape', code: 'Escape', windowsVirtualKeyCode: 27 }); await send('Input.dispatchKeyEvent', { type: 'keyUp', key: 'Escape', code: 'Escape', windowsVirtualKeyCode: 27 }); assert.equal(await js(`document.querySelectorAll('.sc-row[aria-current]').length`), 0, 'Escape must let go of the selection, or its outline covers the picture'); await new Promise((f) => setTimeout(f, 900)); await until(`/Ray traced, /.test(document.querySelector('.sc-hud')?.textContent || '')`, 'The ray traced picture was not finished'); const box = await js(`(() => { const c = [...document.querySelectorAll('#root canvas')].map((c) => c.getBoundingClientRect()).sort((a, b) => b.width * b.height - a.width * a.height)[0]; return [c.x, c.y, c.width, c.height]; })()`), png = (await send('Page.captureScreenshot', { format: 'png' })).result.data; if (process.env.SHOTS) await writeFile(join(process.env.SHOTS, `03-${++count}.png`), Buffer.from(png, 'base64')); const r = await call('dots', png), raw = Buffer.from(r.data, 'base64'), [X, Y, w, h] = box.map(Math.round); return { w, h, at: (x, y) => { const i = ((y + Y) * r.w + x + X) * 4; return [0, 1, 2].map((k) => linear(raw[i + k] / 255)); } }; };
  await click(word('View'), 'the View menu'); await click(word('Ray tracing when still'), 'the switch for ray tracing'); await js(`document.activeElement.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true }))`);
  await row('o2'); await click(word('All finishes'), 'all finishes'); await click(word('Mirror'), 'the mirror finish');
  const spot = (p, x) => { const q = lands(C, [x, 0, -.6], p.w, p.h); let s = 0; for (let j = -2; j <= 2; j++) for (let i = -2; i <= 2; i++) s += p.at(Math.round(q.x) + i, Math.round(q.y) + j)[1] / 25; return s; };
  // The light at (L, 1.8), the ball at .6 m: the middle of the shadow lies at -L / 2.
  const one = await look(), a = [spot(one, -.5), spot(one, .5)]; await row('l1'); await type('Position X', -1); const two = await look(), b = [spot(two, -.5), spot(two, .5)]; says(t, `floor at x -0.5 and 0.5: light at 1: ${a.map((v) => v.toFixed(3))}; light typed to -1: ${b.map((v) => v.toFixed(3))}`); assert.ok(a[0] < a[1] * .6, 'no shadow on the far side of the light'); assert.ok(b[1] < b[0] * .6, 'the shadow did not follow the light');
  const at = [1.2, .8, 3.6]; await row('o3'); await type('Position X', 30); const none = red(await look()); await row('o3'); await type('Position X', at[0]); await row('o3'); await type('Position Y', at[1]); await row('o3'); await type('Position Z', at[2]); const p = await look(), r = red(p), q = lands(C, [at[0], at[1], -4 - at[2]], p.w, p.h), away = lands(C, at, p.w, p.h), size = .2 / q.z * eyes(C).k * p.h / 2; let inside = 0; for (let y = 0; y < p.h; y++) for (let x = 0; x < p.w; x++) { const [a, g, b] = p.at(x, y); if (a > .1 && a > 3 * g && a > 3 * b && Math.hypot(x + .5 - q.x, y + .5 - q.y) < size + 1.5) inside++; }
  says(t, `ball far aside: ${none.n} red dots; behind the camera: ${r.n} around ${r.x?.toFixed(1)}, ${r.y?.toFixed(1)}, ${inside} of them inside the expected disc of radius ${size.toFixed(1)} at ${q.x.toFixed(1)}, ${q.y.toFixed(1)}`); assert.ok(away.z < 0); assert.ok(none.n < 5); // The lamp lights one side of the ball only, so the red part is less than the disc but never outside it
  assert.ok(r.n > .35 * Math.PI * size * size, 'the ball out of view is not in the mirror'); assert.ok(inside >= r.n * .98, 'the reflection is in the wrong place');
});

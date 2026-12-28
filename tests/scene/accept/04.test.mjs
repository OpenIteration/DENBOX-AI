// Shaders of materials and lights: they can be read, their settings stay within limits, and roughness makes a highlight wider and weaker.
// A shader that does not compile changes nothing, says what is wrong with it and can be taken back.
// Run: node --test tests/scene/accept/04.test.mjs
// Expected results come from the GGX formula (alpha = roughness squared, as in glTF), not from the engine. Starts its own headless Chrome and stops only that one.
import test, { before, after } from 'node:test';
import assert from 'node:assert/strict';
import { createServer } from 'node:http';
import { readFile, mkdtemp, rm } from 'node:fs/promises';
import { spawn } from 'node:child_process';
import { tmpdir } from 'node:os';
import { join, normalize, extname } from 'node:path';
import { fileURLToPath } from 'node:url';
import { inflateSync } from 'node:zlib';

const top = fileURLToPath(new URL('../../../', import.meta.url)), wait = (ms) => new Promise((f) => setTimeout(f, ms));
const SIDE = 300;

// ---- The two small pages
// Written down from outside the engine: every shader text given to the graphics chip, and which of them really draw.
const SPY = `const G = globalThis.G = { sent: [], drawn: new Set(), failed: 0 }; { const W = WebGL2RenderingContext.prototype, text = new WeakMap(), parts = new WeakMap(); let now = null;
const on = (n, f) => { const was = W[n]; W[n] = function (...a) { const r = was.apply(this, a); f(a, r); return r; }; };
on('shaderSource', ([s, t]) => { text.set(s, t); G.sent.push(t); }); on('attachShader', ([q, s]) => { if (!parts.has(q)) parts.set(q, []); parts.get(q).push(text.get(s)); }); on('useProgram', ([q]) => { now = q; }); on('getShaderParameter', ([, k], r) => { if (k === 0x8B81 && r === false) G.failed++; }); on('getProgramParameter', ([, k], r) => { if (k === 0x8B82 && r === false) G.failed++; });
for (const n of ['drawArrays', 'drawElements', 'drawArraysInstanced', 'drawElementsInstanced', 'drawRangeElements']) on(n, () => { if (now) for (const t of parts.get(now) || []) G.drawn.add(t); }); }`;
const GPU_PAGE = `<!doctype html><meta charset=utf-8><style>body{margin:0}canvas{width:${SIDE}px;height:${SIDE}px;display:block}</style><canvas id=c width=${SIDE} height=${SIDE}></canvas><script>${SPY}</script><script type=module>
const T = globalThis.T = { error: '' };
try {
  const { createRenderer } = await import('/scene/gl.mjs'), { sphere } = await import('/scene/mesh.mjs');
  if (typeof createRenderer !== 'function') throw new Error('scene/gl.mjs has no createRenderer');
  const canvas = document.getElementById('c'), R = T.R = createRenderer(canvas, {}); if (!R) throw new Error('createRenderer gave no renderer in this Chrome');
  for (const k of ['setScene', 'render', 'readPixel', 'compileMaterial']) if (typeof R[k] !== 'function') throw new Error('the renderer has no ' + k);
  const I = [1,0,0,0, 0,1,0,0, 0,0,1,0, 0,0,0,1], ball = sphere(1, 128);
  // One ball of radius 1 seen from far away, one far light, no surroundings.
  T.camera = { eye: [0, 0, 50], target: [0, 0, 0], up: [0, 1, 0], fov: 3 * Math.PI / 180 };
  T.options = { mode: 'solid', aa: 'off', dither: false, tone: false, target: '16f', background: [0, 0, 0, 1] };
  T.scene = (mat = {}, light = {}, more = []) => { R.setScene([{ id: 'ball', mesh: ball, mat: 'm', matrix: I }, ...more], { m: { color: [1, 1, 1], metal: 1, rough: .3, alpha: 1, ...mat }, other: { color: [.8, .8, .8], metal: 0, rough: .5 } }, {}, { lights: [{ type: 'sun', direction: [0, 0, -1], intensity: .1, size: 0, shadow: false, ...light }], intensity: 0 }); };
  T.two = () => { const m = (x) => [.45,0,0,0, 0,.45,0,0, 0,0,.45,0, x,0,0,1]; R.setScene([{ id: 'a', mesh: ball, mat: 'm', matrix: m(-.6) }, { id: 'b', mesh: ball, mat: 'other', matrix: m(.6) }], { m: { color: [.8, .8, .8], metal: 0, rough: 1 }, other: { color: [.8, .8, .8], metal: 0, rough: 1 } }, {}, { lights: [{ type: 'sun', direction: [0, 0, -1], intensity: 2, size: 0, shadow: false }], intensity: 0 }); };
  // What is really on the canvas, copied to a 2D canvas in the same task as the drawing.
  const flat = document.createElement('canvas'); flat.width = flat.height = ${SIDE}; const x2 = flat.getContext('2d', { willReadFrequently: true });
  T.see = (o = {}) => { R.render(T.camera, { ...T.options, ...o }); x2.clearRect(0, 0, ${SIDE}, ${SIDE}); x2.drawImage(canvas, 0, 0); return x2.getImageData(0, 0, ${SIDE}, ${SIDE}).data; };
  T.text = (d) => { let s = ''; for (let i = 0; i < d.length; i += 8192) s += String.fromCharCode(...d.subarray(i, i + 8192)); return btoa(s); };
  T.linear = (points, o = {}) => { R.render(T.camera, { ...T.options, ...o }); return points.map(([x, y]) => { const p = R.readPixel(x, y); return p && Array.from(p.linear, (v) => Number.isFinite(v) ? v : String(v)); }); };
  T.glError = () => canvas.getContext('webgl2').getError();
  T.lose = async () => { const e = canvas.getContext('webgl2').getExtension('WEBGL_lose_context'), on = (n) => new Promise((f, g) => { canvas.addEventListener(n, () => setTimeout(f, 0), { once: true }); setTimeout(() => g(new Error('no ' + n)), 8000); }); const a = on('webglcontextlost'); e.loseContext(); await a; const during = R.compileMaterial('void surface(inout Surface s) { s.color = vec3(0., 0., 1.); }'); const b = on('webglcontextrestored'); e.restoreContext(); await b; return during; };
} catch (e) { T.error = String(e && e.stack || e); }
T.ready = true;
</script>`;
const UI_PAGE = `<!doctype html><html lang=en><meta charset=utf-8><link rel=stylesheet href=/scene/scene.css><style>html,body{margin:0;height:100%}body{--bg:#fbf8f1;--side:#f0eadd;--card:#fff;--text:#1e2126;--muted:#5b5f67;--line:#1e212617;--accent:#ffc53d;--on-accent:#1b1d21;--focus:#00798f;--ok:#1d6b45;--wait:#7a5200;--problem:#a92b26;--accent-edge:#8a5f00}#root{height:100vh}</style><div id=root></div><script>${SPY}</script><script type=module>
const T = globalThis.T = { error: '' }; addEventListener('error', (e) => T.error ||= String(e.message)); addEventListener('unhandledrejection', (e) => T.error ||= String(e.reason && e.reason.stack || e.reason));
try { const { openScene } = await import('/scene/ui.mjs'), { lamp } = await import('/scene/model.mjs'); T.ui = openScene(document.getElementById('root'), { scene: lamp(), save: async () => ({ revision: 1 }), exportFile: async () => ({}), importFile: async () => null, artifactTexture: async () => null }); } catch (e) { T.error = String(e && e.stack || e); }
T.ready = true;
</script></html>`;

let server, base, child, profile, socket, next = 0; const waiting = new Map();
const send = (method, params = {}, sessionId) => new Promise((yes, no) => { const id = ++next; waiting.set(id, [yes, no]); socket.send(JSON.stringify({ id, method, params, sessionId })); });

before(async () => {
  const kinds = { '.mjs': 'text/javascript', '.css': 'text/css', '.html': 'text/html' };
  server = createServer(async (q, a) => {
    const path = normalize(decodeURIComponent(new URL(q.url, 'http://x').pathname)).replace(/^\/+/, ''), page = { 'gpu.html': GPU_PAGE, 'ui.html': UI_PAGE }[path];
    if (page) { a.writeHead(200, { 'content-type': 'text/html' }); return a.end(page); }
    if (!path.startsWith('scene/')) { a.writeHead(404); return a.end(); }
    try { const b = await readFile(join(top, path)); a.writeHead(200, { 'content-type': kinds[extname(path)] || 'application/octet-stream', 'cache-control': 'no-store' }); a.end(b); } catch { a.writeHead(404); a.end(); }
  });
  await new Promise((f) => server.listen(0, '127.0.0.1', f)); base = `http://127.0.0.1:${server.address().port}/`;
  profile = await mkdtemp(join(tmpdir(), 'denbox-accept04-'));
  child = spawn(process.env.CHROME || '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', ['--headless=new', '--use-mock-keychain', '--password-store=basic', '--remote-debugging-port=0', '--user-data-dir=' + profile, '--no-first-run', '--no-default-browser-check', '--disable-extensions', '--disable-background-networking', '--disable-component-update', '--disable-sync', '--mute-audio', '--force-color-profile=srgb', '--window-size=1280,800', 'about:blank'], { stdio: ['ignore', 'ignore', 'pipe'] });
  const address = await new Promise((yes, no) => { let s = ''; const late = setTimeout(() => no(new Error('Chrome did not answer: ' + s.slice(-400))), 30000); child.stderr.on('data', (d) => { s += d; const m = s.match(/ws:\/\/\S+/); if (m) { clearTimeout(late); yes(m[0]); } }); child.on('error', no); child.on('exit', () => no(new Error('Chrome did not start: ' + s.slice(-400)))); });
  socket = new WebSocket(address); await new Promise((f, g) => { socket.onopen = f; socket.onerror = () => g(new Error('no DevTools connection')); });
  socket.onmessage = (e) => { const m = JSON.parse(e.data), w = waiting.get(m.id); if (!w) return; waiting.delete(m.id); m.error ? w[1](new Error(m.error.message)) : w[0](m.result); };
});
after(async () => {
  socket?.close();
  if (child && child.exitCode === null) { const gone = new Promise((f) => child.once('exit', f)); child.kill('SIGTERM'); await Promise.race([gone, wait(4000)]); if (child.exitCode === null && child.signalCode === null) child.kill('SIGKILL'); }
  server?.closeAllConnections(); server?.close();
  if (profile?.includes('denbox-accept04-')) await rm(profile, { recursive: true, force: true, maxRetries: 5, retryDelay: 200 });
});

async function open(page) {
  const { targetId } = await send('Target.createTarget', { url: 'about:blank' }), { sessionId } = await send('Target.attachToTarget', { targetId, flatten: true }), cmd = (m, p) => send(m, p, sessionId);
  await cmd('Page.enable'); await cmd('Runtime.enable'); await cmd('Emulation.setDeviceMetricsOverride', { width: 1280, height: 800, deviceScaleFactor: 1, mobile: false });
  const js = async (code) => { const r = await cmd('Runtime.evaluate', { expression: code, awaitPromise: true, returnByValue: true }); if (r.exceptionDetails) throw new Error(r.exceptionDetails.exception?.description || r.exceptionDetails.text); return r.result.value; };
  await cmd('Page.navigate', { url: base + page }); const end = Date.now() + 40000;
  while (!(await js('!!globalThis.T?.ready').catch(() => false))) { if (Date.now() > end) assert.fail('The page did not start: ' + page); await wait(60); }
  const e = await js('T.error'); assert.equal(e, '', 'The engine did not start: ' + e);
  return { js, cmd, close: () => send('Target.closeTarget', { targetId }).catch(() => {}) };
}
const withGpu = (f) => async () => { const p = await open('gpu.html'); try { await f(p); } finally { await p.close(); } };
const see = async (p, o = {}) => Buffer.from(await p.js(`T.text(T.see(${JSON.stringify(o)}))`), 'base64');
const compile = (p, source, id) => p.js(`(()=>{const r=T.R.compileMaterial(${JSON.stringify(source)}${id ? ',' + JSON.stringify(id) : ''});return{ok:r?.ok,log:r?.log}})()`);
const dot = (d, x, y) => [...d.subarray((y * SIDE + x) * 4, (y * SIDE + x) * 4 + 4)];
const differ = (a, b, e = 0) => { let n = 0; for (let i = 0; i < a.length; i += 4) if ([0, 1, 2].some((k) => Math.abs(a[i + k] - b[i + k]) > e)) n++; return n; };
const sRGB = (v) => { v /= 255; return v <= .04045 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4; };
const lum = (d, i) => .2126 * sRGB(d[i]) + .7152 * sRGB(d[i + 1]) + .0722 * sRGB(d[i + 2]);

// ---- Geometry worked out here: the ball of radius 1, eye at z = 50, 3 degrees high
const HALF = Math.tan(1.5 * Math.PI / 180), norm = (v) => { const l = Math.hypot(...v); return v.map((x) => x / l); }, dot3 = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
function onBall(x, y) { const d = norm([(x / SIDE * 2 - 1) * HALF, (1 - y / SIDE * 2) * HALF, -1]), b = 50 * d[2], q = b * b - 2499; if (q < 0) return null; const t = -b - Math.sqrt(q), n = [d[0] * t, d[1] * t, 50 + d[2] * t]; return { n, v: d.map((c) => -c) }; }
function pixelOf(n) { const k = (50 - n[2]) * HALF; return [(n[0] / k + 1) / 2 * SIDE, (1 - n[1] / k) / 2 * SIDE]; }
// Cook-Torrance with GGX and height-correlated Smith, white metal (F = 1)
function ggx(rough, { n, v }, l) { const a2 = rough ** 4, h = norm(l.map((c, i) => c + v[i])), nh = dot3(n, h), nl = dot3(n, l), nv = dot3(n, v); if (nl <= 0 || nv <= 0) return 0; const D = a2 / (Math.PI * (nh * nh * (a2 - 1) + 1) ** 2), V = .5 / (nl * Math.sqrt(nv * nv * (1 - a2) + a2) + nv * Math.sqrt(nl * nl * (1 - a2) + a2)); return D * V * nl; }

const GOOD = 'void surface(inout Surface s) {\n  s.color = vec3(0.0, 0.8, 0.1);\n}';

test('roughness: the highlight on the canvas gets wider and weaker, step by step', withGpu(async (p) => {
  const seen = [];
  for (const rough of [.2, .35, .5, .7, .95]) {
    await p.js(`T.scene({rough:${rough},color:[.9,.9,.9]},{intensity:${.2}})`); const d = await see(p, { exposure: .5 }); let peak = 0, area = 0;
    for (let i = 0; i < d.length; i += 4) peak = Math.max(peak, lum(d, i)); for (let i = 0; i < d.length; i += 4) area += lum(d, i) > peak / 2;
    seen.push({ rough, peak: +peak.toFixed(4), area, d });
  }
  // The size of the highlight that the formula gives, dot by dot. The unit of light is measured once, at the roughest, where nothing is brighter than white.
  const shape = (rough) => { const o = new Float64Array(SIDE * SIDE); for (let y = 0; y < SIDE; y++) for (let x = 0; x < SIDE; x++) { const b = onBall(x + .5, y + .5); if (b) o[y * SIDE + x] = ggx(rough, b, [0, 0, 1]); } return o; };
  const middle = (150 * SIDE + 150), unit = lum(seen.at(-1).d, middle * 4) / shape(.95)[middle];
  for (const s of seen) { const w = shape(s.rough).map((v) => Math.min(1, v * unit)), top = Math.max(...w); s.wantPeak = +top.toFixed(4); s.wantArea = w.filter((v) => v > top / 2).length; delete s.d; }
  for (const s of seen) { assert.ok(Math.abs(s.area - s.wantArea) <= .08 * s.wantArea + 8, 'the highlight has the wrong size: ' + JSON.stringify(seen)); assert.ok(Math.abs(s.peak - s.wantPeak) <= .05 * s.wantPeak + .004, 'the highlight has the wrong strength: ' + JSON.stringify(seen)); }
  assert.ok(seen[0].peak > .05, 'no highlight to see: ' + JSON.stringify(seen));
  for (let i = 1; i < seen.length; i++) { assert.ok(seen[i].area > seen[i - 1].area * 1.15, 'the highlight does not widen: ' + JSON.stringify(seen)); assert.ok(seen[i].peak <= seen[i - 1].peak, 'the highlight does not weaken: ' + JSON.stringify(seen)); }
  assert.ok(seen.at(-1).peak < seen[0].peak / 4, 'the peak hardly changes: ' + JSON.stringify(seen));
}));

test('roughness: stored light follows the GGX formula across the ball', withGpu(async (p) => {
  const places = [0, 10, 20, 30, 45, 60, 80].map((x) => [150.5 + x, 150.5]), l = [0, 0, 1], bad = []; let first = null;
  for (const rough of [.3, .5, .7]) {
    await p.js(`T.scene({rough:${rough}},{intensity:.1})`); const got = (await p.js(`T.linear(${JSON.stringify(places)})`)).map((v) => v?.[0]);
    const want = places.map(([x, y]) => ggx(rough, onBall(x, y), l)); first ??= got[0] / want[0]; // the unit of intensity is the engine's choice: fixed once, for all
    got.forEach((g, i) => { const w = want[i] * first; if (!(Math.abs(g - w) <= Math.max(.12 * w, .002 * first))) bad.push(`rough ${rough}, ${places[i][0] - 150.5} px off the middle: ${g} instead of ${w.toFixed(5)}`); });
  }
  assert.deepEqual(bad, []);
}));

test('lighting shader: slanted light, Fresnel and the matt part have the sizes the formulas give', withGpu(async (p) => {
  const bad = [], check = (what, got, want, part) => { if (!(Math.abs(got - want) <= part * want)) bad.push(`${what}: ${got} instead of ${want.toFixed(5)}`); };
  const read = async (mat, l, at) => { await p.js(`T.scene(${JSON.stringify(mat)},{intensity:.1,direction:${JSON.stringify(l.map((c) => -c))}})`); return p.js(`T.linear(${JSON.stringify(at)})`); };
  const front = [0, 0, 1], mid = [[150.5, 150.5]], unit = (await read({ rough: .5 }, front, mid))[0][0] / ggx(.5, onBall(150.5, 150.5), front);
  for (const deg of [60, 120]) {
    const a = deg * Math.PI / 180, l = [Math.sin(a), 0, Math.cos(a)], [mx] = pixelOf([Math.sin(a / 2), 0, Math.cos(a / 2)]), at = [-24, -12, 0, 6].map((d) => [Math.floor(mx) + d + .5, 150.5]);
    for (const rough of [.4, .7]) {
      const white = await read({ rough }, l, at), black = await read({ rough, metal: 0, color: [0, 0, 0] }, l, at), red = await read({ rough, color: [1, 0, 0] }, l, at);
      at.forEach(([x, y], i) => { const b = onBall(x, y), h = norm(l.map((c, k) => c + b.v[k])), g = ggx(rough, b, l) * unit, k = (1 - dot3(b.v, h)) ** 5, name = `light ${deg} degrees aside, rough ${rough}, column ${x}`;
        check(name + ', white metal', white[i][0], g, .05); check(name + ', black plastic (4% straight on)', black[i][0], g * (.04 + .96 * k), .08); check(name + ', red metal, red', red[i][0], g, .05); if (Math.abs(red[i][1] - g * k) > .05 * g * k + .0005 * unit) bad.push(`${name}, red metal, green: ${red[i][1]} instead of ${(g * k).toFixed(5)}`); });
    }
  }
  // Lambert: colour (counted linearly) / pi * cosine, for the part of the light that is not mirrored
  const grey = .5, linear = ((grey + .055) / 1.055) ** 2.4, at = [0, 40, 80, 100].map((d) => [150.5 + d, 150.5]), matt = await read({ rough: 1, metal: 0, color: [grey, grey, grey] }, front, at);
  at.forEach(([x, y], i) => { const b = onBall(x, y), h = norm(front.map((c, k) => c + b.v[k])), F = .04 + .96 * (1 - dot3(b.v, h)) ** 5; check(`matt grey, column ${x}`, matt[i][0], unit * (linear / Math.PI * dot3(b.n, front) * (1 - F) + F * ggx(1, b, front)), .06); });
  assert.deepEqual(bad, []);
}));

test('lighting shader: the highlight sits where the mirror rule puts it and follows the light', withGpu(async (p) => {
  for (const to of [[-.5, -.4, -1], [.6, -.3, -1], [0, .7, -1]]) {
    await p.js(`T.scene({rough:.25},{direction:${JSON.stringify(to)},intensity:.05})`); const d = await see(p); let best = -1; for (let i = 0; i < d.length; i += 4) best = Math.max(best, lum(d, i));
    let n = 0, sx = 0, sy = 0; for (let i = 0; i < d.length; i += 4) if (lum(d, i) >= best * .9) { n++; sx += i / 4 % SIDE + .5; sy += Math.floor(i / 4 / SIDE) + .5; }
    const [x, y] = pixelOf(norm(norm(to.map((c) => -c)).map((c, i) => c + [0, 0, 1][i]))), off = Math.hypot(sx / n - x, sy / n - y);
    assert.ok(best > .01 && off < 5, `light towards ${to}: highlight at ${(sx / n).toFixed(1)}, ${(sy / n).toFixed(1)}, expected ${x.toFixed(1)}, ${y.toFixed(1)}`);
  }
}));

test('lighting shader: twice the light is twice the stored light, and its colour is kept', withGpu(async (p) => {
  const at = [[150.5, 150.5], [190.5, 130.5]], one = async (light) => { await p.js(`T.scene({rough:.6,metal:0,color:[.7,.7,.7]},${JSON.stringify(light)})`); return p.js(`T.linear(${JSON.stringify(at)})`); };
  const a = await one({ intensity: .4 }), b = await one({ intensity: .8 }), off = await one({ intensity: 0 }), red = await one({ intensity: .4, color: [1, 0, 0] });
  a.forEach((v, i) => { assert.ok(v[0] > .01, 'no light: ' + v); assert.ok(Math.abs(b[i][0] / v[0] - 2) < .03, `${b[i][0]} is not twice ${v[0]}`); assert.ok(off[i].slice(0, 3).every((c) => c < 1e-4), 'light without a light: ' + off[i]); assert.ok(Math.abs(red[i][0] - v[0]) < .02 * v[0] && red[i][1] < 1e-4 && red[i][2] < 1e-4, 'a red light gives ' + red[i]); });
}));

test('inspectable: the material shader and the lighting shader can be read, and the text that is read is the one that runs', withGpu(async (p) => {
  const s = await p.js(`({surface:typeof T.R.surfaceSource==='function'?T.R.surfaceSource():null,full:typeof T.R.shaderSource==='function'?T.R.shaderSource():null})`);
  assert.ok(s.surface, 'the renderer does not give out its material shader'); assert.match(s.surface, /void\s+surface\s*\(\s*inout\s+Surface/); assert.ok(s.full?.vertex && s.full?.fragment, 'the renderer does not give out its lighting shader'); assert.match(s.full.fragment, /void\s+main\s*\(/); assert.ok(s.full.fragment.includes(s.surface), 'the lighting shader does not hold the material shader');
  await p.js('T.scene({metal:0,rough:1,color:[.8,.8,.8]},{intensity:2})'); const plain = await see(p); assert.deepEqual(await p.js('(()=>{const f=T.R.shaderSource();return[G.drawn.has(f.vertex),G.drawn.has(f.fragment)]})()'), [true, true], 'the shaders that are shown are not the ones that draw'); const same = await compile(p, s.surface); assert.equal(same.ok, true, 'its own source is refused: ' + same.log); assert.equal(differ(plain, await see(p), 1), 0, 'its own source draws another picture');
  const r = await compile(p, GOOD); assert.equal(r.ok, true, r.log); assert.equal(await p.js('T.R.surfaceSource()'), GOOD); const c = dot(await see(p), 150, 150); assert.ok(c[1] > 100 && c[0] < 30, 'the new shader is not in the picture: ' + c);
  assert.ok(await p.js(`(()=>{G.drawn.clear();T.see();return[...G.drawn].some(t=>t.includes(${JSON.stringify(GOOD)}))})()`), 'the text that was given is not in a shader that draws');
}));

test('bounded parameters: a renderer given wild numbers draws the nearest allowed ones', withGpu(async (p) => {
  const look = async (mat, light = {}) => { await p.js(`T.scene(${mat},${JSON.stringify({ intensity: .3, ...light })})`); return see(p); };
  for (const [a, b] of [['{rough:0}', '{rough:1}'], ['{metal:0,color:[1,0,1]}', '{metal:1,color:[1,0,1]}'], ['{color:[1,0,1]}', '{color:[1,1,1]}']]) assert.ok(differ(await look(a), await look(b), 3) > 1000, `${a} and ${b} look the same, so equal pictures would prove nothing`);
  for (const [wild, tame] of [['{rough:50}', '{rough:1}'], ['{rough:-3}', '{rough:0}'], ['{metal:9}', '{metal:1}'], ['{metal:-9}', '{metal:0}'], ['{color:[7,-2,1]}', '{color:[1,0,1]}'], ['{rough:Infinity,metal:0}', null], ['{rough:NaN,metal:0}', null], ['{rough:"x",metal:0}', null], ['{rough:null,color:null,metal:0}', null]]) {
    const a = await look(wild); assert.ok(dot(a, 150, 150).slice(0, 3).some((v) => v > 5), wild + ' gives a black ball'); if (tame) assert.equal(differ(a, await look(tame)), 0, `${wild} is not drawn as ${tame}`);
    const v = await p.js('T.linear([[150.5,150.5],[200.5,150.5]])'); assert.ok(v.flat().every((n) => typeof n === 'number'), `${wild} stores ${JSON.stringify(v)}`);
  }
}));

test('bounded parameters: a shader that writes wild numbers cannot store endless or undefined light', withGpu(async (p) => {
  await p.js('T.scene({metal:0,color:[.8,.8,.8]},{intensity:1})'); const bad = [];
  const at = JSON.stringify([[150.5, 150.5], [200.5, 150.5]]), body = async (code) => { const r = await compile(p, `void surface(inout Surface s) { ${code} }`); assert.equal(r.ok, true, code + ': ' + r.log); return p.js(`T.linear(${at})`); };
  for (const [wild, tame] of [['s.rough = 1e20;', 's.rough = 1.0;'], ['s.rough = -1e20;', 's.rough = 0.0;'], ['s.color = vec3(1e20, -5.0, 0.5);', 's.color = vec3(1.0, 0.0, 0.5);'], ['s.metal = 40.0;', 's.metal = 1.0;'], ['s.alpha = 40.0;', 's.alpha = 1.0;']]) { const a = await body(wild), b = await body(tame), c = await body(wild.startsWith('s.rough') ? 's.rough = 0.5;' : wild.startsWith('s.color') ? 's.color = vec3(0.5);' : ''); if (!wild.startsWith('s.alpha') && !b.flat().some((v, i) => Math.abs(v - c.flat()[i]) > .01)) bad.push(tame + ' has no effect at all'); if (!a.flat().every((v, i) => typeof v === 'number' && Math.abs(v - b.flat()[i]) <= 1e-3 * Math.max(1, Math.abs(v)))) bad.push(`${wild} stores ${JSON.stringify(a)}, ${tame} ${JSON.stringify(b)}`); }
  for (const wild of ['s.rough = sqrt(-1.0 - s.rough);', 's.color = vec3(sqrt(-1.0 - s.rough));', 's.normal = vec3(0.0);', 's.normal = vec3(sqrt(-1.0 - s.rough));', 's.emit = vec3(sqrt(-1.0 - s.rough));', 's.emit = vec3(1e30);', 's.emit = vec3(-1e30);', 's.alpha = sqrt(-1.0 - s.rough);']) { const a = await body(wild); if (!a.flat().every((v) => typeof v === 'number' && v >= 0)) bad.push(`${wild} stores ${JSON.stringify(a)}`); }
  assert.deepEqual(bad, []);
}));

test('bounded parameters: a scene edit outside the range is refused with a sentence, one inside is kept and can be undone', async () => {
  const m = await import('../../../scene/model.mjs').catch((e) => assert.fail('scene/model.mjs is missing: ' + e.message)), s = m.lamp(), id = Object.keys(s.materials)[0], was = s.materials[id].rough;
  for (const value of [1.01, -.01, 1e9, NaN, Infinity, '0.5', null, [0.5]]) assert.throws(() => m.apply(s, [{ op: 'set', id, path: 'rough', value }]), (e) => e.message.length > 15 && /rough/i.test(e.message), `rough ${value} was not refused clearly`);
  const r = m.apply(s, [{ op: 'set', id, path: 'rough', value: .9 }]); assert.equal(r.scene.materials[id].rough, .9); assert.equal(s.materials[id].rough, was, 'the old scene was changed'); assert.equal(m.apply(r.scene, r.inverse).scene.materials[id].rough, was);
});

test('compile failure: the last working material stays, dot for dot, and the reason names line and word', withGpu(async (p) => {
  await p.js('T.scene({metal:0,rough:1,color:[.8,.8,.8]},{intensity:2})'); const original = await see(p); const wrong = [
    ['unknown name', 'void surface(inout Surface s) {\n  s.color = vec3(1.0, 0.0, 0.0);\n  s.rough = nothing_here;\n}', 3, /nothing_here/],
    ['wrong type', 'void surface(inout Surface s) {\n  s.color = 1;\n}', 2, /\S/],
    ['no semicolon', 'void surface(inout Surface s) {\n  s.rough = 0.5\n  s.metal = 1.0;\n}', 3, /syntax|metal|'s'/i],
    ['unknown field', 'void surface(inout Surface s) {\n\n\n  s.glitter = 1.0;\n}', 4, /glitter/],
    ['open brace', 'void surface(inout Surface s) {\n  s.rough = 0.5;', null, /\S/],
    ['no surface function', 'float other() { return 1.0; }', null, /surface/],
    ['empty', '', null, /\S/],
    ['plain words', 'make it shiny', null, /\S/]];
  const refuse = async (now, name) => { const before = await p.js('G.failed'); const text = await p.js('T.R.surfaceSource()'); for (const [what, code, line, word] of wrong) { const r = await compile(p, code); assert.equal(r.ok, false, `${what} was accepted`); assert.ok(r.log && r.log.length > 8, `${what}: no reason`); if (line) assert.match(r.log, new RegExp(`\\b(line\\s*|0:)${line}\\b`, 'i'), `${what}: line ${line} is not named in: ${r.log}`); assert.match(r.log, word, `${what}: ${r.log}`); assert.equal(differ(now, await see(p)), 0, `${what} changed the ${name} picture`); assert.equal(await p.js('T.R.surfaceSource()'), text, `${what} replaced the kept source`); } assert.ok(await p.js('G.failed') >= before + 4, 'the graphics driver never refused anything: no real compile failure was forced'); };
  await refuse(original, 'original');
  assert.equal((await compile(p, GOOD)).ok, true); const green = await see(p); assert.ok(differ(original, green) > 10000, 'the good shader changed nothing'); await refuse(green, 'edited');
  const again = await compile(p, 'void surface(inout Surface s) {\n  s.color = vec3(0.1, 0.1, 0.9);\n}'); assert.equal(again.ok, true, 'nothing works after a failure: ' + again.log); const c = dot(await see(p), 150, 150); assert.ok(c[2] > c[1] + 60, 'the repaired shader is not shown: ' + c);
  assert.equal(await p.js('T.glError()'), 0, 'a graphics error is left behind');
}));

test('compile failure: a hundred wrong tries leave nothing behind on the graphics chip', withGpu(async (p) => {
  await p.js('T.scene({metal:0},{intensity:1})'); await see(p); const count = () => p.js('T.R.stats().objects'), a = await count(); assert.equal(typeof a, 'number', 'stats() does not count objects');
  await p.js(`(()=>{for(let i=0;i<100;i++)if(T.R.compileMaterial('void surface(inout Surface s) { s.rough = no'+i+'; }').ok)throw new Error('accepted')})()`); await see(p); assert.equal(await count(), a);
  await p.js(`(()=>{for(let i=0;i<20;i++)if(!T.R.compileMaterial('void surface(inout Surface s) { s.rough = 0.'+(i+10)+'; }').ok)throw new Error('refused')})()`); await see(p); assert.ok(await count() <= a + 1, 'replaced shaders are kept: ' + a + ' to ' + await count());
}));

test('one material can have its own shader; a mistake there touches neither it nor the others', withGpu(async (p) => {
  await p.js('T.two()'); const a = await see(p), left = [90, 150], right = [210, 150]; assert.equal((await compile(p, GOOD, 'm')).ok, true); const b = await see(p);
  assert.ok(dot(b, ...left)[0] < 40 && dot(b, ...left)[1] > 80, 'the left ball did not turn green: ' + dot(b, ...left)); assert.deepEqual(dot(b, ...right), dot(a, ...right), 'the other material changed too');
  assert.equal((await compile(p, 'void surface(inout Surface s) { oops }', 'm')).ok, false); assert.equal(differ(b, await see(p)), 0);
}));

test('bounded work: loops, preprocessor lines, new inputs and very long text are refused with a reason', withGpu(async (p) => {
  // Only compiled, never drawn: an endless loop would hang the shared graphics chip.
  const f = (x) => `void surface(inout Surface s) { ${x} }`, got = [];
  for (const [what, code] of [['for', f('for (;;) { s.rough += 0.1; }')], ['while', f('while (true) { s.rough += 0.1; }')], ['do', f('do { s.rough += 0.1; } while (true);')], ['a loop split over two lines', f('fo\\\nr (;;) { s.rough += 0.1; }')], ['a define', '#define L for\n' + f('L (;;) { s.rough += 0.1; }')], ['a define behind a comment', '/**/ #define L while\n' + f('L (true) { s.rough += 0.1; }')], ['a loop between two line comments', 'void surface(inout Surface s) { // /*\n for (int i = 0; i < 3; i++) s.rough += 0.1; // */\n}'], ['a define between two line comments', '// /*\n#define MINE_A 0.5\n// */\n' + f('s.rough = MINE_A;')], ['a uniform between two line comments', '// /*\nuniform float mine;\n// */\n' + f('s.rough = mine;')], ['itself again', 'float a(float x) { return a(x); }\n' + f('s.rough = a(1.0);')], ['a uniform', 'uniform float mine;\n' + f('s.rough = mine;')], ['its own main', f('') + '\nvoid main() {}'], ['discard', f('discard;')], ['200000 characters', f('s.rough = 0.5;' + ' '.repeat(200000))]]) { const r = await compile(p, code); if (r.ok !== false || !(r.log?.length > 8)) got.push(`${what}: ${JSON.stringify(r)}`); }
  assert.deepEqual(got, [], 'accepted, or refused without a reason');
}));

test('after a loss of the graphics chip the edited material is back, and a try in between is refused, not lost', withGpu(async (p) => {
  await p.js('T.scene({metal:0,rough:1,color:[.8,.8,.8]},{intensity:2})'); assert.equal((await compile(p, GOOD)).ok, true); await see(p); await compile(p, GOOD); const a = await see(p), during = await p.js('T.lose()');
  assert.equal(during.ok, false, 'a shader was accepted without a chip'); assert.ok(during.log.length > 8); assert.equal(differ(a, await see(p), 1), 0, 'the edited material did not come back'); assert.equal(await p.js('T.R.surfaceSource()'), GOOD);
}));

// ---- The workspace, used as a person does: real clicks and keys, dots of real screenshots
function unpng(b) { let o = 8, w, h, c; const parts = []; while (o < b.length) { const n = b.readUInt32BE(o), k = b.toString('latin1', o + 4, o + 8), d = b.subarray(o + 8, o + 8 + n); if (k === 'IHDR') { w = d.readUInt32BE(0); h = d.readUInt32BE(4); c = d[9] === 6 ? 4 : 3; assert.equal(d[8], 8); } if (k === 'IDAT') parts.push(d); o += n + 12; } const raw = inflateSync(Buffer.concat(parts)), s = w * c, out = Buffer.alloc(w * h * 4, 255), line = Buffer.alloc(s); let prev = Buffer.alloc(s); for (let y = 0; y < h; y++) { const t = raw[y * (s + 1)]; for (let i = 0; i < s; i++) { const a = i >= c ? line[i - c] : 0, u = prev[i], q = i >= c ? prev[i - c] : 0, e = a + u - q, pa = Math.abs(e - a), pb = Math.abs(e - u), pc = Math.abs(e - q); line[i] = raw[y * (s + 1) + 1 + i] + [0, a, u, a + u >> 1, pa <= pb && pa <= pc ? a : pb <= pc ? u : q][t]; } prev = Buffer.from(line); for (let x = 0; x < w; x++) for (let k = 0; k < 3; k++) out[(y * w + x) * 4 + k] = line[x * c + k]; } return out; }
async function workspace() {
  const p = await open('ui.html'); const find = (name) => p.js(`(()=>{const n=${JSON.stringify(name)},own=e=>(e.getAttribute('aria-label')||e.textContent||'').trim(),l=/^(input)?[#.\\[]/.test(n)?[...document.querySelectorAll(n)]:[...document.querySelectorAll('button,input,textarea,[role=tab]')].filter(e=>own(e)===n),e=l.find(e=>e.getClientRects().length);if(!e)return null;e.scrollIntoView({block:'center'});const b=e.getBoundingClientRect();return{x:b.x+b.width/2,y:b.y+b.height/2}})()`);
  const mouse = (type, x, y) => p.cmd('Input.dispatchMouseEvent', { type, x, y, button: 'left', clickCount: 1 });
  p.click = async (name) => { const r = await find(name); assert.ok(r, 'a person finds no control called ' + name); await mouse('mousePressed', r.x, r.y); await mouse('mouseReleased', r.x, r.y); await wait(300); };
  p.key = async (key, code) => { for (const type of ['rawKeyDown', 'keyUp']) await p.cmd('Input.dispatchKeyEvent', { type, key, code: key, windowsVirtualKeyCode: code }); await wait(200); };
  p.panel = () => p.js('document.getElementById("sc-panel")?.innerText||document.body.innerText');
  // The picture without its toolbar, once it stands still
  p.shot = async () => { const c = await p.js(`(()=>{const b=(document.querySelector('.sc-canvas')||document.querySelector('canvas')).getBoundingClientRect();return{x:Math.round(b.x+b.width*.05),y:Math.round(b.y+b.height*.1),width:Math.round(b.width*.9),height:Math.round(b.height*.85),scale:1}})()`); let a = null; for (let i = 0; i < 30; i++) { await wait(300); const b = unpng(Buffer.from((await p.cmd('Page.captureScreenshot', { format: 'png', clip: c })).data, 'base64')); if (a && a.length === b.length && differ(a, b, 2) === 0) return b; a = b; } assert.fail('the picture never stands still'); };
  p.write = async (text) => { await p.click('.sc-code'); await p.js('document.querySelector(".sc-code").select()'); await p.cmd('Input.insertText', { text }); };
  await wait(1500); return p;
}

test('workspace: a person moves Roughness of the shade and the picture and the scene follow', async () => {
  const p = await workspace(); try {
    await p.js(`(()=>{const e=[...document.querySelectorAll('.sc-tree .sc-row')].find(e=>e.textContent.trim()==='Shade');if(!e)throw new Error('no row Shade in the list');e.scrollIntoView({block:'center'});e.setAttribute('data-a04','')})()`); await p.click('[data-a04]');
    await p.click('input[type=range][aria-label="Roughness"]'); const rough = () => p.js(`(()=>{const s=T.ui.getScene();return s.materials[s.objects.o11.mat].rough})()`);
    await p.key('Home', 36); assert.equal(await rough(), 0); const smooth = await p.shot(); await p.key('End', 35); assert.equal(await rough(), 1); const matt = await p.shot();
    const n = differ(smooth, matt, 6); assert.ok(n > 500, `only ${n} dots changed between roughness 0 and 1`);
    // The change is on the shade: most changed dots are dots that change too when the shade is hidden.
    const eye = await p.js(`(()=>{const s=T.ui.getScene();return'[data-k=eye'+Object.keys(s.objects).find(k=>s.objects[k].name==='Shade')+']'})()`); await p.click(eye); const gone = await p.shot(), at = (a, b, i, e) => [0, 1, 2].some((k) => Math.abs(a[i + k] - b[i + k]) > e); let on = 0;
    for (let i = 0; i < matt.length; i += 4) if (at(smooth, matt, i, 6) && (at(matt, gone, i, 2) || at(smooth, gone, i, 2))) on++;
    assert.ok(on > n * .6, `only ${on} of ${n} changed dots belong to the shade`); assert.equal(await p.js('T.error'), '');
  } finally { await p.close(); }
});

test('workspace: a wrong shader in Advanced is explained, changes nothing, and the material can be restored', async () => {
  const p = await workspace(); try {
    await p.click('#sc-tab-tools'); await p.click('[data-k=tooladvanced]'); const first = await p.shot(), source = await p.js('document.querySelector(".sc-code")?.value'); assert.match(source || '', /void\s+surface/, 'no shader to read in Advanced');
    await p.write('void surface(inout Surface s) {\n  s.rough = nothing_here;\n}'); await p.click('Try it'); const said = await p.panel(); assert.match(said, /nothing_here/); assert.match(said, /line 2/i); assert.equal(differ(first, await p.shot(), 3), 0, 'the wrong shader changed the picture');
    await p.write(GOOD); await p.click('Try it'); const green = await p.shot(); assert.ok(differ(first, green, 6) > 5000, 'the good shader is not in the picture'); assert.doesNotMatch(await p.panel(), /nothing_here/, 'the old reason is still shown');
    await p.write('void surface(inout Surface s) { oops }'); await p.click('Try it'); assert.equal(differ(green, await p.shot(), 3), 0, 'a mistake lost the last good shader');
    await p.click('Back to the original'); const n = differ(first, await p.shot(), 3); assert.ok(n < 50, `the original did not come back: ${n} dots differ`); assert.equal(await p.js('document.querySelector(".sc-code").value'), source); assert.equal(await p.js('T.error'), '');
  } finally { await p.close(); }
});

test('workspace: a person can read the lighting shader too, not only the surface part', async () => {
  const p = await workspace(); try {
    await p.click('#sc-tab-tools'); await p.click('[data-k=tooladvanced]'); await p.js(`document.querySelectorAll('#sc-panel details').forEach(d=>d.open=true)`);
    const code = await p.js(`[...document.querySelectorAll('.sc-root :is(textarea,pre,code)')].map(e=>e.value||e.textContent)`), flat = (t) => t.replace(/\s+/g, ' ').trim(), sent = (await p.js('G.sent')).filter((t) => /struct\s+Surface/.test(t)).map(flat);
    assert.ok(sent.length, 'no lighting shader was given to the graphics chip'); const shown = code.filter((c) => /void\s+main\s*\(/.test(c));
    assert.ok(shown.length, `Advanced shows ${code.length} piece(s) of source (${code.map((c) => c.length)} characters) and none of them is the lighting shader`);
    assert.ok(shown.some((c) => flat(c).length > 500 && sent.some((t) => t.includes(flat(c)))), 'the lighting shader that is shown is not the one that runs');
  } finally { await p.close(); }
});

// Colour depth: the format that is shown is the one really stored, in the picture and in saved files. The same fine gradient is drawn in
// 8 and in 16 bits, and what a device cannot do is said and not hidden.
// Run: node --test tests/scene/accept/18.test.mjs
// Expected values come from the sRGB curve, from the number formats (8-bit integer, half float) and from the PNG standard. What the engine
// really draws into is read from WebGL itself at every draw call, and files are read by a PNG reader of this test, not by the engine's.
// A missing module or a missing Chrome is a failure, never a skip.
import test, { before, after } from 'node:test'; import assert from 'node:assert/strict';
import { spawn } from 'node:child_process'; import { createServer } from 'node:http'; import { inflateSync } from 'node:zlib';
import { mkdtemp, readFile, rm } from 'node:fs/promises'; import { tmpdir } from 'node:os'; import { join, resolve, sep } from 'node:path';

const ROOT = resolve(import.meta.dirname, '../../..'), SCENE = join(ROOT, 'scene') + sep, rest = (ms) => new Promise((f) => setTimeout(f, ms));
const N = 256, LO = 100, HI = 108;   // N strips, one pixel wide, from sRGB 100 to 108 of 255: 9 tones in 8 bits, N tones in 16 bits
const ramp = Array.from({ length: N }, (_, i) => (LO + (HI - LO) * i / (N - 1)) / 255);
const linear = (c) => c <= .04045 ? c / 12.92 : ((c + .055) / 1.055) ** 2.4, encoded = (v) => v <= .0031308 ? v * 12.92 : 1.055 * v ** (1 / 2.4) - .055;
const half = (v) => { const u = 2 ** (Math.floor(Math.log2(v)) - 10); return Math.round(v / u) * u; }, ulp = (v) => 2 ** (Math.floor(Math.log2(v)) - 10);
const kinds = (a) => new Set(a).size, bitsOf = (name) => ({ rgba8: 8, srgb8: 8, rgba16f: 16, rgba32f: 32 })[name];

// ---- The pages under test. Both watch what WebGL draws into, and ?nofloat, ?half and ?nogl take abilities away as a weaker device would.
const WATCH = `
const T = globalThis.T = { errors: [], drawn: {}, into: {}, reads: {}, files: [] }; addEventListener('error', (e) => T.errors.push(e.message)); addEventListener('unhandledrejection', (e) => T.errors.push(String(e.reason && e.reason.stack || e.reason)));
const G = WebGL2RenderingContext.prototype, q = location.search, gone = q.includes('nofloat') ? ['EXT_color_buffer_float', 'EXT_color_buffer_half_float', 'EXT_float_blend'] : q.includes('half') ? ['EXT_color_buffer_float', 'EXT_float_blend'] : [];
if (gone.length) { const g = G.getExtension, s = G.getSupportedExtensions; G.getExtension = function (n) { return gone.some((x) => x.toLowerCase() === String(n).toLowerCase()) ? null : g.call(this, n); }; G.getSupportedExtensions = function () { return (s.call(this) || []).filter((x) => !gone.includes(x)); }; }
if (q.includes('nogl')) { const g = HTMLCanvasElement.prototype.getContext; HTMLCanvasElement.prototype.getContext = function (k, ...a) { return /webgl/.test(k) ? null : g.call(this, k, ...a); }; }
const real = (gl, side = gl.DRAW_FRAMEBUFFER) => { if (gl.isContextLost()) return 'lost'; if (!gl.getParameter(side === gl.DRAW_FRAMEBUFFER ? gl.DRAW_FRAMEBUFFER_BINDING : gl.READ_FRAMEBUFFER_BINDING)) return 'canvas' + gl.getParameter(gl.RED_BITS); const f = (p) => gl.getFramebufferAttachmentParameter(side, gl.COLOR_ATTACHMENT0, p); if (!f(gl.FRAMEBUFFER_ATTACHMENT_OBJECT_TYPE)) return 'none'; const bits = f(gl.FRAMEBUFFER_ATTACHMENT_RED_SIZE), type = f(gl.FRAMEBUFFER_ATTACHMENT_COMPONENT_TYPE); return (type === gl.FLOAT ? 'rgba' + bits + 'f' : (f(gl.FRAMEBUFFER_ATTACHMENT_COLOR_ENCODING) === gl.SRGB ? 'srgb' : 'rgba') + bits); };
for (const n of ['drawElements', 'drawElementsInstanced', 'drawArrays', 'drawArraysInstanced']) { const f = G[n]; G[n] = function (...a) { const k = (n.startsWith('drawE') ? 'mesh ' : 'full ') + real(this); T.drawn[k] = (T.drawn[k] || 0) + 1; if (k.startsWith('mesh ')) T.into[k.slice(5)] = { f: this.getParameter(this.DRAW_FRAMEBUFFER_BINDING), v: [...this.getParameter(this.VIEWPORT)] }; return f.apply(this, a); }; }
// where finished pixels are fetched from, and the untouched call for the test's own reading
const fetchPixels = G.readPixels; G.readPixels = function (...a) { const k = real(this, this.READ_FRAMEBUFFER); T.reads[k] = (T.reads[k] || 0) + a[2] * a[3]; return fetchPixels.apply(this, a); };
T.b64 = (a) => { let s = ''; for (let i = 0; i < a.length; i += 32768) s += String.fromCharCode(...a.subarray(i, i + 32768)); return btoa(s); };
// what this browser can really store, found out without the engine: draw a value, read it back
T.probe = () => { const c = document.createElement('canvas'), gl = c.getContext('webgl2'); if (!gl) return null; for (const n of ['EXT_color_buffer_float', 'EXT_color_buffer_half_float']) gl.getExtension(n); const out = {};
  for (const [k, f] of [['rgba8', gl.RGBA8], ['srgb8', gl.SRGB8_ALPHA8], ['rgba16f', gl.RGBA16F], ['rgba32f', gl.RGBA32F]]) { const t = gl.createTexture(), b = gl.createFramebuffer(); gl.bindTexture(gl.TEXTURE_2D, t); gl.texStorage2D(gl.TEXTURE_2D, 1, f, 2, 2); gl.bindFramebuffer(gl.FRAMEBUFFER, b); gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, t, 0); const ok = gl.checkFramebufferStatus(gl.FRAMEBUFFER) === gl.FRAMEBUFFER_COMPLETE; let value = null; if (ok && k.endsWith('f')) { gl.clearColor(4.00390625, 0, 0, 1); gl.clear(gl.COLOR_BUFFER_BIT); const v = new Float32Array(4); gl.readPixels(0, 0, 1, 1, gl.RGBA, gl.FLOAT, v); value = v[0]; } out[k] = { ok, value }; while (gl.getError()); }
  gl.getExtension('WEBGL_lose_context')?.loseContext(); return out; };
`;
const PAGE = WATCH + `
const canvas = document.getElementById('c'); let R, gl;
const CAM = { eye: [0, 0, 4], target: [0, 0, 0], up: [0, 1, 0], fov: 2 * Math.atan(.5) }, ID = [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1];
const quad = (x0, x1) => ({ pos: new Float32Array([x0, -2, 0, x1, -2, 0, x1, 2, 0, x0, 2, 0]), nor: new Float32Array([0, 0, 1, 0, 0, 1, 0, 0, 1, 0, 0, 1]), uv: new Float32Array([0, 0, 1, 0, 1, 1, 0, 1]), idx: new Uint32Array([0, 1, 2, 0, 2, 3]), groups: [{ start: 0, count: 6, mat: 'm' }] });
T.start = async () => { const { createRenderer } = await import('/scene/gl.mjs'); R = createRenderer(canvas, {}); if (!R) throw new Error('createRenderer gave no renderer: no WebGL2'); gl = canvas.getContext('webgl2'); canvas.style.width = canvas.style.height = '${N}px'; if (R.resize) R.resize(${N}, ${N}, 1); else canvas.width = canvas.height = ${N}; return R.capabilities(); };
// strips side by side that only give off their own colour
T.strips = (colors, emit = 1, alpha = 1) => { const n = colors.length, mats = {}; R.setScene(colors.map((c, i) => { mats['m' + i] = { color: [c, c, c], alpha, metal: 0, rough: 1, ior: 1, emit, double: true }; const m = quad(-2 + 4 * i / n, -2 + 4 * (i + 1) / n); m.groups[0].mat = 'm' + i; return { id: 's' + i, mesh: m, mat: 'm' + i, matrix: ID }; }), mats, {}, { lights: [], intensity: 0 }); };
const O = { mode: 'solid', aa: 'off', tone: false, dither: false, background: [0, 0, 0, 1] };
T.draw = (o) => { T.drawn = {}; R.render(CAM, { ...O, ...o }); const drawn = T.drawn, s = R.stats(), p = R.readPixel(${N / 2}, ${N / 2}); return { drawn, stats: s.target, stage: p && p.stage, error: gl.getError() }; };
T.row = (o, n) => { R.render(CAM, { ...O, ...o }); return Array.from({ length: n }, (_, i) => R.readPixel((i + .5) * ${N} / n, ${N / 2}).linear[0]); };
// the red bytes or floats in the engine's own buffer, fetched by this test and not through the engine
T.raw = (o, name) => { T.into = {}; R.render(CAM, { ...O, ...o }); const b = T.into[name]; if (!b || !b.f) return null; const old = gl.getParameter(gl.READ_FRAMEBUFFER_BINDING), pack = gl.getParameter(gl.PIXEL_PACK_BUFFER_BINDING), deep = name.endsWith('f'), [x, y, w, h] = b.v, d = deep ? new Float32Array(w * 4) : new Uint8Array(w * 4); gl.bindBuffer(gl.PIXEL_PACK_BUFFER, null); gl.bindFramebuffer(gl.READ_FRAMEBUFFER, b.f); fetchPixels.call(gl, x, y + (h >> 1), w, 1, gl.RGBA, deep ? gl.FLOAT : gl.UNSIGNED_BYTE, d); const error = gl.getError(); gl.bindFramebuffer(gl.READ_FRAMEBUFFER, old); gl.bindBuffer(gl.PIXEL_PACK_BUFFER, pack); return { w, error, red: Array.from({ length: w }, (_, i) => d[i * 4]) }; };
T.take = (o, c) => { R.render(CAM, { ...O, ...o }); T.drawn = {}; T.reads = {}; const p = R.capture({ w: ${N}, h: ${N}, options: { dither: false }, ...c }); if (!p) return null; T.last = p; return { w: p.width, h: p.height, depth: p.depth, stored: p.stored, rendered: p.rendered, size: p.data.BYTES_PER_ELEMENT, data: T.b64(new Uint8Array(p.data.buffer, p.data.byteOffset, p.data.byteLength)), drawn: T.drawn, reads: T.reads, error: gl.getError() }; };
T.file = async (depth) => { const { encodePNG } = await import('/scene/codec.mjs'), p = T.last; return T.b64(encodePNG(p.data, p.width, p.height, { depth })); };
T.shown = async (b) => { const i = new Image(); i.src = 'data:image/png;base64,' + b; await i.decode(); const c = document.createElement('canvas'); c.width = i.width; c.height = i.height; const x = c.getContext('2d', { willReadFrequently: true }); x.drawImage(i, 0, 0); return [...x.getImageData(0, 0, c.width, 1).data].filter((_, k) => k % 4 === 0); };
T.lose = async () => { const e = gl.getExtension('WEBGL_lose_context'), wait = (n) => new Promise((f) => canvas.addEventListener(n, f, { once: true })), nap = () => new Promise((f) => setTimeout(f, 50)); let w = wait('webglcontextlost'); e.loseContext(); await w; await nap(); w = wait('webglcontextrestored'); e.restoreContext(); await w; await nap(); };
T.ready = true;`;
const UI = WATCH + `
T.start = async () => { const { openScene } = await import('/scene/ui.mjs'), { lamp } = await import('/scene/model.mjs');
  T.ui = openScene(document.getElementById('root'), { scene: structuredClone(lamp()), save: async () => ({ revision: 1 }), exportFile: async (f) => { T.files.push({ name: f.name, bytes: T.b64(new Uint8Array(f.bytes)) }); return true; }, importFile: async () => null, artifactTexture: async () => null }); return true; };
const shown = (e) => e && e.getClientRects().length > 0, named = (e) => (e.getAttribute('aria-label') || e.textContent || '').trim(), words = (e) => named(e.closest('label') || e) + ' ' + (e.labels?.[0]?.textContent || '');
const nap = (ms = 300) => new Promise((f) => setTimeout(f, ms)), button = (re) => [...document.querySelectorAll('button,[role=tab],[role=menuitem]')].find((e) => shown(e) && re.test(named(e)));
const press = async (re) => { const b = button(re); if (!b) throw new Error('no visible button ' + re + '; there are: ' + [...document.querySelectorAll('button')].filter(shown).map(named).join(', ')); b.click(); await nap(); };
T.advanced = async () => { if (button(/^All tools$/)) await press(/^All tools$/); if (!button(/^Advanced/)) await press(/^(All )?Tools$/); await press(/^Advanced/); };
const choice = () => [...document.querySelectorAll('select')].find((e) => shown(e) && /colou?r depth|bit depth|bits/i.test(words(e)));
T.info = () => { const e = choice(), s = /Stored as\\s*([^\\n]+)/.exec(document.getElementById('root').innerText); if (!e) return { missing: true, stored: s && s[1].trim(), drawn: T.drawn }; const box = e.closest('aside,[role=tabpanel],[role=dialog]') || e.parentNode.parentNode; return { drawn: T.drawn, value: e.value, disabled: e.disabled, options: [...e.options].map((o) => ({ value: o.value, text: o.textContent, disabled: o.disabled })), stored: s && s[1].trim(), text: box.innerText }; };
T.choose = async (v) => { const e = choice(); T.drawn = {}; e.value = v; e.dispatchEvent(new Event('change', { bubbles: true })); await nap(800); return T.drawn; };
T.export = async (deep) => { T.files = []; await press(/^Export$/); await press(/^Picture/); const d = [...document.querySelectorAll('[role=dialog],dialog')].filter(shown).at(-1); if (!d) throw new Error('no dialog for a picture');
  const box = [...d.querySelectorAll('input[type=checkbox]')].find((e) => /16.?bit/i.test(words(e))), w = [...d.querySelectorAll('input[type=number]')][0]; if (w) { w.value = 320; w.dispatchEvent(new Event('change', { bubbles: true })); } const said = d.innerText, state = box ? { disabled: box.disabled } : null; if (deep && box && !box.disabled && !box.checked) box.click(); if (!deep && box && box.checked) box.click(); T.drawn = {}; T.reads = {};
  [...d.querySelectorAll('button')].find((e) => named(e) === 'Export').click(); for (let i = 0; i < 150 && !T.files.length; i++) await nap(100); await nap(200); return { box: state, dialog: said, after: document.body.innerText, file: T.files[0] || null, drawn: T.drawn, reads: T.reads }; };
T.ready = true;`;
const html = (js, body) => `<!doctype html><html lang="en"><meta charset="utf-8"><title>18</title><link rel="stylesheet" href="/scene/scene.css"><link rel="stylesheet" href="/page.css"><body>${body}<script type="module" src="${js}"></script></body></html>`;
const FILES = { '/': [html('/page.mjs', '<canvas id="c"></canvas>'), 'text/html'], '/ui': [html('/ui.mjs', '<div id="root"></div>'), 'text/html'], '/page.mjs': [PAGE, 'text/javascript'], '/ui.mjs': [UI, 'text/javascript'],
  '/page.css': ['html,body{margin:0;height:100%}#root{height:100vh}body{--bg:#fbf8f1;--side:#f0eadd;--card:#fff;--text:#1e2126;--muted:#5b5f67;--line:#1e212617;--accent:#ffc53d;--on-accent:#1b1d21;--focus:#00798f}', 'text/css'] };

let server, base, chrome, home, failed = null; const tabs = [];
async function begin() {
  server = createServer(async (q, a) => { const path = decodeURIComponent(new URL(q.url, 'http://x').pathname); try { if (FILES[path]) { a.writeHead(200, { 'content-type': FILES[path][1], 'cache-control': 'no-store' }); a.end(FILES[path][0]); return; } const f = resolve(ROOT, '.' + path); if (!f.startsWith(SCENE) || !/\.(mjs|css)$/.test(f)) throw 0; const b = await readFile(f); a.writeHead(200, { 'content-type': f.endsWith('.css') ? 'text/css' : 'text/javascript', 'cache-control': 'no-store' }); a.end(b); } catch { a.writeHead(404); a.end(); } });
  await new Promise((f) => server.listen(0, '127.0.0.1', f)); base = `http://127.0.0.1:${server.address().port}`;
  home = await mkdtemp(join(tmpdir(), 'denbox-accept18-'));
  chrome = spawn(process.env.CHROME || '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', ['--headless=new', '--use-mock-keychain', '--password-store=basic', `--user-data-dir=${home}`, '--remote-debugging-port=0', '--no-first-run', '--no-default-browser-check', '--disable-background-networking', '--disable-sync', '--disable-extensions', '--force-color-profile=srgb', '--force-device-scale-factor=1', '--window-size=1280,860', 'about:blank'], { stdio: ['ignore', 'ignore', 'pipe'] });
  const ws = await new Promise((ok, no) => { let t = ''; const late = setTimeout(() => no(new Error('Chrome did not start: ' + t)), 30000); chrome.on('error', no); chrome.stderr.on('data', (d) => { t += d; const m = /ws:\/\/\S+/.exec(t); if (m) { clearTimeout(late); ok(m[0]); } }); chrome.once('exit', () => no(new Error('Chrome ended: ' + t))); });
  chrome.at = `http://${new URL(ws).host}`;
}
async function tab(path) {
  if (failed) throw new Error('Headless Chrome is needed for this test and did not run: ' + failed.message);
  const x = await (await fetch(chrome.at + '/json/new?' + encodeURIComponent('about:blank'), { method: 'PUT' })).json(), sock = new WebSocket(x.webSocketDebuggerUrl); await new Promise((f, g) => { sock.onopen = f; sock.onerror = () => g(new Error('no connection to the tab')); });
  let id = 0; const wait = new Map(), said = []; sock.onmessage = (e) => { const m = JSON.parse(e.data); if (m.id) { wait.get(m.id)?.(m); wait.delete(m.id); } else if (m.method === 'Runtime.exceptionThrown') said.push(m.params.exceptionDetails.exception?.description || m.params.exceptionDetails.text); };
  const send = (method, params = {}) => new Promise((f, g) => { const n = ++id, late = setTimeout(() => { wait.delete(n); g(new Error(method + ' had no answer in 90 s')); }, 90000); wait.set(n, (m) => { clearTimeout(late); f(m); }); sock.send(JSON.stringify({ id: n, method, params })); });
  const js = async (code) => { const m = await send('Runtime.evaluate', { expression: code, awaitPromise: true, returnByValue: true }); if (m.error || m.result.exceptionDetails) throw new Error((m.error?.message || m.result.exceptionDetails.exception?.description || m.result.exceptionDetails.text) + (said.length ? '\n' + said.join('\n') : '')); return m.result.result.value; };
  await send('Runtime.enable'); await send('Page.enable'); await send('Emulation.setEmulatedMedia', { features: [{ name: 'prefers-reduced-motion', value: 'reduce' }] }); await send('Page.navigate', { url: base + path }); tabs.push(sock);
  const end = Date.now() + 20000; while (!(await js('!!(globalThis.T && T.ready)').catch(() => false))) { if (Date.now() > end) throw new Error('The test page did not start: ' + said.join('\n')); await rest(50); }
  const t = { js, close: () => sock.close() }; try { t.cap = await js('T.start()'); } catch (e) { throw new Error((path.startsWith('/ui') ? 'scene/ui.mjs with openScene' : 'scene/gl.mjs with createRenderer(canvas, opts)') + ' is missing or does not start: ' + e.message); } if (path.startsWith('/ui')) await rest(900); return t;
}
before(async () => { try { await begin(); } catch (e) { failed = e; } });
after(async () => {
  tabs.forEach((s) => s.close()); server?.closeAllConnections(); server?.close();
  if (chrome?.pid && chrome.exitCode === null && chrome.signalCode === null) { const end = new Promise((f) => chrome.once('exit', f)); chrome.kill('SIGTERM'); await Promise.race([end, rest(5000)]); if (chrome.exitCode === null && chrome.signalCode === null) { chrome.kill('SIGKILL'); await end; } }
  if (home && home.startsWith(tmpdir()) && home.includes('denbox-accept18-')) await rm(home, { recursive: true, force: true, maxRetries: 5, retryDelay: 200 });
});
const pages = {}, page = (path = '/') => pages[path] ||= tab(path), J = JSON.stringify;
const take = async (t, o, c) => { const p = await t.js(`T.take(${J(o)},${J(c)})`); assert.ok(p, 'capture() gave nothing'); const b = new Uint8Array(Buffer.from(p.data, 'base64')); p.d = p.size === 2 ? new Uint16Array(b.buffer) : b; p.red = Array.from({ length: p.w }, (_, x) => p.d[(3 * p.w + x) * 4]); return p; };

/** A PNG read by the standard (RGBA or RGB, 8 or 16 bits, not interlaced). */
function readPNG(b) {
  assert.equal(b.subarray(0, 8).toString('hex'), '89504e470d0a1a0a', 'this is no PNG'); let at = 8, idat = []; while (at < b.length) { const n = b.readUInt32BE(at); if (b.toString('latin1', at + 4, at + 8) === 'IDAT') idat.push(b.subarray(at + 8, at + 8 + n)); at += n + 12; }
  const w = b.readUInt32BE(16), h = b.readUInt32BE(20), bits = b[24], parts = { 2: 3, 6: 4 }[b[25]]; assert.ok(parts, 'colour type ' + b[25]); const bpp = parts * bits / 8, row = w * bpp, raw = inflateSync(Buffer.concat(idat)); assert.equal(raw.length, (row + 1) * h, `the pixels in the file do not fit ${bits} bits a channel`);
  const out = new Uint8Array(row * h); for (let y = 0; y < h; y++) { const f = raw[y * (row + 1)]; for (let x = 0; x < row; x++) { const i = y * row + x, a = x >= bpp ? out[i - bpp] : 0, u = y ? out[i - row] : 0, c = y && x >= bpp ? out[i - row - bpp] : 0, p = a + u - c, A = Math.abs(p - a), U = Math.abs(p - u), C = Math.abs(p - c); out[i] = raw[y * (row + 1) + 1 + x] + [0, a, u, a + u >> 1, A <= U && A <= C ? a : U <= C ? u : c][f]; } }
  const n = w * h * parts, v = new Uint16Array(n); for (let i = 0; i < n; i++) v[i] = bits === 16 ? out[i * 2] << 8 | out[i * 2 + 1] : out[i]; return { w, h, bits, parts, v };
}
/** Share of the samples that 8 bits could not hold. */
const beyond8 = (p) => { let n = 0, all = 0; for (let i = 0; i < p.v.length; i++) if (i % p.parts < 3 && p.v[i] && p.v[i] < 65535) { all++; n += p.v[i] % 257 !== 0; } return all ? n / all : 0; };

const meshes = (drawn) => Object.keys(drawn).filter((k) => k.startsWith('mesh ')).map((k) => k.slice(5));
/** Does a sentence on the page say that a colour depth is not to be had here? */
const told = (text) => text.split(/[\n.]+/).some((s) => /\bbits?\b|float|colou?r depth/i.test(s) && /not (supported|available|possible|offered)|unsupported|unavailable|cannot|can't|\bonly\b/i.test(s));

test('the capability report says what this browser can store, and no more', async (c) => {
  for (const path of ['/', '/?half', '/?nofloat']) { const t = await page(path), own = await t.js('T.probe()'); c.diagnostic(`${path}: found ${J(own)}; reported floatTargets ${t.cap.floatTargets} ${J(t.cap.formats)}`);
    assert.equal(t.cap.floatTargets, own.rgba16f.ok, `${path}: floatTargets is ${t.cap.floatTargets}, drawing into RGBA16F ${own.rgba16f.ok ? 'works' : 'does not work'}`); if (own.rgba16f.ok) assert.equal(own.rgba16f.value, 4.00390625); assert.deepEqual(Object.keys(t.cap.formats || {}).filter((k) => own[k]).sort(), Object.keys(own).sort(), `${path}: the report leaves formats out`);
    for (const [k, v] of Object.entries(t.cap.formats)) { assert.ok(own[k], `${path}: ${k} is reported, but this test cannot check it`); assert.equal(!!v.ok, own[k].ok, `${path}: ${k} is reported as ${v.ok}`); if (v.bits !== undefined) assert.equal(v.bits, v.ok ? bitsOf(k) : 0, `${path}: ${k} is reported with ${v.bits} bits`); } }
  assert.equal((await page('/')).cap.floatTargets, true, 'this machine should offer 16-bit targets, or the comparison proves nothing'); assert.equal((await page('/?nofloat')).cap.floatTargets, false, 'the weaker device was not simulated');
});

test('the render target: what is reported is what WebGL really draws into, in every edge mode', async (c) => {
  const t = await page(); await t.js(`T.strips([.4,.6])`);
  for (const [target, want] of [['8', 8], ['16f', 16]]) for (const aa of ['off', 'msaa', 'supersample']) { const r = await t.js(`T.draw(${J({ target, aa })})`), real = Object.keys(r.drawn).filter((k) => k.startsWith('mesh ')).map((k) => k.slice(5)); c.diagnostic(`${target}, ${aa}: reported ${r.stats}, readPixel ${r.stage?.target} ${r.stage?.bits} bits, WebGL ${J(r.drawn)}`);
    assert.equal(r.error, 0); assert.ok(real.includes(r.stats), `target ${target}, ${aa}: stats() says ${r.stats}, but the meshes went into ${real}`); assert.equal(bitsOf(r.stats), want, `target ${target} gave ${r.stats}`); assert.equal(r.stage?.target, r.stats, 'readPixel names another target than stats()'); assert.equal(r.stage?.bits, want, 'readPixel names the wrong precision');
    if (want === 8) assert.ok(!real.some((k) => k.endsWith('f')), 'the 8-bit mode still draws meshes into ' + real); assert.ok(r.drawn['full canvas8'] || r.drawn['mesh canvas8'], 'nothing reached the 8-bit canvas'); assert.match(r.stage.output, /\b8 bit/, 'the precision of the screen output is not told: ' + r.stage.output); }
});

test('the same gradient in 8 bits and in the 16-bit buffer: 9 steps against what a half float can tell apart', async (c) => {
  const t = await page(), lin = ramp.map(linear); await t.js(`T.strips(${J(ramp)})`); const low = await t.js(`T.row({target:'8'},${N})`), high = await t.js(`T.row({target:'16f'},${N})`), can = kinds(lin.map(half)), worst = (a) => Math.max(...a.map((v, i) => Math.abs(v - lin[i])));
  c.diagnostic(`stored tones: 8 bits ${kinds(low)}, 16f ${kinds(high)}, a half float can hold ${can}; largest error ${worst(low).toExponential(2)} and ${worst(high).toExponential(2)} of linear light`);
  assert.ok(Math.abs(kinds(low) - (HI - LO + 1)) <= 1, `the 8-bit buffer holds ${kinds(low)} tones, it should be about ${HI - LO + 1}`); assert.ok(kinds(high) >= can * .9 && kinds(high) <= can * 1.1, `the 16-bit buffer holds ${kinds(high)} tones, a half float ${can}`);
  low.forEach((v, i) => assert.ok(Math.abs(encoded(v) * 255 - ramp[i] * 255) <= 1, `8 bits, strip ${i}: ${encoded(v) * 255} instead of ${ramp[i] * 255}`)); high.forEach((v, i) => assert.ok(Math.abs(v - lin[i]) <= ulp(lin[i]) * 1.01, `16f, strip ${i}: ${v} instead of ${lin[i]}`)); for (let i = 1; i < N; i++) assert.ok(high[i] >= high[i - 1], `the gradient turns back at strip ${i}`);
});

test('the same gradient read by this test out of the buffer itself: bytes 100 to 108, and half floats in between', async (c) => {
  const t = await page(), lin = ramp.map(linear); await t.js(`T.strips(${J(ramp)})`); const low = await t.js(`T.raw({target:'8'},'srgb8')`), high = await t.js(`T.raw({target:'16f'},'rgba16f')`);
  for (const [r, name] of [[low, 'srgb8'], [high, 'rgba16f']]) { assert.ok(r, `no mesh was drawn into ${name}`); assert.equal(r.error, 0); assert.equal(r.w, N, 'the buffer has another width than the picture'); }
  c.diagnostic(`8 bits: ${[...new Set(low.red)].join(' ')}; 16f: ${kinds(high.red)} tones from ${Math.min(...high.red)} to ${Math.max(...high.red)}`);
  assert.deepEqual([...new Set(low.red)], Array.from({ length: HI - LO + 1 }, (_, i) => LO + i), 'the bytes are not 100 to 108 in order'); low.red.forEach((v, i) => assert.ok(Math.abs(v - ramp[i] * 255) <= .6, `byte ${v} in strip ${i} instead of ${ramp[i] * 255}`));
  high.red.forEach((v, i) => { assert.ok(Math.abs(v - lin[i]) <= ulp(lin[i]) * 1.01, `half float ${v} in strip ${i} instead of ${lin[i]}`); assert.equal(v, half(v), `${v} is no half float`); }); assert.ok(kinds(high.red) > 20 * kinds(low.red), 'the wide buffer is not finer');
  const told8 = await t.js(`T.row({target:'8'},${N})`), told16 = await t.js(`T.row({target:'16f'},${N})`); told8.forEach((v, i) => assert.ok(Math.abs(v - linear(low.red[i] / 255)) < 2e-4, `readPixel says ${v} for the byte ${low.red[i]} in strip ${i}`)); told16.forEach((v, i) => assert.ok(Math.abs(v - high.red[i]) < 1e-6, `readPixel says ${v}, the buffer holds ${high.red[i]} in strip ${i}`));
});

test('light above 1 stays in the 16-bit buffer and is cut in the 8-bit buffer', async (c) => {
  const t = await page(); await t.js('T.strips([1],4)'); const [a] = await t.js(`T.row({target:'8'},1)`), [b] = await t.js(`T.row({target:'16f'},1)`); c.diagnostic(`emitted 4: 8 bits hold ${a}, 16f holds ${b}`); assert.ok(Math.abs(a - 1) < .005); assert.ok(Math.abs(b - 4) < .01);
});

test('captures: 8 bits have 9 tones, 16 bits tell all 256 strips apart, and the reported format is the stored one', async (c) => {
  const t = await page(); await t.js(`T.strips(${J(ramp)})`);
  for (const target of ['8', '16f']) { const p8 = await take(t, { target }, { depth: 8 }), p16 = await take(t, { target }, { depth: 16 });
    c.diagnostic(`view in ${target}: 8-bit capture ${kinds(p8.red)} tones (${p8.stored}, drawn in ${p8.rendered}); 16-bit capture ${kinds(p16.red)} tones (${p16.stored}, drawn in ${p16.rendered}); WebGL ${J(p16.drawn)}`);
    for (const [p, d] of [[p8, 8], [p16, 16]]) { assert.equal(p.error, 0); assert.equal(p.depth, d); assert.equal(p.size * 8, d, `depth says ${d}, the data has ${p.size * 8} bits`); const real = Object.keys(p.drawn).map((k) => k.slice(5)); assert.ok(p.stored && real.includes(p.stored), `stored is reported as ${p.stored}, WebGL drew into ${real}`); assert.ok(p.rendered && real.includes(p.rendered), `rendered is reported as ${p.rendered}, WebGL drew into ${real}`); assert.deepEqual(Object.keys(p.reads), [p.stored], `stored is reported as ${p.stored}, the pixels were fetched from ${Object.keys(p.reads)}`); assert.ok(meshes(p.drawn).length === 0 || meshes(p.drawn).includes(p.rendered), `rendered is reported as ${p.rendered}, the meshes went into ${meshes(p.drawn)}`); }
    assert.ok(bitsOf(p16.stored) >= 16 && bitsOf(p16.rendered) >= 16, 'a 16-bit picture came through an 8-bit buffer');
    assert.ok(Math.abs(kinds(p8.red) - 9) <= (target === '8' ? 1 : 0), `8 bits have ${kinds(p8.red)} tones instead of 9`); p8.red.forEach((v, i) => assert.ok(Math.abs(v - ramp[i] * 255) <= (target === '8' ? 1 : .6), `8 bits, strip ${i}: ${v} instead of ${ramp[i] * 255}`));
    assert.equal(kinds(p16.red), N, `16 bits tell only ${kinds(p16.red)} of ${N} strips apart`); p16.red.forEach((v, i) => assert.ok(Math.abs(v - ramp[i] * 65535) <= 4, `16 bits, strip ${i}: ${v} instead of ${ramp[i] * 65535}`)); }
});

test('exported files: the PNG header and the pixels in it have the promised depth', async (c) => {
  const t = await page(); await t.js(`T.strips(${J(ramp)})`);
  for (const depth of [8, 16]) { const p = await take(t, { target: '16f' }, { depth }), b = await t.js(`T.file(${depth})`).catch((e) => { throw new Error('encodePNG of scene/codec.mjs is missing or fails: ' + e.message); }), f = readPNG(Buffer.from(b, 'base64')), red = Array.from({ length: N }, (_, x) => f.v[(3 * N + x) * f.parts]); c.diagnostic(`${depth} bits: header ${f.bits}, ${kinds(red)} tones${depth === 16 ? `, ${(beyond8(f) * 100).toFixed(1)}% of samples beyond 8 bits` : ''}`);
    assert.equal(f.bits, depth); assert.deepEqual([f.w, f.h], [N, N]); assert.deepEqual(red, p.red, 'the file holds other values than the capture'); assert.equal(kinds(red), depth === 16 ? N : 9); if (depth === 16) assert.ok(beyond8(f) > .9, 'the file says 16 bits but holds widened 8-bit values');
    (await t.js(`T.shown(${J(b)})`)).forEach((v, i) => assert.ok(Math.abs(v - ramp[i] * 255) <= 1.1, `Chrome shows ${v} for strip ${i}, it should be ${ramp[i] * 255}`)); }
});

test('8-bit data written as 16 bits is widened exactly, 16 to 8 is rounded, other depths are refused', async () => {
  const { encodePNG } = await import('../../../scene/codec.mjs').catch((e) => { throw new Error('scene/codec.mjs is missing: ' + e.message); });
  const a = Uint8Array.from({ length: 1024 }, (_, i) => i >> 2), up = readPNG(Buffer.from(encodePNG(a, 256, 1, { depth: 16 }))); assert.equal(up.bits, 16); assert.deepEqual([...up.v], [...a].map((v) => v * 257)); assert.equal(beyond8(up), 0);
  const b = Uint16Array.from({ length: 4096 }, (_, i) => (i >> 2) * 64), down = readPNG(Buffer.from(encodePNG(b, 1024, 1, { depth: 8 }))); assert.equal(down.bits, 8); assert.deepEqual([...down.v], [...b].map((v) => Math.round(v / 257)));
  for (const depth of [1, 10, 12, 24, 32, 0, -8, NaN, '16f', null]) assert.throws(() => encodePNG(a, 256, 1, { depth }), Error, `depth ${depth} was accepted`);
});

test('a see-through 16-bit picture keeps its alpha in 16 bits', async (c) => {
  const t = await page(); await t.js(`T.strips(${J(ramp)},0,1)`); const solid = await take(t, {}, { depth: 16, transparent: true }); assert.ok(solid.d.every((v, i) => i % 4 !== 3 || v === 65535), 'a covered pixel is not opaque');
  // 16 pictures, all read at the centre so that the angle is the same, whose alphas lie within two steps of 8 bits. How much glass adds to alpha is a question of shading, so the steps are judged, not the third decimal.
  const alphas = Array.from({ length: 16 }, (_, i) => .3 + i * .0005); const a = []; let p; for (const x of alphas) { await t.js(`T.strips([.5],0,${x})`); p = await take(t, {}, { depth: 16, transparent: true }); a.push(p.d[(N / 2 * N + N / 2) * 4 + 3]); } c.diagnostic('alpha: ' + a.map((v) => (v / 65535).toFixed(5)).join(' '));
  assert.equal(p.depth, 16); a.forEach((v, i) => { assert.ok(Math.abs(v - alphas[i] * 65535) < 257, `alpha ${alphas[i]} is kept as ${v / 65535}`); if (i) assert.ok(Math.abs(v - a[i - 1] - .0005 * 65535) <= 6, `a step of alpha is ${v - a[i - 1]} instead of ${.0005 * 65535}`); });
});

test('a mode that does not exist is refused, or the report names what was really used', async (c) => {
  const t = await page(); await t.js(`T.strips(${J(ramp)})`);
  for (const target of ['10', '12', '64f', 'banana', 16, null, {}, undefined]) { const r = await t.js(`T.draw({target:${target === undefined ? 'undefined' : J(target)}})`).catch((e) => ({ refused: e.message })); if (r.refused) { assert.notEqual(target, undefined, 'no target given is no error: ' + r.refused); assert.match(r.refused, /target|format|bit|depth|support/i, `target ${J(target)} is not refused but breaks: ${r.refused}`); continue; } assert.ok(Object.keys(r.drawn).includes('mesh ' + r.stats), `target ${J(target)}: reported ${r.stats}, WebGL ${J(r.drawn)}`); assert.equal(r.stage.target, r.stats); assert.equal(r.stage.bits, bitsOf(r.stats)); }
  for (const depth of [10, 12, 32, 'deep', -1]) { const p = await take(t, {}, { depth }).catch((e) => ({ refused: e.message })); if (p.refused) { c.diagnostic(`depth ${depth}: refused`); assert.match(p.refused, /depth|bit|support/i, `depth ${depth} is not refused but breaks: ${p.refused}`); continue; } c.diagnostic(`depth ${depth}: gives and says ${p.depth}`); assert.equal(p.size * 8, p.depth, `depth ${depth}: says ${p.depth}, has ${p.size * 8} bits`); assert.ok([8, 16].includes(p.depth)); }
  const after_ = await t.js(`T.draw({target:'16f'})`); assert.equal(after_.stats, 'rgba16f', 'the wrong requests left something behind'); assert.equal(after_.error, 0);
});

test('a device without float targets: 8 bits are used and 8 bits are reported', async (c) => {
  const t = await page('/?nofloat'); await t.js(`T.strips(${J(ramp)})`); const r = await t.js(`T.draw({target:'16f'})`), row = await t.js(`T.row({target:'16f'},${N})`), p = await take(t, { target: '16f' }, { depth: 16 }).catch((e) => ({ refused: e.message })); c.diagnostic(`asked 16f, reported ${r.stats}, WebGL ${J(r.drawn)}, ${kinds(row)} tones; asked for a 16-bit capture: ${p.refused || p.depth + ' bits, ' + p.stored + ', ' + kinds(p.red) + ' tones'}`);
  assert.equal(r.error, 0); assert.equal(bitsOf(r.stats), 8, 'reported ' + r.stats); assert.ok(r.drawn['mesh ' + r.stats], `reported ${r.stats}, WebGL ${J(r.drawn)}`); assert.equal(r.stage.bits, 8); assert.ok(Math.abs(kinds(row) - 9) <= 1); assert.equal((await t.js('T.errors')).length, 0);
  const plain = await take(t, { target: '8' }, { depth: 8 }); assert.equal(kinds(plain.red), 9, 'even the 8-bit picture fails here'); assert.equal(bitsOf(plain.rendered), 8); if (p.refused) assert.match(p.refused, /depth|bit|support/i, 'this is no refusal but a fault: ' + p.refused);
  else { assert.equal(bitsOf(p.rendered), 8); assert.equal(p.depth, 8, 'a picture from 8-bit buffers claims ' + p.depth + ' bits'); assert.equal(p.size, 1); assert.equal(bitsOf(p.stored), 8); assert.ok(kinds(p.red) <= 10); }
});

test('a device with half floats only: the 16-bit picture says that half floats were behind it', async (c) => {
  const t = await page('/?half'); await t.js(`T.strips(${J(ramp)})`); const p = await take(t, { target: '16f' }, { depth: 16 }), can = kinds(ramp.map((v) => half(linear(v)))); c.diagnostic(`stored ${p.stored}, drawn in ${p.rendered}, ${kinds(p.red)} tones, WebGL ${J(p.drawn)}`);
  assert.equal(p.depth, 16); assert.equal(p.stored, 'rgba16f'); assert.equal(p.rendered, 'rgba16f'); assert.ok(!Object.keys(p.drawn).some((k) => k.includes('32f'))); assert.deepEqual(Object.keys(p.reads), ['rgba16f']);
  // Half floats of the sRGB values lie 2^-12 apart here, so (108-100)/255 covers 128.5 steps; of the linear values 2^-13 apart, 185 steps.
  const least = Math.floor((HI - LO) / 255 * 4096); assert.ok(kinds(p.red) >= least && kinds(p.red) <= can + 1, `${kinds(p.red)} tones; half floats give ${least} to ${can + 1}`); // At most one step lost in linear light (2^-13, times the slope of the sRGB curve) and one in the sRGB value (2^-12).
  const slack = (2 ** -13 * (ramp[N - 1] - ramp[0]) / (linear(ramp[N - 1]) - linear(ramp[0])) * 1.05 + 2 ** -12) * 65535 + 1; p.red.forEach((v, i) => assert.ok(Math.abs(v - ramp[i] * 65535) <= slack, `strip ${i}: ${v} instead of ${ramp[i] * 65535}`));
});

test('after the device was lost and came back, both targets are what they say', async () => {
  const t = await page(); await t.js(`T.strips(${J(ramp)})`); await t.js('T.lose()'); for (const [target, bits] of [['8', 8], ['16f', 16]]) { const r = await t.js(`T.draw(${J({ target })})`); assert.equal(bitsOf(r.stats), bits); assert.ok(r.drawn['mesh ' + r.stats], `reported ${r.stats}, WebGL ${J(r.drawn)}`); } assert.equal(kinds((await take(t, {}, { depth: 16 })).red), N);
});

// ---- As a person meets it in the workspace
const panel = async (t) => { await t.js('T.advanced()'); const i = await t.js('T.info()'); assert.ok(i, 'there is no Advanced panel'); assert.ok(!i.missing, 'there is no choice of colour depth under Advanced'); return i; };
test('workspace: Advanced shows the stored format, and choosing 8 or 16 bits changes the real target', async (c) => {
  const t = await tab('/ui'), first = await panel(t); assert.ok(first.options.some((o) => o.value === '16f' && !o.disabled) && !first.disabled, '16 bits work here and cannot be chosen'); assert.ok(!told(first.text), 'the page says that a depth is missing on a device that has it');
  for (const [v, bits] of [['8', 8], ['16f', 16], ['8', 8]]) { const drawn = await t.js(`T.choose(${J(v)})`), i = await t.js('T.info()'), real = Object.keys(drawn).filter((k) => k.startsWith('mesh ')).map((k) => k.slice(5)); c.diagnostic(`${v}: "Stored as ${i.stored}", WebGL ${J(drawn)}`); assert.equal(i.value, v, 'the choice jumped back'); assert.ok(real.length, 'nothing was drawn after the choice'); assert.equal(bitsOf(i.stored), bits, `chosen ${v}, shown "Stored as ${i.stored}"`); assert.ok(real.includes(i.stored), `shown "Stored as ${i.stored}", WebGL drew into ${real}`); }
  assert.deepEqual(await t.js('T.errors'), []);
});
test('workspace: a picture can be exported in 8 and in real 16 bits, and the message says which', async (c) => {
  const t = await tab('/ui'), files = [];
  for (const deep of [false, true]) { const r = await t.js(`T.export(${deep})`), bits = deep ? 16 : 8; assert.ok(r.box && !r.box.disabled, 'there is no usable choice of 16 bits in the export window'); assert.ok(r.file, 'no file came out'); const f = readPNG(Buffer.from(r.file.bytes, 'base64')), said = /[^\n]*\b(\d+) bits a channel/.exec(r.after); c.diagnostic(`${bits} bits: header ${f.bits}, ${f.w} x ${f.h}, ${kinds(f.v)} different values${deep ? `, ${(beyond8(f) * 100).toFixed(1)}% beyond 8 bits` : ''}; "${said?.[0]}"`);
    assert.equal(f.bits, bits); assert.equal(+said?.[1], bits, 'the message after the export does not give the depth'); files.push(f); assert.ok(kinds(f.v) > 64, `the picture is nearly empty: ${kinds(f.v)} values`);
    c.diagnostic(`meshes went into ${meshes(r.drawn)}, pixels fetched: ${J(r.reads)}`); assert.ok(Object.entries(r.reads).some(([k, n]) => bitsOf(k) >= bits && n >= f.w * f.h), `no whole picture was fetched from a buffer of ${bits} bits: ${J(r.reads)}`); if (deep) { assert.ok(kinds(f.v) > 1024, `only ${kinds(f.v)} different values`); assert.ok(beyond8(f) > .9, `only ${(beyond8(f) * 100).toFixed(1)}% of the samples need more than 8 bits`); assert.ok(meshes(r.drawn).some((k) => bitsOf(k) >= 16), `the scene for the 16-bit file was drawn only into ${meshes(r.drawn)}`); } }
  // Both files show the same picture: noise in the low byte would not make a real 16-bit file, and neither would another scene.
  const [a, b] = files; assert.deepEqual([a.w, a.h, a.parts], [b.w, b.h, b.parts]); // Colours count by their alpha: where nearly nothing is, 8 bits cannot keep a colour.
  const seen = (p, i, top) => i % p.parts === 3 || p.parts === 3 ? p.v[i] * 255 / top : p.v[i] * 255 / top * p.v[i - i % 4 + 3] / top; let near = 0, drift = 0; a.v.forEach((v, i) => { const e = seen(a, i, 255) - seen(b, i, 65535); near += Math.abs(e) <= 1.5; drift += e / a.v.length; }); c.diagnostic(`${(near / a.v.length * 100).toFixed(2)}% of the samples agree within 1.5 steps of 8 bits, mean difference ${drift.toFixed(3)} steps`);
  // Dots on an outline may be smoothed in another way; that is a matter of edges, not of depth.
  assert.ok(near / a.v.length > .97 && Math.abs(drift) < .5, 'the two files show different pictures');
  assert.deepEqual(await t.js('T.errors'), []);
});
for (const [path, name] of [['/ui?nofloat', 'without float targets'], ['/ui?nogl', 'without WebGL']]) {
  test(`workspace ${name}: "Stored as" is true, and 16 bits are not offered as if they worked`, async (c) => {
    const t = await tab(path); await t.js('T.advanced()'); const i = await t.js('T.info()'), deep = i.options?.find((o) => o.value === '16f'), free = !!deep && !deep.disabled && !i.disabled; c.diagnostic(`choice ${i.missing ? 'not there' : i.value}, "${deep?.text}" ${free ? 'offered' : 'not offered'}, "Stored as ${i.stored}", WebGL ${J(i.drawn)}`);
    assert.ok(i.stored, 'the panel does not tell how the picture is stored'); assert.doesNotMatch(i.stored, /16|32|float/i, `"Stored as ${i.stored}" on a device that cannot`);
    if (path.includes('nogl')) { assert.deepEqual(i.drawn, {}, 'WebGL was not taken away'); assert.doesNotMatch(i.stored, /^s?rgba?8$/, 'a WebGL format is named without WebGL'); } else assert.ok(meshes(i.drawn).includes(i.stored), `"Stored as ${i.stored}", WebGL drew into ${meshes(i.drawn)}`);
    assert.ok(!free || told(i.text), `"${deep?.text}" can be chosen (now chosen: ${i.value}) and nothing says that this device cannot do it; "Stored as ${i.stored}" stands beside it`);
  });
  test(`workspace ${name}: a 16-bit export is refused or named as what it is`, async (c) => {
    const t = await tab(path), r = await t.js('T.export(true)'); assert.ok(r.file, 'no file came out'); const f = readPNG(Buffer.from(r.file.bytes, 'base64')), said = +/\b(\d+) bits a channel/.exec(r.after)?.[1]; c.diagnostic(`the 16-bit box is ${!r.box ? 'not there' : r.box.disabled ? 'disabled' : 'enabled'}; header ${f.bits}, message ${said} bits`); assert.ok(kinds(f.v) > 64, `the picture is nearly empty: ${kinds(f.v)} values`); assert.equal(f.bits, 8, 'a file from 8-bit buffers claims ' + f.bits + ' bits'); assert.equal(said, 8, 'the message does not say that the file has 8 bits');
  });
}

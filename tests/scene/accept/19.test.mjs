// Colour and opacity: the way from stored to shown colour and back, and alpha kept apart from colour or multiplied into it.
// Clear, half clear and solid patches must come back from a PNG as they went in.
// Run: node --test tests/scene/accept/19.test.mjs
// Expected numbers come from IEC 61966-2-1 (sRGB), from the "over" operation on linear light and from the PNG and glTF standards, never from the engine.
// PNG files are read three times: by the engine, by a small reader in this file, and by Chrome itself. Pixels come from a headless Chrome with a page of this file.
import {test, before, after} from 'node:test'; import assert from 'node:assert/strict'; import {spawn} from 'node:child_process'; import {createServer} from 'node:http';
import {mkdtemp, readFile, rm} from 'node:fs/promises'; import {tmpdir} from 'node:os'; import {join, resolve} from 'node:path'; import {inflateSync, deflateSync, crc32} from 'node:zlib';

const top = resolve(import.meta.dirname, '../../..'), wait = (ms) => new Promise((r) => setTimeout(r, ms));
const engine = async (file, ...names) => { const m = await import(join(top, 'scene', file)).catch((e) => assert.fail(`scene/${file} is needed for this and cannot be loaded: ${e.message}`)); for (const n of names) assert.equal(typeof m[n], 'function', `scene/${file} has no ${n}, which this test calls`); return m; };
const near = (got, want, by, what) => assert.ok(Math.abs(got - want) <= by, `${what}: ${got}, expected ${want} (up to ${by} off)`);

// ---- Mathematics of its own
const lin = (x) => x <= .04045 ? x / 12.92 : ((x + .055) / 1.055) ** 2.4, enc = (x) => x <= .0031308 ? x * 12.92 : 1.055 * x ** (1 / 2.4) - .055;
/** Straight sRGB over opaque sRGB, mixed as light. */
const over = (c, a, under) => c.map((x, i) => enc(lin(x) * a + lin(under[i]) * (1 - a)));

// ---- PNG of its own: a reader for 8 and 16 bits RGBA without interlace, and a writer for any colour type
const SIGN = [137, 80, 78, 71, 13, 10, 26, 10];
function readPNG(input) {
  const b = Buffer.from(input); assert.deepEqual([...b.subarray(0, 8)], SIGN, 'the file does not start like a PNG'); let at = 8, head, said = []; const data = [];
  while (at < b.length) { const n = b.readUInt32BE(at), type = b.toString('latin1', at + 4, at + 8), body = b.subarray(at + 8, at + 8 + n); assert.equal(b.readUInt32BE(at + 8 + n), crc32(b.subarray(at + 4, at + 8 + n)), 'wrong checksum in ' + type); said.push(type); if (type === 'IHDR') head = {w: body.readUInt32BE(0), h: body.readUInt32BE(4), bits: body[8], color: body[9], lace: body[12]}; if (type === 'IDAT') data.push(body); at += 12 + n; }
  assert.ok([2, 6].includes(head.color) && !head.lace, 'this reader knows RGB and RGBA only, the file has colour type ' + head.color);
  const {w, h, bits} = head, parts = head.color === 6 ? 4 : 3, bpp = parts * bits / 8, row = w * bpp, raw = inflateSync(Buffer.concat(data)), px = Buffer.alloc(row * h);
  for (let y = 0; y < h; y++) { const f = raw[y * (row + 1)]; for (let x = 0; x < row; x++) { const v = raw[y * (row + 1) + 1 + x], a = x >= bpp ? px[y * row + x - bpp] : 0, u = y ? px[(y - 1) * row + x] : 0, d = y && x >= bpp ? px[(y - 1) * row + x - bpp] : 0, p = a + u - d, A = Math.abs(p - a), U = Math.abs(p - u), D = Math.abs(p - d); px[y * row + x] = v + [0, a, u, a + u >> 1, A <= U && A <= D ? a : U <= D ? u : d][f]; } }
  const out = bits === 16 ? new Uint16Array(w * h * 4) : new Uint8Array(w * h * 4), full = bits === 16 ? 65535 : 255; for (let i = 0; i < w * h; i++) for (let k = 0; k < 4; k++) out[i * 4 + k] = k >= parts ? full : bits === 16 ? px.readUInt16BE((i * parts + k) * 2) : px[i * parts + k];
  return {...head, chunks: said, data: out, at: (x, y) => [...out.subarray((y * w + x) * 4, (y * w + x) * 4 + 4)]};
}
function writePNG(w, h, bits, color, bytes, more = [], filters = []) {
  const chunk = (type, d) => { const b = Buffer.alloc(d.length + 12); b.writeUInt32BE(d.length); b.write(type, 4, 'latin1'); Buffer.from(d).copy(b, 8); b.writeUInt32BE(crc32(b.subarray(4, d.length + 8)), d.length + 8); return b; };
  const top_ = Buffer.alloc(13); top_.writeUInt32BE(w); top_.writeUInt32BE(h, 4); top_[8] = bits; top_[9] = color; const row = bytes.length / h, raw = Buffer.alloc((row + 1) * h), bpp = Math.max(1, row / w | 0);
  for (let y = 0; y < h; y++) { const f = raw[y * (row + 1)] = filters[y] || 0; for (let x = 0; x < row; x++) { const a = x >= bpp ? bytes[y * row + x - bpp] : 0, u = y ? bytes[(y - 1) * row + x] : 0, d = y && x >= bpp ? bytes[(y - 1) * row + x - bpp] : 0, p = a + u - d, A = Math.abs(p - a), U = Math.abs(p - u), D = Math.abs(p - d); raw[y * (row + 1) + 1 + x] = bytes[y * row + x] - [0, a, u, a + u >> 1, A <= U && A <= D ? a : U <= D ? u : d][f]; } }
  return new Uint8Array(Buffer.concat([Buffer.from(SIGN), chunk('IHDR', top_), ...more.map(([t, d]) => chunk(t, d)), chunk('IDAT', deflateSync(raw)), chunk('IEND', [])]));
}

// ---- The conversions, without a picture
test('linear and display colour: the sRGB curve at its known places, both ways', async () => {
  const {srgbToLinear: L, linearToSrgb: S} = await engine('math.mjs', 'srgbToLinear', 'linearToSrgb');
  for (const [s, l] of [[0, 0], [.04045, .0031308049535603713], [.5, .21404114048223255], [.75, .5225215539683921], [1, 1], [10 / 255, .003035269835488375], [128 / 255, .21586050011389926]]) { near(L(s), l, 1e-9, `srgbToLinear(${s})`); near(S(l), s, 2e-6, `linearToSrgb(${l})`); }
  near(S(.5), .7353569830524495, 1e-9, 'half the light is shown as 188 of 255, not as 128'); near(S(.18), .46135612950044164, 1e-9, 'middle grey');
  for (let i = 0; i < 65536; i++) { const x = i / 65535; near(S(L(x)), x, 2e-6, 'there and back at ' + i); if (i) assert.ok(L(x) > L((i - 1) / 65535), 'the curve must always rise, also where its two parts meet: ' + i); }
  for (let i = 0; i < 256; i++) assert.equal(Math.round(S(Math.fround(L(i / 255))) * 255), i, 'an 8 bit value must survive linear light in a 32 bit float');
  const c = [.2, .5, .9], keep = [...c], got = L(c); assert.deepEqual(c, keep, 'the colour that was passed in was changed'); assert.equal(got.length, 3); got.forEach((x, k) => near(x, lin(c[k]), 1e-9, 'channel ' + k)); S(got).forEach((x, k) => near(x, c[k], 1e-9, 'channel ' + k + ' back'));
});

test('straight and premultiplied alpha: defined, reversible, safe where nothing is there', async (t) => {
  const {premultiply: P, unpremultiply: U, srgbToLinear} = await engine('math.mjs', 'premultiply', 'unpremultiply', 'srgbToLinear');
  const c = [.8, .4, .2, .5], p = P(c); assert.deepEqual(c, [.8, .4, .2, .5], 'the colour that was passed in was changed'); [.4, .2, .1, .5].forEach((x, k) => near(p[k], x, 1e-12, 'premultiplied ' + k));
  assert.deepEqual([...P([.8, .4, .2, 1])], [.8, .4, .2, 1], 'opaque is the same in both'); assert.deepEqual([...P([.8, .4, .2, 0])], [0, 0, 0, 0], 'transparent has no light');
  assert.deepEqual([...U([0, 0, 0, 0])], [0, 0, 0, 0], 'transparent back to straight must be finite'); assert.ok(U([.3, .2, .1, 0]).every(Number.isFinite), 'light without cover must not become infinite');
  for (const a of [1 / 65535, 1 / 255, .1, .5, 254 / 255, 1]) for (const rgb of [[0, .5, 1], [1, 1, 1], [.003, .2, .7]]) U(P([...rgb, a])).forEach((x, k) => near(x, [...rgb, a][k], 1e-9, `there and back with alpha ${a}`));
  assert.deepEqual([...U(P([7.5, 2, .5, .25]))], [7.5, 2, .5, .25], 'light brighter than white must not be cut off');
  t.diagnostic('srgbToLinear([.5, .5, .5, .5]) gives ' + [...srgbToLinear([.5, .5, .5, .5])].map((x) => x.toFixed(4)) + ': whether a fourth number, alpha, is left alone is not tested');
});

// ---- PNG without a picture
const SW = [[200, 10, 20, 0], [204, 102, 51, 128], [204, 102, 51, 255], [255, 255, 255, 1], [0, 0, 0, 0], [1, 2, 3, 254]];
test('PNG round-trip in 8 and 16 bits: transparent, half and opaque values come back exactly, as straight alpha', async () => {
  const {encodePNG, decodePNG} = await engine('codec.mjs', 'encodePNG', 'decodePNG');
  for (const depth of [8, 16]) {
    const k = depth === 16 ? 257 : 1, w = 6, h = 3, px = new (depth === 16 ? Uint16Array : Uint8Array)(w * h * 4); for (let i = 0; i < w * h; i++) px.set(SW[(i * 5 + (i / w | 0)) % 6].map((x) => x * k), i * 4); if (depth === 16) px.set([12345, 54321, 333, 32768], 0);
    const was = px.slice(), file = encodePNG(px, w, h, {depth}); assert.deepEqual(px, was, 'the picture that was passed in was changed');
    const mine = readPNG(file); assert.deepEqual([mine.w, mine.h, mine.bits, mine.color], [w, h, depth, 6], 'the header must say RGBA in this depth'); assert.deepEqual(mine.data, was, `${depth} bits, read by this file: PNG stores straight alpha`);
    assert.ok(mine.chunks.includes('sRGB') || mine.chunks.includes('gAMA') || mine.chunks.includes('iCCP') || mine.chunks.includes('cICP'), 'the file must say that its colours are display colours');
    const back = decodePNG(file); assert.deepEqual([back.w, back.h, back.depth], [w, h, depth]); assert.deepEqual(back.data, was, `${depth} bits, read by the engine`);
  }
  const f = readPNG(encodePNG(new Float32Array([1, .5, 0, .5, 2, -1, NaN, 1]), 2, 1, {depth: 16})); assert.deepEqual([...f.data], [65535, 32768, 0, 32768, 65535, 0, 0, 65535], 'numbers outside 0 to 1 must be held at the ends');
  for (const [a, w, h, o] of [[new Uint8Array(15), 2, 2, {}], [new Uint8Array(12), 2, 2, {}], [new Uint8Array(0), 0, 0, {}], [new Uint8Array(16), 2, 2, {depth: 12}]]) assert.throws(() => encodePNG(a, w, h, o), Error, `${a.length} bytes as ${w} x ${h}, ${JSON.stringify(o)} must be refused`);
});

test('PNG files made elsewhere: no alpha means opaque, a palette and a clear colour keep their transparency', async () => {
  const {decodePNG} = await engine('codec.mjs', 'decodePNG'), of = (f) => [...decodePNG(f).data];
  assert.deepEqual(of(writePNG(2, 1, 8, 2, [204, 102, 51, 1, 2, 3])), [204, 102, 51, 255, 1, 2, 3, 255], 'RGB');
  assert.deepEqual(of(writePNG(3, 1, 8, 4, [90, 0, 90, 128, 90, 255])), [90, 90, 90, 0, 90, 90, 90, 128, 90, 90, 90, 255], 'grey with alpha');
  assert.deepEqual(of(writePNG(3, 1, 8, 3, [0, 1, 2], [['PLTE', [204, 102, 51, 10, 20, 30, 7, 8, 9]], ['tRNS', [128, 0]]])), [204, 102, 51, 128, 10, 20, 30, 0, 7, 8, 9, 255], 'palette with tRNS');
  assert.deepEqual(of(writePNG(2, 1, 8, 2, [204, 102, 51, 1, 2, 3], [['tRNS', [0, 1, 0, 2, 0, 3]]])), [204, 102, 51, 255, 1, 2, 3, 0], 'RGB with one clear colour');
  // Every row filter of the standard, 8 and 16 bits, with a different value in every byte
  for (const bits of [8, 16]) { const w = 7, h = 10, n = w * h * 4 * bits / 8, bytes = Uint8Array.from({length: n}, (_, i) => (i * 97 + (i >> 3) * 31 + 13) & 255), f = writePNG(w, h, bits, 6, bytes, [], [0, 1, 2, 3, 4, 4, 3, 2, 1, 0]), want = bits === 8 ? [...bytes] : Array.from({length: n / 2}, (_, i) => bytes[i * 2] * 256 + bytes[i * 2 + 1]); assert.deepEqual([...readPNG(f).data], want, 'the reader and writer of this file disagree'); assert.deepEqual(of(f), want, bits + ' bits with all five row filters'); }
  const bad = writePNG(1, 1, 8, 6, [1, 2, 3, 4]); bad[bad.length - 20] ^= 255; assert.throws(() => decodePNG(bad), Error, 'a damaged file must be refused');
});

const SCENE = (mats, z = 0) => ({schema: 1, name: 'Swatches', units: 'm', next: 50, objects: Object.fromEntries(mats.map((_, i) => ['o' + (i + 1), {id: 'o' + (i + 1), name: ['Transparent', 'Half', 'Opaque'][i], kind: 'mesh', parent: null, visible: true, transform: {t: [(i - 1) * 2.9, 0, z], r: [90, 0, 0], s: [1, 1, 1]}, mat: 'm' + (i + 1), source: {shape: 'plane', w: 1.6, d: 1.6}}])),
  materials: Object.fromEntries(mats.map((m, i) => ['m' + (i + 1), {name: 'Swatch ' + (i + 1), color: [.8, .4, .2], alpha: 1, metal: 0, rough: 1, ior: 1.5, emit: 0, double: true, map: null, wrap: 'repeat', filter: 'mip', ...m}])), lights: {}, camera: {eye: [0, 0, 4], target: [0, 0, 0], up: [0, 1, 0], fov: 40}, anim: {length: 2, fps: 30, tracks: []}, links: [], assets: {}});
test('GLB keeps the boundary too: linear factors, straight alpha, and the same colour and opacity after coming back', async () => {
  const {exportGLB, importGLB} = await engine('codec.mjs', 'exportGLB', 'importGLB'), {load} = await engine('model.mjs', 'load');
  const made = exportGLB(load(JSON.stringify(SCENE([{alpha: 0}, {alpha: .5}, {alpha: 1}]))), 0, {}), bytes = made.bytes || made.glb || made.data || made, b = Buffer.from(bytes), doc = JSON.parse(b.toString('utf8', 20, 20 + b.readUInt32LE(12)));
  for (const [i, a] of [[1, 0], [2, .5], [3, 1]]) { const m = doc.materials.find((x) => x.name === 'Swatch ' + i); assert.ok(m, 'no material Swatch ' + i); const f = m.pbrMetallicRoughness.baseColorFactor || [1, 1, 1, 1]; [lin(.8), lin(.4), lin(.2), a].forEach((x, k) => near(f[k], x, 1e-4, `baseColorFactor ${k} of alpha ${a}: linear and not premultiplied`)); assert.equal(m.alphaMode || 'OPAQUE', a < 1 ? 'BLEND' : 'OPAQUE', 'alphaMode of alpha ' + a); }
  const got = importGLB(bytes), s = got.scene || got; for (const [i, a] of [[1, 0], [2, .5], [3, 1]]) { const m = Object.values(s.materials).find((x) => x.name === 'Swatch ' + i); assert.ok(m, 'Swatch ' + i + ' did not come back'); [.8, .4, .2].forEach((x, k) => near(m.color[k], x, 1e-3, 'colour ' + k)); near(m.alpha, a, 1e-4, 'alpha'); }
});

// ---- The page
const PAGE = `
const T = window.T = {said: [], files: []}; addEventListener('error', (e) => T.said.push(String(e.message))); addEventListener('unhandledrejection', (e) => T.said.push(String(e.reason && e.reason.stack || e.reason)));
const b64 = (a) => { a = new Uint8Array(a.buffer, a.byteOffset, a.byteLength); let s = ''; for (let i = 0; i < a.length; i += 32768) s += String.fromCharCode(...a.subarray(i, i + 32768)); return btoa(s); }, un64 = (s) => Uint8Array.from(atob(s), (c) => c.charCodeAt(0));
T.start = async () => {
  const m = await import('/scene/gl.mjs'); if (typeof m.createRenderer !== 'function') throw new Error('scene/gl.mjs has no createRenderer');
  T.codec = await import('/scene/codec.mjs'); T.canvas = document.createElement('canvas'); T.canvas.style.display = 'block'; document.body.append(T.canvas); T.R = m.createRenderer(T.canvas, {}); if (!T.R) throw new Error('createRenderer gave nothing: no WebGL2 here');
  T.gl = T.canvas.getContext('webgl2'); return T.R.capabilities ? T.R.capabilities() : null; };
// Sheets that face the camera: [x, z, width, height, material, y]
T.set = (sheets, materials, textures = {}, env = {}) => { const tex = Object.fromEntries(Object.entries(textures).map(([k, t]) => [k, {width: t.w, height: t.h, data: Uint8Array.from(t.data)}]));
  T.R.setScene(sheets.map(([x, z, w, h, mat, y = 0], i) => ({id: 's' + i, mat, mesh: {pos: Float32Array.from([x - w / 2, y - h / 2, z, x + w / 2, y - h / 2, z, x + w / 2, y + h / 2, z, x - w / 2, y + h / 2, z]), nor: Float32Array.from([0, 0, 1, 0, 0, 1, 0, 0, 1, 0, 0, 1]), uv: Float32Array.from([0, 0, 1, 0, 1, 1, 0, 1]), idx: Uint32Array.from([0, 1, 2, 0, 2, 3]), groups: [{start: 0, count: 6, mat}]}})), materials, tex, env); };
T.draw = (cam, o, w, h) => { T.R.resize ? T.R.resize(w, h, 1) : (T.canvas.width = w, T.canvas.height = h); if (T.R.render(cam, o) === false) throw new Error('render said false'); };
// A picture as a PNG file, read back by the engine and by Chrome (without its own premultiplying)
T.png = async (cam, o, w, h, c) => { T.draw(cam, o, w, h); const g = T.R.capture({w, h, transparent: true, ...c}); if (!g || !g.data) throw new Error('capture gave nothing');
  const file = T.codec.encodePNG(g.data, g.width, g.height, {depth: g.depth || 8}), again = T.codec.decodePNG(file); let same = again.data.length === g.data.length; for (let i = 0; same && i < g.data.length; i++) same = again.data[i] === g.data[i];
  return {file: b64(file), same, depth: g.depth, chrome: b64(await T.chrome(file))}; };
T.chrome = async (file) => { const im = await createImageBitmap(new Blob([file], {type: 'image/png'}), {premultiplyAlpha: 'none', colorSpaceConversion: 'none'}), gl = (T.reader ||= document.createElement('canvas').getContext('webgl2')), t = gl.createTexture(), f = gl.createFramebuffer(), out = new Uint8Array(im.width * im.height * 4);
  gl.bindTexture(gl.TEXTURE_2D, t); gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA8, gl.RGBA, gl.UNSIGNED_BYTE, im); gl.bindFramebuffer(gl.FRAMEBUFFER, f); gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, t, 0); gl.readPixels(0, 0, im.width, im.height, gl.RGBA, gl.UNSIGNED_BYTE, out); gl.deleteTexture(t); gl.deleteFramebuffer(f); return out; };
// The canvas itself, first row on top
T.shown = (cam, o, w, h) => { T.draw(cam, o, w, h); const gl = T.gl, a = new Uint8Array(w * h * 4), out = new Uint8Array(w * h * 4); gl.bindFramebuffer(gl.FRAMEBUFFER, null); gl.readPixels(0, 0, w, h, gl.RGBA, gl.UNSIGNED_BYTE, a); for (let y = 0; y < h; y++) out.set(a.subarray((h - 1 - y) * w * 4, (h - y) * w * 4), y * w * 4); return b64(out); };
T.under = (color) => { document.body.style.background = color; };
T.pixels = (cam, o, w, h, list) => { T.draw(cam, o, w, h); return list.map(([x, y]) => { const p = T.R.readPixel(x, y); return p && {rgba: [...p.rgba], linear: p.linear && [...p.linear]}; }); };
T.app = async (state) => { const [u, m] = await Promise.all([import('/scene/ui.mjs'), import('/scene/model.mjs')]); if (typeof u.openScene !== 'function') throw new Error('scene/ui.mjs has no openScene'); T.ui = u.openScene(document.getElementById('root'), {scene: m.load(JSON.stringify(state)), save: async () => ({revision: 1}), askModel: async () => '', exportFile: async (f) => { T.files.push({name: f.name, bytes: b64(f.bytes)}); return {}; }, importFile: async () => null, artifactTexture: async () => null}); };
T.ready = true;`;
const HTML = '<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>19</title><link rel="stylesheet" href="/scene/scene.css"><style>html,body{margin:0;height:100%}#root{height:100vh}body{--bg:#fbf8f1;--side:#f0eadd;--card:#fff;--text:#1e2126;--muted:#5b5f67;--line:#ddd;--accent:#ffc53d;--on-accent:#1b1d21;--focus:#00798f}</style>';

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
let p, broken = null;
before(async () => {
  server = createServer(async (q, a) => { const path = new URL(q.url, 'http://x').pathname; try {
    if (path === '/' || path === '/app') { a.writeHead(200, {'content-type': 'text/html'}); return a.end(HTML + (path === '/app' ? '<div id="root"></div>' : '') + '<script type="module" src="/page.mjs"></script></html>'); }
    if (path === '/page.mjs') { a.writeHead(200, {'content-type': 'text/javascript'}); return a.end(PAGE); }
    if (!/^\/scene\/[\w-]+\.(mjs|css)$/.test(path)) throw 0; const b = await readFile(join(top, path)); a.writeHead(200, {'content-type': path.endsWith('css') ? 'text/css' : 'text/javascript', 'cache-control': 'no-store'}); a.end(b);
  } catch { a.writeHead(404); a.end(); } });
  await new Promise((r) => server.listen(0, '127.0.0.1', r)); base = `http://127.0.0.1:${server.address().port}`;
  profile = await mkdtemp(join(tmpdir(), 'denbox-accept19-'));
  child = spawn(process.env.CHROME || '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', ['--headless=new', '--use-mock-keychain', '--password-store=basic', '--force-color-profile=srgb', '--remote-debugging-port=0', '--user-data-dir=' + profile, '--no-first-run', '--no-default-browser-check', '--disable-extensions', '--disable-sync', '--disable-background-networking', '--disable-component-update', '--mute-audio', 'about:blank'], {stdio: ['ignore', 'ignore', 'pipe']});
  const address = await new Promise((yes, no) => { let s = ''; child.stderr.on('data', (d) => { s += d; const m = /ws:\/\/\S+/.exec(s); if (m) yes(m[0]); }); child.once('exit', () => no(new Error('Chrome ended: ' + s.slice(-400)))); setTimeout(() => no(new Error('Chrome did not start: ' + s.slice(-400))), 30000).unref(); });
  socket = new WebSocket(address); await new Promise((r, n) => { socket.onopen = r; socket.onerror = n; }); socket.onmessage = (e) => { const m = JSON.parse(e.data); if (m.id && open_.has(m.id)) { const f = open_.get(m.id); open_.delete(m.id); f(m); } };
  p = await page('/'); try { console.log('Renderer: ' + JSON.stringify(await p.call('start')).slice(0, 200)); } catch (e) { broken = e; }
});
// The folder of the browser goes when the browser has gone
after(async () => { socket?.close(); if (child && child.exitCode === null) { const gone = new Promise((r) => child.once('exit', r)); child.kill('SIGTERM'); await Promise.race([gone, wait(5000)]); if (child.exitCode === null && child.signalCode === null) child.kill('SIGKILL'); } server?.closeAllConnections(); server?.close(); if (profile?.includes('denbox-accept19-')) await rm(profile, { recursive: true, force: true, maxRetries: 5, retryDelay: 200 }).catch(() => {}); });
const need = () => { if (broken) assert.fail('The renderer of scene/gl.mjs cannot be used: ' + broken.message); };

// ---- Swatches: the camera sees 2.912 m of height at the sheets, so in 300 x 100 pixels the middles are at columns 50, 150 and 250 and nothing is at 100 and 200.
const W = 300, H = 100, CAM = {eye: [0, 0, 4], target: [0, 0, 0], up: [0, 1, 0], fov: 40}, COLOR = [.8, .4, .2], BYTES = [204, 102, 51];
const mat = (color, alpha, more = {}) => ({name: 'm', color, alpha, metal: 0, rough: 1, ior: 1, emit: 0, double: true, map: null, wrap: 'clamp', filter: 'nearest', ...more});
const THREE = [[-2.9, 0, 1.6, 1.6, 'none'], [0, 0, 1.6, 1.6, 'half'], [2.9, 0, 1.6, 1.6, 'full']], INKS = {none: mat(COLOR, 0), half: mat(COLOR, .5), full: mat(COLOR, 1)};
// "plain" shows a material's own colour without light. Without this mode no exact colour can be asked of the renderer.
const PLAIN = {mode: 'plain', tone: false, background: null}, LIT = {mode: 'solid', background: null}, SUN = {lights: [{type: 'sun', direction: [.3, -.4, -1], color: [1, 1, 1], intensity: 2}], intensity: 1};
const files = async (o, c = {}) => { const r = await p.call('png', CAM, o, W, H, c), file = Buffer.from(r.file, 'base64'), chrome = Buffer.from(r.chrome, 'base64'); assert.ok(r.same, 'the PNG does not hold what capture gave'); return {...readPNG(file), chrome: (x, y) => [...chrome.subarray((y * W + x) * 4, (y * W + x) * 4 + 4)]}; };

test('clear, half clear and solid patches after the way through a PNG, 8 and 16 bits, every smoothing and target', async (t) => {
  need(); await p.call('set', THREE, INKS); let worst = 0;
  for (const depth of [8, 16]) for (const aa of ['off', 'msaa', 'supersample']) for (const target of ['8', '16f']) {
    const g = await files({...PLAIN, aa, target}, {depth}), what = `${depth} bits, ${aa}, target ${target}`, full = depth === 16 ? 65535 : 255; assert.equal(g.bits, depth, what + ': depth of the file');
    assert.deepEqual([50, 100, 200, 2].map((x) => g.at(x, 50)[3]), [0, 0, 0, 0], what + ': the transparent swatch and the empty places must have alpha 0');
    // Half of 8 bits: a premultiplied value is stored in whole steps, so a straight one can be one step off by rounding and one by noise against bands.
    for (const [x, a, by] of [[150, .5, depth === 16 ? 40 : 2], [250, 1, depth === 16 ? 40 : 1]]) for (const dx of [-15, 0, 14]) { const c = g.at(x + dx, 50 + dx); near(c[3], a * full, depth === 16 ? 20 : .5, `${what}: alpha of the ${a === 1 ? 'opaque' : 'half'} swatch`); COLOR.forEach((v, k) => { worst = Math.max(worst, Math.abs(c[k] / full - v) * 255); near(c[k], v * full, target === '8' && depth === 16 ? 257 : by, `${what}: channel ${k} of the ${a === 1 ? 'opaque' : 'half'} swatch at column ${x + dx}, straight and not darkened by alpha`); }); }
    for (const x of [50, 150, 250]) { const c = g.at(x, 50).map((v) => v * 255 / full), q = g.chrome(x, 50); if (c[3]) c.forEach((v, k) => near(q[k], v, 1, what + ': Chrome reads the same file, channel ' + k)); else assert.equal(q[3], 0, 'Chrome must see nothing there'); }
  }
  t.diagnostic('largest distance of a straight colour from 204, 102, 51: ' + worst.toFixed(2) + ' of 255');
});

// Six sheets of different colour, opacity and place: [left, top, width, height] in dots. Nothing here is symmetric, so a mirrored, shifted or invented picture cannot pass.
const PER = 100 / (8 * Math.tan(Math.PI / 9)), MANY = [[10, 8, 40, 30, [1, 0, .25], .5], [70, 55, 50, 35, [.02, .6, .98], .8], [140, 5, 30, 50, [.5, .5, .5], .2], [190, 60, 60, 25, [0, 1, 0], 1], [255, 10, 35, 40, [.9, .1, .6], 0], [200, 12, 45, 30, [.1, .2, .95], .35]];
const many = () => p.call('set', MANY.map(([l, t, w, h], i) => [(l + w / 2 - W / 2) / PER, 0, w / PER, h / PER, 'q' + i, (H / 2 - t - h / 2) / PER]), Object.fromEntries(MANY.map(([, , , , c, a], i) => ['q' + i, mat(c, a)])));
/** Which sheet a dot belongs to: its number, -1 for none, null within one dot of an edge. */
const whose = (x, y) => { for (const [i, [l, t, w, h]] of MANY.entries()) if (x >= l - 1 && x <= l + w && y >= t - 1 && y <= t + h) return x > l && x < l + w - 1 && y > t && y < t + h - 1 ? i : null; return -1; };
test('every dot of a picture with six colours and opacities is right, in the file and in Chrome', async () => {
  need(); await many(); for (const depth of [8, 16]) { const g = await files({...PLAIN, aa: 'off'}, {depth}), full = depth === 16 ? 65535 : 255, count = [0, 0, 0, 0, 0, 0]; let clear = 0;
    for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) { const c = g.at(x, y), q = g.chrome(x, y), i = whose(x, y); if (c[3]) c.forEach((v, k) => near(q[k], v * 255 / full, depth === 8 ? 0 : 1, `${depth} bits: Chrome at ${x}, ${y}, channel ${k}`)); else assert.equal(q[3], 0, `${depth} bits: Chrome sees something at ${x}, ${y}`);
      if (i === null) continue; if (i < 0) { clear++; assert.equal(c[3], 0, `${depth} bits: ${x}, ${y} must be empty, it is ${c}`); continue; }
      count[i]++; const [, , , , color, a] = MANY[i], what = `${depth} bits: sheet ${i} at ${x}, ${y} (${c})`; near(c[3], a * full, depth === 16 ? 20 : .51, what + ', alpha'); color.forEach((v, k) => near((c[k] / full - v) * a * 255, 0, depth === 16 ? .16 : 1.01, what + ', channel ' + k)); }
    assert.deepEqual(count, MANY.map(([, , w, h]) => (w - 2) * (h - 2)), 'every sheet was looked at'); assert.ok(clear > 15000); }
});

test('a picture that is not transparent has alpha 255 everywhere and shows its ground through the sheets, mixed as light', async () => {
  need(); await many(); const ground = [.2, .5, .8]; for (const depth of [8, 16]) { const g = await files({...PLAIN, aa: 'off', dither: false, background: [...ground, 1]}, {depth, transparent: false}), full = depth === 16 ? 65535 : 255;
    for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) { const c = g.at(x, y), i = whose(x, y); assert.equal(c[3], full, `${depth} bits: alpha at ${x}, ${y}`); if (i === null) continue; const want = i < 0 ? ground : over(MANY[i][4], MANY[i][5], ground); want.forEach((v, k) => near(c[k] * 255 / full, v * 255, depth === 16 ? .3 : 1, `${depth} bits: sheet ${i} at ${x}, ${y}, channel ${k}`)); } }
});

test('a sheet with opacity 0 hides nothing behind it, wherever it is in the list', async () => {
  need(); const mats = {ghost: mat([1, 1, 1], 0), back: mat([.2, .6, .4], 1), veil: mat([.2, .6, .4], .5)}, ghost = [0, .5, 1, 1, 'ghost'];
  for (const [name, a] of [['back', 1], ['veil', .5]]) for (const list of [[ghost, [0, 0, 2, 1.6, name]], [[0, 0, 2, 1.6, name], ghost]]) for (const aa of ['off', 'msaa', 'supersample']) { await p.call('set', list, mats); const c = (await files({...PLAIN, aa}, {depth: 16})).at(150, 50); [.2, .6, .4, a].forEach((v, k) => near(c[k], v * 65535, 40, `${aa}: ${name} behind a clear sheet, channel ${k} of ${c}`)); }
});

test('from nearly nothing to nearly opaque: alpha is right and the colour error cannot be seen on any ground', async (t) => {
  need(); const seen = []; for (const a of [.01, .05, .25, .75, .95]) { await p.call('set', [[0, 0, 1.6, 1.6, 'x']], {x: mat(COLOR, a)}); for (const depth of [8, 16]) { const c = (await files(PLAIN, {depth})).at(150, 50).map((v) => v * 255 / (depth === 16 ? 65535 : 255)); seen.push(`${a}/${depth}: ${c.map((v) => +v.toFixed(1))}`); near(c[3], a * 255, .51, `alpha ${a}, ${depth} bits`); BYTES.forEach((v, k) => near((c[k] - v) * a, 0, 1.01, `alpha ${a}, ${depth} bits, channel ${k} (${c[k]}) times its cover`)); } }
  t.diagnostic(seen.join('; '));
});

test('soft edges in a transparent picture keep the colour of the swatch: no dark and no light rim', async () => {
  need(); await p.call('set', [[.013, 0, 1.617, 1.6, 'full']], INKS); for (const aa of ['msaa', 'supersample']) { const g = await files({...PLAIN, aa}); let soft = 0; for (let i = 0; i < W * H; i++) { const c = [...g.data.subarray(i * 4, i * 4 + 4)]; if (c[3] > 0 && c[3] < 255) { soft++; BYTES.forEach((v, k) => near((c[k] - v) * c[3] / 255, 0, 1.01, `${aa}: rim dot ${c}, channel ${k}`)); } } assert.ok(soft > 20, `${aa}: the fixture needs partly covered dots, found ${soft}`);
    let sum = 0; for (let x = 0; x < W; x++) sum += g.at(x, 50)[3] / 255; near(sum, 1.617 * PER, .5, `${aa}: alpha along one row adds up to the width of the sheet in dots`); }
});

test('blending happens in linear light with premultiplied colour, far to near, whatever the order in the list', async () => {
  need(); const mats = {red: mat([1, 0, 0], .5), blue: mat([0, 0, 1], 1), green: mat([0, 1, 0], .5)}, a = [0, 0, 2, 1.6, 'blue'], b = [0, .1, 2, 1.6, 'red'], c = [0, .2, 2, 1.6, 'green'], show = async (list, o) => { await p.call('set', list, mats); const d = Buffer.from(await p.call('shown', CAM, {...PLAIN, ...o}, W, H), 'base64'), i = (50 * W + 150) * 4; return [...d.subarray(i, i + 4)]; };
  for (const target of ['8', '16f']) {
    for (const list of [[a, b], [b, a]]) { const got = await show(list, {target}); [188, 0, 188, 255].forEach((x, k) => near(got[k], x, 1, `half red over blue, target ${target}, channel ${k} of ${got} (128 would be mixing display values)`)); }
    for (const list of [[a, b, c], [c, b, a], [b, c, a]]) { const got = await show(list, {target}); [enc(.25), enc(.5), enc(.25)].forEach((x, k) => near(got[k], x * 255, 1.5, `green over red over blue, target ${target}, channel ${k} of ${got}`)); }
    const two = await show([b, c], {target}); near(two[3], 191.25, 1, 'cover of two halves with nothing behind them');
  }
  await p.call('set', [b, c], mats); const q = (await files({...PLAIN, aa: 'off'})).at(150, 50); [enc(1 / 3), enc(2 / 3), 0, .75].forEach((x, k) => near(q[k], x * 255, 2, `two halves in the PNG, straight, channel ${k} of ${q}`));
});

test('the canvas and the pixel reading say which alpha they have: premultiplied on the page, straight in "rgba", linear premultiplied in "linear"', async () => {
  need(); await p.call('set', THREE, INKS); const d = Buffer.from(await p.call('shown', CAM, PLAIN, W, H), 'base64'), at = (x) => [...d.subarray((50 * W + x) * 4, (50 * W + x) * 4 + 4)];
  assert.deepEqual(at(50), [0, 0, 0, 0], 'a clear dot of a premultiplied canvas has no light'); [102, 51, 25.5, 127.5].forEach((v, k) => near(at(150)[k], v, 1.1, 'half swatch in the canvas, channel ' + k)); [...BYTES, 255].forEach((v, k) => near(at(250)[k], v, 1, 'opaque swatch in the canvas, channel ' + k));
  const [n, h, f] = await p.call('pixels', CAM, PLAIN, W, H, [[50.5, 50.5], [150.5, 50.5], [250.5, 50.5]]); assert.deepEqual(n.rgba, [0, 0, 0, 0]); assert.ok(n.linear.every((v) => v === 0), 'nothing stored where nothing is');
  [...BYTES, 127.5].forEach((v, k) => near(h.rgba[k], v, 2, 'readPixel of the half swatch, straight, channel ' + k)); [...BYTES, 255].forEach((v, k) => near(f.rgba[k], v, 1, 'readPixel of the opaque swatch, channel ' + k)); COLOR.forEach((v, k) => { near(h.linear[k], lin(v) / 2, .002, 'stored light of the half swatch, premultiplied, channel ' + k); near(f.linear[k], lin(v), .002, 'stored light of the opaque swatch, channel ' + k); }); near(h.linear[3], .5, .002, 'stored alpha');
  // What a person sees: the browser lays the canvas over the page
  for (const [css, g] of [['rgb(255,255,255)', 255], ['rgb(20,20,20)', 20]]) { await p.call('under', css); await p.call('draw', CAM, PLAIN, W, H); await p.js('new Promise((r)=>requestAnimationFrame(()=>requestAnimationFrame(r)))'); await p.call('draw', CAM, PLAIN, W, H); const s = readPNG(Buffer.from((await p.cmd('Page.captureScreenshot', {format: 'png'})).data, 'base64')); [g, g, g].forEach((v, k) => near(s.at(50, 50)[k], v, 1, `the page behind the transparent swatch, ${css}`)); BYTES.forEach((v, k) => { near(s.at(150, 50)[k], (v + g) / 2, 2, `half swatch on the page over ${css}, channel ${k}`); near(s.at(250, 50)[k], v, 1, `opaque swatch on the page, channel ${k}`); }); }
});

test('a finished, lit picture: a transparent PNG laid over a ground gives what the renderer shows on that ground', async (t) => {
  need(); const mats = {none: mat(COLOR, 0, {ior: 1.5}), half: mat(COLOR, .5, {ior: 1.5}), full: mat(COLOR, 1, {ior: 1.5})}; await p.call('set', THREE, mats, {}, SUN);
  for (const aa of ['off', 'supersample']) { const g = await files({...LIT, aa, dither: false}, {depth: 16}), c = [50, 150, 250].map((x) => g.at(x, 50).map((v) => v / 65535)); t.diagnostic(`${aa}: alpha of opacity 0, .5 and 1 in the lit picture: ${c.map((x) => (x[3] * 255).toFixed(1)).join(', ')} of 255`);
    assert.ok(c[2][0] > .1, 'the lit fixture must not be black: ' + c[2]);
    for (const ground of [[1, 1, 1], [.05, .05, .05], [.2, .5, .8]]) { const d = Buffer.from(await p.call('shown', CAM, {...LIT, aa, dither: false, background: [...ground, 1]}, W, H), 'base64'); [50, 100, 150, 250].forEach((x) => { const s = g.at(x, 50).map((v) => v / 65535), want = over(s.slice(0, 3), s[3], ground); want.forEach((v, k) => near(d[(50 * W + x) * 4 + k], v * 255, 1.6, `${aa}, column ${x}, ground ${ground}, channel ${k}`)); }); } }
});

test('opacity in a lit picture: 0 leaves nothing, half covers half, 1 covers all', async () => {
  need(); await p.call('set', THREE, {none: mat(COLOR, 0, {ior: 1.5}), half: mat(COLOR, .5, {ior: 1.5}), full: mat(COLOR, 1, {ior: 1.5})}, {}, SUN); const g = await files(LIT, {depth: 8}), [n, h, f] = [50, 150, 250].map((x) => g.at(x, 50));
  assert.deepEqual([n[3] <= 1, Math.abs(h[3] - 127.5) <= 2, f[3]], [true, true, 255], `alpha after the PNG must be 0, 127.5 and 255 for a matte sheet (the outer two are seen 36 degrees from the side); it is ${n[3]}, ${h[3]} and ${f[3]}`);
});

// Refractive index 1 is the index of air: by Fresnel's law such a sheet reflects and bends nothing, so opacity alone decides what is seen. Each sheet stands in the same place, so angle and light are the same.
test('a lit sheet with the index of air: its alpha is its opacity and its straight colour does not depend on it', async (t) => {
  // One step of 8 bits is allowed, as everywhere here: less cannot be seen.
  need(); const at = async (x, a) => { await p.call('set', [[x, 0, 1.6, 1.6, 'x']], {x: mat(COLOR, a)}, {}, SUN); return (await files({...LIT, tone: false, dither: false}, {depth: 16})).at(x ? 50 : 150, 50).map((v) => v / 65535); };
  const side = [], front = []; for (const a of [0, .25, .5, .75, 1]) { side.push(await at(-2.9, a)); front.push(await at(0, a)); } t.diagnostic(`from the front: ${front.map((c) => c.map((v) => v.toFixed(4)))}; from the side: ${side.map((c) => c.map((v) => v.toFixed(4)))}`);
  const full = front[4]; assert.ok(full[0] > full[1] && full[1] > full[2] && full[0] > .1 && full[0] < 1, 'the fixture must be neither black nor burnt out: ' + full);
  [.25, .5, .75, 1].forEach((a, i) => { near(front[i + 1][3], a, 1 / 255, `alpha of opacity ${a} from the front`); [0, 1, 2].forEach((k) => near((front[i + 1][k] - full[k]) * a, 0, 1 / 255, `straight colour ${k} of opacity ${a}, times its cover`)); });
  near(front[0][3], 0, 1 / 255, 'alpha of opacity 0 from the front'); near(side[0][3], 0, 1 / 255, 'alpha of opacity 0 seen 36 degrees from the side');
});

test('a picture with alpha on a sheet: its texels come through exactly, and hidden colours under alpha 0 do not leak', async () => {
  need(); const data = [...SW[0], ...SW[1], ...SW[2]], tex = {w: 3, h: 1, data}; await p.call('set', [[0, 0, 2.4, 1.6, 'x']], {x: mat([1, 1, 1], 1, {map: 'pic'})}, {pic: tex});
  // The sheet is 82 pixels wide, so the middles of its texels are 27.5 pixels apart
  const g = await files({...PLAIN, aa: 'off'}), [n, h, f] = [122, 150, 177].map((x) => g.at(x, 50)); assert.equal(n[3], 0, 'transparent texel'); [...BYTES, 128].forEach((v, k) => near(h[k], v, 2, `half texel, channel ${k} of ${h}`)); [...BYTES, 255].forEach((v, k) => near(f[k], v, 1, `opaque texel, channel ${k} of ${f}`));
  // Red next to clear white, smoothed: every dot must stay red
  await p.call('set', [[0, 0, 2.4, 1.6, 'x']], {x: mat([1, 1, 1], 1, {map: 'pic', filter: 'linear'})}, {pic: {w: 2, h: 1, data: [255, 0, 0, 255, 255, 255, 255, 0]}}); const s = await files({...PLAIN, aa: 'off'}); let soft = 0; for (let x = 105; x < 195; x++) { const c = s.at(x, 50); if (c[3] > 8 && c[3] < 250) { soft++; [255, 0, 0].forEach((v, k) => near((c[k] - v) * c[3] / 255, 0, 3, `column ${x}, ${c}: white from under alpha 0 shows, channel ${k}`)); } } assert.ok(soft > 10, 'the fixture needs a soft step, found ' + soft + ' dots');
});

test('a person gives a thing half opacity and exports a transparent PNG from the workspace', async (t) => {
  const q = await page('/app', 1280, 800); try {
    await q.call('app', SCENE([{alpha: 0}, {alpha: 1}, {alpha: 1}])); await q.until("[...document.querySelectorAll('#root canvas')].some(c=>c.getBoundingClientRect().width>100)", 'the picture'); await wait(1200);
    const spot = (re, sel = 'button,[role=menuitem]') => q.until(`(()=>{const e=[...document.querySelectorAll('#root ${sel.split(',').join(',#root ')}')].filter(e=>${re}.test((e.getAttribute('aria-label')||e.textContent).trim())&&e.getBoundingClientRect().width).at(-1);if(!e)return null;const r=e.getBoundingClientRect();return[r.x+r.width/2,r.y+r.height/2]})()`, 'something to press: ' + re), press = async (...a) => q.click(...await spot(...a));
    // The middle swatch starts opaque and gets its opacity by hand
    await press('/^half$/i'); await q.until("/opacity/i.test(document.getElementById('root').innerText)", 'an Opacity setting for the thing that was picked');
    const now_ = await q.js("(()=>{const all=[...document.querySelectorAll('#root input')].filter(i=>/opacity/i.test((i.getAttribute('aria-label')||'')+' '+[...(i.labels||[])].map(l=>l.textContent).join(' ')));const i=all.find(i=>i.type==='range')||all[0];if(!i)return null;const had=i.value;i.value=.5;for(const e of['input','change'])i.dispatchEvent(new Event(e,{bubbles:true}));return[had,i.value,i.min,i.max]})()"); assert.deepEqual(now_, ['1', '0.5', '0', '1'], 'the Opacity setting: value before, after, smallest, largest'); await wait(600);
    const out = {}; for (const depth of [8, 16]) { await press('/^export$/i'); await press('/^picture/i'); await q.until("document.querySelector('[role=dialog] input[type=number]')", 'the export dialog');
      const set = await q.js(`(()=>{const d=document.querySelector('[role=dialog]'),n=[...d.querySelectorAll('input[type=number]')],put=(e,v)=>{e.value=v;e.dispatchEvent(new Event('change',{bubbles:true}))};const shape=d.querySelector('select');if(shape){const o=[...shape.options].find(o=>/free/i.test(o.textContent));if(o){shape.value=o.value;shape.dispatchEvent(new Event('change',{bubbles:true}))}}put(n[0],300);put(n[1],100);const tick=(re,on)=>{const l=[...d.querySelectorAll('label')].find(l=>re.test(l.textContent)),i=l&&l.querySelector('input');if(!i)return null;if(i.checked!==on)i.click();return i.checked};return{clear:tick(/transparent/i,true),deep:tick(/16 bit/i,${depth === 16}),size:n.map(x=>x.value)}})()`);
      assert.deepEqual(set, {clear: true, deep: depth === 16, size: ['300', '100']}, 'the dialog must offer a transparent background, 16 bits and a size'); const had = await q.js('T.files.length'); await q.js("[...document.querySelectorAll('[role=dialog] button')].find(b=>/^export$/i.test(b.textContent.trim())).click()"); await q.until('T.files.length>' + had, 'the exported file'); await wait(400);
      const g = readPNG(Buffer.from(await q.js('T.files.at(-1).bytes'), 'base64')); assert.deepEqual([g.w, g.h, g.bits, g.color], [300, 100, depth, 6], 'size, depth and RGBA of the exported file'); const full = depth === 16 ? 65535 : 255; out[depth] = [5, 100, 50, 150, 250].map((x) => g.at(x, 50).map((v) => +(v * 255 / full).toFixed(1))); }
    t.diagnostic('exported: ' + JSON.stringify(out));
    await press('/^tools$/i', '[role=tab]').catch(() => 0); const pix = await spot('/pixel/i').catch(() => null); if (pix) { await q.click(...pix); await wait(500); } const said = await q.js("document.getElementById('root').innerText"); t.diagnostic('the workspace shows "Stored, linear": ' + /stored, linear/i.test(said) + '; says "premultiplied" anywhere: ' + /premultipl/i.test(said) + '; says "straight": ' + /straight/i.test(said));
    for (const [depth, [edge, gap, n, h, f]] of Object.entries(out)) { assert.deepEqual([edge[3], gap[3]], [0, 0], depth + ' bits: the empty places must be clear'); for (const c of [h, f]) assert.ok(c[0] > c[1] + 20 && c[1] > c[2] + 20, `${depth} bits: a lit swatch of 204, 102, 51 must stay orange, it is ${c}`); near(f[3], 255, 0, depth + ' bits: alpha of the opaque swatch'); near(h[3], 127.5, 2, depth + ' bits: alpha of the swatch with opacity .5'); }
    [0, 1, 2, 3].forEach((k) => [3, 4].forEach((i) => near(out[8][i][k], out[16][i][k], 2, `8 and 16 bits show the same picture, place ${i}, channel ${k}`))); assert.deepEqual(await q.js('T.said'), [], 'the workspace reported errors');
    assert.ok(out[8][2][3] <= 1 && out[16][2][3] <= 1, `alpha of the swatch with opacity 0 must be 0; it is ${out[8][2][3]} in 8 bits and ${out[16][2][3]} in 16 bits, of 255`);
  } finally { await q.close(); }
});

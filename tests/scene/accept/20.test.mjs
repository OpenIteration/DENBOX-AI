// Pictures on things: they lie the right way up, can be moved, sized, turned, repeated or stopped at the edge, and smoothed,
// also after a change and after a file was read in.
// Run: node --test tests/scene/accept/20.test.mjs
// The numbered grid of this test has 8 x 8 squares; the colour of a square IS its number (red = column, green = row), so every dot of a picture can be read.
// Where each square belongs is worked out here with rays and the definitions of repeat, clamp and mirror, not taken from the engine. uv (0,0) is the lower left corner
// of a picture, as the scene document has it; in GLB it is the upper left. Nothing is skipped: what is missing fails.
import test, { before, after } from 'node:test';
import assert from 'node:assert/strict';
import { spawn } from 'node:child_process';
import { createServer } from 'node:http';
import { mkdtemp, readFile, rm } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join, resolve, extname } from 'node:path';
import { deflateSync, inflateSync } from 'node:zlib';

const root = resolve(import.meta.dirname, '../../..');
const engine = async (name, ...names) => {
  let m; try { m = await import(join(root, 'scene', name)); } catch (e) { assert.fail(`scene/${name} is needed for row 20 and cannot be loaded: ${e.message}`); }
  for (const n of names) assert.equal(typeof m[n], 'function', `scene/${name} has no function "${n}", which this test calls`); return m;
};

// ------------------------------------------------------------------ mathematics of this test, used in Node and in the page
const OWN = `
const sub = (a, b) => a.map((x, i) => x - b[i]), add = (a, b) => a.map((x, i) => x + b[i]), mul = (a, k) => a.map((x) => x * k), dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
const cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]], unit = (a) => mul(a, 1 / Math.hypot(...a));
/** The colour of a square: column from the left, row from the top. */
const ink = (col, row) => [30 + 28 * col, 30 + 28 * row, 120];
/** A grid of cols x rows squares, each k dots wide: straight alpha, first row on top. */
function gridPicture(cols = 8, rows = 8, k = 8) { const w = cols * k, h = rows * k, rgba = new Uint8Array(w * h * 4); for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) rgba.set([...ink(Math.floor(x / k), Math.floor(y / k)), 255], (y * w + x) * 4); return { w, h, width: w, height: h, rgba, data: rgba }; }
/** Where a coordinate beyond 0..1 is read. */
const WRAP = { repeat: (t) => t - Math.floor(t), clamp: (t) => Math.min(1, Math.max(0, t)), mirror: (t) => { const m = t - 2 * Math.floor(t / 2); return m > 1 ? 2 - m : m; } };
const square = (u, v, wrap = 'repeat', cols = 8, rows = 8) => { const f = WRAP[wrap]; return [Math.min(cols - 1, Math.floor(f(u) * cols)), Math.min(rows - 1, Math.floor((1 - f(v)) * rows))]; };
/** A flat sheet: at is the corner with uv from, u and v are its whole sides, to is the uv of the far corner. */
const sheetOf = (at, u, v, from = [0, 0], to = [1, 1], mat = 'g') => { const n = unit(cross(u, v)), P = [at, add(at, u), add(add(at, u), v), add(at, v)]; return { pos: new Float32Array(P.flat()), nor: new Float32Array([n, n, n, n].flat()), uv: new Float32Array([from[0], from[1], to[0], from[1], to[0], to[1], from[0], to[1]]), idx: new Uint32Array([0, 1, 2, 0, 2, 3]), groups: [{ start: 0, count: 6, mat }] }; };
`;
const { sub, dot, cross, unit, ink, gridPicture, square, sheetOf } = new Function(OWN + 'return { sub, dot, cross, unit, ink, gridPicture, square, sheetOf };')();

// ------------------------------------------------------------------ own PNG writer and reader: a codec that turns pictures over both when writing and when reading must not go unseen
const crcOf = (b) => { let c = ~0; for (const x of b) { c ^= x; for (let k = 0; k < 8; k++) c = c & 1 ? c >>> 1 ^ 0xedb88320 : c >>> 1; } return ~c >>> 0; };
function pngOf({ rgba, w, h }) {
  const part = (type, data) => { const b = Buffer.alloc(12 + data.length); b.writeUInt32BE(data.length, 0); b.write(type, 4, 'latin1'); Buffer.from(data).copy(b, 8); b.writeUInt32BE(crcOf(b.subarray(4, 8 + data.length)), 8 + data.length); return b; };
  const head = Buffer.alloc(13); head.writeUInt32BE(w, 0); head.writeUInt32BE(h, 4); head[8] = 8; head[9] = 6; const raw = Buffer.alloc((w * 4 + 1) * h); for (let y = 0; y < h; y++) Buffer.from(rgba.buffer, rgba.byteOffset + y * w * 4, w * 4).copy(raw, y * (w * 4 + 1) + 1);
  return new Uint8Array(Buffer.concat([Buffer.from([137, 80, 78, 71, 13, 10, 26, 10]), part('IHDR', head), part('IDAT', deflateSync(raw)), part('IEND', Buffer.alloc(0))]));
}
function readPNG(bytes) {
  const b = Buffer.from(bytes), data = []; let at = 8, w, h, n; while (at < b.length) { const len = b.readUInt32BE(at), type = b.toString('latin1', at + 4, at + 8), d = b.subarray(at + 8, at + 8 + len); at += 12 + len; if (type === 'IHDR') { w = d.readUInt32BE(0); h = d.readUInt32BE(4); n = { 2: 3, 6: 4 }[d[9]]; assert.ok(d[8] === 8 && n && !d[12], 'this test reads PNG with 8 bits, RGB or RGBA, not interlaced'); } if (type === 'IDAT') data.push(d); }
  const raw = inflateSync(Buffer.concat(data)), row = w * n, px = Buffer.alloc(row * h), rgba = new Uint8Array(w * h * 4).fill(255);
  for (let y = 0; y < h; y++) { const f = raw[y * (row + 1)]; for (let x = 0; x < row; x++) { const a = x < n ? 0 : px[y * row + x - n], u = y ? px[(y - 1) * row + x] : 0, c = y && x >= n ? px[(y - 1) * row + x - n] : 0, p = a + u - c, pa = Math.abs(p - a), pb = Math.abs(p - u), pc = Math.abs(p - c); px[y * row + x] = raw[y * (row + 1) + 1 + x] + [0, a, u, (a + u) >> 1, pa <= pb && pa <= pc ? a : pb <= pc ? u : c][f]; } }
  for (let i = 0; i < w * h; i++) for (let k = 0; k < n; k++) rgba[i * 4 + k] = px[i * n + k]; return { w, h, rgba };
}

// ------------------------------------------------------------------ own GLB writer and reader, so that import and export are not judged by each other
function glbOf(json, bin) {
  const j = Buffer.from(JSON.stringify(json)), jp = Buffer.concat([j, Buffer.alloc(-j.length & 3, 32)]), bp = Buffer.concat([bin, Buffer.alloc(-bin.length & 3)]), h = Buffer.alloc(20), b = Buffer.alloc(8);
  h.writeUInt32LE(0x46546c67, 0); h.writeUInt32LE(2, 4); h.writeUInt32LE(28 + jp.length + bp.length, 8); h.writeUInt32LE(jp.length, 12); h.writeUInt32LE(0x4e4f534a, 16); b.writeUInt32LE(bp.length, 0); b.writeUInt32LE(0x4e4942, 4);
  return new Uint8Array(Buffer.concat([h, jp, b, bp]));
}
function readGLB(bytes) { const b = Buffer.from(bytes), n = b.readUInt32LE(12), json = JSON.parse(b.subarray(20, 20 + n)), bin = b.subarray(28 + n); return { json, bin, floats: (i) => { const a = json.accessors[i], v = json.bufferViews[a.bufferView], at = (v.byteOffset || 0) + (a.byteOffset || 0), k = { VEC2: 2, VEC3: 3 }[a.type]; assert.equal(a.componentType, 5126); return Array.from({ length: a.count * k }, (_, j) => bin.readFloatLE(at + j * 4)); } }; }
/** A sheet 2 x 2 in the plane z = 0 looking to +z, as another program would write it: uv (0,0) is the UPPER left corner of the picture. */
async function foreignGLB({ sampler, extension, uv = [0, 1, 1, 1, 1, 0, 0, 0] } = {}) {
  const png = Buffer.from(pngOf(gridPicture()));
  const pos = Buffer.from(new Float32Array([-1, -1, 0, 1, -1, 0, 1, 1, 0, -1, 1, 0]).buffer), nor = Buffer.from(new Float32Array([0, 0, 1, 0, 0, 1, 0, 0, 1, 0, 0, 1]).buffer), tex = Buffer.from(new Float32Array(uv).buffer), idx = Buffer.from(new Uint32Array([0, 1, 2, 0, 2, 3]).buffer);
  const parts = [pos, nor, tex, idx, png]; let at = 0; const bufferViews = parts.map((p) => { const v = { buffer: 0, byteOffset: at, byteLength: p.length }; at += p.length; return v; });
  const json = { asset: { version: '2.0' }, scene: 0, scenes: [{ nodes: [0] }], nodes: [{ mesh: 0, name: 'Sheet' }], meshes: [{ primitives: [{ attributes: { POSITION: 0, NORMAL: 1, TEXCOORD_0: 2 }, indices: 3, material: 0 }] }],
    materials: [{ name: 'Grid', pbrMetallicRoughness: { baseColorTexture: { index: 0, ...(extension && { extensions: { KHR_texture_transform: extension } }) }, metallicFactor: 0, roughnessFactor: 1 } }], textures: [{ source: 0, ...(sampler && { sampler: 0 }) }], ...(sampler && { samplers: [sampler] }), images: [{ bufferView: 4, mimeType: 'image/png' }], ...(extension && { extensionsUsed: ['KHR_texture_transform'] }),
    accessors: [{ bufferView: 0, componentType: 5126, count: 4, type: 'VEC3', min: [-1, -1, 0], max: [1, 1, 0] }, { bufferView: 1, componentType: 5126, count: 4, type: 'VEC3' }, { bufferView: 2, componentType: 5126, count: 4, type: 'VEC2' }, { bufferView: 3, componentType: 5125, count: 6, type: 'SCALAR' }], bufferViews, buffers: [{ byteLength: at }] };
  return glbOf(json, Buffer.concat(parts));
}

/** A scene with the grid of this test on some shapes. Asset "grid" is a PNG made from it. */
async function sceneWith(objects, material = {}) {
  const { emptyScene, makeAsset, load } = await engine('model.mjs', 'emptyScene', 'makeAsset', 'load', 'apply', 'buildMeshes'), s = structuredClone(emptyScene('Grid'));
  s.assets.grid = makeAsset('image/png', pngOf(gridPicture()));
  s.materials.m1 = { name: 'Grid', color: [1, 1, 1], alpha: 1, metal: 0, rough: 1, ior: 1.5, emit: 0, double: false, map: 'grid', wrap: 'repeat', filter: 'nearest', ...material };
  objects.forEach((o, i) => { const id = 'o' + (i + 1); s.objects[id] = { id, name: o.name || 'Part ' + (i + 1), kind: o.kind || 'mesh', parent: o.parent || null, visible: true, transform: { t: o.t || [0, 0, 0], r: o.r || [0, 0, 0], s: o.s || [1, 1, 1] }, mat: 'm1', source: o.source }; });
  s.next = objects.length + 2; return load(JSON.stringify(s));
}

// ------------------------------------------------------------------ without a browser
/** Reads the 64 numbers of a grid picture. The digits are learnt from the squares 1 to 9 and the 0 of 10; every other number must then be made of just those digits. */
function readNumbers({ rgba, w, h }) {
  assert.equal(w, h, 'the numbered grid is square'); const k = w / 8, dark = (x, y) => { const i = (y * w + x) * 4; return Math.max(0, 1 - (rgba[i] + rgba[i + 1] + rgba[i + 2]) / 3 / 110); }, digits = [];
  for (let n = 0; n < 64; n++) { const x0 = (n % 8) * k, y0 = (n >> 3) * k, a = Math.round(k * .17), b = Math.round(k * .94), cols = []; for (let x = a; x < b; x++) { let v = 0; for (let y = Math.round(k * .25); y < k * .875; y++) v = Math.max(v, dark(x0 + x, y0 + y)); cols.push(v > .15); }
    const parts = []; let from = -1; cols.push(false); cols.forEach((v, i) => { if (v && from < 0) from = i; if (!v && from >= 0) { parts.push([from + a, i + a]); from = -1; } });
    digits.push(parts.map(([l, r]) => { let top = 1e9, end = -1; for (let y = Math.round(k * .25); y < k * .875; y++) for (let x = l; x < r; x++) if (dark(x0 + x, y0 + y) > .15) { top = Math.min(top, y); end = Math.max(end, y + 1); } const shape = []; for (let j = 0; j < 12; j++) for (let i = 0; i < 12; i++) { let v = 0, m = 0; for (let q = 0; q < 3; q++) for (let p = 0; p < 3; p++) { v += dark(x0 + Math.min(r - 1, Math.floor(l + (i + (p + .5) / 3) / 12 * (r - l))), y0 + Math.min(end - 1, Math.floor(top + (j + (q + .5) / 3) / 12 * (end - top)))); m++; } shape.push(v / m); } return { shape, wide: (r - l) / (end - top) }; })); }
  const count = digits.map((d) => d.length); assert.deepEqual(count, Array.from({ length: 64 }, (_, n) => n < 9 ? 1 : 2), 'how many digits each square shows'); const known = [digits[9][1], ...digits.slice(0, 9).map((d) => d[0])], far = (a, b) => Math.sqrt(a.shape.reduce((s, v, i) => s + (v - b.shape[i]) ** 2, 0) / 144) + Math.abs(a.wide - b.wide);
  return { known, numbers: digits.map((d) => Number(d.map((q) => known.map((z, i) => [far(q, z), i]).sort((x, y) => x[0] - y[0])[0][1]).join(''))) };
}
function goodNumbers(picture) {
  const { known, numbers } = readNumbers(picture); assert.deepEqual(numbers, Array.from({ length: 64 }, (_, i) => i + 1), 'the numbers from left to right and then down'); const ink_ = (d, f) => { let n = 0; known[d].shape.forEach((v, i) => { if (f(i % 12, Math.floor(i / 12))) n += v; }); return n; };
  // 7: bar at the top, foot left of the end of the bar. 6 is heavy below, 9 above. 4: its upright is on the right.
  assert.ok(ink_(7, (x, y) => y < 3) > 1.5 * ink_(7, (x, y) => y > 8), 'the 7 stands on its head'); assert.ok(ink_(7, (x, y) => y > 8 && x < 7) > ink_(7, (x, y) => y > 8 && x > 7), 'the 7 is mirrored'); assert.ok(ink_(6, (x, y) => y > 5) > ink_(6, (x, y) => y < 6) && ink_(9, (x, y) => y < 6) > ink_(9, (x, y) => y > 5), '6 and 9 are upside down'); assert.ok(ink_(4, (x, y) => y > 8 && x > 5) > 3 * ink_(4, (x, y) => y > 8 && x < 6), 'the 4 is mirrored');
}
test('20 numbered grid: the squares show 1 to 64, from left to right and then down, upright and not mirrored', async () => {
  const { texture } = await engine('looks.mjs', 'texture'), t = texture('grid', 512, 1); assert.deepEqual([t.w, t.h, t.rgba.length], [512, 512, 512 * 512 * 4]); goodNumbers(t);
});

test('20 seams: no triangle of a shape runs backwards through the whole picture', async () => {
  const m = await engine('mesh.mjs', 'box', 'plane', 'cylinder', 'sphere'), { lathe } = await engine('model.mjs', 'lathe'), list = { box: m.box(1, 2, 3), plane: m.plane(1, 2, 3, 2), cylinder: m.cylinder(.5, 1, 32), cone: m.cylinder(.5, 1, 32, 0), sphere: m.sphere(.5, 32), lathe: lathe([[0, 0], [.4, 0], [.3, .5]], 32) };
  for (const [n, x] of Object.entries(list)) { assert.ok(x.idx.length >= 6, `${n} has no triangles`);
    // Seen from outside every triangle shows its picture unmirrored (the area in uv is above zero), and the picture is used from edge to edge.
    let mirrored = 0, flat = 0, inward = 0; for (let t = 0; t < x.idx.length; t += 3) { const [a, b, c] = [0, 1, 2].map((k) => x.idx[t + k]), P = (i) => [...x.pos.slice(i * 3, i * 3 + 3)], U = (i) => x.uv.slice(i * 2, i * 2 + 2), [p, q, o] = [U(a), U(b), U(c)], area = (q[0] - p[0]) * (o[1] - p[1]) - (q[1] - p[1]) * (o[0] - p[0]); if (dot(cross(sub(P(b), P(a)), sub(P(c), P(a))), [...x.nor.slice(a * 3, a * 3 + 3)]) < 0) inward++; if (area < -1e-9) mirrored++; else if (area < 1e-9) flat++; }
    assert.deepEqual({ inward, mirrored, flat }, { inward: 0, mirrored: 0, flat: 0 }, n); for (const k of [0, 1]) { const c = [...x.uv].filter((_, i) => i % 2 === k); assert.ok(Math.min(...c) < 1e-6 && Math.max(...c) > 1 - 1e-6, `${n}: ${'uv'[k]} does not reach from 0 to 1`); }
    assert.equal(x.uv.length / 2, x.pos.length / 3, `${n}: one uv for each corner`); assert.ok(x.uv.every((v) => v >= -1e-6 && v <= 1 + 1e-6), `${n}: uv outside 0..1`);
    for (let t = 0; t < x.idx.length; t += 3) { const u = [0, 1, 2].map((k) => x.uv[x.idx[t + k] * 2]); if (n === 'cylinder' || n === 'cone' || n === 'lathe' || n === 'sphere') { const y = [0, 1, 2].map((k) => x.nor[x.idx[t + k] * 3 + 1]); if (y.every((v) => Math.abs(v) > .999)) continue; assert.ok(Math.max(...u) - Math.min(...u) <= 1 / 32 + 1e-5, `${n}, triangle ${t / 3}: u ${u}`); } } }
});

test('20 a cut keeps every picture in its place on the sides that stay', async () => {
  const { buildMeshes } = await engine('model.mjs', 'buildMeshes'), s = await sceneWith([{ name: 'Whole', source: { shape: 'box', w: 2, h: 2, d: 2 } }, { name: 'Tool', t: [1, 1, 1], source: { shape: 'box', w: 1, h: 1, d: 1 } }]);
  const { apply } = await engine('model.mjs', 'apply'), cut = apply(s, [{ op: 'csg', how: 'subtract', a: 'o1', b: 'o2' }]).scene, id = Object.keys(cut.objects).find((k) => cut.objects[k].kind === 'csg');
  const built = buildMeshes(cut, 0), it = built.items.find((x) => x.id === id); assert.ok(it?.mesh, 'the cut made no mesh: ' + JSON.stringify(built.errors)); const { pos, uv, nor } = it.mesh; let checked = 0, wrong = [];
  // Front (+z): u to the right, v up. Right (+x): u towards -z. Only corners on the sides of the big box.
  for (let i = 0; i < pos.length / 3; i++) { const p = [...pos.slice(i * 3, i * 3 + 3)], n = [...nor.slice(i * 3, i * 3 + 3)], want = n[2] > .99 && p[2] > .999 ? [(p[0] + 1) / 2, (p[1] + 1) / 2] : n[0] > .99 && p[0] > .999 ? [(1 - p[2]) / 2, (p[1] + 1) / 2] : null; if (!want) continue; checked++; if (want.some((w, k) => Math.abs(w - uv[i * 2 + k]) > 1e-4)) wrong.push({ p, want, got: [...uv.slice(i * 2, i * 2 + 2)] }); }
  assert.ok(checked >= 10, `${checked} corners`); assert.deepEqual(wrong, []);
});

test('20 repeat, clamp and filter can be set, undone, saved; nonsense is refused with a sentence and changes nothing', async () => {
  const { apply, history, save, load } = await engine('model.mjs', 'apply', 'history', 'save', 'load'), s = await sceneWith([{ source: { shape: 'plane', w: 1, d: 1 } }]), before_ = save(s), h = history(s);
  for (const [path, values] of [['wrap', ['clamp', 'mirror', 'repeat']], ['filter', ['linear', 'nearest', 'mip']]]) for (const value of values) { const was = h.scene().materials.m1[path]; h.apply([{ op: 'set', id: 'm1', path, value }]); assert.equal(h.scene().materials.m1[path], value); assert.equal(load(save(h.scene())).materials.m1[path], value, `${path} ${value} after saving`); if (was !== value) { h.undo(); assert.equal(h.scene().materials.m1[path], was, `${path} after undo`); h.redo(); assert.equal(h.scene().materials.m1[path], value); } }
  const { makeAsset, packMesh } = await engine('model.mjs', 'makeAsset', 'packMesh'), { box } = await engine('mesh.mjs', 'box'), other = apply(s, [{ op: 'add', type: 'asset', id: 'shape', value: makeAsset('model/x-denbox-mesh', packMesh(box(1))) }]).scene;
  for (const e of [{ path: 'wrap', value: 'tile' }, { path: 'wrap', value: null }, { path: 'wrap', value: 10497 }, { path: 'filter', value: 'best' }, { path: 'filter', value: ['mip'] }, { path: 'map', value: 'not-there' }, { path: 'map', value: 'shape' }, { path: 'map', value: 'https://example.com/a.png' }, { path: 'map', value: '__proto__' }])
    assert.throws(() => apply(other, [{ op: 'set', id: 'm1', ...e }]), (x) => x instanceof Error && x.message.length > 15 && /\s/.test(x.message), `${JSON.stringify(e)} was taken`);
  assert.equal(save(s), before_);
});

// Any setting that moves, sizes or turns a picture on its thing counts, under whatever name and in whatever unit: what it does is judged by pixels.
const PLACES = /(^|[._])(uv|tile|tiles|tiling|repeats?|offset|shift|turn|angle|place|placement|mapping|picture|texture|map[._]?(scale|size|repeat|offset|shift|turn|rotation|angle|at))/i;
test('20 UV placement: a picture can be moved, sized and turned on a thing by an edit, and undone', async (t) => {
  const { fields, history, save } = await engine('model.mjs', 'fields', 'history', 'save'), s = await sceneWith([{ source: { shape: 'box', w: 1, h: 1, d: 1 } }]), all = ['m1', 'o1'].flatMap((id) => fields(s, id).map((f) => ({ ...f, id }))), found = all.filter((f) => PLACES.test(f.path) && ['number', 'vector'].includes(f.type));
  assert.ok(found.length, 'Row 20 asks for UV placement, but neither a material nor an object has a setting for it. Without one a box, sheet, cylinder or ball made here shows its picture exactly once, so repeat, clamp and mirror change nothing on it. Settings there are: ' + all.map((f) => f.path).join(', '));
  // The large step is for turns in degrees only: a picture 31 times as small looks like a moved one between the dots of the screen.
  const did = new Set(), base = await ask('lines', save(s)), tried = []; assert.deepEqual(base, { cols: 7, rows: 7, askew: 0, first: '1,1' }, 'before any edit the side shows the picture once');
  for (const f of found) for (const [step, change] of [(v) => v + .25, (v) => (v || 1) * 2, (v) => v + 30].entries()) for (let k = 0; k < (f.type === 'vector' ? f.size : 1); k++) {
    const h = history(s), value = f.type === 'vector' ? f.value.map((v, i) => i === k ? change(v) : v) : change(f.value); try { h.apply([{ op: 'set', id: f.id, path: f.path, value }]); } catch { continue; }
    const r = await ask('lines', save(h.scene())), kind = r.askew > 1 ? 'turned' : [r.cols, r.rows].some((n) => n < 7 || n > 8) ? 'sized' : step < 2 && r.first !== base.first ? 'moved' : 'nothing'; did.add(kind); tried.push(`${f.path} = ${value}: ${kind}`); h.undo(); assert.equal(save(h.scene()), save(s), `${f.path} after undo`);
  }
  t.diagnostic(tried.join('; ')); assert.deepEqual(['moved', 'sized', 'turned'].filter((x) => !did.has(x)), [], 'what no setting does to the picture on the screen; tried: ' + tried.join('; '));
});

test('20 GLB export: corner places, wrap and filter say in glTF what the scene says', async () => {
  const { exportGLB } = await engine('codec.mjs', 'exportGLB'), WRAPS = { repeat: 10497, clamp: 33071, mirror: 33648 }, MIN = { nearest: 9728, linear: 9729, mip: 9987 };
  for (const wrap of Object.keys(WRAPS)) for (const filter of Object.keys(MIN)) {
    const { json, bin, floats } = readGLB(exportGLB(await sceneWith([{ source: { shape: 'box', w: 2, h: 2, d: 2 } }], { wrap, filter }), 0).bytes), sm = json.samplers[json.textures[json.materials[0].pbrMetallicRoughness.baseColorTexture.index].sampler];
    assert.deepEqual([sm.wrapS, sm.wrapT, sm.minFilter, sm.magFilter], [WRAPS[wrap], WRAPS[wrap], MIN[filter], filter === 'nearest' ? 9728 : 9729], `${wrap} ${filter}`);
    if (wrap === 'repeat' && filter === 'nearest') { const v = json.bufferViews[json.images[json.textures[json.materials[0].pbrMetallicRoughness.baseColorTexture.index].source].bufferView], own = gridPicture(), got = readPNG(bin.subarray(v.byteOffset || 0, (v.byteOffset || 0) + v.byteLength)); assert.deepEqual([got.w, got.h], [own.w, own.h]); assert.ok(Buffer.from(got.rgba).equals(Buffer.from(own.rgba)), 'the picture in the file has other dots than the one in the scene'); }
    const a = json.meshes[0].primitives[0].attributes, p = floats(a.POSITION), n = floats(a.NORMAL), t = floats(a.TEXCOORD_0); let seen = 0;
    for (let i = 0; i < p.length / 3; i++) if (n[i * 3 + 2] > .99) { seen++; assert.ok(Math.abs(t[i * 2] - (p[i * 3] + 1) / 2) < 1e-6 && Math.abs(t[i * 2 + 1] - (1 - p[i * 3 + 1]) / 2) < 1e-6, `front corner ${p.slice(i * 3, i * 3 + 3)} has uv ${t.slice(i * 2, i * 2 + 2)}; glTF counts v from the top`); } assert.equal(seen, 4);
  }
});

test('20 GLB import: what cannot be kept is said, never dropped in silence', async () => {
  const { importGLB } = await engine('codec.mjs', 'importGLB'), S = { wrapS: 10497, wrapT: 10497 }, mat = (r) => Object.values(r.scene.materials)[0];
  for (const [w, code] of [['repeat', 10497], ['clamp', 33071], ['mirror', 33648]]) assert.equal(mat(importGLB(await foreignGLB({ sampler: { wrapS: code, wrapT: code } }))).wrap, w);
  assert.equal(mat(importGLB(await foreignGLB())).wrap, 'repeat', 'glTF: without a sampler a picture repeats'); assert.equal(mat(importGLB(await foreignGLB({ sampler: { ...S, magFilter: 9728, minFilter: 9728 } }))).filter, 'nearest'); assert.equal(mat(importGLB(await foreignGLB({ sampler: { ...S, magFilter: 9729, minFilter: 9729 } }))).filter, 'linear');
  const plain = importGLB(await foreignGLB({ sampler: S })).notes; assert.deepEqual(plain.filter((n) => /repeat|direction|wrap|moved|placement|transform/i.test(n)), [], 'a file without any of this must not be told off');
  const mixed = importGLB(await foreignGLB({ sampler: { wrapS: 10497, wrapT: 33071 } })); assert.ok(mixed.notes.some((n) => /repeat|direction|wrap/i.test(n)), 'repeat in one direction and clamp in the other: ' + JSON.stringify(mixed.notes));
  const moved = importGLB(await foreignGLB({ extension: { offset: [.25, 0], scale: [2, 2] } })); assert.ok(moved.notes.some((n) => /moved|placement|transform/i.test(n)), 'KHR_texture_transform: ' + JSON.stringify(moved.notes));
  const bad = await foreignGLB({ uv: [NaN, 1, 1, 1, 1, 0, 0, 0] }); assert.throws(() => importGLB(bad), /cannot be opened|usable/i, 'uv that is not a number');
});

// ------------------------------------------------------------------ the page: real WebGL, real pixels
const PAGE = OWN + `
const W = 256, H = 256, D = Math.PI / 180, c = document.createElement('canvas'); c.width = W; c.height = H; document.body.append(c);
const { createRenderer } = await import('/scene/gl.mjs'), model = await import('/scene/model.mjs'), shapes = await import('/scene/mesh.mjs'), codec = await import('/scene/codec.mjs');
const R = createRenderer(c, {}); if (!R) throw new Error('createRenderer gave nothing: no WebGL2'); const gl = c.getContext('webgl2');
const EVEN = { size: 8, faces: Array.from({ length: 6 }, () => new Float32Array(8 * 8 * 3).fill(1)) }, LIGHT = { intensity: 1, lights: [], cube: EVEN }, PLAIN = { aa: 'off', dither: false, effects: false, tone: false, background: [0, 0, 0, 1] };
// White, dull, without any mirror and in light of strength 1 from everywhere: by the rules of light a dot then shows exactly the colour of the picture.
const glow = (more = {}) => ({ color: [1, 1, 1], emit: 0, metal: 0, rough: 1, ior: 1, alpha: 1, double: false, map: 'pic', wrap: 'repeat', filter: 'nearest', ...more });
const cam = (eye, target = [0, 0, 0], up = [0, 1, 0], fov = 40) => ({ eye, target, up, fov: fov * D, near: .05, far: 100 });
const grab = () => { gl.bindFramebuffer(gl.FRAMEBUFFER, null); const p = new Uint8Array(W * H * 4); gl.readPixels(0, 0, W, H, gl.RGBA, gl.UNSIGNED_BYTE, p); const e = gl.getError(); if (e) throw new Error('WebGL error ' + e); return p; };
const shot = (camera, o = {}) => { if (R.render(camera, { ...PLAIN, ...o }) === false) throw new Error('nothing was drawn'); return grab(); };
const at = (p, x, y) => { const i = ((H - 1 - y) * W + x) * 4; return [p[i], p[i + 1], p[i + 2]]; };
const I = [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1], draw = (mesh, material, pic, camera, o) => { R.setScene([{ id: 'a', mesh, mat: 'g', matrix: I }], { g: material }, { pic }, LIGHT); return shot(camera, o); };
/** The square a dot shows, or null when its colour is of no square. */
const read = (q, cols = 8, rows = 8, room = 6) => { const a = Math.round((q[0] - 30) / 28), b = Math.round((q[1] - 30) / 28); return a >= 0 && b >= 0 && a < cols && b < rows && ink(a, b).every((v, i) => Math.abs(v - q[i]) <= room) ? [a, b] : null; };
const rays = (k) => { const f = unit(sub(k.target, k.eye)), r = unit(cross(f, k.up)), u = cross(r, f), t = Math.tan(k.fov / 2); return (x, y) => add(f, add(mul(r, (x / W * 2 - 1) * t * W / H), mul(u, (1 - y / H * 2) * t))); };
/** Compares every second dot with the square that a ray finds on the sheet. Dots within a dot of a border between squares are left out. */
function compare(p, k, { at: o, u, v, from = [0, 0], to = [1, 1] }, wrap = 'repeat', cols = 8, rows = 8, room = 6) {
  const ray = rays(k), n = cross(u, v);
  return judge(p, (x, y) => { const d = ray(x, y), t = dot(n, sub(o, k.eye)) / dot(n, d), q = sub(add(k.eye, mul(d, t)), o), a = dot(q, u) / dot(u, u), b = dot(q, v) / dot(v, v); return t > 0 && a >= 0 && a <= 1 && b >= 0 && b <= 1 ? square(from[0] + (to[0] - from[0]) * a, from[1] + (to[1] - from[1]) * b, wrap, cols, rows).join() : null; }, cols, rows, room); }
function judge(p, want, cols = 8, rows = 8, room = 6) { const out = { checked: 0, wrong: 0, squares: 0, examples: [] }, had = new Set();
  for (let y = 1; y < H; y += 2) for (let x = 1; x < W; x += 2) { const w = want(x + .5, y + .5); if (w === null || [[-1, -1], [1, -1], [1, 1], [-1, 1]].some(([a, b]) => want(x + .5 + a, y + .5 + b) !== w)) continue; const got = read(at(p, x, y), cols, rows, room); out.checked++; had.add(w); if (String(got) !== w) { out.wrong++; if (out.examples.length < 3) out.examples.push({ x, y, want: w, got: got && got.join(), rgb: at(p, x, y) }); } }
  out.squares = had.size; return out; }
const SIDES = { right: [[1, 0, 0], [0, 0, -1], [0, 1, 0]], left: [[-1, 0, 0], [0, 0, 1], [0, 1, 0]], front: [[0, 0, 1], [1, 0, 0], [0, 1, 0]], back: [[0, 0, -1], [-1, 0, 0], [0, 1, 0]], top: [[0, 1, 0], [1, 0, 0], [0, 0, -1]], bottom: [[0, -1, 0], [1, 0, 0], [0, 0, 1]] };
/** One side of a box of half sizes s: outward n, u to the right and v up for someone who looks at it. */
const sideOf = (n, u, v, s) => { const k = (a) => a.map((x, i) => x * s[i]); return { at: sub(sub(k(n), k(u)), k(v)), u: mul(k(u), 2), v: mul(k(v), 2) }; };
const decoded = async (scene) => { const out = {}; for (const [k, a] of Object.entries(scene.assets)) if (/png/.test(a.type)) { const d = await codec.decodePNG(model.fromBase64(a.bytes)), w = d.w ?? d.width, h = d.h ?? d.height, data = d.data || d.rgba; out[k] = { width: w, height: h, data: new Uint8Array(data) }; } return out; };
const show = async (scene, camera) => { const b = model.buildMeshes(scene, 0), mats = Object.fromEntries(Object.entries(b.materials).map(([k, m]) => [k, { ...m, color: [1, 1, 1], emit: 0, ior: 1, rough: 1 }])); R.setScene(b.items, mats, await decoded(scene), LIGHT); return shot(camera); };
let tracer; const traced = async (camera) => { const m = await import('/scene/trace.mjs'); tracer ||= m.createTracer(R); let r; for (let i = 0; i < 4000; i++) { r = tracer.frame(camera, { samples: 256, tolerance: 0, ms: 20, bounces: 2, ...PLAIN }); if (!r || r.state !== 'tracing') break; } if (!r || r.state !== 'full' && r.state !== 'quiet') throw new Error('the tracer ended with ' + JSON.stringify(r)); return grab(); };
const WIDE = { at: [-1, -1, 0], u: [2, 0, 0], v: [0, 2, 0], from: [-1, -1.5], to: [2, 1.5] }, wideMesh = () => sheetOf(WIDE.at, WIDE.u, WIDE.v, WIDE.from, WIDE.to), GRID = gridPicture();
const spread = (p, half = 40) => { let lo = 255, hi = 0, sum = 0, n = 0, middle = 0; for (let y = H / 2 - half; y < H / 2 + half; y++) for (let x = W / 2 - half; x < W / 2 + half; x++) { const v = at(p, x, y)[0]; lo = Math.min(lo, v); hi = Math.max(hi, v); sum += v; n++; if (v > 12 && v < 243) middle++; } return { lo, hi, mean: Math.round(sum / n), between: middle }; };

globalThis.accept = {
  box() { const out = {}, s = [.8, .6, 1], mesh = shapes.box(1.6, 1.2, 2); for (const g of mesh.groups) g.mat = 'g'; for (const [name, [n, u, v]] of Object.entries(SIDES)) { const k = cam(mul(n, 4), [0, 0, 0], v), p = draw(mesh, glow(), GRID, k); const turns = name === 'top' || name === 'bottom' ? [[u, v], [v, mul(u, -1)], [mul(u, -1), mul(v, -1)], [mul(v, -1), u]] : [[u, v]]; out[name] = turns.map(([a, b]) => compare(p, k, sideOf(n, a, b, s))).sort((a, b) => a.wrong - b.wrong)[0]; } return out; },
  plane() { const k = cam([0, 4, 0], [0, 0, 0], [0, 0, -1]), mesh = shapes.plane(2, 1.5, 3, 2); for (const g of mesh.groups) g.mat = 'g'; return compare(draw(mesh, glow(), GRID, k), k, { at: [-1, 0, .75], u: [2, 0, 0], v: [0, 0, -1.5] }); },
  wraps(aa) { const out = {}, k = cam([0, 0, 3.2]); for (const wrap of ['repeat', 'clamp', 'mirror']) for (const filter of ['nearest', 'linear', 'mip']) out[wrap + ' ' + filter] = filter === 'nearest' ? compare(draw(wideMesh(), glow({ wrap }), GRID, k, { aa }), k, WIDE, wrap) : (() => { const big = gridPicture(8, 8, 32), kk = cam([0, 0, 1.2]); return compare(draw(wideMesh(), glow({ wrap, filter }), big, kk, { aa }), kk, WIDE, wrap); })(); return out; },
  /** A sheet that leans away: wrong perspective would bend the grid, most of all at the diagonal. */
  leaning() { const u = [2, 0, 0], v = [0, 2 * Math.cos(1.1), -2 * Math.sin(1.1)], q = { at: [-1, -.5, .8], u, v }, k = cam([.4, .5, 2.4], [0, 0, 0]); return compare(draw(sheetOf(q.at, u, v), glow(), GRID, k), k, q); },
  odd() { const out = {}, q = { at: [-1, -1, 0], u: [2, 0, 0], v: [0, 2, 0], from: [0, 0], to: [2, 2] }, k = cam([0, 0, 3.2]); for (const [cols, rows, dots] of [[5, 3, 7], [1, 7, 3], [7, 1, 5], [3, 8, 1]]) for (const wrap of ['repeat', 'clamp', 'mirror']) out[cols * dots + ' x ' + rows * dots + ' dots, ' + wrap] = compare(draw(sheetOf(q.at, q.u, q.v, q.from, q.to), glow({ wrap }), gridPicture(cols, rows, dots), k), k, q, wrap, cols, rows); return out; },
  /** A black and a white dot, made large. */
  large() { const pic = { width: 2, height: 1, data: new Uint8Array([0, 0, 0, 255, 255, 255, 255, 255]) }, out = {}, k = cam([0, 0, 1 / Math.tan(20 * D)]); for (const wrap of ['repeat', 'clamp']) for (const filter of ['nearest', 'linear', 'mip']) { const p = draw(sheetOf([-1, -1, 0], [2, 0, 0], [0, 2, 0]), glow({ filter, wrap }), pic, k); out[filter + ' ' + wrap] = [1, 63, 127, 128, 192, 254].map((x) => at(p, x, 128)[0]); } return out; },
  /** A checkerboard of single dots, much smaller than the dots of the screen. */
  small() { const n = 256, data = new Uint8Array(n * n * 4); for (let i = 0; i < n * n; i++) data.fill((i % n + Math.floor(i / n)) % 2 ? 255 : 0, i * 4, i * 4 + 3), data[i * 4 + 3] = 255; const out = {}; for (const filter of ['nearest', 'linear', 'mip']) out[filter] = spread(draw(sheetOf([-1, -1, 0], [2, 0, 0], [0, 2, 0], [0, 0], [7.3, 7.3]), glow({ filter }), { width: n, height: n, data }, cam([0, 0, 1 / Math.tan(20 * D)]))); return out; },
  /** Around round things, 45 degrees to both sides of the middle: columns must follow each other from left to right, also across the seam, and rows from top to bottom.
   *  A border may blend over a few dots, so a square counts from 3 dots on, and more than 4 dots together that belong to no square are a visible seam. */
  round() { const out = {}, follow = (squares) => { const l = [], runs = []; let gap = 0, most = 0; for (const q of squares) { const s = q && q.join(); if (s && runs.at(-1)?.s === s) runs.at(-1).n++; else runs.push({ s, q, n: 1 }); } for (const x of runs) if (x.s && x.n >= 3) { if (l.at(-1)?.join() !== x.s) l.push(x.q); gap = 0; } else most = Math.max(most, gap += x.n); return { l, most }; };
    for (const [n, mesh, radius, tall] of [['cylinder', shapes.cylinder(.8, 1.6, 64), .8, .8], ['sphere', shapes.sphere(.9, 64), .9, .9 * Math.SQRT1_2]]) for (const filter of ['nearest', 'linear', 'mip']) for (const times of [1, 3]) { const m = { ...mesh, uv: mesh.uv.map((x, i) => i % 2 ? x : x * times), groups: [{ start: 0, count: mesh.idx.length, mat: 'g' }] };
      for (let a = 0; a < 360; a += 45) { const k = cam([4 * Math.sin(a * D), 0, 4 * Math.cos(a * D)]), p = draw(m, glow({ filter }), gridPicture(8, 8, 32), k), half = (side, depth) => Math.floor(side / (4 - depth) / Math.tan(20 * D) * 128) - 3, w = half(radius * Math.SQRT1_2, radius * Math.SQRT1_2), h = half(tall, n === 'sphere' ? tall : radius);
        const across = follow(Array.from({ length: 2 * w }, (_, i) => read(at(p, 128 - w + i, 121)))), down = follow(Array.from({ length: 2 * h }, (_, i) => read(at(p, 121, 128 - h + i)))), cols = across.l.map((q) => q[0]), rows = down.l.map((q) => q[1]);
        if (cols.some((q, i) => i && q !== (cols[i - 1] + 1) % 8) || cols.length < 2 * times || across.most > 4 || rows.some((q, i) => i && q !== rows[i - 1] + 1) || rows.length < 4 || down.most > 4) out[n + ' ' + filter + ', ' + times + ' times, from ' + a] = { across: cols.join(''), down: rows.join(''), blurred: [across.most, down.most] }; } } return out; },
  /** Around a cylinder and a ball every dot against the square that its ray finds: u is the angle to the right over a whole turn, v the height (cylinder) or the latitude (ball).
   *  Where the picture begins is nowhere laid down, so the best of 64 starts counts, the same one for all eight views. */
  curved() { const out = {}; for (const n of ['cylinder', 'ball']) for (const times of [1, 3]) { const r = .8, mesh = n === 'ball' ? shapes.sphere(r, 128) : shapes.cylinder(r, 1.6, 128), m = { ...mesh, uv: mesh.uv.map((x, i) => i % 2 ? x : x * times), groups: [{ start: 0, count: mesh.idx.length, mat: 'g' }] };
      const views = Array.from({ length: 8 }, (_, i) => { const k = cam([4 * Math.sin(i * 45 * D), n === 'ball' ? 1.5 : 0, 4 * Math.cos(i * 45 * D)]); return { k, ray: rays(k), p: draw(m, glow(), gridPicture(8, 8, 32), k) }; });
      const place = ({ k, ray }, start) => (x, y) => { const d = ray(x, y), f = n === 'ball' ? [1, 1, 1] : [1, 0, 1], e = k.eye.map((v, i) => v * f[i]), g = d.map((v, i) => v * f[i]), a = dot(g, g), b = dot(e, g), q = b * b - a * (dot(e, e) - r * r); if (q < 0) return null; const h = add(k.eye, mul(d, (-b - Math.sqrt(q)) / a)); if (n !== 'ball' && Math.abs(h[1]) > .8) return null; if (-dot(h.map((v, i) => v * f[i]), unit(d)) / r < .35 || n === 'ball' && Math.abs(h[1]) > .75) return null; return square((Math.atan2(h[0], h[2]) / 2 / Math.PI + start) * times, n === 'ball' ? Math.asin(h[1] / r) / Math.PI + .5 : h[1] / 1.6 + .5).join(); };
      let best = null; for (let i = 0; i < 64; i++) { const a = views.map((v) => judge(v.p, place(v, i / 64))), sum = a.reduce((x, y) => x + y.wrong, 0); if (!best || sum < best.sum) best = { sum, a }; if (!sum) break; } best.a.forEach((x, i) => { out[n + ', ' + times + ' times, from ' + i * 45] = x; }); } return out; },
  /** The front of a box 1 m wide: borders between squares along its middle row and column, and how often the row changes on the way across. */
  async lines(json) { const s = model.load(json), p = await show(s, cam([0, 0, .5 + .5 / Math.tan(20 * D)])), walk = (f) => { const l = []; let last = '', n = 0; for (let i = 4; i < 252; i++) { const q = read(at(p, ...f(i))), k = String(q); n = k === last ? n + 1 : 1; last = k; if (q && n === 2 && l.at(-1)?.join() !== k) l.push(q); } return l; }, changes = (l, c) => l.filter((q, i) => i && q[c] !== l[i - 1][c]).length, across = walk((i) => [i, 136]), down = walk((i) => [120, i]); return { cols: changes(across, 0), rows: changes(down, 1), askew: Math.max(changes(across, 1), changes(down, 0)), first: String(read(at(p, 40, 40))) }; },
  /** Saved scene seen from +z: the front of its first thing. want: half width and half height of that side in metres, and where its middle is. */
  async front(json, want, wrap, from, to) { const s = model.load(json), [w, h, z = 0, x = 0] = want, k = cam([0, 0, z + 2.6 * Math.max(w + Math.abs(x), h)], [0, 0, 0], [0, 1, 0], 50); return compare(await show(s, k), k, { at: [x - w, -h, z], u: [2 * w, 0, 0], v: [0, 2 * h, 0], from, to }, wrap); },
  async above(json, w, d, cols, rows) { const s = model.load(json), k = cam([0, .5, 0], [0, 0, 0], [0, 0, -1], 40), it = model.buildMeshes(s, 0).items.at(-1), y = it.matrix[13]; return compare(await show(s, k), k, { at: [it.matrix[12] - w / 2, y, it.matrix[14] + d / 2], u: [w, 0, 0], v: [0, 0, -d] }, 'clamp', cols, rows); },
  /** With enough rays the traced light must be the colour of the picture itself. 10 of 255 are left for the grain of 256 rays and for the about 5 % of light that a rough surface loses by Fresnel's rule
   *  (Schlick, mean over the half directions 1/21); the squares are 28 apart, so no square can pass for another. */
  async trace() { const out = {}, k = cam([0, 0, 3.2]); for (const wrap of ['repeat', 'clamp', 'mirror']) { draw(wideMesh(), glow({ wrap }), gridPicture(8, 8, 32), k); const p = await traced(k), blue = at(p, 128, 128)[2]; out[wrap] = { ...compare(p, k, WIDE, wrap, 8, 8, 10), blue }; } return out; },
  /** A change shows in the next picture, and a new version of a picture replaces the old one. */
  changes() { const k = cam([0, 0, 3.2]), out = []; for (const wrap of ['repeat', 'mirror', 'clamp', 'repeat']) out.push(compare(draw(wideMesh(), glow({ wrap }), GRID, k), k, WIDE, wrap)); const a = { width: 1, height: 1, version: 1, data: new Uint8Array([255, 0, 0, 255]) }, one = sheetOf([-1, -1, 0], [2, 0, 0], [0, 2, 0]); const red = at(draw(one, glow(), a, k), 128, 128), blue = at(draw(one, glow(), { ...a, version: 2, data: new Uint8Array([0, 0, 255, 255]) }, k), 128, 128); return { out, red, blue }; },
  /** Glow 1 without any lamp on a picture that is half black, half white. */
  glowing() { const pic = { width: 2, height: 1, data: new Uint8Array([0, 0, 0, 255, 255, 255, 255, 255]) }; R.setScene([{ id: 'a', mesh: sheetOf([-1, -1, 0], [2, 0, 0], [0, 2, 0]), mat: 'g', matrix: I }], { g: glow({ emit: 1 }) }, { pic }, { intensity: 0, lights: [] }); const p = shot(cam([0, 0, 3.2])); return [at(p, 80, 128), at(p, 176, 128)]; },
  /** Pictures that are missing or broken: the thing is still drawn and nothing is thrown. */
  broken() { const k = cam([0, 0, 3.2]), one = sheetOf([-1, -1, 0], [2, 0, 0], [0, 2, 0]), out = {}; for (const [n, pic] of Object.entries({ missing: undefined, 'too short': { width: 8, height: 8, data: new Uint8Array(4) }, empty: { width: 0, height: 0, data: new Uint8Array(0) } })) { try { out[n] = at(draw(one, glow(), pic, k), 128, 128); } catch (e) { out[n] = String(e); } } const bare = { ...one, uv: new Float32Array(0) }; try { out['a mesh without uv'] = at(draw(bare, glow(), GRID, k), 128, 128); } catch (e) { out['a mesh without uv'] = String(e); } const bad = { ...one, uv: new Float32Array([NaN, 0, 1e30, 0, 1, 1, 0, Infinity]) }; try { draw(bad, glow(), GRID, k); out['uv that are no numbers'] = [1]; } catch (e) { out['uv that are no numbers'] = String(e); } const q = { at: [-1, -1, 0], u: [2, 0, 0], v: [0, 2, 0] }; return { out, after: compare(draw(one, glow(), GRID, k), k, q) }; },
};
globalThis.ready = true;`;
const UI = `
import { openScene } from '/scene/ui.mjs'; import { load, save } from '/scene/model.mjs';
const nap = (n) => new Promise((f) => setTimeout(f, n)), root = document.createElement('div'); root.id = 'root'; document.body.append(root);
const button = (re) => [...root.querySelectorAll('button')].find((b) => re.test(b.textContent.trim()) || re.test(b.getAttribute('aria-label') || '')), select = (...values) => [...root.querySelectorAll('select')].find((s) => values.every((v) => [...s.options].some((o) => o.value === v || o.textContent.trim() === v)));
let file = null; const until = async (f) => { for (let i = 0; i < 40; i++) { const x = f(); if (x) return x; await nap(150); } return null; }, KINDS = { pattern: ['Numbered grid'], wrap: ['clamp', 'mirror'], filter: ['nearest', 'linear'] };
globalThis.accept = {
  async open(json) { globalThis.ui = openScene(root, { scene: load(json), save: async () => ({ revision: 1 }), importFile: async () => file }); await nap(1200); return this.choose('Sheet'); },
  async choose(name) { const row = [...root.querySelectorAll('.sc-row,[role=treeitem]')].find((b) => b.textContent.includes(name)); if (!row) return 'a row for "' + name + '" in the scene list'; row.click(); await nap(300); if (!select(...KINDS.wrap)) { button(/^More settings$/)?.click(); await nap(300); } for (const [k, v] of Object.entries(KINDS)) if (!select(...v)) return 'a choice for ' + k; return null; },
  async set(kind, value) { const s = select(...KINDS[kind]); if (!s) return 'a choice for ' + kind; const o = [...s.options].find((x) => x.value === value || x.textContent.trim() === value); s.value = o.value; s.dispatchEvent(new Event('change', { bubbles: true })); await nap(700); return null; },
  async undo() { const b = button(/^Undo/); if (!b) return 'an Undo button'; b.click(); await nap(700); return null; },
  material: () => { const s = ui.getScene(), o = Object.values(s.objects)[0], m = s.materials[o.mat]; return { map: m.map && s.assets[m.map] ? s.assets[m.map].type : null, wrap: m.wrap, filter: m.filter }; },
  async bring(name, bytes) { file = { name, bytes: new Uint8Array(bytes) }; const had = Object.keys(ui.getScene().objects).length, b = button(/^Import a file/); if (!b) return { no: 'a button to import a file' }; b.click(); if (!await until(() => Object.keys(ui.getScene().objects).length > had)) return { no: 'the imported thing in the scene' }; return { json: save(ui.getScene()) }; },
  picture: () => { const s = ui.getScene(), m = s.materials[Object.values(s.objects)[0].mat]; return s.assets[m.map]?.bytes || null; },
  canvas: () => { const c = [...root.querySelectorAll('canvas')].map((x) => x.getBoundingClientRect()).sort((a, b) => b.width * b.height - a.width * a.height)[0]; return c ? [c.left, c.top, c.right, c.bottom].map(Math.round) : null; },
  /** Changes the control whose name fits and tells whether the scene became another one. */
  async turnKnob(source) { const re = new RegExp(source, 'i'), named = (x) => (x.getAttribute('aria-label') || x.closest('label')?.textContent || (x.id && root.querySelector('label[for="' + x.id + '"]')?.textContent) || '').trim(), x = [...root.querySelectorAll('input')].find((i) => /^(range|number|text)$/.test(i.type) && named(i) === source || re.test(named(i)) && /(picture|pattern|texture|tile|uv)/i.test(named(i))); if (!x) return 'no control'; const old = save(ui.getScene()); x.focus(); x.value = String(Number(x.value) * 2 + Number(x.step > 0 ? x.step : .25)); for (const e of ['input', 'change']) x.dispatchEvent(new Event(e, { bubbles: true })); x.blur(); await nap(700); return save(ui.getScene()) === old ? 'the control "' + named(x) + '" changes nothing' : null; },
  controls: () => [...root.querySelectorAll('input,select')].map((x) => (x.getAttribute('aria-label') || x.closest('label')?.textContent || (x.id && root.querySelector('label[for="' + x.id + '"]')?.textContent) || '').trim()).filter(Boolean),
};
globalThis.ready = true;`;
const HTML = '<!doctype html><meta charset=utf-8><link rel=icon href=data:,><style>html,body{margin:0;height:100%;background:#fff}#root{height:100vh}</style><link rel=stylesheet href=/scene/scene.css>';

let stops = [], failed = '', origin = '', open;
before(async () => {
  try {
    const types = { '.mjs': 'text/javascript', '.css': 'text/css' }, server = createServer(async (q, a) => { const p = new URL(q.url, 'http://x').pathname, send = (t, b) => { a.writeHead(200, { 'content-type': t, 'cache-control': 'no-store' }); a.end(b); }; if (p === '/gl' || p === '/ui') return send('text/html', HTML + `<body><script type=module src=${p}.js></script>`); if (p === '/gl.js') return send('text/javascript', PAGE); if (p === '/ui.js') return send('text/javascript', UI); try { if (!/^\/scene\/[\w-]+\.(mjs|css)$/.test(p)) throw 0; send(types[extname(p)], await readFile(join(root, p))); } catch { a.writeHead(404); a.end(); } });
    await new Promise((f) => server.listen(0, '127.0.0.1', f)); origin = `http://127.0.0.1:${server.address().port}`; stops.push(() => { server.closeAllConnections(); server.close(); });
    const home = await mkdtemp(join(tmpdir(), 'denbox-accept20-')), p = spawn('/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', ['--headless=new', '--use-mock-keychain', '--password-store=basic', `--user-data-dir=${home}`, '--remote-debugging-port=0', '--no-first-run', '--no-default-browser-check', '--disable-background-networking', '--disable-sync', '--disable-extensions', '--force-device-scale-factor=1', '--window-size=1200,900', 'about:blank'], { stdio: ['ignore', 'ignore', 'pipe'] });
    stops.push(async () => { if (p.exitCode === null && p.signalCode === null) { const gone = new Promise((f) => p.once('exit', f)); p.kill('SIGTERM'); const t = setTimeout(() => p.kill('SIGKILL'), 5000); await gone; clearTimeout(t); } await rm(home, { recursive: true, force: true, maxRetries: 5, retryDelay: 200 }).catch(() => {}); });
    const ws = await new Promise((ok, no) => { let t = ''; const late = setTimeout(() => no(new Error('Chrome did not start: ' + t)), 30000); p.once('error', no); p.stderr.on('data', (d) => { t += d; const m = /ws:\/\/\S+/.exec(t); if (m) { clearTimeout(late); ok(m[0]); } }); });
    open = async (path) => {
      const tab = await (await fetch(`http://${new URL(ws).host}/json/new?about:blank`, { method: 'PUT' })).json(), sock = new WebSocket(tab.webSocketDebuggerUrl); await new Promise((f, g) => { sock.onopen = f; sock.onerror = () => g(new Error('no connection to Chrome')); }); stops.unshift(() => sock.close());
      let id = 0; const wait = new Map(), said = []; sock.onmessage = (e) => { const m = JSON.parse(e.data); if (m.id) { wait.get(m.id)?.(m); wait.delete(m.id); } else if (m.method === 'Runtime.exceptionThrown') said.push(m.params.exceptionDetails.exception?.description || m.params.exceptionDetails.text); };
      const send = (method, params = {}) => new Promise((f) => { wait.set(++id, f); sock.send(JSON.stringify({ id, method, params })); }), js = async (expression) => { const m = await send('Runtime.evaluate', { expression, awaitPromise: true, returnByValue: true }); if (m.error || m.result.exceptionDetails) throw new Error((m.error?.message || m.result.exceptionDetails.exception?.description || m.result.exceptionDetails.text) + (said.length ? '\nThe page said: ' + said.join('\n') : '')); return m.result.result.value; };
      await send('Runtime.enable'); await send('Page.enable'); await send('Page.navigate', { url: origin + path }); const end = Date.now() + 30000; while (!(await js('!!globalThis.ready').catch(() => false))) { if (Date.now() > end) throw new Error(`The page ${path} did not start: ` + (said.join('\n') || 'no message')); await new Promise((f) => setTimeout(f, 100)); } return Object.assign(js, { photo: async () => { await send('Page.bringToFront'); await js('document.activeElement?.blur(), new Promise((f) => setTimeout(f, 400))'); const m = await send('Page.captureScreenshot', { format: 'png' }); if (m.error) throw new Error(m.error.message); return readPNG(Buffer.from(m.result.data, 'base64')); } });
    };
  } catch (e) { failed = e.stack; }
});
after(async () => { for (const f of stops) await f(); });
let page; const call = (js, name, args) => js(`accept.${name}(${args.map((a) => a === undefined ? 'undefined' : JSON.stringify(a)).join(',')})`), ask = async (name, ...args) => { assert.equal(failed, '', 'the browser or server did not start'); page ||= open('/gl'); return call(await page, name, args); };
/** Each result of compare(): enough dots and squares were looked at, and none is wrong. */
const right = (list, t, squares = 20) => { let n = 0; for (const [k, r] of Object.entries(list)) { n += r.checked; assert.ok(r.checked > 500 && r.squares >= squares, `${k}: only ${r.checked} dots in ${r.squares} squares could be compared`); } const bad = Object.entries(list).filter(([, r]) => r.wrong).map(([k, r]) => `${k}: ${r.wrong} of ${r.checked} dots wrong, such as ${JSON.stringify(r.examples)}`); t.diagnostic(`${n} dots compared in ${Object.keys(list).length} pictures`); assert.deepEqual(bad, []); };

test('20 pixels: the grid is upright and not mirrored on all six sides of a box', async (t) => right(await ask('box'), t, 64));
test('20 pixels: the grid on a flat sheet, seen from above', async (t) => right({ plane: await ask('plane') }, t, 64));
test('20 pixels: repeat, clamp and mirror beyond the edges, in every filter', async (t) => right(await ask('wraps', 'off'), t, 12));
test('20 pixels: the same with smooth edges on', async (t) => right(await ask('wraps', 'msaa'), t, 12));
test('20 pixels: a sheet that leans away keeps its squares in place', async (t) => right({ leaning: await ask('leaning') }, t, 40));
test('20 pixels: pictures that are not square and not a power of two', async (t) => right(await ask('odd'), t, 7));
test('20 pixels: no seam or jump around a cylinder and a ball', async () => assert.deepEqual(await ask('round'), {}, 'columns from left to right and rows from top to bottom where they do not follow each other'));
test('20 pixels: a cylinder and a ball carry the picture evenly, every dot in its place', async (t) => right(await ask('curved'), t, 12));
test('20 filtering, enlarged: sharp dots stay sharp, smooth ones blend in linear light and wrap at the edge', async (t) => {
  const r = await ask('large'); t.diagnostic(JSON.stringify(r)); const near = (a, b, d, what) => assert.ok(Math.abs(a - b) <= d, `${what}: ${a} instead of about ${b}`);
  for (const w of ['repeat', 'clamp']) assert.deepEqual(r['nearest ' + w], [0, 0, 0, 255, 255, 255], 'nearest ' + w);
  for (const f of ['linear', 'mip']) { for (const w of ['repeat', 'clamp']) { const v = r[f + ' ' + w]; near(v[1], 0, 25, `${f} ${w}, middle of the black dot`); near(v[4], 255, 3, `${f} ${w}, middle of the white dot`); near((v[2] + v[3]) / 2, 188, 4, `${f} ${w}, half way (half the light is 188 of 255)`); }
    near(r[f + ' repeat'][0], 186, 6, `${f} repeat, left edge blends with the right one`); near(r[f + ' repeat'][5], 189, 6, `${f} repeat, right edge`); assert.equal(r[f + ' clamp'][0], 0, f + ' clamp, left edge'); assert.equal(r[f + ' clamp'][5], 255, f + ' clamp, right edge'); }
});
test('20 filtering, far away: smooth at a distance gives even grey, the others flicker', async (t) => {
  const r = await ask('small'); t.diagnostic(JSON.stringify(r)); assert.ok(r.mip.hi - r.mip.lo <= 6 && Math.abs(r.mip.mean - 188) <= 4, `mip: ${JSON.stringify(r.mip)}, half the light is 188`); assert.equal(r.nearest.between, 0, 'nearest never blends: ' + JSON.stringify(r.nearest)); assert.deepEqual([r.nearest.lo, r.nearest.hi], [0, 255]); assert.ok(r.linear.hi - r.linear.lo > 60, `linear without smaller copies must differ from mip: ${JSON.stringify(r.linear)}`);
});
test('20 pixels: ray tracing shows the picture in the same place and colours', async (t) => { const r = await ask('trace'); for (const [k, x] of Object.entries(r)) assert.ok(Math.abs(x.blue - 120) <= 6, `${k}: blue ${x.blue}, the picture has 120`); t.diagnostic('blue in the middle, 120 in the picture: ' + Object.values(r).map((x) => x.blue)); right(r, t, 12); });
test('20 pixels: a changed setting or a new picture shows at once', async (t) => { const r = await ask('changes'); right(r.out, t, 12); assert.ok(r.red[0] > 249 && r.red[2] < 6, `red: ${r.red}`); assert.ok(r.blue[2] > 249 && r.blue[0] < 6, `the new version is blue: ${r.blue}`); });
test('20 a missing or broken picture leaves the thing in view', async (t) => { const { out, after: next } = await ask('broken'); assert.equal(Object.keys(out).length, 5); for (const [n, v] of Object.entries(out)) assert.ok(Array.isArray(v) && Math.max(...v) > 0, `${n}: ${v}`); right({ 'a good picture after the broken ones': next }, t, 64); });

test('20 a glowing thing with a picture looks as the export says it does', async (t) => {
  const { exportGLB } = await engine('codec.mjs', 'exportGLB'), { notes, bytes } = exportGLB(await sceneWith([{ source: { shape: 'box', w: 1, h: 1, d: 1 } }], { emit: 1 }), 0), inFile = !!readGLB(bytes).json.materials[0].emissiveTexture, said = notes.find((n) => /glow follows its picture/.test(n)), [black, white] = await ask('glowing'); t.diagnostic(`black square ${black}, white square ${white}; note: ${said || 'none'}`);
  if (said) assert.ok(black[0] < 10 && white[0] > 245, `the export says "${said}", but with glow 1 and no lamp a black square shows ${black} and a white one ${white}`);
  // Without that note, the file and the screen must do the same: both glow evenly or both follow the picture.
  const here = black[0] < 10 && white[0] > 245; assert.ok(here || black[0] > 245 && white[0] > 245, `glow is neither even nor like the picture: ${black}, ${white}`); assert.ok(said || here === inFile, `glow follows the picture ${here ? 'here' : 'in the GLB'} only, and the export does not say so`);
});

test('20 scale after editing: size, stretch, turn and undo keep the picture filling the side once', async (t) => {
  const { history, save } = await engine('model.mjs', 'history', 'save'), h = history(await sceneWith([{ name: 'Box', source: { shape: 'box', w: 1, h: 1, d: 1 } }])), out = {}, look = async (n, ...want) => { out[n] = await ask('front', save(h.scene()), want); };
  const set = (path, value) => h.apply([{ op: 'set', id: 'o1', path, value }]);
  await look('as made', .5, .5, .5); set('source.w', 3); await look('three times as wide', 1.5, .5, .5); set('source.h', 2.4); await look('and higher', 1.5, 1.2, .5); h.undo(); h.undo(); await look('undone', .5, .5, .5);
  set('transform.s', [3, 2, 1]); await look('stretched', 1.5, 1, .5); set('transform.t', [.7, 0, 0]); await look('moved', 1.5, 1, .5, .7); h.undo(); h.undo(); set('transform.r', [0, 90, 0]); await look('turned to another side', .5, .5, .5);
  right(out, t, 64);
});
test('20 importing: a GLB made elsewhere shows its picture upright, repeated as the file says', async (t) => {
  const { importGLB } = await engine('codec.mjs', 'importGLB'), { save } = await engine('model.mjs', 'save'), out = {}, near = { magFilter: 9728, minFilter: 9728 };
  out.plain = await ask('front', save(importGLB(await foreignGLB({ sampler: near })).scene), [1, 1]);
  // File uv from -1 to 2 across and, counted from the top, from 2 down to -1: here v = 1 - file v, from -1 to 2
  for (const [w, code] of [['repeat', 10497], ['clamp', 33071], ['mirror', 33648]]) out[w] = await ask('front', save(importGLB(await foreignGLB({ sampler: { ...near, wrapS: code, wrapT: code }, uv: [-1, 2, 2, 2, 2, -1, -1, -1] })).scene), [1, 1], w, [-1, -1], [2, 2]);
  right(out, t, 20);
});
test('20 exporting and importing again changes nothing in the picture, also after an edit', async (t) => {
  const { exportGLB, importGLB } = await engine('codec.mjs', 'exportGLB', 'importGLB'), { save, apply } = await engine('model.mjs', 'save', 'apply'), s = await sceneWith([{ name: 'Box', source: { shape: 'box', w: 1, h: 1, d: 1 } }]), edited = apply(s, [{ op: 'set', id: 'o1', path: 'source.w', value: 2 }, { op: 'set', id: 'o1', path: 'transform.s', value: [1, 2, 1] }]).scene, out = {};
  out.once = await ask('front', save(importGLB(exportGLB(s, 0).bytes).scene), [.5, .5, .5]); const first = importGLB(exportGLB(edited, 0).bytes).scene; out['after an edit'] = await ask('front', save(first), [1, 1, .5]); out.twice = await ask('front', save(importGLB(exportGLB(first, 0).bytes).scene), [1, 1, .5]); right(out, t, 64);
});

let workspace; const inUI = async (name, ...args) => { assert.equal(failed, ''); if (!workspace) { const { save } = await engine('model.mjs', 'save'); workspace = (async () => { const js = await open('/ui'), no = await call(js, 'open', [save(await sceneWith([{ name: 'Sheet', source: { shape: 'plane', w: .4, d: .4 } }], { map: null }))]); return { js, no }; })(); } const { js, no } = await workspace; assert.equal(no, null, 'a person cannot find ' + no); return call(js, name, args); };
test('20 in the workspace a person can put the numbered grid on a thing, see it, choose edge and filtering, and undo', async (t) => {
  const start = await inUI('material'); assert.deepEqual(start, { map: null, wrap: 'repeat', filter: 'nearest' }); const { js } = await workspace, box = await inUI('canvas'); assert.ok(box, 'no picture of the scene'); const bare = await js.photo();
  assert.equal(await inUI('set', 'pattern', 'Numbered grid'), null); assert.equal((await inUI('material')).map, 'image/png'); goodNumbers(readPNG(Buffer.from(await inUI('picture'), 'base64')));
  // It is also on the screen: many dots of the scene change, and undo brings the plain sheet back.
  const differ = (a, b) => { let n = 0; for (let y = box[1] + 12; y < Math.min(box[3] - 12, a.h); y++) for (let x = box[0] + 12; x < Math.min(box[2] - 12, a.w); x++) { const i = (y * a.w + x) * 4; if (Math.max(...[0, 1, 2].map((c) => Math.abs(a.rgba[i + c] - b.rgba[i + c]))) > 24) n++; } return n; }, gridded = differ(bare, await js.photo()); assert.equal(await inUI('undo'), null); const back = differ(bare, await js.photo()); t.diagnostic(`${gridded} dots changed with the grid, ${back} left after undo`);
  assert.ok(gridded > 2000, `the grid changes only ${gridded} dots of the scene on the screen`); assert.ok(back < gridded / 10, `after undo ${back} dots still differ`); assert.equal(await inUI('set', 'pattern', 'Numbered grid'), null);
  for (const [k, v] of [['wrap', 'clamp'], ['wrap', 'mirror'], ['wrap', 'repeat'], ['filter', 'linear'], ['filter', 'mip']]) { const was = (await inUI('material'))[k]; assert.equal(await inUI('set', k, v), null); assert.equal((await inUI('material'))[k], v); assert.equal(await inUI('undo'), null); assert.equal((await inUI('material'))[k], was, `${k} after undo`); assert.equal(await inUI('set', k, v), null); }
});
test('20 in the workspace an imported picture lies upright, unmirrored and in its own shape', async (t) => {
  const r = await inUI('bring', 'numbers.png', [...pngOf(gridPicture(8, 4, 16))]); assert.equal(r.no, undefined, 'a person does not get ' + r.no);
  const s = JSON.parse(r.json), o = Object.values(s.objects).at(-1), { w, d } = o.source; assert.ok(Math.abs(w / d - 2) < .02, `the picture is 2 to 1, the sheet ${w} x ${d} m`); for (const k of Object.keys(s.objects)) if (s.objects[k] !== o) s.objects[k].visible = false; assert.equal(s.materials[o.mat].map in s.assets, true);
  s.materials[o.mat].filter = 'nearest'; right({ sheet: await ask('above', JSON.stringify(s), w, d, 8, 4) }, t, 32);
});
test('20 in the workspace a person can move, size and turn a picture on a thing (UV placement)', async () => {
  const names = await inUI('controls'), found = names.filter((n) => /(picture|pattern|texture|tile|uv)/i.test(n) && /(size|scale|repeat|times|move|offset|shift|turn|rotat|place|across|down|tile)/i.test(n));
  assert.ok(found.length, 'No control places a picture, though a person must be able to move, size and turn it. With "More settings" open the inspector offers: ' + [...new Set(names)].join(', '));
  for (const [what, re] of [['sizes', 'size|scale|repeat|times|tile'], ['moves', 'move|offset|shift|across|down|place'], ['turns', 'turn|rotat|angle']]) assert.equal(await inUI('turnKnob', re), null, `a control that ${what} the picture`);
});

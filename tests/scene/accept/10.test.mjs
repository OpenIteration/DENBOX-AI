// Meshes: corners shared through an index list, normals, picture places and face groups. They can be seen solid, as lines and with one face
// marked, and come back from a GLB file with the same size, outside and materials.
// Run: node --test tests/scene/accept/10.test.mjs
// Expected values come from the shape below and from geometry worked out in this file. The GLB writer, the GLB reader,
// the camera and the ray caster are this file's own, so an engine fault cannot hide behind the engine's own helpers.
// Pixels are real ones from a headless Chrome (temporary profile, stopped by its own process).
import test, { before, after } from 'node:test';
import assert from 'node:assert/strict';
import { spawn } from 'node:child_process';
import { createServer } from 'node:http';
import { mkdtemp, readFile, rm } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join, resolve } from 'node:path';
import { deflateSync, crc32 } from 'node:zlib';

const ROOT = resolve(import.meta.dirname, '../../..');
async function need(file, ...names) {
  let m; try { m = await import(join(ROOT, 'scene', file)); } catch (e) { assert.fail(`scene/${file} cannot be loaded, so nothing here can be tested: ${e.message}`); }
  for (const n of names) assert.equal(typeof m[n], 'function', `scene/${file} has no function ${n}, which this test calls`);
  return m;
}

// ---------- vectors
const sub = (a, b) => a.map((x, i) => x - b[i]), plus = (a, b) => a.map((x, i) => x + b[i]), times = (a, k) => a.map((x) => x * k), dot = (a, b) => a.reduce((s, x, i) => s + x * b[i], 0);
const cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]], unit = (a) => times(a, 1 / Math.hypot(...a));
const near = (a, b, tol, what) => { a = [].concat(a); b = [].concat(b); assert.ok(a.length === b.length && a.every((x, i) => Math.abs(x - b[i]) <= tol), `${what}: got ${JSON.stringify(a)}, expected ${JSON.stringify(b)} within ${tol}`); };

// ---------- the known mesh: a wedge 0.6 wide, 0.4 high at the left, 0.2 high at the right, 0.2 deep. No symmetry, so a swap or a mirror shows.
const W = .6, H = .4, LOW = .2, D = .2, SLOPE = Math.hypot(W, H - LOW);
const VOLUME = (H + LOW) / 2 * W * D, AREA = (H + LOW) * W + D * (W + LOW + SLOPE + H);
const MATS = [{ name: 'Red front', color: [.9, .02, .02], rough: .8 }, { name: 'Green slope', color: [.02, .8, .02], rough: .35, double: true }, { name: 'Blue rest', color: [.02, .02, .9], rough: .6, metal: .25 }];
const QUADS = [ // corners counter-clockwise from outside
  { mat: 0, p: [[0, 0, D], [W, 0, D], [W, LOW, D], [0, H, D]] }, { mat: 1, p: [[0, H, D], [W, LOW, D], [W, LOW, 0], [0, H, 0]] },
  { mat: 2, p: [[W, 0, D], [W, 0, 0], [W, LOW, 0], [W, LOW, D]] }, { mat: 2, p: [[0, 0, 0], [0, 0, D], [0, H, D], [0, H, 0]] },
  { mat: 2, p: [[0, 0, 0], [W, 0, 0], [W, 0, D], [0, 0, D]] }, { mat: 2, p: [[W, 0, 0], [0, 0, 0], [0, H, 0], [W, LOW, 0]] }];
const GLUV = [[0, 1], [1, 1], [1, 0], [0, 0]]; // glTF: v runs down the picture
const BASE = { pos: [], nor: [], uv: [], prims: [] };
QUADS.forEach((q, i) => {
  const n = unit(cross(sub(q.p[1], q.p[0]), sub(q.p[2], q.p[0]))), k = i * 4; // every quad has other picture places, so that they cannot be mixed up
  q.p.forEach((p, j) => { BASE.pos.push(p); BASE.nor.push(n); BASE.uv.push(i ? GLUV[j].map((x) => (x * .5 + i * .05)) : GLUV[j]); });
  (BASE.prims[q.mat] ||= []).push(k, k + 1, k + 2, k, k + 2, k + 3);
});
// Triangle n of the mesh in the order of the primitives: {p, n, uv, mat}
const TRIS = BASE.prims.flatMap((idx, mat) => Array.from({ length: idx.length / 3 }, (_, t) => { const c = idx.slice(t * 3, t * 3 + 3); return { mat, p: c.map((i) => BASE.pos[i]), n: c.map((i) => BASE.nor[i]), uv: c.map((i) => BASE.uv[i]) }; }));

// ---------- an own GLB writer and reader
function png(w, h, rgba) {
  const raw = Buffer.alloc((w * 4 + 1) * h); for (let y = 0; y < h; y++) Buffer.from(rgba).copy(raw, y * (w * 4 + 1) + 1, y * w * 4, (y + 1) * w * 4);
  const part = (n, d) => { const b = Buffer.concat([Buffer.from(n), d]), o = Buffer.alloc(b.length + 8); o.writeUInt32BE(d.length); b.copy(o, 4); o.writeUInt32BE(crc32(b) >>> 0, b.length + 4); return o; }, head = Buffer.alloc(13);
  head.writeUInt32BE(w); head.writeUInt32BE(h, 4); head.set([8, 6, 0, 0, 0], 8); return Buffer.concat([Buffer.from([137, 80, 78, 71, 13, 10, 26, 10]), part('IHDR', head), part('IDAT', deflateSync(raw)), part('IEND', Buffer.alloc(0))]);
}
function pack(json, bin) {
  const j = Buffer.from(JSON.stringify(json)), a = Buffer.concat([j, Buffer.alloc(-j.length & 3, 32)]), b = Buffer.concat([bin, Buffer.alloc(-bin.length & 3)]), h = Buffer.alloc(20), c = Buffer.alloc(8);
  h.writeUInt32LE(0x46546c67, 0); h.writeUInt32LE(2, 4); h.writeUInt32LE(28 + a.length + b.length, 8); h.writeUInt32LE(a.length, 12); h.writeUInt32LE(0x4e4f534a, 16); c.writeUInt32LE(b.length, 0); c.writeUInt32LE(0x4e4942, 4); return new Uint8Array(Buffer.concat([h, a, c, b]));
}
/** The wedge as a GLB. o: index 'u8'|'u16'|'u32'|null, normals, uvs, interleaved, node, picture (png of the front), edit(json), pos (other places), prims */
function glb(o = {}) {
  const { index = 'u16', normals = true, uvs = true, interleaved = false, node = {}, picture = null, edit = null } = o, prims = o.prims || BASE.prims; let { pos, nor, uv } = BASE; pos = o.pos || pos; nor = o.nor || nor;
  const parts = [], g = { asset: { version: '2.0' }, scene: 0, scenes: [{ nodes: [0] }], nodes: [{ name: 'Wedge', mesh: 0, ...node }], meshes: [{ name: 'Wedge', primitives: [] }], accessors: [], bufferViews: [], buffers: [],
    materials: MATS.map((m) => ({ name: m.name, doubleSided: !!m.double, pbrMetallicRoughness: { baseColorFactor: [...m.color, 1], metallicFactor: m.metal || 0, roughnessFactor: m.rough } })) }; let size = 0;
  const view = (b, x = {}) => { b = Buffer.concat([b, Buffer.alloc(-b.length & 3)]); g.bufferViews.push({ buffer: 0, byteOffset: size, byteLength: b.length, ...x }); parts.push(b); size += b.length; return g.bufferViews.length - 1; };
  const f32 = (l) => { const f = Float32Array.from(l.flat()); return Buffer.from(f.buffer); }, range = (l) => ({ min: [0, 1, 2].map((k) => Math.min(...l.map((p) => p[k]))), max: [0, 1, 2].map((k) => Math.max(...l.map((p) => p[k]))) });
  const attributes = (P, N, U) => {
    const at = {}, put = (name, list, type, more = {}, v = null, off = 0) => { g.accessors.push({ bufferView: v ?? view(f32(list)), byteOffset: off, componentType: 5126, count: list.length, type, ...more }); at[name] = g.accessors.length - 1; };
    if (interleaved) { const v = view(f32(P.map((p, i) => [...p, ...N[i], ...U[i]])), { byteStride: 32 }); put('POSITION', P, 'VEC3', range(P), v, 0); put('NORMAL', N, 'VEC3', {}, v, 12); put('TEXCOORD_0', U, 'VEC2', {}, v, 24); }
    else { put('POSITION', P, 'VEC3', range(P)); if (normals) put('NORMAL', N, 'VEC3'); if (uvs) put('TEXCOORD_0', U, 'VEC2'); } return at;
  };
  const shared = index && attributes(pos, nor, uv);
  prims.forEach((idx, material) => {
    if (!index) return g.meshes[0].primitives.push({ material, attributes: attributes(idx.map((i) => pos[i]), idx.map((i) => nor[i]), idx.map((i) => uv[i])) });
    const [T, componentType] = { u8: [Uint8Array, 5121], u16: [Uint16Array, 5123], u32: [Uint32Array, 5125] }[index], a = T.from(idx); g.accessors.push({ bufferView: view(Buffer.from(a.buffer)), componentType, count: a.length, type: 'SCALAR' }); g.meshes[0].primitives.push({ material, attributes: shared, indices: g.accessors.length - 1 });
  });
  if (picture) { g.images = [{ mimeType: 'image/png', bufferView: view(picture) }]; g.samplers = [{ magFilter: 9728, minFilter: 9728, wrapS: 33071, wrapT: 33071 }]; g.textures = [{ source: 0, sampler: 0 }]; Object.assign(g.materials[0].pbrMetallicRoughness, { baseColorFactor: [1, 1, 1, 1], baseColorTexture: { index: 0 } }); }
  g.buffers.push({ byteLength: size }); edit?.(g); return pack(g, Buffer.concat(parts));
}
/** Reads any GLB with float attributes: triangles in the world, with winding turned where a node mirrors (glTF 2.0, 3.7.4). */
function readGlb(bytes) {
  const b = Buffer.from(bytes); assert.equal(b.readUInt32LE(0), 0x46546c67, 'exported bytes are not a GLB'); assert.equal(b.readUInt32LE(8), b.length, 'the GLB states a wrong length');
  const n = b.readUInt32LE(12), g = JSON.parse(b.subarray(20, 20 + n)), bin = b.subarray(28 + n), out = []; let vertices = 0; const counted = new Set();
  const read = (i) => { const a = g.accessors[i], v = g.bufferViews[a.bufferView], c = { SCALAR: 1, VEC2: 2, VEC3: 3 }[a.type], [s, f] = { 5126: [4, 'readFloatLE'], 5125: [4, 'readUInt32LE'], 5123: [2, 'readUInt16LE'], 5121: [1, 'readUInt8'] }[a.componentType]; return Array.from({ length: a.count }, (_, k) => { const r = Array.from({ length: c }, (_, j) => bin[f]((v.byteOffset || 0) + (a.byteOffset || 0) + k * (v.byteStride || c * s) + j * s)); return c === 1 ? r[0] : r; }); };
  const local = (x) => { if (x.matrix) return x.matrix; const [a, q, d, w] = x.rotation || [0, 0, 0, 1], s = x.scale || [1, 1, 1], t = x.translation || [0, 0, 0], r = [1 - 2 * (q * q + d * d), 2 * (a * q + d * w), 2 * (a * d - q * w), 2 * (a * q - d * w), 1 - 2 * (a * a + d * d), 2 * (q * d + a * w), 2 * (a * d + q * w), 2 * (q * d - a * w), 1 - 2 * (a * a + q * q)]; return [...r.slice(0, 3).map((v) => v * s[0]), 0, ...r.slice(3, 6).map((v) => v * s[1]), 0, ...r.slice(6).map((v) => v * s[2]), 0, ...t, 1]; };
  const walk = (i, up) => { const x = g.nodes[i], m = mat4(up, local(x)); if (x.mesh !== undefined) for (const p of g.meshes[x.mesh].primitives) { assert.equal(p.mode ?? 4, 4, 'only triangles are expected'); assert.ok(p.indices !== undefined, 'the exported mesh is not indexed'); const P = read(p.attributes.POSITION), N = read(p.attributes.NORMAL), U = read(p.attributes.TEXCOORD_0), I = read(p.indices); if (!counted.has(p.attributes.POSITION)) { counted.add(p.attributes.POSITION); vertices += P.length; } out.push(...worldTris(P, N, U, I, m, () => g.materials[p.material]?.name)); } for (const c of x.children || []) walk(c, m); };
  for (const i of g.scenes[g.scene || 0].nodes) walk(i, ID); return { tris: out, json: g, vertices };
}
const ID = [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1], mat4 = (a, b) => Array.from({ length: 16 }, (_, i) => [0, 1, 2, 3].reduce((s, k) => s + a[k * 4 + i % 4] * b[(i >> 2) * 4 + k], 0));
const at = (m, p) => [0, 1, 2].map((r) => m[r] * p[0] + m[4 + r] * p[1] + m[8 + r] * p[2] + m[12 + r]), axes = (m) => [0, 1, 2].map((c) => [m[c * 4], m[c * 4 + 1], m[c * 4 + 2]]), det = (m) => { const [x, y, z] = axes(m); return dot(x, cross(y, z)); };
const turnNormal = (m, n) => { const [x, y, z] = axes(m), s = Math.sign(det(m)); return unit([0, 1, 2].map((k) => s * (cross(y, z)[k] * n[0] + cross(z, x)[k] * n[1] + cross(x, y)[k] * n[2]))); };
function worldTris(P, N, U, I, m, mat) { const out = []; for (let t = 0; t < I.length; t += 3) { let c = [I[t], I[t + 1], I[t + 2]]; if (det(m) < 0) c = [c[0], c[2], c[1]]; out.push({ mat: mat(t / 3), p: c.map((i) => at(m, P[i])), n: c.map((i) => turnNormal(m, N[i])), uv: c.map((i) => U[i]) }); } return out; }
const wanted = (m = ID) => TRIS.map((t) => { const o = det(m) < 0 ? [0, 2, 1] : [0, 1, 2]; return { mat: MATS[t.mat].name, p: o.map((i) => at(m, t.p[i])), n: o.map((i) => turnNormal(m, t.n[i])), uv: o.map((i) => t.uv[i]) }; });
/** Same triangles, whatever their order and first corner. The cyclic order of the corners, which is the winding, counts. */
function sameTris(got, want, what, { uv = true, nor = true, tol = 2e-5 } = {}) {
  assert.equal(got.length, want.length, `${what}: number of triangles`); const left = [...got], fits = (a, b) => [0, 1, 2].some((s) => [0, 1, 2].every((i) => { const j = (i + s) % 3, ok = (x, y, t) => x.every((v, k) => Math.abs(v - y[k]) <= t); return ok(a.p[j], b.p[i], tol) && (!nor || ok(a.n[j], b.n[i], 1e-3)) && (!uv || ok(a.uv[j], b.uv[i], 1e-5)); }));
  want.forEach((w, i) => { const k = left.findIndex((g) => g.mat === w.mat && fits(g, w)); if (k < 0) { const place = left.find((g) => fits(g, w)); assert.fail(`${what}: triangle ${i} (${w.mat}) ${JSON.stringify(w.p)} is missing` + (place ? `; it is there with the material ${place.mat}` : ' with this winding, these normals and picture places')); } left.splice(k, 1); });
}
const volumeOf = (l) => l.reduce((s, t) => s + dot(t.p[0], cross(t.p[1], t.p[2])), 0) / 6, areaOf = (l) => l.reduce((s, t) => s + Math.hypot(...cross(sub(t.p[1], t.p[0]), sub(t.p[2], t.p[0]))), 0) / 2;
const sizeOf = (l) => { const p = l.flatMap((t) => t.p); return [0, 1, 2].map((k) => Math.max(...p.map((x) => x[k])) - Math.min(...p.map((x) => x[k]))); };
const rows = (a, n) => Array.from({ length: a.length / n }, (_, i) => [...a.slice(i * n, i * n + n)]);
/** Triangles in the world of what buildMeshes gives. v is turned round to the way of glTF. */
function builtTris(built) {
  assert.deepEqual(built.errors || [], [], 'shapes that could not be built');
  return built.items.flatMap((it) => { const m = it.mesh, of = (t) => { const g = m.groups.find((g) => t * 3 >= g.start && t * 3 < g.start + g.count); assert.ok(g, `triangle ${t} belongs to no material group`); const id = typeof g.mat === 'string' ? g.mat : it.mats ? it.mats[g.mat] : it.mat; return built.materials[id]?.name; }; return worldTris(rows(m.pos, 3), rows(m.nor, 3), rows(m.uv, 2).map(([u, v]) => [u, 1 - v]), m.idx, [...it.matrix], of); });
}
/** The same wedge with stored normals that lean away from the faces (as on a smooth surface). Whoever works them out again from the faces, instead of keeping them, gives others. */
const LEAN = BASE.nor.map((n, i) => unit(plus(n, times(unit([Math.sin(i * 2.1 + 1), Math.cos(i * 1.3), Math.sin(i * .7 + 2)]), .35)))), leaning = (m = ID) => { let k = -1; const own = BASE.prims.flat().map((i) => LEAN[i]); return TRIS.map((t) => { const n = [0, 1, 2].map(() => own[++k]), o = det(m) < 0 ? [0, 2, 1] : [0, 1, 2]; return { mat: MATS[t.mat].name, p: o.map((i) => at(m, t.p[i])), n: o.map((i) => turnNormal(m, n[i])), uv: o.map((i) => t.uv[i]) }; }); };
const asMesh = (tris = TRIS, name = (m) => m) => { // the wedge as the engine takes a mesh; v upwards
  const m = { pos: Float32Array.from(BASE.pos.flat()), nor: Float32Array.from(BASE.nor.flat()), uv: Float32Array.from(BASE.uv.flatMap(([u, v]) => [u, 1 - v])), idx: Uint32Array.from(BASE.prims.flat()), groups: [] }; let start = 0; BASE.prims.forEach((l, i) => { m.groups.push({ start, count: l.length, mat: name(i) }); start += l.length; }); return m;
};

test('the known mesh itself is what this file says (checks the test, not the engine)', () => {
  near(sizeOf(TRIS), [W, H, D], 1e-12, 'size'); near(volumeOf(TRIS), VOLUME, 1e-12, 'volume'); near(areaOf(TRIS), AREA, 1e-12, 'area'); sameTris(readGlb(glb()).tris, wanted(), 'own writer and reader');
  assert.throws(() => sameTris(readGlb(glb({ prims: BASE.prims.map((l) => rows(l, 3).flatMap(([a, b, c]) => [a, c, b])) })).tris, wanted(), 'x'), /missing/, 'the comparison must notice wrong winding');
  assert.throws(() => sameTris(readGlb(glb({ prims: [BASE.prims[1], BASE.prims[0], BASE.prims[2]] })).tris, wanted(), 'x'), /material/, 'the comparison must notice swapped materials');
});

// ---------- the index list, normals, picture places and face groups
test('shapes are indexed: shared corners, unit normals that agree with the winding, picture places, groups', async () => {
  const M = await need('mesh.mjs', 'box', 'plane', 'cylinder', 'sphere', 'tube', 'bounds', 'volume', 'validate');
  const list = { box: [M.box(W, H, D), [W, H, D], W * H * D, 1e-7], plane: [M.plane(W, D), [W, 0, D], 0, 1e-7], cylinder: [M.cylinder(.1, .3, 64), [.2, .3, .2], Math.PI * .01 * .3, .003 * Math.PI * .01 * .3 * 1.1], sphere: [M.sphere(.1, 64), [.2, .2, .2], 4 / 3 * Math.PI * .001, .01 * .0042], tube: [M.tube([[0, 0, 0], [0, .1, 0], [0, .2, 0], [0, .3, 0]], .02, 8, 48), null, Math.PI * .0004 * .3, .004 * Math.PI * .0004 * .3] };
  for (const [name, [m, size, vol, tol]] of Object.entries(list)) {
    assert.ok(m.pos instanceof Float32Array && m.nor instanceof Float32Array && m.uv instanceof Float32Array && m.idx instanceof Uint32Array, name + ': the typed arrays of a mesh'); const n = m.pos.length / 3;
    assert.equal(m.nor.length, n * 3, name + ': one normal a corner'); assert.equal(m.uv.length, n * 2, name + ': one picture place a corner'); assert.equal(m.idx.length % 3, 0, name); assert.ok(n < m.idx.length, `${name}: ${n} stored corners for ${m.idx.length} used ones; nothing is shared, so it is not indexed`); assert.ok(m.idx.every((i) => i < n), name + ': an index points outside');
    assert.equal(m.groups.reduce((s, g) => s + g.count, 0), m.idx.length, name + ': groups cover all faces'); const v = M.validate(m); assert.ok(v.ok ?? !v.errors?.length, `${name}: ${JSON.stringify(v)}`);
    const tris = worldTris(rows(m.pos, 3), rows(m.nor, 3), rows(m.uv, 2), m.idx, ID, () => 0); assert.ok(rows(m.nor, 3).every((x) => Math.abs(Math.hypot(...x) - 1) < 1e-5), name + ': a normal is not of length one');
    for (const t of tris) { const f = cross(sub(t.p[1], t.p[0]), sub(t.p[2], t.p[0])); assert.ok(Math.hypot(...f) > 0, name + ': a face without area'); assert.ok(t.n.every((x) => dot(x, unit(f)) > .5), `${name}: a normal points against the winding of its face`); }
    if (size) { near(sizeOf(tris), size, 1e-6 + size[0] * .003, name + ' size'); near(M.bounds(m).size ?? sub(M.bounds(m).max, M.bounds(m).min), sizeOf(tris), 1e-6, name + ' bounds()'); } if (vol) { near(volumeOf(tris), vol, tol, name + ' volume'); near(M.volume(m), volumeOf(tris), 1e-8, name + ' volume()'); }
  }
  for (const bad of [[0, 1, 1], [-1, 1, 1], [NaN, 1, 1], [Infinity, 1, 1]]) assert.throws(() => M.box(...bad), undefined, `box(${bad}) must be refused`);
});
test('shapes: right normals and usable picture places; bounds() gives places, normals() works them out', async () => {
  const M = await need('mesh.mjs', 'box', 'plane', 'cylinder', 'sphere', 'bounds', 'normals'), tris = (m) => worldTris(rows(m.pos, 3), rows(m.nor, 3), rows(m.uv, 2), m.idx, ID, () => 0), flat = (t) => unit(cross(sub(t.p[1], t.p[0]), sub(t.p[2], t.p[0])));
  for (const [name, m] of [['box', M.box(W, H, D)], ['plane', M.plane(W, D)]]) for (const t of tris(m)) { for (const n of t.n) near(n, flat(t), 1e-5, name + ' normal'); const [a, b, c] = t.uv; assert.ok(Math.abs((b[0] - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (b[1] - a[1])) > 1e-6, `${name}: a face has no room in the picture: ${JSON.stringify(t.uv)}`); }
  const ball = M.sphere(.1, 64), bc = M.bounds(ball), mid = times(plus(bc.min, bc.max), .5); rows(ball.pos, 3).forEach((q, i) => near(rows(ball.nor, 3)[i], unit(sub(q, mid)), .06, 'sphere normal'));
  for (const [name, m] of [['cylinder', M.cylinder(.1, .3, 64)], ['sphere', ball]]) for (const k of [0, 1]) { const l = rows(m.uv, 2).map((x) => x[k]); assert.ok(Math.max(...l) - Math.min(...l) > .1, `${name}: all corners have the same picture place`); }
  const moved = asMesh(); for (let i = 0; i < moved.pos.length; i++) moved.pos[i] += [3, -2, 1][i % 3]; const b = M.bounds(moved); near(b.min, [3, -2, 1], 1e-6, 'lowest corner'); near(b.max, [3 + W, -2 + H, 1 + D], 1e-6, 'highest corner');
  const blank = asMesh(); blank.nor.fill(0); const made = M.normals(blank), mat = (t) => MATS[made.groups.find((g) => t * 3 >= g.start && t * 3 < g.start + g.count).mat].name; sameTris(worldTris(rows(made.pos, 3), rows(made.nor, 3), rows(made.uv, 2).map(([u, v]) => [u, 1 - v]), made.idx, ID, mat), wanted(), 'normals()');
});
test('validate finds every kind of broken mesh and says why', async () => {
  const { validate } = await need('mesh.mjs', 'validate'), said = (m) => { const r = validate(m); return { ok: r === true || (r.ok ?? !(r.errors || r).length), text: JSON.stringify(r) }; };
  assert.ok(said(asMesh()).ok, 'the sound wedge is refused: ' + said(asMesh()).text); const broken = {
    'an index past the end': (m) => { m.idx[4] = 24; }, 'half a triangle': (m) => { m.idx = m.idx.slice(0, -1); m.groups.at(-1).count--; }, 'a place that is NaN': (m) => { m.pos[5] = NaN; }, 'an infinite normal': (m) => { m.nor[2] = Infinity; }, 'a NaN picture place': (m) => { m.uv[3] = NaN; },
    'missing normals': (m) => { m.nor = m.nor.slice(3); }, 'missing picture places': (m) => { m.uv = m.uv.slice(2); }, 'faces without a material': (m) => { m.groups.pop(); }, 'two materials on one face': (m) => { m.groups[1].start = 3; }, 'a group past the end': (m) => { m.groups.at(-1).count += 3; }, 'no indices': (m) => { delete m.idx; } };
  for (const [what, f] of Object.entries(broken)) { const m = asMesh(); f(m); let r; try { r = said(m); } catch (e) { assert.fail(`validate throws a raw error for ${what}: ${e.message}`); } assert.ok(!r.ok, `validate accepts a mesh with ${what}`); assert.match(r.text, /[a-z]{3,}/, `no reason is given for ${what}`); }
});
test('transform keeps dimensions right, and a mirror keeps the outside outside', async () => {
  const { transform, volume } = await need('mesh.mjs', 'transform', 'volume'), c = Math.cos(.7), s = Math.sin(.7);
  for (const [name, m] of Object.entries({ move: [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 3, -2, 1, 1], turn: [c, 0, -s, 0, 0, 1, 0, 0, s, 0, c, 0, 0, 0, 0, 1], 'uneven size': [2, 0, 0, 0, 0, .5, 0, 0, 0, 0, 3, 0, 0, 0, 0, 1], mirror: [-1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1], 'three mirrors': [-1, 0, 0, 0, 0, -1, 0, 0, 0, 0, -1, 0, 0, 0, 0, 1] })) {
    const src = asMesh(), was = JSON.stringify([...src.pos, ...src.idx]), got = transform(src, m); assert.equal(JSON.stringify([...src.pos, ...src.idx]), was, name + ' changed the mesh it was given');
    const back = (t) => MATS[got.groups.find((g) => t * 3 >= g.start && t * 3 < g.start + g.count).mat].name; sameTris(worldTris(rows(got.pos, 3), rows(got.nor, 3), rows(got.uv, 2).map(([u, v]) => [u, 1 - v]), got.idx, ID, back), wanted(m), name); near(volume(got), VOLUME * Math.abs(det(m)), 1e-6, name + ': volume must stay positive');
  }
});

// ---------- round trip
const trips = async () => ({ ...await need('codec.mjs', 'importGLB', 'exportGLB'), ...await need('model.mjs', 'buildMeshes', 'save', 'load', 'apply') });
const NODE = { translation: [.5, -.25, 1], rotation: [0, Math.sin(.4), 0, Math.cos(.4)], scale: [2, 1, .5] }, NODEM = mat4([1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, .5, -.25, 1, 1], mat4([Math.cos(.8), 0, -Math.sin(.8), 0, 0, 1, 0, 0, Math.sin(.8), 0, Math.cos(.8), 0, 0, 0, 0, 1], [2, 0, 0, 0, 0, 1, 0, 0, 0, 0, .5, 0, 0, 0, 0, 1]));
const PARENT = { translation: [.2, .1, -.3], rotation: [Math.sin(.3), 0, 0, Math.cos(.3)], scale: [-1.5, 1.5, 1.5] }, PARENTM = mat4([1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, .2, .1, -.3, 1], mat4([1, 0, 0, 0, 0, Math.cos(.6), Math.sin(.6), 0, 0, -Math.sin(.6), Math.cos(.6), 0, 0, 0, 0, 1], [-1.5, 0, 0, 0, 0, 1.5, 0, 0, 0, 0, 1.5, 0, 0, 0, 0, 1]));
for (const [name, o, m, uv, want_] of [['own leaning normals', { nor: LEAN }, ID, true, leaning], ['own leaning normals, moved, turned and resized', { nor: LEAN, node: NODE }, NODEM, true, leaning], ['inside a mirrored parent', { node: NODE, edit: (g) => { g.nodes.push({ name: 'Holder', children: [0], ...PARENT }); g.scenes[0].nodes = [1]; } }, mat4(PARENTM, NODEM)], ['16-bit indices', {}, ID], ['8-bit indices', { index: 'u8' }, ID], ['32-bit indices', { index: 'u32' }, ID], ['no indices', { index: null }, ID], ['interleaved corners', { interleaved: true }, ID], ['moved, turned and resized', { node: NODE }, NODEM], ['mirrored', { node: { scale: [-1, 1, 1] } }, [-1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1]], ['no normals', { normals: false }, ID], ['no picture places', { uvs: false }, ID, false]])
  test(`round trip of the known mesh, ${name}: size, winding, normals, picture places, materials`, async () => {
    const { importGLB, exportGLB, buildMeshes, save, load } = await trips(), r = importGLB(glb(o), { name: 'Wedge' }), want = (want_ || wanted)(m), opt = { uv: uv !== false };
    const step = (tris, what) => { sameTris(tris, want, what, opt); near(sizeOf(tris), sizeOf(want), 2e-5, what + ' size'); near(volumeOf(tris), VOLUME * Math.abs(det(m)), 1e-5, what + ' volume'); near(areaOf(tris), areaOf(want), 5e-5, what + ' area'); };
    const built = buildMeshes(r.scene, 0); step(builtTris(built), 'after import');
    const text = save(r.scene), again = load(text); assert.equal(save(again), text, 'saving twice gives another file'); step(builtTris(buildMeshes(again, 0)), 'after saving and opening');
    step(readGlb(exportGLB(again, 0).bytes).tris, 'in the exported GLB'); const second = importGLB(exportGLB(again, 0).bytes).scene; step(builtTris(buildMeshes(second, 0)), 'after the second import');
  });
test('material values survive the round trip, not only the names', async () => {
  const { importGLB, exportGLB } = await trips(), { json } = readGlb(exportGLB(importGLB(glb()).scene, 0).bytes);
  for (const m of MATS) { const l = json.materials.filter((x) => x.name === m.name); assert.equal(l.length, 1, `${m.name} is there ${l.length} times`); const p = l[0].pbrMetallicRoughness; near(p.baseColorFactor, [...m.color, 1], 1e-4, m.name + ' colour'); near([p.metallicFactor ?? 1, p.roughnessFactor ?? 1], [m.metal || 0, m.rough], 1e-6, m.name + ' metal and roughness'); assert.equal(!!l[0].doubleSided, !!m.double, m.name + ' double-sided'); }
});
test('an imported mesh keeps its shared corners', async () => {
  const { importGLB, buildMeshes } = await trips(), n = buildMeshes(importGLB(glb()).scene, 0).items.reduce((s, it) => s + it.mesh.pos.length / 3, 0); assert.equal(n, 24, `the file stores 24 corners that its three materials share; after import there are ${n} for 36 indices`);
});
test('repeated round trips do not blow the mesh up', async () => {
  const { importGLB, exportGLB } = await trips(); let bytes = glb(); const n = [readGlb(bytes).vertices], size = [bytes.length]; for (let i = 0; i < 4; i++) { const r = exportGLB(importGLB(bytes).scene, 0); bytes = r.bytes; n.push(readGlb(bytes).vertices); size.push(bytes.length); }
  sameTris(readGlb(bytes).tris, wanted(), 'after four round trips'); // each quad has normals and picture places of its own, so 6 x 4 = 24 corners are needed and enough
  assert.ok(n.every((x) => x === 24), `the same 12 triangles have ${n.join(' -> ')} stored corners after each round trip (${size.join(' -> ')} bytes)`);
});
test('giving another material to the object and taking it back', async () => {
  const { importGLB, buildMeshes, apply, save } = await trips(), { scene } = importGLB(glb()), id = Object.keys(scene.objects).find((k) => scene.objects[k].kind === 'mesh'), mat = Object.keys(scene.materials).find((k) => scene.materials[k].name === 'Green slope');
  const r = apply(scene, [{ op: 'set', id, path: 'mat', value: mat }]); assert.ok(builtTris(buildMeshes(r.scene, 0)).every((t) => t.mat === 'Green slope'), 'not every face took the new material'); assert.ok(builtTris(buildMeshes(scene, 0)).some((t) => t.mat === 'Red front'), 'the scene before the edit was changed');
  const back = apply(r.scene, r.inverse).scene; assert.equal(save(back), save(scene), 'undo does not give the same scene'); sameTris(builtTris(buildMeshes(back, 0)), wanted(), 'after undo');
  assert.throws(() => apply(scene, [{ op: 'set', id, path: 'mat', value: 'm999' }]), /\w{3,}/, 'a material that does not exist must be refused');
});
test('broken files are refused with a sentence', async () => {
  const { importGLB } = await trips(), good = glb(), pos = BASE.pos.map((p) => [...p]); pos[3][1] = NaN;
  const cases = { 'an index past the end': glb({ prims: [[0, 1, 99], ...BASE.prims.slice(1)] }), 'half a triangle': glb({ prims: [BASE.prims[0].slice(0, 5), ...BASE.prims.slice(1)] }), 'a place that is NaN': glb({ pos, edit: (g) => { g.accessors[0].min = [0, 0, 0]; g.accessors[0].max = [1, 1, 1]; } }), 'too few normals': glb({ edit: (g) => { g.accessors[1].count = 20; } }), 'a material that is not there': glb({ edit: (g) => { g.meshes[0].primitives[0].material = 9; } }), 'corners outside the data': glb({ edit: (g) => { g.accessors[0].count = 5000; } }), 'a file cut short': good.slice(0, good.length - 40), 'nothing in it': new Uint8Array(0), 'another kind of file': new TextEncoder().encode('solid wedge, but as text and not as a GLB') };
  for (const [what, b] of Object.entries(cases)) { let e = null; try { importGLB(b); } catch (x) { e = x; } assert.ok(e, `a GLB with ${what} is accepted`); assert.ok(!(e instanceof RangeError || e instanceof TypeError || e instanceof SyntaxError) && /\w+ \w+/.test(e.message), `a GLB with ${what} gives a raw error: ${e}`); }
});

// ---------- pictures
const PAGE = '<!doctype html><meta charset=utf-8><link rel=icon href=data:,><style>body{margin:0}canvas{display:block;width:480px;height:360px}</style><canvas id=c width=480 height=360></canvas>';
const UI = `<!doctype html><meta charset=utf-8><link rel=icon href=data:,><link rel=stylesheet href=/scene/scene.css><style>html,body{margin:0;height:100%}body{--bg:#fbf8f1;--side:#f0eadd;--card:#fff;--text:#1e2126;--muted:#5b5f67;--line:#1e212617;--accent:#ffc53d;--on-accent:#1b1d21;--focus:#00798f;--ok:#1d6b45;--wait:#7a5200;--problem:#a92b26;--accent-edge:#8a5f00}#root{height:100vh}</style><div id=root></div>`;
const w = 480, h = 360; let chrome = null, why = null, server;
async function start() {
  server = createServer(async (q, a) => { const p = new URL(q.url, 'http://x').pathname; try { if (p === '/gl' || p === '/ui') { a.writeHead(200, { 'content-type': 'text/html' }); return a.end(p === '/gl' ? PAGE : UI); } if (!/^\/scene\/[\w.-]+\.(mjs|css)$/.test(p)) throw 0; const b = await readFile(join(ROOT, p)); a.writeHead(200, { 'content-type': p.endsWith('css') ? 'text/css' : 'text/javascript', 'cache-control': 'no-store' }); a.end(b); } catch { a.writeHead(404); a.end(); } });
  await new Promise((f) => server.listen(0, '127.0.0.1', f)); const base = `http://127.0.0.1:${server.address().port}`, home = await mkdtemp(join(tmpdir(), 'denbox-accept10-'));
  const p = spawn(process.env.CHROME || '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', ['--headless=new', '--use-mock-keychain', '--password-store=basic', '--remote-debugging-port=0', '--user-data-dir=' + home, '--no-first-run', '--no-default-browser-check', '--disable-extensions', '--disable-background-networking', '--disable-component-update', '--disable-sync', '--mute-audio', '--window-size=1280,800', 'about:blank'], { stdio: ['ignore', 'ignore', 'pipe'] });
  chrome = { stop: async () => { if (p.exitCode === null && p.signalCode === null) { const gone = new Promise((f) => p.once('exit', f)); p.kill('SIGTERM'); const late = setTimeout(() => p.kill('SIGKILL'), 5000); await gone; clearTimeout(late); } await rm(home, { recursive: true, force: true, maxRetries: 5, retryDelay: 200 }); } };
  const ws = await new Promise((ok, no) => { let t = ''; const late = setTimeout(() => no(new Error('Chrome did not answer: ' + t.slice(-300))), 30000); p.on('error', no); p.stderr.on('data', (d) => { t += d; const m = /ws:\/\/\S+/.exec(t); if (m) { clearTimeout(late); ok(m[0]); } }); p.once('exit', () => no(new Error('Chrome ended: ' + t.slice(-300)))); });
  const sock = new WebSocket(ws); await new Promise((f, g) => { sock.onopen = f; sock.onerror = () => g(new Error('no connection to Chrome')); }); let id = 0; const wait = new Map(), said = new Map();
  sock.onmessage = (e) => { const m = JSON.parse(e.data); if (m.id) { wait.get(m.id)?.(m); wait.delete(m.id); } else if (m.method === 'Runtime.exceptionThrown') said.get(m.sessionId)?.push(m.params.exceptionDetails.exception?.description || m.params.exceptionDetails.text); };
  const send = (method, params = {}, sessionId) => new Promise((f, g) => { wait.set(++id, (m) => m.error ? g(new Error(method + ': ' + m.error.message)) : f(m.result)); sock.send(JSON.stringify({ id, method, params, sessionId })); });
  chrome.open = async (path) => {
    const { targetId } = await send('Target.createTarget', { url: 'about:blank' }), { sessionId } = await send('Target.attachToTarget', { targetId, flatten: true }), cmd = (m, p_) => send(m, p_, sessionId), errors = []; said.set(sessionId, errors);
    const js = async (f, ...args) => { const r = await cmd('Runtime.evaluate', { expression: typeof f === 'function' ? `(${f})(...${JSON.stringify(args)})` : f, awaitPromise: true, returnByValue: true }); if (r.exceptionDetails) throw new Error('In the page: ' + (r.exceptionDetails.exception?.description || r.exceptionDetails.text)); return r.result.value; };
    await cmd('Runtime.enable'); await cmd('Page.enable'); await cmd('Emulation.setDeviceMetricsOverride', { width: 1280, height: 800, deviceScaleFactor: 1, mobile: false }); await cmd('Page.navigate', { url: base + path }); const until = async (code, ms = 20000) => { const end = Date.now() + ms; for (;;) { const v = await js(code).catch(() => null); if (v) return v; if (Date.now() > end) throw new Error(`Waited in vain for ${code}; page errors: ${errors.join(' | ') || 'none'}`); await new Promise((f) => setTimeout(f, 50)); } };
    await until(`location.pathname===${JSON.stringify(path)}&&document.readyState==='complete'`); return { js, cmd, until, errors, close: () => send('Target.closeTarget', { targetId }) };
  };
}
before(async () => { try { await start(); } catch (e) { why = e; } });
after(async () => { await chrome?.stop?.(); server?.closeAllConnections(); server?.close(); });
const browser = () => { if (why || !chrome?.open) assert.fail('No headless Chrome, so the picture rows are not proven: ' + (why?.message || 'not started')); return chrome; };

// This file's own camera and ray caster: which triangle is seen in the middle of every pixel
const CAM = { eye: [1.25, 1.05, 1.35], target: [.3, .16, .1], up: [0, 1, 0], fov: 32 };
const BACK = { ...CAM, eye: [-.65, -.73, -1.15] }; // sees the six triangles that CAM does not
function reference(tris, cam = CAM) {
  const f = unit(sub(cam.target, cam.eye)), r = unit(cross(f, cam.up)), u = cross(r, f), k = Math.tan(cam.fov * Math.PI / 360), ids = new Int16Array(w * h).fill(-1), T = tris.map((t) => { const [a, b, c] = t.p; return { a, e: sub(b, a), g: sub(c, a), n: cross(sub(b, a), sub(c, a)) }; });
  const ray = (x, y) => plus(f, plus(times(r, (x / w * 2 - 1) * k * w / h), times(u, (1 - y / h * 2) * k)));
  const see = (x, y) => { const d = ray(x, y); let best = -1, far = Infinity; T.forEach((t, i) => { if (dot(t.n, d) >= 0) return; const q = cross(d, t.g), s = 1 / dot(t.e, q), o = sub(cam.eye, t.a), v = s * dot(o, q); if (v < 0 || v > 1) return; const z = cross(o, t.e), m = s * dot(d, z); if (m < 0 || v + m > 1) return; const l = s * dot(t.g, z); if (l > 0 && l < far) { far = l; best = i; } }); return best; };
  for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) ids[y * w + x] = see(x + .5, y + .5);
  const sure = (n) => { const out = new Uint8Array(w * h); for (let y = n; y < h - n; y++) for (let x = n; x < w - n; x++) { const v = ids[y * w + x]; let ok = 1; for (let j = -n; j <= n && ok; j++) for (let i = -n; i <= n; i++) if (ids[(y + j) * w + x + i] !== v) { ok = 0; break; } out[y * w + x] = ok; } return out; };
  const spot = (p) => { const d = sub(p, cam.eye), z = dot(d, f); return [(dot(d, r) / z / (k * w / h) + 1) / 2 * w, (1 - dot(d, u) / z / k) / 2 * h]; };
  return { ids, sure: sure(2), wide: sure(4), spot, front: T.map((t) => dot(t.n, sub(cam.eye, t.a)) > 0) };
}
let page_; const page = async () => {
  await need('gl.mjs', 'createRenderer'); return page_ ||= (async () => { const p = await browser().open('/gl'); await p.js(async () => {
    const [G, C, M] = await Promise.all([import('/scene/gl.mjs'), import('/scene/codec.mjs'), import('/scene/model.mjs')]), c = document.getElementById('c'), R = G.createRenderer(c, { preserve: true }); if (!R) throw new Error('createRenderer gives nothing: no WebGL2 in this Chrome'); R.resize?.(480, 360, 1);
    const typed = (m) => ({ pos: Float32Array.from(m.pos), nor: Float32Array.from(m.nor), uv: Float32Array.from(m.uv), idx: Uint32Array.from(m.idx), groups: m.groups });
    window.T = { R, C, M, typed, env: { lights: [{ type: 'sun', direction: [-.55, -.6, -.6], color: [1, 1, 1], intensity: 2.5, shadow: false }], intensity: 1 },
      grab() { const d = document.createElement('canvas'); d.width = 480; d.height = 360; const x = d.getContext('2d', { willReadFrequently: true }); x.drawImage(c, 0, 0, 480, 360); const a = x.getImageData(0, 0, 480, 360).data; let s = ''; for (let i = 0; i < a.length; i += 32768) s += String.fromCharCode(...a.subarray(i, i + 32768)); return btoa(s); },
      shot(cam, o) { if (R.render(cam, { aa: 'off', background: [1, 1, 1, 1], ...o }) === false) throw new Error('render refused'); return T.grab(); } };
  }); return p; })();
};
const png8 = (s) => Buffer.from(s, 'base64'), dotAt = (a, i) => [a[i * 4], a[i * 4 + 1], a[i * 4 + 2]], gap = (a, b) => Math.max(...a.map((x, i) => Math.abs(x - b[i])));
const list = (m) => ({ pos: [...m.pos], nor: [...m.nor], uv: [...m.uv], idx: [...m.idx], groups: m.groups });
const put = (p, m = asMesh(TRIS, (i) => 'm' + i), matrix = ID) => p.js((m, matrix, mats) => { T.R.setScene([{ id: 'wedge', mesh: T.typed(m), matrix, mat: 'm0' }], mats, {}, T.env); }, list(m), matrix, Object.fromEntries(MATS.map((x, i) => ['m' + i, { name: x.name, color: x.color, metal: 0, rough: 1, double: false }])));
const shot = async (p, o, cam = CAM) => png8(await p.js((c, o) => T.shot(c, o), cam, o));
/** Every pixel that is surely inside a face has the leading colour of the material of that face; every pixel surely beside the mesh is background. */
function hues(px, ref, mats, what) { let wrong = 0, n = 0, first = ''; const seen = {}; for (let i = 0; i < w * h; i++) if (ref.sure[i]) { const c = dotAt(px, i), t = ref.ids[i]; n++; let ok; if (t < 0) ok = Math.min(...c) > 250; else { const k = mats[t], rest = Math.max(...c.filter((_, j) => j !== k)); ok = c[k] > rest + 25; seen[k] = (seen[k] || 0) + 1; } if (!ok && !wrong++) first = `at ${i % w},${Math.floor(i / w)}: ${c}, expected ${t < 0 ? 'background' : MATS[mats[t]].name}`; } assert.ok(n > 50000, 'the test looked at too few pixels'); assert.equal(wrong, 0, `${what}: ${wrong} of ${n} pixels are wrong, first ${first}`); return seen; }

test('solid: every face is where geometry puts it, in the colour of its own material', async () => {
  const p = await page(), ref = reference(TRIS); await put(p); const seen = hues(await shot(p, { mode: 'solid' }), ref, TRIS.map((t) => t.mat), 'solid'); for (const k of [0, 1, 2]) assert.ok(seen[k] > 500, `${MATS[k].name} is hardly in the picture, the test sees nothing`);
});
test('solid: a mirrored object shows its outside, a mesh wound the wrong way shows its inside', async () => {
  const p = await page(), mir = [-1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, W, 0, 0, 1], m = TRIS.map((t) => ({ ...t, p: [0, 2, 1].map((i) => at(mir, t.p[i])) })); await put(p, undefined, mir); hues(await shot(p, { mode: 'solid' }), reference(m), TRIS.map((t) => t.mat), 'mirrored');
  const bad = asMesh(TRIS, (i) => 'm' + i); for (let i = 0; i < bad.idx.length; i += 3) [bad.idx[i + 1], bad.idx[i + 2]] = [bad.idx[i + 2], bad.idx[i + 1]]; await put(p, bad); const seen = hues(await shot(p, { mode: 'solid' }), reference(TRIS.map((t) => ({ ...t, p: [t.p[0], t.p[2], t.p[1]] }))), TRIS.map((t) => t.mat), 'wound the wrong way'); assert.ok(!seen[0] && !seen[1], 'the reference itself is wrong');
});
test('normals are used: the direction view shows the stored normals', async () => {
  const p = await page(), ref = reference(TRIS); await put(p); const px = await shot(p, { mode: 'normals' }); let n = 0; for (let i = 0; i < w * h; i++) if (ref.sure[i] && ref.ids[i] >= 0) { const want = TRIS[ref.ids[i]].n[0].map((x) => (x * .5 + .5) * 255); n++; if (gap(dotAt(px, i), want) > 10) assert.fail(`at ${i % w},${Math.floor(i / w)}: ${dotAt(px, i)}, the normal ${TRIS[ref.ids[i]].n[0].map((x) => x.toFixed(2))} is ${want.map(Math.round)}`); } assert.ok(n > 5000);
});
test('normals are used: leaning stored normals show, not the ones of the faces', async () => {
  const p = await page(), ref = reference(TRIS), m = asMesh(TRIS, (i) => 'm' + i); m.nor = Float32Array.from(LEAN.flat()); await put(p, m); const px = await shot(p, { mode: 'normals' }), own = leaning(); let n = 0, tell = 0;
  // in the middle of every seen triangle the three normals count alike, but for perspective, so the corner weights are solved on the ray
  for (let i = 0; i < w * h; i += 7) if (ref.sure[i] && ref.ids[i] >= 0) { const t = own[ref.ids[i]], s = t.p.map(ref.spot), x = [i % w + .5, Math.floor(i / w) + .5], area = (a, b, c) => (b[0] - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (b[1] - a[1]), f = unit(sub(CAM.target, CAM.eye)); let k = [area(x, s[1], s[2]), area(s[0], x, s[2]), area(s[0], s[1], x)].map((a, j) => a / dot(sub(t.p[j], CAM.eye), f)); const sum = k[0] + k[1] + k[2]; k = k.map((a) => a / sum);
    const nn = unit(t.n.reduce((q, v, j) => plus(q, times(v, k[j])), [0, 0, 0])), want = nn.map((v) => (v * .5 + .5) * 255), flat = TRIS[ref.ids[i]].n[0].map((v) => (v * .5 + .5) * 255); n++; if (gap(want, flat) > 20) tell++; assert.ok(gap(dotAt(px, i), want) <= 6, `at ${x}: ${dotAt(px, i)}, the stored normals give ${want.map(Math.round)}, the face alone ${flat.map(Math.round)}`); }
  assert.ok(n > 1000 && tell > n / 4, `only ${tell} of ${n} places tell stored normals from the ones of the faces`);
});
test('solid and picking: what stands in front hides what is behind, whichever is drawn first', async () => {
  const p = await page(), m = [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, -.3, .12, -.35, 1], behind = TRIS.map((t) => ({ ...t, mat: (t.mat + 1) % 3, p: t.p.map((c) => at(m, c)) })), all = [...TRIS, ...behind], ref = reference(all), alone = reference(behind), mats = Object.fromEntries(MATS.map((x, i) => ['m' + i, { name: x.name, color: x.color, metal: 0, rough: 1, double: false }]));
  let hidden = 0, seen = 0; ref.ids.forEach((t, i) => { if (t >= 12) seen++; else if (t >= 0 && alone.ids[i] >= 0) hidden++; }); assert.ok(hidden > 2000 && seen > 2000, `the test needs an overlap: ${hidden} hidden and ${seen} seen pixels`);
  for (const turned of [false, true]) {
    await p.js((a, b, m, one, mats, turned) => { const l = [{ id: 'near', mesh: T.typed(a), matrix: one, mat: 'm0' }, { id: 'far', mesh: T.typed(b), matrix: m, mat: 'm0' }]; T.R.setScene(turned ? l.reverse() : l, mats, {}, T.env); }, list(asMesh(TRIS, (i) => 'm' + i)), list(asMesh(TRIS, (i) => 'm' + (i + 1) % 3)), m, ID, mats, turned);
    hues(await shot(p, { mode: 'solid' }), ref, all.map((t) => t.mat), turned ? 'far one first' : 'near one first'); const spots = []; for (let i = 0; i < w * h; i += 499) if (ref.sure[i] && ref.ids[i] >= 0) spots.push(i);
    const got = await p.js((l) => l.map((i) => { const q = T.R.pick(i % 480 + .5, Math.floor(i / 480) + .5); return q && [q.object, q.face]; }), spots); spots.forEach((i, k) => assert.deepEqual(got[k], [ref.ids[i] < 12 ? 'near' : 'far', ref.ids[i] % 12], `pick at ${i % w},${Math.floor(i / w)}`));
  }
});
test('picture places are used: a picture from the GLB lies the right way up on the front, also after a round trip', async () => {
  const p = await page(), four = [[230, 200, 0], [220, 0, 220], [0, 200, 220], [20, 20, 20]], rgba = Array.from({ length: 64 }, (_, i) => [...four[(i >> 5) * 2 + ((i & 7) > 3 ? 1 : 0)], 255]).flat(), first = glb({ picture: png(8, 8, rgba) }), { importGLB, exportGLB } = await trips(); // top left yellow, top right magenta, below cyan and black
  for (const [when, bytes] of [['first import', first], ['after a round trip', exportGLB(importGLB(first).scene, 0).bytes]]) {
  const px = png8(await p.js((b64, cam) => { const s = T.C.importGLB(Uint8Array.from(atob(b64), (c) => c.charCodeAt(0))).scene, b = T.M.buildMeshes(s, 0), tex = {}; for (const [k, a] of Object.entries(s.assets)) if (a.type === 'image/png') { const q = T.C.decodePNG(Uint8Array.from(atob(a.bytes), (c) => c.charCodeAt(0))); tex[k] = { width: q.w ?? q.width, height: q.h ?? q.height, data: q.data ?? q.rgba }; } T.R.setScene(b.items, b.materials, tex, T.env); return T.shot(cam, { mode: 'solid' }); }, Buffer.from(bytes).toString('base64'), CAM)), ref = reference(TRIS);
  // u and v of a place on the front, solved on its own two triangles
  const look = (u, v) => { for (const t of TRIS.slice(0, 2)) { const [a, b, c] = t.uv, d = (b[0] - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (b[1] - a[1]), y = ((u - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (v - a[1])) / d, z = ((b[0] - a[0]) * (v - a[1]) - (u - a[0]) * (b[1] - a[1])) / d; if (y >= 0 && z >= 0 && y + z <= 1) return ref.spot(plus(times(t.p[0], 1 - y - z), plus(times(t.p[1], y), times(t.p[2], z)))); } };
  for (const [u, v, name, test_] of [[.25, .3, 'yellow', (r, g, b) => r > b + 50 && g > b + 50], [.75, .3, 'magenta', (r, g, b) => r > g + 50 && b > g + 50], [.25, .8, 'cyan', (r, g, b) => g > r + 50 && b > r + 50], [.75, .8, 'near black', (r, g, b) => Math.max(r, g, b) < 110 && Math.max(r, g, b) - Math.min(r, g, b) < 25]]) { const [x, y] = look(u, v), c = dotAt(px, Math.floor(y) * w + Math.floor(x)); assert.ok(test_(...c), `${when}: u ${u}, v ${v} must be ${name}; the pixel is ${c}`); }
  }
});
test('wireframe: lines on every seen edge, also across each quad, nothing drawn inside the faces', async () => {
  const p = await page(), ref = reference(TRIS); await put(p); const px = await shot(p, { mode: 'wire' }), solid = await shot(p, { mode: 'solid' }), fill = {};
  const segs = TRIS.map((t) => t.p.map(ref.spot)), away = (x, y) => Math.min(...segs.flatMap((s) => [0, 1, 2].map((i) => { const a = s[i], b = s[(i + 1) % 3], d = sub(b, a), k = Math.max(0, Math.min(1, dot(sub([x, y], a), d) / (dot(d, d) || 1))); return Math.hypot(x - a[0] - d[0] * k, y - a[1] - d[1] * k); })));
  let inside = 0; for (let i = 0; i < w * h; i++) if (ref.wide[i]) { const t = ref.ids[i]; if (away(i % w + .5, Math.floor(i / w) + .5) < 3) continue; const c = dotAt(px, i); if (t < 0) { assert.ok(Math.min(...c) > 250, `something is drawn beside the mesh at ${i % w},${Math.floor(i / w)}: ${c}`); continue; } inside++; fill[t] ||= c; assert.ok(gap(c, fill[t]) <= 6, `the inside of triangle ${t} is not even at ${i % w},${Math.floor(i / w)}: ${c} and ${fill[t]}`); } assert.ok(inside > 5000);
  TRIS.forEach((t, k) => { if (!ref.front[k]) return; for (let e = 0; e < 3; e++) { let hit = 0, n = 0; for (let s = .06; s < .95; s += .02) { const [x, y] = plus(times(segs[k][e], 1 - s), times(segs[k][(e + 1) % 3], s)); let far = 0; for (let j = -1; j <= 1; j++) for (let i = -1; i <= 1; i++) far = Math.max(far, gap(dotAt(px, (Math.floor(y) + j) * w + Math.floor(x) + i), fill[k])); n++; if (far > 60) { let ink = false; for (let j = -1; j <= 1; j++) for (let i = -1; i <= 1; i++) { const c = dotAt(px, (Math.floor(y) + j) * w + Math.floor(x) + i); if (Math.max(...c) < Math.max(...fill[k]) - 60) ink = true; } if (ink) hit++; } } assert.ok(hit >= n * .95, `edge ${e} of triangle ${k} has a line on ${hit} of ${n} places`); } });
  let other = 0; for (let i = 0; i < w * h; i++) if (gap(dotAt(px, i), dotAt(solid, i)) > 20) other++; assert.ok(other > 5000, 'the wireframe looks like the solid picture');
});
test('faces: each triangle has one look of its own', async () => {
  const p = await page(), ref = reference(TRIS); await put(p); const px = await shot(p, { mode: 'faces' }), c = {}; for (let i = 0; i < w * h; i++) if (ref.sure[i] && ref.ids[i] >= 0) { const t = ref.ids[i], q = dotAt(px, i); c[t] ||= q; assert.ok(gap(q, c[t]) <= 24, `triangle ${t} has several colours: ${q} and ${c[t]}`); }
  const seen = Object.keys(c); assert.equal(seen.length, 6, 'the test should see six triangles'); for (const a of seen) for (const b of seen) if (a < b) assert.ok(gap(c[a], c[b]) > 12, `triangles ${a} and ${b} cannot be told apart: ${c[a]} and ${c[b]}`);
});
test('selected face: picking names the triangle under the pointer and exactly that triangle is marked, in solid, wire and faces, from both sides', async () => {
  const p = await page(); await put(p); const marked = new Set();
  for (const cam of [CAM, BACK]) { const ref = reference(TRIS, cam);
  const at_ = []; for (let i = 0; i < w * h; i += 997) if (ref.sure[i]) at_.push(i); await shot(p, { mode: 'solid' }, cam); const got = await p.js((l) => l.map((i) => { const q = T.R.pick(i % 480 + .5, Math.floor(i / 480) + .5); return q && { object: q.object, face: q.face, bary: q.bary, point: q.point }; }), at_);
  at_.forEach((i, k) => { const t = ref.ids[i], q = got[k], where = `at ${i % w},${Math.floor(i / w)}`; if (t < 0) return assert.equal(q, null, `${where} there is nothing, pick says ${JSON.stringify(q)}`); assert.ok(q, where + ' pick finds nothing'); assert.deepEqual([q.object, q.face], ['wedge', t], where); near(TRIS[t].p.reduce((s, c, j) => plus(s, times(c, q.bary[j])), [0, 0, 0]), q.point, 1e-4, where + ' the corner weights do not give the point'); });
  for (const mode of ['solid', 'wire', 'faces']) {
    const plain = await shot(p, { mode }, cam); for (let t = 0; t < TRIS.length; t++) { const px = await shot(p, { mode, face: { object: 'wedge', face: t } }, cam); let inside = 0, missed = 0, spill = 0; for (let i = 0; i < w * h; i++) if (ref.wide[i]) { const d = gap(dotAt(px, i), dotAt(plain, i)); if (ref.ids[i] === t) { inside++; if (d < 12) missed++; } else if (d > 4) spill++; } assert.equal(spill, 0, `${mode}: marking triangle ${t} changes ${spill} pixels outside it`); if (ref.front[t]) marked.add(t); if (ref.front[t]) assert.ok(inside > 100 && !missed, `${mode}: ${missed} of ${inside} pixels of triangle ${t} are not marked`); }
    for (const face of [-1, 12, 1e9, 1.5, NaN]) assert.ok(plain.equals(await shot(p, { mode, face: { object: 'wedge', face } }, cam)), `${mode}: a face ${face} that does not exist changes the picture`); assert.ok(plain.equals(await shot(p, { mode, face: { object: 'gone', face: 0 } }, cam)), mode + ': a face of an object that is gone changes the picture');
  } }
  assert.equal(marked.size, 12, 'the two cameras together must see all twelve triangles');
});
test('a mesh with a wrong index is refused by the renderer and the picture stays', async () => {
  const p = await page(); await put(p); const was = await shot(p, { mode: 'solid' }), bad = asMesh(TRIS, (i) => 'm' + i); bad.idx[7] = 5000; await assert.rejects(put(p, bad), /In the page: Error: .*\w+ \w+/, 'setScene must refuse an index past the end with a sentence'); assert.ok(was.equals(await shot(p, { mode: 'solid' })), 'the old picture is gone');
});

// ---------- by hand in the workspace
let markOnOpening = null;
test('a person can do all of it in the workspace: import, solid, lines, faces, touch a side, give it a material, undo, export', async (t) => {
  await need('ui.mjs', 'openScene'); const p = await browser().open('/ui'), pause = (ms) => new Promise((f) => setTimeout(f, ms));
  await p.js(async (b64) => { const [U, M] = await Promise.all([import('/scene/ui.mjs'), import('/scene/model.mjs')]); window.t = { M, files: [], give: { name: 'wedge.glb', bytes: Uint8Array.from(atob(b64), (c) => c.charCodeAt(0)) } }; t.ui = U.openScene(document.getElementById('root'), { scene: M.load(M.save(M.emptyScene('Empty'))), save: async () => ({ revision: 1 }), importFile: async () => t.give, exportFile: async (f) => { t.files.push(f); return { name: f.name }; } }); }, Buffer.from(glb()).toString('base64'));
  await p.until('!!document.querySelector(".sc-canvas")'); await pause(500);
  const find = (words) => p.js((words) => { const own = (e) => (e.getAttribute('aria-label') || e.labels?.[0]?.textContent || e.textContent || '').trim(), l = [...document.querySelectorAll('#root :is(button,summary,select,canvas,[role=menuitem],[role=tab])')].filter((e) => { const b = e.getBoundingClientRect(); return b.width && b.height && getComputedStyle(e).visibility !== 'hidden'; }), e = l.find((e) => own(e) === words) || l.find((e) => own(e).startsWith(words)); if (!e) return null; e.scrollIntoView({ block: 'nearest' }); const b = e.getBoundingClientRect(); return [b.x + b.width / 2, b.y + b.height / 2]; }, words);
  const clickAt = async (x, y) => { for (const [type, clickCount] of [['mouseMoved', 0], ['mousePressed', 1], ['mouseReleased', 1]]) await p.cmd('Input.dispatchMouseEvent', { type, x, y, button: clickCount ? 'left' : 'none', clickCount }); await pause(150); }, click = async (words) => { const at = await find(words); assert.ok(at, `there is no control "${words}" to click`); await clickAt(...at); };
  const esc = async () => { for (const type of ['rawKeyDown', 'keyUp']) await p.cmd('Input.dispatchKeyEvent', { type, key: 'Escape', code: 'Escape', windowsVirtualKeyCode: 27 }); await pause(100); }, scene = async () => JSON.parse(await p.js('t.M.save(t.ui.getScene())'));
  const area = await p.js(() => { const b = document.querySelector('.sc-canvas').getBoundingClientRect(); return { x: b.x, y: b.y, width: b.width, height: b.height, scale: 1 }; });
  const picture = async () => { await pause(500); const { data } = await p.cmd('Page.captureScreenshot', { format: 'png', clip: area }); return png8(await p.js(async (d) => { const i = new Image(); i.src = 'data:image/png;base64,' + d; await i.decode(); const c = document.createElement('canvas'); c.width = i.width; c.height = i.height; const x = c.getContext('2d'); x.drawImage(i, 0, 0); const a = x.getImageData(0, 0, c.width, c.height).data; let s = ''; for (let k = 0; k < a.length; k += 32768) s += String.fromCharCode(...a.subarray(k, k + 32768)); return btoa(s); }, data)); }, differ = (a, b) => { let n = 0; for (let i = 0; i < a.length; i += 4) if (gap([a[i], a[i + 1], a[i + 2]], [b[i], b[i + 1], b[i + 2]]) > 20) n++; return n; };
  await click('Import a file'); await p.until('Object.values(t.ui.getScene().objects).some(o=>o.kind==="mesh")'); await esc(); await pause(900); const { buildMeshes, load } = await need('model.mjs', 'buildMeshes', 'load'), start = await scene(); sameTris(builtTris(buildMeshes(load(JSON.stringify(start)), 0)), wanted(), 'imported by hand');
  const show = async (words) => { await click('View'); const r = await p.js((words) => { const s = [...document.querySelectorAll('#root select')].find((s) => [...s.options].some((o) => o.textContent === words)); if (!s) return false; s.value = [...s.options].find((o) => o.textContent === words).value; s.dispatchEvent(new Event('change', { bubbles: true })); return true; }, words); assert.ok(r, `"View" has no choice "${words}"`); await esc(); return picture(); };
  const solid = await picture(), wire = await show('Lines'), faces = await show('Faces'); for (const [n, a, b] of [['Lines and Finished', wire, solid], ['Faces and Finished', faces, solid], ['Lines and Faces', wire, faces]]) assert.ok(differ(a, b) > 2000, `${n} look the same (${differ(a, b)} pixels differ)`); await show('Finished');
  // The wedge is where the finished picture is strongly red, green or blue. Lines leave its faces one pale colour; Faces give each seen triangle its own.
  const strong = (c) => { const k = c.indexOf(Math.max(...c)); return c[k] > 90 && c[k] > 2 * Math.max(...c.filter((_, j) => j !== k)) ? k : -1; }, on = []; for (let i = 0; i < solid.length / 4; i++) if (strong(dotAt(solid, i)) >= 0) on.push(i); assert.ok(on.length > 20000, `the imported wedge covers only ${on.length} pixels`); for (const k of [0, 1, 2]) assert.ok(on.filter((i) => strong(dotAt(solid, i)) === k).length > 1000, `${MATS[k].name} is not seen after the import`);
  const looks = (a) => { const l = []; for (const i of on) { const c = dotAt(a, i), x = l.find((x) => gap(x.c, c) <= 24); if (x) x.n++; else l.push({ c, n: 1 }); } return l.filter((x) => x.n > on.length / 100).sort((a, b) => b.n - a.n); };
  const pale = looks(wire), many = looks(faces); assert.ok(pale[0].n > on.length * .85 && pale[0].n < on.length * .995 && strong(pale[0].c) < 0, `Lines: ${pale[0].n} of ${on.length} pixels of the wedge have the colour ${pale[0].c}; pale faces with thin lines are expected`); assert.ok(many.length >= 6, `Faces: ${many.length} colours on the wedge, six triangles are seen`);
  const centre = [area.x + area.width / 2, area.y + area.height / 2]; await clickAt(...centre); await pause(500); await clickAt(...centre); const closed = await picture(); await click('The side you touched'); const open = await picture();
  // The mark must lie on the touched triangle and nowhere else on the wedge. Counting any changed pixel is not enough: a message that fades away also changes pixels.
  const mid = Math.floor(area.height / 2) * area.width + Math.floor(area.width / 2), its = dotAt(faces, mid), mark = (a) => { let own = 0, lit = 0, stray = 0; for (const i of on) { const d = gap(dotAt(closed, i), dotAt(a, i)) > 8; if (gap(dotAt(faces, i), its) <= 24) { own++; if (d) lit++; } else if (d) stray++; } return { ok: own > 1000 && lit > own * .95 && stray < own * .03, text: `the mark covers ${lit} of ${own} pixels of the touched triangle and ${stray} pixels of others` }; };
  markOnOpening = mark(open); await clickAt(...centre); const again = mark(await picture()); assert.ok(again.ok, 'touched once more with the section open: ' + again.text);
  await p.js(() => { const s = document.querySelector('#root [data-k=facefacts]'); if (s && !s.parentElement.open) s.click(); }); await pause(200); const words = await p.js('document.getElementById("root").innerText'), face = /(\d+) of 12/.exec(words); assert.ok(face, 'nowhere does it say which of the 12 faces is touched');
  const target = builtTris(buildMeshes(load(JSON.stringify(start)), 0))[+face[1]], plane = unit(cross(sub(target.p[1], target.p[0]), sub(target.p[2], target.p[0])));
  assert.equal(target.mat, MATS[strong(dotAt(solid, mid))].name, 'the named face has another material than the place that was clicked'); const told = /Place\s+(-?[\d.]+)\s+(-?[\d.]+)\s+(-?[\d.]+) m/.exec(words); assert.ok(told, 'the touched place is not told'); const spot = told.slice(1).map(Number), part = [0, 1, 2].map((k) => dot(plane, cross(sub(target.p[(k + 1) % 3], target.p[k]), sub(spot, target.p[k])))); assert.ok(Math.abs(dot(plane, sub(spot, target.p[0]))) < 2e-3 && part.every((x) => x > -1e-3), `the place ${spot} is not on the named face`);
  await click('Own finish for this side'); await pause(300); const after_ = await scene(), tris = builtTris(buildMeshes(load(JSON.stringify(after_)), 0)); near(sizeOf(tris), [W, H, D], 2e-5, 'size after giving one side a material'); near(volumeOf(tris), VOLUME, 1e-6, 'volume after giving one side a material');
  for (const x of tris) { const same = dot(unit(cross(sub(x.p[1], x.p[0]), sub(x.p[2], x.p[0]))), plane) > .999, old = wanted().find((y) => y.p.every((c) => x.p.some((d) => Math.hypot(...sub(c, d)) < 1e-4))); assert.equal(x.mat !== old.mat, same, `a face with the material ${old.mat} now has ${x.mat}; only the touched side may change`); }
  assert.ok(tris.some((x) => !MATS.some((m) => m.name === x.mat)), 'no side has a finish of its own'); const { exportGLB } = await trips(), sent = readGlb(exportGLB(load(JSON.stringify(after_)), 0).bytes).tris; sameTris(sent, tris, 'exported with a finish of its own on one side');
  await click('Undo'); await pause(200); const back = await scene(); delete back.next; const first = { ...start }; delete first.next; assert.deepEqual(back.objects, first.objects, 'undo does not bring the object back'); assert.deepEqual(back.materials, first.materials, 'undo does not bring the materials back');
  await click('Export'); await p.js(() => [...document.querySelectorAll('.sc-menuitem')].find((e) => e.textContent.startsWith('Model')).click()); await pause(200); await p.js(() => document.querySelector('.sc-dialog .sc-main').click()); await p.until('t.files.length>0'); const out = await p.js(() => { let s = ''; for (const b of t.files.at(-1).bytes) s += String.fromCharCode(b); return btoa(s); }); sameTris(readGlb(Buffer.from(out, 'base64')).tris, wanted(), 'exported by hand'); await esc();
  // What can be read about the dimensions of an imported mesh, looking at its settings and at "Check a mesh"
  await p.js(() => t.ui.select('object', Object.values(t.ui.getScene().objects).find((o) => o.kind === 'mesh').id)); await click('Settings').catch(() => {}); await p.js(() => document.querySelectorAll('#sc-panel details').forEach((d) => { d.open = true; })); const read = () => p.js(() => { const e = document.getElementById('sc-panel'); return e.innerText + '\n' + [...e.querySelectorAll('input')].map((i) => (i.getAttribute('aria-label') || i.labels?.[0]?.textContent || '').trim() + ' = ' + i.value).join('\n'); }); let text = await read(); await p.js(() => document.querySelector('#sc-tab-tools')?.click()); await pause(200); await p.js(() => document.querySelector('[data-k=toolmesh]')?.click()); await pause(300); text += '\n' + await read(); const all = [/(^|[^\d.])0?\.6(00)?(?!\d)|(^|[^\d.])60(\.0+)?\s*cm/m, /(^|[^\d.])0?\.4(00)?(?!\d)|(^|[^\d.])40(\.0+)?\s*cm/m, /(^|[^\d.])0?\.2(00)?(?!\d)|(^|[^\d.])20(\.0+)?\s*cm/m].every((r) => r.test(text));
  t.diagnostic(all ? 'The workspace shows width, height and depth of the imported mesh.' : 'NOT REACHABLE in the workspace: width, height and depth of an imported mesh are shown neither in its settings nor in "Check a mesh". Shown: ' + text.replace(/\s+/g, ' ').slice(0, 2500));
  assert.deepEqual(p.errors, [], 'errors in the page');
});
test('workspace: opening "The side you touched" marks the touched side at once', () => {
  assert.ok(markOnOpening, 'the workspace test did not come as far as touching a side'); assert.ok(markOnOpening.ok, 'after touching a side and opening the section ' + markOnOpening.text);
});

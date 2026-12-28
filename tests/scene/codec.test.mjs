import test from 'node:test';
import assert from 'node:assert/strict';
import zlib from 'node:zlib';
import {crc32, inflate, deflate, encodePNG, decodePNG, zipStore, exportGLB, importGLB} from '../../scene/codec.mjs';
import {lamp, apply, emptyScene, buildMeshes, makeAsset, save, validateScene} from '../../scene/model.mjs';
import {at} from '../../scene/anim.mjs';
import {placeMatrix} from '../../scene/looks.mjs';
import {bounds, volume} from '../../scene/mesh.mjs';

const near = (a, b, by = 1e-5) => a.forEach((x, i) => assert.ok(Math.abs(x - b[i]) <= by, a + ' is not ' + b));
test('transparent, half and opaque swatches come back from a PNG, in 8 and in true 16 bits', () => {
  const px = Uint8Array.from([255, 0, 0, 0, 0, 255, 0, 128, 12, 34, 255, 255]), a = decodePNG(encodePNG(px, 3, 1)); assert.deepEqual([a.w, a.h, a.depth, [...a.data]], [3, 1, 8, [...px]]);
  const deep = Uint16Array.from([1, 257, 40000, 0, 65535, 32768, 32769, 32768, 0, 3, 5, 65535]), file = encodePNG(deep, 3, 1, {depth: 16}), b = decodePNG(file); assert.equal(file[24], 16); assert.ok(b.data instanceof Uint16Array); assert.deepEqual([...b.data], [...deep]);
  const f = decodePNG(encodePNG(Float32Array.from([.5, 1 / 3, 2, .5]), 1, 1, {depth: 16})); assert.deepEqual([...f.data], [32768, 21845, 65535, 32768]);
  const bad = encodePNG(px, 3, 1); bad[50] ^= 1; assert.throws(() => decodePNG(bad)); assert.throws(() => decodePNG(file.subarray(0, 60))); assert.throws(() => encodePNG(px, 4, 1), /does not fit/);
});
test('own zlib agrees with the one of Node, and a bomb stops at its limit', () => {
  let seed = 1; const r = () => (seed = seed * 16807 % 2147483647) / 2147483647;
  for (const n of [0, 1, 300, 90000]) for (const k of [3, 256]) { const d = Buffer.from(Uint8Array.from({length: n}, (_, i) => r() < .5 ? i & 7 : r() * k)); assert.ok(d.equals(zlib.inflateSync(deflate(d)))); for (const level of [0, 1, 9]) assert.ok(d.equals(Buffer.from(inflate(zlib.deflateSync(d, {level}), n)))); }
  assert.throws(() => inflate(zlib.deflateSync(new Uint8Array(1e6)), 1000), /more than it says/);
});
test('ZIP: names that leave the folder are refused', () => { const z = zipStore([{name: 'frame-00001.png', bytes: new Uint8Array(3)}]); assert.equal(z[0], 80); for (const name of ['../a', '/a', 'a\\b', '']) assert.throws(() => zipStore([{name, bytes: z}])); });

const small = () => apply(emptyScene('Box'), [{op: 'add', type: 'asset', id: 'swatch.png', value: makeAsset('image/png', encodePNG(Uint8Array.from([255, 0, 0, 255, 0, 255, 0, 255, 0, 0, 255, 255, 9, 9, 9, 255]), 2, 2))}, {op: 'add', type: 'material', id: 'm1', value: {name: 'Copper', color: [.86, .52, .37], metal: 1, rough: .34, map: 'swatch.png', wrap: 'mirror', filter: 'nearest', double: true}}, {op: 'add', type: 'object', id: 'o1', value: {name: 'Box', kind: 'mesh', mat: 'm1', transform: {t: [1, 2, 3], r: [0, 0, 30], s: [1, 1, 2]}, source: {shape: 'box', w: 2, h: 4, d: 6}}},
  {op: 'keyframe', id: 'o1', path: 'transform.r.2', t: 0, value: 0}, {op: 'keyframe', id: 'o1', path: 'transform.r.2', t: 2, value: 90}]).scene;
test('GLB out and in: size, front sides, material, picture and movement', () => {
  const s = small(), {bytes, notes} = exportGLB(s, 0, {animation: true}), r = importGLB(bytes); assert.deepEqual(notes, []); const o = Object.values(r.scene.objects).find(x => x.name === 'Box'), id = o.id, item = buildMeshes(r.scene, 0).items[0], first = buildMeshes(s, 0).items[0];
  near(bounds(item.mesh).size, [2, 4, 6]); assert.ok(Math.abs(volume(item.mesh) - 48) < 1e-4, 'above zero: front sides stay outside'); assert.deepEqual([...item.mesh.idx], [...first.mesh.idx]); near([...item.mesh.uv], [...first.mesh.uv]); near(o.transform.t, [1, 2, 3]); near(o.transform.s, [1, 1, 2]);
  const m = Object.values(r.scene.materials)[0]; near(m.color, [.86, .52, .37]); assert.deepEqual([m.name, m.metal, m.rough, m.wrap, m.filter, m.double], ['Copper', 1, .34, 'mirror', 'nearest', true]); assert.equal(r.scene.assets[m.map].sha256, s.assets['swatch.png'].sha256);
  assert.deepEqual([0, 1, 2].map(t => Math.round(at(r.scene, t).objects[id].transform.r[2] * 1e4) / 1e4), [0, 45, 90]); assert.equal(save(validateScene(r.scene)), save(r.scene));
});
test('the lamp as GLB: nothing is dropped without a note', () => {
  const s = lamp(), {bytes, notes} = exportGLB(s, 2, {animation: true}); for (const x of [/"Lamp light" intensity/, /"Opal insert" emit/, /"Base" is in the GLB as its finished shape/, /handles/, /Links to artifacts/]) assert.ok(notes.some(n => x.test(n)), String(x));
  const r = importGLB(bytes), a = buildMeshes(s, 1), b = buildMeshes(r.scene, 1), get = (x, n) => x.items.find(i => i.name === n); assert.equal(b.items.length, a.items.length); for (const i of a.items) near([...get(b, i.name).matrix], [...i.matrix], 1e-4); assert.equal(get(b, 'Base').mats.length, 2); assert.equal(b.lights.length, 2);
});

function glb(g, bin = new Uint8Array(0)) { let j = JSON.stringify(g).replace(/[^ -~]/g, (c) => '\\u' + c.charCodeAt(0).toString(16).padStart(4, '0')); while (j.length % 4) j += ' '; const out = Buffer.alloc(20 + j.length + (bin.length ? 8 + bin.length : 0)); out.write('glTF'); out.writeUInt32LE(2, 4); out.writeUInt32LE(out.length, 8); out.writeUInt32LE(j.length, 12); out.write('JSON', 16); out.write(j, 20); if (bin.length) { out.writeUInt32LE(bin.length, 20 + j.length); out.write('BIN\0', 24 + j.length); Buffer.from(bin).copy(out, 28 + j.length); } return new Uint8Array(out); }
const triangle = (f = () => {}, places = [0, 0, 0, 1, 0, 0, 0, 1, 0]) => { const bin = new Uint8Array(48); new Float32Array(bin.buffer, 0, 9).set(places); new Uint32Array(bin.buffer, 36, 3).set([0, 1, 2]); const g = {asset: {version: '2.0'}, scene: 0, scenes: [{nodes: [0]}], nodes: [{mesh: 0}], meshes: [{primitives: [{attributes: {POSITION: 0}, indices: 1}]}], accessors: [{bufferView: 0, componentType: 5126, count: 3, type: 'VEC3'}, {bufferView: 1, componentType: 5125, count: 3, type: 'SCALAR'}], bufferViews: [{buffer: 0, byteLength: 36}, {buffer: 0, byteOffset: 36, byteLength: 12}], buffers: [{byteLength: 48}]}; f(g, bin); return glb(g, bin); };
test('hostile GLB files are refused, others say what was left out', () => {
  assert.equal(buildMeshes(importGLB(triangle()).scene).items.length, 1);
  const no = (f, why, p) => assert.throws(() => importGLB(triangle(f, p)), why);
  no(g => { g.bufferViews[0].byteOffset = 4e9; }, /outside/); no(g => { g.accessors[0].byteOffset = 24; }, /outside/); no(g => { g.accessors[0].byteOffset = -4; }, /not a usable/); no(g => { g.accessors[0].count = 1e9; }, /too many/); no(g => { g.accessors[1].count = 4; }, /outside/); no((g, b) => { b[36] = 9; }, /does not exist/);
  no(g => { g.buffers[0].uri = 'https://example.com/a.bin'; }, /outside itself/); no(g => { g.images = [{uri: 'file:///etc/passwd'}]; g.textures = [{source: 0}]; g.materials = [{pbrMetallicRoughness: {baseColorTexture: {index: 0}}}]; g.meshes[0].primitives[0].material = 0; }, /outside the file/);
  no(() => {}, /not a usable number/, [NaN, 0, 0, 1, 0, 0, 0, 1, 0]); no(() => {}, /not a usable number/, [Infinity, 0, 0, 1, 0, 0, 0, 1, 0]); no(g => { g.nodes[0].children = [0]; }, /inside itself/); no(g => { g.nodes[0].translation = [0, 1e99, 0]; }, /not usable/); no(g => { g.nodes = Array(5000).fill({}); }, /too many nodes/); no(g => { g.extensionsRequired = ['KHR_draco_mesh_compression']; }, /not supported/); no(g => { g.accessors[0].componentType = '__proto__'; }, /wrong kind/); no(g => { g.nodes[0].mesh = 7; }, /does not exist/);
  const cut = triangle(); assert.throws(() => importGLB(cut.subarray(0, 60)), /length/); assert.throws(() => importGLB(new Uint8Array(30)), /not a GLB/); const long = triangle(); long[12] = 255; long[13] = 255; assert.throws(() => importGLB(long));
  const {notes} = importGLB(triangle(g => { g.materials = [{normalTexture: {index: 0}}]; g.nodes[0].skin = 0; g.skins = [{}]; })); for (const x of [/normal picture/, /bones/, /without normals/]) assert.ok(notes.some(n => x.test(n)), String(x));
});

// ---- Defects found in the review of 27 December ----
const moving = (path, mode, T, V, more = () => {}) => { const n = V[0].length, bin = new Uint8Array(48 + T.length * 4 + V.length * n * 4), base = Buffer.from(triangle()), size = base.readUInt32LE(12), g = JSON.parse(base.subarray(20, 20 + size)); bin.set(base.subarray(28 + size, 28 + size + 48)); new Float32Array(bin.buffer, 48, T.length).set(T); new Float32Array(bin.buffer, 48 + T.length * 4).set(V.flat());
  const k = g.bufferViews.length, a = g.accessors.length; g.buffers[0].byteLength = bin.length; g.bufferViews.push({buffer: 0, byteOffset: 48, byteLength: T.length * 4}, {buffer: 0, byteOffset: 48 + T.length * 4, byteLength: V.length * n * 4}); g.accessors.push({bufferView: k, componentType: 5126, count: T.length, type: 'SCALAR', min: [T[0]], max: [T.at(-1)]}, {bufferView: k + 1, componentType: 5126, count: V.length, type: n === 4 ? 'VEC4' : 'VEC3'}); g.animations = [{channels: [{sampler: 0, target: {node: 0, path}}], samplers: [{interpolation: mode, input: a, output: a + 1}]}]; more(g); return importGLB(glb(g, bin)); };
const place = (r, t) => { const s = at(r.scene, t), k = r.scene.anim.tracks[0].id; return s.objects[k].transform; };
test('smooth curves of a GLB, and a turn about a slanted axis, are read as they are', () => {
  const z = [0, 0, 0], q = [0, 0, 0, 0], h = Math.SQRT1_2, hermite = (u) => 3 * u * u - 2 * u ** 3; for (const [path, to, key] of [['translation', [1, 0, 0], 't'], ['scale', [2, 2, 2], 's']]) { const from = path === 'scale' ? [1, 1, 1] : z, r = moving(path, 'CUBICSPLINE', [0, 1], [z, from, z, z, to, z]); for (const u of [0, .25, .5, .8, 1]) near(place(r, u)[key], from.map((x, i) => x + (to[i] - x) * hermite(u)), 2e-3); }
  const turn = moving('rotation', 'CUBICSPLINE', [0, 1], [q, [0, 0, 0, 1], q, q, [0, h, 0, h], q]); for (const u of [.25, .5, .75]) { const y = h * hermite(u), w = 1 + (h - 1) * hermite(u); near(place(turn, u).r, [0, 2 * Math.atan2(y, w) * 180 / Math.PI, 0], .1); }
  const a = Math.PI / 3, k = Math.sin(a) / Math.sqrt(3), slant = moving('rotation', 'LINEAR', [0, 1], [[0, 0, 0, 1], [k, k, k, Math.cos(a)]]), m = buildMeshes(slant.scene, .5).items[0].matrix; assert.ok(Math.abs(m[0] + m[5] + m[10] - 2) < 1e-3, 'half way it has turned 60 degrees');
});
test('a long GLB movement stays inside the number of keys a scene can hold', () => {
  const n = 1200, T = Array.from({length: n}, (_, i) => i / 30), h = Math.SQRT1_2, r = moving('translation', 'CUBICSPLINE', T, T.flatMap((t) => [[0, 0, 0], [t / 100, 0, 0], [0, 0, 0]])); assert.ok(r.scene.anim.tracks[0].keys.length <= 2000); near(place(r, 20).t, [.2, 0, 0], 1e-3);
});
const eased = (times, fps = 30) => apply({...emptyScene('A'), anim: {length: times.at(-1), fps, tracks: []}}, [{op: 'add', type: 'object', id: 'o1', value: {name: 'Box', kind: 'mesh', source: {shape: 'box'}}}, ...times.map((t, i) => ({op: 'keyframe', id: 'o1', path: 'transform.t.0', t, value: i / (times.length - 1), ease: 'ease-in-out'}))]).scene;
test('an eased movement can be read back from its GLB, whatever its times and its length', () => {
  for (let a = 0; a < 40; a++) for (const d of [.5, .7, 1.3, 3.7]) { const t0 = +(a * .1).toFixed(3), l = [t0, +(t0 + d * .4).toFixed(2), +(t0 + d).toFixed(3)], s = eased(l), r = importGLB(exportGLB(s, 0, {animation: true}).bytes), k = r.scene.anim.tracks[0].keys; for (const t of l) assert.ok(k.some((x) => Math.abs(x.t - t) < 1e-5), 'the key at ' + t + ' is kept'); }
  for (const [end, fps] of [[70, 30], [40, 60], [600, 30]]) { const s = eased([0, end], fps), {bytes, notes} = exportGLB(s, 0, {animation: true}), r = importGLB(bytes); assert.ok(notes.some((n) => /coarser/.test(n))); near(at(r.scene, end / 4).objects[r.scene.anim.tracks[0].id].transform.t, at(s, end / 4).objects.o1.transform.t, 2e-3); }
});
test('one picture used many times is checked once, and names are never cut through a sign', () => {
  const png = encodePNG(new Uint8Array(1500 * 1500 * 4), 1500, 1500), bin = new Uint8Array(48 + Math.ceil(png.length / 4) * 4), base = Buffer.from(triangle()), size = base.readUInt32LE(12), g = JSON.parse(base.subarray(20, 20 + size)); bin.set(base.subarray(28 + size, 28 + size + 48)); bin.set(png, 48);
  const v = g.bufferViews.push({buffer: 0, byteOffset: 48, byteLength: png.length}) - 1; g.buffers[0].byteLength = bin.length; g.images = Array.from({length: 150}, () => ({bufferView: v, mimeType: 'image/png'})); g.textures = g.images.map((_, i) => ({source: i})); g.materials = g.images.map((_, i) => ({pbrMetallicRoughness: {baseColorTexture: {index: i}}})); g.meshes[0].primitives = g.materials.map((_, i) => ({...g.meshes[0].primitives[0], material: i})); g.nodes[0].name = 'a'.repeat(79) + '\u{1f600}b'; g.scenes[0].name = g.nodes[0].name;
  const t = performance.now(), r = importGLB(glb(g, bin)); assert.ok(performance.now() - t < 4000, 'it took ' + Math.round(performance.now() - t) + ' ms'); assert.ok(Object.values(r.scene.objects).every((o) => o.name.isWellFormed()) && r.scene.name.isWellFormed()); assert.equal(Object.keys(r.scene.assets).filter((k) => /png|^picture|^image/.test(k)).length <= 1, true);
  g.materials = Array.from({length: 5000}, () => ({})); assert.throws(() => importGLB(glb(g, bin)), /materials; the limit is/);
});
test('a brushed or glowing-through material is named in the notes', () => { const s = apply(small(), [{op: 'set', id: 'm1', path: 'brush', value: .5}, {op: 'set', id: 'm1', path: 'through', value: .4}]).scene, {notes} = exportGLB(s, 0); assert.ok(notes.includes('"Copper" is brushed here; the GLB shows it evenly polished.')); assert.ok(notes.some((n) => /lets light through/.test(n))); });
test('a placed picture comes back from a GLB where it was, and the file says it as other programs read it', () => {
  const look = (g, m, u, v) => { const tr = g.materials[0].pbrMetallicRoughness.baseColorTexture.extensions.KHR_texture_transform, c = Math.cos(tr.rotation), s = Math.sin(tr.rotation), x = u * tr.scale[0], y = (1 - v) * tr.scale[1]; return [tr.offset[0] + c * x + s * y, 1 - (tr.offset[1] - s * x + c * y)]; };
  for (const place of [{x: .25, y: 0, sx: 1, sy: 1, turn: 0}, {x: 0, y: 0, sx: .5, sy: 2, turn: 0}, {x: -.3, y: .7, sx: .4, sy: 1.5, turn: 30}, {x: 0, y: 0, sx: -1, sy: 1, turn: 200}]) {
    const s = apply(small(), {op: 'set', id: 'm1', path: 'place', value: place}).scene, {bytes, notes} = exportGLB(s, 0), b = Buffer.from(bytes), g = JSON.parse(b.subarray(20, 20 + b.readUInt32LE(12))), M = placeMatrix(place); assert.ok(!notes.some((n) => /picture|placed/.test(n)), notes.join()); assert.ok(g.extensionsUsed.includes('KHR_texture_transform'));
    for (const [u, v] of [[0, 0], [1, 0], [.3, .8]]) near(look(g, M, u, v), [M[0] * u + M[2] * v + M[4], M[1] * u + M[3] * v + M[5]], 1e-9); const back = Object.values(importGLB(bytes).scene.materials)[0]; for (const k of Object.keys(place)) near([back.place[k]], [place[k]], 1e-5);
  }
  const g = JSON.parse(Buffer.from(exportGLB(small(), 0).bytes).subarray(20).toString('latin1').split('\0')[0].replace(/\}BIN.*$|\}[^}]*$/s, '}')); assert.equal(JSON.stringify(g).includes('KHR_texture_transform'), false);
});
test('parts on the same corners stay one shape, unused corners are left out', () => {
  const places = [0, 0, 0, 1, 0, 0, 0, 1, 0], file = triangle((g) => { g.materials = [{name: 'A'}, {name: 'B'}]; const p = g.meshes[0].primitives[0]; g.meshes[0].primitives = [{...p, material: 0}, {...p, material: 1}]; }, places), r = importGLB(file), it = buildMeshes(r.scene).items[0]; assert.equal(it.mesh.pos.length, 9); assert.equal(it.mesh.idx.length, 6); assert.deepEqual(it.mesh.groups.map((q) => q.count), [3, 3]);
});
test('entries that name the same picture or the same points share them, and a file has a limit for all', () => {
  const png = encodePNG(Uint8Array.from([255, 0, 0, 255]), 1, 1), wide = deflateGrey(8192), pictures = (n, bytes, apart = 0) => { const bin = new Uint8Array(bytes.length + n * 4 + 3 & ~3); bin.set(bytes); const all = Array.from({length: n}, (_, i) => i); return glb({asset: {version: '2.0'}, buffers: [{byteLength: bin.length}], bufferViews: all.map(i => ({buffer: 0, byteOffset: 0, byteLength: bytes.length + (apart ? i : 0)})), images: all.map(i => ({bufferView: i, mimeType: 'image/png'})), textures: all.map(i => ({source: i})), materials: all.map(i => ({pbrMetallicRoughness: {baseColorTexture: {index: i}}}))}, bin); };
  const start = performance.now(); assert.equal(Object.keys(importGLB(pictures(200, wide)).scene.assets).length, 1); assert.ok(performance.now() - start < 15000, 'one picture is read once');
  assert.throws(() => importGLB(pictures(6, wide, 1)), /too large together/); assert.throws(() => importGLB(pictures(501, png)), /more than 500 materials/);
  const points = (count, n, apart) => { const bin = new Uint8Array(count * 12), all = Array.from({length: n}, (_, i) => i); return glb({asset: {version: '2.0'}, buffers: [{byteLength: bin.length}], bufferViews: [{buffer: 0, byteLength: bin.length}], accessors: all.map(() => ({bufferView: 0, componentType: 5126, count, type: 'VEC3'})), meshes: [{primitives: all.map(i => ({mode: 0, attributes: {POSITION: apart ? i : 0}}))}], nodes: [{mesh: 0}]}, bin); };
  const r = importGLB(points(1000, 40)); assert.equal(Object.keys(r.scene.assets).length, 1); assert.equal(Object.values(r.scene.objects).filter(o => o.kind === 'points').length, 40);
  assert.throws(() => importGLB(points(300000, 7, true)), /too many points/);
});
// A grey picture of one bit a pixel: few bytes, many pixels
function deflateGrey(side) { const row = side / 8 + 1, chunk = (type, data) => { const b = Buffer.alloc(12 + data.length); b.writeUInt32BE(data.length); b.write(type, 4); Buffer.from(data).copy(b, 8); b.writeUInt32BE(crc32(b.subarray(4, 8 + data.length)), 8 + data.length); return b; }, head = Buffer.alloc(13); head.writeUInt32BE(side); head.writeUInt32BE(side, 4); head[8] = 1; return new Uint8Array(Buffer.concat([Buffer.from([137, 80, 78, 71, 13, 10, 26, 10]), chunk('IHDR', head), chunk('IDAT', zlib.deflateSync(Buffer.alloc(row * side))), chunk('IEND', Buffer.alloc(0))])); }
test('a long name is cut between two characters', () => {
  const r = importGLB(triangle(g => { g.nodes[0].name = 'x'.repeat(79) + '\u{1f4a1}'; g.meshes[0].name = 'Half \ud83d'; })); for (const o of Object.values(r.scene.objects)) assert.ok(o.name.isWellFormed(), JSON.stringify(o.name)); assert.ok(Object.values(r.scene.objects).some(o => o.name === 'x'.repeat(79)));
});
test('a file with more than a scene can keep is refused with the reason', () => {
  const side = 1024, n = side * side, used = n - 1, bin = new Uint8Array(n * 12 + used * 4); new Uint32Array(bin.buffer, n * 12, used).set(Uint32Array.from({length: used}, (_, i) => i));   // every corner is used: those that no triangle uses are left out and take no room
  assert.throws(() => importGLB(glb({asset: {version: '2.0'}, buffers: [{byteLength: bin.length}], bufferViews: [{buffer: 0, byteLength: n * 12}, {buffer: 0, byteOffset: n * 12, byteLength: used * 4}], accessors: [{bufferView: 0, componentType: 5126, count: n, type: 'VEC3'}, {bufferView: 1, componentType: 5125, count: used, type: 'SCALAR'}], meshes: [{primitives: [{attributes: {POSITION: 0, NORMAL: 0}, indices: 1}]}], nodes: [{mesh: 0}]}, bin)), /larger than 32 MB/);
  const some = 300, b = new Uint8Array(some * 36); for (let i = 0; i < some; i++) new Float32Array(b.buffer, i * 36, 9).set([0, 0, 0, 1 + i, 0, 0, 0, 1, 0]); const all = Array.from({length: some}, (_, i) => i);
  assert.throws(() => importGLB(glb({asset: {version: '2.0'}, buffers: [{byteLength: b.length}], bufferViews: [{buffer: 0, byteLength: b.length}], accessors: all.map(i => ({bufferView: 0, byteOffset: i * 36, componentType: 5126, count: 3, type: 'VEC3'})), meshes: all.map(i => ({primitives: [{attributes: {POSITION: i}}]})), nodes: all.map(i => ({mesh: i}))}, b)), /up to 256 stored files/);
});

// Clouds of points from XYZ and PLY files, with colours or without: count and extent are exact and broken lines are left out and reported.
// Points can be made larger, clipped, chosen and thinned out.
// Expected values come from the fixture formulas and from projection by hand in this file, never from the engine.
// Run: node --test tests/scene/accept/14.test.mjs   (CHROME=path for another Chrome). Never skips: what is missing fails.
import test, { after } from 'node:test';
import assert from 'node:assert/strict';
import { createServer } from 'node:http';
import { spawn } from 'node:child_process';
import { mkdtemp, readFile, rm } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { extname, join, resolve } from 'node:path';

const top = resolve(import.meta.dirname, '../../..'), wait = (ms) => new Promise((f) => setTimeout(f, ms));
async function need(file, ...names) {
  let m; try { m = await import(`../../../scene/${file}`); } catch (e) { assert.fail(`scene/${file} is needed here and cannot be loaded: ${e.message}`); }
  for (const n of names) assert.ok(n in m, `scene/${file} does not export ${n}, which this test calls`); return m;
}
const points = () => need('points.mjs', 'parseXYZ', 'parsePLY', 'lod', 'clip', 'pick');
const enc = (s) => new TextEncoder().encode(s), f32 = Math.fround;
const row = (c, i) => [...c.pos.subarray(i * 3, i * 3 + 3)], paint = (c, i) => [...c.col.subarray(i * 3, i * 3 + 3)];

// The fixture: a coloured grid with uneven sides, so a mixed-up axis or colour channel shows. 12 x 9 x 7 = 756 points.
const GRID = [12, 9, 7], TOTAL = 756;
const grid = () => { const out = []; for (let k = 0; k < 7; k++) for (let j = 0; j < 9; j++) for (let i = 0; i < 12; i++) out.push({ p: [i * .25 - 1, j * .5 + 2, 0 - k * .125], c: [i * 20, j * 30, k * 40] }); return out; };
const BOUNDS = { min: [-1, 2, -.75], max: [1.75, 6, 0] };   // all of these are exact in binary
const xyz = (list, colour = true) => list.map((q) => [...q.p, ...(colour ? q.c : [])].join(' ')).join('\n') + '\n';
const ply = (format, count, props, nl = '\n', before = '', behind = '') => ['ply', `format ${format} 1.0`, 'comment fixture', ...(before ? [before] : []), `element vertex ${count}`, ...props.map((p) => 'property ' + p), ...(behind ? [behind] : []), 'end_header', ''].join(nl);
const RGB = ['uchar red', 'uchar green', 'uchar blue'], AT = ['float x', 'float y', 'float z'];
function binary(list) { const h = enc(ply('binary_little_endian', list.length, [...AT, ...RGB])), b = new Uint8Array(h.length + list.length * 15), d = new DataView(b.buffer); b.set(h); list.forEach((q, i) => { const o = h.length + i * 15; q.p.forEach((x, k) => d.setFloat32(o + k * 4, x, true)); b.set(q.c, o + 12); }); return { bytes: b, head: h.length }; }
function same(c, list, colour = true) {
  assert.equal(c.count, list.length, 'count'); assert.equal(c.pos.length, list.length * 3, 'numbers stored');
  list.forEach((q, i) => { assert.deepEqual(row(c, i), q.p.map(f32), `place of point ${i}`); if (colour) assert.deepEqual(paint(c, i), q.c, `colour of point ${i}`); });
  if (!colour) assert.equal(c.col, null, 'a file without colour gets no invented colour');
}
const box = (c, b = BOUNDS) => { assert.deepEqual([...c.bounds.min], b.min, 'least corner'); assert.deepEqual([...c.bounds.max], b.max, 'greatest corner'); };

// ---- Import, bounds and counts
test('14 import: XYZ with colour and without, exact count, places, colours and bounds', async () => {
  const P = await points(), g = grid(); assert.equal(g.length, TOTAL);
  let c = P.parseXYZ(xyz(g)); same(c, g); box(c); assert.equal(c.refused, 0); assert.equal(c.errors.length, 0);
  c = P.parseXYZ(xyz(g, false)); same(c, g, false); box(c);
  c = P.parseXYZ('# scan\r\n\r\n1\t2\t3\r\n  -4.5e-1, 0.25 , +7  \r\n'); assert.equal(c.count, 2); assert.deepEqual(row(c, 1), [f32(-.45), .25, 7]); assert.equal(c.refused, 0, 'remarks, blank rows and Windows line ends are not mistakes');
});
test('14 import: PLY as text and as little-endian bytes gives the same cloud', async () => {
  const P = await points(), g = grid(), t = enc(ply('ascii', TOTAL, [...AT, ...RGB]) + xyz(g));
  for (const b of [t, binary(g).bytes]) { const c = P.parsePLY(b); same(c, g); box(c); assert.equal(c.refused, 0); }
  const plain = P.parsePLY(enc(ply('ascii', TOTAL, AT) + xyz(g, false))); same(plain, g, false); box(plain);
});
test('14 import: PLY from other programs: order of values, extra values, doubles, faces before the points, Windows line ends', async () => {
  const P = await points();
  let c = P.parsePLY(enc(ply('ascii', 2, ['uchar blue', 'float nx', 'double z', 'uchar red', 'double x', 'double y', 'uchar green'], '\r\n', 'element face 1\r\nproperty list uchar int vertex_indices') + '3 0 1 0\r\n30 .5 3 10 1 2 20\r\n60 .5 6 40 4 5 50\r\n'));
  same(c, [{ p: [1, 2, 3], c: [10, 20, 30] }, { p: [4, 5, 6], c: [40, 50, 60] }]);
  const h = enc(ply('binary_little_endian', 1, ['double x', 'double y', 'double z', 'float quality', ...RGB], '\n', 'element face 1\nproperty list uchar int vertex_indices')), b = new Uint8Array(h.length + 13 + 31), d = new DataView(b.buffer); b.set(h); b[h.length] = 3; [1.5, -2.25, 8].forEach((x, k) => d.setFloat64(h.length + 13 + k * 8, x, true)); b.set([7, 8, 9], h.length + 13 + 28);
  same(P.parsePLY(b), [{ p: [1.5, -2.25, 8], c: [7, 8, 9] }]);
  const wide = new Uint8Array(b.length + 5); wide.set(b, 5); same(P.parsePLY(wide.subarray(5)), [{ p: [1.5, -2.25, 8], c: [7, 8, 9] }]);   // bytes that do not start at 0 of their buffer
});

// In the grid the extremes stand in the first and last rows. Here they stand in the middle, so bounds taken from the ends, or from sorted rows, are wrong.
const mixed = () => { const g = grid(); return g.map((_, i) => g[(i * 325 + 200) % TOTAL]); };
test('14 bounds come from every row, wherever the extremes stand', async () => {
  const P = await points(), m = mixed(); assert.equal(new Set(m.map((q) => q.p.join())).size, TOTAL, 'the fixture has every point once');
  for (let k = 0; k < 3; k++) for (const edge of [BOUNDS.min[k], BOUNDS.max[k]]) for (const q of [m[0], m.at(-1)]) assert.notEqual(q.p[k], edge, 'the fixture must not begin or end at an extreme');
  for (const c of [P.parseXYZ(xyz(m)), P.parsePLY(enc(ply('ascii', TOTAL, [...AT, ...RGB]) + xyz(m))), P.parsePLY(binary(m).bytes)]) { same(c, m); box(c); for (const l of [1, 4, 9]) box(P.lod(c, l)); }
  box(P.parseXYZ(xyz(m, false).trimEnd())); const c = P.parsePLY(enc(ply('ascii', 1, ['float32 x', 'float32 y', 'float32 z', 'uint8 red', 'uint8 green', 'uint8 blue']) + '1 2 3 4 5 6\n')); same(c, [{ p: [1, 2, 3], c: [4, 5, 6] }]);
});

// ---- Malformed input
test('14 malformed XYZ rows are left out, counted and named by row, and do not touch the good ones', async () => {
  const P = await points(), bad = ['1 2', '1 2 3 4', 'x 2 3', 'NaN 0 0', '0 Infinity 0', '1e999 0 0', '1e39 0 0', '0 -1e300 0', '0x10 0 0', '1 2 3 256 0 0', '1 2 3 -1 0 0', '1 2 3 red 0 0', '1 2 3 4 5 6 7', '1,,3', '<script>alert(1)</script>', '\u0000\u0001 1 2', '9'.repeat(5000)];
  for (const b of bad) {
    const c = P.parseXYZ(`0 0 0 1 2 3\n${b}\n1 1 1 4 5 6\n`); assert.equal(c.count, 2, `"${b.slice(0, 30)}" was taken as a point`); assert.equal(c.refused, 1, `"${b.slice(0, 30)}" is not counted`);
    assert.equal(c.errors[0].row, 2, 'row of ' + b.slice(0, 30)); assert.ok(typeof c.errors[0].why === 'string' && c.errors[0].why.length > 5, 'a reason in words'); assert.ok(!/undefined|\[object/.test(c.errors[0].why));
    assert.deepEqual([...c.bounds.min, ...c.bounds.max], [0, 0, 0, 1, 1, 1], 'a refused row must not widen the bounds'); assert.deepEqual([...c.col], [1, 2, 3, 4, 5, 6]);
  }
  const many = P.parseXYZ('0 0 0\n' + 'bad row\n'.repeat(5000)); assert.equal(many.count, 1); assert.equal(many.refused, 5000, 'every refused row counts'); assert.ok(many.errors.length > 0 && many.errors.length <= 1000, `the list of reasons is bounded, it has ${many.errors.length}`);
  // Bad rows at the start, the end and between, together: each is named, and the good ones keep their order
  const c = P.parseXYZ('bad\n1 1 1\n2 2\n2 2 2\n\n3 3 3\n1e39 0 0'); assert.equal(c.count, 3); assert.deepEqual([...c.pos], [1, 1, 1, 2, 2, 2, 3, 3, 3]); assert.equal(c.refused, 3); assert.deepEqual(c.errors.map((e) => e.row), [1, 3, 7]);
});
test('14 malformed PLY rows and cut-off files are reported; nothing is invented', async () => {
  const P = await points(), head = ply('ascii', 5, [...AT, ...RGB]);
  let c = P.parsePLY(enc(head + '0 0 0 1 2 3\n1 oops 1 1 2 3\n2 2 2 1 2\n3 3 3 1 2 999\n4 4 4 7 8 9\n')); assert.equal(c.count, 2); assert.equal(c.refused, 3); assert.deepEqual(c.errors.map((e) => e.row), [2, 3, 4]); same(c, [{ p: [0, 0, 0], c: [1, 2, 3] }, { p: [4, 4, 4], c: [7, 8, 9] }]);
  c = P.parsePLY(enc(head + '0 0 0 1 2 3\n1 1 1 1 2 3\n')); assert.equal(c.count, 2); assert.equal(c.refused, 3, 'the three rows that are missing');
  const g = grid(), { bytes, head: h } = binary(g); new DataView(bytes.buffer).setFloat32(h + 15 * 3 + 4, NaN, true); new DataView(bytes.buffer).setFloat32(h + 15 * 5, Infinity, true);
  c = P.parsePLY(bytes.slice(0, h + 15 * 10 + 7)); assert.equal(c.count, 8, 'ten whole rows, two of them not numbers'); assert.equal(c.refused, TOTAL - 8); same(c, g.slice(0, 10).filter((_, i) => i !== 3 && i !== 5)); assert.ok([...c.pos].every(Number.isFinite));
  // 1e39 is a good double but endless in the 32 bits a stored place has
  const w = enc(ply('binary_little_endian', 2, ['double x', 'double y', 'double z'])), wide = new Uint8Array(w.length + 48), d = new DataView(wide.buffer); wide.set(w); [1e39, 0, 0, 1, 2, 3].forEach((x, k) => d.setFloat64(w.length + k * 8, x, true)); c = P.parsePLY(wide); assert.equal(c.count, 1); assert.equal(c.refused, 1); assert.deepEqual([...c.pos], [1, 2, 3]);
});
test('14 files that cannot be used are refused with a sentence, quickly', async () => {
  const P = await points(), ok = [...AT, ...RGB], bad = {
    'empty XYZ': () => P.parseXYZ(''), 'only remarks': () => P.parseXYZ('# a\n# b\n'), 'no good row': () => P.parseXYZ('hello\nthere you\n'), 'not text': () => P.parseXYZ(null),
    'empty PLY': () => P.parsePLY(new Uint8Array()), 'not PLY': () => P.parsePLY(enc('solid cube\n')), 'only a start': () => P.parsePLY(enc('ply\nformat ascii 1.0\nelement vertex 3\n')), 'no points': () => P.parsePLY(enc(ply('ascii', 0, ok))),
    'no z': () => P.parsePLY(enc(ply('ascii', 1, ['float x', 'float y']) + '1 2\n')), 'unknown type': () => P.parsePLY(enc(ply('ascii', 1, ['quad x', 'float y', 'float z']) + '1 2 3\n')), 'type from the prototype': () => P.parsePLY(enc(ply('ascii', 1, ['constructor x', 'float y', 'float z']) + '1 2 3\n')),
    'big-endian': () => P.parsePLY(enc(ply('binary_big_endian', 1, AT) + '\0'.repeat(12))), 'negative count': () => P.parsePLY(enc(ply('ascii', -1, ok))), 'a count that is a lie': () => P.parsePLY(enc(ply('binary_little_endian', 4000000000, ok))), 'only header, no rows': () => P.parsePLY(enc(ply('ascii', 5, ok))),
  };
  for (const [name, f] of Object.entries(bad)) { const t = Date.now(); assert.throws(f, (e) => { assert.ok(e instanceof Error && !(e instanceof TypeError) && !(e instanceof RangeError), `${name}: an accident, not a refusal: ${e?.stack}`); assert.match(e.message, /^[A-Z].{10,}/s, name); return true; }, `${name} was accepted`); assert.ok(Date.now() - t < 5000, `${name} took ${Date.now() - t} ms`); }
});
test('14 the import is bounded: 2,000,000 points are read, one more is refused', async () => {
  const P = await points(), c = P.parseXYZ('1 2 3\n'.repeat(2000000)); assert.equal(c.count, 2000000); assert.deepEqual([...c.bounds.min, ...c.bounds.max], [1, 2, 3, 1, 2, 3]);
  assert.throws(() => P.parseXYZ('1 2 3\n'.repeat(2000001)), /2.?000.?000/); assert.throws(() => P.parsePLY(enc(ply('ascii', 2000001, AT) + '1 2 3\n')), /2.?000.?000/);
});

// ---- Level of detail, clipping, selection
test('14 level of detail: fewer real points each level, same bounds, repeatable, the cloud itself unchanged', async () => {
  const P = await points(), list = Array.from({ length: 20000 }, (_, i) => ({ p: [i % 100, Math.floor(i / 100) % 20, Math.floor(i / 2000)], c: [i % 100, Math.floor(i / 100) % 20, Math.floor(i / 2000)] })), c = P.parseXYZ(xyz(list)), was = c.pos.slice();
  assert.equal(P.lod(c, 0).count, 20000); let last = 20000;
  for (let l = 1; l <= 10; l++) {
    const q = P.lod(c, l); assert.ok(q.count < last && q.count > 0, `level ${l} has ${q.count} points after ${last}`); last = q.count; box(q, { min: [0, 0, 0], max: [99, 19, 9] });
    const seen = new Set(); for (let i = 0; i < q.count; i++) { const p = row(q, i); assert.deepEqual(paint(q, i), p, 'each point keeps its own colour'); assert.ok(p.every(Number.isInteger)); seen.add(p.join()); } assert.equal(seen.size, q.count, 'no point twice');
    assert.deepEqual(P.lod(c, l).pos, q.pos, 'the same points each time, or the picture flickers');
    if (l === 3) for (const [axis, wide] of [[0, 100], [1, 20], [2, 10]]) for (let k = 0; k < 10; k++) { let n = 0; for (let i = 0; i < q.count; i++) if (Math.floor(q.pos[i * 3 + axis] * 10 / wide) === k) n++; assert.ok(n > q.count / 10 * .7 && n < q.count / 10 * 1.3, `tenth ${k} along ${'xyz'[axis]} has ${n} of ${q.count}: the thinning is uneven`); }
  }
  assert.deepEqual(c.pos, was); assert.equal(P.lod(P.parseXYZ(xyz(list, false)), 2).col, null, 'no colour is invented'); for (const l of [-3, NaN, 1e9, undefined]) assert.ok(P.lod(c, l).count > 0, 'level ' + l); assert.equal(P.lod(P.parseXYZ('1 2 3'), 9).count, 1, 'a single point never disappears');
});
test('14 clipping: exactly the points inside, with their colours, new bounds and count', async () => {
  const P = await points(), g = grid(), c = P.parseXYZ(xyz(g)), b = { min: [-.5, 3, -.5], max: [1, 5, -.125] }, inside = g.filter((q) => q.p.every((x, k) => x >= b.min[k] && x <= b.max[k])); assert.equal(inside.length, 7 * 5 * 4);
  const r = P.clip(c, { box: b }); same(r, inside); box(r, b); assert.equal(c.count, TOTAL, 'the cloud itself is unchanged');
  const half = P.clip(c, { plane: { n: [0, 1, 0], d: 4 } }), above = g.filter((q) => q.p[1] >= 4); same(half, above);
  // The same rules in a cloud without order and without colour, a plane across all axes, and box and plane together. Expected: counted by hand here.
  const m = mixed(), u = P.parseXYZ(xyz(m, false)), n = [1, -.5, 2], side = (q) => q.p[0] * n[0] + q.p[1] * n[1] + q.p[2] * n[2] >= -2; assert.ok(m.filter(side).length > 100 && m.filter(side).length < 650, 'the plane goes through the cloud');
  same(P.clip(u, { plane: { n, d: -2 } }), m.filter(side), false); same(P.clip(P.parseXYZ(xyz(m)), { box: b, plane: { n, d: -2 } }), m.filter((q) => side(q) && q.p.every((x, k) => x >= b.min[k] && x <= b.max[k])));
  const none = P.clip(c, { box: { min: [50, 50, 50], max: [60, 60, 60] } }); assert.equal(none.count, 0); assert.ok([...none.bounds.min, ...none.bounds.max].every(Number.isFinite), 'empty bounds are finite'); assert.equal(P.lod(none, 2).count, 0); assert.equal(P.pick(none, [0, 0, 9], [0, 0, -1]), null);
});
test('14 selection: the nearest point on the ray, by its own number, or nothing', async () => {
  const P = await points(), g = grid(), c = P.parseXYZ(xyz(g));
  for (const i of [0, 5, 100, 107]) { const [x, y] = g[i].p, h = P.pick(c, [x + .01, y - .01, 10], [0, 0, -5], { radius: .05 }); assert.ok(h, 'point ' + i); assert.equal(h.index, i, 'the front layer, not one behind it'); assert.deepEqual([...h.point], g[i].p.map(f32)); }
  assert.equal(P.pick(c, [.125, 2.25, 10], [0, 0, -1], { radius: .05 }), null, 'between the points'); assert.equal(P.pick(c, [-1, 2, 10], [0, 0, 1], { radius: .05 }), null, 'behind the eye'); assert.equal(P.pick(c, [-1, 2, 10], [0, 0, 0]), null, 'no direction');
  const h = P.pick(c, [-1, 2, -10], [0, 0, 1], { radius: .05 }); assert.equal(h.index, 6 * 108, 'from behind the last layer comes first');
  // Slanted rays through a cloud without order. Expected: of all points nearer to the ray than .02, the first one, found here with the cross product.
  const m = mixed(), u = P.parseXYZ(xyz(m)), eye = [3.1, 7.3, 4.7]; let behind = 0; for (let i = 0; i < TOTAL; i += 9) {
    const d = m[i].p.map((x, k) => x - eye[k]), L = Math.hypot(...d), on = m.map((q, j) => { const w = q.p.map((x, k) => x - eye[k]); return { j, t: (w[0] * d[0] + w[1] * d[1] + w[2] * d[2]) / L, off: Math.hypot(w[1] * d[2] - w[2] * d[1], w[2] * d[0] - w[0] * d[2], w[0] * d[1] - w[1] * d[0]) / L }; }).filter((h) => h.t > 0 && h.off <= .02).sort((x, y) => x.t - y.t);
    assert.equal(P.pick(u, eye, d, { radius: .02 })?.index, on[0].j, `ray through point ${i}`); if (on[0].j !== i) behind++; }
  assert.ok(behind < TOTAL / 9, 'the fixture aims at points that can be seen');
});
test('14 in the document: points keep size and level through save, load and undo; wrong values are refused', async () => {
  const P = await points(), M = await need('model.mjs', 'apply', 'save', 'load', 'history', 'buildMeshes', 'emptyScene', 'makeAsset', 'packPoints', 'unpackPoints'), g = grid(), c = P.parseXYZ(xyz(g));
  const back = M.unpackPoints(M.packPoints(c)); assert.deepEqual(back.pos, c.pos); assert.deepEqual([...back.col], [...c.col]);
  const s0 = M.emptyScene(), id = 'o' + s0.next, a = M.makeAsset('model/x-denbox-points', M.packPoints(c)), s1 = M.apply(s0, [{ op: 'add', type: 'asset', id: 'scan', value: a }, { op: 'add', type: 'object', id, value: { name: 'Scan', kind: 'points', source: { asset: 'scan', size: 3 } } }]).scene, h = M.history(s1);
  const r = M.apply(s1, [{ op: 'set', id, path: 'source.size', value: 8 }, { op: 'set', id, path: 'source.level', value: 2 }]), s2 = M.load(M.save(r.scene)), it = M.buildMeshes(s2, 0).items.find((x) => x.id === id); assert.ok(it?.points, 'the build has the points'); assert.deepEqual([...it.points.pos], g.flatMap((q) => q.p), 'the places after saving and loading'); assert.deepEqual([...it.points.col], g.flatMap((q) => q.c), 'the colours after saving and loading'); assert.equal(it.size, 8); assert.equal(it.level, 2);
  assert.equal(M.save(M.apply(r.scene, r.inverse).scene), M.save(s1), 'undo'); h.apply([{ op: 'set', id, path: 'source.size', value: 8 }]); assert.equal(h.scene().objects[id].source.size, 8); h.undo(); assert.equal(M.save(h.scene()), M.save(s1), 'undo in the history'); h.redo(); assert.equal(h.scene().objects[id].source.size, 8, 'redo');
  for (const [path, value] of [['source.size', 0], ['source.size', -1], ['source.size', NaN], ['source.size', 1e6], ['source.level', -1], ['source.level', 1.5], ['source.level', 99]]) assert.throws(() => M.apply(s1, [{ op: 'set', id, path, value }]), `${path} ${value} was accepted`);
  const cut = M.packPoints(c).slice(0, 100); assert.throws(() => M.unpackPoints(cut), 'cut stored bytes'); 
});

// ---- Real pixels in headless Chrome
const PAGE = `<!doctype html><meta charset="utf-8"><link rel="stylesheet" href="/scene/scene.css"><style>html,body{margin:0;height:100%}body{--bg:#fbf8f1;--side:#f0eadd;--card:#fff;--text:#1e2126;--muted:#5b5f67;--line:#1e212617;--accent:#ffc53d;--on-accent:#1b1d21;--focus:#00798f;--ok:#1d6b45;--wait:#7a5200;--problem:#a92b26;--accent-edge:#8a5f00}#root{height:100vh}</style><div id="root"></div><script type="module" src="/page.mjs"></script>`;
const SCRIPT = `
const t = globalThis.t = { errors: [], give: null }; addEventListener('error', (e) => t.errors.push(e.message)); addEventListener('unhandledrejection', (e) => t.errors.push(String(e.reason?.stack || e.reason)));
t.gpu = async () => {
  const { createRenderer } = await import('/scene/gl.mjs'), canvas = document.createElement('canvas'); document.body.append(canvas); canvas.style.cssText = 'position:fixed;left:0;top:0;width:400px;height:300px'; canvas.width = 400; canvas.height = 300;
  const R = createRenderer(canvas, {}); if (!R) throw new Error('createRenderer gave no renderer'); R.resize(400, 300, 1); t.R = R;
  // Draws items on black and gives pixels, first row on top. tone and dither off: the colour of the file must come out as it is.
  t.draw = ({ items, camera, options = {}, w = 400, h = 300 }) => { R.setScene(items.map((x) => ({ ...x, ...(x.points ? { points: { ...x.points, pos: Float32Array.from(x.points.pos), col: x.points.col ? Uint8Array.from(x.points.col) : null } } : { mesh: { ...x.mesh, pos: Float32Array.from(x.mesh.pos), nor: Float32Array.from(x.mesh.nor), uv: Float32Array.from(x.mesh.uv), idx: Uint32Array.from(x.mesh.idx) } }) })), {}, {}, { lights: [], intensity: 1 }); const o = { background: [0, 0, 0, 1], tone: false, dither: false, aa: 'off', ...options }; R.render(camera, o); const c = R.capture({ w, h }); let s = ''; for (let i = 0; i < c.data.length; i += 32768) s += String.fromCharCode(...c.data.subarray(i, i + 32768)); return { w: c.width, h: c.height, data: btoa(s), drawn: R.stats().points }; };
};
t.ui = async (box) => { const [{ openScene }, M] = await Promise.all([import('/scene/ui.mjs'), import('/scene/model.mjs')]); t.M = M; t.o = openScene(document.getElementById('root'), { scene: box ? M.apply(M.emptyScene('Points'), [{ op: 'add', type: 'object', id: 'o' + M.emptyScene().next, value: box }]).scene : M.emptyScene('Points'), save: async () => ({ revision: 1 }), importFile: async () => t.give, exportFile: async () => ({}), labels: {}, quality: 'light' }); };
t.ready = true;`;
let up; const browser = () => up ||= start();
async function start() {
  const kinds = { '.mjs': 'text/javascript', '.css': 'text/css' }, server = createServer(async (q, a) => {
    const path = decodeURIComponent(new URL(q.url, 'http://x').pathname), give = (type, body) => { a.writeHead(200, { 'content-type': type, 'cache-control': 'no-store' }); a.end(body); };
    if (path === '/') return give('text/html', PAGE); if (path === '/page.mjs') return give('text/javascript', SCRIPT);
    try { if (!/^\/scene\/[\w.]+$/.test(path)) throw 0; give(kinds[extname(path)] || 'application/octet-stream', await readFile(join(top, path))); } catch { a.writeHead(404); a.end(); }
  }); await new Promise((f) => server.listen(0, '127.0.0.1', f));
  const home = await mkdtemp(join(tmpdir(), 'denbox-accept14-')), child = spawn(process.env.CHROME || '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', ['--headless=new', '--use-mock-keychain', '--password-store=basic', `--user-data-dir=${home}`, '--remote-debugging-port=0', '--no-first-run', '--no-default-browser-check', '--disable-extensions', '--disable-sync', '--disable-background-networking', '--disable-component-update', '--mute-audio', '--window-size=1280,800', 'about:blank'], { stdio: ['ignore', 'ignore', 'pipe'] });
  const stop = async () => { if (child.exitCode === null && child.signalCode === null) { const gone = new Promise((f) => child.once('exit', f)); child.kill('SIGTERM'); await Promise.race([gone, wait(4000)]); if (child.exitCode === null && child.signalCode === null) { child.kill('SIGKILL'); await gone; } } child.stderr.destroy(); server.closeAllConnections(); server.close(); await rm(home, { recursive: true, force: true, maxRetries: 5, retryDelay: 200 }).catch(() => {}); };
  try {
    const address = await new Promise((yes, no) => { let s = ''; const late = setTimeout(() => no(new Error('Chrome did not start: ' + s.slice(-300))), 30000); child.stderr.on('data', (d) => { s += d; const m = /ws:\/\/\S+/.exec(s); if (m) { clearTimeout(late); yes(m[0]); } }); child.once('error', no); child.once('exit', () => no(new Error('Chrome ended: ' + s.slice(-300)))); });
    const sock = new WebSocket(address); await new Promise((f, g) => { sock.onopen = f; sock.onerror = g; }); let id = 0; const open = new Map(); sock.onmessage = (e) => { const m = JSON.parse(e.data), w = open.get(m.id); if (!w) return; open.delete(m.id); m.error ? w[1](new Error(m.error.message)) : w[0](m.result); };
    const send = (method, params = {}, sessionId) => new Promise((yes, no) => { open.set(++id, [yes, no]); sock.send(JSON.stringify({ id, method, params, sessionId })); });
    return { url: `http://127.0.0.1:${server.address().port}/`, send, stop: async () => { sock.close(); await stop(); } };
  } catch (e) { await stop(); throw e; }
}
after(async () => { if (up) await (await up.catch(() => null))?.stop(); });
async function tab() {
  const b = await browser(), { targetId } = await b.send('Target.createTarget', { url: 'about:blank' }), { sessionId } = await b.send('Target.attachToTarget', { targetId, flatten: true }), cmd = (m, p) => b.send(m, p, sessionId);
  const js = async (code) => { const r = await cmd('Runtime.evaluate', { expression: code, awaitPromise: true, returnByValue: true }); if (r.exceptionDetails) throw new Error(r.exceptionDetails.exception?.description || r.exceptionDetails.text); return r.result.value; };
  const until = async (code, what = code, ms = 20000) => { const end = Date.now() + ms; for (;;) { const v = await js(code); if (v) return v; if (Date.now() > end) assert.fail(`waited in vain for ${what}; page errors: ${JSON.stringify(await js('globalThis.t?.errors'))}`); await wait(50); } };
  await cmd('Page.enable'); await cmd('Runtime.enable'); await cmd('Emulation.setDeviceMetricsOverride', { width: 1280, height: 800, deviceScaleFactor: 1, mobile: false }); await cmd('Page.navigate', { url: b.url }); await until('globalThis.t?.ready', 'the test page');
  const mouse = (type, x, y) => cmd('Input.dispatchMouseEvent', { type, x, y, button: type === 'mouseMoved' ? 'none' : 'left', clickCount: type === 'mouseMoved' ? 0 : 1 }), clickAt = async (x, y) => { await mouse('mouseMoved', x, y); await mouse('mousePressed', x, y); await mouse('mouseReleased', x, y); await wait(150); };
  // A real click on a control found by its name or a selector, and only if nothing lies over it
  const click = async (name) => { const r = await js(`(()=>{const n=${JSON.stringify(name)},own=e=>(e.getAttribute('aria-label')||e.textContent||'').trim(),all=[...document.querySelectorAll(/^[.#[]/.test(n)?n:'button,[role=button],[role=tab],[role=menuitem]')].filter(e=>e.getBoundingClientRect().width>0),e=/^[.#[]/.test(n)?all[0]:all.find(e=>own(e)===n)||all.find(e=>own(e).startsWith(n));if(!e)return null;e.scrollIntoView({block:'nearest'});const b=e.getBoundingClientRect(),x=b.x+b.width/2,y=b.y+b.height/2,h=document.elementFromPoint(x,y);return{x,y,off:!!e.disabled,free:!!h&&(e.contains(h)||h.contains(e))}})()`); assert.ok(r, `there is no control "${name}" in the workspace`); assert.ok(!r.off, `"${name}" is switched off`); assert.ok(r.free, `"${name}" is covered`); await clickAt(r.x, r.y); };
  return { cmd, js, until, clickAt, click, close: () => b.send('Target.closeTarget', { targetId }).catch(() => {}) };
}
let drawer; const gpu = () => drawer ||= (async () => { const p = await tab(); await p.js('t.gpu()'); return async (x) => { const r = await p.js(`t.draw(${JSON.stringify(x)})`); assert.ok(r?.data, 'no picture came back'); return { ...r, data: Buffer.from(r.data, 'base64') }; }; })();
// Camera on the z axis: place x,y,z falls on the pixel (w/2 + x k, h/2 - y k), k = h / 2 / tan(fov/2) / (D - z)
const D = 4, FOV = 40, camera = { eye: [0, 0, D], target: [0, 0, 0], up: [0, 1, 0], fov: FOV * Math.PI / 180, near: .1, far: 100 };
const spot = ([x, y, z = 0], w = 400, h = 300) => { const k = h / 2 / Math.tan(FOV * Math.PI / 360) / (D - z); return [w / 2 + x * k, h / 2 - y * k]; };
const cloudOf = (list, colour = true) => ({ pos: list.flatMap((q) => q.p), col: colour ? list.flatMap((q) => q.c) : null, count: list.length });
/** Joined patches of pixels that are not black: {n, x, y (middle), rgb (at the middle)} */
function patches(im) { const lit = (i) => im.data[i * 4] + im.data[i * 4 + 1] + im.data[i * 4 + 2] > 24, seen = new Uint8Array(im.w * im.h), out = []; for (let s = 0; s < seen.length; s++) { if (seen[s] || !lit(s)) continue; const q = [s]; seen[s] = 1; let n = 0, X = 0, Y = 0; while (q.length) { const i = q.pop(), x = i % im.w, y = (i - x) / im.w; n++; X += x + .5; Y += y + .5; for (const [a, b] of [[x - 1, y], [x + 1, y], [x, y - 1], [x, y + 1]]) { const j = b * im.w + a; if (a >= 0 && b >= 0 && a < im.w && b < im.h && !seen[j] && lit(j)) { seen[j] = 1; q.push(j); } } } const x = X / n, y = Y / n, j = (Math.floor(y) * im.w + Math.floor(x)) * 4; out.push({ n, x, y, rgb: [...im.data.subarray(j, j + 3)] }); } return out; }
const at = (im, [x, y]) => { const i = (Math.floor(y) * im.w + Math.floor(x)) * 4; return [...im.data.subarray(i, i + 3)]; };
const near = (a, b, tol, what) => a.forEach((x, k) => assert.ok(Math.abs(x - b[k]) <= tol, `${what}: ${JSON.stringify(a)} is not ${JSON.stringify(b)} within ${tol}`));

const FLAG = []; for (let j = 0; j < 5; j++) for (let i = 0; i < 7; i++) FLAG.push({ p: [(i - 3) * .4, (j - 2) * .4, 0], c: [40 + i * 30, 60 + j * 40, 230 - i * 25] });
test('14 pixels: every point stands where projection puts it', async () => {
  const draw = await gpu(), im = await draw({ items: [{ id: 'c', points: cloudOf(FLAG), size: 9 }], camera }), got = patches(im); assert.equal(got.length, 35, `35 points were given, ${got.length} are seen`); assert.equal(im.drawn, 35, 'the count the renderer tells');
  for (const q of FLAG) { const [x, y] = spot(q.p); assert.ok(got.some((g) => Math.hypot(g.x - x, g.y - y) < 1), `no point at ${x.toFixed(1)}, ${y.toFixed(1)}`); }
  // At other distances too: a flat projection would put these elsewhere
  const deep = [[-1, .6, -2], [.5, .4, 1], [.9, -.7, -1], [-.3, -.3, 2]].map((p) => ({ p, c: [255, 255, 255] })), seen = patches(await draw({ items: [{ id: 'c', points: cloudOf(deep), size: 9 }], camera })); assert.equal(seen.length, 4); for (const q of deep) { const [x, y] = spot(q.p); assert.ok(seen.some((g) => Math.hypot(g.x - x, g.y - y) < 1), `no point at ${x.toFixed(1)}, ${y.toFixed(1)}`); }
});
test('14 pixels: points have the colour of the file', async () => {
  const draw = await gpu(), im = await draw({ items: [{ id: 'c', points: cloudOf(FLAG), size: 9 }], camera }), wrong = FLAG.map((q) => [q.c, at(im, spot(q.p))]).filter(([a, b]) => a.some((x, k) => Math.abs(x - b[k]) > 2)).map(([a, b]) => `file ${a}, picture ${b}`); assert.deepEqual(wrong, []);
});
test('14 pixels: without colour in the file all points have one neutral, visible colour', async () => {
  const draw = await gpu(), im = await draw({ items: [{ id: 'c', points: cloudOf(FLAG, false), size: 9 }], camera }), first = at(im, spot(FLAG[0].p)); assert.equal(patches(im).length, 35); assert.ok(Math.min(...first) > 100 && Math.max(...first) - Math.min(...first) <= 2, `seen ${first}`); for (const q of FLAG) near(at(im, spot(q.p)), first, 2, 'colour');
});
for (const aa of ['off', 'msaa', 'supersample']) test(`14 pixels: point size is the width in pixels (edges: ${aa})`, async () => {
  const draw = await gpu(), wrong = []; for (const size of [4, 8, 20, 40, 64]) { const im = await draw({ items: [{ id: 'c', points: cloudOf([{ p: [0, 0, 0], c: [255, 255, 255] }, { p: [1.6, 0, 0], c: [255, 255, 255] }]), size }], camera, options: { aa } }), [x, y] = spot([0, 0, 0]); let n = 0; for (let i = Math.floor(x) - 60; i < x + 60; i++) if (im.data[(Math.floor(y) * im.w + i) * 4] > 100) n++; let tall = 0, all = 0; for (let j = Math.floor(y) - 60; j < y + 60; j++) for (let i = Math.floor(x) - 60; i < x + 60; i++) if (im.data[(j * im.w + i) * 4] > 100) { all++; if (i === Math.floor(x)) tall++; } if (Math.abs(n - size) > 1.5 || Math.abs(tall - size) > 1.5) wrong.push(`${size} asked, ${n} x ${tall} drawn`); else if (size > 4 && (all < n * tall * .7 || all > n * tall)) wrong.push(`${size} asked, only ${all} pixels filled`); }
  assert.deepEqual(wrong, [], 'sizes up to 64 px can be saved in the document');
});
// A larger picture may enlarge the points or not (the document gives their size in px). So both 16 and 32 are taken, and the number is told.
test('14 pixels: a picture at twice the size has the same points at the doubled places', async (c) => {
  const draw = await gpu(), items = [{ id: 'c', points: cloudOf([{ p: [-.5, .3, 0], c: [255, 255, 255] }, { p: [.5, -.2, 0], c: [255, 255, 255] }]), size: 16 }], b = patches(await draw({ items, camera, w: 800, h: 600 })); assert.equal(b.length, 2);
  for (const q of [[-.5, .3, 0], [.5, -.2, 0]]) { const [x, y] = spot(q, 800, 600), g = b.find((g) => Math.hypot(g.x - x, g.y - y) < 1); assert.ok(g, `no point at ${x}, ${y}`); const wide = 2 * Math.sqrt(g.n / Math.PI); c.diagnostic(`size 16 at twice the picture: ${wide.toFixed(1)} px wide`); assert.ok(Math.abs(wide - 16) < 1.5 || Math.abs(wide - 32) < 1.5, `${wide} px is neither the size asked nor its double`); }
});
test('14 pixels: near points cover far ones, and solid things cover points behind them', async () => {
  const draw = await gpu(), far = { p: [0, 0, -1], c: [0, 200, 0] }, close_ = { p: [0, 0, 1], c: [200, 0, 0] };
  for (const l of [[far, close_], [close_, far]]) { const m = at(await draw({ items: [{ id: 'c', points: cloudOf(l), size: 14 }], camera }), [200, 150]); assert.ok(m[0] > 100 && m[1] < 10, `the near red point must be on top in any order, seen ${m}`); }
  const wall = { pos: [-.5, -.5, 0, .5, -.5, 0, .5, .5, 0, -.5, .5, 0], nor: [0, 0, 1, 0, 0, 1, 0, 0, 1, 0, 0, 1], uv: [0, 0, 1, 0, 1, 1, 0, 1], idx: [0, 1, 2, 0, 2, 3], groups: [{ start: 0, count: 6, mat: 0 }] };
  const im = await draw({ items: [{ id: 'w', mesh: wall }, { id: 'c', points: cloudOf([far, { p: [1, 0, -1], c: [0, 200, 0] }]), size: 14 }], camera }); const mid = at(im, [200, 150]); assert.ok(!(mid[1] > 100 && mid[0] < 40 && mid[2] < 40), `the point behind the wall shows through: ${mid}`); const free = at(im, spot([1, 0, -1])); assert.ok(free[1] > 100 && free[0] < 40, `the point beside the wall is not seen: ${free}`);
});
test('14 pixels: a cloud of a single point can be seen', async () => {
  const draw = await gpu(), { near: _, far: __, ...free } = camera, im = await draw({ items: [{ id: 'c', points: cloudOf([{ p: [0, 0, 0], c: [255, 0, 0] }]), size: 10 }], camera: free }); assert.equal(patches(im).length, 1, 'nothing is drawn');
});
test('14 pixels: clipping and level of detail change exactly the points that are seen', async () => {
  const draw = await gpu(), P = await points(), list = []; for (let j = 0; j < 20; j++) for (let i = 0; i < 28; i++) list.push({ p: [(i - 13.5) * .125, (j - 9.5) * .125, 0], c: [255, 255, 255] }); const c = P.parseXYZ(xyz(list)), show = async (q) => { const im = await draw({ items: [{ id: 'c', points: { pos: [...q.pos], col: [...q.col], count: q.count }, size: 4 }], camera }); return { im, n: patches(im).length }; };
  assert.equal((await show(c)).n, 560); const l = P.lod(c, 2), k = await show(l); assert.equal(k.n, l.count); const kept = new Set(Array.from({ length: l.count }, (_, i) => row(l, i).join())); for (const q of list) assert.equal(at(k.im, spot(q.p))[0] > 100, kept.has(q.p.join()), `level 2: the point at ${q.p}`); assert.ok(k.n > 90 && k.n < 200, `level 2 of 560 shows ${k.n}`);
  const r = await show(P.clip(c, { box: { min: [0, -9, -9], max: [9, 9, 9] } })); assert.equal(r.n, 280, 'the right half'); for (const q of list) assert.equal(at(r.im, spot(q.p))[0] > 100, q.p[0] >= 0, `clipped at x = 0: the point at ${q.p}`);
});

// ---- What a person can reach in the workspace
// A flat sheet: left half red, right half blue, 41 x 21 points, 1 cm apart, and two broken rows
const SHEET = []; for (let j = 0; j < 21; j++) for (let i = 0; i < 41; i++) SHEET.push({ p: [i / 100 - .2, j / 100, 0], c: i < 20 ? [220, 30, 30] : [30, 30, 220] });
async function workspace(name, bytes, box = null) {
  const p = await tab(); await p.js(`t.ui(${JSON.stringify(box)})`); await p.until('document.querySelector(".sc-canvas")&&t.o.view', 'the workspace'); await wait(400);
  p.bring = async (name, bytes) => { await p.js(`t.give={name:${JSON.stringify(name)},bytes:Uint8Array.from(atob('${Buffer.from(bytes).toString('base64')}'),c=>c.charCodeAt(0))}`); await p.click('Import a file'); await wait(700); };
  p.text = () => p.js('document.querySelector("#root").innerText'); p.scene = () => p.js('JSON.parse(t.M.save(t.o.getScene()))'); p.cloud = async () => Object.values((await p.scene()).objects).find((o) => o.kind === 'points');
  p.slide = async (key, value) => { assert.ok(key, 'the control does not exist'); const why = await p.js(`(()=>{const e=document.querySelector(${JSON.stringify(key)});if(!e)return'is missing';e.scrollIntoView({block:'nearest'});const b=e.getBoundingClientRect(),h=document.elementFromPoint(b.x+b.width/2,b.y+b.height/2);if(e.disabled||!b.width||!b.height)return'cannot be used';if(!h||!(e.contains(h)||h.contains(e)))return'is covered';e.value=${value};if(Math.abs(e.value-(${value}))>(+e.step||0)/2+1e-6)return'does not allow ${value}, only '+e.value;e.dispatchEvent(new Event('input',{bubbles:true}));e.dispatchEvent(new Event('change',{bubbles:true}));return''})()`); assert.equal(why, '', `the control ${key} ${why}`); await wait(350); };
  p.named = (label) => p.js(`(()=>{const e=[...document.querySelectorAll('#root input[type=range]')].find(e=>((e.getAttribute('aria-label')||'')+' '+[...(e.labels||[])].map(l=>l.textContent).join(' ')).includes(${JSON.stringify(label)}));if(!e)return null;e.setAttribute('data-accept','x'+${JSON.stringify(label)}.length);return '[data-accept="x'+${JSON.stringify(label)}.length+'"]'})()`);
  p.shown = () => p.js(`(()=>{const v=t.o.view,[w,h]=v.size(),c=v.capture({w:Math.round(w),h:Math.round(h)});let red=0,blue=0;for(let i=0;i<c.data.length;i+=4){const r=c.data[i],g=c.data[i+1],b=c.data[i+2];if(r>150&&g<90&&b<90)red++;if(b>150&&g<90&&r<90)blue++}return{red,blue}})()`);
  // What the browser really shows, not what the view says of itself: red and blue pixels over the canvas, and their middles
  p.screen = async () => { const c = await p.js('(()=>{const r=t.o.view.canvas.getBoundingClientRect();return{x:r.x,y:r.y,width:r.width,height:r.height,scale:1}})()'), { data } = await p.cmd('Page.captureScreenshot', { format: 'png', clip: c }); return p.js(`(async()=>{const m=await createImageBitmap(await(await fetch('data:image/png;base64,${data}')).blob()),k=new OffscreenCanvas(m.width,m.height).getContext('2d');k.drawImage(m,0,0);const d=k.getImageData(0,0,m.width,m.height).data;let red=0,blue=0,R=0,B=0;for(let i=0;i<d.length;i+=4){const x=i/4%m.width;if(d[i]>150&&d[i+1]<90&&d[i+2]<90){red++;R+=x}if(d[i+2]>150&&d[i+1]<90&&d[i]<90){blue++;B+=x}}return{red,blue,redAt:R/red,blueAt:B/blue}})()`); };
  p.picked = async () => { const m = /Picked point\s+Point\s+(\d+)\s+Place\s+(\S+)\s+(\S+)\s+(\S+)(?:\s+Colour\s+(#\w+))?/i.exec(await p.text()); return m && { index: +m[1], place: m.slice(2, 5).map(Number), colour: m[5] }; };
  p.drawn = async () => Number(/Drawn\s+([\d,]+)/i.exec(await p.text())?.[1].replaceAll(',', ''));
  p.face = () => p.js(`t.o.view.setCamera({eye:[0,.1,.9],target:[0,.1,0],up:[0,1,0],fov:35})`).then(() => wait(400));
  p.place = (q) => p.js(`(()=>{const v=t.o.view,r=v.canvas.getBoundingClientRect(),s=v.spot(${JSON.stringify(q)});return s&&[r.left+s[0],r.top+s[1]]})()`);
  if (name) { await p.bring(name, bytes); if (await p.js(`[...document.querySelectorAll('button')].some(e=>e.textContent.trim()==='Fine')`)) { p.report = await p.text(); await p.click('Fine'); } await p.face(); }
  return p;
}
const sheet = enc(xyz(SHEET) + 'broken row\n1 2\n');
test('14 workspace: import shows count, size and refused rows; point size and fewer points change the picture', async () => {
  const p = await workspace('sheet.xyz', sheet); try {
    assert.match(p.report || '', /861/, 'the count is told'); assert.match(p.report, /2 rows/, 'the refused rows are told'); assert.match(p.report, /Row 862/, 'and which'); const text = await p.text(); assert.match(text, /861/); const told = /(\d[\d.]*) × (\d[\d.]*) × (\d[\d.]*) (mm|cm|m)(?!\w)/.exec(text); assert.ok(told, 'the size of the cloud is not told'); assert.deepEqual(told.slice(1, 4).map((x) => +(x * { mm: .001, cm: .01, m: 1 }[told[4]]).toFixed(9)), [.4, .2, 0], 'the size of the cloud');
    const a = await p.shown(); assert.ok(a.red > 500 && a.blue > 500, 'both colours are seen: ' + JSON.stringify(a)); const size = await p.named('Point size'), level = await p.named('Fewer points'); assert.ok(size, 'no control for the point size'); assert.ok(level, 'no control for the level of detail');
    const real = await p.screen(); assert.ok(real.red > 500 && real.blue > 500 && real.redAt < real.blueAt, 'red on the left and blue on the right of the real screen: ' + JSON.stringify(real));
    await p.js(`document.querySelector('${size}').focus()`); for (const type of ['keyDown', 'keyUp']) await p.cmd('Input.dispatchKeyEvent', { type, key: 'ArrowRight', code: 'ArrowRight', windowsVirtualKeyCode: 39 }); await wait(350); assert.equal((await p.cloud()).source.size, 3.5, 'the arrow key moves the size by one step'); await p.slide(await p.named('Point size'), 6); const b = await p.shown(); assert.equal((await p.cloud()).source.size, 6); assert.ok(b.red > a.red * 1.5, `size 3 gives ${a.red} red pixels, size 6 ${b.red}`);
    await p.slide(await p.named('Fewer points'), 3); const c = await p.shown(); assert.equal((await p.cloud()).source.level, 3); assert.ok(c.red < b.red * .5 && c.red > 0, `level 3 leaves ${c.red} of ${b.red} red pixels`); const n = await p.drawn(); assert.ok(n > 0 && n < 861 / 2, `the panel says ${n} are drawn`); const r = await p.screen(); assert.ok(r.red > 0 && r.red < b.red * .5, 'and on the real screen'); assert.deepEqual(await p.js('t.errors'), []);
  } finally { await p.close(); }
});
test('14 workspace: the colours of the file are the colours on the screen', async () => {
  const p = await workspace('sheet.xyz', sheet); try {
    await p.slide(await p.named('Point size'), 8); const wrong = []; for (const i of [10 * 41 + 5, 10 * 41 + 30]) { const c = await p.js(`(()=>{const v=t.o.view,s=v.spot(${JSON.stringify(SHEET[i].p)});return v.readPixel(s[0],s[1],0).rgba.slice(0,3)})()`); if (c.some((x, k) => Math.abs(x - SHEET[i].c[k]) > 12)) wrong.push(`file ${SHEET[i].c}, screen ${c}`); } assert.deepEqual(wrong, []);
  } finally { await p.close(); }
});
test('14 workspace: a file with one point shows that point', async () => {
  const p = await workspace('one.xyz', enc('0 0.1 0 220 30 30\n')); try { await p.slide(await p.named('Point size'), 10); assert.equal((await p.cloud())?.name, 'one'); const gone = []; for (let k = 0; k < 12; k++) { const a = k * .5, eye = [.9 * Math.sin(a), .1 + .05 * k, .9 * Math.cos(a)]; await p.js(`t.o.view.setCamera({eye:${JSON.stringify(eye)},target:[0,.1,0],up:[0,1,0],fov:35})`); await wait(100); if ((await p.shown()).red < 20) gone.push(k); } assert.deepEqual(gone, [], 'the only point is missing from the picture in these of 12 views around it'); } finally { await p.close(); }
});
test('14 workspace: a click selects the point under it', async () => {
  const p = await workspace('sheet.xyz', sheet); try {
    for (const i of [10 * 41 + 30, 3 * 41 + 7, 17 * 41 + 38]) { const at_ = await p.place(SHEET[i].p); assert.ok(at_, 'no place on the screen'); await p.clickAt(...at_); const h = await p.picked(); assert.equal(h?.index, i, 'the number of the point'); near(h.place, SHEET[i].p, 1e-4, 'its place'); assert.equal(h.colour?.toLowerCase(), '#' + SHEET[i].c.map((x) => x.toString(16).padStart(2, '0')).join(''), 'its colour'); }
    const empty = await p.place([-.3, .1, 0]); await p.clickAt(...empty); assert.equal((await p.cloud()).name, 'sheet', 'a click beside the cloud changes nothing in it');
  } finally { await p.close(); }
});
test('14 workspace: in a dense cloud, seen from near, the point under the pointer is selected and not one beside it', async () => {
  // 401 x 21 points, 1 mm apart, from .25 m. The points stand several pixels apart, so each can be seen and aimed at.
  const list = []; for (let j = 0; j < 21; j++) for (let i = 0; i < 401; i++) list.push({ p: [i / 1000 - .2, j / 1000 + .09, 0], c: [30, 30, 220] }); const p = await workspace('dense.xyz', enc(xyz(list))); try {
    await p.js('t.o.view.setCamera({eye:[0,.1,.25],target:[0,.1,0],up:[0,1,0],fov:35})'); await wait(400); const wrong = []; for (const i of [10 * 401 + 180, 4 * 401 + 215, 15 * 401 + 230]) { const a = await p.place(list[i].p), b = await p.place(list[i + 1].p); assert.ok(b[0] - a[0] > 3, `the points are ${b[0] - a[0]} px apart`); await p.clickAt(...a); const h = await p.picked(); if (h?.index !== i) wrong.push(`clicked ${i}, selected ${h?.index} which is ${(Math.hypot(...(h ? h.place.map((x, k) => x - list[i].p[k]) : [NaN])) * 1000).toFixed(1)} mm away`); } assert.deepEqual(wrong, []);
  } finally { await p.close(); }
});
for (const order of ['near first', 'far first']) test(`14 workspace: of two clouds the nearer one is selected (imported ${order})`, async () => {
  const at_ = (z) => enc(xyz(SHEET.map((q) => ({ ...q, p: [q.p[0], q.p[1], z] })))), files = [['close.xyz', at_(.1)], ['back.xyz', at_(0)]]; if (order === 'far first') files.reverse(); const p = await workspace(...files[0]); try {
    await p.bring(...files[1]); if (await p.js(`[...document.querySelectorAll('button')].some(e=>e.textContent.trim()==='Fine')`)) await p.click('Fine'); await p.face(); await p.clickAt(...await p.place([0, .1, .1])); const h = await p.picked(); assert.ok(h, 'nothing is selected'); near(h.place, [0, .1, .1], 1e-4, 'both clouds have a point on this line of sight; the one in front is seen');
  } finally { await p.close(); }
});
test('14 workspace: a point behind a solid thing cannot be selected through it', async () => {
  const p = await workspace('sheet.xyz', sheet, { name: 'Wall', kind: 'mesh', source: { shape: 'box', w: .1, h: .1, d: .02 }, transform: { t: [.1, .1, .2], r: [0, 0, 0], s: [1, 1, 1] } }); try {
    // From .9 m the wall at z = .2 covers the point at x = .1 (the line of sight passes z = .2 at x = .078, y = .1)
    const a = await p.place(SHEET[10 * 41 + 30].p), hit = await p.js(`(()=>{const v=t.o.view,r=v.canvas.getBoundingClientRect();return v.renderer.pick(${a[0]}-r.left,${a[1]}-r.top)})()`); assert.ok(hit, 'the fixture has the wall in front'); await p.clickAt(...a); assert.equal(await p.picked(), null, 'the wall is under the pointer, but a point behind it is selected');
  } finally { await p.close(); }
});
test('14 workspace: a hidden cloud is not drawn and not selected', async () => {
  const p = await workspace('sheet.xyz', sheet); try {
    await p.click('sheet visible'); await wait(400); assert.equal(Object.values((await p.scene()).objects).find((o) => o.kind === 'points').visible, false); const c = await p.shown(); assert.equal(c.red + c.blue, 0, 'it is still drawn'); await p.clickAt(...await p.place(SHEET[10 * 41 + 30].p)); assert.equal(await p.picked(), null, 'a point nobody can see is selected');
  } finally { await p.close(); }
});
test('14 workspace: every clip limit hides exactly its side', async () => {
  const p = await workspace('sheet.xyz', sheet); try {
    const before = await p.shown(); assert.ok(before.red > 0); assert.equal(await p.drawn(), 861);
    // Columns stand at -.2 ... .2 and rows at 0 ... .2, 1 cm apart. The limits lie between two of them, so rounding does not matter.
    for (const [label, value, back, left] of [['X from', -.004, -.2, 21 * 21], ['X to', .054, .2, 26 * 21], ['Y from', .036, 0, 41 * 17], ['Y to', .124, .2, 41 * 13]]) { await p.slide(await p.named(label), value); assert.equal(await p.drawn(), left, `${label} ${value}`); if (label === 'X from') { const cut = await p.shown(), r = await p.screen(); assert.equal(cut.red, 0, 'the red half is cut away'); assert.equal(r.red, 0, 'and on the real screen'); assert.ok(cut.blue > before.blue * .9); } await p.click('Show all'); await wait(200); assert.equal(await p.drawn(), 861, 'Show all'); }
    for (const label of ['Z from', 'Z to']) assert.ok(await p.named(label), 'no limit ' + label);
  } finally { await p.close(); }
});
test('14 workspace: a point that is clipped away cannot be selected', async () => {
  const p = await workspace('sheet.xyz', sheet); try {
    await p.slide(await p.named('X from'), -.004); await p.clickAt(...await p.place(SHEET[10 * 41 + 30].p)); near((await p.picked())?.place || [9, 9, 9], SHEET[10 * 41 + 30].p, 1e-4, 'a point that is left can be selected');
    const was = JSON.stringify(await p.picked()), i = 10 * 41 + 5; await p.clickAt(...await p.place(SHEET[i].p)); const h = await p.picked(); assert.ok(!h || JSON.stringify(h) === was, `point ${i} is clipped away and cannot be seen, but a click there selects ${JSON.stringify(h)}`);
  } finally { await p.close(); }
});
test('14 workspace: Keep only these stores exactly the points inside, and undo brings all back', async () => {
  const M = await need('model.mjs', 'unpackPoints'), p = await workspace('sheet.xyz', sheet), stored = async () => { const s = await p.scene(), o = Object.values(s.objects).filter((o) => o.kind === 'points'); assert.equal(o.length, 1, 'one cloud'); const c = M.unpackPoints(new Uint8Array(Buffer.from(s.assets[o[0].source.asset].bytes, 'base64'))); return { ...c, count: c.pos.length / 3 }; }; try {
    await p.slide(await p.named('X from'), -.004); await p.click('Keep only these'); await wait(300); same(await stored(), SHEET.filter((q) => q.p[0] >= 0)); await p.click('Undo'); await wait(300); same(await stored(), SHEET);
  } finally { await p.close(); }
});
test('14 workspace: a point left out by Fewer points cannot be selected', async () => {
  const p = await workspace('sheet.xyz', sheet), P = await points(); try {
    await p.slide(await p.named('Fewer points'), 5); const l = P.lod(P.parseXYZ(xyz(SHEET)), 5), places = new Set(Array.from({ length: l.count }, (_, i) => row(l, i).join())), kept = SHEET.map((q) => places.has(q.p.map(f32).join())), i = SHEET.findIndex((q, i) => i > 400 && i % 41 > 1 && i % 41 < 39 && [-2, -1, 0, 1, 2].every((a) => [-2, -1, 0, 1, 2].every((b) => !kept[i + a + 41 * b]))), k = kept.findIndex((x, i) => x && i > 100 && i % 41 > 2 && i % 41 < 38); assert.ok(i > 0 && k > 0, 'the fixture has an empty place and a kept point');
    await p.clickAt(...await p.place(SHEET[k].p)); near((await p.picked())?.place || [9, 9, 9], SHEET[k].p, 1e-4, 'a point that is drawn can be selected'); const was = JSON.stringify(await p.picked()); await p.clickAt(...await p.place(SHEET[i].p)); const h = await p.picked(); assert.ok(!h || JSON.stringify(h) === was, `nothing is drawn within 2 cm of point ${i}, but a click there selects ${JSON.stringify(h)}`);
  } finally { await p.close(); }
});
test('14 workspace: PLY comes in too, and a broken file changes nothing and says why', async () => {
  const p = await workspace('sheet.ply', binary(SHEET).bytes); try {
    assert.equal((await p.cloud())?.name, 'sheet'); const a = await p.shown(); assert.ok(a.red > 500 && a.blue > 500, 'the PLY is seen in both colours: ' + JSON.stringify(a)); assert.equal(await p.drawn(), 861); const was = JSON.stringify(await p.scene());
    for (const [name, b, why] of [['bad.xyz', enc('hello\nthere\n'), /No row/i], ['bad.ply', enc('ply\nformat ascii 1.0\n'), /too early/i], ['big.ply', enc(ply('ascii', 2000001, AT)), /2000000|2,000,000/]]) { await p.bring(name, b); assert.match(await p.text(), why, name + ' is refused in words'); assert.equal(JSON.stringify(await p.scene()), was, name + ' changed the scene'); }
    assert.deepEqual(await p.js('t.errors'), []);
  } finally { await p.close(); }
});

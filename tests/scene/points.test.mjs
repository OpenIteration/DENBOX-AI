import test from 'node:test';
import assert from 'node:assert/strict';
import * as P from '../../scene/points.mjs';
const bytes = (s) => new TextEncoder().encode(s);

test('14: XYZ with counts, bounds, colour and refused rows', () => {
  const c = P.parseXYZ('# a remark\n0 0 0 255 0 0\n1,2,3,0,255,0\nx 1 2\n1 2\n-1 0 1e1 0 0 300\n4 5 NaN\n-1 0 10 0 0 255\r\n'); assert.equal(c.count, 3); assert.deepEqual(c.bounds, { min: [-1, 0, 0], max: [1, 2, 10], empty: false }); assert.deepEqual([...c.col], [255, 0, 0, 0, 255, 0, 0, 0, 255]); assert.deepEqual(c.errors.map((e) => e.row), [4, 5, 6, 7]); assert.equal(c.refused, 4);
  assert.equal(P.parseXYZ('1 2 3').col, null); assert.throws(() => P.parseXYZ('hello there'), /No row/); assert.throws(() => P.parseXYZ(''), /no points/); assert.throws(() => P.parseXYZ('1 1 1\n2 2 2', { limit: 1 }), /more than 1 /);
});
test('14: PLY as text and as bytes', () => {
  const head = (f, n) => `ply\nformat ${f} 1.0\ncomment x\nelement vertex ${n}\nproperty float x\nproperty float y\nproperty float z\nproperty uchar red\nproperty uchar green\nproperty uchar blue\nelement face 1\nproperty list uchar int vertex_indices\nend_header\n`;
  const a = P.parsePLY(bytes(head('ascii', 3) + '0 0 0 1 2 3\n1 oops 0 1 2 3\n4 5 6 7 8 9\n3 0 1 2\n')); assert.equal(a.count, 2); assert.deepEqual(a.bounds.max, [4, 5, 6]); assert.equal(a.errors[0].row, 2);
  const h = bytes(head('binary_little_endian', 3)), b = new Uint8Array(h.length + 45), d = new DataView(b.buffer); b.set(h); [[0, 0, 0], [1, 2, 3], [NaN, 0, 0]].forEach((p, i) => { p.forEach((x, k) => d.setFloat32(h.length + i * 15 + k * 4, x, true)); b.set([9, 8, 7], h.length + i * 15 + 12); });
  const c = P.parsePLY(b); assert.equal(c.count, 2); assert.deepEqual([...c.col], [9, 8, 7, 9, 8, 7]); assert.equal(c.refused, 1); const cut = P.parsePLY(b.slice(0, h.length + 20)); assert.equal(cut.count, 1); assert.equal(cut.refused, 2);
  assert.throws(() => P.parsePLY(bytes(head('ascii', 2000001))), /more than 2000000/); assert.throws(() => P.parsePLY(bytes(head('binary_big_endian', 1))), /Big-endian/); assert.throws(() => P.parsePLY(bytes('nope'))); assert.throws(() => P.parsePLY(bytes('ply\nformat ascii 1.0\n')), /too early/);
});
test('14: fewer points, clipping and picking', () => {
  const c = P.parseXYZ(Array.from({ length: 8000 }, (_, i) => [i % 20, Math.floor(i / 20) % 20, Math.floor(i / 400)].join(' ')).join('\n')); let last = c;
  for (let l = 1; l < 6; l++) { const q = P.lod(c, l); assert.ok(q.count < last.count && Math.abs(q.count / (8000 / 2 ** l) - 1) < .2); assert.deepEqual(q.bounds, c.bounds); last = q; } assert.equal(P.lod(c, 0).count, 8000);
  assert.equal(P.clip(c, { box: { min: [0, 0, 0], max: [4, 4, 4] } }).count, 125); assert.equal(P.clip(c, { plane: { n: [1, 0, 0], d: 10 } }).count, 4000);
  const h = P.pick(c, [3.02, 5, -9], [0, 0, 1], { radius: .1 }); assert.deepEqual(h.point, [3, 5, 0]); assert.equal(h.index, 103); assert.equal(P.pick(c, [3.5, 5.5, -9], [0, 0, 1], { radius: .1 }), null);
});
test('six columns with directions keep every point, colours stay colours', () => {
  const r = P.parseXYZ('0 0 0 0 0 1\n1 0 0 0 0 -1\n0 1 0 0.6 0.8 0\n'); assert.equal(r.count, 3); assert.equal(r.refused, 0); assert.equal(r.col, null);
  const c = P.parseXYZ('0 0 0 0 0 1\n1 0 0 1 1 1\n0 1 0 200 100 0\n'); assert.equal(c.refused, 0); assert.deepEqual([...c.col.slice(6)], [200, 100, 0]); const bad = P.parseXYZ('0 0 0 10 10 10\n1 0 0 0 0 -1\n'); assert.equal(bad.refused, 1);
});

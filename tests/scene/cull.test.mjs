import test from 'node:test';
import assert from 'node:assert/strict';
import { multiply, perspective, lookAt, compose, translate, apply4, invert, apply, sub, norm, bary, rayTri, rng, RAD } from '../../scene/math.mjs';
import { box, plane, sphere, bounds, transform, triangle } from '../../scene/mesh.mjs';
import { visible, occluders, clipTriangle } from '../../scene/cull.mjs';
const view = (eye, at = [0, 0, 0], near = .1) => multiply(perspective(60 * RAD, 16 / 9, near, 100), lookAt(eye, at)), at = (x, y, z, s = 1) => transform(box(s), translate([x, y, z]));

test('06: what stands behind a wall is not drawn, and shows at once when it comes out', () => {
  const wall = transform(box(6, 4, .2), translate([0, 0, 2])), behind = Array.from({ length: 20 }, (_, i) => at(i % 5 - 2, 0, -Math.floor(i / 5), .5)), see = (eye, m = wall) => visible([wall, ...behind].map(bounds), occluders([{ mesh: m }]), view(eye));
  const v = see([0, 0, 6]); assert.equal(v.visible[0], 1); assert.equal(v.hidden, 20); assert.equal(v.drawn, 1); assert.equal(see([0, 8, 6]).hidden, 0); assert.equal(see([0, 0, 6], transform(wall, translate([20, 0, 0]))).hidden, 0); assert.equal(see([0, 0, 2.05]).hidden, 0, 'the eye is inside the wall');
  assert.equal(visible(behind.map(bounds), occluders([{ mesh: wall, opaque: false }]), view([0, 0, 6])).hidden, 0); assert.equal(visible([bounds(at(0, 0, 50))], [], view([0, 0, 6])).outside, 1); assert.equal(visible(behind.map(bounds), occluders([{ mesh: wall }]), view([0, 0, 6]), { occlusion: false }).drawn, 20);
  const sheet = transform(plane(6), compose([0, 0, 2], [90 * RAD, 0, 0])), s = (eye, double) => visible([bounds(at(0, 0, 0))], occluders([{ mesh: sheet, double }]), view(eye)).hidden; assert.equal(s([0, 0, 6]), 1); assert.equal(visible([bounds(at(0, 0, 4))], occluders([{ mesh: sheet }]), view([0, 0, -6])).hidden, 0, 'the back of a sheet is not drawn'); assert.equal(visible([bounds(at(0, 0, 4))], occluders([{ mesh: sheet, double: true }]), view([0, 0, -6])).hidden, 1);
});
test('06: nothing that a ray can see is hidden', () => {
  const r = rng(5); let hidden = 0;
  for (let k = 0; k < 40; k++) {
    const list = Array.from({ length: 14 }, (_, i) => transform(i % 4 === 3 ? plane(2) : i % 5 === 4 ? sphere(.7, 8, 5) : box(r() * 2 + .5, r() * 2 + .5, r() + .1), compose([r() * 6 - 3, r() * 4 - 2, i < 7 ? r() * 2 : r() * 4 - 5], [r() * 6, r() * 6, r() * 6], i < 7 ? 1.5 : .2))), eye = [r() * 2 - 1, r() * 2 - 1, 4 + r() * 3], vp = view(eye), back = invert(vp), v = visible(list.map(bounds), occluders(list.map((mesh) => ({ mesh }))), vp); hidden += v.hidden;
    const tris = list.map((m) => Array.from({ length: m.idx.length / 3 }, (_, t) => triangle(m, t)));
    for (let j = 0; j < 36; j++) for (let i = 0; i < 64; i++) { const x = (i + r()) / 32 - 1, y = (j + r()) / 18 - 1, from = apply(back, [x, y, -1]), d = norm(sub(apply(back, [x, y, 1]), from)); let best = Infinity, who = -1; tris.forEach((l, n) => { for (const t of l) { const h = rayTri(from, d, ...t, 0, best); if (h?.front) { best = h.t; who = n; } } }); if (who >= 0) assert.equal(v.visible[who], 1, `scene ${k}: ${who} can be seen`); }
  }
  assert.ok(hidden > 20, hidden + ' hidden');
});
test('02: a triangle through the near side is cut where rays say it is', () => {
  const vp = view([0, 0, 1], [0, 0, 0], .5), t = [[-1, -.5, -2], [1, -.5, -2], [.2, .4, 3]], ring = clipTriangle(...t.map((p) => apply4(vp, p))), back = invert(vp); assert.equal(ring.length >= 4, true); for (const q of ring) { assert.ok(q.p[2] >= -q.p[3] - 1e-9 && q.p[3] > 0); assert.ok(Math.abs(q.weights.reduce((a, b) => a + b) - 1) < 1e-9); }
  const flat = ring.map(({ p }) => [p[0] / p[3], p[1] / p[3], 0]); let both = 0;
  for (let j = 0; j < 60; j++) for (let i = 0; i < 100; i++) { const x = (i + .5) / 50 - 1, y = (j + .5) / 30 - 1, a = apply(back, [x, y, -1]), b = apply(back, [x, y, 1]), ray = !!rayTri(a, sub(b, a), ...t, 0, 1); let drawn = false; for (let k = 1; k < flat.length - 1; k++) { const w = bary([x, y, 0], flat[0], flat[k], flat[k + 1]); if (w && w.every((v) => v >= 0)) drawn = true; } assert.equal(drawn, ray, `${i} ${j}`); if (ray) both++; }
  assert.ok(both > 100); assert.deepEqual(clipTriangle([0, 0, 5, -1], [1, 0, 5, -1], [0, 1, 5, -1]), []);
});

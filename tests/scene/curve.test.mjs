import test from 'node:test';
import assert from 'node:assert/strict';
import { dist, dot, sub, cross, rng } from '../../scene/math.mjs';
import * as C from '../../scene/curve.mjs';
import { topology, triangle, validate, bounds } from '../../scene/mesh.mjs';
const near = (a, b, e = 1e-12) => assert.ok(dist(a, b) <= e, `${a} is not ${b}`);
const a = [[0, 0, 0], [0, 1, 0], [1, 2, 0], [2, 2, 1]], b = [[5, 5, 5], [6, 5, 5], [7, 6, 5], [8, 5, 5]];

test('12: both ends are met exactly and the handles set the direction', () => {
  assert.deepEqual(C.point(a, 0), a[0]); assert.deepEqual(C.point(a, 1), a[3]); near(C.point(a, .5), [.625, 1.375, .125]); near(C.tangent(a, 0), [0, 1, 0]);
  for (let i = 1; i < 20; i++) { const t = i / 20, h = 1e-6, d = sub(C.point(a, t + h), C.point(a, t - h)); near(C.tangent(a, t), d.map((x) => x / Math.hypot(...d)), 1e-6); }
  assert.ok(Math.hypot(...C.tangent([[0, 0, 0], [0, 0, 0], [1, 1, 1], [1, 1, 1]], 0)) > .99); assert.throws(() => C.point([[0, 0, 0]], 0)); assert.throws(() => C.point([[0, 0, 0], [0, NaN, 0], [0, 0, 0], [0, 0, 0]], 0));
});
test('12: a split curve runs as before', () => { for (const t of [.1, .37, .5, .9]) { const [x, y] = C.split(a, t); assert.deepEqual(x.at(-1)[3], y[0][0]); for (let i = 0; i <= 10; i++) { near(C.point(x, i / 10), C.point(a, t * i / 10)); near(C.point(y, i / 10), C.point(a, t + (1 - t) * i / 10)); } assert.ok(C.joins([...x, ...y])[0].bend < 1e-7); } assert.throws(() => C.split(a, 0)); });
test('12: a smooth join has no gap and no bend', () => {
  const j = C.join(a, b); assert.equal(j.length, 2); assert.deepEqual(C.point(j, 0), a[0]); assert.deepEqual(C.point(j, .5), a[3]); assert.equal(C.joins(j)[0].gap, 0); assert.ok(C.joins(j)[0].bend < 1e-7); near(C.point(j, .5 - 1e-9), C.point(j, .5 + 1e-9), 1e-7); near(C.tangent(j, .5 - 1e-9), C.tangent(j, .5), 1e-6);
  const s = C.joins(C.join(a, b, { smooth: false }))[0]; assert.equal(s.gap, 0); assert.ok(s.bend > .1); assert.deepEqual(a[0], [0, 0, 0], 'the given curve stays');
});
test('12: a dragged handle keeps the join smooth and changes only its neighbours', () => {
  const p = C.join(C.join(a, b), a); assert.equal(p.length, 3);
  const h = C.drag(p, 0, 2, [3, 3, 0]); assert.deepEqual(h.changed, [0, 1]); assert.deepEqual(h.curve[2], p[2]); assert.ok(C.joins(h.curve).every((j) => j.gap === 0 && j.bend < 1e-7)); assert.deepEqual(C.point(h.curve, 0), a[0]);
  assert.deepEqual(C.drag(p, 0, 1, [0, 3, 0]).changed, [0]); const e = C.drag(p, 1, 0, [9, 9, 9]); assert.deepEqual(e.changed, [0, 1]); assert.ok(C.joins(e.curve).every((j) => j.gap === 0 && j.bend < 1e-7)); assert.throws(() => C.drag(p, 7, 0, [0, 0, 0]));
});

// A hilly sheet of n by n patches that share their rims. Every second one is turned by 180 degrees, so its rims run the other way.
function hills(n, seed) {
  const r = rng(seed), g = Array.from({ length: 3 * n + 1 }, (_, i) => Array.from({ length: 3 * n + 1 }, (_, j) => [j / 3 + r() * .1, r() * 1.2, i / 3 + r() * .1])), out = [];
  for (let y = 0; y < n; y++) for (let x = 0; x < n; x++) { const c = []; for (let i = 3; i >= 0; i--) for (let j = 0; j < 4; j++) c.push(g[y * 3 + i][x * 3 + j]); out.push(C.patch((x + y) % 2 ? c.reverse() : c)); }
  return out;
}
test('11: no cracks between patches from any place', () => {
  const r = rng(4);
  for (let k = 0; k < 40; k++) { const n = 1 + k % 3, m = C.tessellate(hills(n, k), { eye: [r() * 3, r() * 2, r() * 3], tolerance: .004 + r() * .03, budget: 60000 }), t = topology(m, 0); assert.ok(validate(m).ok); assert.equal(t.components, 1); assert.equal(t.loops.length, 1, 'only the outer rim is open'); assert.equal(t.nonManifold.length + t.flipped.length + t.degenerate.length, 0); assert.equal(t.vertices - t.edges + t.faces, 1);
    for (const [p, q] of t.boundary) for (const v of [p, q]) { const x = m.uv[v * 2], y = m.uv[v * 2 + 1]; assert.ok([0, 1].includes(x) || [0, 1].includes(y), 'an open edge inside a patch'); } }
});
test('11: more triangles near the eye, less error with less tolerance, never above the budget', () => {
  const h = hills(4, 9), at = (eye) => C.tessellate(h, { eye, tolerance: .01, budget: 100000 }).idx.length / 3; assert.ok(at([2, 1, 2]) > at([2, 10, 2]) && at([2, 10, 2]) > at([2, 100, 2]));
  const m = C.tessellate(h, { eye: [0, .5, 0], tolerance: .01, budget: 100000 }); let near = 0, far = 0; for (let t = 0; t < m.idx.length / 3; t++) { const [p] = triangle(m, t); if (p[0] < 1 && p[2] < 1) near++; if (p[0] > 3 && p[2] > 3) far++; } assert.ok(near > far * 2, `${near} near, ${far} far`);
  for (const budget of [32, 100, 1000, 5000]) { const m = C.tessellate(h, { tolerance: 1e-5, budget }); assert.ok(m.idx.length / 3 <= budget); assert.ok(m.limited); assert.equal(topology(m, 0).loops.length, 1); } assert.throws(() => C.tessellate(h, { budget: 31 }));
  assert.deepEqual(C.tessellate(h, { eye: [1, 1, 1] }), C.tessellate(h, { eye: [1, 1, 1] }));
});
test('11: a flat patch needs two triangles and looks the way it says', () => { const c = []; for (let i = 0; i < 4; i++) for (let j = 0; j < 4; j++) c.push([j / 3, 0, 1 - i / 3]); const m = C.tessellate([C.patch(c, 'm2')], { tolerance: .001 }); assert.equal(m.idx.length, 6); assert.equal(m.groups[0].mat, 'm2'); const [p, q, r] = triangle(m, 0); assert.ok(dot(cross(sub(q, p), sub(r, p)), [0, 1, 0]) > 0); assert.ok(m.nor[1] > .999); assert.deepEqual(bounds(m).size, [1, 0, 1]); });
test('11: a hill and a dale that cancel out along the middle are not drawn flat, and no crack opens beside them', () => {
  const at = (x, flip = 1) => { const c = []; for (let i = 0; i < 4; i++) for (let j = 0; j < 4; j++) c.push([x + j / 3, flip * (i === 1 && j === 2 ? 1 : i === 2 && j === 1 ? -1 : 0), 1 - i / 3]); return C.patch(c); };
  const m = C.tessellate([at(0)], { tolerance: .001 }), high = Math.max(...m.pos.filter((_, i) => i % 3 === 1)); let real = 0; for (let i = 0; i <= 60; i++) for (let j = 0; j <= 60; j++) real = Math.max(real, C.patchPoint(at(0), i / 60, j / 60)[1]); assert.ok(real > .1); assert.ok(Math.abs(high - real) < .003, `${high} is not ${real}`);
  const flat = C.patch(at(1).ctrl.map((p) => [p[0], 0, p[2]])), two = C.tessellate([at(0), flat, at(2, -1)], { tolerance: .001 }), t = topology(two, 0); assert.equal(t.loops.length, 1); assert.equal(t.components, 1); assert.equal(two.groups[0].count, two.idx.length); assert.equal(C.tessellate([flat]).idx.length, 6);
});
test('11: straight rims hide no bend, the budget is used, and an eye that is no place is refused', () => {
  const r = rng(6), c = []; for (let i = 0; i < 4; i++) for (let j = 0; j < 4; j++) c.push([j / 3, i % 3 && j % 3 ? r() * 2 - 1 : 0, 1 - i / 3]); const p = C.patch(c), m = C.tessellate([p], { tolerance: .002, budget: 50000 }); assert.equal(m.limited, false); let worst = 0;
  for (let t = 0; t < m.idx.length; t += 3) { const [a, b, d] = [0, 1, 2].map((k) => m.idx[t + k]), mean = (l, n, k) => (l[a * n + k] + l[b * n + k] + l[d * n + k]) / 3; worst = Math.max(worst, Math.abs(C.patchPoint(p, mean(m.uv, 2, 0), mean(m.uv, 2, 1))[1] - mean(m.pos, 3, 1))); } assert.ok(worst < .004, worst + '');
  for (const budget of [50, 333, 2000]) { const n = C.tessellate(hills(3, 2), { tolerance: 1e-6, budget }).idx.length / 3; assert.ok(n <= budget && n > budget * .9, `${n} of ${budget}`); }
  for (const eye of [[NaN, 1, 1], [1, Infinity, 1], [1, 1], ['a', 1, 1], 7]) assert.throws(() => C.tessellate([p], { eye }), /eye needs a place/);
});

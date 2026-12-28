import test from 'node:test';
import assert from 'node:assert/strict';
import * as M from '../../scene/math.mjs';
const near = (a, b, e = 1e-9) => { assert.equal(a.length, b.length); a.forEach((x, i) => assert.ok(Math.abs(x - b[i]) <= e, `${a} is not ${b}`)); };

test('15: weights of a point in a triangle', () => {
  const t = [[0, 0, 0], [4, 0, 0], [0, 4, 0]];
  assert.deepEqual(M.bary([1, 1, 0], ...t), [.5, .25, .25]);
  assert.deepEqual(t.map((p) => M.bary(p, ...t)), [[1, 0, 0], [0, 1, 0], [0, 0, 1]]);
  assert.ok(M.bary([5, 5, 0], ...t)[0] < 0);
  assert.equal(M.bary([1, 1, 0], [0, 0, 0], [2, 2, 0], [4, 4, 0]), null);
  assert.equal(M.bary([0, 0, 0], [1, 1, 1], [1, 1, 1], [1, 1, 1]), null);
  assert.ok(M.bary([1e-5, 1e-5, 0], [0, 0, 0], [4e-5, 0, 0], [0, 4e-5, 0]), 'small is not degenerate');
});
test('15: a ray gives the same weights', () => {
  const h = M.rayTri([1, 1, 5], [0, 0, -1], [0, 0, 0], [4, 0, 0], [0, 4, 0]);
  assert.deepEqual([h.t, h.u, h.v, h.w, h.front], [5, .5, .25, .25, true]);
  assert.equal(M.rayTri([1, 1, -5], [0, 0, 1], [0, 0, 0], [4, 0, 0], [0, 4, 0]).front, false);
  assert.equal(M.rayTri([3, 3, 5], [0, 0, -1], [0, 0, 0], [4, 0, 0], [0, 4, 0]), null);
  assert.equal(M.rayTri([1, 1, 5], [0, 0, 1], [0, 0, 0], [4, 0, 0], [0, 4, 0]), null);
  assert.equal(M.rayTri([1, 1, 5], [0, 0, -1], [0, 0, 0], [2, 2, 0], [4, 4, 0]), null);
});
test('matrices', () => {
  const r = M.rng(3), n = () => r() * 4 - 2;
  for (let i = 0; i < 200; i++) {
    const m = M.compose([n(), n(), n()], [n(), n(), n()], [n() + 3, n() - 3, n() + 3]); near(M.multiply(m, M.invert(m)), M.identity(), 1e-9);
    const a = [n(), n(), n()]; near(M.rotateXYZ(a), M.quatMatrix(M.quatXYZ(a)), 1e-12); near(M.apply(M.multiply(m, M.translate(a)), [1, 2, 3]), M.apply(m, M.add(a, [1, 2, 3])), 1e-9);
  }
  near(M.applyDir(M.rotateXYZ(0, 0, 90 * M.RAD), [1, 0, 0]), [0, 1, 0]); near(M.applyDir(M.rotateXYZ(90 * M.RAD, 0, 0), [0, 1, 0]), [0, 0, 1]); near(M.applyDir(M.rotateXYZ(0, 90 * M.RAD, 0), [0, 0, 1]), [1, 0, 0]);
  assert.equal(M.invert(M.scale([1, 0, 1])), null); assert.equal(M.determinant(M.scale([2, 3, -4])), -24);
});
test('02: view and perspective', () => {
  const v = M.lookAt([0, 0, 5], [0, 0, 0]), p = M.perspective(90 * M.RAD, 2, 1, 10), vp = M.multiply(p, v);
  near(M.apply(v, [0, 0, 0]), [0, 0, -5]); near(M.apply(vp, [0, 0, 4]), [0, 0, -1]); near(M.apply(vp, [0, 0, -5]), [0, 0, 1]); near(M.apply(vp, [10, 5, 0]), [1, 1, M.apply(vp, [0, 0, 0])[2]]);
  assert.ok(M.lookAt([0, 5, 0], [0, 0, 0]).every(Number.isFinite), 'straight down');
});
test('turns between turns', () => { const a = M.quat(), b = M.quatAxis([0, 1, 0], Math.PI / 2); near(M.slerp(a, b, .5), M.quatAxis([0, 1, 0], Math.PI / 4)); near(M.slerp(a, b.map((x) => -x), 1).map(Math.abs), b.map(Math.abs)); });
test('19: colour and opacity', () => {
  for (let i = 0; i < 256; i++) assert.equal(Math.round(M.linearToSrgb(M.srgbToLinear(i / 255)) * 255), i);
  assert.ok(Math.abs(M.srgbToLinear(.5) - .21404) < 1e-5); assert.deepEqual(M.premultiply([1, .5, 0, .5]), [.5, .25, 0, .5]); assert.deepEqual(M.unpremultiply([.5, .25, 0, .5]), [1, .5, 0, .5]); assert.deepEqual(M.unpremultiply([0, 0, 0, 0]), [0, 0, 0, 0]);
});
test('the same seed gives the same numbers', () => { const a = M.rng(5), b = M.rng(5), c = M.rng(6); let sum = 0; for (let i = 0; i < 1000; i++) { const x = a(); assert.equal(x, b()); assert.ok(x >= 0 && x < 1); sum += x; } assert.ok(Math.abs(sum / 1000 - .5) < .04); assert.notEqual(M.rng(5)(), c()); });
test('random numbers are spread evenly, in ones, pairs and bits, and neighbouring seeds have nothing in common', () => {
  // How far counts are from even, in standard deviations
  const off = (counts, n) => { const e = n / counts.length, x = counts.reduce((s, c) => s + (c - e) ** 2 / e, 0); return (x - counts.length + 1) / Math.sqrt(2 * (counts.length - 1)); }, n = 200000;
  for (const seed of [0, 1, 2, 7, 11, 20, 4294967295, 123456789]) {
    const r = M.rng(seed), ones = Array(256).fill(0), low = Array(256).fill(0), pairs = Array(1024).fill(0), triples = Array(512).fill(0); let a = r(), b = r();
    for (let i = 0; i < n; i++) { const c = r(); assert.ok(c >= 0 && c < 1); ones[Math.floor(c * 256)]++; low[(c * 4294967296) & 255]++; pairs[Math.floor(b * 32) * 32 + Math.floor(c * 32)]++; triples[(Math.floor(a * 8) * 8 + Math.floor(b * 8)) * 8 + Math.floor(c * 8)]++; a = b; b = c; }
    for (const [what, l] of Object.entries({ ones, low, pairs, triples })) assert.ok(Math.abs(off(l, n)) < 5, `${what} of seed ${seed}: ${off(l, n)}`);
  }
  // The first and second numbers of seeds in a row, and how alike two rows of neighbouring seeds are
  for (const skip of [0, 1]) { const c = Array(256).fill(0); for (let s = 0; s < 100000; s++) { const r = M.rng(s); if (skip) r(); c[Math.floor(r() * 256)]++; } assert.ok(Math.abs(off(c, 100000)) < 5); }
  for (let s = 0; s < 40; s++) { const a = M.rng(s), b = M.rng(s + 1); let x = 0; for (let i = 0; i < 20000; i++) x += (a() - .5) * (b() - .5); assert.ok(Math.abs(x / 20000 * 12) < .035, `seeds ${s} and ${s + 1}: ${x}`); }
  const seen = new Set(), r = M.rng(3); for (let i = 0; i < 100000; i++) seen.add(r()); assert.ok(seen.size > 99990);
  assert.deepEqual(Array.from({ length: 3 }, M.rng(1)).map((x) => x * 4294967296), [656690566, 782700964, 440646488]);
});

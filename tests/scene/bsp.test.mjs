import test from 'node:test';
import assert from 'node:assert/strict';
import { translate, compose, rng } from '../../scene/math.mjs';
import * as G from '../../scene/mesh.mjs';
import * as B from '../../scene/bsp.mjs';
const close = (a, b, e = 1e-9) => assert.ok(Math.abs(a - b) <= e, `${a} is not ${b}`);
const cube = (x = 0, y = 0, z = 0, s = 2) => G.transform(G.box(s), translate([x, y, z]));
const closed = (s, what = '') => { const m = B.toMesh(s), t = G.topology(m); assert.equal(t.boundary.length, 0, what + ' has holes'); assert.ok(t.watertight || !m.idx.length, what); return m; };

test('13: two cubes of side 2, one metre apart: 12, 4 and 4', () => {
  for (const by of [[1, 0, 0], [0, 1, 0], [0, 0, 1], [-1, 0, 0]]) for (const [f, v] of [[B.union, 12], [B.subtract, 4], [B.intersect, 4]]) { const m = closed(f(cube(), cube(...by))), t = G.topology(m); close(G.volume(m), v); assert.ok(t.closed, JSON.stringify(t)); assert.equal(t.components, 1); assert.equal(t.vertices - t.edges + t.faces, 2); assert.ok(G.validate(m).ok); }
});
test('13: the same cube, cubes that touch, one inside another', () => {
  const v = (s) => G.volume(closed(s)); close(v(B.union(cube(), cube(1, 1, 1))), 15); close(v(B.subtract(cube(), cube(1, 1, 1))), 7); close(v(B.union(cube(), cube())), 8); close(v(B.intersect(cube(), cube())), 8); close(v(B.subtract(cube(), cube())), 0);
  close(v(B.union(cube(), cube(2))), 16); close(v(B.intersect(cube(), cube(2))), 0); close(v(B.union(cube(), cube(2, 1, .5))), 16); close(v(B.union(cube(), cube(2, 2, 0))), 16); const hollow = B.subtract(cube(0, 0, 0, 4), cube()); close(v(hollow), 56); close(v(B.union(hollow, cube())), 64);
});
test('13: turned and round shapes stay closed and their volumes add up', () => {
  const r = rng(11), make = [() => G.box(r() + .3, r() + .3, r() + .3), () => G.cylinder(.3 + r() * .3, r() + .4, 5 + Math.floor(r() * 20)), () => G.sphere(.3 + r() * .4, 14, 8)];
  for (let i = 0; i < 40; i++) {
    const one = () => G.transform(make[Math.floor(r() * 3)](), compose([r() - .5, r() - .5, r() - .5], i % 3 ? [r() * 6, r() * 6, r() * 6] : [0, 0, 0])), a = one(), b = one(), v = (f) => G.volume(closed(f(a, b), `${i} ${f.name}`)), both = v(B.intersect);
    close(v(B.union) + both, G.volume(a) + G.volume(b), 2e-5); close(v(B.subtract) + both, G.volume(a), 2e-5);
  }
});
test('13: the base of the lamp, cut several times, keeps its materials', () => {
  let s = B.subtract(G.withMaterial(G.cylinder(.09, .02, 48), 'graphite'), G.withMaterial(G.transform(G.box(.05, .1, .02), translate([.03, 0, 0])), 'brass')); s = B.subtract(s, G.transform(G.cylinder(.012, .1, 32), translate([-.04, 0, 0]))); s = B.union(s, G.transform(G.cylinder(.01, .05, 24), translate([-.065, .02, 0])));
  assert.deepEqual(new Set(G.materials(closed(s))), new Set(['graphite', 'brass', 0]));
});
test('13: open and broken shapes are refused', () => {
  const open = G.box(2); open.idx = open.idx.slice(6); open.groups = [{ start: 0, count: 30, mat: 0 }]; assert.throws(() => B.union(open, cube()), /open: 4 edges/); const out = G.box(2); for (let i = 0; i < 36; i += 3) [out.idx[i], out.idx[i + 1]] = [out.idx[i + 1], out.idx[i]]; assert.throws(() => B.fromMesh(out), /inside out/);
  const nan = G.box(2); nan.pos[0] = NaN; assert.throws(() => B.fromMesh(nan), /not a number/); assert.throws(() => B.fromMesh(G.mesh()), /no faces/); assert.throws(() => B.fromMesh(G.sphere(1, 128, 128)), /more than/); assert.throws(() => B.build(B.fromMesh(G.sphere(1, 16, 8)).polys, { depth: 5 }), /too deep/);
});
test('27: in front, behind, across and on the plane, and the outline', () => {
  const n = (y, m = G.plane(1)) => { const s = B.slice(m, { n: [0, 1, 0], d: y }); return [s.front.length, s.back.length, s.coplanar.length, s.crossing]; };
  assert.deepEqual(n(-1), [2, 0, 0, 0]); assert.deepEqual(n(1), [0, 2, 0, 0]); assert.deepEqual(n(0), [0, 0, 2, 0]); assert.deepEqual(n(1e-9), [0, 0, 2, 0], 'inside the tolerance'); assert.deepEqual(n(1e-3), [0, 2, 0, 0], 'outside it'); assert.deepEqual(n(1, cube()), [0, 10, 2, 0]);
  const s = B.slice(cube(), { n: [0, 1, 0], d: .5 }); assert.equal(s.crossing, 8); assert.equal(s.outline.length, 1); assert.equal(s.lines.length, 0); close(s.area, 4); const ring = B.slice(B.toMesh(B.subtract(cube(0, 0, 0, 4), cube())), { n: [0, 0, 1], d: .2 }); assert.equal(ring.outline.length, 2); close(ring.area, 12); assert.equal(B.slice(G.plane(1), { n: [1, 0, 0], d: .2 }).lines.length, 1); assert.throws(() => B.slice(G.box(), {}));
});
test('13: many cuts after each other leave no face without area and stay closed', () => {
  // The heart of the puzzle: a ball with flat sides and three round tunnels
  let s = B.intersect(G.box(.092), G.sphere(.0595, 40)); const v = [G.volume(closed(s))];
  for (const turn of [[0, 0, Math.PI / 2], [0, 0, 0], [Math.PI / 2, 0, 0]]) { s = B.subtract(B.toMesh(s), G.transform(G.cylinder(.0225, .14, 32), compose([0, 0, 0], turn))); const m = closed(s), t = G.topology(m); assert.deepEqual(t.degenerate, []); assert.equal(t.nonManifold.length, 0); assert.ok(G.validate(m).ok); v.push(G.volume(m)); }
  assert.ok(v.every((x, i) => !i || x < v[i - 1])); assert.equal(B.toMesh(s), B.toMesh(s), 'worked out once');
  const r = rng(21); for (let i = 0; i < 40; i++) { const one = () => G.transform(i % 2 ? G.sphere(.5, 16, 8) : G.cylinder(.4, .8, 24), compose([r() * .6, r() * .6, r() * .6], i % 4 < 2 ? [0, 0, 0] : [r() * 6, r() * 6, r() * 6])), a = one(), b = one(); for (const f of [B.union, B.subtract, B.intersect]) assert.deepEqual(G.topology(closed(f(a, b))).degenerate, [], `${i} ${f.name}`); }
});
test('13: a small shape deep inside or far from the faces of a large one', () => { const big = G.sphere(5, 48), v = G.volume(big), small = G.box(.1); close(G.volume(closed(B.intersect(big, small))), .001, 1e-8); close(G.volume(closed(B.subtract(big, small))), v - .001, 1e-4); assert.equal(B.toMesh(B.subtract(small, big)).idx.length, 0); close(G.volume(closed(B.union(small, big))), v, 1e-4); const hollow = B.subtract(big, G.sphere(4, 48)); assert.equal(B.toMesh(B.intersect(hollow, small)).idx.length, 0); });
test('13: one mesh of several parts: overlapping ones are joined first, hollows stay hollow', () => {
  const a = G.box(1), b = G.transform(a, translate([.5, .3, .2])), two = G.merge([a, b]), clean = B.toMesh(B.union(a, b)), r = rng(3);
  for (let i = 0; i < 25; i++) { const c = G.transform(G.box(.4), translate([r() * 1.6 - .6, r() * 1.4 - .6, r() * 1.4 - .6])); for (const f of [B.union, B.subtract, B.intersect]) close(G.volume(closed(f(two, c), f.name)), G.volume(closed(f(clean, c))), 1e-6); }
  close(G.volume(closed(B.intersect(two, G.transform(G.box(.2), translate([-.07, -.3, -.35]))))), .008, 1e-7);
  const inner = G.box(.5); for (let i = 0; i < 36; i += 3) [inner.idx[i], inner.idx[i + 1]] = [inner.idx[i + 1], inner.idx[i]]; const cut = (m) => G.volume(closed(B.intersect(m, G.transform(G.box(2), translate([1, 0, 0]))))); close(cut(G.merge([a, inner])), .4375, 1e-7); close(cut(G.merge([a, inner, G.box(.2)])), .4415, 1e-7); close(cut(G.merge([a, G.transform(a, translate([1.5, 0, 0]))])), 1.5, 1e-7);
  assert.throws(() => B.fromMesh(G.merge([a, G.transform(inner, translate([3, 0, 0]))])), /inside out/);
});
test('13: a shape that runs through itself is refused with that reason', () => {
  const loop = G.tube([[-.05, 0, 0], [-.05, .5, 0], [.05, .5, 0], [.05, 0, 0]], .06, 48, 20); for (const f of [B.union, B.subtract, B.intersect]) assert.throws(() => f(loop, G.box(.3)), /runs through itself/);
  for (const m of [G.tube([[-.2, 0, 0], [-.2, .5, 0], [.2, .5, 0], [.2, 0, 0]], .04, 48, 20), G.sphere(1, 32), B.toMesh(B.union(cube(), cube(2, 2, 0)))]) B.fromMesh(m);
});
test('13: many holes in one plate keep only the triangles they need', () => {
  let m = G.box(2, .1, 2); for (let i = 0; i < 24; i++) m = B.toMesh(B.subtract(m, G.transform(G.cylinder(.08, .3, 32), translate([(i % 5) * .38 - .76, 0, Math.floor(i / 5) * .38 - .76]))));
  const t = G.topology(closed(B.fromMesh(m))); assert.ok(t.closed); assert.ok(t.faces < 24 * 160, t.faces + ' faces'); const hole = 32 / 2 * .08 ** 2 * Math.sin(2 * Math.PI / 32) * .1; close(G.volume(m), .4 - 24 * hole, 2e-6);
  // Flat sides stay flat and keep their pictures
  for (let k = 0; k < m.idx.length / 3; k++) { const i = m.idx[k * 3]; if (m.nor[i * 3 + 1] > .99) for (let c = 0; c < 3; c++) { const j = m.idx[k * 3 + c]; close(m.uv[j * 2], m.pos[j * 3] / 2 + .5, 1e-3); close(m.uv[j * 2 + 1], .5 - m.pos[j * 3 + 2] / 2, 1e-3); } }
});
test('13: a very flat cone whose edge lies in a side of a box', () => { const a = G.box(1, .5, 1); for (const n of [6, 16, 32]) for (const top of [0, .1]) { const b = G.transform(G.cylinder(.25, .02, n, top), compose([-.3, -.5, -.25], [Math.PI / 2, Math.PI / 2, 0])), both = G.volume(closed(B.intersect(a, b))); close(G.volume(closed(B.union(a, b))) + both, G.volume(a) + G.volume(b), 1e-5); close(G.volume(closed(B.subtract(a, b))) + both, G.volume(a), 1e-5); } });

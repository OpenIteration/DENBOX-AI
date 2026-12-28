import test from 'node:test';
import assert from 'node:assert/strict';
import { sub, dot, cross, scale, translate, rotateXYZ, multiply, compose, bary, rng } from '../../scene/math.mjs';
import * as G from '../../scene/mesh.mjs';
const close = (a, b, e = 1e-6) => assert.ok(Math.abs(a - b) <= e, `${a} is not ${b}`);
const arc = [[0, 0, 0], [0, .4, 0], [.3, .6, .1], [.5, .5, .2]];
const shapes = { box: G.box(1, 2, 3), cylinder: G.cylinder(.5, 1, 24), cone: G.cylinder(.5, 1, 24, 0), upturned: G.cylinder(0, 1, 9, .4), sphere: G.sphere(.5, 24, 12), tube: G.tube(arc, .03, 24, 10), taper: G.tube([arc, [[.5, .5, .2], [.7, .4, .3], [.8, 0, 0], [1, 0, 0]]], [.05, .02], 40, 8) };
// Drops the triangles for which the test is true
const without = (m, test) => { const idx = []; for (let t = 0; t < m.idx.length / 3; t++) if (!test(t)) idx.push(...m.idx.slice(t * 3, t * 3 + 3)); return G.mesh(m.pos, m.nor, m.uv, idx); };
// Face and corner normals point the same way
const agrees = (m) => { for (let t = 0; t < m.idx.length / 3; t++) { const [a, b, c] = G.triangle(m, t), n = cross(sub(b, a), sub(c, a)); for (let k = 0; k < 3; k++) { const i = m.idx[t * 3 + k] * 3; if (dot(n, m.nor.slice(i, i + 3)) <= 0) return false; } } return true; };

test('10: shapes are sound, closed and look outward', () => {
  for (const [name, m] of Object.entries(shapes)) { assert.deepEqual(G.validate(m), { ok: true, errors: [] }, name); const t = G.topology(m); assert.ok(t.closed, name); assert.equal(t.components, 1, name); assert.equal(t.vertices - t.edges + t.faces, 2, name); assert.ok(G.volume(m) > 0, name); assert.ok(agrees(m), name); }
  assert.deepEqual(G.bounds(shapes.box).size, [1, 2, 3]); assert.equal(G.volume(shapes.box), 6); assert.equal(G.area(shapes.box), 22); close(G.volume(G.sphere(.5, 128, 64)), Math.PI / 6, 1e-3);
  assert.ok(agrees(G.plane(2, 1, 4, 3))); assert.equal(G.topology(G.plane(1, 1, 4, 3)).boundary.length, 14); assert.throws(() => G.box(-1)); assert.throws(() => G.tube([[0, 0, 0], [0, 0, 0], [0, 0, 0], [0, 0, 0]], 1));
});
test('10: a known mesh keeps size, winding and materials through JSON and back', () => {
  const m = G.merge([G.withMaterial(G.box(1, 2, 3), 'm1'), G.withMaterial(G.transform(G.box(1), translate([4, 0, 0])), 'm2')]);
  const j = JSON.parse(JSON.stringify({ ...m, pos: [...m.pos], nor: [...m.nor], uv: [...m.uv], idx: [...m.idx] })), n = G.mesh(j.pos, j.nor, j.uv, j.idx, j.groups);
  assert.deepEqual(n, m); assert.deepEqual(G.bounds(n).min, [-.5, -1, -1.5]); assert.deepEqual(G.bounds(n).max, [4.5, 1, 1.5]); assert.equal(G.volume(n), 7); assert.deepEqual(G.materials(n), [...Array(12).fill('m1'), ...Array(12).fill('m2')]); assert.equal(G.topology(n).components, 2);
});
test('10: broken numbers are refused with a sentence', () => {
  const bad = (f) => { const m = G.box(); f(m); const v = G.validate(m); assert.equal(v.ok, false); assert.match(v.errors[0], /\.$/); };
  bad((m) => { m.pos[4] = NaN; }); bad((m) => { m.idx[3] = 99; }); bad((m) => { m.idx = m.idx.slice(0, 5); }); bad((m) => { m.uv = m.uv.slice(2); }); bad((m) => { m.groups = [{ start: 0, count: 99, mat: 0 }]; }); bad((m) => { m.groups = [{ start: 0, count: 6, mat: 0 }]; }); bad((m) => { m.pos = [0]; }); assert.equal(G.validate(null).ok, false);
});
test('15: weights mix what the corners carry', () => { const m = G.plane(4, 4), t = G.triangle(m, 0), w = bary([1, 0, 1], ...t); let u = 0, v = 0; for (let k = 0; k < 3; k++) { u += w[k] * m.uv[m.idx[k] * 2]; v += w[k] * m.uv[m.idx[k] * 2 + 1]; } close(u, .75); close(v, .25); });
test('16: mirrored meshes stay right side out', () => {
  for (const [name, m] of Object.entries(shapes)) for (const s of [[-1, 1, 1], [1, -2, 1], [-1, -1, -.5], [-1, -1, 1]]) { const by = multiply(rotateXYZ(.3, .5, .7), scale(s)), n = G.transform(m, by); assert.ok(G.volume(n) > 0, name + s); close(G.volume(n), G.volume(m) * Math.abs(s[0] * s[1] * s[2]), 1e-5); assert.ok(agrees(n), name + s); assert.ok(G.topology(n).closed); }
});
test('16: only faces that look away are hidden', () => {
  const m = G.box(2), eye = [0, 0, 5], seen = (y, more) => G.facing(m, eye, { matrix: rotateXYZ(0, y, 0), ...more }).reduce((a, b) => a + b, 0);
  assert.equal(seen(0), 2); assert.equal(seen(Math.PI / 4), 4); assert.equal(seen(Math.PI), 2); assert.equal(seen(Math.PI / 4, { matrix: multiply(rotateXYZ(0, Math.PI / 4, 0), scale([-1, 1, 1])) }), 4);
  const sheet = G.plane(1), at = (x, double) => [...G.facing(sheet, eye, { matrix: rotateXYZ(x, 0, 0), double })];
  assert.deepEqual(at(Math.PI / 2, false), [1, 1]); assert.deepEqual(at(-Math.PI / 2, false), [0, 0]); assert.deepEqual(at(-Math.PI / 2, true), [1, 1]);
  // Mirroring as a matrix and mirroring the mesh itself agree
  const r = rng(8); for (let i = 0; i < 100; i++) { const by = compose([r(), r(), r()], [r() * 6, r() * 6, r() * 6], [r() + .5, -r() - .5, r() + .5]); assert.deepEqual(G.facing(shapes.sphere, eye, { matrix: by }), G.facing(G.transform(shapes.sphere, by), eye)); }
});
test('28: a cube has no open edge, without one side it has four', () => {
  const whole = G.topology(G.box(2)); assert.equal(whole.boundary.length, 0); assert.equal(whole.edges, 18); assert.equal(whole.vertices, 8); assert.ok(whole.closed);
  const m = without(G.box(2), (t) => t < 2), t = G.topology(m); assert.equal(t.boundary.length, 4); assert.equal(t.loops.length, 1); assert.equal(t.loops[0].length, 4); assert.equal(t.closed, false);
  const two = G.topology(without(G.box(2), (t) => t < 4 && t !== 2 && t !== 3 || t > 9)); assert.equal(two.boundary.length, 6, 'two sides beside each other');
});
test('28: faults are found', () => {
  const b = G.box(2), fin = G.mesh([...b.pos, 5, 5, 5], [...b.nor, 0, 1, 0], [...b.uv, 0, 0], [...b.idx, b.idx[0], b.idx[1], 24]); assert.equal(G.topology(fin).nonManifold.length, 1);
  const thin = G.mesh([0, 0, 0, 1, 0, 0, 2, 0, 0, 0, 1, 0], Array(12).fill(0), Array(8).fill(0), [0, 1, 2, 0, 2, 3, 0, 0, 1]); assert.deepEqual(G.topology(thin).degenerate, [0, 2]);
  const turned = G.clone(b); [turned.idx[0], turned.idx[1]] = [turned.idx[1], turned.idx[0]]; assert.equal(G.topology(turned).flipped.length, 3); assert.equal(G.topology(turned).closed, false);
  assert.equal(G.topology(G.mesh()).closed, false);
});
test('28: a repair is a copy that says what it did', () => {
  const b = without(G.box(2), (t) => t < 2), old = G.clone(b), r = G.repair(b); assert.deepEqual(b, old, 'the original stays'); assert.deepEqual(r.changes, [{ what: 'filled', count: 1 }]); assert.ok(r.after.closed); assert.equal(G.volume(r.mesh), 8); assert.ok(agrees(r.mesh)); assert.equal(r.before.boundary.length, 4); assert.ok(G.validate(r.mesh).ok);
  const mess = G.box(2); [mess.idx[0], mess.idx[1]] = [mess.idx[1], mess.idx[0]]; const f = G.repair(G.mesh(mess.pos, mess.nor, mess.uv, [...mess.idx, 0, 0, 1, 6, 7, 8, 6, 7, 8])); assert.ok(f.after.closed); assert.equal(G.volume(f.mesh), 8);
  const out = G.box(2); for (let i = 0; i < 36; i += 3) [out.idx[i], out.idx[i + 1]] = [out.idx[i + 1], out.idx[i]]; assert.equal(G.volume(out), -8); assert.equal(G.volume(G.repair(out).mesh), 8);
  assert.deepEqual(G.repair(G.box(2)).changes, []); assert.throws(() => { const m = G.box(); m.pos[0] = NaN; G.repair(m); });
  // A side made of a triangle and a line: the middle point goes into the neighbour
  const p = G.box(2), line = G.mesh([...p.pos, ...G.corner(p, 0).map((x, i) => (x + G.corner(p, 1)[i]) / 2)], [...p.nor, 1, 0, 0], [...p.uv, 0, 0], [0, 24, 2, 24, 1, 2, ...p.idx.slice(3), 0, 1, 24]);
  assert.equal(G.topology(line).degenerate.length, 1); const s = G.repair(line); assert.ok(s.after.closed, JSON.stringify(s.changes)); close(G.volume(s.mesh), 8);
});
test('28: a repair leaves things alone that are meant to be open', () => {
  const bowl = without(G.sphere(1, 24, 12), (t) => t >= 264), ring = G.plane(1, 1, 5, 5), holed = without(ring, (t) => t === 24 || t === 25);
  for (const [name, m] of Object.entries({ plane: G.plane(1), grid: G.plane(2, 1, 4, 3), bowl, holed })) { const r = G.repair(m); assert.deepEqual(r.changes, [], name); assert.ok(r.left > 0, name); assert.deepEqual(r.mesh, m, name); }
  // A real hole beside a sheet is filled, the sheet is not
  const both = G.repair(G.merge([without(G.sphere(1, 24, 12), (t) => t === 100), G.transform(G.plane(1), translate([5, 0, 0]))])); assert.deepEqual(both.changes, [{ what: 'filled', count: 1 }, { what: 'left', count: 1 }]); assert.equal(both.after.boundary.length, 4);
  assert.ok(G.repair(without(G.cylinder(.1, 1, 24), (t) => t >= 48)).after.closed, 'a rod without its ends');
});
test('outlines are cut into triangles that all have area', () => {
  const L = [[0, 0, 0], [2, 0, 0], [2, 1, 0], [1, 1, 0], [1, 2, 0], [0, 2, 0]], sum = (p, c) => c.reduce((s, [a, b, d]) => s + cross(sub(p[b], p[a]), sub(p[d], p[a]))[2] / 2, 0); assert.equal(sum(L, G.triangulate(L)), 3);
  const T = [[0, 0, 0], [1, 0, 0], [2, 0, 0], [3, 0, 0], [0, 3, 0], [0, 2, 0], [0, 1, 0]], c = G.triangulate(T); assert.equal(c.length, 5); close(sum(T, c), 4.5); assert.ok(c.every(([a, b, d]) => cross(sub(T[b], T[a]), sub(T[d], T[a]))[2] > 0));
  assert.equal(G.triangulate([[0, 0, 0], [1, 0, 0], [2, 0, 0]]), null);
});
test('new normals keep edges sharp and curves round', () => { const b = G.normals(G.box(1)); assert.equal(b.pos.length / 3, 24); assert.ok(agrees(b)); const s = G.normals(G.sphere(1, 32, 16)); for (let i = 0; i < s.pos.length; i += 3) assert.ok(dot(s.pos.slice(i, i + 3), s.nor.slice(i, i + 3)) > .99); });
// The normals of the first triangles, corner by corner
const normalsOf = (m, n) => Array.from({ length: n * 3 }, (_, k) => [...m.nor.slice(m.idx[k] * 3, m.idx[k] * 3 + 3)]);
const faceted = (m) => { const pos = [], nor = [], uv = []; for (let t = 0; t < m.idx.length / 3; t++) { const [a, b, c] = G.triangle(m, t), n = cross(sub(b, a), sub(c, a)), l = Math.hypot(...n); for (const p of [a, b, c]) { pos.push(...p); nor.push(...n.map((x) => x / l)); uv.push(0, 0); } } return G.mesh(pos, nor, uv, pos.length ? Array.from({ length: pos.length / 3 }, (_, i) => i) : []); };
test('28: filling a hole leaves the look of all other faces as it was', () => {
  for (const [name, m] of Object.entries({ ball: G.sphere(1, 8), rod: G.cylinder(.5, 1, 8), flat: faceted(G.sphere(1, 24, 12)), edged: faceted(G.cylinder(.5, 1, 12)) })) { const open = without(m, (t) => t === 9), r = G.repair(open), n = open.idx.length / 3; assert.deepEqual(r.changes, [{ what: 'filled', count: 1 }], name); assert.ok(r.after.closed); assert.deepEqual([...r.mesh.idx.slice(0, n * 3)], [...open.idx]); assert.deepEqual(normalsOf(r.mesh, n), normalsOf(open, n), name); assert.ok(agrees(r.mesh), name); }
  // Turned faces get their normals turned with them
  const b = G.sphere(1, 12); for (let i = 0; i < b.idx.length; i += 3) [b.idx[i], b.idx[i + 1]] = [b.idx[i + 1], b.idx[i]]; const inward = { ...b, nor: b.nor.map((x) => -x) }; for (const m of [b, inward]) { const r = G.repair(m); assert.ok(G.volume(r.mesh) > 0); assert.ok(agrees(r.mesh)); }
});
test('28: a hollow thing that is inside out is put right with its hollow', () => {
  const inv = (m) => { const o = G.clone(m); for (let i = 0; i < o.idx.length; i += 3) [o.idx[i], o.idx[i + 1]] = [o.idx[i + 1], o.idx[i]]; return o; }, hollow = G.merge([G.box(1), inv(G.box(.5))]);
  close(G.volume(hollow), .875); close(G.volume(G.repair(inv(hollow)).mesh), .875); assert.deepEqual(G.repair(hollow).changes, []);
  const ball = G.merge([G.sphere(1, 24, 12), inv(G.sphere(.5, 24, 12))]), r = G.repair(without(inv(ball), (t) => t === 100)); assert.ok(r.after.closed); close(G.volume(r.mesh), G.volume(ball), 1e-5);
  const three = G.merge([hollow, G.box(.2), G.transform(G.box(1), translate([3, 0, 0]))]); close(G.volume(G.repair(inv(three)).mesh), 1.883); assert.deepEqual(G.repair(three).changes, []); close(G.volume(G.repair(G.merge([G.box(1), G.transform(inv(G.box(1)), translate([3, 0, 0]))])).mesh), 2);
});
test('28: a sheet with a front and a back keeps both', () => {
  const p = G.plane(1, 1, 4, 4), back = G.clone(p); for (let i = 0; i < back.idx.length; i += 3) [back.idx[i], back.idx[i + 1]] = [back.idx[i + 1], back.idx[i]]; const two = G.merge([p, back]), r = G.repair(two), seen = (m, y) => G.facing(m, [0, y, 0]).reduce((a, b) => a + b, 0);
  assert.deepEqual(r.changes, []); assert.equal(seen(r.mesh, 5), 32); assert.equal(seen(r.mesh, -5), 32); assert.deepEqual(G.repair(G.merge([p, back, p])).changes.map((c) => [c.what, c.count]), [['duplicate', 32]]);
});
test('28: lines between faces are joined in any order', () => {
  // The long edge A B of a body meets a side with the points A N M B
  const pos = [0, 0, 0, 3, 0, 0, 1, 0, 0, 2, 0, 0, 1, 2, 0, 1, 1, 2], [A, B, N, Q, C, D] = [0, 1, 2, 3, 4, 5], body = [A, C, B, A, D, C, B, C, D, A, N, D, N, Q, D, Q, B, D], lines = [[A, B, Q], [A, Q, N]];
  for (const l of [lines, [...lines].reverse()]) { const m = G.mesh(pos, Array(18).fill(0), Array(12).fill(0), [...body, ...l.flat()]); assert.equal(G.topology(m).boundary.length, 0); const r = G.repair(m); assert.deepEqual(r.changes, [{ what: 'degenerate', count: 2 }, { what: 'split', count: 2 }]); assert.ok(r.after.closed); close(G.volume(r.mesh), 2); }
});
test('10: a rod whose curve has a piece without length', () => { const o = [0, 0, 0], dot0 = [o, o, o, o], up = [[0, 0, 0], [0, .1, 0], [0, .2, 0], [0, .3, 0]], end = Array(4).fill([0, .3, 0]); for (const c of [[dot0, up], [up, end], [dot0, up, end]]) { const m = G.tube(c, .01, 16, 8); assert.deepEqual(m, G.tube(up, .01, 16, 8)); assert.ok(G.topology(m).closed); } assert.throws(() => G.tube([dot0, dot0], .01), /no length/); });
test('28: a hole does not vanish and one turned face counts as one', () => {
  const open = without(G.box(2), (t) => t < 2); for (let k = 0; k < 10; k++) { const m = G.clone(open); [m.idx[k * 3], m.idx[k * 3 + 1]] = [m.idx[k * 3 + 1], m.idx[k * 3]]; const t = G.topology(m); assert.deepEqual(t.loops.map((l) => l.length), [4], 'face ' + k); assert.deepEqual(t.turned, [k]); const r = G.repair(m); assert.ok(r.after.closed); close(G.volume(r.mesh), 8); }
  assert.deepEqual(G.topology(G.box(2)).turned, []);
});
test('28: a loose face on the edge of a closed shape is offered to be taken off, open sheets that meet are not', () => {
  const b = G.box(2), fin = G.mesh([...b.pos, 5, 5, 5], [...b.nor, 0, 1, 0], [...b.uv, 0, 0], [...b.idx, b.idx[0], b.idx[1], 24]), r = G.repair(fin); assert.deepEqual(r.changes, [{ what: 'fin', count: 1 }]); assert.ok(r.after.closed); close(G.volume(r.mesh), 8); assert.equal(r.before.nonManifold.length, 1);
  const three = G.merge([0, 2, 4].map((a) => G.transform(G.transform(G.plane(1), translate([.5, 0, 0])), rotateXYZ(0, 0, a)))); assert.equal(G.topology(three).nonManifold.length, 1); assert.deepEqual(G.repair(three).changes, []);
});

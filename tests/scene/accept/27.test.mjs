// Cutting space in two: every polygon lies in front of a plane, behind it, across it or in it, within a tolerance that has a name.
// The slice tool is built on this, and the depth of the tree has a limit.
// Run: node --test tests/scene/accept/27.test.mjs
// Expected numbers come from geometry. Shapes, areas, volumes and sides are worked out here, not by the engine.
// slice, fromMesh, toMesh, union, subtract and intersect are called by name, as are TOLERANCE, LIMITS and build(polys, {depth}), the tolerance, the bounds
// and the tree of bsp.mjs. A rename there fails here with a message, it is never passed over.
import test, { before, after } from 'node:test';
import assert from 'node:assert/strict';
import { createServer } from 'node:http';
import { spawn } from 'node:child_process';
import { mkdtemp, readFile, rm } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { dirname, extname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { inflateSync } from 'node:zlib';

const root = resolve(dirname(fileURLToPath(import.meta.url)), '../../..');
const engine = async (name, ...wants) => {
  let m; try { m = await import(join(root, 'scene', name)); } catch (e) { assert.fail(`scene/${name} is missing or does not load: ${e.message}`); }
  for (const w of wants) assert.equal(typeof m[w], 'function', `scene/${name} has no function ${w}`);
  return m;
};
const bsp = (...more) => engine('bsp.mjs', 'slice', 'fromMesh', 'toMesh', 'union', 'subtract', 'intersect', ...more);
const near = (a, b, e, what) => assert.ok(Number.isFinite(a) && Math.abs(a - b) <= e, `${what}: ${a}, expected ${b} within ${e}`);
const refused = (f, what) => { let e = null; try { f(); } catch (x) { e = x; } assert.ok(e, what + ' was accepted'); assert.ok(e.constructor === Error, `${what} crashed instead of being refused: ${e.name}: ${e.message}`); assert.match(e.message, /\w+ \w+ \w+/, what + ': no sentence that says why'); return e.message; };

// ---- Shapes and measures made here
const sub = (a, b) => a.map((x, i) => x - b[i]), dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2], cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]], size = (a) => Math.hypot(...a), unit = (a) => a.map((x) => x / size(a));
let seed = 27; const random = () => { seed = seed * 48271 % 2147483647; return seed / 2147483647; }, some = () => unit([random() - .5, random() - .5, random() - .5]);
const meshOf = (faces, mat = () => 0) => { // planar convex faces, counter-clockwise from outside
  const pos = [], nor = [], uv = [], idx = [], groups = [];
  faces.forEach((f, q) => { const k = pos.length / 3, n = unit(cross(sub(f[1], f[0]), sub(f[2], f[0]))); f.forEach((p, i) => { pos.push(...p); nor.push(...n); uv.push(+(i === 1 || i === 2), +(i > 1)); }); groups.push({ start: idx.length, count: (f.length - 2) * 3, mat: mat(q) }); for (let i = 1; i < f.length - 1; i++) idx.push(k, k + i, k + i + 1); });
  return { pos: Float32Array.from(pos), nor: Float32Array.from(nor), uv: Float32Array.from(uv), idx: Uint32Array.from(idx), groups };
};
const block = (lo, hi, turn = (p) => p, mat) => { const c = (i) => turn([i & 1 ? hi[0] : lo[0], i & 2 ? hi[1] : lo[1], i & 4 ? hi[2] : lo[2]]); return meshOf([[0, 4, 6, 2], [1, 3, 7, 5], [0, 1, 5, 4], [2, 6, 7, 3], [0, 2, 3, 1], [4, 5, 7, 6]].map((f) => f.map(c)), mat); };
const cube = (s = 2, at = [0, 0, 0], turn) => block(at.map((x) => x - s / 2), at.map((x) => x + s / 2), turn);
const prism = (r, h, n) => { const ring = (y) => Array.from({ length: n }, (_, i) => [r * Math.cos(2 * Math.PI * i / n), y, -r * Math.sin(2 * Math.PI * i / n)]), a = ring(-h / 2), b = ring(h / 2); return meshOf([[...a].reverse(), b, ...a.map((p, i) => [p, a[(i + 1) % n], b[(i + 1) % n], b[i]])]); };
const ball = (r, n, k, at = [0, 0, 0]) => { const p = (i, j) => { const u = 2 * Math.PI * (i % n) / n, v = Math.PI * j / k, s = j % k ? Math.sin(v) : 0; return [at[0] + r * s * Math.cos(u), at[1] + r * Math.cos(v), at[2] - r * s * Math.sin(u)]; }, f = []; for (let j = 0; j < k; j++) for (let i = 0; i < n; i++) f.push(j === 0 ? [p(0, 0), p(i, 1), p(i + 1, 1)] : j === k - 1 ? [p(i, j), p(0, k), p(i + 1, j)] : [p(i, j), p(i, j + 1), p(i + 1, j + 1), p(i + 1, j)]); return meshOf(f); };
const join2 = (a, b) => ({ pos: Float32Array.from([...a.pos, ...b.pos]), nor: Float32Array.from([...a.nor, ...b.nor]), uv: Float32Array.from([...a.uv, ...b.uv]), idx: Uint32Array.from([...a.idx, ...[...b.idx].map((i) => i + a.pos.length / 3)]), groups: [{ start: 0, count: a.idx.length + b.idx.length, mat: 0 }] });
const inward = (m) => ({ ...m, nor: m.nor.map((x) => -x), idx: Uint32Array.from(m.idx, (_, i) => m.idx[i % 3 ? i - i % 3 + 3 - i % 3 : i]) });
const spin = (axis, angle) => { const [x, y, z] = unit(axis), c = Math.cos(angle), s = Math.sin(angle), t = 1 - c; return (p) => [(t * x * x + c) * p[0] + (t * x * y - s * z) * p[1] + (t * x * z + s * y) * p[2], (t * x * y + s * z) * p[0] + (t * y * y + c) * p[1] + (t * y * z - s * x) * p[2], (t * x * z - s * y) * p[0] + (t * y * z + s * x) * p[1] + (t * z * z + c) * p[2]]; };
const corners = (m) => Array.from({ length: m.idx.length / 3 }, (_, t) => [0, 1, 2].map((k) => { const j = m.idx[t * 3 + k] * 3; return [m.pos[j], m.pos[j + 1], m.pos[j + 2]]; }));
const places = (q) => { const l = Array.isArray(q) ? q : q?.v; assert.ok(Array.isArray(l) && l.length > 2, 'slice gave something that is not a polygon: ' + JSON.stringify(q)?.slice(0, 120)); return l.map((a) => a.p || a); };
// The face of a polygon as a vector: direction of the front, length = area
const facing = (p) => { let s = [0, 0, 0]; for (let i = 1; i < p.length - 1; i++) { const c = cross(sub(p[i], p[0]), sub(p[i + 1], p[0])); s = s.map((x, k) => x + c[k] / 2); } return s; };
const areaOf = (list) => list.reduce((s, p) => s + size(facing(p)), 0);
// Volume between polygons and a place o. With o on the cutting plane the open side adds nothing, so this is the volume of a half.
const volumeFrom = (list, o) => list.reduce((s, p) => { for (let i = 1; i < p.length - 1; i++) s += dot(sub(p[0], o), cross(sub(p[i], o), sub(p[i + 1], o))) / 6; return s; }, 0);
const around = (l) => l.reduce((s, p, i) => s + size(sub(l[(i + 1) % l.length], p)), 0);
const counts = (r) => [r.front.length, r.back.length, r.coplanar.length];
const reach = (m) => m.pos.reduce((s, x) => Math.max(s, Math.abs(x)), 0);
const UP = { n: [0, 1, 0], d: 0 };
/** What a cut must give, worked out here one triangle at a time. null when a corner lies so near the edge of the tolerance that either answer is right. */
function expected(P, n, d, eps) {
  const r = { counts: [0, 0, 0], crossing: 0, front: [], back: [] };
  for (const t of P) {
    const h = t.map((p) => dot(n, p) - d); if (h.some((x) => Math.abs(x) > eps * .3 && Math.abs(x) < eps * 3)) return null; const s = h.map((x) => x > eps ? 1 : x < -eps ? -1 : 0), up = s.includes(1), down = s.includes(-1); if (!up && !down) { r.counts[2]++; continue; } if (up && down) r.crossing++;
    for (const [way, has, k, list] of [[1, up, 0, r.front], [-1, down, 1, r.back]]) { if (!has) continue; r.counts[k]++; const l = []; t.forEach((p, i) => { const j = (i + 1) % 3, q = t[j]; if (s[i] * way >= 0) l.push(p); if (s[i] * s[j] < 0) l.push(p.map((x, a) => x + (q[a] - x) * h[i] / (h[i] - h[j]))); }); list.push(l); }
  }
  return r;
}
/** Edges that are not used as often one way as the other, by place. 0 means closed. */
const gaps = (m) => { const at = (p) => p.map((x) => Math.round(x * 1e4) + 0).join(), sums = new Map(); for (const t of corners(m)) for (let i = 0; i < 3; i++) { const a = at(t[i]), b = at(t[(i + 1) % 3]), k = a < b ? a + '|' + b : b + '|' + a; sums.set(k, (sums.get(k) || 0) + (a < b ? 1 : a === b ? 0 : -1)); } return [...sums.values()].filter(Boolean).length; };

test('27 one polygon: in front, behind, across, on the plane, and only touching it', async () => {
  const B = await bsp(), tri = (a, b, c) => meshOf([[a, b, c]]);
  for (const [what, t, want] of [
    ['in front', [[0, 1, 0], [1, 1, 0], [0, 2, 1]], [1, 0, 0]], ['behind', [[0, -1, 0], [1, -1, 0], [0, -2, 1]], [0, 1, 0]], ['across', [[0, -1, 0], [4, -1, 0], [0, 3, 0]], [1, 1, 0]],
    ['on it, facing along', [[0, 0, 0], [0, 0, 1], [1, 0, 0]], [0, 0, 1]], ['on it, facing against', [[0, 0, 0], [1, 0, 0], [0, 0, 1]], [0, 0, 1]],
    ['in front, one corner on it', [[0, 0, 0], [1, 1, 0], [0, 1, 1]], [1, 0, 0]], ['behind, one corner on it', [[0, 0, 0], [1, -1, 0], [0, -1, 1]], [0, 1, 0]], ['in front, one side on it', [[0, 0, 0], [1, 0, 0], [0, 1, 0]], [1, 0, 0]], ['behind, one side on it', [[0, 0, 0], [1, 0, 0], [0, -1, 0]], [0, 1, 0]],
    ['across, through a corner', [[0, 0, 0], [2, -2, 0], [2, 2, 0]], [1, 1, 0]]]) {
    for (const turn of [0, 1, 2]) { const m = tri(...t.map((_, i) => t[(i + turn) % 3])), r = B.slice(m, UP); assert.deepEqual(counts(r), want, `${what}: [front, back, coplanar]`); near(areaOf([...r.front, ...r.back, ...r.coplanar].map(places)), areaOf([t]), 1e-9, what + ': area is kept'); }
  }
  // (0,-1) (4,-1) (0,3): the side x = 0 meets y = 0 at (0,0), the long side at (3,0). Above lies a triangle of area 4.5, below one of 3.5.
  const r = B.slice(tri([0, -1, 0], [4, -1, 0], [0, 3, 0]), UP), up = places(r.front[0]), down = places(r.back[0]); assert.equal(up.length, 3); assert.equal(down.length, 4); near(areaOf([up]), 4.5, 1e-9, 'part in front'); near(areaOf([down]), 3.5, 1e-9, 'part behind');
  for (const p of [[0, 0, 0], [3, 0, 0]]) for (const [n, l] of [['front', up], ['back', down]]) assert.ok(l.some((q) => size(sub(q, p)) < 1e-9), `the ${n} part has no corner at ${p}`);
  for (const p of [up, down]) assert.ok(facing(p)[2] > 0, 'a part was turned over');
  // The new corners carry what lies between: uv (0,0) (1,0) (1,1) at the three corners gives (.25,.25) and (1,.25), a quarter along each side
  const at = r.front[0].v; assert.ok(at?.[0]?.uv, 'the parts lost their uv'); for (const [p, uv] of [[[0, 0, 0], [.25, .25]], [[3, 0, 0], [1, .25]]]) { const c = at.find((a) => size(sub(a.p, p)) < 1e-9); near(c.uv[0], uv[0], 1e-6, 'u at ' + p); near(c.uv[1], uv[1], 1e-6, 'v at ' + p); near(c.n[2], 1, 1e-6, 'normal at ' + p); }
});
test('27 a cube of side 2: every kind of polygon at once, on all axes and from both sides', async () => {
  const B = await bsp();
  for (let k = 0; k < 3; k++) for (const way of [1, -1]) for (const long of [1, 7.5]) {
    const n = [0, 0, 0]; n[k] = way * long; const cut = (d) => B.slice(cube(), { n, d: d * long }), what = `axis ${'xyz'[k]} ${way} length ${long}`;
    for (const [d, want] of [[-1.5, [12, 0, 0]], [-1, [10, 0, 2]], [0, [10, 10, 0]], [1, [0, 10, 2]], [1.5, [0, 12, 0]]]) assert.deepEqual(counts(cut(d)), want, `${what}, plane at ${d}`);
    const r = cut(.5), f = r.front.map(places), b = r.back.map(places), o = [0, 0, 0]; o[k] = way * .5;
    assert.equal(r.outline.length, 1, what); near(around(r.outline[0]), 8, 1e-6, what + ' length of the outline'); near(size(facing(r.outline[0])), 4, 1e-6, what + ' inside the outline'); for (const p of r.outline[0]) near(p[k], way * .5, 1e-6, what + ' outline on the plane');
    near(volumeFrom(f, o), 2, 1e-6, what + ' volume in front'); near(volumeFrom(b, o), 6, 1e-6, what + ' volume behind'); near(areaOf(f), 8, 1e-6, what + ' area in front'); near(areaOf(b), 16, 1e-6, what + ' area behind');
  }
});
test('27 slices of known shape: hexagon, tilted prism, hollow, two parts, open sheet, materials', async () => {
  const B = await bsp(), only = (r, n, what) => { assert.equal(r.outline.length, n, what + ': closed outlines'); return r.outline.map((l) => size(facing(l))); };
  // A cube of side 2 across its long diagonal: a regular hexagon with sides of the square root of 2
  const hex = B.slice(cube(), { n: [1, 1, 1], d: 0 }); near(only(hex, 1, 'hexagon')[0], 3 * Math.sqrt(3), 1e-6, 'hexagon area'); near(around(hex.outline[0]), 6 * Math.SQRT2, 1e-6, 'hexagon length');
  const flat = 24 / 2 * Math.sin(2 * Math.PI / 24) * .25, tilt = .3; near(only(B.slice(prism(.5, 2, 24), { n: [Math.sin(tilt), Math.cos(tilt), 0], d: .1 }), 1, 'prism')[0], flat / Math.cos(tilt), 1e-6, 'a tilted cut through a round bar');
  const hollow = join2(cube(4), inward(cube(2))), h = B.slice(hollow, { n: [0, 0, 1], d: .25 }); assert.deepEqual(only(h, 2, 'hollow cube').map((x) => Math.round(x * 1e6) / 1e6).sort((a, b) => a - b), [4, 16]); assert.ok(dot(facing(h.outline[0]), facing(h.outline[1])) < 0, 'the hole does not run the other way round'); near(h.area, 12, 1e-6, 'area without the hole'); assert.equal(B.slice(hollow, { n: [0, 0, 1], d: 1.5 }).outline.length, 1, 'above the hollow');
  assert.deepEqual(only(B.slice(join2(cube(1, [-2, 0, 0]), cube(1, [2, 0, 0])), UP), 2, 'two cubes').map((x) => +x.toFixed(6)), [1, 1]);
  const sheet = B.slice(meshOf([[[-.5, 0, .5], [.5, 0, .5], [.5, 0, -.5], [-.5, 0, -.5]]]), { n: [1, 0, 0], d: .2 }); assert.equal(sheet.outline.length, 0, 'an open sheet has no closed outline'); assert.ok(sheet.lines?.length === 1, 'the line across an open sheet is not given'); near(sheet.lines[0].slice(1).reduce((s, p, i) => s + size(sub(p, sheet.lines[0][i])), 0), 1, 1e-6, 'length of the line across a sheet of 1');
  const six = B.slice(block([-1, -1, -1], [1, 1, 1], undefined, (i) => 'm' + i), { n: [1, 0, 0], d: .3 }), mats = (l) => [...new Set(l.map((q) => q.mat))].sort().join(); assert.equal(mats(six.front), 'm1,m2,m3,m4,m5', 'materials in front'); assert.equal(mats(six.back), 'm0,m2,m3,m4,m5', 'materials behind');
});
test('27 any plane through any shape: sides are right, nothing is lost, outlines close', async () => {
  const B = await bsp(), hollow = join2(ball(1, 20, 12), inward(ball(.6, 14, 8, [.1, .1, 0]))); let judged = 0;
  for (let i = 0; i < 300; i++) {
    const m = [cube(1.4, [0, 0, 0], spin(some(), random() * 6)), ball(1, 18, 10), hollow, prism(.6, 1.6, 9)][i % 4], P = corners(m), n = some(), through = P[Math.floor(random() * P.length)];
    // Every third plane goes exactly through a corner of the shape
    const d = i % 3 ? (random() - .5) * 1.2 : dot(n, through[0]), what = `cut ${i}`, r = B.slice(m, { n, d }), eps = reach(m) * 4e-6, side = (p) => dot(n, p) - d, f = r.front.map(places), b = r.back.map(places), c = r.coplanar.map(places);
    for (const p of f.flat()) assert.ok(side(p) >= -eps, `${what}: a corner of a front part lies ${-side(p)} behind`); for (const p of b.flat()) assert.ok(side(p) <= eps, `${what}: a corner of a back part lies ${side(p)} in front`); for (const p of [...c.flat(), ...r.outline.flat()]) assert.ok(Math.abs(side(p)) <= eps, what + ': off the plane');
    near(areaOf([...f, ...b, ...c]), areaOf(P), 1e-6, what + ' whole area'); const o = n.map((x) => x * d); near(volumeFrom([...f, ...b, ...c], o), volumeFrom(P, [0, 0, 0]), 1e-5, what + ' whole volume');
    assert.equal(r.lines?.length ?? 0, 0, what + ': the outline of a closed shape is open');
    const e = expected(P, n, d, reach(m) * B.TOLERANCE); if (e) { judged++; assert.deepEqual([...counts(r), r.crossing], [...e.counts, e.crossing], what + ': front, back, on it, crossing'); near(areaOf(f), areaOf(e.front), 1e-5, what + ' area in front'); near(areaOf(b), areaOf(e.back), 1e-5, what + ' area behind'); }
    // A closed surface has no direction left over: the lid that closes the front parts faces against n, so they face along n by its area
    const lid = (e?.front ?? f).reduce((s, p) => s + dot(facing(p), n), 0), got = Math.abs(r.outline.reduce((s, l) => s + dot(facing(l), n), 0)); near(got, lid, 2e-5, what + ' area inside the outline'); near(r.area, lid, 2e-5, what + ' area as told');
  }
  assert.ok(judged > 250, `only ${judged} of 300 cuts could be compared with the count made here`);
});
test('27 tolerance: named, and the same share of small and large shapes', async () => {
  const B = await bsp(), T = B.TOLERANCE; assert.ok(Number.isFinite(T) && T > 0 && T <= 1e-4, 'bsp.mjs has no clear TOLERANCE between 0 and 0.0001: ' + T);
  for (const s of [.001, 1, 1000]) { // a sheet that reaches s from the middle
    const m = meshOf([[[-s, 0, s], [s, 0, s], [s, 0, -s], [-s, 0, -s]]]), k = reach(m);
    for (const x of [0, .5, -.5]) assert.deepEqual(counts(B.slice(m, { n: [0, 1, 0], d: x * T * k })), [0, 0, 2], `size ${s}, ${x} of the tolerance away: on the plane`);
    assert.deepEqual(counts(B.slice(m, { n: [0, 1, 0], d: 3 * T * k })), [0, 2, 0], `size ${s}, 3 tolerances behind`); assert.deepEqual(counts(B.slice(m, { n: [0, 1, 0], d: -3 * T * k })), [2, 0, 0], `size ${s}, 3 tolerances in front`);
    // A corner that is almost on the plane makes no sliver and no gap
    const c = B.slice(cube(s), { n: [0, 1, 0], d: s / 2 * (1 - T / 2) }); assert.deepEqual(counts(c), [0, 10, 2], `size ${s}: a plane within the tolerance of the top`);
  }
});
test('27 the tree: every polygon lies on its side of every plane above it, and none is lost', async () => {
  const B = await bsp('build');
  for (const [what, m] of [['cube', cube()], ['two cubes with faces in one plane', join2(cube(1), cube(1, [1.5, 0, 0]))], ['ball', ball(1, 16, 10)], ['hollow ball', join2(ball(1, 16, 10), inward(ball(.5, 12, 8)))]]) {
    const stats = {}, tree = B.build(B.fromMesh(m).polys, { stats }), all = []; let nodes = 0, deepest = 0; const eps = reach(m) * 4e-6, stack = [[tree, [], 1]];
    while (stack.length) { const [t, above, deep] = stack.pop(); if (!t) continue; nodes++; deepest = Math.max(deepest, deep); const { n, d } = t.plane; near(size(n), 1, 1e-9, what + ': plane direction'); assert.ok(t.on.length, what + ': a node without polygons');
      for (const q of t.on) { const p = places(q); all.push(p); for (const x of p) { near(dot(n, x), d, eps, what + ': a coplanar polygon off its plane'); for (const [a, s] of above) assert.ok(s * (dot(a.n, x) - a.d) >= -eps, `${what}: a polygon on the wrong side`); } }
      stack.push([t.front, [...above, [t.plane, 1]], deep + 1], [t.back, [...above, [t.plane, -1]], deep + 1]); }
    near(areaOf(all), areaOf(corners(m)), 1e-6, what + ': area in the tree'); near(volumeFrom(all, [0, 0, 0]), volumeFrom(corners(m), [0, 0, 0]), 1e-6, what + ': volume in the tree'); assert.equal(stats.nodes, nodes, what + ': nodes told'); assert.equal(stats.depth, deepest, what + ': depth told');
    if (what === 'cube') { assert.equal(nodes, 6, 'a cube has six planes'); assert.ok(all.length === 12, 'a cube needs no cut'); }
  }
});
test('27 solid editing with the tree: coplanar, touching and crossing faces give the right solids', async () => {
  const B = await bsp(), check = (s, vol, area, what) => { const m = B.toMesh(s); near(m.idx.length ? volumeFrom(corners(m), [0, 0, 0]) : 0, vol, 1e-6, what + ' volume'); near(areaOf(corners(m)), area, 1e-5, what + ' surface'); assert.equal(gaps(m), 0, what + ': edges that do not close'); };
  // Volume of the shared box, then the surface of the shared part, of both joined, and of the first less the second (each cube has 24)
  for (const [what, at, shared, both, all, less] of [['same place', [0, 0, 0], 8, 24, 24, 0], ['shifted, four faces coplanar', [1, 0, 0], 4, 16, 32, 16], ['shifted on two axes', [1, 1, 0], 2, 10, 38, 22], ['shifted on all axes', [1, 1, 1], 1, 6, 42, 24], ['sharing one face', [2, 0, 0], 0, 0, 40, 24], ['sharing part of a face', [2, 1, .5], 0, 0, 45, 24], ['apart', [3, 0, 0], 0, 0, 48, 24]]) {
    const a = cube(), b = cube(2, at); check(B.intersect(a, b), shared, both, what + ', shared'); check(B.union(a, b), 16 - shared, all, what + ', joined'); check(B.subtract(a, b), 8 - shared, less, what + ', cut');
  }
  // A slanted face, x + y + z = 2, takes a corner with three edges of 1 off the cube: volume 1/6, three half squares, and a triangle with sides of the square root of 2
  const far = 2 / Math.sqrt(3), slant = block([-4, far, -4], [4, far + 8, 4], spin([1, 0, -1], Math.acos(1 / Math.sqrt(3)))), face = Math.sqrt(3) / 2;
  check(B.subtract(cube(), slant), 8 - 1 / 6, 24 - 1.5 + face, 'corner taken off'); check(B.intersect(cube(), slant), 1 / 6, 1.5 + face, 'the corner itself');
});
test('27 recursion bound: a stated limit that holds, and very deep shapes never overflow the stack', async () => {
  const B = await bsp('build'), L = B.LIMITS; assert.ok(L, 'bsp.mjs has no LIMITS'); for (const k of ['depth', 'polygons', 'triangles']) assert.ok(Number.isInteger(L[k]) && L[k] > 0 && L[k] <= 1e7, `LIMITS.${k} is not a clear bound: ${L[k]}`);
  // A many-sided bar: all of it lies behind every face, so the tree has one level for each of its n + 2 planes
  const bar = B.fromMesh(prism(1, 1, 40)).polys, stats = {}; B.build(bar, { stats }); assert.equal(stats.depth, 42, 'levels of a 40-sided bar'); B.build(bar, { depth: 42 }); refused(() => B.build(bar, { depth: 41 }), 'a tree deeper than the bound');
  refused(() => B.build(B.fromMesh(join2(cube(), cube(2, [1, 1, 1]))).polys, { polygons: 24 }), 'more polygons than the bound');
  const over = ball(1, 200, Math.ceil(L.triangles / 400) + 2); assert.ok(over.idx.length / 3 > L.triangles); refused(() => B.union(over, cube()), 'a solid with more triangles than the bound');
  const sides = Math.min(4900, Math.floor((L.triangles + 4) / 4)), deep = prism(1, 1, sides), want = sides / 2 * Math.sin(2 * Math.PI / sides); // volume of the bar
  let m = null; try { m = B.toMesh(B.intersect(deep, cube(1.8))); } catch (e) { assert.ok(e.constructor === Error, `${sides} levels crashed: ${e.name}: ${e.message}`); assert.match(e.message, /\w+ \w+ \w+/); assert.ok(sides + 2 > L.depth, `${sides + 2} levels are within the stated bound of ${L.depth} but were refused: ${e.message}`); }
  // Height 1, and the square of 1.8 takes four caps off the circle beyond .9
  if (m) { const cap = Math.acos(.9) - .9 * Math.sqrt(1 - .81); near(volumeFrom(corners(m), [0, 0, 0]), want - 4 * cap, 1e-4, `a bar with ${sides} sides, cut square`); }
  // Cutting solids may look at the near faces only, so the whole bar also goes into one tree: a level for each plane, as many as the bound allows
  const all = {}, planes = sides + 2; assert.ok(planes <= L.depth, 'the bar is deeper than the bound'); B.build(B.fromMesh(deep).polys, { stats: all }); assert.equal(all.depth, planes, `levels of a ${sides}-sided bar`);
  const r = B.slice(deep, { n: [0, 1, 0], d: .1 }); assert.equal(r.outline.length, 1); near(size(facing(r.outline[0])), want, 1e-5, `a slice through ${sides} sides`);
});
test('27 what cannot be cut is refused with a sentence, and nothing given is changed', async () => {
  const B = await bsp(), m = cube(), was = JSON.stringify([m.pos, m.nor, m.uv, m.idx, m.groups].map((x) => [...x])), plane = { n: [0, 3, 0], d: .5 }, broken = (f) => { const x = cube(); f(x); return x; };
  for (const [what, p] of [['no plane', undefined], ['null', null], ['an empty plane', {}], ['a plane without direction', { n: [0, 0, 0], d: 0 }], ['a direction that is not a number', { n: [NaN, 1, 0], d: 0 }], ['an endless direction', { n: [Infinity, 0, 0], d: 0 }], ['no distance', { n: [0, 1, 0] }], ['a distance that is not a number', { n: [0, 1, 0], d: NaN }], ['a direction with two numbers', { n: [0, 1], d: 0 }], ['words', { n: ['0', '1', '0'], d: '0' }]]) refused(() => B.slice(m, p), what);
  refused(() => B.slice(broken((x) => { x.pos[4] = NaN; }), UP), 'a mesh with a place that is not a number'); refused(() => B.slice(broken((x) => { x.idx[5] = 9999; }), UP), 'a mesh with a corner that does not exist');
  const gap = cube(); gap.idx = gap.idx.slice(6); gap.groups = [{ start: 0, count: 30, mat: 0 }]; assert.match(refused(() => B.fromMesh(gap), 'an open solid'), /open|closed|hole/i); refused(() => B.fromMesh(inward(cube())), 'a solid inside out');
  const nothing = B.slice(meshOf([]), UP); assert.deepEqual([...counts(nothing), nothing.outline.length], [0, 0, 0, 0], 'an empty mesh');
  B.slice(m, plane); B.subtract(m, cube(2, [1, 0, 0])); assert.equal(JSON.stringify([m.pos, m.nor, m.uv, m.idx, m.groups].map((x) => [...x])), was, 'the mesh was changed'); assert.deepEqual(plane, { n: [0, 3, 0], d: .5 }, 'the plane was changed');
});

const CSP = "default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self' blob: data:; connect-src 'self'";
const pages = {
  '/ui.html': ['text/html', '<!doctype html><html lang=en><meta charset=utf-8><link rel=stylesheet href=/scene/scene.css><link rel=stylesheet href=/a.css><div id=root></div><script type=module src=/ui.mjs></script>'],
  '/a.css': ['text/css', 'html,body{margin:0;height:100%}#c{display:block;width:400px;height:400px}#root{height:100vh}body{--bg:#fbf8f1;--side:#f0eadd;--card:#fff;--text:#1e2126;--muted:#5b5f67;--line:#1e212617;--accent:#ffc53d;--on-accent:#1b1d21;--focus:#00798f;--ok:#1d6b45;--wait:#7a5200;--problem:#a92b26;--accent-edge:#8a5f00}'],
  '/ui.mjs': ['text/javascript', `import {openScene} from '/scene/ui.mjs'; import {load, save} from '/scene/model.mjs';
    window.start = (text) => { window.ui = openScene(document.getElementById('root'), {scene: load(text), save: async () => ({revision: 1}), exportFile: async (f) => ({name: f.name}), importFile: async () => null, artifactTexture: async () => null, close() {}}); }; window.text = () => save(window.ui.getScene()); window.ready = true;`],
};
let server, child, home, socket, call, base, broken = null;
const wait = (ms) => new Promise((f) => setTimeout(f, ms));
before(async () => {
  try {
    server = createServer(async (q, a) => { const path = new URL(q.url, 'http://x').pathname, own = pages[path]; try { if (!own && !/^\/scene\/[\w-]+\.(mjs|css)$/.test(path)) throw 0; const [type, body] = own || [extname(path) === '.css' ? 'text/css' : 'text/javascript', await readFile(join(root, path))]; a.writeHead(200, { 'content-type': type, 'cache-control': 'no-store', 'content-security-policy': CSP }); a.end(body); } catch { a.writeHead(404); a.end(); } });
    await new Promise((f) => server.listen(0, '127.0.0.1', f)); base = `http://127.0.0.1:${server.address().port}`; home = await mkdtemp(join(tmpdir(), 'denbox-accept27-'));
    child = spawn(process.env.CHROME || '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', ['--headless=new', '--use-mock-keychain', '--password-store=basic', `--user-data-dir=${home}`, '--remote-debugging-port=0', '--no-first-run', '--no-default-browser-check', '--disable-background-networking', '--disable-component-update', '--disable-sync', '--disable-extensions', '--mute-audio', '--window-size=1280,800', 'about:blank'], { stdio: ['ignore', 'ignore', 'pipe'] });
    const ws = await new Promise((ok, no) => { let t = ''; const late = setTimeout(() => no(new Error('Chrome did not start: ' + t.slice(-300))), 30000); child.on('error', no); child.stderr.on('data', (d) => { t += d; const m = /ws:\/\/\S+/.exec(t); if (m) { clearTimeout(late); ok(m[0]); } }); });
    socket = new WebSocket(ws); await new Promise((f, g) => { socket.onopen = f; socket.onerror = () => g(new Error('no connection to Chrome')); }); let id = 0; const open = new Map(); socket.onmessage = (e) => { const m = JSON.parse(e.data); open.get(m.id)?.(m); open.delete(m.id); };
    call = (method, params = {}, sessionId) => new Promise((ok, no) => { const late = setTimeout(() => no(new Error(method + ' was not answered in 30 seconds')), 30000); open.set(++id, (m) => clearTimeout(late) || m.error ? no(new Error(method + ': ' + m.error.message)) : ok(m.result)); socket.send(JSON.stringify({ id, method, params, sessionId })); });
  } catch (e) { broken = e; }
});
after(async () => {
  socket?.close(); if (child && child.exitCode === null && child.signalCode === null) { const gone = new Promise((f) => child.once('exit', f)); child.kill('SIGTERM'); await Promise.race([gone, wait(5000)]); if (child.exitCode === null && child.signalCode === null) child.kill('SIGKILL'); }
  server?.closeAllConnections(); server?.close(); if (home?.includes('denbox-accept27-')) await rm(home, { recursive: true, force: true, maxRetries: 5, retryDelay: 200 }).catch(() => {});
});
async function page(path, w, h) {
  assert.ok(!broken, 'headless Chrome could not be used: ' + broken?.message); const { targetId } = await call('Target.createTarget', { url: 'about:blank' }), { sessionId } = await call('Target.attachToTarget', { targetId, flatten: true }), cmd = (m, p) => call(m, p, sessionId);
  await cmd('Page.enable'); await cmd('Runtime.enable'); await cmd('Emulation.setDeviceMetricsOverride', { width: w, height: h, deviceScaleFactor: 1, mobile: false }); await cmd('Page.navigate', { url: base + path });
  const js = async (code) => { const r = await cmd('Runtime.evaluate', { expression: code, awaitPromise: true, returnByValue: true }); if (r.exceptionDetails) throw new Error(r.exceptionDetails.exception?.description || r.exceptionDetails.text); return r.result.value; };
  const until = async (code, what, ms = 20000) => { const end = Date.now() + ms; for (;;) { const v = await js(code).catch(() => null); if (v) return v; assert.ok(Date.now() < end, 'waited in vain for ' + what); await wait(60); } };
  await until('window.ready === true', 'the page ' + path + ' (does every module of scene/ load?)');
  return { cmd, js, until, shot: async () => unpng(Buffer.from((await cmd('Page.captureScreenshot', { format: 'png' })).data, 'base64')), close: () => call('Target.closeTarget', { targetId }) };
}
function unpng(b) {
  let at = 8, w, h, n; const parts = []; while (at < b.length) { const l = b.readUInt32BE(at), k = b.toString('latin1', at + 4, at + 8), d = b.subarray(at + 8, at + 8 + l); if (k === 'IHDR') { w = d.readUInt32BE(0); h = d.readUInt32BE(4); assert.equal(d[8], 8); n = { 2: 3, 6: 4 }[d[9]]; } if (k === 'IDAT') parts.push(d); at += l + 12; }
  const raw = inflateSync(Buffer.concat(parts)), row = w * n, out = Buffer.alloc(row * h);
  for (let y = 0; y < h; y++) { const f = raw[y * (row + 1)]; for (let i = 0; i < row; i++) { const a = i >= n ? out[y * row + i - n] : 0, u = y ? out[(y - 1) * row + i] : 0, c = y && i >= n ? out[(y - 1) * row + i - n] : 0, q = a + u - c, pa = Math.abs(q - a), pb = Math.abs(q - u), pc = Math.abs(q - c); out[y * row + i] = raw[y * (row + 1) + 1 + i] + [0, a, u, a + u >> 1, pa <= pb && pa <= pc ? a : pb <= pc ? u : c][f]; } }
  return { w, h, at: (x, y) => [...out.subarray((y * w + x) * n, (y * w + x) * n + 3)] };
}

// ---- The slice inspector in the workspace, in headless Chrome, judged by real pixels
const M_ = () => engine('model.mjs', 'apply', 'save', 'load', 'buildMeshes', 'emptyScene');
/** A closed box .4 x .2 x .3 with a hollow of .2 x .1 x .1 in its middle, seen straight from the front, green behind. */
async function hollowBox(plain = false) {
  const M = await M_(), thing = (id, name, w, h, d) => ({ op: 'add', type: 'object', id, value: { name, kind: 'mesh', transform: { t: [0, 0, 0], r: [0, 0, 0], s: [1, 1, 1] }, source: { shape: 'box', w, h, d } } });
  let s = M.apply(M.emptyScene('Slice'), [thing('o1', 'Case', .4, .2, .3), ...(plain ? [] : [thing('o2', 'Hollow', .2, .1, .1)])]).scene; if (!plain) s = M.apply(s, [{ op: 'csg', how: 'subtract', a: 'o1', b: 'o2', id: 'o9' }]).scene;
  return M.apply(s, [{ op: 'set', id: 'camera', path: 'eye', value: [0, 0, 1.2] }, { op: 'set', id: 'camera', path: 'target', value: [0, 0, 0] }, ...[['bloom', 0], ['grain', 0], ['backdrop', [0, 1, 0]]].map(([path, value]) => ({ op: 'set', id: 'look', path, value }))]).scene;
}
async function workspace(scene) {
  const M = await M_(), p = await page('/ui.html', 1280, 800); await p.js(`start(${JSON.stringify(M.save(scene))})`); await p.until(`document.querySelector('#root canvas')?.getBoundingClientRect().width > 100`, 'the picture'); await wait(500);
  const press = async (x, y) => { for (const type of ['mouseMoved', 'mousePressed', 'mouseReleased']) await p.cmd('Input.dispatchMouseEvent', { type, x, y, button: type === 'mouseMoved' ? 'none' : 'left', clickCount: type === 'mouseMoved' ? 0 : 1 }); await wait(300); };
  const spot = (word) => p.js(`(()=>{const w=${JSON.stringify(word)},name=(e)=>(e.getAttribute('aria-label')||e.labels?.[0]?.textContent||e.textContent||'').trim(),l=[...document.querySelectorAll('#root :is(button,input,select,[role=tab],[role=menuitem])')].filter(e=>{const b=e.getBoundingClientRect();return b.width&&b.height&&!e.disabled}),e=l.find(e=>name(e)===w)||l.find(e=>name(e).startsWith(w));if(!e)return null;e.scrollIntoView({block:'nearest'});const b=e.getBoundingClientRect();return[b.x+b.width/2,b.y+b.height/2]})()`);
  const click = async (word) => { const at = await spot(word); assert.ok(at, `there is nothing called "${word}" in the workspace that can be used`); await press(...at); };
  const key = async (k) => { for (const type of ['rawKeyDown', 'keyUp']) await p.cmd('Input.dispatchKeyEvent', { type, key: k, code: k, windowsVirtualKeyCode: { Home: 36, End: 35, ArrowRight: 39 }[k] }); await wait(200); };
  const across = async (k) => { const r = await p.js(`(()=>{const s=[...document.querySelectorAll('#root select')].find(e=>e.labels?.[0]?.textContent.trim()==='Across');if(!s)return 'no choice called Across';s.value='${k}';s.dispatchEvent(new Event('change',{bubbles:true}));return s.value})()`); assert.equal(r, String(k)); await wait(300); };
  const where = async (k) => { assert.ok(await p.js(`(()=>{const e=[...document.querySelectorAll('#root input[type=range]')].find(e=>e.labels?.[0]?.textContent.trim()==='Where');e?.focus();return !!e})()`), 'there is no slider called Where'); await key(k); };
  const words = () => p.js(`document.querySelector('#root').innerText.replace(/\\s+/g,' ')`), fact = async (name) => { const t = await words(), m = new RegExp(name + ' (\\d+, \\d+, \\d+|-?\\d[\\d.,]*)').exec(t); assert.ok(m, `the panel does not say "${name}": ${t.slice(-400)}`); return m[1]; };
  // The place of the cut is shown with its unit; here it is always centimetres
  const place = async () => { const t = await words(), m = /Place of the cut (-?\d+(?:\.\d+)?) (mm|cm|m)(?![\w²³])/.exec(t); assert.ok(m, `the panel does not say where the cut is: ${t.slice(-400)}`); return m[1] * { mm: .1, cm: 1, m: 100 }[m[2]]; };
  const frame = await p.js(`(()=>{const l=[...document.querySelectorAll('#root canvas')].map(e=>e.getBoundingClientRect()).sort((a,b)=>b.width*b.height-a.width*a.height)[0];return[l.x,l.y,l.width,l.height]})()`), fov = JSON.parse(await p.js('text()')).camera.fov * Math.PI / 180;
  // Where a place in the scene is on the screen, by perspective: the camera stands at z = 1.2 and looks straight ahead
  const on = ([x, y, z]) => { const k = frame[3] / 2 / Math.tan(fov / 2) / (1.2 - z); return [Math.round(frame[0] + frame[2] / 2 + x * k), Math.round(frame[1] + frame[3] / 2 - y * k)]; };
  const picture = async () => { await p.js('document.activeElement?.blur()'); await p.cmd('Input.dispatchMouseEvent', { type: 'mouseMoved', x: 2, y: 2 }); await wait(700); const s = await p.shot(); return { s, empty: (q) => { const c = s.at(...on(q)); return c[1] > c[0] + 40 && c[1] > c[2] + 40; }, orange: (q, r = 3) => { const [x, y] = on(q); let n = 0; for (let j = -r; j <= r; j++) for (let i = -r; i <= r; i++) { const c = s.at(x + i, y + j); if (c[0] > 200 && c[1] > 110 && c[1] < 185 && c[2] < 90) n++; } return n; } }; };
  return { ...p, press, click, across, where, words, fact, place, on, picture, frame, text: () => p.js('text()') };
}
const openSlice = async (p) => { await p.press(...p.on([.15, .07, .15])); await p.click('Tools'); await p.click('Slice'); };
test('27 in the workspace: the slice inspector tells the right numbers for a cut along each axis', async () => {
  const p = await workspace(await hollowBox()); try {
    const was = await p.text(); await openSlice(p);
    // Through the middle, outside less hollow: X .2 x .3 - .1 x .1, Y .4 x .3 - .2 x .1, Z .4 x .2 - .2 x .1, in square centimetres
    for (const [k, area] of [[0, 500], [1, 1000], [2, 600]]) { await p.across(k); near(+(await p.fact('Area of the cut')).replace(/,/g, ''), area, .1, `area of the cut on axis ${k}`); assert.equal(await p.fact('Closed outlines'), '2', `outlines on axis ${k}`); }
    assert.equal(await p.text(), was, 'looking inside changed the scene');
  } finally { await p.close(); }
  const q = await workspace(await hollowBox(true)); try {
    await openSlice(q); await q.across(2); assert.equal(await q.fact('Pieces in front, behind, on it'), '10, 10, 0', 'a plain box cut in the middle');
    await q.where('End'); assert.equal(await q.fact('Pieces in front, behind, on it'), '0, 10, 2', 'the plane on the front face'); await q.where('Home'); assert.equal(await q.fact('Pieces in front, behind, on it'), '10, 0, 2', 'the plane on the back face');
    // While the slider is still held only "input" comes: the numbers must follow already
    await q.js(`(()=>{const e=[...document.querySelectorAll('#root input[type=range]')].find(e=>e.labels?.[0]?.textContent.trim()==='Where');e.value=.06;e.dispatchEvent(new Event('input',{bubbles:true}))})()`); assert.equal(await q.fact('Pieces in front, behind, on it'), '10, 10, 0', 'while the slider moves'); near(await q.place(), 6, .08, 'the place while the slider moves');
  } finally { await q.close(); }
});
test('27 in the workspace: pixels of the cut, its outline, the other side, and everything back afterwards', async () => {
  const p = await workspace(await hollowBox()); try {
    const hi = [.15, .07, .15], lo = [.15, -.07, .15], left = [-.15, .07, .15], see = async () => { const s = await p.picture(); return [hi, lo, left].map((q) => +!s.empty(q)).join(''); };
    assert.equal(await see(), '111', 'the whole box before'); await openSlice(p);
    await p.across(1); assert.equal(await see(), '010', 'cut bottom to top: only the lower half is left'); await p.click('Other side'); assert.equal(await see(), '101', 'the other side: only the upper half'); await p.click('Other side');
    await p.click('Hide the part in front'); assert.equal(await see(), '111', 'nothing hidden'); await p.click('Hide the part in front');
    await p.across(0); assert.equal(await see(), '001', 'cut left to right: only the left half is left');
    // Back to front: the cut at z = 0 faces the camera. Its two outlines are drawn exactly where perspective puts them, and nowhere between.
    await p.across(2); const s = await p.picture(); for (const [x, y, what] of [[.2, .03, 'right side'], [-.2, .03, 'left side'], [.07, .1, 'top'], [.07, -.1, 'bottom'], [.1, .02, 'hollow, right'], [-.1, .02, 'hollow, left'], [.04, .05, 'hollow, top'], [.04, -.05, 'hollow, bottom']]) assert.ok(s.orange([x, y, 0]) >= 7, `no outline on the ${what}`);
    for (const q of [[.15, .075, 0], [-.15, -.075, 0], [.15, 0, 0]]) { assert.equal(s.orange(q), 0, 'an outline across the solid part at ' + q); assert.ok(!s.empty(q), 'the cut is not closed at ' + q); }
    const wide = p.on([.215, 0, 0]), edge = s.s.at(...wide); assert.ok(edge[1] > edge[0] + 40 && edge[1] > edge[2] + 40, 'the part in front is still there beside the cut');
    // The small drawing of the cut: filled between the outlines, empty in the hollow. 40 by 20 centimetres.
    const box = await p.js(`(()=>{const e=[...document.querySelectorAll('#root svg')].find(e=>/outline of the cut/i.test(e.getAttribute('aria-label')||''));if(!e)return null;e.scrollIntoView({block:'nearest'});const b=e.querySelector('path').getBoundingClientRect();return[b.x,b.y,b.width,b.height]})()`); assert.ok(box, 'there is no drawing of the cut'); near(box[2] / box[3], 2, .05, 'shape of the drawing');
    const t = (await p.picture()).s, dot2 = (u, v) => t.at(Math.round(box[0] + box[2] * u), Math.round(box[1] + box[3] * v)).join(), full = dot2(.12, .5), none = dot2(.5, .5); assert.notEqual(full, none, 'the hollow is filled in the drawing'); assert.equal(dot2(.88, .5), full); assert.equal(dot2(.5, .12), full);
    await p.click('All tools'); assert.equal(await see(), '111', 'the whole box after closing the tool'); assert.equal((await p.picture()).orange([.2, .03, 0]), 0, 'the outline stayed');
  } finally { await p.close(); }
});
test('27 in the workspace: keeping one side makes the right solid, and Undo brings the whole one back', async () => {
  const M = await M_(), p = await workspace(await hollowBox()), solid = async () => { const b = M.buildMeshes(M.load(await p.text()), 0); assert.equal(b.items.length, 1); const { mesh, matrix: t } = b.items[0], P = corners(mesh).map((l) => l.map((q) => [0, 1, 2].map((k) => t[k] * q[0] + t[4 + k] * q[1] + t[8 + k] * q[2] + t[12 + k]))), all = P.flat(); return { v: volumeFrom(P, [0, 0, 0]), lo: [0, 1, 2].map((k) => Math.min(...all.map((q) => q[k]))), hi: [0, 1, 2].map((k) => Math.max(...all.map((q) => q[k]))) }; };
  const same = async (v, lo, hi, what) => { const s = await solid(); near(s.v, v, 1e-7, what + ' volume'); for (let k = 0; k < 3; k++) { near(s.lo[k], lo[k], 1e-6, `${what} from, ${'xyz'[k]}`); near(s.hi[k], hi[k], 1e-6, `${what} to, ${'xyz'[k]}`); } };
  const again = async () => { await p.click('Undo'); assert.equal(JSON.stringify(JSON.parse(await p.text()).objects), was, 'after Undo'); await openSlice(p); }, was = JSON.stringify(JSON.parse(await p.text()).objects); try {
    await same(.022, [-.2, -.1, -.15], [.2, .1, .15], 'the hollow box'); await openSlice(p); await p.across(1); await p.click('Keep only this side'); await same(.011, [-.2, -.1, -.15], [.2, 0, .15], 'lower half'); await again();
    // Off the middle: 20 steps of 1/400 from the back is z = -.135, behind the hollow. One outline of .4 x .2, and unequal parts of .0012 and .0208.
    const offMiddle = async () => { await p.across(2); await p.where('Home'); for (let i = 0; i < 20; i++) await p.where('ArrowRight'); near(await p.place(), -13.5, .011, 'place of the cut'); assert.equal(await p.fact('Closed outlines'), '1'); near(+(await p.fact('Area of the cut')).replace(/,/g, ''), 800, .1, 'area behind the hollow'); };
    await offMiddle(); await p.click('Keep only this side'); await same(.0012, [-.2, -.1, -.15], [.2, .1, -.135], 'thin back part'); await again();
    await offMiddle(); await p.click('Other side'); await p.click('Keep only this side'); await same(.0208, [-.2, -.1, -.135], [.2, .1, .15], 'thick front part');
  } finally { await p.close(); }
});
test('27 in the workspace: with nothing selected the tool says what to do', async () => {
  const p = await workspace(await hollowBox()); try { await p.press(p.frame[0] + 12, p.frame[1] + p.frame[3] / 2); await p.click('Tools'); await p.click('Slice'); assert.match(await p.words(), /Select a thing/); } finally { await p.close(); }
});
test('27 in the workspace: an open sheet can be sliced too, and its open line is no closed outline', async () => {
  const M = await M_(), s = M.apply(await hollowBox(true), [{ op: 'remove', id: 'o1' }, { op: 'add', type: 'object', id: 'o5', value: { name: 'Sheet', kind: 'mesh', transform: { t: [0, 0, 0], r: [90, 0, 0], s: [1, 1, 1] }, source: { shape: 'plane', w: .4, d: .2 } } }]).scene, p = await workspace(s); try {
    const see = async () => { const x = await p.picture(); return [[.15, .07, 0], [.15, -.07, 0]].map((q) => +!x.empty(q)).join(''); }; assert.equal(await see(), '11', 'the sheet before'); await p.press(...p.on([.15, .07, 0])); await p.click('Tools'); await p.click('Slice'); await p.across(1);
    assert.equal(await p.fact('Closed outlines'), '0'); assert.equal(await see(), '01', 'only the lower half is left'); assert.ok((await p.picture()).orange([.1, 0, 0]) >= 7, 'no line where the plane meets the sheet'); await p.click('Other side'); assert.equal(await see(), '10', 'the other side');
  } finally { await p.close(); }
});

// Combining solids: join, cut and keep the shared part, each with undo. The main example is two cubes of side 2, one moved by 1: 12, 4 and 4
// cubic units. Results must be closed, and shapes that cannot be used are refused.
// Run: node --test tests/scene/accept/13.test.mjs
// Expected numbers come from geometry. Inputs, volume, area, edges and inside/outside are worked out here, not by the engine.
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
  for (const w of wants) assert.equal(typeof m[w], 'function', `scene/${name} has no function ${w}, which this test calls`);
  return m;
};
const bsp = () => engine('bsp.mjs', 'fromMesh', 'toMesh', 'union', 'subtract', 'intersect'), model = () => engine('model.mjs', 'apply', 'history', 'buildMeshes', 'emptyScene');
const near = (a, b, e, what) => assert.ok(Number.isFinite(a) && Math.abs(a - b) <= e, `${what}: ${a}, expected ${b} within ${e}`);

// ---- Shapes made here
const meshOf = (faces) => { // faces: planar convex polygons, counter-clockwise from outside
  const pos = [], nor = [], uv = [], idx = [];
  for (const f of faces) { const k = pos.length / 3, n = unit(cross(sub(f[1], f[0]), sub(f[2], f[0]))); f.forEach((p, i) => { pos.push(...p); nor.push(...n); uv.push(i & 1, i >> 1 & 1); }); for (let i = 1; i < f.length - 1; i++) idx.push(k, k + i, k + i + 1); }
  return { pos: Float32Array.from(pos), nor: Float32Array.from(nor), uv: Float32Array.from(uv), idx: Uint32Array.from(idx), groups: [{ start: 0, count: idx.length, mat: 0 }] };
};
const sub = (a, b) => a.map((x, i) => x - b[i]), dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2], cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]], size = (a) => Math.hypot(...a), unit = (a) => { const l = size(a); return a.map((x) => x / l); };
const block = (lo, hi, turn = (p) => p) => { const c = (i) => turn([i & 1 ? hi[0] : lo[0], i & 2 ? hi[1] : lo[1], i & 4 ? hi[2] : lo[2]]); return meshOf([[0, 4, 6, 2], [1, 3, 7, 5], [0, 1, 5, 4], [2, 6, 7, 3], [0, 2, 3, 1], [4, 5, 7, 6]].map((f) => f.map(c))); };
const cube = (at = [0, 0, 0], side = 2) => block(at.map((x) => x - side / 2), at.map((x) => x + side / 2));
const prism = (r, h, n) => { const ring = (z) => Array.from({ length: n }, (_, i) => [r * Math.cos(2 * Math.PI * i / n), r * Math.sin(2 * Math.PI * i / n), z]), a = ring(-h / 2), b = ring(h / 2); return meshOf([[...a].reverse(), b, ...a.map((p, i) => [p, a[(i + 1) % n], b[(i + 1) % n], b[i]])]); };
const ball = (r, n, k, at = [0, 0, 0]) => { const p = (i, j) => { const u = 2 * Math.PI * (i % n) / n, v = Math.PI * j / k, s = j % k ? Math.sin(v) : 0; return [at[0] + r * s * Math.cos(u), at[1] + r * Math.cos(v), at[2] - r * s * Math.sin(u)]; }, f = []; for (let j = 0; j < k; j++) for (let i = 0; i < n; i++) f.push(j === 0 ? [p(0, 0), p(i, 1), p(i + 1, 1)] : j === k - 1 ? [p(i, j), p(0, k), p(i + 1, j)] : [p(i, j), p(i, j + 1), p(i + 1, j + 1), p(i + 1, j)]); return meshOf(f); };

// ---- Measured here
const corners = (m) => { const out = []; for (let i = 0; i < m.idx.length; i += 3) out.push([0, 1, 2].map((k) => { const j = m.idx[i + k] * 3; return [m.pos[j], m.pos[j + 1], m.pos[j + 2]]; })); return out; };
const volumeOf = (m) => corners(m).reduce((s, [a, b, c]) => s + dot(a, cross(b, c)) / 6, 0), areaOf = (m) => corners(m).reduce((s, [a, b, c]) => s + size(cross(sub(b, a), sub(c, a))) / 2, 0);
const boundsOf = (m) => { const lo = [Infinity, Infinity, Infinity], hi = lo.map((x) => -x); for (const t of corners(m)) for (const p of t) p.forEach((x, k) => { lo[k] = Math.min(lo[k], x); hi[k] = Math.max(hi[k], x); }); return [lo, hi]; };
// The solid angle of the surface seen from a place, in whole turns: 1 inside, 0 outside, 2 where a face was left over inside
const turns = (tris, o) => { let s = 0; for (const t of tris) { const [a, b, c] = t.map((p) => sub(p, o)), x = size(a), y = size(b), z = size(c); s += 2 * Math.atan2(dot(a, cross(b, c)), x * y * z + dot(a, b) * z + dot(b, c) * x + dot(c, a) * y); } return s / (4 * Math.PI); };
/** Every edge used exactly once each way by position (no gap, no T-junction, no doubled wall), no sliver, normals outward. Returns Euler's number. */
function clean(m, what, { shared = false } = {}) {
  assert.ok(m.pos instanceof Float32Array && m.idx instanceof Uint32Array, what + ': not a mesh with typed arrays');
  assert.ok([...m.pos, ...m.nor, ...m.uv].every(Number.isFinite), what + ': numbers that are not finite'); assert.equal(m.nor.length, m.pos.length, what + ': normals'); assert.ok(m.idx.every((i) => i < m.pos.length / 3), what + ': an index outside the mesh');
  assert.equal(m.groups.reduce((s, g) => s + g.count, 0), m.idx.length, what + ': the material groups do not cover all faces');
  const scale = Math.max(...boundsOf(m).flat().map(Math.abs)), ids = new Map(), id = (p) => { const k = p.map((x) => Math.fround(x) + 0).join(); if (!ids.has(k)) ids.set(k, ids.size); return ids.get(k); }, edges = new Map(); let faces = 0;
  corners(m).forEach((t, n) => {
    const c = cross(sub(t[1], t[0]), sub(t[2], t[0])), long = Math.max(...[0, 1, 2].map((k) => size(sub(t[k], t[(k + 1) % 3])))); assert.ok(size(c) > long * scale * 1e-7, `${what}: triangle ${n} has no area`); faces++;
    for (let k = 0; k < 3; k++) { const j = m.idx[n * 3 + k] * 3, nn = [m.nor[j], m.nor[j + 1], m.nor[j + 2]]; assert.ok(dot(unit(c), nn) > 0.5, `${what}: a normal of triangle ${n} points away from its face`); const a = id(t[k]), b = id(t[(k + 1) % 3]), e = Math.min(a, b) + ' ' + Math.max(a, b), q = edges.get(e) || [0, 0]; q[a < b ? 0 : 1]++; edges.set(e, q); }
  });
  const bad = [...edges.values()].filter(([a, b]) => shared ? a !== b : a !== 1 || b !== 1); assert.equal(bad.length, 0, `${what}: ${bad.length} of ${edges.size} edges do not have one face on each side`);
  return ids.size - edges.size + faces;
}
const inBox = (lo, hi) => (p) => p.every((x, k) => x > lo[k] && x < hi[k]);
let seed = 7; const random = () => { seed = seed * 48271 % 2147483647; return seed / 2147483647; };
function filled(m, truth, what, [lo, hi] = [[-1.5, -1.5, -1.5], [2.5, 1.5, 1.5]], n = 400) { const t = corners(m); for (let i = 0; i < n; i++) { const p = lo.map((x, k) => x + (hi[k] - x) * random()), w = turns(t, p); near(w, truth(p) ? 1 : 0, 1e-3, `${what}: solid at ${p.map((x) => x.toFixed(3))}`); } }
const say = (f, what) => { let e = null; try { f(); } catch (x) { e = x; } assert.ok(e, what + ' was accepted'); assert.ok(!(e instanceof TypeError || e instanceof RangeError || e instanceof ReferenceError), `${what} crashed instead of being refused: ${e.name}: ${e.message}`); assert.match(e.message, /\w+ \w+ \w+/, what + ': no sentence that says why'); return e.message; };

const OPS = [['union', 12, 32, 3], ['intersect', 4, 16, 1], ['subtract', 4, 16, 1]];
for (const [op, volume, area] of OPS) test(`13 volumes: ${op} of two overlapping cubes gives ${volume}, closed and without stray faces`, async () => {
  const B = await bsp();
  for (let axis = 0; axis < 3; axis++) for (const d of [1, -1]) {
    const by = [0, 0, 0], what = `${op} along ${'xyz'[axis]} by ${d}`; by[axis] = d; const m = B.toMesh(B[op](cube(), cube(by)));
    near(volumeOf(m), volume, 1e-6, what + ' volume'); near(areaOf(m), area, 1e-6, what + ' area'); assert.equal(clean(m, what), 2, what + ": Euler's number of one plain box");
    const lo = [-1, -1, -1], hi = [1, 1, 1]; if (op === 'union') d > 0 ? hi[axis] = 2 : lo[axis] = -2; else if ((op === 'intersect') === (d > 0)) lo[axis] = 0; else hi[axis] = 0;
    boundsOf(m).flat().forEach((x, i) => near(x, [...lo, ...hi][i], 1e-6, what + ' bounds'));
    const a = inBox([-1, -1, -1], [1, 1, 1]), b = inBox(by.map((x) => x - 1), by.map((x) => x + 1)), box = [[-2.4, -2.4, -2.4], [2.4, 2.4, 2.4]]; filled(m, (p) => op === 'union' ? a(p) || b(p) : op === 'intersect' ? a(p) && b(p) : a(p) && !b(p), what, box, 150);
  }
});
test('13 order: union and intersection do not depend on it, difference does', async () => {
  const B = await bsp(), a = cube(), b = cube([1, 0, 0]), v = (s) => volumeOf(B.toMesh(s)); near(v(B.union(b, a)), 12, 1e-6, 'B or A'); near(v(B.intersect(b, a)), 4, 1e-6, 'B and A');
  const m = B.toMesh(B.subtract(b, a)); near(volumeOf(m), 4, 1e-6, 'B without A'); near(boundsOf(m)[0][0], 1, 1e-6, 'B without A starts at'); near(boundsOf(m)[1][0], 2, 1e-6, 'B without A ends at');
});
test('13 inputs are not changed, and the same inputs give the same mesh', async () => {
  const B = await bsp(), a = cube(), b = cube([1, 0, 0]), was = JSON.stringify([a, b].map((m) => [[...m.pos], [...m.nor], [...m.uv], [...m.idx], m.groups]));
  for (const [op] of OPS) { const x = B.toMesh(B[op](a, b)), y = B.toMesh(B[op](a, b)); assert.deepEqual([[...x.pos], [...x.idx]], [[...y.pos], [...y.idx]], op); }
  assert.equal(JSON.stringify([a, b].map((m) => [[...m.pos], [...m.nor], [...m.uv], [...m.idx], m.groups])), was);
});
test('13 clean boundaries: corner notch, tunnel, hollow and turned shapes', async () => {
  const B = await bsp(), a = cube(), go = (s, v, euler, what) => { const m = B.toMesh(s); near(volumeOf(m), v, 2e-5, what + ' volume'); assert.equal(clean(m, what), euler, what + ": Euler's number"); return m; };
  const c = cube([1, 1, 1]); go(B.union(a, c), 15, 2, 'corner union'); go(B.intersect(a, c), 1, 2, 'corner intersection'); const notch = go(B.subtract(a, c), 7, 2, 'corner notch'); near(areaOf(notch), 24, 1e-5, 'notch area');
  const rod = block([-.5, -.5, -2], [.5, .5, 2]), tunnel = go(B.subtract(a, rod), 6, 0, 'square tunnel'); near(areaOf(tunnel), 24 - 2 + 8, 1e-5, 'tunnel area'); filled(tunnel, (p) => inBox([-1, -1, -1], [1, 1, 1])(p) && !(Math.abs(p[0]) < .5 && Math.abs(p[1]) < .5), 'square tunnel');
  for (const n of [6, 32, 96]) go(B.subtract(a, prism(.5, 5, n)), 8 - 2 * n / 2 * .25 * Math.sin(2 * Math.PI / n), 0, `round tunnel of ${n} sides`);
  go(B.subtract(a, cube([0, 0, 0], 1)), 7, 4, 'hollow cube with an outer and an inner shell'); go(B.union(a, cube([0, 0, 0], 1)), 8, 2, 'a cube inside another');
  const t = Math.PI / 4, turned = block([-1, -1, -3], [1, 1, 3], ([x, y, z]) => [x * Math.cos(t) - y * Math.sin(t), x * Math.sin(t) + y * Math.cos(t), z]); go(B.intersect(a, turned), 2 * 8 * (Math.SQRT2 - 1), 2, 'octagon of two turned squares');
});
test('13 clean boundaries: round shapes keep volumes that add up', async () => {
  const B = await bsp(), a = ball(1, 24, 12), b = ball(1, 24, 12, [.7, .31, .13]), m = Object.fromEntries(OPS.map(([op]) => [op, B.toMesh(B[op](a, b))])); for (const [k, x] of Object.entries(m)) assert.equal(clean(x, 'balls ' + k), 2, 'balls ' + k);
  const both = sharedVolume(a, b), [ia, ib] = [within(planesOf(a)), within(planesOf(b))]; near(volumeOf(m.intersect), both, 2e-5, 'what the balls share'); for (const [op, x] of Object.entries(m)) filled(x, (p) => truth[op](ia(p), ib(p)), 'balls ' + op, undefined, 150);
  near(volumeOf(m.union) + volumeOf(m.intersect), volumeOf(a) + volumeOf(b), 2e-5, 'union + intersection = A + B'); near(volumeOf(m.subtract) + volumeOf(m.intersect), volumeOf(a), 2e-5, 'difference + intersection = A');
});
test('13 faces that touch: same cube, side by side, only an edge, apart, almost the same plane', async () => {
  const B = await bsp(), a = cube(), v = (op, b, what, o) => { const m = B.toMesh(B[op](a, b)); if (m.idx.length) clean(m, `${op} ${what}`, o); return volumeOf(m); }, is = (b, what, u, i, s, e = 1e-6, o) => { near(v('union', b, what, o), u, e, 'union ' + what); near(v('intersect', b, what, o), i, e, 'intersection ' + what); near(v('subtract', b, what, o), s, e, 'difference ' + what); };
  is(cube(), 'of a cube with itself', 8, 8, 0); is(cube([2, 0, 0]), 'side by side', 16, 0, 8); is(cube([2, 2, 0]), 'at an edge', 16, 0, 8, 1e-6, { shared: true }); is(cube([5, 0, 0]), 'apart', 16, 0, 8); is(cube([1, 1e-7, 0]), 'shifted by a rounding error', 12, 4, 4, 1e-5);
  const wall = corners(B.toMesh(B.union(a, cube([2, 0, 0])))).filter((t) => t.every((p) => Math.abs(p[0] - 1) < 1e-6)); assert.equal(wall.length, 0, 'a wall was left between two joined cubes');
});
test('13 scale: a millimetre and a kilometre give the same proportions', async () => {
  const B = await bsp(); for (const s of [.001, 1000]) for (const [op, v] of OPS) { const m = B.toMesh(B[op](cube([0, 0, 0], 2 * s), cube([s, 0, 0], 2 * s))); near(volumeOf(m) / s ** 3, v, 1e-4, `${op} at ${s}`); clean(m, `${op} at ${s}`); }
});
test('13 results can be cut again', async () => {
  const B = await bsp(); let s = B.fromMesh(cube()); for (const turn of [(p) => p, ([x, y, z]) => [y, z, x], ([x, y, z]) => [z, x, y]]) s = B.subtract(s, block([-.5, -.5, -2], [.5, .5, 2], turn));
  // A cube with three square tunnels that cross: 8 - 3 * 2 + 2 * 1, a surface of genus 5
  const m = B.toMesh(s); near(volumeOf(m), 4, 1e-5, 'three tunnels'); assert.equal(clean(m, 'three tunnels'), 2 - 2 * 5, "three tunnels: Euler's number");
});
// ---- Shapes whose answer is worked out here by a second method, so that no engine can pass with a table of known answers
const spin = () => { const q = unit([0, 0, 0, 0].map(() => random() * 2 - 1)), [x, y, z, w] = q; return (p) => [(1 - 2 * (y * y + z * z)) * p[0] + 2 * (x * y - z * w) * p[1] + 2 * (x * z + y * w) * p[2], 2 * (x * y + z * w) * p[0] + (1 - 2 * (x * x + z * z)) * p[1] + 2 * (y * z - x * w) * p[2], 2 * (x * z - y * w) * p[0] + 2 * (y * z + x * w) * p[1] + (1 - 2 * (x * x + y * y)) * p[2]]; };
// A convex shape as half spaces n * p <= d, read from its own triangles
const planesOf = (m) => corners(m).map(([a, b, c]) => { const n = unit(cross(sub(b, a), sub(c, a))); return { n, d: dot(n, a) }; });
const within = (planes) => (p) => planes.every(({ n, d }) => dot(n, p) < d);
// The volume two convex shapes share: the triangles of each, trimmed by the half spaces of the other, as cones from one point
const sharedVolume = (a, b) => { let v = 0; for (const [m, other] of [[a, planesOf(b)], [b, planesOf(a)]]) for (let f of corners(m)) {
  for (const { n, d } of other) { const o = []; f.forEach((p, i) => { const q = f[(i + 1) % f.length], s = dot(n, p) - d, t = dot(n, q) - d; if (s <= 0) o.push(p); if (s * t < 0) o.push(p.map((x, k) => x + (q[k] - x) * s / (s - t))); }); f = o; if (f.length < 3) break; }
  for (let i = 1; i < f.length - 1; i++) v += dot(f[0], cross(f[i], f[i + 1])) / 6; } return v; };
const truth = { union: (a, b) => a || b, intersect: (a, b) => a && b, subtract: (a, b) => a && !b };
test('13 the second method itself: known shared volumes', () => {
  near(sharedVolume(cube(), cube([1, .1, .2])), 1 * 1.9 * 1.8, 1e-6, 'two shifted cubes'); const t = Math.PI / 4, m = block([-1, -1, -3], [1, 1, 3], ([x, y, z]) => [x * Math.cos(t) - y * Math.sin(t), x * Math.sin(t) + y * Math.cos(t), z]); near(sharedVolume(cube(), m), 16 * (Math.SQRT2 - 1), 1e-6, 'octagon');
});
test('13 any position: 40 pairs of turned boxes have the volumes and the insides that half spaces give', async () => {
  const B = await bsp(); let met = 0;
  for (let i = 0; i < 40; i++) {
    const make = (far) => { const turn = spin(), at = [0, 0, 0].map(() => (random() - .5) * far), h = [0, 0, 0].map(() => .5 + random()); return block(h.map((x) => -x), h, (p) => turn(p).map((x, k) => x + at[k])); }, a = make(0), b = make(2), both = sharedVolume(a, b), [va, vb] = [volumeOf(a), volumeOf(b)], [ia, ib] = [within(planesOf(a)), within(planesOf(b))]; if (both > .1 && both < Math.min(va, vb) - .1) met++;
    for (const [op, want] of [['union', va + vb - both], ['intersect', both], ['subtract', va - both]]) { const m = B.toMesh(B[op](a, b)), what = `pair ${i}, ${op}`; near(volumeOf(m), want, 5e-5, what + ' volume'); clean(m, what); filled(m, (p) => truth[op](ia(p), ib(p)), what, [[-3, -3, -3], [3, 3, 3]], 60); }
  }
  assert.ok(met >= 25, `only ${met} pairs really cross`);
});
test('13 faces on faces: 60 pairs of solids made of unit cubes have exactly the counted volume, surface and cells', async () => {
  const B = await bsp(), N = 3, cells = []; for (let x = 0; x < N; x++) for (let y = 0; y < N; y++) for (let z = 0; z < N; z++) cells.push([x, y, z]);
  const has = (s, c) => s.has(c.join()), steps = [[1, 0, 0], [-1, 0, 0], [0, 1, 0], [0, -1, 0], [0, 0, 1], [0, 0, -1]], sides = [[1, 3, 7, 5], [0, 4, 6, 2], [2, 6, 7, 3], [0, 1, 5, 4], [4, 5, 7, 6], [0, 2, 3, 1]];
  const open = (s) => cells.filter((c) => has(s, c)).flatMap((c) => steps.flatMap((d, k) => has(s, c.map((x, i) => x + d[i])) ? [] : [sides[k].map((i) => [c[0] + (i & 1), c[1] + (i >> 1 & 1), c[2] + (i >> 2)])]));
  for (let i = 0; i < 60; i++) {
    const make = () => new Set(cells.filter(() => random() < .5).map((c) => c.join())), [a, b] = [make(), make()], [x, y] = [a, b].map((s) => meshOf(open(s)));
    for (const [op] of OPS) {
      const want = new Set(cells.map((c) => c.join()).filter((c) => truth[op](a.has(c), b.has(c)))), m = B.toMesh(B[op](x, y)), what = `solids ${i}, ${op}`; near(volumeOf(m), want.size, 1e-5, what + ' volume'); if (!want.size) { assert.equal(m.idx.length, 0, what); continue; }
      near(areaOf(m), open(want).length, 1e-5, what + ' surface'); clean(m, what, { shared: true }); const t = corners(m); for (const c of cells) near(turns(t, c.map((v) => v + .4871)), has(want, c) ? 1 : 0, 1e-3, `${what}: cell ${c}`);
    }
  }
});
test('13 invalid inputs are refused with a sentence, on either side and by every operation', async () => {
  const B = await bsp(), change = (f) => { const m = cube(); return f(m) || m; }, bad = {
    nothing: null, 'a word': 'cube', 'an empty mesh': meshOf([]), 'a cube without one face': change((m) => { m.idx = m.idx.slice(6); m.groups[0].count = 30; }), 'a flat sheet': meshOf([[[-1, 0, 1], [1, 0, 1], [1, 0, -1], [-1, 0, -1]]]),
    NaN: change((m) => { m.pos[4] = NaN; }), infinity: change((m) => { m.pos[4] = Infinity; }), 'a corner that does not exist': change((m) => { m.idx[3] = 999; }), 'half a triangle': change((m) => { m.idx = m.idx.slice(0, 35); }),
    'a cube turned inside out': change((m) => { m.idx.reverse(); }), 'one turned face': change((m) => { [m.idx[0], m.idx[1]] = [m.idx[1], m.idx[0]]; }),
  };
  for (const [what, m] of Object.entries(bad)) { say(() => B.fromMesh(m), what); for (const [op] of OPS) { say(() => B[op](m, cube()), `${op}: ${what} first`); say(() => B[op](cube(), m), `${op}: ${what} second`); } }
});
const together = (...l) => { let n = 0; const idx = l.flatMap((m) => { const r = [...m.idx].map((i) => i + n); n += m.pos.length / 3; return r; }), all = (k) => Float32Array.from(l.flatMap((m) => [...m[k]])); return { pos: all('pos'), nor: all('nor'), uv: all('uv'), idx: Uint32Array.from(idx), groups: [{ start: 0, count: idx.length, mat: 0 }] }; };
test('13 one mesh of several closed parts that do not overlap is still a good solid', async () => {
  // So that refusing every mesh of more than one part is no way out of the next test
  const B = await bsp(), big = cube([0, 0, 0], 20), apart = together(cube([-3, 0, 0]), cube([3, 0, 0])), inner = cube([0, 0, 0], 1); for (let i = 0; i < inner.idx.length; i += 3) [inner.idx[i], inner.idx[i + 1]] = [inner.idx[i + 1], inner.idx[i]]; for (let i = 0; i < inner.nor.length; i++) inner.nor[i] *= -1;
  for (const [what, m, v] of [['two cubes apart', apart, 16], ['a hollow cube', together(cube(), inner), 7]]) for (const [op, x, y, want] of [['intersect', m, big, v], ['subtract', big, m, 8000 - v], ['union', m, big, 8000]]) { const r = B.toMesh(B[op](x, y)); near(volumeOf(r), want, 1e-2, `${what}, ${op}`); clean(r, `${what}, ${op}`); }
  const bridge = B.toMesh(B.union(apart, block([-3, -.5, -.5], [3, .5, .5]))); near(volumeOf(bridge), 20, 1e-5, 'a bar of 1 x 1 between two cubes 4 apart'); assert.equal(clean(bridge, 'bridge'), 2, 'one piece');
});
test('13 invalid inputs: a mesh whose own closed parts overlap is refused or counted once, never silently wrong', async () => {
  // Every edge is fine, but two overlapping cubes lie in one mesh, as in many imported models. The space they fill is 12, not 16.
  const B = await bsp(), big = cube([0, 0, 0], 20), far = cube([6, 0, 0]), found = [];
  for (const [name, two, v] of [['two cubes offset by 1', together(cube(), cube([1, 0, 0])), 12], ['a cube of side 1 inside a cube of side 2', together(cube(), cube([0, 0, 0], 1)), 8]]) for (const [what, f, want] of [['shared with a large cube', () => B.intersect(two, big), v], ['cut from a large cube', () => B.subtract(big, two), 8000 - v], ['joined to a cube far away', () => B.union(two, far), v + 8]]) { let got; try { got = volumeOf(B.toMesh(f())); } catch (e) { assert.ok(!(e instanceof TypeError || e instanceof RangeError || e instanceof ReferenceError), e.stack); assert.match(e.message, /\w+ \w+ \w+/); continue; } if (Math.abs(got - want) > 1e-2) found.push(`${name}, ${what}: ${got}, expected ${want} or a refusal`); }
  assert.deepEqual(found, []);
});
test('13 bounds: too many faces are refused, not hung or crashed', async () => { const B = await bsp(); const big = ball(1, 256, 128); say(() => B.union(big, cube()), `a ball of ${big.idx.length / 3} triangles`); });

// ---- The document: combine, undo, redo
async function twoCubes(offset = [1, 0, 0], extra = []) {
  const M = await model(), box = (id, name, t, mat) => ({ op: 'add', type: 'object', id, value: { name, kind: 'mesh', mat, transform: { t, r: [0, 0, 0], s: [1, 1, 1] }, source: { shape: 'box', w: 2, h: 2, d: 2 } } });
  const colour = (id, name, color) => ({ op: 'add', type: 'material', id, value: { name, color, metal: 0, rough: 1 } });
  return M.apply(M.emptyScene('Two cubes'), [colour('m1', 'Red', [.9, .1, .1]), colour('m2', 'Blue', [.1, .1, .9]), box('o1', 'First cube', [0, 0, 0], 'm1'), box('o2', 'Second cube', offset, 'm2'), ...extra]).scene;
}
const worldVolume = (item) => { const m = item.matrix, det = m[0] * (m[5] * m[10] - m[6] * m[9]) - m[4] * (m[1] * m[10] - m[2] * m[9]) + m[8] * (m[1] * m[6] - m[2] * m[5]); return volumeOf(item.mesh) * det; };
test('13 with undo: each operation as an edit, undone and done again exactly', async () => {
  const M = await model();
  for (const [how, v] of OPS) {
    const start = await twoCubes(), h = M.history(start), text = JSON.stringify(start); h.apply([{ op: 'csg', how, a: 'o1', b: 'o2', id: 'o9' }], how); const made = JSON.stringify(h.scene()), draw = () => { const b = M.buildMeshes(h.scene(), 0); assert.deepEqual(b.errors, [], how); return b.items; };
    assert.equal(h.scene().objects.o9?.kind, 'csg', how + ' made no combined object'); assert.equal(draw().length, 1, 'the two shapes are still drawn beside the result'); near(worldVolume(draw()[0]), v, 1e-6, how + ' in the document'); clean(draw()[0].mesh, how + ' in the document');
    assert.equal(JSON.stringify(start), text, 'the scene before was changed'); assert.ok(h.canUndo()); h.undo(); assert.equal(JSON.stringify(h.scene()), text, how + ': undo'); assert.deepEqual(draw().map((i) => +worldVolume(i).toFixed(6)), [8, 8], how + ': two cubes after undo');
    assert.ok(h.canRedo()); h.redo(); assert.equal(JSON.stringify(h.scene()), made, how + ': redo'); near(worldVolume(draw()[0]), v, 1e-6, how + ' after redo');
    // The parts can still be changed: moved 1.5 apart the cubes share 2 x 2 x .5
    h.apply([{ op: 'set', id: 'o2', path: 'transform.t', value: [1.5, 0, 0] }]); near(worldVolume(draw()[0]), { union: 14, intersect: 2, subtract: 6 }[how], 1e-6, how + ' after moving a part'); h.undo(); h.undo(); assert.equal(JSON.stringify(h.scene()), text, how + ': undone twice');
  }
});
test('13 with undo: a cut of a cut, taken back step by step, and a new step after an undo', async () => {
  // First cube without the second is x -1..0, volume 4. Shared with a third cube around (-1, 0, 0) of side 1 it is x -1..-.5, volume .5.
  const M = await model(), third = { op: 'add', type: 'object', id: 'o3', value: { name: 'Third', kind: 'mesh', transform: { t: [-1, 0, 0], r: [0, 0, 0], s: [1, 1, 1] }, source: { shape: 'box', w: 1, h: 1, d: 1 } } }, h = M.history(await twoCubes([1, 0, 0], [third])), at = () => JSON.stringify(h.scene()), volumes = () => { const b = M.buildMeshes(h.scene(), 0); assert.deepEqual(b.errors, []); return b.items.map((i) => +worldVolume(i).toFixed(5)).sort(); }, states = [at()];
  h.apply([{ op: 'csg', how: 'subtract', a: 'o1', b: 'o2', id: 'o8' }]); states.push(at()); assert.deepEqual(volumes(), [1, 4]); h.apply([{ op: 'csg', how: 'intersect', a: 'o8', b: 'o3', id: 'o9' }]); states.push(at()); assert.deepEqual(volumes(), [.5]); clean(M.buildMeshes(h.scene(), 0).items[0].mesh, 'a cut of a cut');
  h.undo(); assert.equal(at(), states[1]); h.undo(); assert.equal(at(), states[0]); assert.deepEqual(volumes(), [1, 8, 8]); assert.equal(h.canUndo(), false); h.redo(); h.redo(); assert.equal(at(), states[2]); assert.equal(h.canRedo(), false); assert.deepEqual(volumes(), [.5]);
  h.undo(); h.apply([{ op: 'csg', how: 'union', a: 'o8', b: 'o3', id: 'o9' }]); assert.equal(h.canRedo(), false, 'the old step can still be done again'); assert.deepEqual(volumes(), [4.5]); h.undo(); assert.equal(at(), states[1]);
});
test('13 invalid inputs: an imported GLB whose parts overlap is refused or counted once in the document too', async () => {
  const M = await model(), C = await engine('codec.mjs', 'importGLB'), chunk = (type, b, fill) => { const n = Math.ceil(b.length / 4) * 4, o = Buffer.alloc(8 + n, fill); o.writeUInt32LE(n, 0); o.writeUInt32LE(type, 4); b.copy(o, 8); return o; };
  const shared = (two) => {
  const parts = [two.pos, two.nor, two.idx].map((a) => Buffer.from(a.buffer, a.byteOffset, a.byteLength)), bin = Buffer.concat(parts), count = two.pos.length / 3; let at = 0;
  const json = { asset: { version: '2.0' }, scene: 0, scenes: [{ nodes: [0] }], nodes: [{ name: 'Pair', mesh: 0 }], meshes: [{ primitives: [{ attributes: { POSITION: 0, NORMAL: 1 }, indices: 2 }] }], buffers: [{ byteLength: bin.length }], bufferViews: parts.map((p) => { const v = { buffer: 0, byteOffset: at, byteLength: p.length }; at += p.length; return v; }), accessors: [{ bufferView: 0, componentType: 5126, count, type: 'VEC3', min: boundsOf(two)[0], max: boundsOf(two)[1] }, { bufferView: 1, componentType: 5126, count, type: 'VEC3' }, { bufferView: 2, componentType: 5125, count: two.idx.length, type: 'SCALAR' }] };
  const body = Buffer.concat([chunk(0x4E4F534A, Buffer.from(JSON.stringify(json)), 32), chunk(0x004E4942, bin, 0)]), head = Buffer.alloc(12); head.writeUInt32LE(0x46546C67, 0); head.writeUInt32LE(2, 4); head.writeUInt32LE(12 + body.length, 8);
  const got = C.importGLB(new Uint8Array(Buffer.concat([head, body]))), s = got.scene ?? got, pair = Object.values(s.objects).find((o) => o.kind === 'mesh'); assert.ok(pair, 'the GLB brought no mesh');
  const add = { op: 'add', type: 'object', id: 'o90', value: { name: 'Large', kind: 'mesh', parent: pair.parent, source: { shape: 'box', w: 20, h: 20, d: 20 } } }, b = M.buildMeshes(M.apply(s, [add, { op: 'csg', how: 'intersect', a: pair.id, b: 'o90', id: 'o91' }]).scene, 0);
    return b.errors.length ? b.errors[0].why : worldVolume(b.items.find((i) => i.id === 'o91'));
  };
  near(shared(together(cube([-3, 0, 0]), cube([3, 0, 0]))), 16, 1e-4, 'two imported cubes apart'); const got = shared(together(cube(), cube([1, 0, 0]))); if (typeof got === 'string') assert.match(got, /\w+ \w+ \w+/); else near(got, 12, 1e-4, 'the space the imported pair fills');
});
test('13 placed parts: scaled, mirrored and turned shapes give the right volume', async () => {
  const M = await model(), base = await twoCubes(); for (const [s, r] of [[[1, 1, 1], [0, 90, 0]], [[-1, 1, 1], [0, 0, 0]], [[1, -1, -1], [0, 0, 0]], [[-1, -1, -1], [90, 0, 0]]]) for (const [how, v] of OPS) { const scene = M.apply(base, [{ op: 'set', id: 'o2', path: 'transform.s', value: s }, { op: 'set', id: 'o2', path: 'transform.r', value: r }, { op: 'csg', how, a: 'o1', b: 'o2', id: 'o9' }]).scene, b = M.buildMeshes(scene, 0), what = `${how}, scale ${s}, turned ${r}`; assert.deepEqual(b.errors, [], what); near(worldVolume(b.items[0]), v, 1e-5, what); clean(b.items[0].mesh, what); }
});
test('13 invalid edits are refused and leave the document alone; an open shape is named', async () => {
  const M = await model(), sheet = { op: 'add', type: 'object', id: 'o3', value: { name: 'Sheet', kind: 'mesh', source: { shape: 'plane', w: 2, d: 2 } } }, group = { op: 'add', type: 'object', id: 'o4', value: { name: 'Group', kind: 'group' } }, s = await twoCubes([1, 0, 0], [sheet, group]), h = M.history(s), text = JSON.stringify(s);
  for (const [what, e] of Object.entries({ 'one shape twice': { a: 'o1', b: 'o1' }, 'a shape that is not there': { a: 'o1', b: 'o77' }, 'a word as operation': { how: 'explode', a: 'o1', b: 'o2' }, 'a group': { a: 'o1', b: 'o4' }, 'no second shape': { a: 'o1' }, prototype: { a: '__proto__', b: 'o1' } })) { say(() => h.apply([{ op: 'csg', how: 'union', ...e }]), what); assert.equal(JSON.stringify(h.scene()), text); assert.equal(h.canUndo(), false, what + ' left a step to undo'); }
  let why = ''; try { const b = M.buildMeshes(M.apply(s, [{ op: 'csg', how: 'subtract', a: 'o1', b: 'o3', id: 'o9' }]).scene, 0); why = b.errors.map((x) => x.why).join(); assert.ok(!b.items.some((i) => i.id === 'o9'), 'an open sheet was used as a solid'); } catch (e) { why = e.message; } assert.match(why, /\w+ \w+ \w+/, 'an open sheet was combined without a word');
});

// ---- Real pixels and the real workspace, in a headless Chrome
const CSP = "default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self' blob: data:; connect-src 'self'";
const pages = {
  '/pixels.html': ['text/html', '<!doctype html><meta charset=utf-8><link rel=stylesheet href=/a.css><canvas id=c width=400 height=400></canvas><script type=module src=/pixels.mjs></script>'],
  '/ui.html': ['text/html', '<!doctype html><html lang=en><meta charset=utf-8><link rel=stylesheet href=/scene/scene.css><link rel=stylesheet href=/a.css><div id=root></div><script type=module src=/ui.mjs></script>'],
  '/a.css': ['text/css', 'html,body{margin:0;height:100%}#c{display:block;width:400px;height:400px}#root{height:100vh}body{--bg:#fbf8f1;--side:#f0eadd;--card:#fff;--text:#1e2126;--muted:#5b5f67;--line:#1e212617;--accent:#ffc53d;--on-accent:#1b1d21;--focus:#00798f;--ok:#1d6b45;--wait:#7a5200;--problem:#a92b26;--accent-edge:#8a5f00}'],
  '/pixels.mjs': ['text/javascript', `import {createRenderer} from '/scene/gl.mjs'; import {load, buildMeshes} from '/scene/model.mjs';
    const R = createRenderer(document.getElementById('c'), {preserve: true});
    window.draw = (text, eye, target) => { if (!R) throw new Error('no WebGL2'); const s = load(text), b = buildMeshes(s, 0); if (b.errors.length) throw new Error(b.errors[0].why); R.setScene(b.items, b.materials, {}, {lights: [{type: 'sun', direction: [-.3, -.4, -1], intensity: 2}], intensity: .4}); if (R.render({eye, target, up: [0, 1, 0], fov: 40}, {aa: 'off', background: [0, 1, 0, 1]}) === false) throw new Error('nothing was drawn'); return new Promise((f) => requestAnimationFrame(() => requestAnimationFrame(() => f(b.items.length)))); };
    window.ready = true;`],
  '/ui.mjs': ['text/javascript', `import {openScene} from '/scene/ui.mjs'; import {load, save} from '/scene/model.mjs';
    window.start = (text) => { window.ui = openScene(document.getElementById('root'), {scene: load(text), save: async () => ({revision: 1}), exportFile: async (f) => ({name: f.name}), importFile: async () => null, artifactTexture: async () => null, close() {}}); }; window.text = () => save(window.ui.getScene()); window.ready = true;`],
};
let server, child, home, socket, call, base, broken = null;
const wait = (ms) => new Promise((f) => setTimeout(f, ms));
before(async () => {
  try {
    server = createServer(async (q, a) => { const path = new URL(q.url, 'http://x').pathname, own = pages[path]; try { if (!own && !/^\/scene\/[\w-]+\.(mjs|css)$/.test(path)) throw 0; const [type, body] = own || [extname(path) === '.css' ? 'text/css' : 'text/javascript', await readFile(join(root, path))]; a.writeHead(200, { 'content-type': type, 'cache-control': 'no-store', 'content-security-policy': CSP }); a.end(body); } catch { a.writeHead(404); a.end(); } });
    await new Promise((f) => server.listen(0, '127.0.0.1', f)); base = `http://127.0.0.1:${server.address().port}`; home = await mkdtemp(join(tmpdir(), 'denbox-accept13-'));
    child = spawn(process.env.CHROME || '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', ['--headless=new', '--use-mock-keychain', '--password-store=basic', `--user-data-dir=${home}`, '--remote-debugging-port=0', '--no-first-run', '--no-default-browser-check', '--disable-background-networking', '--disable-component-update', '--disable-sync', '--disable-extensions', '--mute-audio', '--window-size=1280,800', 'about:blank'], { stdio: ['ignore', 'ignore', 'pipe'] });
    const ws = await new Promise((ok, no) => { let t = ''; const late = setTimeout(() => no(new Error('Chrome did not start: ' + t.slice(-300))), 30000); child.on('error', no); child.stderr.on('data', (d) => { t += d; const m = /ws:\/\/\S+/.exec(t); if (m) { clearTimeout(late); ok(m[0]); } }); });
    socket = new WebSocket(ws); await new Promise((f, g) => { socket.onopen = f; socket.onerror = () => g(new Error('no connection to Chrome')); }); let id = 0; const open = new Map(); socket.onmessage = (e) => { const m = JSON.parse(e.data); open.get(m.id)?.(m); open.delete(m.id); };
    call = (method, params = {}, sessionId) => new Promise((ok, no) => { const late = setTimeout(() => no(new Error(method + ' was not answered in 30 seconds')), 30000); open.set(++id, (m) => clearTimeout(late) || m.error ? no(new Error(method + ': ' + m.error.message)) : ok(m.result)); socket.send(JSON.stringify({ id, method, params, sessionId })); });
  } catch (e) { broken = e; }
});
after(async () => {
  socket?.close(); if (child && child.exitCode === null && child.signalCode === null) { const gone = new Promise((f) => child.once('exit', f)); child.kill('SIGTERM'); await Promise.race([gone, wait(5000)]); if (child.exitCode === null && child.signalCode === null) child.kill('SIGKILL'); }
  server?.closeAllConnections(); server?.close(); if (home?.includes('denbox-accept13-')) await rm(home, { recursive: true, force: true, maxRetries: 5, retryDelay: 200 }).catch(() => {});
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
const F = 200 / Math.tan(20 * Math.PI / 180); // 400 dots high, 40 degrees
const covered = (p) => { let n = 0; for (let y = 0; y < 400; y++) for (let x = 0; x < 400; x++) { const [r, g, b] = p.at(x, y); if (!(g > 200 && r < 60 && b < 60)) n++; } return n; };
// Seen from the axis x = ex at distance D: the outline of a box is the widest reach of its near and far corners
const outline = (x0, x1, ex, D) => { const pts = []; for (const z of [1, -1]) for (const x of [x0, x1]) for (const y of [-1, 1]) pts.push([(x - ex) * F / (D - z), y * F / (D - z)]); pts.sort((a, b) => a[0] - b[0] || a[1] - b[1]); const half = (l) => { const o = []; for (const p of l) { while (o.length > 1 && (o.at(-1)[0] - o.at(-2)[0]) * (p[1] - o.at(-2)[1]) - (o.at(-1)[1] - o.at(-2)[1]) * (p[0] - o.at(-2)[0]) <= 0) o.pop(); o.push(p); } return o.slice(0, -1); }, q = [...half(pts), ...half([...pts].reverse())]; return Math.abs(q.reduce((s, a, i) => { const b = q[(i + 1) % q.length]; return s + a[0] * b[1] - a[1] * b[0]; }, 0)) / 2; };
test('13 pixels: outlines of the three results, a tunnel to look through, and undo', async () => {
  const M = await engine('model.mjs', 'apply', 'save', 'history'), p = await page('/pixels.html', 400, 400), D = 10, seen = async (scene, ex) => { assert.equal(await p.js(`draw(${JSON.stringify(M.save(scene))}, [${ex}, 0, ${D}], [${ex}, 0, 0])`), 1, 'one thing is drawn'); return p.shot(); };
  try {
    const s = await twoCubes(); for (const [how, x0, x1] of [['union', -1, 2], ['intersect', 0, 1], ['subtract', -1, 0]]) { const n = covered(await seen(M.apply(s, [{ op: 'csg', how, a: 'o1', b: 'o2', id: 'o9' }]).scene, .5)), want = outline(x0, x1, .5, D); near(n / want, 1, .015, `${how}: ${n} dots, by geometry ${Math.round(want)}`); }
    // A square tunnel of side 1 seen along its axis: the far opening shows the background, the walls around it do not
    const h = M.history(await twoCubes([0, 0, 0], [['w', 1], ['h', 1], ['d', 4]].map(([k, value]) => ({ op: 'set', id: 'o2', path: 'source.' + k, value })))); h.apply([{ op: 'csg', how: 'subtract', a: 'o1', b: 'o2', id: 'o9' }]); const q = await seen(h.scene(), 0), full = (2 * F / (D - 1)) ** 2, hole = (F / (D + 1)) ** 2; near(covered(q) / (full - hole), 1, .015, 'dots around the tunnel');
    let open = 0; for (let y = 150; y < 250; y++) for (let x = 150; x < 250; x++) { const [r, g, b] = q.at(x, y); if (g > 200 && r < 60 && b < 60) open++; } near(open / hole, 1, .05, `the opening: ${open} dots, by geometry ${Math.round(hole)}`);
    h.undo(); assert.equal(await p.js(`draw(${JSON.stringify(M.save(h.scene()))}, [0, 0, ${D}], [0, 0, 0])`), 2); const back = await p.shot(), mid = back.at(200, 200); assert.ok(!(mid[1] > 200 && mid[0] < 60), 'the tunnel is still there after undo');
  } finally { await p.close(); }
});

/** The workspace with a scene, and a person's hands: real mouse and keys, controls found by the words on them. */
async function workspace(scene) {
  const M = await engine('model.mjs', 'save'), p = await page('/ui.html', 1280, 800); await p.js(`start(${JSON.stringify(M.save(scene))})`); await p.until(`document.querySelector('#root canvas')?.getBoundingClientRect().width > 100`, 'the picture'); await wait(500);
  const spot = (word) => p.js(`(()=>{const w=${JSON.stringify(word)},name=(e)=>(e.getAttribute('aria-label')||e.textContent||'').trim(),l=[...document.querySelectorAll('button,[role=tab],[role=menuitem]')].filter(e=>{const b=e.getBoundingClientRect();return b.width&&b.height&&!e.disabled}),e=l.find(e=>name(e)===w&&e.closest('[role=menu]'))||l.find(e=>name(e)===w)||l.find(e=>name(e).startsWith(w));if(!e)return null;e.scrollIntoView({block:'nearest'});const b=e.getBoundingClientRect();return[b.x+b.width/2,b.y+b.height/2]})()`);
  const click = async (word) => { const at = await spot(word); assert.ok(at, `there is no button "${word}" in the workspace that can be used`); for (const type of ['mouseMoved', 'mousePressed', 'mouseReleased']) await p.cmd('Input.dispatchMouseEvent', { type, x: at[0], y: at[1], button: type === 'mouseMoved' ? 'none' : 'left', clickCount: type === 'mouseMoved' ? 0 : 1 }); await wait(250); };
  const press = async (at) => { for (const type of ['mouseMoved', 'mousePressed', 'mouseReleased']) await p.cmd('Input.dispatchMouseEvent', { type, x: at[0], y: at[1], button: type === 'mouseMoved' ? 'none' : 'left', clickCount: type === 'mouseMoved' ? 0 : 1 }); await wait(80); };
  // A choice is made with typed letters, as from the keyboard; only the focus is put on the list by script. "want" names the choice by its words or its value.
  const lists = "[...document.querySelectorAll('#root select')].filter(e=>e.getBoundingClientRect().width&&[...e.options].some(o=>/Choose|Join|Cut|share/.test(o.text)))";
  const pick = async (i, want) => {
    const r = await p.js(`(()=>{const s=${lists}[${i}];if(!s)return{no:'there is no choice number ${i}'};const o=[...s.options].find(o=>${want}.test(o.text)||${want}.test(o.value));if(!o)return{no:'not offered: '+[...s.options].map(o=>o.text)};s.scrollIntoView({block:'nearest'});s.focus();return{text:o.text,value:o.value,now:s.value}})()`); assert.equal(r.no, undefined, String(want)); if (r.now === r.value) return;
    for (const c of r.text) await p.cmd('Input.dispatchKeyEvent', { type: 'char', text: c, unmodifiedText: c, key: c }); await wait(200); assert.equal(await p.js(`${lists}[${i}]?.value`), r.value, `typing "${r.text}" in the list did not choose it`);
  };
  // A field for a length shows mm, cm or m as it fits, so the unit is typed with the number
  const number = async (path, value) => { const at = await p.js(`(()=>{const e=[...document.querySelectorAll('#root :is(input[type=number],input[data-length])')].find(e=>(e.dataset.k||'').endsWith(${JSON.stringify(path)}));if(!e)return null;e.scrollIntoView({block:'center'});const b=e.getBoundingClientRect();return[b.x+b.width/3,b.y+b.height/2,'length' in e.dataset]})()`); assert.ok(at, 'there is no number field for ' + path); await press(at); await p.cmd('Input.dispatchKeyEvent', { type: 'rawKeyDown', key: 'a', code: 'KeyA', windowsVirtualKeyCode: 65, modifiers: 4, commands: ['selectAll'] }); await p.cmd('Input.insertText', { text: value + (at[2] ? ' m' : '') }); for (const type of ['rawKeyDown', 'keyUp']) await p.cmd('Input.dispatchKeyEvent', { type, key: 'Tab', code: 'Tab', windowsVirtualKeyCode: 9 }); await wait(150); };
  const key = async (k, modifiers = 0) => { for (const type of ['rawKeyDown', 'keyUp']) await p.cmd('Input.dispatchKeyEvent', { type, key: k, code: k.length === 1 ? 'Key' + k.toUpperCase() : k, windowsVirtualKeyCode: k === 'Escape' ? 27 : k.toUpperCase().charCodeAt(0), modifiers }); await wait(300); };
  const doc = async () => JSON.parse(await p.js('text()')), combine = async (how, a = /^First cube$/, b = /^Second cube$/) => { await click('Tools'); if (!await spot('Combine shapes')) await click('All tools'); await click('Combine shapes'); await pick(2, how); await pick(0, a); await pick(1, b); };
  const words = () => p.js(`document.querySelector('#root').innerText+' '+[...document.querySelectorAll('[role=status],[role=alert],[aria-live]')].map(e=>e.textContent).join(' ')`);
  return { ...p, spot, click, pick, number, key, doc, combine, words };
}
const uiScene = async (extra) => { const M = await model(); let s = await twoCubes([1, 0, 0], extra); return M.apply(s, [{ op: 'set', id: 'camera', path: 'eye', value: [.5, 0, 12] }, { op: 'set', id: 'camera', path: 'target', value: [.5, 0, 0] }, ...[['bloom', 0], ['grain', 0], ['backdrop', [0, 1, 0]]].map(([path, value]) => ({ op: 'set', id: 'look', path, value }))]).scene; };
test('13 in the workspace: a person joins, cuts and intersects two cubes, sees it, undoes it and does it again', async () => {
  const p = await workspace(await uiScene()); try {
    // Which of the three parts of the picture are filled: x = -.5 only in A, .5 in both, 1.5 only in B. Read from the screen at the front faces.
    const parts = async () => { await p.js('document.activeElement?.blur()'); await wait(500); const r = await p.js(`(()=>{const l=[...document.querySelectorAll('#root canvas')].map(e=>e.getBoundingClientRect()).sort((a,b)=>b.width*b.height-a.width*a.height)[0];return[l.x,l.y,l.width,l.height]})()`), fov = (await p.doc()).camera.fov * Math.PI / 180, k = r[3] / 2 / Math.tan(fov / 2) / 11, s = await p.shot(), look = (x, y) => s.at(Math.round(r[0] + r[2] / 2 + (x - .5) * k), Math.round(r[1] + r[3] / 2 - y * k)); return [-.5, .5, 1.5].map((x) => { const c = look(x, .55); return c[1] > c[0] + 40 && c[1] > c[2] + 40 ? 0 : 1; }).join(''); };
    const objects = async () => JSON.stringify((await p.doc()).objects), start = await objects(); assert.equal(await parts(), '111', 'the two cubes before');
    for (const [name, op, how, see, v] of [['union', 'union', /Join/, '111', 12], ['difference', 'subtract', /Cut/, '100', 4], ['intersection', 'intersect', /share/, '010', 4]]) {
      await p.combine(how); await p.click('Combine'); const made = await objects(), cut = Object.values(JSON.parse(made)).find((o) => o.kind === 'csg'); assert.ok(cut, `${name}: nothing was combined. The workspace says: ${(await p.words()).slice(-300)}`); assert.equal(cut.source.op, op);
      const M = await model(), b = M.buildMeshes(M.load(await p.js('text()')), 0); near(worldVolume(b.items[0]), v, 1e-5, name + ' made in the workspace'); assert.match(await p.words(), new RegExp(`\\b${v} m³`), `${name}: the volume ${v} is not shown to the person`); assert.equal(await parts(), see, name + ' on the screen');
      await p.click('Undo'); assert.equal(await objects(), start, name + ': Undo'); assert.equal(await parts(), '111', name + ' undone on the screen'); await p.click('Redo'); assert.equal(await objects(), made, name + ': Redo'); assert.equal(await parts(), see, name + ' done again on the screen');
      await p.key('z', 4); assert.equal(await objects(), start, name + ': Command Z');
    }
  } finally { await p.close(); }
});
test('13 in the workspace: shapes that cannot be combined are refused with a reason and nothing changes', async () => {
  const thing = (id, name, t, source) => ({ op: 'add', type: 'object', id, value: { name, kind: 'mesh', transform: { t, r: [0, 0, 0], s: [1, 1, 1] }, source } });
  const p = await workspace(await uiScene([thing('o3', 'Open sheet', [0, 0, 0], { shape: 'plane', w: 3, d: 3 }), thing('o4', 'Distant cube', [9, 0, 0], { shape: 'box', w: 2, h: 2, d: 2 })])); try {
    const was = await p.js('text()'); for (const [what, how, other, reason] of [['an open sheet', /Cut/, /^Open sheet$/, /open|closed|solid/i], ['a cube far away, cut', /Cut/, /^Distant cube$/, /touch|nothing/i], ['a cube far away, shared part', /share/, /^Distant cube$/, /touch|nothing/i]]) {
      await p.combine(how, /^First cube$/, other); await p.js(`(()=>{window.said=[];window.watch?.disconnect();window.watch=new MutationObserver(l=>{for(const m of l)for(const n of m.addedNodes)window.said.push(n.textContent)});window.watch.observe(document.querySelector('#root'),{childList:true,subtree:true})})()`); await p.click('Combine'); const now = JSON.parse(await p.js('text()')); assert.deepEqual(now.objects, JSON.parse(was).objects, what + ' changed the scene'); const said = (await p.js('window.said')).join(' | ').slice(0, 600); assert.match(said, reason, `${what}: no reason was shown, only "${said}"`);
    }
  } finally { await p.close(); }
});
test('13 in the workspace: from nothing, with only what is on the screen', async () => {
  const M = await model(), p = await workspace(M.emptyScene('Empty')); try {
    const ids = []; for (const x of [0, 1]) { await p.click('Add'); await p.click('Box'); const id = Object.keys((await p.doc()).objects).find((k) => !ids.includes(k)); assert.ok(id, 'Add, Box added nothing'); ids.push(id); await p.click('Settings'); for (const k of ['w', 'h', 'd']) await p.number(id + 'source.' + k, 2); for (const [i, v] of [x, 1, 0].entries()) await p.number(`${id}transform.t.${i}`, v); }
    const d = await p.doc(); for (const [i, id] of ids.entries()) assert.deepEqual([d.objects[id].source.w, d.objects[id].source.h, d.objects[id].source.d, ...d.objects[id].transform.t], [2, 2, 2, i, 1, 0], 'the cube as typed in');
    await p.click('Tools'); if (!await p.spot('Combine shapes')) await p.click('All tools'); await p.click('Combine shapes'); await p.pick(2, /Join/);
    for (const [i, id] of ids.entries()) await p.pick(i, new RegExp(`^${id}$`));
    await p.click('Combine'); const built = M.buildMeshes(M.load(await p.js('text()')), 0); assert.equal(built.items.length, 1, 'one thing is left'); near(worldVolume(built.items[0]), 12, 1e-5, 'two typed-in cubes joined');
  } finally { await p.close(); }
});

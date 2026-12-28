// Curved patches: they are cut into more triangles where they bend and where the camera is near, never more than allowed, and no gap opens
// where two patches meet.
// Run: node --test tests/scene/accept/11.test.mjs
// Expected results come from the Bernstein formula and from counting edges here, not from the engine. The last tests read real pixels and use the real workspace in headless Chrome.
import test, { after } from 'node:test';
import assert from 'node:assert/strict';
import { spawn } from 'node:child_process';
import { createServer } from 'node:http';
import { mkdtemp, readFile, rm, writeFile } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join, resolve } from 'node:path';

const root = resolve(import.meta.dirname, '../../..');
async function engine(name, ...wanted) {
  let m; try { m = await import(`../../../scene/${name}.mjs`); } catch (e) { assert.fail(`scene/${name}.mjs cannot be loaded, so nothing here can be tested: ${e.message}`); }
  for (const w of wanted) assert.equal(typeof m[w], 'function', `scene/${name}.mjs does not export ${w}(), which this test calls`);
  return m;
}
const curve = () => engine('curve', 'patch', 'tessellate');

// ---- Mathematics of its own
const sub = (a, b) => a.map((x, i) => x - b[i]), dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2], len = (a) => Math.sqrt(dot(a, a));
const cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
const random = (s) => () => { s = s + 0x6d2b79f5 | 0; let t = Math.imul(s ^ s >>> 15, 1 | s); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; };
const bern = (t) => [(1 - t) ** 3, 3 * t * (1 - t) ** 2, 3 * t * t * (1 - t), t ** 3];
const dbern = (t) => [-3 * (1 - t) ** 2, 3 * (1 - t) ** 2 - 6 * t * (1 - t), 6 * t * (1 - t) - 3 * t * t, 3 * t * t];
/** The place on one patch, straight from its sixteen points. */
const onPatch = (c, u, v) => { const a = bern(u), b = bern(v); return [0, 1, 2].map((k) => c.reduce((s, p, q) => s + b[q >> 2] * a[q % 4] * p[k], 0)); };
/** n by n patches over the square 0..n. Heights are free, x and z run evenly, so the true height over any place is known. Every patch starts at another corner. */
function sheet(n, height, turned = true) {
  const g = Array.from({ length: 3 * n + 1 }, (_, i) => Array.from({ length: 3 * n + 1 }, (_, j) => height(j / 3, i / 3))), ctrls = [];
  for (let z = 0; z < n; z++) for (let x = 0; x < n; x++) {
    let c = []; for (let i = 3; i >= 0; i--) for (let j = 0; j < 4; j++) c.push([(x * 3 + j) / 3, g[z * 3 + i][x * 3 + j], (z * 3 + i) / 3]);
    for (let k = turned ? (x + 2 * z) % 4 : 0; k > 0; k--) c = c.map((_, q) => c[(3 - q % 4) * 4 + (q >> 2)]); // a quarter turn keeps the front
    ctrls.push(c);
  }
  const at = (x, z) => { const X = Math.min(n - 1, Math.max(0, Math.floor(x))), Z = Math.min(n - 1, Math.max(0, Math.floor(z))), a = bern(x - X), b = bern(z - Z); let y = 0; for (let i = 0; i < 4; i++) for (let j = 0; j < 4; j++) y += b[i] * a[j] * g[Z * 3 + i][X * 3 + j]; return y; };
  /** The true normals at a place, pointing up: one inside a patch, one of every patch that meets there on a rim. */
  const normals = (x, z) => { const cells = (v) => [Math.floor(v), Math.ceil(v) - 1].filter((q, i, a) => q >= 0 && q < n && a.indexOf(q) === i), out = []; for (const X of cells(x)) for (const Z of cells(z)) { const a = bern(x - X), b = bern(z - Z), da = dbern(x - X), db = dbern(z - Z); let dx = 0, dz = 0; for (let i = 0; i < 4; i++) for (let j = 0; j < 4; j++) { const y = g[Z * 3 + i][X * 3 + j]; dx += b[i] * da[j] * y; dz += db[i] * a[j] * y; } const l = Math.hypot(dx, 1, dz); out.push([-dx / l, 1 / l, -dz / l]); } return out; };
  return { n, ctrls, at, normals };
}
const hills = (n, seed, high = 1.2) => { const r = random(seed); return sheet(n, () => r() * high); };
const waves = (n) => sheet(n, (x, z) => .25 * Math.sin(x * 2.1) * Math.cos(z * 1.7));
const corner = (m, i) => [m.pos[i * 3], m.pos[i * 3 + 1], m.pos[i * 3 + 2]], count = (m) => m.idx.length / 3;
const faces = (m) => Array.from({ length: count(m) }, (_, t) => [0, 1, 2].map((k) => corner(m, m.idx[t * 3 + k])));
/** Edges by exact position: no welding with a tolerance, so that the smallest gap counts. */
function seams(m) {
  const id = (p) => p.map((x) => x + 0).join(), all = new Map(); let pinched = 0;
  for (const f of faces(m)) { const k = f.map(id); if (new Set(k).size < 3) { pinched++; continue; } for (let i = 0; i < 3; i++) { const a = k[i], b = k[(i + 1) % 3], key = a < b ? a + '|' + b : b + '|' + a, e = all.get(key) || { there: 0, back: 0, ends: [f[i], f[(i + 1) % 3]] }; a < b ? e.there++ : e.back++; all.set(key, e); } }
  const list = [...all.values()]; return { open: list.filter((e) => e.there + e.back === 1), many: list.filter((e) => e.there + e.back > 2), turned: list.filter((e) => e.there + e.back === 2 && e.there !== e.back), pinched };
}
function noCracks(m, n, what) {
  const s = seams(m), rim = ([a, b]) => [0, 2].some((k) => [0, n].some((v) => Math.abs(a[k] - v) < 1e-6 && Math.abs(b[k] - v) < 1e-6)), inside = s.open.filter((e) => !rim(e.ends));
  assert.equal(inside.length, 0, `${what}: ${inside.length} open edges inside the surface, the first at ${JSON.stringify(inside[0]?.ends)}`);
  assert.equal(s.many.length, 0, `${what}: edges with more than two triangles`); assert.equal(s.turned.length, 0, `${what}: neighbours face opposite ways`);
  const area = faces(m).reduce((a, [p, q, r]) => a + cross(sub(q, p), sub(r, p))[1] / 2, 0); assert.ok(Math.abs(Math.abs(area) - n * n) < 1e-4, `${what}: seen from above it covers ${area}, not ${n * n}`);
}
function sound(m, what) {
  const n = m.pos.length / 3; assert.ok(count(m) > 0 && Number.isInteger(count(m)), `${what}: no triangles`); assert.ok(m.nor.length === n * 3 && m.uv.length === n * 2, `${what}: normals or uv are missing`);
  assert.ok(m.idx.every((i) => i < n), `${what}: an index points outside`); assert.ok([...m.pos, ...m.nor, ...m.uv].every(Number.isFinite), `${what}: a number is not finite`);
  for (let i = 0; i < n; i++) assert.ok(Math.abs(Math.hypot(m.nor[i * 3], m.nor[i * 3 + 1], m.nor[i * 3 + 2]) - 1) < 1e-4, `${what}: normal ${i} is not one long`);
  assert.equal(m.groups.reduce((a, g) => a + g.count, 0), m.idx.length, `${what}: the groups do not cover all triangles`);
}
/** The largest distance between the triangles and the true surface, by sampling inside every triangle. */
function error(m, at) {
  let worst = 0; for (const [a, b, c] of faces(m)) { const n = cross(sub(b, a), sub(c, a)), up = Math.abs(n[1]) / (len(n) || 1); for (let i = 0; i <= 6; i++) for (let j = 0; i + j <= 6; j++) { const p = [0, 1, 2].map((k) => (a[k] * i + b[k] * j + c[k] * (6 - i - j)) / 6); worst = Math.max(worst, Math.abs(p[1] - at(p[0], p[2])) * up); } }
  return worst;
}
const mm = (x) => (x * 1000).toFixed(3) + ' mm';

test('11: every corner lies on the true surface and its normal is the true one', async () => {
  const C = await curve();
  for (const seed of [1, 2, 3]) {
    const s = hills(3, seed), m = C.tessellate(s.ctrls.map((c) => C.patch(c)), { eye: [1, 2, 1], tolerance: .005, budget: 50000 }); sound(m, 'hills');
    for (let i = 0; i < m.pos.length / 3; i++) {
      const [x, y, z] = corner(m, i); assert.ok(Math.abs(y - s.at(x, z)) < 2e-6, `corner ${i} is ${mm(y - s.at(x, z))} off the surface`);
      const N = [m.nor[i * 3], m.nor[i * 3 + 1], m.nor[i * 3 + 2]], c = Math.max(...s.normals(x, z).map((w) => dot(w, N))); assert.ok(c > .9999, `the normal at ${x}, ${z} is ${Math.acos(Math.min(1, c)) * 57.3} degrees off or points down`);
    }
    for (const [t, [a, b, c]] of faces(m).entries()) assert.ok(cross(sub(b, a), sub(c, a))[1] >= 0, `triangle ${t} is folded over: it faces down while the surface faces up`);
    // uv names the place on the patch, so a picture on the surface sits right. Each patch keeps its own material.
    for (const c of s.ctrls) { const one = C.tessellate([C.patch(c)], { tolerance: .005 }), seen = new Set(); for (let i = 0; i < one.pos.length / 3; i++) { const u = one.uv[i * 2], v = one.uv[i * 2 + 1]; seen.add(u + ' ' + v); assert.ok(len(sub(onPatch(c, u, v), corner(one, i))) < 2e-6, `uv ${u}, ${v} does not lead to its corner`); } for (const q of ['0 0', '1 0', '0 1', '1 1']) assert.ok(seen.has(q), `the corner uv ${q} is missing`); }
    const two = C.tessellate(s.ctrls.map((c, i) => C.patch(c, i % 3)), { tolerance: .005 }); for (const g of two.groups) for (let k = g.start; k < g.start + g.count; k += 3) { const p = [0, 1, 2].map((q) => corner(two, two.idx[k + q])), X = Math.floor((p[0][0] + p[1][0] + p[2][0]) / 3), Z = Math.floor((p[0][2] + p[1][2] + p[2][2]) / 3); assert.equal(g.mat, (Z * 3 + X) % 3, `a triangle of patch ${Z * 3 + X} has the wrong material`); }
  }
});

test('11: it subdivides by shape: flat stays coarse, curved gets fine, error follows the tolerance', async () => {
  const C = await curve(), flat = sheet(1, () => .3, false), f = C.tessellate([C.patch(flat.ctrls[0])], { tolerance: .001 }); assert.equal(count(f), 2, 'a flat patch needs two triangles');
  const half = sheet(2, (x, z) => x <= 1 ? 0 : Math.sin((x - 1) * 5) * .4), m = C.tessellate(half.ctrls.map((c) => C.patch(c)), { tolerance: .002, budget: 50000 }), on = faces(m).map((t) => (t[0][0] + t[1][0] + t[2][0]) / 3), a = on.filter((x) => x < 1).length, b = on.filter((x) => x > 1).length; assert.ok(b > a * 3, `${a} triangles on the flat half, ${b} on the curved one`);
  const s = hills(2, 5); let last = 0;
  for (const tolerance of [.05, .01, .002]) { const m = C.tessellate(s.ctrls.map((c) => C.patch(c)), { tolerance, budget: 200000 }), e = error(m, s.at); assert.ok(e <= tolerance * 2, `tolerance ${mm(tolerance)} but the triangles are up to ${mm(e)} away`); assert.ok(count(m) > last); last = count(m); }
});

test('11: a twist that is flat along all rims and one diagonal is still subdivided', async () => {
  // Only the two middle points off the diagonal move, one up and one down: height 9u(1-u)v(1-v)(u-v), largest .161 at u .72, v .28. Rims and the line u = v stay at 0.
  const C = await curve(), up = (x, z) => x > .3 && x < .4 && z > .3 && z < .4 ? 1 : x > .6 && x < .7 && z > .6 && z < .7 ? -1 : 0, s = sheet(1, up, false);
  const turned = [s.ctrls[0]]; turned.push(s.ctrls[0].map((_, q) => s.ctrls[0][(3 - q % 4) * 4 + (q >> 2)]));
  for (const [i, c] of turned.entries()) { const m = C.tessellate([C.patch(c)], { tolerance: .002, budget: 20000 }), e = error(m, s.at); assert.ok(e <= .004, `turned by ${i * 90} degrees: ${count(m)} triangles, up to ${mm(e)} from the surface with a tolerance of 2 mm`); }
});

test('11: no bend is missed when all four rims are straight', async () => {
  // Twelve rim points at height 0, only the four in the middle move: every hint of the bend is inside the patch
  const C = await curve(), bad = [], G = 64, grid = (s) => { const g = { pos: [], idx: [] }; for (let i = 0; i <= G; i++) for (let j = 0; j <= G; j++) { g.pos.push(j / G, s.at(j / G, i / G), i / G); if (i < G && j < G) { const a = i * (G + 1) + j, b = a + G + 1; g.idx.push(a, b, a + 1, a + 1, b, b + 1); } } return g; }; let worst = 0;
  for (let k = 0; k < 80; k++) { const r = random(500 + k), s = sheet(1, (x, z) => x > .1 && x < .9 && z > .1 && z < .9 ? r() * 2 - 1 : 0, false), m = C.tessellate(s.ctrls.map((c) => C.patch(c)), { tolerance: .002, budget: 50000 }), e = error(m, s.at); noCracks(m, 1, `middle ${k}`); assert.ok(error(grid(s), s.at) < .002, 'a plain grid of 8192 triangles misses the tolerance too, so this demand is unfair'); worst = Math.max(worst, e); if (e > .004) bad.push(k); }
  assert.equal(bad.length, 0, `${bad.length} of 80 patches are further off than twice the tolerance of 2 mm, the worst ${mm(worst)}`);
});

test('11: the triangle budget is never passed, is used, and buys accuracy', async () => {
  const C = await curve(), s = hills(4, 9), p = s.ctrls.map((c) => C.patch(c)); let before = Infinity;
  for (const budget of [32, 33, 50, 100, 333, 1000, 5000, 20000]) for (const eye of [null, [0, .5, 0], [2, .6, 2]]) {
    const m = C.tessellate(p, { eye, tolerance: 1e-6, budget }); assert.ok(count(m) <= budget, `${count(m)} triangles with a budget of ${budget}`); if (budget >= 100) assert.ok(count(m) >= budget * .4, `only ${count(m)} of ${budget} triangles used although more are needed`); noCracks(m, 4, `budget ${budget}`);
    if (!eye) { const e = error(m, s.at); assert.ok(e <= before * 1.05, `${budget} triangles are worse than fewer: ${mm(e)} after ${mm(before)}`); before = e; }
  }
  for (const budget of [31, 1, 0, -5, NaN]) assert.throws(() => C.tessellate(p, { budget }), (e) => e.message.length > 10 && !(e instanceof TypeError), `sixteen patches cannot be drawn with a budget of ${budget}, and that must be said`);
});

test('11: detail grows near the camera and follows it', async () => {
  const C = await curve(), s = waves(6), p = s.ctrls.map((c) => C.patch(c)), make = (eye) => C.tessellate(p, { eye, tolerance: .004, budget: 200000 });
  const around = (m, x, z) => faces(m).filter((f) => Math.hypot((f[0][0] + f[1][0] + f[2][0]) / 3 - x, (f[0][2] + f[1][2] + f[2][2]) / 3 - z) < 1.5).length;
  const a = make([.5, .6, .5]), b = make([5.5, .6, 5.5]), nearA = around(a, .5, .5), farA = around(a, 5.5, 5.5), nearB = around(b, 5.5, 5.5), farB = around(b, .5, .5);
  assert.ok(nearA > farA * 2, `eye at one corner: ${nearA} triangles near, ${farA} far`); assert.ok(nearB > farB * 2, `eye at the other corner: ${nearB} near, ${farB} far`); assert.ok(nearA > farB && nearB > farA, 'the detail does not follow the eye');
  // More triangles must also mean a truer surface there, also when the budget is what limits it
  const off = (m, x, z) => { const near = faces(m).flatMap((f, t) => Math.hypot((f[0][0] + f[1][0] + f[2][0]) / 3 - x, (f[0][2] + f[1][2] + f[2][2]) / 3 - z) < 1.2 ? [...m.idx.slice(t * 3, t * 3 + 3)] : []); return error({ pos: m.pos, idx: near }, s.at); };
  for (const [budget, tolerance] of [[200000, .004], [600, 1e-6]]) for (const [x, z, X, Z] of [[.5, .5, 5.5, 5.5], [5.5, 5.5, .5, .5]]) { const m = C.tessellate(p, { eye: [x, .6, z], tolerance, budget }), near = off(m, x, z), far = off(m, X, Z); assert.ok(near * 2 < far, `eye ${x}, ${z}, budget ${budget}: ${mm(near)} off near the eye, ${mm(far)} off far from it`); }
  let last = Infinity; for (const y of [1, 3, 9, 27, 81]) { const n = count(make([3, y, 3])); assert.ok(n <= last, `more triangles from ${y} m than from closer`); last = n; } assert.ok(count(make([3, 1, 3])) > last * 3, 'coming closer hardly adds detail');
});

test('11: no cracks between neighbours, from any eye and with any turn of the patches', async () => {
  const C = await curve(), r = random(11); let mixed = 0;
  for (let k = 0; k < 60; k++) { const n = 2 + k % 3, s = hills(n, 100 + k, k % 5 ? 1.2 : 4), eye = k % 4 ? [r() * n, r() * 2, r() * n] : [1, s.at(1, r() * n), r() * n], m = C.tessellate(s.ctrls.map((c) => C.patch(c)), { eye, tolerance: .003 + r() * .05, budget: 80000 }); noCracks(m, n, `sheet ${k}, eye ${eye}`); const per = Array(n * n).fill(0); for (const f of faces(m)) per[Math.floor((f[0][2] + f[1][2] + f[2][2]) / 3) * n + Math.floor((f[0][0] + f[1][0] + f[2][0]) / 3)]++; if (Math.max(...per) > Math.min(...per) * 2) mixed++; }
  assert.ok(mixed >= 30, `neighbours differ in detail in only ${mixed} of 60 sheets, so cracks were hardly tried`);
  // A flat patch beside a wild one: the shared rim has to follow the wild one
  const wild = sheet(2, (x, z) => x < 1 ? 0 : Math.sin(z * 9 + x) * .5), m = C.tessellate(wild.ctrls.map((c) => C.patch(c)), { eye: [1.9, .2, .3], tolerance: .003, budget: 80000 }); noCracks(m, 2, 'flat beside wild');
  const broken = { ...m, pos: m.pos.slice() }, e = seams(m), mid = Array.from({ length: m.pos.length / 3 }, (_, i) => i).find((i) => corner(m, i)[0] === 1 && corner(m, i)[2] > .1 && corner(m, i)[2] < 1.9 && !Number.isInteger(corner(m, i)[2])); broken.pos[mid * 3 + 1] += 1e-4; assert.ok(seams(broken).open.length > e.open.length, 'this test would not notice a crack');
});

test('11: a closed ball of eight patches with pointed poles is watertight and has its volume', async () => {
  const C = await curve(), k = .5522847498, arc = [[1, 0], [1, k], [k, 1], [0, 1]], ctrls = [];
  for (let q = 0; q < 4; q++) for (const up of [1, -1]) { const c = []; for (const [r, y] of arc) for (const [x, z] of up > 0 ? [...arc].reverse() : arc) { let v = [r * x, r * z]; for (let i = 0; i < q; i++) v = [-v[1], v[0]]; c.push([v[0], y * up, v[1]]); } ctrls.push(c); }
  for (const eye of [null, [1.05, 0, 0], [0, 1.05, 0], [3, 2, 1]]) {
    const m = C.tessellate(ctrls.map((c) => C.patch(c)), { eye, tolerance: .001, budget: 100000 }); sound(m, 'ball'); const s = seams(m); assert.equal(s.open.length + s.many.length + s.turned.length, 0, `eye ${eye}: ${s.open.length} open, ${s.many.length} crowded, ${s.turned.length} turned edges`);
    const volume = faces(m).reduce((v, [a, b, c]) => v + dot(a, cross(b, c)) / 6, 0); // Without an eye: 1 mm over 12.57 square metres is .0126, and this ball of cubic arcs is itself .003 larger
    assert.ok(Math.abs(volume - 4 * Math.PI / 3) < (eye ? .05 : .0165), `volume ${volume}, expected ${4 * Math.PI / 3}`);
    for (let i = 0; i < m.pos.length / 3; i++) { const l = len(corner(m, i)); assert.ok(l > 1 - 1e-6 && l < 1.0006, `corner ${i} is ${l} from the middle`); }
    for (let i = 0; i < m.pos.length / 3; i++) assert.ok(dot(corner(m, i), [m.nor[i * 3], m.nor[i * 3 + 1], m.nor[i * 3 + 2]]) > .99, `the normal at ${corner(m, i)} does not point outwards`);
  }
});

test('11: bad input is refused with a reason, good input stays as it was', async () => {
  const C = await curve(), s = hills(2, 3), p = s.ctrls.map((c) => C.patch(c)), was = JSON.stringify(p), a = C.tessellate(p, { eye: [1, 1, 1], tolerance: .01, budget: 5000 }), b = C.tessellate(p, { eye: [1, 1, 1], tolerance: .01, budget: 5000 });
  assert.equal(JSON.stringify(p), was, 'the patches were changed'); assert.deepEqual(a, b, 'the same call gave another mesh');
  const c = s.ctrls[0], swap = (v) => c.map((x, i) => i === 5 ? v : x);
  for (const [what, v] of [['15 points', c.slice(1)], ['17 points', [...c, [0, 0, 0]]], ['NaN', swap([0, NaN, 0])], ['infinity', swap([0, Infinity, 0])], ['two numbers', swap([0, 0])], ['text', swap(['0', 0, 0])], ['nothing', undefined]]) assert.throws(() => C.patch(v), /point|number/i, `a patch with ${what} was accepted`);
  for (const tolerance of [0, -1, NaN]) assert.throws(() => C.tessellate(p, { tolerance }), /tolerance/i, `tolerance ${tolerance} was accepted`);
  // Refused, or drawn as well as without an eye. Coarse without a word is wrong.
  const hurt = []; for (const eye of [[NaN, 1, 1], [1, Infinity, 1], [1, 1], ['a', 1, 1]]) { let m; try { m = C.tessellate(p, { eye, tolerance: .01, budget: 5000 }); } catch { continue; } const e = error(m, s.at); if (!(e <= .02)) hurt.push(`eye [${eye}] silently gives ${count(m)} triangles, ${mm(e)} off, with a tolerance of 10 mm`); } assert.deepEqual(hurt, []);
});

test('11: a patch in a scene document keeps its budget, and a change of it can be undone', async () => {
  const M = await engine('model', 'apply', 'emptyScene', 'buildMeshes', 'save', 'load'), s = hills(2, 8, .6), made = M.apply(M.emptyScene('Hills'), [{ op: 'add', type: 'object', id: 'o1', value: { name: 'Hills', kind: 'patch', source: { patches: s.ctrls, tolerance: 1e-5, budget: 60 } } }]).scene;
  const tris = (x) => { const b = M.buildMeshes(x, 0); assert.deepEqual(b.errors, []); return count(b.items[0].mesh); }, few = tris(made); assert.ok(few <= 60 && few > 8, `${few} triangles for a budget of 60`);
  const { mesh } = M.buildMeshes(made, 0).items[0]; noCracks(mesh, 2, 'the patch in the scene'); for (let i = 0; i < mesh.pos.length / 3; i++) { const [x, y, z] = corner(mesh, i); assert.ok(Math.abs(y - s.at(x, z)) < 2e-6, `corner ${i} in the scene is off the surface`); }
  const more = M.apply(made, [{ op: 'set', id: 'o1', path: 'source.budget', value: 4000 }]), n = tris(more.scene); assert.ok(n <= 4000 && n > few * 10, `${n} triangles for a budget of 4000`); assert.equal(tris(M.apply(more.scene, more.inverse).scene), few); assert.equal(tris(M.load(M.save(more.scene))), n);
  for (const v of [0, -1, 1e9, 'many', NaN]) assert.throws(() => M.apply(made, [{ op: 'set', id: 'o1', path: 'source.budget', value: v }]), `budget ${v} was accepted`);
});

// ---- Real pixels in headless Chrome
const html = (script) => `<!doctype html><html lang=en><meta charset=utf-8><title>11</title><link rel=stylesheet href=/scene/scene.css><style>html,body{margin:0;height:100%}#root{height:100vh}</style><body><canvas id=c width=600 height=600></canvas><script type=module>${script}</script></body></html>`;
const PIXELS = html(`import { createRenderer } from '/scene/gl.mjs';
const canvas = document.getElementById('c'), R = createRenderer(canvas, {}); if (!R) throw new Error('createRenderer gave nothing: no WebGL2');
const mesh = (m) => ({ pos: Float32Array.from(m.pos), nor: Float32Array.from(m.nor), uv: Float32Array.from(m.uv), idx: Uint32Array.from(m.idx), groups: [{ start: 0, count: m.idx.length, mat: 'm' }] });
/** Draws and gives which dots are covered, as text of 0 and 1. A transparent background is seen through every crack. */
globalThis.cover = (m, camera) => { R.resize(600, 600, 1); R.setScene([{ id: 'a', mesh: mesh(m), mat: 'm', matrix: [1,0,0,0, 0,1,0,0, 0,0,1,0, 0,0,0,1] }], { m: { color: [.8, .8, .8], rough: 1, double: true } }); if (!R.render(camera, { mode: 'solid', aa: 'off' })) throw new Error('nothing was drawn'); const p = R.capture({ w: 600, h: 600, transparent: true }); let s = ''; for (let i = 3; i < p.data.length; i += 4) s += p.data[i] > 127 ? 1 : 0; return s; };
globalThis.ready = true;`);
const SPACE = html(`import { openScene } from '/scene/ui.mjs'; import { apply, emptyScene } from '/scene/model.mjs';
globalThis.most = 0; const G = WebGL2RenderingContext.prototype, el = G.drawElements, ar = G.drawArrays; // what the chip is really asked to draw
G.drawElements = function (k, n, ...a) { if (k === 4) most = Math.max(most, n / 3); return el.call(this, k, n, ...a); }; G.drawArrays = function (k, f, n) { if (k === 4) most = Math.max(most, n / 3); return ar.call(this, k, f, n); };
const ei = G.drawElementsInstanced; G.drawElementsInstanced = function (k, n, t, o, c) { if (k === 4) most = Math.max(most, n / 3 * c); return ei.call(this, k, n, t, o, c); };
globalThis.start = (patches) => { document.getElementById('c').remove(); const root = document.body.appendChild(document.createElement('div')); root.id = 'root';
  const scene = apply(emptyScene('Hills'), [{ op: 'add', type: 'object', id: 'o1', value: { name: 'Hills', kind: 'patch', source: { patches, tolerance: .0005, budget: 60000 } } }, { op: 'add', type: 'light', id: 'l1', value: { name: 'Sun', type: 'sun', dir: [.5, -.75, -.4], color: [1, 1, 1], intensity: 1 } }, { op: 'set', id: 'camera', path: 'eye', value: [1, 2.2, 3] }, { op: 'set', id: 'camera', path: 'target', value: [1, 0, 1] }]).scene;
  globalThis.ui = openScene(root, { scene, save: async () => ({ revision: 1 }) }); };
globalThis.ready = true;`);
let browser;
async function chrome() {
  const server = createServer(async (q, a) => { const p = new URL(q.url, 'http://x').pathname, send = (t, b) => { a.writeHead(200, { 'content-type': t, 'cache-control': 'no-store' }); a.end(b); }; if (p === '/pixels') return send('text/html', PIXELS); if (p === '/space') return send('text/html', SPACE); if (!/^\/scene\/[\w-]+\.(mjs|css)$/.test(p)) { a.writeHead(404); return a.end(); } try { send(p.endsWith('css') ? 'text/css' : 'text/javascript', await readFile(join(root, p))); } catch { a.writeHead(404); a.end(); } });
  await new Promise((f) => server.listen(0, '127.0.0.1', f)); const base = `http://127.0.0.1:${server.address().port}`;
  const home = await mkdtemp(join(tmpdir(), 'denbox-accept11-'));
  const child = spawn(process.env.CHROME || '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', ['--headless=new', '--use-mock-keychain', '--password-store=basic', `--user-data-dir=${home}`, '--remote-debugging-port=0', '--no-first-run', '--no-default-browser-check', '--disable-background-networking', '--disable-component-update', '--disable-sync', '--disable-extensions', '--mute-audio', '--window-size=1280,800', 'about:blank'], { stdio: ['ignore', 'ignore', 'pipe'] });
  const stop = async () => { if (child.exitCode === null && child.signalCode === null) { const gone = new Promise((f) => child.once('exit', f)); child.kill('SIGTERM'); const late = setTimeout(() => child.kill('SIGKILL'), 5000); await gone; clearTimeout(late); } server.closeAllConnections(); server.close(); await rm(home, { recursive: true, force: true, maxRetries: 5, retryDelay: 200 }).catch(() => {}); };
  try {
    const address = await new Promise((ok, no) => { let t = ''; const late = setTimeout(() => no(new Error('Chrome did not answer: ' + t)), 30000); child.stderr.on('data', (d) => { t += d; const m = /ws:\/\/\S+/.exec(t); if (m) { clearTimeout(late); ok(m[0]); } }); child.once('exit', () => { clearTimeout(late); no(new Error('Chrome ended: ' + t)); }); });
    const sock = new WebSocket(address); await new Promise((f, g) => { sock.onopen = f; sock.onerror = g; }); let id = 0; const wait = new Map(), said = [];
    sock.onmessage = (e) => { const m = JSON.parse(e.data); if (m.id) { wait.get(m.id)(m); wait.delete(m.id); } else if (m.method === 'Runtime.exceptionThrown') said.push(m.params.exceptionDetails.exception?.description || m.params.exceptionDetails.text); };
    const send = (method, params = {}, sessionId) => new Promise((f, g) => { wait.set(++id, (m) => m.error ? g(new Error(method + ': ' + m.error.message)) : f(m.result)); sock.send(JSON.stringify({ id, method, params, sessionId })); });
    const open = async (path) => {
      const { targetId } = await send('Target.createTarget', { url: 'about:blank' }), { sessionId } = await send('Target.attachToTarget', { targetId, flatten: true }), cmd = (m, p) => send(m, p, sessionId);
      const js = async (code) => { const r = await cmd('Runtime.evaluate', { expression: code, awaitPromise: true, returnByValue: true }); if (r.exceptionDetails) throw new Error((r.exceptionDetails.exception?.description || r.exceptionDetails.text) + said.join('\n')); return r.result.value; };
      await cmd('Runtime.enable'); await cmd('Emulation.setDeviceMetricsOverride', { width: 1280, height: 800, deviceScaleFactor: 1, mobile: false }); await cmd('Page.navigate', { url: base + path }); const end = Date.now() + 30000; while (!await js('globalThis.ready === true').catch(() => false)) { if (Date.now() > end) throw new Error(`The page ${path} did not start: ${said.join('\n') || 'no reason given'}`); await new Promise((f) => setTimeout(f, 50)); }
      return { js, cmd, said };
    };
    return { open, stop: async () => { sock.close(); await stop(); } };
  } catch (e) { await stop(); throw e; }
}
const page = async (path) => (await (browser ||= chrome())).open(path); after(async () => { const b = await browser?.catch(() => null); if (b) await b.stop(); });
const plain = (m) => JSON.stringify({ pos: [...m.pos], nor: [...m.nor], uv: [...m.uv], idx: [...m.idx] }), ones = (s) => s.split('1').length - 1;

test('11 pixels: no dot of the background shines through between patches', { timeout: 120000 }, async () => {
  const C = await curve(), P = await page('/pixels');
  for (const [k, eye] of [[1, [2, 4, 2]], [2, [1.2, 2.2, 1.7]], [3, [2.8, 2, 2.6]]]) {
    // The eye decides the detail; the camera looks straight down and the surface fills the whole picture
    const s = hills(4, 40 + k, .8), m = C.tessellate(s.ctrls.map((c) => C.patch(c)), { eye, tolerance: .02, budget: 20000 }), camera = JSON.stringify({ eye: [eye[0], 3, eye[2]], target: [eye[0], 0, eye[2] - .001], up: [0, 0, -1], fov: 20 }), dots = await P.js(`cover(${plain(m)}, ${camera})`); assert.equal(360000 - ones(dots), 0, 'dots of the background inside the surface');
    if (k > 1) continue; // The counter-proof: one patch pulled away at its rim must be seen
    const torn = { ...m, pos: m.pos.slice() }; for (const i of new Set(faces(m).flatMap((f, t) => f[0][0] + f[1][0] + f[2][0] > 6 ? [...m.idx.slice(t * 3, t * 3 + 3)] : []))) torn.pos[i * 3] += .02;
    const holes = 360000 - ones(await P.js(`cover(${plain(torn)}, ${camera})`)); assert.ok(holes > 100, `a gap of 20 mm shows only ${holes} dots, so this test proves nothing`);
  }
});

test('11 pixels: the outline near the camera is as smooth as the true surface', { timeout: 120000 }, async () => {
  const C = await curve(), P = await page('/pixels'), s = waves(4), N = 384, d = { pos: [], nor: [], uv: [], idx: [] }; // the true surface as a very fine grid
  for (let i = 0; i <= N; i++) for (let j = 0; j <= N; j++) { const x = j / N * 4, z = i / N * 4; d.pos.push(x, s.at(x, z), z); d.nor.push(0, 1, 0); d.uv.push(0, 0); if (i < N && j < N) { const a = i * (N + 1) + j, b = a + N + 1; d.idx.push(a, b, a + 1, a + 1, b, b + 1); } }
  const eye = [2, .55, 4.4], camera = JSON.stringify({ eye, target: [2, .1, 2], up: [0, 1, 0], fov: 45 }), look = async (m) => P.js(`cover(${plain(m)}, ${camera})`), truth = await look(d), off = (a) => { let n = 0; for (let i = 0; i < a.length; i++) n += a[i] !== truth[i]; return n; };
  const p = s.ctrls.map((c) => C.patch(c)), fine = C.tessellate(p, { eye, tolerance: .0005, budget: 20000 }), rough = C.tessellate(p, { eye, tolerance: .0005, budget: 40 }), a = off(await look(fine)), b = off(await look(rough));
  assert.ok(ones(truth) > 50000, 'the surface is not in the picture'); assert.ok(a <= 300, `${a} dots differ from the true surface with ${count(fine)} triangles`); assert.ok(b > a * 3 && b > 300, `a budget of 40 differs in ${b} dots, 20000 in ${a}: the picture does not show the detail`);
});

const quiet = (P) => P.js('new Promise(f=>setTimeout(f,1200))');
async function workspace() { const P = await page('/space'), s = hills(2, 21, .8); await P.js(`start(${JSON.stringify(s.ctrls)})`); await quiet(P); const n = await P.js('most'); assert.ok(n > 8, `the workspace drew at most ${n} triangles in one go; ${P.said.join('\n')}`); return P; }

test('11 workspace: a person can set the triangle budget and the picture keeps to it', { timeout: 120000 }, async () => {
  const P = await workspace(), was = await P.js('most'); await P.js(`ui.select('object','o1')`); await quiet(P);
  const found = await P.js(`(()=>{const i=[...document.querySelectorAll('#root input')].find((x)=>/triangle/i.test((x.getAttribute('aria-label')||'')+(x.closest('label')?.textContent||''))); if(!i) return false; i.scrollIntoView({block:'center'}); i.focus(); i.select(); return document.activeElement===i;})()`); assert.ok(found, 'no field for the triangle budget when a curved surface is selected');
  await P.cmd('Input.insertText', { text: '100' }); for (const type of ['keyDown', 'keyUp']) await P.cmd('Input.dispatchKeyEvent', { type, key: 'Enter', code: 'Enter', windowsVirtualKeyCode: 13, text: type === 'keyDown' ? '\r' : undefined }); await P.js('document.activeElement.blur()'); await quiet(P);
  const kept = await P.js(`ui.getScene().objects.o1.source.budget`); assert.equal(kept, 100, 'the budget was not taken'); await P.js('most=0'); await P.cmd('Input.dispatchMouseEvent', { type: 'mouseWheel', x: 600, y: 400, deltaX: 0, deltaY: 40 }); await quiet(P);
  const now = await P.js('most'); assert.ok(now > 8 && now <= 100, `drew ${now} triangles with a budget of 100 (before: ${was})`); assert.deepEqual(P.said, []);
});

test('11 workspace: moving the camera closer adds detail to a curved surface', { timeout: 120000 }, async () => {
  const P = await workspace(), roll = async (dy, times) => { for (let i = 0; i < times; i++) await P.cmd('Input.dispatchMouseEvent', { type: 'mouseWheel', x: 600, y: 400, deltaX: 0, deltaY: dy }); await quiet(P); await P.js('most=0'); await P.cmd('Input.dispatchMouseEvent', { type: 'mouseWheel', x: 600, y: 400, deltaX: 0, deltaY: dy / 10 }); await quiet(P); const { data } = await P.cmd('Page.captureScreenshot', { format: 'png' }); return { n: await P.js('most'), data, away: await P.js(`(()=>{const c=ui.view.camera();return Math.hypot(...c.eye.map((v,i)=>v-c.target[i]))})()`) }; };
  const far = await roll(100, 12), close = await roll(-100, 20); if (process.env.SHOTS) for (const [n, x] of Object.entries({ far, close })) await writeFile(join(process.env.SHOTS, `11-${n}.png`), Buffer.from(x.data, 'base64')); assert.notEqual(far.data, close.data, 'the picture did not change'); assert.ok(far.away > close.away * 3, `the wheel moved the camera only from ${far.away} m to ${close.away} m`); assert.ok(far.n > 0 && close.n > 0, 'nothing was drawn');
  assert.ok(close.n <= 60000, `${close.n} triangles with a budget of 60000`); assert.ok(close.n > far.n * 1.5, `the workspace draws ${far.n} triangles from ${far.away.toFixed(2)} m and ${close.n} from ${close.away.toFixed(2)} m: the detail does not depend on the camera`);
});

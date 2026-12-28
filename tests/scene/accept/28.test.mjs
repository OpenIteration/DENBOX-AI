// Checking a mesh: how its faces hang together, open edges, holes, faces without area and edges shared by more than two faces.
// A box is closed, and with one side taken off it has four open edges. A repair is shown before it is made.
// Run: node --test tests/scene/accept/28.test.mjs
// Expected numbers come from counting by hand. Shapes, edge counts and volumes are made and measured here, not by the engine.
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

const mesh = () => engine('mesh.mjs', 'topology', 'repair', 'validate'), model = () => engine('model.mjs', 'apply', 'buildMeshes', 'emptyScene', 'load', 'save');
const near = (a, b, e, what) => assert.ok(Number.isFinite(a) && Math.abs(a - b) <= e, `${what}: ${a}, expected ${b} within ${e}`);

// ---- Shapes made here
const sub = (a, b) => a.map((x, i) => x - b[i]), dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2], cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]], size = (a) => Math.hypot(...a), unit = (a) => { const l = size(a) || 1; return a.map((x) => x / l); };
/** Planar convex polygons, counter-clockwise from outside. Each has its own corners, as every cube with sharp edges does, or shares them. */
function meshOf(faces, shared = false) {
  const pos = [], nor = [], uv = [], idx = [], known = new Map();
  for (const f of faces) { const n = unit(cross(sub(f[1], f[0]), sub(f[2], f[0]))), k = f.map((p, i) => { const key = p.join(); if (shared && known.has(key)) return known.get(key); const at = pos.length / 3; known.set(key, at); pos.push(...p); nor.push(...n); uv.push(i & 1, i >> 1 & 1); return at; }); for (let i = 1; i < f.length - 1; i++) idx.push(k[0], k[i], k[i + 1]); }
  return { pos: Float32Array.from(pos), nor: Float32Array.from(nor), uv: Float32Array.from(uv), idx: Uint32Array.from(idx), groups: idx.length ? [{ start: 0, count: idx.length, mat: 0 }] : [] };
}
const SIDES = ['left', 'right', 'bottom', 'top', 'back', 'front'], quads = (at = [0, 0, 0], r = 1, turn = (p) => p) => { const c = (i) => turn([1, 2, 4].map((b, k) => at[k] + (i & b ? r : -r))); return [[0, 4, 6, 2], [1, 3, 7, 5], [0, 1, 5, 4], [2, 6, 7, 3], [0, 2, 3, 1], [4, 5, 7, 6]].map((f) => f.map(c)); };
const without = (...names) => quads().filter((_, i) => !names.includes(SIDES[i])), tris = (faces) => faces.flatMap((f) => f.slice(1, -1).map((p, i) => [f[0], p, f[i + 2]]));
const frozen = (m) => JSON.stringify([[...m.pos], [...m.nor], [...m.uv], [...m.idx], m.groups]);

// ---- Measured here
const corners = (m) => { const out = []; for (let i = 0; i < m.idx.length; i += 3) out.push([0, 1, 2].map((k) => [...m.pos.subarray(m.idx[i + k] * 3, m.idx[i + k] * 3 + 3)])); return out; };
const volumeOf = (m) => corners(m).reduce((s, [a, b, c]) => s + dot(a, cross(b, c)) / 6, 0);
const name = (p) => p.map((x) => +Math.fround(x).toFixed(5) + 0).join(' '), edge = (a, b) => [name(a), name(b)].sort().join(' | '), rim = (f) => f.map((p, i) => edge(p, f[(i + 1) % f.length])).sort();
const listed = (m, l) => l.map(([a, b]) => edge(...[a, b].map((i) => [...m.pos.subarray(i * 3, i * 3 + 3)]))).sort();
function count(m) { // by position: edges with one face, with more than two, used unevenly, and faces without area
  const e = new Map(); let bad = 0; for (const t of corners(m)) { if (size(cross(sub(t[1], t[0]), sub(t[2], t[0]))) < 1e-9) { bad++; continue; } t.forEach((p, i) => { const q = t[(i + 1) % 3], k = edge(p, q), r = e.get(k) || [0, 0]; r[name(p) < name(q) ? 0 : 1]++; e.set(k, r); }); }
  const l = [...e.values()]; return { open: l.filter(([a, b]) => a + b === 1).length, many: l.filter(([a, b]) => a + b > 2).length, uneven: l.filter(([a, b]) => a !== b).length, flat: bad };
}
const SOUND = { open: 0, many: 0, uneven: 0, flat: 0 };
/** The parts of the answer that are compared. */
function look(G, m, what) {
  const t = G.topology(m); for (const k of ['boundary', 'loops', 'degenerate', 'nonManifold']) assert.ok(Array.isArray(t[k]), `${what}: topology() has no list "${k}"`); assert.equal(typeof t.components, 'number', what + ': components'); assert.equal(typeof t.closed, 'boolean', what + ': closed');
  // Whatever is called a hole goes round along open edges, and uses each of them once
  const open = listed(m, t.boundary), round = t.loops.flatMap((l) => { assert.ok(l.length > 2, what + ': a hole with fewer than three corners'); return listed(m, l.map((a, i) => [a, l[(i + 1) % l.length]])); }); assert.equal(new Set(round).size, round.length, what + ': an edge belongs to two holes'); for (const e of round) assert.ok(open.includes(e), `${what}: a hole runs along ${e}, which is not an open edge`);
  return t;
}
const is = (t, want, what) => assert.deepEqual({ boundary: t.boundary.length, loops: t.loops.length, degenerate: t.degenerate.length, nonManifold: t.nonManifold.length, components: t.components, closed: t.closed }, { boundary: 0, loops: 0, degenerate: 0, nonManifold: 0, components: 1, closed: true, ...want }, what);

test('28 a whole box has no open edge: any size, place and turn, own or shared corners', async () => {
  const G = await mesh(), a = .7, b = .4, turn = ([x, y, z]) => { const u = x * Math.cos(a) - y * Math.sin(a), v = x * Math.sin(a) + y * Math.cos(a); return [u, v * Math.cos(b) - z * Math.sin(b), v * Math.sin(b) + z * Math.cos(b)]; };
  for (const shared of [false, true]) for (const [what, q] of Object.entries({ 'side 2': quads(), 'one millimetre': quads([0, 0, 0], .0005), 'a kilometre': quads([0, 0, 0], 500), 'far from the middle': quads([100, 50, -30]), turned: quads([0, 0, 0], 1, turn) })) is(look(G, meshOf(q, shared), what), {}, `cube, ${what}, ${shared ? 'shared' : 'own'} corners`);
});
test('28 with one side taken off exactly its four edges are open, whichever quad it is', async () => {
  const G = await mesh(); for (const shared of [false, true]) SIDES.forEach((side, i) => {
    const m = meshOf(without(side), shared), t = look(G, m, side); is(t, { boundary: 4, loops: 1, closed: false }, side + ' removed'); assert.deepEqual(listed(m, t.boundary), rim(quads()[i]), side + ': these are not the four edges of the quad'); assert.equal(t.loops[0].length, 4, 'corners of the hole');
  });
});
test('28 holes: neighbours make one of six edges, opposite sides two of four, one triangle three; a pipe has two rings', async () => {
  const G = await mesh(); const both = meshOf(without('front', 'right')), six = look(G, both, 'two sides beside each other'), shared = rim(quads()[5]).filter((e) => rim(quads()[1]).includes(e)); assert.equal(shared.length, 1); assert.deepEqual(listed(both, six.boundary), [...rim(quads()[5]), ...rim(quads()[1])].filter((e) => !shared.includes(e)).sort(), 'the six edges'); is(six, { boundary: 6, loops: 1, closed: false }, 'two sides beside each other'); is(look(G, meshOf(without('front', 'back')), ''), { boundary: 8, loops: 2, closed: false }, 'two opposite sides');
  const m = meshOf(tris(quads()).slice(1)), t = look(G, m, ''); is(t, { boundary: 3, loops: 1, closed: false }, 'one triangle'); assert.deepEqual(listed(m, t.boundary), rim(tris(quads())[0]));
  const p = (i, z) => [Math.cos(Math.PI * 2 * (i % 12) / 12), Math.sin(Math.PI * 2 * (i % 12) / 12), z], pipe = look(G, meshOf(Array.from({ length: 12 }, (_, i) => [p(i, 0), p(i + 1, 0), p(i + 1, 1), p(i, 1)])), ''); is(pipe, { boundary: 24, loops: 2, closed: false }, 'pipe'); assert.deepEqual(pipe.loops.map((l) => l.length), [12, 12]);
  is(look(G, meshOf([quads()[5]]), ''), { boundary: 4, loops: 1, closed: false }, 'a single quad');
  // Two missing triangles on opposite sides of a corner of a grid: the holes touch in one point, and all their edges still belong to a hole
  const g = []; for (let x = 0; x < 4; x++) for (let y = 0; y < 4; y++) if (!(x === 1 && y === 1 || x === 2 && y === 2)) g.push([[x, y, 0], [x + 1, y, 0], [x + 1, y + 1, 0], [x, y + 1, 0]]); const h = look(G, meshOf(g), ''); assert.equal(h.boundary.length, 16 + 8, 'grid with two holes that touch'); assert.equal(h.loops.reduce((s, l) => s + l.length, 0), 24, 'an edge of a hole was left out');
});
test('28 degenerate faces are named: a corner used twice, two corners in one place, three in a line', async () => {
  const G = await mesh(), base = meshOf(quads()), n = base.pos.length / 3, add = (pts, idx) => ({ pos: Float32Array.from([...base.pos, ...pts.flat()]), nor: Float32Array.from([...base.nor, ...pts.flatMap(() => [0, 0, 1])]), uv: Float32Array.from([...base.uv, ...pts.flatMap(() => [0, 0])]), idx: Uint32Array.from([...base.idx, ...idx]), groups: [{ start: 0, count: 36 + idx.length, mat: 0 }] });
  for (const [what, m] of Object.entries({ 'a corner used twice': add([], [0, 1, 1]), 'two corners in one place': add([[3, 0, 0], [3, 0, 0], [4, 0, 0]], [n, n + 1, n + 2]), 'three in a line': add([[3, 0, 0], [4, 0, 0], [5, 0, 0]], [n, n + 1, n + 2]) })) { const t = look(G, m, what); assert.deepEqual(t.degenerate, [12], what + ': the number of the face'); assert.equal(t.closed, false, what); }
  const thin = look(G, meshOf([[[0, 0, 0], [1, 0, 0], [0, .001, 0]]]), 'thin'); assert.equal(thin.degenerate.length, 0, 'a thin face with an area is not degenerate');
});
test('28 edges with more than two faces: a fin, two cubes that share an edge, a face that is there twice', async () => {
  const G = await mesh(), fin = meshOf([...quads(), [[1, -1, 1], [2, 0, 2], [1, 1, 1]]]), t = look(G, fin, 'fin'); assert.deepEqual(listed(fin, t.nonManifold), [edge([1, -1, 1], [1, 1, 1])], 'fin'); assert.deepEqual(listed(fin, t.boundary), [edge([1, -1, 1], [2, 0, 2]), edge([1, 1, 1], [2, 0, 2])].sort(), 'the free edges of the fin'); assert.equal(t.components, 1, 'the fin hangs on the cube'); assert.equal(t.closed, false, 'fin');
  const two = meshOf([...quads(), ...quads([2, 2, 0])]), e = look(G, two, 'two cubes'); assert.deepEqual(listed(two, e.nonManifold), [edge([1, 1, -1], [1, 1, 1])], 'two cubes'); assert.equal(e.boundary.length, 0); assert.equal(e.closed, false, 'two cubes that share an edge');
  const twice = meshOf([...tris(quads()), tris(quads())[0]]), d = look(G, twice, 'twice'); assert.deepEqual(listed(twice, d.nonManifold), rim(tris(quads())[0]), 'a face twice');
});
test('28 connectivity: separate parts are counted, a hollow is a part, a Moebius strip has one rim', async () => {
  const G = await mesh(); is(look(G, meshOf([...quads(), ...quads([5, 0, 0]), ...quads([0, 9, 0])]), ''), { components: 3 }, 'three cubes'); is(look(G, meshOf([...quads(), ...quads([0, 0, 0], .5).map((f) => [...f].reverse())]), ''), { components: 2 }, 'a hollow cube'); is(look(G, meshOf([...without('front'), ...quads([5, 0, 0])]), ''), { components: 2, boundary: 4, loops: 1, closed: false }, 'an open and a closed cube');
  const n = 16, p = (i, s) => { const k = i % n, q = i >= n ? -s : s, u = Math.PI * 2 * k / n, r = 2 + q * .4 * Math.cos(u / 2); return [r * Math.cos(u), r * Math.sin(u), q * .4 * Math.sin(u / 2)]; }, strip = look(G, meshOf(Array.from({ length: n }, (_, i) => tris([[p(i, -1), p(i + 1, -1), p(i + 1, 1), p(i, 1)]])).flat()), ''); assert.deepEqual([strip.boundary.length, strip.components, strip.nonManifold.length, strip.closed], [2 * n, 1, 0, false], 'Moebius strip'); assert.deepEqual(strip.loops.map((l) => l.length), [2 * n], 'a Moebius strip has one rim that goes round twice');
});
test('28 a hole stays a hole when a face beside it is turned round', async () => {
  // Which way a face looks changes neither the open edges nor the hole they go round
  const G = await mesh(), T = tris(without('front')), wrong = []; T.forEach((_, k) => { const m = meshOf(T.map((t, i) => i === k ? [...t].reverse() : t)), t = look(G, m, 'turned ' + k); assert.deepEqual(listed(m, t.boundary), rim(quads()[5]), 'open edges with face ' + k + ' turned'); assert.equal(t.closed, false); if (t.loops.length !== 1 || t.loops[0].length !== 4) wrong.push(`face ${k}: ${t.loops.length} holes`); });
  assert.deepEqual(wrong, [], 'a cube without its front has one hole of four edges, whichever of its ten faces is turned round');
});
test('28 a crack is not glued shut, and a corner in the middle of an edge leaves three open edges', async () => {
  const G = await mesh(), crack = look(G, meshOf(quads().map((f, i) => i === 5 ? f.map(([x, y, z]) => [x, y, z + .01]) : f)), 'crack'); is(crack, { boundary: 8, loops: 2, components: 2, closed: false }, 'a side one two-hundredth of the cube away');
  const f = quads()[5], mid = f[0].map((v, k) => (v + f[1][k]) / 2), m = meshOf([...without('front'), [f[0], mid, f[2], f[3]], [mid, f[1], f[2]]]), t = look(G, m, 'corner in an edge'); assert.deepEqual(listed(m, t.boundary), [edge(f[0], f[1]), edge(f[0], mid), edge(mid, f[1])].sort()); assert.equal(t.closed, false);
});
test('28 an empty mesh and a large one are answered, and looking changes nothing', async () => {
  const G = await mesh(), none = look(G, meshOf([]), 'empty'); is(none, { components: 0, closed: false }, 'empty');
  const N = 300, g = { pos: new Float32Array((N + 1) ** 2 * 3), nor: new Float32Array((N + 1) ** 2 * 3).map((_, i) => +(i % 3 === 2)), uv: new Float32Array((N + 1) ** 2 * 2), idx: new Uint32Array(N * N * 6), groups: [{ start: 0, count: N * N * 6, mat: 0 }] }; for (let y = 0; y <= N; y++) for (let x = 0; x <= N; x++) g.pos.set([x, y, 0], (y * (N + 1) + x) * 3); for (let y = 0, k = 0; y < N; y++) for (let x = 0; x < N; x++, k += 6) { const a = y * (N + 1) + x; g.idx.set([a, a + 1, a + N + 2, a, a + N + 2, a + N + 1], k); }
  is(look(G, g, 'large'), { boundary: 4 * N, loops: 1, closed: false }, `a sheet of ${2 * N * N} triangles`);
  const m = meshOf(without('top')), was = frozen(m); G.topology(m); assert.equal(frozen(m), was);
});
test('28 a repair is a copy to look at, says what it did, and closes the missing quad', async () => {
  const G = await mesh(); for (const side of SIDES) { const m = meshOf(without(side)), was = frozen(m), r = G.repair(m); assert.equal(frozen(m), was, 'the mesh itself was changed before anyone agreed'); assert.ok(r.mesh !== m && r.mesh.idx.buffer !== m.idx.buffer, 'not a copy'); assert.ok(Array.isArray(r.changes) && r.changes.length, side + ': closed a hole without saying so'); assert.deepEqual(count(r.mesh), SOUND, side); near(volumeOf(r.mesh), 8, 1e-6, side + ' closed again, volume'); assert.equal(G.validate(r.mesh).ok, true); is(look(G, r.mesh, side), {}, side + ' repaired'); }
  const sound = meshOf(quads()), s = G.repair(sound); assert.deepEqual(s.changes, [], 'a sound cube needs nothing'); assert.equal(frozen(s.mesh), frozen(sound));
});
test('28 a repair takes out faces without area and double faces, turns wrong ones, and never makes a mesh worse', async () => {
  const G = await mesh(), T = tris(quads()), cases = { 'a face twice': [...T, T[4]], 'a face turned round': T.map((t, i) => i === 3 ? [...t].reverse() : t), 'a face without area': [...T, [[-1, -1, -1], [1, -1, -1], [1, -1, -1]]], 'inside out': T.map((t) => [...t].reverse()) };
  for (const [what, f] of Object.entries(cases)) { const r = G.repair(meshOf(f)); assert.ok(r.changes.length, what + ': nothing was said'); assert.deepEqual(count(r.mesh), SOUND, what); near(volumeOf(r.mesh), 8, 1e-6, what + ', volume'); }
  const more = { fin: [...quads(), [[1, -1, 1], [2, 0, 2], [1, 1, 1]]], 'two neighbours missing': without('front', 'right'), 'two opposite missing': without('front', 'back'), sheet: [quads()[5]], 'cubes at an edge': [...quads(), ...quads([2, 2, 0])], hollow: [...quads(), ...quads([0, 0, 0], .5).map((f) => [...f].reverse())] };
  for (const [what, f] of Object.entries(more)) { const m = meshOf(f), a = count(m), r = G.repair(m), b = count(r.mesh); for (const k in a) assert.ok(b[k] <= a[k], `${what}: ${k} went from ${a[k]} to ${b[k]}`); if (!r.changes.length) assert.deepEqual(corners(r.mesh), corners(m), what + ' was changed without a word'); const again = G.repair(r.mesh); assert.deepEqual(count(again.mesh), b, what + ': a second repair changes it again'); }
  near(volumeOf(G.repair(meshOf(more.hollow)).mesh), 7, 1e-6, 'a hollow stays a hollow');
});
test('28 a repair keeps the shape it was given, and its report has the right numbers', async () => {
  const G = await mesh(), T = tris(quads()), said = (r) => r.changes.map((c) => c.count), line = [[-1, -1, -1], [1, -1, -1], [1, -1, -1]], dot3 = [[1, 1, 1], [1, 1, 1], [1, 1, 1]];
  for (const [what, f, n] of [['one hole', without('top'), 1], ['a face twice', [...T, T[4]], 1], ['one face turned', T.map((t, i) => i === 3 ? [...t].reverse() : t), 1], ['two turned', T.map((t, i) => i === 3 || i === 8 ? [...t].reverse() : t), 2], ['two without area', [...T, line, dot3], 2]]) assert.deepEqual(said(G.repair(meshOf(f))), [n], what + ': the numbers in the report');
  // A box of 1.2 by 1 by 0.9, turned and moved: volume 1.08. Its lid must have the four corners of the hole, face outward, and the other faces must stay
  const a = .7, place = ([x, y, z]) => [x * .6 * Math.cos(a) - y * .5 * Math.sin(a) + 3, x * .6 * Math.sin(a) + y * .5 * Math.cos(a) - 2, z * .45 + 1], box = quads().map((f) => f.map(place)), face = (t) => { const k = t.map(name), i = k.indexOf([...k].sort()[0]); return [...k.slice(i), ...k.slice(0, i)].join(' | '); };
  SIDES.forEach((side, i) => {
    const m = meshOf(box.filter((_, k) => k !== i)), r = G.repair(m).mesh, old = corners(m).map(face), now = corners(r), lid = now.filter((t) => !old.includes(face(t))), out = unit(cross(sub(box[i][1], box[i][0]), sub(box[i][2], box[i][0])));
    assert.deepEqual(old.filter((f) => !now.map(face).includes(f)), [], side + ': faces that were sound are gone'); assert.equal(lid.length, 2, side + ': the lid of a hole with four corners is two triangles'); assert.deepEqual([...new Set(lid.flat().map(name))].sort(), box[i].map((q) => name(q)).sort(), side + ': corners of the lid');
    for (const t of lid) assert.ok(dot(unit(cross(sub(t[1], t[0]), sub(t[2], t[0]))), out) > .999, side + ': the lid does not face outward'); near(volumeOf(r), 1.08, 1e-5, side + ': volume');
    for (let k = 0; k < r.idx.length; k += 3) { const t = now[k / 3], n = unit(cross(sub(t[1], t[0]), sub(t[2], t[0]))); for (let c = 0; c < 3; c++) assert.ok(dot(n, [...r.nor.subarray(r.idx[k + c] * 3, r.idx[k + c] * 3 + 3)]) > .999, side + ': a flat side is shaded as if it leaned'); }
  });
});
test('28 a repair of a broken file is refused with a sentence', async () => {
  const G = await mesh(), nan = meshOf(quads()), far = meshOf(quads()); nan.pos[4] = NaN; far.idx[7] = 9999; for (const [what, m] of Object.entries({ 'a place that is not a number': nan, 'a corner that does not exist': far })) assert.throws(() => G.repair(m), (e) => !(e instanceof TypeError || e instanceof RangeError) && /\w+ \w+ \w+/.test(e.message), what);
});


// ---- The real workspace in a headless Chrome: real mouse, words on the screen, real pixels
const CSP = "default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self' blob: data:; connect-src 'self'";
const pages = {
  '/ui.html': ['text/html', '<!doctype html><html lang=en><meta charset=utf-8><link rel=stylesheet href=/scene/scene.css><link rel=stylesheet href=/a.css><div id=root></div><script type=module src=/ui.mjs></script>'],
  '/a.css': ['text/css', 'html,body{margin:0;height:100%}#root{height:100vh}body{--bg:#fbf8f1;--side:#f0eadd;--card:#fff;--text:#1e2126;--muted:#5b5f67;--line:#1e212617;--accent:#ffc53d;--on-accent:#1b1d21;--focus:#00798f;--ok:#1d6b45;--wait:#7a5200;--problem:#a92b26;--accent-edge:#8a5f00}'],
  '/ui.mjs': ['text/javascript', `import {openScene} from '/scene/ui.mjs'; import {load, save} from '/scene/model.mjs'; window.saved = [];
    window.start = (text) => { window.ui = openScene(document.getElementById('root'), {scene: load(text), save: async (s) => { window.saved.push(save(s)); return {revision: window.saved.length}; }, exportFile: async (f) => ({name: f.name}), importFile: async () => null, artifactTexture: async () => null, close() {}}); }; window.text = () => save(window.ui.getScene()); window.ready = true;`],
};
let server, child, home, socket, call, base, broken = null;
const wait = (ms) => new Promise((f) => setTimeout(f, ms));
before(async () => {
  try {
    server = createServer(async (q, a) => { const path = new URL(q.url, 'http://x').pathname, own = pages[path]; try { if (!own && !/^\/scene\/[\w-]+\.(mjs|css)$/.test(path)) throw 0; const [type, body] = own || [extname(path) === '.css' ? 'text/css' : 'text/javascript', await readFile(join(root, path))]; a.writeHead(200, { 'content-type': type, 'cache-control': 'no-store', 'content-security-policy': CSP }); a.end(body); } catch { a.writeHead(404); a.end(); } });
    await new Promise((f) => server.listen(0, '127.0.0.1', f)); base = `http://127.0.0.1:${server.address().port}`; home = await mkdtemp(join(tmpdir(), 'denbox-accept28-'));
    child = spawn(process.env.CHROME || '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', ['--headless=new', '--use-mock-keychain', '--password-store=basic', `--user-data-dir=${home}`, '--remote-debugging-port=0', '--no-first-run', '--no-default-browser-check', '--disable-background-networking', '--disable-component-update', '--disable-sync', '--disable-extensions', '--mute-audio', '--window-size=1280,800', 'about:blank'], { stdio: ['ignore', 'ignore', 'pipe'] });
    const ws = await new Promise((ok, no) => { let t = ''; const late = setTimeout(() => no(new Error('Chrome did not start: ' + t.slice(-300))), 30000); child.on('error', no); child.stderr.on('data', (d) => { t += d; const m = /ws:\/\/\S+/.exec(t); if (m) { clearTimeout(late); ok(m[0]); } }); });
    socket = new WebSocket(ws); await new Promise((f, g) => { socket.onopen = f; socket.onerror = () => g(new Error('no connection to Chrome')); }); let id = 0; const open = new Map(); socket.onmessage = (e) => { const m = JSON.parse(e.data); open.get(m.id)?.(m); open.delete(m.id); };
    call = (method, params = {}, sessionId) => new Promise((ok, no) => { const late = setTimeout(() => no(new Error(method + ' was not answered in 30 seconds')), 30000); open.set(++id, (m) => clearTimeout(late) || m.error ? no(new Error(method + ': ' + m.error.message)) : ok(m.result)); socket.send(JSON.stringify({ id, method, params, sessionId })); });
  } catch (e) { broken = e; }
});
after(async () => {
  socket?.close(); if (child && child.exitCode === null && child.signalCode === null) { const gone = new Promise((f) => child.once('exit', f)); child.kill('SIGTERM'); await Promise.race([gone, wait(5000)]); if (child.exitCode === null && child.signalCode === null) child.kill('SIGKILL'); }
  server?.closeAllConnections(); server?.close(); if (home?.includes('denbox-accept28-')) await rm(home, { recursive: true, force: true, maxRetries: 5, retryDelay: 200 }).catch(() => {});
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

// Blue things on a green background, seen straight from the front (+z). Things: [name, mesh, place, scale].
async function sceneOf(things) {
  const M = await engine('model.mjs', 'apply', 'emptyScene', 'makeAsset', 'packMesh'), edits = [{ op: 'add', type: 'material', id: 'm1', value: { name: 'Blue', color: [.1, .1, .9], metal: 0, rough: 1, double: false } }];
  things.forEach(([n, m, t, s = 1], i) => { const source = m === 'box' ? { shape: 'box', w: 2, h: 2, d: 2 } : { shape: 'asset', asset: 'mesh-' + i, mats: ['m1'] }; if (m !== 'box') edits.push({ op: 'add', type: 'asset', id: 'mesh-' + i, value: M.makeAsset('model/x-denbox-mesh', M.packMesh(m)) }); edits.push({ op: 'add', type: 'object', id: 'o' + (i + 1), value: { name: n, kind: 'mesh', mat: m === 'box' ? 'm1' : null, transform: { t, r: [0, 0, 0], s: [s, s, s] }, source } }); });
  return M.apply(M.emptyScene('Topology'), [...edits, { op: 'set', id: 'camera', path: 'eye', value: [0, 0, EYE] }, { op: 'set', id: 'camera', path: 'target', value: [0, 0, 0] }, ...[['bloom', 0], ['grain', 0], ['backdrop', [0, 1, 0]]].map(([path, value]) => ({ op: 'set', id: 'look', path, value }))]).scene;
}
const EYE = 9;
async function workspace(scene) {
  const M = await model(), p = await page('/ui.html', 1280, 800); await p.js(`start(${JSON.stringify(M.save(scene))})`); await p.until(`document.querySelector('#root canvas')?.getBoundingClientRect().width > 100`, 'the picture'); await wait(500);
  const press = async (x, y) => { for (const type of ['mouseMoved', 'mousePressed', 'mouseReleased']) await p.cmd('Input.dispatchMouseEvent', { type, x, y, button: type === 'mouseMoved' ? 'none' : 'left', clickCount: type === 'mouseMoved' ? 0 : 1 }); await wait(300); };
  const spot = (word) => p.js(`(()=>{const w=${JSON.stringify(word)},name=(e)=>(e.getAttribute('aria-label')||e.textContent||'').trim(),l=[...document.querySelectorAll('button,summary,[role=tab],[role=menuitem],[role=treeitem]')].filter(e=>{const b=e.getBoundingClientRect();return b.width&&b.height&&!e.disabled&&e.checkVisibility()&&!(e.closest('details:not([open])')&&!e.matches('summary'))}),e=l.find(e=>name(e)===w&&e.closest('[role=menu]'))||l.find(e=>name(e)===w)||l.find(e=>name(e).startsWith(w));if(!e)return null;e.scrollIntoView({block:'nearest'});const b=e.getBoundingClientRect();return[b.x+b.width/2,b.y+b.height/2]})()`);
  const click = async (word) => { const at = await spot(word); assert.ok(at, `there is no button "${word}" in the workspace that can be used. On the screen: ${(await words()).slice(-500)}`); await press(...at); };
  const words = () => p.js(`document.querySelector('#root').innerText`), fact = async (label) => { const t = await words(), m = new RegExp(`(?:^|\\n)${label}\\s*\\n?\\s*([\\d.,]+)`).exec(t); assert.ok(m, `the workspace does not show "${label}": ${t.slice(-600)}`); return +m[1].replaceAll(',', ''); };
  const doc = async () => JSON.parse(await p.js('text()')), frame = async () => { const r = await p.js(`(()=>{const l=[...document.querySelectorAll('#root canvas')].map(e=>e.getBoundingClientRect()).sort((a,b)=>b.width*b.height-a.width*a.height)[0];return[l.x,l.y,l.width,l.height]})()`), f = r[3] / 2 / Math.tan((await doc()).camera.fov * Math.PI / 360); return ([x, y, z]) => [r[0] + r[2] / 2 + x * f / (EYE - z), r[1] + r[3] / 2 - y * f / (EYE - z)]; };
  const at = await frame(), picture = async () => { await wait(500); return p.shot(); };
  const tap = async (q) => press(...at(q)), check = async () => { await click('Tools'); if (!await spot('Check a mesh')) await click('All tools'); await click('Check a mesh'); }, inspect = async (q) => { await tap(q); await check(); };
  return { ...p, spot, click, words, fact, doc, at, picture, tap, check, inspect };
}
const kind = ([r, g, b]) => g > r + 60 && g > b + 60 ? 'background' : b > r + 40 && b > g + 20 ? 'blue' : r > g + 50 && r > b + 50 ? 'red' : 'other';
/** Part of the line from a to b that has a mark on it, looking 3 dots to every side. */
const marked = (shot, at, a, b, yes) => { let n = 0; for (let i = 1; i < 20; i++) { const [x, y] = at(a.map((v, k) => v + (b[k] - v) * i / 20)); let hit = false; for (let u = -3; u <= 3; u++) for (let v = -3; v <= 3; v++) if (yes(shot.at(Math.round(x) + u, Math.round(y) + v))) hit = true; n += hit; } return n / 19; };
const red = (c) => kind(c) === 'red';

test('28 in the workspace: a person removes one quad of a cube and is shown exactly four open edges', async () => {
  const p = await workspace(await sceneOf([['Cube', 'box', [0, 0, 0]]])); try {
    await p.inspect([.5, .3, 1]); assert.deepEqual([await p.fact('Open edges'), await p.fact('Holes'), await p.fact('Faces without area'), await p.fact('Edges with too many faces'), await p.fact('Separate parts')], [0, 0, 0, 0, 1], 'a closed cube'); assert.deepEqual([await p.fact('Faces'), await p.fact('Points'), await p.fact('Edges')], [12, 8, 18], 'a cube has 8 corners, and 12 edges and 6 diagonals');
    const front = [[-1, -1, 1], [1, -1, 1], [1, 1, 1], [-1, 1, 1]], shot0 = await p.picture(); assert.equal(marked(shot0, p.at, front[0], front[1], red), 0, 'an edge of a closed cube is marked as open');
    // One quad is two triangles. Left and right of the middle lie in different ones, whichever way the quad is split.
    for (const [x, open] of [[.6, 3], [-.6, 4]]) { await p.click('Settings'); await p.tap([x, 0, 1]); if (!await p.spot('Remove this face')) await p.click('The side you touched'); await p.click('Remove this face'); await p.check(); assert.equal(await p.fact('Open edges'), open, `${JSON.stringify(Object.values((await p.doc()).objects).map((o) => [o.name, o.source.shape]))}: open edges after ${open - 2} of the two triangles`); assert.equal(await p.fact('Holes'), 1); }
    assert.deepEqual([await p.fact('Faces'), await p.fact('Points'), await p.fact('Edges')], [10, 8, 17], 'without two triangles and the diagonal between them');
    const shot = await p.picture(); assert.equal(kind(shot.at(...p.at([.1, .1, 1]).map(Math.round))), 'background', 'the quad is gone, one sees through'); front.forEach((a, i) => { const n = marked(shot, p.at, a, front[(i + 1) % 4], red); assert.ok(n > .9, `open edge ${i + 1} is marked over ${Math.round(n * 100)}% of its length`); });
  } finally { await p.close(); }
});
test('28 in the workspace: the four open edges are drawn where they are, and a repair is only shown until it is accepted', async () => {
  // Half size and moved, so that a mark drawn without the place of the thing would be seen
  const S = .8, C = [-1.2, .3, 0], M = await model(), G = await mesh(), w = (q) => q.map((v, k) => v * S + C[k]), p = await workspace(await sceneOf([['Open cube', meshOf(without('front')), C, S], ['Other cube', meshOf(quads()), [1.8, 0, 0], .5]])); try {
    const middle = async () => kind((await p.picture()).at(...p.at(w([.1, .1, 1])).map(Math.round))), f = [[-1, -1, 1], [1, -1, 1], [1, 1, 1], [-1, 1, 1]].map(w);
    assert.equal(await middle(), 'background', 'one looks through the hole'); await p.click('Open cube'); await p.check();
    assert.equal(await p.fact('Open edges'), 4); assert.equal(await p.fact('Holes'), 1); const shot = await p.picture(); f.forEach((a, i) => { const n = marked(shot, p.at, a, f[(i + 1) % 4], red); assert.ok(n > .9, `open edge ${i + 1} is marked over ${Math.round(n * 100)}% of its length`); });
    const b0 = [[-1, -1, -1], [1, -1, -1], [1, 1, -1], [-1, 1, -1]].map(w); b0.forEach((a, i) => { const n = marked(shot, p.at, a, b0[(i + 1) % 4], red); assert.ok(n < .2, `edge ${i + 1} at the back has two faces and is marked as open over ${Math.round(n * 100)}%`); }); // seen from the side, a red front edge crosses it once
    const was = await p.js('text()'), saves = await p.js('saved.length'), same = async (what) => { assert.equal(await p.js('text()'), was, what + ': the scene was changed'); assert.ok((await p.js(`saved.slice(${saves})`)).every((t) => t === was), what + ': a changed scene was saved'); };
    await p.click('Preview a repair'); assert.equal(await middle(), 'blue', 'the preview does not show the closed hole'); await same('preview'); assert.match(await p.words(), /1 hole closed/, 'what the repair does is not said'); assert.match(await p.words(), /[Nn]othing is changed/, 'it is not said that this is only a preview');
    await p.click('Keep it as it is'); assert.equal(await middle(), 'background', 'the hole is not back after saying no'); await same('no'); assert.equal(await p.fact('Open edges'), 4);
    await p.click('Preview a repair'); await p.click('All tools'); assert.equal(await middle(), 'background', 'the preview stays after leaving the tool'); await same('leaving the tool');
    await p.click('Check a mesh'); await p.click('Preview a repair'); await p.tap([1.8, 0, .5]); assert.equal(await middle(), 'background', 'the preview stays after choosing another thing'); await same('choosing another thing'); assert.equal(await p.fact('Open edges'), 0, 'the other cube');
    await p.click('Open cube'); await p.check(); await p.click('Preview a repair'); await p.click('Use the repair'); assert.equal(await middle(), 'blue', 'the accepted repair'); assert.equal(await p.fact('Open edges'), 0);
    const b = M.buildMeshes(M.load(await p.js('text()')), 0), it = b.items.find((i) => i.name === 'Open cube'); assert.deepEqual(count(it.mesh), SOUND, 'the mesh in the scene after accepting'); near(volumeOf(it.mesh), 8, 1e-5, 'its volume before scaling'); assert.equal(G.topology(it.mesh).closed, true);
    await p.click('Undo'); assert.equal(await middle(), 'background', 'Undo'); assert.deepEqual(JSON.parse(await p.js('text()')).objects, JSON.parse(was).objects, 'Undo'); await p.click('Redo'); assert.equal(await middle(), 'blue', 'Redo');
  } finally { await p.close(); }
});
test('28 in the workspace: faces without area and edges with too many faces are counted, the edge is drawn', async () => {
  const flat = [[-1, -1, -1], [1, -1, -1], [1, -1, -1]], fin = [[1, -1, 1], [1.6, 0, 1], [1, 1, 1]], p = await workspace(await sceneOf([['Fin', meshOf([...quads(), fin, flat]), [0, 0, 0]]])); try {
    await p.inspect([.3, .3, 1]); assert.deepEqual([await p.fact('Edges with too many faces'), await p.fact('Faces without area'), await p.fact('Open edges')], [1, 1, 2]);
    const shot = await p.picture(), n = marked(shot, p.at, [1, -.9, 1], [1, .9, 1], ([r, g, b]) => r > g + 50 && b > g + 50 && r > 90); assert.ok(n > .9, `the edge with three faces is marked over ${Math.round(n * 100)}% of its length`);
  } finally { await p.close(); }
});
test('28 in the workspace: one face turned round is counted as one', async () => {
  const p = await workspace(await sceneOf([['Turned', meshOf(tris(quads()).map((t, i) => i === 0 ? [...t].reverse() : t)), [0, 0, 0]]])); try { await p.inspect([.3, .3, 1]); assert.equal(await p.fact('Faces turned around'), 1, 'one of the twelve faces is turned round; the number shown'); } finally { await p.close(); }
});
test('28 in the workspace: the hole is still shown when a face beside it is turned round', async () => {
  const p = await workspace(await sceneOf([['Open', meshOf(tris(without('front')).map((t, i) => i === 0 ? [...t].reverse() : t)), [0, 0, 0]]])); try { await p.click('Open'); await p.check(); assert.equal(await p.fact('Open edges'), 4); assert.equal(await p.fact('Holes'), 1, 'four open edges go round one hole; the number shown'); } finally { await p.close(); }
});
test('28 in the workspace: a fault that the repair cannot mend is not called "nothing to repair"', async () => {
  const p = await workspace(await sceneOf([['Fin', meshOf([...quads(), [[1, -1, 1], [1.6, 0, 1], [1, 1, 1]]]), [0, 0, 0]]])); try {
    await p.inspect([.3, .3, 1]); assert.equal(await p.fact('Edges with too many faces'), 1); await p.click('Preview a repair'); const t = await p.words(), left = await p.fact('Edges with too many faces'); assert.ok(left === 0 || !/nothing to repair/i.test(t), `the workspace says "There is nothing to repair." beside ${left} edge with too many faces and ${await p.fact('Open edges')} open edges`);
  } finally { await p.close(); }
});
test('28 in the workspace: an open sheet is not spoiled, and the scene stays as it was', async () => {
  const p = await workspace(await sceneOf([['Sheet', meshOf([quads()[5]]), [0, 0, 0]]])); try {
    await p.inspect([.3, .3, 1]); assert.equal(await p.fact('Open edges'), 4); const was = await p.js('text()'); await p.click('Preview a repair'); assert.equal(await p.fact('Edges with too many faces'), 0); assert.equal(await p.js('text()'), was); assert.equal(await p.spot('Use the repair'), null, 'a repair that changes nothing can be accepted');
  } finally { await p.close(); }
});

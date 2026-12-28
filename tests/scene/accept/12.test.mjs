// Curves with handles: the arm of the lamp is bent by dragging. Its ends stay where they are, a smooth joint stays smooth, and only the part
// that changed is computed again.
// Every expected value comes from the Bernstein form, de Casteljau or a pinhole camera written out here, never from scene/.
// The picture rows drive a headless Chrome of their own with real mouse, key and touch events and read the pixels of its screenshots.
// Run: node --test tests/scene/accept/12.test.mjs
import test, { before, after } from 'node:test';
import assert from 'node:assert/strict';
import { createServer } from 'node:http';
import { readFile, mkdtemp, rm } from 'node:fs/promises';
import { spawn } from 'node:child_process';
import { inflateSync } from 'node:zlib';
import { tmpdir } from 'node:os';
import { join as pathJoin, normalize, extname } from 'node:path';
import { fileURLToPath } from 'node:url';

const top = fileURLToPath(new URL('../../../', import.meta.url));
// ---- A module or a name that is missing is a failure with a sentence, never a skip
async function need(file, ...names) {
  let m; try { m = await import(new URL('../../../scene/' + file, import.meta.url)); } catch (e) { assert.fail(`scene/${file} cannot be loaded, so nothing here can be tested: ${e.message}`); }
  for (const n of names) assert.equal(typeof m[n], 'function', `scene/${file} does not export ${n}(), which this test calls`);
  return m;
}

// ---- Mathematics of its own
const plus = (a, b) => a.map((v, i) => v + b[i]), minus = (a, b) => a.map((v, i) => v - b[i]), times = (a, s) => a.map((v) => v * s), dotp = (a, b) => a.reduce((s, v, i) => s + v * b[i], 0), size = (a) => Math.hypot(...a), unit = (a) => times(a, 1 / size(a)), gap = (a, b) => size(minus(a, b));
const bern = ([a, b, c, d], u) => { const v = 1 - u; return a.map((_, k) => v ** 3 * a[k] + 3 * v * v * u * b[k] + 3 * v * u * u * c[k] + u ** 3 * d[k]); };
const slope = ([a, b, c, d], u) => { const v = 1 - u; return a.map((_, k) => 3 * v * v * (b[k] - a[k]) + 6 * v * u * (c[k] - b[k]) + 3 * u * u * (d[k] - c[k])); };
const angle = (a, b) => { const x = unit(a), y = unit(b); return 2 * Math.atan2(gap(x, y), size(plus(x, y))); };
const pieces = (p) => { const l = []; for (let i = 0; i + 3 < p.length; i += 3) l.push(p.slice(i, i + 4)); return l; };
/** At a join: from the arriving handle to the join, against from the join to the leaving handle. */
const kink = (p, q) => angle(minus(p[3], p[2]), minus(q[1], q[0]));
const near = (a, b, e, what = '') => assert.ok(gap(a, b) <= e, `${what} expected ${b.map((v) => +v.toFixed(6))}, got ${a.map((v) => +v.toFixed(6))}, ${gap(a, b)} apart, allowed ${e}`);
function random(seed) { let s = seed >>> 0; return () => { s = (s + 0x6d2b79f5) >>> 0; let t = Math.imul(s ^ s >>> 15, 1 | s); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; }; }
const some = (r) => [0, 1, 2].map(() => r() * 4 - 2), cubic = (r) => [some(r), some(r), some(r), some(r)];
/** Length of a path by adding 2000 chords per piece. */
const long = (l) => l.reduce((s, c) => { for (let i = 0; i < 2000; i++) s += gap(bern(c, i / 2000), bern(c, (i + 1) / 2000)); return s; }, 0);
const crossp = ([a, b, c], [d, e, f]) => [b * f - c * e, c * d - a * f, a * e - b * d];
/** A pinhole camera anywhere: a place in metres to CSS pixels in the picture box [x, y, width, height]. fov is the full upright angle. */
const lens = ({ eye, target, fov }, [x, y, w, h]) => { const f = unit(minus(target, eye)), r = unit(crossp(f, [0, 1, 0])), u = crossp(r, f), k = h / 2 / Math.tan(fov * Math.PI / 360); return (q) => { const d = minus(q, eye), z = dotp(d, f); return [x + w / 2 + dotp(d, r) / z * k, y + h / 2 - dotp(d, u) / z * k]; }; };
const flat = (l) => l.flatMap((p, i) => i ? p.slice(1) : p);

// ---- The scene of the picture rows: one red rod of two smoothly joined pieces in the plane z = 0, a green block, seen straight on
const ROD = [[-.4, .25, 0], [-.4, .5, 0], [-.15, .5, 0], [0, .5, 0], [.12, .5, 0], [.4, .5, 0], [.4, .75, 0]], RADIUS = .014, EYE = 2, FOV = 35;
async function rodScene(points = ROD) {
  const { apply, emptyScene } = await need('model.mjs', 'apply', 'emptyScene');
  const mat = (name, color) => ({ name, color, rough: .9, metal: 0 });
  return apply(emptyScene('Bezier acceptance'), [
    { op: 'add', type: 'material', id: 'm1', value: mat('Red', [.9, .04, .04]) }, { op: 'add', type: 'material', id: 'm2', value: mat('Green', [.04, .6, .04]) },
    { op: 'add', type: 'object', id: 'o1', value: { name: 'Rod', kind: 'curve', mat: 'm1', source: { points, radius: RADIUS, end: RADIUS, segs: 64, sides: 24 } } },
    { op: 'add', type: 'object', id: 'o2', value: { name: 'Block', kind: 'mesh', mat: 'm2', transform: { t: [-.2, .8, 0], r: [0, 0, 0], s: [1, 1, 1] }, source: { shape: 'box', w: .1, h: .1, d: .1 } } },
    { op: 'set', id: 'camera', path: 'eye', value: [0, .5, EYE] }, { op: 'set', id: 'camera', path: 'target', value: [0, .5, 0] }, { op: 'set', id: 'camera', path: 'fov', value: FOV },
    { op: 'set', id: 'look', path: 'backdrop', value: [.1, .15, .5] }, { op: 'set', id: 'look', path: 'bloom', value: 0 }, { op: 'set', id: 'look', path: 'grain', value: 0 },
  ]).scene;
}

// ---- 1. The curve itself
test('endpoints: a cubic starts and ends exactly on its outer control points and leaves along its handles', async () => {
  const C = await need('curve.mjs', 'point', 'tangent', 'split', 'join'), r = random(12);
  for (let n = 0; n < 200; n++) {
    const s = cubic(r); assert.deepEqual([...C.point(s, 0)], s[0]); assert.deepEqual([...C.point(s, 1)], s[3]);
    near(C.tangent(s, 0), unit(minus(s[1], s[0])), 1e-9, 'start direction'); near(C.tangent(s, 1), unit(minus(s[3], s[2])), 1e-9, 'end direction');
    for (let i = 1; i < 10; i++) { near(C.point(s, i / 10), bern(s, i / 10), 1e-12, 'point'); near(C.tangent(s, i / 10), unit(slope(s, i / 10)), 1e-9, 'tangent'); }
  }
  near(C.point([[0, 0, 0], [0, 1, 0], [1, 1, 0], [1, 0, 0]], .5), [.5, .75, 0], 1e-15, 'the arch at its middle');
});
test('split: both parts together are the same curve, and join puts them back without a gap or a bend', async () => {
  const C = await need('curve.mjs', 'point', 'split', 'join'), r = random(13);
  for (let n = 0; n < 100; n++) {
    const s = cubic(r), t = .05 + .9 * r(), [x, y] = C.split(s, t), a = x.at(-1), b = y[0]; assert.deepEqual([...a[3]], [...b[0]]);
    for (let i = 0; i <= 8; i++) { near(bern(a, i / 8), bern(s, t * i / 8), 1e-12, 'first part'); near(bern(b, i / 8), bern(s, t + (1 - t) * i / 8), 1e-12, 'second part'); }
    const j = C.join(x, y); assert.equal(j.length, 2); for (let i = 0; i < 2; i++) for (let k = 0; k < 4; k++) near(j[i][k], [a, b][i][k], 1e-9, 'joined again');
  }
  // A path of three pieces, cut inside each piece and exactly at a join: t is shared evenly by the pieces
  for (const t of [.1, 1 / 3, .5, 2 / 3, .9]) {
    const l = C.join(C.join(cubic(r), cubic(r)), cubic(r)), all = (u) => { const i = Math.min(2, Math.floor(u * 3)); return bern(l[i], u * 3 - i); }; for (let i = 0; i <= 30; i++) near(C.point(l, i / 30), all(i / 30), 1e-9, 'a path at ' + i / 30);
    const [x, y] = C.split(l, t); assert.deepEqual(x[0][0], l[0][0]); assert.deepEqual(y.at(-1)[3], l[2][3]); near(x.at(-1)[3], all(t), 1e-9, 'the cut'); assert.deepEqual([...x.at(-1)[3]], [...y[0][0]], 'a gap at the cut');
    assert.ok(Math.abs(long([...x, ...y]) - long(l)) < 1e-4 * long(l), 'cutting a path changed its length'); for (const c of [...x, ...y]) for (let i = 0; i <= 4; i++) assert.ok(away(l, bern(c, i / 4)) < 1e-3, 'a part left the path');
  }
});
test('smooth join: position and direction are continuous, the outer ends stay, the given curves are untouched', async () => {
  const C = await need('curve.mjs', 'join', 'point', 'tangent'), r = random(14);
  for (let n = 0; n < 200; n++) {
    const a = cubic(r), b = cubic(r), keep = JSON.stringify([a, b]), j = C.join(a, b), [p, q] = j;
    assert.equal(JSON.stringify([a, b]), keep, 'join changed what it was given'); assert.deepEqual([...p[3]], [...q[0]], 'a gap at the join'); assert.ok(kink(p, q) < 1e-6, `a bend of ${kink(p, q)} radians`);
    assert.deepEqual(p.map((x) => [...x]), a, 'the first curve moved'); near(minus(q[3], q[0]), minus(b[3], b[0]), 1e-12, 'the end of the second curve relative to its start');
    near(minus(q[2], q[0]), minus(b[2], b[0]), 1e-12, 'the last handle of the second curve'); const kept = gap(q[1], q[0]) / gap(b[1], b[0]); assert.ok(kept > .5 && kept < 2, `the turned handle is ${kept} times as long`);
    near(C.point(j, .5 - 1e-9), C.point(j, .5 + 1e-9), 1e-6, 'both sides of the join'); near(C.tangent(j, .5 - 1e-9), C.tangent(j, .5 + 1e-9), 1e-5, 'directions at the join');
  }
});

// ---- 2. Dragging a handle, as data
test('drag: the grabbed point lands where it is put, joins stay closed and smooth, only touched pieces are reported', async () => {
  const C = await need('curve.mjs', 'join', 'drag'), r = random(15);
  for (let n = 0; n < 150; n++) {
    let path = C.join(C.join(C.join(cubic(r), cubic(r)), cubic(r)), cubic(r)); const old = structuredClone(path), i = Math.floor(r() * 4), k = Math.floor(r() * 4), to = some(r), d = C.drag(path, i, k, to);
    assert.deepEqual(path, old, 'drag changed the curve it was given'); near(d.curve[i][k], to, 1e-12, 'the dragged point');
    for (let m = 0; m < 3; m++) { assert.deepEqual([...d.curve[m][3]], [...d.curve[m + 1][0]], `gap at join ${m}`); assert.ok(kink(d.curve[m], d.curve[m + 1]) < 1e-6, `bend at join ${m} after dragging ${i}.${k}`); }
    const really = [0, 1, 2, 3].filter((m) => JSON.stringify(d.curve[m]) !== JSON.stringify(old[m])); assert.deepEqual([...d.changed].sort(), really, 'the pieces reported are not the pieces that changed');
    // Points of the whole path, joins counted once: the grabbed one, the handles tied to it, and no other
    const g = i * 3 + k, a = flat(old), b = flat(d.curve), may = g % 3 === 0 ? [g - 1, g, g + 1] : g % 3 === 1 ? [g, g - 2] : [g, g + 2]; a.forEach((q, m) => { if (!may.includes(m)) assert.deepEqual([...b[m]], [...q], `dragging point ${g} moved point ${m}`); });
    if (g % 3) { const o = may[1], c = g % 3 === 1 ? g - 1 : g + 1; if (o > 0 && o < 12) assert.ok(gap(b[o], b[c]) > .5 * gap(a[o], a[c]), 'the opposite handle collapsed'); }
    if (!(i === 0 && k === 0)) assert.deepEqual([...d.curve[0][0]], old[0][0], 'the start moved'); if (!(i === 3 && k === 3)) assert.deepEqual([...d.curve[3][3]], old[3][3], 'the end moved');
  }
});
test('drag: broken input is refused and collapsed handles never give NaN', async () => {
  const C = await need('curve.mjs', 'point', 'tangent', 'split', 'join', 'drag'), p = pieces(ROD);
  for (const [i, k, to] of [[2, 0, [0, 0, 0]], [-1, 0, [0, 0, 0]], [0, 4, [0, 0, 0]], [0, 1, [NaN, 0, 0]], [0, 1, [Infinity, 0, 0]], [0, 1, [0, 0]], [0, 1, null]]) assert.throws(() => C.drag(p, i, k, to), Error, `drag(${i}, ${k}, ${to}) was accepted`);
  for (const bad of [[], [[0, 0, 0], [1, 1, 1]], [[0, 0, 0], [0, 1, 0], [1, 1, 0], [1, NaN, 0]], null]) assert.throws(() => C.point(bad, .5), Error, `the curve ${JSON.stringify(bad)} was accepted`);
  for (const t of [0, 1, -1, 2, NaN]) assert.throws(() => C.split(p, t), Error, `split at ${t} was accepted`);
  for (const [i, k, to] of [[1, 1, ROD[3]], [0, 2, ROD[3]], [0, 1, ROD[0]], [1, 3, ROD[3]]]) { const d = C.drag(p, i, k, to); assert.deepEqual([...d.curve[0][3]], [...d.curve[1][0]]); for (let t = 0; t <= 20; t++) for (const v of [...C.point(d.curve, t / 20), ...C.tangent(d.curve, t / 20)]) assert.ok(Number.isFinite(v), `NaN after putting ${i}.${k} on its end`); }
});

// ---- 3. The geometry that is made from it
const at3 = (m, i) => [m.pos[i * 3], m.pos[i * 3 + 1], m.pos[i * 3 + 2]];
/** Distance from a place to the curve: a fine search, then a finer one around the best. */
function away(list, q) { let best = Infinity, where = [0, 0]; list.forEach((s, i) => { for (let k = 0; k <= 200; k++) { const d = gap(bern(s, k / 200), q); if (d < best) { best = d; where = [i, k / 200]; } } }); const [i, u] = where; for (let k = -100; k <= 100; k++) best = Math.min(best, gap(bern(list[i], Math.min(1, Math.max(0, u + k / 20000))), q)); return best; }
test('the solid rod follows the curve at its radius, reaches both ends and is closed across the join', async () => {
  const M = await need('model.mjs', 'buildMeshes', 'lamp'), scene = await rodScene(), m = M.buildMeshes(scene, 0).items.find((x) => x.id === 'o1').mesh, l = pieces(ROD), n = m.pos.length / 3;
  let least = Infinity, most = 0, first = Infinity, last = Infinity; for (let i = 0; i < n; i++) { const p = at3(m, i), d = away(l, p), e = Math.min(gap(p, ROD[0]), gap(p, ROD.at(-1))); if (e > 1e-6) { least = Math.min(least, d); most = Math.max(most, d); } first = Math.min(first, gap(p, ROD[0])); last = Math.min(last, gap(p, ROD.at(-1))); }
  assert.ok(first < 1e-6 && last < 1e-6, `the rod misses its ends by ${first} and ${last} m`); assert.ok(least > RADIUS * .99 && most < RADIUS * 1.01, `the skin is ${least} to ${most} m from the curve instead of ${RADIUS}`);
  const name = (i) => at3(m, i).map((v) => Math.round(v * 1e6)).join(), edges = new Map(); for (let t = 0; t < m.idx.length; t += 3) for (let k = 0; k < 3; k++) { const a = name(m.idx[t + k]), b = name(m.idx[t + (k + 1) % 3]); edges.set(a + '|' + b, (edges.get(a + '|' + b) || 0) + 1); }
  const open = [...edges].filter(([k, c]) => { const [a, b] = k.split('|'); return a !== b && edges.get(b + '|' + a) !== c; }); assert.equal(open.length, 0, `${open.length} open edges in the rod`);
  // Vertices near the curve do not prove a rod: ends alone or crossed faces would do. So also its volume, that of a 24-sided prism along the curve, and the way its skin faces
  let vol = 0; for (let t = 0; t < m.idx.length; t += 3) { const [a, b, c] = [0, 1, 2].map((k) => at3(m, m.idx[t + k])); vol += dotp(a, crossp(b, c)) / 6; } const want = long(l) * 12 * Math.sin(Math.PI / 12) * RADIUS ** 2; assert.ok(Math.abs(vol / want - 1) < .01, `the rod holds ${vol} m3, a rod along this curve holds ${want}`);
  for (const c of l) for (let i = 1; i < 20; i++) { const q = bern(c, i / 20), d = unit(slope(c, i / 20)), out = crossp(d, [0, 0, 1]); for (const way of [out, times(out, -1), [0, 0, 1], [0, 0, -1]]) { let best = Infinity, face = 0; for (let v = 0; v < n; v++) { const e = gap(at3(m, v), plus(q, times(way, RADIUS))); if (e < best) { best = e; face = dotp([m.nor[v * 3], m.nor[v * 3 + 1], m.nor[v * 3 + 2]], way); } } assert.ok(best < .02, `no skin beside the curve at ${i / 20}: ${best} m away`); assert.ok(face > .9, `the skin at ${i / 20} faces the wrong way: ${face}`); } }
});
test('model: the Bend setting keeps both ends in place and the join smooth', async () => {
  const M = await need('model.mjs', 'apply', 'curvePieces', 'curvePoints'), scene = await rodScene();
  for (const bend of [-.2, -.05, .05, .2]) { const l = M.curvePieces(M.apply(scene, [{ op: 'set', id: 'o1', path: 'source.bend', value: bend }]).scene.objects.o1.source); near(l[0][0], ROD[0], 1e-9, 'start'); near(l[1][3], ROD[6], 1e-9, 'end'); near(l[0][3], l[1][0], 1e-12, 'join'); assert.ok(kink(l[0], l[1]) < 1e-6, `bend ${bend} leaves an angle of ${kink(l[0], l[1])} at the join`); assert.ok(gap(l[0][3], ROD[3]) > 1e-3, 'Bend does nothing'); }
});
test('rebuild: one moved handle computes the mesh of the arm again and nothing else', async () => {
  const M = await need('model.mjs', 'apply', 'buildMeshes', 'meshBuilder', 'lamp'), lamp = M.lamp(), arm = Object.values(lamp.objects).find((o) => o.kind === 'curve'); assert.ok(arm, 'the lamp has no curved arm');
  const b = M.meshBuilder(), one = M.buildMeshes(lamp, 0, b), ids = Object.keys(lamp.objects), had = Object.fromEntries(ids.map((i) => [i, b.count('mesh:' + i)])), points = structuredClone(arm.source.points); points[1] = plus(points[1], [.02, .03, 0]);
  const two = M.buildMeshes(M.apply(lamp, [{ op: 'set', id: arm.id, path: 'source.points', value: points }]).scene, 0, b);
  assert.deepEqual(ids.filter((i) => b.count('mesh:' + i) !== had[i]), [arm.id], 'other meshes were built again'); assert.equal(b.count('mesh:' + arm.id), had[arm.id] + 1);
  for (const x of two.items) { const y = one.items.find((q) => q.id === x.id); if (x.id === arm.id) assert.notEqual(x.mesh, y.mesh); else assert.ok((x.mesh || x.points) === (y.mesh || y.points), `${x.name} got new geometry`); }
  // The new mesh is the new curve, not a copy of the old one
  const skin = (r) => r.items.find((x) => x.id === arm.id).mesh, wide = Math.max(arm.source.radius, arm.source.end), thin = Math.min(arm.source.radius, arm.source.end), far = (m, l) => { let lo = Infinity, hi = 0; for (let i = 0; i < m.pos.length / 3; i++) { const q = at3(m, i), d = away(l, q); hi = Math.max(hi, d); if (Math.min(gap(q, l[0][0]), gap(q, l.at(-1)[3])) > wide * 1.5) lo = Math.min(lo, d); } return [lo, hi]; };
  const [lo, hi] = far(skin(two), pieces(points)), [, off] = far(skin(two), pieces(arm.source.points)); assert.ok(lo > thin * .98 && hi < wide * 1.02, `the new skin is ${lo} to ${hi} m from the new curve, not ${thin} to ${wide}`); assert.ok(off > wide * 1.5, 'the skin still lies on the old curve');
  M.buildMeshes(M.apply(lamp, [{ op: 'set', id: arm.id, path: 'source.points', value: structuredClone(arm.source.points) }]).scene, 0, b); const c = b.count('mesh:' + arm.id); M.buildMeshes(M.apply(lamp, [{ op: 'set', id: 'camera', path: 'fov', value: 40 }]).scene, 0, b); assert.equal(b.count('mesh:' + arm.id), c, 'looking differently built the arm again');
});
test('model: broken points are refused with a sentence, undo and a reload give the same curve', async () => {
  const M = await need('model.mjs', 'apply', 'save', 'load'), scene = await rodScene(), set = (value) => M.apply(scene, [{ op: 'set', id: 'o1', path: 'source.points', value }]);
  for (const [what, v] of [['five points', ROD.slice(0, 5)], ['three points', ROD.slice(0, 3)], ['no points', []], ['NaN', [[NaN, 0, 0], ...ROD.slice(1)]], ['Infinity', [[Infinity, 0, 0], ...ROD.slice(1)]], ['two numbers', [[0, 0], ...ROD.slice(1)]], ['text', 'M0 0C1 1'], ['too far', [[1e9, 0, 0], ...ROD.slice(1)]]]) assert.throws(() => set(v), (e) => e instanceof Error && e.message.length > 10, `${what} was accepted`);
  const p = structuredClone(ROD); p[1] = [-.3, .6, .1]; const r = set(p); assert.deepEqual(M.apply(r.scene, r.inverse).scene.objects.o1.source, scene.objects.o1.source); assert.deepEqual(M.load(M.save(r.scene)).objects.o1.source.points, p); assert.deepEqual(scene.objects.o1.source.points, ROD, 'apply changed the scene it was given');
});

// ---- 4. A person at the picture
const PAGE = `<!doctype html><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><link rel=stylesheet href=/scene/scene.css><style>html,body{margin:0;height:100%}body{--bg:#fbf8f1;--side:#f0eadd;--card:#fff;--text:#1e2126;--muted:#5b5f67;--line:#1e212617;--accent:#ffc53d;--on-accent:#1b1d21;--focus:#00798f;--ok:#1d6b45;--wait:#7a5200;--problem:#a92b26;--accent-edge:#8a5f00}#root{height:100vh}.bare .sc-over{visibility:hidden}</style><div id=root></div><script type=module>
const t=window.t={errors:[],sent:[],saved:null};addEventListener('error',e=>t.errors.push(String(e.message)));addEventListener('unhandledrejection',e=>t.errors.push(String(e.reason&&e.reason.stack||e.reason)));
const f=WebGL2RenderingContext.prototype,was=f.bufferData;f.bufferData=function(k,d,...r){t.sent.push(typeof d==='number'?d:d?d.byteLength:0);return was.call(this,k,d,...r)};const sub=f.bufferSubData;f.bufferSubData=function(k,o,d,...r){t.sent.push(d.byteLength);return sub.call(this,k,o,d,...r)};
try{const {openScene}=await import('/scene/ui.mjs'),M=await import('/scene/model.mjs');t.text=()=>M.save(t.ui.getScene());
t.open=s=>{t.ui=openScene(document.getElementById('root'),{scene:s,save:async x=>{t.saved=M.save(x);return{revision:1}},exportFile:async()=>null,importFile:async()=>null,artifactTexture:async()=>null,quality:'high'})};
const s=await (await fetch('/given.json')).text();t.open(M.load(s));t.ready=true}catch(e){t.errors.push(String(e.stack||e))}</script>`;
const wait = (ms) => new Promise((r) => setTimeout(r, ms));
let server, child, home, socket, base, given = '', waiting = new Map(), next = 0, trouble = null;
const send = (method, params = {}, sessionId) => new Promise((yes, no) => { const id = ++next; waiting.set(id, [yes, no]); socket.send(JSON.stringify({ id, method, params, sessionId })); });
before(async () => {
  try {
    server = createServer(async (q, a) => { const p = normalize(new URL(q.url, 'http://x').pathname); if (p === '/') { a.writeHead(200, { 'content-type': 'text/html' }); return a.end(PAGE); } if (p === '/given.json') { a.writeHead(200, { 'content-type': 'application/json' }); return a.end(given); } try { if (!/^\/scene\/[\w.]+$/.test(p)) throw 0; const b = await readFile(pathJoin(top, p)); a.writeHead(200, { 'content-type': { '.mjs': 'text/javascript', '.css': 'text/css' }[extname(p)] || 'application/octet-stream', 'cache-control': 'no-store' }); a.end(b); } catch { a.writeHead(404); a.end(); } });
    await new Promise((r) => server.listen(0, '127.0.0.1', r)); base = `http://127.0.0.1:${server.address().port}/`;
    home = await mkdtemp(pathJoin(tmpdir(), 'denbox-accept12-'));
    child = spawn(process.env.CHROME || '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', ['--headless=new', '--use-mock-keychain', '--password-store=basic', '--remote-debugging-port=0', '--user-data-dir=' + home, '--no-first-run', '--no-default-browser-check', '--disable-extensions', '--disable-background-networking', '--disable-component-update', '--disable-sync', '--mute-audio', '--window-size=1280,800', 'about:blank'], { stdio: ['ignore', 'ignore', 'pipe'] });
    const ws = await new Promise((yes, no) => { let s = ''; child.stderr.on('data', (d) => { s += d; const m = /ws:\/\/\S+/.exec(s); if (m) yes(m[0]); }); child.once('error', no); child.once('exit', () => no(new Error('Chrome ended: ' + s.slice(-300)))); setTimeout(() => no(new Error('Chrome did not answer in 30 s')), 30000).unref(); });
    socket = new WebSocket(ws); await new Promise((yes, no) => { socket.onopen = yes; socket.onerror = no; });
    socket.onmessage = (e) => { const m = JSON.parse(e.data), w = m.id && waiting.get(m.id); if (!w) return; waiting.delete(m.id); m.error ? w[1](new Error(m.error.message)) : w[0](m.result); };
  } catch (e) { trouble = e; }
});
after(async () => {
  socket?.close(); if (child && child.exitCode === null) { const gone = new Promise((r) => child.once('exit', r)); child.kill('SIGTERM'); await Promise.race([gone, wait(4000)]); if (child.exitCode === null && child.signalCode === null) child.kill('SIGKILL'); }
  if (home?.includes('denbox-accept12-')) await rm(home, { recursive: true, force: true, maxRetries: 5, retryDelay: 200 }).catch(() => {}); server?.closeAllConnections(); server?.close();
});
/** 8-bit RGB or RGBA PNG to pixels. */
function decode(b) {
  let o = 8, w = 0, h = 0, n = 0; const parts = []; while (o < b.length) { const l = b.readUInt32BE(o), k = b.toString('latin1', o + 4, o + 8), d = b.subarray(o + 8, o + 8 + l); if (k === 'IHDR') { w = d.readUInt32BE(0); h = d.readUInt32BE(4); assert.equal(d[8], 8); n = d[9] === 6 ? 4 : d[9] === 2 ? 3 : assert.fail('PNG colour type ' + d[9]); assert.equal(d[12], 0); } if (k === 'IDAT') parts.push(d); o += l + 12; }
  const raw = inflateSync(Buffer.concat(parts)), row = w * n, out = Buffer.alloc(row * h);
  for (let y = 0; y < h; y++) { const kind = raw[y * (row + 1)]; for (let x = 0; x < row; x++) { const v = raw[y * (row + 1) + 1 + x], a = x >= n ? out[y * row + x - n] : 0, u = y ? out[(y - 1) * row + x] : 0, c = x >= n && y ? out[(y - 1) * row + x - n] : 0, q = a + u - c, pa = Math.abs(q - a), pb = Math.abs(q - u), pc = Math.abs(q - c); out[y * row + x] = v + (kind === 0 ? 0 : kind === 1 ? a : kind === 2 ? u : kind === 3 ? a + u >> 1 : pa <= pb && pa <= pc ? a : pb <= pc ? u : c); } }
  return { w, h, at: (x, y) => { x = Math.round(x); y = Math.round(y); const i = y * row + x * n; return x < 0 || y < 0 || x >= w || y >= h ? [0, 0, 0] : [out[i], out[i + 1], out[i + 2]]; } };
}
async function open(scene, { w = 1280, h = 800, dpr = 1, touch = false } = {}) {
  if (trouble) assert.fail('No browser for the picture rows: ' + trouble.message);
  const { save } = await need('model.mjs', 'save'); given = save(scene);
  const { targetId } = await send('Target.createTarget', { url: 'about:blank' }), { sessionId } = await send('Target.attachToTarget', { targetId, flatten: true }), cmd = (m, p) => send(m, p, sessionId);
  await cmd('Page.enable'); await cmd('Runtime.enable'); await cmd('Emulation.setDeviceMetricsOverride', { width: w, height: h, deviceScaleFactor: dpr, mobile: touch }); if (touch) await cmd('Emulation.setTouchEmulationEnabled', { enabled: true, maxTouchPoints: 5 });
  const js = async (code) => { const r = await cmd('Runtime.evaluate', { expression: code, awaitPromise: true, returnByValue: true }); if (r.exceptionDetails) throw new Error(r.exceptionDetails.exception?.description || r.exceptionDetails.text); return r.result.value; };
  const until = async (code, what, ms = 30000) => { const end = Date.now() + ms; for (;;) { const v = await js(code); if (v) return v; const e = await js('window.t?window.t.errors:[]'); if (e.length) assert.fail(`the workspace reported: ${e.join(' | ')}`); if (Date.now() > end) assert.fail('Waited in vain for ' + what); await wait(50); } };
  const mouse = (type, x, y, more = {}) => cmd('Input.dispatchMouseEvent', { type, x, y, button: 'left', buttons: type === 'mouseReleased' ? 0 : 1, clickCount: 1, ...more }), hover = (x, y) => cmd('Input.dispatchMouseEvent', { type: 'mouseMoved', x, y, button: 'none', buttons: 0 });
  const press = async (key, modifiers = 0) => { for (const type of ['keyDown', 'keyUp']) await cmd('Input.dispatchKeyEvent', { type, key, code: key, modifiers, windowsVirtualKeyCode: { ArrowRight: 39, ArrowUp: 38, Escape: 27 }[key] || 0 }); await wait(150); };
  const p = {
    cmd, js, until, mouse, hover, press, source: async (id = 'o1') => JSON.parse(await js('t.text()')).objects[id].source, all: async () => JSON.parse(await js('t.text()')),
    async click(x, y) { await hover(x, y); await mouse('mousePressed', x, y); await mouse('mouseReleased', x, y); await wait(250); },
    async drag([x, y], [a, b], { drop = true, steps = 10 } = {}) { await hover(x, y); await mouse('mousePressed', x, y); for (let i = 1; i <= steps; i++) { await mouse('mouseMoved', x + (a - x) * i / steps, y + (b - y) * i / steps); await wait(15); } if (drop) { await mouse('mouseReleased', a, b); await wait(300); } },
    /** The middle of a handle on the screen, and whether it can be hit there. */
    async grip(i, k) { const r = await js(`(()=>{const e=document.querySelector('[data-grip="curve${i}.${k}"] .sc-dot');if(!e)return null;const b=e.getBoundingClientRect(),x=b.x+b.width/2,y=b.y+b.height/2,h=document.elementFromPoint(x,y);return{x,y,hit:!!h&&!!h.closest('[data-grip="curve${i}.${k}"]')}})()`); assert.ok(r, `there is no handle for point ${k} of piece ${i}`); return r; },
    async button(name) { const r = await js(`(()=>{const e=[...document.querySelectorAll('.sc-root button')].find(b=>{const r=b.getBoundingClientRect();return r.width>0&&((b.getAttribute('aria-label')||b.textContent||'').trim().split(':')[0]===${JSON.stringify(name)})});if(!e)return null;const b=e.getBoundingClientRect();return[b.x+b.width/2,b.y+b.height/2,e.disabled]})()`); assert.ok(r, `there is no button called ${name}`); assert.ok(!r[2], `${name} cannot be used`); await p.click(r[0], r[1]); },
    async shot() { await js('document.body.classList.add("bare")'); await wait(700); const r = await cmd('Page.captureScreenshot', { format: 'png' }); await js('document.body.classList.remove("bare")'); return decode(Buffer.from(r.data, 'base64')); },
    async fine() { assert.deepEqual(await js('t.errors'), [], 'the workspace reported errors'); }, close: () => send('Target.closeTarget', { targetId }),
  };
  await cmd('Page.navigate', { url: base }); await until('!!(window.t&&t.ready)', 'the workspace'); await until('document.querySelector(".sc-root")?.dataset.ready==="1"', 'the first picture'); await wait(400);
  const b = await js("(()=>{const b=document.querySelector('.sc-picture').getBoundingClientRect();return[b.x,b.y,b.width,b.height]})()"), per = b[3] / (2 * EYE * Math.tan(FOV * Math.PI / 360));
  /** A pinhole camera straight in front of the plane z = 0: metres to CSS pixels. */
  p.spot = ([x, y]) => [b[0] + b[2] / 2 + x * per, b[1] + b[3] / 2 - (y - .5) * per]; p.per = per; p.dpr = dpr; p.box = b;
  p.bare = async (pts) => js(`${JSON.stringify(pts)}.map(([x,y])=>{const e=document.elementFromPoint(x,y);return !!e&&!!e.closest('.sc-picture')})`);
  return p;
}
const red = ([r, g, b]) => r > 60 && r > g * 1.7 && r > b * 1.7;
/** Reads the rod in the screenshot: red all along the curve, not red just beside it. */
async function follows(p, points, what) {
  const s = await p.shot(), l = pieces(points), on = [], off = []; // The very end is a silhouette, half covered: so 2 px inside must be the rod and 3 px outside must not
  for (const [e, h] of [[points[0], points[1]], [points.at(-1), points.at(-2)]]) { const d = unit(minus(h, e)); on.push(p.spot(plus(e, times(d, 2 / p.per)))); off.push(p.spot(minus(e, times(d, 3 / p.per)))); }
  for (const c of l) for (let i = 0; i <= 60; i++) { const q = bern(c, i / 60), d = unit(slope(c, i / 60)), side = [-d[1], d[0]]; if (Math.min(gap(q, points[0]), gap(q, points.at(-1))) > 2 / p.per) on.push(p.spot(q)); if (i > 2 && i < 58) for (const k of [-1, 1]) { const a = RADIUS + 5 / p.per, w = plus(q.slice(0, 2), times(side, k * a)); if (away(l, [...w, 0]) > RADIUS + 4 / p.per) off.push(p.spot(w)); } }
  const seen = async (list) => { const ok = await p.bare(list); return list.filter((_, i) => ok[i]); }, A = await seen(on), B = await seen(off); assert.ok(A.length > on.length * .9 && B.length > off.length * .8, `${what}: too much of the rod is under the controls to judge it (${A.length} of ${on.length}, ${B.length} of ${off.length})`);
  const px = (q) => s.at(q[0] * p.dpr, q[1] * p.dpr), missing = A.filter((q) => !red(px(q))), extra = B.filter((q) => red(px(q)));
  assert.equal(missing.length, 0, `${what}: ${missing.length} of ${A.length} places on the curve are not the rod; first at ${missing[0]?.map(Math.round)} with colour ${missing[0] && px(missing[0])}`); assert.equal(extra.length, 0, `${what}: ${extra.length} of ${B.length} places beside the curve are the rod; first at ${extra[0]?.map(Math.round)}`); return s;
}
const select = async (p) => { await p.click(...p.spot(bern(pieces(ROD)[0], .5))); await p.until('document.querySelectorAll(".sc-over [data-grip^=curve]").length===7', 'seven handles after a click on the rod', 5000); };

test('picture: the rod is drawn along the Bernstein curve, a click on it shows every handle where it belongs', async () => {
  const p = await open(await rodScene()); try {
    await follows(p, ROD, 'before'); await select(p);
    for (let i = 0; i < 2; i++) for (let k = i ? 1 : 0; k < 4; k++) { const g = await p.grip(i, k), q = p.spot(ROD[i * 3 + k]); assert.ok(Math.hypot(g.x - q[0], g.y - q[1]) < 1.5, `handle ${i}.${k} is at ${[g.x, g.y].map(Math.round)}, its point at ${q.map(Math.round)}`); assert.ok(g.hit, `handle ${i}.${k} is covered`); }
    await p.fine();
  } finally { await p.close(); }
});
test('picture: dragging a handle beside the join bends both sides, the join stays smooth and the ends stay; one undo takes it back', async () => {
  const p = await open(await rodScene()); try {
    await select(p); const first = await p.shot(), g = await p.grip(1, 1), dx = -20, dy = -110; await p.js('t.sent.length=0');
    await p.drag([g.x, g.y], [g.x + dx, g.y + dy]); const got = (await p.source()).points, want = structuredClone(ROD), e = 1.5 / p.per; want[4] = [.12 + dx / p.per, .5 - dy / p.per, 0]; want[2] = plus(ROD[3], times(unit(minus(ROD[3], want[4])), .15));
    got.forEach((q, i) => near(q, want[i], e, `control point ${i}`)); assert.deepEqual([got[0], got[3], got[6]], [ROD[0], ROD[3], ROD[6]], 'an end or the join moved'); const [a, b] = pieces(got); assert.ok(kink(a, b) < 1e-3, `an angle of ${kink(a, b)} radians at the join after the drag`);
    const s = await follows(p, got, 'after the drag'), old = p.spot(bern(pieces(ROD)[1], .3)); assert.ok(red(first.at(...old)) && !red(s.at(...old)), 'the rod is still drawn at its old place');
    // The block keeps its place and size. Its shade may follow the light the rod now blocks, so only its colour family is asked for
    const green = (c) => c[1] > 60 && c[1] > c[0] * 1.7 && c[1] > c[2] * 1.7, front = (x, y) => p.spot([(-.2 + x) * EYE / (EYE - .05), .5 + (.3 + y) * EYE / (EYE - .05)]); // its front face is 5 cm nearer
    for (const [x, y] of [[0, 0], [-1, -1], [1, -1], [-1, 1], [1, 1]]) for (const pic of [first, s]) { assert.ok(green(pic.at(...front(x * .044, y * .044))), `the block is not where it was: ${[x, y]} is ${pic.at(...front(x * .044, y * .044))}`); if (x) assert.ok(!green(pic.at(...front(x * .058, y * .058))), 'the block grew'); }
    await p.button('Undo'); assert.deepEqual((await p.source()).points, ROD, 'one undo does not bring the curve back'); await follows(p, ROD, 'after undo'); await p.button('Redo'); assert.deepEqual((await p.source()).points, got, 'redo'); await p.fine();
  } finally { await p.close(); }
});
test('picture: dragging the join itself moves both pieces, stays closed and smooth', async () => {
  const p = await open(await rodScene()); try {
    await select(p); const g = await p.grip(0, 3); await p.drag([g.x, g.y], [g.x + 30, g.y + 70]); const got = (await p.source()).points, by = [30 / p.per, -70 / p.per, 0], want = ROD.map((q, i) => i > 1 && i < 5 ? plus(q, by) : q);
    got.forEach((q, i) => near(q, want[i], 1.5 / p.per, `control point ${i}`)); const [a, b] = pieces(got); assert.ok(kink(a, b) < 1e-3, `an angle of ${kink(a, b)} at the join`); await follows(p, got, 'after moving the join'); await p.fine();
  } finally { await p.close(); }
});
test('picture: Escape in the middle of a drag, a drag out of the window and the arrow keys', async () => {
  const p = await open(await rodScene()); try {
    await select(p); let g = await p.grip(1, 1); await p.drag([g.x, g.y], [g.x, g.y - 90], { drop: false }); await wait(200); const moved = await p.grip(1, 1); assert.ok(Math.abs(moved.y - g.y + 90) < 3, `the handle does not follow the pointer while dragging: ${g.y} to ${moved.y}`);
    await p.press('Escape'); await p.mouse('mouseReleased', g.x, g.y - 90); await wait(300); assert.deepEqual((await p.source()).points, ROD, 'Escape did not put the curve back'); assert.ok(await p.js(`[...document.querySelectorAll('.sc-root button')].filter(b=>(b.getAttribute('aria-label')||b.textContent||'').trim().split(':')[0]==='Undo').every(b=>b.disabled||b.getAttribute('aria-disabled')==='true')`), 'the drag that was given up can be undone'); await follows(p, ROD, 'after Escape');
    if (!await p.js('document.querySelectorAll(".sc-over [data-grip^=curve]").length')) await select(p);
    await p.js(`document.querySelector('[data-grip="curve0.1"]').focus()`); await p.press('ArrowRight'); let k = (await p.source()).points; assert.ok(k[1][0] > ROD[1][0] && Math.abs(k[1][1] - ROD[1][1]) < 1e-4, `the right arrow moved the handle from ${ROD[1]} to ${k[1]}`); assert.deepEqual(k.filter((_, i) => i !== 1), ROD.filter((_, i) => i !== 1)); await p.press('ArrowUp'); assert.ok((await p.source()).points[1][1] > ROD[1][1], 'the up arrow does not raise the handle');
    g = await p.grip(1, 2); await p.drag([g.x, g.y], [g.x + 5000, g.y - 5000]); k = (await p.source()).points; assert.ok(k.flat().every(Number.isFinite), 'a far drag gave broken numbers'); assert.deepEqual([k[0], k[3], k[4], k[6]], [ROD[0], ROD[3], ROD[4], ROD[6]]); assert.ok(k[5][0] > ROD[5][0] && k[5][1] > ROD[5][1], 'the far drag did not take the handle along'); await p.fine();
  } finally { await p.close(); }
});
test('picture: a finger drags a handle on a phone at 2x', async () => {
  const p = await open(await rodScene(), { w: 390, h: 664, dpr: 2, touch: true }); try {
    // The rod may be wider than a narrow picture, so look for it along its own line
    const spots = Array.from({ length: 19 }, (_, i) => p.spot(bern(pieces(ROD)[i < 10 ? 0 : 1], (i % 10 + .5) / 10))), free = await p.bare(spots); let done = false;
    for (const [i, q] of spots.entries()) { if (!free[i] || q[0] < 10 || q[0] > 380) continue; for (const [type, l] of [['touchStart', [{ x: q[0], y: q[1] }]], ['touchEnd', []]]) await p.cmd('Input.dispatchTouchEvent', { type, touchPoints: l }); await wait(350); if (await p.js('document.querySelectorAll("[data-grip^=curve]").length') === 7) { done = true; break; } }
    assert.ok(done, 'a tap on the rod does not show its handles'); const g = await p.grip(0, 2); assert.ok(g.hit, 'the handle is covered'); await p.cmd('Input.dispatchTouchEvent', { type: 'touchStart', touchPoints: [{ x: g.x, y: g.y }] }); for (let i = 1; i <= 8; i++) { await p.cmd('Input.dispatchTouchEvent', { type: 'touchMove', touchPoints: [{ x: g.x - i, y: g.y + 5 * i }] }); await wait(15); } await p.cmd('Input.dispatchTouchEvent', { type: 'touchEnd', touchPoints: [] }); await wait(300);
    const got = (await p.source()).points; near(got[2], plus(ROD[2], [-8 / p.per, -40 / p.per, 0]), 1.5 / p.per, 'the handle under the finger'); near(got[4], plus(ROD[3], times(unit(minus(ROD[3], got[2])), .12)), 1.5 / p.per, 'the handle across the join'); const [a, b] = pieces(got); assert.ok(kink(a, b) < 1e-3, `an angle of ${kink(a, b)} at the join`); assert.deepEqual([got[0], got[3], got[6]], [ROD[0], ROD[3], ROD[6]]); await p.fine();
  } finally { await p.close(); }
});
test('picture: a turned, shrunk and shifted rod seen at an angle: the handle stays under the pointer', async () => {
  const { apply } = await need('model.mjs', 'apply'), eye = [.9, 1, 1.7], target = [0, .5, 0], T = [.1, .12, -.05], S = .8, turn = 30 * Math.PI / 180, world = ([x, y, z]) => plus([S * (x * Math.cos(turn) - y * Math.sin(turn)), S * (x * Math.sin(turn) + y * Math.cos(turn)), S * z], T);
  const scene = apply(await rodScene(), [{ op: 'set', id: 'camera', path: 'eye', value: eye }, { op: 'set', id: 'o1', path: 'transform.t', value: T }, { op: 'set', id: 'o1', path: 'transform.r', value: [0, 0, 30] }, { op: 'set', id: 'o1', path: 'transform.s', value: [S, S, S] }]).scene, p = await open(scene); try {
    const see = lens({ eye, target, fov: FOV }, p.box); await p.click(...see(world(bern(pieces(ROD)[0], .5)))); await p.until('document.querySelectorAll(".sc-over [data-grip^=curve]").length===7', 'seven handles on the turned rod', 5000);
    const g = await p.grip(1, 1), q = see(world(ROD[4])); assert.ok(Math.hypot(g.x - q[0], g.y - q[1]) < 1.5, `the handle is at ${[g.x, g.y]}, its point at ${q}`); await p.drag([g.x, g.y], [g.x + 25, g.y - 80]);
    const got = (await p.source()).points, to = see(world(got[4])); assert.ok(Math.hypot(to[0] - g.x - 25, to[1] - g.y + 80) < 1.5, `the dragged point is seen at ${to}, the pointer is at ${[g.x + 25, g.y - 80]}`); assert.ok(gap(got[4], ROD[4]) < .4, 'the point ran away in depth');
    assert.deepEqual([0, 1, 3, 5, 6].map((i) => got[i]), [0, 1, 3, 5, 6].map((i) => ROD[i]), 'other points moved'); const [a, b] = pieces(got); assert.ok(kink(a, b) < 1e-3, `an angle of ${kink(a, b)} at the join`);
    const s = await p.shot(), line = [a, b].flatMap((c) => Array.from({ length: 29 }, (_, i) => see(world(bern(c, (i + 1) / 30))))), free = await p.bare(line), l = line.filter((_, i) => free[i]), miss = l.filter((w) => !red(s.at(...w))); assert.ok(l.length > 45, `only ${l.length} places can be seen`); assert.equal(miss.length, 0, `${miss.length} of ${l.length} places on the turned curve are not the rod`); await p.fine();
  } finally { await p.close(); }
});
test('the lamp: its arm bends by the mouse, nothing else changes, and only the arm is sent to the graphics chip again', async () => {
  const M = await need('model.mjs', 'lamp', 'buildMeshes'), lamp = M.lamp(), arm = Object.values(lamp.objects).find((o) => o.kind === 'curve'), items = M.buildMeshes(lamp, 0).items, bytes = (m) => m.pos.byteLength + m.nor.byteLength + m.uv.byteLength + m.idx.byteLength, own = bytes(items.find((x) => x.id === arm.id).mesh), rest = items.filter((x) => x.mesh && x.id !== arm.id).reduce((s, x) => s + bytes(x.mesh), 0);
  // Where a point of the arm is in the world: its own place and its parents', turned about X, then Y, then Z
  const turn = (q, r) => { const [a, b, c] = r.map((v) => v * Math.PI / 180); let [x, y, z] = q; [y, z] = [y * Math.cos(a) - z * Math.sin(a), y * Math.sin(a) + z * Math.cos(a)]; [x, z] = [x * Math.cos(b) + z * Math.sin(b), z * Math.cos(b) - x * Math.sin(b)]; return [x * Math.cos(c) - y * Math.sin(c), x * Math.sin(c) + y * Math.cos(c), z]; };
  const inWorld = (q) => { for (let o = arm; o; o = lamp.objects[o.parent]) q = plus(turn(q.map((v, i) => v * o.transform.s[i]), o.transform.r), o.transform.t); return q; }, dots = [];
  const p = await open(lamp); try {
    const row = await p.js(`(()=>{const e=[...document.querySelectorAll('.sc-root [role=treeitem], .sc-root button')].find(e=>(e.getAttribute('aria-label')||e.textContent||'').trim().startsWith(${JSON.stringify(arm.name)})&&e.getBoundingClientRect().width>0);if(!e)return null;e.scrollIntoView({block:'nearest'});const b=e.getBoundingClientRect();return[b.x+Math.min(60,b.width/2),b.y+Math.min(12,b.height/2)]})()`); assert.ok(row, 'the arm is not in the list of things'); await p.click(...row); await p.until('document.querySelectorAll(".sc-over [data-grip^=curve]").length===4', 'four handles on the arm', 5000);
    const was = await p.all(); /* choosing the arm may step the camera back to show every handle, so go to the view of the file */ await p.button('Back to the first view'); await wait(1200); const see = lens(lamp.camera, p.box), onScreen = (l) => l.map((q) => see(inWorld(q))); onScreen(arm.source.points).forEach((q, k) => { dots.push(q); });
    for (let k = 0; k < 4; k++) { const h = await p.grip(0, k); assert.ok(Math.hypot(h.x - dots[k][0], h.y - dots[k][1]) < 2, `arm handle ${k} is at ${[h.x, h.y]}, a pinhole camera puts it at ${dots[k]}`); }
    const first = await p.shot(), g = await p.grip(0, 1); assert.ok(g.hit, 'the handle is covered'); await p.js('t.sent.length=0'); await p.drag([g.x, g.y], [g.x - 40, g.y - 20], { steps: 1 }); await wait(300); const now = await p.all(), sent = await p.js('t.sent'), sum = sent.reduce((s, v) => s + v, 0);
    assert.ok(gap(now.objects[arm.id].source.points[1], arm.source.points[1]) > .005, 'the arm did not bend'); for (const i of [0, 2, 3]) near(now.objects[arm.id].source.points[i], arm.source.points[i], 1e-5, `arm point ${i}`);
    for (const id of Object.keys(was.objects)) if (id !== arm.id) assert.deepEqual(now.objects[id], was.objects[id], `${was.objects[id].name} changed too`);
    const mine = items.find((x) => x.id === arm.id).mesh, sizes = (m) => [m.pos, m.nor, m.uv, m.idx].map((a) => a.byteLength), foreign = items.filter((x) => x.mesh && x.id !== arm.id).filter((x) => sizes(x.mesh).some((v) => sent.includes(v) && !sizes(mine).includes(v)));
    assert.deepEqual(foreign.map((x) => x.name), [], 'buffers the size of other objects were sent'); assert.ok(sum >= mine.pos.byteLength, `only ${sum} bytes were sent, the places of the arm's skin alone are ${mine.pos.byteLength}`);
    // The picture shows the new arm: where it now runs, clear of where it ran, the colour is another one; and where it was, too
    const second = await p.shot(), A = onScreen(Array.from({ length: 61 }, (_, i) => bern(arm.source.points, i / 60))), B = onScreen(Array.from({ length: 61 }, (_, i) => bern(now.objects[arm.id].source.points, i / 60))), clear = (l, o) => l.filter((q) => Math.min(...o.map((w) => Math.hypot(q[0] - w[0], q[1] - w[1]))) > 9), other = (q) => { const a = first.at(...q), b = second.at(...q); return Math.max(...a.map((v, i) => Math.abs(v - b[i]))) > 15; };
    for (const [what, l] of [['the new place', clear(B, A)], ['the old place', clear(A, B)]]) { const free = await p.bare(l), ok = l.filter((_, i) => free[i]); assert.ok(ok.length >= 8, `${what}: too little of the arm to judge`); assert.ok(ok.filter(other).length >= ok.length * .8, `${what} of the arm looks as before at ${ok.filter((q) => !other(q)).length} of ${ok.length} places`); }
    assert.ok(sum <= own * 2, `${sum} bytes were sent for an arm of ${own} bytes (everything else has ${rest}): ${sent}`); await p.fine();
  } finally { await p.close(); }
});
test('a corner made on purpose: dragging the far handle leaves it alone, moving the corner keeps its angle', async () => {
  const sharp = structuredClone(ROD); sharp[4] = [0, .65, 0]; const p = await open(await rodScene(sharp)); try {
    await follows(p, sharp, 'a corner'); await select(p); const g = await p.grip(1, 2); await p.drag([g.x, g.y], [g.x - 30, g.y + 30]); const k = (await p.source()).points; assert.deepEqual(k.filter((_, i) => i !== 5), sharp.filter((_, i) => i !== 5), 'other points moved'); assert.ok(gap(k[5], sharp[5]) > .02);
    const [a, b] = pieces(k), bend = kink(a, b); assert.ok(Math.abs(bend - Math.PI / 2) < 1e-6, `the corner has ${bend} radians`); const j = await p.grip(0, 3); await p.drag([j.x, j.y], [j.x + 30, j.y + 50]); const m = (await p.source()).points, [c, d] = pieces(m); near(m[3], plus(sharp[3], [30 / p.per, -50 / p.per, 0]), 1.5 / p.per, 'the corner'); assert.ok(Math.abs(kink(c, d) - Math.PI / 2) < 1e-3, `moving the corner bent it to ${kink(c, d)} radians`); await follows(p, m, 'after moving the corner'); await p.fine();
  } finally { await p.close(); }
});

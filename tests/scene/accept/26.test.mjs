// What has to be computed again after a change: only what depends on it, each thing once, also when two ways lead to it.
// A circle is refused, and the message names the way round.
// Run: node --test tests/scene/accept/26.test.mjs
// Runs are counted by this file's own functions; order, reach and circles are worked out here, not by the engine.
import test, { before, after } from 'node:test';
import assert from 'node:assert/strict';
import { createServer } from 'node:http';
import { registerHooks } from 'node:module';
import { spawn } from 'node:child_process';
import { mkdtemp, readFile, rm } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { dirname, extname, join, normalize, resolve } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { inflateSync } from 'node:zlib';

const root = resolve(dirname(fileURLToPath(import.meta.url)), '../../..');
async function need(name, ...wants) {
  let m; try { m = await import(join(root, 'scene', name)); } catch (e) { assert.fail(`scene/${name} is missing or does not load: ${e.message}`); }
  for (const w of wants) assert.equal(typeof m[w], 'function', `scene/${name} has no function ${w}`);
  return m;
}
const thrown = (f, what) => { try { f(); } catch (e) { return e; } assert.fail(what + ' was accepted'); };
const random = (seed) => () => (seed = seed * 48271 % 2147483647) / 2147483647;

// ---- 1. The graph itself
/** wires: {id: value} for an input, {id: [inputs, f]} for something computed. Every run is written down here. */
function counted(dag, wires) {
  const log = [], nodes = {};
  for (const [id, w] of Object.entries(wires)) nodes[id] = Array.isArray(w) ? { deps: w[0], run: (...x) => { log.push(id); return w[1](...x); } } : { value: w };
  const g = dag(nodes); for (const f of ['order', 'set', 'evaluate']) assert.equal(typeof g[f], 'function', `dag() gives no ${f}(), which this test calls`);
  return { g, take: () => log.splice(0), value: (id) => g.evaluate().values.get(id) };
}
const DIAMOND = () => ({ D: [['B', 'C'], (b, c) => b + c], B: [['A'], (a) => a * 2], C: [['A'], (a) => a * 3], A: 1, far: 5, other: [['far'], (x) => x + 1], after: [['D'], (d) => -d] });
/** The path must be a real circle of `deps`, told in one direction, with nothing in it that is not on the circle. */
function circle(e, deps, on, what) {
  assert.ok(e instanceof Error && !(e instanceof RangeError || e instanceof TypeError), `${what}: crashed instead of refusing: ${e}`); assert.ok(Array.isArray(e.path), `${what}: the error has no .path: ${e.message}`);
  const p = e.path.length > 1 && e.path[0] === e.path.at(-1) ? e.path.slice(0, -1) : [...e.path], turn = (a, b) => (deps[b] || []).includes(a);
  assert.equal(new Set(p).size, p.length, `${what}: something is twice in the path ${p}`); assert.ok(p.every((id) => on.includes(id)), `${what}: ${p} names something that is not on the circle ${on}`); assert.equal(p.length, on.length, `${what}: path ${p}`);
  const steps = p.map((id, i) => [id, p[(i + 1) % p.length]]); assert.ok(steps.every(([a, b]) => turn(a, b)) || steps.every(([a, b]) => turn(b, a)), `${what}: ${p} does not follow the arrows`);
  if (p.length < 20) for (const id of p) assert.ok(e.message.includes(id), `${what}: the message does not name ${id}: ${e.message}`);
}

test('26 diamond: the last entry, reached in two ways, is computed once, with both new inputs, and unrelated nodes are not touched', async () => {
  const { dag } = await need('graph.mjs', 'dag'), { g, take, value } = counted(dag, DIAMOND());
  g.evaluate(); assert.deepEqual(take().sort(), ['B', 'C', 'D', 'after', 'other'], 'first evaluation'); assert.equal(value('D'), 5);
  g.set('A', 10); const r = g.evaluate(), ran = take(); assert.deepEqual([...ran].sort(), ['B', 'C', 'D', 'after'], 'after changing A'); assert.ok(ran.indexOf('D') > Math.max(ran.indexOf('B'), ran.indexOf('C')), 'D ran before its inputs'); assert.equal(r.values.get('D'), 50); assert.equal(r.values.get('after'), -50); assert.equal(r.values.get('other'), 6);
  g.evaluate(); assert.deepEqual(take(), [], 'nothing changed, yet something ran');
  g.set('far', 6); g.evaluate(); assert.deepEqual(take(), ['other'], 'after changing the unrelated input'); g.evaluate(['A']); const again = take(); assert.deepEqual(again.filter((x) => x === 'B' || x === 'C').sort(), ['B', 'C'], 'evaluate([A]) must compute what reads A, once'); assert.ok(!again.includes('other') && new Set(again).size === again.length, 'evaluate([A]) ran ' + again);
});
test('26 the engine counts evaluations itself, and its counts are the true ones', async () => {
  const { dag } = await need('graph.mjs', 'dag'), { g, take } = counted(dag, DIAMOND()), sum = {}; assert.equal(typeof g.count, 'function', 'dag() has to count how often each entry was computed; there is no count(id)');
  for (let i = 0; i < 7; i++) { g.set(i % 3 ? 'A' : 'far', 100 + i); const said = g.evaluate().ran, ran = take(); assert.deepEqual([...said], ran, 'ran does not list what really ran'); for (const id of ran) sum[id] = (sum[id] || 0) + 1; }
  for (const id of ['B', 'C', 'D', 'after', 'other']) assert.equal(g.count(id), sum[id], id);
});
test('26 several inputs changed at once, and changed back, still run the shared node at most once', async () => {
  const { dag } = await need('graph.mjs', 'dag'), { g, take, value } = counted(dag, { a: 1, b: 2, x: [['a', 'b'], (a, b) => a * b], y: [['b', 'a'], (b, a) => b - a], z: [['x', 'y', 'a', 'x'], (x, y, a, x2) => [x, y, a, x2].join()], alone: [['b'], (b) => b] });
  g.evaluate(); take(); g.set('a', 3); g.set('b', 7); g.set('a', 4); g.evaluate(); const ran = take(); assert.deepEqual([...ran].sort(), ['alone', 'x', 'y', 'z']); assert.equal(value('z'), '28,3,4,28', 'values must arrive in the order of deps');
  g.set('a', 5); g.set('a', 4); g.evaluate(); const back = take(); assert.equal(new Set(back).size, back.length); assert.ok(!back.includes('alone')); assert.equal(value('z'), '28,3,4,28');
});
test('26 thirty diamonds in a row: 90 runs, not a billion', async () => {
  const { dag } = await need('graph.mjs', 'dag'), w = { n0: 1 }; for (let i = 0; i < 30; i++) { w['l' + i] = [['n' + i], (x) => x]; w['r' + i] = [['n' + i], (x) => x]; w['n' + (i + 1)] = [['l' + i, 'r' + i], (a, b) => { if (runs++ > 5000) throw new Error('too many runs'); return a + b; }]; }
  let runs = 0; const { g, take, value } = counted(dag, w); g.evaluate(); assert.equal(take().length, 90); assert.equal(value('n30'), 2 ** 30); g.set('n0', 3); assert.equal(g.evaluate().values.get('n30'), 3 * 2 ** 30); assert.equal(take().length, 90);
});
test('26 four hundred random graphs: valid order, exactly what follows from a change runs, once, and the values are right', async () => {
  const { dag } = await need('graph.mjs', 'dag'), r = random(26); let tried = 0, moved = 0;
  for (let n = 0; n < 400; n++) {
    const size = 3 + Math.floor(r() * 22), names = Array.from({ length: size }, (_, i) => 'k' + i), deps = {}, now = {}, wires = {};
    names.forEach((id, i) => { deps[id] = i < 2 || r() < .15 ? [] : names.slice(0, i).filter(() => r() < 2.2 / i); if (!deps[id].length) now[id] = Math.floor(r() * 1e6); });
    // Unlike inputs never give the same result, so nothing may be left out because "it came out the same"
    const f = (id) => (...x) => id + '(' + x.join() + ')', truth = (id, memo = {}) => memo[id] ??= deps[id].length ? f(id)(...deps[id].map((d) => truth(d, memo))) : now[id], hash = (id) => { const m = {}; return truth(id, m); };
    if (names.some((id) => hash(id).toString().length > 20000)) continue;
    for (const id of names.map((x) => [r(), x]).sort((a, b) => a[0] - b[0]).map((x) => x[1])) wires[id] = deps[id].length ? [deps[id], f(id)] : now[id];
    tried++; const { g, take } = counted(dag, wires), order = [...g.order()]; assert.deepEqual([...order].sort(), [...names].sort(), 'order() must name every node once'); for (const id of names) for (const d of deps[id]) assert.ok(order.indexOf(d) < order.indexOf(id), `graph ${n}: ${id} comes before its input ${d}`);
    g.evaluate(); take();
    for (let k = 0; k < 4; k++) {
      const touched = new Set(Object.keys(now).filter(() => r() < .4)); for (const id of touched) { now[id] += 1000000; g.set(id, now[id]); } const follow = new Set(touched); names.forEach((id) => { if (deps[id].some((d) => follow.has(d))) follow.add(id); });
      const got = g.evaluate(), ran = take(); moved += ran.length; assert.deepEqual([...ran].sort(), names.filter((id) => deps[id].length && follow.has(id)).sort(), `graph ${n}, change of ${[...touched]}`); for (const id of names) assert.equal(got.values.get(id), hash(id), `graph ${n}: value of ${id}`);
    }
  }
  assert.ok(tried > 300 && moved > 3000, `only ${tried} graphs and ${moved} runs were tried`);
});
test('26 circles are refused with exactly the offending path, before anything is computed', async () => {
  const { dag } = await need('graph.mjs', 'dag');
  const cases = [['itself', { a: ['a'], b: [] }, ['a']], ['two', { a: ['b'], b: ['a'] }, ['a', 'b']], ['three', { a: ['c'], b: ['a'], c: ['b'], d: [] }, ['a', 'b', 'c']],
    ['a circle at the end of a long way in', { p: ['q'], q: ['s'], s: ['t', 'z'], t: ['u'], u: ['s'], z: [], after: ['p', 'u'] }, ['s', 't', 'u']], ['a circle fed by, and feeding, good nodes', { in: [], x: ['in', 'y'], y: ['x'], out: ['y'], out2: ['out'] }, ['x', 'y']],
    ['a diamond closed into a circle', { A: ['D'], B: ['A'], D: ['B'], ok: [], ok2: ['ok'] }, ['A', 'B', 'D']]];
  for (const [what, deps, on] of cases) for (const ids of [Object.keys(deps), Object.keys(deps).reverse()]) { let ran = 0; circle(thrown(() => dag(Object.fromEntries(ids.map((id) => [id, deps[id].length ? { deps: deps[id], run: () => { ran++; } } : { value: 1 }]))), what), deps, on, what); assert.equal(ran, 0, what + ': something was computed'); }
  const two = { a: ['b'], b: ['a'], c: ['d'], d: ['c'] }, e = thrown(() => dag(Object.fromEntries(Object.entries(two).map(([k, d]) => [k, { deps: d, run: () => 0 }]))), 'two circles'); circle(e, two, e.path.includes('a') ? ['a', 'b'] : ['c', 'd'], 'two separate circles');
});
test('26 a good diamond is not taken for a circle; names like __proto__ and constructor are only names', async () => {
  const { dag } = await need('graph.mjs', 'dag'); counted(dag, DIAMOND()); const f = (a) => a + 1, run = [];
  const g = dag(new Map([['toString', { deps: ['__proto__'], run: (a) => { run.push('s'); return f(a); } }], ['__proto__', { value: 1 }], ['constructor', { deps: ['toString', '__proto__'], run: (a, b) => { run.push('c'); return a + b; } }], ['7', { deps: ['constructor'], run: f }]]));
  assert.equal(g.evaluate().values.get('7'), 4); g.set('__proto__', 5); assert.equal(g.evaluate().values.get('7'), 12); assert.deepEqual(run, ['s', 'c', 's', 'c']);
  circle(thrown(() => dag(new Map([['__proto__', { deps: ['constructor'], run: f }], ['constructor', { deps: ['__proto__'], run: f }]])), 'odd names'), Object.assign(Object.create(null), { ['__proto__']: ['constructor'], constructor: ['__proto__'] }), ['__proto__', 'constructor'], 'odd names');
});
test('26 twenty thousand nodes in a row and a circle of twenty thousand do not overflow', async () => {
  const { dag } = await need('graph.mjs', 'dag'), N = 20000, deps = {}; const make = (closed) => { const m = new Map(); for (let i = N - 1; i >= 0; i--) { const d = i ? ['c' + (i - 1)] : closed ? ['c' + (N - 1)] : null; if (d) deps['c' + i] = d; m.set('c' + i, d ? { deps: d, run: (x) => x + 1 } : { value: 0 }); } return m; };
  const g = dag(make(false)); assert.equal(g.evaluate().values.get('c' + (N - 1)), N - 1); g.set('c0', 5); assert.equal(g.evaluate().ran.length, N - 1); circle(thrown(() => dag(make(true)), 'a long circle'), deps, Array.from({ length: N }, (_, i) => 'c' + i), 'a long circle');
});
test('26 unknown inputs and unknown names are refused with a sentence, a computed node cannot be set', async () => {
  const { dag } = await need('graph.mjs', 'dag'); for (const [what, f] of [['a missing input', () => dag({ a: { deps: ['nowhere'], run: () => 1 } })], ['setting nothing', () => dag({ a: { value: 1 } }).set('nowhere', 1)], ['changing nothing', () => dag({ a: { value: 1 } }).evaluate(['nowhere'])]]) { const e = thrown(f, what); assert.ok(!(e instanceof TypeError || e instanceof RangeError), `${what} crashed: ${e}`); assert.match(e.message, /nowhere/, what); }
  const { g, value } = counted(dag, DIAMOND()); g.evaluate(); thrown(() => g.set('D', 99), 'setting a computed node'); assert.equal(value('D'), 5);
});
test('26 a step that fails leaves no wrong value behind: once repaired, everything after it is computed again', async () => {
  const { dag } = await need('graph.mjs', 'dag'), { g, take, value } = counted(dag, { A: 1, B: [['A'], (a) => { if (a < 0) throw new Error('no negative sizes'); return a * 2; }], C: [['A'], (a) => a * 3], D: [['C', 'B'], (c, b) => b + c], far: 1, other: [['far'], (x) => x] });
  g.evaluate(); take(); g.set('A', -1); assert.match(thrown(() => g.evaluate(), 'a failing step').message, /negative/); assert.ok(!take().includes('other')); assert.match(thrown(() => g.evaluate(), 'the same failing step, asked again').message, /negative/); take(); g.set('A', 4); const r = g.evaluate(), ran = take(); assert.equal(r.values.get('D'), 20); assert.equal(ran.filter((x) => x === 'D').length, 1); assert.ok(!ran.includes('other')); assert.equal(value('D'), 20);
});

// ---- 2. The scene is evaluated through it
// The real geometry calls are counted from outside, so that the engine's own count() and ran are never the only witness:
// model.mjs gets the real bsp.mjs and mesh.mjs, each behind a thin layer that writes down every call.
const WATCHED = { 'bsp.mjs': ['union', 'subtract', 'intersect'], 'mesh.mjs': ['box', 'sphere'] };
const layer = (file, real) => `import * as real from '${real}'; export * from '${real}'; const log = globalThis.calls26 ||= [];\n` + WATCHED[file].map((f) => `export const ${f} = (...x) => { log.push('${f}'); return real.${f}(...x); };`).join('\n');
registerHooks({
  resolve(name, context, follow) { const f = name.replace('./', ''); return WATCHED[f] && context.parentURL?.endsWith('/model.mjs?counted26') ? { url: pathToFileURL(join(root, 'scene', f)).href + '?layer26', format: 'module', shortCircuit: true } : follow(name, context); },
  load(url, context, follow) { return url.endsWith('?layer26') ? { format: 'module', source: layer(url.slice(url.lastIndexOf('/') + 1, url.indexOf('?')), url.slice(0, url.indexOf('?'))), shortCircuit: true } : follow(url, context); },
});
const calls = () => { const n = {}; for (const f of (globalThis.calls26 || []).splice(0)) n[f] = (n[f] || 0) + 1; return n; };
const box = (w, h, d) => ({ shape: 'box', w, h, d }), at = (t) => ({ t, r: [0, 0, 0], s: [1, 1, 1] });
/** o1 a group with a cut o4 = plate o2 without hole o3; o5 a ball in the same group; o6 a ball that belongs to nothing. */
async function cutScene() {
  const M = await need('model.mjs', 'emptyScene', 'apply'), s = M.apply(M.emptyScene('Cut'), [
    { op: 'add', type: 'material', id: 'm1', value: { name: 'Red', color: [.8, .05, .05], metal: 0, rough: 1 } }, { op: 'add', type: 'material', id: 'm2', value: { name: 'Green', color: [.05, .7, .05], metal: 0, rough: 1 } },
    { op: 'add', type: 'object', id: 'o1', value: { name: 'Frame', kind: 'group' } }, { op: 'add', type: 'object', id: 'o2', value: { name: 'Plate', kind: 'mesh', parent: 'o1', mat: 'm1', transform: at([0, .3, 0]), source: box(1.6, .8, .2) } },
    { op: 'add', type: 'object', id: 'o3', value: { name: 'Hole', kind: 'mesh', parent: 'o1', mat: 'm1', transform: at([-.4, .3, 0]), source: box(.4, .4, .6) } }, { op: 'csg', id: 'o4', how: 'subtract', a: 'o2', b: 'o3', name: 'Window' },
    { op: 'add', type: 'object', id: 'o5', value: { name: 'Green ball', kind: 'mesh', parent: 'o1', mat: 'm2', transform: at([-.5, -.6, 0]), source: { shape: 'sphere', radius: .25, segs: 96 } } },
    { op: 'add', type: 'object', id: 'o6', value: { name: 'Lone ball', kind: 'mesh', mat: 'm2', transform: at([.5, -.6, 0]), source: { shape: 'sphere', radius: .25, segs: 96 } } },
    { op: 'add', type: 'light', id: 'l1', value: { name: 'Sun', type: 'sun', dir: [0, -.3, -1], intensity: 3 } },
    { op: 'set', id: 'camera', path: 'eye', value: [0, 0, 3] }, { op: 'set', id: 'camera', path: 'target', value: [0, 0, 0] }, { op: 'set', id: 'camera', path: 'fov', value: 40 }]).scene;
  return { M, s };
}
const set = (id, path, value) => ({ op: 'set', id, path, value }), item = (b, id) => b.items.find((x) => x.id === id), volume = (m) => { let v = 0; for (let i = 0; i < m.idx.length; i += 3) { const [a, b, c] = [0, 1, 2].map((k) => m.pos.subarray(m.idx[i + k] * 3, m.idx[i + k] * 3 + 3)); v += (a[0] * (b[1] * c[2] - b[2] * c[1]) + a[1] * (b[2] * c[0] - b[0] * c[2]) + a[2] * (b[0] * c[1] - b[1] * c[0])) / 6; } return v; };
const near = (a, b, e, what) => assert.ok(Math.abs(a - b) <= e, `${what}: ${a}, expected ${b}`);

test('26 scene: a cut whose two shapes change together is computed once, everything unrelated keeps the very same mesh', async () => {
  const { M, s } = await cutScene(); await need('model.mjs', 'buildMeshes', 'meshBuilder'); const b = M.meshBuilder(), one = M.buildMeshes(s, 0, b), n = (id) => b.count('mesh:' + id), had = Object.fromEntries(['o2', 'o3', 'o4', 'o5', 'o6'].map((k) => [k, n(k)])); near(volume(item(one, 'o4').mesh), (1.6 * .8 - .16) * .2, 1e-5, 'volume of the plate with a hole');
  // Four of the cut's inputs change at once: size and place of both shapes
  const r = M.apply(s, [set('o2', 'source.w', 1.8), set('o3', 'source.w', .2), set('o3', 'transform.t', [.3, .3, 0]), set('o2', 'transform.t', [.05, .3, 0])]).scene, two = M.buildMeshes(r, 0, b);
  assert.deepEqual(Object.keys(had).map((k) => n(k) - had[k]), [1, 1, 1, 0, 0], 'meshes computed for plate, hole, cut, ball, lone ball'); near(volume(item(two, 'o4').mesh), (1.8 * .8 - .08) * .2, 1e-5, 'volume after the change'); for (const id of ['o5', 'o6']) assert.equal(item(two, id).mesh, item(one, id).mesh, id + ' got a new mesh');
  assert.equal(M.buildMeshes(r, 0, b).ran.length, 0, 'building the same scene again computed something');
});
test('26 scene: the geometry work itself, counted from outside: one cut, two boxes, no ball; a cut of a cut runs each cut once', async () => {
  const { s } = await cutScene(), M = await need('model.mjs?counted26', 'apply', 'meshBuilder', 'buildMeshes'), b = M.meshBuilder(); calls();
  const change = (from, edits) => { const scene = M.apply(from, edits).scene; calls(); const built = M.buildMeshes(scene, 0, b); return { scene, built, did: calls() }; };
  M.buildMeshes(s, 0, b); assert.deepEqual(calls(), { box: 2, subtract: 1, sphere: 2 }, 'the first build'); M.buildMeshes(s, 0, b); assert.deepEqual(calls(), {}, 'the same scene again');
  const one = change(s, [set('o2', 'source.w', 1.8), set('o3', 'source.w', .2), set('o3', 'transform.t', [.3, .3, 0]), set('o2', 'transform.t', [.05, .3, 0])]); assert.deepEqual(one.did, { box: 2, subtract: 1 }, 'both shapes changed in size and place');
  assert.deepEqual(change(one.scene, [set('o5', 'source.radius', .2)]).did, { sphere: 1 }, 'only the green ball changed'); const back = M.buildMeshes(one.scene, 0, b); calls();
  // Adding and taking away something unrelated changes the graph itself; what was there must still not be made again
  const more = change(one.scene, [{ op: 'add', type: 'object', id: 'o7', value: { name: 'Second hole', kind: 'mesh', parent: 'o1', mat: 'm1', transform: at([-.4, .3, 0]), source: box(.1, .5, .6) } }]); assert.deepEqual(more.did, { box: 1 }, 'a box was added'); for (const i of back.items) assert.ok(item(more.built, i.id).mesh === i.mesh, i.name + ' was made again because a box was added');
  const twice = change(more.scene, [{ op: 'csg', id: 'o8', how: 'subtract', a: 'o4', b: 'o7', name: 'Two windows' }]); assert.deepEqual(twice.did, { subtract: 1 }, 'a cut of a cut'); near(volume(item(twice.built, 'o8').mesh), (1.8 * .8 - .2 * .4 - .1 * .5) * .2, 1e-5, 'volume with two holes');
  // Plate and second hole change: the inner cut once, the outer cut once, though the change reaches the outer one by two ways
  const last = change(twice.scene, [set('o2', 'source.d', .1), set('o7', 'source.h', .3)]); assert.deepEqual(last.did, { box: 2, subtract: 2 }, 'plate and second hole changed'); near(volume(item(last.built, 'o8').mesh), (1.8 * .8 - .2 * .4 - .1 * .3) * .1, 1e-5, 'volume of the thinner plate');
});
test('26 scene: moving, looking, colouring and naming rebuild no mesh; moving a group reaches all in it and nothing else', async () => {
  const { M, s } = await cutScene(), b = M.meshBuilder(), one = M.buildMeshes(s, 0, b), look = (edits, what) => { const x = M.buildMeshes(M.apply(s, edits).scene, 0, b); for (const i of one.items) assert.equal(item(x, i.id).mesh, i.mesh, `${what} rebuilt the mesh of ${i.name}`); return x; };
  const g = look([set('o1', 'transform.t', [1, 2, 3])], 'moving the group'); for (const [id, d] of [['o4', [1, 2, 3]], ['o5', [1, 2, 3]], ['o6', [0, 0, 0]]]) for (let k = 0; k < 3; k++) near(item(g, id).matrix[12 + k] - item(one, id).matrix[12 + k], d[k], 1e-6, `${id} moved along ${'xyz'[k]}`); assert.ok(!g.ran.some((x) => /o6$/.test(x)), 'the lone ball was computed again: ' + g.ran);
  look([set('camera', 'fov', 50)], 'the camera'); look([set('m1', 'color', [0, 0, 1])], 'a colour'); look([set('o5', 'name', 'Other')], 'a name'); look([set('l1', 'intensity', 1)], 'a light'); look([set('o6', 'visible', false), set('o6', 'visible', true)], 'hiding and showing');
});
test('26 scene: after 150 random edits, undos and times the kept result is the same as computing everything afresh', async () => {
  const { M, s } = await cutScene(); await need('model.mjs', 'history'); const r = random(77), b = M.meshBuilder(), h = M.history(M.apply(s, [{ op: 'keyframe', id: 'o3', path: 'transform.t.0', t: 0, value: -.4 }, { op: 'keyframe', id: 'o3', path: 'transform.t.0', t: 2, value: .4 }]).scene), v = () => Math.round((.1 + r()) * 100) / 100; let done = 0;
  const plain = (x) => x.items.map((i) => [i.id, i.name, [...i.matrix], i.mats, [...i.mesh.pos], [...i.mesh.nor], [...i.mesh.idx], i.mesh.groups]);
  for (let k = 0; k < 150; k++) {
    const o = Object.keys(h.scene().objects), id = o[Math.floor(r() * o.length)], what = Math.floor(r() * 8);
    try { if (what === 0) h.undo(); else if (what === 1) h.redo(); else h.apply(what === 2 ? [set(id, 'transform.t', [v() - .5, v(), v() / 9])] : what === 3 ? [set('o2', 'source.w', v() + .5)] : what === 4 ? [set('o3', 'source.h', v())] : what === 5 ? [set(id, 'visible', r() < .8)] : what === 6 ? [{ op: 'add', type: 'object', value: { name: 'n' + k, kind: 'mesh', parent: 'o1', source: box(v(), v(), v()) } }] : [{ op: 'remove', id: r() < .9 && o.length > 6 ? o.at(-1) : 'o5' }]); done++; } catch (e) { if (e instanceof TypeError) throw e; }
    const t = Math.round(r() * 20) / 10, kept = b.build(h.scene(), t), all = M.buildMeshes(h.scene(), t); assert.deepEqual(plain(kept), plain(all), `step ${k} at ${t} s`); assert.deepEqual(kept.errors, all.errors, `errors at step ${k}`);
  }
  assert.ok(done > 100, `only ${done} of 150 random edits were possible`);
});
test('26 scene: playing the lamp moves its hinge without building one mesh again', async () => {
  const M = await need('model.mjs', 'lamp', 'meshBuilder', 'buildMeshes'), lamp = M.lamp(), b = M.meshBuilder(), a = M.buildMeshes(lamp, 0, b); let moved = 0; for (const t of [.3, 1, 2, 0]) { const x = M.buildMeshes(lamp, t, b); for (const i of a.items) assert.equal(item(x, i.id).mesh || item(x, i.id).points, i.mesh || i.points, `${i.name} was built again at ${t} s`); if (t === 1) moved = x.items.filter((i) => i.matrix.some((v, k) => Math.abs(v - item(a, i.id).matrix[k]) > 1e-6)).length; } assert.ok(moved > 0 && moved < a.items.length, `${moved} of ${a.items.length} things move`);
});

// ---- 3. Circles a person, a file or a model can ask for
const groups = async (list) => { const M = await need('model.mjs', 'emptyScene', 'apply'); return { M, s: M.apply(M.emptyScene('G'), list.map(([id, name, parent]) => ({ op: 'add', type: 'object', id, value: { name, kind: 'group', parent } }))).scene }; };
/** The circle `on` (each inside the next, the last inside the first) must be told step by step, by ids or by names, one way round or the other. */
const tells = (words, s, on) => { const name = Object.fromEntries(on.flatMap((id) => [[id, id], [s.objects[id].name, id]])), said = [...words.matchAll(/[A-Za-z]+\d*/g)].map((m) => name[m[0]]).filter(Boolean).filter((x, i, l) => x !== l[i - 1]), n = on.length;
  return said.some((_, i) => i + n <= said.length && [1, n - 1].some((way) => { const k = on.indexOf(said[i]); return said.slice(i, i + n).every((x, j) => x === on[(k + j * way) % n]); })); };
/** Refused, and the circle itself is told in the message and, where there is a .path, exactly there too. */
function told(e, s, on, what) { assert.ok(!(e instanceof RangeError || e instanceof TypeError), `${what} crashed: ${e}`); assert.ok(tells(e.message, s, on), `${what}: the refusal does not tell the circle ${on.join(' → ')}. It says: ${e.message}`); if (e.path) circle(e, Object.fromEntries(on.map((id, i) => [id, [on[(i + 1) % on.length]]])), on, what); }
test('26 scene circles: a group put into itself or into what is in it is refused with the path, and nothing changes', async () => {
  const { M, s } = await groups([['o1', 'Outer', null], ['o2', 'Middle', 'o1'], ['o3', 'Inner', 'o2'], ['o4', 'Free', null]]), text = JSON.stringify(s);
  for (const [id, to, on] of [['o1', 'o3', ['o1', 'o3', 'o2']], ['o1', 'o2', ['o1', 'o2']], ['o2', 'o2', ['o2']]]) told(thrown(() => M.apply(s, [set('o4', 'name', 'Changed'), set(id, 'parent', to)]), `${id} into ${to}`), s, on, `${id} into ${to}`);
  assert.equal(JSON.stringify(s), text); assert.equal(M.apply(s, [set('o4', 'parent', 'o3')]).scene.objects.o4.parent, 'o3', 'a good move was refused'); assert.equal(M.apply(s, [set('o3', 'parent', null), set('o1', 'parent', 'o3')]).scene.objects.o1.parent, 'o3', 'turning a chain round in the right order was refused');
  // With three in a circle every order is right one way round; four and fifty tell a true path from a mere list of members
  const four = await groups([['o1', 'North', null], ['o3', 'East', 'o1'], ['o2', 'South', 'o3'], ['o4', 'West', 'o2']]); told(thrown(() => M.apply(four.s, [set('o1', 'parent', 'o4')]), 'North into West'), four.s, ['o1', 'o4', 'o2', 'o3'], 'North into West');
  const ids = Array.from({ length: 50 }, (_, i) => 'o' + (i * 7 % 50 + 1)), deep = await groups(ids.map((id, i) => [id, 'Box' + id.slice(1), i ? ids[i - 1] : null])); told(thrown(() => M.apply(deep.s, [set(ids[0], 'parent', ids[49])]), 'fifty in a circle'), deep.s, [ids[0], ...ids.slice(1).reverse()], 'fifty in a circle');
});
test('26 scene circles: the path is right also when the group already holds other things (older ids first, scene opened again)', async () => {
  const { M, s } = await groups([['o3', 'Inner', null], ['o2', 'Outer', null], ['o1', 'Knob', null]]), t = M.load(M.save(M.apply(s, [set('o1', 'parent', 'o2'), set('o3', 'parent', 'o2')]).scene)); // Knob and Inner are in Outer
  const raw = JSON.parse(M.save(t)), wish = JSON.stringify({ edits: [set('o2', 'parent', 'o3')] }), wrong = []; raw.objects.o2.parent = 'o3'; await need('model.mjs', 'parseEdits');
  for (const [what, refuse] of [['an edit', () => thrown(() => M.apply(t, [set('o2', 'parent', 'o3')]), 'Outer into Inner')], ['a file', () => thrown(() => M.load(JSON.stringify(raw)), 'a file with Outer in Inner')], ['a model', () => { const r = M.parseEdits(wish, t); assert.equal(r.rejected.length, 1, 'the model was not refused'); return new Error(r.rejected[0].why); }]]) try { told(refuse(), t, ['o2', 'o3'], what); } catch (e) { wrong.push(e.message); }
  assert.deepEqual(wrong, [], 'Outer into Inner, with a knob in Outer');
});
test('26 scene circles: a file with a circle of groups, or of cuts, is refused with the path', async () => {
  const { M, s } = await groups([['o1', 'One', null], ['o2', 'Two', 'o1'], ['o3', 'Three', 'o2']]), raw = JSON.parse(M.save(s)); raw.objects.o1.parent = 'o3'; told(thrown(() => M.load(JSON.stringify(raw)), 'a file with a circle'), s, ['o1', 'o3', 'o2'], 'a file with a circle');
  const c = await cutScene(), bad = JSON.parse(M.save(c.s)); bad.objects.o4.source.a = 'o4'; const e = thrown(() => M.load(JSON.stringify(bad)), 'a cut made of itself'); assert.ok(!(e instanceof RangeError || e instanceof TypeError), 'a cut made of itself crashed: ' + e); assert.match(e.message, /o4|Window/, 'the refusal does not name the cut: ' + e.message);
  // Two cuts, each made of the other: o1 = o2 - o3, o2 = o1 - o4
  const two = M.apply(M.emptyScene('Cuts'), [...['o2', 'o3', 'o4', 'o5'].map((id, i) => ({ op: 'add', type: 'object', id, value: { name: 'Part' + i, kind: 'mesh', transform: at([i / 9, 0, 0]), source: box(1, 1, 1) } })), { op: 'csg', id: 'o1', how: 'subtract', a: 'o2', b: 'o3', name: 'First' }]).scene, loop = JSON.parse(M.save(two));
  loop.objects.o2 = { ...loop.objects.o1, id: 'o2', name: 'Second', parent: 'o1', source: { ...loop.objects.o1.source, a: 'o1', b: 'o4' } }; loop.objects.o1.parent = 'o2'; loop.objects.o4.parent = 'o2'; told(thrown(() => M.load(JSON.stringify(loop)), 'two cuts made of each other'), { objects: loop.objects }, ['o1', 'o2'], 'two cuts made of each other');
});
test('26 scene circles: the builder never hangs on an unchecked circle, it refuses with the path', async () => {
  const { M, s } = await cutScene(), raw = JSON.parse(M.save(s)); raw.objects.o1.parent = 'o4'; const e = thrown(() => M.buildMeshes(raw, 0), 'building a circle'); assert.ok(!(e instanceof RangeError || e instanceof TypeError), 'building a circle crashed: ' + e); assert.ok(Array.isArray(e.path), 'no path: ' + e.message); assert.deepEqual([...new Set(e.path.map((x) => /o\d+/.exec(x)?.[0]))].sort(), ['o1', 'o4'], 'the path names something else: ' + e.path);
});
test('26 scene circles: a model that asks for one is refused with the path, its other edits stay usable', async () => {
  const { M, s } = await groups([['o1', 'Outer', null], ['o2', 'Middle', 'o1'], ['o3', 'Inner', 'o2'], ['o4', 'Free', null]]); await need('model.mjs', 'parseEdits'); const r = M.parseEdits(JSON.stringify({ edits: [set('o1', 'parent', 'o3'), set('o4', 'name', 'Shelf')] }), s); assert.equal(r.accepted.length, 1, JSON.stringify(r)); assert.equal(r.rejected.length, 1); told(new Error(r.rejected[0].why), s, ['o1', 'o3', 'o2'], 'the model');
});

// ---- 4. A person in the workspace, in real pixels
const PAGE = `<!doctype html><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><link rel=stylesheet href=/scene/scene.css><style>html,body{margin:0;height:100%}body{--bg:#fbf8f1;--side:#f0eadd;--card:#fff;--text:#1e2126;--muted:#5b5f67;--line:#1e212617;--accent:#ffc53d;--on-accent:#1b1d21;--focus:#00798f;--ok:#1d6b45;--wait:#7a5200;--problem:#a92b26;--accent-edge:#8a5f00}#root{height:100vh}.bare .sc-over{visibility:hidden}</style><div id=root></div><script type=module>
const t=window.t={errors:[],sent:0,reply:''};addEventListener('error',e=>t.errors.push(String(e.message)));addEventListener('unhandledrejection',e=>t.errors.push(String(e.reason&&e.reason.stack||e.reason)));
const f=WebGL2RenderingContext.prototype,was=f.bufferData;f.bufferData=function(k,d,...r){t.sent+=typeof d==='number'?d:d?d.byteLength:0;return was.call(this,k,d,...r)};const sub=f.bufferSubData;f.bufferSubData=function(k,o,d,...r){t.sent+=d.byteLength;return sub.call(this,k,o,d,...r)};
try{const {openScene}=await import('/scene/ui.mjs'),M=await import('/scene/model.mjs');t.scene=()=>JSON.parse(M.save(t.ui.getScene()));
t.ui=openScene(document.getElementById('root'),{scene:M.load(await(await fetch('/given.json')).text()),save:async()=>({revision:1}),askModel:async()=>t.reply,exportFile:async()=>null,importFile:async()=>null,artifactTexture:async()=>null,quality:'auto'});t.ready=true}catch(e){t.errors.push(String(e.stack||e))}</script>`;
const wait = (ms) => new Promise((r) => setTimeout(r, ms));
let server, child, home, socket, base, given = '', next = 0, trouble = null; const waiting = new Map();
const send = (method, params = {}, sessionId) => new Promise((yes, no) => { const id = ++next; waiting.set(id, [yes, no]); socket.send(JSON.stringify({ id, method, params, sessionId })); });
before(async () => {
  try {
    server = createServer(async (q, a) => { const p = normalize(new URL(q.url, 'http://x').pathname); if (p === '/') { a.writeHead(200, { 'content-type': 'text/html' }); return a.end(PAGE); } if (p === '/given.json') return a.end(given); const js = { 'content-type': 'text/javascript', 'cache-control': 'no-store' }, w = /^\/layer\/(\w+\.mjs)$/.exec(p)?.[1]; if (WATCHED[w]) { a.writeHead(200, js); return a.end(layer(w, '/scene/' + w)); }
      if (p === '/scene/model.mjs') { a.writeHead(200, js); return a.end((await readFile(join(root, p), 'utf8')).replace(/(from\s*['"])\.\/(bsp|mesh)\.mjs/g, '$1/layer/$2.mjs')); } try { if (!/^\/scene\/[\w.]+$/.test(p)) throw 0; const b = await readFile(join(root, p)); a.writeHead(200, { 'content-type': { '.mjs': 'text/javascript', '.css': 'text/css' }[extname(p)] || 'application/octet-stream', 'cache-control': 'no-store' }); a.end(b); } catch { a.writeHead(404); a.end(); } });
    await new Promise((r) => server.listen(0, '127.0.0.1', r)); base = `http://127.0.0.1:${server.address().port}/`; home = await mkdtemp(join(tmpdir(), 'denbox-accept26-'));
    child = spawn(process.env.CHROME || '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', ['--headless=new', '--use-mock-keychain', '--password-store=basic', '--remote-debugging-port=0', '--user-data-dir=' + home, '--no-first-run', '--no-default-browser-check', '--disable-extensions', '--disable-background-networking', '--disable-component-update', '--disable-sync', '--mute-audio', '--window-size=1280,800', 'about:blank'], { stdio: ['ignore', 'ignore', 'pipe'] });
    const ws = await new Promise((yes, no) => { let s = ''; child.stderr.on('data', (d) => { s += d; const m = /ws:\/\/\S+/.exec(s); if (m) yes(m[0]); }); child.once('error', no); child.once('exit', () => no(new Error('Chrome ended: ' + s.slice(-300)))); setTimeout(() => no(new Error('Chrome did not answer in 30 s')), 30000).unref(); });
    socket = new WebSocket(ws); await new Promise((yes, no) => { socket.onopen = yes; socket.onerror = no; });
    socket.onmessage = (e) => { const m = JSON.parse(e.data), w = m.id && waiting.get(m.id); if (!w) return; waiting.delete(m.id); m.error ? w[1](new Error(m.error.message)) : w[0](m.result); };
  } catch (e) { trouble = e; }
});
after(async () => {
  socket?.close(); if (child && child.exitCode === null) { const gone = new Promise((r) => child.once('exit', r)); child.kill('SIGTERM'); await Promise.race([gone, wait(4000)]); if (child.exitCode === null && child.signalCode === null) child.kill('SIGKILL'); }
  if (home?.includes('denbox-accept26-')) await rm(home, { recursive: true, force: true, maxRetries: 5, retryDelay: 200 }).catch(() => {}); server?.closeAllConnections(); server?.close();
});
function decode(b) { // 8-bit RGB or RGBA PNG
  let o = 8, w = 0, h = 0, n = 0; const parts = []; while (o < b.length) { const l = b.readUInt32BE(o), k = b.toString('latin1', o + 4, o + 8), d = b.subarray(o + 8, o + 8 + l); if (k === 'IHDR') { w = d.readUInt32BE(0); h = d.readUInt32BE(4); assert.equal(d[8], 8); n = d[9] === 6 ? 4 : d[9] === 2 ? 3 : assert.fail('PNG colour type ' + d[9]); } if (k === 'IDAT') parts.push(d); o += l + 12; }
  const raw = inflateSync(Buffer.concat(parts)), row = w * n, out = Buffer.alloc(row * h);
  for (let y = 0; y < h; y++) { const kind = raw[y * (row + 1)]; for (let x = 0; x < row; x++) { const v = raw[y * (row + 1) + 1 + x], a = x >= n ? out[y * row + x - n] : 0, u = y ? out[(y - 1) * row + x] : 0, c = x >= n && y ? out[(y - 1) * row + x - n] : 0, q = a + u - c, pa = Math.abs(q - a), pb = Math.abs(q - u), pc = Math.abs(q - c); out[y * row + x] = v + (kind === 0 ? 0 : kind === 1 ? a : kind === 2 ? u : kind === 3 ? a + u >> 1 : pa <= pb && pa <= pc ? a : pb <= pc ? u : c); } }
  return (x, y) => { const i = Math.round(y) * row + Math.round(x) * n; return [out[i], out[i + 1], out[i + 2]]; };
}
async function open(scene) {
  if (trouble) assert.fail('No browser for the workspace rows: ' + trouble.message);
  const { save } = await need('model.mjs', 'save'); given = save(scene);
  const { targetId } = await send('Target.createTarget', { url: 'about:blank' }), { sessionId } = await send('Target.attachToTarget', { targetId, flatten: true }), cmd = (m, p) => send(m, p, sessionId);
  await cmd('Page.enable'); await cmd('Runtime.enable'); await cmd('Emulation.setDeviceMetricsOverride', { width: 1280, height: 800, deviceScaleFactor: 1, mobile: false });
  const js = async (code) => { const r = await cmd('Runtime.evaluate', { expression: code, awaitPromise: true, returnByValue: true }); if (r.exceptionDetails) throw new Error(r.exceptionDetails.exception?.description || r.exceptionDetails.text); return r.result.value; };
  const until = async (code, what, ms = 30000) => { const end = Date.now() + ms; for (;;) { const v = await js(code); if (v) return v; const e = await js('window.t?t.errors:[]'); if (e.length) assert.fail(`the workspace reported: ${e.join(' | ')}`); if (Date.now() > end) assert.fail('Waited in vain for ' + what); await wait(50); } };
  const p = {
    js, until, cmd, scene: () => js('t.scene()'), close: () => send('Target.closeTarget', { targetId }), async fine() { assert.deepEqual(await js('t.errors'), [], 'the workspace reported errors'); },
    async clickAt(x, y) { for (const [type, buttons] of [['mouseMoved', 0], ['mousePressed', 1], ['mouseReleased', 0]]) await cmd('Input.dispatchMouseEvent', { type, x, y, button: type === 'mouseMoved' ? 'none' : 'left', buttons, clickCount: type === 'mouseMoved' ? 0 : 1 }); await wait(250); },
    /** Clicks a visible control by its accessible name, only if it can really be hit. */
    async click(name, sel = 'button,[role=tab]') { const r = await js(`(()=>{const own=e=>(e.getAttribute('aria-label')||e.labels?.[0]?.textContent||e.textContent||'').trim(),l=[...document.querySelectorAll('.sc-root :is(${sel})')].filter(e=>e.getBoundingClientRect().width>0),e=l.find(e=>own(e)===${JSON.stringify(name)})||l.find(e=>own(e).startsWith(${JSON.stringify(name)}));if(!e)return null;e.scrollIntoView({block:'nearest'});const b=e.getBoundingClientRect(),x=b.x+b.width/2,y=b.y+b.height/2,h=document.elementFromPoint(x,y);return{x,y,off:!!e.disabled,hit:!!h&&(e===h||e.contains(h)||h.contains(e))}})()`); assert.ok(r, `there is no control called ${name}`); assert.ok(!r.off, `${name} is switched off`); assert.ok(r.hit, `${name} is covered`); await p.clickAt(r.x, r.y); },
    async shot() { await js('document.body.classList.add("bare")'); await wait(700); const grid = []; for (let y = 20; y < 800; y += 40) for (let x = 20; x < 1280; x += 40) grid.push([x, y]);
      // The picture refines itself for a while after a change, longer when the machine is busy: judged only once two pictures in a row agree (or as it is after 15 s)
      const take = async () => decode(Buffer.from((await cmd('Page.captureScreenshot', { format: 'png' })).data, 'base64')), end = Date.now() + 15000; let was = await take(), now;
      for (;;) { await wait(300); now = await take(); if (Date.now() > end || grid.every((g) => { const a = was(...g), b = now(...g); return a.every((v, i) => Math.abs(v - b[i]) <= 2); })) break; was = now; }
      await js('document.body.classList.remove("bare")'); return now; },
  };
  await cmd('Page.navigate', { url: base }); await until('!!(window.t&&t.ready)', 'the workspace'); await until('document.querySelector(".sc-root")?.dataset.ready==="1"', 'the first picture'); await wait(400); return p;
}
test('26 picture: moving the hole recomputes and resends the window only; the hole moves, the balls keep their pixels, undo brings it back', async () => {
  const { M, s } = await cutScene(), ball = item(M.buildMeshes(s, 0), 'o6').mesh, heavy = ball.pos.byteLength + ball.nor.byteLength + ball.idx.byteLength, p = await open(s);
  try {
    // High quality replaces the picture by a ray traced one some time after it stands still; before and after must be the same kind of picture
    assert.ok(!/Ray trac/.test(await p.js("document.querySelector('.sc-hud')?.textContent||''")), 'ray tracing is on: the two pictures could not be compared');
    // A pinhole camera 3 m in front of z = 0, the front of the plate is at z = .1
    const b = await p.js("(()=>{const b=document.querySelector('.sc-picture').getBoundingClientRect();return[b.x,b.y,b.width,b.height]})()"), spot = (x, y, z = 0) => { const k = b[3] / (2 * (3 - z) * Math.tan(20 * Math.PI / 180)); return [b[0] + b[2] / 2 + x * k, b[1] + b[3] / 2 - y * k]; };
    const red = ([r, g, bl]) => r > 60 && r > g * 1.7 && r > bl * 1.7, green = ([r, g, bl]) => g > 40 && g > r * 1.5 && g > bl * 1.5, around = [[0, 0], [-.08, -.08], [.08, .08], [.08, -.08], [-.08, .08]];
    const judge = (at, hole, what) => { for (const x of [-.4, .4]) for (const [dx, dy] of around) { const q = spot(x + dx, .3 + dy, .1); assert.equal(red(at(...q)), x !== hole, `${what}: at x = ${x} the colour is ${at(...q)}, the hole belongs at x = ${hole}`); } for (const x of [-.5, .5]) for (const [dx, dy] of around) assert.ok(green(at(...spot(x + dx, -.6 + dy, .1))), `${what}: the ball at ${x} is ${at(...spot(x + dx, -.6 + dy, .1))}`); };
    await p.click('Show what is in Window'); await p.click('Hole', '.sc-row'); const first = await p.shot(); judge(first, -.4, 'before'); assert.ok((await p.js('calls26')).includes('subtract'), 'the cut was not seen being computed'); await p.js('t.sent=0;calls26.length=0');
    await p.click('Position X', 'input'); await p.js("document.activeElement.select()"); await p.cmd('Input.insertText', { text: '0.4 m' }); for (const type of ['keyDown', 'keyUp']) await p.cmd('Input.dispatchKeyEvent', { type, key: 'Enter', code: 'Enter', windowsVirtualKeyCode: 13, text: type === 'keyDown' ? '\r' : undefined }); await wait(500);
    assert.equal((await p.scene()).objects.o3.transform.t[0], .4, 'typing a position did not change the scene'); assert.deepEqual(await p.js('calls26'), ['subtract'], 'geometry computed in the workspace for one moved hole'); const sent = await p.js('t.sent'), then = await p.shot(); judge(then, .4, 'after');
    assert.ok(sent > 0 && sent < heavy, `${sent} bytes were sent to the graphics chip; one untouched ball alone has ${heavy}`);
    for (const x of [-.5, .5]) for (const [dx, dy] of around) { const q = spot(x + dx, -.6 + dy, .1); then(...q).forEach((v, i) => assert.ok(Math.abs(v - first(...q)[i]) <= 4, `the ball at ${x} changed from ${first(...q)} to ${then(...q)}`)); }
    await p.click('Undo'); await wait(300); judge(await p.shot(), -.4, 'after undo'); await p.fine();
  } finally { await p.close(); }
});
test('26 workspace: a group is never offered a place inside itself; the model asking for it is refused in words with the path', async () => {
  const { s } = await groups([['o1', 'Outer', null], ['o2', 'Middle', 'o1'], ['o3', 'Inner', 'o2'], ['o4', 'Free', null]]), p = await open(s);
  try {
    const choices = () => p.js(`(()=>{const l=[...document.querySelectorAll('.sc-root label')].find(e=>e.textContent==='Inside'),e=l&&document.getElementById(l.htmlFor);return e?[...e.options].map(o=>o.value):null})()`);
    await p.click('Outer', '.sc-row'); assert.deepEqual((await choices())?.sort(), ['', 'o4'], 'places offered to Outer'); await p.click('Middle', '.sc-row'); assert.deepEqual((await choices())?.sort(), ['', 'o1', 'o4'], 'places offered to Middle');
    await p.click('Free', '.sc-row'); assert.deepEqual((await choices())?.sort(), ['', 'o1', 'o2', 'o3'], 'places offered to Free');
    await p.js(`(()=>{const l=[...document.querySelectorAll('.sc-root label')].find(e=>e.textContent==='Inside'),e=document.getElementById(l.htmlFor);e.value='o3';e.dispatchEvent(new Event('change',{bubbles:true}))})()`); await wait(300); assert.equal((await p.scene()).objects.o4.parent, 'o3', 'Free did not go into Inner');
    await p.click('Outer', '.sc-row'); assert.deepEqual(await choices(), null, 'Outer holds everything now, yet a place is offered'); const was = JSON.stringify(await p.scene());
    await p.js(`t.reply=${JSON.stringify(JSON.stringify({ edits: [set('o1', 'parent', 'o4')] }))}`); await p.click('Ask AI'); await p.click('What should change?', 'textarea'); await p.cmd('Input.insertText', { text: 'Put outer into free' }); await wait(100); await p.click('Suggest changes');
    const words = await p.until("[...document.querySelectorAll('.sc-problem')].map(e=>e.textContent).join('\\n')", 'a refusal in words', 8000); assert.ok(tells(words, s, ['o1', 'o4', 'o3', 'o2']), `the refusal does not tell the circle Outer, Free, Inner, Middle: ${words}`); assert.equal(JSON.stringify(await p.scene()), was, 'the scene changed'); await p.fine();
  } finally { await p.close(); }
});

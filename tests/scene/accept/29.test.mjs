// Counting connections: how many arrows leave an entry of the map and how many arrive. The main example is a diamond of four entries.
// The counts are right again after something is deleted and after undo.
// Run: node --test tests/scene/accept/29.test.mjs
// The degree of a node is the number of arrows that end (in) or begin (out) at it. All expected numbers are counted here, by hand or by a second way of counting, never taken from the engine.
// In a scene the diamond is: group A holds the blocks B and C, and both blocks wear the finish D.
// Headless Chrome with a throwaway profile, a server on 127.0.0.1 only; it ends only the browser it started. Nothing is ever skipped.
import { test, before, after } from 'node:test'; import assert from 'node:assert/strict';
import { spawn } from 'node:child_process'; import { createServer } from 'node:http'; import { mkdtemp, readFile, rm } from 'node:fs/promises'; import { existsSync } from 'node:fs';
import { tmpdir } from 'node:os'; import { join, resolve, extname } from 'node:path'; import { inflateSync } from 'node:zlib';
const root = resolve(import.meta.dirname, '../../..'), EXE = process.env.CHROME || '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', wait = (ms) => new Promise((f) => setTimeout(f, ms));
async function need(name, ...names) {
  let m; try { m = await import(join(root, 'scene', name + '.mjs')); } catch (e) { throw new Error(`scene/${name}.mjs is missing or cannot be used: ${e.message}`); }
  for (const k of names) if (m[k] === undefined) throw new Error(`scene/${name}.mjs has no ${k}`); return m;
}

// ---- The diamond, as plain data and as a scene
const BOX = { shape: 'box', w: .3, h: .3, d: .3 };
const DIAMOND = [
  { op: 'add', type: 'material', id: 'm4', value: { name: 'D', color: [.8, .3, .2] } },
  { op: 'add', type: 'object', id: 'o1', value: { name: 'A', kind: 'group' } },
  ...[['o2', 'B', -.3], ['o3', 'C', .3]].map(([id, name, x]) => ({ op: 'add', type: 'object', id, value: { name, kind: 'mesh', parent: 'o1', mat: 'm4', source: BOX, transform: { t: [x, .15, 0], r: [0, 0, 0], s: [1, 1, 1] } } }))];
const FULL = { A: { in: 0, out: 2 }, B: { in: 1, out: 1 }, C: { in: 1, out: 1 }, D: { in: 2, out: 0 } };
const WITHOUT_C = { A: { in: 0, out: 1 }, B: { in: 1, out: 1 }, D: { in: 1, out: 0 } };
const ID = { A: 'o1', B: 'o2', C: 'o3', D: 'm4' };
const plain = (d) => ({ in: d?.in, out: d?.out });
const nodesOf = (...ids) => ids.map((id) => ({ id, kind: 'object', name: id }));
const arrows = (...pairs) => pairs.map(([from, to]) => ({ from, to, kind: 'contains' }));

// ================ The counting itself
test('graph: in the diamond two arrows leave A and two reach D, whatever the order they are given in', async () => {
  const { degree } = await need('graph', 'degree'), nodes = nodesOf('A', 'B', 'C', 'D'), list = [['A', 'B'], ['A', 'C'], ['B', 'D'], ['C', 'D']];
  const orders = (l) => l.length < 2 ? [l] : l.flatMap((x, i) => orders([...l.slice(0, i), ...l.slice(i + 1)]).map((r) => [x, ...r]));
  for (const o of orders(list)) for (const n of [nodes, [...nodes].reverse()]) { const g = { nodes: n, edges: arrows(...o) }, was = JSON.stringify(g); for (const k of 'ABCD') assert.deepEqual(plain(degree(g, k)), FULL[k], `${k} with the edges ${o.map((e) => e.join('→')).join(', ')}`); assert.equal(JSON.stringify(g), was, 'counting must not change the graph'); }
  // Taking away one arrow at a time: only its two ends change
  for (let i = 0; i < 4; i++) { const [from, to] = list[i], g = { nodes, edges: arrows(...list.filter((_, k) => k !== i)) }; for (const k of 'ABCD') assert.deepEqual(plain(degree(g, k)), { in: FULL[k].in - (k === to), out: FULL[k].out - (k === from) }, `${k} without ${from}→${to}`); }
});

test('graph: a lone node has 0 and 0, an arrow to itself counts at both ends, a node that is not there gets no count', async () => {
  const { degree } = await need('graph', 'degree');
  assert.deepEqual(plain(degree({ nodes: nodesOf('A'), edges: [] }, 'A')), { in: 0, out: 0 });
  assert.deepEqual(plain(degree({ nodes: nodesOf('A'), edges: arrows(['A', 'A']) }, 'A')), { in: 1, out: 1 });
  let r = null; try { r = degree({ nodes: nodesOf('A'), edges: [] }, 'gone'); } catch { /* refusing is an answer too */ } assert.ok(r == null, `a node that does not exist was given ${JSON.stringify(r)}; that looks like a real node without connections`);
});

test('graph: two different arrows between the same two nodes are two, and long chains, rings and hubs come out as on paper', async () => {
  const { degree } = await need('graph', 'degree'), two = { nodes: nodesOf('A', 'B'), edges: [{ from: 'A', to: 'B', kind: 'contains' }, { from: 'A', to: 'B', kind: 'shape' }, { from: 'B', to: 'A', kind: 'material' }] };
  assert.deepEqual([plain(degree(two, 'A')), plain(degree(two, 'B'))], [{ in: 1, out: 2 }, { in: 2, out: 1 }]);
  const n = 1000, ids = Array.from({ length: n }, (_, i) => 'n' + i), ring = { nodes: nodesOf(...ids), edges: arrows(...ids.map((a, i) => [a, ids[(i + 1) % n]])) }, chain = { nodes: ring.nodes, edges: ring.edges.slice(0, -1) }, hub = { nodes: ring.nodes, edges: arrows(...ids.slice(1).map((a) => [a, 'n0'])) };
  for (const id of ['n0', 'n1', 'n10', 'n500', 'n999']) assert.deepEqual(plain(degree(ring, id)), { in: 1, out: 1 }, 'ring ' + id);
  assert.deepEqual([plain(degree(chain, 'n0')), plain(degree(chain, 'n999'))], [{ in: 0, out: 1 }, { in: 1, out: 0 }]); assert.deepEqual([plain(degree(hub, 'n0')), plain(degree(hub, 'n999'))], [{ in: 999, out: 0 }, { in: 0, out: 1 }]);
  // The same graph object, changed in place: a remembered count would be wrong
  const g = { nodes: nodesOf('A', 'B', 'C', 'D'), edges: arrows(['A', 'B'], ['A', 'C'], ['B', 'D'], ['C', 'D']) }; assert.equal(degree(g, 'D').in, 2); const [gone] = g.edges.splice(3, 1); assert.deepEqual([plain(degree(g, 'D')), plain(degree(g, 'C'))], [{ in: 1, out: 0 }, { in: 1, out: 0 }]); g.edges.push(gone); assert.deepEqual(plain(degree(g, 'D')), FULL.D);
});

test('graph: 300 random graphs agree with a table of all pairs, and all in, all out and the edges are the same number', async () => {
  const { degree } = await need('graph', 'degree'); let s = 29; const rnd = (n) => { s = (s * 1103515245 + 12345) % 2147483648; return Math.floor(s / 2147483648 * n); };
  for (let k = 0; k < 300; k++) {
    const n = 1 + rnd(12), ids = Array.from({ length: n }, (_, i) => 'n' + i), table = ids.map(() => ids.map(() => 0)); for (let e = rnd(40); e > 0; e--) table[rnd(n)][rnd(n)] = 1;
    const g = { nodes: nodesOf(...ids), edges: arrows(...ids.flatMap((a, i) => ids.flatMap((b, j) => table[i][j] ? [[a, b]] : []))) }; let ins = 0, outs = 0;
    ids.forEach((id, i) => { const d = degree(g, id); assert.deepEqual(plain(d), { in: table.reduce((v, row) => v + row[i], 0), out: table[i].reduce((v, x) => v + x, 0) }, `graph ${k}, ${id}`); ins += d.in; outs += d.out; }); assert.deepEqual([ins, outs], [g.edges.length, g.edges.length]);
  }
});

// ================ The document: deleting, undo, redo, saving
const setup = async () => { const { relations, degree } = await need('graph', 'relations', 'degree'), model = await need('model', 'emptyScene', 'history', 'save', 'load', 'apply'); const h = model.history(model.emptyScene('Diamond')); h.apply(DIAMOND, 'Diamond');
  const all = (scene = h.scene()) => { const g = relations(scene); return Object.fromEntries(g.nodes.map((n) => [n.name, plain(degree(g, n.id))]).sort((a, b) => a[0] < b[0] ? -1 : 1)); }; return { h, all, relations, degree, ...model }; };

test('scene: the diamond has exactly its four arrows, in the right direction', async () => {
  const { h, all, relations } = await setup(), g = relations(h.scene());
  assert.deepEqual(g.edges.map((e) => e.from + '→' + e.to).sort(), ['o1→o2', 'o1→o3', 'o2→m4', 'o3→m4']); assert.deepEqual(all(), FULL);
});

test('scene: counts follow every deletion, undo and redo', async () => {
  const { h, all } = await setup();
  const cases = [['C', { id: ID.C }, WITHOUT_C], ['B', { id: ID.B }, { A: { in: 0, out: 1 }, C: { in: 1, out: 1 }, D: { in: 1, out: 0 } }],
    ['D', { id: ID.D }, { A: { in: 0, out: 2 }, B: { in: 1, out: 0 }, C: { in: 1, out: 0 } }], ['A and all in it', { id: ID.A }, { D: { in: 0, out: 0 } }],
    ['only the group A', { id: ID.A, keep: true }, { B: { in: 0, out: 1 }, C: { in: 0, out: 1 }, D: { in: 2, out: 0 } }]];
  for (const [what, edit, want] of cases) for (let round = 0; round < 2; round++) { h.apply([{ op: 'remove', ...edit }], 'Delete ' + what); assert.deepEqual(all(), want, `after deleting ${what}`); h.undo(); assert.deepEqual(all(), FULL, `after undoing that (${what})`); h.redo(); assert.deepEqual(all(), want, `after doing it again (${what})`); h.undo(); assert.deepEqual(all(), FULL); }
  // Two deletions one after the other come back one after the other
  h.apply([{ op: 'remove', id: ID.C }]); h.apply([{ op: 'remove', id: ID.B }]); assert.deepEqual(all(), { A: { in: 0, out: 0 }, D: { in: 0, out: 0 } }); h.undo(); assert.deepEqual(all(), WITHOUT_C); h.undo(); assert.deepEqual(all(), FULL);
});

test('scene: a refused edit changes no count; taking off a finish, a new parent and a saved file do what they say', async () => {
  const { h, all, save, load } = await setup();
  assert.throws(() => h.apply([{ op: 'remove', id: ID.C }, { op: 'remove', id: 'o77' }])); assert.deepEqual(all(), FULL, 'half of a refused list was done');
  h.apply([{ op: 'set', id: ID.C, path: 'mat', value: null }]); assert.deepEqual(all(), { ...FULL, C: { in: 1, out: 0 }, D: { in: 1, out: 0 } }); h.undo();
  h.apply([{ op: 'set', id: ID.C, path: 'parent', value: null }]); assert.deepEqual(all(), { ...FULL, A: { in: 0, out: 1 }, C: { in: 0, out: 1 } }); h.undo();
  h.apply([{ op: 'link', object: ID.B, artifact: 'invitation' }]); assert.equal(all().B.out, 2, 'B shows a page'); assert.equal(all().A.out, 2); h.undo(); assert.deepEqual(all(), FULL);
  h.apply([{ op: 'add', type: 'light', id: 'l9', value: { name: 'L', type: 'spot', parent: ID.C } }]); assert.deepEqual([all().L, all().C], [{ in: 0, out: 1 }, { in: 2, out: 1 }], 'a light fixed to C'); h.apply([{ op: 'remove', id: ID.C }]); assert.equal(all().L, undefined); assert.deepEqual(all(), WITHOUT_C); h.undo(); assert.deepEqual(all().C, { in: 2, out: 1 }); h.undo();
  assert.deepEqual(all(load(save(h.scene()))), FULL, 'after saving and loading'); h.apply([{ op: 'remove', id: ID.C }]); assert.deepEqual(all(load(save(h.scene()))), WITHOUT_C, 'saved after the deletion');
});

test('scene: 400 random edits, undos and redos agree with a small model kept by the test itself', async () => {
  const { h, relations, degree } = await setup(); let s = 2929, step = 0; const rnd = (n) => { s = (s * 48271) % 2147483647; return s % n; }, pickOf = (l) => l[rnd(l.length)];
  // The model of the test: things {parent, mat, group} and finishes, nothing read from the engine. Expected counts follow from "a group points to what it holds, a thing to its finish".
  let now = { things: { o1: { p: null, m: null, group: true }, o2: { p: 'o1', m: 'm4' }, o3: { p: 'o1', m: 'm4' } }, mats: ['m4'] }, next = 100; const past = [], future = [], seen = { remove: 0, undo: 0, redo: 0, most: 0 };
  const want = (d) => { const c = {}; for (const id of [...Object.keys(d.things), ...d.mats]) c[id] = { in: 0, out: 0 }; for (const [id, x] of Object.entries(d.things)) { if (x.p) { c[x.p].out++; c[id].in++; } if (x.m) { c[id].out++; c[x.m].in++; } } return c; };
  const under = (d, id) => { const all = new Set([id]); for (let more = true; more;) { more = false; for (const [k, x] of Object.entries(d.things)) if (x.p && all.has(x.p) && !all.has(k)) { all.add(k); more = true; } } return all; };
  const check = (what) => { const g = relations(h.scene()), have = Object.fromEntries(g.nodes.map((n) => [n.id, plain(degree(g, n.id))])), w = want(now); assert.deepEqual(have, w, `step ${step}, after ${what}`); for (const x of Object.values(w)) seen.most = Math.max(seen.most, x.in, x.out); };
  check('the start');
  for (; step < 400; step++) {
    const r = rnd(10);
    if (r < 2 && past.length) { future.push(now); now = past.pop(); h.undo(); seen.undo++; check('undo'); continue; }
    if (r === 2 && future.length) { past.push(now); now = future.pop(); h.redo(); seen.redo++; check('redo'); continue; }
    const d = structuredClone(now), ids = Object.keys(d.things), groups = [null, ...ids.filter((k) => d.things[k].group)], some = [null, ...d.mats], worn = ids.filter((k) => !d.things[k].group); let edit;
    if (r < 6 || ids.length < 4) { const id = 'o' + next++, group = rnd(4) === 0, p = pickOf(groups), m = group ? null : pickOf(some); d.things[id] = group ? { p, m, group } : { p, m }; edit = { op: 'add', type: 'object', id, value: { name: id, kind: group ? 'group' : 'mesh', parent: p, mat: m, ...(group ? {} : { source: BOX }) } }; }
    else if (r === 6) { const id = 'm' + next++; d.mats.push(id); edit = { op: 'add', type: 'material', id, value: { name: id, color: [.5, .5, .5] } }; }
    else if (r === 7 && worn.length) { const id = pickOf(worn), m = pickOf(some.filter((x) => x !== d.things[id].m)); if (m === undefined) continue; d.things[id].m = m; edit = { op: 'set', id, path: 'mat', value: m }; }
    else if (r === 8) { const id = pickOf(ids), no = under(d, id), p = pickOf(groups.filter((x) => !no.has(x) && x !== d.things[id].p)); if (p === undefined) continue; d.things[id].p = p; edit = { op: 'set', id, path: 'parent', value: p }; }
    else if (rnd(4) === 0 && d.mats.length > 1) { const id = pickOf(d.mats); d.mats = d.mats.filter((x) => x !== id); for (const x of Object.values(d.things)) if (x.m === id) x.m = null; edit = { op: 'remove', id }; seen.remove++; }
    else { const id = pickOf(ids); for (const k of under(d, id)) delete d.things[k]; edit = { op: 'remove', id }; seen.remove++; }
    h.apply([edit], 'step'); past.push(now); future.length = 0; now = d; check(JSON.stringify(edit));
  }
  assert.ok(seen.remove >= 15 && seen.undo >= 30 && seen.redo >= 5 && seen.most >= 5, 'the random edits were too tame: ' + JSON.stringify(seen));
});

/** Every count of a scene, from its plain data. A combined shape holds its two parts and is also made of them: that may be read as one connection or as two, but the same way everywhere. */
function byHand(scene, twice) {
  const c = {}, met = new Set(), at = (id) => c[id] ??= { in: 0, out: 0 }, arrow = (a, b, kind) => { const k = JSON.stringify([a, b, twice ? kind : '']); if (met.has(k)) return; met.add(k); at(a).out++; at(b).in++; };
  for (const id of [...Object.keys(scene.objects), ...Object.keys(scene.materials), ...Object.keys(scene.lights || {}), ...Object.keys(scene.assets || {}).map((x) => 'asset:' + x), ...(scene.links || []).map((l) => 'artifact:' + l.artifact)]) at(id);
  for (const [id, o] of Object.entries(scene.objects)) { if (o.parent) arrow(o.parent, id, 'holds'); for (const m of new Set([o.mat, ...(o.source?.mats || [])])) if (m) arrow(id, m, 'wears'); if (o.kind === 'csg') for (const x of [o.source.a, o.source.b]) arrow(id, x, 'made of'); if (o.source?.asset) arrow(id, 'asset:' + o.source.asset, 'data'); }
  for (const [id, m] of Object.entries(scene.materials)) if (m.map) arrow(id, 'asset:' + m.map, 'picture');
  for (const [id, l] of Object.entries(scene.lights || {})) if (l.parent) arrow(id, l.parent, 'fixed');
  for (const l of scene.links || []) arrow(l.object, 'artifact:' + l.artifact, 'shows'); return c;
}
test('scene: every count of every thing in all scenes of the shelf agrees with a count from the plain data', async () => {
  const { relations, degree } = await need('graph', 'relations', 'degree'), { shelf } = await need('shelf', 'shelf'), wrong = { one: [], two: [] }; let things = 0; assert.ok(shelf.length);
  for (const x of shelf) { const scene = x.make(), g = relations(scene), have = Object.fromEntries(g.nodes.map((n) => [n.id, plain(degree(g, n.id))])); things += g.nodes.length;
    for (const [way, twice] of [['one', false], ['two', true]]) { const w = byHand(scene, twice); for (const id of new Set([...Object.keys(w), ...Object.keys(have)])) if (JSON.stringify(w[id]) !== JSON.stringify(have[id])) wrong[way].push(`${x.name}, ${id}: ${JSON.stringify(have[id])}, expected ${JSON.stringify(w[id])}`); } }
  assert.ok(things > 500, 'too few things to mean anything'); const least = wrong.one.length < wrong.two.length ? wrong.one : wrong.two; assert.deepEqual(least.slice(0, 5), [], `${least.length} of ${things} counts are wrong`);
});

test('scene: in all scenes of the shelf a finish has as many incoming arrows as things wear it, also after a deletion and undo', async () => {
  const { relations, degree } = await need('graph', 'relations', 'degree'), { history } = await need('model', 'history'), { shelf } = await need('shelf', 'shelf'); assert.ok(shelf.length);
  const look = (scene, label) => { const g = relations(scene); let ins = 0, outs = 0; for (const n of g.nodes) { const d = degree(g, n.id); ins += d.in; outs += d.out; } assert.deepEqual([ins, outs], [g.edges.length, g.edges.length], label + ': an arrow has one beginning and one end');
    for (const id of Object.keys(scene.materials)) assert.equal(degree(g, id).in, Object.values(scene.objects).filter((o) => o.mat === id || o.source.mats?.includes(id)).length, `${label}: finish ${scene.materials[id].name}`); };
  for (const x of shelf) { const h = history(x.make()); look(h.scene(), x.name); const was = JSON.stringify(relations(h.scene())), used = Object.keys(h.scene().materials).find((m) => Object.values(h.scene().objects).some((o) => o.mat === m)); if (!used) continue; h.apply([{ op: 'remove', id: used }]); look(h.scene(), x.name + ' without a finish'); h.undo(); const now = relations(h.scene()), set = (g) => [g.nodes.map((n) => n.id).sort(), g.edges.map((e) => [e.from, e.to, e.kind].join()).sort()]; assert.deepEqual(set(now), set(JSON.parse(was)), x.name + ' after undo'); }
});

// ================ The workspace, used the way a person does
const CSS = 'html,body{margin:0;height:100%}body{--bg:#fbf8f1;--side:#f0eadd;--card:#fff;--text:#1e2126;--muted:#5b5f67;--line:#1e212617;--accent:#ffc53d;--on-accent:#1b1d21;--focus:#00798f;--accent-edge:#8a5f00;color-scheme:light}#root{height:100vh}#root:empty{display:none}';
const PAGE = `
const T = window.T = { errors: [], saved: [] }; addEventListener('error', (e) => T.errors.push(String(e.message))); addEventListener('unhandledrejection', (e) => T.errors.push(String(e.reason?.stack || e.reason)));
const need = async (n, ...names) => { let m; try { m = await import('/scene/' + n + '.mjs'); } catch (e) { throw new Error('scene/' + n + '.mjs is missing or cannot be used: ' + e.message); } for (const k of names) if (m[k] === undefined) throw new Error('scene/' + n + '.mjs has no ' + k); return m; };
try {
  const { openScene } = await need('ui', 'openScene'), { apply, emptyScene, load } = await need('model', 'apply', 'emptyScene', 'save', 'load'), { save } = await need('model', 'save');
  T.start = ({ edits, text, flat }) => { const scene = text ? load(text) : apply(emptyScene('Counts'), edits).scene; T.ui?.close(); T.ui = openScene(document.getElementById('root'), { scene, flat, quality: 'still', save: async (s) => { T.saved.push(save(s)); return { revision: T.saved.length }; } }); };
  // Every table with a column for the name, one for incoming and one for outgoing, by its headings, as a person reads it
  T.table = () => { for (const t of document.querySelectorAll('table')) { const heads = [...t.querySelectorAll('thead th')].map((e) => e.textContent.trim()), i = heads.findIndex((x) => /^in(coming)?\\b/i.test(x)), o = heads.findIndex((x) => /^out(going)?\\b/i.test(x)); if (i < 0 || o < 0) continue;
      return [...t.querySelectorAll('tbody tr')].map((r) => { const c = [...r.children]; return { name: c[0].textContent.trim(), in: c[i].textContent.trim(), out: c[o].textContent.trim() }; }); } return null; };
  T.cell = (name, way) => { for (const t of document.querySelectorAll('table')) { const heads = [...t.querySelectorAll('thead th')].map((e) => e.textContent.trim()), k = heads.findIndex((x) => new RegExp('^' + way, 'i').test(x)); if (k < 0) continue; const r = [...t.querySelectorAll('tbody tr')].find((r) => r.children[0].textContent.trim() === name); if (!r) return null; const c = r.children[k]; c.scrollIntoView({ block: 'nearest', inline: 'nearest' }); const b = c.getBoundingClientRect(), at = document.elementFromPoint(b.x + b.width / 2, b.y + b.height / 2); return { x: b.x, y: b.y, w: b.width, h: b.height, free: !!at && (c.contains(at) || at === r), inside: b.left >= 0 && b.right <= innerWidth && b.top >= 0 && b.bottom <= innerHeight }; } return null; };
} catch (e) { T.fatal = e.message; }
T.ready = true;`;
let server, base, child, home, sock, send, failed;
before(async () => {
  const own = { '/': ['text/html', '<!doctype html><html lang=en><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><title>Acceptance 29</title><link rel=stylesheet href=/scene/scene.css><link rel=stylesheet href=/page.css><div id=root></div><script type=module src=/page.mjs></script></html>'], '/page.mjs': ['text/javascript', PAGE], '/page.css': ['text/css', CSS] }, kinds = { '.mjs': 'text/javascript', '.css': 'text/css' };
  server = createServer(async (q, a) => { const path = new URL(q.url, 'http://x').pathname; try { const o = own[path], kind = o ? o[0] : /^\/scene\/[\w.-]+$/.test(path) && kinds[extname(path)]; if (!kind) throw 0; const body = o ? o[1] : await readFile(join(root, path)); a.writeHead(200, { 'content-type': kind, 'cache-control': 'no-store', 'content-security-policy': "default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self' data: blob:; connect-src 'self'" }); a.end(body); } catch { a.writeHead(404); a.end(); } });
  await new Promise((f) => server.listen(0, '127.0.0.1', f)); base = 'http://127.0.0.1:' + server.address().port;
  try {
    if (!existsSync(EXE)) throw new Error('there is no Chrome at ' + EXE); home = await mkdtemp(join(tmpdir(), 'denbox-a29-'));
    child = spawn(EXE, ['--headless=new', '--use-mock-keychain', '--password-store=basic', '--user-data-dir=' + home, '--remote-debugging-port=0', '--no-first-run', '--no-default-browser-check', '--disable-extensions', '--disable-background-networking', '--disable-component-update', '--disable-sync', '--mute-audio', '--force-color-profile=srgb', '--window-size=1280,800', 'about:blank'], { stdio: ['ignore', 'ignore', 'pipe'] });
    const at = await new Promise((yes, no) => { let s = ''; const late = setTimeout(() => no(new Error('Chrome did not answer: ' + s.slice(-300))), 30000); child.on('error', no); child.stderr.on('data', (d) => { s += d; const m = /ws:\/\/\S+/.exec(s); if (m) { clearTimeout(late); yes(m[0]); } }); child.once('exit', () => { clearTimeout(late); no(new Error('Chrome ended: ' + s.slice(-300))); }); });
    sock = new WebSocket(at); await new Promise((f, g) => { sock.onopen = f; sock.onerror = g; }); let next = 0; const due = new Map();
    sock.onmessage = (e) => { const m = JSON.parse(e.data); if (!m.id || !due.has(m.id)) return; const [yes, no] = due.get(m.id); due.delete(m.id); m.error ? no(new Error(m.error.message)) : yes(m.result); };
    send = (method, params = {}, sessionId) => new Promise((yes, no) => { const id = ++next, late = setTimeout(() => { due.delete(id); no(new Error(method + ' had no answer in 90 s')); }, 90000); due.set(id, [(v) => { clearTimeout(late); yes(v); }, (v) => { clearTimeout(late); no(v); }]); sock.send(JSON.stringify({ id, method, params, sessionId })); });
  } catch (e) { failed = e; }
});
after(async () => {
  sock?.close(); if (child?.pid && child.exitCode === null && child.signalCode === null) { const gone = new Promise((f) => child.once('exit', f)); child.kill('SIGTERM'); await Promise.race([gone, wait(5000)]); if (child.exitCode === null && child.signalCode === null) { child.kill('SIGKILL'); await gone; } }
  if (home) await rm(home, { recursive: true, force: true, maxRetries: 5, retryDelay: 200 }); server?.closeAllConnections(); server?.close();
});
/** An 8 bit RGB or RGBA PNG, read without the engine. */
function unpng(b) {
  let at = 8, w, h, n; const parts = []; while (at < b.length) { const l = b.readUInt32BE(at), k = b.toString('latin1', at + 4, at + 8), d = b.subarray(at + 8, at + 8 + l); if (k === 'IHDR') { w = d.readUInt32BE(0); h = d.readUInt32BE(4); n = { 2: 3, 6: 4 }[d[9]]; assert.ok(n && d[8] === 8 && !d[12], 'an unusual PNG'); } if (k === 'IDAT') parts.push(d); at += l + 12; }
  const raw = inflateSync(Buffer.concat(parts)), row = w * n, p = new Uint8Array(row * h);
  for (let y = 0; y < h; y++) { const f = raw[y * (row + 1)]; for (let x = 0; x < row; x++) { const a = x >= n ? p[y * row + x - n] : 0, u = y ? p[(y - 1) * row + x] : 0, c = x >= n && y ? p[(y - 1) * row + x - n] : 0, q = a + u - c, pa = Math.abs(q - a), pb = Math.abs(q - u), pc = Math.abs(q - c); p[y * row + x] = raw[y * (row + 1) + 1 + x] + [0, a, u, a + u >> 1, pa <= pb && pa <= pc ? a : pb <= pc ? u : c][f]; } }
  return { w, h, at: (x, y) => [...p.subarray((y * w + x) * n, (y * w + x) * n + 3)] };
}
async function open(start, { w = 1280, h = 900, dpr = 1, touch = false } = {}) {
  if (failed) throw new Error('Headless Chrome is needed for this check and did not run: ' + failed.message);
  const { targetId } = await send('Target.createTarget', { url: 'about:blank' }), { sessionId } = await send('Target.attachToTarget', { targetId, flatten: true }), cmd = (m, p) => send(m, p, sessionId);
  await cmd('Page.enable'); await cmd('Runtime.enable');
  const p = { close: () => send('Target.closeTarget', { targetId }),
    js: async (f, ...a) => { const expression = typeof f === 'string' ? f : `(${f})(${a.map((x) => JSON.stringify(x)).join(',')})`, r = await cmd('Runtime.evaluate', { expression, awaitPromise: true, returnByValue: true }); if (r.exceptionDetails) throw new Error(r.exceptionDetails.exception?.description || r.exceptionDetails.text); return r.result.value; },
    until: async (code, what, ms = 30000) => { const end = Date.now() + ms; while (!await p.js(code).catch(() => false)) { if (Date.now() > end) throw new Error(`Waited ${ms / 1000} s in vain for ${what}; errors on the page: ${await p.js('JSON.stringify(window.T?.errors)').catch(() => '?')}`); await wait(60); } },
    // The middle of a control with this name, in sight and not covered
    find: async (name, within = '') => { const r = await p.js((n, within) => { const own = (e) => (e.getAttribute('aria-label') || e.labels?.[0]?.textContent || e.textContent || '').trim(), all = [...document.querySelectorAll(`${within} button,${within} input,${within} [role=menuitem]`)].filter((e) => { const b = e.getBoundingClientRect(); return b.width && b.height; }), e = all.find((q) => own(q) === n) || all.find((q) => own(q).startsWith(n) && n.length > 3); if (!e) return null; e.scrollIntoView({ block: 'nearest' }); const b = e.getBoundingClientRect(), x = b.x + b.width / 2, y = b.y + b.height / 2, o = document.elementFromPoint(x, y); return { x, y, free: !!o && (e.contains(o) || o.contains(e)) }; }, name, within); assert.ok(r, `a person cannot find "${name}"`); assert.ok(r.free, `"${name}" is covered`); return r; },
    press: async (name, within) => { const { x, y } = await p.find(name, within); if (touch) { await cmd('Input.dispatchTouchEvent', { type: 'touchStart', touchPoints: [{ x, y }] }); await cmd('Input.dispatchTouchEvent', { type: 'touchEnd', touchPoints: [] }); } else for (const type of ['mouseMoved', 'mousePressed', 'mouseReleased']) await cmd('Input.dispatchMouseEvent', { type, x, y, button: type === 'mouseMoved' ? 'none' : 'left', clickCount: type === 'mouseMoved' ? 0 : 1 }); await wait(300); },
    key: async (key, code, vk, modifiers = 0, text) => { await cmd('Input.dispatchKeyEvent', { type: text ? 'keyDown' : 'rawKeyDown', key, code, windowsVirtualKeyCode: vk, modifiers, text }); await cmd('Input.dispatchKeyEvent', { type: 'keyUp', key, code, windowsVirtualKeyCode: vk, modifiers }); await wait(300); },
    undo: () => p.key('z', 'KeyZ', 90, 4), redo: () => p.key('Z', 'KeyZ', 90, 12), remove: () => p.key('Delete', 'Delete', 46),
    table: async () => { const t = await p.js('T.table()'); assert.ok(t, 'no table with incoming and outgoing counts is on the screen'); return t; },
    counts: async () => Object.fromEntries((await p.table()).map((r) => { assert.match(r.in, /^\d+$/, r.name); assert.match(r.out, /^\d+$/, r.name); return [r.name, { in: +r.in, out: +r.out }]; }).sort((a, b) => a[0] < b[0] ? -1 : 1)),
    // The tool, opened by way of the names on the screen. True: it was open still
    tool: async () => { if (await p.js('!!T.table()')) return true; await p.press('Tools'); if (!await p.js('!!T.table()')) await p.press('Relationships'); await p.until('!!T.table()', 'the table of connections', 8000); return false; },
    // All nodes: while a thing is chosen only its neighbours are listed, so everything is asked for with the tick of that name
    full: async () => { await p.tool(); if (await p.js(() => { const l = [...document.querySelectorAll('label')].find((e) => e.textContent.trim() === 'Show everything'); return !!l && !l.querySelector('input').checked; })) await p.press('Show everything'); return p.counts(); },
    // The ink of a number on the real screen: 1 where a pixel is nearer to the darkest than to the ground
    ink: async (name, way) => { const c = await p.js((n, way) => T.cell(n, way), name, way); assert.ok(c, `${name} has no cell for ${way}`); assert.ok(c.free && c.inside, `the ${way} count of ${name} is ${c.inside ? 'covered' : 'outside the window'}`); await wait(150); const pic = unpng(Buffer.from((await cmd('Page.captureScreenshot', { format: 'png' })).data, 'base64')), x0 = Math.round(c.x * dpr) + 2, y0 = Math.round(c.y * dpr) + 4, W = Math.floor(c.w * dpr) - 4, H = Math.floor(c.h * dpr) - 8;
      const lum = (q) => { const [r, g, b] = q.map((v) => (v /= 255) <= .04045 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4); return .2126 * r + .7152 * g + .0722 * b; }, L = []; for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) L.push(lum(pic.at(x0 + x, y0 + y))); const ground = [...L].sort((a, b) => a - b)[L.length >> 1], far = L.reduce((a, v) => Math.abs(v - ground) > Math.abs(a - ground) ? v : a, ground), rows = []; for (let y = 0; y < H; y++) { let r = ''; for (let x = 0; x < W; x++) r += Math.abs(L[y * W + x] - ground) > Math.abs(far - ground) / 2 ? '#' : '.'; if (r.includes('#')) rows.push(r); }
      const left = Math.min(...rows.map((r) => r.indexOf('#'))), right = Math.max(...rows.map((r) => r.lastIndexOf('#'))); return { shape: rows.map((r) => r.slice(left, right + 1)).join('\n'), contrast: (Math.max(ground, far) + .05) / (Math.min(ground, far) + .05) }; } };
  await cmd('Emulation.setDeviceMetricsOverride', { width: w, height: h, deviceScaleFactor: dpr, mobile: touch }); await cmd('Emulation.setTouchEmulationEnabled', { enabled: touch, maxTouchPoints: touch ? 5 : 1 }); await cmd('Page.navigate', { url: base + '/' }); await p.until('!!(window.T&&T.ready)', 'the test page'); const bad = await p.js('T.fatal||""'); if (bad) throw new Error(bad);
  await p.js((s) => T.start(s), start); await p.until('!!document.querySelector("#root button")', 'the workspace'); await wait(500); return p;
}
const using = async (start, o, run) => { const p = await open(start, o); try { await run(p); assert.deepEqual(await p.js('T.errors'), [], 'errors on the page'); } finally { await p.close().catch(() => {}); } };
/** How many pixels of two shapes differ, as a part of the larger one; the edge of a letter may fall between pixels. */
const unlike = (a, b) => { const A = a.split('\n'), B = b.split('\n'), h = Math.max(A.length, B.length), w = Math.max(A[0].length, B[0].length); let n = 0; for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) if ((A[y]?.[x] === '#') !== (B[y]?.[x] === '#')) n++; return n / (w * h); };

test('workspace: the counts are on the screen, and change there after a deletion, undo and redo', async (t) => using({ edits: DIAMOND }, { dpr: 2 }, async (p) => {
  await p.tool(); assert.deepEqual(await p.counts(), FULL);
  const two = await p.ink('A', 'Out'), alsoTwo = await p.ink('D', 'In'), one = await p.ink('B', 'Out'), zero = await p.ink('A', 'In');
  for (const [k, v] of Object.entries({ two, one, zero })) { assert.ok(v.shape.includes('#'), `no ink for ${k}`); assert.ok(v.contrast >= 4.5, `the number ${k} has a contrast of ${v.contrast.toFixed(2)}`); }
  assert.ok(unlike(two.shape, alsoTwo.shape) < .12, `two outgoing and two incoming do not look alike:\n${two.shape}\n\n${alsoTwo.shape}`); assert.ok(unlike(two.shape, one.shape) > .2 && unlike(two.shape, zero.shape) > .2, 'the numbers cannot be told apart');
  await p.press('C', 'table'); await p.remove(); t.diagnostic('the tool stays open after deleting: ' + await p.tool()); assert.deepEqual(await p.counts(), WITHOUT_C, 'after deleting C');
  assert.ok(unlike((await p.ink('A', 'Out')).shape, one.shape) < .12, 'the screen does not show a 1 for A'); assert.ok(unlike((await p.ink('D', 'In')).shape, one.shape) < .12, 'the screen does not show a 1 for D');
  await p.undo(); t.diagnostic('the tool stays open after undo: ' + await p.tool()); assert.deepEqual((await p.counts()).D, FULL.D, 'D at once after undo'); assert.deepEqual(await p.full(), FULL, 'after undo'); assert.ok(unlike((await p.ink('A', 'Out')).shape, two.shape) < .12, 'the screen does not show a 2 for A again'); assert.ok(unlike((await p.ink('D', 'In')).shape, two.shape) < .12, 'the screen does not show a 2 for D again');
  await p.redo(); assert.deepEqual(await p.full(), WITHOUT_C, 'after redo'); await p.undo(); assert.deepEqual(await p.full(), FULL);
}));

test('workspace: choosing one node shows its neighbours, still with the counts of the whole graph', async () => using({ edits: DIAMOND }, {}, async (p) => {
  await p.tool(); for (const [name, seen] of [['A', 'ABC'], ['D', 'BCD'], ['B', 'ABD']]) { await p.press(name, 'table'); await p.tool(); const c = await p.counts(); for (const k of seen) assert.deepEqual(c[k], FULL[k], `${k} while ${name} is chosen`); if (!('A' in c && 'B' in c && 'C' in c && 'D' in c)) await p.press('Show everything'); assert.deepEqual(await p.counts(), FULL, 'everything, while ' + name + ' is chosen'); await p.press('Show everything'); if (name !== 'B') await p.press('B', 'table'); }
}));

test('workspace: the finish D can be deleted and brought back; B and C lose and regain their outgoing arrow', async () => using({ edits: DIAMOND }, {}, async (p) => {
  await p.tool(); await p.press('D', 'table'); await p.remove(); await p.tool(); assert.deepEqual(await p.counts(), { A: { in: 0, out: 2 }, B: { in: 1, out: 0 }, C: { in: 1, out: 0 } }, 'after deleting D'); await p.undo(); assert.deepEqual(await p.full(), FULL, 'after undo');
}));

test('workspace: the counts are the same after saving and opening again', async () => using({ edits: DIAMOND }, {}, async (p) => {
  await p.tool(); await p.press('C', 'table'); await p.remove(); await p.press('Save'); await p.until('T.saved.length > 0', 'the saved scene', 5000); await p.js('T.start({ text: T.saved.at(-1) })'); await wait(500); await p.tool(); assert.deepEqual(await p.counts(), WITHOUT_C);
}));

test('workspace: with the keyboard alone, and without WebGL', async () => using({ edits: DIAMOND, flat: true }, {}, async (p) => {
  const tabTo = async (what) => { for (let i = 0; i < 120; i++) { if (await p.js((w) => { const e = document.activeElement; return e?.matches('button,input') && (e.getAttribute('aria-label') || e.textContent).trim().startsWith(w) && (w.length > 1 ? true : !!e.closest('table')); }, what)) return; await p.key('Tab', 'Tab', 9); } throw new Error(`the Tab key never reaches "${what}"`); }, enter = () => p.key('Enter', 'Enter', 13, 0, '\r');
  // The tabs of the side panel: Tab goes to the chosen one, the arrows to the others
  for (let i = 0; i < 120 && !await p.js('document.activeElement?.getAttribute("role") === "tab"'); i++) await p.key('Tab', 'Tab', 9); for (let i = 0; i < 6 && !await p.js('document.activeElement?.getAttribute("role") === "tab" && document.activeElement.textContent === "Tools"'); i++) await p.key('ArrowRight', 'ArrowRight', 39);
  await tabTo('Relationships'); await enter(); await p.until('!!T.table()', 'the table of connections', 5000); assert.deepEqual(await p.counts(), FULL); await tabTo('C'); await enter(); await p.remove(); await p.tool(); assert.deepEqual(await p.counts(), WITHOUT_C); await p.undo(); assert.deepEqual(await p.full(), FULL);
}));

test('workspace: on a phone every count can be brought into sight and read', async () => using({ edits: DIAMOND }, { w: 390, h: 844, dpr: 2, touch: true }, async (p) => {
  await p.tool(); assert.deepEqual(await p.counts(), FULL); for (const k of 'ABCD') for (const way of ['In', 'Out']) assert.ok((await p.ink(k, way)).contrast >= 4.5, `${k} ${way}`); assert.ok(await p.js('document.documentElement.scrollWidth <= innerWidth'), 'the page is wider than the phone');
}));

test('workspace: on a phone, deleting and undoing by touch alone changes the counts', async () => using({ edits: DIAMOND }, { w: 390, h: 844, dpr: 2, touch: true }, async (p) => {
  await p.tool(); await p.press('C', 'table'); await p.press('Settings'); await p.press('Remove'); await p.tool(); assert.deepEqual(await p.full(), WITHOUT_C, 'after removing C'); assert.ok((await p.ink('D', 'In')).contrast >= 4.5);
  await p.press('Undo'); await p.tool(); assert.deepEqual(await p.full(), FULL, 'after undo'); await p.press('Redo'); await p.tool(); assert.deepEqual(await p.full(), WITHOUT_C, 'after redo');
}));

test('workspace: another graph, with other names, numbers and a scene of the shelf', async () => {
  // Hall holds Shelf, Lamp and Box; Shelf holds six Books; Box and the Books wear Oak, Lamp wears Tin; the light Glow is fixed to Lamp; Spare is worn by nothing
  const thing = (id, name, parent, mat, kind = 'mesh') => ({ op: 'add', type: 'object', id, value: { name, kind, parent, mat, ...(kind === 'mesh' ? { source: BOX } : {}) } });
  const edits = [...[['m1', 'Oak'], ['m2', 'Tin'], ['m3', 'Spare']].map(([id, name]) => ({ op: 'add', type: 'material', id, value: { name, color: [.5, .5, .5] } })), thing('o10', 'Hall', null, null, 'group'), thing('o11', 'Shelf', 'o10', null, 'group'), thing('o12', 'Lamp', 'o10', 'm2'), thing('o13', 'Box', 'o10', 'm1'), ...[1, 2, 3, 4, 5, 6].map((i) => thing('o' + (20 + i), 'Book ' + i, 'o11', 'm1')), { op: 'add', type: 'light', id: 'l9', value: { name: 'Glow', type: 'spot', parent: 'o12' } }];
  const want = { Hall: { in: 0, out: 3 }, Shelf: { in: 1, out: 6 }, Lamp: { in: 2, out: 1 }, Box: { in: 1, out: 1 }, Oak: { in: 7, out: 0 }, Tin: { in: 1, out: 0 }, Spare: { in: 0, out: 0 }, Glow: { in: 0, out: 1 } }; for (let i = 1; i < 7; i++) want['Book ' + i] = { in: 1, out: 1 };
  const said = async (p) => { const rows = await p.table(), sum = (k) => rows.reduce((n, r) => n + +r[k], 0), m = /(\d+) things?, (\d+) connections?/.exec(await p.js(() => [...document.querySelectorAll('#root p, #root span, #root caption, #root li')].map((e) => e.textContent.trim()).find((x) => /^\d+ things?, \d+ connections?/.test(x)) || '')); assert.ok(m, 'the number of connections is not said'); assert.deepEqual([rows.length, sum('in'), sum('out')], [+m[1], +m[2], +m[2]], 'the columns do not add up to the number of connections'); };
  await using({ edits }, {}, async (p) => {
    await p.tool(); assert.deepEqual(await p.full(), want); await said(p);
    await p.press('Shelf', 'table'); await p.remove(); const less = { ...want, Hall: { in: 0, out: 2 }, Oak: { in: 1, out: 0 } }; delete less.Shelf; for (let i = 1; i < 7; i++) delete less['Book ' + i]; assert.deepEqual(await p.full(), less, 'after deleting the shelf with six books'); await said(p); await p.undo(); assert.deepEqual(await p.full(), want, 'after undo'); await said(p);
  });
  const { shelf } = await need('shelf', 'shelf'), { save } = await need('model', 'save'), scene = shelf.find((x) => /lamp/i.test(x.name)).make(), names = (id) => scene.objects[id]?.name || scene.materials[id]?.name || scene.lights?.[id]?.name || id.replace(/^(asset|artifact):/, '');
  await using({ text: save(scene) }, {}, async (p) => { await p.full(); const have = (await p.table()).map((r) => `${r.name}: ${r.in} in, ${r.out} out`).sort(), ways = [false, true].map((twice) => Object.entries(byHand(scene, twice)).map(([id, d]) => `${names(id)}: ${d.in} in, ${d.out} out`).sort()); assert.deepEqual(have, ways.find((w) => JSON.stringify(w) === JSON.stringify(have)) || ways[1]); await said(p); });
});

test('workspace: a hub of 450 things; no thing is left out without a word', async () => {
  const edits = [DIAMOND[0], DIAMOND[1], ...Array.from({ length: 450 }, (_, i) => ({ op: 'add', type: 'object', id: 'o' + (10 + i), value: { name: 'Part ' + (i + 1), kind: 'mesh', parent: 'o1', mat: 'm4', source: { shape: 'box', w: .02, h: .02, d: .02 }, transform: { t: [(i % 25) * .03 - .36, .01, Math.floor(i / 25) * .03 - .27], r: [0, 0, 0], s: [1, 1, 1] } } }))];
  await using({ edits }, {}, async (p) => {
    await p.tool(); const all = await p.counts(); assert.deepEqual(all.A, { in: 0, out: 450 }); for (const k of ['Part 1', 'Part 200']) assert.deepEqual(all[k], { in: 1, out: 1 }, k);
    const missing = ['A', 'D', ...Array.from({ length: 450 }, (_, i) => 'Part ' + (i + 1))].filter((n) => !all[n]), words = await p.js(() => { const t = [...document.querySelectorAll('table')].find((t) => [...t.querySelectorAll('th')].some((e) => /^In/.test(e.textContent))); return [...t.parentElement.children].filter((e) => e !== t && !e.matches('svg')).map((e) => e.textContent).join(' | '); });
    // The counts themselves, by way of one part and its two neighbours
    await p.press('Part 1', 'table'); await p.tool(); const near = await p.counts(); assert.deepEqual([near.A, near.D], [{ in: 0, out: 450 }, { in: 450, out: 0 }], 'the hubs beside Part 1');
    await p.press('D', 'table'); await p.tool(); const own = (await p.counts()).D, faults = [];
    if (missing.length && !/\b(more|first \d|not shown|\d+ of \d+)\b/i.test(words)) faults.push(`the full table shows ${Object.keys(all).length} of 452 things and does not say so; missing are ${missing.slice(0, 3).join(', ')} ... ${missing.at(-1)}; the words beside it are "${words}"`);
    if (own?.in !== 450) faults.push(`when D is chosen, the table has ${own ? own.in + ' incoming' : 'no row'} for D itself, which has 450 incoming`); assert.deepEqual(faults, []);
  });
});

import test from 'node:test';
import assert from 'node:assert/strict';
import {dag, relations, degree} from '../../scene/graph.mjs';
import {emptyScene, history, save, load} from '../../scene/model.mjs';

const diamond = (runs) => { const run = (id, f) => (...x) => { runs[id] = (runs[id] || 0) + 1; return f(...x); };
  return dag({D: {deps: ['B', 'C'], run: run('D', (b, c) => b + c)}, B: {deps: ['A'], run: run('B', a => a * 2)}, C: {deps: ['A'], run: run('C', a => a * 3)}, A: {value: 1}, far: {value: 5}, other: {deps: ['far'], run: run('other', x => x + 1)}}); };

test('a diamond computes the shared node once and leaves unrelated nodes alone', () => {
  const runs = {}, g = diamond(runs); g.evaluate(); assert.equal(g.get('D'), 5); assert.deepEqual(runs, {B: 1, C: 1, D: 1, other: 1});
  g.set('A', 2); assert.deepEqual(g.evaluate().ran, ['B', 'C', 'D']); assert.equal(g.get('D'), 10); assert.deepEqual(runs, {B: 2, C: 2, D: 2, other: 1});
  assert.deepEqual(g.evaluate().ran, []); assert.deepEqual(g.evaluate(['far']).ran, ['other']);
  const order = g.order(); for (const [a, b] of [['A', 'B'], ['A', 'C'], ['B', 'D'], ['C', 'D']]) assert.ok(order.indexOf(a) < order.indexOf(b));
});
test('a circle is refused with its path', () => {
  const f = () => 0, e = (() => { try { dag({a: {deps: ['c'], run: f}, b: {deps: ['a'], run: f}, c: {deps: ['b'], run: f}, d: {value: 1}}); } catch (x) { return x; } })();
  assert.equal(e.name, 'CycleError'); assert.equal(e.path.length, 4); assert.equal(e.path[0], e.path[3]); assert.deepEqual([...new Set(e.path)].sort(), ['a', 'b', 'c']); assert.match(e.message, /→/);
  for (let i = 0; i < 3; i++) assert.ok('abca'.includes(e.path[i] + e.path[i + 1]), 'the path follows the way data flows');
  assert.throws(() => dag({a: {deps: ['x'], run: f}}), /does not exist/);
});
test('node degree, also after deleting and undo; separate groups survive saving', () => {
  const h = history(emptyScene()), box = {shape: 'box', w: 1, h: 1, d: 1};
  h.apply([{op: 'add', type: 'material', id: 'm4', value: {name: 'D'}}, {op: 'add', type: 'object', id: 'o1', value: {name: 'A', kind: 'group'}}, {op: 'add', type: 'object', id: 'o2', value: {name: 'B', kind: 'mesh', parent: 'o1', mat: 'm4', source: box}}, {op: 'add', type: 'object', id: 'o3', value: {name: 'C', kind: 'mesh', parent: 'o1', mat: 'm4', source: box}}, {op: 'add', type: 'object', id: 'o9', value: {name: 'alone', kind: 'mesh', source: box}}]);
  const count = (id) => degree(relations(h.scene()), id);
  assert.deepEqual([count('o1'), count('m4')], [{in: 0, out: 2}, {in: 2, out: 0}]);
  h.apply([{op: 'remove', id: 'o3'}]); assert.deepEqual([count('o1').out, count('m4').in, count('o3')], [1, 1, null]);
  h.undo(); assert.deepEqual([count('o1').out, count('m4').in], [2, 2]);
  const before = relations(h.scene()), after = relations(load(save(h.scene()))); assert.equal(before.components.length, 2); assert.deepEqual(after, before); assert.equal(before.nodes.find(n => n.id === 'o9').object, 'o9');
});

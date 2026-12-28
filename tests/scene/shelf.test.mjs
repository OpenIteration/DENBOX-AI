import test from 'node:test';
import assert from 'node:assert/strict';
import {shelf} from '../../scene/shelf.mjs';
import {buildMeshes, save, load} from '../../scene/model.mjs';
import {multiply, perspective, lookAt, apply4} from '../../scene/math.mjs';

test('the shelf: the lamp first, every scene once, each one builds and can be saved', () => {
  assert.equal(shelf[0].id, 'lamp'); assert.equal(shelf.length, 18); assert.equal(new Set(shelf.map(s => s.id)).size, 18); assert.equal(new Set(shelf.map(s => s.name)).size, 18);
  for (const s of shelf) { assert.ok(s.name.length <= 14 && s.about); const x = s.make(), text = save(x); assert.equal(save(load(text)), text, s.id); const r = buildMeshes(x, x.anim.length / 2); assert.ok(r.items.length, s.id); assert.deepEqual(r.errors, [], s.id); }
});
test('the orrery ends where it began, at the same speed, and stays in a square picture', () => {
  const s = shelf.find(x => x.id === 'orrery').make(), end = s.anim.length, at = (t) => new Map(buildMeshes(s, t).items.map(x => [x.id, x])), a = at(0), b = at(end); for (const [id, x] of a) x.matrix.forEach((v, i) => assert.ok(Math.abs(v - b.get(id).matrix[i]) < 1e-9, x.name));
  for (const t of s.anim.tracks) { assert.ok(t.keys.every(k => k.ease === 'linear')); assert.equal((t.keys.at(-1).v - t.keys[0].v) % 360, 0); }
  const vp = multiply(perspective(s.camera.fov * Math.PI / 180, 1, .01, 10), lookAt(s.camera.eye, s.camera.target, s.camera.up));
  for (let i = 0; i < 48; i++) for (const x of buildMeshes(s, end * i / 48).items) if (x.name !== 'Table') for (let k = 0; k < x.mesh.pos.length; k += 9) { const p = apply4(multiply(vp, x.matrix), x.mesh.pos.subarray(k, k + 3)); assert.ok(Math.abs(p[0] / p[3]) < .97 && Math.abs(p[1] / p[3]) < .97, x.name); }
});

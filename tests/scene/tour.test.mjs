import test from 'node:test';
import assert from 'node:assert/strict';
import {tour, handover} from '../../scene/tour.mjs';
import {lamp, buildMeshes} from '../../scene/model.mjs';
import {starts} from '../../scene/starts.mjs';
import {dist} from '../../scene/math.mjs';

const canon = JSON.stringify, scene = lamp(), built = buildMeshes(scene, 0), way = tour(scene, {built, aspect: 1.6});
// Time that is turned by hand, for the frames and for the rests
function hand() { let q = [], n = 0, t = 0, waits = new Map(); return {frame: f => { q.push([++n, f]); return n; }, cancel: i => { q = q.filter(x => x[0] !== i); }, wait: {set: (f, ms) => { waits.set(++n, [t + ms, f]); return n; }, clear: i => waits.delete(i)},
  step(k = 1) { while (k--) { t += 1000 / 60; for (const [i, [at, f]] of [...waits]) if (at <= t && waits.delete(i)) f(); const l = q; q = []; for (const [, f] of l) f(t); } }, idle: () => !q.length, asleep: () => !q.length && !waits.size}; }
const turn = () => new Promise(r => setTimeout(r)), roll = async (c, k) => { for (let i = 0; i < k; i++) { c.step(); if (i % 5 === 0) await turn(); } await turn(); };

test('three to five pictures, named, the first one the camera of the scene, and the scene is not touched', () => {
  const before = canon(scene); for (const s of [scene, ...starts.slice(1, 4).map(x => x.make())]) { const w = tour(s, {aspect: 1.6}); assert.ok(w.shots.length >= 3 && w.shots.length <= 5, s.name); w.shots.forEach(x => { assert.ok(x.title && x.rest > 0); assert.ok([...x.camera.eye, ...x.camera.target].every(Number.isFinite)); }); assert.deepEqual(w.shots[0].camera.eye, s.camera.eye); }
  assert.equal(canon(scene), before);
});
test('any moment in both directions, and nothing jumps where the way is free', () => {
  let last = null; for (let ms = 0; ms <= way.length; ms += 16) { const a = way.at(ms); assert.ok(a.camera.eye.every(Number.isFinite)); if (last && !way.legs.some(l => l.cut)) assert.ok(dist(last.eye, a.camera.eye) < .2, 'at ' + ms); last = a.camera; }
  assert.equal(canon(way.at(900)), canon(way.at(900))); assert.deepEqual(way.at(-5).camera.eye, way.at(0).camera.eye);
});
test('next, back, pause and skip: it ends where the person was, and draws nothing at rest', async () => {
  const c = hand(), from = {...scene.camera, eye: [scene.camera.eye[0] + .1, scene.camera.eye[1], scene.camera.eye[2]]}, seen = [], r = way.run(f => seen.push(f), {from, clock: c, wait: c.wait}); await roll(c, 60); assert.equal(r.shot, 0);
  r.pause(); r.next(); await roll(c, 200); assert.equal(r.shot, 1); assert.ok(c.asleep(), 'paused'); const n = seen.length; await roll(c, 300); assert.equal(seen.length, n); assert.equal(r.shot, 1); r.back(); await roll(c, 200); assert.equal(r.shot, 0);
  r.resume(); await roll(c, 700); assert.ok(r.shot > 0, 'it goes on by itself'); r.skip(); await roll(c, 200); assert.equal(r.over, true); assert.deepEqual(await r.done, {finished: true}); assert.ok(dist(seen.at(-1).camera.eye, from.eye) < 1e-9); assert.ok(c.asleep());
});
test('a hand takes the view where it is; reduced motion shows each picture at once and waits', async () => {
  const c = hand(), seen = [], r = way.run(f => seen.push(f), {clock: c, wait: c.wait}); await roll(c, 40); r.next(); c.step(8); r.take(); const n = seen.length; await roll(c, 60); assert.equal(seen.length, n); assert.equal(r.over, true);
  const d = hand(), quiet = [], q = way.run(f => quiet.push(f), {reduced: true, clock: d, wait: d.wait}); await turn(); assert.ok(d.asleep()); q.next(); await turn(); assert.ok(d.asleep()); assert.equal(q.shot, 1); assert.ok(dist(quiet.at(-1).camera.eye, way.shots[1].camera.eye) < 1e-9); assert.ok(quiet.length <= 3);
});
test('on the way home: next goes on home, back returns to the picture it left; a rest that began before motion was reduced ends nothing', async () => {
  const last = way.shots.length - 1, at_ = async () => { const c = hand(), r = way.run(() => {}, {auto: false, clock: c, wait: c.wait}); await roll(c, 60); r.go(last); await roll(c, 300); r.next(); await roll(c, 6); assert.equal(r.shot, -1); return [c, r]; };
  { const [c, r] = await at_(); r.next(); assert.equal(r.shot, -1); await roll(c, 300); assert.equal(r.over, true); } { const [c, r] = await at_(); r.back(); assert.equal(r.shot, last); await roll(c, 300); assert.equal(r.over, false); r.skip(); await roll(c, 5); r.next(); r.skip(); await roll(c, 300); assert.equal(r.over, true); }
  let quiet = false; const c = hand(), r = way.run(() => {}, {reduced: () => quiet, clock: c, wait: c.wait}); await roll(c, 20); assert.equal(r.shot, 0); quiet = true; await roll(c, 900); assert.equal(r.shot, 0);
});
test('from one scene into the next: both at the ends, both in the picture that warms the chip', () => {
  const b = starts[4].make(), B = buildMeshes(b, 0), f = handover(scene, b, {builtA: built, builtB: B}); assert.ok(f.ms >= 220 && f.ms <= 1200, String(f.ms)); assert.equal(f.at(0).items.length, built.items.length); assert.equal(f.at(1).items.length, B.items.length);
  assert.ok(dist(f.at(0).camera.eye, scene.camera.eye) < 1e-6); assert.ok(dist(f.at(1).camera.eye, b.camera.eye) < 1e-6); assert.ok(f.warm().items.length > Math.max(built.items.length, B.items.length));
});

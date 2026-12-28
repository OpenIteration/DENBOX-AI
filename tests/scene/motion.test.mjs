import test from 'node:test';
import assert from 'node:assert/strict';
import {lamp, apply, sceneAt, validateScene, buildMeshes} from '../../scene/model.mjs';
import {shelf} from '../../scene/shelf.mjs';
import {rayTri, sub, dist, dot, cross, norm, apply as move} from '../../scene/math.mjs';
import {play, spring, ease, ripple, within, flight, pilot, morph, pace} from '../../scene/motion.mjs';

const near = (a, b, e, why = '') => assert.ok(Math.abs(a - b) <= e, `${why} ${a} is not ${b}`);
// A clock that runs by hand
function hand(ms = 1000 / 120) { let now = 1000, id = 0; const q = new Map(); return {frame: f => { q.set(++id, f); return id; }, cancel: i => q.delete(i), waiting: () => q.size, step(n = 1) { while (n-- > 0) { now += ms; const l = [...q.values()]; q.clear(); l.forEach(f => f(now)); } }}; }
const things = Object.fromEntries(['lamp', 'room', 'house', 'stage', 'bridge'].map(id => { const s = shelf.find(x => x.id === id).make(); return [id, {s, items: buildMeshes(s).items}]; }));
// Independent of the module: does the way of the eye cut any triangle?
function cuts(f, items, n = 240) {
  const p = Array.from({length: n + 1}, (_, i) => f(i / n).eye);
  for (const it of items) { if (!it.mesh) continue; const {pos, idx} = it.mesh, w = []; for (let i = 0; i < pos.length; i += 3) w.push(move(it.matrix, [pos[i], pos[i + 1], pos[i + 2]])); const lo = [0, 1, 2].map(k => Math.min(...w.map(x => x[k]))), hi = [0, 1, 2].map(k => Math.max(...w.map(x => x[k])));
    for (let i = 0; i < n; i++) { const a = p[i], b = p[i + 1]; if (dist(a, b) < 1e-9 || [0, 1, 2].some(k => Math.max(a[k], b[k]) < lo[k] || Math.min(a[k], b[k]) > hi[k])) continue; for (let j = 0; j < idx.length; j += 3) if (rayTri(a, sub(b, a), w[idx[j]], w[idx[j + 1]], w[idx[j + 2]], 0, 1)) return it.name; } }
  return null;
}

test('a move leaves at once, never overshoots, ends exactly, in time, and then rests', async () => {
  const c = hand(), seen = []; const p = play(v => seen.push(v), {ms: 300, clock: c}); c.step(1); assert.ok(seen[0] > 0, 'no dead first frame'); c.step(60);
  assert.equal(seen.at(-1), 1); assert.ok(seen.every((v, i) => !i || v >= seen[i - 1]) && seen.length * 1000 / 120 <= 310); assert.equal(c.waiting(), 0); assert.equal(p.running, false); assert.deepEqual(await p.done, {finished: true});
});
test('turning round keeps the speed: no jump in place or pace, back to exactly 0, from any moment', () => {
  for (const stop of [2, 6, 12, 20, 30]) {
    const c = hand(), v = []; const p = play(x => v.push(x), {ms: 300, clock: c}); c.step(stop); const before = p.velocity, i = v.length; p.reverse(); near(p.velocity, before, 1e-12); c.step(1);
    near(v[i] - v[i - 1], before / 120, .035, 'the first step after'); assert.ok(p.velocity < before); c.step(80); assert.equal(v.at(-1), 0); assert.ok(Math.min(...v) >= 0 && Math.max(...v) <= 1); assert.equal(c.waiting(), 0);
    p.reverse(); c.step(5); p.reverse(); c.step(3); p.to(1); c.step(80); assert.equal(v.at(-1), 1);
  }
});
test('where nothing has to move, done is over', async () => {
  const c = hand(), p = play(() => {}, {ms: 300, clock: c}); c.step(9); p.stop(); assert.deepEqual(await p.done, {finished: false}); p.to(p.value); assert.deepEqual(await p.done, {finished: true}); assert.equal(c.waiting(), 0);
});
test('reduced motion, no clock, stopping, signals, a stalled frame, a hand', async () => {
  const c = hand(), v = []; play(x => v.push(x), {reduced: true, clock: c}); assert.deepEqual(v, [1]); assert.equal(c.waiting(), 0);
  let quiet = false; const w = [], p = play(x => w.push(x), {reduced: () => quiet, clock: c}); c.step(4); quiet = true; c.step(1); assert.equal(w.at(-1), 1); assert.equal(c.waiting(), 0);
  const stop = new AbortController(), q = play(() => {}, {signal: stop.signal, clock: c}); c.step(8); const at = q.value; stop.abort(); q.to(0); c.step(5); assert.equal(q.value, at); assert.equal(c.waiting(), 0); assert.deepEqual(await q.done, {finished: false});
  const slow = hand(900), s = []; play(x => s.push(x), {ms: 300, clock: slow}); slow.step(2); assert.ok(s[1] < .75, 'a stall does not swallow the move');
  const h = play(() => {}, {from: 0, to: 0, clock: c}); h.hold(.2); h.hold(.3); assert.equal(h.value, .3); assert.equal(c.waiting(), 0); h.release(1); c.step(80); assert.equal(h.value, 1);
});
test('springs do not depend on the frame rate; waves and curves', () => {
  for (const o of [{}, {damping: 12}, {damping: 90}]) { const a = spring({...o, rest: 0}).to(1), b = spring({...o, rest: 0}).to(1); for (let i = 0; i < 30; i++) a.step(.01); b.step(.3); near(a.value, b.value, 1e-9); near(a.velocity, b.velocity, 1e-7); }
  const s = spring({value: [0, 0]}).to([1, 2]); let top = 0; for (let i = 0; i < 200; i++) top = Math.max(top, s.step(1 / 60).value[0]); assert.ok(top <= 1); assert.deepEqual(s.value, [1, 2]); assert.ok(s.still);
  for (const f of Object.values(ease)) assert.deepEqual([f(0), f(1), f(-1), f(2)], [0, 1, 0, 1]);
  assert.deepEqual(ripple([[0, 0, 0], [1, 0, 0], [4, 0, 0]], [0, 0, 0], {spread: 80}), [0, 20, 80]); assert.deepEqual(ripple([], [0, 0]), []); assert.deepEqual([within(0, 20, 100, 120), within(1, 20, 100, 120)], [0, 1]);
});
test('a flight ends exactly, keeps the horizon, and never enters objects', () => {
  let ways = 0; for (const [id, {s, items}] of Object.entries(things)) {
    const a = s.camera, r = dist(a.eye, a.target), T = a.target; for (const [yaw, pitch, k] of [[1.2, .3, 1], [3.1, .2, .7], [-2, .9, .5], [2.5, .05, .4], [0, 1.5, .8]]) {
      const b = {eye: [T[0] + Math.sin(yaw) * Math.cos(pitch) * r * k, T[1] + Math.sin(pitch) * r * k, T[2] + Math.cos(yaw) * Math.cos(pitch) * r * k], target: [...T], up: [0, 1, 0], fov: 40}, f = flight(a, b, {things: items});
      assert.deepEqual(f(0).eye, [...a.eye]); assert.deepEqual(f(1), b); assert.ok(f.ms >= 220 && f.ms <= 360); if (f.cut) continue; ways++; assert.equal(cuts(f, items), null, id);
      for (let i = 1; i < 40; i++) { const c = f(i / 40), z = norm(sub(c.eye, c.target)), side = cross(c.up, z); near(side[1], 0, 1e-9, 'rolled'); assert.ok(dot(c.up, [0, 1, 0]) >= 0 && c.eye.every(Number.isFinite)); }
    }
  }
  assert.ok(ways >= 20, 'only ' + ways + ' of 25 had a way');
  // A wall in the middle is passed around; out of a closed box there is no way, and it says so
  const wall = {min: [-.6, -.1, -.6], max: [.6, .5, .6]}, A = {eye: [0, .2, 2], target: [0, .2, 1.5], up: [0, 1, 0], fov: 40}, B = {...A, eye: [0, .2, -2], target: [0, .2, -1.5]}, f = flight(A, B, {things: [wall]}); assert.equal(f.cut, false);
  for (let i = 0; i <= 400; i++) { const e = f(i / 400).eye; assert.ok(!e.every((v, k) => v >= wall.min[k] && v <= wall.max[k])); }
  const room = buildMeshes(apply(lamp(), [{op: 'add', type: 'object', id: 'o900', value: {name: 'Closed', kind: 'mesh', source: {shape: 'box', w: 1, h: 1, d: 1}, transform: {t: [0, 5, 0], r: [0, 0, 0], s: [1, 1, 1]}}}]).scene).items, g = flight({...A, eye: [0, 5, .1], target: [0, 5, 0]}, B, {things: room}); assert.equal(g.cut, true); assert.deepEqual([g(.2).eye, g(.8).eye], [[0, 5, .1], B.eye]);
});
test('a camera sent elsewhere in mid-air keeps its speed and stays outside', () => {
  const {s, items} = things.lamp, c = hand(), eyes = [], p = pilot(k => eyes.push(k.eye), s.camera, {things: items, clock: c}), step = (i) => sub(eyes[i], eyes[i - 1]);
  p.to({eye: [-.7, .3, -.5], target: [0, .2, 0], up: [0, 1, 0], fov: 34}); c.step(9); const i = eyes.length, v = step(i - 1), far = step(i - 2); p.to({eye: [0, .9, .5], target: [0, .1, 0], up: [0, 1, 0], fov: 40}); c.step(1);
  assert.ok(dist(step(i), v) < .4 * dist(v, [0, 0, 0]) + 3 * dist(v, far), 'a jerk'); c.step(90); assert.deepEqual(eyes.at(-1), [0, .9, .5]); assert.equal(c.waiting(), 0);
  let n = 0; for (let k = 1; k < eyes.length; k++) if (cuts(t => ({eye: t < .5 ? eyes[k - 1] : eyes[k]}), items, 1)) n++; assert.equal(n, 0);
});
test('scenes run into each other: exact ends, valid between, linked things together, nothing saved is touched', () => {
  const a = lamp(), b = apply(a, [{op: 'set', id: 'o1', path: 'transform.t.x', value: .1}, {op: 'set', id: 'm1', path: 'color', value: [.2, .4, .6]}, {op: 'set', id: 'o6', path: 'source.bend', value: .04}, {op: 'remove', id: 'o14'}]).scene, before = JSON.stringify([a, b]), f = morph(a, b, {timeA: 1});
  const plain = (s, t) => { const x = sceneAt(s, t); return {...x, anim: {...x.anim, tracks: []}}; }; assert.deepEqual(f(0), plain(a, 1)); assert.deepEqual(f(1), plain(b, 0)); const m = f(.5); validateScene(m);
  near(m.objects.o1.transform.t[0], .05, 1e-9); near(m.objects.o6.source.bend, .02, 1e-9); near(m.objects.o8.transform.r[2], 22.5, 1e-9, 'hinge'); assert.ok(!f(1).objects.o14); assert.equal(JSON.stringify([a, b]), before);
  assert.deepEqual(f.build(.5).ran.filter(x => x.startsWith('mesh')), ['mesh:o6'], 'only the bent arm is made anew');
  const list = shelf.map(s => s.make()); for (let i = 0; i < list.length; i += 3) { const x = list[i], y = list[(i + 1) % list.length], g = morph(x, y); for (const t of [1e-6, .2, .5, .8, 1 - 1e-6]) { validateScene(g(t)); assert.deepEqual(g.build(t).errors, []); } for (const l of x.links) { const k = y.links.find(z => z.artifact === l.artifact); if (k) assert.ok(g.pairs.some(q => q[0] === l.object && q[1] === k.object)); }
    // no thing jumps: between two close moments every part moves only a little
    let last = null; for (let k = 1; k < 200; k++) { const now = new Map(g.build(k / 200).items.map(o => [o.id, o.matrix])); if (last) for (const [id, q] of now) if (last.has(id)) assert.ok(dist(q.slice(12, 15), last.get(id).slice(12, 15)) < .12 * dist(x.camera.eye, x.camera.target) + .12 * dist(y.camera.eye, y.camera.target), id + ' jumps'); last = now; } }
});

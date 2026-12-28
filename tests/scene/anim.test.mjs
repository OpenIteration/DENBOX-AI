import test from 'node:test';
import assert from 'node:assert/strict';
import {lamp, save} from '../../scene/model.mjs';
import {at, sample, frames, advance, timeOf, frameOf} from '../../scene/anim.mjs';

const hinge = (s, t) => at(s, t).objects.o8.transform.r[2];
test('the hinge is at 0, 45 and 90 degrees at 0, 1 and 2 seconds, and the same going back', () => {
  const s = lamp(), before = save(s); assert.deepEqual([hinge(s, 0), hinge(s, 1), hinge(s, 2)], [0, 45, 90]);
  const there = [], back = []; for (let i = 0; i <= 60; i++) there.push(JSON.stringify(at(s, i / 30))); for (let i = 60; i >= 0; i--) back.unshift(JSON.stringify(at(s, i / 30))); assert.deepEqual(back, there);
  assert.equal(save(s), before, 'scrubbing changes nothing that is saved');
  const moment = at(s, 1); moment.objects.o8.transform.r[2] = 7; assert.equal(save(s), before);
});
test('easing, steps, holding at the ends, playing', () => {
  const k = (ease, v = [0, 8]) => ({keys: [{t: 0, v: v[0], ease}, {t: 2, v: v[1], ease: 'linear'}]});
  assert.deepEqual(['linear', 'ease-in', 'ease-out', 'ease-in-out', 'step'].map(e => sample(k(e), .5)), [2, .5, 3.5, 1.25, 0]);
  for (const e of ['linear', 'ease-in', 'step']) assert.deepEqual([sample(k(e), -1), sample(k(e), 2), sample(k(e), 9)], [0, 8, 8]);
  assert.deepEqual(sample(k('linear', [[0, 0, 0], [2, 4, 6]]), 1), [1, 2, 3]);
  const s = lamp(), f = frames(s, 0, 2); assert.equal(f.length, 61); assert.deepEqual([f[30].t, f[60].t, f[0].name], [1, 2, '00001']); assert.deepEqual(frames(s, 2, 1).at(-1).t, 1);
  assert.deepEqual(advance(s, 1.5, 1), {t: 2, ended: true}); assert.deepEqual(advance(s, .5, 1, {speed: -1, loop: true}), {t: 1.5, ended: false});
});
test('the last frame is the very end, also when the length is no whole number of frames', () => {
  const s = {anim: {length: 2.01, fps: 24, tracks: []}}, all = [...frames(s)]; assert.equal(all.at(-1).t, 2.01); assert.equal(timeOf(s, frameOf(s, 2.01)), 2.01); assert.ok(timeOf(s, frameOf(s, 2.01) + 1) >= 2.01); for (let f = 0; f < all.length; f++) assert.equal(frameOf(s, timeOf(s, f)), f); const w = {anim: {length: 2, fps: 30, tracks: []}}; assert.equal([...frames(w)].length, 61); assert.equal(frameOf(w, 2), 60);
});

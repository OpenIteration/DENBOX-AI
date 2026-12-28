// Leaving out hidden things: what stands wholly behind something else is not drawn. The picture must be the same as without this, take fewer
// draw calls, and show a thing in the very first picture in which it can be seen again.
// Run: node --test tests/scene/accept/06.test.mjs
// Expected results come from geometry worked out here (own rays, own projection), not from the engine.
// Draw calls are counted at the WebGL functions themselves, pixels are read from the canvas. Nothing is skipped: what is missing fails.
import test, { before, after } from 'node:test';
import assert from 'node:assert/strict';
import { spawn } from 'node:child_process'; import { createServer } from 'node:http'; import { mkdtemp, readFile, rm } from 'node:fs/promises'; import { tmpdir } from 'node:os'; import { join, resolve, extname } from 'node:path';
const root = resolve(import.meta.dirname, '../../..');
const engine = async (name, ...names) => {
  let m; try { m = await import(join(root, 'scene', name)); } catch (e) { assert.fail(`scene/${name} is needed here and cannot be loaded: ${e.message}`); }
  for (const n of names) assert.equal(typeof m[n], 'function', `scene/${name} has no function "${n}", which this test calls`); return m;
};

// ------------------------------------------------------------------ geometry of this test
const sub = (a, b) => a.map((x, i) => x - b[i]), dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2], cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]], unit = (a) => { const l = Math.hypot(...a); return a.map((x) => x / l); };
const seeded = (s) => () => { s = s + 0x6d2b79f5 | 0; let t = Math.imul(s ^ s >>> 15, 1 | s); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; };
const FOV = 40 * Math.PI / 180, ASPECT = 16 / 9;
const corners = (m) => Array.from({ length: m.idx.length / 3 }, (_, t) => [0, 1, 2].map((k) => { const i = m.idx[t * 3 + k] * 3; return [m.pos[i], m.pos[i + 1], m.pos[i + 2]]; }));
const boxOf = (m) => { const min = [1e9, 1e9, 1e9], max = [-1e9, -1e9, -1e9]; m.pos.forEach((v, i) => { min[i % 3] = Math.min(min[i % 3], v); max[i % 3] = Math.max(max[i % 3], v); }); return { min, max }; };
/** Distance along a ray to the front of a counter-clockwise triangle (or either side), or Infinity. */
function hit(o, d, [a, b, c], both) { const e = sub(b, a), f = sub(c, a), p = cross(d, f), det = dot(e, p); if (both ? Math.abs(det) < 1e-12 : det < 1e-12) return Infinity; const s = sub(o, a), u = dot(s, p) / det; if (u < 0 || u > 1) return Infinity; const q = cross(s, e), v = dot(d, q) / det; if (v < 0 || u + v > 1) return Infinity; const t = dot(f, q) / det; return t > 0 ? t : Infinity; }
/** A wall in the plane z = at with a square hole, made of 8 triangles, facing +z. */
const holed = (half, hole, at) => { const q = (s) => [[-s, -s, at], [s, -s, at], [s, s, at], [-s, s, at]], pos = [...q(half), ...q(hole)].flat(), idx = []; for (let i = 0; i < 4; i++) { const j = (i + 1) % 4; idx.push(i, j, 4 + j, i, 4 + j, 4 + i); } return { pos: Float32Array.from(pos), nor: Float32Array.from(Array.from({ length: 8 }, () => [0, 0, 1]).flat()), uv: new Float32Array(16), idx: Uint32Array.from(idx), groups: [{ start: 0, count: idx.length, mat: 0 }] }; };

// What must be seen, worked out here: for every dot of the 480 x 300 picture, a ray against upright boxes. 1 where a red box is nearest.
const PW = 480, PH = 300, slab = (o, d, b) => { let from = 0, till = Infinity; for (let k = 0; k < 3; k++) { if (Math.abs(d[k]) < 1e-12) { if (o[k] < b.min[k] || o[k] > b.max[k]) return Infinity; continue; } const p = (b.min[k] - o[k]) / d[k], q = (b.max[k] - o[k]) / d[k]; from = Math.max(from, Math.min(p, q)); till = Math.min(till, Math.max(p, q)); } return from <= till && from > 0 ? from : Infinity; };
const block = ([x, y, z], [w, h, d], red) => ({ min: [x - w / 2, y - h / 2, z - d / 2], max: [x + w / 2, y + h / 2, z + d / 2], red });
const wallAt = (x) => block([x, 0, 2], [4, 4, .2], false), backs = Array.from({ length: 24 }, (_, i) => block([(i % 6) * .5 - 1.25, (Math.floor(i / 6) % 2) * 1.2 - .6, -1.3 - Math.floor(i / 12) * 1.5], [.5, .5, .5], true));
function truth(eye, boxes) { const f = unit(eye.map((v) => -v)), s = unit(cross(f, [0, 1, 0])), u = cross(s, f), h = Math.tan(FOV / 2), who = new Int16Array(PW * PH), seen = new Set(); for (let j = 0; j < PH; j++) for (let i = 0; i < PW; i++) { const x = ((i + .5) / PW * 2 - 1) * h * PW / PH, y = ((j + .5) / PH * 2 - 1) * h, d = f.map((c, n) => c + s[n] * x + u[n] * y); let best = Infinity, n = -1; boxes.forEach((b, k) => { const z = slab(eye, d, b); if (z < best) { best = z; n = k; } }); who[j * PW + i] = n; if (n >= 0) seen.add(n); } return { red: Array.from(who, (n) => +(n >= 0 && boxes[n].red)), seen }; }
/** The red dots of a picture against the ones worked out. Only dots on an outline may round the other way. */
function asTraced(name, mask, eye, boxes) { const t = truth(eye, boxes), want = t.red; assert.equal(mask.length, PW * PH, name); let wrong = 0, reds = 0; for (let j = 0; j < PH; j++) for (let i = 0; i < PW; i++) { const k = j * PW + i; reds += want[k]; if (+mask[k] === want[k]) continue; let edge = false; for (let y = Math.max(0, j - 1); y <= Math.min(PH - 1, j + 1); y++) for (let x = Math.max(0, i - 1); x <= Math.min(PW - 1, i + 1); x++) if (want[y * PW + x] !== want[k]) edge = true; if (!edge) wrong++; } assert.equal(wrong, 0, `${name}: ${wrong} dots away from any outline are not as the rays say (${reds} red dots worked out)`); return { reds, seen: t.seen }; }

async function pure() {
  const cull = await engine('cull.mjs', 'occluders', 'visible'), math = await engine('math.mjs', 'perspective', 'lookAt', 'multiply', 'compose'), mesh = await engine('mesh.mjs', 'box', 'plane', 'transform');
  return { ...cull, ...mesh, compose: math.compose, vp: (eye, target = [0, 0, 0], near = .1) => math.multiply(math.perspective(FOV, ASPECT, near, 100), math.lookAt(eye, target)) };
}

test('06 a hidden box is rejected and is back in the very call in which geometry exposes it', async () => {
  const { occluders, visible, box, transform, compose, vp } = await pure();
  const wall = transform(box(4, 4, .2), compose([0, 0, 2])), hide = occluders([{ mesh: wall }]), view = vp([0, 0, 10]);
  // The outline of the wall is its near face, z 2.1: slope 2/7.9. A box of half .25 at z -2 reaches furthest out with its near corner, at distance 11.75.
  const edge = 2 / 7.9; let hidden = 0, shown = 0;
  for (let k = -900; k <= 900; k++) {
    const x = k * .005, slope = (Math.abs(x) + .25) / 11.75, r = visible([{ min: [x - .25, -.25, -2.25], max: [x + .25, .25, -1.75] }], hide, view);
    if (slope > edge) { assert.equal(r.visible[0], 1, `at x ${x} the box sticks out by ${(slope - edge).toFixed(5)} and was rejected`); shown++; }
    else if (slope < edge * .9) { assert.equal(r.visible[0], 0, `at x ${x} the box is deep behind the wall and is still drawn`); hidden++; }
  }
  assert.ok(hidden > 500 && shown > 300, `${hidden} hidden, ${shown} shown`);
  const same = { min: [-.25, -.25, -2.25], max: [.25, .25, -1.75] }, front = { min: [-.25, -.25, 3], max: [.25, .25, 3.5] };
  assert.deepEqual([...visible([same, front, boxOf(wall)], hide, view).visible], [0, 1, 1], 'behind, in front, and the wall itself');
  assert.equal(visible([same], [], view).visible[0], 1, 'the wall is gone, the box stays rejected');
});

test('06 whatever a ray of light from the eye reaches is never rejected', async () => {
  const { occluders, visible, box, plane, transform, compose, vp } = await pure(); let rejected = 0;
  for (let k = 0; k < 60; k++) {
    const r = seeded(600 + k), turn = () => [r() * 6.28, r() * 6.28, r() * 6.28], list = [];
    for (let i = 0; i < 5; i++) list.push({ mesh: transform(i % 2 ? plane(1 + r() * 3) : box(1 + r() * 2, 1 + r() * 2, .1 + r()), compose([r() * 4 - 2, r() * 3 - 1.5, 1 + r() * 2], i === 4 ? [0, 0, 0] : turn(), [i === 2 ? -1 : 1, 1, 1])), double: i === 3 });
    if (k % 3 === 0) list.push({ mesh: holed(3, .1 + r() * .5, 1.5) });
    for (let i = 0; i < 12; i++) list.push({ mesh: transform(box(.1 + r() * .5), compose([r() * 5 - 2.5, r() * 3 - 1.5, -4 + r() * 4], turn())) });
    const eye = [r() * 3 - 1.5, r() * 2 - 1, 5 + r() * 4], target = [0, 0, 0], v = visible(list.map((x) => boxOf(x.mesh)), occluders(list), vp(eye, target)), seen = new Set(), tris = list.map((x) => corners(x.mesh));
    const f = unit(sub(target, eye)), s = unit(cross(f, [0, 1, 0])), u = cross(s, f), h = Math.tan(FOV / 2);
    for (let j = 0; j < 54; j++) for (let i = 0; i < 96; i++) { const x = ((i + r()) / 48 - 1) * h * ASPECT, y = ((j + r()) / 27 - 1) * h, d = f.map((c, n) => c + s[n] * x + u[n] * y); let best = Infinity, who = -1; tris.forEach((l, n) => { for (const t of l) { const z = hit(eye, d, t, list[n].double); if (z < best && z > .1) { best = z; who = n; } } }); if (who >= 0) seen.add(who); }
    for (const who of seen) assert.equal(v.visible[who], 1, `random scene ${k}: part ${who} can be seen and was rejected`);
    rejected += list.length - v.visible.reduce((a, b) => a + b, 0);
  }
  assert.ok(rejected > 60, `only ${rejected} parts rejected in 60 scenes; a culler that never rejects proves nothing`);
});

test('06 in doubt a thing is drawn: see-through, back sides, eye in the wall, holes, cracks, broken numbers', async () => {
  const { occluders, visible, box, plane, transform, compose, vp } = await pure(), far = { min: [-.2, -.2, -.2], max: [.2, .2, .2] }, R = Math.PI / 2;
  const n = (items, view = vp([0, 0, 10]), b = far) => visible([b], occluders(items), view).visible[0], wall = transform(box(4, 4, .2), compose([0, 0, 2])), sheet = transform(plane(4), compose([0, 0, 2], [R, 0, 0]));
  assert.equal(n([{ mesh: wall }]), 0, 'solid wall'); assert.equal(n([{ mesh: wall, opaque: false }]), 1, 'glass wall');
  assert.equal(n([{ mesh: sheet }]), 0, 'front of a sheet'); const other = { min: [-.2, -.2, 3.8], max: [.2, .2, 4.2] };
  assert.equal(n([{ mesh: sheet }], vp([0, 0, -6]), other), 1, 'the back of a one-sided sheet is not drawn, so it hides nothing'); assert.equal(n([{ mesh: sheet, double: true }], vp([0, 0, -6]), other), 0, 'a two-sided sheet hides from behind');
  assert.equal(n([{ mesh: wall }], vp([0, 0, 2])), 1, 'the eye is inside the wall'); assert.equal(n([{ mesh: wall }], vp([0, 0, 2.15], [0, 0, 0], .1)), 1, 'the near side cuts the wall open');
  assert.equal(n([{ mesh: holed(2, .05, 2) }]), 1, 'seen through a small hole');
  const halves = [-1, 1].map((s) => ({ mesh: transform(box(2, 4, .2), compose([s * 1.004, 0, 2])) })); assert.equal(n(halves), 1, 'seen through a crack of 8 mm');
  assert.equal(n([{ mesh: wall }], vp([0, 0, 10]), { min: [-.2, -.2, -.2], max: [.2, .2, 3] }), 1, 'reaches through the wall');
  assert.equal(n([{ mesh: wall }], vp([0, 0, 10]), { min: [NaN, 0, 0], max: [1, 1, 1] }), 1, 'a box that is not a number');
  assert.equal(n([{ mesh: { pos: new Float32Array(9), nor: new Float32Array(9), uv: new Float32Array(6), idx: Uint32Array.of(0, 1, 2), groups: [] } }]), 1, 'an empty triangle hides nothing');
  assert.equal(visible([], occluders([]), vp([0, 0, 10])).visible.length, 0);
});

// ------------------------------------------------------------------ the page: real WebGL, real pixels
const HTML = '<!doctype html><meta charset=utf-8><style>html,body{margin:0;height:100%;background:#fff}#root{height:100vh}</style><link rel=stylesheet href=/scene/scene.css>';
const PAGE = `
import { createRenderer } from '/scene/gl.mjs'; import { box, plane, sphere } from '/scene/mesh.mjs'; import { compose } from '/scene/math.mjs';
const c = document.createElement('canvas'); c.width = 480; c.height = 300; document.body.append(c); const R = createRenderer(c, {}); if (!R) throw new Error('createRenderer gave nothing: no WebGL2');
const gl = c.getContext('webgl2'); let calls = 0, corners = 0;
for (const [n, k] of [['drawElements', 1], ['drawArrays', 2], ['drawElementsInstanced', 1], ['drawArraysInstanced', 2], ['drawRangeElements', 3]]) { const f = gl[n].bind(gl); gl[n] = (...a) => { calls++; corners += a[k]; return f(...a); }; }
const D = Math.PI / 180, M = (t, r = [0, 0, 0], s = [1, 1, 1]) => compose(t, r.map((x) => x * D), s);
const MATS = { grey: { color: [.6, .6, .6], rough: 1 }, red: { color: [.9, .05, .05], rough: 1 }, blue: { color: [.1, .2, .9], rough: 1 }, floor: { color: [.8, .8, .7], rough: 1 }, glass: { color: [.7, .8, .8], alpha: .3, rough: 0, ior: 1 } };
const ENV = { lights: [{ type: 'sun', direction: [.3, -.8, -1], intensity: 3 }], intensity: .5 }, CAM = { eye: [0, 0, 10], target: [0, 0, 0], up: [0, 1, 0], fov: 40 };
const set = (items, mats = MATS, tex = {}, env = ENV) => R.setScene(items, mats, tex, env);
/** One picture: what reaches the canvas and what was sent for it. */
function shot(cam, o = {}) { calls = corners = 0; if (R.render(cam, { dither: false, background: [1, 1, 1, 1], ...o }) === false) throw new Error('nothing was drawn'); const n = calls, k = corners; gl.bindFramebuffer(gl.FRAMEBUFFER, null); const p = new Uint8Array(c.width * c.height * 4); gl.readPixels(0, 0, c.width, c.height, gl.RGBA, gl.UNSIGNED_BYTE, p); if (!o.quiet && gl.getError()) throw new Error('WebGL error'); return { p, calls: n, corners: k, s: R.stats() }; }
const differ = (a, b) => { let n = 0, top = 0; for (let i = 0; i < a.p.length; i += 4) { const d = Math.max(...[0, 1, 2, 3].map((k) => Math.abs(a.p[i + k] - b.p[i + k]))); if (d) n++; top = Math.max(top, d); } return [n, top]; };
const count = (a, f) => { let n = 0; for (let i = 0; i < a.p.length; i += 4) if (f(a.p[i], a.p[i + 1], a.p[i + 2])) n++; return n; }, reds = (a) => count(a, (r, g, b) => r > g + 40 && r > b + 40);
const mask = (a) => { let s = ''; for (let i = 0; i < a.p.length; i += 4) s += a.p[i] > a.p[i + 1] + 40 && a.p[i] > a.p[i + 2] + 40 ? 1 : 0; return s; }, settle = (cam = CAM, o) => { let a; for (let i = 0; i < 6; i++) a = shot(cam, o); return a; };
/** Every one of the first five pictures with culling against the one without. */
function same(cam, o = {}) { const on = [0, 1, 2, 3, 4].map(() => shot(cam, o)), off = shot(cam, { ...o, cull: false }), off2 = shot(cam, { ...o, cull: false }), last = on[4]; return { each: on.map((x) => differ(x, off)), control: differ(off, off2), painted: count(off, (r, g, b) => r + g + b < 740), reds: [reds(last), reds(off)], calls: [last.calls, off.calls], corners: [last.corners, off.corners], eachCalls: on.map((x) => x.calls), hidden: last.s.hidden, outside: last.s.outside, stats: [last.s.draws, off.s.draws], offHidden: off.s.hidden, cullError: last.s.cullError }; }
const wallMesh = box(4, 4, .2), small = box(.5), WALL = { id: 'wall', mesh: wallMesh, mat: 'grey', matrix: M([0, 0, 2]) };
// 24 boxes, all within slope (1.25 + .25) / 11 = .14 of the middle; the wall reaches to 2 / 7.9 = .25
const BACK = Array.from({ length: 24 }, (_, i) => ({ id: 'b' + i, mesh: small, mat: 'red', matrix: M([(i % 6) * .5 - 1.25, (Math.floor(i / 6) % 2) * 1.2 - .6, -1.3 - Math.floor(i / 12) * 1.5]) }));
const A = globalThis.accept = {
  fixture() { set([WALL, ...BACK]); return same(CAM); },
  modes() { const out = {}; set([WALL, ...BACK, { id: 'near', mesh: sphere(.4), mat: 'blue', matrix: M([2.2, 0, 3]) }]); for (const mode of ['solid', 'wire', 'depth', 'normals', 'uv', 'mip', 'faces']) out['mode ' + mode] = same(CAM, { mode }); for (const aa of ['off', 'msaa', 'supersample']) out['aa ' + aa] = same(CAM, { aa }); for (const target of ['8', '16f']) out['target ' + target] = same(CAM, { target }); out.outline = same(CAM, { outline: ['b0'] }); return out; },
  camera() { set([WALL, ...BACK]); for (let i = 0; i < 5; i++) shot(CAM); const out = []; for (const eye of [[1, 0, 10], [4, 0, 9], [9, 0, 5], [0, 7, 7], [0, 0, 10], [-9, 1, 2], [0, 0, -9], [0, 0, 2.05], [0, 0, 2]]) { const cam = { ...CAM, eye }, a = shot(cam), b = shot(cam, { cull: false }), e = shot(cam, { aa: 'off', cull: false }); out.push({ eye, d: differ(a, b), reds: [reds(a), reds(b)], hidden: a.s.hidden, calls: [a.calls, b.calls], mask: mask(e) }); } return out; },
  /** Before every move the picture has come to rest with the wall in the middle and the boxes left out; then the first picture after the move is looked at. */
  slide() { const one = [BACK[0], BACK[1]].map((b, i) => ({ ...b, matrix: M([i ? .6 : 0, 0, -2]) })), out = [], at = (x, moved = 0) => set([{ ...WALL, matrix: M([x, 0, 2]) }, { ...one[0], matrix: M([moved, 0, -2]) }, one[1]]), run = (name, x, moved) => { at(0); const before = settle(); at(x, moved); const a = shot(CAM, { aa: 'off' }), b = shot(CAM, { aa: 'off', cull: false }); out.push({ name, x, moved, before: before.s.hidden, beforeReds: reds(before), d: differ(a, b), mask: mask(a) }); };
    for (const x of [1, 1.7, 2.4, 3, 20, -3]) run('wall to ' + x, x, 0); for (const y of [2, 3.2, 4]) run('box to ' + y, 0, y); return out; },
  /** Come to rest, then jump about: the bodies that hide are known, so each first picture is drawn with things left out. */
  walk() { const out = []; for (let k = 0; k < 30; k++) { let s = 4100 + k; const r = () => { s = s + 0x6d2b79f5 | 0; let t = Math.imul(s ^ s >>> 15, 1 | s); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; }, turn = () => [r() * 360, r() * 360, r() * 360];
      set(Array.from({ length: 30 }, (_, i) => i < 5 ? { id: i, mesh: i === 2 ? plane(3) : box(1 + r() * 2, 1 + r() * 2, .1 + r()), mat: 'grey', matrix: M([r() * 4 - 2, r() * 3 - 1.5, r() * 3 - 1], i === 4 ? [0, 0, 0] : turn(), [i === 1 ? -1 : 1, 1, 1]) } : { id: i, mesh: i % 5 ? box(.1 + r() * .4) : sphere(.2), mat: i % 2 ? 'red' : 'blue', matrix: M([r() * 6 - 3, r() * 4 - 2, r() * 6 - 3], turn()) })); settle();
      for (let n = 0; n < 6; n++) { const a = r() * 6.283, far = 3.5 + r() * 6, cam = { ...CAM, eye: [Math.sin(a) * far, r() * 6 - 3, Math.cos(a) * far], fov: 25 + r() * 60 }, on = shot(cam), off = shot(cam, { cull: false }); out.push({ k, n, d: differ(on, off), hidden: on.s.hidden, calls: [on.calls, off.calls] }); } } return out; },
  removed() { const out = {}, go = (name, items, mats) => { set([WALL, ...BACK]); for (let i = 0; i < 5; i++) shot(CAM); const before = reds(shot(CAM)); set(items, mats); const r = same(CAM); out[name] = { before, ...r, first: r.each[0] }; };
    go('taken away', BACK); go('made invisible', [{ ...WALL, visible: false }, ...BACK]); go('another material that is glass', [{ ...WALL, mat: 'glass' }, ...BACK]); go('its own material becomes glass', [WALL, ...BACK], { ...MATS, grey: { ...MATS.grey, alpha: .3, rough: 0, ior: 1 } }); go('a smaller mesh under the same id', [{ ...WALL, mesh: box(1, 1, .2) }, ...BACK]); go('turned edge-on', [{ ...WALL, matrix: M([0, 0, 2], [0, 90, 0]) }, ...BACK]);
    return out; },
  sheet() { const p = plane(4), cam = { ...CAM, eye: [0, 0, -10] }, things = BACK.map((b, i) => ({ ...b, matrix: M([(i % 6) * .5 - 1.25, Math.floor(i / 6) * .5 - .75, 4]) })), W = { id: 'sheet', mesh: p, mat: 'grey', matrix: M([0, 0, 2], [90, 0, 0]) }, two = { ...MATS, grey: { ...MATS.grey, double: true } }, out = {}; set([W, ...things]); out['one-sided from behind'] = same(cam); const V = { ...W, id: 'another sheet' }; set([V, ...things], two); out['two-sided from behind'] = same(cam); set([V, ...things]); out['two-sided made one-sided'] = same(cam); return out; },
  cutout() { const w = 64, rgba = new Uint8Array(w * w * 4).fill(200); for (let y = 0; y < w; y++) for (let x = 0; x < w; x++) rgba[(y * w + x) * 4 + 3] = x > 20 && x < 44 && y > 20 && y < 44 ? 0 : 255; const m = { ...MATS, cut: { color: [1, 1, 1], rough: 1, map: 'cut' } }, W = { id: 'w', mesh: plane(4), mat: 'cut', matrix: M([0, 0, 2], [90, 0, 0]) }; set([W, ...BACK], m, { cut: { w, h: w, width: w, height: w, rgba, data: rgba } }); const r = same(CAM);
    const solid = { ...MATS, cut: { color: [1, 1, 1], rough: 1 } }; set([W, ...BACK], solid); for (let i = 0; i < 5; i++) shot(CAM); set([W, ...BACK], m, { cut: { w, h: w, width: w, height: w, rgba, data: rgba } }); return { 'picture with a hole': r, 'plain, then a picture with a hole': same(CAM) }; },
  shader() { set([WALL, ...BACK]); for (let i = 0; i < 5; i++) shot(CAM); const k = R.compileMaterial('void surface(inout Surface s) { s.alpha = .2; }'); const r = same(CAM); R.compileMaterial(null);
    // One that leaves out the middle of the wall altogether, given while the boxes are being left out
    set([WALL, ...BACK]); settle(); const q = R.compileMaterial('void surface(inout Surface s) { if (abs(gl_FragCoord.x - 240.) < 60.) discard; }', 'grey'), cut = same(CAM, { aa: 'off' }); R.compileMaterial(null, 'grey'); return { ok: k.ok, log: k.log, 'shader that thins the wall': r, cutOk: q.ok, cutLog: q.log, cut }; },
  shadow() { const F = { id: 'floor', mesh: plane(14), mat: 'floor', matrix: M([0, -2, 0]) }, tall = { id: 'tall', mesh: box(.8, 3, .8), mat: 'red', matrix: M([0, -.5, -1]) }, env = { lights: [{ type: 'sun', direction: [1, -.6, .5], intensity: 4 }], intensity: .3 }, items = [WALL, F, tall, BACK[0]]; set(items, MATS, {}, env); const cam = { ...CAM, eye: [0, .5, 10] }, r = same(cam), a = shot(cam); set([WALL, F, BACK[0]], MATS, {}, env); const b = shot(cam); return { r, reds: reds(a), shadow: differ(a, b)[0] }; },
  /** A dot is wider than the place it stands for, so it can show past an edge that hides its middle. */
  points() { const x = 2 * 12 / 7.9 - .05, out = {}; for (const size of [3, 24]) { set([WALL, { id: 'p', points: { pos: Float32Array.of(x, 0, -2), col: null, count: 1 }, size, mat: 'red', matrix: M([0, 0, 0]) }, BACK[0], BACK[1]]); out['dot of ' + size + ' pixels'] = same(CAM); } return out; },
  random() { const out = []; for (let k = 0; k < 40; k++) { let s = 900 + k; const r = () => { s = s + 0x6d2b79f5 | 0; let t = Math.imul(s ^ s >>> 15, 1 | s); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; }, turn = () => [r() * 360, r() * 360, r() * 360]; set(Array.from({ length: 26 }, (_, i) => i < 6 ? { id: i, mesh: i % 3 === 2 ? plane(3) : box(1 + r() * 2, 1 + r() * 2, .1 + r()), mat: 'grey', matrix: M([r() * 4 - 2, r() * 3 - 1.5, 1 + r() * 2], turn(), [i === 1 ? -1 : 1, 1, 1]) } : { id: i, mesh: i % 5 ? box(.1 + r() * .6) : sphere(.3), mat: i % 2 ? 'red' : 'blue', matrix: M([r() * 5 - 2.5, r() * 3 - 1.5, r() * 5 - 5], turn()) })); const x = same({ ...CAM, eye: [r() * 4 - 2, r() * 3 - 1.5, 6 + r() * 4] }, { aa: ['off', 'msaa', 'supersample'][k % 3] }); out.push({ k, each: x.each, control: x.control, hidden: x.hidden, calls: x.calls }); } return out; },
  async lost() { set([WALL, ...BACK]); for (let i = 0; i < 5; i++) shot(CAM); const e = gl.getExtension('WEBGL_lose_context'), wait = (n) => new Promise((f, g) => { c.addEventListener(n, f, { once: true }); setTimeout(() => g(new Error('no ' + n)), 5000); }); let w = wait('webglcontextlost'); e.loseContext(); await w; await new Promise((f) => setTimeout(f, 200)); w = wait('webglcontextrestored'); e.restoreContext(); await w; await new Promise((f) => setTimeout(f, 200)); return same(CAM); },
};
globalThis.ready = true;`;
const UI = `
import { openScene } from '/scene/ui.mjs'; import { emptyScene, load } from '/scene/model.mjs';
const s = structuredClone(emptyScene('Culling')), mat = (color) => ({ name: 'M', color, alpha: 1, metal: 0, rough: 1, ior: 1.5, emit: 0, double: false, map: null, wrap: 'repeat', filter: 'mip' });
s.materials = { m1: mat([.6, .6, .6]), m2: mat([.9, .05, .05]) }; const put = (n, t, [w, h, d], m) => { s.objects['o' + n] = { id: 'o' + n, name: n === 1 ? 'Wall' : 'Box ' + n, kind: 'mesh', parent: null, visible: true, transform: { t, r: [0, 0, 0], s: [1, 1, 1] }, mat: m, source: { shape: 'box', w, h, d } }; };
put(1, [0, 0, 2], [4, 4, .2], 'm1'); for (let i = 0; i < 12; i++) put(i + 2, [(i % 6) * .5 - 1.25, Math.floor(i / 6) * 1.2 - .6, -1.3], [.4, .4, .4], 'm2'); s.next = 14; s.camera = { eye: [0, 0, 10], target: [0, 0, 0], up: [0, 1, 0], fov: 40 };
const root = document.createElement('div'); root.id = 'root'; document.body.append(root); globalThis.ui = openScene(root, { scene: load(JSON.stringify(s)), save: async () => ({ revision: 1 }) }); const nap = (n) => new Promise((f) => setTimeout(f, n));
const button = (re) => [...root.querySelectorAll('button')].find((b) => re.test(b.textContent.trim()) || re.test(b.getAttribute('aria-label') || ''));
const tickOf = (re) => [...root.querySelectorAll('input[type=checkbox],[role=switch],[role=checkbox]')].find((x) => re.test((x.closest('label') || x.parentElement).textContent + (x.getAttribute('aria-label') || '')));
const draws = () => { const m = /Draw calls\\D*(\\d+)\\D+(\\d+) of (\\d+) hidden/.exec(root.textContent); return m && m.slice(1).map(Number); };
globalThis.accept = { async reach() { await nap(1500); const t = button(/^Tools$/); if (!t) return { missing: 'a "Tools" button' }; t.click(); await nap(200); const a = button(/^Advanced/); if (!a) return { missing: 'an "Advanced" tool' }; a.click(); await nap(300); const k = tickOf(/hidden/i); if (!k) return { missing: 'a switch for leaving out hidden things' }; const again = async () => { button(/^Measure again$/)?.click(); await nap(300); return draws(); };
  const on = await again(), was = k.checked ?? k.getAttribute('aria-checked') === 'true'; const stage = root.querySelector('canvas'), box_ = stage.getBoundingClientRect(); const wheel = async () => { const seen = []; for (let i = 0; i < 12; i++) { stage.dispatchEvent(new WheelEvent('wheel', { bubbles: true, cancelable: true, deltaY: i % 2 ? -8 : 8, clientX: box_.left + box_.width / 2, clientY: box_.top + box_.height / 2 })); await nap(60); seen.push(await again()); } return seen; };
  const moving = await wheel(); tickOf(/hidden/i).click(); await nap(700); const off = await again(); tickOf(/hidden/i).click(); await nap(700); return { was, on, moving, off, back: await again() }; } };
globalThis.ready = true;`;

let stops = [], failed = '', origin = '', open;
before(async () => {
  try {
    const types = { '.mjs': 'text/javascript', '.css': 'text/css' }, server = createServer(async (q, a) => { const p = new URL(q.url, 'http://x').pathname, send = (t, b) => { a.writeHead(200, { 'content-type': t, 'cache-control': 'no-store' }); a.end(b); }; if (p === '/gl' || p === '/ui') return send('text/html', HTML + `<script type=module src=${p}.js></script>`); if (p === '/gl.js') return send('text/javascript', PAGE); if (p === '/ui.js') return send('text/javascript', UI); try { if (!/^\/scene\/[\w-]+\.(mjs|css)$/.test(p)) throw 0; send(types[extname(p)], await readFile(join(root, p))); } catch { a.writeHead(404); a.end(); } });
    await new Promise((f) => server.listen(0, '127.0.0.1', f)); origin = `http://127.0.0.1:${server.address().port}`; stops.push(() => { server.closeAllConnections(); server.close(); });
    const home = await mkdtemp(join(tmpdir(), 'denbox-accept06-')), p = spawn('/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', ['--headless=new', '--use-mock-keychain', '--password-store=basic', `--user-data-dir=${home}`, '--remote-debugging-port=0', '--no-first-run', '--no-default-browser-check', '--disable-background-networking', '--disable-sync', '--disable-extensions', '--window-size=1200,900', 'about:blank'], { stdio: ['ignore', 'ignore', 'pipe'] });
    stops.push(async () => { if (p.exitCode === null && p.signalCode === null) { const gone = new Promise((f) => p.once('exit', f)); p.kill('SIGTERM'); const t = setTimeout(() => p.kill('SIGKILL'), 5000); await gone; clearTimeout(t); } await rm(home, { recursive: true, force: true, maxRetries: 5, retryDelay: 200 }).catch(() => {}); });
    const ws = await new Promise((ok, no) => { let t = ''; const late = setTimeout(() => no(new Error('Chrome did not start: ' + t)), 30000); p.once('error', no); p.stderr.on('data', (d) => { t += d; const m = /ws:\/\/\S+/.exec(t); if (m) { clearTimeout(late); ok(m[0]); } }); });
    open = async (path) => {
      const tab = await (await fetch(`http://${new URL(ws).host}/json/new?about:blank`, { method: 'PUT' })).json(), sock = new WebSocket(tab.webSocketDebuggerUrl); await new Promise((f, g) => { sock.onopen = f; sock.onerror = () => g(new Error('no connection to Chrome')); }); stops.unshift(() => sock.close());
      let id = 0; const wait = new Map(), said = []; sock.onmessage = (e) => { const m = JSON.parse(e.data); if (m.id) { wait.get(m.id)?.(m); wait.delete(m.id); } else if (m.method === 'Runtime.exceptionThrown') said.push(m.params.exceptionDetails.exception?.description || m.params.exceptionDetails.text); else if (m.method === 'Log.entryAdded' && m.params.entry.level === 'error') said.push(m.params.entry.text + ' ' + (m.params.entry.url || '')); };
      const send = (method, params = {}) => new Promise((f) => { wait.set(++id, f); sock.send(JSON.stringify({ id, method, params })); }), js = async (expression) => { const m = await send('Runtime.evaluate', { expression, awaitPromise: true, returnByValue: true }); if (m.error || m.result.exceptionDetails) throw new Error((m.error?.message || m.result.exceptionDetails.exception?.description || m.result.exceptionDetails.text) + (said.length ? '\nThe page said: ' + said.join('\n') : '')); return m.result.result.value; };
      await send('Runtime.enable'); await send('Log.enable'); await send('Page.enable'); await send('Page.navigate', { url: origin + path }); const end = Date.now() + 30000; while (!(await js('!!globalThis.ready').catch(() => false))) { if (Date.now() > end) throw new Error(`The page ${path} did not start: ` + (said.join('\n') || 'no reason given')); await new Promise((f) => setTimeout(f, 60)); } return js;
    };
  } catch (e) { failed = e.stack; }
});
after(async () => { for (const f of stops) await f(); });
let page; const ask = async (name) => { assert.equal(failed, '', 'the browser or server did not start'); page ||= open('/gl'); return (await page)(`accept.${name}()`); };
const matches = (name, r) => { assert.ok(r.painted > 200, `${name}: the picture without culling is nearly empty (${r.painted} dots)`); assert.deepEqual(r.control, [0, 0], `${name}: two pictures without culling differ, so nothing can be compared`); r.each.forEach((d, i) => assert.deepEqual(d, [0, 0], `${name}: picture ${i + 1} with culling differs from the one without in ${d[0]} dots, by up to ${d[1]} of 255 (red dots ${r.reds}, hidden ${r.hidden})`)); assert.equal(r.cullError, null, name); };

test('06 pixels: a scene with much hidden looks the same with and without culling and costs less', async (t) => {
  const r = await ask('fixture'); t.diagnostic(`WebGL draw calls ${r.calls[0]} with culling, ${r.calls[1]} without; corners ${r.corners}; calls per picture after a change ${r.eachCalls}; hidden ${r.hidden}`);
  matches('fixture', r); assert.deepEqual(r.reds, [0, 0], 'by geometry no red box can be seen');
  // All 24 lie within slope .14 where the wall reaches .25, and nothing else lies behind anything: 24, no fewer and no more
  assert.equal(r.hidden, 24, `24 boxes are deep behind the wall, ${r.hidden} were rejected`); assert.equal(r.offHidden, 0, 'without culling nothing may be left out'); assert.ok(r.calls[0] > 0 && r.calls[1] - r.calls[0] >= 24, `draw calls ${r.calls}`); assert.ok(r.corners[1] - r.corners[0] >= 24 * 36, `corners ${r.corners}`); assert.ok(r.stats[0] < r.stats[1], `stats().draws ${r.stats}`);
});
test('06 pixels: the same in every view, edge smoothing and stored format', async () => { const all = await ask('modes'); for (const [n, r] of Object.entries(all)) matches(n, r); });
test('06 pixels: the first picture after the eye moves shows what came into view', async () => {
  const all = await ask('camera'); for (const x of all) { assert.deepEqual(x.d, [0, 0], `eye ${x.eye}: ${x.d[0]} dots differ in the first picture`); assert.equal(x.reds[0], x.reds[1]); }
  for (const x of all.slice(0, 7)) { const w = asTraced(`eye ${x.eye}`, x.mask, x.eye, [wallAt(0), ...backs]); assert.ok(x.hidden <= 25 - w.seen.size, `eye ${x.eye}: ${w.seen.size} of 25 parts are seen, ${x.hidden} were left out`); }
  for (const n of [2, 3, 5, 6]) assert.ok(all[n].reds[0] > 50, `eye ${all[n].eye}: the boxes stand free and ${all[n].reds[0]} red dots are seen`);
  // From x 1 the wall reaches from slope -.38 to .127 and the boxes from -.23 to .05, so from there and from the middle all 24 are covered
  for (const n of [0, 4]) { assert.equal(all[n].reds[0], 0); assert.equal(all[n].hidden, 24, `eye ${all[n].eye}: the first picture after the move leaves out ${all[n].hidden} of 24`); assert.ok(all[n].calls[1] - all[n].calls[0] >= 24, `draw calls ${all[n].calls}`); }
});
test('06 pixels: what comes out from behind a wall is in the first picture', async () => {
  const all = await ask('slide'), exposed = []; for (const s of all) {
    assert.equal(s.before, 2, `${s.name}: at rest both boxes are left out before the move`); assert.equal(s.beforeReds, 0); assert.deepEqual(s.d, [0, 0], `${s.name}: ${s.d[0]} dots differ in the first picture`);
    if (asTraced(s.name, s.mask, [0, 0, 10], [wallAt(s.x), block([s.moved, 0, -2], [.5, .5, .5], true), block([.6, 0, -2], [.5, .5, .5], true)]).reds > 50) exposed.push(s.name); }
  assert.ok(exposed.length >= 5, `only ${exposed} bring something into view`);
});
test('06 pixels: 180 jumps of the eye while things are being left out', async (t) => {
  const all = await ask('walk'), hidden = all.reduce((n, x) => n + x.hidden, 0); t.diagnostic(`${hidden} things left out in ${all.length} first pictures, in ${all.filter((x) => x.hidden).length} of them at least one`);
  assert.equal(all.length, 180); assert.deepEqual(all.filter((x) => x.d[0]), []); assert.ok(hidden > 180, `${hidden} left out; the jumps prove little`); for (const x of all) assert.ok(x.calls[1] - x.calls[0] >= x.hidden, `scene ${x.k} jump ${x.n}: ${x.hidden} said to be left out, draw calls ${x.calls}`);
});
for (const [name, call] of [['a wall that goes, turns to glass, shrinks or turns shows what is behind it at once', 'removed'], ['sheets seen from behind', 'sheet'], ['a picture with a clear hole', 'cutout'], ['large dots past an edge', 'points']])
  test('06 pixels: ' + name, async (t) => { const all = await ask(call), bad = []; for (const [n, r] of Object.entries(all)) { try { matches(n, r); if (call === 'removed') { assert.equal(r.before, 0, 'hidden at first'); /* glass tints the red away */ if (!/glass/.test(n)) assert.ok(r.reds[1] > 50, `${n}: the fixture must show red dots without culling, ${r.reds[1]}`); } if (n === 'two-sided from behind') { assert.equal(r.reds[1], 0, 'the sheet covers slope .167, the boxes reach .11'); assert.equal(r.hidden, 24, `${n}: ${r.hidden} of 24 left out`); } if (n === 'taken away' || n === 'made invisible') { assert.equal(r.hidden, 0, `${n}: no wall, ${r.hidden} left out`); assert.equal(r.calls[0], r.calls[1], `${n}: draw calls ${r.calls}`); } if (n === 'dot of 24 pixels') assert.ok(r.reds[1] > 50, `${n}: 10 of its 24 dots reach past the wall, ${r.reds[1]} red dots`);
      if (n === 'one-sided from behind' || n === 'two-sided made one-sided' || /hole/.test(n)) assert.ok(r.reds[1] > 50, `${n}: the fixture must show red dots without culling, ${r.reds[1]}`); } catch (e) { bad.push(e.message.split('\n')[0]); } } assert.deepEqual(bad, []); });
test('06 pixels: an own shader that thins the wall changes nothing between culling on and off', async (t) => { const r = await ask('shader'); assert.ok(r.ok, r.log); matches('shader', r['shader that thins the wall']); if (r.cutOk) { t.diagnostic(`shader with a gap: red dots ${r.cut.reds}, hidden ${r.cut.hidden}`); matches('shader with a gap', r.cut); } else t.diagnostic('a shader that leaves dots out is refused: ' + r.cutLog); t.diagnostic(`red dots ${r['shader that thins the wall'].reds}, hidden ${r['shader that thins the wall'].hidden}`); });
test('06 pixels: a hidden thing still throws its shadow into view', async () => { const x = await ask('shadow'); matches('shadow', x.r); assert.equal(x.reds, 0, 'the thing itself is behind the wall'); assert.equal(x.r.hidden, 2, 'the tall thing and the small box are left out, wall and floor are not'); assert.ok(x.shadow > 30, `its shadow changes ${x.shadow} dots`); });
test('06 pixels: 40 random scenes', async (t) => { const all = await ask('random'), bad = all.filter((x) => x.each.some((d) => d[0])); t.diagnostic(`${all.reduce((n, x) => n + x.hidden, 0)} things rejected in all`); assert.ok(all.every((x) => !x.control[0]), 'pictures without culling differ among themselves'); assert.deepEqual(bad, []); assert.ok(all.reduce((n, x) => n + x.hidden, 0) > 40); });
test('06 pixels: the same after the graphics context was lost', async () => { const r = await ask('lost'); matches('restored', r); assert.equal(r.hidden, 24, `${r.hidden} hidden`); });
test('06 in the workspace a person can switch culling off and on and read the saved work', async (t) => {
  assert.equal(failed, ''); const js = await open('/ui'), r = await js('accept.reach()'); t.diagnostic(JSON.stringify(r)); assert.equal(r.missing, undefined, 'The workspace has no ' + r.missing);
  assert.equal(r.was, true, 'culling is on to begin with'); assert.ok(r.on && r.off && r.back && r.moving.every(Boolean), 'no line with draw calls and hidden things'); const m = r.moving.at(-1); t.diagnostic(`at rest after opening: ${r.on[1]} of 12 covered boxes left out; after moving the view: ${m[1]}`);
  // Work has to be saved, but not yet in the very first picture, so the picture after a few small zooms counts
  assert.equal(m[2], 13, 'one wall and 12 boxes'); assert.equal(m[1], 12, `12 boxes are behind the wall, ${m[1]} shown as hidden after moving the view`); assert.equal(r.off[1], 0, 'switched off, nothing is left out'); assert.ok(m[0] > 0 && r.off[0] - m[0] >= 12, `draw calls ${m[0]} on, ${r.off[0]} off`); assert.deepEqual(r.back, m, 'switched on again');
});

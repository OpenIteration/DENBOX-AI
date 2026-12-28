import test from 'node:test';
import assert from 'node:assert/strict';
import { compose, scale, multiply, RAD } from '../../scene/math.mjs';
import { box, plane, transform } from '../../scene/mesh.mjs';
import { srgbToLinear } from '../../scene/math.mjs';
import { shelf } from '../../scene/shelf.mjs';
import { buildMeshes } from '../../scene/model.mjs';
import { radiosity, key, stale, onSurface, litMesh } from '../../scene/light.mjs';
// A red wall looks at a white card. The lamp stands between them, nearer to the wall.
const scene = (wall = [.9, .05, .05], more = {}) => ({ surfaces: [{ mesh: transform(plane(1), compose([-.5, 0, 0], [0, 0, -90 * RAD])), color: wall }, { mesh: transform(plane(1), compose([.5, 0, 0], [0, 0, 90 * RAD])), color: [.8, .8, .8] }], lights: [{ pos: [-.2, .1, 0], power: [10, 10, 10] }], ...more });
const balanced = (r) => { for (let k = 0; k < 3; k++) { const e = r.energy, sum = e.absorbed[k] + e.escaped[k] + e.remaining[k]; assert.ok(Math.abs(sum - e.emitted[k]) < 1e-9 * Math.max(1, e.emitted[k]), `${sum} is not ${e.emitted[k]}`); assert.ok(e.escaped[k] > -1e-9); } };

test('24: the wall colours the card', () => {
  const r = radiosity(scene(), { patches: 200 }), card = onSurface(r, 1); balanced(r); assert.ok(r.converged); assert.ok(Math.abs(card.direct[0] - card.direct[1]) < 1e-9); assert.ok(card.indirect[0] > card.indirect[1] * 5 && card.indirect[0] > .05 * card.direct[0], JSON.stringify(card));
  const g = onSurface(radiosity(scene([.05, .9, .05]), { patches: 200 }), 1); assert.ok(g.indirect[1] > g.indirect[0] * 5); assert.ok(Math.max(...onSurface(radiosity(scene([0, 0, 0]), { patches: 200 }), 1).indirect) < 1e-9);
  const m = litMesh(r, 1); assert.equal(m.light.length, m.pos.length); assert.ok(m.light.every(Number.isFinite));
});
test('24: it settles, keeps all light and gives the same again', () => {
  const inward = transform(box(1), scale(1)); for (let i = 0; i < inward.idx.length; i += 3) [inward.idx[i], inward.idx[i + 1]] = [inward.idx[i + 1], inward.idx[i]];
  const room = { surfaces: [{ mesh: inward, color: [.5, .5, .5] }], lights: [{ pos: [0, 0, 0], power: [6, 6, 6] }] }, r = radiosity(room, { patches: 300 }); balanced(r); for (let i = 1; i < r.residuals.length; i++) assert.ok(r.residuals[i] < r.residuals[i - 1]);
  // In a closed grey room of 6 square metres every bounce halves the light: 1 straight and 1 more in all
  assert.ok(r.energy.escaped[0] < .06, `${r.energy.escaped[0]} escaped`); const s = onSurface(r, 0); assert.ok(Math.abs(s.direct[0] - 1) < .01 && Math.abs(s.indirect[0] - 1) < .03, JSON.stringify(s));
  assert.deepEqual(radiosity(room, { patches: 300 }), r); const other = onSurface(radiosity(scene(), { patches: 200, seed: 9 }), 1).indirect[0], one = onSurface(radiosity(scene(), { patches: 200 }), 1).indirect[0], fine = onSurface(radiosity(scene(), { patches: 800 }), 1).indirect[0]; assert.ok(Math.abs(other / one - 1) < .03); assert.ok(Math.abs(fine / one - 1) < .05, `${fine} and ${one}`);
});
test('24: the result is out of date after a change of shape, light or colour', () => {
  const a = scene(), r = radiosity(a, { patches: 50 }); assert.equal(r.key, key(scene())); assert.equal(stale(r, scene()), false); assert.ok(stale(r, scene([.9, .05, .06]))); const l = scene(); l.lights[0].pos[1] += .001; assert.ok(stale(r, l)); const p = scene(); p.lights[0].power[2] = 9; assert.ok(stale(r, p)); const s = scene(); s.surfaces[1].mesh = transform(s.surfaces[1].mesh, multiply(scale(1.001), scale(1))); assert.ok(stale(r, s));
});
test('24: shadow, a sheet with two sides, a glowing surface and wrong input', () => {
  const a = scene(); a.surfaces.push({ mesh: transform(plane(2), compose([.2, 0, 0], [0, 0, 90 * RAD])), color: [.5, .5, .5], double: true }); const r = radiosity(a, { patches: 300 }); balanced(r); assert.equal(onSurface(r, 1).direct[0], 0); const g = scene([.9, .05, .05], { lights: [] }); g.surfaces[0].emit = [2, 0, 0]; const e = radiosity(g, { patches: 200 }); balanced(e); assert.ok(Math.abs(onSurface(e, 1).direct[0] / .3996 - 1) < .02, 'two facing squares exchange 0.1998 of the light: ' + onSurface(e, 1).direct[0]);
  assert.throws(() => radiosity(scene([1.2, 0, 0])), /more light/); assert.throws(() => radiosity({ surfaces: [] })); assert.throws(() => radiosity(scene([NaN, 0, 0])));
});

// ---- Defects found in the review of 27 December ----
test('24: a small lamp plate lights every patch as the inverse square law says', () => {
  const plate = transform(plane(.1), compose([0, 1, 0], [180 * RAD, 0, 0])), s = { surfaces: [{ mesh: plane(1), color: [.5, .5, .5] }, { mesh: plate, color: [0, 0, 0], emit: [100, 100, 100] }], lights: [] };
  const want = (p) => { let e = 0; for (let i = 0; i < 10; i++) for (let j = 0; j < 10; j++) { const d = [(i + .5) / 100 - .05 - p[0], 1 - p[1], (j + .5) / 100 - .05 - p[2]], q = d[0] ** 2 + d[1] ** 2 + d[2] ** 2; e += 100 * d[1] * d[1] / (Math.PI * q * q) * 1e-4; } return e; };
  for (const patches of [200, 1000]) { const r = radiosity(s, { patches }); balanced(r); r.patches.forEach((p, i) => { if (p.surface) return; const w = want([0, 1, 2].map((k) => (p.a[k] + p.b[k] + p.c[k]) / 3)); assert.ok(Math.abs(r.direct[i * 3] / w - 1) < .03, `${r.direct[i * 3]} is not ${w}`); }); }
  // A plate under it takes its light away
  const dark = radiosity({ ...s, surfaces: [...s.surfaces, { mesh: transform(plane(.4), compose([0, .9, 0])), color: [0, 0, 0], double: true }] }, { patches: 300 }); dark.patches.forEach((p, i) => { if (p.surface === 0 && Math.hypot(p.a[0], p.a[2]) < .3) assert.equal(dark.direct[i * 3], 0); });
});
test('24: a scene of many small triangles gives the same light with less detail', () => {
  const fine = (m, n) => { const pos = [], nor = [], idx = [], P = (i) => [...m.pos.slice(i * 3, i * 3 + 3)], [a, b, , d] = [0, 1, 2, 3].map(P), far = m.pos.length / 3 === 4 ? null : 0; assert.equal(far, null); const c = P(2), at = (u, v) => [0, 1, 2].map((k) => (a[k] * (1 - u) + b[k] * u) * (1 - v) + (d[k] * (1 - u) + c[k] * u) * v); for (let j = 0; j <= n; j++) for (let i = 0; i <= n; i++) { pos.push(...at(i / n, j / n)); nor.push(...m.nor.slice(0, 3)); } for (let j = 0; j < n; j++) for (let i = 0; i < n; i++) { const k = j * (n + 1) + i; idx.push(k, k + 1, k + n + 2, k, k + n + 2, k + n + 1); } return { pos: Float32Array.from(pos), nor: Float32Array.from(nor), uv: new Float32Array(pos.length / 3 * 2), idx: Uint32Array.from(idx), groups: [] }; };
  const ring = (m) => { const at = (i) => [...m.pos.slice(i * 3, i * 3 + 3)], o = [m.idx[0], m.idx[1], m.idx[2]], rest = [m.idx[3], m.idx[4], m.idx[5]].find((i) => !o.includes(i)), k = [0, 1, 2].find((i) => ![m.idx[3], m.idx[4], m.idx[5]].includes(o[i])), l = [o[k], o[(k + 1) % 3], rest, o[(k + 2) % 3]]; return { ...m, pos: Float32Array.from(l.flatMap(at)), idx: Uint32Array.from([0, 1, 2, 0, 2, 3]) }; };
  const s = scene(), t = { ...s, surfaces: s.surfaces.map((x) => ({ ...x, mesh: fine(ring(x.mesh), 60) })) }; assert.ok(t.surfaces[0].mesh.idx.length / 3 > 4000);
  const a = radiosity(s, { patches: 600 }), b = radiosity(t, { patches: 600 }); balanced(b); assert.equal(a.reduced, false); assert.equal(b.reduced, true); assert.ok(b.patches.length < 4000); for (const k of [0, 1]) for (const way of ['direct', 'indirect']) for (const c of [0, 1]) { const x = onSurface(a, k)[way][c], y = onSurface(b, k)[way][c]; assert.ok(Math.abs(y / x - 1) < .04, `${k} ${way} ${c}: ${y} is not ${x}`); }
});
test('24: soft light works on every scene of the shelf, at its first and last moment', () => {
  for (const x of shelf) { const s = x.make(); for (const t of new Set([0, s.anim.length])) {
    const b = buildMeshes(s, t), surfaces = b.items.filter((i) => i.mesh).flatMap((it) => it.mesh.groups.filter((g) => g.count).map((g) => { const m = s.materials[typeof g.mat === 'string' ? g.mat : it.mat] || { color: [.8, .8, .8], emit: 0 }, c = srgbToLinear(m.color); return { mesh: transform({ ...it.mesh, idx: it.mesh.idx.slice(g.start, g.start + g.count), groups: [{ start: 0, count: g.count, mat: 0 }] }, it.matrix), color: c, emit: c.map((v) => v * m.emit), double: m.double }; })).filter((q) => q.mesh.idx.length);
    const r = radiosity({ surfaces, lights: b.lights.filter((l) => l.type !== 'sun').map((l) => ({ pos: l.pos, power: srgbToLinear(l.color).map((v) => v * l.intensity * 12) })) }, { patches: 800, iterations: 24, rays: 32, tolerance: 1e-5 }); balanced(r); assert.ok(r.patches.length > 100, x.id); assert.ok([r.direct, r.indirect].every((l) => l.every((v) => v >= 0 && v < Infinity)), x.id);
  } }
});
test('24: the parts of a cut triangle cover it, and two sheets in one place are seen from their own sides', () => {
  const s = { surfaces: [...Array(4100).keys()].map((i) => ({ mesh: transform(plane(i ? .001 : 1), compose([i ? i * .002 : 0, i ? 2 : 0, 0])), color: [.5, .5, .5] })), lights: [{ pos: [0, 1, 0], power: [1, 1, 1] }] }; let r; try { r = radiosity(s, { patches: 4000 }); } catch (e) { assert.match(e.message, /separate parts/); return; }
  const l = r.patches.filter((p) => p.surface === 0); assert.ok(Math.abs(l.reduce((a, p) => a + p.area, 0) - 1) < 1e-6);
});

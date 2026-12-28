// Light that bounces between matt surfaces: a coloured wall tints a white card beside it. The computation is bounded and settles,
// and is thrown away when a shape or a lamp changes.
// Run: node --test tests/scene/accept/24.test.mjs
// Expected values do not come from the engine: point light by E = P cos / (4 pi d^2), exchange between the two sheets by the form factor kernel
// cos cos / (pi d^2) on a fine grid of this test, closed rooms by the geometric series 1 / (1 - reflectance).
// A missing module or a missing Chrome is a failure, never a skip.
// Called here: radiosity(scene, {patches, iterations, seed}) -> {direct, indirect, residuals, key} and key(scene). To know what the scene holds and
// which value belongs where, the test uses {surfaces: [{mesh, color, emit}], lights: [{pos, power}]} and result.patches [{a, b, c, area, surface}].
import test, { before, after } from 'node:test'; import assert from 'node:assert/strict';
import { spawn } from 'node:child_process'; import { createServer } from 'node:http'; import { inflateSync } from 'node:zlib';
import { mkdtemp, readFile, rm } from 'node:fs/promises'; import { tmpdir } from 'node:os'; import { join, resolve, sep } from 'node:path';

const ROOT = resolve(import.meta.dirname, '../../..'), SCENE = join(ROOT, 'scene') + sep, rest = (ms) => new Promise((f) => setTimeout(f, ms)), J = JSON.stringify;
const engine = async () => { const m = await import('../../../scene/light.mjs').catch((e) => { throw new Error('scene/light.mjs is missing or does not load: ' + e.message); }); for (const n of ['radiosity', 'key']) assert.equal(typeof m[n], 'function', `scene/light.mjs does not export ${n}()`); return m; };

// ---- The fixture: a white card lies flat, a red wall stands beside it with a gap of 0.1 m, a lamp hangs over the card
const RED = [.8, .04, .04], WHITE = [.8, .8, .8], LAMP = [.1, .8, 0], POWER = 12;
/** A rectangle from a corner and two edges, facing u x v. */
const sheet = (o, u, v) => { const p = (a, b) => [0, 1, 2].map((k) => o[k] + a * u[k] + b * v[k]), c = [u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0]], l = Math.hypot(...c), n = c.map((x) => x / l);
  return { pos: Float32Array.from([p(0, 0), p(1, 0), p(1, 1), p(0, 1)].flat()), nor: Float32Array.from([n, n, n, n].flat()), uv: Float32Array.from([0, 0, 1, 0, 1, 1, 0, 1]), idx: Uint32Array.from([0, 1, 2, 0, 2, 3]), groups: [{ start: 0, count: 6, mat: 0 }] }; };
const wallAt = (x) => ({ o: [x, 0, -.5], u: [0, 1, 0], v: [0, 0, 1] }), CARD = { o: [-.4, 0, .5], u: [1, 0, 0], v: [0, 0, -1] };
const made = (r) => sheet(r.o, r.u, r.v), sceneOf = ({ wall = RED, x = -.5, lamp = LAMP, power = [POWER, POWER, POWER], more = [] } = {}) => ({ surfaces: [{ mesh: made(wallAt(x)), color: wall }, { mesh: made(CARD), color: WHITE }, ...more], lights: [{ pos: lamp, power }] });
const cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]], dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];

// ---- The reference: two unit sheets, nothing between them
const lampOn = (p, n, l, power) => { const d = l.map((x, k) => x - p[k]), q = dot(d, d), c = dot(d, n) / Math.sqrt(q); return c > 0 ? power * c / (4 * Math.PI * q) : 0; };
const kernel = (p, n, q, m) => { const d = [q[0] - p[0], q[1] - p[1], q[2] - p[2]], r = dot(d, d), a = dot(d, n), b = -dot(d, m); return a > 0 && b > 0 ? a * b / (Math.PI * r * r) : 0; };
const grid = (r, n) => Array.from({ length: n * n }, (_, i) => [0, 1, 2].map((k) => r.o[k] + (i % n + .5) / n * r.u[k] + (Math.floor(i / n) + .5) / n * r.v[k]));
/** blocked(p, q) says whether something black stands between two points; bounces limits the number of passes. */
function reference({ wall = RED, x = -.5, lamp = LAMP, power = POWER, blocked = () => false, bounces = 30 } = {}, n = 24) {
  const W = wallAt(x), nw = cross(W.u, W.v), nc = cross(CARD.u, CARD.v), pw = grid(W, n), pc = grid(CARD, n), dA = 1 / (n * n), K = pw.map((p) => pc.map((q) => blocked(p, q) ? 0 : kernel(p, nw, q, nc) * dA));
  const dw = pw.map((p) => blocked(p, lamp) ? 0 : lampOn(p, nw, lamp, power)), dc = pc.map((p) => blocked(p, lamp) ? 0 : lampOn(p, nc, lamp, power)), leaving = [];
  for (let k = 0; k < 3; k++) { let iw = pw.map(() => 0), ic = pc.map(() => 0); for (let t = 0; t < bounces; t++) { const bw = iw.map((v, i) => wall[k] * (v + dw[i])), bc = ic.map((v, i) => WHITE[k] * (v + dc[i])); iw = K.map((row) => row.reduce((s, f, j) => s + f * bc[j], 0)); ic = pc.map((_, j) => { let s = 0; for (let i = 0; i < bw.length; i++) s += K[i][j] * bw[i]; return s; }); } leaving.push({ w: iw.map((v, i) => wall[k] * (v + dw[i])), c: ic.map((v, i) => WHITE[k] * (v + dc[i])), mean: { w: iw.reduce((a, b) => a + b) * dA, c: ic.reduce((a, b) => a + b) * dA } }); }
  const mean = (l) => l.reduce((a, b) => a + b) * dA;
  return { direct: { w: mean(dw), c: mean(dc) }, indirect: { w: leaving.map((l) => l.mean.w), c: leaving.map((l) => l.mean.c) },
    /** Light at a point of the card (surface 1) or the wall (0): direct, and by way of the other sheet. */
    at: (s, p) => { const m = s ? nc : nw, from = s ? pw : pc, fn = s ? nw : nc; return { direct: lampOn(p, m, lamp, power), indirect: leaving.map((l) => from.reduce((a, q, i) => a + kernel(p, m, q, fn) * dA * (s ? l.w : l.c)[i], 0)) }; } };
}

// ---- Reading a result
const FIELDS = ['direct', 'indirect', 'residuals', 'key'];
function shape(r) {
  for (const f of FIELDS) assert.ok(r && r[f] !== undefined, `radiosity() gives no ${f}`); assert.ok(Array.isArray(r.patches), 'the result does not say which patch a value belongs to (result.patches)');
  assert.equal(r.direct.length, r.patches.length * 3, 'direct has not three numbers a patch'); assert.equal(r.indirect.length, r.direct.length, 'direct and indirect have different lengths');
  for (const f of ['direct', 'indirect', 'residuals']) for (const v of r[f]) assert.ok(Number.isFinite(v) && v >= 0, `${f} holds ${v}`); return r;
}
const mean = (r, s, what) => { const out = [0, 0, 0]; let all = 0; r.patches.forEach((p, i) => { if (p.surface !== s) return; all += p.area; for (let k = 0; k < 3; k++) out[k] += r[what][i * 3 + k] * p.area; }); assert.ok(all > 0, 'surface ' + s + ' has no patches'); return out.map((v) => v / all); };
const near = (a, b, part, what) => assert.ok(Math.abs(a / b - 1) <= part, `${what}: ${a} instead of ${b} (${((a / b - 1) * 100).toFixed(2)} % off, ${part * 100} % allowed)`);
/** A closed box seen from inside, every face its own two triangles. */
const room = (w, h, d, color, emit = [0, 0, 0]) => { const X = [w, 0, 0], Y = [0, h, 0], Z = [0, 0, d]; return [[[0, 0, 0], Z, X], [[0, h, 0], X, Z], [[0, 0, 0], X, Y], [[0, 0, d], Y, X], [[0, 0, 0], Y, Z], [[w, 0, 0], Z, Y]].map(([o, u, v]) => ({ mesh: sheet(o, u, v), color, emit })); };

test('the reference of this test is right: two facing unit squares exchange 0.19982, two with a common edge 0.20004', () => {
  const F = (a, b) => { const n = 60, na = cross(a.u, a.v), nb = cross(b.u, b.v), P = grid(a, n), Q = grid(b, n); let s = 0; for (const p of P) for (const q of Q) s += kernel(p, na, q, nb); return s / n ** 4; };
  near(F({ o: [0, 0, 0], u: [1, 0, 0], v: [0, 1, 0] }, { o: [0, 0, 1], u: [0, 1, 0], v: [1, 0, 0] }), .19982, .001, 'facing'); near(F(wallAt(-.4), CARD), .20004, .03, 'common edge');
  const a = reference({}, 16), b = reference({}, 32); near(a.indirect.c[0], b.indirect.c[0], .005, 'a coarser grid');
  // Worked out apart from this file: direct light by the solid angle of the sheets seen from the lamp, the bounces by 14 x 14 Gauss-Legendre points a sheet
  const r = reference(); near(r.direct.c, 1.08759, .002, 'direct, card'); near(r.direct.w, 1.41623, .002, 'direct, wall'); [.19425, .009469, .009469].forEach((v, k) => near(r.indirect.c[k], v, .003, 'bounced, card')); [.17291, .14273, .14273].forEach((v, k) => near(r.indirect.w[k], v, .004, 'bounced, wall')); [.16743, .18913, .19344].forEach((v, i) => near(reference({ bounces: i + 1 }).indirect.c[0], v, .003, `card after ${i + 1} bounces`));
  for (const f of room(1, 2, 3, WHITE)) { const m = f.mesh, n = m.nor.slice(0, 3), c = [.5, 1, 1.5].map((x, k) => x - m.pos[k]); assert.ok(dot(n, c) > 0, 'a face of the room looks outwards'); }
});

test('direct only: the lamp lights card and wall by the inverse square and cosine laws, and the white card stays white', async (c) => {
  const { radiosity } = await engine(), r = shape(radiosity(sceneOf(), { patches: 600 })), ref = reference(), card = mean(r, 1, 'direct'), wall = mean(r, 0, 'direct'); c.diagnostic(`card ${card.map((x) => x.toFixed(4))} (expected ${ref.direct.c.toFixed(4)}), wall ${wall[0].toFixed(4)} (expected ${ref.direct.w.toFixed(4)})`);
  for (let k = 0; k < 3; k++) { near(card[k], ref.direct.c, .01, 'direct light on the card'); near(wall[k], ref.direct.w, .01, 'direct light on the wall'); } assert.equal(card[0], card[1]); assert.equal(card[1], card[2]);
});

test('bounced light: the red wall tints the card by the amount the form factors give, everywhere on the card', async (c) => {
  const { radiosity } = await engine(), r = shape(radiosity(sceneOf(), { patches: 600 })), ref = reference(), card = mean(r, 1, 'indirect'), wall = mean(r, 0, 'indirect'); c.diagnostic(`card ${card.map((x) => x.toFixed(4))}, expected ${ref.indirect.c.map((x) => x.toFixed(4))}; wall ${wall.map((x) => x.toFixed(4))}, expected ${ref.indirect.w.map((x) => x.toFixed(4))}`);
  for (let k = 0; k < 3; k++) { near(card[k], ref.indirect.c[k], .03, `bounced light on the card, channel ${k}`); near(wall[k], ref.indirect.w[k], .03, `bounced light on the wall, channel ${k}`); }
  let off = 0, all = 0; r.patches.forEach((p, i) => { if (p.surface !== 1) return; const v = [[1 / 3, 1 / 3], [2 / 3, 1 / 6], [1 / 6, 2 / 3], [1 / 6, 1 / 6]].reduce((s, [u, w]) => s + ref.at(1, [0, 1, 2].map((k) => p.a[k] + u * (p.b[k] - p.a[k]) + w * (p.c[k] - p.a[k]))).indirect[0] / 4, 0); off += (r.indirect[i * 3] - v) ** 2 * p.area; all += p.area; });
  const rms = Math.sqrt(off / all) / ref.indirect.c[0]; c.diagnostic(`patch by patch the card is ${(rms * 100).toFixed(1)} % off (root mean square)`); assert.ok(rms < .1, `patch by patch ${(rms * 100).toFixed(1)} % off`);
  const side = (a, b) => { let s = 0, w = 0; r.patches.forEach((p, i) => { const x = (p.a[0] + p.b[0] + p.c[0]) / 3; if (p.surface === 1 && x >= a && x < b) { s += r.indirect[i * 3] * p.area; w += p.area; } }); return s / w; }; assert.ok(side(-.4, -.1) > 2 * side(.3, .6), 'the tint does not fade away from the wall');
});

test('patch by patch: direct light on both sheets and the bounce on the wall follow the reference, not only their means', async (c) => {
  const { radiosity } = await engine(), r = shape(radiosity(sceneOf(), { patches: 600 })), ref = reference(), spots = []; for (let i = 0; i < 6; i++) for (let j = 0; j < 6 - i; j++) spots.push([(i + 1 / 3) / 6, (j + 1 / 3) / 6]);
  for (const s of [0, 1]) { let d = 0, b = [0, 0, 0], area = 0; r.patches.forEach((p, i) => { if (p.surface !== s) return; const w = { d: 0, b: [0, 0, 0] }; for (const [u, v] of spots) { const x = ref.at(s, [0, 1, 2].map((k) => p.a[k] + u * (p.b[k] - p.a[k]) + v * (p.c[k] - p.a[k]))); w.d += x.direct / spots.length; x.indirect.forEach((y, k) => { w.b[k] += y / spots.length; }); } area += p.area; d += (r.direct[i * 3] - w.d) ** 2 * p.area; b = b.map((y, k) => y + (r.indirect[i * 3 + k] - w.b[k]) ** 2 * p.area); });
    near(area, 1, 1e-6, 'the area of sheet ' + s); d = Math.sqrt(d / area) / (s ? ref.direct.c : ref.direct.w); b = b.map((y, k) => Math.sqrt(y / area) / (s ? ref.indirect.c : ref.indirect.w)[k]); c.diagnostic(`${s ? 'card' : 'wall'}: direct ${(d * 100).toFixed(2)} % off, bounced ${b.map((x) => (x * 100).toFixed(1))} % off (root mean square)`); assert.ok(d < .03, `direct ${(d * 100).toFixed(1)} % off`); for (const x of b) assert.ok(x < .1, `bounced ${(x * 100).toFixed(1)} % off`); }
});

// Half the wall behind a black screen: a sheet with two sides, once as two faces 2 mm apart, once as two faces in the very same place, back to back
for (const [name, gap] of [['two faces 2 mm apart', .001], ['two faces in the same place, back to back', 0]]) test(`a black screen in front of half the wall takes away just the light that crosses it: ${name}`, async (c) => {
  const { radiosity } = await engine(), black = [0, 0, 0], a = { o: [-.45 + gap, -.2, -1], u: [0, 1.6, 0], v: [0, 0, 1] }, b = { o: [-.45 - gap, -.2, -1], u: a.v, v: a.u }, r = shape(radiosity(sceneOf({ more: [a, b].map((m) => ({ mesh: made(m), color: black })) }), { patches: 3000 }));
  const blocked = (p, q) => { const f = (-.45 - p[0]) / (q[0] - p[0]); return f > 0 && f < 1 && p[2] + f * (q[2] - p[2]) < 0; }, ref = reference({ blocked }), free = reference(), card = mean(r, 1, 'indirect'), wall = mean(r, 0, 'direct')[0]; c.diagnostic(`card ${card[0].toFixed(4)}, expected ${ref.indirect.c[0].toFixed(4)}, without the screen ${free.indirect.c[0].toFixed(4)}; wall direct ${wall.toFixed(4)}, expected ${ref.direct.w.toFixed(4)}`);
  near(ref.direct.w, free.direct.w / 2, 1e-6, 'the lamp stands over the edge, half the wall is lit'); near(wall, ref.direct.w, .03, 'direct light on the wall'); for (let k = 0; k < 3; k++) near(card[k], ref.indirect.c[k], .05, `bounced light on the card, channel ${k}`);
});

test('the colour of the bounce is the colour of the wall: green tints green, black gives nothing, no wall gives nothing', async () => {
  const { radiosity } = await engine(), g = mean(shape(radiosity(sceneOf({ wall: [.04, .8, .04] }), { patches: 400 })), 1, 'indirect'); assert.ok(g[1] > 5 * g[0] && g[1] > 5 * g[2], 'green wall: ' + g);
  assert.ok(Math.max(...mean(shape(radiosity(sceneOf({ wall: [0, 0, 0] }), { patches: 400 })), 1, 'indirect')) < 1e-9, 'a black wall gives light back'); const s = sceneOf(); s.surfaces.shift(); assert.ok(Math.max(...shape(radiosity(s, { patches: 400 })).indirect) < 1e-9, 'a flat card alone lights itself');
});

test('a screen between wall and card stops the bounce, and one under the lamp stops the direct light', async (c) => {
  const { radiosity } = await engine(), black = [0, 0, 0], tall = { o: [-.45, -1, -3], u: [0, 4, 0], v: [0, 0, 6] }, back = { o: [-.45, -1, -3], u: [0, 0, 6], v: [0, 4, 0] };
  const a = shape(radiosity(sceneOf({ more: [{ mesh: made(tall), color: black }, { mesh: made(back), color: black }] }), { patches: 900 })), ia = mean(a, 1, 'indirect'); c.diagnostic('bounce through a black screen: ' + ia); assert.ok(Math.max(...ia) < 1e-6, 'light passes the screen: ' + ia); near(mean(a, 1, 'direct')[0], reference().direct.c, .01, 'the card in front of the screen');
  const lid = [{ o: [-.44, .5, -1], u: [2, 0, 0], v: [0, 0, 2] }, { o: [-.44, .5, -1], u: [0, 0, 2], v: [2, 0, 0] }], b = shape(radiosity(sceneOf({ more: lid.map((m) => ({ mesh: made(m), color: black })) }), { patches: 900 })); assert.ok(Math.max(...mean(b, 1, 'direct')) < 1e-9, 'the card is lit through a lid'); assert.ok(mean(b, 1, 'indirect')[0] > 0, 'no light comes round the lid by way of the wall');
});

test('closed glowing rooms: every patch gets e / (1 - reflectance), and each bounce keeps exactly that part', async (c) => {
  const { radiosity } = await engine();
  for (const [size, rho] of [[[1, 1, 1], .5], [[1, 1, 1], .8], [[1, 2, 3], .5]]) { const e = 2, r = shape(radiosity({ surfaces: room(...size, [rho, rho, rho], [e, e, e]), lights: [] }, { patches: 300, iterations: 200 })), want = e * rho / (1 - rho), area = r.patches.reduce((s, p) => s + p.area, 0);
    near(area, 2 * (size[0] * size[1] + size[1] * size[2] + size[0] * size[2]), 1e-6, 'the area of all patches'); let d = 0, i = 0; r.patches.forEach((p, j) => { d += (r.direct[j * 3] - e) ** 2 * p.area; i += (r.indirect[j * 3] - want) ** 2 * p.area; }); d = Math.sqrt(d / area) / e; i = Math.sqrt(i / area) / want;
    const q = r.residuals.slice(1).map((x, j) => x / r.residuals[j]); c.diagnostic(`${size}, reflectance ${rho}: patches off by ${(d * 100).toFixed(2)} % (straight) and ${(i * 100).toFixed(2)} % (bounced), a bounce keeps ${Math.min(...q).toFixed(4)} to ${Math.max(...q).toFixed(4)}, ${r.residuals.length - 1} bounces`);
    assert.ok(d < .03, `straight light is ${(d * 100).toFixed(2)} % off`); assert.ok(i < .03, `bounced light is ${(i * 100).toFixed(2)} % off`); for (const x of q) near(x, rho, .01, 'the part a bounce keeps'); }
});

test('no light is made: what the surfaces swallow is never more than the lamp gives, in the closed white room all of it', async (c) => {
  const { radiosity } = await engine(), swallowed = (r, colours) => { let s = 0; r.patches.forEach((p, i) => { s += p.area * (1 - colours[p.surface][0]) * (r.direct[i * 3] + r.indirect[i * 3]); }); return s; };
  const a = swallowed(shape(radiosity(sceneOf(), { patches: 600 })), [RED, WHITE]); assert.ok(a > 0 && a < POWER, `${a} W of ${POWER}`);
  const surfaces = room(1, 1, 1, [.9, .9, .9]), b = swallowed(shape(radiosity({ surfaces, lights: [{ pos: [.5, .5, .5], power: [6, 6, 6] }] }, { patches: 300, iterations: 256 })), surfaces.map((s) => s.color)); c.diagnostic(`open pair ${a.toFixed(3)} of ${POWER}, closed room ${b.toFixed(4)} of 6`); near(b, 6, .01, 'light swallowed in a closed room'); assert.ok(b < 6.0001, 'more than there is');
});

test('stable convergence: the residual falls at every bounce, more bounces only add what the residual announced, then nothing', async (c) => {
  const { radiosity } = await engine(), run = (iterations) => shape(radiosity(sceneOf(), { patches: 400, iterations })), full = run(64), res = [...full.residuals]; c.diagnostic('residuals ' + res.map((x) => x.toExponential(1)));
  assert.ok(res.length >= 3, 'only ' + res.length + ' residuals'); for (let i = 1; i < res.length; i++) assert.ok(res[i] < res[i - 1], `residual ${i} rises from ${res[i - 1]} to ${res[i]}`); assert.ok(res.at(-1) < 1e-3 * res[0], 'it did not settle'); assert.ok(res.length <= 65, 'it did not stop');
  const sum = (r) => mean(r, 1, 'indirect')[0]; let was = -1; for (const n of [0, 1, 2, 3]) { const r = run(n), s = sum(r); assert.ok(r.residuals.length <= n + 1, `${n} bounces asked, ${r.residuals.length - 1} made`); assert.ok(s >= was, 'a further bounce took light away'); assert.deepEqual([...r.direct], [...full.direct], 'direct light depends on the number of bounces'); was = s; }
  assert.ok(Math.max(...run(0).indirect) === 0, 'no bounces, yet bounced light'); near(sum(run(3)), sum(full), .01, 'three bounces against all'); assert.deepEqual([...run(200).indirect], [...full.indirect], 'after it settled the light still moves');
});

test('each bounce brings the light the reference gives it, and the residual falls as the missing light does', async (c) => {
  const { radiosity } = await engine(), run = (iterations) => shape(radiosity(sceneOf(), { patches: 600, iterations })), full = reference(), end = run(64), said = [];
  for (const n of [1, 2, 3]) { const r = run(n), ref = reference({ bounces: n }); assert.equal(r.residuals.length, n + 1, `${n} bounces asked`); for (const [s, w] of [[1, 'c'], [0, 'w']]) mean(r, s, 'indirect').forEach((v, k) => near(v, ref.indirect[w][k], .03, `after ${n} bounces, surface ${s}, channel ${k}`));
    const missing = (x) => full.indirect.c[0] + full.indirect.w[0] - x.indirect.c[0] - x.indirect.w[0], a = missing(ref) / missing(reference({ bounces: 0 })), b = end.residuals[n] / end.residuals[0]; said.push(`${a.toExponential(2)} / ${b.toExponential(2)}`); assert.ok(b > a / 2 && b < a * 2, `after ${n} bounces ${a} of the bounced light is missing, the residual says ${b}`); }
  c.diagnostic('missing by the reference / residual, after 1, 2, 3 bounces: ' + said.join(', '));
});

test('stable result: the same input gives the same bits, another seed and finer patches the same light', async (c) => {
  const { radiosity } = await engine(), one = (o) => shape(radiosity(sceneOf(), { patches: 400, seed: 1, ...o })), a = one(), b = one(); assert.deepEqual([...a.indirect], [...b.indirect]); assert.deepEqual([...a.direct], [...b.direct]); assert.equal(a.key, b.key);
  const want = reference().indirect.c[0], list = [['seed 2', { seed: 2 }], ['seed 77', { seed: 77 }], ['100 patches', { patches: 100 }], ['1600 patches', { patches: 1600 }]].map(([n, o]) => [n, mean(one(o), 1, 'indirect')[0]]); c.diagnostic(`expected ${want.toFixed(4)}; ` + list.map(([n, v]) => `${n} ${v.toFixed(4)}`).join(', ')); for (const [n, v] of list) near(v, want, n === '100 patches' ? .06 : .03, n);
  const twice = mean(shape(radiosity(sceneOf({ power: [2 * POWER, 0, POWER] }), { patches: 400 })), 1, 'indirect'), base = mean(a, 1, 'indirect'); near(twice[0], 2 * base[0], 1e-4, 'twice the light'); assert.equal(twice[1], 0); near(twice[2], base[2], 1e-4, 'channels are apart');
});

test('bounded: the number of patches is kept, endless wishes end, a scene that is too large is refused in words', async (c) => {
  const { radiosity } = await engine(); for (const patches of [2, 50, 500, 2000]) { const n = shape(radiosity(sceneOf(), { patches })).patches.length; assert.ok(n <= Math.max(patches, 4), `${patches} asked, ${n} made`); assert.ok(patches < 50 || n > patches / 4, `${patches} asked, only ${n} made`); }
  const r = shape(radiosity(sceneOf(), { patches: 1e9, iterations: 1e9 })); c.diagnostic(`a billion asked: ${r.patches.length} patches, ${r.residuals.length - 1} bounces`); assert.ok(r.patches.length <= 20000 && r.residuals.length <= 1000);
  const n = 200, pos = [], idx = []; for (let j = 0; j <= n; j++) for (let i = 0; i <= n; i++) pos.push(i / n, 0, -j / n); for (let j = 0; j < n; j++) for (let i = 0; i < n; i++) { const k = j * (n + 1) + i; idx.push(k, k + 1, k + n + 2, k, k + n + 2, k + n + 1); }
  const s = sceneOf(); s.surfaces[1] = { mesh: { pos: Float32Array.from(pos), nor: Float32Array.from(pos.map((_, i) => +(i % 3 === 1))), uv: new Float32Array(pos.length / 3 * 2), idx: Uint32Array.from(idx), groups: [] }, color: WHITE }; let r2; try { r2 = radiosity(s, { patches: 500 }); } catch (e) { c.diagnostic('80000 triangles: ' + e.message); assert.match(e.message, /patch|detail|large|many/i); return; } assert.ok(r2.patches.length <= 20000);
});

test('odd scenes: no lamp, no colour given back above 1, broken numbers, empty scene, flat triangles, a lamp behind or on the card', async (c) => {
  const { radiosity } = await engine(), s = sceneOf(); s.lights = []; const dark = shape(radiosity(s, { patches: 100 })); assert.ok(Math.max(...dark.direct, ...dark.indirect) === 0, 'light without a lamp');
  for (const [name, bad] of [['reflectance 1.5', sceneOf({ wall: [1.5, 0, 0] })], ['colour NaN', sceneOf({ wall: [NaN, 0, 0] })], ['colour below 0', sceneOf({ wall: [-1, 0, 0] })], ['lamp at NaN', sceneOf({ lamp: [NaN, 1, 0] })], ['endless lamp', sceneOf({ power: [Infinity, 1, 1] })], ['no surface', { surfaces: [], lights: [] }], ['nothing', {}], ['null', null]]) assert.throws(() => radiosity(bad, { patches: 100 }), (e) => e instanceof Error && e.message.length > 5 && !/undefined|not iterable|Cannot read/.test(e.message), name + ' was not refused in words');
  const nan = sceneOf(); nan.surfaces[1].mesh.pos[4] = NaN; try { shape(radiosity(nan, { patches: 100 })); c.diagnostic('a corner at NaN: accepted, all values finite'); } catch (e) { if (e.code === 'ERR_ASSERTION') throw e; c.diagnostic('a corner at NaN: ' + e.message); }
  const flat = sceneOf(); flat.surfaces.push({ mesh: { ...made(CARD), pos: new Float32Array(12) }, color: WHITE }); near(mean(shape(radiosity(flat, { patches: 600 })), 1, 'indirect')[0], reference().indirect.c[0], .03, 'with a flat triangle in the scene');
  const under = shape(radiosity(sceneOf({ lamp: [.1, -.5, 0] }), { patches: 400 })); assert.ok(Math.max(...mean(under, 1, 'direct')) < 1e-9, 'a lamp under the card lights its top'); const on = shape(radiosity(sceneOf({ lamp: [.1, 0, 0] }), { patches: 400 })); let got = 0; on.patches.forEach((p, i) => { got += p.area * on.direct[i * 3]; }); assert.ok(got <= POWER * 1.0001, 'a lamp on the card gives more than it has');
});

test('the bake does not change the scene it was given', async () => { const { radiosity, key } = await engine(), s = sceneOf(), was = J(s, (_, v) => ArrayBuffer.isView(v) ? [...v] : v), k = key(s); radiosity(s, { patches: 200 }); assert.equal(J(s, (_, v) => ArrayBuffer.isView(v) ? [...v] : v), was); assert.equal(key(s), k); });

test('invalidation: every change of geometry, light or colour gives another key, an equal scene the same', async () => {
  const { radiosity, key } = await engine(), k = key(sceneOf()), r = radiosity(sceneOf(), { patches: 60 }); assert.equal(r.key, k, 'the result does not carry the key of its scene'); assert.equal(key(sceneOf()), k); assert.equal(key(structuredClone(sceneOf())), k); assert.ok(typeof k === 'string' ? k.length >= 8 : Number.isFinite(k));
  const change = { 'wall moved by 1 mm': (s) => { s.surfaces[0].mesh = made(wallAt(-.501)); }, 'one corner moved': (s) => { s.surfaces[1].mesh.pos[0] += 1e-4; }, 'corner moved in the same array': (s) => { s.surfaces[0].mesh.pos[7] *= 1.0001; }, 'faces turned over': (s) => { s.surfaces[1].mesh.idx.reverse(); }, 'one triangle gone': (s) => { s.surfaces[1].mesh.idx = s.surfaces[1].mesh.idx.slice(0, 3); }, 'thing added': (s) => { s.surfaces.push({ mesh: made(wallAt(2)), color: WHITE }); }, 'wall removed': (s) => { s.surfaces.shift(); },
    'lamp moved': (s) => { s.lights[0].pos = [.1, .8001, 0]; }, 'lamp dimmed': (s) => { s.lights[0].power = [11.999, 12, 12]; }, 'lamp tinted': (s) => { s.lights[0].power = [12, 12, 11]; }, 'lamp added': (s) => { s.lights.push({ pos: [0, 1, 0], power: [1, 1, 1] }); }, 'lamp off': (s) => { s.lights = []; }, 'wall colour': (s) => { s.surfaces[0].color = [.8, .04, .041]; }, 'colours swapped': (s) => { [s.surfaces[0].color, s.surfaces[1].color] = [WHITE, RED]; }, 'card glows': (s) => { s.surfaces[1].emit = [.01, 0, 0]; } };
  const keys = new Map([[k, 'nothing']]); for (const [n, f] of Object.entries(change)) { const s = sceneOf(); f(s); const x = key(s); assert.ok(!keys.has(x), `"${n}" gives the same key as "${keys.get(x)}"`); keys.set(x, n); }
  const back = sceneOf(); back.lights[0].pos = [9, 9, 9]; back.lights[0].pos = [...LAMP]; assert.equal(key(back), k, 'the key does not come back after undo');
});

// ---- Pixels. The first page bakes in the browser and draws the patches with a few lines of WebGL of its own; the second is the workspace.
const PAGE = `
const T = globalThis.T = { errors: [] }; addEventListener('error', (e) => T.errors.push(e.message)); addEventListener('unhandledrejection', (e) => T.errors.push(String(e.reason && e.reason.stack || e.reason)));
const typed = (s) => ({ ...s, surfaces: s.surfaces.map((x) => ({ ...x, mesh: { ...x.mesh, pos: Float32Array.from(x.mesh.pos), nor: Float32Array.from(x.mesh.nor), uv: Float32Array.from(x.mesh.uv), idx: Uint32Array.from(x.mesh.idx) } })) });
let gl, prog, L; T.start = async () => { L = await import('/scene/light.mjs'); gl = document.getElementById('c').getContext('webgl2', { preserveDrawingBuffer: true, antialias: false, alpha: false }); if (!gl) throw new Error('no WebGL2');
  const sh = (t, s) => { const x = gl.createShader(t); gl.shaderSource(x, s); gl.compileShader(x); if (!gl.getShaderParameter(x, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(x)); return x; }; prog = gl.createProgram();
  gl.attachShader(prog, sh(gl.VERTEX_SHADER, '#version 300 es\\nin vec2 p;in vec3 c;flat out vec3 v;void main(){v=c;gl_Position=vec4(p,0.,1.);}')); gl.attachShader(prog, sh(gl.FRAGMENT_SHADER, '#version 300 es\\nprecision highp float;flat in vec3 v;out vec4 o;void main(){o=vec4(mix(v*12.92,1.055*pow(max(v,vec3(1e-9)),vec3(1./2.4))-.055,step(.0031308,v)),1.);}')); gl.linkProgram(prog); gl.useProgram(prog); };
T.bake = (s, o) => { T.r = L.radiosity(typed(s), o); return { key: T.r.key, n: T.r.patches.length }; }; T.key = (s) => L.key(typed(s));
// The card from above, filling the canvas: x to the right, z downwards
T.show = (mode, gain, points) => { const d = []; T.r.patches.forEach((p, i) => { if (p.surface !== 1) return; const v = [0, 1, 2].map((k) => gain * .8 * ((mode !== 'indirect' ? T.r.direct[i * 3 + k] : 0) + (mode !== 'direct' ? T.r.indirect[i * 3 + k] : 0))); for (const q of [p.a, p.b, p.c]) d.push((q[0] + .4) * 2 - 1, -q[2] * 2, ...v); });
  gl.viewport(0, 0, 256, 256); gl.clearColor(0, 0, 1, 1); gl.clear(gl.COLOR_BUFFER_BIT); gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer()); gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(d), gl.STATIC_DRAW); for (const [n, k, o] of [['p', 2, 0], ['c', 3, 8]]) { const a = gl.getAttribLocation(prog, n); gl.enableVertexAttribArray(a); gl.vertexAttribPointer(a, k, gl.FLOAT, false, 20, o); } gl.drawArrays(gl.TRIANGLES, 0, d.length / 5);
  const b = new Uint8Array(4 * 24 * 24); return { error: gl.getError(), at: points.map(([x, z]) => { gl.readPixels(Math.round((x + .4) * 256) - 12, Math.round((.5 - z) * 256) - 12, 24, 24, gl.RGBA, gl.UNSIGNED_BYTE, b); const s = [0, 0, 0]; for (let i = 0; i < b.length; i += 4) for (let k = 0; k < 3; k++) { const c = b[i + k] / 255; s[k] += c <= .04045 ? c / 12.92 : ((c + .055) / 1.055) ** 2.4; } return s.map((v) => v / 576); }) }; };
T.ready = true;`;
const UI = `
const T = globalThis.T = { errors: [] }; addEventListener('error', (e) => T.errors.push(e.message)); addEventListener('unhandledrejection', (e) => T.errors.push(String(e.reason && e.reason.stack || e.reason)));
T.start = async () => { const { openScene } = await import('/scene/ui.mjs'), m = await import('/scene/model.mjs'); let scene; if (location.search.includes('lamp')) scene = m.lamp(); else { scene = m.apply(m.emptyScene('Wall and card'), [
    { op: 'add', type: 'material', id: 'm1', value: { name: 'Red', color: [.9, .1, .1], rough: 1 } }, { op: 'add', type: 'material', id: 'm2', value: { name: 'White', color: [.9, .9, .9], rough: 1 } },
    { op: 'add', type: 'object', id: 'o1', value: { name: 'Wall', kind: 'mesh', mat: 'm1', source: { shape: 'plane', w: 1, d: 1 }, transform: { t: [-.5, .5, 0], r: [0, 0, -90], s: [1, 1, 1] } } }, { op: 'add', type: 'object', id: 'o2', value: { name: 'Card', kind: 'mesh', mat: 'm2', source: { shape: 'plane', w: 1, d: 1 }, transform: { t: [.1, 0, 0], r: [0, 0, 0], s: [1, 1, 1] } } },
    { op: 'add', type: 'light', id: 'l1', value: { name: 'Bulb', type: 'point', pos: [.1, .8, 0], intensity: 1, size: 0 } }, ...[['eye', [1.5, 1.9, 1.6]], ['target', [0, .3, 0]], ['fov', 40]].map(([path, value]) => ({ op: 'set', id: 'camera', path, value })),
    ...(location.search.includes('moving') ? [{ op: 'keyframe', id: 'o1', path: 'transform.t.0', t: 0, value: -1.5 }, { op: 'keyframe', id: 'o1', path: 'transform.t.0', t: 2, value: -.5 }] : [])]).scene; }
  T.ui = openScene(document.getElementById('root'), { scene, save: async () => ({ revision: 1 }), quality: 'light' }); };
const seen = (e) => e && e.getClientRects().length > 0 && getComputedStyle(e).visibility !== 'hidden', named = (e) => (e.getAttribute('aria-label') || e.textContent || '').trim(), nap = (ms = 250) => new Promise((f) => setTimeout(f, ms)), all = (q) => [...document.querySelectorAll(q)].filter(seen);
T.press = async (re) => { const b = all('button,[role=tab]').find((e) => re.test(named(e))); if (!b) throw new Error('no visible button ' + re + '; there are: ' + all('button').map(named).join(' | ')); if (b.disabled) throw new Error(named(b) + ' cannot be pressed'); b.click(); await nap(); };
T.tool = async () => { await T.press(/^Tools$/); await T.press(/bounced light|radiosity/i); };
T.work = async () => { await T.press(/^Work (out the light|it out again)$/); for (let i = 0; i < 600 && !/Settled/.test(T.text()); i++) await nap(100); if (!/Settled/.test(T.text())) throw new Error('no result came: ' + T.text()); await nap(400); };
T.text = () => document.getElementById('root').innerText; T.hud = () => all('.sc-hud').map((e) => e.innerText).join(' ');
T.way = async (v) => { const s = all('select').find((e) => [...e.options].some((o) => /direct/i.test(o.textContent))); if (!s) throw new Error('there is no choice between direct and bounced light'); const o = [...s.options].find((o) => new RegExp(v, 'i').test(o.textContent)); if (!o) throw new Error('no choice ' + v + ' among ' + [...s.options].map((o) => o.textContent)); s.value = o.value; s.dispatchEvent(new Event('change', { bubbles: true })); await nap(500); };
T.pick = async (name) => { const b = all('.sc-row').find((e) => named(e).startsWith(name)); if (!b) throw new Error('no row ' + name); b.click(); await nap(); };
T.fill = async (key, v) => { const e = all('input').find((x) => x.dataset.k === key); if (!e) throw new Error('no setting ' + key + '; there are: ' + all('input').map((x) => x.dataset.k).join(' ')); /* lengths are typed with their unit */ e.value = 'length' in e.dataset ? v + ' m' : v; e.dispatchEvent(new Event('input', { bubbles: true })); e.dispatchEvent(new Event('change', { bubbles: true })); await nap(600); };
T.where = () => { const r = document.querySelector('canvas.sc-canvas').getBoundingClientRect(), c = T.ui.getScene().camera; return { x: r.x, y: r.y, w: r.width, h: r.height, camera: c }; };
T.ready = true;`;
const html = (js, body) => `<!doctype html><html lang="en"><meta charset="utf-8"><title>24</title><link rel="stylesheet" href="/scene/scene.css"><link rel="stylesheet" href="/page.css"><body>${body}<script type="module" src="${js}"></script></body></html>`;
const FILES = { '/': [html('/page.mjs', '<canvas id="c" width="256" height="256"></canvas>'), 'text/html'], '/ui': [html('/ui.mjs', '<div id="root"></div>'), 'text/html'], '/page.mjs': [PAGE, 'text/javascript'], '/ui.mjs': [UI, 'text/javascript'],
  '/page.css': ['html,body{margin:0;height:100%}#root{height:100vh}body{--bg:#fbf8f1;--side:#f0eadd;--card:#fff;--text:#1e2126;--muted:#5b5f67;--line:#1e212617;--accent:#ffc53d;--on-accent:#1b1d21;--focus:#00798f}', 'text/css'] };

let server, base, chrome, home, failed = null; const tabs = [];
async function begin() {
  server = createServer(async (q, a) => { const path = decodeURIComponent(new URL(q.url, 'http://x').pathname); try { if (FILES[path]) { a.writeHead(200, { 'content-type': FILES[path][1], 'cache-control': 'no-store' }); a.end(FILES[path][0]); return; } const f = resolve(ROOT, '.' + path); if (!f.startsWith(SCENE) || !/\.(mjs|css)$/.test(f)) throw 0; const b = await readFile(f); a.writeHead(200, { 'content-type': f.endsWith('.css') ? 'text/css' : 'text/javascript', 'cache-control': 'no-store' }); a.end(b); } catch { a.writeHead(404); a.end(); } });
  await new Promise((f) => server.listen(0, '127.0.0.1', f)); base = `http://127.0.0.1:${server.address().port}`; home = await mkdtemp(join(tmpdir(), 'denbox-accept24-'));
  chrome = spawn(process.env.CHROME || '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', ['--headless=new', '--use-mock-keychain', '--password-store=basic', `--user-data-dir=${home}`, '--remote-debugging-port=0', '--no-first-run', '--no-default-browser-check', '--disable-background-networking', '--disable-sync', '--disable-extensions', '--force-color-profile=srgb', '--force-device-scale-factor=1', '--window-size=1280,860', 'about:blank'], { stdio: ['ignore', 'ignore', 'pipe'] });
  const ws = await new Promise((ok, no) => { let t = ''; const late = setTimeout(() => no(new Error('Chrome did not start: ' + t)), 30000); chrome.on('error', no); chrome.stderr.on('data', (d) => { t += d; const m = /ws:\/\/\S+/.exec(t); if (m) { clearTimeout(late); ok(m[0]); } }); chrome.once('exit', () => no(new Error('Chrome ended: ' + t))); });
  chrome.at = `http://${new URL(ws).host}`;
}
async function tab(path) {
  if (failed) throw new Error('Headless Chrome is needed for this test and did not run: ' + failed.message);
  const x = await (await fetch(chrome.at + '/json/new?' + encodeURIComponent('about:blank'), { method: 'PUT' })).json(), sock = new WebSocket(x.webSocketDebuggerUrl); await new Promise((f, g) => { sock.onopen = f; sock.onerror = () => g(new Error('no connection to the tab')); }); tabs.push(sock);
  let id = 0; const wait = new Map(), said = []; sock.onmessage = (e) => { const m = JSON.parse(e.data); if (m.id) { wait.get(m.id)?.(m); wait.delete(m.id); } else if (m.method === 'Runtime.exceptionThrown') said.push(m.params.exceptionDetails.exception?.description || m.params.exceptionDetails.text); };
  const send = (method, params = {}) => new Promise((f, g) => { const n = ++id, late = setTimeout(() => { wait.delete(n); g(new Error(method + ' had no answer in 90 s')); }, 90000); wait.set(n, (m) => { clearTimeout(late); f(m); }); sock.send(J({ id: n, method, params })); });
  const js = async (code) => { const m = await send('Runtime.evaluate', { expression: code, awaitPromise: true, returnByValue: true }); if (m.error || m.result.exceptionDetails) throw new Error((m.error?.message || m.result.exceptionDetails.exception?.description || m.result.exceptionDetails.text) + (said.length ? '\n' + said.join('\n') : '')); return m.result.result.value; };
  await send('Runtime.enable'); await send('Page.enable'); await send('Emulation.setEmulatedMedia', { features: [{ name: 'prefers-reduced-motion', value: 'reduce' }] }); await send('Page.navigate', { url: base + path });
  const end = Date.now() + 20000; while (!(await js('!!(globalThis.T && T.ready)').catch(() => false))) { if (Date.now() > end) throw new Error('The test page did not start: ' + said.join('\n')); await rest(50); }
  try { await js('T.start()'); } catch (e) { throw new Error((path.startsWith('/ui') ? 'scene/ui.mjs with openScene' : 'scene/light.mjs in the browser') + ' is missing or does not start: ' + e.message); } if (path.startsWith('/ui')) await rest(900);
  return { js, shot: async () => readPNG(Buffer.from((await send('Page.captureScreenshot', { format: 'png' })).result.data, 'base64')) };
}
before(async () => { try { await begin(); } catch (e) { failed = e; } });
after(async () => {
  tabs.forEach((s) => s.close()); server?.closeAllConnections(); server?.close();
  if (chrome?.pid && chrome.exitCode === null && chrome.signalCode === null) { const end = new Promise((f) => chrome.once('exit', f)); chrome.kill('SIGTERM'); await Promise.race([end, rest(5000)]); if (chrome.exitCode === null && chrome.signalCode === null) { chrome.kill('SIGKILL'); await end; } }
  if (home && home.startsWith(tmpdir()) && home.includes('denbox-accept24-')) await rm(home, { recursive: true, force: true, maxRetries: 5, retryDelay: 200 });
});
/** An 8-bit PNG, RGB or RGBA, not interlaced. */
function readPNG(b) {
  let at = 8; const idat = []; while (at < b.length) { const n = b.readUInt32BE(at); if (b.toString('latin1', at + 4, at + 8) === 'IDAT') idat.push(b.subarray(at + 8, at + 8 + n)); at += n + 12; } const w = b.readUInt32BE(16), h = b.readUInt32BE(20), n = { 2: 3, 6: 4 }[b[25]]; assert.ok(n && b[24] === 8, 'an unexpected kind of screenshot');
  const raw = inflateSync(Buffer.concat(idat)), row = w * n, d = new Uint8Array(row * h); for (let y = 0; y < h; y++) { const f = raw[y * (row + 1)]; for (let x = 0; x < row; x++) { const i = y * row + x, a = x >= n ? d[i - n] : 0, u = y ? d[i - row] : 0, c = y && x >= n ? d[i - row - n] : 0, p = a + u - c, A = Math.abs(p - a), U = Math.abs(p - u), C = Math.abs(p - c); d[i] = raw[y * (row + 1) + 1 + x] + [0, a, u, a + u >> 1, A <= U && A <= C ? a : U <= C ? u : c][f]; } }
  return { w, h, at: (x, y) => { const i = (Math.round(y) * w + Math.round(x)) * n; return [d[i], d[i + 1], d[i + 2]]; } };
}

test('pixels, own page: the card in direct light is grey, with bounces it takes the tint the reference gives', async (c) => {
  const t = await tab('/'), plain = (s) => J(s, (_, v) => ArrayBuffer.isView(v) ? [...v] : v), spots = [[-.3, 0], [-.3, .3], [-.1, 0], [.1, -.3], [.4, .2]], gain = .3, ref = reference(), k = await t.js(`T.bake(${plain(sceneOf())},{patches:900}).key`); assert.equal(k, (await engine()).key(sceneOf()), 'the browser and Node give different keys');
  const want = (mode, [x, z]) => { const r = [0, 0, 0]; let n = 0; for (let j = -2; j <= 2; j++) for (let i = -2; i <= 2; i++) { const v = ref.at(1, [x + i * .02, 0, z + j * .02]); n++; for (let k = 0; k < 3; k++) r[k] += gain * .8 * ((mode !== 'indirect' ? v.direct : 0) + (mode !== 'direct' ? v.indirect[k] : 0)); } return r.map((v) => v / n); }, got = {};
  for (const mode of ['direct', 'indirect', 'both']) { const p = await t.js(`T.show('${mode}',${gain},${J(spots)})`); assert.equal(p.error, 0); got[mode] = p.at; p.at.forEach((v, i) => { const w = want(mode, spots[i]); assert.ok(Math.max(...w) < 1, 'the test is too bright'); v.forEach((x, k) => assert.ok(Math.abs(x - w[k]) <= .12 * w[k] + .004, `${mode}, card at ${spots[i]}, channel ${k}: ${x.toFixed(4)} instead of ${w[k].toFixed(4)}`)); }); }
  c.diagnostic(`near the wall, linear: direct ${got.direct[0].map((x) => x.toFixed(3))}, bounced ${got.indirect[0].map((x) => x.toFixed(3))}, both ${got.both[0].map((x) => x.toFixed(3))}; expected both ${want('both', spots[0]).map((x) => x.toFixed(3))}`);
  got.direct.forEach((v) => assert.ok(Math.abs(v[0] - v[1]) < 1e-6 && Math.abs(v[1] - v[2]) < 1e-6, 'the card is tinted in direct light: ' + v)); assert.ok(got.both[0][0] > got.both[0][1] * 1.05, 'no red on the card');
  const moved = sceneOf({ x: -1.5 }); assert.notEqual(await t.js(`T.key(${plain(moved)})`), k, 'the moved wall leaves the bake valid'); await t.js(`T.bake(${plain(moved)},{patches:900}).key`); const far = (await t.js(`T.show('indirect',${gain},${J(spots)})`)).at[0][0], f = gain * .8 * reference({ x: -1.5 }).at(1, [-.3, 0, 0]).indirect[0]; c.diagnostic(`wall 1 m further away: ${far.toFixed(4)}, expected ${f.toFixed(4)}, before ${got.indirect[0][0].toFixed(4)}`); assert.ok(Math.abs(far - f) <= .15 * f + .004, `after moving the wall ${far} instead of ${f}`); assert.deepEqual(await t.js('T.errors'), []);
});

// ---- As a person meets it in the workspace
const project = (v, p) => { const c = v.camera, s = (a, b) => a.map((x, k) => x - b[k]), nrm = (a) => { const l = Math.hypot(...a); return a.map((x) => x / l); }, z = nrm(s(c.eye, c.target)), x = nrm(cross(c.up, z)), y = cross(z, x), d = s(p, c.eye), f = v.h / 2 / Math.tan(c.fov * Math.PI / 360), q = -dot(d, z); return [v.x + v.w / 2 + dot(d, x) * f / q, v.y + v.h / 2 - dot(d, y) * f / q]; };
const middle = (l) => [...l].sort((a, b) => a - b)[l.length >> 1];
async function look(t) { const v = await t.js('T.where()'), p = await t.shot(), over = (l) => [0, 1, 2].map((k) => middle(l.map((q) => p.at(...project(v, q))[k]))), pts = (f) => Array.from({ length: 49 }, (_, i) => f((i % 7) / 6, Math.floor(i / 7) / 6)); return { near: over(pts((a, b) => [-.35 + .2 * a, 0, -.3 + .6 * b])), far: over(pts((a, b) => [.3 + .2 * a, 0, -.3 + .6 * b])), wall: over(pts((a, b) => [-.5, .3 + .5 * a, -.4 + .35 * b])) }; }
const baked = async (path = '/ui') => { const t = await tab(path); t.first = await look(t); assert.ok(t.first.near[1] > 60 && t.first.wall[0] > 2 * t.first.wall[1], 'this test does not find card and wall in the picture: ' + J(t.first)); await t.js('T.tool()'); await t.js('T.work()'); return t; };
/** The same steps in a workspace that never baked: what the picture has to be once the bake is dropped. */
const unbaked = async (path, steps) => { const t = await tab(path); await steps(t); return look(t); }, same = (a, b, by = 4) => ['near', 'far', 'wall'].every((k) => a[k].every((x, i) => Math.abs(x - b[k][i]) <= by));
const isRed = (v) => v[0] > 1.5 * v[1], stillBaked = async (t) => /baked/i.test(await t.js('T.hud()'));

test('workspace: the bake is reached under Tools; direct only shows a grey card, bounces only a red one, all light both', async (c) => {
  const t = await baked(), see = {}; for (const w of ['direct', 'bounces|indirect', 'all']) { await t.js(`T.way(${J(w)})`); see[w.slice(0, 3)] = await look(t); } c.diagnostic('card near the wall, 0 to 255: ' + Object.entries(see).map(([k, v]) => `${k} ${v.near}`).join('; ') + '; far from it: ' + Object.entries(see).map(([k, v]) => `${k} ${v.far}`).join('; '));
  const { dir, bou, all } = see; assert.ok(Math.max(...dir.near) - Math.min(...dir.near) <= 2, 'the white card is tinted in direct light: ' + dir.near); assert.ok(dir.near[0] > 60, 'the card is dark in direct light'); assert.ok(bou.near[0] > 2 * bou.near[1] && bou.near[0] > 20, 'the bounce on the card is not red: ' + bou.near); assert.ok(bou.near[0] > bou.far[0], 'the bounce does not fade away from the wall');
  assert.ok(all.near[0] >= dir.near[0] + 3, `bounced light adds nothing that can be seen: ${dir.near} and ${all.near}`); assert.ok(all.near[0] - all.near[1] >= 3, 'no red on the card with all light: ' + all.near); assert.deepEqual(await t.js('T.errors'), []);
});

test('workspace: the panel says how far it settled, and working it out again gives the same picture', async (c) => {
  const t = await baked(), said = (await t.js('T.text()')).replace(/\n+/g, ' '); c.diagnostic(/Patches.{0,120}/.exec(said)?.[0] || said.slice(-300)); assert.match(said, /Settled\s*yes/i); assert.match(said, /Bounces\s*[1-9]/); const n = +/Patches\s*([\d,]+)/.exec(said)?.[1].replace(/,/g, ''); assert.ok(n > 100 && n <= 4000, n + ' patches');
  const a = await look(t); await t.js('T.work()'); assert.deepEqual(await look(t), a, 'a second bake of the same scene looks different');
});

const edits = { 'wall colour': ['Wall', 'm1color', '#19e619'], 'place of the wall': ['Wall', 'o1transform.t.0', '-1.2'], 'brightness of the lamp': ['Bulb', 'l1intensity', '3'], 'place of the lamp': ['Bulb', 'l1pos.0', '.5'] };
for (const [name, [row, field, value]] of Object.entries(edits)) test(`workspace: after a change of the ${name} the old bake is no longer shown as the light of the scene`, async (c) => {
  const t = await baked(), before = await look(t); assert.ok(await stillBaked(t), 'the bake is not shown after working it out'); await t.js(`T.pick(${J(row)})`); await t.js('T.press(/^Settings$/)'); const was = J(await t.js('T.ui.getScene()')); await t.js(`T.fill(${J(field)},${J(value)})`); assert.notEqual(J(await t.js('T.ui.getScene()')), was, 'the change did not reach the scene');
  const now = await look(t), hud = await t.js('T.hud()'); c.diagnostic(`picture says "${hud}"; wall ${before.wall} -> ${now.wall}, card ${before.near} -> ${now.near}`);
  await t.js('T.press(/^Tools$/)'); await t.js('T.press(/bounced light|radiosity/i)'); const panel = (await t.js('T.text()')).replace(/\n+/g, ' '); assert.match(panel, /changed since|out of date/i, 'the tool does not say that the bake is out of date'); const later = await look(t), plain = await unbaked('/ui', async (u) => { await u.js(`T.pick(${J(row)})`); await u.js('T.press(/^Settings$/)'); await u.js(`T.fill(${J(field)},${J(value)})`); }), hud2 = await t.js('T.hud()'); c.diagnostic(`back in the tool: picture says "${hud2}", wall ${later.wall}`); assert.ok(!/baked/i.test(hud2), 'even the opened tool keeps the old bake in the picture'); assert.ok(same(later, plain), `the opened tool says the bake is dropped, the picture is ${J(later)}, without any bake ${J(plain)}`);
  assert.ok(!/baked/i.test(hud), `right after the change the picture still shows the old bake ("${hud}"); wall ${now.wall}, before the change ${before.wall}`); assert.ok(same(now, plain), `the note is gone, the picture is still ${J(now)}, without any bake ${J(plain)}`); if (name === 'wall colour') assert.ok(now.wall[1] > now.wall[0], 'the wall is green now, the picture shows ' + now.wall);
});

test('workspace: working it out again after the wall moved away gives the card less red', async (c) => {
  const t = await baked(); await t.js(`T.way('bounces|indirect')`); const close = await look(t); await t.js(`T.pick('Wall')`); await t.js('T.press(/^Settings$/)'); await t.js(`T.fill('o1transform.t.0','-1.2')`); await t.js('T.tool()'); await t.js('T.work()'); await t.js(`T.way('direct')`); const direct = await look(t); await t.js(`T.way('all')`); const all = await look(t);
  // The reference in the same place: how much of the light near the wall is bounced, before and after
  const part = (x) => { const v = reference({ x }).at(1, [-.25, 0, 0]); return v.indirect[0] / v.direct; }; c.diagnostic(`bounces only, wall near: ${close.near}; wall 0.7 m away: direct ${direct.near}, all ${all.near}; bounced against direct by the reference ${part(-.5).toFixed(3)} and ${part(-1.2).toFixed(3)}`);
  assert.ok(part(-1.2) < part(-.5) / 4); assert.ok(await stillBaked(t), 'the new bake is not shown'); assert.ok(all.near[0] >= direct.near[0], 'bounces take light away'); assert.ok(all.near[0] - direct.near[0] < 15 / 2, `the moved wall still tints the card as before: ${direct.near} and ${all.near}`);
});

test('workspace: undo of a change makes the kept bake fit again or asks for a new one, never a wrong picture', async () => {
  const t = await baked(); await t.js(`T.pick('Wall')`); await t.js('T.press(/^Settings$/)'); await t.js(`T.fill('m1color','#19e619')`); await t.js('T.tool()'); await t.js('T.work()'); const green = await look(t); assert.ok(green.wall[1] > green.wall[0] && green.near[1] > green.near[0], 'the new bake does not follow the green wall: ' + J(green));
  await t.js('T.press(/^Undo/)'); await rest(500); const back = await look(t); assert.ok(isRed(back.wall), `after undo the wall is red, the picture shows ${back.wall} ("${await t.js('T.hud()')}")`);
});

test('workspace: moving through time moves the wall, so the bake of the other moment is dropped', async (c) => {
  const t = await baked('/ui?moving'), before = await look(t); assert.ok(isRed(before.wall)); await t.js(`(async()=>{const e=document.querySelector('input[type=range][aria-label="Time"]');e.value=0;e.dispatchEvent(new Event('input',{bubbles:true}));e.dispatchEvent(new Event('change',{bubbles:true}));await new Promise((f)=>setTimeout(f,800))})()`);
  const slide = `(async()=>{const e=document.querySelector('input[type=range][aria-label="Time"]');e.value=0;e.dispatchEvent(new Event('input',{bubbles:true}));e.dispatchEvent(new Event('change',{bubbles:true}));await new Promise((f)=>setTimeout(f,800))})()`, plain = await unbaked('/ui?moving', async (u) => { await u.js('T.tool()'); await u.js(slide); }), now = await look(t), hud = await t.js('T.hud()'); c.diagnostic(`at 0 s the wall stands 1 m further away; picture says "${hud}", where it stood ${before.wall} -> ${now.wall}`); assert.ok(!/baked/i.test(hud), `the picture at 0 s still shows the bake of 2 s ("${hud}")`); assert.ok(same(now, plain), `the picture at 0 s is ${J(now)}, without any bake ${J(plain)}`);
});

test('workspace: the bake also works for the desk lamp the workspace opens with', async (c) => {
  const t = await tab('/ui?lamp'); await t.js('T.tool()'); await t.js('T.work()'); const said = (await t.js('T.text()')).replace(/\n+/g, ' '); c.diagnostic(/Patches.{0,120}/.exec(said)?.[0]); const left = +/on its way\s*([\d.]+)\s*%/.exec(said)?.[1]; assert.ok(left < .4, `${left} % of the light is still on its way, one step of 8 bits is 0.4 %`); assert.ok(await stillBaked(t)); assert.deepEqual(await t.js('T.errors'), []);
});

test('workspace: the bake of the desk lamp the workspace opens with is reported as settled', async (c) => {
  const t = await tab('/ui?lamp'); await t.js('T.tool()'); await t.js('T.work()'); const said = (await t.js('T.text()')).replace(/\n+/g, ' '); c.diagnostic(/Patches.{0,120}/.exec(said)?.[0]); assert.match(said, /Settled\s*yes/i, 'the panel itself says that the light did not settle');
});

import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import {tale, prepare, teller, changesIn} from '../../scene/tale.mjs';
import {validateScene, save, load} from '../../scene/model.mjs';
import {apply, dist, invert} from '../../scene/math.mjs';

// A project as linked.py gives it
function view(guests, price, {kinds = ['invitation', 'budget', 'slides'], slides = 3, edited = false} = {}) {
  const money = n => '$' + n, r = (text, field) => field ? {text, field} : {text}, row = (id, label, text) => ({block: id, runs: [r(label + ': '), r(text, id)]}), income = guests * price, cost = guests * 7 + 90, heads = [['b6', 'b7'], ['b8', 'b9'], ['b10', 'b11']].slice(0, slides);
  const ref = {source: 's1', line: 3, col: null, quote: '16 guests at $18 each'}, field = (id, label, value, type = 'int', origin = 'extracted') => ({id, role: id, label, type, value: String(value), text: type === 'money' ? money(value) : String(value), origin, ref: origin === 'computed' ? null : ref});
  const all = {invitation: {id: 'a1', kind: 'invitation', style: {face: 'serif', accent: '#7a3b2e', align: 'center'}, blocks: [{block: 'b1', role: 'title', runs: [r('Moonrise Supper')]}, {block: 'b3', role: 'line', runs: [r('A table for '), r(String(guests), 'f1'), r(' guests')]}]},
    budget: {id: 'a2', kind: 'budget', blocks: [row('f1', 'Guests', String(guests)), row('f2', 'Ticket price', money(price)), row('f9', 'Ticket revenue', money(income)), row('f12', 'Total cost', money(cost))]},
    slides: {id: 'a3', kind: 'slides', slides: heads, blocks: heads.flat().map((id, i) => ({block: id, role: i % 2 ? 'body' : 'heading', runs: [i === 3 ? r(String(guests), 'f1') : r('Words')]}))}};
  const f1 = edited ? {...field('f1', 'Guests', guests, 'int', 'edited'), ref: null, original: {value: '16', text: '16', ref}} : field('f1', 'Guests', guests);
  return {title: 'Moonrise Supper', fields: [f1, field('f2', 'Ticket price', price, 'money'), field('f9', 'Ticket revenue', income, 'money', 'computed'), field('f12', 'Total cost', cost, 'money', 'computed')], artifacts: kinds.map(k => all[k]), sources: [{key: 's1', name: 'brief.txt', text: 'Moonrise Supper\nSaturday\n16 guests at $18 each\n'}, {key: 's2', name: 'costs.csv', text: 'item,usd\nDinner,7\n'}]};
}
const project = (o = {}) => ({versions: [{name: 'From the files', view: view(16, 18, o)}, {name: 'Dearer', view: view(16, 20, o)}, {name: '24 guests', view: view(24, 20, {...o, edited: true})}]});
const times = (T, n = 90) => Array.from({length: n + 1}, (_, i) => T.length * i / n), spots = b => new Map(b.items.map(i => [i.id, i]));

// Pages drawn by hand: a line of ink for each number. Node has no canvas.
function sheet(w, h, numbers) { const rgba = new Uint8Array(w * h * 4).fill(240), ink = (x, y, n, tall) => { for (let j = y; j < y + tall; j++) for (let i = x; i < x + n; i++) rgba.set([40, 30, 30, 255], (j * w + i) * 4); }, regions = []; numbers.forEach(([block, digits, y]) => { ink(20, y, 60, 10); digits.forEach((d, i) => { if (d) ink(w - 40 - (digits.length - i) * 10, y, 8, d); }); regions.push({block, box: [16 / w, (y - 6) / h, (w - 32) / w, 26 / h]}); }); return {w, h, width: w, height: h, rgba, data: rgba, regions}; }
function pictures() { const page = (id, n, h = 300) => ({...sheet(212, h, n), version: id}), tag = {w: 60, h: 20, width: 60, height: 20, rgba: new Uint8Array(4800), data: new Uint8Array(4800)};
  const face = v => [page('i' + v, [['b3', v === 2 ? [6, 12] : [12, 6], 120]]), page('b' + v, [['f1', v === 2 ? [6, 12] : [12, 6], 60], ['f2', [9, 9], 90], ['f9', v === 2 ? [5, 5, 12] : [12, 12, 5], 120]]), page('s', [['b7', [8], 60]], 119), page('t' + v, [['b9', v === 2 ? [6, 12] : [12, 6], 40]], 119), page('u', [['b11', [8], 60]], 119)];
  return {faces: [face(0), face(1), face(2)], sources: [{...page('p', [['x', [9], 60]], 150), fact: [.1, .3, .2, .1]}, page('q', [['x', [9], 60]], 150)], names: [tag, tag], tabs: [tag, tag, tag], rail: [tag, tag, tag], accent: '#7a3b2e'}; }

test('every moment is a scene that can be saved, and the way back shows the same pictures', () => {
  const T = tale(project()), there = times(T).map(t => JSON.stringify(T.at(t))); assert.equal(T.chapters.map(c => c.id).join(' '), 'drop thread unfold change time rest'); assert.ok(T.length > 12 && T.length < 30);
  times(T).reverse().forEach((t, i) => assert.equal(JSON.stringify(T.at(t)), there[there.length - 1 - i], 'on the way back at ' + t));
  for (const s of there) validateScene(JSON.parse(s)); const text = save(T.scene); assert.equal(save(load(text)), text); assert.deepEqual(new Set(T.scene.links.map(l => l.artifact)), new Set(['invitation', 'budget', 'slides/1', 'slides/2', 'slides/3']));
  for (const t of [NaN, -5, 1e9, undefined]) { validateScene(T.at(t)); assert.ok(T.build(t).items.length); }
  T.chapters.forEach((c, i, all) => { assert.ok(c.title && c.say && c.rest >= c.t && c.rest <= c.end + .11, c.id); if (i) assert.ok(Math.abs(c.t - all[i - 1].end) < .11 && c.t > all[i - 1].t); });
});
test('nothing jumps, bends into numbers that are none, or goes through the desk', () => {
  const T = tale(project(), {pictures: pictures()}); let last = null, eye = null;
  for (let t = 0; t <= T.length; t += 1 / 60) {
    const b = T.build(t), now = spots(b); assert.ok(b.camera.eye.every(Number.isFinite)); if (eye) assert.ok(dist(eye, b.camera.eye) < .03, 'the eye at ' + t); eye = b.camera.eye;
    assert.equal(b.lights.length, 4); assert.equal(new Set(b.items.map(i => i.id)).size, b.items.length); for (const i of b.items) for (const g of i.mesh.groups || []) assert.ok(b.materials[g.mat] || b.materials[i.mat], i.id + ' has no material');
    const ends = new Map(); for (const [id, i] of now) { if (!/^(sheet|source|lamp)/.test(id)) continue; const p = i.mesh.pos, all = []; for (let k = 0; k < p.length; k += 3) { const q = apply(i.matrix, [p[k], p[k + 1], p[k + 2]]); assert.ok(q.every(Number.isFinite), id); if (!id.startsWith('lamp')) assert.ok(q[1] > -.0012, `${id} is ${q[1]} under the desk at ${t}`); if (!k || k === p.length - 3) all.push(q); } ends.set(id, all); if (last?.has(id)) all.forEach((q, k) => assert.ok(dist(q, last.get(id)[k]) < .05, `${id} jumps ${dist(q, last.get(id)[k])} at ${t}`)); } last = ends;
  }
});
test('a sheet that folds up does not go through the version behind it', () => {
  const T = tale(project()), at = T.moment(0); for (let t = at; t < T.moment(1); t += 1 / 30) { const m = spots(T.build(t)); let near = Infinity, far = -Infinity; for (const [id, i] of m) { const p = i.mesh.pos; if (!/^sheet[12]\./.test(id)) continue; for (let k = 0; k < p.length; k += 3) { const q = apply(i.matrix, [p[k], p[k + 1], p[k + 2]]); if (id.startsWith('sheet2')) near = Math.min(near, q[2]); else if (id === 'sheet1.1') far = Math.max(far, q[2]); } } assert.ok(near > far - .002, `at ${t}: ${near} is behind ${far}`); }
});
test('the two outer slides never cut through each other', () => {
  const T = tale(project()); let both = 0;
  for (let t = 0; t < T.length; t += 1 / 60) for (const k of [0, 1, 2]) { const m = spots(T.build(t)), a = m.get(`sheet${k}.2`), b = m.get(`sheet${k}.4`), c = m.get(`sheet${k}.3`); if (!a || !b || !c) continue; both++;
    // How far each has turned from the slide between them: past 122 degrees they reach each other, so then one must be nearly flat
    const up = i => [i.matrix[4], i.matrix[5], i.matrix[6]], turn = i => { const p = up(i), q = up(c), l = Math.hypot(...p) * Math.hypot(...q); return Math.acos(Math.max(-1, Math.min(1, p.reduce((s, x, n) => s + x * q[n], 0) / l))) * 180 / Math.PI; }, x = turn(a), y = turn(b); assert.ok(x < 122 || y < 122 || Math.min(180 - x, 180 - y) < 40, `sheet ${k} at ${t}: ${x} and ${y}`); }
  assert.ok(both > 100);
});
test('a slide that is folded over stays behind the strip, also while the strip bends', () => {
  const T = tale(project()); let seen = 0;
  for (let t = 0; t < T.length; t += 1 / 60) { const m = spots(T.build(t)); for (const k of [0, 1, 2]) for (const n of [2, 4]) { const a = m.get(`sheet${k}.${n}`), c = m.get(`sheet${k}.3`); if (!a || !c || [4, 5, 6].reduce((s, j) => s + a.matrix[j] * c.matrix[j], 0) > -.9995) continue; seen++;
    const inv = invert(c.matrix), local = i => { const p = i.mesh.pos, q = []; for (let j = 0; j < p.length; j += 3) q.push(apply(inv, apply(i.matrix, [p[j], p[j + 1], p[j + 2]]))); return q; }, cols = new Map(local(c).map(p => [p[0].toFixed(4), p])), strip = [...cols.values()].sort((p, q) => p[0] - q[0]);
    for (const q of local(a)) { const j = Math.max(1, strip.findIndex(p => p[0] >= q[0]) < 0 ? strip.length - 1 : strip.findIndex(p => p[0] >= q[0])), A = strip[j - 1], B = strip[j], z = q[2] - A[2] - (B[2] - A[2]) * (q[0] - A[0]) / (B[0] - A[0]); assert.ok(z < .0001 && z > -.004, `sheet${k}.${n} is ${z} from the strip at ${t}`); } } }
  assert.ok(seen > 5);
});
test('the change: the number that was edited comes first, then only what depends on it, and the old number stays beside the new one', () => {
  const T = tale(project(), {pictures: pictures()}), c = T.changes, change = T.chapters.find(x => x.id === 'change'); assert.equal(c[0].block, 'f1'); assert.equal(c[0].face, 1); assert.deepEqual(new Set(c.map(x => x.face + x.block)), new Set(['1f1', '1f9', '0b3', '3b9'])); assert.ok(c.every((x, i) => !i || x.at > c[0].at && x.at >= c[i - 1].at));
  assert.match(change.say, /^Guests goes from 16 to 24\. 4 places/); const ids = t => T.build(t).items.map(i => i.id); assert.ok(!ids(change.t + .1).some(i => /^(new|old|lit)\d/.test(i)));
  const mid = ids(change.t + c[0].at + 1); for (const i of ['new0', 'old0', 'lit0']) assert.ok(mid.includes(i), i); assert.ok(!ids(T.length).some(i => /^(new|old|lit|wave|bar)\d/.test(i)), 'all gone at rest');
});
test('ray tracing can hold every picture: at most eight maps at any moment, each number on its own part of a map', () => {
  const T = tale(project(), {pictures: pictures()}); for (const t of times(T, 120)) { const b = T.build(t), maps = new Set(); for (const i of b.items) for (const g of i.mesh.groups || []) { const m = b.materials[g.mat] || b.materials[i.mat]; if (/^lamp:/.test(i.id) || !m.map) continue; assert.ok(T.textures[m.map], m.map); maps.add(m.map); if (m.map !== 'wood') assert.ok(i.mesh.uv.every(x => x > -1e-6 && x < 1 + 1e-6), i.id); } assert.ok(maps.size <= 8, maps.size + ' maps at ' + t); }
  const many = tale({versions: Array.from({length: 5}, (_, i) => ({name: 'V' + i, view: view(16 + i, 18)}))}, {pictures: {...pictures(), faces: Array.from({length: 5}, (_, v) => [0, 1, 2, 3, 4].map(f => ({...sheet(212, f < 2 ? 300 : 119, [['x', [6], 40]]), version: v + '.' + f}))), tabs: Array(5).fill(pictures().tabs[0]), rail: Array(5).fill(pictures().rail[0])}}); assert.ok(Object.keys(many.textures).length <= 8, Object.keys(many.textures).join(' '));
});
test('what is hidden is not drawn: a shut wing cannot shine through its sheet', () => {
  const T = tale(project()), ids = t => T.build(t).items.map(i => i.id).filter(i => /^sheet/.test(i)); assert.deepEqual(ids(T.chapters.find(c => c.id === 'unfold').t), ['sheet2.1']); assert.equal(ids(T.chapters.find(c => c.id === 'unfold').rest).length, 5);
});
test('differences between pictures: whole numbers, nothing for equal ones', () => {
  const a = sheet(400, 300, [['x', [12, 6, 12], 60], ['y', [9], 200]]), b = sheet(400, 300, [['x', [12, 12, 12], 60], ['y', [9], 200]]), d = changesIn(a, b); assert.equal(d.length, 1); assert.ok(d[0][0] * 400 <= 331 && (d[0][0] + d[0][2]) * 400 >= 358, 'all three digits: ' + d[0].map(x => x * 400)); assert.ok(d[0][1] * 300 < 72 && d[0][3] < .1); assert.deepEqual(changesIn(a, a), []); assert.deepEqual(changesIn(a, sheet(200, 300, [])), []); assert.deepEqual(changesIn(null, a), []);
});
test('any project: one version, seven, no change, missing pages, slides, files, facts and places', () => {
  const ids = T => T.chapters.map(c => c.id).join(' '), run = p => { const T = tale(p); for (const t of times(T, 24)) { validateScene(T.at(t)); const b = T.build(t); assert.ok(b.items.every(i => i.matrix.every(Number.isFinite))); } return T; }, one = view(16, 18);
  assert.equal(ids(run({versions: [{name: 'Only', view: one}]})), 'drop thread unfold'); assert.equal(ids(run({versions: [{view: one}, {view: one}]})), 'drop thread unfold time rest'); assert.equal(run({versions: [one]}).versions[0], 'Version 1');
  const many = run({versions: Array.from({length: 7}, (_, i) => ({name: 'V' + i, view: view(16 + i, 18)}))}); assert.deepEqual(many.versions, ['V2', 'V3', 'V4', 'V5', 'V6']); assert.ok(many.length < 30); assert.ok(many.moment(4) <= many.chapters.at(-1).t && many.moment(1) < many.moment(2)); assert.equal(many.moment(99), many.moment(4));
  for (const o of [{kinds: ['budget']}, {kinds: ['invitation', 'slides'], slides: 1}, {kinds: ['slides'], slides: 2}, {kinds: []}, {slides: 2}]) run(project(o));
  const bare = project(); for (const v of bare.versions) { v.view.sources = [{key: 's1', name: null, text: null, removed: true}]; } assert.equal(ids(run(bare)), 'drop unfold change time rest'); run({versions: [{view: {artifacts: []}}, {view: {artifacts: [], fields: null}}]}); run({...project(), fact: 'not there', sources: [{key: 's1', name: 'a.txt', text: ''}]});
  for (const p of [null, {}, {versions: []}, {versions: [{name: 'x'}]}]) assert.throws(() => tale(p), /needs a project/);
});
test('a narrow window sees all of the sheet: the eye stands further away', () => {
  const T = tale(project()), t = T.chapters.find(c => c.id === 'unfold').rest, far = a => { const c = T.build(t, {aspect: a}).camera; return dist(c.eye, c.target); }; assert.equal(far(1.6), far(2.4)); assert.ok(far(.5) > far(1.6) * 1.5); for (const a of [0, NaN, -1, 1e9]) assert.ok(Number.isFinite(far(a)));
});
test('prepare can be stopped', async () => { const stop = new AbortController(); stop.abort(); const make = (w, h) => ({width: w, height: h, getContext: () => null}); await assert.rejects(prepare(project(), {make, signal: stop.signal})); });

// The player, with a clock that runs by hand
function hand(T, o = {}) { let next = null, now = 0, asked = 0; const seen = [], clock = {frame: f => { asked++; next = f; return asked; }, cancel: () => { next = null; }}, P = teller(T, (t, s) => seen.push([t, s]), {clock, ...o}); return {P, seen, run(seconds, ms = 1000 / 60) { for (let i = 0; i < seconds * 1000 / ms && next; i++) { const f = next; next = null; now += ms; f(now); } }, get waiting() { return !!next; }, get asked() { return asked; }}; }
test('the player: over at any moment without a jerk, both ways, and no frame at rest', () => {
  const T = tale(project()), a = hand(T); assert.equal(a.asked, 0); a.P.play(); a.run(3); const x = a.P.t, v = a.P.velocity; assert.ok(x > 2 && v > .9 && a.waiting); a.P.reverse(); a.run(.0167); assert.ok(Math.abs(a.P.t - x) < .04 && a.P.velocity < v && a.P.velocity > 0); a.run(40); assert.equal(a.P.t, 0); assert.ok(!a.waiting && !a.P.running); a.P.play(); a.run(60); assert.equal(a.P.t, T.length); assert.ok(!a.waiting);
  assert.ok(a.seen.every(([t], i) => !i || Math.abs(t - a.seen[i - 1][0]) < .05)); assert.deepEqual(a.seen.at(-1), [T.length, {moving: false, sharp: 1, rich: true}]);
  a.P.to('unfold'); a.run(.3); a.P.to('time'); a.run(.1); a.P.hold(6); a.run(3); assert.equal(a.P.t, 6); assert.ok(!a.waiting); a.P.play(); a.run(1); const p = a.P.t; a.P.pause(); a.run(.05); assert.ok(a.waiting && a.P.t > p, 'it glides to a stop'); a.run(1); assert.ok(!a.waiting && a.P.t - p < .12); assert.equal(a.seen.at(-1)[1].moving, false);
  a.P.play(); a.run(.5); a.P.visible(false); assert.ok(!a.waiting); a.P.visible(true); assert.ok(a.waiting); a.P.stop(); a.P.play(); a.run(1); assert.ok(!a.waiting); a.P.to(NaN);
});
test('the player turns round at the end, at the beginning and after a pause', () => {
  const T = tale(project()), a = hand(T); a.P.play(); a.run(60); assert.equal(a.P.t, T.length); a.P.reverse(); a.run(2); assert.ok(a.P.t < T.length - 1); a.P.pause(); a.run(1); const x = a.P.t; a.P.reverse(); a.run(1); assert.ok(a.P.t > x);
  a.P.pause(); a.run(1); const y = a.P.t; a.P.reverse(); a.run(1); assert.ok(a.P.t < y); a.P.back(); a.run(60); assert.equal(a.P.t, 0); a.P.reverse(); a.run(1); assert.ok(a.P.t > 0);
});
test('the player: still pictures under reduced motion, fewer dots only while a slow chip moves', () => {
  const T = tale(project()), a = hand(T, {reduced: true}); a.P.play(); assert.equal(a.P.t, T.chapters[0].rest); a.P.to('change'); a.P.back(); a.P.hold(5); a.P.pause(); assert.equal(a.asked, 0); assert.ok(a.seen.every(([, s]) => !s.moving)); for (let i = 0; i < 9; i++) a.P.play(); assert.equal(a.P.t, T.length);
  let quiet = false; const b = hand(T, {reduced: () => quiet}); b.P.play(); b.run(1); quiet = true; b.run(1); assert.ok(!b.waiting); assert.equal(b.seen.at(-1)[1].moving, false);
  const slow = hand(T); slow.P.play(); slow.run(2, 40); assert.ok(slow.seen.at(-1)[1].sharp < 1); assert.ok(slow.seen.findIndex(([, s]) => !s.rich) < slow.seen.findIndex(([, s]) => s.sharp < 1), 'first without the effects, then fewer dots'); slow.P.pause(); slow.run(3, 40); assert.equal(slow.seen.at(-1)[1].sharp, 1); assert.equal(slow.seen.at(-1)[1].rich, true); const fast = hand(T); fast.P.play(); fast.run(4); assert.ok(fast.seen.every(([, s]) => s.sharp === 1));
});
test('the module keeps to the rules of the page', async () => { const s = await readFile(new URL('../../scene/tale.mjs', import.meta.url), 'utf8'); for (const l of s.split('\n').filter(l => /^import/.test(l))) assert.match(l, /^import \{ [\w, ]+ \} from '\.\/\w+\.mjs';$/), assert.ok(!/ as /.test(l)); assert.ok(!/\beval\b|new Function|innerHTML|<\/script|<!--|^export (default|\{)/m.test(s)); });
test('a title that alone was changed has its part too, and says so', () => {
  const a = view(16, 18), b = structuredClone(a); b.title = 'Moonrise Dinner'; const T = tale({versions: [{name: 'A', view: a}, {name: 'B', view: b}]}), c = T.chapters.find(x => x.id === 'change'); assert.ok(c); assert.equal(c.title, 'A new title'); assert.match(c.say, /from Moonrise Supper to Moonrise Dinner/); assert.ok(!tale({versions: [{name: 'A', view: a}, {name: 'B', view: structuredClone(a)}]}).chapters.some(x => x.id === 'change'));
});

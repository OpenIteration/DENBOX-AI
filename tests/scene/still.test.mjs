// The chart as a still life, the pages on the paper and the finishes, without a browser: the canvas below only remembers what was written on it.
import test from 'node:test';
import assert from 'node:assert/strict';
import {budgetTable, chartScene, readTable, moneyText} from '../../scene/charts.mjs';
import {drawArtifact} from '../../scene/paper.mjs';
import {presets, texture} from '../../scene/looks.mjs';

const pad_ = () => { const said = []; const make = (w = 8, h = 8) => { const c = {width: w, height: h, getContext: () => ctx}, ctx = new Proxy({canvas: c, font: '20px serif', fillText: (t) => said.push(String(t)), measureText: (t) => { const size = +(/(\d+(?:\.\d+)?)px/.exec(ctx.font)?.[1] || 20); return {width: [...String(t)].length * size * .52, actualBoundingBoxAscent: size * .7, actualBoundingBoxDescent: size * .2, fontBoundingBoxAscent: size * .8, fontBoundingBoxDescent: size * .2, actualBoundingBoxLeft: 0, actualBoundingBoxRight: [...String(t)].length * size * .52}; },
  getImageData: (x, y, a, b) => ({width: a, height: b, data: new Uint8ClampedArray(a * b * 4)}), createImageData: (a, b) => ({width: a, height: b, data: new Uint8ClampedArray(a * b * 4)}), createLinearGradient: () => ({addColorStop() {}}), createPattern: () => ({})}, {get: (o, k) => k in o ? o[k] : () => {}, set: (o, k, v) => { o[k] = v; return true; }}); return c; }; return {said, make}; };
const readBack = (t) => { const m = /^(−?)\D*?([\d,]+(?:\.\d+)?)([KMB]?)$/.exec(t); return m && (m[1] ? -1 : 1) * Number(m[2].replaceAll(',', '')) * ({K: 1e3, M: 1e6, B: 1e9}[m[3]] || 1); };

test('every number on the scale of a chart is the value of its line, also in a currency without cents', () => {
  for (const currency of [{code: 'JPY', sign: '¥', places: 0}, {code: 'KRW', sign: '₩', places: 0}, 'JPY', 'EUR', {code: 'EUR', sign: '€', places: 2}]) for (const top of [1.2e6, 2.4e6, 7e6, 9e6, 1.3e7, 2.2e9]) {
    const {said, make} = pad_(), s = chartScene({title: 'T', currency, labels: ['A', 'B'], series: [{name: 'Cost', values: [top, top / 3]}]}, {canvas: make(), make}), lines = Object.values(s.objects).map((o) => /^Line at (.*)$/.exec(o.name)?.[1]).filter(Boolean).map(readBack), ticks = said.filter((t) => /[KMB]$/.test(t)).map(readBack);
    assert.ok(lines.length > 2 && ticks.length > 1, 'the scale is written'); for (const t of ticks) assert.ok([0, ...lines].some((l) => Math.abs(l - t) <= Math.abs(t) * 1e-9), `${t} stands at none of ${lines} (${JSON.stringify(currency)}, ${top})`);
  }
});
const view = (costs, unit = 'guests', n = 24) => ({title: 'Supper', currency: {code: 'EUR', sign: '€', places: 2}, fields: [{role: 'count', label: 'Guests', unit, value: n}, ...costs.map(([label, value, basis]) => ({role: 'cost', label, value, basis}))]});
test('a budget with many costs is brought into the chart with one honest row for the rest', () => {
  const costs = Array.from({length: 40}, (_, i) => ['Cost ' + i, String((i * 7) % 40 + 1), i % 3 ? 'once' : 'per_head']), t = budgetTable(view(costs), [24, 48]); assert.equal(t.labels.length, 12); assert.equal(t.labels.at(-1), 'Other (29 costs)'); readTable(t);
  [24, 48].forEach((n, k) => { const all = costs.reduce((a, [, v, b]) => a + v * (b === 'once' ? 1 : n), 0); assert.equal(t.versions[k].series[0].values.reduce((a, v) => a + v, 0), all); }); assert.equal(budgetTable(view(costs.slice(0, 12))).labels.length, 12); assert.equal(budgetTable(view(costs.slice(0, 13)), null, {others: (n) => n + ' autres'}).labels.at(-1), '2 autres');
  assert.throws(() => budgetTable(view([['Venue', '200', null]])), /can be drawn yet/); assert.throws(() => budgetTable(view([['Venue', null, 'once']])), /can be drawn yet/);
});
test('the chart counts what the project counts, also when it is one', () => {
  const name = (unit, n) => budgetTable(view([['Venue', '200', 'once']], unit, n)).versions[0].name; assert.equal(name('students', 24), '24 students'); assert.equal(name('', 24), '24 people'); assert.equal(name('guests', 1), 'Guests: 1'); assert.equal(name('अतिथि', 24), '24 अतिथि'); assert.equal(moneyText(200, 'EUR'), '€200');
});
test('in a loss the open part of the budget bar is called a shortfall', () => {
  const field = (role, label, value) => ({role, label, value: String(value)}), line = (i, label, text) => ({block: 'b' + i, role: 'line', runs: [{text: label + ': '}, {text, field: 'f' + i}]}), rows = [['revenue', 'Ticket revenue', 240, '€240'], ['total', 'Total costs', 548, '€548'], ['surplus', 'Projected surplus', -308, '−€308']];
  const doc = {kind: 'budget', title: 'Supper', style: {face: 'serif', accent: '#8a5a1c', align: 'center'}, fields: Object.fromEntries(rows.map(([r, l, v], i) => ['b' + i, field(r, l, v)])), blocks: rows.map(([, l, , t], i) => line(i, l, t))};
  const drawn = (more) => { const {said, make} = pad_(); drawArtifact({...doc, ...more}, {w: 1024, canvas: make(), make}); return said.join(' '); }, a = drawn(); assert.match(a, /Shortfall/); assert.equal(a.split('Projected surplus').length, 2, 'only the row itself carries its name');
});
test('brushed metal has fine faint lines and no broad bands like wood', () => {
  const rows = (name) => { const t = texture(name, 256, 1), mean = Array.from({length: 256}, (_, y) => { let s = 0; for (let x = 0; x < 256; x++) s += t.rgba[(y * 256 + x) * 4]; return s / 256 / 255; }), all = mean.reduce((a, b) => a + b) / 256, wide = mean.map((_, y) => { let s = 0; for (let i = 0; i < 16; i++) s += mean[(y + i) % 256]; return s / 16; }); return {all, fine: Math.max(...mean) - Math.min(...mean), broad: Math.max(...wide) - Math.min(...wide)}; };
  const b = rows('brushed'), w = rows('wood'); assert.ok(b.all > .95, 'the colour of the metal stays'); assert.ok(b.fine > .01, 'there are lines'); assert.ok(b.broad < .012, 'broad bands: ' + b.broad); assert.ok(b.broad < w.broad / 4); for (const id of ['copper', 'steel']) assert.ok(presets.find((p) => p.id === id).brush > .4);
});

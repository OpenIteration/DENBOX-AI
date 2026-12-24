// What a person has to press from the first window until the first question is sent. The app's own page in WebKit, with a stand-in for
// the Mac process and a made-up model that is there at once. Started by onboarding_facts.py:   node firstanswer.mjs built.html chats.json
import { createRequire } from 'node:module'; import { readFileSync } from 'node:fs'; import path from 'node:path'; import { pathToFileURL } from 'node:url';
const browser = await createRequire(path.join(path.resolve(process.env.WEB_TOOLS), 'x.js'))('playwright').webkit.launch(), page = await browser.newPage({ viewport: { width: 1230, height: 790 } });
const errors = [], steps = []; page.on('pageerror', (e) => errors.push(e.message));
await page.addInitScript((packet) => {
  const say = (v) => setTimeout(() => window.receive(v)), model = { key: 'small@1', repo: 'made-up/Small', state: 'READY', size: 1e9, kind: 'text', runtime: 'bundled' };
  window.sent = []; window.there = false; window.chosen = false; window.first = null;   // first: the app's record of the model of the first start (firstrun.py, waiting)
  const answer = (text) => {
    const x = JSON.parse(text), ok = (v) => say({ dev: { id: x.id, ok: v } }); sent.push(x.action);
    const list = () => ({ active: chosen ? model : null, first, trouble: '', installed: there ? [model] : [], downloads: [], servers: [], paused: [], memory: 16, free: 100, chip: 'made up', bare: true, easy: chosen ? null : { repo: model.repo, name: 'Small', say: 'Small', licence: 'Made up', about: 1e9, need: 3, short: 0, doubt: '' } });
    if (x.action === 'load') { say(packet); say({ firstRun: 1 }); }
    if (x.action === 'agent') ok({ runs: [], live: null, repeats: [], keep: null });
    if (x.action !== 'models') return;
    if (x.op === 'use') chosen = true;
    ok({ list, use: list, download: () => (first = { ...model, state: 'DOWNLOADING' }, { key: model.key, size: 1e9 }), fit: () => ({ fits: {}, room: 1e10, link: { on: false, state: 'off' } }),
      firstrun: () => ({ ...list(), available: 1e11, purposes: [{ id: 'everyday', label: 'Everyday questions', options: [1, 2].map((n) => ({ repo: n > 1 ? 'made-up/Other' : model.repo, name: n > 1 ? 'Other' : 'Small', about: 1e9, need: 3, short: 0, doubt: '', why: 'Made up.', licence: 'Made up', memory: 'Made up.', tested: 'Made up.' })) }] }) }[x.op]?.() ?? { rows: [] });
  };
  Object.defineProperty(window, 'webkit', { value: { messageHandlers: { bridge: { postMessage: answer } } } });
}, JSON.parse(readFileSync(process.argv[3], 'utf8')));
const wait = () => page.waitForTimeout(700), press = async (name, act) => { await act(); steps.push(name); await wait(); };
await page.goto(pathToFileURL(path.resolve(process.argv[2])).href);
await press('Download and start chatting', () => page.getByRole('button', { name: 'Download and start chatting' }).click());
const early = await page.evaluate(() => [notice.hidden ? '' : notice.innerText, document.getElementById('setupBar').hidden ? '' : document.getElementById('setupBar').innerText.replace(/\s+/g, ' ')].join(' ').trim());
await page.evaluate(() => { there = chosen = true; first = null; receive({ modelProgress: { key: 'small@1', state: 'READY', check: { ok: true, peak_gb: 1 } } }); }); await wait();
const use = page.getByRole('button', { name: 'Use this model' });
if (await use.count()) await press('Use this model', () => use.first().click());
if (await page.evaluate(() => modal.open)) await press('Close Preferences', () => page.keyboard.press('Escape'));
if (await page.evaluate(() => document.activeElement !== q)) await press('Click into the message box', () => page.click('#q'));
await page.keyboard.type('Hello'); await press('Send', () => page.keyboard.press('Enter'));
if (errors.length || !(await page.evaluate(() => sent.includes('ask')))) { console.error('The question was not sent.', errors); process.exit(1); }
console.log(JSON.stringify({ presses: steps, said_during_the_download: early })); await browser.close();

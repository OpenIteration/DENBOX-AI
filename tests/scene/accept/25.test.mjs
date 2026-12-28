// The map of the scene: which thing uses which material, light or linked page. Choosing an entry finds the thing in the picture, and changes
// and loose parts are still there after loading again.
// Run: node --test tests/scene/accept/25.test.mjs
// The scene below is known, so its nodes, connections and groups are counted by hand (WANT). Groups are found again by this file's own flood fill.
// The view is driven with real mouse and key events in headless Chrome (temporary profile, only its own process is stopped); "located" is judged
// by real pixels: every block has its own colour, and the blue one starts far outside the picture. Nothing is skipped: what is missing fails.
import test, {before, after} from 'node:test'; import assert from 'node:assert/strict';
import {spawn, spawnSync} from 'node:child_process'; import {createServer} from 'node:http'; import {mkdtemp, readFile, rm} from 'node:fs/promises';
import {tmpdir} from 'node:os'; import {join, resolve, extname, normalize} from 'node:path'; import {inflateSync} from 'node:zlib';

const ROOT = resolve(import.meta.dirname, '../../..'), wait = (ms) => new Promise((r) => setTimeout(r, ms));
async function need(file, ...names) {
  let m; try { m = await import(join(ROOT, 'scene', file)); } catch (e) { assert.fail(`scene/${file} cannot be loaded, so nothing here can be tested: ${e.message}`); }
  for (const n of names) assert.equal(typeof m[n], 'function', `scene/${file} has no function ${n}, which this test calls`);
  return m;
}

// ---------- the known scene
const EVIL = '<img src=x onerror="window.pwned=1">';
const box = (name, x, mat, more = {}) => ({name, kind: 'mesh', mat, source: {shape: 'box', w: .14, h: .14, d: .14}, transform: {t: [x, .1, 0], r: [0, 25, 0], s: [1, 1, 1]}, ...more});
const paint = (name, color) => ({name, color, rough: 1, emit: .6});
const add = (type, id, value) => ({op: 'add', type, id, value});
const EDITS = [
  add('material', 'm1', paint('Red paint', [.9, .02, .02])), add('material', 'm2', paint('Blue paint', [.02, .05, .9])), add('material', 'm3', paint('Green paint', [.02, .7, .05])), add('material', 'm4', paint('Yellow paint', [.9, .8, .02])), add('material', 'm5', paint('Spare finish', [.5, .5, .5])),
  add('object', 'o1', box('Red block', -.26, 'm1')), add('object', 'o2', box('Blue block', 6, 'm2')), add('object', 'o3', {name: 'Rig', kind: 'group'}), add('object', 'o4', box('Green block', 0, 'm3', {parent: 'o3'})), add('object', 'o5', box('Yellow loner', .26, 'm4')),
  add('object', 'o6', box('Bare stone', 0, null, {transform: {t: [0, .32, 0], r: [0, 0, 0], s: [.5, .5, .5]}})),
  add('light', 'l1', {name: 'Rig lamp', type: 'point', parent: 'o4', pos: [0, .5, .6], intensity: .3}), add('light', 'l2', {name: 'Free lamp', type: 'point', pos: [.5, 1, 1], intensity: .5}),
  {op: 'link', object: 'o2', artifact: 'invitation'}, {op: 'link', object: 'o4', artifact: 'budget'},
  ...[['camera', 'eye', [0, .15, 1.5]], ['camera', 'target', [0, .12, 0]], ['camera', 'fov', 35], ['look', 'bloom', 0], ['look', 'grain', 0], ['look', 'backdrop', [.3, .3, .3]]].map(([id, path, value]) => ({op: 'set', id, path, value})),
];
const NAMES = {o1: 'Red block', o2: 'Blue block', o3: 'Rig', o4: 'Green block', o5: 'Yellow loner', o6: 'Bare stone', m1: 'Red paint', m2: 'Blue paint', m3: 'Green paint', m4: 'Yellow paint', m5: 'Spare finish', l1: 'Rig lamp', l2: 'Free lamp', A: 'invitation', B: 'budget'};
const JOINED = ['o1-m1', 'o2-m2', 'o2-A', 'o3-o4', 'o4-m3', 'o4-l1', 'o4-B', 'o5-m4']; // 8, whichever way an arrow points
const GROUPS = [['o1', 'm1'], ['o2', 'm2', 'A'], ['o3', 'o4', 'm3', 'l1', 'B'], ['o5', 'm4'], ['o6'], ['m5'], ['l2']]; // 7
const KINDS = {o: 'object', m: 'material', l: 'light', A: 'artifact', B: 'artifact'}, kindOf = (k) => KINDS[k[0]];
const touching = (name, joined = JOINED) => [name, ...joined.map((p) => p.split('-').map((k) => NAMES[k])).filter((p) => p.includes(name)).map((p) => p.find((n) => n !== name))].sort(); // a node and its neighbours, from the hand-made list
const byName = (list) => list.map((g) => g.map((k) => NAMES[k]).sort().join(', ')).sort(), pairs = (list) => list.map((p) => p.split('-').map((k) => NAMES[k]).sort().join(' + ')).sort();
function flood(g) { const left = new Set(g.nodes.map((n) => n.id)), out = []; for (const s of left) { const got = [s]; left.delete(s); for (const x of got) for (const e of g.edges) for (const y of e.from === x ? [e.to] : e.to === x ? [e.from] : []) if (left.delete(y)) got.push(y); out.push(got); } return out; }
const told = (g) => { const n = new Map(g.nodes.map((x) => [x.id, x.name])); return {names: [...n.values()].sort(), pairs: g.edges.map((e) => [n.get(e.from), n.get(e.to)].sort().join(' + ')).sort(), groups: g.components.map((c) => c.map((id) => n.get(id)).sort().join(', ')).sort()}; };
const model = () => need('model.mjs', 'apply', 'emptyScene', 'save', 'load', 'history'), graph = () => need('graph.mjs', 'relations', 'degree');
const known = async () => { const {apply, emptyScene} = await model(); return apply(emptyScene('Graph test'), EDITS).scene; };

// ---------- the graph itself
test('the graph has every object, material, light and linked artifact, and the connections between them', async () => {
  const {relations, degree} = await graph(), g = relations(await known()), t = told(g);
  assert.deepEqual(t.names, Object.values(NAMES).sort()); assert.deepEqual(t.pairs, pairs(JOINED)); assert.deepEqual(t.groups, byName(GROUPS));
  assert.equal(new Set(g.nodes.map((n) => n.id)).size, 15, 'two nodes share an id');
  for (const [id, sum] of [['o4', 4], ['o2', 2], ['o1', 1], ['o6', 0], ['m5', 0], ['l2', 0]]) { const d = degree(g, id); assert.equal(d.in + d.out, sum, `connections of ${NAMES[id]}`); }
  assert.deepEqual(Object.fromEntries(g.nodes.map((n) => [n.name, n.kind])), Object.fromEntries(Object.keys(NAMES).map((k) => [NAMES[k], kindOf(k)])), 'a node has the wrong kind');
  const all = g.nodes.map((n) => degree(g, n.id)); assert.deepEqual([all.reduce((a, d) => a + d.in, 0), all.reduce((a, d) => a + d.out, 0)], [8, 8], 'every connection has one start and one end');
  assert.deepEqual(flood(g).map((c) => c.map((id) => g.nodes.find((n) => n.id === id).name).sort().join(', ')).sort(), byName(GROUPS));
});
test('one artifact on two objects, one material on two objects and an empty scene', async () => {
  const {relations} = await graph(), {apply, emptyScene} = await model();
  const s = apply(await known(), [{op: 'link', object: 'o1', artifact: 'invitation'}, {op: 'set', id: 'o6', path: 'mat', value: 'm1'}]).scene, g = relations(s), t = told(g);
  assert.equal(g.nodes.length, 15, 'a shared artifact must stay one node'); assert.equal(g.edges.length, 10); assert.equal(g.components.length, 5); assert.ok(t.pairs.includes('Red block + invitation') && t.pairs.includes('Bare stone + Red paint'));
  const none = relations(emptyScene()); assert.deepEqual([none.nodes.length, none.edges.length, none.components.length], [0, 0, 0]);
});
test('edits and separate groups are the same after save and load, and after undo', async () => {
  const {relations} = await graph(), {history, save, load} = await model(), h = history(await known());
  h.apply([{op: 'set', id: 'o1', path: 'mat', value: 'm5'}]); h.apply([{op: 'unlink', object: 'o4', artifact: 'budget'}]); h.apply([{op: 'link', object: 'o6', artifact: 'budget'}]); h.apply([{op: 'set', id: 'l1', path: 'parent', value: null}]); h.apply([{op: 'remove', id: 'o5'}]);
  const want = byName([['o1', 'm5'], ['m1'], ['o2', 'm2', 'A'], ['o3', 'o4', 'm3'], ['l1'], ['o6', 'B'], ['m4'], ['l2']]);
  const now = relations(h.scene()), again = relations(load(save(h.scene())));
  assert.deepEqual(told(now).groups, want); assert.deepEqual(told(again), told(now)); assert.deepEqual(flood(again).map((c) => [...c].sort()).sort(), again.components.map((c) => [...c].sort()).sort(), 'the groups are not those of the connections');
  for (let i = 0; i < 5; i++) h.undo(); assert.deepEqual(told(relations(h.scene())).groups, byName(GROUPS), 'undo does not bring the first groups back');
});
test('the store of the app gives back the same graph after it is closed and opened', async () => {
  const {relations} = await graph(), {save, load, apply} = await model(), s = apply(await known(), [{op: 'set', id: 'o5', path: 'name', value: 'Moved loner'}, {op: 'set', id: 'o5', path: 'mat', value: null}]).scene;
  const code = `import sys,json,os,runpy,tempfile
here,raw=sys.argv[1],sys.stdin.read()
S,L=(runpy.run_path(os.path.join(here,n)) for n in ('store.py','scene_store.py'))
with tempfile.TemporaryDirectory() as d:
    os.chdir(d); s=S['Store'](); room=s.current
    r=L['handle'](s.db,room,'create',json.dumps(dict(title='Graph',state=json.loads(raw))),None,None)[0]['scene']
    assert 'view' in r,r
    s.db.commit(); s.db.close(); s=S['Store']()
    r=L['handle'](s.db,room,'open',None,None,r['view']['id'])[0]['scene']
    assert 'view' in r,r
    print('STATE'+json.dumps(r['view']['state']))`;
  const r = spawnSync('python3', ['-B', '-c', code, ROOT], {input: save(s), encoding: 'utf8', timeout: 60000}); assert.equal(r.status, 0, 'scene_store.py did not keep the scene: ' + (r.stderr || r.error));
  const got = told(relations(load(r.stdout.split('STATE')[1])));
  assert.deepEqual(got, told(relations(s))); assert.equal(got.groups.length, 8); assert.ok(got.groups.includes('Moved loner'));
});

// ---------- the page and the browser
const PAGE = `<!doctype html><html lang="en"><meta charset="utf-8"><title>25</title><link rel="stylesheet" href="/scene/scene.css"><style>html,body{margin:0;height:100%}body{--bg:#fbf8f1;--side:#f0eadd;--card:#fff;--text:#1e2126;--muted:#5b5f67;--line:#1e212617;--accent:#ffc53d;--on-accent:#1b1d21;--focus:#00798f;--ok:#1d6b45;--wait:#7a5200;--problem:#a92b26;--accent-edge:#8a5f00}#root{height:100vh}</style><div id="root"></div>
<script type="module">const T=window.T={errors:[],saves:0};addEventListener('error',e=>T.errors.push(String(e.message)));addEventListener('unhandledrejection',e=>T.errors.push(String(e.reason&&e.reason.stack||e.reason)));
try{const [{openScene},{load,save}]=await Promise.all([import('/scene/ui.mjs'),import('/scene/model.mjs')]);const kept=sessionStorage.getItem('scene');
T.ui=openScene(document.getElementById('root'),{scene:load(kept||await(await fetch('/start/'+location.search.slice(1))).text()),save:async s=>{sessionStorage.setItem('scene',save(s));T.saves++;return{revision:T.saves}},artifactTexture:async()=>null,close(){}});T.now=()=>JSON.parse(save(T.ui.getScene()));}catch(e){T.errors.push('The workspace did not open: '+(e.stack||e))}T.ready=1</script></html>`;
const starts = {}; let profile, server, child, socket, base, next = 0; const waiting = new Map();
const send = (method, params = {}, sessionId) => new Promise((yes, no) => { const id = ++next; waiting.set(id, [yes, no]); socket.send(JSON.stringify({id, method, params, sessionId})); });
let broken = null;
before(async () => { try {
  const {save, apply} = await model(), s = await known(); starts.known = save(s); starts.evil = save(apply(s, [{op: 'set', id: 'o6', path: 'name', value: EVIL}]).scene);
  starts.many = save(apply(s, Array.from({length: 450}, (_, i) => add('object', 'o' + (i + 100), {name: 'Empty ' + (i + 1), kind: 'group'}))).scene);
  server = createServer(async (q, a) => { const path = normalize(new URL(q.url, 'http://x').pathname); const out = (code, type, body) => { a.writeHead(code, {'content-type': type, 'cache-control': 'no-store'}); a.end(body); };
    if (path === '/') return out(200, 'text/html', PAGE); if (path.startsWith('/start/') && starts[path.slice(7)]) return out(200, 'application/json', starts[path.slice(7)]); if (!/^\/scene\/[\w.-]+$/.test(path)) return out(404, 'text/plain', '');
    try { out(200, {'.mjs': 'text/javascript', '.css': 'text/css'}[extname(path)] || 'application/octet-stream', await readFile(join(ROOT, path))); } catch { out(404, 'text/plain', ''); } });
  await new Promise((r) => server.listen(0, '127.0.0.1', r)); base = `http://127.0.0.1:${server.address().port}/`;
  profile = await mkdtemp(join(tmpdir(), 'denbox-accept25-'));
  child = spawn(process.env.CHROME || '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', ['--headless=new', '--use-mock-keychain', '--password-store=basic', '--remote-debugging-port=0', '--user-data-dir=' + profile, '--no-first-run', '--no-default-browser-check', '--disable-extensions', '--disable-background-networking', '--disable-component-update', '--mute-audio', '--window-size=1280,800', 'about:blank'], {stdio: ['ignore', 'ignore', 'pipe']});
  const at = await new Promise((yes, no) => { let t = ''; const late = setTimeout(() => no(new Error('Chrome did not answer: ' + t.slice(-300))), 40000); child.stderr.on('data', (d) => { t += d; const m = t.match(/ws:\/\/\S+/); if (m) { clearTimeout(late); yes(m[0]); } }); child.on('error', no); child.on('exit', () => no(new Error('Chrome ended: ' + t.slice(-300)))); });
  socket = new WebSocket(at); await new Promise((yes, no) => { socket.onopen = yes; socket.onerror = no; });
  socket.onmessage = (e) => { const m = JSON.parse(e.data), w = m.id && waiting.get(m.id); if (w) { waiting.delete(m.id); m.error ? w[1](new Error(m.error.message)) : w[0](m.result); } };
} catch (e) { broken = e; } });
// The folder of the browser goes when the browser has gone
after(async () => { try { socket?.close(); } catch { /* gone */ } if (child && child.exitCode === null && child.signalCode === null) { const gone = new Promise((r) => child.once('exit', r)); child.kill('SIGTERM'); await Promise.race([gone, wait(4000)]); if (child.exitCode === null && child.signalCode === null) child.kill('SIGKILL'); } server?.closeAllConnections?.(); server?.close(); if (profile?.includes('denbox-accept25-')) await rm(profile, { recursive: true, force: true, maxRetries: 5, retryDelay: 200 }).catch(() => {}); });

function pixels(png) { // 8 bit RGB or RGBA, not interlaced: what Chrome writes
  const b = Buffer.from(png, 'base64'), w = b.readUInt32BE(16), h = b.readUInt32BE(20), n = b[25] === 6 ? 4 : 3, parts = []; for (let i = 8; i < b.length;) { const l = b.readUInt32BE(i); if (b.toString('latin1', i + 4, i + 8) === 'IDAT') parts.push(b.subarray(i + 8, i + 8 + l)); i += l + 12; }
  const raw = inflateSync(Buffer.concat(parts)), row = w * n, out = Buffer.alloc(row * h);
  for (let y = 0; y < h; y++) { const f = raw[y * (row + 1)]; for (let x = 0; x < row; x++) { const A = x >= n ? out[y * row + x - n] : 0, B = y ? out[(y - 1) * row + x] : 0, C = y && x >= n ? out[(y - 1) * row + x - n] : 0, p = A + B - C, a = Math.abs(p - A), q = Math.abs(p - B), c = Math.abs(p - C); out[y * row + x] = raw[y * (row + 1) + 1 + x] + (f === 1 ? A : f === 2 ? B : f === 3 ? (A + B) >> 1 : f === 4 ? (a <= q && a <= c ? A : q <= c ? B : C) : 0); } }
  return {w, h, at: (x, y) => [out[y * row + x * n], out[y * row + x * n + 1], out[y * row + x * n + 2]]};
}
const IS = {red: ([r, g, b]) => r > 110 && r > 2 * g && r > 2 * b, blue: ([r, g, b]) => b > 110 && b > 1.6 * r && b > 1.6 * g, green: ([r, g, b]) => g > 90 && g > 1.6 * r && g > 1.6 * b, yellow: ([r, g, b]) => r > 120 && g > 100 && b < .5 * g};
function find(p, colour) { let n = 0, x0 = 1e9, y0 = 1e9, x1 = -1, y1 = -1; for (let y = 0; y < p.h; y++) for (let x = 0; x < p.w; x++) if (IS[colour](p.at(x, y))) { n++; x0 = Math.min(x0, x); x1 = Math.max(x1, x); y0 = Math.min(y0, y); y1 = Math.max(y1, y); } return {n, x0, y0, x1, y1}; }

function changed(a, b, r, edge = 0) { let n = 0; for (let y = Math.max(0, r.y0 - edge); y <= Math.min(a.h - 1, r.y1 + edge); y++) for (let x = Math.max(0, r.x0 - edge); x <= Math.min(a.w - 1, r.x1 + edge); x++) { const u = a.at(x, y), v = b.at(x, y); if (Math.max(...u.map((k, i) => Math.abs(k - v[i]))) > 24) n++; } return n; }

async function open(t, start = 'known') {
  if (broken) assert.fail('The page cannot be tried: ' + broken.message);
  const {targetId} = await send('Target.createTarget', {url: 'about:blank'}), {sessionId} = await send('Target.attachToTarget', {targetId, flatten: true}), cmd = (m, x) => send(m, x, sessionId); t.after(() => send('Target.closeTarget', {targetId}).catch(() => {}));
  await cmd('Page.enable'); await cmd('Emulation.setDeviceMetricsOverride', {width: 1280, height: 800, deviceScaleFactor: 1, mobile: false});
  const p = {
    js: async (code) => { const r = await cmd('Runtime.evaluate', {expression: code, awaitPromise: true, returnByValue: true}); if (r.exceptionDetails) throw new Error(r.exceptionDetails.exception?.description || r.exceptionDetails.text); return r.result.value; },
    until: async (code, what) => { for (const end = Date.now() + 40000; ;) { const v = await p.js(code).catch(() => null); if (v) return v; if (Date.now() > end) assert.fail(`waited in vain for ${what}; errors: ${JSON.stringify(await p.js('window.T?.errors'))}`); await wait(60); } },
    load: async () => { await cmd('Page.navigate', {url: base + '?' + start}); await p.until('window.T?.ready', 'the page'); await p.fine(); await p.until(`document.querySelector('#root canvas')?.getBoundingClientRect().width>100`, 'the picture'); await p.still(); },
    fine: async () => assert.deepEqual(await p.js('T.errors'), []),
    type: async (text) => { await cmd('Input.insertText', {text}); await wait(80); },
    press: async (x, y) => { for (const type of ['mouseMoved', 'mousePressed', 'mouseReleased']) await cmd('Input.dispatchMouseEvent', {type, x, y, button: type === 'mouseMoved' ? 'none' : 'left', clickCount: type === 'mouseMoved' ? 0 : 1}); await wait(80); },
    key: async (key, code, text) => { await cmd('Input.dispatchKeyEvent', {type: text ? 'keyDown' : 'rawKeyDown', key, code: key, windowsVirtualKeyCode: code, text}); await cmd('Input.dispatchKeyEvent', {type: 'keyUp', key, code: key, windowsVirtualKeyCode: code}); await wait(80); },
    // Clicks the control whose own words are (or begin with) name. where: a selector around it
    click: async (name, where = '#root') => {
      const r = await p.js(`(()=>{const n=${JSON.stringify(name)},own=e=>(e.getAttribute('aria-label')||e.innerText||'').trim(),all=[...document.querySelectorAll(${JSON.stringify(where)}+' :is(button,[role=button],[role=tab],[role=menuitem],input[type=checkbox])')].filter(e=>e.getClientRects().length),e=all.find(e=>own(e)===n)||all.find(e=>own(e).startsWith(n))||all.find(e=>(e.labels?.[0]?.innerText||'').trim()===n);if(!e)return null;e.scrollIntoView({block:'center'});const b=e.getBoundingClientRect(),x=b.x+b.width/2,y=b.y+b.height/2,h=document.elementFromPoint(x,y);return{x,y,free:!!h&&(e.contains(h)||h.contains(e))}})()`);
      assert.ok(r, `there is no control called "${name}" in ${where}`); assert.ok(r.free, `"${name}" is covered`); await p.press(r.x, r.y);
    },
    // The 3D picture as pixels, once two in a row are the same
    look: async () => { const r = await p.js(`(()=>{const b=[...document.querySelectorAll('#root canvas')].map(c=>c.getBoundingClientRect()).sort((a,b)=>b.width*b.height-a.width*a.height)[0];return{x:Math.ceil(b.x),y:Math.ceil(b.y),width:Math.floor(b.width),height:Math.floor(b.height)}})()`); return (await cmd('Page.captureScreenshot', {format: 'png', clip: {...r, scale: 1}})).data; },
    still: async () => { let old = '', same = 0; for (let i = 0; i < 40; i++) { const x = await p.look(); same = x === old ? same + 1 : 0; if (same >= 2) return pixels(x); old = x; await wait(150); } return pixels(old); },
    graph: async () => { if (!await p.js(`[...document.querySelectorAll('#root button')].some(b=>b.getClientRects().length&&b.innerText.trim().startsWith('Relationships'))`)) await p.click('Tools'); await p.click('Relationships'); await wait(150); assert.ok((await p.rows()).length, 'the relationship view shows no nodes'); },
    rows: () => p.js(`[...document.querySelectorAll('#root table tbody tr')].filter(e=>e.getClientRects().length).map(e=>e.querySelector('button,td').innerText.trim())`),
    // Name -> the numbers of its row added up
    sums: () => p.js(`Object.fromEntries([...document.querySelectorAll('#root table tbody tr')].filter(e=>e.getClientRects().length).map(e=>[e.querySelector('button,td').innerText.trim(),[...e.querySelectorAll('td')].slice(1).reduce((n,c)=>n+Number(c.innerText),0)]))`),
    parts: () => p.js(`(()=>{const s=T.now();return JSON.stringify([s.objects,s.materials,s.lights,s.links])})()`),
    words: () => p.js(`(()=>{const t=[...document.querySelectorAll('#root table')].find(e=>e.getClientRects().length);return t?t.closest('aside,section,[class*=panel]')?.parentElement.innerText+' '+t.parentElement.innerText:''})()`),
    node: (name) => p.click(name, '#root table'),
    // Selects a node out of the full list, then takes the tick off again so that only what belongs to it is listed
    only: async (name) => { await p.everything(); await p.node(name); if (await p.js(`[...document.querySelectorAll('#root input[type=checkbox]')].some(e=>e.getClientRects().length&&e.checked&&e.labels?.[0]?.innerText.trim()==='Show everything')`)) await p.click('Show everything'); return (await p.rows()).sort(); },
    everything: async () => { if (await p.js(`[...document.querySelectorAll('#root input[type=checkbox]')].some(e=>e.getClientRects().length&&!e.checked&&e.labels?.[0]?.innerText.trim()==='Show everything')`)) await p.click('Show everything'); },
  };
  await p.load(); return p;
}
const counts = (words) => { const n = (what) => +(words.match(new RegExp('(\\d+)[^\\d]{0,20}(' + what + ')')) || [])[1]; return [n('thing|node'), n('connection|edge|link'), n('separate|component|group')]; };

test('the view in the workspace lists every node, its connections and the separate groups', async (t) => {
  const p = await open(t); await p.graph(); assert.deepEqual((await p.rows()).sort(), Object.values(NAMES).sort()); assert.deepEqual(counts(await p.words()), [15, 8, 7]);
  assert.deepEqual(await p.sums(), Object.fromEntries(Object.values(NAMES).map((n) => [n, touching(n).length - 1])), 'In and Out of a row do not add up to its connections');
  for (const name of Object.values(NAMES)) assert.deepEqual(await p.only(name), touching(name), `"${name}" must show exactly what belongs to it`); await p.everything(); assert.equal((await p.rows()).length, 15); await p.fine();
});

test('the blue block is really out of the picture at first, the others are in it', async (t) => {
  const p = await open(t), s = await p.still(); for (const c of ['red', 'green', 'yellow']) assert.ok(find(s, c).n > 400, `${c}: ${find(s, c).n} pixels`); assert.ok(find(s, 'blue').n < 30, `blue: ${find(s, 'blue').n} pixels`);
});
// The block is a solid patch of its colour (not a few stray dots or a line of text), whole, and seen by itself: the other blocks are 6 m away.
function located(s, colour, name) {
  const b = find(s, colour), wide = b.x1 - b.x0 + 1, high = b.y1 - b.y0 + 1; assert.ok(b.n > 400, `the ${colour} block is not in the picture after selecting "${name}": ${b.n} ${colour} pixels, expected more than 400`);
  assert.ok(b.n > .4 * wide * high, `the ${colour} pixels are not one block: ${JSON.stringify(b)}`); assert.ok(b.x0 > 0 && b.y0 > 0 && b.x1 < s.w - 1 && b.y1 < s.h - 1, `the block is cut off by the edge of the picture: ${JSON.stringify(b)} in ${s.w} x ${s.h}`);
  for (const c of ['red', 'green', 'yellow', 'blue']) if (c !== colour) assert.ok(find(s, c).n < b.n / 5, `the picture shows the ${c} block as much as the ${colour} one`);
}
// Two blocks are far away, on opposite sides, so a view that always goes to the same place, or always shows the same thing, is found out.
for (const [what, name, colour, start] of [['object', 'Blue block', 'blue'], ['material', 'Blue paint', 'blue'], ['artifact', 'invitation', 'blue'], ['light', 'Rig lamp', 'blue', 'lit'], ['object', 'Yellow loner', 'yellow', 'apart'], ['material', 'Yellow paint', 'yellow', 'apart'], ['artifact', 'notes', 'yellow', 'apart']]) test(`selecting the ${what} node "${name}" brings the far ${colour} block into the picture`, async (t) => {
  const {apply, save, load} = await model(); // in "lit" the lamp is fixed to the blue block, in "apart" the yellow block is 6 m to the left and shows a page
  starts.lit ??= save(apply(load(starts.known), [{op: 'set', id: 'l1', path: 'parent', value: 'o2'}]).scene); starts.apart ??= save(apply(load(starts.known), [{op: 'set', id: 'o5', path: 'transform.t', value: [-6, .1, 0]}, {op: 'link', object: 'o5', artifact: 'notes'}]).scene);
  const p = await open(t, start), old = await p.parts(); assert.ok(find(await p.still(), colour).n < 30, 'the block is in the picture before anything is selected'); await p.graph(); await p.node(name); const s = await p.still(); await p.fine();
  assert.equal(await p.parts(), old, 'selecting must move the view, not the scene'); located(s, colour, name);
});
// A finish or a page on two blocks: at least one of its blocks is marked, never the block it has nothing to do with, and both are listed
for (const [what, name, edits] of [['material', 'Red paint', [{op: 'set', id: 'o5', path: 'mat', value: 'm1'}]], ['artifact', 'notes', [{op: 'link', object: 'o1', artifact: 'notes'}, {op: 'link', object: 'o5', artifact: 'notes'}]]]) test(`selecting the ${what} node "${name}" that two blocks share marks them, not the third`, async (t) => {
  const {apply, save, load} = await model(); starts['two' + what] = save(apply(load(starts.known), edits).scene); const p = await open(t, 'two' + what); await p.graph(); const a = await p.still(), g = find(a, 'green'), wide = g.x1 - g.x0, mid = {left: {...g, x0: 0, x1: g.x0 - 12}, right: {...g, x0: g.x1 + 12, x1: a.w - 1}, middle: {...g, x0: g.x0 + 3, x1: g.x1 - 3}}; assert.ok(g.n > 400 && wide > 20, 'green block not found');
  await p.node(name); const b = await p.still(), hit = Object.fromEntries(Object.entries(mid).map(([k, r]) => [k, changed(a, b, r)])); t.diagnostic(`${what}: changed pixels ${JSON.stringify(hit)}`);
  assert.deepEqual((await p.rows()).sort(), [name, 'Red block', 'Yellow loner'].sort()); assert.ok(hit.left > 60 || hit.right > 60, `neither block is marked: ${JSON.stringify(hit)}`); assert.ok(hit.middle < Math.max(hit.left, hit.right) / 5, `the green block is marked too: ${JSON.stringify(hit)}`);
});
for (const [name, colour] of [['Green block', 'green'], ['Green paint', 'green'], ['Rig', 'green'], ['Rig lamp', 'green'], ['budget', 'green'], ['Yellow loner', 'yellow'], ['Red paint', 'red']]) test(`selecting the node "${name}" marks the ${colour} block and no other`, async (t) => {
  const p = await open(t); await p.graph(); const a = await p.still(), where = Object.fromEntries(['red', 'green', 'yellow'].map((c) => [c, find(a, c)])); await p.node(name); const b = await p.still(), hit = {red: 0, green: 0, yellow: 0};
  assert.deepEqual([b.w, b.h], [a.w, a.h]); for (const [c, r] of Object.entries(where)) { assert.ok(r.n > 400, c + ' block not found'); hit[c] = changed(a, b, r, 5); }
  assert.ok(hit[colour] > 60, `nothing marks the ${colour} block: ${JSON.stringify(hit)} changed pixels around the blocks`); for (const c of Object.keys(hit)) if (c !== colour) assert.ok(hit[c] < hit[colour] / 5, `the ${c} block is marked too: ${JSON.stringify(hit)}`);
});
test('a node can be selected with the keyboard, and a node without an object does no harm', async (t) => {
  const p = await open(t); await p.graph(); await p.js(`[...document.querySelectorAll('#root table button')].find(b=>b.innerText.trim()==='Blue block').focus()`); await p.key('Enter', 13, '\r'); located(await p.still(), 'blue', 'Blue block');
  await p.everything(); await p.node('Spare finish'); await p.click('Show everything'); await p.fine(); assert.deepEqual(await p.rows(), ['Spare finish'], 'the unused finish belongs to nothing');
});

test('edits made in the workspace, and separate groups, are in the view after saving and reloading', async (t) => {
  const p = await open(t); await p.graph(); await p.node('Bare stone');
  await p.js(`(()=>{const b=[...document.querySelectorAll('#root [role=tab],#root button')].find(e=>e.getClientRects().length&&/^(Properties|Settings|Inspector|Details)$/.test((e.getAttribute('aria-label')||e.innerText).trim()));b?.click()})()`); await wait(150);
  const f = await p.js(`(()=>{const e=[...document.querySelectorAll('#root input')].find(e=>e.getClientRects().length&&e.value==='Bare stone');if(!e)return null;e.scrollIntoView({block:'center'});e.focus();e.select();const b=e.getBoundingClientRect();return{x:b.x,y:b.y}})()`); assert.ok(f, 'there is no field for the name of the selected block');
  await p.type('Renamed stone'); await p.key('Enter', 13, '\r');
  assert.equal(await p.js(`T.now().objects.o6.name`), 'Renamed stone'); await p.graph(); await p.everything(); await p.node('Yellow loner'); await p.js(`document.querySelector('#root canvas').focus?.()`); await p.js(`document.querySelector('#root canvas').closest('[tabindex]')?.focus()`); await p.key('Delete', 46);
  assert.equal(await p.js(`'o5' in T.now().objects`), false, 'Delete does not remove the selected block'); await p.click('Save'); await p.until('T.saves>0', 'the save');
  await p.load(); assert.equal(await p.js(`sessionStorage.getItem('scene')!==null`), true); await p.graph(); await p.everything();
  // without the loner its paint is alone: 14 nodes, 7 connections, still 7 groups
  assert.deepEqual((await p.rows()).sort(), Object.values(NAMES).filter((n) => n !== 'Yellow loner').map((n) => n === 'Bare stone' ? 'Renamed stone' : n).sort()); assert.deepEqual(counts(await p.words()), [14, 7, 7]);
  const left = JOINED.filter((j) => j !== 'o5-m4'); for (const [name, want] of [['Yellow paint', ['Yellow paint']], ['Renamed stone', ['Renamed stone']], ['Spare finish', ['Spare finish']], ['Free lamp', ['Free lamp']], ['Green block', touching('Green block', left)], ['Blue block', touching('Blue block', left)], ['Red block', touching('Red block', left)]]) assert.deepEqual(await p.only(name), want, `what belongs to "${name}" after the reload`); await p.fine();
});
test('a name that looks like code is shown as text', async (t) => {
  const p = await open(t, 'evil'); await p.graph(); assert.ok((await p.rows()).includes(EVIL)); await p.node(EVIL); await wait(200); assert.equal(await p.js(`window.pwned===undefined&&!document.querySelector('#root img[src=x]')`), true); await p.fine();
});
test('in a scene with 465 nodes every one is listed, or the view says that some are left out', async (t) => {
  const p = await open(t, 'many'); await p.graph(); const n = new Set(await p.rows()).size, words = await p.words(); await p.fine(); assert.deepEqual(counts(words), [465, 8, 457]); // 450 more, each alone
  assert.ok(n === 465 || /not (shown|listed)|left out|more (things|nodes)|first \d+/i.test(words), `${n} of 465 nodes are listed and the view does not say so`);
});

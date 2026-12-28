// The sky behind the scene: it turns with the view, stays far away when the camera moves, and never covers a thing.
// Run: node --test tests/scene/accept/22.test.mjs
// Expected colours come from arithmetic of this file, never from what the engine gives: the surroundings hold the direction itself as a colour
// (linear light = .5 + .4 * direction), so every dot of the sky has one right value, the direction of the ray through its middle.
// Cube sides: +x -x +y -y +z -z, laid out as the OpenGL and WebGL standard says. A missing module or a missing Chrome is a failure, never a skip.
import test, { before, after } from 'node:test'; import assert from 'node:assert/strict';
import { spawn } from 'node:child_process'; import { createServer } from 'node:http'; import { inflateSync } from 'node:zlib';
import { access, mkdtemp, readFile, rm } from 'node:fs/promises'; import { tmpdir } from 'node:os'; import { extname, join, resolve } from 'node:path';

const ROOT = resolve(import.meta.dirname, '../../..'), rest = (ms) => new Promise((f) => setTimeout(f, ms));
const need = async (n) => { try { return await import(join(ROOT, 'scene', n + '.mjs')); } catch (e) { assert.fail(`scene/${n}.mjs is missing or broken, so nothing here can be tested: ${e.message}`); } };

const PAGE = '<!doctype html><html lang=en><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><title>Acceptance 22</title><link rel=stylesheet href=/scene/scene.css><link rel=stylesheet href=/page.css><div id=root></div><script type=module src=/page.mjs></script></html>';
const CSS = 'html,body{margin:0;height:100%}body{--bg:#fbf8f1;--side:#f0eadd;--card:#fff;--text:#1e2126;--muted:#5b5f67;--line:#1e212617;--accent:#ffc53d;--on-accent:#1b1d21;--focus:#00798f;--ok:#1d6b45;--wait:#7a5200;--problem:#a92b26;--accent-edge:#8a5f00;color-scheme:light}#root{height:100vh}';
const SCRIPT = `
const t = window.t = { errors: [] };
addEventListener('error', (e) => t.errors.push(String(e.message)));
addEventListener('unhandledrejection', (e) => t.errors.push(String(e.reason && e.reason.stack || e.reason)));
const need = async (n) => { try { return await import('/scene/' + n + '.mjs'); } catch (e) { throw new Error('scene/' + n + '.mjs cannot be used: ' + e.message); } };
const engine = async () => {
  const { createRenderer } = await need('gl'), mesh = await need('mesh'); t.mesh = mesh;
  const enc = t.enc = (v) => { v = Math.min(1, Math.max(0, v)); return 255 * (v <= .0031308 ? 12.92 * v : 1.055 * v ** (1 / 2.4) - .055); }, lin = t.lin = (c) => { c /= 255; return c <= .04045 ? c / 12.92 : ((c + .055) / 1.055) ** 2.4; };
  const sub = (a, b) => a.map((v, i) => v - b[i]), cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]], unit = (a) => { const l = Math.hypot(...a); return a.map((v) => v / l); };
  // The cube map standard: s to the right, t downwards, both -1..1
  const ray = (f, s, q) => [[1, -q, -s], [-1, -q, s], [s, 1, q], [s, -1, -q], [s, -q, 1], [-s, -q, -1]][f];
  t.cubeOf = (f, n = 64) => ({ size: n, name: 'own', faces: Array.from({ length: 6 }, (_, k) => { const a = new Float32Array(n * n * 3); for (let y = 0; y < n; y++) for (let x = 0; x < n; x++) a.set(f(unit(ray(k, (x + .5) / n * 2 - 1, (y + .5) / n * 2 - 1)), k), (y * n + x) * 3); return a; }) });
  const code = (d) => d.map((v) => .5 + .4 * v); t.way = t.cubeOf(code); t.loud = t.cubeOf(() => [1, 0, 1], 8);
  t.dirs = (cam, w, h) => { const f = unit(sub(cam.target, cam.eye)), r = unit(cross(f, cam.up || [0, 1, 0])), u = cross(r, f), k = Math.tan(cam.fov / 2); return (x, y) => { const a = ((x + .5) / w * 2 - 1) * k * w / h, b = (1 - (y + .5) / h * 2) * k; return unit([0, 1, 2].map((i) => f[i] + a * r[i] + b * u[i])); }; };
  t.want = (cam, w, h, gain = 1) => { const at = t.dirs(cam, w, h); return (x, y) => code(at(x, y)).map((v) => enc(v * gain)); };
  t.open = (w = 240, h = 160, dpr = 1) => { const c = document.createElement('canvas'); document.body.append(c); c.style.cssText = 'position:fixed;left:0;top:0;width:' + w + 'px;height:' + h + 'px'; const r = createRenderer(c); if (!r) throw new Error('This Chrome gives no WebGL2, so the sky cannot be looked at.'); r.resize(w, h, dpr); return t.x = { c, r }; };
  t.o = { mode: 'solid', aa: 'off', skybox: true, background: [0, 0, 0, 1], tone: false, dither: false, shadows: false, effects: false, exposure: 1 };
  // The canvas itself through the browser, straight after drawing
  t.read = () => { const { c } = t.x, k = document.createElement('canvas'); k.width = c.width; k.height = c.height; const g = k.getContext('2d', { willReadFrequently: true }); g.drawImage(c, 0, 0); return { w: c.width, h: c.height, d: g.getImageData(0, 0, c.width, c.height).data }; };
  t.grab = (cam, o = {}) => { if (t.x.r.render(cam, { ...t.o, ...o }) === false) throw new Error('nothing was drawn'); return t.read(); };
  t.at = (p, x, y) => [...p.d.subarray((y * p.w + x) * 4, (y * p.w + x) * 4 + 4)];
  /** How far the dots of a picture are from the right sky; only(x, y) limits the dots, box a part of the picture. */
  t.off = (p, cam, { only, box, gain = 1 } = {}) => { const [bx, by, w, h] = box || [0, 0, p.w, p.h], want = t.want(cam, w, h, gain); let most = 0, n = 0, where = null, clear = 0; for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) { if (only && !only(x, y)) continue; n++; const a = t.at(p, bx + x, by + y), b = want(x, y); if (a[3] !== 255) clear++; for (let k = 0; k < 3; k++) { const e = Math.abs(a[k] - b[k]); if (e > most) { most = e; where = { x, y, seen: a.slice(0, 3), want: b.map(Math.round) }; } } } return { most, n, where, clear }; };
  /** Half covered dots: over black and over white they tell how much of what is behind comes through, so the sky must come through by just as much. */
  t.edge = (cam, more, sky) => { const d = t.grab(cam, { ...more, skybox: false, background: [0, 0, 0, 1] }), l = t.grab(cam, { ...more, skybox: false, background: [1, 1, 1, 1] }), want = t.want(cam, d.w, d.h); let n = 0, most = 0, where = null; for (let y = 0; y < d.h; y++) for (let x = 0; x < d.w; x++) { const a = t.at(d, x, y), b = t.at(l, x, y), c = t.at(sky, x, y), k = want(x, y); for (let q = 0; q < 3; q++) { const by = t.lin(b[q]) - t.lin(a[q]); if (by < .02 || by > .98 || b[q] === 255 || a[q] < 8) continue; n++; const v = t.enc(t.lin(a[q]) + by * t.lin(k[q])), e = Math.abs(v - c[q]); if (e > most) { most = e; where = { x, y, channel: q, seen: c[q], want: v, by }; } } } return { n, most, where }; };
  t.differ = (a, b, only) => { let n = 0, most = 0; for (let i = 0; i < a.d.length; i += 4) { if (only && !only(i / 4 % a.w, Math.floor(i / 4 / a.w))) continue; const e = Math.max(...[0, 1, 2, 3].map((k) => Math.abs(a.d[i + k] - b.d[i + k]))); if (e) n++; if (e > most) most = e; } return { n, most }; };
  t.m = (x = 0, y = 0, z = 0, s = 1) => [s,0,0,0, 0,s,0,0, 0,0,s,0, x,y,z,1];
  t.env = (more = {}) => ({ cube: t.way, intensity: 1, lights: [{ type: 'sun', direction: [.3, -.6, -1], intensity: 2, shadow: false }], ...more });
  t.mats = { red: { color: [.9, .05, .02], rough: 1, emit: .3 }, thin: { color: [.2, .9, .3], rough: 1, alpha: .5, ior: 1, double: true }, both: { color: [.2, .5, .2], rough: 1, double: true } };
  t.scene = (items, env = {}, mats = t.mats) => t.x.r.setScene(items, mats, {}, t.env(env)); t.empty = (env) => t.scene([], env);
  t.look = (d, up = [0, 1, 0], fov = 1, eye = [0, 0, 0]) => ({ eye, target: eye.map((v, i) => v + d[i]), up, fov });
};
const workspace = async () => {
  const ui = await need('ui'), model = await need('model'); t.model = model;
  const make = () => { let s = model.lamp(); for (const [path, value] of [['bloom', 0], ['grain', 0], ['focus', null], ['environment', 'window'], ['cone', 0], ['dust', 0], ['caustics', 0], ['sky', false]]) s = model.apply(s, [{ op: 'set', id: 'look', path, value }]).scene; return s; };
  t.saved = []; const start = (scene) => { t.ui = ui.openScene(document.getElementById('root'), { scene, save: async (s) => { t.saved.push(model.save(s)); return { revision: t.saved.length }; } }); }; start(make());
  t.again = () => { const text = model.save(t.ui.getScene()); t.ui.close(); document.getElementById('root').replaceChildren(); start(model.load(text)); };
  const looks = await need('looks'), own = {}, ray = (cam, wide) => { const unit = (a) => { const l = Math.hypot(...a); return a.map((v) => v / l); }, cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]], f = unit(cam.target.map((v, i) => v - cam.eye[i])), r = unit(cross(f, cam.up)), u = cross(r, f), k = Math.tan(cam.fov * Math.PI / 360), b = document.querySelector('.sc-canvas').getBoundingClientRect(); return ([x, y]) => { const p = ((x + .5 - b.x) / b.width * 2 - 1) * k * b.width / b.height, q = (1 - (y + .5 - b.y) / b.height * 2) * k; return unit(f.map((v, i) => v + p * r[i] + q * u[i])); }; };
  t.camera = () => JSON.parse(JSON.stringify(t.ui.view.camera()));
  /** How bright the chosen surroundings are in the directions of these places, by the cube map standard; null where a sharp edge is near. */
  t.light = (places) => { const name = t.ui.getScene().look.environment, e = own[name] ||= looks.environment(name, 128), n = e.size, at = ray(t.camera()); return places.map((q) => { const d = at(q), a = d.map(Math.abs), k = a.indexOf(Math.max(...a)), f = k * 2 + (d[k] > 0 ? 0 : 1), v = d.map((c) => c / a[k]), [s, w] = k === 0 ? [f ? v[2] : -v[2], -v[1]] : k === 1 ? [v[0], f === 2 ? v[2] : -v[2]] : [f === 4 ? v[0] : -v[0], -v[1]], X = Math.floor((s + 1) / 2 * n), Y = Math.floor((w + 1) / 2 * n); let lo = Infinity, hi = 0, sum = 0; for (let j = -1; j < 2; j++) for (let i = -1; i < 2; i++) { const o = (Math.min(n - 1, Math.max(0, Y + j)) * n + Math.min(n - 1, Math.max(0, X + i))) * 3, l = e.faces[f][o] * .2126 + e.faces[f][o + 1] * .7152 + e.faces[f][o + 2] * .0722; lo = Math.min(lo, l); hi = Math.max(hi, l); sum += l; } return hi > lo * 1.15 ? null : sum / 9; }); };
  // Places of the picture, in CSS pixels, where nothing stands before the surroundings and no button or name lies on top
  t.free = () => { const c = document.querySelector('.sc-canvas'), b = c.getBoundingClientRect(), out = []; for (let y = 12; y < b.height - 12; y += 16) for (let x = 12; x < b.width - 12; x += 16) { if ([[0, 0], [9, 0], [-9, 0], [0, 9], [0, -9]].some(([i, j]) => t.ui.view.pick && t.ui.view.pick(x + i, y + j))) continue; const e = document.elementFromPoint(b.x + x, b.y + y); if (e && (e === c || c.parentElement.contains(e) && e.closest('svg'))) out.push([Math.round(b.x + x), Math.round(b.y + y)]); } return out; };
};
try { await (location.search.includes('ui') ? workspace() : engine()); } catch (e) { t.fatal = e.message || String(e); }
t.ready = true;`;

// ---- A browser of our own; only its own process is ended
let server, base, b;
async function browser() {
  const home = await mkdtemp(join(tmpdir(), 'denbox-a22-'));
  const child = spawn(process.env.CHROME || '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', ['--headless=new', '--use-mock-keychain', '--password-store=basic', '--user-data-dir=' + home, '--remote-debugging-port=0', '--no-first-run', '--no-default-browser-check', '--disable-extensions', '--disable-background-networking', '--disable-component-update', '--disable-sync', '--mute-audio', '--window-size=1280,800', 'about:blank'], { stdio: ['ignore', 'ignore', 'pipe'] });
  const gone = new Promise((f) => { child.once('exit', f); child.once('error', f); }), over = () => child.exitCode !== null || child.signalCode !== null || !child.pid;
  const end = async () => { if (!over()) { child.kill('SIGTERM'); await Promise.race([gone, rest(4000)]); if (!over()) { child.kill('SIGKILL'); await gone; } } await rm(home, { recursive: true, force: true, maxRetries: 5, retryDelay: 200 }); };
  try {
    const at = await new Promise((yes, no) => { let s = ''; const late = setTimeout(() => no(new Error('Chrome did not answer: ' + s.slice(-400))), 30000); child.stderr.on('data', (d) => { s += d; const m = /ws:\/\/\S+/.exec(s); if (m) { clearTimeout(late); yes(m[0]); } }); child.once('error', (e) => { clearTimeout(late); no(new Error('Chrome cannot be started: ' + e.message)); }); child.once('exit', () => { clearTimeout(late); no(new Error('Chrome ended: ' + s.slice(-400))); }); });
    const sock = new WebSocket(at); await new Promise((f, g) => { sock.onopen = f; sock.onerror = () => g(new Error('no connection to Chrome')); }); let next = 0; const due = new Map();
    sock.onmessage = (e) => { const m = JSON.parse(e.data), d = due.get(m.id); if (!d) return; due.delete(m.id); clearTimeout(d[2]); m.error ? d[1](new Error(m.error.message)) : d[0](m.result); };
    const send = (method, params = {}, sessionId) => new Promise((yes, no) => { const id = ++next; due.set(id, [yes, no, setTimeout(() => { due.delete(id); no(new Error(method + ' had no answer in 90 s')); }, 90000)]); sock.send(JSON.stringify({ id, method, params, sessionId })); });
    const page = async (query = '', { w = 1280, h = 800, first = '' } = {}) => {
      const { targetId } = await send('Target.createTarget', { url: 'about:blank' }), { sessionId } = await send('Target.attachToTarget', { targetId, flatten: true }), cmd = (m, p) => send(m, p, sessionId);
      await cmd('Page.enable'); await cmd('Runtime.enable'); await cmd('Emulation.setDeviceMetricsOverride', { width: w, height: h, deviceScaleFactor: 1, mobile: w < 600 }); if (first) await cmd('Page.addScriptToEvaluateOnNewDocument', { source: first });
      const js = async (expression) => { const r = await cmd('Runtime.evaluate', { expression, awaitPromise: true, returnByValue: true }); if (r.exceptionDetails) throw new Error(r.exceptionDetails.exception?.description || r.exceptionDetails.text); return r.result.value; };
      await cmd('Page.navigate', { url: base + '/' + query }); for (const stop = Date.now() + 60000; !await js('!!(window.t&&t.ready)').catch(() => false);) { if (Date.now() > stop) throw new Error('The test page did not start.'); await rest(100); } const bad = await js('t.fatal||""'); if (bad) throw new Error(bad);
      const mouse = (type, x, y, more = {}) => cmd('Input.dispatchMouseEvent', { type, x, y, button: 'left', clickCount: 1, ...more });
      const click = async (find, what) => { const r = await js(`(()=>{const e=${find};if(!e)return null;e.scrollIntoView({block:'nearest'});const b=e.getBoundingClientRect(),x=b.x+b.width/2,y=b.y+b.height/2,o=document.elementFromPoint(x,y);return{x,y,ok:!!o&&(e.contains(o)||o.contains(e))}})()`); assert.ok(r, what + ' is not on the page'); assert.ok(r.ok, what + ' is covered or out of reach'); await mouse('mousePressed', r.x, r.y); await mouse('mouseReleased', r.x, r.y); await rest(200); };
      const drag = async (x, y, dx, dy, modifiers = 0) => { await mouse('mousePressed', x, y, { buttons: 1, modifiers }); for (let i = 1; i <= 15; i++) { await mouse('mouseMoved', x + dx * i / 15, y + dy * i / 15, { buttons: 1, modifiers }); await rest(16); } await mouse('mouseReleased', x + dx, y + dy, { modifiers }); await rest(900); };
      const shot = async () => unpng(Buffer.from((await cmd('Page.captureScreenshot', { format: 'png' })).data, 'base64'));
      return { js, click, drag, shot, cmd, close: () => send('Target.closeTarget', { targetId }) };
    };
    return { page, stop: async () => { sock.close(); await end(); } };
  } catch (e) { await end(); throw e; }
}
function unpng(f) {
  let at = 8, w = 0, h = 0, n = 0; const parts = []; while (at < f.length) { const l = f.readUInt32BE(at), k = f.toString('latin1', at + 4, at + 8), d = f.subarray(at + 8, at + 8 + l); if (k === 'IHDR') { w = d.readUInt32BE(0); h = d.readUInt32BE(4); assert.equal(d[8], 8); n = { 2: 3, 6: 4 }[d[9]]; } if (k === 'IDAT') parts.push(d); at += l + 12; }
  const raw = inflateSync(Buffer.concat(parts)), row = w * n, p = new Uint8Array(row * h); for (let y = 0; y < h; y++) { const f_ = raw[y * (row + 1)]; for (let x = 0; x < row; x++) { const a = x >= n ? p[y * row + x - n] : 0, u = y ? p[(y - 1) * row + x] : 0, c = x >= n && y ? p[(y - 1) * row + x - n] : 0, q = a + u - c, pa = Math.abs(q - a), pb = Math.abs(q - u), pc = Math.abs(q - c); p[y * row + x] = raw[y * (row + 1) + 1 + x] + [0, a, u, a + u >> 1, pa <= pb && pa <= pc ? a : pb <= pc ? u : c][f_]; } }
  return (x, y) => [...p.subarray((y * w + x) * n, (y * w + x) * n + 3)];
}
before(async () => {
  for (const n of ['math', 'mesh', 'model', 'looks', 'gl', 'trace', 'view', 'ui']) await access(join(ROOT, 'scene', n + '.mjs')).catch(() => { throw new Error(`scene/${n}.mjs does not exist, so nothing here can be tested.`); });
  server = createServer(async (q, a) => { const path = new URL(q.url, 'http://x').pathname, own = { '/': ['text/html', PAGE], '/page.css': ['text/css', CSS], '/page.mjs': ['text/javascript', SCRIPT] }[path]; try { const kind = /^\/scene\/[\w.-]+$/.test(path) && { '.mjs': 'text/javascript', '.css': 'text/css' }[extname(path)]; if (!own && !kind) throw 0; const body = own ? own[1] : await readFile(join(ROOT, path)); a.writeHead(200, { 'content-type': own ? own[0] : kind, 'cache-control': 'no-store' }); a.end(body); } catch { a.writeHead(404); a.end(); } });
  await new Promise((f) => server.listen(0, '127.0.0.1', f)); base = 'http://127.0.0.1:' + server.address().port; b = await browser();
});
after(async () => { await b?.stop(); server?.closeAllConnections(); server?.close(); });
const on = async (query, run, more) => { const p = await b.page(query, more); try { await run(p); assert.deepEqual(await p.js('t.errors'), [], 'errors on the page'); } finally { await p.close(); } };
const right = (r, what, e = 2) => { assert.ok(r.n > 0, what + ': no dot of sky to look at'); assert.ok(r.most <= e, `${what}: ${r.most.toFixed(1)} of 255 away from the right sky at ${JSON.stringify(r.where)} (${r.n} dots looked at, ${e} allowed)`); assert.equal(r.clear, 0, what + ': dots with a hole'); };

test('it turns with the view: every dot shows the surroundings in the direction of its ray', () => on('', async (p) => {
  const r = await p.js(`(()=>{t.open();t.empty();const out={};const see=(n,c)=>{out[n]=t.off(t.grab(c),c)};
    for(const [n,d,up] of [['+x',[1,0,0]],['-x',[-1,0,0]],['+y',[0,1,0],[0,0,1]],['-y',[0,-1,0],[0,0,-1]],['+z',[0,0,1]],['-z',[0,0,-1]]])see('towards '+n,t.look(d,up));
    for(let i=0;i<12;i++){const a=i*Math.PI/6;see('turned by '+i*30,t.look([Math.sin(a),.25*Math.cos(2*a),-Math.cos(a)]))}
    see('rolled by 37 degrees',t.look([.6,.3,-1],[Math.sin(.65),Math.cos(.65),0]));see('a corner of the cube',t.look([1,1,1]));see('long lens',t.look([.4,.2,-1],[0,1,0],.2));see('wide lens',t.look([.4,.2,-1],[0,1,0],2));see('all distances cut off after 2 m',{...t.look([.4,.2,-1]),near:.5,far:2});see('from 100 m on',{...t.look([.4,.2,-1]),near:100,far:1e6});return out})()`);
  for (const [n, v] of Object.entries(r)) right(v, n);
}));

test('it keeps its orientation: a small bright mark moves across the picture exactly as far as the camera turns, and comes back', () => on('', async (p) => {
  const r = await p.js(`(()=>{t.open(300,200);const cube=t.cubeOf((d)=>d[2]<-.9995?[1,1,1]:[.02,.02,.02],256);t.empty({cube});const see=(yaw,pitch)=>{const c=t.look([Math.sin(yaw)*Math.cos(pitch),Math.sin(pitch),-Math.cos(yaw)*Math.cos(pitch)]),q=t.grab(c);let x=0,y=0,n=0;for(let i=0;i<q.w*q.h;i++)if(q.d[i*4]>128){n++;x+=i%q.w+.5;y+=Math.floor(i/q.w)+.5}return{x:x/n,y:y/n,n,q}};
    const a=see(0,0),back=see(Math.PI*2,0);return{moves:[[0,0],[.2,0],[-.3,0],[0,.2],[0,-.2]].map(([w,h])=>{const s=see(w,h);return{yaw:w,pitch:h,x:s.x,y:s.y,n:s.n}}),away:see(Math.PI,0).n,back:t.differ(a.q,back.q).most}})()`);
  const f = 100 / Math.tan(.5); for (const m of r.moves) { const x = 150 - f * Math.tan(m.yaw), y = 100 + f * Math.tan(m.pitch); assert.ok(m.n > 0 && Math.abs(m.x - x) < 1.2 && Math.abs(m.y - y) < 1.2, `turned by ${m.yaw}, ${m.pitch}: the mark is at ${m.x}, ${m.y}, expected ${x.toFixed(1)}, ${y.toFixed(1)}`); }
  assert.equal(r.away, 0, 'the mark is also behind the viewer'); assert.ok(r.back <= 1, `a full turn gives another picture, ${r.back} steps apart`);
}));

test('it stays put when the camera moves sideways, while things nearby do move', () => on('', async (p) => {
  const r = await p.js(`(()=>{t.open();t.scene([{id:'a',mesh:t.mesh.box(.5,.5,.5),mat:'red',matrix:t.m(0,0,-4)}]);const d=[.25,.125,-1],c=(e)=>t.look(d,[0,1,0],1,e),only=t.grab(c([0,0,50]),{}),out=[];const first=c([0,0,-64]),a=t.grab(first);
    for(const e of [[0,0,-65],[3,0,-64],[0,-20,-64],[1024,512,-2048],[-65536,32768,-131072]]){out.push({e,...t.differ(a,t.grab(c(e)))})}
    const w=t.want(first,240,160),thing=(e)=>{const q=t.grab(c(e));let n=0,x=0;for(let i=0;i<240*160;i++){const k=w(i%240,Math.floor(i/240));if([0,1,2].some((j)=>Math.abs(q.d[i*4+j]-k[j])>25)){n++;x+=i%240}}return{n,x:x/n}};
    return{out,right:t.off(a,first),near:[thing([0,0,0]),thing([.5,0,0]),thing([0,0,-1])]}})()`);
  right(r.right, 'sky away from the middle of the scene'); for (const m of r.out) assert.ok(m.most <= 1, `camera moved to ${m.e}: the sky changed at ${m.n} dots by up to ${m.most}`);
  const [a, side, close] = r.near; assert.ok(a.n > 20 && side.x < a.x - 5, 'the box did not move to the left as the camera went right: ' + JSON.stringify(r.near)); assert.ok(close.n > a.n * 1.3, 'the box did not grow as the camera came closer: ' + JSON.stringify(r.near));
}));

test('it never covers foreground: near, far, very far, points, in every smoothing mode and both kinds of target', () => on('', async (p) => {
  const r = await p.js(`(()=>{t.open();const out=[],box=(s)=>t.mesh.box(s,s,s),cam=t.look([0,0,-1],[0,1,0],.9),cloud=new Float32Array(300);for(let i=0;i<100;i++)cloud.set([(i%10-4.5)*.2,(Math.floor(i/10)-4.5)*.1,-3],i*3);
    const sets={'right before the eye':[{id:'a',mesh:box(.02),mat:'red',matrix:t.m(.01,0,-.08)}],'at 4 m':[{id:'a',mesh:box(1),mat:'red',matrix:t.m(.3,.2,-4)}],'at 10 km':[{id:'a',mesh:box(4000),mat:'red',matrix:t.m(1000,0,-10000)}],'at 10 km behind a crumb at half a metre':[{id:'a',mesh:box(4000),mat:'red',matrix:t.m(1000,0,-10000)},{id:'b',mesh:box(.02),mat:'both',matrix:t.m(-.15,0,-.5)}],'a thin far wall at the end of the view':[{id:'a',mesh:t.mesh.box(300,200,.001),mat:'red',matrix:t.m(0,0,-1000)},{id:'b',mesh:box(.02),mat:'both',matrix:t.m(-.15,0,-.5)}],'a cloud of points':[{id:'p',points:{pos:cloud},size:5}]};
    for(const [name,items] of Object.entries(sets)){t.scene(items);for(const more of [{aa:'off'},{aa:'msaa'},{aa:'supersample'},{aa:'off',target:'8'},{aa:'off',reverse:true},{aa:'off',cull:false}]){
      /* a dot is the thing when two different backgrounds give the same colour there, and empty when the background is seen whole */const plain=t.grab(cam,{...more,skybox:false,background:[1,0,1,1]}),other=t.grab(cam,{...more,skybox:false,background:[0,1,0,1]}),sky=t.grab(cam,more),is=(q,x,y,w)=>t.at(q,x,y).every((v,i)=>v===w[i]);
      const things=(x,y)=>is(plain,x,y,t.at(other,x,y)),empty=(x,y)=>is(plain,x,y,[255,0,255,255])&&is(other,x,y,[0,255,0,255]);let n=0;for(let y=0;y<160;y++)for(let x=0;x<240;x++)n+=things(x,y);out.push({name,more:JSON.stringify(more),n,thing:t.differ(plain,sky,things),sky:t.off(sky,cam,{only:empty}),edge:t.edge(cam,more,sky)})}}return out})()`);
  let edges = 0; for (const c of r) { const what = `${c.name} ${c.more}`; assert.ok(c.n > 40, `${what}: the thing itself is not in the picture (${c.n} dots)`); assert.ok(c.thing.most <= 1, `${what}: the sky changed ${c.thing.n} of ${c.n} dots of the thing, by up to ${c.thing.most}`); right(c.sky, what, c.more.includes('"8"') ? 3 : 2); assert.ok(c.edge.most <= 4, `${what}: ${c.edge.n} dots on the edges, one is ${c.edge.most.toFixed(1)} steps from its share of thing and sky ${JSON.stringify(c.edge.where)}`); if (/msaa|supersample/.test(c.more)) edges += c.edge.n;
    if (c.name === 'at 4 m') { const side = 80 / Math.tan(.45) / 3.5; assert.ok(Math.abs(c.n - side * side) < side * 4 + 4, `${what}: ${c.n} dots of the box are left, its front of 1 m at 3.5 m covers ${(side * side).toFixed(0)}`); } }
  assert.ok(edges > 100, 'no half covered dots were looked at: ' + edges);
}));

test('a closed room lets no sky through, and a clear sheet shows it with exactly its own share', () => on('', async (p) => {
  const r = await p.js(`(()=>{t.open();const inside=t.mesh.box(4,3,4);t.scene([{id:'room',mesh:inside,mat:'both'}],{cube:t.loud,intensity:1});let leaks=0;const loud=(q)=>{let n=0;for(let i=0;i<q.d.length;i+=4)if(q.d[i]>200&&q.d[i+2]>200&&q.d[i+1]<60)n++;return n};for(let i=0;i<16;i++){const a=i*Math.PI/8;leaks+=loud(t.grab(t.look([Math.sin(a),i%3-1,Math.cos(a)],[0,1,0],1.2)))}
    const open=(t.empty({cube:t.loud}),loud(t.grab(t.look([0,0,-1]))));
    t.scene([{id:'s',mesh:t.mesh.plane(1.5,1.5),mat:'thin',matrix:[1,0,0,0, 0,0,1,0, 0,-1,0,0, 0,0,-4,1]}],{intensity:1});const c=t.look([0,0,-1],[0,1,0],.9),dark=t.grab(c,{skybox:false,background:[0,0,0,1]}),white=t.grab(c,{skybox:false,background:[1,1,1,1]}),sky=t.grab(c),want=t.want(c,240,160);let most=0,where=null,n=0,share=[1,0];
    for(let y=70;y<90;y+=2)for(let x=100;x<140;x+=2){const a=t.at(dark,x,y),w=t.at(white,x,y),s=t.at(sky,x,y),k=want(x,y);for(let q=0;q<3;q++){if(a[q]===255||w[q]===255)continue;const through=t.lin(w[q])-t.lin(a[q]);share=[Math.min(share[0],through),Math.max(share[1],through)];const v=t.enc(t.lin(a[q])+through*t.lin(k[q])),e=Math.abs(v-s[q]);n++;if(e>most){most=e;where={x,y,seen:s[q],want:v}}}}return{leaks,open,most,where,n,share,see:[dark,white,sky].map((q)=>t.at(q,120,80))}})()`);
  assert.equal(r.open, 240 * 160, 'the loud sky itself is not seen, so this proves nothing'); assert.equal(r.leaks, 0, r.leaks + ' dots of sky inside a closed room');
  assert.ok(r.n > 100 && r.share[0] > .1 && r.share[1] < .9, `the sheet is not clear: ${JSON.stringify([r.n, r.share, r.see])}`); assert.ok(r.most <= 3, `behind the clear sheet the sky is ${r.most.toFixed(1)} steps off ${JSON.stringify(r.where)}`);
}));

test('it is consistent: the same sky whatever stands in the scene, and its light setting always counts', () => on('', async (p) => {
  const r = await p.js(`(()=>{t.open();const c=t.look([.3,.4,-1]),small={id:'a',mesh:t.mesh.box(.2,.2,.2),mat:'red',matrix:t.m(0,0,3)},ball={id:'b',mesh:t.mesh.sphere(.1,16),mat:'both',matrix:t.m(.4,0,3)},floor={id:'f',mesh:t.mesh.box(6,.01,6),mat:'both',matrix:t.m(0,-.2,5)},wall={id:'w',mesh:t.mesh.box(6,4,.01),mat:'both',matrix:t.m(0,0,6)};const out=[];
    for(const intensity of [1,.5,1.5,0])for(const [name,items] of Object.entries({'nothing':[],'one small box behind the camera':[small],'two small things':[small,ball],'small things on a wide floor, all behind the camera':[small,ball,floor],'small things before a wide wall, all behind the camera':[small,ball,wall]})){t.scene(items,{intensity});const q=t.grab(c);out.push({name,intensity,mid:t.at(q,120,80).slice(0,3),want:t.want(c,240,160,intensity)(120,80).map(Math.round),...t.off(q,c,{gain:intensity})})}return out})()`);
  const say = r.map((x) => `${x.name}, light ${x.intensity}: ${x.mid} (right: ${x.want})`).join('\n  ');
  for (const i of [1, .5, 1.5, 0]) { const s = r.filter((x) => x.intensity === i); for (const x of s) assert.ok(x.mid.every((v, k) => Math.abs(v - s[0].mid[k]) <= 1), `the sky changes with things that are not even in view:\n  ${say}`); }
  for (const x of r) assert.ok(x.most <= 2, `the light setting of the surroundings does not reach the sky:\n  ${say}`);
}));

test('it follows the exposure and changes at once when other surroundings are chosen', () => on('', async (p) => {
  const r = await p.js(`(()=>{t.open();t.empty();const c=t.look([.3,.4,-1]),out={};for(const exposure of [.25,.5,1.6])out['exposure '+exposure]=t.off(t.grab(c,{exposure}),c,{gain:exposure});
    const turned=t.cubeOf((d)=>[.5-.4*d[0],.5-.4*d[1],.5-.4*d[2]]),q=(t.empty({cube:turned}),t.grab(c)),want=t.want(c,240,160);let most=0;for(let y=0;y<160;y++)for(let x=0;x<240;x++){const a=t.at(q,x,y),k=want(x,y);for(let i=0;i<3;i++)most=Math.max(most,Math.abs(a[i]-t.enc(1-t.lin(k[i]))))}
    t.empty();out['the first surroundings again']=t.off(t.grab(c),c);return{out,most}})()`);
  for (const [n, v] of Object.entries(r.out)) right(v, n); assert.ok(r.most <= 2, `other surroundings: ${r.most.toFixed(1)} steps off, the old ones may still be there`);
}));

test('it is right in every shape of picture: tall, wide, double scale, split in halves, after a resize and in a saved picture', () => on('', async (p) => {
  const r = await p.js(`(()=>{t.open(240,160);t.empty();const c=t.look([.5,.3,-1]),d=t.look([-1,-.2,.4]),out={};for(const [w,h,s] of [[160,300,1],[400,100,1],[240,160,2],[240,160,1]]){t.x.r.resize(w,h,s);const q=t.grab(c);out[w+' x '+h+' at '+s+'x']={...t.off(q,c),size:[q.w,q.h],due:[w*s,h*s]}}
    t.x.r.render(c,{...t.o,rect:[0,0,.5,1]});t.x.r.render(d,{...t.o,rect:[.5,0,.5,1],keep:true});const q=t.read();out['left half']=t.off(q,c,{box:[0,0,120,160]});out['right half']=t.off(q,d,{box:[120,0,120,160]});
    t.grab(c);const k=t.x.r.capture({w:333,h:211});out['saved picture']={...t.off({w:k.width,h:k.height,d:k.data},c),size:[k.width,k.height],due:[333,211]};return out})()`);
  for (const [n, v] of Object.entries(r)) { if (v.size) assert.deepEqual(v.size, v.due, n + ': size'); right(v, n); }
}));

test('it can be left out: plain background, a clear saved picture, and no sky in the inspection views', () => on('', async (p) => {
  const r = await p.js(`(()=>{t.open();t.scene([{id:'a',mesh:t.mesh.box(1,1,1),mat:'red',matrix:t.m(0,0,-4)}]);const c=t.look([0,0,-1],[0,1,0],.9),off=t.grab(c,{skybox:false,background:[.2,.4,.6,1]}),on=t.grab(c);const k=t.x.r.capture({w:240,h:160,transparent:true}),g={w:k.width,h:k.height,d:k.data};const modes={};for(const mode of ['wire','depth','normals','uv','mip','faces'])modes[mode]=t.differ(t.grab(c,{mode,skybox:true}),t.grab(c,{mode,skybox:false})).n;return{off:t.at(off,3,3),on:t.off(on,c,{only:(x,y)=>x<60}),corner:t.at(g,3,3),middle:t.at(g,120,80),modes}})()`);
  [51, 102, 153, 255].forEach((v, i) => assert.ok(Math.abs(r.off[i] - v) <= 1, `background without a sky: ${r.off}`)); right(r.on, 'with a sky');
  assert.equal(r.corner[3], 0, 'the clear picture is not clear where the sky was'); assert.equal(r.middle[3], 255, 'the thing itself is gone from the clear picture');
  for (const [m, n] of Object.entries(r.modes)) assert.equal(n, 0, `the sky changes ${n} dots of the view "${m}"`);
}));

test('ray tracing shows the same sky and keeps it behind things too', () => on('', async (p) => {
  const r = await p.js(`(async()=>{const {createTracer}=await import('/scene/trace.mjs');t.open(120,80);const T=createTracer(t.x.r);if(T.supported&&!T.supported())return{none:T.reason()};const out=[];for(const intensity of [1,.5,1.5]){t.scene([{id:'a',mesh:t.mesh.box(1,1,1),mat:'red',matrix:t.m(0,0,-4)}],{intensity});for(const [eye,d] of [[[0,0,0],[0,0,-1]],[[3,2,0],[0,0,-1]],[[0,0,0],[-1,.3,.2]]]){const c=t.look(d,[0,1,0],.9,eye),s=await T.still(c,{...t.o,w:120,h:80,samples:32,tolerance:0,bounces:2});if(!s||!s.data)throw new Error('ray tracing gave no picture: '+JSON.stringify(s));const g={w:s.width,h:s.height,d:s.data},plain=t.grab(c,{skybox:false,background:[1,0,1,1]}),back=(x,y)=>{const a=t.at(plain,x,y);return a[0]===255&&a[1]===0&&a[2]===255},all=(x,y,v)=>{for(let j=-1;j<2;j++)for(let i=-1;i<2;i++)if(x+i<0||y+j<0||x+i>119||y+j>79||back(x+i,y+j)!==v)return false;return true};
    let things=0,covered=0;const w=t.want(c,120,80,intensity);for(let y=0;y<80;y++)for(let x=0;x<120;x++)if(all(x,y,false)){things++;const a=t.at(g,x,y),k=w(x,y);if([0,1,2].every((i)=>Math.abs(a[i]-k[i])<6))covered++}out.push({eye,d,intensity,things,covered,sky:t.off(g,c,{only:(x,y)=>all(x,y,true),gain:intensity})})}}T.dispose&&T.dispose();return{out}})()`);
  assert.ok(!r.none, 'ray tracing does not run here: ' + r.none); assert.ok(r.out[0].things > 50, 'the box is not in the picture');
  for (const x of r.out) { const what = `ray traced from ${x.eye} towards ${x.d}, light ${x.intensity}`; assert.equal(x.covered, 0, `${what}: the sky covers ${x.covered} of ${x.things} dots of the box`); right(x.sky, what, 3); }
}));

test('the surroundings that come with the app have no seams between their six sides', async () => {
  const { environment, environments } = await need('looks'), ray = (f, s, q) => [[1, -q, -s], [-1, -q, s], [s, 1, q], [s, -1, -q], [s, -q, 1], [-s, -q, -1]][f], sets = environments.map((e) => e.id).filter((x) => x !== 'directions'); assert.ok(sets.length >= 3, 'too few light sets: ' + sets);
  for (const name of sets) {
    const n = 64, e = environment(name, n, 1); assert.equal(e.faces.length, 6); const at = (d) => { const a = d.map(Math.abs), k = a.indexOf(Math.max(...a)), f = k * 2 + (d[k] > 0 ? 0 : 1); const u = d.map((v) => v / a[k]); const [s, q] = f < 2 ? [f ? u[2] : -u[2], -u[1]] : f < 4 ? [u[0], f === 2 ? u[2] : -u[2]] : [f === 4 ? u[0] : -u[0], -u[1]]; const x = Math.min(n - 1, Math.max(0, Math.floor((s + 1) / 2 * n))), y = Math.min(n - 1, Math.max(0, Math.floor((q + 1) / 2 * n))); return [0, 1, 2].map((c) => Math.min(1, e.faces[f][(y * n + x) * 3 + c])); };
    let low = Infinity, high = -Infinity; for (const f of e.faces) { assert.equal(f.length, n * n * 3, name + ': size of a side'); for (const v of f) { assert.ok(Number.isFinite(v) && v >= 0, name + ': a side holds ' + v); low = Math.min(low, v); high = Math.max(high, v); } } assert.ok(high > .2 && high > low * 1.5, `${name}: nothing to see, all light lies between ${low} and ${high}`);
    const gap = (a, c) => Math.max(...a.map((v, i) => Math.abs(v - c[i]))), step = 2 / n; let seam = 0, inner = 0, m = 0;
    for (let f = 0; f < 6; f++) for (let i = 0; i < n; i++) { const s = (i + .5) * step - 1; for (const [a, b_, c] of [[[s, 1 - step / 2], [s, 1 + step / 2], [s, 1 - step * 1.5]], [[s, -1 + step / 2], [s, -1 - step / 2], [s, -1 + step * 1.5]], [[1 - step / 2, s], [1 + step / 2, s], [1 - step * 1.5, s]], [[-1 + step / 2, s], [-1 - step / 2, s], [-1 + step * 1.5, s]]]) { const here = at(ray(f, ...a)); seam += gap(here, at(ray(f, ...b_))); inner += gap(here, at(ray(f, ...c))); m++; } }
    assert.ok(seam / m <= 2 * inner / m + .01, `${name}: neighbours across an edge differ by ${(seam / m).toFixed(4)} on average, neighbours within a side by ${(inner / m).toFixed(4)}`);
  }
});

test('the scene keeps the choice: off at first, one edit, undo, save and load, nonsense refused', async () => {
  const { lamp, apply, save, load, pictureOf } = await need('model'), s = lamp(), first = !!s.look?.sky, r = apply(s, [{ op: 'set', id: 'look', path: 'sky', value: !first }]);
  assert.equal(r.scene.look.sky, !first); assert.equal(pictureOf(r.scene).skybox, !first, 'the choice does not reach the picture'); assert.equal(pictureOf(s).skybox, first, 'the old scene was changed');
  assert.equal(load(save(r.scene)).look.sky, !first, 'lost on saving'); assert.equal(!!apply(r.scene, r.inverse).scene.look?.sky, first, 'undo'); for (const value of ['yes', 2, null, {}]) assert.throws(() => apply(s, [{ op: 'set', id: 'look', path: 'sky', value }]), undefined, JSON.stringify(value) + ' was taken as a yes or no');
});

const SHOW = `[...document.querySelectorAll('.sc-check')].find(e=>/show them behind the scene/i.test(e.textContent))`;
const lightTool = async (p) => { await p.js(`(()=>{const b=[...document.querySelectorAll('button')].find(e=>/^light and lens$/i.test(e.textContent.trim())&&e.getClientRects().length);if(b)b.click()})()`); if (!await p.js(`!!(${SHOW})`)) { await p.click(`document.querySelector('#sc-tab-tools')`, 'the tab with the tools'); await p.click(`document.querySelector('[data-k=toollight]')`, 'the tool for light and lens'); } };
// The picture may be toned, so not the colours but their order is compared: brighter surroundings must be brighter on the screen (Spearman: 1 = the same order, 0 = no connection).
const order = (a, c) => { const rank = (v) => { const s = v.map((x, i) => [x, i]).sort((p, q) => p[0] - q[0]), r = []; for (let i = 0; i < s.length;) { let j = i; while (j < s.length && s[j][0] === s[i][0]) j++; for (let k = i; k < j; k++) r[s[k][1]] = (i + j - 1) / 2; i = j; } return r; }, x = rank(a), y = rank(c), m = (a.length - 1) / 2; let xy = 0, xx = 0, yy = 0; x.forEach((v, i) => { xy += (v - m) * (y[i] - m); xx += (v - m) ** 2; yy += (y[i] - m) ** 2; }); return xy / Math.sqrt(xx * yy || 1); };
const agrees = async (p, shot, places, what) => { const l = await p.js(`t.light(${JSON.stringify(places)})`), use = places.map((q, i) => [q, l[i]]).filter((x) => x[1] !== null), lum = ([r, g, b_]) => r * .2126 + g * .7152 + b_ * .0722; assert.ok(use.length > 25, `${what}: only ${use.length} even places to compare`); const k = order(use.map((x) => x[1]), use.map((x) => lum(shot(...x[0])))); assert.ok(k > .9, `${what}: the picture does not show the chosen surroundings in the direction of view, the order of brightness agrees by ${k.toFixed(2)} at ${use.length} places (1 is right)`); };
const mean = (pts, f) => pts.reduce((s, q) => s + f(q), 0) / pts.length, gap = (a, c) => Math.max(...a.map((v, i) => Math.abs(v - c[i])));

test('a person can switch it on in the workspace, turn and shift the view, undo, and find it again', () => on('?ui', async (p) => {
  await rest(1200); await lightTool(p); const before_ = await p.shot(), places = await p.js('t.free()'); assert.ok(places.length > 60, 'no free place in the picture: ' + places.length); await p.click(SHOW, 'the box "Show them behind the scene"'); await rest(900);
  assert.equal(await p.js('t.ui.getScene().look.sky'), true, 'the scene did not take it'); const shown = await p.shot(), changed = mean(places, (q) => gap(before_(...q), shown(...q)) > 6 ? 1 : 0); assert.ok(changed > .8, `only ${(changed * 100).toFixed(0)} % of the free places show the surroundings`); await agrees(p, shown, places, 'switched on');
  const eye = await p.js('t.camera()'), way = (c) => { const d = c.target.map((v, i) => v - c.eye[i]), l = Math.hypot(...d); return d.map((v) => v / l); };
  const k = await p.js(`(()=>{const b=document.querySelector('.sc-canvas').getBoundingClientRect();return{x:b.x+60,y:b.y+b.height*.55}})()`), common = (a, c) => { const s = new Set(c.map(String)); return a.filter((q) => s.has(String(q))); };
  await p.drag(k.x, k.y, 60, 20, 8); const there = await p.js('t.camera()'); assert.ok(Math.hypot(...there.eye.map((v, i) => v - eye.eye[i])) > .01, 'the drag did not shift the camera, so this proves nothing'); assert.ok(gap(way(there), way(eye)) < 1e-6, 'the drag turned the camera instead of shifting it'); const moved = await p.shot(), after_ = common(places, await p.js('t.free()')); assert.ok(after_.length > 40, 'no free place left after shifting'); const still = Math.max(...after_.map((q) => gap(shown(...q), moved(...q)))), off = after_.filter((q) => gap(shown(...q), moved(...q)) > 4).length; assert.ok(off <= after_.length * .02, `shifting the view moved the surroundings: ${off} of ${after_.length} places changed, by up to ${still}`);
  await p.drag(k.x, k.y, 160, 0); const turned = await p.shot(), both = common(after_, await p.js('t.free()')), n = both.filter((q) => gap(moved(...q), turned(...q)) > 4).length; assert.ok(both.length > 30 && n > both.length * .3, `turning the view left the surroundings as they were: ${n} of ${both.length} places changed`); await agrees(p, turned, both, 'after turning');
  await p.js('t.again()'); await rest(1200); assert.equal(await p.js('t.ui.getScene().look.sky'), true, 'gone after saving and opening'); const again = await p.shot(), free = await p.js('t.free()'), seen = mean(free, (q) => gap(before_(...q), again(...q)) > 6 ? 1 : 0); assert.ok(seen > .6, 'the opened scene does not show the surroundings');
  await lightTool(p); await p.click(SHOW, 'the same box'); await rest(300); assert.equal(await p.js('t.ui.getScene().look.sky'), false, 'it cannot be switched off'); await p.js(`document.querySelector('.sc-canvas').focus()`); await p.cmd('Input.dispatchKeyEvent', { type: 'keyDown', key: 'z', code: 'KeyZ', windowsVirtualKeyCode: 90, modifiers: 4 }); await p.cmd('Input.dispatchKeyEvent', { type: 'keyUp', key: 'z', code: 'KeyZ', windowsVirtualKeyCode: 90, modifiers: 4 }); await rest(400); assert.equal(await p.js('t.ui.getScene().look.sky'), true, 'undo does not bring it back');
}));

test('it can be reached on a phone', () => on('?ui', async (p) => { await rest(1000); await lightTool(p); const a = await p.shot(), places = await p.js('t.free()'); assert.ok(places.length > 10, 'no free place in the picture: ' + places.length); await p.click(SHOW, 'the box "Show them behind the scene"'); await rest(900); assert.equal(await p.js('t.ui.getScene().look.sky'), true); const c = await p.shot(), n = places.filter((q) => gap(a(...q), c(...q)) > 6).length; assert.ok(n > places.length * .8, `only ${n} of ${places.length} free places show the surroundings`); }, { w: 390, h: 844 }));

// The simpler picture has to be honest here too: a choice must not be taken and then silently do nothing.
test('without WebGL the workspace shows the surroundings or says that it cannot', () => on('?ui', async (p) => {
  await rest(1000); assert.equal(await p.js('!!t.ui.view.flat'), true, 'this page still has WebGL, so this proves nothing'); await lightTool(p); const words = () => p.js(`document.getElementById('root').innerText`), a = await p.shot(), places = await p.js('t.free()'); assert.ok(places.length > 40, 'no free place in the picture: ' + places.length); const box = await p.js(`(()=>{const e=${SHOW};return e?{off:e.querySelector('input').disabled}:null})()`);
  if (!box || box.off) return; await p.click(SHOW, 'the box "Show them behind the scene"'); await rest(900); const c = await p.shot(), n = places.filter((q) => gap(a(...q), c(...q)) > 6).length, now = await words(), told = /(surroundings|\bsky\b)[^.\n]*\b(not|cannot|can.t|needs?)\b|\b(not|cannot|can.t|without)\b[^.\n]*(surroundings|\bsky\b)/i.test(now);
  assert.ok(n > places.length * .5 || told, `the box can be ticked, but ${n} of ${places.length} free places changed and no words say why`);
}, { first: `const g=HTMLCanvasElement.prototype.getContext;HTMLCanvasElement.prototype.getContext=function(k,...a){return /webgl/.test(k)?null:g.call(this,k,...a)};` }));

// The graphics chip: the best way of drawing that this machine has is chosen and named truthfully, frame time and memory are real figures,
// and after the chip is lost, by a call or by ending its process, the scene comes back whole or a simpler picture takes over.
// Run: node --test tests/scene/accept/01.test.mjs
// Expected values come from projection and buffer arithmetic, never from what the engine happens to give.
// Headless Chrome with a throwaway profile, a server on 127.0.0.1 only. It ends only the browser it started.
import { test, before, after } from 'node:test';
import assert from 'node:assert/strict';
import { spawn } from 'node:child_process';
import { createServer } from 'node:http';
import { readFile, mkdtemp, rm, access } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join, resolve, extname } from 'node:path';
import { inflateSync } from 'node:zlib';

const root = resolve(import.meta.dirname, '../../..'), wait = (ms) => new Promise((f) => setTimeout(f, ms));
const NEEDED = ['math', 'mesh', 'model', 'looks', 'gl', 'view', 'ui'];
let server, base;

// ---- The page. ?ui opens the workspace as a host would, otherwise only the renderer is loaded.
const PAGE = `<!doctype html><html lang=en><meta charset=utf-8><title>Acceptance 01</title><link rel=stylesheet href=/scene/scene.css><link rel=stylesheet href=/page.css><div id=root></div><script type=module src=/page.mjs></script></html>`;
const CSS = `html,body{margin:0;height:100%}body{--bg:#fbf8f1;--side:#f0eadd;--card:#fff;--text:#1e2126;--muted:#5b5f67;--line:#1e212617;--accent:#ffc53d;--on-accent:#1b1d21;--focus:#00798f;--ok:#1d6b45;--wait:#7a5200;--problem:#a92b26;--accent-edge:#8a5f00;color-scheme:light}#root{height:100vh}`;
const SCRIPT = `
const t = window.t = { errors: [], saved: [] };
addEventListener('error', (e) => t.errors.push(String(e.message)));
addEventListener('unhandledrejection', (e) => t.errors.push(String(e.reason && e.reason.stack || e.reason)));
const need = async (n) => { try { return await import('/scene/' + n + '.mjs'); } catch (e) { throw new Error('scene/' + n + '.mjs cannot be used: ' + e.message); } };
try {
  if (location.search.includes('ui')) {
    const ui = await need('ui'), model = await need('model');
    t.start = model.save(model.lamp());
    t.ui = ui.openScene(document.getElementById('root'), { scene: model.load(t.start), save: async (s) => { t.saved.push(model.save(s)); return { revision: t.saved.length }; } });
    t.text = () => model.save(t.ui.getScene());
  } else {
    const { createRenderer } = await need('gl'), mesh = await need('mesh'), looks = await need('looks');
    t.mesh = mesh;
    const m = (x, y = 0, z = 0) => [1,0,0,0, 0,1,0,0, 0,0,1,0, x,y,z,1];
    // Four quarters: yellow, cyan, magenta, white
    const quarters = (n) => { const rgba = new Uint8Array(n * n * 4); for (let y = 0; y < n; y++) for (let x = 0; x < n; x++) rgba.set([[255,255,0,255],[0,255,255,255],[255,0,255,255],[255,255,255,255]][(y < n / 2 ? 0 : 2) + (x < n / 2 ? 0 : 1)], (y * n + x) * 4); return { w: n, h: n, rgba }; };
    t.camera = { eye: [0, 0, 4], target: [0, 0, 0], up: [0, 1, 0], fov: 45 };
    t.unit = mesh.box(1, 1, 1); t.small = mesh.box(.5, .5, .5); t.pic = quarters(512); t.cube = looks.environment('softbox', 32, 1);
    t.mats = { red: { color: [.9, .02, .02], rough: 1, emit: .3 }, green: { color: [.02, .8, .02], rough: 1, emit: .3 }, blue: { color: [.02, .02, .9], rough: 1, emit: .5 }, pic: { color: [1, 1, 1], rough: 1, emit: .4, map: 'pic', filter: 'nearest' } };
    t.items = () => [{ id: 'left', mesh: t.unit, matrix: m(-.9), mat: 'red' }, { id: 'right', mesh: t.unit, matrix: m(.9), mat: 'green' }, { id: 'middle', mesh: t.small, matrix: m(0), mat: 'pic' }];
    t.env = { lights: [{ type: 'sun', dir: [0, 0, -1], intensity: 1, shadow: false }] };
    t.opts = { mode: 'solid', aa: 'off', skybox: false, background: [0, 0, 0, 1], shadows: false, effects: false };
    t.m = m;
    t.open = (o = {}) => { const c = document.createElement('canvas'); c.width = 320; c.height = 200; c.style.cssText = 'width:320px;height:200px;position:fixed;left:0;top:0'; document.body.append(c); const heard = [], r = createRenderer(c, { lost: () => heard.push('lost'), restored: () => heard.push('restored'), ...o }); if (r && r.resize) r.resize(320, 200, 1); return t.now = { c, r, heard }; };
    t.show = (x = t.now) => { x.r.setScene(t.items(), t.mats, { pic: t.pic }, t.env); return x.r.render(t.camera, t.opts); };
    // The canvas itself, through the browser, straight after drawing
    t.grab = (x = t.now, o = t.opts) => { const drew = x.r.render(t.camera, o); const k = document.createElement('canvas'); k.width = 320; k.height = 200; const g = k.getContext('2d', { willReadFrequently: true }); g.drawImage(x.c, 0, 0); return { drew, d: g.getImageData(0, 0, 320, 200).data }; };
    t.box = (d, k) => { const b = [1e9, 1e9, -1, -1]; let n = 0; for (let y = 0; y < 200; y++) for (let x = 0; x < 320; x++) { const i = (y * 320 + x) * 4, v = d[i + k], o = Math.max(d[i + (k + 1) % 3], d[i + (k + 2) % 3]); if (v > 40 && v > 2 * o) { n++; b[0] = Math.min(b[0], x); b[1] = Math.min(b[1], y); b[2] = Math.max(b[2], x + 1); b[3] = Math.max(b[3], y + 1); } } return { n, b }; };
    t.at = (d, x, y) => [...d.slice((y * 320 + x) * 4, (y * 320 + x) * 4 + 3)];
    t.see = (d) => ({ red: t.box(d, 0), green: t.box(d, 1), blue: t.box(d, 2), quarters: [[152, 92], [168, 92], [152, 108], [168, 108]].map(([x, y]) => t.at(d, x, y)), corner: t.at(d, 3, 3) });
    t.far = (a, b) => { let most = 0, sum = 0; for (let i = 0; i < a.length; i++) { const e = Math.abs(a[i] - b[i]); sum += e; if (e > most) most = e; } return { most, mean: sum / a.length }; };
    t.event = (c, n) => new Promise((f, g) => { c.addEventListener(n, () => f(), { once: true }); setTimeout(() => g(new Error('no ' + n + ' within 10 s')), 10000); });
    t.lose = async (x = t.now) => { const gl = x.c.getContext('webgl2'); x.ext = x.ext || gl.getExtension('WEBGL_lose_context'); const e = t.event(x.c, 'webglcontextlost'); x.ext.loseContext(); await e; await new Promise((f) => setTimeout(f, 50)); };
    t.back = async (x = t.now) => { const e = t.event(x.c, 'webglcontextrestored'); x.ext.restoreContext(); await e; await new Promise((f) => setTimeout(f, 50)); };
  }
} catch (e) { t.fatal = e.message || String(e); }
t.ready = true;`;

// ---- A witness between the page and WebGL. It counts what is really made, freed and drawn, can make drawing take a known time,
// and can answer the timer on the chip with a known figure. So the engine's own figures are never checked against themselves.
const WITNESS = `(()=>{const P=WebGL2RenderingContext.prototype,w=window.w={live:new Map(),bytes:0,tris:0,calls:0,slow:0,ns:null,bad:null,slept:0};
  const wrap=(n,f)=>{const g=P[n];if(g)P[n]=function(...a){return f.call(this,g,a)}};
  for(const k of ['Buffer','Texture','Framebuffer','Renderbuffer','VertexArray','Program','Query','Sampler']){wrap('create'+k,function(g,a){const o=g.apply(this,a);if(o)w.live.set(o,k);return o});wrap('delete'+k,function(g,a){if(a[0])w.live.delete(a[0]);return g.apply(this,a)})}
  wrap('bufferData',function(g,a){w.bytes+=typeof a[1]==='number'?a[1]:a[1]?a[1].byteLength:0;return g.apply(this,a)});
  const drew=function(g,a){if(w.slow){const end=performance.now()+w.slow;w.slept+=w.slow;w.slow=0;while(performance.now()<end);}if(a[0]===this.TRIANGLES){w.calls++;w.tris+=a[1]/3}return g.apply(this,a)};wrap('drawElements',drew);
  wrap('getQueryParameter',function(g,a){if(w.ns!==null&&a[1]===this.QUERY_RESULT){g.apply(this,a);return w.ns}return g.apply(this,a)});
  wrap('getParameter',function(g,a){const v=g.apply(this,a);return a[0]===0x8FBB&&w.bad!==null?w.bad:v});
  addEventListener('webglcontextlost',()=>w.live.clear(),true)})()`;

// ---- A browser of our own
async function browser(flags = []) {
  const home = await mkdtemp(join(tmpdir(), 'denbox-a01-'));
  const child = spawn(process.env.CHROME || '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', ['--headless=new', '--use-mock-keychain', '--password-store=basic', '--user-data-dir=' + home, '--remote-debugging-port=0', '--no-first-run', '--no-default-browser-check', '--disable-extensions', '--disable-background-networking', '--disable-component-update', '--disable-sync', '--mute-audio', '--window-size=1280,800', ...flags, 'about:blank'], { stdio: ['ignore', 'ignore', 'pipe'] });
  const gone = new Promise((f) => child.once('exit', f));
  const stop = async () => { if (child.exitCode === null && child.signalCode === null) { child.kill('SIGTERM'); await Promise.race([gone, wait(4000)]); if (child.exitCode === null && child.signalCode === null) { child.kill('SIGKILL'); await gone; } } await rm(home, { recursive: true, force: true, maxRetries: 5, retryDelay: 200 }); };
  try {
    const at = await new Promise((yes, no) => { let s = ''; const late = setTimeout(() => no(new Error('Chrome did not answer: ' + s.slice(-400))), 30000); child.stderr.on('data', (d) => { s += d; const m = /ws:\/\/\S+/.exec(s); if (m) { clearTimeout(late); yes(m[0]); } }); child.once('exit', () => { clearTimeout(late); no(new Error('Chrome ended: ' + s.slice(-400))); }); });
    const sock = new WebSocket(at); await new Promise((f, g) => { sock.onopen = f; sock.onerror = g; }); let next = 0; const due = new Map();
    sock.onmessage = (e) => { const m = JSON.parse(e.data); if (!m.id || !due.has(m.id)) return; const [yes, no] = due.get(m.id); due.delete(m.id); m.error ? no(new Error(m.error.message)) : yes(m.result); };
    const send = (method, params = {}, sessionId) => new Promise((yes, no) => { const id = ++next, late = setTimeout(() => { due.delete(id); no(new Error(method + ' had no answer in 60 s')); }, 60000); due.set(id, [(v) => { clearTimeout(late); yes(v); }, (v) => { clearTimeout(late); no(v); }]); sock.send(JSON.stringify({ id, method, params, sessionId })); });
    const page = async (query = '', first = '') => {
      const { targetId } = await send('Target.createTarget', { url: 'about:blank' }), { sessionId } = await send('Target.attachToTarget', { targetId, flatten: true }), cmd = (m, p) => send(m, p, sessionId);
      await cmd('Page.enable'); await cmd('Runtime.enable'); await cmd('Emulation.setDeviceMetricsOverride', { width: 1280, height: 800, deviceScaleFactor: 1, mobile: false }); if (first) await cmd('Page.addScriptToEvaluateOnNewDocument', { source: first });
      const js = async (expression) => { const r = await cmd('Runtime.evaluate', { expression, awaitPromise: true, returnByValue: true }); if (r.exceptionDetails) throw new Error(r.exceptionDetails.exception?.description || r.exceptionDetails.text); return r.result.value; };
      const until = async (code, what, ms = 30000) => { const end = Date.now() + ms; for (;;) { if (await js(code).catch(() => false)) return; if (Date.now() > end) throw new Error('Waited ' + ms / 1000 + ' s in vain for ' + what); await wait(100); } };
      await cmd('Page.navigate', { url: base + '/' + query }); await until('!!(window.t&&t.ready)', 'the test page'); const bad = await js('t.fatal||""'); if (bad) throw new Error(bad);
      const click = async (find, what) => { const r = await js(`(()=>{const e=${find};if(!e)return null;e.scrollIntoView({block:'nearest'});const b=e.getBoundingClientRect(),x=b.x+b.width/2,y=b.y+b.height/2,o=document.elementFromPoint(x,y);return{x,y,ok:!!o&&(e.contains(o)||o.contains(e))}})()`); assert.ok(r, what + ' is not on the page'); assert.ok(r.ok, what + ' is covered or out of reach'); for (const type of ['mousePressed', 'mouseReleased']) await cmd('Input.dispatchMouseEvent', { type, x: r.x, y: r.y, button: 'left', clickCount: 1 }); await wait(150); };
      const drag = async (x, y, dx, dy, n = 25) => { await cmd('Input.dispatchMouseEvent', { type: 'mousePressed', x, y, button: 'left', buttons: 1, clickCount: 1 }); for (let i = 1; i <= n; i++) { await cmd('Input.dispatchMouseEvent', { type: 'mouseMoved', x: x + dx * i / n, y: y + dy * i / n, button: 'left', buttons: 1 }); await wait(16); } await cmd('Input.dispatchMouseEvent', { type: 'mouseReleased', x: x + dx, y: y + dy, button: 'left', clickCount: 1 }); };
      // What the screen shows: the middle of the 3D picture
      const look = async () => { const b = await js(`(()=>{const e=document.querySelector('.sc-canvas');if(!e)return null;const b=e.getBoundingClientRect();return{x:b.x,y:b.y,w:b.width,h:b.height}})()`); if (!b) return null; const s = unpng(Buffer.from((await cmd('Page.captureScreenshot', { format: 'png', clip: { x: Math.round(b.x + b.w * .2), y: Math.round(b.y + b.h * .2), width: Math.round(b.w * .6), height: Math.round(b.h * .5), scale: 1 } })).data, 'base64')); return s; };
      return { js, until, click, drag, look, cmd, close: () => send('Target.closeTarget', { targetId }) };
    };
    return { page, send, stop: async () => { sock.close(); await stop(); } };
  } catch (e) { await stop(); throw e; }
}
function unpng(b) {
  let at = 8, w = 0, h = 0, n = 0; const parts = []; while (at < b.length) { const l = b.readUInt32BE(at), k = b.toString('latin1', at + 4, at + 8), d = b.subarray(at + 8, at + 8 + l); if (k === 'IHDR') { w = d.readUInt32BE(0); h = d.readUInt32BE(4); assert.equal(d[8], 8); n = { 2: 3, 6: 4 }[d[9]]; } if (k === 'IDAT') parts.push(d); at += l + 12; }
  const raw = inflateSync(Buffer.concat(parts)), row = w * n, p = new Uint8Array(row * h); for (let y = 0; y < h; y++) { const f = raw[y * (row + 1)]; for (let x = 0; x < row; x++) { const a = x >= n ? p[y * row + x - n] : 0, u = y ? p[(y - 1) * row + x] : 0, c = x >= n && y ? p[(y - 1) * row + x - n] : 0, q = a + u - c, pa = Math.abs(q - a), pb = Math.abs(q - u), pc = Math.abs(q - c); p[y * row + x] = raw[y * (row + 1) + 1 + x] + [0, a, u, a + u >> 1, pa <= pb && pa <= pc ? a : pb <= pc ? u : c][f]; } }
  const grey = new Float32Array(w * h); for (let i = 0; i < w * h; i++) grey[i] = (p[i * n] + p[i * n + 1] + p[i * n + 2]) / 3; return { w, h, grey };
}
const spread = ({ grey }) => { let a = 0, b = 0; for (const x of grey) { a += x; b += x * x; } a /= grey.length; return Math.sqrt(Math.max(0, b / grey.length - a * a)); };
const apart = (a, b) => { assert.deepEqual([a.w, a.h], [b.w, b.h], 'the picture has another size'); let s = 0; a.grey.forEach((x, i) => { s += Math.abs(x - b.grey[i]); }); return s / a.grey.length; };
const near = (a, b, d, what) => assert.ok(Math.abs(a - b) <= d, `${what}: ${a}, expected ${b.toFixed(2)} within ${d}`);
async function using(flags, run) { const b = await browser(flags); try { await run(b); } finally { await b.stop(); } }

before(async () => {
  for (const n of NEEDED) await access(join(root, 'scene', n + '.mjs')).catch(() => { throw new Error(`scene/${n}.mjs does not exist, so nothing here can be tested.`); });
  const kinds = { '.mjs': 'text/javascript', '.css': 'text/css' };
  server = createServer(async (q, a) => { const path = new URL(q.url, 'http://x').pathname, own = { '/': ['text/html', PAGE], '/page.css': ['text/css', CSS], '/page.mjs': ['text/javascript', SCRIPT] }[path]; try { const m = /^\/scene\/[\w.-]+$/.test(path) && kinds[extname(path)]; if (!own && !m) throw 0; const body = own ? own[1] : await readFile(join(root, path)); a.writeHead(200, { 'content-type': own ? own[0] : m, 'cache-control': 'no-store', 'content-security-policy': "default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self' data: blob:; connect-src 'none'" }); a.end(body); } catch { a.writeHead(404); a.end(); } });
  await new Promise((f) => server.listen(0, '127.0.0.1', f)); base = 'http://127.0.0.1:' + server.address().port;
});
after(() => { server?.closeAllConnections(); server?.close(); });

// ---- Arithmetic. Camera 4 m away, 45 degrees, 200 rows: one metre at distance d covers 100 / tan(22.5 deg) / d pixels.
const F = 100 / Math.tan(Math.PI / 8), front = F / 3.5, rear = F / 4.5;
const LEFT = [160 - 1.4 * front, 100 - .5 * front, 160 - .4 * rear, 100 + .5 * front], RIGHT = [160 + .4 * rear, 100 - .5 * front, 160 + 1.4 * front, 100 + .5 * front];
const placed = (seen, want, what) => want.forEach((v, i) => near(seen.b[i], v, 1.01, `${what}, edge ${['left', 'top', 'right', 'bottom'][i]}`));
const whole = (s, what) => { placed(s.red, LEFT, what + ': red cube'); placed(s.green, RIGHT, what + ': green cube'); const kinds = s.quarters.map((c) => c.map((v) => +(v > .75 * Math.max(...c))).join('')); assert.deepEqual([...kinds].sort(), ['011', '101', '110', '111'], `${what}: the four colours of the texture, seen ${JSON.stringify(s.quarters)}`); assert.deepEqual([kinds[0], kinds[2]].sort(), ['101', '110'], `${what}: yellow and magenta are the left half of the texture, so it is mirrored or turned: ${JSON.stringify(s.quarters)}`); assert.ok(Math.max(...s.corner) <= 8, `${what}: the empty corner is not black: ${s.corner}`); };

test('backend: the best one that works is chosen and truthfully named', async () => using([], async (b) => {
  const p = await b.page();
  const r = await p.js(`(()=>{const own=document.createElement('canvas').getContext('webgl2');if(!own)return{none:true};const i=own.getExtension('WEBGL_debug_renderer_info'),x=t.open();t.show();const g=t.grab();return{cap:x.r.capabilities(),name:i?own.getParameter(i.UNMASKED_RENDERER_WEBGL):null,max:own.getParameter(own.MAX_TEXTURE_SIZE),float:!!own.getExtension('EXT_color_buffer_float'),is:x.c.getContext('webgl2') instanceof WebGL2RenderingContext,drew:g.drew,see:t.see(g.d),err:x.c.getContext('webgl2').getError()}})()`);
  assert.ok(!r.none, 'This browser gave no WebGL2 at all, so this check cannot be done here.');
  assert.equal(r.cap.backend, 'WebGL2'); assert.ok(r.is); assert.equal(r.cap.maxTexture, r.max, 'largest texture'); assert.equal(!!r.cap.floatTargets, r.float, 'float targets');
  if (r.name) assert.equal(r.cap.software, /swiftshader|llvmpipe|softpipe|software|warp|basic render/i.test(r.name), 'software or chip, driver says ' + r.name);
  assert.equal(r.drew, true); assert.equal(r.err, 0, 'WebGL error'); whole(r.see, 'first picture');
}));

test('backend: a software renderer is named as software', async () => using(['--use-angle=swiftshader', '--enable-unsafe-swiftshader'], async (b) => {
  const p = await b.page(), r = await p.js(`(()=>{const x=t.open();if(!x.r)return null;t.show();const g=t.grab();return{cap:x.r.capabilities(),see:t.see(g.d)}})()`);
  assert.ok(r, 'no renderer in software WebGL2'); assert.match(r.cap.renderer || '', /swiftshader/i, 'Chrome did not use SwiftShader'); assert.equal(r.cap.software, true); whole(r.see, 'software picture');
}));

test('backend: missing abilities lead to a simpler path, and nothing is claimed that is not known', async () => using([], async (b) => {
  const p = await b.page('', `(()=>{const g=WebGL2RenderingContext.prototype.getExtension;WebGL2RenderingContext.prototype.getExtension=function(n){return /color_buffer|timer_query|debug_renderer|float_linear|anisotropic/i.test(n)?null:g.call(this,n)}})()`);
  const r = await p.js(`(async()=>{const x=t.open();if(!x.r)return null;t.show();const g=t.grab();await new Promise(f=>setTimeout(f,200));t.grab();return{cap:x.r.capabilities(),see:t.see(g.d),s:x.r.stats(),err:x.c.getContext('webgl2').getError()}})()`);
  assert.ok(r, 'no renderer without the extensions'); whole(r.see, 'without extensions'); assert.equal(r.cap.floatTargets, false, 'float targets do not work here'); assert.equal(r.cap.software, null, 'the driver name is hidden, so software or chip is unknown'); assert.equal(r.s.gpuMs, null, 'time on the chip cannot be measured here'); assert.doesNotMatch(String(r.s.target), /16f|32f/); assert.equal(r.err, 0);
}));

test('measurements: frame time and memory are real figures', async () => using([], async (b) => {
  const p = await b.page('', WITNESS);
  const r = await p.js(`(async()=>{const x=t.open(),R=x.r,go=(items,tex)=>{R.setScene(items,t.mats,tex,t.env);R.render(t.camera,t.opts);R.render(t.camera,t.opts);return R.stats()};
    const plain=t.items().map(i=>({...i,mat:'red'})),a=go(plain,{}),pic=go(t.items(),{pic:t.pic}),s=t.mesh.sphere(.3,64,48),big=go([...plain,{id:'ball',mesh:s,matrix:t.m(0,1),mat:'red'}],{}),again=go(plain,{});
    // Real draw calls of one picture, against the figures given
    w.calls=w.tris=0;R.render(t.camera,t.opts);const real={calls:w.calls,tris:w.tris,said:R.stats()};
    // My own stopwatch around the same call, alone and with 60 ms added inside one draw call
    const one=(slow)=>{w.slow=slow;const at=performance.now();R.render(t.camera,t.opts);return{mine:performance.now()-at,said:R.stats().cpuMs}},plainly=[],slowed=[];for(let i=0;i<12;i++){plainly.push(one(0));await new Promise(f=>setTimeout(f,15))}for(let i=0;i<4;i++){slowed.push(one(60));await new Promise(f=>setTimeout(f,15))}
    const timer=!!x.c.getContext('webgl2').getExtension('EXT_disjoint_timer_query_webgl2'),turn=async()=>{for(let i=0;i<12;i++){R.render(t.camera,t.opts);await new Promise(f=>setTimeout(f,25))}return R.stats().gpuMs},chip={};
    chip.real=await turn();if(timer){w.bad=false;w.ns=7250000;chip.known=await turn();w.bad=true;w.ns=99000000;chip.broken=await turn();w.ns=w.bad=null}const end=R.stats();
    const out={a,pic,big,again,end,timer,real,plainly,slowed,chip,made:w.live.size,ball:{pos:s.pos.length/3,idx:s.idx.length}};R.dispose(true);out.gone=R.stats();out.left=[...w.live.values()];return out})()`);
  for (const f of [...r.plainly, ...r.slowed]) assert.ok(Number.isFinite(f.said) && f.said >= 0 && f.said <= f.mine + .3, `the engine says ${f.said} ms for a call that took ${f.mine} ms`);
  for (const f of r.slowed) assert.ok(f.said >= 59.5, `60 ms were added inside the drawing, but the frame time says ${f.said} ms`);
  if (r.timer) { assert.ok(r.chip.real === null || r.chip.real >= 0 && r.chip.real < 5000, 'time on the chip ' + r.chip.real); near(r.chip.known, 7.25, 1e-6, 'the timer said 7,250,000 ns, in ms'); near(r.chip.broken, 7.25, 1e-6, 'a time the driver calls disjoint must not be shown'); } else assert.equal(r.end.gpuMs, null);
  assert.deepEqual([r.real.said.draws, r.real.said.triangles], [3, 36]);
  // A picture may take more than one pass over the things (a depth pass, for example), but always the three whole things
  const passes = r.real.calls / 3; assert.ok(passes >= 1 && passes <= 4 && Number.isInteger(passes) && r.real.tris === 36 * passes, `WebGL was given ${r.real.calls} draw calls and ${r.real.tris} triangles for three boxes`);
  assert.equal(r.a.triangles, 36, 'three boxes of 12 triangles'); assert.equal(r.a.draws, 3, 'three things, three draw calls');
  near(r.pic.bytes - r.a.bytes, 512 * 512 * 4 * 4 / 3, 512 * 512 * .06, 'bytes of a 512 x 512 picture with its smaller levels');
  const least = r.ball.pos * 12 + r.ball.idx * 2, grown = r.big.bytes - r.a.bytes; assert.ok(grown >= least && grown <= r.ball.pos * 64 + r.ball.idx * 8, `a ball of ${r.ball.pos} corners and ${r.ball.idx} indices added ${grown} bytes, at least ${least} are needed`);
  assert.equal(r.big.triangles, 36 + r.ball.idx / 3); assert.equal(r.again.bytes, r.a.bytes, 'the memory of removed things comes back'); assert.equal(r.gone.bytes, 0, 'dispose gives everything back'); assert.ok(r.made > 5, 'the witness saw nothing being made'); assert.deepEqual(r.left, [], 'made in WebGL and never freed by dispose');
}));

test('loss: the renderer says so, comes back and shows the same scene', async () => using([], async (b) => {
  const p = await b.page();
  const r = await p.js(`(async()=>{const x=t.open();t.show();const a=t.grab(),hit=x.r.pick(98,100),bytes=x.r.stats().bytes,objects=x.r.stats().objects;await t.lose();
    const away={really:x.c.getContext('webgl2').isContextLost(),lost:x.r.isLost(),stats:x.r.stats().lost,drew:x.r.render(t.camera,t.opts),pick:x.r.pick(98,100),pixel:x.r.readPixel(98,100),shot:x.r.capture({w:20,h:20})};await t.back();
    const b=t.grab(),hit2=x.r.pick(98,100);return{a:t.see(a.d),b:t.see(b.d),far:t.far(a.d,b.d),away,hit,hit2,lost:x.r.isLost(),heard:x.heard,bytes,bytes2:x.r.stats().bytes,objects,objects2:x.r.stats().objects,cap:x.r.capabilities().backend,errors:t.errors,err:x.c.getContext('webgl2').getError()}})()`);
  whole(r.a, 'before'); const { pick, ...away } = r.away; assert.deepEqual(away, { really: true, lost: true, stats: true, drew: false, pixel: null, shot: null }, 'while the chip is away'); assert.ok(pick === null || pick.object === 'left', 'picking while the chip is away may say nothing, but nothing wrong');
  assert.equal(r.lost, false); assert.deepEqual(r.heard, ['lost', 'restored']); whole(r.b, 'after'); assert.ok(r.far.most <= 4 && r.far.mean < .5, 'the picture changed: ' + JSON.stringify(r.far));
  assert.equal(r.hit?.object, 'left'); assert.equal(r.hit2?.object, 'left', 'picking after recovery'); assert.equal(r.hit2.face, r.hit.face); near(r.bytes2, r.bytes, r.bytes * .02, 'memory after recovery'); near(r.objects2, r.objects, 2, 'things on the chip after recovery');
  assert.equal(r.cap, 'WebGL2'); assert.equal(r.err, 0); assert.deepEqual(r.errors, []);
}));

test('loss: a scene changed while the chip is away is the one that comes back, also after five losses', async () => using([], async (b) => {
  const p = await b.page('', WITNESS);
  const r = await p.js(`(async()=>{const x=t.open();t.show();const start=x.r.stats().objects,held=w.live.size;await t.lose();const items=t.items();items[0].mat='blue';let said='';try{x.r.setScene(items,t.mats,{pic:t.pic},t.env)}catch(e){said=e.message}await t.back();const a=t.see(t.grab().d);
    for(let i=0;i<4;i++){await t.lose();await t.back()}const b=t.see(t.grab().d);return{said,a,b,start,held,held2:w.live.size,end:x.r.stats().objects,heard:x.heard.length,errors:t.errors}})()`);
  assert.equal(r.said, '', 'setScene during the loss'); for (const [s, what] of [[r.a, 'after one loss'], [r.b, 'after five losses']]) { placed(s.blue, LEFT, what + ': the cube made blue meanwhile'); placed(s.green, RIGHT, what + ': green cube'); assert.equal(s.red.n, 0, what + ': the old red is still there'); }
  assert.equal(r.heard, 10); near(r.end, r.start, 2, 'things on the chip after five losses'); assert.ok(r.held > 5); near(r.held2, r.held, 2, 'things WebGL really holds after five losses'); assert.deepEqual(r.errors, []);
}));

test('loss: surroundings and texture are rebuilt too', async () => using([], async (b) => {
  const p = await b.page();
  const r = await p.js(`(async()=>{const x=t.open(),o={...t.opts,skybox:true};x.r.setScene(t.items(),t.mats,{pic:t.pic},{...t.env,cube:t.cube});const a=t.grab(x,o);await t.lose();await t.back();const b=t.grab(x,o);return{corner:t.at(a.d,3,3),far:t.far(a.d,b.d)}})()`);
  assert.ok(Math.max(...r.corner) > 5, 'no surroundings in the picture before the loss'); assert.ok(r.far.most <= 6 && r.far.mean < .75, 'the picture changed: ' + JSON.stringify(r.far));
}));

// ---- The workspace, used as a person would
const byText = (s, w) => `[...document.querySelectorAll(${JSON.stringify(s)})].find(e=>e.textContent.trim()===${JSON.stringify(w)}&&e.getClientRects().length)`;
const settle = async (p) => { await p.until(`(()=>{const c=document.querySelector('.sc-canvas');return c&&c.width>50})()`, 'the 3D picture'); await wait(2500); };
const measures = async (p) => { await p.click('document.querySelector("[role=tab][data-k=tools]")', 'Tools'); await p.click('document.querySelector("[data-k=tooladvanced]")', 'Advanced'); return () => p.js('document.getElementById("sc-panel").innerText'); };
// How well the outlines of two pictures lie on each other, whatever their colours and light: 1 the same, 0 nothing in common
const outlines = ({ w, h, grey }) => { const W = w >> 2, H = h >> 2, c = new Float32Array(W * H), out = []; for (let y = 0; y < H * 4; y++) for (let x = 0; x < W * 4; x++) c[(y >> 2) * W + (x >> 2)] += grey[y * w + x] / 16; for (let y = 1; y < H - 1; y++) for (let x = 1; x < W - 1; x++) { const i = y * W + x; out.push(Math.min(30, Math.hypot(c[i + 1] - c[i - 1], c[i + W] - c[i - W]))); } return out; };
const alike = (a, b) => { assert.deepEqual([a.w, a.h], [b.w, b.h], 'the picture has another size'); const p = outlines(a), q = outlines(b), n = p.length, mean = (g) => g.reduce((s, x) => s + x, 0) / n, P = mean(p), Q = mean(q); let s = 0, u = 0, v = 0; for (let i = 0; i < n; i++) { const x = p[i] - P, y = q[i] - Q; s += x * y; u += x * x; v += y * y; } return s / (Math.sqrt(u * v) || 1); };
const mirrored = (a) => ({ ...a, grey: a.grey.map((_, i) => a.grey[i - i % a.w + a.w - 1 - i % a.w]) }), moved = (a, d) => ({ ...a, grey: a.grey.map((_, i) => a.grey[i - i % a.w + (i % a.w + d) % a.w]) });
// The same scene from the same place: the outlines agree, and clearly better than with the picture mirrored or 24 pixels aside
const sameView = (a, b, what) => { const k = [b, mirrored(b), moved(b, 24)].map((x) => alike(a, x)); assert.ok(k[0] > .7 && k[0] > Math.max(k[1], k[2]) + .1, `${what} does not show the same scene from the same place: likeness ${k[0].toFixed(2)}, mirrored ${k[1].toFixed(2)}, moved aside ${k[2].toFixed(2)}`); return k; };
const press = async (p, key, code, n) => { await p.cmd('Input.dispatchKeyEvent', { type: 'keyDown', key, code, windowsVirtualKeyCode: n, ...(key.length === 1 ? { text: key } : {}) }); await p.cmd('Input.dispatchKeyEvent', { type: 'keyUp', key, code, windowsVirtualKeyCode: n }); };
const hideFirst = async (p) => { await p.click('document.querySelector(".sc-tree .sc-row")', 'the first thing in the list'); await press(p, 'h', 'KeyH', 72); };
const AWAY = "document.querySelector('.sc-canvas').getContext('webgl2').isContextLost()", SAID = `document.getElementById('root').innerText.split('\\n').map(x=>x.trim()).filter(Boolean)`;
const line = (text, name) => { const m = new RegExp(name + '\\s+([^\\n]+)').exec(text); assert.ok(m, `"${name}" is not shown in: ${text.slice(0, 500)}`); return m[1]; };

test('workspace: backend, frame time and memory can be reached and read', async () => using([], async (b) => {
  const p = await b.page('?ui', WITNESS); await settle(p); const read = await measures(p);
  const c = await p.js(`(()=>{const v=document.querySelector('.sc-canvas').getBoundingClientRect();return[v.x+v.width/2,v.y+40]})()`); await p.click(byText('label', 'Show them over the picture'), 'the overlay switch'); const eye = () => p.js('JSON.stringify(t.ui.view.camera().eye)'), was = await eye(); await p.js("window.drawn=0;window.times=[];window.during=new Set();const r=t.ui.view.renderer.render;t.ui.view.renderer.render=(...a)=>{drawn++;times.push(performance.now());return r(...a)};window.watch=setInterval(()=>{const m=/Between frames\\s+([^\\n]+)/.exec(document.querySelector('.sc-hud,[class*=diag],[class*=hud]')?.parentElement?.innerText||'');if(m&&drawn>5)during.add(m[1])},40)"); await p.drag(c[0], c[1], 160, 30, 60); const [during, mine] = await p.js("(()=>{clearInterval(watch);const d=times.slice(1).map((x,i)=>x-times[i]).filter(x=>x<200).sort((a,b)=>a-b);return[[...during],d[d.length>>1]]})()"); const drawn = await p.js('drawn'); assert.notEqual(await eye(), was, 'the drag did not turn the view'); assert.ok(drawn >= 10, 'only ' + drawn + ' pictures were drawn during the drag'); await wait(900);
  const over = await p.js(`[...document.querySelectorAll('.sc-hud,[class*=diag],[class*=hud]')].map(e=>e.innerText).join('\\n')`); await p.click(byText('button', 'Measure again'), 'Measure again'); const text = await read();
  assert.match(line(text, 'Drawn by'), /WebGL2/); assert.match(line(text, 'Kind'), /software|graphics chip|does not say/); assert.match(line(text, 'Work to draw'), /^\d+(\.\d+)? ms/); assert.match(line(text, 'On the chip'), /ms|not measured/); assert.match(line(text, 'Graphics memory'), /^[1-9][\d.,]*\s*(kB|KB|MB|GB|bytes)/i); assert.match(over, /WebGL2/, 'the overlay does not name the backend'); assert.match(over, /\d ms/, 'the overlay has no frame time');
  assert.deepEqual(await p.js('t.errors'), []);
  assert.match(line(text, 'Between frames'), /^\d+(\.\d+)? ms/, `${drawn} pictures were drawn during a drag of about a second, ${mine?.toFixed(1)} ms apart by my own clock, but no time between frames is shown; during the drag the overlay said: ${during.join(' / ') || 'nothing'}`); { const said = parseFloat(line(text, 'Between frames')); assert.ok(said > mine / 2 && said < mine * 2, `time between frames ${said} ms, by my own clock ${mine} ms`); }
}));

test('workspace: the frame time shown is measured, not made up', async () => using([], async (b) => {
  const p = await b.page('?ui', WITNESS); await settle(p); const read = await measures(p), ms = async () => { await p.click(byText('button', 'Measure again'), 'Measure again'); return parseFloat(line(await read(), 'Work to draw')); };
  // From now on every picture takes 80 ms longer, inside WebGL
  await p.js("(()=>{window.drawn=0;const v=t.ui.view.renderer,r=v.render;v.render=(...a)=>{w.slow=80;drawn++;return r(...a)};document.querySelector('.sc-canvas').focus()})()"); await press(p, 'ArrowLeft', 'ArrowLeft', 37); await p.until('drawn>0', 'a picture after an arrow key', 5000); await wait(1500);
  const slow = await ms(); assert.ok(slow >= 79.5, `every picture takes at least 80 ms, but "Work to draw" says ${slow} ms`);
}));

test('workspace: loss and return keep the scene, an edit made meanwhile and its undo', async () => using([], async (b) => {
  const p = await b.page('?ui'); await settle(p); const before = await p.look(), start = await p.js('t.text()'), words = await p.js(SAID); assert.ok(spread(before) > 5, 'there is no picture to begin with');
  await p.js(`(()=>{window.x=document.querySelector('.sc-canvas').getContext('webgl2').getExtension('WEBGL_lose_context');x.loseContext()})()`); await wait(500);
  assert.equal(await p.js(AWAY), true, 'the chip was not really lost'); const fresh = (await p.js(SAID)).filter((x) => !words.includes(x)).join(' | '); assert.match(fresh, /graphics|picture/i, 'nothing new is said about the loss, only: ' + fresh); assert.equal(await p.js('t.text()'), start, 'the scene changed with the loss');
  // Hide the first thing in the list with its key, H, while the chip is away
  await hideFirst(p); await wait(300);
  const edited = await p.js('t.text()'); assert.notEqual(edited, start, 'editing did not work during the loss');
  await p.js('x.restoreContext()'); await wait(3000); assert.equal(await p.js(AWAY), false, 'the chip did not come back'); assert.equal(await p.js('t.text()'), edited, 'the edit was lost with the return'); const hidden = await p.look(); assert.ok(apart(before, hidden) > 1, 'the hidden thing is still in the picture after the return');
  await p.click('document.querySelector("[data-k=undo]")', 'Undo'); await press(p, 'Escape', 'Escape', 27); await wait(8000);
  assert.equal(await p.js('t.text()'), start, 'undo after the return'); const d = apart(before, await p.look()); const gap = apart(before, hidden); assert.ok(d < .5 && d < gap / 4, `the picture after loss, return and undo differs by ${d.toFixed(2)} of 255 on average; hiding one thing alone makes ${gap.toFixed(2)}`); assert.deepEqual(await p.js('t.errors'), []);
}));

test('workspace: the real graphics process is ended, and the picture returns', async () => using([], async (b) => {
  const p = await b.page('?ui'); await settle(p); const before = await p.look(), start = await p.js('t.text()'); await p.js(`(()=>{const c=document.querySelector('.sc-canvas');window.gone=0;c.addEventListener('webglcontextlost',()=>gone++)})()`);
  await b.send('Browser.crashGpuProcess').catch(() => {}); await p.until('gone>0', 'the loss after the graphics process ended', 15000); await wait(12000);
  const now = await p.look(), d = now && apart(before, now); assert.equal(await p.js('t.text()'), start, 'the scene changed'); assert.ok(now && spread(now) > spread(before) * .5, `no picture 12 s later: contrast ${now && spread(now).toFixed(1)}, before ${spread(before).toFixed(1)}`); assert.equal(await p.js(AWAY), false, 'the picture is there but the chip is not');
  // The picture must be alive, not a kept photograph: hiding a thing changes it, and by more than the return did
  await hideFirst(p); await wait(1500); const gap = apart(now, await p.look()); assert.ok(gap > 1, 'the picture no longer follows the scene'); assert.ok(d < .5 && d < gap / 4, `another picture came back, ${d.toFixed(2)} of 255 apart; hiding one thing alone makes ${gap.toFixed(2)}`); assert.deepEqual(await p.js('t.errors'), []);
}));

test('workspace: when the chip never returns, a simpler picture takes over', async () => using([], async (b) => {
  const p = await b.page('?ui'); await settle(p); const before = await p.look(), start = await p.js('t.text()'), read = await measures(p); assert.match(line(await read(), 'Drawn by'), /WebGL2/);
  await p.js(`document.querySelector('.sc-canvas').getContext('webgl2').getExtension('WEBGL_lose_context').loseContext()`); await wait(20000);
  assert.equal(await p.js('t.text()'), start, 'the scene changed'); const now = await p.look(), a = spread(before), z = now ? spread(now) : 0, told = await p.js(`[...document.querySelectorAll('.sc-toast,.sc-hud,[role=status],[role=alert]')].filter(e=>e.getClientRects().length).map(e=>e.innerText).join(' | ')`); assert.ok(z > a * .4, `20 s after a loss without return there is neither recovery nor fallback: contrast of the picture ${z.toFixed(1)}, before ${a.toFixed(1)}. Still said to the person: "${told}"; Drawn by: ${line(await read(), 'Drawn by')}`);
  // Whatever took over must follow the scene and be named truthfully
  const away = await p.js(`(()=>{const g=document.querySelector('.sc-canvas').getContext('webgl2');return!g||g.isContextLost()})()`); await p.click(byText('button', 'Measure again'), 'Measure again'); assert.match(line(await read(), 'Drawn by'), away ? /2D/ : /WebGL2/); sameView(before, now, 'the picture that took over');
  await hideFirst(p); await wait(1500); assert.notEqual(await p.js('t.text()'), start, 'editing after the loss'); assert.ok(apart(now, await p.look()) > 1, 'the picture that took over does not follow an edit'); assert.deepEqual(await p.js('t.errors'), []);
}));

test('workspace: without WebGL the simple picture is chosen, named, drawn and editable', async () => { let full, words; await using([], async (b) => { const p = await b.page('?ui'); await settle(p); full = await p.look(); words = await p.js(`document.getElementById('root').innerText`); }); assert.doesNotMatch(words, /simple picture/i, 'the full picture is called simple'); await using(['--disable-3d-apis'], async (b) => {
  const p = await b.page('?ui'); await settle(p); assert.equal(await p.js(`!document.createElement('canvas').getContext('webgl2')`), true, 'Chrome still offers WebGL2, so this proves nothing');
  const pic = await p.look(); assert.ok(pic && spread(pic) > 5, 'no picture without WebGL'); sameView(full, pic, 'the simple picture'); const start = await p.js('t.text()'), read = await measures(p), text = await read(); assert.match(line(text, 'Drawn by'), /2D/); assert.match(line(text, 'Kind'), /software/); assert.match(line(text, 'On the chip'), /not measured/); assert.match(line(text, 'Work to draw'), /^\d+(\.\d+)? ms/);
  assert.match(await p.js('document.getElementById("root").innerText'), /simple picture/i, 'the person is not told that this is the simple picture');
  await hideFirst(p); await wait(1200);
  assert.notEqual(await p.js('t.text()'), start, 'editing without WebGL'); assert.ok(apart(pic, await p.look()) > 1, 'the edit is not in the simple picture'); assert.deepEqual(await p.js('t.errors'), []);
}); });

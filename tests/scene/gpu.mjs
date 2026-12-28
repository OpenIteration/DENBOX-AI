// Runs tests/scene/gpu.html on a real graphics chip without a window: node tests/scene/gpu.mjs [check|shots|scene] [name]
// Headless Chrome, a profile of its own in a temporary folder, a server on this machine only, a strict policy without eval and blobs.
import { spawn } from 'node:child_process'; import { createServer } from 'node:http'; import { mkdtemp, readFile, rm, writeFile, mkdir } from 'node:fs/promises'; import { tmpdir } from 'node:os'; import { join, resolve, extname } from 'node:path'; import { deflateSync } from 'node:zlib';
const root = resolve(import.meta.dirname, '../..'), types = { '.html': 'text/html', '.mjs': 'text/javascript', '.css': 'text/css' };
export const POLICY = "default-src 'none'; script-src 'self'; style-src 'self'; img-src data:; connect-src 'none'";
export async function serve() {
  const s = createServer(async (q, a) => { const f = resolve(root, '.' + decodeURIComponent(new URL(q.url, 'http://x').pathname)); try { if (!/^\/(scene|tests\/scene)\//.test(f.slice(root.length)) || !types[extname(f)]) throw 0; const b = await readFile(f); a.writeHead(200, { 'content-type': types[extname(f)], 'content-security-policy': POLICY, 'cache-control': 'no-store' }); a.end(b); } catch { a.writeHead(404); a.end(); } });
  await new Promise((f) => s.listen(0, '127.0.0.1', f)); return { url: `http://127.0.0.1:${s.address().port}/tests/scene/gpu.html`, stop: () => { s.closeAllConnections(); s.close(); } };
}
export async function chrome(url, flags = []) {
  const home = await mkdtemp(join(tmpdir(), 'denbox-gpu-')), p = spawn(process.env.CHROME || '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', ['--headless=new', '--use-mock-keychain', '--password-store=basic', `--user-data-dir=${home}`, '--remote-debugging-port=0', '--no-first-run', '--no-default-browser-check', '--use-mock-keychain', '--password-store=basic', '--disable-background-networking', '--disable-sync', '--disable-extensions', '--window-size=1000,800', ...flags, 'about:blank'], { stdio: ['ignore', 'ignore', 'pipe'] });
  const stop = async () => { if (p.exitCode === null) { const gone = new Promise((f) => p.once('exit', f)); p.kill('SIGTERM'); await Promise.race([gone, new Promise((f) => setTimeout(f, 4000))]); if (p.exitCode === null && p.signalCode === null) p.kill('SIGKILL'); } await rm(home, { recursive: true, force: true, maxRetries: 5, retryDelay: 200 }); };
  try {
    const ws = await new Promise((ok, no) => { let t = ''; const late = setTimeout(() => no(new Error('Chrome did not start: ' + t)), 20000); p.stderr.on('data', (d) => { t += d; const m = /ws:\/\/\S+/.exec(t); if (m) { clearTimeout(late); ok(m[0]); } }); p.once('exit', () => no(new Error('Chrome ended: ' + t))); });
    const at = `http://${new URL(ws).host}`, tab = (await (await fetch(at + '/json/list')).json()).find((x) => x.type === 'page'), sock = new WebSocket(tab.webSocketDebuggerUrl); await new Promise((f, g) => { sock.onopen = f; sock.onerror = g; });
    let id = 0; const wait = new Map(), said = []; sock.onmessage = (e) => { const m = JSON.parse(e.data); if (m.id) { wait.get(m.id)?.(m); wait.delete(m.id); } else if (m.method === 'Runtime.exceptionThrown') said.push(m.params.exceptionDetails.exception?.description || m.params.exceptionDetails.text); else if (m.method === 'Log.entryAdded' && m.params.entry.level === 'error') said.push(m.params.entry.text + ' ' + (m.params.entry.url || '')); else if (m.method === 'Runtime.consoleAPICalled') said.push(m.params.args.map((x) => x.value ?? x.description).join(' ')); };
    const send = (method, params = {}) => new Promise((f) => { wait.set(++id, f); sock.send(JSON.stringify({ id, method, params })); });
    const js = async (code) => { const m = await send('Runtime.evaluate', { expression: code, awaitPromise: true, returnByValue: true }); if (m.error || m.result.exceptionDetails) throw new Error((m.error?.message || m.result.exceptionDetails.exception?.description || m.result.exceptionDetails.text) + '\n' + said.join('\n')); return m.result.result.value; };
    await send('Runtime.enable'); await send('Log.enable'); await send('Page.enable'); await send('Page.navigate', { url }); const end = Date.now() + 20000; while (!(await js('!!globalThis.gpu').catch(() => false))) { if (Date.now() > end) throw new Error('The page did not start: ' + said.join('\n')); await new Promise((f) => setTimeout(f, 50)); }
    return { js, send, said, stop: async () => { sock.close(); await stop(); } };
  } catch (e) { await stop(); throw e; }
}
const table = Array.from({ length: 256 }, (_, n) => { for (let k = 0; k < 8; k++) n = n & 1 ? 0xedb88320 ^ n >>> 1 : n >>> 1; return n >>> 0; }), crc = (b) => { let c = ~0; for (const x of b) c = table[(c ^ x) & 255] ^ c >>> 8; return ~c >>> 0; };
export function png(w, h, rgba) { const raw = Buffer.alloc((w * 4 + 1) * h); for (let y = 0; y < h; y++) Buffer.from(rgba.buffer, rgba.byteOffset + y * w * 4, w * 4).copy(raw, y * (w * 4 + 1) + 1); const part = (n, d) => { const b = Buffer.concat([Buffer.from(n), d]), o = Buffer.alloc(b.length + 8); o.writeUInt32BE(d.length); b.copy(o, 4); o.writeUInt32BE(crc(b), b.length + 4); return o; }, head = Buffer.alloc(13); head.writeUInt32BE(w); head.writeUInt32BE(h, 4); head.set([8, 6, 0, 0, 0], 8); return Buffer.concat([Buffer.from([137, 80, 78, 71, 13, 10, 26, 10]), part('IHDR', head), part('IDAT', deflateSync(raw)), part('IEND', Buffer.alloc(0))]); }
if (process.argv[1] === import.meta.filename && process.argv[2] === 'serve') { const s = await serve(); console.log(s.url); process.stdin.resume(); process.stdin.on('end', () => { s.stop(); process.exit(); }); }
else if (process.argv[1] === import.meta.filename) {
  const [what = 'check', name = ''] = process.argv.slice(2); if (what !== 'check' && !process.env.OUT) { console.error('Say where the pictures go: OUT=folder node tests/scene/gpu.mjs ' + what); process.exit(2); }
  const s = await serve(), b = await chrome(s.url).catch((e) => { s.stop(); throw e; });
  try {
    console.log(JSON.stringify(await b.js('gpu.info()')));
    if (what === 'check') { const r = await b.js(`gpu.check(${JSON.stringify(name)})`); for (const x of r) console.log(x.ok ? 'ok  ' : 'FAIL', x.name, x.note); if (r.some((x) => !x.ok)) process.exitCode = 1; }
    else { const out = resolve(process.env.OUT); await mkdir(out, { recursive: true }); for (const n of await b.js(`gpu.shots(${JSON.stringify(name)})`)) { const r = await b.js(`gpu.shot(${JSON.stringify(n)})`); await writeFile(join(out, n + '.png'), png(r.w, r.h, Buffer.from(r.data, 'base64'))); console.log(n, r.note); } }
    if (b.said.length) console.log('page said:', b.said.join('\n'));
  } finally { await b.stop(); s.stop(); }
}

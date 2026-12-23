// Opens every state of states.json in every look, measures it and, if wanted, takes a picture.
//   WEB_TOOLS=<folder with playwright> node shoot.mjs app <folder with page.html and chats.json> <out.json> [folder for pictures]
//   WEB_TOOLS=<folder with playwright> node shoot.mjs web <folder of the built site>             <out.json> [folder for pictures]
// ENGINE=webkit (usual, what the Mac app uses) or chromium (what the Windows app uses; Google Chrome must be installed).
// COMMIT=... is written into the result: what was measured. FONT=Verdana (or another one that is installed) draws every letter in that font, to see what compare.py makes of it.
// playwright is only for looking. It is no part of the app, and nothing here asks the internet for anything.
import { createRequire } from 'node:module';
import { createServer } from 'node:http';
import { mkdirSync, readFileSync, existsSync, statSync, writeFileSync } from 'node:fs';
import path from 'node:path';

const [side, given, out, pictures] = process.argv.slice(2), engine = process.env.ENGINE ?? 'webkit', font = process.env.FONT;
if (!['app', 'web'].includes(side) || !given || !out || !['webkit', 'chromium'].includes(engine)) { console.error('See the first lines of shoot.mjs.'); process.exit(2); }
const here = (f) => readFileSync(new URL(f, import.meta.url), 'utf8');
const req = createRequire(process.env.WEB_TOOLS ? path.join(path.resolve(process.env.WEB_TOOLS), 'x.js') : import.meta.url);
const { sizes, looks, states } = JSON.parse(here('states.json')), measure = here('measure.js').replace(/^\/\/.*$/gm, '').trim();
if (pictures) mkdirSync(pictures, { recursive: true });

// The site stands in a folder of its own name on GitHub Pages. That folder is the start of every address here too.
const TYPES = { html: 'text/html; charset=utf-8', css: 'text/css', svg: 'image/svg+xml', js: 'text/javascript', mjs: 'text/javascript', json: 'application/json', webp: 'image/webp', png: 'image/png', woff2: 'font/woff2' };
const top = path.resolve(given), base = side === 'web' ? `/${path.basename(top)}/` : '/';
const server = createServer((q, r) => {
  const name = path.normalize(decodeURIComponent(new URL(q.url, 'http://x').pathname)); let file = path.join(top, name.startsWith(base) ? name.slice(base.length) : 'x/x'), status = 200;
  if (!(file + path.sep).startsWith(top + path.sep)) return r.writeHead(403).end();
  if (existsSync(file) && statSync(file).isDirectory()) file = path.join(file, 'index.html');
  if (!existsSync(file)) { status = 404; file = path.join(top, '404.html'); }
  if (!existsSync(file)) return r.writeHead(404).end();
  r.writeHead(status, { 'content-type': TYPES[path.extname(file).slice(1)] ?? 'application/octet-stream' }).end(readFileSync(file));
});
await new Promise((ok) => server.listen(0, '127.0.0.1', ok));
const site = `http://127.0.0.1:${server.address().port}`;

// Stands where the app's own process is: it answers with what chats.json holds, and says nothing to anything else.
const pretend = ([packet, size]) => {
  const say = (v) => setTimeout(() => window.receive(v)), back = (x, ok) => say({ dev: { id: x.id, ok } });
  const answer = (text) => {
    const x = JSON.parse(text);
    if (x.action === 'load') say({ ...packet, prefs: { ...packet.prefs, theme: 'System', size, 'setup.done': '1' } });
    if (x.action === 'find') say({ hits: [], matches: [], term: x.term, request: x.request });
    if (x.action === 'models' && x.op === 'list') back(x, { active: { runtime: 'local', repo: 'made-up/Small model' }, models: [], rows: [] });
    if (x.action === 'agent' && x.op === 'view') back(x, { runs: [], live: null, repeats: [], keep: null });
    if (x.action === 'about') say({ about: { version: '0', folder: 'made-up folder', stored: [['Chats', 120000], ['Files', 3400000]], model: { id: 'made-up/Small model', bytes: 1e9 }, packs: [] } });
  };
  Object.defineProperty(window, 'webkit', { value: { messageHandlers: { bridge: { postMessage: answer } } } });
};
const chats = side === 'app' ? JSON.parse(readFileSync(path.join(top, 'chats.json'), 'utf8')) : null;
const browser = await req('playwright')[engine].launch(engine === 'chromium' ? { channel: 'chrome' } : {});
const made = path.join(top, 'build.json'), of = process.env.COMMIT ?? (existsSync(made) ? JSON.parse(readFileSync(made, 'utf8')).commit : null);
const result = { side, engine, states: {} }, wrong = [];
for (const [state, s] of Object.entries(states)) for (const [look, l] of Object.entries(looks)) {
  const [width, height] = sizes[side][l.size], label = `${state} ${look}`;
  const context = await browser.newContext({ bypassCSP: !!font, viewport: { width, height }, colorScheme: l.scheme, reducedMotion: l.motion === 'reduced' ? 'reduce' : 'no-preference' });
  const page = await context.newPage();
  page.on('pageerror', (e) => wrong.push(`${label}: ${e.message}`));
  await page.route('**/*', (r) => r.request().url().startsWith(site) ? r.continue() : (wrong.push(`${label}: asked for ${r.request().url()}`), r.abort()));
  if (side === 'app') {
    await page.addInitScript(pretend, [chats[s.app.chat], String(16 * l.text / 100)]);
    await page.goto(site + '/page.html'); await page.waitForFunction("all.length&&document.querySelector('#thread').children.length");
    if (s.app.then) await page.evaluate(s.app.then);
  } else {
    await page.goto(site + base + s.web.at);
    await page.evaluate((p) => { document.documentElement.style.fontSize = p + '%'; }, l.text);
  }
  if (font) await page.addStyleTag({ content: `* { font-family: "${font}" !important }` });
  await page.waitForTimeout(500);                       // the search waits 120 ms before it asks, buttons fade for 160 ms
  (result.states[state] ??= {})[look] = await page.evaluate(`(${measure})(${JSON.stringify(s[side].parts)},${JSON.stringify(s.text)})`);
  if (pictures) await page.screenshot({ path: path.join(pictures, `${side}-${engine}-${state}-${look}.png`) });
  await context.close();
}
await browser.close(); server.close();
// One line for each look, so that a change is easy to read in Git.
writeFileSync(out, `{"side": "${side}", "engine": "${engine}", "commit": ${JSON.stringify(of)}, "states": {\n` + Object.entries(result.states).map(([n, a]) => ` "${n}": {\n` + Object.entries(a).map(([k, v]) => `  "${k}": ${JSON.stringify(v)}`).join(',\n') + '}').join(',\n') + '\n}}\n');
for (const w of wrong) console.log('FAIL ' + w);
console.log(`${side} in ${engine}: ${Object.keys(states).length} states in ${Object.keys(looks).length} looks measured, ${wrong.length} errors`);
process.exit(wrong.length ? 1 : 0);

// Runs all the acceptance tests, a few files at a time, and prints how many tests passed and failed in each.
//   node tests/scene/accept/run.mjs            all of them
//   node tests/scene/accept/run.mjs 11 13 27   only these
// JOBS=3 sets how many files run at once, MINUTES=15 how long one file may take, LOG=folder keeps the full output.
import { spawn } from 'node:child_process';
import { mkdirSync, readdirSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';

const here = import.meta.dirname, only = process.argv.slice(2).map((n) => n.padStart(2, '0'));
const above = (name, or) => { const n = Number(process.env[name]); return n > 0 ? n : or; };
const jobs = Math.ceil(above('JOBS', 3)), limit = above('MINUTES', 15) * 60000, log = process.env.LOG;
const all = readdirSync(here).filter((f) => /^\d\d\.test\.mjs$/.test(f)).sort();
const missing = only.filter((n) => !all.includes(n + '.test.mjs'));
if (missing.length) { console.error('No such test: ' + missing.join(', ')); process.exit(2); }
const files = only.length ? all.filter((f) => only.includes(f.slice(0, 2))) : all;
if (log) mkdirSync(log, { recursive: true });

const one = (file) => new Promise((done) => {
  const from = Date.now(), child = spawn(process.execPath, ['--test', '--test-reporter=tap', join(here, file)], { stdio: ['ignore', 'pipe', 'pipe'] });
  let text = '', late = false;
  const timer = setTimeout(() => { late = true; child.kill('SIGTERM'); }, limit);
  child.stdout.on('data', (d) => { text += d; }); child.stderr.on('data', (d) => { text += d; });
  child.on('close', (code) => {
    clearTimeout(timer);
    if (log) writeFileSync(join(log, file.replace('.test.mjs', '.txt')), text);
    const count = (what) => Number(text.match(new RegExp(`^# ${what} (\\d+)$`, 'm'))?.[1] ?? 0);
    const r = { file, pass: count('pass'), fail: count('fail') + count('cancelled'), skip: count('skipped') + count('todo'), secs: Math.round((Date.now() - from) / 1000) };
    r.names = [...text.matchAll(/^\s*not ok \d+ - (.*)$/gm)].map((m) => m[1]);
    r.note = late ? 'stopped, took too long' : code && !r.fail ? 'ended with code ' + code : !(r.pass + r.fail + r.skip) ? 'no tests ran' : '';
    r.bad = !!(late || code || r.fail || r.note);
    done(r);
  });
});

const results = [], queue = [...files];
await Promise.all(Array.from({ length: Math.min(jobs, files.length) }, async () => {
  while (queue.length) { const r = await one(queue.shift()); results.push(r); console.error(`${r.file} done, ${r.pass} passed, ${r.fail} failed`); }
}));
results.sort((a, b) => (a.file < b.file ? -1 : 1));
const row = (a, b, c, d, e, f = '') => console.log(`${a.padEnd(6)}${String(b).padStart(6)}${String(c).padStart(6)}${String(d).padStart(9)}${String(e).padStart(9)}  ${f}`.trimEnd());
const sum = (k) => results.reduce((n, r) => n + r[k], 0);
row('test', 'pass', 'fail', 'skipped', 'seconds');
for (const r of results) row(r.file.slice(0, 2), r.pass, r.fail, r.skip, r.secs, r.note);
row('all', sum('pass'), sum('fail'), sum('skip'), '');
for (const r of results) for (const n of r.names) console.log(`not ok  ${r.file.slice(0, 2)}  ${n}`);
if (results.some((r) => r.bad)) process.exitCode = 1;

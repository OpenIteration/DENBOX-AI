"""A bench for tests of plugins: the real lists, agent and sandbox in a folder of their own, a scripted model and passwords in memory."""
import json, os, pathlib, queue, runpy, shutil, sqlite3, subprocess, sys, tempfile, threading, time
os.environ['DENBOX_NO_KEYCHAIN'] = '1'
M, A, D = (runpy.run_path(n) for n in ('extend.py', 'agent.py', 'devspace.py')); P = pathlib.Path; HERE = P.cwd(); PY = os.path.realpath(sys.executable); Trouble = M['Trouble']
WORKER = '''import json,sys
json.dump(json.loads(sys.stdin.readline()),open("job.json","w"))
for c in json.load(open("script.json")):
    print(json.dumps(dict(call=dict(name=c[0],args=c[1]))),flush=True);line=sys.stdin.readline()
    if not line:sys.exit()
print(json.dumps(dict(answer="finished")),flush=True)
'''


class Vault(dict):
    """Passwords in memory. Nothing here reaches the Keychain."""
    put = dict.__setitem__
    def __bool__(self): return True
    def drop(self, k): self.pop(k, None)
    def find(self, k): return (k in self, None)


class Bench:
    def __init__(self, t):
        self.t = t = P(t).resolve(); self.bad = 0; (t / 'app').mkdir(exist_ok=True); [shutil.copy(f, t / 'app') for f in ('webpage.py', 'flight.py', 'online.py')]; os.chdir(t / 'app'); P('fake.py').write_text(WORKER)
        self.vault, self.go, self.out = Vault(), threading.Event(), queue.Queue(); self.db = sqlite3.connect('h.db', check_same_thread=False)
        self.trash = lambda p: shutil.move(str(p), str(t / ('trash%d' % time.time_ns()))); self.x = M['Extend'](self.db, self.trash, self.vault)
        if self.x.vault is not self.vault: sys.exit('FAIL the test passwords were replaced by the Keychain')
        self.dev = D['Dev'](self.db, self.out.put, self.trash); self.agent = A['Agent'](self.db, self.dev, self.out.put, D['Problem'], command=(sys.executable, '-I', 'fake.py'), extend=self.x, module=M)

    def check(self, name, test):
        try: got = test(); ok = got is True
        except Exception as e: got, ok = '%s: %s' % (type(e).__name__, e), False
        self.bad += not ok; print(('PASS ' if ok else 'FAIL ') + name + ('' if ok else ' | ' + str(got)[:700]), flush=True)

    def refuses(self, f, words):
        try: r = f()
        except (Trouble, D['Problem']) as e: return words in str(e) or str(e)
        return 'went through: %r' % (r,)

    def folder(self, name, files, **manifest):
        """A made-up plugin folder, made anew."""
        g = self.t / 'from' / name; shutil.rmtree(g, ignore_errors=True)
        for f, d in {'.claude-plugin/plugin.json': dict(dict(name=name), **manifest), **files}.items():
            (g / f).parent.mkdir(parents=True, exist_ok=True); (g / f).write_text(d if isinstance(d, str) else json.dumps(d))
        return g

    def open(self, folder): self.dev.open(str(folder)); self.dev.trust()

    def play(self, script, answer=lambda w: True):
        """Runs one task in Agent mode. Returns the steps, what was asked and what the model was offered."""
        P('script.json').write_text(json.dumps(script)); P('job.json').unlink(missing_ok=True); asked, last = [], 0; self.agent.start('a task', 'Agent')
        while True:
            v = self.out.get(timeout=40).get('agent', {})
            if 'ended' in v: run = v['ended'][0]; self.agent.finish(*v['ended']); break
            w = v.get('live', {}).get('waiting')
            if w and w['ask'] != last: last = w['ask']; asked.append(w); self.agent.decide(w['ask'], *(r if isinstance(r := answer(w), tuple) else (r,)))
        return run['steps'], asked, json.loads(P('job.json').read_text())

    def link(self, name): return next((l for l in self.x.links() if l['name'] == name), None)

    def meet(self, name):
        """What the button Connect does."""
        i = self.link(name)['id']; r = self.x.ready(i); c = M['connect'](r, self.go, self.dev.root)
        try: self.x.learned(i, c.tools())
        finally: c.way.close()

    def running(self): return [l for l in subprocess.run(['/bin/ps', '-axo', 'pid=,command='], capture_output=True, text=True).stdout.splitlines() if str(self.t / 'app/plugins') in l]

    def end(self, title):
        self.db.close(); os.chdir(HERE); print('%s %s' % ('PASS' if not self.bad else 'FAIL (%d)' % self.bad, title)); return 1 if self.bad else 0

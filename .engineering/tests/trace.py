"""Started by trace.zsh in a staged folder. Every round opens the app anew, asks the public question of shared/perf/prompts.json once to the end, and once more
to stop it in the middle. The result holds a record in the form of shared/perf (the answers) and beside it, in the same manner, the start of the window and Stop.
All times come from one clock of macOS that every process shares. Every run is kept, also a disturbed one; a middle value is given only where the rules allow it.

What counts as cold: nothing has been read since the computer started. This script does not restart, sleep or empty anything, so it calls a first answer cold
only if the Mac started less than 15 minutes ago and macOS itself says that no page of the model file is in memory. The start of the window is never called cold:
this script runs with the same Python, so its files have been read."""
import ctypes, datetime, hashlib, json, mmap, os, pathlib, re, runpy, statistics, subprocess, sys, threading, time
P = pathlib.Path; out = P(sys.argv[1]); rounds, patience = int(os.environ.get('DENBOX_ROUNDS') or 6), float(os.environ.get('DENBOX_PATIENCE') or 20)
assert not out.exists(), 'The file is there already. Records are never overwritten.'
B = runpy.run_path('bench.py'); C = B['rules'](); perf = runpy.run_path('perf.py'); L = runpy.run_path('llamacpp.py'); hub = runpy.run_path('models.py'); BUSY, SPREAD = C['BUSY'], C['SPREAD']
prompt = next(p for p in C['load']('prompts.json')['prompts'] if p['id'] == 'short'); model = next(P('A').iterdir()).resolve()


def in_memory(path):
    """The share of a file that macOS holds in memory now (mincore). Looking does not read it."""
    size = path.stat().st_size; pages = -(-size // mmap.PAGESIZE); seen = (ctypes.c_char * pages)(); libc = ctypes.CDLL(None, use_errno=True)
    libc.mmap.restype = ctypes.c_void_p; libc.mmap.argtypes = [ctypes.c_void_p, ctypes.c_size_t, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_longlong]
    fd = os.open(path, os.O_RDONLY); at = libc.mmap(None, size, mmap.PROT_READ, mmap.MAP_SHARED, fd, 0); os.close(fd)
    try: return round(sum(b & 1 for b in bytes(seen)) / pages, 3) if libc.mincore(ctypes.c_void_p(at), ctypes.c_size_t(size), seen) == 0 else None
    finally: libc.munmap(ctypes.c_void_p(at), ctypes.c_size_t(size))


def up(): return time.time() - int(re.search(r'sec = (\d+)', subprocess.check_output(['/usr/sbin/sysctl', '-n', 'kern.boottime'], text=True))[1])
readings = []
def look(): r = perf['measure'](); readings.append(r); return B['reading'](r)
def quiet():
    """Waits a while for a quiet Mac. If it stays busy, the run is made all the same and marked."""
    end = time.monotonic() + patience
    while True:
        r = look()
        if time.monotonic() >= end or not disturbed(r, r): return r
        time.sleep(2)
def disturbed(a, b):
    """The faults of the protocol that do not depend on an answer."""
    if any(s[k] is None for s in (a, b) for k in ('cpu_percent', 'memory_pressure', 'swap_mb', 'mains')): return ['unmeasured']
    return [w for w, yes in (('other_load', any(max(s['cpu_percent'], s['gpu_percent'] or 0) > BUSY for s in (a, b))), ('memory', {a['memory_pressure'], b['memory_pressure']} != {'normal'} or b['swap_mb'] - a['swap_mb'] > C['SWAP_MB']),
                             ('heat', {a['heat'], b['heat']} - {'normal', None}), ('power', a['mains'] != b['mains'])) if yes]
def told(runs, key):
    """Lowest, highest, and the middle only if at least five good runs lie close enough together."""
    v = [r[key] for r in runs if not r['why'] and r[key] is not None]; mid = statistics.median(v) if v else 0; far = v and (max(v) - min(v)) > SPREAD * mid
    return dict(good_runs=len(v), lowest=min(v, default=None), highest=max(v, default=None), median=mid if len(v) >= C['REPEATS']['warm'] and not far else None, no_median_because=None if len(v) >= 5 and not far else 'too_few' if len(v) < 5 else 'unsteady')


# ---- the staged app: the same code, with marks
def swap(f, a, b):
    s = P(f).read_text(); assert s.count(a) == 1, (f, a); P(f).unlink(); P(f).write_text(s.replace(a, b))
NOTE = "open('marks','a').write('%s %%f %%s\\n'%%(time.monotonic(),%s))"
swap('worker4.py', "loaded=round(time.monotonic()-began,1)\n", "loaded=round(time.monotonic()-began,1);" + NOTE % ('loaded', "json.dumps(dict(load=time.monotonic()-began,layers=getattr(m,'layers',None),context=getattr(m,'context',0),pid=getattr(m,'pid',0)))") + "\n")
swap('worker4.py', "   out+=r.text\n", "   out+=r.text\n   if r.text:\n    if not stats.get('begun'):stats['begun']=1;" + NOTE % ('first', "''") + "\n    ended['last']=time.monotonic()\n")
swap('worker4.py', "  if chat:stats.update(tokens=n,", "  if chat:" + NOTE % ('wrote', "json.dumps(dict(last=ended['last'],tokens=n,prompt=r.prompt_tokens,cached=r.cached,cut=bool(r.cut),limit=limit))") + ";stats.pop('begun',0);stats.update(tokens=n,")
swap('llamacpp.py', "'--log-verbosity', '3')", "'--log-verbosity', '4')")   # then the engine says how much of the model is on the graphics chip
swap('stageapp.py', "  if action=='error':\n   print(x['text'],flush=True);return\n", "  if action=='error':\n   print(x['text'],'@',time.monotonic(),flush=True);return\n")
swap('stageapp.py', "from PyObjCTools import MachSignals\n", "from PyObjCTools import MachSignals\ndef driver():\n for l in sys.stdin:AppHelper.callAfter(view.evaluateJavaScript_completionHandler_,'window.goOn='+l.strip(),None)\nthreading.Thread(target=driver,daemon=True).start()\n")
key = hub['import_folder'](str(model.parent), dict(lm=set(), vlm=set(), gguf=True)); hub['update'](key, state='READY'); hub['set_active'](key); entry = dict(hub['installed']()[key], key=key)
S = runpy.run_path('store.py')['Store'](); S.setting('setup.done', '1'); S.db.close()

uptime, before = up(), max(in_memory(model), in_memory(P(os.environ['DENBOX_GGUF']))); cold = uptime < 900 and before == 0
at = datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%MZ')
digest = lambda: hashlib.file_digest(open(model, 'rb'), 'sha256').hexdigest()
sha = None if cold else digest()   # reads the whole file: from here on no answer is a cold one
runs, starts, stops, facts, shares = [], [], [], {}, []


def family(pid):
    rows = [l.split(None, 2) for l in subprocess.run(['/bin/ps', '-axo', 'pid=,ppid=,command='], capture_output=True, text=True).stdout.splitlines()]; got, new = [], [str(pid)]
    while new: here = new.pop(); kids = [r for r in rows if r[1] == here]; got += kids; new += [r[0] for r in kids]
    return got
class App:
    def __init__(self):
        P('marks').write_text(''); self.began = time.monotonic(); self.p = subprocess.Popen([sys.executable, '-IB', 'stageapp.py', 'trace.html', prompt['text']], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=open('err.log', 'a'), text=True); self.clock = threading.Timer(110, self.p.kill); self.clock.start()
    def mark(self, name):
        for l in self.p.stdout:
            if l.startswith('MARK ' + name): word, _, t = l.rpartition('@'); return float(t), word
            if l.startswith('BROKEN'): break
        raise RuntimeError('no mark ' + name + ': ' + P('err.log').read_text()[-600:])
    def go(self, n): self.p.stdin.write('%d\n' % n); self.p.stdin.flush()
    def end(self): self.clock.cancel(); self.p.stdin.close(); self.p.stdout.read(); self.p.wait(20); self.p.stdout.close()
marks = lambda: {l.split(' ', 2)[0]: (float(l.split(' ', 2)[1]), l.split(' ', 2)[2]) for l in P('marks').read_text().splitlines()}
ms = lambda a, b: round((b - a) * 1000)


for n in range(1, rounds + 1):
    a = quiet(); app = App(); wrong = None
    try:
        usable = app.mark('usable')[0]; b = look(); starts.append(dict(n=n, usable_ms=ms(app.began, usable), before=a, after=b, why=disturbed(a, b)))
        a = quiet(); shares.append(in_memory(model)); most = [0, 0]; over = threading.Event()
        def watch():
            while not over.wait(.05):
                if v := marks().get('loaded'): most[1] = json.loads(v[1])['pid']; most[0] = max(most[0], L['footprint'](most[1]))
        w = threading.Thread(target=watch); w.start(); app.go(1); sent = app.mark('send')[0]; text = app.mark('text')[0]; app.mark('answered'); over.set(); w.join(); b = look(); m = marks()
        f = json.loads(m['loaded'][1]); v = json.loads(m['wrote'][1]); facts = dict(f, **v); first, last = m['first'][0], v['last']; kind = 'cold' if cold and n == 1 else 'warm'
        r = dict(n=n, kind=kind, read_before=kind != 'cold', ms=dict(load=max(1, round(f['load'] * 1000)), first_token=ms(sent, first), first_text=ms(sent, text), total=max(ms(sent, text), ms(sent, last))), tokens=dict(reasoning=0, answer=v['tokens']),
                 tokens_per_s=dict(read=None, write=round((v['tokens'] - 1) / (last - first), 1) if last > first else None), peak_memory=[dict(how='footprint', size=dict(value=round(most[0] / 1e9, 3), unit='GB'))] if most[0] else [], cut=v['cut'], before=a, after=b, error=None)
        runs.append(dict(r, why=C['run_faults'](dict(r))))
        # ---- Stop, in the middle of an answer
        a = quiet(); P('marks').write_text(''); app.go(2); app.mark('send'); app.mark('text'); pid = json.loads(marks()['loaded'][1])['pid']; group = [int(r[0]) for r in family(app.p.pid) if 'guard.py' not in r[2]]; pressed = app.mark('stop')[0]; gone = {}
        while len(gone) < len(group) and time.monotonic() < pressed + 15:
            for q in group:
                if q not in gone:
                    try: os.kill(q, 0)
                    except ProcessLookupError: gone[q] = time.monotonic()
            time.sleep(.005)
        free, word = app.mark('free'); b = look()
        stops.append(dict(n=n, chat_free_ms=ms(pressed, free), engine_gone_ms=ms(pressed, gone[pid]) if pid in gone else None, all_gone_ms=ms(pressed, max(gone.values())) if len(gone) == len(group) else None, text_kept='true' in word, before=a, after=b, why=disturbed(a, b) + ([] if len(gone) == len(group) and 'true' in word else ['failed'])))
        app.go(3)
    except (RuntimeError, KeyError, OSError) as e: wrong = '%s: %s' % (type(e).__name__, str(e).replace(os.getcwd(), '…')[:300]); app.p.kill()
    app.end(); print('round', n, wrong or '', starts[-1:] and (starts[-1]['usable_ms'], starts[-1]['why']), runs[-1:] and (runs[-1]['ms'], runs[-1]['why']), stops[-1:] and (stops[-1]['chat_free_ms'], stops[-1]['engine_gone_ms'], stops[-1]['why']), flush=True)
    if wrong: sys.exit('Round %d did not work, so nothing was written. %s' % (n, wrong))

sha = sha or digest(); need = bool(runs); mac = B['machine']('development', 'Balanced'); known = lambda k: [r[k] for r in readings if r[k] is not None]; a, b = facts['layers'] or (0, 1)
name = model.name.removesuffix('.gguf'); quant = re.search(r'(I?Q\d\w*|F16|F32)$', name)
record = dict(v=1, data='measured', note='Through the whole app: from pressing Send in the window to the text on the page, each answer with the model loaded anew, as in a normal chat. The question goes with the app’s own instructions, which the number of prompt tokens includes. Window not in front.', at=at,
              app=dict(mac['app'], commit=os.environ['DENBOX_COMMIT'], changed=os.environ['DENBOX_CHANGED'] != '0'), machine=mac['machine'], os=mac['os'], power=dict(source='mains' if any(known('plugged')) else 'battery' if known('plugged') else None, saving=any(known('low')) if known('low') else None, app_mode='Balanced'),
              model=dict(name=name, repository=None, revision=None, format='gguf', quantization=quant[1] if quant else 'not stated', files=[dict(name=model.name, bytes=model.stat().st_size, sha256=sha)]),
              runtime=dict(name='llama.cpp', version=str(hub['TESTED']['version'](entry)).split(', llama-')[0][:120], backend='metal' if a else 'cpu', layers_on_gpu='all' if a >= b else 'some' if a else 'none'),
              settings=dict(context_tokens=facts['context'], answer_limit_tokens=facts['limit'], temperature=0, reasoning=False), prompt=dict(id='short', sha256=prompt['sha256'], tokens=facts['prompt']), runs=runs)
record.update(summary=C['summary'](record), verdict=C['verdict'](record)); wrong = C['problems'](record)
kinds = {r['kind'] for r in runs}
result = dict(v=1, record=record, window=dict(what='Milliseconds from starting the program to a page that takes a question. Its files had been read before: this is not a cold start.', runs=starts, usable_ms=told(starts, 'usable_ms')),
              stop=dict(what='Milliseconds from pressing Stop 0.6 seconds after the first text of a long answer: until the chat is free, until the engine has ended, until everything started for the answer has ended.', runs=stops, **{k: told(stops, k) for k in ('chat_free_ms', 'engine_gone_ms', 'all_gone_ms')}),
              model_in_memory=dict(what='Share of the model file that macOS held in memory: when the script began, and before each answer.', at_the_beginning=before, before_answers=shares), hours_since_restart=round(uptime / 3600, 1),
              not_measured=[*([] if 'cold' in kinds else ['A cold first answer: the model file must not have been read since this Mac was started, and nothing was restarted or emptied for this.']), 'A cold start of the window.'])
assert not wrong, wrong; assert not re.search(r'/Users/|/private/', json.dumps(result)); out.write_text(json.dumps(result, indent=1, ensure_ascii=False) + '\n')
# The form always holds a middle value. It is not shown as a result when the verdict says no.
print('verdict', record['verdict']); print('window', result['window']['usable_ms']); print('answers', [dict(s, **{k: {**s[k], 'median': None} for k in ('first_text_ms', 'total_ms', 'write_tokens_per_s') if not record['verdict']['valid']}) for s in record['summary']] or 'no run counts'); print('stop', result['stop']['chat_free_ms'], result['stop']['engine_gone_ms']); print('WROTE', out.name)

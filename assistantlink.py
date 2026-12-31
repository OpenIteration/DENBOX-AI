"""DENBOX AI for the assistant of PerfLimiter, a separate app of the same person on the same Mac. docs/ASSISTANT_LINK.md has the whole agreement.

PerfLimiter starts this program when its owner uses the assistant, and talks to it over the pipe that this start gives to the two of them. There is no
port, no socket and no service: nobody else can connect, and it ends with PerfLimiter. DENBOX AI itself does not have to be open.

The models, their downloads, checks and tests are those of models.py, tested.py, modelcheck.py and resources.py. Nothing of them is copied. PerfLimiter
asks for text and gets text. This program knows nothing about its controls and cannot change a setting of this Mac.

The model for PerfLimiter is its own choice: active-model.json, the choice for DENBOX AI, is never written here."""
import ctypes, fcntl, hashlib, hmac, json, math, os, pathlib, plistlib, queue, re, runpy, secrets, shutil, subprocess, sys, threading, time

HERE = pathlib.Path(__file__).resolve().parent
PROTOCOLS = (1,)
MOST = 256 * 1024                      # bytes of one request
CONTEXT = 8192                         # tokens of a question with its answer: enough for one assistant, and little memory
ANSWER = 1200                          # tokens of an answer at most
KEEP = 120                             # seconds a model stays loaded after an answer, unless PerfLimiter says another number
RECORD = pathlib.Path('assistant-link.json')   # the permission: on or off, and the sum of the word PerfLimiter has to say
ALONE = pathlib.Path('assistant.lock')         # held while this program runs (recover() in models.py looks at it)
WHO = 'com.perflimiter.app'


class Refused(Exception):
    """The answer to a request is no. code: for the program that asked. The text is for the person."""
    def __init__(self, text, code='failed'): super().__init__(text); self.code = code


# ---------- what may be asked ----------
def _text(most, least=1): return lambda v: isinstance(v, str) and least <= len(v) <= most
def _whole(low, high): return lambda v: type(v) is int and low <= v <= high
def _maybe(check): return lambda v: v is None or check(v)
_yes = lambda v: v is True
_key, _repo, _ceiling = _text(300), _text(193), _maybe(_whole(1024, 2**22))
def _messages(v):
    return isinstance(v, list) and 1 <= len(v) <= 64 and all(isinstance(m, dict) and set(m) == {'role', 'content'} and m['role'] in ('system', 'user', 'assistant') and isinstance(m['content'], str) for m in v) and v[-1]['role'] == 'user'


# op: (fields that must be there, fields that may be). Everything else is refused. approved: the person pressed a button that says what happens.
OPS = dict(
    hello=(dict(app=_text(40), version=_text(40), protocols=lambda v: isinstance(v, list) and 1 <= len(v) <= 16 and all(type(n) is int for n in v)), dict(token=_maybe(_text(200)))),
    pair=(dict(approved=_yes), {}), unpair=({}, {}),
    status=({}, {}), models=({}, dict(ceiling=_ceiling)), recommend=({}, dict(ceiling=_ceiling, online=lambda v: type(v) is bool)),
    search=(dict(text=_text(80, 0), approved=_yes), dict(page=_whole(0, 50), ceiling=_ceiling, form=lambda v: v in ('mlx', 'gguf', 'both'))),
    details=(dict(repo=_repo, approved=_yes), dict(ceiling=_ceiling)),
    download=(dict(repo=_repo, approved=_yes), dict(variant=_maybe(_text(200)), ceiling=_ceiling)), resume=(dict(key=_key, approved=_yes), dict(ceiling=_ceiling)),
    pause=(dict(key=_key), {}), discard=(dict(key=_key), {}), test=(dict(key=_key), {}), remove=(dict(key=_key, approved=_yes), {}),
    chat=(dict(key=_key, messages=_messages), dict(limit=_whole(16, ANSWER), keep=_whole(0, 3600))), cancel=(dict(what=_text(64)), {}), unload=({}, {}), bye=({}, {}))
OPS['import'] = (dict(path=lambda v: _text(1024)(v) and v.startswith('/')), dict(ceiling=_ceiling))


def _once(pairs):
    v = dict(pairs)
    if len(v) != len(pairs): raise ValueError('a field is there twice')
    return v


def read(line):
    """One request, checked, or ValueError. The id is given back with every answer."""
    if len(line) > MOST: raise ValueError('too long')
    v = json.loads(line.decode('utf-8'), object_pairs_hook=_once, parse_constant=lambda c: (_ for _ in ()).throw(ValueError(c)))
    if not isinstance(v, dict) or type(v.get('v')) is not int or not isinstance(v.get('id'), str) or not re.fullmatch(r'[A-Za-z0-9-]{1,64}', v['id']): raise ValueError('not a request')
    must, may = OPS.get(v.get('op')) if isinstance(v.get('op'), str) and v['op'] in OPS else (None, None)
    if must is None: raise Refused('This DENBOX AI does not know that request. Update DENBOX AI.', 'unknown')
    rest = {k: x for k, x in v.items() if k not in ('v', 'id', 'op')}
    if not set(must) <= set(rest) <= set(must) | set(may) or not all((must.get(k) or may[k])(x) for k, x in rest.items()): raise ValueError('a field is missing, unknown or not valid')
    return v['id'], v['op'], rest


# ---------- the permission ----------
class Permission:
    """assistant-link.json. PerfLimiter asks for it after its owner pressed Connect, and gets a word of its own. DENBOX AI shows the permission in
    Preferences, Performance, and can take it away: then only DENBOX AI gives it back (release.py). It keeps the two apps honest with each other and the
    owner informed. It is no wall against another program of the same account, which could read every file of DENBOX AI anyway."""

    def __init__(self, path=RECORD): self.path = pathlib.Path(path)

    def read(self):
        try: v = json.loads(self.path.read_text())
        except FileNotFoundError: return {}
        except (OSError, ValueError, RecursionError): return dict(state='damaged')
        return v if isinstance(v, dict) and v.get('state') in ('on', 'off') else dict(state='damaged')

    def write(self, v):
        tmp = self.path.with_name('.assistant-link.tmp')
        with open(os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC | os.O_NOFOLLOW, 0o600), 'w') as f: f.write(json.dumps(v)); f.flush(); os.fsync(f.fileno())
        tmp.replace(self.path)

    def off(self): return self.read().get('state') == 'off'

    def good(self, token):
        v = self.read()
        return v.get('state') == 'on' and isinstance(token, str) and isinstance(v.get('sum'), str) and hmac.compare_digest(v['sum'], hashlib.sha256(token.encode()).hexdigest())

    def give(self, app):
        if self.off(): raise Refused('The connection was switched off in DENBOX AI. To allow it again, open DENBOX AI, Preferences, Performance.', 'off')
        token = secrets.token_urlsafe(32); self.write(dict(state='on', app=app, since=int(time.time()), sum=hashlib.sha256(token.encode()).hexdigest())); return token

    def forget(self):
        if not self.off(): self.path.unlink(missing_ok=True)

    def allow(self, yes):
        """For the switch in DENBOX AI. Yes only takes the refusal away: PerfLimiter has to ask again."""
        if yes: self.path.unlink(missing_ok=True)
        else: self.write(dict(state='off', since=int(time.time())))

    def view(self): v = self.read(); return dict(state=v.get('state', 'none'), since=v.get('since') if type(v.get('since')) is int else None)


def parent(pid=None):
    """'' if the program that started this one is PerfLimiter, else why not. As in companion_perf.py: an ad hoc signature shows that the program is
    complete and what it calls itself, not who made it."""
    # codesign takes no requirement (-R) for a running program: "Invalid argument". So it is asked whether the program is intact, and then for its name.
    ask = lambda *x: subprocess.run(['/usr/bin/codesign', *x, str(pid or os.getppid())], capture_output=True, text=True, errors='replace', timeout=10, env={'PATH': '/usr/bin:/bin', 'LANG': 'C'})
    whole = ask('--verify').returncode == 0; name = [l for l in ask('-dv').stderr.splitlines() if l.startswith('Identifier=')]
    return '' if whole and name == ['Identifier=' + WHO] else 'This part of DENBOX AI is only for PerfLimiter.'


def pressure():
    """1 normal, 2 warning, 4 critical: what macOS says about its memory. Asked without starting a program, because it is asked while a model is loaded."""
    v, size = ctypes.c_int(0), ctypes.c_size_t(4)
    return v.value if ctypes.CDLL(None).sysctlbyname(b'kern.memorystatus_vm_pressure_level', ctypes.byref(v), ctypes.byref(size), None, 0) == 0 else 1


# ---------- the model in memory ----------
class Engine:
    """At most one model, in a process of its own (assistantworker.py), so that letting go of it really frees the memory. The engine lock of DENBOX AI
    is held while it loads and answers and at no other time. It is let go after `keep` seconds without a question, when macOS reports that memory is
    short, and as soon as anything else of DENBOX AI takes the engine lock: that needs the room more."""

    def __init__(self, start=None, admit=None, tick=.5):
        self.p = self.key = self.bytes = self.lines = None; self.turn = threading.Lock(); self.n = 0; self.used = time.monotonic(); self.keep = KEEP; self.now = self.hold = None; self.tick = tick; self.room = 0.0   # hold: what the last question asked for, instead of keep
        self._start, self._admit, self.why = start or self._spawn, admit, ''

    def _spawn(self, record):
        return subprocess.Popen(['./q4run', 'assistantworker.py'], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, start_new_session=True,
                                env={**os.environ, 'HARBOR_MODEL': json.dumps(record), 'HARBOR_BENCH_LIMIT': str(CONTEXT - 256)})

    def alive(self): p = self.p; return p is not None and p.poll() is None   # one look: another thread may let go of it meanwhile

    def left(self):
        """Seconds until the model is let go, if nobody asks before."""
        return max(0.0, (self.keep if self.hold is None else self.hold) - (time.monotonic() - self.used))

    def drop(self, why=''):
        """Lets go of the model at once, with everything it started."""
        p = self.p
        if not p: return
        self.why = why; self.p = self.key = self.bytes = None
        try: p.stdin.close()   # it ends by itself, and its own engine with it
        except OSError: pass
        try: p.wait(1.5)
        except subprocess.TimeoutExpired:
            try: os.killpg(p.pid, 9)
            except (ProcessLookupError, PermissionError): p.kill()
            p.wait()

    def _watch(self, p):
        """Runs only while a model is loaded."""
        slow = 0
        while True:
            time.sleep(self.tick); slow += 1
            if self.p is not p: return
            if p.poll() is not None:
                if self.turn.acquire(blocking=False):
                    try:
                        if self.p is p: self.drop('ended')
                    finally: self.turn.release()
                    return
                continue
            if self.now:
                if slow % 4 == 0 and pressure() >= 4: self.now.why = 'memory'; self.now.off.set()   # critical: the answer ends, the Mac goes first
                continue
            why = 'idle' if not self.left() else 'memory' if slow % 4 == 0 and pressure() > 1 else 'denbox' if self._taken() else ''
            if why and self.turn.acquire(blocking=False):   # not while it answers
                try:
                    if self.p is p and (why != 'idle' or not self.left()): self.drop(why)
                finally: self.turn.release()

    def _taken(self):
        """Whether another part of DENBOX AI holds the engine lock. Between answers only: during one it is held here."""
        if self.now: return False
        try:
            with open('gpu.lock', 'a') as f: fcntl.flock(f, fcntl.LOCK_SH | fcntl.LOCK_NB)
            return False
        except BlockingIOError: return True
        except OSError: return False

    def lock(self, job, tell):
        """The engine lock, or None when the answer was called off meanwhile. DENBOX AI's own questions go first."""
        gate = open('gpu.lock', 'a'); said = False
        while True:
            try: fcntl.flock(gate, fcntl.LOCK_EX | fcntl.LOCK_NB); return gate
            except BlockingIOError: pass
            if not said: tell(state='waiting'); said = True
            if job.off.wait(.2): gate.close(); return None

    def ask(self, job, record, need, messages, limit, tell, **more):
        """One answer. tell: gets state= and text=. more: temperature and ends, only from desk.py. Returns what the worker says at the end."""
        with self.turn:
            if job.off.is_set(): return dict(stopped=True, text='')
            gate = self.lock(job, tell)
            if gate is None: return dict(stopped=True, text='')
            try:
                self.now, self.hold = job, job.keep
                if not self.alive() or self.key != record['key'] or need[1] > self.room:   # pictures need more than what was looked at when the model was loaded
                    self.drop(); tell(state='loading')
                    try: self._admit(*need)
                    except RuntimeError as e: raise Refused(str(e), 'memory')
                    if job.off.is_set(): return dict(stopped=True, text='')
                    self.p = self._start(record); self.key, self.room = record['key'], need[1]; self._listen()
                    v = self._line(job, 240)
                    if 'ready' not in v:
                        self.drop()
                        if v.get('stopped'): return dict(stopped=True, text='')
                        raise Refused(v.get('failed') or 'The model could not be loaded.', 'load')
                    self.bytes = v.get('memory'); threading.Thread(target=self._watch, args=(self.p,), daemon=True).start()
                self.n += 1; job.n = self.n; tell(state='reading'); self._send(dict(n=self.n, messages=messages, limit=limit, **more))
                while True:
                    v = self._line(job, 260)
                    if v.get('stopped'): return dict(stopped=True, text='')
                    if v.get('n') != self.n: continue
                    if 'text' in v: tell(text=v['text'])
                    elif 'done' in v:
                        self.bytes = v['done'].get('memory') or self.bytes; return v['done']
                    elif 'error' in v:
                        if v.get('broke'): self.drop('broke')
                        raise Refused(v['error'], 'long' if v['error'].startswith('This is too long') else dict(Unreadable='tools', Schema='schema').get(v.get('kind'), 'model'))
            finally: self.now = None; self.used = time.monotonic(); gate.close()

    def _send(self, v):
        try: self.p.stdin.write(json.dumps(v) + '\n'); self.p.stdin.flush()
        except (OSError, ValueError, AttributeError): pass   # it has ended: the next line says so

    def _listen(self):
        """What the worker writes, for as long as it lives. None at the end."""
        p, q = self.p, queue.Queue(); self.lines = q
        def take():
            try:
                for line in p.stdout: q.put(line)
            except (OSError, ValueError): pass
            q.put(None)
        threading.Thread(target=take, daemon=True).start()

    def _line(self, job, wait):
        """The next line of the worker. One that says nothing for too long is ended, and so is one that does not stop within two seconds."""
        end, asked = time.monotonic() + wait, None
        while True:
            if job.off.is_set():
                if asked is None:
                    asked = time.monotonic()
                    if job.n: self._send(dict(stop=job.n))
                if time.monotonic() - asked > (2 if job.n else -1): self.drop('stopped'); return dict(stopped=True)
            if time.monotonic() > end: self.drop('slow'); raise Refused('The model gave no sign of life for %d minutes, so it was ended.' % (wait // 60), 'slow')
            try: line = self.lines.get(timeout=.05)
            except queue.Empty: continue
            if line is None:
                self.drop('ended')
                if job.off.is_set(): return dict(stopped=True)
                raise Refused('The model ended unexpectedly. Your settings are untouched. Ask again to load it once more.', 'crash')
            try: v = json.loads(line)
            except ValueError: continue   # a library wrote a line of its own
            if isinstance(v, dict): return v


class Job:
    """One request that takes a while."""
    def __init__(self, op=None): self.off, self.n, self.op, self.why, self.keep = threading.Event(), None, op, '', None


# ---------- the models ----------
KINDS = dict(small='lightweight', compact='balanced', balanced='advanced')   # what a recommended model of DENBOX AI is for an assistant that should take little
WHY = dict(lightweight='The smallest and quickest. It fits simple requests; with several wishes at once it makes more mistakes.', balanced='Understands more, and still loads in seconds.',
           advanced='Stronger reasoning for requests with several steps. It takes the most memory of the three and answers more slowly.')
SIZE = re.compile(r'(?:^|[-_])(\d+(?:\.\d+)?)([BM])(?=$|[-_])', re.I); BITS = re.compile(r'(?:^|[-_.])(\d+)[-_]?bit(?=$|[-_.])', re.I)


def named(repo, variant=None):
    """What the name of a model says about it: (parameters, quantization). None where it says nothing."""
    n = str(repo).split('/')[-1]; p, b = SIZE.search(n), BITS.search(n)
    return (p[1] + ' ' + ('billion' if p[2] in 'Bb' else 'million') if p else None), str(variant) if variant else b[1] + '-bit' if b else None


class Models:
    """The model hub of DENBOX AI for one more reader. Every download, check and record is made by models.py."""

    def __init__(self, hub, firstrun, resources, popen=subprocess.Popen, runtime='denbox-runtime/bin/python3'):
        self.hub, self.first, self.res, self.popen, self.runtime = hub, firstrun, resources, popen, runtime
        self.going, self.gate, self._can, self.busy = {}, threading.Lock(), {}, None

    def supported(self):
        if not self._can:
            r = subprocess.run([self.runtime, '-I', 'modelcheck.py', 'supported'], capture_output=True, text=True, timeout=120); v = json.loads(r.stdout or '{}')
            self._can.update(lm=set(v.get('lm', [])), vlm=set(v.get('vlm', [])), gguf=self.hub['ENGINE']['present']('llama'))
        return self._can

    def free(self): return shutil.disk_usage(self.hub['ROOT'] if self.hub['ROOT'].exists() else '.').free

    def row(self, key, e, ceiling=None):
        """An installed model as PerfLimiter shows it. No folder and no file name of this Mac goes out."""
        H = self.hub; params, quant = named(e.get('repo'), e.get('variant')); llama = e.get('runtime') == 'llama'; own = e.get('runtime') in ('bundled', 'llama')
        test = H['TESTED']['look'](key, e); rec = H['shorter'](H['_record'](key, e)); need = H['need'](rec, CONTEXT)[1] if own else None; room = H['room'](ceiling) / 2**30
        why = 'It runs with your own oMLX, which DENBOX AI lends to nobody.' if e.get('runtime') == 'omlx' else 'This engine is not used for the assistant.' if not own else \
            (e.get('error') or 'It failed its test.') if e.get('state') == 'FAILED' else 'It needs about %.1f GB, more than the %.1f GB a model may use now.' % (need, room) if need > room else ''
        return dict(key=key, name=str(e.get('repo') or key).split('/')[-1], publisher=str(e.get('repo') or '').split('/')[0], repo=None if e.get('imported') else e.get('repo'), commit=e.get('commit'), format='GGUF' if llama else 'MLX', parameters=params, quantization=quant,
                    size=e.get('size'), need=round(need, 1) if need else None, license=e.get('license'), state=e.get('state'), imported=bool(e.get('imported')), usable=not why, why=why, checked=bool(e.get('installed')) and not e.get('imported'),
                    tested=dict(state=test['state'], text=test['text'], structured=test['can'].get('structured')), denbox=self.hub['chosen']() == key)

    def listing(self, ceiling=None):
        H = self.hub; have = H['installed']()
        rest = [dict(key=k, name=str(v.get('repo') or k).split('/')[-1], repo=v.get('repo'), state='DOWNLOADING' if k in self.going else v['state'], size=v.get('size'), done=self.received(k), error=v.get('error'))
                for k, v in H['registry']().items() if isinstance(v, dict) and k not in have and v.get('state') in ('PAUSED', 'FAILED', 'DOWNLOADING', 'VERIFYING')]
        return dict(models=[self.row(k, e, ceiling) for k, e in have.items()], downloads=rest, memory=round(H['memory_gb']()), room=round(H['room'](ceiling) / 2**30, 1), free=self.free())

    def received(self, key):
        d = self.going.get(key)
        if d: return d.done
        at = self.hub['STAGING'] / key
        return sum(f.stat().st_size for f in at.rglob('*') if f.is_file()) if self.hub['KEY'].match(key) and at.is_dir() else 0

    def recommend(self, online=False, ceiling=None):
        """The recommended models of DENBOX AI in three kinds. online: Hugging Face is asked for the size, licence and files of now; without it
        everything comes from what DENBOX AI brings with it. One is suggested: the smallest that fits well and gave answers as data in a test of ours, else the smallest that fits."""
        H, F = self.hub, self.first; memory, room, free = H['memory_gb'](), H['room'](ceiling), self.free(); have = {e.get('repo'): k for k, e in H['installed']().items() if e.get('state') != 'FAILED'}
        shipped = H['TESTED']['_read'](H['TESTED']['SHIPPED'])['rows']; out = []
        for m in H['RECOMMENDED']:
            f = F['FACTS'].get(m['repo']) or {}; kind = KINDS.get(m['tier'], m['tier']); name = m['repo'].split('/')[-1]; params, quant = named(m['repo'])
            size, need, licence, reasons, status = int(f.get('about') or 0) or None, f.get('need'), f.get('licence'), [], 'supported'
            if online:
                i = H['details'](m['repo']); cfg = H['config'](i); i.update(H['trim'](i, cfg)); status, reasons, _ = H['compatibility'](i, self.supported(), cfg, ceiling)
                size, need, licence = i['size'], H['estimate'](i, cfg), i['license'] or licence
            proof = [r for r in shipped if r['name'] == name and r['runtime'] == 'bundled']; data = next((r['ok'] for r in proof if str(r['probe']).startswith('structured')), None)
            fits = need is not None and need * F['SPARE'] * 2**30 <= room and memory >= m['min_gb'] - .5; lack = 0 if m['repo'] in have else max(0, (size or 0) + H['KEEP'] - free)
            doubt = ' '.join(reasons) if status != 'supported' else 'Meant for Macs with %d GB of memory or more.' % m['min_gb'] if memory < m['min_gb'] - .5 else 'It would leave little memory for your other apps.' if not fits else \
                'The disk has too little free space: %.1f GB more is needed.' % (math.ceil(lack / 1e8) / 10) if lack else ''
            tests = 'Passed our test for answers as data on another Mac (%s).' % proof[0]['mac'] if data else 'Not yet tested by us for answers as data.'
            out.append(dict(kind=kind, repo=m['repo'], name=f.get('say') or name, publisher=m['repo'].split('/')[0], parameters=params, quantization=quant, format='MLX', size=size, need=need, license=licence, doubt=doubt, fits=not doubt, tests=tests, speed=f.get('ran'),
                            reason=WHY.get(kind, m.get('note', '')), source='%s/%s' % (H['HUB'], m['repo']), pinned=m['repo'] in H['PINS'], key=have.get(m['repo']), proven=bool(data), about=not online))
        out.sort(key=lambda r: r['need'] or 1e9); good = [r for r in out if r['fits']]
        best = next((r for r in good if r['proven']), good[0] if good else None)
        for r in out: r['suggested'] = r is best
        return dict(models=out, memory=round(memory), room=round(room / 2**30, 1), free=free, online=online)

    def search(self, text, page=0, ceiling=None, form='mlx'):
        r = self.hub['catalog'](text, 'text-generation' if not text else '', 'downloads', page, form, ceiling)
        return dict(more=r['more'], warning=r['warning'], models=[dict(repo=x['repo'], name=x['repo'].split('/')[-1], publisher=x['repo'].split('/')[0], parameters=named(x['repo'])[0], quantization=named(x['repo'])[1], format=x['format'], size=x['weightBytes'],
                    tested=x['tested'], fits=x['fits'], blocked=x['blocked'], downloads=x.get('downloads'), source='%s/%s' % (self.hub['HUB'], x['repo'])) for x in r['rows'][:30]])

    def details(self, repo, ceiling=None):
        H = self.hub; i = H['details'](repo); cfg = H['config'](i); i.update(H['trim'](i, cfg)); status, why, kind = H['compatibility'](i, self.supported(), cfg, ceiling)
        params, quant = named(i['repo']); free = self.free(); known = all(f['size'] is not None for f in i['download']) and bool(i['download']); key = H['_key'](i['repo'], i['commit'])
        return dict(repo=i['repo'], name=i['repo'].split('/')[-1], publisher=i['publisher'], commit=i['commit'], license=i['license'], parameters=params, quantization=quant, format='GGUF' if i['gguf'] and not i['download'] else 'MLX', size=i['size'] if known else None,
                    need=H['estimate'](i, cfg) if cfg and known else None, status=status, why=' '.join(why), source='%s/%s' % (H['HUB'], i['repo']), key=key if key in H['installed']() else None,
                    variants=[dict(id=v['id'], size=v.get('size'), blocked=v.get('blocked') or '', fits=v.get('fits')) for v in H['variants'](i, self.supported(), ceiling, free)][:40])

    def download(self, repo, tell, ceiling=None, commit=None, variant=None):
        """Begins a download and stays until it has ended, was paused or canceled. Exactly the files and the revision that were looked up, each checked
        against its published sum, first set aside and only then installed (Download in models.py). A model that is here is not loaded again."""
        H = self.hub
        with self.gate:
            if self.going: raise Refused('One download at a time. Wait for the current one or pause it.', 'busy')
            self.going['…'] = None
        try:
            i = H['tested'](repo, commit, None, repo.split('/')[-1])
            if variant: i = H['pick'](i, variant, self.supported(), ceiling)
            else:
                cfg = H['config'](i); i.update(H['trim'](i, cfg)); status, why, kind = H['compatibility'](i, self.supported(), cfg, ceiling)
                if status != 'supported': raise Refused(' '.join(why) or 'This model cannot be used.', 'incompatible')
                i['kind'] = kind
            key = H['_key'](i['repo'], i['commit'], i.get('variant'))
            if (H['installed']().get(key) or {}).get('state', 'FAILED') != 'FAILED': return dict(key=key, state='HERE')
            over = {}
            def emit(v):
                if v['state'] in ('INSTALLED', 'FAILED', 'PAUSED', 'CANCELED', 'BUSY'): over.update(v)
                else: tell(**{k: v.get(k) for k in ('key', 'state', 'done', 'total', 'speed', 'eta', 'note') if v.get(k) is not None})
            d = H['Download'](i, emit)
            with self.gate: self.going.clear(); self.going[key] = d
            H['update'](key, by='assistant'); tell(key=key, state='DOWNLOADING', done=d.done, total=i['size']); d.run(); H['update'](key, by=None) if key in H['registry']() else None
            if over.get('state') in ('FAILED', 'BUSY'): raise Refused(over.get('message') or 'The download failed.', 'busy' if over['state'] == 'BUSY' else 'download')
            return dict(key=key, state=over.get('state'), message=over.get('message'))
        finally:
            with self.gate: self.going.clear()

    def resume(self, key, tell, ceiling=None):
        e = self.hub['registry']().get(key)
        if not isinstance(e, dict) or not (e.get('repo') and e.get('commit')): raise Refused('There is nothing to go on with. Download the model again.', 'gone')
        return self.download(e['repo'], tell, ceiling, e['commit'], e.get('variant'))

    def pause(self, key, cancel=False):
        with self.gate: d = self.going.get(key)
        if d: d.pause('canceled' if cancel else 'paused')
        elif cancel: self.hub['discard'](key)
        elif key not in self.hub['registry'](): raise Refused('There is no such download.', 'gone')

    def test(self, key, job, engine, tell):
        """The tests of modelcheck.py, as DENBOX AI makes them after a download: READY only after the model really answered on this Mac."""
        H = self.hub; H['repair'](key); e = H['installed']().get(key)
        if not e: raise Refused('This model is no longer on this Mac.', 'gone')
        if e.get('runtime') not in ('bundled', 'llama'): raise Refused('This model is tested in DENBOX AI.', 'incompatible')
        was = e.get('state')
        with engine.turn:
            engine.drop('test'); gate = engine.lock(job, tell)
            if gate is None: raise Refused('The test was stopped.', 'stopped')
            try:
                H['update'](key, state='LOADING', by='assistant'); tell(state='testing'); got = {}
                for names in (('text', 'picture'), ('structured', 'tools')):
                    if names[0] == 'structured' and not got.get('text', {}).get('ok'): break
                    try: got.update(self._probe(key, dict(H['installed']()[key], key=key), [n for n in names if n != 'picture' or H['TESTED']['sees'](e)], job, tell))
                    except Refused:
                        if names[0] == 'text': raise
                    if names[0] == 'text' and got.get('text', {}).get('ok'):
                        eye = got.get('picture'); off = got['text'].get('unpaired') or eye and not eye.get('ok') and (eye.get('why') or eye.get('unpaired') or 'The picture test did not finish.')
                        if off: H['unpair'](key, off)
                        H['update'](key, state='READY', check=got['text'], error=None, **(dict(kind='text') if off or not eye else dict(kind='vision', blind=None, unpaired=None)))
                v = got.get('text') or {}
                if not v.get('ok'): H['update'](key, state='FAILED', error=v.get('error') or v.get('why') or 'It loaded but did not give a usable answer.', check=v)
                return dict(ok=bool(v.get('ok')), why=v.get('why') or v.get('error') or '', structured=(got.get('structured') or {}).get('ok'), speed=v.get('tokens_per_s'))
            except Refused: H['update'](key, state=was if was in ('READY', 'FAILED') else 'INSTALLED'); raise
            finally:
                gate.close()
                if key in H['registry'](): H['update'](key, by=None)

    def _probe(self, key, e, names, job, tell):
        H = self.hub; T = H['TESTED']; rec = H['shorter'](H['_record'](key, e)); as_ = lambda w: dict(e, kind='vision') if w == 'picture' else e
        try: self.res['admit'](*H['need'](rec, 4096, 'picture' in names))
        except RuntimeError as err: raise Refused(str(err), 'memory')
        before = {w: T['identity'](key, as_(w), True, w) for w in names}; got = {}
        p = self.popen([self.runtime, '-I', 'modelcheck.py', 'probe', ','.join(names), e['path'], *([json.dumps(rec)] if e['runtime'] == 'llama' or e.get('adapter') else [])], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, start_new_session=True)
        def end():
            try: os.killpg(p.pid, 9)
            except (ProcessLookupError, PermissionError): pass
        clock = threading.Timer(900, end); clock.start(); stop = threading.Thread(target=lambda: (job.off.wait(), end()), daemon=True); stop.start()
        try:
            for line in p.stdout:
                try: v = json.loads(line)
                except ValueError: continue
                what = v.pop('what', None) if isinstance(v, dict) else None
                if what not in names:
                    if isinstance(v, dict) and v.get('error') and not got: got['text'] = dict(ok=False, error=v['error'])
                    continue
                got[what] = v
                if 'why' in v and not v.get('broke'): T['record'](key, dict(as_(what), kind=v.get('kind') or e.get('kind')), before[what], v)
        finally: clock.cancel(); end(); p.wait(); p.stdout.close()
        if job.off.is_set(): raise Refused('The test was stopped.', 'stopped')
        if names[0] not in got: raise Refused('The model check ended without a result.', 'crash')
        return got

    def remove(self, key):
        if self.hub['chosen']() == key: raise Refused('DENBOX AI uses this model for its own chats. Choose another one there first, or remove it there.', 'inuse')
        self.hub['remove'](key)

    def record(self, key):
        """The record for the worker, for a model that may answer here, and what it needs."""
        e = self.hub['installed']().get(key)
        if not e: raise Refused('The chosen model is no longer on this Mac. Choose another one.', 'gone')
        r = self.row(key, e)
        if not r['usable']: raise Refused(r['why'], 'incompatible')
        if e.get('state') != 'READY': raise Refused('This model has not passed its test on this Mac yet. Press Test Model first.', 'untested')
        rec = self.hub['shorter'](self.hub['_record'](key, e)); return rec, self.hub['need'](rec, CONTEXT)


# ---------- the conversation with PerfLimiter ----------
class Link:
    def __init__(self, version, models, engine, permission=None, out=None):
        self.version, self.models, self.engine, self.permission = version, models, engine, permission or Permission()
        self.out, self.pen, self.jobs, self.app, self.token, self.over = out or sys.stdout.buffer, threading.Lock(), {}, None, None, threading.Event()

    def write(self, **v):
        with self.pen:
            try: self.out.write(json.dumps(dict(v=PROTOCOLS[-1], **v)).encode() + b'\n'); self.out.flush()
            except (OSError, ValueError): self.over.set()

    def take(self, line):
        """One line from PerfLimiter. Everything that takes a while runs beside it, so that Cancel is always heard."""
        rid = None
        try:
            try: rid, op, x = read(line)
            except Refused:
                rid = json.loads(line).get('id'); raise
            except (ValueError, RecursionError, UnicodeDecodeError) as e: return self.write(id=None, error='The request could not be read (%s).' % (e if type(e) is ValueError else 'not JSON'), code='invalid')
            if op == 'hello': return self.write(id=rid, ok=self.hello(x))
            if not self.app: raise Refused('Say hello first.', 'hello')
            if op == 'bye': self.over.set(); return self.write(id=rid, ok={})
            if op == 'pair': self.token = self.permission.give(self.app); return self.write(id=rid, ok=dict(token=self.token))
            if self.permission.off(): self.stop(); raise Refused('The connection was switched off in DENBOX AI. To allow it again, open DENBOX AI, Preferences, Performance.', 'off')
            if not self.permission.good(self.token): self.stop(); raise Refused('PerfLimiter is not connected to DENBOX AI yet.', 'pair')
            if op == 'unpair': self.permission.forget(); self.token = None; self.stop(); return self.write(id=rid, ok={})
            if op == 'cancel':
                j = self.jobs.get(x['what'])
                if j: j.off.set()
                return self.write(id=rid, ok=dict(found=bool(j)))
            if op == 'status': return self.write(id=rid, ok=self.status())
            if op == 'chat' and any(k == 'chat' for k in (j.op for j in self.jobs.values())): raise Refused('An answer is being written. Stop it or wait for its end.', 'busy')
            if rid in self.jobs: raise Refused('This number is in use.', 'invalid')
            j = Job(op); self.jobs[rid] = j; threading.Thread(target=self.work, args=(rid, op, x, j), daemon=True).start()
        except Refused as e: self.write(id=rid, error=str(e), code=e.code)

    def hello(self, x):
        both = [n for n in PROTOCOLS if n in x['protocols']]
        if not both: raise Refused('This DENBOX AI and this PerfLimiter do not understand each other. Update the older one.', 'protocol')
        self.app, self.token = x['app'], x.get('token')
        return dict(protocol=max(both), version=self.version, paired=self.permission.good(self.token), off=self.permission.off(), ops=sorted(OPS))

    def status(self):
        e = self.engine; p, key, size = e.p, e.key, e.bytes; on = p is not None and p.poll() is None
        try:
            with open('instance', 'r') as f: fcntl.flock(f, fcntl.LOCK_SH | fcntl.LOCK_NB); opened = False
        except BlockingIOError: opened = True
        except OSError: opened = False
        return dict(loaded=key if on else None, memory=size if on else None, answering=bool(e.now), left=None if not on or e.now else max(0, round(e.left())), why=e.why, pressure=pressure(), denbox=opened, busy=e._taken(),
                    worker=p.pid if on else None)

    def work(self, rid, op, x, job):
        tell = lambda **v: self.write(id=rid, event=v)
        try:
            M = self.models; c = x.get('ceiling')
            if op == 'models': v = M.listing(c)
            elif op == 'recommend': v = M.recommend(x.get('online', False), c)
            elif op == 'search': v = M.search(x['text'], x.get('page', 0), c, x.get('form', 'mlx'))
            elif op == 'details': v = M.details(x['repo'], c)
            elif op == 'download': v = M.download(x['repo'], tell, c, None, x.get('variant'))
            elif op == 'resume': v = M.resume(x['key'], tell, c)
            elif op in ('pause', 'discard'): v = M.pause(x['key'], op == 'discard') or {}
            elif op == 'import': v = dict(key=M.hub['import_folder'](x['path'], M.supported(), c))
            elif op == 'test': v = M.test(x['key'], job, self.engine, tell)
            elif op == 'remove':
                with self.engine.turn:
                    if self.engine.key == x['key']: self.engine.drop('removed')
                    v = M.remove(x['key']) or {}
            elif op == 'unload':
                for j in self.jobs.values(): j.off.set() if j.op == 'chat' else None
                with self.engine.turn: self.engine.drop('asked'); v = {}
            elif op == 'chat':
                self.engine.keep = x.get('keep', KEEP); rec, need = M.record(x['key'])
                v = self.engine.ask(job, rec, need, x['messages'], x.get('limit', 700), tell)
                if v.get('stopped') and job.why: raise Refused('macOS reports that memory is critically short, so the answer was stopped and the model let go.', 'memory')
                if not self.engine.keep or job.why:
                    with self.engine.turn: self.engine.drop(job.why or 'idle')
            self.write(id=rid, ok=v)
        except Refused as e: self.write(id=rid, error=str(e), code=e.code)
        except Exception as e:
            hub = isinstance(e, self.models.hub['HubError']); offline = hub and not getattr(e, 'there', True) and not getattr(e, 'status', None)
            if not hub: sys.stderr.write('%s: %s\n' % (op, type(e).__name__))
            self.write(id=rid, error=str(e) if hub else 'That did not work (%s).' % type(e).__name__, code='offline' if offline else 'hub' if hub else 'failed')
        finally: self.jobs.pop(rid, None)

    def stop(self):
        for j in list(self.jobs.values()): j.off.set()
        for d in list(self.models.going.values()): d.pause() if d else None
        if self.engine.turn.acquire(timeout=3):
            try: self.engine.drop('stopped')
            finally: self.engine.turn.release()
        else: self.engine.drop('stopped')

    def serve(self, lines):
        """Until PerfLimiter closes the pipe. Then downloads are paused, with everything received kept, and the model is let go."""
        while not self.over.is_set():
            line = lines.readline(MOST + 2)
            if not line: break
            if len(line) > MOST or not line.endswith(b'\n'): self.write(id=None, error='The request is too long.', code='invalid'); break   # what follows cannot be told apart any more
            if line.strip(): self.take(line)
        self.stop(); end = time.monotonic() + 5
        while self.jobs and time.monotonic() < end: time.sleep(.05)


def appversion():
    """The version of the app this file is in, as release.py reads it."""
    try: return plistlib.loads((HERE.parents[1] / 'Info.plist').read_bytes())['CFBundleShortVersionString']
    except (OSError, ValueError, KeyError, plistlib.InvalidFileException): return 'dev'


def ready():
    """'' if the data folder is that of this copy of DENBOX AI, else what to do."""
    try: same = pathlib.Path('denbox-runtime').resolve(strict=True) == pathlib.Path(sys.prefix).resolve() and pathlib.Path('models.py').resolve(strict=True) == HERE / 'models.py'
    except OSError: same = False
    return '' if same else 'Open DENBOX AI once, so that it can set itself up. Then try again.'


def main(check=parent, version=None):
    say = lambda text, code: (sys.stdout.write(json.dumps(dict(v=PROTOCOLS[-1], id=None, error=text, code=code)) + '\n'), sys.stdout.flush())
    why = check() if check else ''
    if why: say(why, 'parent'); return 2
    why = ready()
    if why: say(why, 'setup'); return 3
    os.umask(0o077); alone = open(ALONE, 'a')
    try: fcntl.flock(alone, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError: say('Another copy of PerfLimiter is using DENBOX AI.', 'busy'); return 4
    runpy.run_path(str(HERE / 'guard.py'))['begin']()   # what this program starts ends with it, however it ends
    hub = runpy.run_path(str(HERE / 'models.py')); hub['recover']('assistant'); resources = runpy.run_path(str(HERE / 'resources.py'))
    models = Models(hub, runpy.run_path(str(HERE / 'firstrun.py')), resources); engine = Engine(admit=resources['admit'])
    Link(version or appversion(), models, engine).serve(sys.stdin.buffer); return 0


if __name__ == '__main__': sys.exit(main())

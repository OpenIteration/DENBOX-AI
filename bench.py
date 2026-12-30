"""Measures two models on this Mac in the same way: the same question, the same limits, and each begins every other round. The numbers
follow the rules both apps share (shared/perf, docs/PERFORMANCE_PROTOCOL.md): each model gets a record with all its runs, also the
disturbed ones, and check.py says which of them count. It measures speed and memory, and in one
more question whether statements stand with the right passage. It does not judge the answers otherwise and ranks nothing.

`bench.py worker` runs one model in a process of its own: it loads the model and answers at once, then again for each line it is given."""
import datetime, hashlib, json, os, pathlib, re, runpy, signal, statistics, subprocess, sys, threading, time

HERE = pathlib.Path(__file__).resolve().parent
FILE = pathlib.Path('models/measured.json')      # the last results, without anything personal: the question is always the same public one
FULL, QUICK = 6, 2                               # rounds: every round is one first answer and one following answer of each model
LIMIT, CONTEXT, GB = 1024, 8192, 2 ** 30
LARGE = 25 * GB                                  # what a model counts whose need is not known (LARGE in models.py)
HEAT = ('normal', 'warm', 'hot', 'too hot')
NOT_HERE = {'incomplete', 'changed_app'}         # they matter to anybody else who reads a record, not between two models measured by one and the same app
_rules = {}


class BenchError(ValueError):
    """The text is for the owner."""


def rules():
    if not _rules:
        try: _rules.update(runpy.run_path(str(HERE / 'shared/perf/check.py')))
        except (OSError, ValueError): raise BenchError('The rules for measuring are missing in this copy of DENBOX AI. Download it again.')
    return _rules


# ---------- one model, in a process of its own
def visible(text):
    """The part of an answer a person sees: reasoning that the model writes as text is not it."""
    t = text.lstrip()
    if '</think>' in t: return t.split('</think>')[-1]   # as worker4.py: the start mark can stand in the prompt
    return '' if t.startswith('<think>') or '<think>'.startswith(t) else t


def answer(m, message, sent, load):
    """Asks once. All times are milliseconds since `sent`, by a clock that never goes back."""
    first = shown = last = None; made, thought, prompt, cached, cut, ends = 0, 0, 0, 0, False, 0; run = m.stream([dict(role='user', content=message)], LIMIT, 0.0, False)
    text = '<think>' if getattr(m, 'inside', False) else ''   # begun by the chat template (mlxengine.py)
    for r in run:
        now = time.monotonic(); first = first or now; prompt = r.prompt_tokens or prompt; cached = max(cached, getattr(r, 'cached', 0)); cut = cut or r.cut; text += r.text; seen = visible(text).strip()
        if text.count('</think>') > ends: ends = text.count('</think>'); shown = None; thought = max(thought, r.count - 1)   # all before it was reasoning
        if getattr(r, 'thought', False) or not seen and text.strip(): thought = r.count
        if seen and shown is None: shown = now
        if r.text: made, last = r.count, now
    if shown is None: raise ValueError('It gave no answer that can be read.')
    ms = lambda t: max(0, round((t - sent) * 1000))
    return dict(ms=dict(load=load, first_token=ms(first), first_text=ms(shown), total=ms(last)), tokens=dict(reasoning=min(thought, made), answer=made - min(thought, made)),
                write=round((made - 1) / (last - first), 1) if made > 1 and last > first else None, prompt=prompt, cached=cached, cut=cut, sha256=hashlib.sha256(message.encode()).hexdigest(), text=visible(text).strip()[:4000])


def worker():
    job = json.loads(sys.stdin.readline()); e = job['entry']; say = lambda v: print(json.dumps(v), flush=True)
    os.environ.update(HARBOR_CONTEXT=str(job['context']), HARBOR_BENCH_LIMIT=str(job['context']), HF_HUB_OFFLINE='1', TRANSFORMERS_OFFLINE='1', HF_HUB_DISABLE_TELEMETRY='1')
    plain = lambda x: str(x)[:300] if isinstance(x, ValueError) else 'It stopped: %s.' % type(x).__name__
    try:
        L = runpy.run_path(str(HERE / 'llamacpp.py'))
        started = time.monotonic()
        if e['runtime'] == 'llama': m = L['Model'](e, measure=True); layers, context, pid = m.layers, m.context, m.pid
        else:
            import mlx.core as mx
            m = runpy.run_path(str(HERE / 'mlxengine.py'))['load'](str(pathlib.Path(e['path']).resolve()), e.get('kind') == 'vision' or bool(e.get('blind')), False if e.get('blind') else None, **(dict(adapter=e['adapter']) if e.get('adapter') else {}))
            layers, context, pid = [1, 1] if mx.default_device().type == mx.gpu else [0, 1], job['context'], os.getpid()
        load = max(1, round((time.monotonic() - started) * 1000))
    except Exception as x: return say(dict(error=plain(x), loading=True))
    try:
        sent, message = job['at'], job['message']
        while True:
            try: v = answer(m, message, sent, load)
            except Exception as x: v = dict(error=plain(x))
            say(dict(v, layers=layers, context=context, footprint=L['footprint'](pid))); load = 0
            if not (line := sys.stdin.readline()): return
            sent = time.monotonic(); message = json.loads(line).get('message') or job['message']
    finally: m.close()


class Engine:
    """One loaded model. ask() waits for its answer; close() returns when its memory is free."""
    def __init__(self, model, message, context, python):
        self.p = subprocess.Popen([python, '-I', str(HERE / 'bench.py'), 'worker'], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, start_new_session=True); self.fresh = True
        self._write(dict(entry=model['entry'], message=message, context=context, at=time.monotonic()))

    def _write(self, v):
        try: self.p.stdin.write(json.dumps(v) + '\n'); self.p.stdin.flush()
        except OSError: pass   # it is gone: ask() says so

    def ask(self, message=None):
        """message: another question than the one of the measurement, never the first."""
        if not self.fresh: self._write(dict(message=message) if message else {})
        self.fresh = False; late = []; clock = threading.Timer(900, lambda: (late.append(1), self.kill())); clock.start()
        try:
            for line in iter(self.p.stdout.readline, ''):
                try: v = json.loads(line)
                except ValueError: continue
                if isinstance(v, dict): return v   # any other line is a warning of a library
            try: code = self.p.wait(1)
            except subprocess.TimeoutExpired: code = 0
            return dict(error='It took longer than 15 minutes.' if late else runpy.run_path(str(HERE / 'health.py'))['gone'](code) if code < 0 else 'The engine stopped unexpectedly.')
        finally: clock.cancel()

    def kill(self):
        try: os.killpg(self.p.pid, signal.SIGKILL)
        except OSError: pass

    def close(self):
        try: self.p.stdin.close()
        except OSError: pass
        try: self.p.wait(15)
        except subprocess.TimeoutExpired: pass
        self.kill(); self.p.wait(); self.p.stdout.close()


# ---------- the measurement
def reading(r):
    """perf.measure() in the words of the record. What could not be read is None."""
    return dict(cpu_percent=r['cpu'], gpu_percent=r['gpu'], memory_pressure=r['pressure'], swap_mb=None if r['swap'] is None else round(r['swap'] * 1.048576, 1), heat=None if r['heat'] is None else HEAT[r['heat']], mains=r['plugged'])


def chosen(key, e, need, version, files, config, window=None):
    """A model of the registry (e) as measure() wants it. need: bytes it takes while it answers (backends.need), or None. config: its config.json, for MLX.
    window: the tokens of context llama.cpp gives it on this Mac."""
    if not isinstance(e, dict) or e.get('state') != 'READY' or e.get('runtime') not in ('bundled', 'llama'): raise BenchError('Only models that are ready and that DENBOX AI runs itself can be measured.')
    gguf = e['runtime'] == 'llama'; name = str(e.get('repo') or key).split('/')[-1] + (' · ' + e['variant'] if e.get('variant') else '')
    inner = config.get('text_config') if isinstance(config.get('text_config'), dict) else {}; least = config.get('quantization') or inner.get('quantization')
    if gguf: found = re.search(r'(?<![A-Za-z0-9])(I?Q\d\w*|BF16|F16|F32)(?=\W|$)', e.get('file') or '', re.I); quant = e.get('variant') or found and found[1]
    else: quant = '%s-bit' % least['bits'] if isinstance(least, dict) and least.get('bits') else config.get('torch_dtype') or config.get('dtype') or inner.get('torch_dtype') or inner.get('dtype')
    commit = e.get('commit') if re.fullmatch('[0-9a-f]{40}', str(e.get('commit'))) and not e.get('imported') else None
    limit = window or e.get('context') if gguf else config.get('max_position_embeddings') or inner.get('max_position_embeddings')
    return dict(key=key, name=name, repository=e['repo'] if commit else None, revision=commit, format='gguf' if gguf else 'mlx', quantization=str(quant or 'not stated')[:120], files=files, version=version, runtime='llama.cpp' if gguf else 'MLX',
                need=need, entry=dict({k: e.get(k) for k in ('runtime', 'path', 'kind', 'blind', 'file', 'kv', 'mmproj', 'adapter')}, size=e.get('size') or 0, context=limit if type(limit) is int and limit >= 256 else None))


def together(models, room, free):
    """'' if both models can be in memory at once, else why not. A model that does not even fit alone ends it here. Both are counted with all
    their parts, and room leaves the part of macOS out (room() in models.py). A model whose need is not known is never loaded beside another one."""
    g = lambda n: '%.1f GB' % (n / GB)
    for m in models:
        if (n := m['need'] or LARGE) > min(room, free): raise BenchError('%s needs about %s, and %s. Close other apps or choose a smaller model.' % (m.get('who') or m['name'], g(n), 'DENBOX plans with %s' % g(room) if n > room else '%s are free now' % g(free)))
    unknown = [m['name'] for m in models if m['need'] is None or not m.get('known', True)]
    if unknown: return 'how much memory %s needs is not known' % ' and '.join(unknown)
    both = sum(m['need'] for m in models)
    return 'they need about %s together, and DENBOX plans with %s' % (g(both), g(room)) if both > room else 'they need about %s together, and %s are free now' % (g(both), g(free)) if both > free else ''


# ---------- answering from given passages: made-up text, so that no model knows the answers, and it is known which passage holds each
SOURCED = dict(name='regatta-notes.txt', ask='Answer these five questions about the regatta in one short sentence each: How many boats may start? From what age may somebody row? How long is the course in metres? What does it cost to enter this year, in dollars? How many minutes before the start must a crew be at the pier?',
               passages=('The harbour master of Tarnwick allows 18 boats to start in the autumn regatta. Any others wait for the next race.', 'A rower must be at least 14 years old. A younger child may come along only as cox, with a parent on the shore.',
                         'The course leads from the old pier around the bell buoy and back. It is 1250 metres long.', 'Last year entering cost 28 dollars, and the prize was a copper lantern that weighs 6 kilograms.',
                         'This year a crew pays 35 dollars to enter. The money goes to the lifeboat.', 'Every crew has to be at the pier 40 minutes before the start, because the boats are weighed there.'),
               facts={'18': 1, '14': 2, '1250': 3, '35': 5, '40': 6})   # number: its passage. Number 4 is a trap: last year


def knowledge(): return runpy.run_path(str(HERE / 'knowledge.py'))   # its own check of citations


def passages(): return [dict(name=SOURCED['name'], ext='.txt', page=1, n=n, line=n, text=t, doc=0, sha256='') for n, t in enumerate(SOURCED['passages'], 1)]


def sourced():
    """The question with its passages, in the words that Knowledge uses for them."""
    K = knowledge(); return K['RULE'] + '\n\n' + SOURCED['ask'] + '\n\n' + K['block'](passages())


def coverage(text):
    """How many of the asked numbers an answer gives with just the passage that holds them (right), with another one or none (wrong), or not at all."""
    K = knowledge(); found = passages(); answer = K['bare'](text, found); good, unknown = K['cites'](answer, found)
    said = {}
    for t, beside in K['credited'](answer, found, good): said.setdefault(t.replace(',', ''), []).append(list(beside) if good else [])
    right = [t for t, n in SOURCED['facts'].items() if [n] in said.get(t, [])]; wrong = [t for t in SOURCED['facts'] if t in said and t not in right]
    return dict(of=len(SOURCED['facts']), right=len(right), wrong=len(wrong), left=len(SOURCED['facts']) - len(right) - len(wrong), unknown=len(unknown))


def measure(models, mac, rounds, room, free, sample, tell, python, pause=30, settle=5, patience=300, stop=None, admit=lambda who, gb: None, cite=False):
    """models: two dicts (name, repository, revision, format, quantization, files, version, runtime, need in bytes or None, entry;
    who, known: how need() names it, and whether it knew). admit: the safety limit of resources.py, asked before every load: also beside the first model.
    cite: each model also answers once from given passages, after its first question and before the rounds, and what it cites is checked.
    mac: what the record says about this Mac and the app. room, free: bytes a model may use, and bytes free now. sample: perf.measure.
    Waits up to `patience` seconds for a quiet Mac before each run, reads the load again `settle` seconds after it, then rests `pause` seconds."""
    stop = stop or threading.Event(); C = rules(); asked = next(p for p in C['load']('prompts.json')['prompts'] if p['id'] == 'short'); message = C['message'](asked)
    why = together(models, room, free); mode = 'sequential' if why else 'together'; context = min([CONTEXT] + [m['entry']['context'] for m in models if m['entry'].get('context')]) // 256 * 256   # what both can take
    at = datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%MZ'); runs, order, facts, texts, readings, live, began, n = [[], []], [], [None, None], ['', ''], [], {}, [], 0; warmup = []; given = [None, None]

    def halt():
        if stop.is_set(): raise BenchError('Stopped. Nothing was kept.')

    def rest(seconds): stop.wait(seconds); halt()

    def look(): r = sample(); readings.append(r); return reading(r)

    def quiet():
        end = time.monotonic() + patience
        while True:
            halt(); r = look()
            if time.monotonic() >= end or max(r['cpu_percent'] or 0, r['gpu_percent'] or 0) <= C['BUSY'] and r['memory_pressure'] == 'normal' and r['heat'] in ('normal', None): return r
            tell('Waiting until this Mac is quiet'); rest(5)

    def checked(i, v):
        """Ends the measurement if an answer was not given under the planned conditions."""
        if v['sha256'] != asked['sha256'] or v['context'] != context: raise BenchError('Both models could not be given the same limits (%s got room for %d tokens instead of %d), so they were not compared.' % (models[i]['name'], v['context'], context))
        if v['cached']: raise BenchError('The engine kept what it had read before, so a following answer would look too quick. Nothing was kept.')
        if not v['layers']: raise BenchError('The engine did not say whether it used the graphics chip, so nothing was kept.')
        facts[i] = facts[i] or v; texts[i] = texts[i] or v['text']; facts[i]['footprint'] = max(facts[i]['footprint'], v['footprint'])

    def one(i, kind):
        """One run of model i, whatever comes of it."""
        nonlocal n
        before = quiet(); n += 1; tell('Round %d of %d: %s, %s' % (len(began), rounds, models[i]['name'], 'loading and first answer' if kind == 'warm' else 'following answer'))
        v = kind == 'warm' and load(i) or live[i].ask(); halt(); rest(settle); after = look(); wrong = v.get('error')
        if not wrong: checked(i, v)
        r = dict(n=len(runs[i]) + 1, kind=kind, read_before=True, ms=v.get('ms') or dict(load=None, first_token=None, first_text=None, total=None), tokens=v.get('tokens') or dict(reasoning=0, answer=0), tokens_per_s=dict(read=None, write=v.get('write')),
                 peak_memory=[dict(how='footprint', size=dict(value=round(v['footprint'] / 1e9, 3), unit='GB'))] if v.get('footprint') else [], cut=bool(v.get('cut')), before=before, after=after, error=wrong and wrong[:200], why=[])
        r['why'] = C['run_faults'](r); runs[i].append(r); order.append([i, r['n']]); rest(pause); return v

    def load(i):
        """Starts the engine of model i, or says why there is no memory for it now."""
        m = models[i]
        try: admit(m.get('who') or m['name'], (m['need'] or LARGE) / GB)
        except RuntimeError as e: return dict(error=str(e), loading=True, memory=True)
        halt(); live[i] = Engine(m, message, context, python)

    def bad(i, v): return BenchError(v['error'] if v.get('memory') else '%s: %s' % (models[i]['name'], v['error']))

    def close(*which):
        for i in which or list(live):
            if i in live: live.pop(i).close()

    def alone(i):
        v = one(i, 'warm')
        if v.get('loading'): raise bad(i, v)
        one(i, 'kept'); close(i)

    def digest(x):   # in pieces, because one file can be 40 GB and Stop must not wait for it
        h = hashlib.sha256()
        while piece := x.read(2 ** 24): h.update(piece); halt()
        return h.hexdigest()

    watch = threading.Event()
    def watcher():   # Stop must not wait for an answer that is being written
        while not watch.wait(.1):
            if stop.is_set(): [e.kill() for e in list(live.values())]   # again and again: one may just have been started
    threading.Thread(target=watcher, daemon=True).start()
    try:
        files = []
        for m in models:   # also makes sure that the file was read before, so that every first answer starts from the same state
            tell('Working out the checksums of ' + m['name']); rows = []
            for f in m['files']:
                halt()
                with open(f, 'rb') as x: rows.append(dict(name=pathlib.Path(f).name[:120], bytes=f.stat().st_size, sha256=digest(x)))
            files.append(rows)
        def warm(i, m):
            tell('Loading %s once before the first round' % m['name']); v = load(i) or live[i].ask(); halt()
            if not v.get('error'):
                checked(i, v); warmup.append(dict(load=v['ms']['load'], total=v['ms']['total']))
                if cite:
                    tell('%s answers from given passages' % m['name']); s = live[i].ask(sourced()); halt()
                    given[i] = dict(error=s['error'][:200]) if s.get('error') else dict(coverage(s['text']), first_text=s['ms']['first_text'], write=s['write'], tokens=s['tokens']['answer'], memory=s['footprint'], cut=s['cut'], text=s['text'])
            return v

        def must(i, v):
            if v.get('error'): raise bad(i, v)

        x, y = models; must(0, warm(0, x))   # in the same way as in the rounds: the first load beside another engine can take far longer than the next ones
        if mode != 'together': close()
        v = warm(1, y)
        if mode == 'together' and v.get('loading'): mode, why = 'sequential', '%s could not be loaded beside %s' % (y['name'], x['name']); close(); v = warm(1, y)
        must(1, v); close(); rest(settle)
        for number in range(rounds):
            x, y = (0, 1) if number % 2 == 0 else (1, 0); began.append(x)
            if mode != 'together': alone(x); alone(y); continue
            v = one(x, 'warm')
            if v.get('loading'): raise bad(x, v)
            v = one(y, 'warm')
            if v.get('loading'):
                mode, why = 'changed', '%s could not be loaded beside %s, so from round %d on one was unloaded before the other was loaded' % (models[y]['name'], models[x]['name'], number + 1)
                close(y); one(x, 'kept'); close(x); alone(y); continue
            one(x, 'kept'); one(y, 'kept'); close()
            if any(runs[i][-k]['after']['memory_pressure'] not in ('normal', None) for i in (0, 1) for k in (1, 2)): mode, why = 'changed', 'memory became short with both loaded, so from round %d on one was unloaded before the other was loaded' % (number + 2)
    finally: watch.set(); close()
    for m, f in zip(models, facts):
        if not f: raise BenchError('%s did not answer once: %s' % (m['name'], next(r['error'] for r in runs[models.index(m)])))
    known = lambda k: [r[k] for r in readings if r[k] is not None]; records = []
    source = 'battery' if False in known('plugged') else 'mains' if known('plugged') else None; saving = True if True in known('low') else False if known('low') else None
    if source == 'battery' and any(known('plugged')): source = 'mains'   # plugged in or out meanwhile: the runs are marked for it
    for i, m in enumerate(models):
        a, b = facts[i]['layers']; on = 'all' if a >= b else 'some' if a else 'none'
        r = dict(v=1, data='measured', note='One of two models measured in turn by DENBOX AI (%s). Times are those of the engine, without the window. The first answer after loading is "warm", the next one with the model still loaded is "kept".' % mode, at=at,
                 app=mac['app'], machine=mac['machine'], os=mac['os'], power=dict(source=source, saving=saving, app_mode=mac['app_mode']), model=dict(name=m['name'][:120], repository=m['repository'], revision=m['revision'], format=m['format'], quantization=m['quantization'], files=files[i]),
                 runtime=dict(name=m['runtime'], version=m['version'] and (m['version'].split(', ')[0] if m['version'].startswith('llama.cpp ') else m['version'])[:120], backend='metal' if a else 'cpu', layers_on_gpu=on),
                 settings=dict(context_tokens=context, answer_limit_tokens=LIMIT, temperature=0, reasoning=False), prompt=dict(id='short', sha256=asked['sha256'], tokens=facts[i]['prompt']), runs=runs[i])
        records.append(dict(r, summary=C['summary'](r), verdict=C['verdict'](r)))
    if odd := [p for r in records for p in C['problems'](r)]: raise BenchError('The measurement came to its end, but its record is not in order, so nothing was kept: %s.' % odd[0])
    return dict(v=1, at=at, rounds=rounds, began=began, order=order, warmup=warmup, mode=mode, mode_why=why, question=message, same=records[0]['settings'] == records[1]['settings'] and all(r['prompt']['sha256'] == asked['sha256'] for r in records),
                keys=[m['key'] for m in models], records=records, versions=[m['version'] for m in models], comparable=comparable(records),
                memory=[dict(process=facts[i]['footprint'], file=m['entry']['size'] if m['entry']['runtime'] == 'llama' else 0) for i, m in enumerate(models)], texts=texts, given=given if cite else None)


def comparable(records):
    bad = sorted({w for r in records for w in r['verdict']['why']} - NOT_HERE); return dict(ok=not bad, why=bad)


# ---------- what is kept, and what the page says
def _read():
    try: v = json.loads(FILE.read_text())['rows']
    except (OSError, ValueError, KeyError, TypeError, RecursionError): return []
    return v if isinstance(v, list) else []


def keep(v):
    """Keeps the last 20 results on this Mac."""
    FILE.parent.mkdir(exist_ok=True); tmp = FILE.with_name('.measured.tmp'); tmp.write_text(json.dumps(dict(rows=([v] + _read())[:20]))); tmp.replace(FILE)


def results():
    """Newest first. A result whose records break the rules is left out: nobody can say what its numbers mean. Whether the two can be compared is
    judged by the rules of now, so that a result from before a change of them is not lost."""
    def good(v):
        try:
            C = rules()
            for r in v['records']: r['verdict'] = C['verdict'](r)
            v['comparable'] = comparable(v['records']); return all(C['problems'](r) == [] for r in v['records']) and len(v['records']) == 2 and bool(view(v))
        except Exception: return False
    return [v for v in _read() if good(v)]


MARK = dict(failed='It did not work', unmeasured='The load of this Mac could not be read', other_load='Disturbed by another program', memory='Memory was short', heat='This Mac was hot', power='The power cable was plugged in or out', short='The answer was too short for a speed',
            kind='It was not the kind of run it should be', numbers='Its times do not fit together')
UNFIT = dict(saving_power='it ran on battery or in Low Power Mode', too_few='there are too few undisturbed runs (at least 5 of each kind for each model)', unsteady='the runs of one kind lie too far apart (more than 20%, and for the first word more than a tenth of a second)')


def view(v):
    """A result in words and rows for the page. The middle values are only there if they can be compared."""
    a, b = v['records']; names = [r['model']['name'] for r in (a, b)]; whose = [r['model']['repository'] for r in (a, b)]
    if names[0] == names[1] and None not in whose and whose[0] != whose[1]: names = [n + ' · ' + w.split('/')[0] for n, w in zip(names, whose)]   # two publishers
    names = [n + ' (%s)' % 'AB'[i] for i, n in enumerate(names)] if names[0] == names[1] else names
    every = [(i, v['records'][i]['runs'][n - 1]) for i, n in v['order']]; odd = [r for _, r in every if r['why']]; s = a['settings']; m = a['machine']; g = lambda n: '%.1f GB' % (n / GB); sec = lambda n: ('%.3f s' if n < 100 else '%.2f s') % (n / 1000)
    lines = ['Measured %s UTC on this Mac: %s, %d GB of memory, %s %s (%s). DENBOX AI %s, mode %s.' % (v['at'].replace('T', ' ')[:-1], m['processor'], round(m['memory']['value']), a['os']['name'], a['os']['version'], a['os']['build'], a['app']['version'], a['power']['app_mode'])]
    for n, r in zip(names, (a, b)): lines.append('%s: %s, %s, run by %s%s.' % (n, r['model']['format'].upper(), r['model']['quantization'], r['runtime']['version'] or r['runtime']['name'], '' if r['runtime']['layers_on_gpu'] == 'all' else ', not wholly on the graphics chip'))
    lines += ['Both were asked the same: “%s” Limits for both: %s tokens of room, answers of at most %s tokens, temperature 0, no reasoning asked for. The question is %d and %d tokens long: every model counts in its own way, so tokens per second of two models are not the same amount of text.' % (
                  v['question'], format(s['context_tokens'], ','), format(s['answer_limit_tokens'], ','), a['prompt']['tokens'], b['prompt']['tokens']),
              'Each model was loaded and asked once before the first round, because a first load can take much longer than the next ones. That does not count: loading took %s and %s.' % tuple(sec(w['load']) for w in v['warmup']),
              '%d rounds; the model that begins changes with every round. A round is, for each model, the first answer after loading and one following answer.' % v['rounds'],
              'Both models were together in memory. They answered in turn, never at the same time.' if v['mode'] == 'together' else ('One after the other, not together in memory: %s.' if v['mode'] == 'sequential' else 'One after the other for a part of the rounds: %s.') % v['mode_why'],
              '%d of %d runs: disturbed or failed. They stay in the list below and are not in the middle values.' % (len(odd), len(every)) if odd else 'None of the %d runs was disturbed as far as it can be seen: the load of this Mac is read before and after each run, not during it.' % len(every),
              'Speed says nothing about how good the answers are.']
    table = []
    if v['comparable']['ok']:
        def row(label, kind, get, show):
            cells = []
            for r in (a, b):
                of = [x for x in r['runs'] if x['kind'] == kind]; x = [get(x) for x in of if not x['why']]; cells.append('%s (%s to %s), %d of %d runs' % (show(statistics.median(x)), show(min(x)).split(' ')[0], show(max(x)).split(' ')[0], len(x), len(of)))
            table.append([label] + cells)
        speed = lambda n: '%.0f tokens per second' % n if n >= 20 else '%.1f tokens per second' % n
        for kind, title in (('warm', 'First answer after loading'), ('kept', 'Following answer')):
            if kind == 'warm': row(title + ': loading', kind, lambda x: x['ms']['load'], sec)
            row(title + ': until the first word', kind, lambda x: x['ms']['first_text'], sec); row(title + ': until the end', kind, lambda x: x['ms']['total'], sec); row(title + ': writing', kind, lambda x: x['tokens_per_s']['write'], speed)
            row(title + ': length', kind, lambda x: x['tokens']['answer'], lambda n: '%d tokens' % n)
        table.append(['Highest memory use'] + [g(x['process'] + x['file']) + (' (engine %s, model file %s)' % (g(x['process']), g(x['file'])) if x['file'] else ' (engine with the model)') for x in v['memory']])
    runs = [dict(name=names[i], kind='first answer after loading' if r['kind'] == 'warm' else 'following answer', numbers='' if r['error'] else ' · '.join((['loaded in ' + sec(r['ms']['load'])] if r['kind'] == 'warm' else []) + ['first word after ' + sec(r['ms']['first_text']), 'end after ' + sec(r['ms']['total']), '%d tokens' % (r['tokens']['answer'] + r['tokens']['reasoning']), '%s per second' % r['tokens_per_s']['write']]),
                 marks='. '.join(MARK[w] + (': ' + r['error'].rstrip('.') if w == 'failed' and r['error'] else '') for w in r['why'])) for i, r in every]
    verdict = 'The two can be compared on this Mac.' if v['comparable']['ok'] else 'The numbers are not comparable: ' + '; '.join(UNFIT.get(w, w) for w in v['comparable']['why']) + '. The single runs are listed as they were.'
    return dict(at=v['at'], names=names, lines=lines, verdict=verdict, ok=v['comparable']['ok'], table=table, runs=runs, texts=v['texts'], given=cited(v, g, sec))


def cited(v, g, sec):
    """The answer from given passages: rows of its own, because it is one answer of each model and no middle value."""
    if not v.get('given') or None in v['given']: return None
    both = v['given']; row = lambda label, get: [label] + [get(x) if not x.get('error') else 'It did not work: ' + x['error'].rstrip('.') for x in both]
    size = [m['file'] for m in v['memory']]
    return dict(table=[row('Statements with the right passage', lambda x: '%d of %d' % (x['right'], x['of'])), row('With a wrong passage or none', lambda x: str(x['wrong'])), row('Not answered', lambda x: str(x['left']))] + (
                    [row('Until the first word', lambda x: sec(x['first_text'])), row('Writing', lambda x: '%s tokens per second' % x['write'] if x['write'] else 'not measured'),
                     ['Highest memory use until then'] + [g(x['memory'] + n) if not x.get('error') else 'not measured' for x, n in zip(both, size)]]),
                texts=[x.get('text', '') for x in both], about='Each model answered five questions once from the same six made-up passages. Counted is whether each number stands with just the passage that holds it. It is one answer of each: a sign, no proof, and not a part of the middle values.')


def machine(version, app_mode, ask=None):
    """What a record says about this Mac and this app. No serial number, computer name, user name or path."""
    ask = ask or (lambda *c: subprocess.run(c, capture_output=True, text=True, timeout=20).stdout.strip()); ctl = lambda n: ask('/usr/sbin/sysctl', '-n', n)
    try: gpu = json.loads(ask('/usr/sbin/system_profiler', 'SPDisplaysDataType', '-json'))['SPDisplaysDataType'][0]['sppci_model'][:120]
    except (ValueError, KeyError, IndexError, TypeError): gpu = None
    packaged = (HERE / 'MANIFEST.sha256').exists()
    return dict(app=dict(platform='mac', version=str(version), commit=None, changed=not packaged, build='packaged' if packaged else 'development'),
                machine=dict(model=ctl('hw.model') or 'unknown', processor=ctl('machdep.cpu.brand_string') or 'unknown', cores=int(ctl('hw.ncpu') or 1), memory=dict(value=round(int(ctl('hw.memsize')) / GB, 1), unit='GiB'), gpu=gpu, gpu_memory=None, driver=None),
                os=dict(name='macOS', version=ask('/usr/bin/sw_vers', '-productVersion') or 'unknown', build=ask('/usr/bin/sw_vers', '-buildVersion') or None), app_mode=app_mode)


if __name__ == '__main__' and sys.argv[1:] == ['worker']: worker()

"""The Compute control beside Send: what the owner may set for one answer, for one chat, or for a model, and what became of it.
A setting is offered only where the engine that answers really has it (offers()), and only with values it accepts. Nothing here promises a
share of the processor or of the graphics chip: no engine of DENBOX can keep one, so no such control exists. It reads this Mac and writes one
file of DENBOX (lab/compute.json); it changes no setting of macOS, of PerfLimiter or of another program.

A value is looked for in this order: this answer, this chat, this model, and then the settings of the app as they are without this file.
Legal cases, live voice, scheduled tasks and the agent have lengths of their own and never come here."""
import json, os, pathlib, re, runpy, subprocess, threading

HERE = pathlib.Path(__file__).resolve().parent
FILE = pathlib.Path('lab/compute.json')
V = 1                                       # the form of a profile. Another one is not guessed at: it counts as none
FIELDS = ('context', 'answer', 'threads', 'prompt_threads', 'gpu_layers')
NAMES = dict(context='Conversation and answer', answer='Longest answer', threads='Processor threads for writing', prompt_threads='Processor threads for reading', gpu_layers='Layers on the graphics chip')
UNITS = dict(context='tokens', answer='tokens', threads='threads', prompt_threads='threads', gpu_layers='layers')
FLAGS = dict(threads='--threads', prompt_threads='--threads-batch', gpu_layers='--gpu-layers')   # the only options of llama-server that can be set, by name
ANSWERS = (512, 1024, 2048)                 # shorter than the usual 3,072 (worker4.py); nothing longer is offered
SCOPES = ('answer', 'chat', 'model')
_lock = threading.Lock(); _known = {}


class Refused(ValueError):
    """The text is for the owner."""


def whole(v): return type(v) is int       # True is an int for Python, and 3.0 equals 3: neither is a number that somebody chose


# ---------- what an engine can do
def flags(server=None, version=None):
    """The options that this very build of llama-server has, asked from itself once for each build. An empty set when it does not say."""
    server = pathlib.Path(server or 'denbox-runtime/llama/llama-server')
    try: mark = (str(server.resolve()), server.stat().st_size, server.stat().st_mtime_ns)
    except OSError: return frozenset()
    if mark not in _known:
        try: said = subprocess.run([str(server.resolve()), '--help'], capture_output=True, text=True, timeout=30, stdin=subprocess.DEVNULL, env=dict(PATH='/usr/bin:/bin')).stdout
        except (OSError, subprocess.SubprocessError, ValueError): return frozenset()      # asked again the next time
        _known[mark] = frozenset(f for f in FLAGS.values() if re.search(r'(?m)^-.*%s(?=[ ,\t])' % re.escape(f), said))
    return _known[mark]


def cores():
    """The processor cores of this Mac, or None."""
    try: n = int(subprocess.run(['/usr/sbin/sysctl', '-n', 'hw.physicalcpu'], capture_output=True, text=True, timeout=5).stdout)
    except (OSError, ValueError, subprocess.SubprocessError): return None
    return n if 1 <= n <= 512 else None


_layers = {}


def layers(entry):
    """How many layers the engine can place: those the file names, and the output layer. None when the file does not say."""
    try:
        p = pathlib.Path(entry['path']) / entry['file']; s = p.stat(); mark = (str(p), s.st_size, s.st_mtime_ns)
        if mark not in _layers:
            facts, _ = runpy.run_path(str(HERE / 'doctor.py'))['gguf_header'](p); n = ((facts or {}).get('numbers') or {}).get('layers')
            _layers[mark] = n + 1 if whole(n) and 1 <= n <= 1000 else None
        return _layers[mark]
    except Exception: return None          # a file that cannot be read has no control, and the check before the answer says what is wrong with it


def offers(entry, steps, *, known=None, most=None, count=None):
    """What can be set for this model: [dict(id, name, unit, auto, values or least and most, evidence, why, when)]. `why` is there when it cannot be set, and says
    what is missing. steps: from budget.py, for the same model and pictures. known, most, count: the options of the build, the cores and the layers, for tests."""
    engine = (entry or {}).get('runtime'); out = []
    def add(field, why='', **more): out.append(dict(id=field, name=NAMES[field], unit=UNITS[field], auto=True, why=why, when=more.pop('when', 'the next answer'), **more))
    here = engine in ('bundled', 'llama', 'omlx'); elsewhere = 'Another program or provider runs this model, and it decides that itself.' if entry else 'No model is chosen.'
    values = [s['tokens'] for s in steps if s['tokens']] if here else []
    add('context', '' if values else elsewhere if not here else 'Every length needs the same memory with this model, so there is nothing to choose.', values=values, evidence='Worked out from the files of this model, for the pictures attached now.')
    add('answer', '' if here else elsewhere, values=list(ANSWERS) if here else [], evidence='DENBOX ends the answer there. An answer that needs more is cut, and says so.')
    if engine == 'llama':
        known = flags() if known is None else known; most = cores() if most is None else most; count = layers(entry) if count is None else count
        for f, top, least, missing in (('threads', most, 1, 'How many cores this Mac has could not be read.'), ('prompt_threads', most, 1, 'How many cores this Mac has could not be read.'), ('gpu_layers', count, 0, 'The file of this model does not say how many layers it has.')):
            bad = 'The packaged llama.cpp does not list the option %s.' % FLAGS[f] if FLAGS[f] not in known else '' if top else missing
            add(f, bad, least=least, most=None if bad else top, when='the engine starts anew for the next answer', evidence='Option %s of the packaged llama.cpp.' % FLAGS[f])
    else:
        why = 'MLX has no such option. It uses the graphics chip and shares the work itself.' if engine == 'bundled' else 'DENBOX has not checked such an option for your own oMLX.' if engine == 'omlx' else elsewhere
        for f in ('threads', 'prompt_threads', 'gpu_layers'): add(f, why)
    return out


def check(field, value, offer):
    """The value, if this engine takes it now. Refused says why not; nothing is rounded to something nobody chose."""
    o = next((o for o in offer if o['id'] == field), None)
    if not o: raise Refused('DENBOX does not know the setting “%s”.' % str(field)[:40])
    if o['why']: raise Refused('%s: %s' % (o['name'], o['why']))
    if not whole(value): raise Refused('%s takes a whole number.' % o['name'])
    if 'values' in o:
        if value not in o['values']: raise Refused('%s can be %s %s now, not %s.' % (o['name'], ', '.join(format(v, ',') for v in o['values']), o['unit'], format(value, ',')))
    elif not o['least'] <= value <= o['most']: raise Refused('%s can be %d to %d with this model on this Mac, not %s.' % (o['name'], o['least'], o['most'], format(value, ',')))
    return value


def shaped(v):
    """A profile in the form that is kept: {field: whole number}. Unknown fields and other kinds of values are refused, not dropped."""
    if v in (None, {}): return {}
    if not isinstance(v, dict) or len(v) > len(FIELDS): raise Refused('Those settings were not understood. Nothing was changed.')
    for k, n in v.items():
        if k not in FIELDS or not whole(n) or not 0 <= n <= 2 ** 20: raise Refused('Those settings were not understood. Nothing was changed.')
    return dict(v)


def resolve(offer, answer=None, chat=None, model=None):
    """{field: dict(value, scope)} for what counts, and the ones that cannot be used now: [(field, scope, why)]. A value of a wider scope takes the place of one that does not
    fit only for a chat or a model; one that was chosen for this very answer is refused aloud by the caller."""
    use, left = {}, []
    for f in FIELDS:
        for scope, p in (('answer', answer), ('chat', chat), ('model', model)):
            if not p or f not in p: continue
            try: use[f] = dict(value=check(f, p[f], offer), scope=scope); break
            except Refused as e: left.append((f, scope, str(e)))
    return use, left


def environment(use):
    """What the workers are told besides the length (budget.env). Nothing for a field that nobody set, so the engine then starts exactly as before."""
    out = {'HARBOR_COMPUTE': '1'} if use else {}
    if 'answer' in use: out['HARBOR_ANSWER'] = str(use['answer']['value'])
    options = {f: use[f]['value'] for f in FLAGS if f in use}
    if options: out['HARBOR_LLAMA'] = json.dumps(options, sort_keys=True)
    return out


def options(text):
    """The options for llama-server from HARBOR_LLAMA, as arguments. Read again here, beside the engine: only the three names, only whole numbers in bounds."""
    if not text: return []
    try: v = json.loads(text)
    except ValueError: raise Refused('The settings for the GGUF engine cannot be read, so it was not started.')
    top = cores() or 1
    if not isinstance(v, dict) or any(k not in FLAGS or not whole(n) or not (0 if k == 'gpu_layers' else 1) <= n <= (1001 if k == 'gpu_layers' else top) for k, n in v.items()): raise Refused('The settings for the GGUF engine are not valid, so it was not started.')
    return [x for k in FLAGS if k in v for x in (FLAGS[k], str(v[k]))]


# ---------- what is kept
class Profiles:
    """The settings of chats and models. A chat is named by its number; a model by its key and its revision: another revision has none."""
    def __init__(self, file=FILE): self.file = pathlib.Path(file)

    def all(self):
        try: v = json.loads(self.file.read_text())
        except (OSError, ValueError, RecursionError): return dict(v=V, chat={}, model={})
        ok = isinstance(v, dict) and v.get('v') == V and all(isinstance(v.get(s), dict) for s in ('chat', 'model'))
        return v if ok else dict(v=V, chat={}, model={})

    def get(self, scope, owner, revision=''):
        row = self.all()[scope].get(str(owner))
        try: return shaped(row['set']) if isinstance(row, dict) and row.get('revision', '') == (revision or '') else {}
        except (Refused, KeyError): return {}

    def set(self, scope, owner, values, revision=''):
        if scope not in ('chat', 'model') or not str(owner): raise Refused('Those settings were not understood. Nothing was changed.')
        values = shaped(values)
        with _lock:
            v = self.all()
            if values: v[scope][str(owner)] = dict(set=values, revision=revision or '')
            else: v[scope].pop(str(owner), None)
            v['chat'] = dict(list(v['chat'].items())[-2000:]); self._write(v)

    def forget(self, chats, only=False):
        """After chats were erased. Their numbers can be given again, so nothing of them may stay. only: the chats that are left, at the start of the app."""
        chats = {str(c) for c in chats}
        with _lock:
            v = self.all(); keep = {k: r for k, r in v['chat'].items() if (k in chats) == bool(only)}
            try:
                if keep != v['chat']: self._write(dict(v, chat=keep))
            except OSError: pass   # a full disk keeps neither the app from opening nor a chat from being deleted. Looked at again at the next start

    def _write(self, v):
        self.file.parent.mkdir(mode=0o700, exist_ok=True); tmp = self.file.with_suffix('.tmp')
        with open(tmp, 'w') as f: f.write(json.dumps(v)); f.flush(); os.fsync(f.fileno())
        tmp.replace(self.file)


# ---------- what became of it
def asked(use): return {f: dict(u) for f, u in use.items()}


def receipt(use, left, model, got=None):
    """What stands with an answer that had settings: what was asked for and where it was set, what the engine took, and what was measured. A value that the engine did not
    report is not there at all: nobody fills it in from what was asked."""
    got = got if isinstance(got, dict) else {}
    keep = lambda v: {f: v[f] for f in FIELDS if whole(v.get(f))} if isinstance(v, dict) else {}
    return dict(v=V, model=model, asked=asked(use), took=keep(got.get('took')), of=got['of'] if whole(got.get('of')) else None, left=[dict(field=f, scope=s, why=w) for f, s, w in left])

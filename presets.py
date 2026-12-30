"""Presets: a model of this Mac with instructions and settings of the owner's, under a name of its own, for the command line and the local API (docs/CLI.md). presets.json holds them.

A preset has no files of a model and no program in it. What a request says itself comes before the preset. Only the owner writes here, in the terminal or in Preferences, Local API: a key for answers can use a preset, never make one."""
import contextlib, fcntl, hashlib, json, os, pathlib, re

FILE = pathlib.Path('presets.json')
MOST, TEXT = 200, 20_000   # presets, and characters of the instructions
NAME = re.compile(r'[a-z0-9][a-z0-9._-]{0,59}')
NUMBERS = dict(temperature=(0, 2), top_p=(.01, 1), seed=(0, 2 ** 32 - 1), limit=(1, 16384))
FROM_OLLAMA = dict(temperature='temperature', top_p='top_p', seed='seed', num_predict='limit', stop='stop')


class Wrong(ValueError):
    """Why this is no preset, for the owner."""


def good(v):
    """A preset with nothing in it that is not known, or Wrong."""
    if not isinstance(v, dict) or not isinstance(v.get('model'), str) or not v['model'] or len(v['model']) > 300: raise Wrong('A preset needs a model of this Mac.')
    if strange := set(v) - {'model', 'system', 'stop', *NUMBERS}: raise Wrong('A preset cannot hold “%s”.' % sorted(strange)[0][:40])
    out = dict(model=v['model'])
    if v.get('system'):
        if not isinstance(v['system'], str) or len(v['system']) > TEXT: raise Wrong('The instructions have to be a text of up to %d characters.' % TEXT)
        out['system'] = v['system']
    for k, (low, high) in NUMBERS.items():
        x = v.get(k)
        if x is None: continue
        if type(x) not in ((int,) if k in ('seed', 'limit') else (int, float)) or not low <= x <= high: raise Wrong('%s has to be a%s number from %s to %s.' % (dict(limit='The length of an answer').get(k, k), ' whole' if k in ('seed', 'limit') else '', low, high))
        out[k] = x
    if v.get('stop'):
        if not isinstance(v['stop'], list) or len(v['stop']) > 8 or not all(isinstance(s, str) and 1 <= len(s) <= 100 for s in v['stop']): raise Wrong('Up to 8 texts of up to 100 characters can end an answer.')
        out['stop'] = v['stop']
    return out


def modelfile(text):
    """A preset from a Modelfile of Ollama. What it says beyond a model, instructions and settings is refused by name, so that nothing is lost without a word."""
    out, at, L = {}, 0, text.replace('\r\n', '\n').split('\n')
    while at < len(L):
        line = L[at].strip(); at += 1
        if not line or line.startswith('#'): continue
        word, _, rest = line.partition(' '); word = word.upper(); rest = rest.strip()
        if rest.startswith('"""'):
            rest = rest[3:]
            while '"""' not in rest:
                if at >= len(L): raise Wrong('A text in three quotation marks has no end.')
                rest += '\n' + L[at]; at += 1
            rest, after = rest.split('"""', 1)
            if after.strip(): raise Wrong('Something follows the end of a text in the same line.')
            rest = rest.strip('\n')
        elif len(rest) > 1 and rest[0] == rest[-1] == '"': rest = rest[1:-1]
        if word == 'FROM':
            if re.match(r'[./~]|.*\.gguf$', rest, re.I): raise Wrong('FROM names a file. Bring the model into DENBOX AI first (Preferences, Models), then use its name.')
            out['model'] = rest
        elif word == 'SYSTEM': out['system'] = rest
        elif word == 'PARAMETER':
            k, _, x = rest.partition(' '); x = x.strip(); x = x[1:-1] if len(x) > 1 and x[0] == x[-1] == '"' else x; to = FROM_OLLAMA.get(k.lower())
            if not to: raise Wrong('The setting “%s” is not supported here yet.' % k[:40])
            if to == 'stop': out.setdefault('stop', []).append(x); continue
            try: out[to] = float(x) if to in ('temperature', 'top_p') else int(x)
            except ValueError: raise Wrong('%s has to be a number.' % k[:40])
            if to == 'limit' and out[to] == -1: del out[to]   # no limit of its own
        elif word == 'LICENSE': pass   # that of the model stands with the model
        else: raise Wrong('“%s” of a Modelfile is not supported here. Supported are FROM, SYSTEM and PARAMETER.' % word[:40])
    return good(out)


def everything(path=FILE):
    """{name: preset}. A damaged file is said, never repaired by throwing it away."""
    try: v = json.loads(pathlib.Path(path).read_text('utf-8'))
    except FileNotFoundError: return {}
    except (OSError, ValueError, RecursionError): raise Wrong('presets.json is damaged. Mend it, or move it away, then make the presets again.')
    rows = v.get('presets') if isinstance(v, dict) else None
    if not isinstance(rows, dict): raise Wrong('presets.json is damaged. Mend it, or move it away, then make the presets again.')
    out = {}
    for n, p in rows.items():
        with contextlib.suppress(Wrong):
            if NAME.fullmatch(n): out[n] = good(p)
    return out


@contextlib.contextmanager
def change(path=FILE):
    path = pathlib.Path(path)
    with open(path.with_name('.presets.lock'), 'a') as gate:
        fcntl.flock(gate, fcntl.LOCK_EX); rows = everything(path); yield rows
        if len(rows) > MOST: raise Wrong('There can be up to %d presets.' % MOST)
        tmp = path.with_name('.presets.tmp')
        with open(os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC | os.O_NOFOLLOW, 0o600), 'w', encoding='utf-8') as f: f.write(json.dumps(dict(presets=rows), ensure_ascii=False, indent=1)); f.flush(); os.fsync(f.fileno())
        tmp.replace(path)


def named(name):
    if not isinstance(name, str) or not NAME.fullmatch(name): raise Wrong('A name has up to 60 small letters, digits, dots and dashes, and begins with a letter or a digit.')
    return name


def digest(model, preset):
    """The fingerprint of a preset: that of its model with all it adds."""
    return hashlib.sha256(json.dumps([model, {k: v for k, v in preset.items() if k != 'model'}], sort_keys=True).encode()).hexdigest() if model else None

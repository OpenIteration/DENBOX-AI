"""What was really tested. A result belongs to one exact combination: the revision of the model, the engine, the version of the engine,
the settings and the test. Text, pictures, answers as data, tools and controls are tested and kept each by itself (probes.py). If any of them is different now, the old result does not count and the model is shown as “not tested”.
Results from this Mac are in models/tested.json; the ones that come with DENBOX AI, from the Mac named in them, in tested.json beside
this file. A listing, a finished download or an estimate is never a result. `python3 tested.py` prints the table for the documentation."""
import datetime, hashlib, importlib.metadata, json, os, pathlib, platform, plistlib, re, runpy, subprocess, threading

HERE = pathlib.Path(__file__).resolve().parent
SHIPPED, FILE = HERE / 'tested.json', pathlib.Path('models/tested.json')
PROBE = dict(text='text-2', picture='picture-2', structured='structured-1', tools='tools-1', controls='controls-1', commands='commands-1')   # probes.py. Raise the number when a test changes.
ASKED = dict(text=1, picture=3, structured=1, tools=1, controls=4, commands=12)   # questions behind one result. So few that a model can pass or fail by chance, which the page says
SAY = dict(text='text', picture='pictures', structured='answers as data (JSON)', tools='tools', controls='controls by number in apps and web pages', commands='whole tasks in one app, one checked command at a time')
SITE = 'denbox-runtime/lib/python3.12/site-packages'
PARTS = ('revision', 'runtime', 'version', 'config', 'probe')
_lock = threading.Lock(); _llama = {}


def llama():
    if not _llama: _llama.update(runpy.run_path(str(HERE / 'llamacpp.py')))
    return _llama


def _read(path):
    try: v = json.loads(path.read_text())
    except (OSError, ValueError, RecursionError): return dict(rows=[], prints={})
    v = v if isinstance(v, dict) else {}
    return dict(rows=[r for r in v['rows'] if isinstance(r, dict) and isinstance(r.get('ok'), bool) and all(r.get(k) for k in PARTS)] if isinstance(v.get('rows'), list) else [],
                prints=v['prints'] if isinstance(v.get('prints'), dict) else {})


def _write(v):
    FILE.parent.mkdir(exist_ok=True); tmp = FILE.with_name('.tested.tmp'); tmp.write_text(json.dumps(v, indent=1)); tmp.replace(FILE)


def _keep(v):
    try: _write(v)
    except OSError: pass   # a full disk: the model stays “not tested”, which is true for the next start


def sees(entry):
    """Whether the model is loaded with its picture part. An MLX picture model that failed its picture test (blind) still is."""
    return bool(entry.get('mmproj')) if entry.get('runtime') == 'llama' else entry.get('kind') == 'vision' or bool(entry.get('blind'))


def version(entry):
    """The exact engine that would run this model now, from its files, or None if that cannot be known."""
    if entry.get('runtime') == 'llama':
        try: return pathlib.Path('denbox-runtime/llama/VERSION').read_text().strip()[:300] or None
        except (OSError, ValueError): return None
    if entry.get('runtime') == 'omlx':   # the owner's own installation: its version as the app itself states it. Only this one file is read
        try: v = plistlib.loads(pathlib.Path('oMLX.app/Contents/Info.plist').read_bytes()); return 'oMLX %s (%s)' % (v['CFBundleShortVersionString'], v['CFBundleVersion'])
        except (OSError, ValueError, KeyError, TypeError, AttributeError, plistlib.InvalidFileException): return None
    if entry.get('runtime') != 'bundled': return None   # a cloud provider or a connected program: not ours to know
    out = []
    for n in ('mlx', 'mlx-vlm' if sees(entry) else 'mlx-lm', 'transformers'):
        d = next(iter(importlib.metadata.distributions(name=n, path=[SITE])), None)
        if not d: return None
        out.append('%s %s' % (n, d.version))
    return ', '.join(out)


def named(v):
    """The engine in words. Two builds of the same llama.cpp are two programs, so the words say which one it was."""
    if not v.startswith('llama.cpp '): return v
    return v.split(', ')[0] + (', the program its makers publish' if '-bin-' in v else ', built by DENBOX AI' if 'own build' in v else '')


def config(entry):
    """The settings that a test answer depends on. For MLX the context is not reserved when a model starts, so nothing is said about it."""
    if entry.get('runtime') != 'llama': return dict(kind='vision' if sees(entry) else entry.get('kind') or 'text')
    return dict(kind='vision' if sees(entry) else 'text', context=llama()['window'](entry), options=' '.join(llama()['OPTIONS']))


def _files(entry):
    if entry.get('runtime') == 'llama': return llama()['files'](entry)
    more = [pathlib.Path(entry['adapter']) / n for n in ('adapter_config.json', 'adapters.safetensors')] if entry.get('adapter') else []   # a personal version is the model and these two
    return sorted(p for p in pathlib.Path(entry['path']).rglob('*') if p.is_file() and not any(x.startswith('.') for x in p.relative_to(entry['path']).parts)) + more


def _stamp(entry): return [[p.name, s.st_size, s.st_mtime_ns, s.st_ino] for p in _files(entry) for s in [p.stat()]]


def revision(key, entry, read=False):
    """The commit of a download, whose files were checked against it. For the owner's own files the SHA-256 of their content (of a list of
    such sums if there is more than one file): it is made when a test starts (read=True) and holds until a file changes."""
    c = entry.get('commit')
    if isinstance(c, str) and re.fullmatch('[0-9a-f]{40}', c) and not entry.get('imported'):
        return 'commit ' + c + (' ' + ' + '.join(n for n in (entry.get('file'), entry.get('mmproj')) if n) if entry.get('runtime') == 'llama' else '')   # one commit holds many GGUF models
    if not entry.get('path'): return None
    try:
        stamp = _stamp(entry); had = _read(FILE)['prints'].get(key)
        if isinstance(had, dict) and had.get('stamp') == stamp and isinstance(had.get('revision'), str): return had['revision']
        if not read or not stamp: return None
        sums = []
        for p in _files(entry):
            with open(p, 'rb') as f: sums.append((hashlib.file_digest(f, 'sha256').hexdigest(), p.name if entry['runtime'] == 'llama' else str(p.relative_to(entry['path'])) if p.is_relative_to(entry['path']) else p.name))
        if _stamp(entry) != stamp: return None   # changed while it was read
    except OSError: return None
    r = 'sha256 ' + (sums[0][0] if len(sums) == 1 else hashlib.sha256(''.join('%s  %s\n' % s for s in sums).encode()).hexdigest())
    with _lock: v = _read(FILE); v['prints'][key] = dict(stamp=stamp, revision=r); _keep(v)
    return r


def identity(key, entry, read=False, what='text'):
    return dict(revision=revision(key, entry, read), runtime=entry.get('runtime'), version=version(entry), config=config(entry), probe=PROBE[what])


def _ability(row): return str(row.get('probe')).rsplit('-', 1)[0]


def _sysctl(n): return subprocess.run(['/usr/sbin/sysctl', '-n', n], capture_output=True, text=True).stdout.strip()


def record(key, entry, before, result):
    """Keeps the result of one test. before: identity() from before it. If the model or the engine is another one now, it is
    not known what was tested, and nothing is kept. Returns the row, or None."""
    now = identity(key, entry, what=_ability(before))
    if any(before[k] != now[k] for k in ('revision', 'runtime', 'version')) or not all(now.values()): return None
    row = dict(now, ok=result.get('ok') is True, why=str(result.get('why') or '')[:300], key=key, name=str(entry.get('repo') or '').split('/')[-1] + (' · ' + entry['variant'] if entry.get('variant') else ''), date=datetime.date.today().isoformat(),
               mac='%s, %d GB, macOS %s' % (_sysctl('machdep.cpu.brand_string'), round(int(_sysctl('hw.memsize') or 0) / 2 ** 30), platform.mac_ver()[0]), **{k: result.get(k) for k in ('load_s', 'tokens_per_s', 'peak_gb')})
    with _lock:
        v = _read(FILE); v['rows'] = [r for r in v['rows'] if any(r[k] != row[k] for k in PARTS)][-799:] + [row]; _keep(v)
    return row


def peak(key, entry):
    """The most memory a test on this Mac used with exactly this revision, engine, version and settings, in 1,000,000,000 bytes, or None."""
    if entry.get('runtime') != 'bundled': return None
    try: now = identity(key, entry)
    except Exception: return None   # a damaged record
    same = [r for r in _read(FILE)['rows'] if now['revision'] and now['version'] and r['ok'] and all(r[k] == now[k] for k in PARTS[:-1])]
    return max((r['peak_gb'] for r in same if type(r.get('peak_gb')) in (int, float) and r['peak_gb'] > 0), default=None)


CHANGED = [('version', 'the engine has another version now'), ('config', 'it would run with other settings now'), ('probe', 'the test has changed since'), ('runtime', 'another engine runs it now')]


def look(key, entry):
    """_look(), but a damaged record of one model never empties the whole page."""
    try: return _look(key, entry)
    except Exception: return dict(state='untested', text='Not tested: the record of this model is damaged.', again=False, can={})


def _look(key, entry):
    """What is known about this model as it would run now: dict(state 'passed', 'failed' or 'untested' (of its text), text, again: whether
    a test here would help, can: True, False or None (not tested) for each ability by itself). `commands` is in it only if it was tested: that test runs when the owner asks for it."""
    can = {w: None for w in PROBE if (w != 'picture' or sees(entry)) and w != 'commands'}; runtime = entry.get('runtime')
    say = lambda state, text, again=False: dict(state=state, text=text, again=again, can=can)
    if runtime == 'omlx':   # only the two tests with controls exist for it, and only when the owner presses the button
        rows = _read(FILE)['rows'][::-1]; find = lambda w: next((r for now in [identity(key, entry, what=w)] for r in rows if all(now.values()) and all(r[k] == now[k] for k in PARTS)), None)
        r, whole = find('controls'), find('commands'); can = dict(controls=r and r['ok'], **({'commands': whole['ok']} if whole else {}))
        told = lambda r, w, what: 'Tested for %s on this Mac on %s with %s: %s Number of questions: %d. ' % (what, r.get('date'), r['version'], 'passed.' if r['ok'] else 'failed (%s).' % str(r.get('why')).rstrip('.'), ASKED[w])
        return say('untested', 'Runs with your own oMLX. ' + (told(r, 'controls', 'working with controls') if r else 'Not tested by DENBOX AI for working with controls.' + ' ' * bool(whole)) + (told(whole, 'commands', 'whole tasks with DENBOX CompControl') if whole else '') + ('Nothing else was tested.' if r or whole else ''))
    if runtime not in ('bundled', 'llama'): return say('untested', 'Not tested: DENBOX AI cannot see the exact version of the engine that runs it.')
    now = identity(key, entry); here = _read(FILE)['rows'][::-1]
    if not now['version']: return say('untested', 'Not tested: the version of the built-in engine is unknown.')
    if now['revision']:
        for rows, where in ((here, 'on this Mac'), (_read(SHIPPED)['rows'][::-1], '')):   # results of two Macs are never put together
            got = {w: next((r for r in rows if all(r[k] == dict(now, probe=PROBE[w])[k] for k in PARTS)), None) for w in [*can, 'commands']}; r = got['text']
            if not r: continue
            can.update({w: x and x['ok'] for w, x in got.items() if x or w != 'commands'}); parts = []
            for head, state in (('Passed', True), ('Failed', False), ('Not tested', None)):
                found = [SAY[w] + (' (%s)' % str(got[w]['why']).rstrip('.') if state is False and got[w].get('why') else '') for w in can if can[w] is state]
                if found: parts.append('%s: %s.' % (head, ', '.join(found)))
            return dict(say('passed' if r['ok'] else 'failed', 'Tested %s on %s with %s. %s' % (where or 'by DENBOX AI on another Mac (%s)' % r.get('mac'), r.get('date'), named(r['version']), ' '.join(parts) + ' Number of questions: %s. With so few, a model, above all a small one, can pass or fail by chance.' % ', '.join('%s %d' % (SAY[w], ASKED[w]) for w in can if can[w] is not None)), not where or not all(can.values())), date=r.get('date'), here=bool(where))
    old = next((r for r in here if r.get('key') == key and _ability(r) == 'text'), None)
    if old: return say('untested', 'Not tested as it is now: %s. The result of %s no longer counts.' % ('its files are different now' if old['revision'] != now['revision'] else next(t for k, t in CHANGED if old[k] != now[k]), old.get('date')), True)
    return say('untested', 'Not tested in this form. An earlier test answer did not record the engine version.' if entry.get('check') else 'Not tested.', True)


def coded(entry):
    """Whether this model did the coding tasks of our tests (tested.json, "coding"). A passed tool test is not that, nor are 8 of 12. Asked each time
    the page is drawn, so a missing or damaged file means no, and never an error."""
    try: rows = json.loads(SHIPPED.read_text())['coding']; return any((entry.get('runtime'), str(entry.get('repo')).split('/')[-1]) == (r['runtime'], r['name']) for r in rows)
    except (OSError, ValueError, KeyError, TypeError, RecursionError): return False


def table():
    """The tested combinations that come with DENBOX AI, for docs/MODEL_COMPATIBILITY.md."""
    out = ['| Model | Revision | Engine | Settings | Test | Result | Mac, date |', '|---|---|---|---|---|---|---|']
    for r in _read(SHIPPED)['rows']:
        out.append('| %s | `%s` | %s | %s | %s | %s | %s, %s |' % (r['name'], r['revision'], named(r['version']), r['config']['kind'] + (', context %d' % r['config']['context'] if 'context' in r['config'] else ''), '%s (%d question%s)' % (r['probe'], ASKED[_ability(r)], 's' * (ASKED[_ability(r)] > 1)),
                   ('passed: ' if r['ok'] else 'failed (%s): ' % r['why'].rstrip('.')) + ('%s tokens/s, ' % r['tokens_per_s'] if r.get('tokens_per_s') else '') + '%s GB, loaded in %s s' % (r['peak_gb'], r['load_s']), r['mac'], r['date']))
    return '\n'.join(out + [''] + ['- Not tested: ' + t for t in json.loads(SHIPPED.read_text()).get('untested', [])])


if __name__ == '__main__': print(table())

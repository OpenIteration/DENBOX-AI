"""Health checks, failure records and safe repairs. Runs in the app's own process; never runs a model.

What it does, and what problem each part solves:
- check(): reads the state of this Mac and of DENBOX (memory, disk, database, model files, runtime, code integrity).
- Journal: a bounded log of failures (worker exits, stalls, abnormal ends) with no chat content, so repeated
  failures can be noticed and offered safe mode instead of failing silently.
- Session marker: written at start and cleared at a clean quit, so the next launch knows the last one crashed.
- repair(): only safe, reversible steps. Nothing a person made is deleted.
"""
import hashlib, json, os, pathlib, platform, re, runpy, shutil, signal, sqlite3, subprocess, time

JOURNAL = pathlib.Path('health.jsonl')
SESSION = pathlib.Path('session.json')
KEEP = 400            # journal lines kept
CRASH_WINDOW = 1800   # seconds in which repeated abnormal ends count as a crash loop
CRASH_LOOP = 3
P = pathlib.Path


def now():
    return round(time.time(), 1)


import threading
_journal_lock = threading.Lock()


def record(kind, detail='', **extra):
    """Adds one event. Details are short technical words, never chat text."""
    line = json.dumps(dict(t=now(), kind=kind, detail=_redact()(str(detail))[:200], **extra))
    with _journal_lock:
        _write(line)


def _write(line):
    try:
        lines = JOURNAL.read_text().splitlines()[-(KEEP - 1):] if JOURNAL.exists() else []
        tmp = JOURNAL.with_suffix('.tmp')
        tmp.write_text('\n'.join(lines + [line]) + '\n')
        os.chmod(tmp, 0o600)
        tmp.replace(JOURNAL)
    except OSError:
        pass


def events(limit=60):
    try:
        lines = JOURNAL.read_text().splitlines()[-limit:]
    except OSError:
        return []
    out = []
    for l in lines:  # one damaged line must not hide the others
        try: e = json.loads(l)
        except ValueError: continue
        if isinstance(e, dict):
            if 'detail' in e: e['detail'] = _redact()(str(e['detail']))   # lines written before redaction existed
            out.append(e)
    return out


def clear_events():
    JOURNAL.unlink(missing_ok=True)


# ------------------------------------------------------------------ sessions and crash loops
def begin(version):
    """Called once at launch. Returns dict(abnormal=bool, loop=bool, safe=bool)."""
    abnormal = False
    try:
        last = json.loads(SESSION.read_text())
        if not last.get('clean'):
            abnormal = True
            record('abnormal_end', 'the previous session did not close normally', started=last.get('started'))
    except (OSError, ValueError):
        pass
    recent = [e for e in events(KEEP) if e['kind'] == 'abnormal_end' and e['t'] > time.time() - CRASH_WINDOW]
    loop = abnormal and len(recent) >= CRASH_LOOP
    safe = P('safe-mode').exists()
    SESSION.write_text(json.dumps(dict(started=now(), pid=os.getpid(), version=version, clean=False, safe=safe)))
    record('start', 'safe mode' if safe else '', version=version)
    return dict(abnormal=abnormal, loop=loop, safe=safe)


def end():
    try:
        s = json.loads(SESSION.read_text()); s['clean'] = True; s['ended'] = now()
        SESSION.write_text(json.dumps(s))
    except (OSError, ValueError):
        pass


def set_safe(on):
    if on:
        P('safe-mode').write_text('Safe mode: scheduled tasks, connected tools and voice warm-up are off until you leave it.\n')
    else:
        P('safe-mode').unlink(missing_ok=True)
    record('safe_mode', 'on' if on else 'off')


class Breaker:
    """Counts model-worker failures. After `limit` in `window` seconds the engine is DEGRADED and nothing is
    retried automatically; the owner sees why and can restart it. A success closes the breaker again."""
    def __init__(self, limit=3, window=600):
        self.limit, self.window, self.fails, self.state = limit, window, [], 'HEALTHY'

    def failed(self, why):
        t = time.time()
        self.fails = [f for f in self.fails if f > t - self.window] + [t]
        record('worker_failed', why)
        if len(self.fails) >= self.limit and self.state != 'DEGRADED':
            self.state = 'DEGRADED'; record('degraded', '%d failures in %d minutes' % (len(self.fails), self.window // 60))
        return self.state

    def worked(self):
        if self.state in ('DEGRADED', 'RECOVERY ATTEMPT'):
            record('recovered', 'a model request succeeded')
            self.state = 'RECOVERED'
        elif self.state == 'RECOVERED':
            self.state = 'HEALTHY'
        self.fails = []

    def restarting(self):
        self.state = 'RECOVERY ATTEMPT'; self.fails = []
        record('restart_engine', 'owner restarted the AI engine')


def gone(code):
    """For the owner: an engine was ended by a signal that DENBOX did not send. macOS does that when memory runs out, but does not say so."""
    if code == -signal.SIGALRM: return 'The AI engine did not answer for several minutes and was ended. Try again, or choose a smaller model.'
    return 'The AI engine ended unexpectedly. That happens when this Mac runs out of memory. Close unused applications or choose a smaller model, then try again.'


# ------------------------------------------------------------------ checks
def item(key, label, status, detail, fix=''):
    return dict(key=key, label=label, status=status, detail=detail, fix=fix)


def sysctl(name):
    try:
        return subprocess.run(['/usr/sbin/sysctl', '-n', name], capture_output=True, text=True, timeout=5).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return ''


def gb(n):
    return '%.1f GB' % (n / 1e9)


def model_root():
    """The model chosen in the app, as (label, folder, files [(name, size, sha256 or None)], kind). None: no model, or cloud."""
    import runpy
    if P('q4.json').exists(): json.loads(P('q4.json').read_text())   # a damaged record is reported, not silently skipped
    a = runpy.run_path('models.py')['active']()
    own = runpy.run_path('backends.py')['own']
    if not a or not own(a.get('runtime')):   # files somewhere else, so nothing to check here
        return None if not a else (a.get('address', '').split('://')[-1], None, [], 'cloud')
    if a['runtime'] == 'omlx':
        q4 = json.loads(P('q4.json').read_text())
        files = [(x['rfilename'], x['size'], (x.get('lfs') or {}).get('sha256')) for x in q4['siblings'] if x['rfilename'].endswith(('.safetensors', '.json', '.py'))]
        return (q4['id'].split('/')[-1], P(q4['id'].split('/')[-1]), files, a['kind'])
    files = [(f['name'], f['size'], f.get('sha256')) for f in a.get('files') or []]
    if not files:  # an imported folder: what is there now
        root = P(a['path']); files = [(str(f.relative_to(root)), f.stat().st_size, None) for f in root.rglob('*') if f.is_file()]
    return (a['repo'].split('/')[-1] + (' · ' + a['variant'] if a.get('variant') else ''), P(a['path']), files, a['kind'])


def bundle():
    """The DENBOX AI.app this code runs from, or None for a development copy."""
    real = P('release.py').resolve()
    for parent in real.parents:
        if parent.suffix == '.app' and (parent / 'Contents' / 'Info.plist').exists():
            return parent
    return None


def check(version, extra=()):
    """Every quick check. Each returns OK, WARN or FAIL with a plain explanation and what to do."""
    out = []
    mac = platform.mac_ver()[0]
    major = int(mac.split('.')[0] or 0) if mac else 0
    out.append(item('os', 'macOS', 'OK' if major >= 14 else 'FAIL', 'macOS %s' % mac, '' if major >= 14 else 'DENBOX AI needs macOS 14 or later.'))
    arm = platform.machine() == 'arm64'
    out.append(item('chip', 'Processor', 'OK' if arm else 'FAIL', (sysctl('machdep.cpu.brand_string') or platform.machine()), '' if arm else 'The local model needs Apple silicon.'))
    mem = int(sysctl('hw.memsize') or 0)
    out.append(item('memory', 'Memory', 'OK' if mem >= 32e9 else 'WARN' if mem >= 24e9 else 'FAIL', '%d GB unified memory' % round(mem / 2**30),   # memory is sold in binary units: a 48 GB Mac reports 51.5e9 bytes
                    
                    '' if mem >= 32e9 else 'Qwen4 needs about 25 GB free while it answers. Close other large apps first.'))
    pressure = sysctl('kern.memorystatus_vm_pressure_level')
    out.append(item('pressure', 'Memory pressure', 'OK' if pressure in ('', '1') else 'WARN', {'1': 'Normal', '2': 'Elevated', '4': 'Critical'}.get(pressure, 'Unknown'),
                    '' if pressure in ('', '1') else 'Close unused apps before asking Qwen4.'))
    free = shutil.disk_usage('.').free
    out.append(item('disk', 'Free disk space', 'OK' if free > 20e9 else 'WARN' if free > 5e9 else 'FAIL', gb(free) + ' free',
                    '' if free > 20e9 else 'Videos and pictures need space. Free some disk space.'))
    try:
        probe = P('.write-check'); probe.write_text('x'); probe.unlink()
        out.append(item('write', 'Data folder', 'OK', 'Writable: ' + short(P('.').resolve())))
    except OSError as e:
        out.append(item('write', 'Data folder', 'FAIL', 'Cannot write: %s' % type(e).__name__, 'Check the folder permissions in Finder (Get Info).'))
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(5) as pool:  # independent checks at the same time
        out.extend(pool.map(lambda f: f(), (database, runtime, model_quick, lambda: integrity(quick=True), network)))
    s = [e for e in events(KEEP) if e['kind'] == 'abnormal_end' and e['t'] > time.time() - 7 * 86400]
    out.append(item('crashes', 'Unexpected endings (7 days)', 'OK' if not s else 'WARN', '%d' % len(s), '' if not s else 'If this keeps happening, use Safe mode and export a diagnostic report.'))
    out.extend(extra)
    return out


def short(path):
    return str(path).replace(str(P.home()), '~')


def database():
    try:
        db = sqlite3.connect('file:history.db?mode=ro', uri=True, timeout=2)
        ok = db.execute('pragma quick_check').fetchone()[0]
        cols = {c[1] for c in db.execute('pragma table_info(turns)')}
        n = db.execute('select count(*) from turns').fetchone()[0]
        db.close()
        if ok != 'ok':
            return item('database', 'Chat database', 'FAIL', 'Damaged: ' + ok[:80], 'Export your chats now, then restore history.db from a backup.')
        missing = {'attached', 'extract', 'slot', 'active'} - cols
        if missing:
            return item('database', 'Chat database', 'WARN', 'Older layout (missing %s)' % ', '.join(sorted(missing)), 'Quit and reopen DENBOX AI to update it.')
        aside = sorted(f.name for f in P('.').glob('history.damaged-*.db'))
        if aside:   # see store.opened(): a history file that could not be read was kept under this name
            return item('database', 'Chat database', 'OK', 'Intact · %d messages. An earlier damaged history file is kept as %s' % (n, aside[-1]))
        return item('database', 'Chat database', 'OK', 'Intact · %d messages' % n)
    except sqlite3.Error as e:
        return item('database', 'Chat database', 'FAIL', '%s' % e, 'Quit DENBOX AI and reopen it. If it stays, restore history.db from a backup.')


def runtime():
    """DENBOX's own runtime must be there; oMLX and the speech, picture and video engines are optional extras."""
    if not P('denbox-runtime/bin/python3').exists() and not P('.venv/bin/python').exists():
        return item('runtime', 'Runtime', 'FAIL', 'The built-in Python runtime is missing', 'Download DENBOX AI again and replace the app in Applications. Your chats are kept separately.')
    extras = {'oMLX.app/Contents/MacOS/omlx-cluster-python': 'oMLX', 'speech/bin/python': 'speech', 'image/bin/mflux-generate-flux2': 'pictures', 'video/bin/ltx-2-mlx': 'video'}
    have = [label for path, label in extras.items() if P(path).exists()]
    return item('runtime', 'Runtime', 'OK', 'Built-in runtime present' + (' · extras: ' + ', '.join(have) if have else ' · no optional engines (speech, pictures, video)'))


def model_quick():
    try:
        m = model_root()
        if m is None:
            bad = __import__('runpy').run_path('models.py')['trouble']()
            if bad: return item('model', 'AI model', 'WARN', bad.split('. ')[0] + '.', 'Open Preferences, Models and choose a model.')
            return item('model', 'AI model', 'WARN', 'No model chosen yet', 'Open Preferences, Models to download one or choose cloud AI.')
        label, root, files, kind = m
        if kind == 'cloud':
            return item('model', 'AI model', 'OK', 'Answers come from another program you connected, at %s; its files are not checked here' % label if label else 'Cloud model chosen (Hugging Face Inference Providers); nothing to check on this Mac')
        bad = [n for n, size, _ in files if not (root / n).is_file() or (size is not None and (root / n).stat().st_size != size)]
        if bad:
            return item('model', 'AI model files', 'FAIL', '%s: %d of %d files missing or the wrong size (%s)' % (label, len(bad), len(files), ', '.join(bad[:3])),
                        'Open Preferences, Models, delete this model and download it again. Your chats are not affected.')
        return item('model', 'AI model files', 'OK', '%s · %d files, sizes match · reads %s' % (label, len(files), 'text and pictures' if kind == 'vision' else 'text only'))
    except (OSError, ValueError, KeyError) as e:
        return item('model', 'AI model files', 'FAIL', 'Could not read the model record (%s)' % type(e).__name__, 'Open Preferences, Models and choose the model again.')


def verify_models(progress=lambda done, total: None):
    """Full check: SHA-256 of every large model file against the pinned record. Takes a minute or two."""
    m = model_root()
    if not m or m[3] == 'cloud':
        return item('modelfull', 'Model fingerprints', 'WARN', 'No local model to check')
    label, root, entries, _ = m
    files = [dict(rfilename=n, size=size or 0, lfs=dict(sha256=h)) for n, size, h in entries if h]
    if not files:
        return item('modelfull', 'Model fingerprints', 'WARN', '%s has no published fingerprints (imported folder); sizes only' % label)
    total = sum(x['size'] for x in files) or 1
    done, bad = 0, []
    for x in files:
        p = root / x['rfilename']
        h = hashlib.sha256()
        try:
            with open(p, 'rb') as f:
                for block in iter(lambda: f.read(8 << 20), b''):
                    h.update(block); done += len(block)
                    progress(done, total)
        except OSError:
            bad.append(x['rfilename']); continue
        if h.hexdigest() != x['lfs'].get('sha256'):
            bad.append(x['rfilename'])
    small = model_quick()
    if bad:
        record('model_check', 'mismatch in %d files' % len(bad))
        return item('modelfull', 'Model fingerprints', 'FAIL', 'Changed or unreadable: ' + ', '.join(bad[:4]), 'Restore these files from a backup of the model folder.')
    record('model_check', 'all %d large files match' % len(files))
    return item('modelfull', 'Model fingerprints', 'OK' if small['status'] == 'OK' else small['status'], 'All %d large files match their SHA-256 (%s checked)' % (len(files), gb(total)))


def integrity(quick=False):
    """Packaged app: its signature and the program files against the manifest made at build time."""
    app = bundle()
    if not app:
        return item('integrity', 'Application files', 'OK', 'Development copy (no signed app to check)')
    if not quick:
        r = subprocess.run(['/usr/bin/codesign', '--verify', '--deep', '--strict', str(app)], capture_output=True, text=True, timeout=120)
        if r.returncode:
            record('integrity', 'signature invalid')
            return item('integrity', 'Application files', 'FAIL', 'The app signature is not valid: ' + r.stderr.strip()[-120:], 'Download DENBOX AI again and replace the app in Applications. Your chats are kept separately.')
    manifest = app / 'Contents' / 'Resources' / 'denbox' / 'MANIFEST.sha256'
    if not manifest.exists():
        return item('integrity', 'Application files', 'WARN', 'No file list in this build', 'Use a newer build of DENBOX AI.')
    bad = []
    for line in manifest.read_text().splitlines():
        digest, name = line.split('  ', 1)
        f = manifest.parent / name
        if not f.is_file() or (not quick and hashlib.sha256(f.read_bytes()).hexdigest() != digest):
            bad.append(name)
    if bad:
        record('integrity', 'files differ: %d' % len(bad))
        return item('integrity', 'Application files', 'FAIL', 'Missing or changed: ' + ', '.join(bad[:4]), 'Download DENBOX AI again and replace the app in Applications. Your chats are kept separately.')
    return item('integrity', 'Application files', 'OK', ('Signature valid, ' if not quick else '') + 'all program files present' + ('' if quick else ' and unchanged') + ' · ' + short(app))


def network():
    """Whether a network route exists. Sends nothing anywhere."""
    try:
        r = subprocess.run(['/sbin/route', '-n', 'get', 'default'], capture_output=True, text=True, timeout=5)
        up = r.returncode == 0 and 'interface:' in r.stdout
    except (OSError, subprocess.SubprocessError):
        up = False
    return item('network', 'Network', 'OK' if up else 'WARN', 'Connected' if up else 'Offline',
                '' if up else 'Chats, files and voice work offline. Web search, web pages and connections need a network.')


# ------------------------------------------------------------------ repair
def repair(staged_files=()):
    """Safe, reversible steps only. Returns what was done."""
    done = []
    for d in ('artifacts', 'drafts', 'hf-local'):
        if not P(d).is_dir():
            P(d).mkdir(mode=0o700); done.append('Recreated the %s folder' % d)
    for d in ('drafts', 'imports'):
        if not P(d).is_dir():
            continue
        keep = set(staged_files)
        old = [f for f in P(d).iterdir() if f.is_file() and not f.is_symlink() and f.name not in keep and f.stat().st_mtime < time.time() - 86400]
        if old:
            bin_ = P('repair-holding') / time.strftime('%Y%m%d-%H%M%S')
            bin_.mkdir(parents=True, exist_ok=True)
            for f in old:
                shutil.move(str(f), str(bin_ / f.name))
            done.append('Moved %d leftover temporary copies from %s to %s (nothing deleted)' % (len(old), d, bin_))
    for f in ('history.db',):
        if P(f).exists() and oct(P(f).stat().st_mode)[-3:] not in ('600', '644'):
            os.chmod(f, 0o600); done.append('Made %s private to you again' % f)
    try:
        db = sqlite3.connect('history.db', timeout=3)
        db.execute('pragma wal_checkpoint(TRUNCATE)'); db.close()
    except sqlite3.Error:
        pass
    record('repair', '; '.join(done) or 'nothing needed')
    return done or ['Nothing needed repair.']


# ------------------------------------------------------------------ report
SECRET = re.compile(r'(sk-[A-Za-z0-9]{8,}|gh[pousr]_[A-Za-z0-9]{20,}|xox[baprs]-[A-Za-z0-9-]{10,}|AKIA[0-9A-Z]{16}|eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,})')
_redactor = []


def _redact():
    """redact.redact from the app's code folder, loaded once; the older pattern above is kept as a second pass."""
    if not _redactor:
        here = pathlib.Path(__file__).resolve().parent
        _redactor.append(runpy.run_path(str(here / 'redact.py'))['redact'])
    return _redactor[0]


def report(version, checks, state):
    """A diagnostic report with no chat content, file names from chats, keys or personal paths."""
    lines = ['DENBOX AI diagnostic report', 'Made %s. It contains no chats, attachments, passwords or keys.' % time.strftime('%Y-%m-%d %H:%M'),
             'Version: %s' % version, 'AI engine: %s' % state, '']
    for c in checks:
        lines.append('[%s] %s: %s%s' % (c['status'], c['label'], c['detail'], (' | ' + c['fix']) if c['fix'] else ''))
    lines += ['', 'Recent events (newest last):']
    for e in events(80):
        lines.append('%s  %s  %s' % (time.strftime('%m-%d %H:%M:%S', time.localtime(e['t'])), e['kind'], e.get('detail', '')))
    text = _redact()('\n'.join(lines).replace(str(P.home()), '~'))
    return SECRET.sub('[removed]', text)

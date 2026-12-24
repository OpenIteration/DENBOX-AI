"""Repairs of the Diagnostics page (repairs.py): shown first, whole or not at all, checked again, undone where that is possible.
A made-up data folder. Failures are real: a call refused in the middle, a full disk, and a process ended by force at every step."""
import errno, json, os, pathlib, re, runpy, shutil, signal, sys, tempfile, threading, time, types
sys.dont_write_bytecode = True
here = pathlib.Path.cwd(); P = pathlib.Path; space = lambda d: types.SimpleNamespace(**d)
count = 0
def check(name, ok, detail=''):
    global count; count += 1
    if not ok: raise SystemExit('FAIL %s %s' % (name, str(detail)[:900]))
PRIVATE = 'Zebrafinch'   # stands in names and contents; no text may say it

def data():
    """A data folder with every fault a repair is for."""
    os.umask(0o077)
    for d in ('drafts', 'imports', 'restore-pending/artifacts', 'cases'): P(d).mkdir(parents=True)
    for i, f in enumerate(('drafts/%s-a.pdf' % PRIVATE, 'drafts/b.png', 'imports/b.png', 'imports/c.csv')): P(f).write_text(PRIVATE + str(i)); os.utime(f, (time.time() - 3 * 86400 - i,) * 2)
    P('drafts/waits.png').write_text('waits'); os.utime('drafts/waits.png', (1, 1)); P('drafts/new.txt').write_text('new')
    outside = P('../outside.txt'); outside.write_text('outside'); os.utime(outside, (1, 1))
    if not P('drafts/link').is_symlink(): P('drafts/link').symlink_to(outside.resolve())
    P('history.db').write_bytes(b'SQLite format 3\x00' + b'x' * 99); os.chmod('history.db', 0o666)
    P('health.jsonl').write_text(json.dumps(dict(t=1, kind='abnormal_end', detail='x')) + '\n')
    P('restore-pending/ready.json').write_text('{}'); P('restore-pending/history.db').write_text(PRIVATE); P('restore-pending/artifacts/one').write_text(PRIVATE)
    P('safe-mode').write_text('Safe mode\n'); P('cases/k').write_text(PRIVATE)
def erase(): P('remove-pending.json').write_text(json.dumps(dict(format=1, groups=['chats'], at=1.0)))
def picture(skip=()):
    """Every name with kind, rights and content. Dates of files too: a repair that is taken back leaves the files themselves alone. The mark for safe mode has one fixed text and may be written anew."""
    out = {}
    for p in sorted(P('.').rglob('*')):
        n, s = str(p), p.lstat()
        if n.split('/')[0] in skip: continue
        out[n] = (oct(s.st_mode), os.readlink(p) if p.is_symlink() else (p.read_bytes(), 0 if n == 'safe-mode' else s.st_mtime_ns) if p.is_file() else '')
    return out
RECORD = ('repair-undo.json', 'health.jsonl')   # what a repair notes about itself
STAGED = ['waits.png']
def make(ran=None, engine='RECOVERY ATTEMPT', older=(), safe=True):
    F = runpy.run_path(str(here / 'repairs.py')); H = runpy.run_path(str(here / 'health.py')); B = runpy.run_path(str(here / 'backup.py')); ran = [] if ran is None else ran
    r = F['Repairs'](space(B), space(H), lambda: list(STAGED), dict(restart=(lambda: ran.append('restart'), lambda: engine), reload=(lambda: ran.append('reload') or True, lambda: list(older))), safe)
    r.F, r.ran = F, ran; return r
class place:
    def __enter__(self): self.t = tempfile.TemporaryDirectory(); os.makedirs(self.t.name + '/data'); os.chdir(self.t.name + '/data'); data(); return self
    def __exit__(self, *a): os.chdir(here); self.t.cleanup()
def refused(f, *words):
    try: f()
    except Exception as e: return type(e).__name__ == 'Trouble' and all(w in str(e) for w in words) and PRIVATE not in str(e) or str(e)
    return 'nothing was refused'
KINDS = ('tidy', 'safe', 'unsafe', 'restart', 'reload', 'history', 'restore', 'removal')
def ready(what):
    """The state in which this repair is offered."""
    if what == 'removal': shutil.rmtree('restore-pending'); erase()
    if what == 'safe': P('safe-mode').unlink()
UNDO = {'tidy', 'safe', 'unsafe', 'removal'}

# 1. Before: what, where, what stays, whether it can be undone. Looking, and Cancel, which is not asking for it, change nothing.
for what in KINDS:
    with place():
        ready(what); r = make(); before = picture(); p = r.plan(what)
        check(what + ' says what will change', p['title'].endswith('?') and p['changes'] and all(p[k] for k in ('where', 'stays', 'undo', 'label', 'token')) and not p.get('nothing'), p)
        check(what + ' says whether it can be undone', p['undo'].startswith('Yes') == (what in UNDO) and p['undo'].split()[0].strip(',.:') in ('Yes', 'No'), p['undo'])
        check(what + ' names nothing of the owner', PRIVATE not in json.dumps(p) and str(P.home()) not in json.dumps(p) and 'steps' not in p, p)
        check(what + ' shown and cancelled leaves the data folder as it is', picture() == before and not r.ran, set(picture().items()) ^ set(before.items()))
with place(): check('an unknown repair is refused', refused(lambda: make().plan('../x'), 'unknown') is True and refused(lambda: make().do('undo', 'x'), 'undo') is True)

# 2. Done: exactly what was said, then the same check again. "Solved" only when it found nothing any more.
with place():
    r = make(); p = r.plan('tidy'); text = ' '.join(p['changes']); v = r.do('tidy', p['token']); held = {f.name: f.read_text() for f in P('repair-holding').glob('*/*')}
    check('the folders and copies are counted before', '4 leftover copies' in text and 'artifacts' in text and 'hf-local' in text and 'only for you' in text, text)
    check('copies are moved, none is lost under an equal name', len(held) == 4 and sorted(held.values()) == [PRIVATE + str(i) for i in range(4)], held)
    check('what waits, what is new and links stay', sorted(f.name for f in P('drafts').iterdir()) == ['link', 'new.txt', 'waits.png'] and P('../outside.txt').read_text() == 'outside')
    check('rights and folders are repaired', oct(P('history.db').stat().st_mode)[-3:] == '600' and P('artifacts').is_dir() and P('hf-local').is_dir()); check('solved after the same check', v['result'] == 'solved' and not v.get('plan'), v)
    check('its note is private to the owner', oct(P('repair-undo.json').stat().st_mode)[-3:] == '600'); check('the journal says nothing private', PRIVATE not in P('health.jsonl').read_text() and '"repair"' in P('health.jsonl').read_text())
with place():
    P('artifacts').write_text('in the way'); r = make(); p = r.plan('tidy'); v = r.do('tidy', p['token'])
    check('what DENBOX cannot repair is said before', any('artifacts' in c for c in p['blocked']), p); check('and is "still there" after', v['result'] == 'still there' and P('artifacts').read_text() == 'in the way', v)
with place():
    os.symlink(P('../').resolve(), 'repair-holding'); p = make().plan('tidy'); check('nothing is moved through a link out of the data folder', p['blocked'] and not any('leftover' in c for c in p['changes']), p)
with place():
    os.rename('drafts', '../elsewhere'); os.symlink(P('../elsewhere').resolve(), 'drafts'); r = make(); r.do('tidy', r.plan('tidy')['token']); check('a folder that is a link is left alone', len(list(P('../elsewhere').iterdir())) == 5)
def result(what, **k):
    with place(): ready(what); r = make(**k); v = r.do(what, r.plan(what)['token']); return v['result'], v['said'], r.ran, picture()
got = result('safe'); check('safe mode: whether it helps is not known yet', got[0] == 'not known' and 'safe-mode' in got[3], got[:2])
got = result('unsafe'); check('leaving safe mode: this run is still in it', got[0] == 'still there' and 'safe-mode' not in got[3] and 'open' in got[1], got[:2]); check('left before it began: solved', result('unsafe', safe=False)[0] == 'solved')
for engine, want in (('RECOVERY ATTEMPT', 'not known'), ('DEGRADED', 'still there'), ('HEALTHY', 'solved'), ('?', 'not known')): got = result('restart', engine=engine); check('restarted engine %s: %s' % (engine, want), got[0] == want and got[2] == ['restart'], got[:3])
check('loaded again: solved', result('reload')[0] == 'solved'); check('loaded again under the old limit: still there', result('reload', older=[('voice', 1)])[0] == 'still there')
got = result('history'); check('history cleared: solved, and only it', got[0] == 'solved' and 'health.jsonl' not in got[3] and 'history.db' in got[3], got[:2])
got = result('restore'); check('waiting restore given up', got[0] == 'solved' and not any(n.startswith('restore') for n in got[3]) and 'history.db' in got[3], got[:2]); got = result('removal'); check('waiting removal given up', got[0] == 'solved' and 'remove-pending.json' not in got[3], got[:2])
with place():
    r = make(engine=None); r.acts['restart'] = (lambda: None, lambda: 1 / 0); check('a check that fails is "not known"', r.do('restart', r.plan('restart')['token'])['result'] == 'not known')
    r.acts['restart'] = (lambda: 1 / 0, lambda: 'HEALTHY'); check('a repair that fails is never solved', refused(lambda: r.do('restart', r.plan('restart')['token']), 'did not work') is True)
with place(): P('restore-pending/plan.json').write_text('{}'); before = picture(); check('a restore that is half in place is not given up', refused(lambda: make().plan('restore'), 'open') is True and picture() == before)

# 3. Undo: the state from before, byte for byte. Said before, too. Not at all when a file has gone or is in the way.
for what in sorted(UNDO):
    with place():
        ready(what); before = picture(RECORD); r = make(); r.do(what, r.plan(what)['token']); after = picture(RECORD); check(what + ' changed something', after != before); offered = r.last(); mid = picture(); p = r.plan('undo')
        check(what + ' can be undone, and is shown first', offered and p['changes'] and p['undo'].startswith('No') and picture() == mid and PRIVATE not in json.dumps([p, offered]), (offered, p))
        r = make(); v = r.do('undo', p['token']); check(what + ' undone after a new start: all as before', picture(RECORD) == before, set(picture(RECORD).items()) ^ set(before.items())); check(what + ' undone: the same check says so', v['result'] in ('still there', 'not known') if what != 'safe' else v['result'], v)
        check(what + ' is undone once', make().last() is None and refused(lambda: make().plan('undo'), 'nothing') is True and refused(lambda: r.do('undo', p['token']), 'nothing') is True and picture(RECORD) == before)
with place():
    r = make(); r.do('tidy', r.plan('tidy')['token']); P('drafts/b.png').write_text('newer'); mid = picture()
    check('undo writes over nothing', r.last() is None and refused(lambda: r.plan('undo'), 'Nothing was changed') is True and picture() == mid)
with place():
    r = make(); r.do('tidy', r.plan('tidy')['token']); next(P('repair-holding').glob('*/c.csv')).unlink(); mid = picture(); check('undo is whole or not at all', refused(lambda: r.plan('undo'), 'Nothing was changed') is True and picture() == mid)
with place():
    r = make(); r.do('tidy', r.plan('tidy')['token']); P('artifacts/made.png').write_text('made since'); r.do('undo', r.plan('undo')['token']); check('undo keeps what was made since', P('artifacts/made.png').read_text() == 'made since' and len(list(P('imports').iterdir())) == 2)
with place():
    erase(); r = make(); r.do('removal', r.plan('removal')['token']); check('a removal does not come back beside a waiting restore', r.last() is None and refused(lambda: r.plan('undo'), 'Nothing was changed') is True)
with place():
    r = make(); r.do('tidy', r.plan('tidy')['token']); r.do('restart', r.plan('restart')['token']); check('a repair without undo leaves the last undo', r.last()['name'] == r.F['NAMES']['tidy'])
    note = json.loads(P('repair-undo.json').read_text())
    for bad in ([['move', '../outside.txt', 'drafts/x']], [['move', 'drafts/x', '/etc/hosts']], [['text', 'history.db', None, '']], [['run', 'x']], 'x', [['folder']]):
        P('repair-undo.json').write_text(json.dumps(dict(note, steps=bad))); mid = picture(); check('a changed note does nothing', r.last() is None and refused(lambda: r.plan('undo')) is True and picture() == mid, bad)

# 4. Twice in a row, and from two windows: what was not shown is not done.
for what in KINDS:
    with place():
        ready(what); a, b = make(), make(); p, q = a.plan(what), b.plan(what); a.do(what, p['token']); mid = picture(RECORD); v = b.do(what, q['token']) if what not in ('restart', 'reload') else dict(plan=1)
        check(what + ': an old preview is shown anew, nothing is done', v.get('plan') and 'result' not in v and picture(RECORD) == mid, v); check(what + ': then there is nothing to do', what in ('restart', 'reload') or v['plan']['nothing'], v)
with place():
    r = make(); p = r.plan('tidy'); P('drafts/late.pdf').write_text(PRIVATE); os.utime('drafts/late.pdf', (1, 1)); before = picture(); v = r.do('tidy', p['token']); check('one more file since the preview: asked again', v.get('plan') and '5 leftover' in ' '.join(v['plan']['changes']) and picture() == before, v)
    p = v['plan']; got = []; gate = threading.Barrier(2)
    def go(x):
        gate.wait()
        try: got.append(x.do('tidy', p['token']))
        except Exception as e: got.append(str(e))
    other = make(); ts = [threading.Thread(target=go, args=(x,)) for x in (r, r)]; [t.start() for t in ts]; [t.join() for t in ts]
    check('two at the same time: one repair', sum(isinstance(g, dict) and g.get('result') == 'solved' for g in got) == 1 and len(list(P('repair-holding').glob('*/*'))) == 5, got)

# 5. A failure at any point leaves the state from before. Every call that changes the disk is refused once, and from there on for a full disk.
CHANGES = ('os.rename', 'os.mkdir', 'os.chmod', 'os.remove', 'os.rmdir', 'open', 'os.truncate'); hooked = dict(on=False)
def touches(e, a): return e in CHANGES and (e != 'open' or (isinstance(a[1], str) and a[1][:1] in 'wax+' or not isinstance(a[1], str) and (a[2] or 0) & (os.O_WRONLY | os.O_RDWR))) and 'health' not in str(a[0])
def hook(e, a):
    if not hooked['on'] or not touches(e, a): return
    hooked['n'] += 1; n = hooked['n']
    if n == hooked['at'] if hooked['kind'] == 'once' else n >= hooked['at'] and e in ('os.mkdir', 'open'): hooked['hit'] = e; raise OSError(errno.ENOSPC, 'No space left on device')
sys.addaudithook(hook)
def broken(what, kind, undo=False):
    """Refuses call after call; returns how many points were tried."""
    for at in range(1, 99):
        with place():
            ready(what); r = make()
            if undo: r.do(what, r.plan(what)['token'])
            before, skip = picture(('health.jsonl',)), ('health.jsonl',); do = 'undo' if undo else what; p = r.plan(do); hooked.update(on=True, n=0, at=at, kind=kind, hit=None)
            try: v, why = r.do(do, p['token']), None
            except Exception as e: v, why = None, e
            hooked['on'] = False; name = '%s%s, %s refused at %d (%s)' % ('undo ' if undo else '', what, kind, at, hooked['hit'])
            if hooked['hit'] is None: check(name + ': worked', v and v.get('result'), why); return at - 1
            if v: check(name + ': only tidying up after it failed', make().plan(do).get('nothing') if not undo else make().last() is None, v); continue
            check(name + ': said, in plain words', type(why).__name__ == 'Trouble' and PRIVATE not in str(why), repr(why)); check(name + ': as before', 'as it was' in str(why) and picture(skip) == before, (str(why), set(picture(skip).items()) ^ set(before.items())))
            v = r.do(do, r.plan(do)['token']); check(name + ': works when tried again', v.get('result'), v)
points = sum(broken(w, k) for w in ('tidy', 'safe', 'unsafe', 'restore', 'removal') for k in ('once', 'full')) + sum(broken(w, k, True) for w in sorted(UNDO) for k in ('once', 'full'))

# 6. Ended by force at any point: the next start finds the state from before, or the finished repair. Never something between.
def ended(what, undo=False):
    seen = set()
    for at in range(1, 99):
        with place():
            ready(what); r = make()
            if undo: r.do(what, r.plan(what)['token'])
            do = 'undo' if undo else what; before = picture(RECORD); p = r.plan(do); pid = os.fork()
            if not pid:
                n = [0]
                def kill(e, a):
                    if touches(e, a):
                        n[0] += 1
                        if n[0] == at: os.kill(os.getpid(), signal.SIGKILL)
                sys.addaudithook(kill)
                try: r.do(do, p['token'])
                finally: os._exit(0)
            died = os.waitpid(pid, 0)[1] == signal.SIGKILL
            if not died: check('%s was ended at every point' % what, at > 3, at); return at - 1, seen
            F = runpy.run_path(str(here / 'repairs.py')); F['recover'](); F['recover'](); now = picture(RECORD)
            if what == 'restore' and not undo: runpy.run_path(str(here / 'backup.py'))['discard']() if now != before else None; now = picture(RECORD)
            left = [n for n in now if 'doing' in n or 'tmp' in n]; r = make()
            if now == before: seen.add('before'); v = r.do(do, r.plan(do)['token']); check('%s ended at %d: works at the next start' % (do, at), v.get('result'), v); now = picture(RECORD)
            else: seen.add('done')
            check('%s of %s ended at %d leaves nothing half done' % (do, what, at), not left and (undo and r.last() is None and P('safe-mode').exists() == (what != 'safe') or not undo and r.plan(what).get('nothing')), (left, now.keys()))
            if undo and what == 'tidy': check('all four copies are back', len(list(P('imports').iterdir())) == 2 and len(list(P('drafts').iterdir())) == 5, now.keys())
kills = 0
for w in ('tidy', 'safe', 'unsafe', 'restore', 'removal'): n, seen = ended(w); kills += n; check(w + ': both ends were met', 'before' in seen, seen)
for w in sorted(UNDO): kills += ended(w, True)[0]
with place():
    P('repair-doing.json').write_text('{"what": "ti'); before = picture(('repair-doing.json',)); F = runpy.run_path(str(here / 'repairs.py')); F['recover'](); check('a note cut short: no step had begun, nothing is moved', picture() == before)
    P('repair-doing.json').write_text(json.dumps(dict(what='tidy', at=1, steps=[['move', 'x', '../../y']]))); F['recover'](); check('a changed note is not followed', not P('repair-doing.json').exists() and picture() == before)

def cut(what, last):
    """The disk after a repair that was ended just before its last note (last=True), or with one more step open."""
    r = make(); steps = r._look(what)['steps']; P('repair-doing.json').write_text(json.dumps(dict(what=what, at=1, steps=steps)))
    for s in steps if last else steps[:-2]: r.F['_make'](s)
    return r
with place():
    cut('tidy', False); P('drafts/b.png').write_text('newer'); make().F['recover'](); held = [f.read_text() for f in P('repair-holding').glob('*/*')]
    check('putting back writes over nothing: both files are kept', P('drafts/b.png').read_text() == 'newer' and held == [PRIVATE + '1'] and not P('repair-doing.json').exists(), held)
with place():
    ready('removal'); cut('removal', True); make().F['recover'](); check('data to keep is not removed after all because the app ended before its last note', not P('remove-pending.json').exists() and make().last()['what'] == 'removal')

# 7. The app: no repair without the preview, the note is dealt with before anything else is opened, and nothing here reaches macOS.
app = (here / 'studio.py').read_text(); own = (here / 'repairs.py').read_text(); page = (here / 'health.js').read_text()
check('an interrupted repair is dealt with first', 0 < app.index("['recover']()") < app.index('backup.apply_removal('))
check('no way around the preview', not re.search(r"op=='(repair|restart|reload|safe|clear)'", app) and not re.search(r"run\('(repair|restart|safe|clear)'|healthAsk\('(reload|repair|restart|safe|clear)'|op:'(safe|repair)'", page))
check('repairs.py starts no program and opens no connection', not re.search(r'subprocess|socket|urllib|os\.system|Popen|osascript|tccutil|defaults |plctl|Library/', own))
check('erasing the chats covers what repairs set aside', {'repair-holding', 'repair-undo.json', 'repair-doing.json'} <= set(next(names for g, _, names in runpy.run_path('backup.py')['GROUPS'] if g == 'chats')))
print('PASS repairs: %d checks; %d refused calls and %d ends by force, each back to before or finished' % (count, points, kills))

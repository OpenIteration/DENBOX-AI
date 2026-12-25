"""Backup and restore of everything the owner keeps, with made-up data in a temporary folder: equal content after a
restore, unsafe archives refused, a restore killed at every step, a full disk, and data of older and newer versions."""
import contextlib, hashlib, json, os, pathlib, random, runpy, shutil, signal, sqlite3, stat, subprocess, sys, tempfile, types, zipfile
source = pathlib.Path.cwd(); P = pathlib.Path; bad = 0
load = lambda n: types.SimpleNamespace(**runpy.run_path(str(source / n)))
B = load('backup.py'); listing = sorted(os.listdir(source))
KEEP = ('history.db', 'session.json', 'artifacts', 'cases', 'knowledge', 'drafts', 'skills')


def check(name, test):
    global bad
    try: got = test(); ok = got is True
    except Exception as e: got, ok = '%s: %s' % (type(e).__name__, e), False
    bad += not ok; print(('PASS ' if ok else 'FAIL ') + name + ('' if ok else ' | ' + str(got)[:600]))


def content(root='.'):
    """Every file with what is in it; a database by its rows."""
    out = {}
    for top in KEEP:
        p = P(root) / top
        for f in [p] if p.is_file() else sorted(p.rglob('*')) if p.is_dir() else []:
            if not f.is_file() or f.name.endswith(('-wal', '-shm', '-journal')): continue
            name = f.relative_to(root).as_posix()
            if f.suffix == '.db':
                c = sqlite3.connect('file:%s?mode=ro' % f.resolve(), uri=True); tables = [r[0] for r in c.execute("select name from sqlite_master where type='table' and name not like 'sqlite_%' and name<>'skill_use' order by name")]   # skill_use: which skills are on, see below
                out[name] = {t: hashlib.sha256(repr(c.execute('select * from "%s"' % t).fetchall()).encode()).hexdigest() for t in tables}; c.close()
            else: out[name] = hashlib.sha256(f.read_bytes()).hexdigest()
    return out


def differs(a, b): return sorted(k for k in set(a) | set(b) if a.get(k) != b.get(k))


def fill():
    """Chats with branches and versions, attachments sent and waiting, an assistant, projects, notes, a character, prompts, a case and a document in Knowledge."""
    for n in ('artifacts', 'drafts', 'models', 'skills/letters'): P(n).mkdir(parents=True, exist_ok=True)
    store = load('store.py').Store(); do = lambda **x: store.manage(x); db = store.db
    A = load('attachments.py'); P('own.txt').write_text('The quay closes at nine.')
    store.setting('theme', 'Lighthouse'); store.setting('mascot.on', 'On')
    helper = do(action='assistantSave', name='Plain English', instructions='Be brief.', docs=[1])['assistantSaved']
    do(action='new', project='Garden', assistant=helper); room = store.current
    card = A.stage('own.txt', 'own.txt'); store.stage(room, card); first, _ = store.submit('What closes?', None, [card], [], A.DRAFTS)
    for i, text in ((first, 'The quay.'), (store.insert('And when?'), 'At nine.')): db.execute('update turns set response=? where id=?', (text, i))
    again = store.insert('And when?', slot=store.rows()[-1][4]); db.execute('update turns set response=?,stats=? where id=?', ('At nine o’clock.', '{"model":"made-up-4b"}', again)); db.commit()
    do(action='branch', id=first); do(action='draft', id=store.current, text='not sent yet')
    do(action='new', character='mascot'); store.stage(store.current, A.stage('own.txt', 'waiting.txt'))
    do(action='memoryAdd', project='Garden', text='The fern needs shade.'); do(action='promptSave', title='Short', text='Be short.')
    do(action='promptSave', id=store.prompts()[0][0], title='Short', text='Be very short.'); do(action='feedback', id=again, value='helpful')
    os.chmod(P('own.txt'), 0o600)
    here = lambda n: types.SimpleNamespace(**runpy.run_path(str(source / n)))
    here('caseingest.py').ingest('Harbour', 'own.txt', 'own.txt')
    k = here('knowledge.py'); kdb = k.connect(); k._model.append(None); k.add(kdb, 'own.txt', reader=here('caseingest.py')); kdb.close()   # words only: no need of the macOS model here
    P('skills/letters/SKILL.md').write_text('---\nname: letters\n---\nUse short words.')
    P('session.json').write_text('{"drafts": {"1": "typed"}}'); P('models/registry.json').write_text('{"made-up-4b": {"state": "READY"}}'); P('active-model.json').write_text('{"key": "made-up-4b"}')
    store.db.close()


def spoil():
    """The data changes after the backup."""
    s = load('store.py').Store(); s.manage(dict(action='new')); s.insert('newer'); s.db.close(); P('artifacts/newer.txt').write_text('newer'); P('session.json').write_text('{}')


def child(code):
    """Runs code in a process of its own that may kill itself."""
    return subprocess.run([sys.executable, '-I', '-c', 'import os,runpy,signal,sys,types\nB=types.SimpleNamespace(**runpy.run_path(%r))\n' % str(source / 'backup.py') + code], capture_output=True, text=True, timeout=60)


KILL = '''
left=[%d]
def deadly(f):
    def g(*a,**k):
        if left[0]==0: os.kill(os.getpid(),signal.SIGKILL)
        left[0]-=1; return f(*a,**k)
    return g
for n in ('replace','rename','mkdir','unlink','rmdir'): setattr(os,n,deadly(getattr(os,n)))
'''


@contextlib.contextmanager
def data(copy=None):
    """A folder of its own with a copy of the made-up data as the working folder."""
    with tempfile.TemporaryDirectory() as t:
        t = P(t).resolve()
        if copy: shutil.copytree(copy, t / 'data', symlinks=True)
        else: (t / 'data').mkdir()
        back = P.cwd(); os.chdir(t / 'data')
        try: yield t
        finally: os.chdir(back)


def refused(path, words=''):
    B.discard(); before = content()
    try: B.stage(path)
    except B.BackupError as e: return (words in str(e) and 'Nothing was changed' in str(e) and content() == before and not P('restore-pending').exists() and not P('restore-pending.incoming').exists()) or str(e)
    return 'accepted'


def change(src, dst, edit):
    """A copy of a backup; edit(name, data) gives (name, data) or None. The list is brought up to date afterwards."""
    with zipfile.ZipFile(src) as z: items = [(i.filename, z.read(i)) for i in z.infolist()]
    m = json.loads(dict(items)['manifest.json']); new = [r for n, d in items if n != 'manifest.json' and (r := edit(n, d))]
    m['files'] = [dict(name=n, size=len(d), sha256=hashlib.sha256(d).hexdigest()) for n, d in new]
    with zipfile.ZipFile(dst, 'w', zipfile.ZIP_DEFLATED) as z:
        for n, d in new: z.writestr(n, d)
        z.writestr('manifest.json', json.dumps(m))


with tempfile.TemporaryDirectory() as made:
    made = P(made).resolve(); base = made / 'base'; base.mkdir(); os.chdir(base); fill(); good = made / 'good.zip'
    busy = sqlite3.connect('knowledge/knowledge.db'); busy.execute('select count(*) from docs').fetchone()
    summary = B.make(good, 'test'); busy.close(); before = content(); os.chdir(source)
    new = made / 'new'; shutil.copytree(base, new); os.chdir(new); spoil(); after = content(); os.chdir(source)

    # ---- equal content after a restore
    with data(new) as t:
        models = [P(n).read_bytes() for n in ('models/registry.json', 'active-model.json')]
        B.stage(good); B.confirm(); r = B.apply_pending(); now = content()
        check('restore: chats, branches, attachments, assistant, notes, character, prompts, case and Knowledge are equal', lambda: not differs(before, now) or differs(before, now))
        c = sqlite3.connect('history.db'); use = c.execute('select source,name,scope from skill_use').fetchall(); c.close()
        check('restore: the skills are back, and none is on', lambda: P('skills/letters/SKILL.md').is_file() and use == [('', '*', 'new')] or use)
        check('restore: the newer data is kept complete', lambda: not (d := differs({k: v for k, v in after.items() if not k.startswith(('drafts', 'skills'))}, {k: v for k, v in content(r['kept']).items() if not k.startswith(('drafts', 'skills'))})) or d)
        check('restore: the records of downloaded models stay as they are', lambda: [P(n).read_bytes() for n in ('models/registry.json', 'active-model.json')] == models)
        check('restore: originals are read-only again and the folders private', lambda: all(not f.stat().st_mode & 0o222 for f in [*P('cases').rglob('originals/*'), *P('knowledge/originals').iterdir()]) and not any(P(n).stat().st_mode & 0o077 for n in ('history.db', 'artifacts', 'cases', 'knowledge')))
        def opens():
            s, aside = load('store.py').opened(); rooms = s.packet()['rooms']; branch = next(r for r in rooms if r[1].startswith('Branch')); card = s.staged(max(r[0] for r in rooms))[0]
            ok = not aside and s.assistants()[0][1] == 'Plain English' and s.db.execute('select parent from rooms where id=?', (branch[0],)).fetchone()[0] and P('drafts', card['file']).read_text() == 'The quay closes at nine.' and s.character(max(r[0] for r in rooms)) == 'mascot'
            s.db.close(); return bool(ok)
        check('restore: the app opens it; the branch knows its parent, the waiting attachment is there, the character answers', opens)
    with data() as t:
        B.stage(good); B.confirm(); B.apply_pending(); now = content(); check('restore on an empty Mac gives the same', lambda: not differs(before, now) or differs(before, now))
    with data(base) as t:   # a backup made by 0.16.0 has no waiting attachments and no skills: those in use stay
        change(good, t / 'old.zip', lambda n, d: None if n.startswith(('drafts/', 'skills/')) else (n, d)); B.stage(t / 'old.zip'); B.confirm(); B.apply_pending()
        check('restore of a backup without skills keeps the skills in use', lambda: P('skills/letters/SKILL.md').is_file())
    with data(base) as t:   # a file that changes while it is being copied
        real = zipfile._ZipWriteFile.close
        def close(w): real(w); w._zinfo.filename == 'session.json' and P('session.json').write_text('{"typed": "just after its copy was made"}')
        zipfile._ZipWriteFile.close = close
        try: B.make(t / 'busy.zip', 'test')
        finally: zipfile._ZipWriteFile.close = real
        check('backup: a file changed while the backup is written does not spoil it', lambda: bool(B.stage(t / 'busy.zip')))

    # ---- archives that must not get in
    with data(new) as t:
        raw = good.read_bytes(); x = t / 'x.zip'; chance = random.Random(53)
        def cuts():
            for n in [0, 1, 30, len(raw) // 3, len(raw) // 2, len(raw) - 400, len(raw) - 1]:
                x.write_bytes(raw[:n]); r = refused(x)
                if r is not True: return n, r
            return True
        check('refused: cut off at seven places', cuts)
        def moved():   # the end of the archive says that its list starts later than it does, so every file would begin before the archive
            at = raw.rindex(b'PK\5\6') + 16; x.write_bytes(raw[:at] + (int.from_bytes(raw[at:at + 4], 'little') + len(raw)).to_bytes(4, 'little') + raw[at + 4:]); return refused(x)
        check('refused: its own list is said to be somewhere else', moved)
        def flips():
            for n in range(150):
                at = chance.randrange(len(raw)); x.write_bytes(raw[:at] + bytes([raw[at] ^ (1 << chance.randrange(8))]) + raw[at + 1:])
                try: B.stage(x)
                except B.BackupError: continue
                if d := differs({k: v for k, v in before.items()}, content('restore-pending')): return at, d   # a changed date or attribute is harmless
                B.discard()
            return content() == after
        check('refused or harmless: one bit changed, at 150 places', flips)
        def zipped(items):
            with zipfile.ZipFile(x, 'w') as z: [z.writestr(n, d) for n, d in items]
            return x
        check('refused: a Word file', lambda: refused(zipped([('[Content_Types].xml', '<a/>'), ('word/document.xml', '<a/>')]), 'not a DENBOX AI backup'))
        check('refused: a backup of another program', lambda: refused(zipped([('manifest.json', '{"app":"Other","files":[]}')]), 'not a DENBOX AI backup'))
        check('refused: a list nested without end', lambda: refused(zipped([('manifest.json', '[' * 200000)]), 'cannot be read'))
        for name in ('../outside.txt', '/private/tmp/outside.txt', 'artifacts/../../outside.txt', 'models/registry.json', 'plugins/x/run.py', 'restore-pending/ready.json', 'History.db', 'artifacts\\..\\x'):
            check('refused: a member named %s' % name, lambda: (change(good, x, lambda n, d: (name, d) if n == 'session.json' else (n, d)), refused(x, 'not allowed'))[1])
        def link():
            with zipfile.ZipFile(good) as z, zipfile.ZipFile(x, 'w') as o:
                for i in z.infolist():
                    j = zipfile.ZipInfo(i.filename); j.external_attr = (stat.S_IFLNK | 0o777) << 16 if i.filename == 'session.json' else 0; o.writestr(j, z.read(i))
            return refused(x, 'link')
        check('refused: a link', link)
        check('refused: two names that are one file on a Mac', lambda: (change(good, x, lambda n, d: (n, d)), change(x, t / 'y.zip', lambda n, d: ('artifacts/A.txt', d) if n == 'session.json' else ('artifacts/a.txt', d) if n.startswith('skills') else (n, d)), refused(t / 'y.zip'))[2])
        def big():
            with zipfile.ZipFile(x, 'w', zipfile.ZIP_DEFLATED) as z: z.writestr('manifest.json', b' ' * 50_000_001)
            return refused(x, 'too large')
        check('refused: a list over 50 MB', big)
        def lying():   # says 10 bytes, holds 5 MB
            m = json.loads(zipfile.ZipFile(good).read('manifest.json')); small = dict(name='artifacts/bomb', size=10, sha256=hashlib.sha256(bytes(10)).hexdigest()); m['files'].append(small)
            with zipfile.ZipFile(good) as z, zipfile.ZipFile(x, 'w', zipfile.ZIP_DEFLATED) as o:
                for i in z.infolist(): i.filename == 'manifest.json' or o.writestr(i, z.read(i))
                o.writestr('artifacts/bomb', bytes(5_000_000)); o.filelist[-1].file_size = 10; o.writestr('manifest.json', json.dumps(m))
            return refused(x)
        check('refused: a member that holds more than it says', lying)
        usage = shutil.disk_usage; shutil.disk_usage = lambda p: types.SimpleNamespace(free=1000)
        try: check('refused: larger than the free space', lambda: refused(good, 'Not enough free disk space'))
        finally: shutil.disk_usage = usage
        check('nothing was written outside the data folder', lambda: sorted(p.name for p in t.iterdir()) == ['data', 'x.zip', 'y.zip'] and not P('/private/tmp/outside.txt').exists())

    # ---- killed at every step
    def killed(name, prepare, act, wanted):
        n = 0
        while True:
            with data(new) as t:
                if prepare: B.stage(good); prepare()
                r = child(KILL % n + act)
                if r.returncode == 0: break
                if r.returncode != -signal.SIGKILL: return check(name, lambda: r.stderr)
                second = child('r=B.apply_pending();print(bool(r and "error" in r))'); now = content(); kept = [content(d) for d in P('Backups').glob('before-restore-*')]
                which = 'old' if not differs(now, after) else 'new' if not {k for k in differs(now, before)} else 'mixed'
                whole = which != 'new' or any(not [k for k in differs(k_, after) if not k.startswith(('drafts', 'skills'))] for k_ in kept)
                if second.returncode or 'True' in second.stdout or which not in wanted or not whole or P('restore-pending').exists() or P('restore-pending.incoming').exists() or P('restore-done').exists():
                    return check(name, lambda: 'killed before step %d: data is %s (differs from new in %s), earlier data kept in %d folder(s), whole=%s, %s' % (n, which, differs(now, before)[:4], len(kept), whole, (second.stdout + second.stderr)[-300:]))
            n += 1
        check(name + ' (%d steps)' % n, lambda: n > 3 or 'only %d steps' % n)
    killed('killed while the backup is unpacked: the old data stays', None, 'B.stage(%r)' % str(good), ('old',))
    killed('killed while the backup takes the place of the data: the next start ends with one of them complete', B.confirm, 'B.apply_pending()', ('new',))
    names = ('history.db', 'session.json', 'artifacts', 'cases', 'knowledge')
    for moved, placed, empty in [(*x, e) for x in ((0, 0), (2, 0), (5, 0), (5, 1), (5, 3), (5, 5)) for e in ('', 'step.json', 'plan.json')]:   # 0.16.4 began and was cut short, and this version is opened next. empty: a power cut left this file so
        with data(new) as t:
            B.stage(good); B.confirm(); kept = P('Backups/before-restore-2026-01-01 000000'); kept.mkdir(parents=True); had = [n for n in names if P(n).exists()]
            for n in had[:moved]: os.replace(n, kept / n)
            for n in [n for n in names if P('restore-pending', n).exists()][:placed]: os.replace(P('restore-pending', n), n)
            P('restore-pending/step.json').write_text(json.dumps(dict(kept=str(kept), placing=moved == 5)))
            if empty: P('restore-pending/step.json').unlink(); P('restore-pending', empty).write_text('')
            r = B.apply_pending(); now = content(); k = content(kept)
            if check('a restore was cut short (%d moved, %d in place%s): this version finishes it' % (moved, placed, empty and ', %s empty' % empty), lambda: 'error' not in r and r['kept'] == str(kept) and not differs(now, before) and not [x for x in differs(k, after) if not x.startswith(('drafts', 'skills'))] and len(list(P('Backups').iterdir())) == 1 and not P('restore-pending').exists() or (r, differs(now, before)[:4], differs(k, after)[:4])): break
    for name, torn in [(n, x) for n in ('step.json', 'plan.json') for x in ('{', '[]', '{}', 'null')]:   # a file in a form that nobody writes is as good as none: the folders say how far it came
        with data(new) as t:
            B.stage(good); B.confirm(); kept = P('Backups/before-restore-2026-01-01 000000'); kept.mkdir(parents=True); [os.replace(n, kept / n) for n in names if P(n).exists()]; os.replace('restore-pending/history.db', 'history.db')
            P('restore-pending', name).write_text(torn); r = B.apply_pending()
            if check('a restore was cut short and %s is %s: this version finishes it' % (name, torn), lambda: 'error' not in r and not differs(content(), before) and not P('restore-pending').exists() or (r, differs(content(), before)[:4])): break
    for name in ('step.json', 'plan.json'):   # the power went when everything was in place and marked, but before the folder was cleared away
        with data(new) as t:
            B.stage(good); B.confirm(); kept = P('Backups/before-restore-2026-01-01 000000'); kept.mkdir(parents=True); [os.replace(n, kept / n) for n in names if P(n).exists()]
            for n in KEEP:
                if P('restore-pending', n).exists(): os.path.lexists(n) and os.replace(n, kept / n); os.replace(P('restore-pending', n), n)
            (kept / B.QUIET).touch(); P('restore-pending', name).write_text(''); r = B.apply_pending()
            check('a restore was complete but for the clearing away, %s empty: what was restored stays in use' % name, lambda: 'error' not in r and not differs(content(), before) and len(list(P('Backups').iterdir())) == 1 and not P('restore-pending').exists() or (r, differs(content(), before)[:4]))
    with data(new) as t:   # 0.16.4 looked at the backup with its own rules, which do not know skills. This version finishes the restore and looks again
        B.stage(good); B.confirm(); kept = P('Backups/before-restore-2026-01-01 000000'); kept.mkdir(parents=True); os.replace('history.db', kept / 'history.db')
        c = sqlite3.connect('restore-pending/history.db'); c.execute("delete from skill_use"); c.execute("insert into skill_use values('','letters','')"); c.commit(); c.close()   # as 0.16.4 leaves it: allowed
        P('restore-pending/step.json').write_text(json.dumps(dict(kept=str(kept), placing=False))); r = B.apply_pending(); done = B.settle_earlier(); again = B.settle_earlier(); c = sqlite3.connect('history.db'); use = c.execute('select name,scope from skill_use order by name').fetchall(); c.close()
        check('0.16.4 began a restore: no skill is on after it, and that is done once', lambda: 'error' not in r and done is True and again is False and use == [('*', 'new'), ('letters', 'new')] or (r, done, again, use))
    with data(new) as t:   # killed while a backup is written over an earlier one
        P('x.zip').write_bytes(b'earlier'); r = child('import zipfile\nw=zipfile.ZipFile.writestr\nzipfile.ZipFile.writestr=lambda *a,**k:os.kill(os.getpid(),9)\nB.make("x.zip","test")')
        check('killed while a backup is written: the earlier backup file is untouched', lambda: r.returncode == -9 and P('x.zip').read_bytes() == b'earlier' and content() == after or r)

    # ---- no space left
    real = os.replace
    for step in range(1, 40):   # each move fails once; the data is as it was, and the next start finishes the restore
        with data(new) as t:
            B.stage(good); B.confirm(); count = [0]
            def full(a, b):
                count[0] += 1
                if count[0] == step: raise OSError(28, 'No space left on device')
                return real(a, b)
            os.replace = full
            try: r = B.apply_pending()
            finally: os.replace = real
            if count[0] < step: break
            if not r or 'error' not in r: check('full disk at move %d of the restore' % step, lambda: 'not reported: %s' % r); break
            if differs(content(), after) or not B.pending(): check('full disk at move %d of the restore' % step, lambda: 'data changed: %s' % differs(content(), after)); break
            B.apply_pending()
            if d := differs(content(), before): check('full disk at move %d of the restore, then a new start' % step, lambda: d); break
    else: step = 0
    check('full disk at each of the moves of a restore: undone, still waiting, finished at the next start', lambda: count[0] < step and step > 5 or (step, count))
    with data(new) as t:   # neither forward nor back: the app opens with what there is, and the next start still finishes
        B.stage(good); B.confirm(); count = [0]
        def gone(a, b):
            count[0] += 1
            if count[0] >= 8: raise OSError(5, 'Input/output error')
            return real(a, b)
        os.replace = gone
        try: r = B.apply_pending()
        finally: os.replace = real
        check('moves fail for good half way: said so, with the folder that has the rest', lambda: 'Nothing is lost' in r['error'] and 'Backups/before-restore-' in r['error'] and P('Backups').is_dir() or r)
        s = load('store.py').Store(); s.insert('written in between'); s.db.close(); P('artifacts').mkdir(exist_ok=True); P('artifacts/between.txt').write_text('x')
        r = B.apply_pending(); now = content()
        check('and a new start finishes the restore and keeps what was written in between', lambda: 'error' not in r and not differs(now, before) and any(b'written in between' in f.read_bytes() for f in P(r['kept']).glob('history.db*')) and len([*P(r['kept']).rglob('between.txt')]) == 1 or (r, differs(now, before)))
    image = made / 'small.dmg'; mount = made / 'small'; mount.mkdir()
    ok = subprocess.run(['/usr/bin/hdiutil', 'create', '-size', '6m', '-fs', 'HFS+', '-volname', 'DENBOXTEST', '-quiet', str(image)], capture_output=True, timeout=60).returncode == 0 and \
        subprocess.run(['/usr/bin/hdiutil', 'attach', '-nobrowse', '-quiet', '-mountpoint', str(mount), str(image)], capture_output=True, timeout=60).returncode == 0
    if not ok: print('not tested: this Mac made no small disk image')
    else:
        try:
            shutil.copytree(new, mount / 'data'); os.chdir(mount / 'data')
            def plug():
                with open(mount / 'filler', 'wb', buffering=0) as f:
                    with contextlib.suppress(OSError):
                        while f.write(bytes(4096)): pass
            def says(f, words):
                try: f()
                except B.BackupError as e: return words in str(e) and not differs(content(), after) or str(e)
                return 'went through'
            check('small disk: a restore that does not fit is refused', lambda: says(lambda: B.stage(good), 'Not enough free disk space'))
            plug()
            check('full disk: a backup into the full disk is reported and leaves no part of a file', lambda: says(lambda: B.make(mount / 'b.zip', 'test'), 'could not be written') is True and not list(mount.glob('b.zip*')) and not P('.backup-work').exists() or says(lambda: B.make(mount / 'b.zip', 'test'), 'could not be written'))
            check('full disk: a backup to another disk is reported too', lambda: says(lambda: B.make(made / 'b.zip', 'test'), 'could not be written') is True and not list(made.glob('b.zip*')) or says(lambda: B.make(made / 'b.zip', 'test'), 'could not be written'))
            shutil.disk_usage = lambda p: types.SimpleNamespace(free=10 ** 12)   # the space is gone between the check and the unpacking
            check('full disk while unpacking: refused, the data in use untouched', lambda: says(lambda: B.stage(good), 'No space left'))
            (mount / 'filler').unlink(); B.stage(good); B.confirm(); plug(); r = B.apply_pending() or {}
            check('full disk at the start that applies a restore: the old or the new data, complete', lambda: not differs(content(), after if 'error' in r else before) or (r, differs(content(), after), differs(content(), before)))
        finally:
            shutil.disk_usage = usage; os.chdir(source); subprocess.run(['/usr/bin/hdiutil', 'detach', '-force', '-quiet', str(mount)], capture_output=True, timeout=60)

    # ---- data of older versions, and back to an older version
    def old(sql):
        c = sqlite3.connect('history.db'); c.executescript(sql); c.commit(); c.close()
    FIRST = "create table turns(id integer primary key,question text,response text,files text);insert into turns values(1,'one','first','[]'),(2,'two',null,'[]');"
    BEFORE = """create table turns(id integer primary key,question text,response text,files text,room integer default 1,slot integer,active integer default 1,kind text default '',stats text default '',attached text default '[]',extract text default '',partial text);
        create table rooms(id integer primary key,title text,project text default '',pin integer default 0,archive integer default 0,instructions text default '',fav integer default 0,temp integer default 0,trashed real default 0,updated real default 0,draft text default '',parent integer,assistant integer);
        insert into rooms(id,title,project,parent) values(1,'Main','Garden',null),(2,'Branch · Main','Garden',1);insert into turns(id,question,response,files,room,slot) values(1,'one','first','[]',1,1),(2,'one','first','[]',2,2);
        create table settings(k text primary key,v text);insert into settings values('current','2'),('theme','Harbor');"""
    with data() as t:
        old(FIRST); s = load('store.py').Store()
        check('the first version of the history opens: both messages are there, an unfinished one says so', lambda: [r[2] for r in s.rows()][0] == 'first' and 'Interrupted' in s.rows()[1][2] and P('history.before-v2.db').is_file()); s.db.close()
        kept = P('history.before-v2.db').read_bytes(); P('history.db').unlink(); load('store.py').Store().db.close()
        check('a new history that starts later leaves the copy from before the first upgrade as it was', lambda: P('history.before-v2.db').read_bytes() == kept)
    with data() as t:
        load('store.py').Store().db.close()
        check('a new history makes no copy of an earlier one', lambda: not P('history.before-v2.db').exists())
    with data() as t:
        s = load('store.py').Store(); i = s.insert('a task', kind='agent'); s.db.execute("update turns set response=cast('done' as blob),question=cast('a task' as blob),stats=? where id=?", (json.dumps(dict(run=[1])), i))
        s.db.execute("update rooms set title=cast('Garden' as blob),project=cast('Beds' as blob)"); s.db.execute("insert or replace into settings values('theme',cast('Dark' as blob))"); s.db.commit(); s.db.close()
        B.make(t / 'bytes.zip', 'x'); B.stage(t / 'bytes.zip'); B.confirm(); r = B.apply_pending(); s = load('store.py').Store()
        check('values of a restored history are text again, and a task number that is no number names no task', lambda: not r.get('error') and s.runs() == {} and json.dumps(s.packet()) and s.prefs['theme'] == 'Dark' and [x[1:3] for x in s.rows()] == [('a task', 'done')] or (r, s.rows()))
        s.db.close()
    with data() as t:
        old(BEFORE); B.make(t / 'v16.zip', '0.16.0'); s = load('store.py').Store()
        check('a history from before the characters opens: chats, branch, project and settings are kept', lambda: s.current == 2 and s.packet()['parent'] == 1 and s.prefs['theme'] == 'Harbor' and s.character() == '' and [r[2] for r in s.rows()] == ['first']); s.db.close()
    with data(new) as t:
        shutil.copy(source / 'backup.py', t); os.chdir(t); os.chdir('data')
        with data() as u:
            old(BEFORE); B.make(made / 'v16.zip', '0.16.0')
        B.stage(made / 'v16.zip'); B.confirm(); B.apply_pending(); s, aside = load('store.py').opened()
        check('a backup from before the characters is restored and opens', lambda: not aside and s.packet()['parent'] == 1 and s.character() == ''); s.db.close()
    def rewrite(path, **new):
        with zipfile.ZipFile(path) as z: items = [(i.filename, z.read(i)) for i in z.infolist()]
        with zipfile.ZipFile(path, 'w') as z: [z.writestr(n, json.dumps(dict(json.loads(d), **new)) if n == 'manifest.json' else d) for n, d in items]
    with data(new) as t:
        change(good, t / 'z.zip', lambda n, d: (n, d)); rewrite(t / 'z.zip', format=99)
        check('a backup of a later version is refused', lambda: refused(t / 'z.zip', 'newer version'))
    git = lambda name: subprocess.run(['/usr/bin/git', '-C', str(source), 'show', 'v0.16.0:' + name], capture_output=True)
    if git('store.py').returncode: print('not tested: the source of 0.16.0 is not in this copy (no version history)')
    else:
        with data(base) as t:
            for n in ('store.py', 'backup.py'): (t / n).write_bytes(git(n).stdout)
            S0, B0 = (types.SimpleNamespace(**runpy.run_path(str(t / n))) for n in ('store.py', 'backup.py')); was = content()['history.db']; s, aside = S0.opened()
            def back():
                rooms = s.packet()['rooms']; s.manage(dict(action='new')); i = s.insert('written by 0.16.0'); s.db.execute("update turns set response='yes' where id=?", (i,)); s.db.commit(); s.db.close()
                n = load('store.py').Store(); mascot = n.db.execute("select id from rooms where character='mascot'").fetchone()[0]; ok = not aside and rooms and n.character(mascot) == 'mascot' and n.prefs['mascot.on'] == 'On' and any('written by' in r[1] for r in n.rows()); n.db.close(); return bool(ok)
            check('0.16.0 opens and writes data of this version; coming back, the character is still set', back)
            def stated():
                try: B0.stage(good)
                except B0.BackupError as e: return 'newer version' in str(e) and 'Nothing was changed' in str(e) or str(e)
                return 'accepted'
            check('0.16.0 refuses a backup it cannot restore completely, and says why', stated)
check('the folder of the source is as it was', lambda: sorted(os.listdir(source)) == listing)
print('%s restore' % ('PASS' if not bad else 'FAIL (%d)' % bad)); sys.exit(1 if bad else 0)

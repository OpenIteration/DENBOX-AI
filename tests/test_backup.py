"""Backup and restore on synthetic data in a temporary folder: a round trip through the real chat store, every damaged
or unsafe backup refused with nothing changed, an unconfirmed restore never applied, a failed swap put back."""
import hashlib, json, os, pathlib, runpy, shutil, sqlite3, stat, tempfile, zipfile

here = pathlib.Path.cwd()
B = runpy.run_path(str(here / 'backup.py'))
Err = B['BackupError']


def refused(path, words):
    try: B['stage'](path)
    except Err as e:
        assert words in str(e) and 'Nothing was changed' in str(e), str(e)
        assert not B['PENDING'].exists() and not pathlib.Path('restore-pending.incoming').exists()
        return
    raise AssertionError('accepted: ' + words)


def rewrite(src, dst, change):
    """A copy of a backup with its members changed by change(name, data) -> (name, data) or None to drop it."""
    with zipfile.ZipFile(src) as z, zipfile.ZipFile(dst, 'w') as out:
        for i in z.infolist():
            r = change(i.filename, z.read(i))
            if r: out.writestr(r[0], r[1])


def fingerprint():
    out = {}
    for root in ('history.db', 'session.json', 'artifacts', 'cases', 'knowledge'):
        p = pathlib.Path(root)
        for f in ([p] if p.is_file() else sorted(p.rglob('*')) if p.exists() else []):
            if not f.is_file() or f.is_symlink() or f.name.endswith(('-wal', '-shm', '-journal')): continue
            if f.suffix == '.db':                                   # a database: compare what is in it, not its bytes
                c = sqlite3.connect('file:%s?mode=ro' % f.resolve(), uri=True)
                out[f.as_posix()] = hashlib.sha256('\n'.join(c.iterdump()).encode()).hexdigest(); c.close()
            else: out[f.as_posix()] = hashlib.sha256(f.read_bytes()).hexdigest()
    return out


with tempfile.TemporaryDirectory() as t:
    os.chdir(t)
    # Synthetic owner data, written through the real store.
    store, _ = runpy.run_path(str(here / 'store.py'))['opened']()
    db = store.db
    base = db.execute('select count(*) from rooms').fetchone()[0]     # the store starts with its own empty chat
    for n in range(3):
        db.execute("insert into rooms(title) values(?)", ('Synthetic chat %d' % n,))
    for n in range(7):
        db.execute("insert into turns(question,response,files) values(?,?,'[]')", ('question %d' % n, 'answer %d' % n))
    db.commit()
    pathlib.Path('artifacts/sub').mkdir(parents=True)
    pathlib.Path('artifacts/sub/note.md').write_text('# synthetic note ü\n')
    pathlib.Path('artifacts/pic.png').write_bytes(os.urandom(5000))
    pathlib.Path('cases').mkdir()
    c = sqlite3.connect('cases/cases.db'); c.execute('CREATE TABLE audit(id integer primary key, case_id integer, at real, event text, detail text)'); c.execute("insert into audit(event) values('case data')"); c.commit(); c.close()
    pathlib.Path('cases/cases.db-wal').write_bytes(b'side file, never copied')
    pathlib.Path('session.json').write_text('{"draft": "synthetic"}')
    os.symlink('/etc/hosts', 'artifacts/link-to-outside')            # a link is never followed or copied
    before = fingerprint()

    # 1. A backup of the open database.
    def snapshot(p):
        d = sqlite3.connect(p); db.backup(d); d.close()
    good = pathlib.Path('good.zip')
    s = B['make'](good, '0.15.0-test', history=snapshot)
    assert (s['chats'], s['messages']) == (base + 3, 7), s
    names = {f['name'] for f in s['files']}
    assert names == {'history.db', 'session.json', 'artifacts/sub/note.md', 'artifacts/pic.png', 'cases/cases.db'}, names
    assert not pathlib.Path('.backup-work').exists() and not pathlib.Path('good.zip.partial').exists()
    assert B['inspect'](good)['chats'] == base + 3
    print('ok  backup made: %d chats, 7 messages, 5 files, no links or side files' % (base + 3))

    # 2. Damaged and unsafe backups are refused before anything is unpacked.
    pathlib.Path('notzip.zip').write_bytes(b'not a zip at all'); refused('notzip.zip', 'not a readable .zip')
    rewrite(good, 'nolist.zip', lambda n, d: None if n == 'manifest.json' else (n, d)); refused('nolist.zip', 'no backup list')
    rewrite(good, 'newer.zip', lambda n, d: (n, json.dumps(dict(json.loads(d), format=99))) if n == 'manifest.json' else (n, d)); refused('newer.zip', 'newer version')
    rewrite(good, 'flipped.zip', lambda n, d: (n, d[:-1] + bytes([d[-1] ^ 1])) if n == 'artifacts/pic.png' else (n, d)); refused('flipped.zip', 'checksum does not match')
    rewrite(good, 'short.zip', lambda n, d: (n, d[:-10]) if n == 'session.json' else (n, d)); refused('short.zip', 'wrong size')
    rewrite(good, 'extra.zip', lambda n, d: (n, d)); zipfile.ZipFile('extra.zip', 'a').writestr('artifacts/smuggled.txt', 'x'); refused('extra.zip', 'does not match its list')

    def escape(n, d):
        if n == 'manifest.json':
            m = json.loads(d); m['files'][0]['name'] = '../outside.txt'; return n, json.dumps(m)
        return ('../outside.txt', d) if n == s['files'][0]['name'] else (n, d)
    rewrite(good, 'escape.zip', escape); refused('escape.zip', 'not allowed')
    for bad in ('/abs/path', 'artifacts/../../x', 'models/huge.safetensors', 'history.db-wal', 'artifacts/a\\b', 'artifacts'):
        assert not B['_safe_name'](bad), bad
    with zipfile.ZipFile(good) as z, zipfile.ZipFile('link.zip', 'w') as out:
        for i in z.infolist():
            if i.filename == 'artifacts/sub/note.md':
                j = zipfile.ZipInfo(i.filename); j.external_attr = (stat.S_IFLNK | 0o777) << 16; out.writestr(j, z.read(i))
            else: out.writestr(i, z.read(i))
    refused('link.zip', 'link')
    bad_db = pathlib.Path('bad.db'); bad_db.write_bytes(b'SQLite format 3\x00' + os.urandom(4000))
    def broken(n, d):
        if n == 'history.db': return n, bad_db.read_bytes()
        if n == 'manifest.json':
            m = json.loads(d)
            for f in m['files']:
                if f['name'] == 'history.db': f.update(size=bad_db.stat().st_size, sha256=hashlib.sha256(bad_db.read_bytes()).hexdigest())
            return n, json.dumps(m)
        return n, d
    rewrite(good, 'baddb.zip', broken); refused('baddb.zip', 'chat database in this backup')
    now = fingerprint(); assert now == before, [k for k in set(now) | set(before) if now.get(k) != before.get(k)]
    print('ok  10 damaged or unsafe backups refused, data unchanged')

    # 3. Checked but not confirmed: the next start discards it and changes nothing.
    B['stage'](good)
    assert B['pending']() is None and B['apply_pending']() is None and not B['PENDING'].exists()
    assert fingerprint() == before
    print('ok  an unconfirmed restore is never applied')

    # 4. A failed swap puts everything back and keeps the confirmed backup waiting.
    B['stage'](good); B['confirm']()
    real = os.replace; calls = []
    def flaky(a, b):
        calls.append(a)
        if str(a).startswith('restore-pending/artifacts'): raise OSError(28, 'No space left on device')
        return real(a, b)
    B['apply_pending'].__globals__['os'].replace = flaky
    try: r = B['apply_pending']()
    finally: B['apply_pending'].__globals__['os'].replace = real
    assert 'error' in r and 'left as it was' in r['error'], r
    assert fingerprint() == before and B['pending']() is not None
    shutil.rmtree('Backups')
    print('ok  a failed swap is undone; the backup stays waiting')

    # 5. The real restore: change the data, then apply the confirmed backup at "start-up".
    db.execute("insert into rooms(title) values('made after the backup')"); db.commit(); db.close()
    pathlib.Path('artifacts/sub/note.md').write_text('changed after the backup')
    pathlib.Path('artifacts/new.txt').write_text('new after the backup')
    r = B['apply_pending']()
    assert (r['chats'], r['messages']) == (base + 3, 7) and pathlib.Path(r['kept']).is_dir(), r
    after = fingerprint()
    assert after == before, [k for k in before if after.get(k) != before[k]]
    kept = pathlib.Path(r['kept'])
    assert (kept / 'artifacts/new.txt').read_text() == 'new after the backup'
    assert (kept / 'cases/cases.db-wal').exists() and (kept / 'artifacts/link-to-outside').is_symlink() and (kept / 'README.txt').exists()
    assert not B['PENDING'].exists() and B['apply_pending']() is None
    store2, set_aside = runpy.run_path(str(here / 'store.py'))['opened']()      # the app opens the restored history normally
    assert not set_aside and store2.db.execute('select count(*) from rooms').fetchone()[0] == base + 3
    store2.db.close()
    print('ok  restore applied: data matches the backup, newer data kept in', kept.as_posix())

    # 6. Writing to a folder that does not exist fails cleanly.
    try: B['make']('no/such/folder/x.zip', 'test'); raise AssertionError('wrote into a missing folder')
    except Err as e: assert 'could not be written' in str(e)
    assert not pathlib.Path('.backup-work').exists()
    print('ok  an unwritable destination is reported, nothing left behind')
    # What a new backup leaves out is named. The data in use keeps it.
    odd = pathlib.Path('odd'); odd.mkdir(); [(odd / f.name).symlink_to(f) for f in here.glob('*.py')]; [(odd / n).mkdir() for n in ('artifacts', 'drafts')]; os.chdir(odd); s = runpy.run_path('store.py')['opened']()[0]; s.insert('x'); assert B['make']('a.zip', 'x')['odd'] == ''
    s.db.executescript('create table extra(a); alter table rooms add column mood text;'); s.db.close(); assert B['make']('b.zip', 'x')['odd'] == 'extra, rooms.mood'; c = sqlite3.connect('history.db'); assert c.execute('select count(mood) from rooms').fetchone() and c.execute('select * from extra').fetchall() == []; c.close(); os.chdir('..')
    print('ok  a new backup names what it leaves out')
    # Whoever adds a table or a column has to add it to own.py too. Otherwise nobody could restore their own backup.
    new = pathlib.Path('new'); new.mkdir(); [(new / f.name).symlink_to(f) for f in here.glob('*.py')]; os.chdir(new); m = lambda n: runpy.run_path(n); db = m('store.py')['opened']()[0].db
    dev = m('devspace.py')['Dev'](db, print, print); m('extend.py')['Extend'](db, print, vault=object()); m('schedule.py')['Schedule'](db); (here / 'routing.py').exists() and m('routing.py')['Routes'](db, None); m('agent.py')['Agent'](db, dev, print, Exception)
    for i, c in enumerate((db, m('casestore.py')['connect'](), m('knowledge.py')['connect']())):
        new_parts = B['own'].foreign(c, i); assert not new_parts, new_parts; c.close()
    print('ok  own.py knows every part of the databases that the app makes')
    os.chdir(here)
print('backup: all checks passed')

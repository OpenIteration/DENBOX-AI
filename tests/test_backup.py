"""Backup and restore on synthetic data in a temporary folder: a round trip through the real chat store, every damaged
or unsafe backup refused with nothing changed, an unconfirmed restore never applied, a failed swap put back."""
import hashlib, json, os, pathlib, runpy, shutil, sqlite3, stat, subprocess, sys, tempfile, zipfile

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
                out[f.as_posix()] = hashlib.sha256('\n'.join(l for l in c.iterdump() if 'skill_use' not in l).encode()).hexdigest(); c.close()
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

    # A full or failing disk while the staged backup is looked at: it keeps waiting, and is not blamed. A database that cannot be read is said, not a crash.
    g = B['apply_pending'].__globals__; settle, apart = g['_settle'], g['own'].apart
    def full_disk(folder):
        try: raise sqlite3.OperationalError('database or disk is full')
        except sqlite3.Error as e: raise B['BackupError']('A database in this backup cannot be read (%s). Nothing was changed.' % e)
    def failing(*a): raise sqlite3.OperationalError('disk I/O error')
    def not_text(*a): b'\xff'.decode()
    for where, how, fake in (('_settle', settle, full_disk), ('apart', apart, failing)):
        g.__setitem__(where, fake) if where == '_settle' else setattr(g['own'], where, fake)
        try: r = B['apply_pending']()
        finally: g['_settle'], g['own'].apart = settle, apart
        assert 'still waiting' in r['error'] and B['pending']() is not None and fingerprint() == before, r
    g['own'].apart = not_text
    try: r = B['apply_pending']()
    finally: g['own'].apart = apart
    assert r['error'] and fingerprint() == before, r
    B['stage'](good); B['confirm']()
    print('ok  a full disk does not throw the waiting backup away')

    # 5. The real restore: change the data, then apply the confirmed backup at "start-up".
    db.execute("insert into rooms(title) values('made after the backup')"); db.commit(); db.close()
    pathlib.Path('artifacts/sub/note.md').write_text('changed after the backup')
    pathlib.Path('artifacts/new.txt').write_text('new after the backup')
    r = B['apply_pending']()
    assert (r['chats'], r['messages']) == (base + 3, 7) and pathlib.Path(r['kept']).is_dir(), r
    after = fingerprint()
    assert after == before, [k for k in before if after.get(k) != before[k]]
    assert sqlite3.connect('history.db').execute('select * from skill_use').fetchall() == [('', '*', 'new')]   # the one thing that differs: no skill is on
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
    # A name in a database that is not text: damage like any other. The app opens, and the damaged history is kept.
    def torn(f):
        c = sqlite3.connect(f, isolation_level=None); c.execute('create table odd(a)'); c.execute('pragma writable_schema=on'); c.execute("update sqlite_master set name=cast(x'6fff64' as text) where name='odd'"); c.close()
        try: sqlite3.connect(f).execute('select 1 from sqlite_master'); raise SystemExit('this database is not damaged')
        except UnicodeDecodeError: pass
    s = m('store.py')['opened']()[0]; s.insert('kept'); s.db.commit(); s.db.close(); files = ('history.db', 'cases/cases.db', 'knowledge/knowledge.db'); [torn(f) for f in files]; was = pathlib.Path('history.db').read_bytes()
    pathlib.Path('Backups/before-restore-1/x').mkdir(parents=True); assert B['settle_earlier']() is False   # an earlier restore: it does not keep the app from starting
    assert m('health.py')['database']()['status'] == 'FAIL', m('health.py')['database']()
    for f in ('casestore.py', 'knowledge.py'):
        try: m(f)['connect'](); raise SystemExit(f)
        except sqlite3.DatabaseError as e: assert 'malformed' in str(e)
    s, aside = m('store.py')['opened'](); kept = list(pathlib.Path('.').glob('history.damaged-*')); assert not aside and [k.read_bytes() for k in kept] == [was] and kept[0].name in s.mended and 'kept' in [r[1] for r in s.rows()] and s.insert('new'); s.db.close()
    print('ok  a name that is not text is damage like any other: the app opens with its messages, and the damaged history is kept')
    # After a restore nothing acts by itself: a waiting question waits for a press, and PerfLimiter is not connected
    back = pathlib.Path(t) / 'back'; back.mkdir(); [(back / f.name).symlink_to(f) for f in here.glob('*.py')]; [(back / n).mkdir() for n in ('artifacts', 'drafts')]; os.chdir(back)
    s = m('store.py')['opened']()[0]; m('extend.py')['Extend'](s.db, print, vault=object()); s.db.execute("insert into skill_use values('','mine','')"); s.db.execute("insert into plugin_versions(name,at,links,isOn) values('p','p','[]',1)"); skill = lambda: dict(s.db.execute('select name,scope from skill_use').fetchall())   # '' is: on, in every project
    s.wait('What waits?', []); s.setting('perflimiter', '1'); s.setting('search.service', 'tavily'); s.setting('search.address', 'https://search.example.org'); s.setting('theme', 'Dark'); s.db.execute("insert into rooms(title,waiting) values('odd','[1]')"); s.db.commit(); s.db.close(); B['make']('b.zip', 'x'); B['stage']('b.zip'); B['confirm'](); assert not B['apply_pending']().get('error')
    s = m('store.py')['opened']()[0]; w = s.waits(1); assert w['q'] == 'What waits?' and w['why'] and s.prefs['perflimiter'] == '0' and s.prefs['search.service'] == s.prefs['search.address'] == '' and s.prefs['theme'] == 'Dark' and [r[0] for r in s.waiting()] == [1], (w, s.waiting())
    assert skill() == {'mine': 'new', '*': 'new'} and s.db.execute('select max(isOn) from plugin_versions').fetchone()[0] == 0, skill()
    print('ok  a question that waited is not asked by itself after a restore, PerfLimiter is not connected, no search service is in use, no skill is on')
    # 0.16.4 finished a restore and left its own mark: it did not know skills, waiting questions and kept versions
    s.db.execute("update skill_use set scope='' where name='mine'"); s.db.execute("delete from skill_use where name='*'"); s.db.execute('update plugin_versions set isOn=1'); s.db.commit(); s.wait('And this?', []); s.setting('perflimiter', '1'); [k.unlink() for k in pathlib.Path('Backups').glob('*/' + B['QUIET'])]; [(k / '.switched-off').touch() for k in pathlib.Path('Backups').iterdir()]
    assert B['settle_earlier']() and skill() == {'mine': 'new', '*': 'new'} and s.waits(1)['why'] and s.db.execute('select max(isOn) from plugin_versions').fetchone()[0] == 0 and s.db.execute("select v from settings where k='perflimiter'").fetchone()[0] == '0' and B['settle_earlier']() is False
    print('ok  what 0.16.4 did not know is switched off by this version')
    # An earlier restore and a database that stays damaged: the others are switched off once, not at every start
    trust = lambda v=None: s.db.execute('select max(trusted) from folders').fetchone()[0] if v is None else (s.db.execute('update folders set trusted=?', (v,)), s.db.commit()); m('devspace.py')['Dev'](s.db, print, print); s.db.execute("insert into folders(path,opened,trusted) values('/x',1,1)"); s.db.commit()
    shutil.rmtree('Backups'); pathlib.Path('Backups/before-restore-1/x').mkdir(parents=True); m('casestore.py')['connect']().close(); torn('cases/cases.db'); mark = pathlib.Path('Backups/before-restore-1', B['QUIET'])
    assert B['settle_earlier']() is True and trust() == 0 and not mark.exists(); trust(1); assert B['settle_earlier']() is False and B['settle_earlier']() is False and trust() == 1 and not mark.exists()
    pathlib.Path('cases/cases.db').unlink(); assert B['settle_earlier']() is False and mark.exists() and trust() == 1 and [f.name for f in mark.parent.iterdir() if f.is_file()] == [B['QUIET']]; s.db.close()
    print('ok  a database that stays damaged does not switch the others off again at every start')
    # A value that nobody can read does not keep the rest from being switched off, whichever it is
    s.db.close(); x = lambda *a: (c := sqlite3.connect('history.db'), c.execute(*a), c.commit(), c.close()); one = lambda q: sqlite3.connect('history.db').execute(q).fetchone()[0]; m('extend.py')['Extend'](sqlite3.connect('history.db'), print, vault=object()); bad, deep = "cast(x'ff41' as text)", '[' * 200000
    clean = pathlib.Path('history.db').read_bytes()
    for a in (('insert into plugins(name) values(%s)' % bad,), ("insert into plugins(name) values(x'ff41')",), ('update rooms set waiting=%s' % bad,), ('update rooms set waiting=?', (deep,)), ("insert into plugin_versions(name,at,links) values('a','a',?)", (deep,)), ("insert into plugin_versions(name,at,links) values('a','a',%s)" % bad,), ("insert into plugin_versions(name,at,links) values(%s,'a','[]')" % bad,)):
        [pathlib.Path('history.db' + e).unlink(missing_ok=True) for e in ('-wal', '-shm', '-journal')]; pathlib.Path('history.db').write_bytes(clean); x('update folders set trusted=1'); x("insert or replace into links(id,name,kind,target,isOn) values(7,'k','program','[\"/x\"]',1)"); x(*a)
        shutil.rmtree('Backups'); pathlib.Path('Backups/before-restore-1/x').mkdir(parents=True); assert B['settle_earlier']() is True and (one('select max(trusted) from folders'), one('select isOn from links')) == (0, 0), a
        x('update folders set trusted=1'); x('update links set isOn=1'); x(*a) if 'rooms' in a[0] else None; B['make']('c.zip', 'x'); B['stage']('c.zip'); B['confirm'](); r = B['apply_pending'](); assert not r.get('error') and (one('select max(trusted) from folders'), one('select isOn from links')) == (0, 0), (a, r)
    print('ok  a value that cannot be read does not keep the rest from being switched off')
    # The number of a connection leads to its passwords and its private folder. After a restore it still belongs to the same program or address, or there is a new one
    x('delete from links'); add = lambda i, target, env='{}': x("insert into links(id,name,kind,target,env) values(?,?,'program',?,?)", (i, 'c%d' % i, json.dumps(target), env)); have = lambda: {n: i for i, n in sqlite3.connect('history.db').execute('select id,name from links')}
    x('delete from plugin_versions'); x('delete from plugins'); add(5, ['/bin/a']); add(6, ['/bin/b']); add(7, ['/bin/c'], '{"URL":"https://one.example"}'); add(8, ['/bin/d']); add(2 ** 62, ['/bin/e']); x("insert into plugin_versions(name,at,links) values('p','p',?)", (json.dumps([dict(id=5, name='k', kind='program', target='["/bin/z"]', env='{}')]),)); B['make']('d.zip', 'x')
    x('delete from plugin_versions'); x("update links set target='[\"/bin/other\"]' where id=6"); x("update links set env='{\"URL\":\"https://two.example\"}' where id=7"); x('delete from links where id=8'); B['stage']('d.zip'); B['confirm'](); assert not B['apply_pending']().get('error')
    n = have(); assert (n['c5'], n['c8']) == (5, 8) and min(n['c6'], n['c7'], n['c%d' % 2 ** 62], json.loads(one('select links from plugin_versions'))[0]['id']) > 10 ** 9 and max(n.values()) < 2 ** 53, n
    [pathlib.Path('history.db' + e).unlink(missing_ok=True) for e in ('-wal', '-shm', '-journal')]; pathlib.Path('history.db').write_text('no history' * 999); B['stage']('d.zip'); B['confirm'](); assert not B['apply_pending']().get('error') and min(have().values()) > 10 ** 9   # nobody can say what the numbers stood for
    print('ok  a restored connection keeps its number only if it is the same one')
    # A write of a legal case that was cut short (Stop, forced quit) leaves a journal that a reader cannot undo. The backup is made all the same.
    cut = pathlib.Path(t) / 'cut'; cut.mkdir(); [(cut / f.name).symlink_to(f) for f in here.glob('*.py')]; os.chdir(cut); m('store.py')['opened']()[0].db.close(); m('casestore.py')['connect']().close()
    subprocess.run([sys.executable, '-I', '-c', "import os,sqlite3\nc=sqlite3.connect('cases/cases.db',isolation_level=None); c.execute('pragma cache_size=10'); c.execute('begin')\n"
                    "for n in range(600): c.execute('insert into audit(detail) values(?)', ('x'*4000,))\nos._exit(0)"], check=True)
    assert pathlib.Path('cases/cases.db-journal').stat().st_size > 512
    try: sqlite3.connect('file:cases/cases.db?mode=ro', uri=True).execute('select count(*) from audit'); raise SystemExit('this journal asks for nothing')
    except sqlite3.OperationalError as e: assert 'readonly' in str(e), e
    s = B['make']('cut.zip', 'x'); assert not s['without'] and 'cases/cases.db' in {f['name'] for f in s['files']}, s
    # A file of the owner can end like a side file of a database. One that a backup cannot hold is named, and nothing is left out without a word.
    P_ = pathlib.Path; P_('skills/diary').mkdir(parents=True); [P_('skills/diary', n).write_text(n) for n in ('SKILL.md', 'daily-journal', 'Trip-WAL', 'notes.db-shm')]; mine = {'skills/diary/' + n for n in ('SKILL.md', 'daily-journal', 'Trip-WAL', 'notes.db-shm')}
    P_('cases/cases.db-shm').write_bytes(b''); s = B['make']('named.zip', 'x'); got = {f['name'] for f in s['files']}; assert mine <= got and not any(n.startswith(('cases/cases.db-', 'history.db-')) for n in got) and not s['without'] and s['format'] == 3, (got, s['without'], s['format'])
    B['inspect']('named.zip'); assert all(B['_safe_name'](n) for n in mine) and not any(B['_safe_name'](d + x) for d in B['DATABASES'] for x in B['SIDE']); P_('cases/cases.db-shm').unlink()
    shutil.rmtree('skills'); B['stage']('named.zip'); B['confirm'](); B['apply_pending'](); assert {n for n in mine if P_(n).is_file()} == mine
    P_('skills/diary/back\\slash.md').write_text('x'); [P_('skills/diary', n).unlink() for n in ('daily-journal', 'Trip-WAL', 'notes.db-shm')]; s = B['make']('slash.zip', 'x'); assert 'back\\slash.md' in s['without'] and s['format'] == 2 and 'skills/diary/SKILL.md' in {f['name'] for f in s['files']}, s['without']
    print('ok  a name that ends like a side file is kept, and one that a backup cannot hold is said')
    print('ok  a write that was cut short does not stand in the way of a backup')
    os.chdir(here)
print('backup: all checks passed')

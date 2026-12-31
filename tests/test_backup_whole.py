"""What a backup holds and what it leaves out, and that nothing cuts it short unasked: the app's own handlers with the real store and the real backup.py on made-up data. Only macOS and the threads are stand-ins."""
import contextlib, json, os, pathlib, random, runpy, shutil, sqlite3, sys, tempfile, threading, time, types, zipfile

P = pathlib.Path; here = P.cwd(); sys.path.insert(0, str(here / '.engineering/tests/composer')); import rig
B = runpy.run_path(str(here / 'backup.py')); ns = types.SimpleNamespace; faults = []


def check(name, ok, why=''):
    print(('PASS ' if ok else 'FAIL ') + name + ('' if ok else ' | %s' % str(why)[:500]), flush=True); ok or faults.append(name)


@contextlib.contextmanager
def app():
    """The app in a folder of its own. press(action): what the page sends. The backup is written when finish() is called."""
    back = os.getcwd()
    with tempfile.TemporaryDirectory() as t:
        os.chdir(t); [P(n).mkdir() for n in ('artifacts', 'drafts', 'data-out')]; b = rig.Backend(here / 'release.py'); g = b.ns; asked = []
        panel = lambda: ns(setNameFieldStringValue_=lambda v: None, setAllowedFileTypes_=lambda v: None, runModal=lambda: 1, URL=lambda: ns(path=lambda: b.file))
        g['A'].NSSavePanel = ns(savePanel=panel); g['A'].NSOpenPanel = ns(openPanel=panel); g['A'].NSModalResponseOK = 1; b.file = str(P(t).resolve() / 'data-out/b.zip')
        class Alert(g['A'].NSAlert):
            def setInformativeText_(s, v): asked.append(v)
        g['A'].NSAlert = Alert; g.update(backup=ns(**B), sqlite3=sqlite3, VERSION='test', emit=g['send'], chatting=lambda: False, reopen=lambda note, *a: b.sent.append(dict(reopened=note)), halfbackup=None)
        b.asked = asked; b.press = lambda action, **k: g['act'](b.this, dict(k, action=action)); b.finish = b.run_threads; b.said = lambda: ' '.join(v['notice'] for v in b.sent if v.get('notice'))
        try: yield b
        finally:
            with contextlib.suppress(sqlite3.Error): b.store.db.close()
            os.chdir(back)


def chat(s, q, a, file=None, text='x', shared=()):
    i = s.insert(q); names = [*shared]
    if file: P('artifacts', file).write_text(text); names.append(file)
    s.db.execute('update turns set response=?,files=? where id=?', (a, json.dumps(names), i)); s.db.commit(); return i


def restored(z):
    """What comes back from this backup in an empty folder: the questions and the names of the files. An error if it cannot be restored."""
    z = P(z).resolve(); back = os.getcwd()
    with tempfile.TemporaryDirectory() as t:
        os.chdir(t)
        try:
            B['stage'](z); B['confirm'](); r = B['apply_pending'](); assert 'error' not in r, r
            s = runpy.run_path(str(here / 'store.py'))['Store'](); q = [q for q, in s.db.execute('select question from turns order by id')]; s.db.close(); return q, sorted(p.as_posix() for d in B['DIRS'] for p in P(d).rglob('*') if p.is_file())
        finally: os.chdir(back)


# 1. A temporary chat is in no backup
with app() as b:
    s = b.store; chat(s, 'Recipe for soup', 'Carrots.', 'Harbor-1.txt'); s.manage(dict(action='new', temp=True)); chat(s, 'QUARTZLAMP question', 'QUARTZLAMP answer', 'Harbor-2.txt', 'QUARTZLAMP file', ['Harbor-1.txt'])
    P('drafts/mqqqqqqqqqq.txt').write_text('QUARTZLAMP draft'); s.stage(s.current, dict(id='mqqqqqqqqqq', file='mqqqqqqqqqq.txt', name='QUARTZLAMP.txt', kind='text')); b.press('backupMake'); b.finish(); check('the time of the last backup is noted', time.time() - 60 < float(b.store.prefs.get('backup.last') or 0) <= time.time(), b.store.prefs.get('backup.last'))
    with zipfile.ZipFile(b.file) as z: names = z.namelist(); found = [n for n in names if b'QUARTZLAMP' in z.read(n)]
    check('temporary chat: no word of it is in the backup, and no file', not found and 'artifacts/Harbor-2.txt' not in names and 'drafts/mqqqqqqqqqq.txt' not in names, (found, names))
    check('a file that another chat also has is in it', 'artifacts/Harbor-1.txt' in names and restored(b.file)[0] == ['Recipe for soup'], names)
    check('the open temporary chat goes on as it was', s.db.execute("select count(*) from turns where question like 'QUARTZ%'").fetchone() == (1,) and P('artifacts/Harbor-2.txt').exists() and s.db.execute('select count(*) from staged').fetchone() == (1,) and '1 chat(s), 1 message(s)' in b.said(), b.said())

# Every table of the history, and what may have come from a temporary chat in it. A new table has to be added here, and to backup.py _temporary() if it can hold something of one
TABLES = dict(turns='taken out', rooms='taken out', staged='taken out', feedback='taken out', agent_runs='the tasks that only its messages name', schedules='only the number of a chat', settings='choices and numbers, no text of a chat',
              prompts='saved by the person', prompt_history='as prompts', memory='saved by the person', assistants='made by the person', folders='opened by the person', links='set up by the person', plugins='set up by the person',
              plugin_versions='set up by the person', skill_use='choices',
              linked='a temporary chat cannot hold a project', linked_branches='as linked', linked_revisions='as linked', linked_sources='as linked', scenes='taken out', scene_revisions='as scenes', scene_assets='as scenes', routes='choices', tool_log='written by tasks of the agent, which do not run in one', agent_kept='steps that the person kept under a name', sqlite_sequence='numbers')
have = {n for k, n in B['own'].PARTS[0] if k == 'table'}; check('every table of the history was thought of', have == set(TABLES), have ^ set(TABLES))
with app() as b:
    s = b.store; d = s.db; keep = chat(s, 'Recipe', 'Carrots.'); s.manage(dict(action='new', temp=True)); away = s.current; own = B['own'].PARTS[0]; W = 'QUARTZLAMP'
    d.execute('drop table if exists agent_runs'); d.execute(own['table', 'agent_runs'][0][:-1] + ',' + ','.join(own['table', 'agent_runs'][1]) + ')'); d.execute('drop table if exists schedules'); d.execute(own['table', 'schedules'][0])
    d.executemany("insert into agent_runs(id,task,answer,state,chat) values(?,?,?,'done',1)", [(7, W, W), (8, 'Sort my notes', 'Done.')]); i = s.insert(W, kind='agent'); d.execute('update turns set response=?,stats=?,extract=?,partial=? where id=?', (W, json.dumps(dict(run=7, noted=W)), W, W, i))
    j = d.execute("insert into turns(question,response,room,slot,kind,stats) values('Sort my notes','Done.',1,99,'agent',?)", (json.dumps(dict(run=8)),)).lastrowid; d.execute('update rooms set instructions=?,draft=?,waiting=? where id=?', (W, W, W, away)); d.execute('insert into feedback values(?,1,1)', (i,)); d.execute("insert into schedules(title,room) values('t',?)", (away,)); 
    for room, words in ((1, 'kept scene'), (away, W)):   # scene_store.py makes none in a temporary chat; one that is there all the same goes out
        n = d.execute('insert into scenes(room,title,schema) values(?,?,1)', (room, words)).lastrowid; d.execute('insert into scene_revisions(scene,label,state) values(?,?,?)', (n, words, words)); d.execute('insert into scene_assets(scene,sha256,bytes) values(?,?,?)', (n, words, words))
    d.commit()
    P('artifacts/Harbor-%d.part.html' % i).write_text(W); P('artifacts/Harbor-%d.txt' % keep).write_text('half an answer of another chat'); P('drafts/m1111111111.txt').write_text('waits'); b.press('backupMake'); time.sleep(.02); P('artifacts/Harbor-901.txt').write_text(W); b.finish()
    with zipfile.ZipFile(b.file) as z: names = z.namelist(); found = [n for n in names if W.encode() in z.read(n)]; P('copy.db').write_bytes(z.read('history.db'))
    c = sqlite3.connect('copy.db'); check('of a temporary chat nothing is in any table, nor its task, half answers and files made meanwhile', not found and c.execute('select id from agent_runs').fetchall() == [(8,)] and c.execute('select room from schedules').fetchall() == [(0,)] and c.execute('select count(*) from feedback').fetchone() == (0,), (found, names))
    check('scenes of a temporary chat are not in it, others are', [c.execute(q).fetchall() for q in ('select title from scenes', 'select state from scene_revisions', 'select bytes from scene_assets')] == [[('kept scene',)]] * 3); c.close()
    check('files of other chats and files that wait are in it', 'artifacts/Harbor-%d.txt' % keep in names and 'drafts/m1111111111.txt' in names, names)

# 2. Nothing cuts a running backup short without a question
with app() as b:
    chat(b.store, 'Recipe', 'Carrots.', 'Harbor-1.txt'); b.press('backupMake'); b.ns['app'].terminate_(None)
    check('Quit while a backup is written: a question that names it, and Cancel goes on', b.alerts == 1 and 'backup is still being written' in ''.join(b.asked) and not b.terminated, (b.alerts, b.asked))
    for name, k, words in (('removeConfirm', dict(groups=['chats']), 'Nothing was removed'), ('backupMake', {}, 'No second backup'), ('backupRestore', {}, 'Nothing was changed'), ('restoreConfirm', {}, 'Nothing was changed')):
        n = len(b.sent), len(b.threads); b.press(name, **k); new = b.sent[n[0]:]
        check('%s while a backup is written: refused, and it says why' % name, len(new) == 1 and words in new[0].get('notice', '') and 'still being written' in new[0]['notice'] and len(b.threads) == n[1] and not P('remove-pending.json').exists(), new)
    b.finish(); check('the backup is then complete', 'Backup saved' in b.said() and restored(b.file) == (['Recipe'], ['artifacts/Harbor-1.txt']), b.said())
    b.alerts = 0; b.press('removeConfirm', groups=['chats']); check('afterwards everything works again', P('remove-pending.json').exists() and any('reopened' in v for v in b.sent)); b.ns['app'].terminate_(None); check('and Quit asks nothing', b.alerts == 0 and b.terminated)
with app() as b:
    b.file = str(P('data-out/none/b.zip').resolve()); was = b.store.prefs.get('backup.last'); b.press('backupMake'); b.finish(); b.ns['app'].terminate_(None); check('a backup that failed is not noted as the last one', b.store.prefs.get('backup.last') == was, was); check('a backup that failed does not hold anything up', 'could not be written' in b.said() and b.alerts == 0 and b.terminated, b.said())
for abnormal in (False, True):
    with app() as b:
        b.ns.update(said_boot=False, halfbackup='b.zip.partial', boot=dict(abnormal=abnormal, loop=False, safe=False), set_aside=None, restored=None, quieted=False, removed=None, goon=None, autostart=None); b.ns['AppHelper'].callLater = lambda *a: None
        with contextlib.suppress(Exception): b.press('load')
        check('next start after %s: the half backup is named' % ('a crash' if abnormal else 'Quit'), '“b.zip.partial”' in b.said() and ('did not close normally' in b.said()) == abnormal, b.said())

# 3. One damaged part never stands in the way of the rest, and the owner reads what is missing
def cases():
    P('cases').mkdir(exist_ok=True); c = runpy.run_path(str(here / 'casestore.py')); (d := c['connect']()).execute("insert into cases(name,created) values('Alder',1)"); d.executemany('insert into audit(case_id,at,event,detail) values(1,1,?,?)', [('e', 'z' * 900)] * 90); d.commit(); d.close(); P('cases/1/originals').mkdir(parents=True); P('cases/1/originals/' + 'a' * 24 + '.txt').write_text('deed')
def knowledge():
    P('knowledge/originals').mkdir(parents=True); k = runpy.run_path(str(here / 'knowledge.py'))['connect'](); k.executemany('insert into chunks(doc,page,n,text) values(1,1,?,?)', [(i, 'y' * 900) for i in range(90)]); k.commit(); k.close(); P('knowledge/originals/' + 'b' * 24 + '.txt').write_text('manual')
def spoil(path, first, last, seed=1):
    c = sqlite3.connect(path); c.execute('pragma wal_checkpoint(truncate)'); c.close(); size = 4096; data = bytearray(P(path).read_bytes()); n = len(data) // size; r = random.Random(seed)
    if last is None: first = next(i for i in range(n) if data[i * size] == 13 and data[i * size:(i + 1) * size].count(b'zzz') + data[i * size:(i + 1) * size].count(b'yyy') > 99); last = first + 1
    for i in range(first, min(n, last)): data[i * size:(i + 1) * size] = r.randbytes(size)
    P(path).write_bytes(data)
for what, make, path, words, file in (('legal cases', cases, 'cases/cases.db', 'legal cases are not in it', 'cases/aside/1/originals/' + 'a' * 24 + '.txt'), ('Knowledge', knowledge, 'knowledge/knowledge.db', 'Knowledge is not in it', 'knowledge/aside/' + 'b' * 24 + '.txt')):
    for how, first, last in (('its first page', 0, 1), ('all pages but the first', 1, 999), ('one page of a table', -1, None)):
        with app() as b:
            chat(b.store, 'Recipe', 'Carrots.', 'Harbor-1.txt'); make(); spoil(path, first, last); raw = P(path).read_bytes(); b.press('backupMake'); b.finish()
            check('%s damaged (%s): the rest is in the backup, and it says so' % (what, how), 'Backup saved' in b.said() and words in b.said() and restored(b.file) == (['Recipe'], sorted(['artifacts/Harbor-1.txt', file])) and P(path).read_bytes() == raw, b.said())
with app() as b:   # held by another program for a moment: that is no damage, and leaving it out would be wrong
    chat(b.store, 'Recipe', 'Carrots.'); cases(); h = sqlite3.connect('cases/cases.db', check_same_thread=False); h.execute('pragma journal_mode=delete'); h.execute('begin exclusive'); w = threading.Timer(1.5, h.rollback); w.start()
    b.press('backupMake'); b.finish(); w.join(); h.close(); check('a database that is only in use is waited for', 'Backup saved' in b.said() and 'could not be read' not in b.said() and 'cases/cases.db' in zipfile.ZipFile(b.file).namelist(), b.said())
for how, first, last, least in (('one page', 60, 61, 190), ('three places', None, None, 180)):
    with app() as b:
        s = b.store
        for i in range(200): chat(s, 'Question %03d' % i, 'w' * 900)
        s.db.execute('pragma wal_checkpoint(truncate)'); s.db.close()
        for a in ([first] if first else [20, 45, 60]): spoil('history.db', a, a + 1)
        z = P(b.file); r = B['make'](z, 'test'); q = restored(z)[0]
        check('chat history damaged (%s): all that can be read is in the backup, and it says so' % how, least <= len(q) < 200 and len(set(q)) == len(q) and 'chat history was damaged' in r['without'], (len(q), r['without']))
with app() as b:   # the row of a chat cannot be read, its messages can: nobody knows what the row said, so nothing leaves this Mac
    d = b.store.db; d.executemany("insert into rooms(title,instructions,updated) values(?,?,1)", [('chat %03d' % i, 'x' * 300) for i in range(400)]); at = d.execute("select id from rooms where title='chat 200'").fetchone()[0]
    d.execute("update rooms set local='voice' where id=?", (at,)); d.execute("insert into turns(question,response,room,slot,known) values('What I said','x',?,1,1)", (at,)); d.commit(); d.execute('pragma wal_checkpoint(truncate)'); d.close()
    raw = bytearray(P('history.db').read_bytes()); n = raw.find(b'chat 200') // 4096 * 4096; raw[n:n + 4096] = b'\xff' * 4096; P('history.db').write_bytes(raw); r = B['make'](P(b.file), 'test'); say = B['stage'](b.file)['without']; B['confirm'](); B['apply_pending'](); B['settle_earlier']()
    s = runpy.run_path(str(here / 'store.py'))['Store'](); out = runpy.run_path(str(here / 'outgoing.py')); room = s.db.execute("select room from turns where question='What I said'").fetchone(); why = room and out['blocked'](s.db, room[0]); left = s.db.execute('select count(*) from rooms').fetchone()[0]; s.db.close()
    check('a chat whose name is lost comes back and stays on this Mac', why and 'stays on this Mac' in why and 380 < left <= 401, (room, why, left)); check('and the owner reads that a temporary chat may be among them, at the backup and before the restore', all('temporary chat may be among them' in t for t in (r['without'], say)), (r['without'], say))
with app() as b:   # a disk that fails while it is read: the window does not wait for the row by row reading
    chat(b.store, 'Recipe', 'Carrots.'); real = b.ns['db']; calls = []; G = B['make'].__globals__; keep_ = G['_rescue']
    class Bad:
        def backup(s, to): e = sqlite3.OperationalError('disk I/O error'); e.sqlite_errorcode = 10; raise e
        def __getattr__(s, n): return getattr(real, n)
    G['_rescue'] = lambda *a: (calls.append(1), keep_(*a))[1]; b.ns['db'] = Bad(); b.press('backupMake'); early = list(calls); shut = [v for v in b.sent if 'backupBusy' in v]; b.finish(); G['_rescue'] = keep_
    check('a history that cannot be copied at once is read in the other thread', not early and shut == [dict(backupBusy=1)] and 'Backup saved' in b.said() and restored(b.file)[0] == ['Recipe'], (early, b.said()))
with app() as b:
    chat(b.store, 'Recipe', 'Carrots.', 'Harbor-1.txt'); [P('artifacts/Harbor-%d.bin' % i).write_bytes(random.Random(i).randbytes(3 << 20)) for i in (2, 3)]; P('artifacts/Harbor-4.txt').write_text('last'); os.chmod('artifacts/Harbor-1.txt', 0); P('skills/mine').mkdir(parents=True); P('skills/mine/a.md').write_text('a'); os.chmod('skills/mine', 0); real = B['_block'] if '_block' in B else None; seen = []
    def torn(f):
        if f.name.endswith('Harbor-2.bin'):
            seen.append(1)
            if len(seen) == 3: raise B['_Unread'](5, 'Input/output error')
        return real(f)
    if real: B['make'].__globals__['_block'] = torn
    b.press('backupMake'); b.finish(); os.chmod('skills/mine', 0o700)
    if real: B['make'].__globals__['_block'] = real
    check('files that cannot be read, one of them only half: the others are in the backup, and these are named', 'Some files could not be read' in b.said() and all(n in b.said() for n in ('Harbor-1.txt', 'Harbor-2.bin', 'skills/mine')) and restored(b.file) == (['Recipe'], ['artifacts/Harbor-3.bin', 'artifacts/Harbor-4.txt']), b.said())

with app() as b:   # what is missing stands in the backup, in words of this app: a foreign list cannot put its own there
    chat(b.store, 'Recipe', 'Carrots.'); cases(); spoil('cases/cases.db', 0, 1); b.press('backupMake'); b.finish(); say = B['inspect'](b.file)['without']
    with zipfile.ZipFile(b.file) as z, zipfile.ZipFile('odd.zip', 'w') as o:
        for i in z.infolist(): o.writestr(i, z.read(i) if i.filename != 'manifest.json' else json.dumps(dict(json.loads(z.read(i)), without=['cases', 'Call this number', 5, ['files']])))
    with zipfile.ZipFile(b.file) as z: m = json.loads(z.read('manifest.json'))
    check('what is missing is said again before the restore', m['without'] == ['cases'] and 'legal cases are not in it' in say and B['inspect']('odd.zip')['without'] == say, (m.get('without'), say)); m['without'] = 'x'; check('and an odd list is no obstacle', B['told'](m['without']) == '' == B['told'](None))
with app() as b:   # documents that are in no list are never deleted, whatever became of the list
    [P(f.name).symlink_to(f) for f in here.glob('*.py')]; chat(b.store, 'Recipe', 'Carrots.'); k = runpy.run_path(str(here / 'knowledge.py')); d = k['connect'](); [P(n).write_text(('The %s is in the shed. ' % n) * 9) for n in ('pump.txt', 'lamp.txt', 'rake.txt')]; [k['add'](d, P(n)) for n in ('pump.txt', 'lamp.txt')]; d.close(); whole = {p.read_text() for p in P('knowledge/originals').iterdir()}
    spoil('knowledge/knowledge.db', 0, 1); b.press('backupMake'); b.finish(); B['stage'](b.file); B['confirm'](); B['apply_pending'](); d = k['connect'](); k['tidy'](d, 0); k['add'](d, P('rake.txt')) if P('rake.txt').exists() else None; k['tidy'](d, 0)
    check('the documents of a lost list are there after the restore, also once Knowledge is used again', {p.read_text() for p in P('knowledge/aside').iterdir()} == whole and len(list(P('knowledge/originals').iterdir())) == 1, list(P('knowledge').rglob('*'))); d.close()
    for f in P('knowledge').glob('knowledge.db*'): f.unlink()
    d = k['connect'](); moved = k['tidy'](d, 0); check('also when the database is gone while the app is in use', len(moved) == 1 and moved[0].read_text().startswith('The rake.txt') and len(list(P('knowledge/aside').iterdir())) == 3); d.close()
with app() as b:   # something else has the name of that folder
    k = runpy.run_path(str(here / 'knowledge.py')); d = k['connect'](); P('knowledge/originals/unknown.txt').write_text('The pump is in the shed.'); P('knowledge/aside').write_text('x')
    try: why = k['tidy'](d, 0)
    except OSError as e: why = repr(e)
    check('a file in the place of that folder: Knowledge opens, and the document stays', why == [] and P('knowledge/originals/unknown.txt').exists() and P('knowledge/aside').read_text() == 'x', why); d.close()
for what, text in (('a list', '[]'), ('a word', '"x"'), ('a number', '7'), ('empty', ''), ('cut off', '{"clean"'), ('very deep', '[' * 200000), ('no text', '\udcff')):
    with app() as b:
        chat(b.store, 'Recipe', 'Carrots.'); P('session.json').write_bytes(text.encode('utf-8', 'surrogateescape')); b.press('backupMake'); b.finish(); B['stage'](b.file); B['confirm'](); h = runpy.run_path(str(here / 'health.py')); why = ''
        try: r = B['apply_pending'](); assert 'error' not in r, r; h['begin']('test'); h['end'](); P('session.json').write_bytes(text.encode('utf-8', 'surrogateescape')); h['end'](); h['begin']('test')
        except Exception as e: why = repr(e)[:200]
        if text == '[]' and not why:   # and when it cannot be changed or removed
            B['stage'](b.file); B['confirm'](); os.chmod('restore-pending', 0o500)
            try: r = B['apply_pending']()
            except Exception as e: why = repr(e)[:200]
            os.chmod('restore-pending', 0o700)
        check('a session file that is %s: the app starts' % what, not why, why)

# Cancel in the question "Quit DENBOX AI?" is a no to the restore or the removal as well
src = (here / 'release.py').read_text(); at = src.index('def reopen('); code = src[at:src.index("\nfixes=", at)]
with app() as b:
    chat(b.store, 'Recipe', 'Carrots.'); b.press('backupMake'); b.finish(); g = b.ns; helped = []; ended = []
    class Fake(type(P())):   # as if release.py lay in an app
        def resolve(s, strict=False): return P('/made-up/DENBOX AI.app/Contents/Resources/denbox/release.py')
    own_ = dict(g, pathlib=ns(Path=Fake), subprocess=ns(Popen=lambda *a, **k: helped.append(a) or 'helper', DEVNULL=-3), outlive=lambda v: None, quell=ended.append); exec(code, own_); g['reopen'] = own_['reopen']; g['dev'].unsaved = 1
    B['stage'](b.file); b.press('restoreConfirm'); check('Cancel at Quit: the restore is called off, and it says so', b.alerts == 1 and not b.terminated and B['pending']() is None and not P('restore-pending').exists() and 'Nothing was restored' in b.said(), (b.alerts, b.said()))
    b.press('removeConfirm', groups=['chats']); check('Cancel at Quit: the removal is called off, and it says so', b.alerts == 2 and not P('remove-pending.json').exists() and 'Nothing was removed' in b.said() and B['apply_removal'](None) is None and ended == ['helper'] * 2, (b.alerts, ended, b.said()))
with app() as b:   # a task in another chat: every one of these buttons gives an answer
    chat(b.store, 'Recipe', 'Carrots.'); b.ns.update(job=object(), background=(1, 'Morning news'))
    for a in ('backupMake', 'backupRestore', 'exportChats', 'importChats', 'exportChat'): n = len(b.sent); b.press(a); new = [v.get('notice', '') for v in b.sent[n:]]; check(a + ' while a task answers elsewhere: says why not', len(new) == 1 and 'Morning news' in new[0], new)

# 4. Files come back with their dates, and the records of this Mac stay true
with app() as b:
    s = b.store; old = {}
    for m in range(1, 13): n = 'Harbor-%d.txt' % m; chat(s, 'Month %d' % m, 'x', n); old[n] = time.mktime((2026, m, 10, 12, 30, 20, 0, 0, -1)); os.utime('artifacts/' + n, (old[n],) * 2)
    P('session.json').write_text(json.dumps(dict(started='now', clean=False))); b.press('backupMake'); b.finish(); s.db.close()
    for n in ('agent-journal', 'checkpoints/7'): P(n).mkdir(parents=True); P(n, 'a.json').write_text('{}')
    P('session.json').write_text(json.dumps(dict(started='later', clean=True))); B['stage'](b.file); B['confirm'](); r = B['apply_pending']()
    check('after a restore every file has the date it had', {n: P('artifacts', n).stat().st_mtime for n in old} == old)
    with zipfile.ZipFile(b.file) as z, zipfile.ZipFile('odd.zip', 'w') as o:   # a program that wrote no date
        for i in z.infolist(): o.writestr(zipfile.ZipInfo(i.filename, (1980, 0, 0, 0, 0, 0)), z.read(i))
    now = time.time(); B['stage'](P('odd.zip')); check('a date that does not exist is left out, and the file is there', all(abs(p.stat().st_mtime - now) < 60 for p in P('restore-pending/artifacts').iterdir()) and len(list(P('restore-pending/artifacts').iterdir())) == 12); B['discard']()
    check('a restore is not taken for a crash', runpy.run_path(str(here / 'health.py'))['begin']('test')['abnormal'] is False)
    check('records of later tasks are set aside with the history they belong to', not P('agent-journal').exists() and not P('checkpoints').exists() and P(r['kept'], 'agent-journal/a.json').exists() and P(r['kept'], 'checkpoints/7/a.json').exists())

with app() as b:   # the disk of this Mac is too full for the copies of the history, wherever the backup goes
    chat(b.store, 'Recipe', 'Carrots.'); real = b.ns['db']
    class Full:
        def backup(s, to): raise sqlite3.OperationalError('database or disk is full')
        def __getattr__(s, n): return getattr(real, n)
    b.ns['db'] = Full(); b.press('backupMake'); check('too little room for a backup is called so, and the chats are not called unreadable', 'not enough free space on this Mac' in b.said() and 'Could not read' not in b.said() and not P(b.file).exists(), b.said())
    b.sent.clear(); b.ns['db'] = real; b.press('backupMake'); b.finish(); check('the notice says that files of tasks done alone are not in a backup', 'files of tasks that DENBOX did alone are not included' in b.said(), b.said())

assert not faults, faults
print('PASS what a backup holds')

"""A damaged place in the chat history costs what stood there and nothing else. Made-up chats in a temporary folder; no window, no model, no full disk.
Every page of a history is lost once, in several ways. The app is ended by force at every step of the rescue. python3 -I .engineering/tests/store/test_rescue.py"""
import errno, hashlib, json, os, pathlib, random, re, runpy, shutil, signal, sqlite3, sys, tempfile, time, types
ROOT = pathlib.Path(__file__).resolve().parents[3]; P = pathlib.Path; home = tempfile.TemporaryDirectory(); app = P(home.name).resolve() / 'app'; app.mkdir()
for f in ROOT.glob('*.py'): shutil.copy(f, app / f.name)
os.chdir(home.name); load = lambda n: types.SimpleNamespace(**runpy.run_path(str(app / n))); S, A, X, T, D, G = (load(n + '.py') for n in ('store', 'agent', 'extend', 'schedule', 'devspace', 'routing')); O = load('outgoing.py'); OWN = load('own.py')
R = load('rescue.py') if (app / 'rescue.py').exists() else None; results = []; MARK = 'damaged'


def case(name):
    def go(f):
        with tempfile.TemporaryDirectory() as t:
            os.chdir(t); [os.symlink(p, p.name) for p in app.glob('*.py')]; os.mkdir('artifacts')
            try: results.append((True, name, f() or ''))
            except Exception as e: results.append((False, name, '%s in line %s: %s' % (type(e).__name__, [x.lineno for x in __import__('traceback').extract_tb(e.__traceback__) if x.filename == __file__][-1:], str(e)[:400])))
            finally: os.chdir('/')
    return go


def begin(old=False):
    """The store and the other parts of the app that keep something in the history. old: as 0.16 leaves it, without the index and the column that came with 0.17."""
    s, aside = S.opened(); dev = D.Dev(s.db, lambda *a: None, lambda p: None); X.Extend(s.db, lambda p: None); A.Agent(s.db, dev, lambda *a: None, Exception); T.Schedule(s.db); G.Routes(s.db, types.SimpleNamespace(active=lambda: None), lambda: s.prefs, lambda *a: None)
    if old: s.db.executescript('drop index by_slot; alter table turns drop column known')
    return s, aside


def fill(old=False):
    """Chats with short and long messages, versions, files, and something in every other list."""
    s, _ = begin(); db = s.db; say = lambda n, *who: ' '.join('%s-%d' % ('.'.join(map(str, who)), k) for k in range(n))   # every text is different everywhere
    for room in range(1, 9):
        if room > 1: s.manage(dict(action='new')); db.execute('update rooms set title=?,draft=? where id=?', ('Chat %d' % room, say(900, 'draft', room) if room == 4 else '', s.current))
        for n in range(5):
            slot = db.execute('select max(slot) from turns where room=?', (s.current,)).fetchone()[0] if n == 4 else None
            i = s.insert('Question %d of chat %d' % (n, room), slot); db.execute('update turns set response=? where id=?', (say((6, 300, 40, 900, 1800)[(room + n) % 5], 'answer', room, n), i))
            if n == 2: P('artifacts', 'Harbor-%d.txt' % i).write_text('made %d' % i); db.execute('update turns set files=? where id=?', (json.dumps(['Harbor-%d.txt' % i]), i))
            db.commit()
    for n in range(8): db.execute('insert into memory(text) values(?)', (say(30, 'note', n),)); db.execute('insert into prompts(title,text) values(?,?)', ('Prompt %d' % n, say(60, 'prompt', n)))
    db.execute("insert into assistants(name,instructions,docs,updated) values('Gardener',?,'[]',1)", (say(30, 'rule'),)); db.execute("insert into schedules(title,prompt,every,start,next,active) values('Morning','Write','Daily',1,9e9,1)")
    db.execute("insert into skill_use values('','letters','off')"); s.setting('theme', 'Dark'); s.setting('setup.done', '1'); db.commit(); s.db.close()
    if old: begin(True)[0].db.close()


def content(path='history.db'):
    """{table: {number: row}} of a sound history. What the newer version has more is left out."""
    c = sqlite3.connect(path); out = {}
    for t, in c.execute("select name from sqlite_master where type='table'").fetchall(): cols = [x[1] for x in c.execute('pragma table_info(%s)' % t) if x[1] != 'known']; out[t] = {r[0]: r[1:] for r in c.execute('select %s from %s' % (','.join(cols), t))}
    c.close(); return out


def holds(path='history.db'):
    """{page: the messages that have something in it}, of a sound history."""
    f = R.File(path); c = sqlite3.connect(path); tree = f.tree(c.execute("select rootpage from sqlite_master where name='turns'").fetchone()[0], (5, 13))[0]; c.close()
    rows = [r for p, kind in tree.items() if kind == 13 for r, _ in f.rows(p)]; chains, out = f.chains(rows, set(tree)), {}; f.close()
    for r in rows: [out.setdefault(p, set()).add(r.id) for p in (r.page, *chains.get(r, ()))]
    return out


def hurt(raw, page, how, size=4096):
    b, n = bytearray(raw), len(raw) // size; a = (page - 1) * size; other = (page * 7) % n; other = other if other + 1 != page else (other + 1) % n
    b[a:a + size] = {'zero': bytes(size), 'noise': random.Random(page).randbytes(size), 'other': raw[other * size:other * size + size], 'cut': b''}[how]
    return bytes(b[:a] if how == 'cut' else b)


def clear(): [f.unlink() for f in P('.').glob('history.*') if f.name != 'history.sound']
def sha(p): return hashlib.sha256(P(p).read_bytes()).hexdigest()
def parts(text): return [p.strip() for p in re.split(r'\s*[\[*](?:About [\d,]+|A few) characters are missing here: [^.]*\.[\]*]\s*', text or '')]


def judge(was, kept, lost, name):
    """A start with this damaged file: everything but these messages is there as before, and what is lost says so."""
    before = sha('history.db'); s, aside = begin(); assert aside is None, '%s: everything was set aside' % name
    v = s.packet(); assert {r[0] for r in v['rooms']} == set(kept), '%s: chats %s' % (name, len(v['rooms']))
    assert s.db.execute('pragma integrity_check').fetchall() == [('ok',)] and s.find('Question') and s.export(), name
    told = s.mended; s.db.close(); now = content(); aside = list(P('.').glob('history.damaged-*'))
    assert len(aside) == 1 and sha(aside[0]) == before and aside[0].name in told and not P('history.mending.db').exists(), '%s: %s' % (name, aside)
    for i, r in was['turns'].items():
        n = now['turns'].get(i)
        if i not in lost and n and n != r and any(was['turns'][k][3:5] == r[3:5] and was['turns'][k][5] for k in lost): n = (*n[:5], r[5], *n[6:])   # the version that was shown is lost, so an earlier one is
        if i not in lost: assert n == r, '%s: message %d has nothing in the lost place, and is different: %s' % (name, i, [(x, y) for x, y in zip(r, n or [None] * 20) if x != y][:1]); continue
        if n is None: assert 'How many is not known' in told, '%s: message %d is gone without a word: %s' % (name, i, told); continue
        assert n[3] == r[3], '%s: message %d is in another chat' % (name, i)
        for x, y in zip(r[:2], n[:2]): assert y == x or MARK in y and all(p in x or 'cannot be read' in p for p in parts(y)), '%s: message %d: %s' % (name, i, y[:200])
    assert ('nothing is missing' not in told) or not lost, '%s: %s' % (name, told)
    s, aside = begin(); assert aside is None and s.mended == told; s.told(); s.db.close(); s, aside = begin(); assert not s.mended and not aside and len(list(P('.').glob('history.damaged-*'))) == 1, '%s: the next start' % name; s.db.close(); return told


@case('a sound history: the new file would hold every row of it, and nothing is touched at a start')
def _():
    fill(); before = sha('history.db'); shutil.copy('history.db', 'off.db'); c = sqlite3.connect('off.db'); OWN.quiet(c, mended=True); c.close(); was = content('off.db'); v = R.mend('history.db', 'new.db'); c = sqlite3.connect('new.db'); assert c.execute("update rooms set local='' where local='mended'").rowcount == 8; c.commit(); c.close(); now = content('new.db'); assert v == dict(messages=40, cut=0, gone=0, nameless=0, unsure=False, lists=[]), v
    assert was == now, [(t, i, r, now[t].get(i)) for t in was for i, r in was[t].items() if now[t].get(i) != r][:2]
    s, aside = S.opened(); assert aside is None and not s.mended and not list(P('.').glob('history.damaged-*')); s.db.close()


def every(how, old):
    fill(old); shutil.copy('history.db', 'history.sound'); raw = P('history.db').read_bytes(); was, at = content(), holds(); n = len(raw) // 4096; tried = 0
    for page in range(1, n + 1) if how == 'zero' and not old else range(1 + (how == 'noise'), n + 1, 3):
        clear(); P('history.db').write_bytes(hurt(raw, page, how))
        if S.sound('history.db'): begin()[0].db.close(); assert all(x.startswith(y.rstrip('\0')) for i, r in was['turns'].items() for x, y in zip(r[:2], content()['turns'][i])), page; continue   # nothing stands in it, or only the end of a text
        judge(was, was['rooms'], set().union(*(v for p, v in at.items() if p >= page)) if how == 'cut' else at.get(page, set()), '%s, page %d of %d' % (how, page, n)) if how != 'cut' or page > 3 else None; tried += 1
    assert tried > 15, tried; return '%d of %d pages' % (tried, n)


for how, old in (('zero', False), ('noise', False), ('other', False), ('zero', True)):
    case('every page is lost once (%s)%s: all chats are there, and only what stood in that page is missing' % (how, ', in a history of 0.16' * old))(lambda how=how, old=old: every(how, old))


@case('the end of the file is missing: what stands before it is there')
def _():
    fill(); shutil.copy('history.db', 'history.sound'); raw = P('history.db').read_bytes(); was, at, n = content(), holds(), len(raw) // 4096
    for page in range(6, n + 1, 5):
        clear(); P('history.db').write_bytes(hurt(raw, page, 'cut')); lost = set().union(*(v for p, v in at.items() if p >= page)); s, aside = begin(); assert aside is None, page
        have = {i: r for i, *r in s.db.execute('select id,question,response from turns')}; s.db.close(); sound = [i for i in was['turns'] if i not in lost]
        assert all(have.get(i) == list(was['turns'][i][:2]) for i in sound), (page, [(i, have.get(i) and [x[-200:] for x in have[i]], was['turns'][i][:2]) for i in sound if have.get(i) != list(was['turns'][i][:2])][:1])


@case('several places at once, also neighbours: each costs its own')
def _():
    fill(); shutil.copy('history.db', 'history.sound'); raw = P('history.db').read_bytes(); was, at, n = content(), holds(), len(raw) // 4096; rnd = random.Random(5)
    for k in range(24):
        first = rnd.randrange(4, n - 5); pages = range(first, first + rnd.choice((2, 4))) if k % 2 else rnd.sample(range(2, n), 3); clear(); b = raw
        for p in pages: b = hurt(b, p, rnd.choice(('zero', 'noise')))
        P('history.db').write_bytes(b); judge(was, was['rooms'], set().union(*(at.get(p, set()) for p in pages)), 'pages %s' % list(pages))


def switched(path='history.db'):
    """What is on in this history by its rows: [(what, its name)]."""
    c = sqlite3.connect(path); have = {t for t, in c.execute("select name from sqlite_master where type='table'")}
    asks = dict(folders='select path from folders where trusted or opened>0', links="select name from links where isOn or tested is not null or tools<>'[]'", plugins='select name from plugins where isOn', plugin_versions="select name from plugin_versions where isOn or links like '%\"isOn\": 1%'",
                schedules='select title from schedules where active', skill_use="select name from skill_use where scope<>'new'", settings="select k from settings where k in ('cloud.consent','perflimiter') and v<>'0'", rooms="select title from rooms where waiting like '%\"why\": \"\"%'")
    out = [(t, n) for t, q in asks.items() if t in have for n, in c.execute(q)] + [('skill_use', 'the row for all skills is missing')] * (not c.execute("select 1 from skill_use where source='' and name='*'").fetchone()); c.close(); return out


def everything():
    """Chats, and everything that a person can switch on is on. An agent task has changed a file, and a second one was running when the app was ended."""
    fill(); s, _ = begin(); db = s.db; work = P('work').resolve(); work.mkdir(); db.execute('insert into folders(path,opened,trusted) values(?,5,1)', (str(work),))
    db.execute("""insert into links(name,kind,target,tools,isOn,tested) values('Notes','program','["/usr/bin/true"]','["read"]',1,5)"""); db.execute("insert into plugins(name,version,about,print,isOn,added) values('garden','1','','x',1,5)")
    db.execute("""insert into plugin_versions(name,version,about,print,isOn,added,at,links,since) values('garden','0','','x',1,4,'','[{"id": 7, "name": "Old", "isOn": 1, "tested": 5, "tools": ["read"]}]',4)"""); db.execute("update skill_use set scope=''")
    for n, state in ((1, 'done'), (2, 'running')):
        (work / ('%d.txt' % n)).write_text('after'); P('checkpoints', str(n)).mkdir(parents=True); P('checkpoints', str(n), 'a').write_text('before')
        files = [dict(path='%d.txt' % n, existed=True, copy='a', before=hashlib.sha256(b'before').hexdigest(), after=hashlib.sha256(b'after').hexdigest())]; P('checkpoints', str(n), 'list.json').write_text(json.dumps(dict(files=files)))
        db.execute("insert into agent_runs(id,folder,task,mode,state,started,ended,answer,saved) values(?,?,'Put it in order','Agent',?,5,6,'',?)", (n, str(work), state, json.dumps(files) if n == 1 else '[]'))
    for k in ('cloud.consent', 'perflimiter'): s.setting(k, '1')
    s.wait('What waits?', []); db.commit(); db.close(); return work


def lose(*pages, how='zero'):
    raw = P('history.db').read_bytes()
    for p in pages: raw = hurt(raw, p, how)
    P('history.db').write_bytes(raw)


def page(name):
    """A page with rows of this table, the last one: the highest leaf page of its tree. Read from the file itself, because not every Python's SQLite has dbstat."""
    c = sqlite3.connect('history.db'); (root,), (size,) = c.execute('select rootpage from sqlite_master where name=?', (name,)).fetchone(), c.execute('pragma page_size').fetchone(); c.close()
    raw = P('history.db').read_bytes(); todo, leaves = [root], []; number = lambda at, n: int.from_bytes(raw[at:at + n], 'big')
    while todo:
        n = todo.pop(); at = (n - 1) * size; head = at + 100 * (n == 1); kind = raw[head]
        if kind in (10, 13): leaves.append(n); continue
        assert kind in (2, 5), (name, n, kind)   # an inner page: every cell begins with the number of a page below it, and one more stands in the header
        todo += [number(head + 8, 4)] + [number(at + number(head + 12 + 2 * i, 2), 4) for i in range(number(head + 3, 2))]
    return max(leaves)


@case('ended by force at any step: at the next start everything is there, and the damaged file is kept once')
def _():
    fill(); lose(page('turns')); raw = P('history.db').read_bytes(); s, _ = begin(); told = s.mended; s.db.close(); steps = 0
    def seen(): v = content(); v['settings'] = None; v['rooms'] = {i: r[:8] + r[9:] for i, r in v['rooms'].items()}; return v   # without the time of the start
    good = seen()
    for at in range(1, 400):
        clear(); P('history.db').write_bytes(raw); pid = os.fork()
        if not pid:
            try:
                n = [0, 0]
                def tick(what=''):
                    n[1] += str(what).startswith('insert or ignore'); n[0] += not str(what).startswith('insert or ignore') or n[1] % 30 == 1   # of the many rows only every thirtieth
                    if n[0] == at: os.kill(os.getpid(), signal.SIGKILL)
                class C(sqlite3.Connection):
                    def execute(self, q, *a): tick(q); return super().execute(q, *a)
                    def commit(self): tick(); super().commit(); tick()
                real = sqlite3.connect; sqlite3.connect = lambda *a, **k: real(*a, **dict(k, factory=C)); sys.addaudithook(lambda e, a: tick() if e in ('os.link', 'os.rename', 'os.remove', 'os.chmod') else None); S.opened()
            finally: os._exit(0)
        if os.waitpid(pid, 0)[1] != signal.SIGKILL: break
        steps += 1; assert P('history.db').read_bytes() == raw or not switched(), at   # the damaged file, or one in which nothing is on
        s, aside = begin(); assert aside is None and s.mended and re.sub(r'\d{8}-\d{6}(-\d+)?', '', s.mended) == re.sub(r'\d{8}-\d{6}(-\d+)?', '', told), (at, s.mended); s.db.close(); now = seen()
        assert now == good, (at, [(t, i, r, now[t].get(i)) for t in good if now[t] != good[t] for i, r in good[t].items() if now[t].get(i) != r][:1]); kept = [f for f in P('.').glob('history.damaged-*')]
        assert len(kept) == 1 and kept[0].read_bytes() == raw and kept[0].name in s.mended and not list(P('.').glob('history.mending*')), (at, kept)
    assert steps > 40, steps; return '%d steps' % steps


@case('no number is used a second time after the rescue, also when the settings are lost as well')
def _():
    fill(); last = max(content()['turns']); P('artifacts/Harbor-%d.txt' % (last + 3)).write_text('a file that was attached'); lose(page('turns'), page('settings'), page('assistants'), page('schedules'), page('prompts')); s, _ = begin(); assert s.mended
    assert s.next_turn() > last + 3; s.manage(dict(action='new')); assert s.current > 8, s.current


@case('what was switched off is not on again, and what was private stays private')
def _():
    fill(); c = sqlite3.connect('history.db'); i = c.execute('select max(id) from turns where room=8').fetchone()[0]; c.close(); lose(page('skill_use'), page('rooms'), page('turns')); s, _ = begin()
    assert ('', '*', 'new') in s.db.execute('select * from skill_use').fetchall(), s.db.execute('select * from skill_use').fetchall()
    assert s.db.execute('select count(*),count(distinct title) from rooms').fetchone() == (8, 1) and s.db.execute("select count(*) from rooms where local='mended lost'").fetchone()[0] == 8
    s.allow(1); assert s.db.execute('select local from rooms where id=1').fetchone()[0] == 'lost' and O.blocked(s.db, 1).startswith(O.LOCAL['lost']) and len(s.export()['chats']) == 1   # an export is possible then, a cloud model is not
    assert s.db.execute('select known from turns where id=?', (i,)).fetchone()[0] == 0 and s.older(i)   # it is not given to a cloud model again
    assert 'skills' in s.mended and '8 chats have lost their names' in s.mended, s.mended


@case('put together again: nothing is trusted, connected, scheduled or switched on before the person says so, whatever was lost, and what the agent changed can still be undone')
def _():
    work = everything(); raw = P('history.db').read_bytes(); assert {t for t, _ in switched()} == {'folders', 'links', 'plugins', 'plugin_versions', 'schedules', 'skill_use', 'settings', 'rooms'}; tables = ('turns', 'by_slot', 'folders', 'links', 'plugins', 'schedules', 'skill_use', 'settings', 'memory')
    pages = {t: page(t) for t in tables}; rows = lambda: {t: len(v) for t, v in content().items()}; was = rows()
    for lost in (*((t,) for t in tables), tables, 'the first page'):
        clear(); P('history.db').write_bytes(raw); lose(*([1] if type(lost) is str else (pages[t] for t in lost))); s, aside = S.opened(); assert aside is None and s.mended and not switched(), (lost, switched())
        assert 'scheduled tasks, cloud answers' in s.mended and 'are off now' in s.mended and 'in Preferences under Tools' in s.mended, s.mended; now = rows()
        for t in ('folders', 'links', 'plugins', 'plugin_versions', 'schedules'): assert now.get(t, 0) == was[t] or t in lost or lost == 'the first page', (lost, t, now.get(t))   # off, but there
        x, q, dev = X.Extend(s.db, lambda p: None, vault=object()), T.Schedule(s.db), D.Dev(s.db, lambda *a: None, lambda p: None); assert x.offer() == {} and q.due() is None and not dev.root, (lost, x.offer(), q.due(), dev.root)
        w = s.waits(8); assert w and w['q'] == 'What waits?' and w['why'] == 'Your chat history was put together again. “Send now” asks it.', w; s.db.close()
    clear(); P('history.db').write_bytes(raw); lose(pages['by_slot']); s, _ = S.opened(); dev = D.Dev(s.db, lambda *a: None, lambda p: None); a = A.Agent(s.db, dev, lambda *a: None, Exception); dev.root = work
    assert [r[0] for r in s.db.execute('select state from agent_runs order by id')] == ['done', 'interrupted'] and 'The app closed' in a.one(2)['answer'] and all('1 file changed' in str(a.one(n)['noted']) for n in (1, 2)), [a.one(n) for n in (1, 2)]
    for n in (1, 2): assert a.undo(n)['done'] == ['%d.txt' % n] and (work / ('%d.txt' % n)).read_text() == 'before', n
    s.db.execute('update folders set trusted=1'); s.db.execute('update schedules set active=1'); s.db.commit(); s.told(); s.db.close(); s, _ = S.opened(); assert not s.mended and {t for t, _ in switched()} == {'folders', 'schedules'}   # what the person switches on again stays on


@case('a table that is not as the app makes it is no damage: it is written anew with its rows, nothing in it is on, and no chat has to wait')
def _():
    everything(); raw = P('history.db').read_bytes(); was = {t: len(v) for t, v in content().items()}
    def other(table, a, b): clear(); P('history.db').write_bytes(raw); c = sqlite3.connect('history.db'); c.execute('pragma writable_schema=on'); assert c.execute('update sqlite_master set sql=replace(sql,?,?) where name=? and instr(sql,?)', (a, b, table, a)).rowcount == 1; c.commit(); c.close(); c = sqlite3.connect('history.db'); r = c.execute('pragma integrity_check').fetchall(); c.close(); return r
    for table, a, b in (('folders', 'trusted int', 'trusted text'), ('folders', 'trusted int default 0', 'trusted int default 0 check(trusted=0)'), ('links', 'isOn integer', 'isOn text'), ('plugins', 'isOn integer', 'isOn text'), ('schedules', 'active integer', 'active text'), ('settings', 'v text', 'v int')):
        said = other(table, a, b); assert said != [('ok',)], (table, b); s, aside = S.opened(); assert aside is None and s.cleaned and not s.mended and not s.held() and not switched() and not list(P('.').glob('history.damaged-*')), (table, b, s.cleaned, s.mended, switched())
        assert not OWN.foreign(s.db) and s.db.execute('pragma integrity_check').fetchall() == [('ok',)] and all(len(content()[t]) == was[t] for t in ('folders', 'links', 'plugins', 'schedules', 'rooms', 'turns')), (table, b); s.db.close()
    assert other('turns', 'room integer', 'room text') != [('ok',)]; s, aside = S.opened(); assert aside is None and s.mended and not switched() and len(s.held()) == 8; s.go(3); assert len(s.packet()['rows']) == 4   # by such a table the app would find no message of a chat
    other('folders', 'trusted int', 'trusted text'); lose(page('turns')); s, aside = S.opened(); assert aside is None and s.mended and not s.cleaned and not switched() and not OWN.foreign(s.db)   # a damaged page as well


def leaves(s):
    """The chats of which something could leave this Mac: with a cloud model, with another program, or in an export."""
    rooms = [r for r, in s.db.execute('select id from rooms')]
    return {r for r in rooms if not O.blocked(s.db, r) or not O.blocked(s.db, r, other='Ollama')} | {r for r in rooms if s.export([r])['chats']}


@case('pages of an older state: a text can stand in the wrong message, and a deleted one is back; every chat stays on this Mac until it is allowed')
def _():
    fill(); older = P('history.db').read_bytes(); s, _ = begin(); db = s.db; assert leaves(s) == set(range(1, 9))   # nothing was damaged
    s.manage(dict(action='trash', ids=[3])); s.manage(dict(action='purge', ids=[3])); rnd = random.Random(3)
    for n in range(24): s.go(rnd.choice((1, 2, 4, 5, 6, 7, 8))); i = s.insert('Later question %d' % n); db.execute('update turns set response=? where id=?', (' '.join('later-%d-%d' % (n, k) for k in range(rnd.choice((40, 700, 1600)))), i)); db.commit()
    db.close(); raw = P('history.db').read_bytes(); was = content()['turns']; changed = [p for p in range(1, len(older) // 4096 + 1) if older[(p - 1) * 4096:p * 4096] != raw[(p - 1) * 4096:p * 4096]]; wrong = back = 0
    for k in range(60):
        clear(); b = raw
        for p in rnd.sample(changed, rnd.choice((1, 2, 3, 8))): b = b[:(p - 1) * 4096] + older[(p - 1) * 4096:p * 4096] + b[p * 4096:]
        P('history.db').write_bytes(b)
        if S.sound('history.db'): continue
        s, aside = begin(); assert aside is None and s.mended and 'wrong message' in s.mended and 'you deleted can be back' in s.mended, s.mended
        now = {i: r for i, *r in s.db.execute('select id,question,response,room from turns')}; odd = {r[2] for i, r in now.items() if i not in was}; back += bool(odd)
        for i, r in now.items():
            if i in was and (r[2] != was[i][3] or any(q not in (x or '') and 'cannot be read' not in q for x, y in zip(was[i][:2], r[:2]) for q in parts(y))): odd.add(r[2]); wrong += 1
        rooms = {r for r, in s.db.execute('select id from rooms')}; assert odd <= rooms and set(s.held()) == rooms and not leaves(s), (k, odd, leaves(s)); s.db.close()
    assert wrong and back, (wrong, back); return '%d texts in the wrong message, %d times a deleted one' % (wrong, back)


@case('a chat of a damaged history: the button opens this one, a copy waits as well, and what is private stays private')
def _():
    fill(); s, _ = begin(); s.go(2); s.keep_local('voice'); s.db.close(); lose(page('by_slot')); s, _ = begin(); mark = lambda r: s.db.execute('select local from rooms where id=?', (r,)).fetchone()[0]
    assert s.held() == list(range(1, 9)) and not leaves(s) and 'nothing is missing' in s.mended and mark(1) == 'mended' and mark(2) == 'mended voice'
    assert O.blocked(s.db, 1).startswith(O.LOCAL['mended']) and O.blocked(s.db, 2).startswith(O.LOCAL['voice'])
    try: s.transcript(1); raise AssertionError('it was written')
    except ValueError: pass
    s.go(1); s.manage(dict(action='duplicate', id=1)); copy = s.current; s.go(1); s.manage(dict(action='branch', id=s.rows()[-1][0])); branch = s.current; assert copy != branch and mark(copy) == mark(branch) == 'mended'
    s.go(3); s.manage(dict(action='branch', id=s.rows()[-1][0], project='Case: Alder')); assert mark(s.current) == 'mended case' and mark(3) == 'mended' and not s.export()['chats']
    s.allow(1); assert mark(1) == '' and leaves(s) == {1} and s.transcript(1) and mark(copy) == mark(branch) == mark(3) == 'mended'
    s.allow(2); assert mark(2) == 'voice' and O.blocked(s.db, 2).startswith(O.LOCAL['voice']) and [len(s.export([2])['chats']), len(s.export()['chats'])] == [1, 2]
    s.go(4); s.keep_local('knowledge'); s.go(5); s.insert('Open Notes', kind='agent'); s.go(6); s.manage(dict(action='update', id=6, key='project', value='Case: Alder')); s.db.commit(); assert not s.export([4, 5, 6])['chats']   # what comes later counts as well
    for r, why in ((4, 'knowledge'), (5, 'agent'), (6, 'case')): s.allow(r); assert mark(r) == why and O.blocked(s.db, r).startswith(O.LOCAL[why]) and len(s.export([r])['chats']) == 1, (r, mark(r))
    s.told(); s.db.close(); s, _ = begin(); assert not s.mended and mark(1) == '' and mark(3) == 'mended' and mark(6) == 'case'; s.manage(dict(action='new')); assert leaves(s) >= {s.current}   # a new chat is free


@case('a part of the disk that cannot be read is a damaged place')
def _():
    fill(); at = holds(); f = R.File('history.db'); p = next(p for p, v in at.items() if len(v) == 1 and f.page(p)[0] != 13); f.close(); real = R.os.pread
    def pread(f, n, at):
        if at == (p - 1) * 4096: raise OSError(errno.EIO, 'Input/output error')
        return real(f, n, at)
    os.pread = pread
    try: v = R.mend('history.db', 'new.db')
    finally: os.pread = real
    assert v['cut'] == 1 and v['messages'] == 39 and not v['gone'], v
    e = sqlite3.OperationalError('disk I/O error'); assert S.damaged(e) and not S.damaged(sqlite3.OperationalError('database is locked')) and not S.damaged(sqlite3.OperationalError('database or disk is full'))


@case('no room for the new file: nothing is changed, and the person reads what to do')
def _():
    fill(); lose(page('turns')); before = sha('history.db'); real = sqlite3.connect
    class C(sqlite3.Connection):
        def commit(self): raise sqlite3.OperationalError('database or disk is full')
    sqlite3.connect = lambda p, **k: real(p, **(dict(k, factory=C) if 'mending' in str(p) else k))
    try:
        try: S.opened(); raise AssertionError('it opened')
        except S.Closed as e: assert 'free space' in str(e) and 'Nothing was changed' in str(e), e
    finally: sqlite3.connect = real
    assert sha('history.db') == before and not [f for f in P('.').glob('history.*') if 'damaged' in f.name or 'mending' in f.name], list(P('.').glob('history.*'))
    s, aside = begin(); assert aside is None and s.mended; s.db.close()   # with room it works


@case('the person reads why the app cannot open: too little room at the start')
def _():
    text = (ROOT / 'release.py').read_text(); shown = []; tree = __import__('ast').parse(text); f = next(n for n in tree.body if getattr(n, 'name', '') == 'stopped')
    class Alert:
        def __getattr__(self, n): return lambda *a: shown.append((n, *a)) or self
    A_ = types.SimpleNamespace(NSAlert=Alert(), NSApplication=Alert()); g = dict(A=A_, os=types.SimpleNamespace(environ={}), traceback=types.SimpleNamespace(print_exception=lambda *a: None)); exec(compile(__import__('ast').Module(body=[f], type_ignores=[]), 'release.py', 'exec'), g)
    def says(e): shown.clear(); g['stopped'](type(e), e, None); return [v[1] for v in shown if v[0] == 'setInformativeText_'], ('runModal',) in shown
    assert says(S.Closed('Free some space.')) == (['Free some space.'], True); full = "This Mac's disk is full. Free some space, then open DENBOX AI again. Your chats and files are still there."
    assert says(sqlite3.OperationalError('database or disk is full')) == says(OSError(28, 'No space left on device')) == ([full], True) and says(ValueError('x')) == ([], False)
    g['os'].environ['DENBOX_HEADLESS'] = '1'; assert says(S.Closed('x')) == ([], False); assert 0 < text.index('sys.excepthook=stopped') < text.index("runpy.run_path('store.py')['opened']()")


@case('while the app runs: a page that cannot be read hides neither the list of chats nor other chats')
def _():
    fill(); at = holds(); p = max(p for p, v in at.items() if len(v) == 1); i = min(at[p]); s, _ = begin(); room = s.db.execute('select room from turns where id=?', (i,)).fetchone()[0]; s.go(next(r for r in range(1, 9) if r != room)); s.db.execute('pragma cache_size=0')
    lose(p); assert len(s.packet()['rooms']) == 8 and s.packet()['rows']; s.go(next(r for r in range(8, 0, -1) if r != room)); assert s.packet()['rows']
    try: s.go(room); s.packet(); raise AssertionError('read')
    except sqlite3.DatabaseError as e: assert s.damaged(e) and 'Quit DENBOX AI and open it again' in s.DAMAGED
    s.db.close(); s, aside = begin(); assert aside is None and s.mended; s.go(room); assert s.packet()['rows']


@case('a page at the top that is older than the pages below it loses no message')
def _():
    def add(many):
        s, _ = begin()
        for n in range(many): i = s.insert('Question %d' % n); s.db.execute('update turns set response=? where id=?', ('word ' * 400, i)); s.db.commit()
        c = s.db; c.execute('pragma journal_mode=delete'); ids = {r[0] for r in c.execute('select id from turns')}; root, size = c.execute("select rootpage from sqlite_master where name='turns'").fetchone()[0], c.execute('pragma page_size').fetchone()[0]; c.close()
        return ids, (root - 1) * size, size
    _, at, size = add(40); old = P('history.db').read_bytes()[at:at + size]; assert old[0] == 5, 'the page at the top leads to others'
    ids, _, _ = add(40); raw = P('history.db').read_bytes(); P('history.db').write_bytes(raw[:at] + old + raw[at + size:])
    R.mend('history.db', 'new.db'); c = sqlite3.connect('new.db'); got = {r[0] for r in c.execute("select id from turns where response like 'word %'")}; c.close()
    assert got == ids, 'lost %d of %d' % (len(ids - got), len(ids))


def works():
    """A chat with messages that holds a linked project and a scene, and one without messages that holds only a scene. Every state is long and different. Returns {(table, number): state}."""
    L, C = load('linked_store.py'), load('scene_store.py'); s, _ = begin(); db = s.db; i = s.insert('Make it'); db.execute("update turns set response='Here' where id=?", (i,)); db.commit(); room = s.current; long_ = lambda *who: ' '.join('.'.join(map(str, (*who, k))) for k in range(700))
    state = lambda n: dict(schema=1, recipe='priced_gathering', sources={}, fields={}, artifacts={}, next=dict(s=1, f=1, b=1), note=long_('L', n)); scene = lambda *n: json.dumps(dict(schema=1, name=long_('S', *n), objects={}, materials={}, lights={}, camera={}, anim={}))
    pid = L.create(db, room, 'Party', state(0)); rev = L.load(db, pid)[1]['head']
    for n in range(1, 6): rev = L.commit(db, pid, rev, state(n), 'edit')
    make = lambda room, title, k: C.create(db, room, title, json.loads(scene(k, 0))); a = make(room, 'House', 1); head = lambda i: db.execute('select head from scenes where id=?', (i,)).fetchone()[0]
    for n in range(1, 9): C.save(db, room, a, head(a), json.loads(scene(1, n)), 'edit')
    db.executemany('insert into scene_assets(scene,sha256,size,bytes,added) values(?,?,?,?,?)', [(a, hashlib.sha256(b'%d' % n).hexdigest(), 3000, 'QUJD' * 1000, 1.5) for n in range(3)])
    s.manage(dict(action='new')); b = make(s.current, 'Garden', 2); db.commit(); db.execute('pragma wal_checkpoint(truncate)'); db.close(); return states()


def states(path='history.db'):
    c = sqlite3.connect(path); out = {(t, i): x for t, what in (('linked_revisions', 'state'), ('scene_revisions', 'state'), ('scene_assets', 'bytes||sha256')) for i, x in c.execute('select id,%s from %s' % (what, t))}; c.close(); return out


def opens(s, name):
    """Everything that has a revision left can be opened in its chat, and every step back leads somewhere. Returns how many projects and scenes there are."""
    L, C = load('linked_store.py'), load('scene_store.py'); db = s.db; rooms = {r[0] for r in s.packet()['rooms']}; ids = lambda t, own: [i for i, in db.execute('select id from %s where id in (select %s from %s_revisions)' % (t, own, t.rstrip('s')))]
    for p in ids('linked', 'project'):
        project, branch, state, _ = L.load(db, p); assert project['room'] in rooms and state['note'], name
        assert branch['head'] == db.execute('select max(id) from linked_revisions where project=?', (p,)).fetchone()[0], (name, branch); steps = 1
        while (h := L.undo(db, p, branch['head'])): branch['head'] = h; steps += 1; L.load(db, p)
        assert steps == db.execute('select count(*) from linked_revisions where project=?', (p,)).fetchone()[0], (name, steps)
        while (h := L.redo(db, p, branch['head'])): branch['head'] = h
    for i in ids('scenes', 'scene'): room = db.execute('select room from scenes where id=?', (i,)).fetchone()[0]; assert room in rooms and C.view(db, room, i)['state']['name'], name
    return len(ids('linked', 'project')), len(ids('scenes', 'scene'))


@case('linked projects and scenes: every page is lost once; what can be read stays and opens, nothing is in the wrong list, and what is missing is said')
def _():
    was = works(); raw = P('history.db').read_bytes(); lost_ = 0
    for page_ in range(1, len(raw) // 4096 + 1):
        clear(); P('history.db').write_bytes(hurt(raw, page_, 'zero'))
        if S.sound('history.db'): continue
        there = R.mend('history.db', 'new.db') and states('new.db'); s, aside = begin(); assert aside is None and s.mended, page_; now = states()
        assert now == there and all(was.get(k) == x for k, x in now.items()), (page_, [k for k, x in now.items() if was.get(k) != x][:3], len(there), len(now))
        gone = was.keys() - now.keys(); lost_ += bool(gone); assert len(gone) < 7, (page_, len(gone))
        for t, word in (('linked_revisions', 'linked documents'), ('scene_revisions', '3D scenes'), ('scene_assets', '3D scenes')): assert not any(k[0] == t for k in gone) or word in s.mended and 'nothing is missing' not in s.mended, (page_, gone, s.mended)
        many = opens(s, 'page %d' % page_); assert many == (1, 2) or gone or 'nothing is missing' not in s.mended, (page_, many, s.mended); s.db.close(); s, _ = begin(); opens(s, 'page %d, the next start' % page_); s.db.close()
    assert lost_ > 5, lost_; return '%d pages held a state' % lost_


@case('the lists of linked projects, scenes or chats are lost: their contents get new ones, also in a chat without messages')
def _():
    was = works(); raw = P('history.db').read_bytes(); pages = {t: page(t) for t in ('linked', 'linked_branches', 'scenes', 'rooms')}
    for lost in (*((t,) for t in pages), tuple(pages)):
        clear(); P('history.db').write_bytes(raw); lose(*(pages[t] for t in lost)); s, aside = begin(); assert aside is None and states() == was and opens(s, str(lost)) == (1, 2), lost
        assert 'nothing is missing' not in s.mended and all(w in s.mended for t, w in (('linked', 'linked documents'), ('linked_branches', 'linked documents'), ('scenes', '3D scenes'), ('rooms', 'lost their names')) if t in lost), (lost, s.mended); assert not leaves(s), lost; s.db.close()
    clear(); P('history.db').write_bytes(raw); c = sqlite3.connect('history.db'); c.execute('delete from rooms where id not in (select room from turns)'); c.commit(); c.close(); lose(page('settings')); s, _ = begin(); assert s.mended and opens(s, 'erased') == (1, 1); s.db.close()   # an earlier version erased this chat, and the list of chats is whole: what is left of it goes


@case('the parts of the file that name these lists are lost: a state is told from another by what it says, and one that says nothing is in neither list')
def _():
    was = works(); assert [R.says((1, 1, None, 1.5, 'edit', '', 0, x)) for x in ('{"schema":1,"fields":{}}', '{"schema":1,"objects":{},"materials":{},"lights":{},"camera":{},"anim":{}}', '{"schema":1,"objects":{}}', '[]', '{', None)] == ['linked_revisions', 'scene_revisions', None, None, None, None]
    c = sqlite3.connect('history.db'); c.execute('pragma writable_schema=on'); c.execute("delete from sqlite_master where name like 'linked%' or name like 'scene%'"); c.commit(); c.close(); lose(page('settings'))
    s, _ = begin(); assert states() == was and opens(s, 'names') == (1, 2), (len(states()), len(was)); s.db.close()
    assert R.says((1, 1, 'a' * 64, 5, 'QUJD', 1.5)) == 'scene_assets' and R.says((1, 1, 'a' * 64, 5, '[]', None)) == 'linked_branches' and R.says((1, 1, 'Main', 5, [40], None)) is None


@case('two branches of a project: a lost end goes back to a state of its own branch')
def _():
    db = sqlite3.connect(':memory:'); [db.execute(OWN.PARTS[0]['table', t][0]) for t in ('rooms', 'linked', 'linked_branches', 'linked_revisions', 'scenes', 'scene_revisions')]; db.execute("insert into rooms(id,title) values(1,'A')"); db.execute("insert into linked values(1,1,1,'P',1,5)")
    db.executemany("insert into linked_revisions(id,project,parent,at,kind,state) values(?,1,?,1,'edit','{}')", [(1, None), (2, 1), (3, 2), (4, 2), (5, 4), (6, 3)]); db.executemany('insert into linked_branches values(?,1,?,?,?,?)', [(1, 'Main', 7, '[6, 9]', None), (2, 'Other', 5, '[]', 2)])
    assert R.projects(db) == 0 and db.execute('select id,head,redo from linked_branches').fetchall() == [(1, 3, '[6]'), (2, 5, '[]')], db.execute('select id,head,redo from linked_branches').fetchall()


@case('a copy for a backup keeps the projects and scenes of a damaged history')
def _():
    was = works(); raw = P('history.db').read_bytes(); B = load('backup.py')
    for t in ('linked', 'scenes', 'rooms'):
        clear(); P('history.db').write_bytes(raw); lose(page(t)); c = sqlite3.connect('history.db'); B._rescue(c, 'copy.db'); c.close(); assert states('copy.db') == was, t
        c = sqlite3.connect('copy.db'); assert all(c.execute('select count(*) from %s where %s not in (select id from %s)' % x).fetchone()[0] == 0 for x in (('linked', 'room', 'rooms'), ('scenes', 'room', 'rooms'), ('linked_revisions', 'project', 'linked'), ('scene_revisions', 'scene', 'scenes'))), t; c.close()


@case('one letter that is not text does not hide a chat')
def _():
    fill(); s, _ = begin(); s.db.execute("update turns set question=cast(x'61ff62' as text) where id=3"); s.db.commit(); room = s.db.execute('select room from turns where id=3').fetchone()[0]; s.go(room); assert any(r[1] == 'a\ufffdb' for r in s.packet()['rows'])


bad = 0
for ok, name, detail in results: print(('PASS  ' if ok else 'FAIL  ') + name + (' | ' + str(detail) if detail else '')); bad += not ok
print('rescue: %d passed, %d failed, %d total' % (len(results) - bad, bad, len(results))); sys.exit(1 if bad else 0)

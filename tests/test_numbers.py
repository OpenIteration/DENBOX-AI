"""A number that was given out once is never given to something else. An assistant remembers its documents by number, a task its chat, a case its folder: what they
point to may be gone, but it must never be the next new thing. The databases here are made up, also those in the state in which a version before 0.17.0 leaves them.
The store, the tasks, Knowledge, the cases and perform() of the app are the real ones; the models and the window are stand-ins. python3 -I tests/test_numbers.py"""
import ast, json, os, pathlib, re, runpy, shutil, sqlite3, sys, tempfile, time, types
here = pathlib.Path(__file__).resolve().parent.parent; P = pathlib.Path; home = tempfile.TemporaryDirectory(); app = P(home.name).resolve() / 'app'; app.mkdir()
for f in here.glob('*.py'): shutil.copy(f, app / f.name)
(app / 'knowledge.py').write_text((app / 'knowledge.py').read_text().replace('_model = []\n', '_model = [None]\n'))   # words only: the sentence model of macOS is not needed here
S, T, C = (runpy.run_path(str(app / n)) for n in ('store.py', 'schedule.py', 'casestore.py')); tree = ast.parse((here / 'release.py').read_text()); results = []


def case(name):
    def go(f):
        with tempfile.TemporaryDirectory() as t:
            os.chdir(t); [shutil.copy(p, t) for p in app.glob('*.py')]; os.mkdir('artifacts')
            try: f(); results.append((True, name, ''))
            except Exception as e: results.append((False, name, '%s in line %d: %s' % (type(e).__name__, [x.lineno for x in __import__('traceback').extract_tb(e.__traceback__) if x.filename == __file__][-1], str(e)[:300])))
            finally: os.chdir('/')
    return go


def code(*names, **g):
    """These functions of the app, with stand-ins for what they use."""
    for n in tree.body:
        if isinstance(n, ast.FunctionDef) and n.name in names: exec(compile(ast.Module(body=[n], type_ignores=[]), 'release.py', 'exec'), g)
    return types.SimpleNamespace(**{n: g[n] for n in names})


def running(s, plans):
    """perform() of the app: a scheduled task answers in its own chat."""
    return code('perform', db=s.db, store=s, plans=plans, json=json, os=os, stayed={}, answered_by={}, noteborn=lambda *a: None, background=None, history=lambda: None, send=lambda v: None, launch=lambda *a: None, tuned=lambda: {}, limited=lambda m: {}, given=lambda *a: None,
                hub=types.SimpleNamespace(active=lambda: {}), outgoing=types.SimpleNamespace(program=lambda m: False), routes=types.SimpleNamespace(decide=lambda *a, **k: dict(model=dict(runtime='bundled'), why='', name='x'), env=lambda r: {}, planned=lambda v, m: v)).perform


def know(): return types.SimpleNamespace(**runpy.run_path('knowledge.py'))
def text(name, words): P(name).write_text(words); return name
def task(s, title='Morning letter', prompt='Summarise my private notes', room=0):
    i = s.db.execute("insert into schedules(title,prompt,every,start,next,room,last) values(?,?,'Daily',?,?,?,?)", (title, prompt, time.time(), time.time() - 5, room, time.time() - 90 if room else 0)).lastrowid; s.db.commit(); return i   # one with a chat has run
def chat(s, i, title, question='', project=''):
    """A chat as a version before 0.17.0 writes it: with the number that SQLite chose there."""
    s.db.execute('insert into rooms(id,title,project,updated) values(?,?,?,?)', (i, title, project, time.time()))
    if question: s.insert(question, room=i)
    s.db.commit()
def room(s, i=1): return s.db.execute('select room from schedules where id=?', (i,)).fetchone()[0]
def forget(db):
    """What a version before 0.17.0 does not know: the numbers that were given out."""
    db.execute("delete from settings where substr(k,1,5)='last.' or k='docs.seen'"); db.commit()
def helpers(s, k):
    """The start of the app looks at the documents of the assistants."""
    code('owndocs', know=k, store=s, sqlite3=sqlite3, traceback=__import__('traceback')).owndocs(); return {a[1]: a[3] for a in s.assistants()}
def purge(s, i): s.manage(dict(action='trash', ids=[i])); s.manage(dict(action='purge', ids=[i]))


@case('a removed document leaves its number, and the assistant says that its documents are gone')
def _():
    s, k = S['Store'](), know(); db = k.connect(); k.add(db, text('price list.txt', 'Price list. The large window costs 400 euros.')); lease = k.add(db, text('lease.txt', 'Lease of the house. The tenant pays 900 euros of rent.'))[0]['id']
    a = s.manage(dict(action='assistantSave', name='Lease helper', docs=[lease]))['assistantSaved']; k.remove(db, lease, lambda p: p.unlink())
    new = k.add(db, text('letter.txt', 'Letter from my doctor. The treatment starts in May.'))[0]['id']; docs = s.assistant(a)['docs']
    assert new != lease and docs == [lease] and not k.search(db, 'When does the treatment start?', docs=docs) and 'no longer in Knowledge' in k.nothing(db, docs), (lease, new, docs)
    k.remove(db, new, lambda p: p.unlink()); assert k.add(db, 'letter.txt')[0]['id'] not in (lease, new), 'the same file again is a new document'


@case('Knowledge of a version before 0.17.0: a document that is removed now, and one that was removed before')
def _():
    s, k = S['Store'](), know(); db = k.connect(); [k.add(db, text('%d.txt' % n, 'Document number %d about gardens.' % n)) for n in (1, 2, 3)]; forget(db)
    k.remove(db, 3, lambda p: p.unlink()); assert k.add(db, text('new.txt', 'Something new about gardens.'))[0]['id'] > 3
    [k.remove(db, i, lambda p: p.unlink()) for i, in db.execute('select id from docs where id>2').fetchall()]; forget(db); assert db.execute('select max(id) from docs').fetchone()[0] == 2   # the state after 0.16 removed number 3
    s.manage(dict(action='assistantSave', name='Garden', docs=[1, 3])); began = []
    g = code('knowadd', adding=[None], know=k, store=s, sys=sys, json=json, pathlib=pathlib, emit=lambda v: None, AppHelper=types.SimpleNamespace(callAfter=lambda f: None), traceback=__import__('traceback'), threading=__import__('threading'),
             subprocess=types.SimpleNamespace(Popen=lambda *a, **q: began.append(a) or types.SimpleNamespace(stdin=__import__('io').StringIO(), stdout=[], wait=lambda: 0)))
    g.knowadd(['x']); assert began and k.add(db, text('other.txt', 'Another one about gardens.'))[0]['id'] > 3, 'the assistant still remembers number 3'


@case('an assistant to which a version before 0.17.0 gave a foreign document lets go of it')
def _():
    s, k = S['Store'](), know(); db = k.connect(); [k.add(db, text('%d.txt' % n, 'Document number %d about gardens.' % n)) for n in (1, 2, 3)]; now = time.time()
    db.executemany('update docs set added=? where id=?', [(now - 900, 1), (now - 800, 2), (now - 100, 3)]); forget(db)
    for name, docs in (('Mixed', [1, 3]), ('Foreign', [3]), ('Sound', [1, 2]), ('Plain', [])): s.manage(dict(action='assistantSave', name=name, docs=docs))
    s.db.execute('update assistants set updated=?', (now - 500,)); s.db.execute("insert into assistants(name,docs,updated) values('Damaged','[1,',?)", (now - 500,)); s.db.commit()   # number 3 came later than all of them
    g = code('owndocs', know=k, store=s, sqlite3=sqlite3, traceback=__import__('traceback')); g.owndocs(); got = {a[1]: a[3] for a in s.assistants()}; there = {i for i, in db.execute('select id from docs')}
    assert got['Sound'] == [1, 2] and got['Plain'] == [] and got['Mixed'][0] == 1 and len(got['Mixed']) == 2 and len(got['Foreign']) == 1 and not {got['Mixed'][1], got['Foreign'][0]} & there, got
    assert 'no longer in Knowledge' in k.nothing(db, got['Foreign']) and next(a for a in s.assistants() if a[1] == 'Damaged')[4]
    new = k.add(db, text('new.txt', 'Something new about gardens.'))[0]['id']; assert all(new not in d for d in got.values()), (new, got)
    g.owndocs(); assert {a[1]: a[3] for a in s.assistants()} == got, 'the second start changed something'


@case('a clock that was wrong takes no document from an assistant; an earlier version that was used in between is noticed')
def _():
    s, k = S['Store'](), know(); db = k.connect(); real, ahead = time.time, [3600]
    clock = types.SimpleNamespace(**{n: getattr(time, n) for n in dir(time)}); clock.time = lambda: real() + ahead[0]; k.add.__globals__['time'] = clock
    a = k.add(db, text('a.txt', 'My letter about gardens.'))[0]['id']; ahead[0] = 0   # it came while the clock was an hour ahead
    s.manage(dict(action='assistantSave', name='Letters', docs=[a])); assert helpers(s, k) == helpers(s, k) == dict(Letters=[a]), 'the assistant lost its document'
    b = k.add(db, text('b.txt', 'My second letter about gardens.'))[0]['id']; s.manage(dict(action='assistantSave', name='Second', docs=[b])); ahead[0] = 7200
    db.execute('delete from docs where id=?', (b,)); db.execute("insert into docs(id,sha256,stored,added) values(?,'c','c',?)", (b, clock.time())); db.commit()   # 0.16.4 removes it and gives its number to the next one
    got = helpers(s, k); assert got['Letters'] == [a] and b not in got['Second'] and helpers(s, k) == got, got
    for odd in ('text', b'\0', None, 1e300, -1):
        db.execute('update docs set added=?', (odd,)); db.execute("insert or replace into settings values('docs.seen',?)", (odd,)); db.commit(); helpers(s, k)
        assert abs(k.add(db, text('d%s.txt' % len(str(odd)), 'Letter %r.' % (odd,)))[0]['added'] - clock.time()) < 60, 'the date of a new document'


@case('without Knowledge, or with a damaged one, the app starts and nothing is made')
def _():
    s, k = S['Store'](), know(); s.manage(dict(action='assistantSave', name='A', docs=[2])); g = code('owndocs', know=k, store=s, sqlite3=sqlite3, traceback=types.SimpleNamespace(print_exc=lambda: None))
    g.owndocs(); assert not P('knowledge').exists(); P('knowledge').mkdir(); P('knowledge/knowledge.db').write_bytes(b'\0' * 9000); g.owndocs(); assert s.assistants()[0][3] == [2]


@case('the chat of a task is deleted for good: the task lets go of it, and its next run makes a chat of its own')
def _():
    s = S['Store'](); plans = T['Schedule'](s.db); do = running(s, plans); n = task(s); do(plans.get(n)); own = room(s); assert own and s.db.execute('select title from rooms where id=?', (own,)).fetchone()[0] == 'Morning letter'
    do(plans.get(n)); assert room(s) == own, 'a second run stays in the same chat'
    purge(s, own); assert room(s) == 0 and plans.view()[0][7] == 0, 'the task still names a chat that is gone'
    s.manage(dict(action='new', project='Case: Roe', temp=False)); case_ = s.current; assert case_ != own; do(plans.get(n))
    assert room(s) not in (own, case_, 0) and not s.db.execute('select 1 from turns where room=?', (case_,)).fetchone(), 'the task wrote into a foreign chat'


@case('a history of a version before 0.17.0 in which a deleted chat was the newest one')
def _():
    s = S['Store'](); plans = T['Schedule'](s.db); task(s, room=5); chat(s, 4, 'Garden', 'q'); forget(s.db); s.db.close()
    s = S['Store'](); plans = T['Schedule'](s.db); s.manage(dict(action='new')); assert s.current > 5, s.current
    assert room(s) == 0, 'the task names a chat that is gone'


@case('a task to which a version before 0.17.0 gave a foreign chat lets go of it, and one with its own chat keeps it')
def _():
    s = S['Store'](); T['Schedule'](s.db)
    chat(s, 5, 'Case: Roe', 'What does the notice say?', 'Case: Roe'); task(s, 'Morning letter', 'Summarise my private notes', 5); s.insert('Summarise my private notes', room=5)   # foreign, and the task has written into it already
    chat(s, 6, 'New chat', '', 'Case: Doe'); task(s, 'News', 'What is new?', 6)                                                        # foreign and empty
    chat(s, 7, 'Weather', 'Tell me the weather'); task(s, 'Weather', 'And the wind?', 7)                                               # its own; the text was changed since
    chat(s, 8, 'My new name', 'Plan my day'); task(s, 'Day', 'Plan my day', 8)                                                         # its own; the chat was renamed
    chat(s, 9, 'Bin', 'Sort my mail', 'Home'); s.db.execute('update rooms set trashed=1 where id=9'); task(s, 'Mail', 'Sort my mail', 9)   # its own, in the Trash
    forget(s.db); s.db.close(); s = S['Store'](); plans = T['Schedule'](s.db); assert [room(s, i) for i in range(1, 6)] == [0, 0, 7, 8, 9], [room(s, i) for i in range(1, 6)]
    do = running(s, plans); do(plans.get(1)); do(plans.get(5)); assert s.db.execute('select count(*) from turns where room=5').fetchone() == (2,), 'the task wrote into a foreign chat again'
    assert [s.db.execute('select project,trashed from rooms where id=?', (room(s, i),)).fetchone() for i in (1, 5)] == [('', 0), ('Home', 0)] and room(s, 5) != 9, 'a new chat stays in the project of the one in the Trash'


@case('every way to make a chat takes a new number, also after a temporary one and an import that failed')
def _():
    s = S['Store'](); given = {s.current}
    def new(x, **k):
        s.manage(dict(k, action=x)); assert s.current not in given, (x, s.current, given); given.add(s.current); return s.current
    s.insert('q'); first = new('new', project='Garden'); s.insert('one'); s.insert('two'); s.db.execute("update turns set response='yes'"); new('duplicate', id=first); new('branch', id=s.db.execute('select max(id) from turns').fetchone()[0]); purge(s, s.current); new('new')
    temp = new('new', temp=True); s.insert('secret'); new('new'); assert not s.db.execute('select 1 from rooms where id=?', (temp,)).fetchone()   # it is gone when another chat is opened
    out = s.export([first]); assert s.load(out) == 1; made = s.db.execute('select max(id) from rooms').fetchone()[0]; assert made not in given; given.add(made)
    next_ = s.next_turn; s.next_turn = lambda: 1 / 0   # an import that stops half way leaves nothing
    try: s.load(out); raise AssertionError('imported')
    except ZeroDivisionError: s.next_turn = next_
    assert s.db.execute('select max(id) from rooms').fetchone()[0] == made; purge(s, made); new('new')
    s.db.execute('update rooms set trashed=1'); s.db.commit(); s.manage(dict(action='purge', ids=[i for i, in s.db.execute('select id from rooms')])); assert s.current not in given; given.add(s.current)   # the last one is gone: a new one is made
    s.db.close(); s = S['Store'](); s.manage(dict(action='new')); assert s.current not in given, (s.current, given)


@case('messages whose chat has no row are shown again, in one chat for each number, and stay on this Mac')
def _():
    s = S['Store'](); chat(s, 7, 'Garden', 'What grows in May?'); s.insert('And in June?', room=7); s.db.execute('delete from rooms where id=7'); s.db.commit(); s.db.close(); s = S['Store']()
    assert s.db.execute('select title,local from rooms where id=7').fetchone() == ('Chat without its name', 'lost'); s.manage(dict(action='select', id=7)); assert [r[1] for r in s.rows()] == ['What grows in May?', 'And in June?']
    out = runpy.run_path('outgoing.py'); assert out['blocked'](s.db, 7, dict(name='A cloud model')), 'its messages may leave this Mac'; s.manage(dict(action='new')); assert s.current > 7


@case('assistants and tasks: a deleted one leaves its number')
def _():
    s = S['Store'](); plans = T['Schedule'](s.db); save = lambda **k: s.manage(dict(action='assistantSave', name='A', docs=[], **k))['assistantSaved']
    a, b = save(), save(); s.manage(dict(action='assistantDelete', id=b)); assert save() not in (a, b)
    s.db.execute("insert into rooms(id,title,assistant) values(90,'A chat whose assistant is lost',40)"); s.db.commit(); assert save() > 40, 'a chat still names assistant 40'
    x = dict(title='T', prompt='p', every='Daily', start=time.time() + 600); plans.save(x); plans.save(x); plans.remove(2); plans.save(x); assert sorted(r[0] for r in plans.view()) == [1, 3], plans.view()


@case('a new list of cases does not take the folder of an earlier case')
def _():
    db = C['connect'](); a = C['case_id'](db, 'Alder'); P('one.txt').write_text('The notice.'); P('two.txt').write_text('The letter.')
    add = lambda c, n: C['add_document'](db, c, n, n, [['x']])[0]; one = add(a, 'one.txt'); kept = P(one['stored']).read_bytes(); assert C['case_id'](db, 'Alder') == a
    db.close(); P('cases/cases.db').unlink(); P('cases/note').write_text('x'); db = C['connect'](); b = C['case_id'](db, 'Birch')
    assert b != a and add(b, 'two.txt')['stored'].startswith('cases/%d/' % b) and P(one['stored']).read_bytes() == kept and len(list(P('cases/%d/originals' % a).iterdir())) == 1; db.close()


@case('what is left of a case, a document or a task that is not in its list does not fall to the next new one')
def _():
    db = C['connect'](); db.execute("insert into documents(id,case_id,label,filename,sha256,stored) values(4,3,'D1','other.txt','0','cases/3/originals/D1-000000000000.txt')")
    db.execute("insert into passages(id,doc_id,page,para,text) values(1,6,1,1,'Other words')"); db.execute("insert into facts(case_id,doc_id,quote) values(5,9,'Other words')"); db.execute("insert into audit(case_id,event) values(7,'case created')"); db.commit()
    c = C['case_id'](db, 'Birch'); assert c == 8 and not C['documents'](db, c) and not C['facts'](db, c), c
    d = C['add_document'](db, c, text('mine.txt', 'mine'), 'mine.txt', [['My own words']])[0]; assert d['id'] == 10 and [p['text'] for p in C['passages'](db, d['id'])] == ['My own words'], d['id']; db.close()
    s = S['Store'](); runs = runpy.run_path('agent.py'); s.db.execute("insert into turns(id,question,response,files,room,slot,kind,stats) values(1,'q','a','[]',1,1,'agent','{\"run\":31}')"); s.db.commit(); s.db.close()
    s = S['Store'](); s.db.execute('create table if not exists agent_runs(id integer primary key autoincrement,task text,chat integer)'); n = s.db.execute("insert into agent_runs(task,chat) values('mine',1)").lastrowid; assert n > 31 and n not in s.runs(), n


ODD = (10 ** 12 - 1, 10 ** 12, 10 ** 15 - 1, 2 ** 53, 2 ** 63 - 1, -7, 'many', None)   # a restored database can hold anything


@case('odd numbers in a history, as a mark, as a row, or named by something else: new chats, messages, assistants, tasks and prompts go on')
def _():
    for odd in ODD:
        for way in ('mark', 'row', 'named'):
            for f in P('.').glob('history.db*'): f.unlink()
            s = S['Store'](); T['Schedule'](s.db); db = s.db; db.executescript('create table agent_runs(id integer primary key autoincrement,task text); insert into agent_runs(task) values(1)'); s.insert('q'); number = type(odd) is int
            if way == 'mark':
                for k in ('last.rooms', 'last.assistants', 'last.schedules', 'lastturn', 'local.seen'): db.execute('insert or replace into settings values(?,?)', (k, odd))
                s.manage(dict(action='promptSave', title='a', text='one')); db.execute("insert or ignore into sqlite_sequence values('prompt_history',0)"); db.execute('update sqlite_sequence set seq=?', (odd,))
            elif way == 'row' and number:
                db.execute("insert into rooms(id,title) values(?,'x')", (odd,)); db.execute("insert into assistants(id,name) values(?,'x')", (odd,)); db.execute("insert into turns(id,question,response,files,room,slot) values(?,'q','a','[]',?,?)", (odd, odd, odd))
                db.execute("insert into schedules(id,title) values(?,'x')", (odd,)); db.execute('insert into agent_runs(id,task) values(?,2)', (odd,)); db.execute('insert into prompt_history(id,prompt) values(?,1)', (odd,))
            elif way == 'named': db.execute('insert into schedules(room,last) values(?,1)', (odd,)); db.execute('update turns set room=? where 0', (odd,)); db.execute('update rooms set parent=?,assistant=?', (odd, odd)); db.execute("insert into staged values('a',?,'{}',0)", (odd,))
            db.commit(); old = {t: {i for i, in db.execute('select id from ' + t)} for t in ('rooms', 'assistants', 'schedules', 'turns', 'agent_runs')}; s.db.close(); given = {t: [] for t in old}
            for again in range(2):   # a new start does not bring it back
                s, aside = S['opened'](); plans = T['Schedule'](s.db); assert not aside
                for n in range(3):
                    s.manage(dict(action='new')); given['rooms'].append(s.current); given['turns'].append(s.insert('q')); given['assistants'].append(s.manage(dict(action='assistantSave', name='A', docs=[]))['assistantSaved'])
                    plans.save(dict(title='T', prompt='p', every='Daily', start=time.time() + 600)); given['schedules'].append(s.db.execute('select id from schedules order by rowid desc').fetchall()); given['agent_runs'].append(s.db.execute("insert into agent_runs(task) values('new')").lastrowid)
                    s.manage(dict(action='promptSave', title='p%d%d' % (again, n), text='one')); i = s.db.execute('select id from prompts order by title desc').fetchone()[0]; s.manage(dict(action='promptSave', id=i, title='p%d%d' % (again, n), text='two')); assert s.db.execute('select count(*) from prompt_history where prompt=?', (i,)).fetchone()[0], 'the earlier text of a prompt is not kept'
                s.db.commit(); s.db.close()
            for t in ('rooms', 'turns', 'assistants', 'agent_runs'): assert len(set(given[t])) == 6 and not set(given[t]) & (old[t] - {odd}) and all(0 < i <= 10 ** 12 for i in given[t]), (odd, way, t, given[t], old[t])


@case('odd numbers in the names of files, and in the lists of Knowledge and of the cases')
def _():
    P('artifacts/Harbor-999999999999.txt').write_text('old'); P('artifacts/Harbor-7.txt').write_text('old'); P('artifacts/Harbor-9999999999999999.txt').write_text('old'); s = S['Store'](); got = [s.insert('q') for _ in range(4)]; assert len(set(got)) == 4 and 7 not in got and max(got) < 10 ** 12, got; s.db.close()
    k = know(); docs = []
    for odd in ODD:
        db = k.connect(); db.execute("insert or replace into settings values('last.docs',?)", (odd,)); db.commit(); k.highest(db, 'docs', odd if type(odd) is int else 0)
        for n in range(2): docs.append(k.add(db, text('a%d.txt' % len(docs), 'Garden number %d.' % len(docs)))[0]['id'])
        if type(odd) is int: db.execute('insert or ignore into docs(id,sha256,stored) values(?,?,?)', (odd, str(odd), 'x')); docs.append(k.add(db, text('b%d.txt' % len(docs), 'Garden number b%d.' % len(docs)))[0]['id'])
        db.commit(); db.close()
    assert len(set(docs)) == len(docs) and all(0 < i < 10 ** 12 for i in docs), docs
    C['connect']().close(); cases = []
    for odd in ODD:
        db = C['connect']()
        if type(odd) is int: db.execute('insert into cases(id,name) values(?,?)', (odd, 'x%d' % odd)); (P('cases') / str(odd)).mkdir(exist_ok=True)
        cases += [C['case_id'](db, 'Case %d' % (len(cases) + n)) for n in range(2)]; db.commit(); db.close()
    assert len(set(cases)) == len(cases) and all(0 < i < 10 ** 12 for i in cases), cases


@case('no place in the code lets SQLite choose a number that is remembered elsewhere')
def _():
    left = ['%s:%d' % (p.name, n) for p in here.glob('*.py') if p.name != 'release.py' for n, l in enumerate(p.read_text().splitlines(), 1) if (m := re.search(r'insert into (rooms|assistants|schedules|docs|cases)\((\w+)', l)) and m[2] != 'id']
    assert not left, left


bad = [r for r in results if not r[0]]
for ok, name, why in results: print(('PASS  ' if ok else 'FAIL  ') + name + (' | ' + why if why else ''))
print('numbers: %d passed, %d failed, %d total' % (len(results) - len(bad), len(bad), len(results)))
sys.exit(bool(bad))

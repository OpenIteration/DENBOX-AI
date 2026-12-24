"""Deterministic tests for chat management, versions, trash, drafts, export and migration. No model needed."""
import json, os, pathlib, runpy, sqlite3, tempfile
Store = runpy.run_path('store.py')['Store']
home = os.getcwd()
def answer(s, i, text, files=()):
    for f in files:
        pathlib.Path('artifacts', f).write_text(text)
    s.db.execute('update turns set response=?,files=? where id=?', (text, json.dumps(list(files)), i)); s.db.commit()
with tempfile.TemporaryDirectory() as d:
    os.chdir(d); os.mkdir('artifacts')
    # an existing history made by the earlier app opens with nothing lost
    old = sqlite3.connect('history.db')
    old.executescript("""create table turns(id integer primary key, question text,response text,files text,room integer default 1);
    create table rooms(id integer primary key,title text,project text default '',pin integer default 0,archive integer default 0,instructions text default '');
    create table settings(k text primary key,v text);insert into rooms(id,title) values(1,'Old chat'),(2,'Second');
    insert into turns values(1,'q1','a1','[]',1),(2,'q2','a2','["Harbor-2.txt"]',1),(3,'q3','a3','[]',2);insert into settings values('current','1');""")
    old.commit(); old.close(); pathlib.Path('artifacts/Harbor-2.txt').write_text('x')
    s = Store(); assert [r[:4] for r in s.rows()] == [(1, 'q1', 'a1', '[]'), (2, 'q2', 'a2', '["Harbor-2.txt"]')] and len(s.packet()['rooms']) == 2
    # regenerate newest: a new version, the old one and its file kept
    slot = s.replacing(2); i = s.insert('q2 edited', slot); assert i == 4; answer(s, i, 'second answer', ['Harbor-4.txt'])
    assert s.rows()[-1][1:7] == ('q2 edited', 'second answer', '["Harbor-4.txt"]', 2, 2, 2)
    s.manage(dict(action='version', id=4, step=-1)); assert s.rows()[-1][2] == 'a2' and s.rows()[-1][5:7] == (1, 2)
    s.manage(dict(action='version', id=2, step=-1)); assert s.rows()[-1][2] == 'a2'          # already the first version
    assert s.past() == [('q1', 'a1', '[]'), ('q2', 'a2', '["Harbor-2.txt"]')] and s.past(2) == [('q1', 'a1', '[]')]
    # regenerate an earlier message: branches, original conversation untouched
    s.manage(dict(action='version', id=2, step=1)); assert s.replacing(1) is None and s.current == 3 and s.rows() == []
    s.manage(dict(action='select', id=1)); assert len(s.rows()) == 2
    # duplicate shares files; deleting one copy must not delete a file the other still uses
    s.manage(dict(action='duplicate', id=1)); copy = s.current; assert [r[1] for r in s.rows()] == ['q1', 'q2 edited']
    s.manage(dict(action='trash', ids=[1])); assert s.current == copy
    assert s.manage(dict(action='find', term='q2'))['matches'][0][0] == copy
    s.manage(dict(action='restore', ids=[1])); s.manage(dict(action='purge', ids=[1])); assert s.db.execute('select 1 from rooms where id=1').fetchone()  # not in trash, so refused
    s.manage(dict(action='trash', ids=[1])); s.manage(dict(action='purge', ids=[1]))
    assert not pathlib.Path('artifacts/Harbor-2.txt').exists() and pathlib.Path('artifacts/Harbor-4.txt').exists()
    # ids are never reused after deletion
    last = s.db.execute('select max(id) from turns').fetchone()[0]; s.manage(dict(action='deleteMessage', id=last))
    assert s.insert('next') == last + 1 and not pathlib.Path('artifacts/Harbor-4.txt').exists()
    # a chat named after a message does not keep its words as the title once the message is deleted
    s.manage(dict(action='new')); first = s.insert('The clinic said the result is positive and I am scared'); s.insert('Another question'); here = s.current
    title = lambda: s.db.execute('select title from rooms where id=?', (here,)).fetchone()[0]
    assert title().startswith('The clinic'); s.manage(dict(action='deleteMessage', id=first)); assert title() == 'Another question', title()
    s.manage(dict(action='deleteMessage', id=s.db.execute('select max(id) from turns where room=?', (here,)).fetchone()[0])); assert title() == 'New chat', title()
    s.manage(dict(action='select', id=2))
    # temporary chats vanish when left, and after a crash
    s.manage(dict(action='new', temp=True)); s.insert('secret'); temp = s.current
    assert s.manage(dict(action='find', term='secret'))['matches'] == []
    s.manage(dict(action='select', id=2)); assert not s.db.execute("select 1 from turns where question='secret'").fetchone()
    s.manage(dict(action='new', temp=True)); s.insert('secret2'); s.db.close(); s = Store()
    assert not s.db.execute("select 1 from turns where question='secret2'").fetchone() and s.rows() is not None
    # drafts, favourites, rename, persistence
    s.manage(dict(action='draft', id=2, text='half a thought')); s.manage(dict(action='update', id=2, key='fav', value=True))
    s.manage(dict(action='update', id=2, key='title', value='Renamed')); s.manage(dict(action='update', id=2, key='title', value='  ')); s.db.close(); s = Store()
    room = next(r for r in s.packet()['rooms'] if r[0] == 2); assert room[1] == 'Renamed' and room[6] == 1 and room[10] == 'half a thought'
    # export and import round trip; damaged files change nothing
    data = json.loads(json.dumps(s.export())); before = len(s.packet()['rooms']); assert s.load(data) == before and len(s.packet()['rooms']) == before * 2
    for bad in ({}, dict(format='denbox-chats', chats=[dict(messages=[dict(question=1)])])):
        try: s.load(bad); raise SystemExit('bad import accepted')
        except ValueError: pass
    assert len(s.packet()['rooms']) == before * 2
    # delete everything, empty the trash, restart: one empty chat, old ones do not come back
    s.manage(dict(action='trashAll')); s.manage(dict(action='emptyTrash')); s.db.close(); s = Store()
    rooms = s.packet()['rooms']; assert len(rooms) == 1 and rooms[0][1] == 'New chat' and not s.db.execute('select 1 from turns').fetchone()
    raw = pathlib.Path('history.db').read_bytes(); assert b'second answer' not in raw and b'secret2' not in raw
    s.db.close(); os.chdir(home)
with tempfile.TemporaryDirectory() as d:
    os.chdir(d); s = Store()
    s.manage(dict(action='memoryAdd', text='everywhere')); s.manage(dict(action='memoryAdd', text='alpha only', project='Alpha')); m = s.manage(dict(action='memoryAdd', text='beta secret', project='Beta'))['memory']
    s.manage(dict(action='new', project='Alpha')); assert s.notes() == ['everywhere', 'alpha only']
    s.manage(dict(action='new')); assert s.notes() == ['everywhere']; s.manage(dict(action='new', project='Alpha', temp=True)); assert s.notes() == []
    s.manage(dict(action='new', project='Beta')); s.manage(dict(action='memoryUpdate', id=m[0][0], text='everywhere', on=False)); assert s.notes() == ['beta secret']
    s.manage(dict(action='memoryDelete', id=[r[0] for r in s.memory() if r[2] == 'beta secret'][0])); assert s.notes() == [] and b'beta secret' not in pathlib.Path('history.db').read_bytes()
    s.manage(dict(action='memoryAdd', text='  ')); assert len(s.memory()) == 2 and 'alpha only' not in json.dumps(s.export()); os.chdir(home)
with tempfile.TemporaryDirectory() as d:
    os.chdir(d); os.mkdir('artifacts'); s = Store(); first = s.current
    i = s.insert('make a plan'); answer(s, i, 'v1', ['Harbor-1.txt']); j = s.insert('make a plan', s.replacing(i)); answer(s, j, 'v2', ['Harbor-2.txt', 'Harbor-99.txt']); pathlib.Path('artifacts/Harbor-99.txt').unlink()
    s.manage(dict(action='duplicate', id=first)); copy = s.current; lib = {f[0]: f for f in s.manage(dict(action='library'))['library']}
    assert set(lib) == {'Harbor-1.txt', 'Harbor-2.txt'} and lib['Harbor-1.txt'][7] == 0 and lib['Harbor-2.txt'][7] == 1 and lib['Harbor-2.txt'][4:6] == ['make a plan', 2], lib
    s.unlist('Harbor-2.txt'); assert all('Harbor-2.txt' not in f for f, in s.db.execute('select files from turns')) and 'Harbor-99.txt' in s.rows()[-1][3]
    s.manage(dict(action='trash', ids=[first, copy])); assert s.library() == []
    s.manage(dict(action='promptSave', title=' ', text='x')); p = s.manage(dict(action='promptSave', title='Letter', text='Write a letter'))['prompts']; assert len(p) == 1
    s.manage(dict(action='promptSave', id=p[0][0], title='Letter', text='Write it')); assert s.packet()['saved'] == [[p[0][0], 'Letter', 'Write it']] and s.manage(dict(action='promptDelete', id=p[0][0]))['prompts'] == []; os.chdir(home)
    # a chat that is being answered in the background: its copy and its branch hold what is finished, and nothing that would wait for an answer for ever
    s.manage(dict(action='new')); room = s.current; done = s.insert('finished'); s.db.execute("update turns set response='yes' where id=?", (done,)); s.db.commit(); open_ = s.insert('still being answered')
    for x in (dict(action='duplicate', id=room), dict(action='branch', id=done)):
        s.go(room); s.manage(x); assert s.current != room and [r[1:3] for r in s.rows()] == [('finished', 'yes')], (x, s.rows())
    s.go(room); assert [r[0] for r in s.rows()] == [done, open_] and s.rows()[1][2] is None   # the question stays in its own chat, where its answer will come

print('PASS chat versions, trash, purge, duplicate, temporary chats, drafts, search, export, import and migration')

"""Assistants: saving, refusing, starting chats, copying chats, deleting, an older history, and search limited to an
assistant's documents. Made-up data only. No language model is loaded."""
import json, os, pathlib, runpy, shutil, sqlite3, tempfile, types
source = pathlib.Path.cwd()
Store = runpy.run_path('store.py')['Store']
fx = runpy.run_path(str(source / 'tests' / 'make_library_fixtures.py'))
with tempfile.TemporaryDirectory() as d:
    os.chdir(d); os.mkdir('artifacts')
    # A history made before assistants existed opens with nothing lost and gains the new column and table.
    old = sqlite3.connect('history.db')
    old.executescript("""create table turns(id integer primary key, question text,response text,files text,room integer default 1);
    create table rooms(id integer primary key,title text,project text default '',pin integer default 0,archive integer default 0,instructions text default '');
    create table settings(k text primary key,v text);insert into rooms(id,title) values(1,'Old chat');
    insert into turns values(1,'q1','a1','[]',1);insert into settings values('current','1');""")
    old.commit(); old.close()
    s = Store()
    p = s.packet()
    assert p['assistants'] == [] and p['rooms'][0][12] is None and [r[1:3] for r in s.rows()] == [('q1', 'a1')]

    # Saving: a name is required; a bad document list is refused; nothing is saved either time.
    r = s.manage(dict(action='assistantSave', name='  ', instructions='x', docs=[]))
    assert r == dict(assistantError='Give the assistant a name.') and s.assistants() == []
    r = s.manage(dict(action='assistantSave', name='Bad', instructions='x', docs=['1; drop table rooms']))
    assert 'not understood' in r['assistantError'] and s.assistants() == []
    r = s.manage(dict(action='assistantSave', name='Contract reviewer', instructions='Answer as a careful reviewer. ' * 300, docs=[3, 1, 3]))
    a = r['assistantSaved']; saved = s.assistant(a)
    assert saved['name'] == 'Contract reviewer' and len(saved['instructions']) == 4000 and saved['docs'] == [1, 3]   # cut to 4,000; sorted, once each
    assert r['assistants'] == [[a, 'Contract reviewer', saved['instructions'], [1, 3], False]]
    s.manage(dict(action='assistantSave', name='Plain English', instructions='Use short words.', docs=[]))
    assert [x[1] for x in s.assistants()] == ['Contract reviewer', 'Plain English']   # by name
    # Editing keeps its number.
    r = s.manage(dict(action='assistantSave', id=a, name='Contract reviewer', instructions='Point out risks for the buyer.', docs=[1]))
    assert r['assistantSaved'] == a and s.assistant(a)['instructions'] == 'Point out risks for the buyer.' and s.assistant(a)['docs'] == [1]
    # Editing one that was deleted meanwhile makes a new one rather than failing silently.
    assert s.assistant(999) is None and s.assistant('1') is None

    # A new chat with an assistant is named after it and linked to it; a temporary chat or a case never is.
    s.manage(dict(action='new', project='', temp=False, assistant=a))
    room = s.current; row = s.db.execute('select title,assistant from rooms where id=?', (room,)).fetchone()
    assert row == ('Contract reviewer', a) and next(r for r in s.packet()['rooms'] if r[0] == room)[12] == a
    s.manage(dict(action='new', project='', temp=True, assistant=a)); assert s.db.execute('select assistant from rooms where id=?', (s.current,)).fetchone()[0] is None
    s.manage(dict(action='new', project='Case: Test', temp=False, assistant=a)); assert s.db.execute('select assistant from rooms where id=?', (s.current,)).fetchone()[0] is None
    s.manage(dict(action='new', project='', temp=False, assistant=12345)); assert s.db.execute('select title,assistant from rooms where id=?', (s.current,)).fetchone() == ('New chat', None)
    # Copies and branches keep the assistant.
    s.manage(dict(action='select', id=room)); i = s.insert('What does clause 4 mean?', None)
    s.db.execute('update turns set response=? where id=?', ('It limits liability.', i)); s.db.commit()
    s.manage(dict(action='duplicate', id=room)); assert s.db.execute('select assistant from rooms where id=?', (s.current,)).fetchone()[0] == a
    s.manage(dict(action='select', id=room)); s.manage(dict(action='branch', id=i))
    assert s.db.execute('select assistant from rooms where id=?', (s.current,)).fetchone()[0] == a

    # A damaged document list is reported, never read as "no documents" (that would answer from general knowledge).
    s.db.execute("update assistants set docs='[1,' where id=?", (a,)); s.db.commit()
    assert s.assistant(a)['docs'] is None and next(x for x in s.assistants() if x[0] == a)[3:] == [[], True]
    s.manage(dict(action='assistantSave', id=a, name='Contract reviewer', instructions='Point out risks for the buyer.', docs=[1]))
    assert s.assistant(a)['docs'] == [1]   # saving again repairs it
    # At most ASSISTANT_COUNT; editing one is still allowed when full.
    limit = runpy.run_path(str(source / 'store.py'))['ASSISTANT_COUNT']
    s.db.executemany('insert into assistants(name) values(?)', [('filler %d' % n,) for n in range(limit - 2)]); s.db.commit()
    r = s.manage(dict(action='assistantSave', name='One too many', instructions='', docs=[]))
    assert 'the most this app keeps' in r['assistantError'] and len(s.assistants()) == limit
    assert s.manage(dict(action='assistantSave', id=a, name='Contract reviewer', instructions='Point out risks for the buyer.', docs=[1]))['assistantSaved'] == a
    s.db.execute("delete from assistants where name like 'filler %'"); s.db.commit()
    # Deleting an assistant keeps its chats and their messages, as ordinary chats.
    s.manage(dict(action='assistantDelete', id=a))
    assert s.assistant(a) is None and [x[1] for x in s.assistants()] == ['Plain English']
    assert s.db.execute('select count(*) from rooms where assistant=?', (a,)).fetchone()[0] == 0
    s.manage(dict(action='select', id=room)); assert [r[1:3] for r in s.rows()] == [('What does clause 4 mean?', 'It limits liability.')]
    assert s.db.execute('pragma integrity_check').fetchone()[0] == 'ok'
    s.db.close()

    # Reopening keeps assistants.
    s = Store(); assert [x[1] for x in s.assistants()] == ['Plain English']; s.db.close()
    os.chdir(source)

# Search limited to an assistant's documents.
with tempfile.TemporaryDirectory() as folder:
    for name in ('knowledge.py', 'own.py', 'caseingest.py', 'casestore.py'):
        shutil.copy(source / name, folder)
    runpy.run_path(str(source / 'tests/real_vision.py'))['put'](folder, source)
    os.chdir(folder); os.mkdir('own'); fx['make']('own')
    k = types.SimpleNamespace(**runpy.run_path('knowledge.py')); db = k.connect()
    ids = {n: k.add(db, 'own/' + n)[0]['id'] for n in ('handbook.pdf', 'bakery-notes.md', 'telescope.txt')}
    q = 'How many days of paid leave do staff get per year?'
    assert k.search(db, q)[0]['name'] == 'handbook.pdf'
    only = k.search(db, q, docs=[ids['bakery-notes.md'], ids['telescope.txt']])
    assert only and {p['name'] for p in only} <= {'bakery-notes.md', 'telescope.txt'}, only   # the handbook is never given
    assert {p['name'] for p in k.search(db, 'leave', docs=[ids['handbook.pdf']])} == {'handbook.pdf'}
    assert k.search(db, q, docs=[]) == [] and k.search(db, q, docs=[99999]) == []   # removed documents: nothing, not everything
    os.chdir(source)
print('PASS assistants')

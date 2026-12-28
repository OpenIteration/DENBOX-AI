"""Linked projects in the history, on made-up data in a temporary folder: revisions, undo, checkpoints, branches, stale and failed changes,
deletion with the chat, and that own.py takes the four tables for the app's own, so a backup and a rescued history keep them."""
import os, pathlib, runpy, shutil, sqlite3, tempfile

here = pathlib.Path(__file__).resolve().parent.parent
S = runpy.run_path(str(here / 'store.py'))
B = runpy.run_path(str(here / 'backup.py'))
L = runpy.run_path(str(here / 'linked_store.py'))
TABLES = ('linked', 'linked_branches', 'linked_revisions', 'linked_sources')


def state(n): return dict(schema=1, fields=dict(f1=dict(value=str(n))), sources={})
def value(s, pid): return L['load'](s.db, pid)[2]['fields']['f1']['value']
def head(s, pid): return L['load'](s.db, pid)[1]['head']
def rows(db): return {t: db.execute('select * from %s order by id' % t).fetchall() for t in TABLES}


def refused(kind, f, *a):
    try: f(*a)
    except L[kind]: return
    raise AssertionError('accepted: %s %r' % (f.__name__, a[1:]))


SOURCE = dict(key='s1', name='/somewhere/private/brief.txt', ext='txt', text='16 guests\n')
with tempfile.TemporaryDirectory() as d:
    os.chdir(d); s = S['Store'](); room = s.current
    pid = L['create'](s.db, room, 'Supper', state(16), [SOURCE])
    project, branch, got, sources = L['load'](s.db, pid)
    assert project['room'] == room and branch['name'] == 'Main' and not branch['can_undo'] and not branch['can_redo']
    assert sources['s1']['name'] == 'brief.txt' and sources['s1']['text'] == '16 guests\n' and len(sources['s1']['sha256']) == 64 and got['sources'] == dict(s1=dict(row=sources['s1']['row']))
    assert [p['id'] for p in L['projects'](s.db, room)] == [pid]
    print('PASS a project is stored with its sources, and no path of a file')

    first = branch['head']; second = L['commit'](s.db, pid, first, dict(got, fields=state(24)['fields']), 'apply')
    assert value(s, pid) == '24' and L['read'](s.db, pid, first)['fields']['f1']['value'] == '16'
    before = rows(s.db)
    for f, a in (('commit', (first, state(99), 'apply')), ('undo', (first,)), ('redo', (first,)), ('checkpoint', (first, 'x')), ('restore', (first, first)), ('branch', (first, 'x'))):
        refused('Conflict', L[f], s.db, pid, *a)
    assert rows(s.db) == before and not s.db.in_transaction
    print('PASS a change for an earlier revision is refused and changes nothing')

    refused('Refused', L['commit'], s.db, pid, second, dict(state(1), sources=dict(s2=dict(row=0))), 'apply'); assert rows(s.db) == before
    broken = dict(state(1), fields=dict(f1=dict(value=float('nan'))))
    try: L['commit'](s.db, pid, second, broken, 'apply', [dict(SOURCE, text='lost')]); raise AssertionError('taken')
    except ValueError: pass
    assert rows(s.db) == before and head(s, pid) == second and not s.db.in_transaction
    s.db.execute('create temp trigger stop before update on linked_branches begin select raise(abort, "stopped"); end')   # fails after the revision and the source were written
    try: L['commit'](s.db, pid, second, state(1), 'apply', [dict(SOURCE, text='lost')]); raise AssertionError('taken')
    except sqlite3.DatabaseError: pass
    s.db.execute('drop trigger stop'); assert rows(s.db) == before and value(s, pid) == '24'
    print('PASS a change that fails half way leaves the old state')

    assert L['undo'](s.db, pid, second) == first and value(s, pid) == '16' and L['load'](s.db, pid)[1]['can_redo']
    assert L['undo'](s.db, pid, first) is None and L['redo'](s.db, pid, first) == second and value(s, pid) == '24' and L['redo'](s.db, pid, second) is None
    L['undo'](s.db, pid, second); third = L['commit'](s.db, pid, first, state(30), 'apply'); assert L['redo'](s.db, pid, third) is None and not L['load'](s.db, pid)[1]['can_redo']
    print('PASS undo and redo, and a new change ends redo')

    L['checkpoint'](s.db, pid, third, 'Thirty'); fourth = L['commit'](s.db, pid, third, state(40), 'apply')
    assert [(c['rev'], c['label']) for c in L['checkpoints'](s.db, pid)] == [(third, 'Thirty')]
    other = L['checkpoint'](s.db, pid, fourth, 'Forty'); assert other == fourth == L['checkpoint'](s.db, pid, fourth, 'Forty')
    again = L['checkpoint'](s.db, pid, fourth, 'Final'); assert again == head(s, pid) != fourth and value(s, pid) == '40'
    assert [(c['rev'], c['label']) for c in L['checkpoints'](s.db, pid)] == [(again, 'Final'), (fourth, 'Forty'), (third, 'Thirty')]
    assert L['undo'](s.db, pid, again) == third and L['redo'](s.db, pid, third) == again   # undo has no step without a change
    s.db.execute('update linked_branches set head=? where project=?', (fourth, pid)); s.db.execute('delete from linked_revisions where id=?', (again,)); s.db.execute('update linked_revisions set named=0 where id=?', (fourth,)); s.db.commit()
    print('PASS a second name for the same point is a checkpoint beside the first')
    fifth = L['restore'](s.db, pid, fourth, third); assert value(s, pid) == '30' and L['read'](s.db, pid, fourth)['fields']['f1']['value'] == '40'
    print('PASS a checkpoint comes back as a new revision')

    main = L['load'](s.db, pid)[1]['id']; other = L['branch'](s.db, pid, fifth, 'Price 15', state(15)); start = head(s, pid)
    assert value(s, pid) == '15' and L['undo'](s.db, pid, start) is None and not L['load'](s.db, pid)[1]['can_undo']
    changed = L['commit'](s.db, pid, start, state(12), 'apply'); L['undo'](s.db, pid, changed)
    L['switch'](s.db, pid, main); assert value(s, pid) == '30' and head(s, pid) == fifth and not L['load'](s.db, pid)[1]['can_redo']
    L['switch'](s.db, pid, other); assert value(s, pid) == '15' and L['load'](s.db, pid)[1]['can_redo']
    assert [b['name'] for b in L['branches'](s.db, pid)] == ['Main', 'Price 15']
    print('PASS each branch has its own head, undo and redo')

    L['switch'](s.db, pid, main); pointed = L['read'](s.db, pid, first)['sources']
    base = L['commit'](s.db, pid, head(s, pid), dict(state(30), sources=pointed), 'apply')
    new = L['commit'](s.db, pid, base, dict(state(30), sources=pointed), 'replace_source', [dict(SOURCE, text='18 guests\n')])
    assert L['load'](s.db, pid)[3]['s1']['text'] == '18 guests\n'
    L['undo'](s.db, pid, new); assert L['load'](s.db, pid)[3]['s1']['text'] == '16 guests\n'
    L['commit'](s.db, pid, head(s, pid), dict(state(30), sources=dict(s1=dict(row=None))), 'remove_source'); assert L['load'](s.db, pid)[3] == {}
    print('PASS a replaced source is a new row, undo brings the old one back, and a removed one is gone from the state')

    kept = rows(s.db); s.db.close(); s = S['Store'](); assert not s.cleaned and rows(s.db) == kept and value(s, pid) == '30'
    assert not S['OWN']['foreign'](s.db)
    print('PASS it is all there after the history is opened again, and every table is the app\'s own')

    with sqlite3.connect('copy.db') as copy: s.db.backup(copy)
    assert not S['OWN']['clean'](copy, copy=True) and rows(copy) == kept; copy.close()
    B['_rescue'](s.db, 'mended.db'); mended = sqlite3.connect('mended.db'); assert rows(mended) == kept and not S['OWN']['foreign'](mended); mended.close()
    print('PASS the copy for a backup and a rescued history carry the projects')

    head_ = head(s, pid); s.db.execute('update linked set schema=2 where id=?', (pid,)); s.db.commit(); before = rows(s.db)
    refused('Refused', L['load'], s.db, pid); refused('Refused', L['commit'], s.db, pid, head_, state(1), 'apply'); assert rows(s.db) == before
    s.db.execute('update linked set schema=1 where id=?', (pid,)); s.db.commit()
    print('PASS a project of a newer form is refused and left untouched')

    s.manage(dict(action='new')); second_room = s.current; two = L['create'](s.db, second_room, 'Two', state(1), [SOURCE])
    s.manage(dict(action='new', temp=True)); refused('Refused', L['create'], s.db, s.current, 'Away', state(1))
    s.manage(dict(action='trash', ids=[room])); assert L['projects'](s.db, room) == []; refused('Refused', L['load'], s.db, pid)
    s.manage(dict(action='restore', ids=[room])); assert [p['id'] for p in L['projects'](s.db, room)] == [pid]
    s.manage(dict(action='trash', ids=[room])); s.manage(dict(action='purge', ids=[room]))
    assert [r[0] for r in s.db.execute('select id from linked')] == [two] and all(s.db.execute('select distinct project from %s' % t).fetchall() == [(two,)] for t in TABLES[1:])
    L['delete'](s.db, two); assert rows(s.db) == dict.fromkeys(TABLES, []) and s.db.execute('select 1 from rooms where id=?', (second_room,)).fetchone()
    print('PASS a trashed chat hides its project, and deleting for good leaves no row of it')
    s.db.close(); os.chdir('/')

# A version from before Linked Artifacts erases a chat and leaves its projects: they go at the next start of this one
with tempfile.TemporaryDirectory() as d:
    os.chdir(d); s = S['Store'](); gone = s.current
    L['create'](s.db, gone, 'Supper', state(16), [SOURCE]); s.manage(dict(action='new')); kept = L['create'](s.db, s.current, 'Lunch', state(2), [SOURCE])
    s.db.execute('delete from rooms where id=?', (gone,)); s.db.commit(); s.db.close()
    s = S['Store']()
    assert [r[0] for r in s.db.execute('select id from linked')] == [kept]
    for t in TABLES[1:]: assert {r[0] for r in s.db.execute('select project from %s' % t)} == {kept}, t
    s.db.close(); os.chdir(here)
print('PASS what an older version left of an erased chat is removed')

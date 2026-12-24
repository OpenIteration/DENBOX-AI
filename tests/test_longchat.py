"""One chat with very many messages: no click takes time with the square of its length, and a message far back comes with one request.
Counted are the steps of SQLite's machine, so that a busy Mac changes nothing. The histories are made up, the store is the real one. python3 -I tests/test_longchat.py"""
import json, os, pathlib, runpy, sqlite3, sys, tempfile
here = pathlib.Path(__file__).resolve().parent.parent; S = runpy.run_path(str(here / 'store.py')); results = []


def case(name):
    def go(f):
        with tempfile.TemporaryDirectory() as t:
            os.chdir(t); os.mkdir('artifacts')
            try: f(); results.append((True, name, ''))
            except Exception as e: results.append((False, name, '%s in line %d: %s' % (type(e).__name__, [x.lineno for x in __import__('traceback').extract_tb(e.__traceback__) if x.filename == __file__][-1], str(e)[:300])))
            finally: os.chdir('/')
    return go


def long(n, index=True):
    """A chat of n messages, every tenth with an older version; the numbers of another chat stand between them. index=False: as a version before 0.17.0 leaves it."""
    s = S['Store'](); db = s.db; db.execute("insert into rooms(id,title) values(2,'Another chat')")
    db.executemany("insert into turns(id,question,response,files,room,slot,active) values(?,?,?,'[]',?,?,?)",
                   [r for i in range(1, n + 1) for r in ((4 * i, 'Question %d' % i, 'Answer about the garden. ' * 30, 1, 4 * i, 1), (4 * i + 1, 'Else', 'Else', 2, 4 * i + 1, 1)) + (((4 * i + 2, 'Question %d' % i, 'An older answer.', 1, 4 * i, 0),) if i % 10 == 0 else ())])
    if not index: db.execute('drop index if exists by_slot')
    db.commit(); db.close(); return S['Store']()


def steps(s, x):
    n = [0]
    def step(): n[0] += 1
    s.db.set_progress_handler(step, 20)
    try: x(s)
    finally: s.db.set_progress_handler(None, 0)
    return n[0]


ACTIONS = dict(shown=lambda s: s.packet(), sent=lambda s: (s.insert('And now?'), s.packet()), earlier=lambda s: (s.manage(dict(action='more')), s.packet()), opened=lambda s: (s.manage(dict(action='select', id=2)), s.manage(dict(action='select', id=1)), s.packet()),
               renamed=lambda s: (s.manage(dict(action='rename', id=1, title='Garden')), s.packet()), pinned=lambda s: (s.manage(dict(action='pin', id=1)), s.packet()), version=lambda s: (s.manage(dict(action='version', id=40, step=1)), s.packet()),
               compared=lambda s: s.manage(dict(action='versions', id=40)), given=lambda s: s.past(), found=lambda s: s.manage(dict(action='find', term='garden')), branch=lambda s: s.manage(dict(action='branch', id=400)), copied=lambda s: s.manage(dict(action='duplicate', id=1)),
               deleted=lambda s: (s.manage(dict(action='deleteTurn', id=80)), s.packet()), trashed=lambda s: (s.manage(dict(action='trash', ids=[1])), s.packet()))


@case('in a chat four times as long every action takes at most about four times the work')
def _():
    work = {}
    for n in (250, 1000):
        s = long(n)
        for name, act in ACTIONS.items(): work.setdefault(name, []).append(steps(s, act))
        s.db.close(); [p.unlink() for p in pathlib.Path('.').glob('history.db*')]
    slow = {name: (a, b) for name, (a, b) in work.items() if b > 6 * a + 50}   # with the square it would be 16 times
    assert not slow, slow


@case('5,000 messages: a page of the chat takes little work, also in a history of an earlier version')
def _():
    s = long(5000, index=False); work = steps(s, lambda s: s.packet()); assert work < 20000, work   # 90,000 messages are read in this; with the square it was 12 million
    assert s.db.execute("select sql from sqlite_master where name='by_slot'").fetchone() and not S['OWN']['foreign'](s.db) and s.db.execute('pragma integrity_check').fetchone() == ('ok',)
    rows = s.packet()['rows']; assert len(rows) == 36 and rows[-1][1] == 'Question 5000' and rows[-1][5:7] == (1, 2) and rows[-2][5:7] == (1, 1), rows[-1]


@case('where the index cannot be made, the app opens all the same')
def _():
    long(20, index=False).db.close(); con = sqlite3.connect('history.db'); con.execute('drop index by_slot'); con.commit(); con.close(); made = S['Store'].__init__.__globals__['sqlite3']; real = made.connect
    class Full(sqlite3.Connection):
        def execute(self, sql, *a):
            if 'by_slot' in sql: raise sqlite3.OperationalError('database or disk is full')
            return super().execute(sql, *a)
    made.connect = lambda *a, **k: real(*a, **dict(k, factory=Full))
    try: s = S['Store']()
    finally: made.connect = real
    assert len(s.packet()['rows']) == 20


@case('a message far back is there after one request, with everything behind it')
def _():
    s = long(1000); s.manage(dict(action='more', turn=4 * 7)); page = s.packet(); ids = [r[0] for r in page['rows']]; assert 4 * 7 in ids and len(ids) == 994 and page['more'], len(ids)
    s.manage(dict(action='more', turn=4)); page = s.packet(); assert len(page['rows']) == 1000 and not page['more']
    s.manage(dict(action='select', id=2)); s.manage(dict(action='select', id=1)); assert len(s.packet()['rows']) == 36   # opened again, it starts at the end
    s.manage(dict(action='more', turn=4 * 990)); assert len(s.packet()['rows']) == 72   # near the end: as always
    s.manage(dict(action='version', id=40, step=1)); s.manage(dict(action='more', turn=42)); assert 40 // 4 in [r[4] // 4 for r in s.packet()['rows']]   # an older version: its place in the chat


@case('a message of another chat, one that is gone, and anything odd only bring the next 36')
def _():
    s = long(300)
    for odd in (4 * 3 + 1, 999999, -4, 0, 2 ** 62, 2 ** 70, True, None, '12', 12.0, [12], {}):
        was = s.limit; s.manage(dict(action='more', turn=odd)); assert s.limit == was + 36, (odd, s.limit)
    s.manage(dict(action='more')); assert s.limit == was + 72


os.chdir('/')
for ok, name, why in results: print(('PASS  ' if ok else 'FAIL  ') + name + (' | ' + why if why else ''))
print('long chats: %d passed, %d failed, %d total' % (sum(r[0] for r in results), sum(not r[0] for r in results), len(results))); sys.exit(any(not r[0] for r in results))

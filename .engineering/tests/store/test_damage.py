"""Opening the chat store when its file or its records are damaged. Made-up data in a temporary folder; no window, no model.
The store sets a file aside only when it is not a readable database. A busy database is left exactly where it is."""
import hashlib, json, os, pathlib, runpy, sqlite3, sys, tempfile, types
ROOT = pathlib.Path(__file__).resolve().parents[3]
os.chdir(tempfile.mkdtemp(prefix='DENBOXStore.'))
S = runpy.run_path(str(ROOT / 'store.py'))
results = []
def case(name, fn):
    # A fresh folder per case. Deleting the files of a database an earlier case still has open lets Python's garbage
    # collector close that connection in the middle of the next case, which then fails with "disk I/O error" at random
    # (seen 15 Dec 2026; gc.collect() or gc.disable() before each case both passed). SQLite documents deleting an open
    # database file as unsafe; the app never does it.
    os.chdir(tempfile.mkdtemp(prefix='DENBOXStore.'))
    try: results.append((name, True, fn() or ''))
    except Exception as e: results.append((name, False, '%s: %s' % (type(e).__name__, e)))
def seeded():
    s = S['Store'](); s.db.execute("insert into turns(question,response,files,room,slot,active,attached) values('Q','A','[]',1,1,1,'[]')"); s.db.commit(); return s
def sha(): return hashlib.sha256(pathlib.Path('history.db').read_bytes()).hexdigest()

def sound():
    seeded().db.close(); s, aside = S['opened']()
    assert aside is None and len(s.rows()) == 1 and not list(pathlib.Path('.').glob('history.damaged-*'))
case('a sound history opens and nothing is set aside', sound)

def garbage():
    pathlib.Path('history.db').write_bytes(bytes(range(256)) * 64); before = sha()
    s, aside = S['opened']()
    assert aside and hashlib.sha256(pathlib.Path(aside).read_bytes()).hexdigest() == before, aside
    assert s.rows() == [] and s.db.execute('pragma quick_check').fetchone()[0] == 'ok'
    return aside
case('a file that is not a database is kept under a new name and a new history starts', garbage)

def journal():
    pathlib.Path('history.db').write_bytes(b'x' * 5000); pathlib.Path('history.db-wal').write_bytes(b'w'); pathlib.Path('history.db-shm').write_bytes(b's')
    s, aside = S['opened']()
    assert pathlib.Path(aside + '-wal').read_bytes() == b'w' and pathlib.Path(aside + '-shm').is_file()   # SQLite itself rewrites the -shm index
    assert not pathlib.Path('history.db-wal').exists()
case('its journal files move with it', journal)

def twice():
    names = []
    for n in range(3):
        pathlib.Path('history.db').write_bytes(b'%d' % n * 5000); s, aside = S['opened'](); s.db.close(); names.append(aside); os.unlink('history.db')
    assert len(set(names)) == 3 and [pathlib.Path(a).read_bytes()[:1] for a in names] == [b'0', b'1', b'2'], names
case('a second damaged file in the same second does not overwrite the first kept file', twice)

def busy():
    seeded().db.close(); before = sha()
    other = sqlite3.connect('history.db'); other.execute('begin exclusive')
    real = sqlite3.connect
    S['Store'].__init__.__globals__['sqlite3'].connect = lambda *a, **k: real(*a, **dict(k, timeout=0.2))
    try:
        try: S['opened'](); raise AssertionError('opened a busy database')
        except sqlite3.OperationalError as e: assert 'locked' in str(e), e
    finally:
        S['Store'].__init__.__globals__['sqlite3'].connect = real; other.rollback(); other.close()
    assert sha() == before and not list(pathlib.Path('.').glob('history.damaged-*')), 'a busy database was moved'
case('a busy database is reported, not set aside', busy)

def settings():
    s = seeded()
    for k, v in (('current', 'abc'), ('lastturn', 'xyz'), ('theme', None)): s.db.execute('insert or replace into settings values(?,?)', (k, v))
    s.db.commit(); s.db.close()
    s, aside = S['opened']()
    assert aside is None and s.current == 1 and s.prefs['current'] == '1' and len(s.rows()) == 1
    assert s.next_turn() > 1
case('unreadable numbers in settings fall back to safe values and are repaired', settings)

def cards():
    s = seeded()
    good = dict(id='g', name='a.txt', file='g.txt')
    for i, c in enumerate(('{bad', '[1]', '{"id":1}', json.dumps(good))): s.db.execute('insert into staged values(?,?,?,?)', (str(i), 1, c, i))
    s.db.commit()
    assert s.staged() == [good], s.staged()
    assert 'staged' in s.packet()
case('unreadable waiting-file records are left out, the good one stays', cards)

def rows():
    s = seeded()
    s.db.execute("insert into turns(question,response,files,room,slot,active,attached,stats) values('Q2','A2','{bad',1,2,1,'nonsense','[1]')"); s.db.commit()
    r = s.rows()
    assert len(r) == 2 and r[1][3] == '[]' and r[1][9] == '[]' and r[1][8] == '', r[1]
    assert [p[0] for p in s.past()] == ['Q', 'Q2']
    assert s.library() == []
    assert s.db.execute("select files,attached from turns where question='Q2'").fetchone() == ('{bad', 'nonsense'), 'the stored record was rewritten'
    out = s.export()
    assert 'Q2' in json.dumps(out)
case('a message with unreadable file records is still shown, answered from, listed and exported; the record is not rewritten', rows)

def echo():
    s = S['Store']()
    att = json.dumps([dict(file='Harbor-1.pdf', name='invoice.pdf')])
    s.db.execute("insert into turns(question,response,files,room,slot,active,attached) values('Q','A',?,1,1,1,?)", (json.dumps(['Harbor-1.pdf', 'Harbor-2.png']), att)); s.db.commit()
    q, r, f = s.past()[0]
    assert '[Attached: invoice.pdf]' in q and json.loads(f) == ['Harbor-1.pdf', 'Harbor-2.png'], (q, f)   # the engine needs both names
    P = S['plain']
    assert P('The code is 7391.\nFiles: ["Harbor-2.docx", "Harbor-3.pdf"]\nFiles: ["Harbor-9.txt"]') == 'The code is 7391.'
    assert P('Files: ["a"] is how lists look.\nMore text') == 'Files: ["a"] is how lists look.\nMore text'
    assert P('\nFiles: ["x"]') == '\nFiles: ["x"]' and P('') == ''
case('a Files line copied by the model is removed from the end of an answer; the history still names attached files', echo)

def numbers(what):
    """Files of earlier chats, and a history that does not know them: damaged, gone, empty, or an older one that was put back by hand, as Diagnostics advises."""
    P = pathlib.Path; P('artifacts').mkdir(); P('drafts').mkdir(); render = runpy.run_path(str(ROOT / 'render.py'))['render']
    def answer(s, text):
        i = s.insert('Write it.'); files = render(i, ['md'], dict(title=text, paragraphs=['x'])); s.db.execute('update turns set response=?,files=? where id=?', (text, json.dumps(files), i)); s.db.commit(); return files[0]
    def attach(s, n):
        P('drafts/new.txt').write_text('new letter'); card = dict(id='c%d' % n, name='new.txt', file='new.txt', ext='.txt', kind='text', label='x', size=10, sha256='0' * 64); s.stage(s.current, card)
        return s.submit('Read it.', None, [card], [], P('drafts'))[1][0]['file']
    s = S['Store'](); old = {}
    for n in range(1, 7):
        old[answer(s, 'OLD %d' % n)] = 0; old[attach(s, n)] = 0
        if n == 3: P('older.db').write_bytes(P('history.db').read_bytes())
    s.db.close(); old = {f: P('artifacts', f).read_bytes() for f in old}; assert len(old) == 12, old
    if what == 'damaged': P('history.db').write_bytes(b'\0' * 4096)
    elif what == 'gone': P('history.db').unlink()
    elif what == 'empty': P('history.db').write_bytes(b'')
    else: os.replace('older.db', 'history.db')
    s, _ = S['opened'](); new = [answer(s, 'NEW'), attach(s, 1), answer(s, 'NEW')]
    assert not [f for f in old if P('artifacts', f).read_bytes() != old[f]] and not set(new) & set(old), new
    s.db.close(); s, _ = S['opened'](); assert answer(s, 'NEW') not in [*old, *new]; s.db.close()
for what in ('damaged', 'gone', 'empty', 'older'): case('no new file takes the number of an earlier one: history ' + what, lambda what=what: numbers(what))

def strange():
    P = pathlib.Path; P('artifacts').mkdir(); [P('artifacts', n).write_text('x') for n in ('Harbor-999999999999999999.txt', 'Harbor-x.txt', 'other-77.txt', 'Harbor-41')]
    s = S['Store'](); assert s.next_turn() == 1, s.prefs   # none of them is a name that the app gives to a file and can count on from
    s.db.close(); P('artifacts/Harbor-41.txt').write_text('x'); s = S['Store'](); assert s.next_turn() == 42, s.prefs
case('a file with a name of its own does not change the numbers', strange)

def tasks():
    P = pathlib.Path; A = runpy.run_path(str(ROOT / 'agent.py')); dev = types.SimpleNamespace(root=None)
    P('checkpoints/6').mkdir(parents=True); P('checkpoints/6/000').write_text('the file as it was before task 6'); P('agent-journal').mkdir(); P('agent-journal/7.jsonl').write_text('{"what":"intent"}\n')
    s, _ = S['opened'](); a = A['Agent'](s.db, dev, lambda *a: None, Exception); s.db.execute("insert into agent_runs(task) values('new')"); s.db.commit()
    assert s.db.execute('select id from agent_runs').fetchall() == [(8,)], s.db.execute('select id from agent_runs').fetchall()
    s.db.close(); s, _ = S['opened'](); s.db.execute("insert into agent_runs(task) values('next')"); assert s.db.execute('select max(id) from agent_runs').fetchone() == (9,)
case('a new task does not take the number of an earlier one, whose undo copies and record are still there', tasks)

bad = 0
for name, ok, detail in results:
    print(('PASS  ' if ok else 'FAIL  ') + name + ('' if ok else ' | ' + detail)); bad += not ok
print('store damage: %d passed, %d failed, %d total' % (len(results) - bad, bad, len(results)))
sys.exit(1 if bad else 0)

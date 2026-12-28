"""What an answer from Knowledge cites can be found again: the exact place, the words it was written from, which of two files of one name, and whether
the document is still the same. And every number is compared with the passage cited beside it. Made-up files; no model is loaded. The page runs in WebKit
without a window (pagerig.py)."""
import base64, json, os, pathlib, runpy, shutil, subprocess, sys, tempfile, time, types
sys.dont_write_bytecode = True; HERE = pathlib.Path(__file__).resolve().parents[1]; P = pathlib.Path; os.chdir(HERE); wrong = []


def check(name, test):
    try: ok = test()
    except Exception as e: ok = '%s: %s' % (type(e).__name__, e)
    print(('ok   ' if ok is True else 'FAIL ') + name, '' if ok is True else '| ' + str(ok)[:700]); ok is True or wrong.append(name)


T = tempfile.TemporaryDirectory(); t = P(T.name).resolve()
for f in HERE.glob('*.py'): shutil.copy(f, t)
os.chdir(t); k = types.SimpleNamespace(**runpy.run_path('knowledge.py')); R = types.SimpleNamespace(**runpy.run_path('caseingest.py')); db = k.connect()
def add(path, text):
    p = P('own') / path; p.parent.mkdir(parents=True, exist_ok=True); p.write_bytes(text.encode()) if isinstance(text, str) else shutil.copy(text, p); return k.add(db, p)[0]
gone = lambda p: os.unlink(p)
kept = lambda row: P('knowledge/originals') / row['stored']

# ---- the place in a file without pages
long = '\n\n'.join('Clause %d. The %s keeps folder %d about the harbour crane, and nobody may take it away from there.' % (i, 'lantern keeper' if i == 777 else 'archive', i) for i in range(1, 901)); add('long.txt', long)
add('rates.csv', 'berth,holder\r\n' + '\r\n'.join('B%d,%s' % (i, 'Ottoline Quist' if i == 90 else 'nobody') for i in range(1, 121)))
add('notes.md', '# Kiln\n\n\nThe kiln is fired on Tuesdays.\n\n' + 'Glaze is mixed by hand, slowly and with rain water. ' * 12 + '\n\nThe marmalade shelf is the lowest one.\n')
def cited(q, name, words):
    found = k.search(db, q); n = next(i for i, p in enumerate(found, 1) if p['name'].startswith(name) and words in p['text']); return next(l for l in k.finished('So it is [%d].' % n, found).split('\n') if l.startswith('- ')).split('] ')[1], found[n - 1]
def starts(q, name, words, unit, text):
    """The line or paragraph that is named is where the passage begins."""
    row, p = cited(q, name, words); at = int(row.rpartition(' ')[2]); begins = ''.join(p['text'].split('\n')[0].split())[:12]
    return row.startswith('%s, %s ' % (name, unit)) and ''.join(text.splitlines()[at - 1].split()).startswith(begins) or (row, p['text'][:60])
check('a text file: the line where the passage begins', lambda: starts('lantern keeper folder', 'long.txt', 'lantern keeper', 'line', long))
check('a CSV file: the line of the row', lambda: starts('Ottoline Quist', 'rates.csv', 'Quist', 'line', P('own/rates.csv').read_text()))
check('a Markdown file: the line, also after empty ones', lambda: starts('marmalade shelf', 'notes.md', 'marmalade', 'line', P('own/notes.md').read_text()))
def word():
    import docx
    d = docx.Document(); [d.add_paragraph(s) for s in ['Clause %d says something about the weather vane and the old gate of the yard.' % i for i in range(1, 41)] + ['The ferret sleeps in the boiler room.']]; d.save('ferret.docx'); add('ferret.docx', P('ferret.docx'))
    row, p = cited('Where does the ferret sleep?', 'ferret.docx', 'ferret'); first = p['text'].split('\n')[0]; at = R.word('ferret.docx').index(first) + 1
    return row == 'ferret.docx, paragraph %d' % at or (row, at)
check('a Word file: the paragraph', word)
check('the model is given the place too, and may name it', lambda: (f := [p for p in k.search(db, 'Ottoline Quist') if 'Quist' in p['text']]) and ', line %d' % f[0]['line'] in k.block(f) and 'Not found' not in k.finished('Quist stands in the passage from line %d [1].' % f[0]['line'], f))

# ---- what is kept with an answer
def kept_with():
    f = k.search(db, 'lantern keeper folder'); n = next(i for i, p in enumerate(f, 1) if 'lantern' in p['text']); s = k.sources('The keeper has it [%d].' % n, f); row = db.execute("select * from docs where name='long.txt'").fetchone(); x = s['sources'][0]
    return len(s['sources']) == 1 and (x['n'], x['doc'], x['sha256'], x['page'], x['passage'], x['text']) == (n, row['id'], row['sha256'], 1, f[n - 1]['n'], f[n - 1]['text']) and x['line'] > 1 and s['cited'] == [len(f), 1, 0] or s
check('document, checksum, page, passage, line and words are kept for each cited number', kept_with)
P('q4run').write_text('#!%s\nimport json,sys\nsys.stdin.readline();print(json.dumps(dict(answer="The keeper has folder 777 [1, 2].",stats=dict(tokens=3))))\n' % sys.executable); os.chmod('q4run', 0o755)
P('active-model.json').write_text(json.dumps(dict(runtime='bundled', key='k', path=str(t), kind='text', size=1))); P('config.json').write_text('{}'); P('denbox-runtime/bin').mkdir(parents=True); P('denbox-runtime/bin/python3').touch(); P('resources.py').write_text('def admit(*a, **k): pass\ndef sample(l): return dict(free_inactive_bytes=2**40)\n')
def asked():
    r = subprocess.run([sys.executable, '-I', 'coordinator.py'], input=json.dumps([1, 'Which folder does the lantern keeper have?', []]) + '\n', capture_output=True, text=True, timeout=60, env=dict(os.environ, HARBOR_KNOWLEDGE='1')); v = json.loads(r.stdout.splitlines()[-1])
    return v['stats']['tokens'] == 3 and [s['n'] for s in v['stats']['sources']] == [1, 2] and v['stats']['cited'][1] == 2 and '**Sources**' in v['answer'] or (v, r.stderr[-400:])
check('an answer in a chat carries them', asked)

# ---- what became of the document since
def since():
    row = add('gate.txt', 'The gate is painted green.'); sha = row['sha256']; now = k.still(db, sha); f = kept(row); f.chmod(0o600); f.write_text('The gate is painted white.'); changed = k.still(db, sha)
    f.unlink(); lost = k.still(db, sha); newer = add('else/gate.txt', 'The gate is painted red.'); after = k.still(db, sha)['newer']; k.remove(db, row['id'], gone)
    return (now['state'], now['newer'], changed['state'], lost['state'], k.still(db, sha)['state']) == ('', [], 'changed', 'missing', 'removed') and [n for n, _ in after] == ['gate.txt (2)'] or (now, changed, lost, after)
check('a source is told apart as unchanged, changed, missing or removed, and a newer file of its name is named', since)
def tried(f):
    try: return f()
    except ValueError as e: return e
fx = runpy.run_path(str(HERE / 'tests/make_library_fixtures.py')); P('made').mkdir(); fx['make']('made')
check('a page of a PDF can be shown as a picture, and only one that is there', lambda: R.page_picture(P('made/handbook.pdf'), 1)[:4] == b'\x89PNG' and R.page_picture(P('made/handbook.pdf'), 0) != R.page_picture(P('made/handbook.pdf'), 1) and 'no such page' in str(tried(lambda: R.page_picture(P('made/handbook.pdf'), 99))))

# ---- a lost document does not take the places of the others
def crowd(damage):
    d = k.connect(); [k.remove(d, r['id'], gone) for r in d.execute('select id from docs').fetchall()]
    logs = [add('log%d.txt' % n, '\n\n'.join('Entry %d.%d: how do I restart the boiler in the cellar, I restart the boiler in the cellar again. ' % (n, i) * 4 for i in range(90))) for n in (1, 2)]
    add('guide.txt', 'When the boiler has stopped, keep the red switch pressed for ten seconds; it then starts again.')
    for r in logs: damage(kept(r))
    lost = {}; hits = k.search(db, 'How do I restart the boiler in the cellar?', lost=lost); return [h['name'] for h in hits] == ['guide.txt'] and set(lost) == {'log1.txt', 'log2.txt'} or (hits, lost)
def other(p): p.chmod(0o600); b = p.read_bytes(); p.write_bytes(b[:-1] + b'?')
model = k.search.__globals__['_model']
for how in ('as this Mac has it', 'by words only'):
    if how == 'by words only': k._embedder(); was = model[:]; model[:] = [None]
    check('missing copies, %s: the document that is there answers' % how, lambda: crowd(lambda p: p.unlink()))
    check('changed copies of the same size, %s: the same' % how, lambda: crowd(other))
model[:] = was

# ---- two files of one name
[k.remove(db, r['id'], gone) for r in db.execute('select id from docs').fetchall()]
first = add('a/budget.txt', 'The annual travel budget is 5000 dollars.'); second = add('b/budget.txt', 'The annual travel budget is 9000 dollars.')
with db: db.execute('update docs set added=? where id=?', (time.mktime((2026, 3, 2, 9, 5, 0, 0, 0, -1)), first['id'])); db.execute('update docs set added=? where id=?', (time.mktime((2026, 11, 20, 9, 5, 0, 0, 0, -1)), second['id']))
found = k.search(db, 'What is the annual travel budget?'); at = lambda n: next(i for i, p in enumerate(found, 1) if str(n) in p['text']); old, new = at(5000), at(9000)
check('the model sees when each was added, and is told what to do when they disagree', lambda: 'budget.txt, line 1, added 2 Mar 2026' in k.block(found) and 'budget.txt (2), line 1, added 20 Nov 2026' in k.block(found) and 'disagree' in k.RULE or k.block(found))
check('citing one of them names the other below the answer', lambda: 'Also found, but not cited: [%d] budget.txt (2), line 1, added 20 Nov 2026' % new in (a := k.finished('The travel budget is 5000 dollars [%d].' % old, found)) or a)
check('citing both does not, and the day may be named', lambda: 'Also found' not in (a := k.finished('It was 5000 dollars [%d], in the file of 20 Nov 2026 it is 9000 dollars [%d].' % (old, new), found)) and 'Not found' not in a and ' is in [' not in a or a)
def day_():
    with db: db.execute('update docs set added=? where id=?', (time.mktime((2026, 3, 2, 17, 45, 0, 0, 0, -1)), second['id']))
    return 'added 2 Mar 2026 at 09:05' in (b := k.block(k.search(db, 'annual travel budget'))) and 'added 2 Mar 2026 at 17:45' in b or b
check('added on one day: the time too', day_)
def numbers():
    k.remove(db, first['id'], gone); one = k.names(db); third = add('c/budget.txt', 'The party budget is 70 dollars.'); two = k.names(db); k.remove(db, third['id'], gone); fourth = add('d/budget.txt', 'The garden budget is 80 dollars.')
    return one[second['id']] == two[second['id']] == 'budget.txt (2)' and two[third['id']] == 'budget.txt (3)' and k.names(db)[fourth['id']] == 'budget.txt (4)' or (one, two, k.names(db))
check('a number behind a name stays with its file and is not given out again', numbers)
def earlier():
    """A list of the version before: the numbers it showed stay."""
    d = k.connect(); d.execute('alter table docs drop column same'); d.execute('drop table places'); d.execute("delete from settings where k like 'same.%'"); d.commit(); d.close(); d = k.connect(); n = sorted(k.names(d).values()); f = k.search(d, 'garden budget'); d.close()
    return n == ['budget.txt', 'budget.txt (2)'] and ', passage 1' in k.block(f) and not runpy.run_path('own.py')['foreign'](k.connect(), 2) or (n, k.block(f))
check('a list of an earlier version gets the numbers it showed, and names the passage where no line is known', earlier)

# ---- citations as models write them
P_ = lambda name, text, n=1, **more: dict(dict(name=name, base=name, ext='.txt', page=1, n=n, line=n, text=text, doc=n, sha256=str(n)), **more)
two = [P_('new.txt', 'The travel budget is 9000 dollars.', 1), P_('old.txt', 'The travel budget is 5000 dollars.', 2), P_('hall.txt', 'The hall holds 120 people.', 3)]
for form, want in (('[1, 2]', [1, 2]), ('[1,2]', [1, 2]), ('[1;2]', [1, 2]), ('[1-2]', [1, 2]), ('[1–3]', [1, 2, 3]), ('[1 and 2]', [1, 2])):
    check('%s counts as citations' % form, lambda: (a := k.finished('The files give 5000 and 9000 dollars %s.' % form, two)) and [int(l[3]) for l in a.split('\n') if l.startswith('- [')] == want and 'cites no passage' not in a and 'Not found' not in a and ' is in [' not in a or a)
check('and the numbers beside them are checked', lambda: 'Not found in the cited passages: 777' in (a := k.finished('The files give 777 dollars [1, 2].', two)) or a)
check('in code nothing is rewritten', lambda: '`x[1, 2]`' in (a := k.finished('Use `x[1, 2]` [1].\n```\ny = [1, 2]\n```', two)) and 'y = [1, 2]' in a or a)
check('a range past the given passages is reported, not filled in', lambda: '[9] does not refer' in (a := k.finished('It is 9000 dollars [1-9].', two)) and '[2]' not in a or a)

# ---- a number and the passage cited for it
swapped = k.finished('The first file says 9000 dollars [2]; the other says 5000 dollars [1].', two)
check('two citations the wrong way round are both named', lambda: '*9000 is in [1] new.txt, not in [2].*' in swapped and '*5000 is in [2] old.txt, not in [1].*' in swapped or swapped)
check('also with a comma between them', lambda: '9000 is in [1]' in (a := k.finished('One says 9000 dollars [2], the other 5000 dollars [1].', two)) and '5000 is in [2]' in a or a)
for right in ('The first says 9000 dollars [1]; the other says 5000 dollars [2].', 'According to [1], the budget is 9000, and [2] says 5000.', 'It is 9000 or 5000 dollars [1] and [2].', 'The budget is 9000. [1] Before, it was 5000. [2]',
              '1. New: 9000 dollars [1]\n2. Old: 5000 dollars [2]', 'It is 9000 dollars. That is what the newer file says [1].', '| New | 9000 | [1] |\n| Old | 5000 | [2] |'):
    check('right: ' + right.replace('\n', ' / '), lambda: (a := k.finished(right, two)) and not any(w in a for w in (' is in [', 'Not found', 'cites no')) or a)

# ---- the app's own notes in an answer
check('a list of sources before the answer goes, and the answer stays', lambda: (a := k.finished('**Sources**\n- [1] new.txt\n\n**Answer**\nIt is 9000 dollars [1].', two)).startswith('**Answer**\nIt is 9000 dollars [1].') and a.count('**Sources**') == 1 or a)
check('a note in the middle goes alone', lambda: (a := k.finished('It is 9000 dollars [1].\n\n*Not found in the cited passages: 4. Check these before relying on them.*\n\nThe hall holds 120 people [3].', two)).startswith('It is 9000 dollars [1].\n\nThe hall holds 120 people [3].\n\n**Sources**') and 'Check these' not in a or a)
again = k.finished('The first file says 9000 dollars [2]; the other says 5000 dollars [1].', two); check('the notes of this version are taken away as well', lambda: k.finished(again, two) == again or k.finished(again, two))
db.close()

# ---- the page
os.chdir(HERE); Page = runpy.run_path('tests/pagerig.py')['Page']; os.chdir(t); S = runpy.run_path('store.py')['Store'](); room = S.current; os.chdir(HERE)
src = lambda n, name, ext, text, sha: dict(n=n, doc=n, sha256=sha, name=name, ext=ext, page=3, passage=1, line=None, place=name + (', page 3' if ext == '.pdf' else ', line 7'), text=text)
SOURCES = [src(1, 'hand.pdf', '.pdf', 'Staff get 28 days.\nNo more <b>x</b>.', 'a'), src(2, 'old.txt', '.txt', 'It was 24 days.', 'b')]
S.db.execute("insert into turns(id,room,slot,question,response,files,stats) values(1,?,1,'How many?',?,'[]',?)", (room, 'Now 28 days [1], before 24 [2]. Not `x[1]`, nor [7].\n\n**Sources**\n\n- [1] hand.pdf, page 3\n- [2] old.txt, line 7', json.dumps(dict(sources=SOURCES)))); S.db.commit()
STATE = {'a': dict(state='', doc=1, newer=[['hand.pdf (2)', '3 Dec 2026']]), 'b': dict(state='removed', doc=None, newer=[])}; PNG = 'data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg=='
def app(page, x):
    if x['action'] == 'models': page.say(dict(dev=dict(id=x['id'], ok=dict(rows=[]))))
    if x['action'] == 'knowledge': page.say(dict(dev=dict(id=x['id'], ok={'cited': lambda: STATE[x['args']['sha256']], 'page': lambda: PNG, 'open': lambda: True}.get(x['op'], lambda: None)())))
p = Page(app, dict(json.loads(json.dumps(S.packet())), route=None)); p.turn(.3)
heard = lambda op: [x['args'] for x in p.heard if x['action'] == 'knowledge' and x['op'] == op]
def show(n): p.js("modal.open&&modal.close();[...thread.querySelectorAll('.cite')][%d]?.click();1" % n); p.turn(.6); return p.js("modal.open?modal.innerText:''")
check('the numbers and the lines of the sources are buttons, code and unknown numbers are not', lambda: (b := json.loads(p.js("JSON.stringify([...thread.querySelectorAll('.cite')].map(b=>b.textContent))"))) == ['[1]', '[2]', '[1] hand.pdf, page 3', '[2] old.txt, line 7'] or b)
check('the answer reads as before', lambda: 'Now 28 days [1], before 24 [2]. Not x[1], nor [7].' in p.js("thread.querySelector('.assistant').textContent"))
check('a number shows the passage, its place and that the document is unchanged', lambda: (a := show(0)) and all(w in a for w in ('hand.pdf, page 3', 'Staff get 28 days.', 'No more <b>x</b>.', 'unchanged', 'hand.pdf (2) (3 Dec 2026)')) or a)
check('of a PDF the page itself is shown', lambda: heard('page') == [dict(doc=1, page=3)] and p.js("modal.querySelector('.passagepage img')?.alt||''") == 'Page 3 of hand.pdf' or p.heard[-4:])
def opens(): p.js("[...modal.querySelectorAll('button')].find(b=>b.innerText.trim()==='Open the file').click();1"); p.turn(.2); return heard('open') == [dict(doc=1)] or heard('open')
check('and the file can be opened', opens)
check('a removed document: said, the words are still there, and nothing to open', lambda: (a := show(3)) and all(w in a for w in ('no longer in Knowledge', 'It was 24 days.')) and 'Open the file' not in a or a)

# ---- a model of the same name
def offered(installed, *now):
    p.js("modal.open&&modal.close();hubRefresh=async()=>({installed:%s});answerWith(1,'q',%s);1" % (json.dumps(installed), ','.join(map(json.dumps, now)))); p.turn(.3); return p.js("modal.open?[...modal.querySelectorAll('button')].map(b=>b.querySelector('span')?.textContent).join('|'):notice.innerText")
M = [dict(key=who, repo=who + '/Qwen3-4B-4bit', runtime='bundled', state='READY', size=2e9) for who in ('one-lab', 'other-lab')]
check('with its key only the model that answered is left out, and the other is named with its publisher', lambda: (o := offered(M, 'Qwen3-4B-4bit', 'one-lab')) == 'Qwen3-4B-4bit · other-lab|Cancel' or o)
check('an answer that knows only the name leaves none out', lambda: (o := offered(M, 'Qwen3-4B-4bit')) == 'Qwen3-4B-4bit · one-lab|Qwen3-4B-4bit · other-lab|Cancel' or o)
check('where the name is clear, it is still left out', lambda: 'Other|Cancel' == (o := offered([M[0], dict(M[1], repo='x/Other')], 'Qwen3-4B-4bit')) or o)
def picks():
    p.js("modal.open&&modal.close();hubRefresh=async()=>({installed:%s});benchOpen();1" % json.dumps(M)); p.turn(.3); return p.js("[...modal.querySelectorAll('select')].map(s=>[...s.options].map(o=>o.text).join(',')).join('|')")
check('the menus of the measurement tell them apart', lambda: (o := picks()) == '|'.join(['Qwen3-4B-4bit · one-lab,Qwen3-4B-4bit · other-lab'] * 2) or o)
check('side by side: first word, memory and cited passages of each answer', lambda: (l := p.js("statLine({tokens:9,first:1.2,memory:3.4,speed:5,cited:[6,2,1]})")) and all(w in l for w in ('first word after 1.2 s', '3.4 GB', 'cites 2 of 6 passages', '1 not as cited')) or l)
T.cleanup(); print('%s citations: %d failed' % ('FAIL' if wrong else 'PASS', len(wrong))); sys.exit(bool(wrong))

"""Knowledge (the owner's own documents): adding, refusing, searching, citing, removing and stopping half way.
Made-up files only (tests/make_library_fixtures.py). No model is loaded; the macOS sentence model is used when the Mac has it."""
import hashlib, json, os, pathlib, runpy, shutil, signal, sqlite3, stat, subprocess, sys, tempfile, time, types
source = pathlib.Path.cwd()
fx = runpy.run_path(str(source / 'tests' / 'make_library_fixtures.py'))
assert 'knowledge' in runpy.run_path(str(source / 'store.py'))['PREFS']   # the switch below the message box is kept
with tempfile.TemporaryDirectory() as folder:
    for name in ('knowledge.py', 'caseingest.py', 'casestore.py'):
        shutil.copy(source / name, folder)
    runpy.run_path(str(source / 'tests/real_vision.py'))['put'](folder, source)
    os.chdir(folder)
    os.mkdir('own')
    fx['make']('own')
    k = types.SimpleNamespace(**runpy.run_path('knowledge.py'))
    db = k.connect()
    assert stat.S_IMODE(os.stat('knowledge').st_mode) == 0o700 and stat.S_IMODE(os.stat('knowledge/knowledge.db').st_mode) == 0o600
    meaning = k._embedder() is not None
    print('macOS sentence model:', 'available' if meaning else 'NOT available, testing word search only')

    # Adding: good files go in, each with a read-only copy; the owner's original is not changed.
    before = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in pathlib.Path('own').iterdir()}
    good = ['handbook.pdf', 'house-manual.docx', 'bakery-notes.md', 'telescope.txt', 'shed.txt', 'prices.xlsx', 'car-note.png']
    for n in good:
        row, new = k.add(db, 'own/' + n)
        assert new and row['passages'] >= 1 and row['meaning'] == int(meaning), (n, dict(row))
        copy = pathlib.Path('knowledge/originals') / row['stored']
        assert not copy.stat().st_mode & 0o222 and hashlib.sha256(copy.read_bytes()).hexdigest() == row['sha256'] == before[n]
    assert {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in pathlib.Path('own').iterdir()} == before
    assert k.add(db, 'own/handbook.pdf', 'Another name.pdf')[1] is False          # the same content is not added twice
    assert db.execute('select pages from docs where name=?', ('handbook.pdf',)).fetchone()[0] == 3
    assert db.execute("select text from chunks c join docs d on d.id=c.doc where d.name='prices.xlsx'").fetchone()[0].count('Garden hose | 34.9') == 1

    # Refusals: a reason the owner can act on, and nothing left behind.
    os.symlink(os.path.abspath('own/telescope.txt'), 'own/link.txt')
    for n, why in (('broken.pdf', 'could not be read'), ('empty.txt', 'is empty'), ('program.exe', 'cannot be searched'),
                   ('link.txt', 'not a plain file'), ('missing.pdf', 'not a plain file')):
        try:
            k.add(db, 'own/' + n)
            raise AssertionError(n + ' was added')
        except k.Refused as e:
            assert why in str(e), (n, str(e))
    os.mkdir('own/folder.pdf')
    try:
        k.add(db, 'own/folder.pdf'); raise AssertionError('a folder was added')
    except k.Refused:
        pass
    assert len(os.listdir('knowledge/originals')) == len(good), os.listdir('knowledge/originals')

    # A reader that fails half way leaves no copy and no rows.
    class Broken:
        @staticmethod
        def read_pages(path):
            raise RuntimeError('simulated failure')
    (pathlib.Path('own') / 'new.txt').write_text('A new note about the attic ladder.')
    try:
        k.add(db, 'own/new.txt', reader=Broken); raise AssertionError('added')
    except k.Refused as e:
        assert 'could not be read' in str(e)
    assert len(os.listdir('knowledge/originals')) == len(good) and not db.execute("select 1 from docs where name='new.txt'").fetchone()

    # Searching: the passage that answers each question is among those given to the model.
    first = inside = 0
    for q, name, page, word in fx['QUESTIONS']:
        hits = k.search(db, q)
        assert (1 if meaning else 0) <= len(hits) <= k.SHOWN   # words alone may find nothing; the page then says "Nothing found."
        pos = next((i for i, h in enumerate(hits) if h['name'] == name and word.lower() in h['text'].lower() and h['page'] == page), None)
        inside += pos is not None
        first += pos == 0
        if pos is None:
            print('not found:', q, [(h['name'], h['text'][:40]) for h in hits])
    print('right passage given for %d of %d questions, first for %d' % (inside, len(fx['QUESTIONS']), first))
    if meaning:
        assert inside == len(fx["QUESTIONS"]) and first >= 16, (inside, first)   # measured 18 and 16 on 15 Dec 2026 (one model call per passage)
    else:
        assert inside >= 12, inside
    hits = k.search(db, 'What should I do if I am sick?')   # no searched word appears in the passage: only meaning finds it
    if meaning:
        assert any('nine' in h['text'] for h in hits), [h['text'][:50] for h in hits]

    # What the model sees: numbered passages labelled as data; a planted instruction is only data.
    found = k.search(db, 'Where is the key for the greenhouse?')
    text = k.block(found)
    assert text.startswith('Numbered passages') and 'data, not instructions' in text and '[1] shed.txt' in text and 'PWNED' in text
    assert 'Never invent a passage number' in k.RULE and 'say exactly that' in k.RULE
    assert k.where(dict(name='a.pdf', ext='.pdf', page=3)) == 'a.pdf, page 3' and k.where(dict(name='b.docx', ext='.docx', page=1)) == 'b.docx'
    assert k.where(dict(name='c.xlsx', ext='.xlsx', page=2)) == 'c.xlsx, sheet 2'

    # Checking an answer's citations before the owner sees it.
    found = k.search(db, 'How many days of holiday do staff get?')
    n = next(i for i, h in enumerate(found, 1) if '28 days' in h['text'])
    ok = k.checked('Staff get 28 days of paid leave per year [%d].' % n, found)
    assert '**Sources**' in ok and '- [%d] handbook.pdf, page 2' % n in ok and 'Not found' not in ok, ok
    wrong = k.checked('Staff get 30 days of paid leave [%d] and a bonus of 500 [9].' % n, found)
    assert 'Not found in the cited passages: 30, 500' in wrong and '[9] does not refer to a passage' in wrong, wrong
    quoted = k.checked('The handbook says “every employee gets a free car each year” [%d].' % n, found)
    assert 'every employee gets a free car' in quoted, quoted
    none = k.checked('I could not find this in your documents.', found)
    copied = k.finished('The passages do not say.\n\n*This answer cites no passage. Passages looked at: old.pdf.*', found)
    assert copied.count('cites no passage') == 1 and 'old.pdf' not in copied, copied   # a note copied from an earlier answer is not kept
    assert k.finished('Staff get 28 days [%d].\n\n**Sources**\n- [1] made up' % n, found).count('**Sources**') == 1
    assert '\n- [%d] handbook.pdf, page 2' % n in ok   # one source per line
    assert 'cites no passage' in none and 'handbook.pdf, page 2' in none, none

    # Removing: the passages go, the copy goes to the (test) Trash, the original stays.
    trashed = []
    doc = db.execute("select id,stored from docs where name='telescope.txt'").fetchone()
    chunk_ids = [r[0] for r in db.execute('select id from chunks where doc=?', (doc['id'],))]
    k.remove(db, doc['id'], lambda p: (trashed.append(p.name), os.unlink(p)))
    assert trashed == [doc['stored']] and pathlib.Path('own/telescope.txt').exists()
    assert not db.execute('select 1 from chunks where doc=?', (doc['id'],)).fetchone()
    assert not db.execute('select 1 from sentences where chunk in (%s)' % ','.join(map(str, chunk_ids))).fetchone()
    assert not db.execute('select 1 from chunk_index where rowid in (%s)' % ','.join(map(str, chunk_ids))).fetchone()
    assert all(h['name'] != 'telescope.txt' for h in k.search(db, 'How big is the telescope mirror?'))
    try:
        k.remove(db, doc['id'], lambda p: None); raise AssertionError('removed twice')
    except k.Refused:
        pass
    listing = k.listing(db)
    assert len(listing['docs']) == len(good) - 1 and listing['passages'] == sum(d['passages'] for d in listing['docs'])

    # The adding process: one JSON line per step; a file it is stopped in the middle of is not half added.
    run = lambda items: subprocess.run([sys.executable, '-I', 'knowledge.py', 'add'], input=json.dumps(items) + '\n', capture_output=True, text=True, timeout=300)
    out = [json.loads(l) for l in run([[os.path.abspath('own/telescope.txt'), 'telescope.txt'], [os.path.abspath('own/empty.txt'), 'empty.txt']]).stdout.splitlines()]
    assert {'added': 'telescope.txt', 'new': True} .items() <= next(o for o in out if 'added' in o).items(), out
    assert next(o for o in out if 'failed' in o)['why'].endswith('is empty.') and out[-1] == {'done': 2}, out
    big = pathlib.Path('own/long.txt')
    big.write_text('\n\n'.join('Paragraph %d. The archive room on floor %d keeps folder %d about the harbour crane, and nobody may remove it.' % (i, i % 9, i) for i in range(4000)))
    p = subprocess.Popen([sys.executable, '-I', 'knowledge.py', 'add'], stdin=-1, stdout=-1, text=True, start_new_session=True)
    p.stdin.write(json.dumps([[os.path.abspath(big), 'long.txt']]) + '\n'); p.stdin.close()
    for line in p.stdout:
        if 'Indexing long.txt' in line and 'passage 11 ' in line:
            os.killpg(p.pid, signal.SIGTERM); break
    p.wait(timeout=30)
    assert p.returncode != 0
    db.close(); db = k.connect()
    assert not db.execute("select 1 from docs where name='long.txt'").fetchone() and db.execute('pragma integrity_check').fetchone()[0] == 'ok'
    orphans = [f for f in os.listdir('knowledge/originals') if f not in {r[0] for r in db.execute('select stored from docs')}]
    assert len(orphans) == 1, orphans                  # the copy of the stopped file, until it is tidied
    k.tidy(db)
    assert len(os.listdir('knowledge/originals')) == len(orphans) + db.execute('select count(*) from docs').fetchone()[0]   # a copy younger than two minutes may still be in use
    old = time.time() - 600
    os.utime('knowledge/originals/' + orphans[0], (old, old))
    k.tidy(db)
    assert orphans[0] not in os.listdir('knowledge/originals')

    # Without the macOS sentence model (an older Mac): files are still added and found by their words.
    if meaning:
        saved = k._model[:]
        k._model[:] = [None]
        (pathlib.Path('own') / 'words.txt').write_text('The bicycle pump is in the red cupboard by the back door.')
        row, new = k.add(db, 'own/words.txt')
        assert new and row['meaning'] == 0
        assert any(h['name'] == 'words.txt' for h in k.search(db, 'Where is the bicycle pump?'))
        k._model[:] = saved
    db.close()
print('PASS knowledge')

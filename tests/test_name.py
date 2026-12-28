"""The name of the robot: it has one place in the code, nothing is left of a working name, and a history with the key of an earlier copy still opens.
Made-up data only."""
import base64, os, pathlib, re, runpy, sqlite3, subprocess, tempfile, types, zlib
ROOT = pathlib.Path.cwd(); C = types.SimpleNamespace(**runpy.run_path('characters.py')); GONE = re.compile('ri' + 'vet', re.I); OLD = re.compile('|'.join(C.OLD_KEYS), re.I)

def unpacked(m):
    """What a packed part (base64, perhaps compressed) really says: its letters mean nothing, and what is inside must be looked at too."""
    raw = base64.b64decode(m[0] + '=' * (-len(m[0]) % 4))
    try: raw = zlib.decompress(raw)
    except zlib.error: pass
    return ' ' + raw.decode('utf-8', 'ignore') + ' '
def words(text): return re.sub(r'[A-Za-z0-9+/]{400,}={0,2}', lambda m: unpacked(m) if len(m[0].rstrip('=')) % 4 != 1 else m[0], text)
hidden = base64.b64encode(zlib.compress((' '.join(map(str, range(999))) + ' ' + C.OLD_KEYS[0]).encode())).decode()
assert not OLD.search(hidden) and OLD.search(words(hidden)), 'an old key in a packed part is found'

# 1. No file, no file name and no part of the built page has the working name. Texts and pages of others (vendor, licences) and the runtime are not ours.
skip = {'.git', 'build', 'dist', 'vendor', '__pycache__', 'node_modules'}; left, seen = [], 0
for at, folders, files in os.walk(ROOT):
    folders[:] = [f for f in folders if f not in skip and pathlib.Path(at, f) != ROOT / 'licences/texts']
    for f in folders + files:
        p = pathlib.Path(at, f); name = str(p.relative_to(ROOT)); seen += 1
        if GONE.search(name): left.append(name + ' (the name of the file)')
        if p.is_file() and not (at == str(ROOT) and f == '.git'):
            text = p.read_bytes().decode('utf-8', 'ignore'); text = words(text) if f == 'built.html' else text; left += ['%s:%d' % (name, text.count('\n', 0, m.start()) + 1) for m in GONE.finditer(text)]
            if OLD.search(text) and name not in ('characters.py', 'tests/test_name.py'): left.append(name + ' (an old key)')
assert not left and seen > 300, left

# 2. His name in the code: one place. The page gets it from there, and the app keeps its own name.
own = re.compile(r'\b%s\b' % re.escape(C.NAME)); code = {f.name: f.read_text() for f in [*ROOT.glob('*.py'), *ROOT.glob('*.js'), ROOT / 'studio.html', *ROOT.glob('package/*.py')]}
assert {f: len(own.findall(t)) for f, t in code.items() if own.search(t)} == {'characters.py': 1} and "NAME = '%s'" % C.NAME in code['characters.py']
c = C.CHARACTERS['mascot']; assert list(C.CHARACTERS) == ['mascot'] and c['name'] == C.NAME and c['full'].startswith(C.NAME + ', the DENBOX robot') and c['story'].startswith(C.NAME)
page = (ROOT / 'built.html').read_text(); assert own.search(page) and 'DENBOX AI' in page and ".full+', '+m.says" in page     # a screen reader hears who he is, not only the name
for f in ('docs/ARTWORK-LICENSE.md', 'README.md', 'THIRD_PARTY_NOTICES.md'): assert "%s's artwork" % C.NAME in (ROOT / f).read_text(), f

# 3. A history from an earlier copy: the chat still has its character, every choice is there, and opening it again changes nothing.
with tempfile.TemporaryDirectory() as d:
    os.chdir(d)
    try:
        Store = runpy.run_path(str(ROOT / 'store.py'))['Store']; s = Store(); s.manage(dict(action='new', character='mascot')); room = s.current; s.setting('theme', 'Dusk'); s.db.commit(); file = next(r[2] for r in s.db.execute('pragma database_list') if r[1] == 'main'); s.db.close()
        old = C.OLD_KEYS[0]; db = sqlite3.connect(file); db.execute('update rooms set character=? where id=?', (old, room)); db.executemany('insert or replace into settings(k,v) values(?,?)', [(old + '.mode', 'Focus'), (old + '.callme', 'Sam'), (old + '.size', 'Small'), ('mascot.size', 'Large')]); db.commit(); db.close()
        s = Store(); assert s.character(room) == 'mascot' and (s.prefs['mascot.mode'], s.prefs['mascot.callme'], s.prefs['mascot.size'], s.prefs['theme']) == ('Focus', 'Sam', 'Large', 'Dusk') and not [k for k in s.prefs if k.startswith(old)], s.prefs
        before = list(s.db.iterdump()); s.db.close(); s = Store(); assert list(s.db.iterdump()) == before; s.db.close()
    finally: os.chdir(ROOT)
print('PASS name: %s has one place in the code, nothing is left of a working name in %d files, histories of earlier copies open' % (C.NAME, seen))

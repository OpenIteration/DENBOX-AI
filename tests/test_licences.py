"""package/licences.py: a build stops when a package, a native file, a part of the page or a text is new, missing or changed. A small made-up app, then
the real list of this repository (its texts and checksums; the finished app is checked by package/build.command)."""
import hashlib, json, os, pathlib, re, runpy, shutil, subprocess, sys, tempfile
ROOT = pathlib.Path(__file__).resolve().parents[1]; L = runpy.run_path(str(ROOT / 'package/licences.py')); problems, fill = L['problems'], L['fill']
sha = lambda t: hashlib.sha256(t.encode()).hexdigest()
with tempfile.TemporaryDirectory() as tmp:
    tmp = pathlib.Path(tmp); base, app = tmp / 'base', tmp / 'base/runtime'; sp = app / 'lib/python3.12/site-packages'

    def write(p, t): p.parent.mkdir(parents=True, exist_ok=True); p.write_bytes(t) if isinstance(t, bytes) else p.write_text(t)
    def package(at, name, version, text=None):
        write(at / ('%s-%s.dist-info/METADATA' % (name, version)), 'Name: %s\nVersion: %s\n\n' % (name, version))
        if text: write(at / ('%s-%s.dist-info/licenses/LICENSE' % (name, version)), text)
    package(sp, 'Alpha_One', '1.0', 'alpha text'); package(sp, 'beta', '2.0'); write(sp / 'beta/core.so', b'\xcf\xfa\xed\xfe code'); write(app / 'lib/python3.12/LICENSE.txt', 'python text'); write(app / 'bin/python3.12', b'\xcf\xfa\xed\xfe python')
    for n in ('beta', 'zlib', 'crate', 'python'): write(base / ('licences/texts/%s.txt' % n), n + ' text')
    write(base / 'vendor/page.js', 'code'); write(base / 'vendor/page.license', 'page text'); write(base / 'vendor/page.npm', '{"name":"page","version":"3.0"}'); write(base / 'LICENSE', 'own text'); write(base / 'docs/ARTWORK-LICENSE.md', 'artwork text'); write(base / 'THIRD_PARTY_NOTICES.md', 'notices')
    write(base / 'licences/index.json', json.dumps(dict(
        packages={'alpha-one': dict(licence='MIT'), 'beta': dict(licence='MIT', texts=['beta.txt'], version='2.0', parts=['beta/zlib', 'rust/beta'])},
        parts={'python': dict(name='Python', version='3.12', licence='PSF-2.0', texts=['python.txt'], own='lib/python3.12/LICENSE.txt'), 'beta/zlib': dict(name='zlib', version='1.4', licence='Zlib', texts=['zlib.txt'], source='https://example.org/zlib')},
        files={'lib/python3.12/site-packages/beta/core.so': 'beta', 'bin/python3.12': ['python']}, page={'page': dict(name='Page', npm='page', version='3.0', licence='ISC', texts=['vendor:page.license'], files=['page.js'])},
        left_out=[dict(what='Old', paths=['old*'])], incomplete=[dict(what='beta', why='made up')], texts={n + '.txt': {'from': 'https://example.org/' + n, 'sha256': sha(n + ' text')} for n in ('beta', 'zlib', 'crate', 'python')})))
    write(base / 'licences/origins.json', json.dumps(dict(kinds={}, only={}, projects={}, looked_at=[])))   # tests/test_origins.py tries this part
    write(base / 'licences/rust.json', json.dumps(dict(crates={'crate 0.1.0': dict(licence='MIT', texts=['crate.txt'])}, inside=dict(beta=['crate 0.1.0']))))
    assert problems(app, base) == [], problems(app, base)

    out = fill(app, tmp / 'out', base); text = (out / 'LICENCES.txt').read_text()
    for f, t in (('LICENSE', 'own text'), ('ARTWORK-LICENSE.md', 'artwork text'), ('THIRD_PARTY_NOTICES.md', 'notices'), ('packages/alpha-one-1.0/LICENSE', 'alpha text'), ('page/page.license', 'page text'), ('texts/zlib.txt', 'zlib text'), ('packages/python/LICENSE.txt', 'python text')): assert (out / f).read_text() == t, f
    for line in ('Alpha_One 1.0 | MIT | packages/alpha-one-1.0/', 'beta 2.0 | MIT | texts/beta.txt', '    zlib 1.4 | Zlib | texts/zlib.txt | source: https://example.org/zlib', 'crate 0.1.0 | MIT | in beta | texts/crate.txt', 'Page 3.0 | ISC | page/page.license', 'beta: made up', 'Python 3.12 | PSF-2.0'): assert line in text, line
    write(tmp / 'out/old.txt', 'x'); fill(app, tmp / 'out', base); assert not (tmp / 'out/old.txt').exists(), 'the folder keeps old files'

    # One thing wrong at a time. Each must be named, and nothing else may be.
    def index(change):
        def do(b): p = b / 'licences/index.json'; d = json.loads(p.read_text()); change(d); p.write_text(json.dumps(d))
        return do
    def rust(change):
        def do(b): p = b / 'licences/rust.json'; d = json.loads(p.read_text()); change(d); p.write_text(json.dumps(d))
        return do
    at = lambda b: b / 'runtime/lib/python3.12/site-packages'
    def newer(b): package(at(b), 'beta', '2.1'); shutil.rmtree(at(b) / 'beta-2.0.dist-info')
    cases = {
        'a new package': (lambda b: package(at(b), 'gamma', '1', 'text'), ['new package: gamma 1']),
        'a package left out of the list': (index(lambda d: d['packages'].pop('alpha-one')), ['new package: alpha-one 1.0']),
        'a package without its text': (lambda b: (at(b) / 'Alpha_One-1.0.dist-info/licenses/LICENSE').unlink(), ['package alpha-one: no licence text']),
        'an empty text': (lambda b: write(at(b) / 'Alpha_One-1.0.dist-info/licenses/LICENSE', ''), ['package alpha-one: no licence text']),
        'a package without a licence': (index(lambda d: d['packages']['alpha-one'].pop('licence')), ['package alpha-one: no licence named']),
        'another version with foreign parts': (newer, ['package beta is 2.1, the texts of its parts are for 2.0']),
        'a package that is gone': (lambda b: shutil.rmtree(at(b) / 'Alpha_One-1.0.dist-info'), ['listed, but not in the app: package alpha-one']),
        'a new library': (lambda b: write(at(b) / 'beta/libnew.dylib', b'\xcf\xfa\xed\xfe'), ['new native file: lib/python3.12/site-packages/beta/libnew.dylib']),
        'a library under another name': (lambda b: write(at(b) / 'beta/data.bin', b'\xca\xfe\xba\xbe'), ['new native file: lib/python3.12/site-packages/beta/data.bin']),
        'a program for Windows': (lambda b: write(at(b) / 'beta/x.dat', b'MZ\0\0'), ['new native file: lib/python3.12/site-packages/beta/x.dat']),
        'a font': (lambda b: write(at(b) / 'beta/x.ttf', b'font'), ['new native file: lib/python3.12/site-packages/beta/x.ttf']),
        'a library left out of the list': (index(lambda d: d['files'].pop('bin/python3.12')), ['part that nothing contains: python', 'new native file: bin/python3.12']),
        'a library that is gone': (lambda b: (at(b) / 'beta/core.so').unlink(), ['listed, but not in the app: lib/python3.12/site-packages/beta/core.so']),
        'a part left out of the list': (index(lambda d: d['parts'].pop('beta/zlib')), ['part not in the list: beta/zlib']),
        'a part without a text': (index(lambda d: d['parts']['beta/zlib'].update(texts=[])), ['part beta/zlib: no licence text']),
        'a Rust library left out': (rust(lambda d: d['crates'].clear()), ['Rust library not in the list: crate 0.1.0', 'Rust library crate 0.1.0: no licence named', 'Rust library crate 0.1.0: no licence text']),
        'a part left out on purpose': (lambda b: write(at(b) / 'old_one/x.py', 'x'), ['left out on purpose, but in the app: Old (old_one)']),
        'a missing text': (lambda b: (b / 'licences/texts/zlib.txt').unlink(), ['text missing: zlib.txt']),
        'a changed text': (lambda b: write(b / 'licences/texts/zlib.txt', 'zlib text.'), ['text changed: zlib.txt']),
        'a text without an origin': (index(lambda d: d['texts']['zlib.txt'].pop('from')), ['text without an origin: zlib.txt']),
        'a text nobody listed': (lambda b: write(b / 'licences/texts/more/x.txt', 'x'), ['text not in the list: more/x.txt']),
        'a new part of the page': (lambda b: write(b / 'vendor/new.min.js', 'x'), ['new part of the page: vendor/new.min.js']),
        'a newer part of the page': (lambda b: write(b / 'vendor/page.npm', '{"name":"page","version":"3.1"}'), ['part of the page page: vendor/ holds 3.1, the list says 3.0']),
        'a part of the page without its text': (lambda b: (b / 'vendor/page.license').unlink(), ['part of the page page: the text vendor:page.license is missing']),
        'the licence of Python gone': (lambda b: (b / 'runtime/lib/python3.12/LICENSE.txt').unlink(), ['part python: lib/python3.12/LICENSE.txt is not in the app'])}
    for n, (name, (spoil, want)) in enumerate(cases.items()):
        copy = tmp / str(n); shutil.copytree(base, copy); spoil(copy); got = problems(copy / 'runtime', copy); assert sorted(got) == sorted(want), (name, got)

    # The command: it stops with an error and writes nothing when something is wrong.
    copy = tmp / 'command'; shutil.copytree(base, copy); (copy / 'package').mkdir(); [shutil.copyfile(ROOT / 'package' / f, copy / 'package' / f) for f in ('licences.py', 'origins.py', 'replaced.py')]
    run = lambda *a: subprocess.run([sys.executable, '-I', str(copy / 'package/licences.py'), *map(str, a)], capture_output=True, text=True)
    r = run('fill', copy / 'runtime', copy / 'app'); assert r.returncode == 0 and (copy / 'app/LICENCES.txt').is_file(), r
    shutil.rmtree(copy / 'app'); (copy / 'licences/texts/zlib.txt').unlink(); r = run('fill', copy / 'runtime', copy / 'app'); assert r.returncode == 1 and 'text missing: zlib.txt' in r.stdout and not (copy / 'app').exists(), r
    assert run('check').returncode and run('fill', copy / 'runtime').returncode and run('check', copy / 'nothing').returncode, 'wrong use is accepted'

# The real list: every text there, unchanged, with its origin; the page complete. An empty folder stands in for the runtime, so only what is about the runtime may be named.
with tempfile.TemporaryDirectory() as tmp:
    (pathlib.Path(tmp) / 'lib/python3.12/site-packages').mkdir(parents=True)
    rest = [p for p in problems(tmp) if not p.startswith(('listed, but not in the app', 'part ')) or p.endswith('no licence named') or p.startswith('part of the page')]
    rest = [p for p in rest if not p.endswith('the package has no licence file of its own')]; assert not rest, rest[:9]
index, rust = L['load'](); assert all(t['from'].startswith(('https://', 'the notice inside')) for t in index['texts'].values()) and all(e['texts'] for e in rust['crates'].values())
mail = re.compile(runpy.run_path(str(ROOT / 'package/scan_release.py'))['TEXT_RULES']['e-mail address'])   # the release scan lets listed texts hold an address: these texts, and no others
named = sorted(n + ' ' + e['sha256'] for n, e in index['texts'].items() if mail.search((ROOT / 'licences/texts' / n).read_bytes()))
assert (len(named), sha('\n'.join(named))) == (45, 'e27190335932f954684b75b3fcf11033f65b454eaea9a4ffdc2b8958557c4a38'), 'other texts hold an address than those looked at. Look at every new address; if it is the public one of an author, change the two values here'
built = (ROOT / 'package/build.command').read_text(); assert 'package/licences.py fill "$A/Contents/Resources/runtime"' in built, 'the build does not run the check'
# Preferences, About leads to that folder of the finished app, and names the licence that asks to be named there.
page = (ROOT / 'studio.html').read_text(); act = (ROOT / 'studio.py').read_text(); assert '"$A/Contents/Resources/licences"' in built and "post('licences')" in page and 'GNU libiconv, Copyright (c) Free Software Foundation, Inc., under the GNU Lesser General Public License 2.1 or later' in page
line = next(l for l in act.split("elif action=='licences':")[1].splitlines() if l.strip().startswith('f='))
with tempfile.TemporaryDirectory() as t:
    app = pathlib.Path(t).resolve() / 'Contents/Resources'; (app / 'runtime').mkdir(parents=True); (app / 'licences').mkdir(); (app / 'licences/LICENCES.txt').write_text('x'); (app / 'data').mkdir(); (app / 'data/denbox-runtime').symlink_to(app / 'runtime')
    was = os.getcwd(); os.chdir(app / 'data'); got = {'pathlib': pathlib}; exec(line.strip(), got); assert got['f'] == app / 'licences/LICENCES.txt' and got['f'].is_file(), got['f']; os.chdir(was)
# What the build leaves is open to read for every account of the Mac, and to change for nobody else. The tests before it make folders that only one account can open.
with tempfile.TemporaryDirectory() as t:
    A = pathlib.Path(t, 'made up.app'); (A / 'lib/__pycache__').mkdir(parents=True); (A / 'lib/x.py').write_text(''); (A / 'run').write_text('')
    for f, m in (('lib/__pycache__', 0o700), ('lib', 0o777), ('lib/x.py', 0o600), ('run', 0o700)): (A / f).chmod(m)
    subprocess.run(['/bin/zsh', '-c', next(l for l in built.splitlines() if l.startswith('chmod -R go'))], env=dict(A=str(A)), check=True)
    assert [oct((A / f).stat().st_mode & 0o777) for f in ('lib/__pycache__', 'lib', 'lib/x.py', 'run')] == ['0o755', '0o755', '0o644', '0o755']
print('PASS licences: %d ways to miss one stop the build, and the %d texts of the real list are there and unchanged' % (len(cases), len(index['texts'])))

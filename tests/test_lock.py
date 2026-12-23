"""The lists of Python packages (package/lock.py): complete, each file with its SHA-256, the same as the direct packages, and used by every
script that installs. Then the real pip with made-up packages in a folder: a wrong hash, a line without one and a file for a newer macOS are
refused, and a missing or an extra package is found. No network, and none of the real packages is downloaded or installed."""
import base64, hashlib, io, json, os, pathlib, platform, re, runpy, shutil, subprocess, sys, tempfile, zipfile
ROOT = pathlib.Path(__file__).resolve().parents[1]; PACK = ROOT / 'package'; L = runpy.run_path(str(PACK / 'lock.py')); FILES = L['FILES']


def refused(f, *says):
    try: f()
    except (AssertionError, SystemExit) as e: assert all(s in str(e) for s in says), (says, str(e)[:600]); return
    raise SystemExit('accepted, expected: ' + ' / '.join(says))


# ---- the real lists
app, tools = L['lists'](); chosen, build = L['direct'](); assert len(chosen) == 25 and set(chosen) <= set(app) and all(app[n]['version'] == v for n, v in chosen.items()) and set(build) == set(tools)
raw = {f: (PACK / f).read_text() for f in FILES}; rows = [l for t in raw.values() for l in t.splitlines() if l and l[0] != '#']; assert len(rows) == len(app) + len(tools) and all(re.fullmatch(r'\S+==\S+ --hash=sha256:[0-9a-f]{64}', l) for l in rows)
assert len({p['sha256'] for p in [*app.values(), *tools.values()]}) == len(rows) and all('macosx_14_0_arm64' in app[n]['file'] for n in L['APART'])
print('ok   %d packages in the app and %d build tools: every direct one in its version, one file and one SHA-256 for each, nothing missing and nothing too much' % (len(app), len(tools)))

with tempfile.TemporaryDirectory() as t:
    t = pathlib.Path(t).resolve()
    def spoiled(file, old, new, *says):
        d = t / 'copy'; shutil.rmtree(d, ignore_errors=True); d.mkdir(); [shutil.copy(PACK / f, d) for f in (*FILES, 'runtime-requirements.txt')]
        s = (d / file).read_text(); assert re.search(old, s), old; (d / file).write_text(re.sub(old, new, s, count=1)); refused(lambda: L['lists'](d), *says)
    entry = lambda n: r'# [^\n]*\n%s==[^\n]*\n' % n
    spoiled(FILES[0], entry('idna'), '', 'missing: idna, needed by anyio')
    spoiled(FILES[0], entry('pillow'), '', 'missing: pillow')
    spoiled(FILES[0], r'\Z', '# Apache | needs: numpy | opencv_python-5.0.0.93-cp37-abi3-macosx_13_0_arm64.whl\nopencv-python==5.0.0.93 --hash=sha256:%s\n' % ('0' * 64), 'opencv-python is left out of the app on purpose')
    assert 'opencv-python' in app['mlx-vlm']['needs']   # the list still says that mlx-vlm asks for it
    spoiled(FILES[1], entry('mlx-metal'), '', 'runtime-macos14.lock')
    spoiled(FILES[0], r'(certifi==\S+) --hash=\S+', r'\1', 'without a hash', 'certifi')
    spoiled(FILES[0], r'(certifi==\S+ --hash=sha256:\S{63})\S', r'\1', 'without a hash', 'certifi')
    spoiled(FILES[0], r'(certifi==\S+) --hash=sha256', r'\1 --hash=md5', 'without a hash')
    spoiled(FILES[0], r'\Z', '# MIT | needs: nothing | leftpad-1.0-py3-none-any.whl\nleftpad==1.0 --hash=sha256:%s\n' % ('0' * 64), 'nothing needs leftpad')
    spoiled(FILES[0], r'\Z', '--extra-index-url https://example.com\n', 'not understood')
    spoiled(FILES[0], r'pypdf==[\d.]+', 'pypdf==1.0', 'pypdf is 1.0 in the list')
    spoiled(FILES[0], r'pypdf-[\d.]+-py3', 'pypdf-9.9-py3', 'the file of another package')
    spoiled(FILES[1], 'mlx-([\\d.]+)-cp312-cp312-macosx_14', r'mlx-\1-cp312-cp312-macosx_26', 'not for macOS 14')
    spoiled('runtime-requirements.txt', 'pypdf==', 'pypdf>=', 'not pinned')
    spoiled('runtime-requirements.txt', r'\Z', '\nleftpad==1.0\n', 'missing: leftpad')
    print('ok   a missing line, a line too much, no hash, another version, another file and another index are each refused')

    # ---- a finished runtime, made up from the list
    site = t / 'site'
    def put(name, version, file): d = site / ('%s-%s.dist-info' % (name.replace('-', '_'), version)); d.mkdir(parents=True); (d / 'METADATA').write_text('Metadata-Version: 2.1\nName: %s\nVersion: %s\n' % (name, version)); (d / 'WHEEL').write_text('Wheel-Version: 1.0\n' + ''.join('Tag: %s\n' % x for x in L['parse_wheel_filename'](file)[3])); return d
    where = {n: put(n, p['version'], p['file']) for n, p in app.items()}; put('pip', '26.3.1', 'pip-26.3.1-py3-none-any.whl'); differ = lambda: L['differences'](app, [str(site)]); assert differ() == [], differ()
    extra = put('leftpad', '1.0', 'leftpad-1.0-py3-none-any.whl'); assert differ() == ['not in the list: leftpad 1.0'], differ(); shutil.rmtree(extra)
    shutil.rmtree(where['idna']); assert differ() == ['not installed: idna'], differ(); put('idna', '1.0', 'idna-1.0-py3-none-any.whl'); assert differ() == ['idna is 1.0, the list has ' + app['idna']['version']], differ()
    shutil.rmtree(site / 'idna-1.0.dist-info'); put('idna', app['idna']['version'], app['idna']['file']); (where['mlx'] / 'WHEEL').write_text('Tag: cp312-cp312-macosx_26_0_arm64\n'); assert differ() == ['mlx was installed from another file than ' + app['mlx']['file']], differ()
    print('ok   a finished runtime has to hold exactly the list: extra, missing, other version and a file for another macOS are named')

    # ---- every script that installs uses the lists and nothing else
    commands = [(f.name, l) for f in [*PACK.glob('*.command'), *(ROOT / '.github/workflows').glob('*.yml')] for l in f.read_text().splitlines() if re.search(r'\bpip3? install\b', l) and not l.lstrip().startswith('#')]; assert len(commands) == 3, commands
    for f, l in commands: assert all(x in l for x in ('--require-hashes', '--no-deps', '--only-binary=:all:')) and not re.search(r'==\d|index-url|--upgrade', l), (f, l)
    script = (PACK / 'runtime.command').read_text(); used = [l for l in script.splitlines() if l.startswith('"${PIP[@]}"')]; assert [l.split(' -r ')[1] for l in used] == ['package/runtime.lock', 'package/runtime-macos14.lock'] and '--platform macosx_14_0_arm64' in used[1]
    assert 'package/lock.py runtime' in script and re.search(r'^WANT=[0-9a-f]{64} ', script, re.M) and 'SHA256SUMS"' not in script and script.index('"$WANT" == "$GOT"') < script.index('tar -xzf'); assert '-r package/dmgbuild.lock' in (PACK / 'build.command').read_text() and 'package/lock.py runtime' in (PACK / 'build.command').read_text()
    line = next(l for f, l in commands if f == 'check.yml'); assert line.endswith('-r package/runtime.lock -r package/runtime-macos14.lock'), line

    # ---- the real pip, with made-up packages in a folder that looks like PyPI
    pip = [sys.executable, '-I', '-m', 'pip']
    if subprocess.run([*pip, '--version'], capture_output=True).returncode:   # the runtime of a development copy may have none: Python brings one along
        subprocess.run([sys.executable, '-I', '-m', 'venv', str(t / 'env')], check=True, capture_output=True); pip[0] = str(t / 'env/bin/python')
    def wheel(name, tag, note=''):
        b = io.BytesIO(); info = name + '-1.0.dist-info/'; files = {name + '.py': 'note = %r\n' % note, info + 'METADATA': 'Metadata-Version: 2.1\nName: %s\nVersion: 1.0\n%s' % (name, 'Requires-Dist: beta\n' if name == 'alpha' else ''), info + 'WHEEL': 'Wheel-Version: 1.0\nGenerator: made up\nRoot-Is-Purelib: true\nTag: %s\n' % tag}
        listed = ''.join('%s,sha256=%s,%d\n' % (n, base64.urlsafe_b64encode(hashlib.sha256(x.encode()).digest()).rstrip(b'=').decode(), len(x)) for n, x in files.items()) + info + 'RECORD,,\n'
        with zipfile.ZipFile(b, 'w') as z: [z.writestr(n, x) for n, x in {**files, info + 'RECORD': listed}.items()]
        d = t / 'index' / name; d.mkdir(parents=True, exist_ok=True); f = '%s-1.0-%s.whl' % (name, tag); (d / f).write_bytes(b.getvalue()); h = hashlib.sha256(b.getvalue()).hexdigest()
        with open(d / 'index.html', 'a') as page: page.write('<a href="%s#sha256=%s">%s</a>\n' % (f, h, f))
        return h
    alpha, beta, old, new = wheel('alpha', 'py3-none-any'), wheel('beta', 'py3-none-any'), wheel('gamma', 'py3-none-macosx_14_0_arm64', 'fourteen'), wheel('gamma', 'py3-none-macosx_15_0_arm64', 'newer')
    env = {k: v for k, v in os.environ.items() if not k.startswith('PIP_')}; env.update(PIP_INDEX_URL=(t / 'index').as_uri(), PIP_CONFIG_FILE=os.devnull, PIP_NO_CACHE_DIR='1')
    def install(*lines, apart=False, flags=re.search(r'^PIP=\((.*)\)$', script, re.M)[1].split('pip install ')[1].split()):
        (t / 'some.lock').write_text('\n'.join(lines) + '\n'); d = t / 'target'; shutil.rmtree(d, ignore_errors=True); r = subprocess.run([*pip, 'install', *flags, *(re.findall(r'--(?:platform|python-version|implementation|abi) \S+', used[1]) and ' '.join(re.findall(r'--(?:platform|python-version|implementation|abi) \S+', used[1])).split() if apart else []), '--target', str(d), '-r', str(t / 'some.lock')], capture_output=True, text=True, env=env, timeout=100)
        return r.returncode, r.stderr, d
    row = lambda n, h: '%s==1.0 --hash=sha256:%s' % (n, h)
    code, err, d = install(row('alpha', alpha), row('beta', beta)); assert code == 0 and (d / 'alpha.py').is_file() and (d / 'beta.py').is_file(), err
    code, err, d = install(row('alpha', '0' * 64), row('beta', beta)); assert code and 'DO NOT MATCH THE HASHES' in err and not (d / 'beta.py').exists(), err   # nothing at all is installed then
    code, err, d = install(row('alpha', alpha), 'beta==1.0'); assert code and 'hash' in err.lower() and not (d / 'alpha.py').exists(), err
    code, err, d = install(row('alpha', alpha)); assert code == 0 and not (d / 'beta.py').exists(), err; assert L['differences'](dict(alpha=dict(version='1.0', file='alpha-1.0-py3-none-any.whl'), beta=dict(version='1.0', file='beta-1.0-py3-none-any.whl')), [str(d)]) == ['not installed: beta']   # not brought along in silence: found afterwards
    for apart in (True, False): code, err, d = install(row('gamma', old), apart=apart); assert code == 0 and 'fourteen' in (d / 'gamma.py').read_text(), err   # also where pip would like a newer file better, as on GitHub
    if int(platform.mac_ver()[0].split('.')[0]) > 14: code, err, d = install('gamma==1.0', flags=['--no-deps']); assert code == 0 and 'newer' in (d / 'gamma.py').read_text(), err   # without the list it would be the newer one
    code, err, _ = install(row('gamma', new), apart=True); assert code, 'a file for macOS 15 was installed for macOS 14'
    print('ok   the real pip (%s), called as in runtime.command: a wrong hash or a line without one installs nothing, nothing is brought along, and the file for macOS 14 is taken' % subprocess.run([*pip, '--version'], capture_output=True, text=True).stdout.split()[1])

    # ---- renewing, with a stand-in for PyPI
    class Shelf(L['Index']):
        def __init__(self, **more): super().__init__(); self.more = more
        def versions(self, n): return {L['Version'](v): {} for v in ([self.pins[n]] if n in self.pins else []) + self.more.get(n.replace('-', '_'), [])}
        def about(self, n, v): p = {**app, **tools}[n]; v = str(v); return dict(version=v, file=p['file'].replace(p['version'], v), sha256=p['sha256'] if v == p['version'] else hashlib.sha256((n + v).encode()).hexdigest(), licence=p['licence'], wants=[L['Requirement'](x) for x in p['needs']], notices=[dict(id='MADE-UP-1', aliases=[], fixed_in=['9'], summary='Bad.')] if (n, v) == ('idna', '99.0') else [])
        pins = {n: p['version'] for n, p in {**app, **tools}.items()}
    d = t / 'renew'; d.mkdir(); [shutil.copy(PACK / f, d) for f in (*FILES, 'runtime-requirements.txt')]; go = lambda *a, **k: L['renew'](list(a), Shelf(**k), d)
    assert go(idna=['99.0']) == [] and {f: (d / f).read_text() for f in FILES} == raw, 'renewing without a change changed something'
    said = go('--raise', 'idna', idna=['99.0'], certifi=['9999.1']); assert said == ['idna: %s -> 99.0' % app['idna']['version'], 'SECURITY NOTICE idna 99.0: MADE-UP-1, fixed in 9. Bad.'], said
    said = go('--newest', idna=['99.0'], certifi=['9999.1'], pypdf=['99.0']); assert said[0] == 'certifi: %s -> 9999.1' % app['certifi']['version'] and not [s for s in said if 'pypdf' in s] and len(said) == 2, said   # a direct package changes only by hand
    I = L['Index'](); page = dict(files=[dict(filename='alpha-1.0-py3-none-any.whl', url='https://files.pythonhosted.org/alpha', hashes=dict(sha256=alpha), yanked=False, **{'core-metadata': dict(sha256=hashlib.sha256(b'Name: alpha\nVersion: 1.0\n').hexdigest())}), dict(filename='alpha-2.0-py3-none-any.whl', url='x', hashes=dict(sha256=beta), yanked='broken')])
    def answers(url, kind=''): return json.dumps(page).encode() if '/simple/' in url else b'Name: alpha\nVersion: 1.0\n' if url.endswith('.metadata') else json.dumps(dict(urls=[dict(filename='alpha-1.0-py3-none-any.whl', digests=dict(sha256=told))])).encode()
    real, told = L['ask'], alpha; L['Index'].versions.__globals__['ask'] = answers; one = L['Version']('1.0'); assert list(I.versions('alpha')) == [one] and I.about('alpha', one)['sha256'] == alpha   # 2.0 was withdrawn
    told = beta; I.known.clear(); refused(lambda: I.about('alpha', one), 'two hashes'); told = alpha; page['files'][0]['core-metadata']['sha256'] = beta; I.pages.clear(); refused(lambda: I.about('alpha', one), 'does not match its hash')
    refused(lambda: real('https://example.com/simple/x/'), 'example.com')
    print('ok   renewing keeps what fits, raises only what was named, names every change and security notice, and stops when PyPI contradicts itself')

    # ---- the bill of materials comes from the lists
    B = runpy.run_path(str(PACK / 'sbom.py')); parts = {c['name']: c for c in B['packages']()}; assert {n for n in parts if n != 'pip' and 'CPython' not in n} == set(app) and all(parts[n]['hashes'] == [dict(alg='SHA-256', content=p['sha256'])] and parts[n]['version'] == p['version'] and parts[n]['licenses'] for n, p in app.items())
    python = next(c for n, c in parts.items() if 'CPython' in n); assert python['hashes'][0]['content'] in script and python['version'] == '3.12.16'
    r = subprocess.run([sys.executable, '-I', str(PACK / 'lock.py'), 'licences'], capture_output=True, text=True); assert len(r.stdout.splitlines()) == len(app) and 'pillow==%s\t' % app['pillow']['version'] in r.stdout, r
    print('ok   the bill of materials and the list of licences are made from the lists, with the SHA-256 of each file')
print('PASS the lists of Python packages')

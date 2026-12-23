"""package/sources.py and its place in release.yml: the source archives come from fixed addresses with a fixed SHA-256, and anything else ends the run
before something is published. No network: a stand-in answers instead of curl."""
import contextlib, hashlib, io, json, pathlib, re, runpy, subprocess, tempfile
ROOT = pathlib.Path(__file__).resolve().parents[1]; S = runpy.run_path(str(ROOT / 'package/sources.py')); fetch, REAL = S['fetch'], S['ARCHIVES']
good = {'a.tgz': b'source a', 'b.tgz': b'source b'}
LIST = {n: (hashlib.sha256(b).hexdigest(), 99, ('https://one/' + n, 'https://two/' + n)) for n, b in good.items()}


def run(answers):
    """answers: {address: content or None (no answer)}; returns (files, asked, message)"""
    asked = []
    def get(url, to, size): asked.append(url); b = answers.get(url); return b is not None and (to.write_bytes(b), True)[1]
    with tempfile.TemporaryDirectory() as tmp:
        try:
            with contextlib.redirect_stdout(io.StringIO()): fetch(pathlib.Path(tmp) / 'release', LIST, get)
            said = ''
        except SystemExit as e: said = str(e)
        return {p.name: p.read_bytes() for p in (pathlib.Path(tmp) / 'release').iterdir()}, asked, said


one = {'https://one/' + n: b for n, b in good.items()}; two = {'https://two/' + n: b for n, b in good.items()}
assert run(one) == (good, list(one), ''), 'the normal case'
assert run(two) == (good, ['https://one/a.tgz', 'https://two/a.tgz', 'https://one/b.tgz', 'https://two/b.tgz'], ''), 'the second address'
files, asked, said = run({**two, 'https://one/a.tgz': b'other'}); assert not files and asked == ['https://one/a.tgz'] and 'not the expected file' in said, 'a different file must end the run, not lead to the second address'
files, asked, said = run({**one, 'https://one/b.tgz': None}); assert not files and 'b.tgz: no address answered' in said, 'one missing: nothing may be left'
files, asked, said = run({**one, 'https://one/b.tgz': b''}); assert not files and 'not the expected file' in said, 'an empty answer'
files, asked, said = run({'https://one/a.tgz': b'source a', 'https://two/b.tgz': b'wrong'}); assert not files and 'not the expected file' in said, 'the second address is checked too'

# The real list belongs to what is in the app, and the workflow uses it before anything is published.
index = json.loads((ROOT / 'licences/index.json').read_text())
assert set(REAL) == {'libiconv-%s.tar.gz' % index['parts']['lxml/libiconv']['version'], 'lxml-%s.tar.gz' % index['packages']['lxml']['version']}, 'the archives are not those of the versions in the app'
for name, (sha, size, addresses) in REAL.items():
    assert re.fullmatch('[0-9a-f]{64}', sha) and size > 10**6 and len(addresses) == 2 and all(a.startswith('https://') and a.endswith('/' + name) for a in addresses) and len({a.split('/')[2] for a in addresses}) == 2, name
    assert name in (ROOT / 'THIRD_PARTY_NOTICES.md').read_text(), 'the notice does not name ' + name
flow = (ROOT / '.github/workflows/release.yml').read_text(); build, publish = flow.split('\n  publish:\n'); publish, verify = publish.split('\n  verify:\n')
step = build.index('run: python3 -I package/sources.py release\n'); assert step < build.index('package/runtime.command') < build.index('SHA256SUMS.txt') < build.index('actions/upload-artifact@') and 'sources.py' not in publish
assert not re.search(r'sources\.py[^\n]*(\|\||;|&)', build) and 'continue-on-error' not in flow, 'an error of this step is ignored'
sums = re.search(r'shasum -a 256 "\$DMG" ([^>]*)> SHA256SUMS\.txt && shasum -a 256 -c SHA256SUMS\.txt', build); assert sums and all(n in sums[1].split() for n in REAL), 'the checksum file does not name both'
assert re.search(r'cd release; shasum -a 256 -c SHA256SUMS\.txt', publish), 'the checksums are not checked again before publishing'
# From outside, without signing in: both are downloaded, and each needs its own line in the checksum file. The step's own two loops are run here.
loops = [l.strip() for l in verify.split('\n') if l.strip().startswith('for f in "$DMG"')]; assert len(loops) == 2 and all(n in l for n in REAL for l in loops) and 'SHA256SUMS.txt; do' in loops[0], loops
with tempfile.TemporaryDirectory() as tmp:
    tmp = pathlib.Path(tmp); names = ['x.dmg', *REAL]
    for n in names: (tmp / n).write_text(n)
    def check(listed):
        (tmp / 'SHA256SUMS.txt').write_text(''.join('%s  %s\n' % (hashlib.sha256(n.encode()).hexdigest(), n) for n in listed))
        return subprocess.run(['/bin/bash', '-c', 'set -euo pipefail\n' + loops[1]], cwd=tmp, env={'DMG': 'x.dmg', 'PATH': '/usr/bin:/bin'}, capture_output=True).returncode
    assert check(names) == 0
    for n in names: assert check([m for m in names if m != n]), 'a file without a checksum passes: ' + n
    for n in names: (tmp / n).write_text('other'); assert check(names), 'a changed file passes: ' + n; (tmp / n).write_text(n)
print('PASS sources: fixed files only, second address only without an answer, nothing left after an error, and the release page gets both')

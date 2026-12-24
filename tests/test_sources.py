"""package/sources.py and its place in release.yml: the source archives come from fixed addresses with a fixed SHA-256, and anything else ends the run
before something is published. No network: a stand-in answers instead of curl."""
import contextlib, hashlib, io, json, pathlib, re, runpy, subprocess, sys, tempfile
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
# The whole step, with stand-ins for GitHub, the disk image and the pauses. Only a wrong answer may take a public release back: at 0.16.3 a refused question
# (403, asked without signing in) did, although every file was right. The files themselves are always fetched without the token.
def block(text, name):
    part = text.split('- name: ' + name)[1].split('\n      - ')[0]; body = part.split('run: |\n')[1].split('\n'); return part, '\n'.join(l[10:] for l in body if not l or l.startswith(' ' * 10))
part, script = block(verify, 'Download the public files without signing in and check them'); back, _ = block(verify, 'Withdraw the release')
assert re.search(r"\n        if: failure\(\) && steps\.public\.outputs\.wrong == 'yes'\n", back) and '\n        id: public\n' in part, 'something else than a wrong answer takes the release back'
FAKE = '''#!%s -I
import json, os, pathlib, sys
here = pathlib.Path(os.environ['PLAN']); plan = json.loads(here.read_text()); me = pathlib.Path(sys.argv[0]).name; a = sys.argv[1:]
def log(*w):
    with open(here.parent / 'log', 'a') as f: f.write(json.dumps([me, *w]) + '\\n')
def turn(key):   # the next answer for this address; the last one stays
    left = plan['answers'][key]; now = left[0]
    if len(left) > 1: left.pop(0); here.write_text(json.dumps(plan))
    return now
log(*a)
if me == 'curl':
    url = a[-1]; key = url.rsplit('/', 1)[1] if 'api.github.com' not in url else 'anonymous'; code, body = turn(key); pathlib.Path(a[a.index('-o') + 1]).write_text(body); print(code or '000', end=''); sys.exit(0 if code else 28)
if me == 'gh':
    code, body = turn('token')
    if code != 200: sys.exit('gh: refused (HTTP %%d)' %% code)
    print(body)
if me == 'hdiutil':
    if a[0] == 'verify' and plan.get('damaged'): sys.exit(1)
    if a[0] == 'attach':
        if turn('attach') != 'ok': sys.exit(1)
        c = pathlib.Path(a[a.index('-mountpoint') + 1], 'DENBOX AI.app/Contents'); c.mkdir(parents=True, exist_ok=True)
        c.joinpath('Info.plist').write_text('<?xml version="1.0"?><plist version="1.0"><dict><key>CFBundleShortVersionString</key><string>%%s</string></dict></plist>' %% plan.get('inside', '9.9.9'))
if me == 'codesign' and plan.get('unsigned'): sys.exit(1)
''' % sys.executable
def public(**change):
    """runs the step; returns (exit code, taken back?, pauses in seconds, calls, output)"""
    with tempfile.TemporaryDirectory() as tmp:
        tmp = pathlib.Path(tmp).resolve(); (tmp / 'bin').mkdir(); (tmp / 'out').write_text(''); files = {n: 'the file ' + n for n in ('x.dmg', *REAL)}
        for n in ('curl', 'gh', 'hdiutil', 'codesign', 'sleep'): (tmp / 'bin' / n).write_text(FAKE); (tmp / 'bin' / n).chmod(0o755)
        files['SHA256SUMS.txt'] = ''.join('%s  %s\n' % (hashlib.sha256(b.encode()).hexdigest(), n) for n, b in files.items()); right = json.dumps(dict(tag_name='v9.9.9-rc1', draft=False, prerelease=True, html_url='https://page'))
        answers = {**{n: [[200, b]] for n, b in files.items()}, 'anonymous': [[200, right]], 'token': [[200, right]], 'attach': ['ok']}
        for k, v in change.pop('answers', {}).items(): answers[k] = [[c, b.replace('RIGHT', right) if b is not None else answers[k][0][1]] for c, b in v] if k != 'attach' else v
        (tmp / 'plan').write_text(json.dumps(dict(change, answers=answers)))
        env = dict(PATH='%s/bin:/usr/bin:/bin:/usr/sbin' % tmp, PLAN=str(tmp / 'plan'), DMG='x.dmg', CHANNEL='preview', REPO='o/r', TAG='v9.9.9-rc1', GH_TOKEN='the-token', GITHUB_OUTPUT=str(tmp / 'out'), RUNNER_TEMP=str(tmp), HOME=str(tmp))
        r = subprocess.run(['/bin/bash', '--noprofile', '--norc', '-eo', 'pipefail', '-c', script], cwd=tmp, env=env, capture_output=True, text=True, timeout=100)
        calls = [json.loads(l) for l in (tmp / 'log').read_text().split('\n') if l]
        return r.returncode, 'wrong=yes' in (tmp / 'out').read_text(), sum(int(c[1]) for c in calls if c[0] == 'sleep'), calls, r.stdout + r.stderr
NOT, ASK = [404, 'Not Found'], lambda **k: json.dumps(dict(dict(tag_name='v9.9.9-rc1', draft=False, prerelease=True, html_url='https://page'), **k))
def right(what, pause, **change):
    code, taken, slept, calls, out = public(**change); assert (code, taken) == (0, False) and pause(slept), (what, code, taken, slept, out)
    files = [c for c in calls if c[0] == 'curl']; assert files and not [c for c in files if 'the-token' in ' '.join(c) or re.search('authorization|--header|-H|-u|netrc', ' '.join(c), re.I)], (what, 'the files are not fetched as a stranger')
    return calls
calls = right('the normal case', lambda s: s == 0); assert 'gh' not in [c[0] for c in calls]
right('the addresses answer 404 at first', lambda s: 0 < s < 300, answers={'x.dmg': [NOT, NOT, NOT, [200, None]]})
right('no answer once', lambda s: 0 < s, answers={'lxml-6.2.1.tar.gz': [[0, ''], [503, ''], [200, None]]})
for no in (403, 429): calls = right('refused without signing in', lambda s: s < 200, answers={'anonymous': [[no, 'rate limit']]}); assert [c for c in calls if c[0] == 'gh'] == [['gh', 'api', 'repos/o/r/releases/tags/v9.9.9-rc1']]
right('refused both ways, then answered', lambda s: 0 < s, answers={'anonymous': [[403, '']], 'token': [[403, ''], [502, ''], [200, 'RIGHT']]})
right('an old answer at first', lambda s: 0 < s, answers={'anonymous': [[200, ASK(draft=True)], [404, ''], [200, 'RIGHT']]})
right('the image is busy once', lambda s: 0 < s, answers={'attach': ['busy', 'ok']})
stays = {'a file never answers': dict(answers={'x.dmg': [[0, '']]}), 'a file is refused': dict(answers={'SHA256SUMS.txt': [[403, '']]}), 'GitHub is down': dict(answers={'x.dmg': [[503, '']]}), 'the question is refused both ways': dict(answers={'anonymous': [[403, '']], 'token': [[403, '']]}),
  'the question gets no answer': dict(answers={'anonymous': [[0, '']]}), 'an answer nobody can read': dict(answers={'anonymous': [[200, '<html>']]}), 'the image cannot be opened here': dict(answers={'attach': ['busy']})}
for what, change in stays.items():
    code, taken, slept, _, out = public(**change); assert code and not taken and slept > 20 and 'stays public' in out, (what, code, taken, slept, out)
gone = {'a file is not public after five minutes': dict(answers={'x.dmg': [NOT]}), 'another file': dict(answers={'x.dmg': [[200, 'other']]}), 'no checksum': dict(answers={'SHA256SUMS.txt': [[200, '']]}), 'still a draft': dict(answers={'anonymous': [[200, ASK(draft=True)]]}),
  'not marked as a preview': dict(answers={'anonymous': [[200, ASK(prerelease=False)]]}), 'another tag': dict(answers={'anonymous': [[200, ASK(tag_name='v1.0.0')]]}), 'wrong, asked with the token': dict(answers={'anonymous': [[403, '']], 'token': [[200, ASK(draft=True)]]}),
  'no such release': dict(answers={'anonymous': [[404, '']]}), 'a damaged image': dict(damaged=1), 'another version inside': dict(inside='9.9.8'), 'the signature does not fit': dict(unsigned=1)}
for what, change in gone.items():
    code, taken, slept, _, out = public(**change); assert code and taken and 'stays public' not in out, (what, code, taken, slept, out)
    if 'five minutes' in what: assert 290 <= slept <= 330, slept
print('PASS sources: fixed files only, second address only without an answer, nothing left after an error, the release page gets both, and only a wrong answer (%d ways) takes a public release back, not a missing one (%d)' % (len(gone), len(stays)))

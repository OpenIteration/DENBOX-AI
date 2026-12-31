"""The rules for .github/workflows, tested on the real files and on copies with one thing spoiled. Reads files only, no network.
Read-only permissions, no secret where a pull request can reach it, one run per branch, no run for each worker's branch, nothing paid,
pinned actions, time limits. And check.yml still runs everything, skips only documents no test reads, and shows what failed."""
import hashlib, json, os, pathlib, re, runpy, subprocess, sys, tempfile
ROOT = pathlib.Path(__file__).resolve().parents[1]; FOLDER = ROOT / '.github/workflows'

# ---- YAML, only what workflows need. What it does not know is an error, so nothing can hide behind it.
def scalar(t):
    t = t.strip()
    if t[:1] == '[':
        assert t[-1] == ']' and not re.search(r'[\[\]{}]', re.sub(r"'[^']*'|\"[^\"]*\"", '', t[1:-1])), 'list: ' + t
        return [scalar(x) for x in re.findall(r"'[^']*'|\"[^\"]*\"|[^,]+", t[1:-1]) if x.strip()]
    if t == '{}': return {}
    if t[:1] in ("'", '"'):
        assert len(t) > 1 and t[-1] == t[0] and t[0] not in t[1:-1] and '\\' not in t, 'quotes: ' + t
        return t[1:-1]
    assert t[:1] not in tuple('{&*!|>%@`') and t[:3] not in ('---', '...') and ': ' not in t, 'not supported: ' + t
    return {'true': True, 'false': False, '': None, 'null': None, '~': None}.get(t, int(t) if re.fullmatch(r'\d+', t) else t)
def yaml(text):
    assert '\t' not in text, 'a tab'
    rows = []; lines = text.split('\n'); n = 0
    indent = lambda l: len(l) - len(l.lstrip())
    while n < len(lines):
        line = lines[n]; n += 1
        bare = re.sub(r'''^((?:[^'"#]|'[^']*'|"[^"]*"|(?<! )#)*?)(?:(?<= )|^)#.*''', r'\1', line).rstrip()
        if not bare: continue
        block = re.search(r'(?:^|[ :])([|>])[-+]?$', bare)
        if block:
            body = []
            while n < len(lines) and (not lines[n].strip() or indent(lines[n]) > indent(bare)): body.append(lines[n]); n += 1
            deep = min(indent(l) for l in body if l.strip())
            rows.append((indent(bare), bare[:block.start(1)].strip(), '\n'.join(l[deep:] for l in body).rstrip('\n') + '\n'))
        else: rows.append((indent(bare), bare.strip(), None))
    def node(i, deep):
        out = None
        while i < len(rows) and rows[i][0] == deep:
            _, t, block = rows[i]
            if t == '-' or t.startswith('- '):
                assert out is None or isinstance(out, list), 'list and names mixed: ' + t
                out = out if out is not None else []; rest = t[1:].strip()
                if re.match(r'''[\w-]+:( |$)''', rest):
                    rows[i] = (deep + len(t) - len(rest), rest, block); v, i = node(i, rows[i][0]); out.append(v); continue
                assert rest and block is None, 'list: ' + t; out.append(scalar(rest)); i += 1; continue
            m = re.match(r'''("[^"]+"|'[^']+'|[\w./-]+):(?: +(.*))?$''', t); assert m, 'not supported: ' + t
            if isinstance(out, list): break      # a list may stand as far left as its name
            out = {} if out is None else out; k = m[1].strip('\'"'); assert k not in out, 'twice: ' + k
            i += 1
            if block is not None: out[k] = block
            elif m[2]: out[k] = scalar(m[2])
            elif i < len(rows) and (rows[i][0] > deep or rows[i][0] == deep and rows[i][1].startswith('- ')): out[k], i = node(i, rows[i][0])
            else: out[k] = None
        assert i >= len(rows) or rows[i][0] < deep or isinstance(out, list) and rows[i][0] == deep, 'indentation: ' + rows[i][1]
        return out, i
    whole, end = node(0, 0); assert end == len(rows), 'not supported: ' + rows[end][1]
    return whole

# ---- the rules
FREE = re.compile(r'(ubuntu|macos|windows)-[\d.]+|(ubuntu|macos|windows)-latest')     # the larger ones, which cost money even here, have a longer name
def texts(x):
    if isinstance(x, dict):
        for k, v in x.items(): yield str(k); yield from texts(v)
    elif isinstance(x, list):
        for v in x: yield from texts(v)
    elif x is not None: yield str(x)
def problems(w):
    on, out = w.get('on'), []
    on = on if isinstance(on, dict) else dict.fromkeys(on if isinstance(on, list) else [on]); jobs = w['jobs']; push = on.get('push') or {}
    if set(on) - {'push', 'pull_request', 'workflow_dispatch'}: out.append('starts on ' + ', '.join(sorted(set(on) - {'push', 'pull_request', 'workflow_dispatch'})))
    if 'push' in on and not push.get('tags') and push.get('branches') != ['main'] or push.get('tags') and 'branches' in push: out.append('starts for every worker branch')
    if [b for b in push.get('branches', []) if '*' in b]: out.append('starts for every worker branch')
    released = 'pull_request' not in on and 'branches' not in push      # started by a person or by a version tag
    for where, p in [('the workflow', w.get('permissions', 'missing')), *[('job ' + n, j['permissions']) for n, j in jobs.items() if 'permissions' in j]]:
        if not isinstance(p, dict): out.append('permissions of %s: %s' % (where, p))
        elif [v for v in p.values() if v not in ('read', 'none')] and not (released and where != 'the workflow' and p == {'contents': 'write'}): out.append('permissions of %s: %s' % (where, p))
    c = w.get('concurrency'); group, cancel = (c.get('group', ''), c.get('cancel-in-progress')) if isinstance(c, dict) else (c or '', None)
    if not re.search(r'\$\{\{[^}]*github\.ref(_name)?\b', group) or not group.startswith(str(w.get('name'))): out.append('two runs of one branch at the same time')
    if 'head_ref' in group: out.append('a foreign branch of the same name could cancel this run')
    if not released and cancel is not True: out.append('older runs are not cancelled')
    if 'pull_request' in on and [t for t in texts(w) if re.search(r'\bsecrets\b|github\.token|github\[|GITHUB_TOKEN|toJSON\(\s*github\s*\)', t, re.I)]: out.append('a secret within reach of a pull request')
    if [j for j in jobs.values() if 'secrets' in j]: out.append('secrets handed on')
    for name, j in jobs.items():
        if not isinstance(j.get('timeout-minutes'), int) or j['timeout-minutes'] > 120: out.append('no time limit: ' + name)
        if not isinstance(j.get('runs-on'), str) or not FREE.fullmatch(j['runs-on']): out.append('runner that is not free: %s' % j.get('runs-on'))
        for s in [j, *j.get('steps', [])]:
            uses = s.get('uses')
            if 'build.command' in (s.get('run') or '') and not any((x.get('env') or {}).get('DENBOX_PARTIAL_OK') == '1' for x in (w, j, s)):
                out.append('a build that stops where a test can only check a part: ' + name)
            if uses and not re.fullmatch(r'actions/[\w-]+@[0-9a-f]{40}', uses): out.append('not pinned, or not from GitHub: ' + uses)
            if uses and uses.startswith('actions/checkout@') and (s.get('with') or {}).get('persist-credentials') is not False: out.append('checkout keeps the token')
            if re.search(r'\$\{\{[^}]*(github\.event|head_ref|inputs)\b', s.get('run') or ''): out.append('text from outside becomes part of a command')
    return out

def starts(paths, changed):
    """Whether GitHub starts the workflow: for each file the last pattern that fits decides."""
    fits = lambda p, f: re.fullmatch(''.join({'**': '.*', '*': '[^/]*'}.get(x, re.escape(x)) for x in re.split(r'(\*\*|\*)', p)), f)
    def one(f):
        yes = False
        for p in paths: yes = yes if not fits(p.lstrip('!'), f) else p[0] != '!'
        return yes
    return any(map(one, changed))

files = {f.name: f.read_text('utf-8') for f in sorted(FOLDER.iterdir())}; assert set(files) >= {'check.yml', 'build.yml', 'release.yml'} and all(f.endswith('.yml') for f in files)
for name, text in files.items(): assert problems(yaml(text)) == [], (name, problems(yaml(text)))

# ---- each rule finds what it is for
check, release, spoiled = files['check.yml'], files['release.yml'], []
def bad(text, old, new, *expect):
    assert text.count(old) >= 1, old; found = problems(yaml(text.replace(old, new, 1)))
    assert len(found) == len(expect) and all(any(f.startswith(e) for f in found) for e in expect), (new, found)
    spoiled.append(new)
bad(check, 'contents: read', 'contents: write', 'permissions of the workflow')
bad(check, 'permissions:\n  contents: read', 'permissions: write-all', 'permissions of the workflow: write-all')
bad(check, 'permissions:\n  contents: read\n', '', 'permissions of the workflow: missing')
bad(check, '    runs-on:', '    permissions:\n      pull-requests: write\n    runs-on:', 'permissions of job check')
bad(check, 'cancel-in-progress: true', 'cancel-in-progress: false', 'older runs are not cancelled')
bad(check, 'concurrency:\n  group: check-${{ github.ref }}\n  cancel-in-progress: true\n', '', 'older runs are not cancelled', 'two runs of one branch')
bad(check, 'github.ref }}', 'github.run_id }}', 'two runs of one branch')
bad(check, 'github.ref }}', 'github.head_ref || github.ref }}', 'a foreign branch')
bad(check, 'DENBOX_PY: ${{ env.pythonLocation }}', 'KEY: ${{ secrets.SIGNING_KEY }}\n          DENBOX_PY: ${{ env.pythonLocation }}', 'a secret within reach')
bad(check, 'DENBOX_PY: ${{ env.pythonLocation }}', "KEY: ${{ secrets['SIGNING_KEY'] }}\n          DENBOX_PY: ${{ env.pythonLocation }}", 'a secret within reach')
bad(check, 'DENBOX_PY: ${{ env.pythonLocation }}', 'GH_TOKEN: ${{ github.token }}\n          DENBOX_PY: ${{ env.pythonLocation }}', 'a secret within reach')
bad(check, '  pull_request:', '  pull_request_target:', 'starts on pull_request_target')
bad(check, '    branches: [main]\n', "    branches: ['**']\n", 'starts for every worker branch', 'starts for every worker branch')
bad(check, '    branches: [main]\n', '', 'starts for every worker branch')
bad(check, '    timeout-minutes: 90\n', '', 'no time limit')
bad(check, 'runs-on: macos-15', 'runs-on: macos-15-xlarge', 'runner that is not free')
bad(check, 'runs-on: macos-15', 'runs-on: [self-hosted, macOS]', 'runner that is not free')
bad(check, '@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1', '@v7', 'not pinned')
bad(check, 'persist-credentials: false', 'fetch-depth: 1', 'checkout keeps the token')
bad(check, 'set +e', 'echo "${{ github.event.pull_request.title }}"', 'text from outside')
bad(release, 'permissions:\n  contents: read', 'permissions:\n  contents: write', 'permissions of the workflow')
bad(release, "    tags: ['v[0-9]+.[0-9]+.[0-9]+', 'v[0-9]+.[0-9]+.[0-9]+-*']\n", '    branches: [main]\n', 'permissions of job publish', 'permissions of job verify', 'older runs are not cancelled')
for text in (release, files['build.yml']): bad(text, 'DENBOX_PARTIAL_OK: "1"\n', '\n', 'a build that stops where a test can only check a part')
for odd in ('a: &x 1', 'a: *x', 'a: 1\na: 2', 'a:\n  b: 1\n c: 2', 'a: {b: 1}', '\ta: 1', 'a: b: c', '- a\nb: 1'):
    try: yaml(odd)
    except AssertionError: continue
    raise SystemExit('read without understanding it: ' + odd)

# ---- release.yml: who signed the app is read from an answer that says it. codesign names no authority with less than -dvv.
def told(text):
    steps = [s.get('run', '') for j in yaml(text)['jobs'].values() for s in j.get('steps', [])]; asked = [l for r in steps for l in r.splitlines() if re.search(r'\bcodesign\b.*> "\$RUNNER_TEMP/codesign\.txt"', l)]
    assert any("grep -q '^Authority=Developer ID Application' \"$RUNNER_TEMP/codesign.txt\"" in r for r in steps) and len(asked) == 1, asked
    return bool(re.search(r'\bcodesign -d(?:vv+|v* --verbose=[2-9]) ', asked[0]))
assert told(release) and not told(release.replace('codesign -dvv ', 'codesign -dv '))

# ---- check.yml: everything is run, and only documents that no test reads start nothing
w = yaml(check); on, steps = w['on'], w['jobs']['check']['steps']; paths = on['push']['paths']
assert set(on) == {'push', 'pull_request', 'workflow_dispatch'} and paths == on['pull_request']['paths'] and set(on['pull_request']) == {'paths'} and list(w['jobs']) == ['check']
run = next(s for s in steps if 'check.command' in s.get('run', '')); assert 'if' not in run and not [x for x in (w['jobs']['check'], *steps) if 'continue-on-error' in x] and 'if' not in w['jobs']['check']
assert [s['if'] for s in steps if 'if' in s] == ['failure()'] and steps[-1]['if'] == 'failure()'
assert not starts(paths, ['shared/records/README.md', '.engineering/DEXTER.md'])
for f in ('studio.py', 'check.command', 'tests/test_store.py', 'shared/visual/states.json', 'vendor/llama.license', 'package/runtime-requirements.txt', '.github/workflows/check.yml', 'q4run'): assert starts(paths, ['README.md', f]) and starts(paths, [f]), f
read = {f for t in [*ROOT.glob('*.py'), *ROOT.glob('tests/*.py'), *ROOT.glob('shared/**/*.py')] for f in re.findall(r'''(?:/ ?|\()['"]([\w./-]+\.md)['"]''', t.read_text('utf-8')) if (ROOT / f).is_file() and f != 'README.md'}
assert read >= {'docs/DEPENDENCIES.md', 'docs/MODEL_COMPATIBILITY.md', 'docs/PERFLIMITER.md', 'THIRD_PARTY_NOTICES.md'} and all(starts(paths, [f]) for f in read), sorted(f for f in read if not starts(paths, [f]))
# and the documents that the help quotes (test_help.py) or that test_characters.py reads
read = set(re.findall(r'"file": "([^"]+\.md)"', (ROOT / 'help.json').read_text('utf-8'))) | {'README.md', 'docs/RELEASE-0.17.0.md', 'docs/RELEASE-0.17.1.md', 'docs/RELEASE-0.18.1.md', 'docs/RELEASE-0.19.0.md', 'docs/RELEASE-0.19.1.md', 'docs/RELEASE-0.20.0.md', 'docs/RELEASE-0.21.0.md', 'docs/RELEASE-0.22.0.md', 'docs/RELEASE-0.23.0.md', 'docs/RELEASE-0.23.1.md'}
assert len(read) > 5 and all(starts(paths, [f]) for f in read), sorted(f for f in read if not starts(paths, [f]))

# ---- release.yml: the engine in the finished image answers with a real, pinned model before anything is handed to the job that publishes
jobs = yaml(release)['jobs']; steps = jobs['build']['steps']; at = lambda word: next(i for i, s in enumerate(steps) if word in s.get('run', '') + s.get('uses', ''))
asked = steps[at('engine_answer.py')]; assert at('package/build.command') < at('engine_answer.py') < at('actions/upload-artifact@') and 'if' not in asked and not [s for s in steps if 'continue-on-error' in s] and 'build' in jobs['publish']['needs']
assert asked['run'].startswith('set -o pipefail') and '"dist/DENBOX-AI-$VERSION-macOS-arm64.dmg"' in asked['run'] and 'answer.log' in steps[at('BUILD_VERIFICATION.md')]['run']
MODEL = runpy.run_path(str(ROOT / '.engineering/tests/package/engine_answer.py'))['MODEL']; (sha, size, urls), = MODEL.values()
assert re.fullmatch('[0-9a-f]{64}', sha) and size > 1e9 and all(re.match(r'https://huggingface\.co/[\w.-]+/[\w.-]+/resolve/[0-9a-f]{40}/', u) for u in urls) and all(k in asked['run'] for k in MODEL)

# ---- a stand-in server of a test does not look up the name of this Mac when it starts: that took 35 s each time on GitHub, 15 minutes for test_gguf.py
slow = [str(f.relative_to(ROOT)) for d in ('tests', '.engineering', 'shared') for f in (ROOT / d).rglob('*.py') if re.search(r'HTTPServer\(', t := f.read_text('utf-8')) and 'getfqdn = str' not in t]; assert not slow, slow

# ---- the step itself, run with a made-up check.command: the exit code stays, the failing test and its own output are named
with tempfile.TemporaryDirectory() as t:
    t = pathlib.Path(t); (t / 'step.sh').write_text(run['run']); (t / 'temp').mkdir()
    (t / 'good.py').write_text('print("PASS good one")'); (t / 'bad.py').write_text('print("100% sure: this broke")\nfor i in range(60): print("line", i)\nraise SystemExit(3)')
    def step(second):
        (t / 'check.command').write_text('#!/bin/zsh\nset -eu\nP="%s"\n"$P" -I good.py\n"$P" -I %s.py\necho done\n' % (sys.executable, second))
        return subprocess.run(['/bin/bash', '-e', 'step.sh'], cwd=t, env=dict(PATH=os.environ['PATH'], RUNNER_TEMP=str(t / 'temp')), capture_output=True, text=True)
    r = step('good'); assert r.returncode == 0 and '::error' not in r.stdout and 'done' in r.stdout, r
    r = step('bad'); note = [l for l in r.stdout.split('\n') if l.startswith('::error')]
    assert r.returncode == 3 and len(note) == 1 and note[0].startswith('::error title=check.command failed at bad.py (exit 3)::line 20%0A') and note[0].endswith('line 59%0A') and 'good' not in note[0], (r.returncode, note, r.stderr)
    (t / 'bad.py').write_text('raise SystemExit("100% sure: this broke")'); r = step('bad'); assert r.returncode == 1 and '::error title=check.command failed at bad.py (exit 1)::100%25 sure: this broke%0A\n' in r.stdout, r
    assert '+./check.command:5> ' in (t / 'temp/check.log').read_text()
    # A test in which macOS refused to read pictures: tried three times, the others still run, and in the end it is neither a pass nor called a failure of that test. A real failure stays one.
    real = (ROOT / 'check.command').read_text(); a = real.index('REFUSED=()\n'); b = real.index('\n}\n', a) + 3; ending = re.search(r'(?m)^if \(\( \$#REFUSED .*\n', real)[0]
    def pictures(body):
        (t / 'count').write_text(''); (t / 'eye.py').write_text("n = len(open('count').read()); open('count', 'a').write('x')\n" + body)
        (t / 'check.command').write_text('#!/bin/zsh\nset -eu\nP="%s"\nsleep() { echo "pause $1" }\n%svision eye.py\n"$P" -I good.py\n%secho done\n' % (sys.executable, real[a:b], ending))
        r = subprocess.run(['/bin/bash', '-e', 'step.sh'], cwd=t, env=dict(PATH=os.environ['PATH'], RUNNER_TEMP=str(t / 'temp')), capture_output=True, text=True); return r, len((t / 'count').read_text()), [l for l in r.stdout.split('\n') if l.startswith('::error')]
    r, n, note = pictures('raise SystemExit(75)'); assert r.returncode == 75 and n == 3 and r.stdout.count('\npause 20') == 2 and 'PASS good one' in r.stdout and 'done' not in r.stdout.split('\n') and len(note) == 1 and 'failed' not in note[0] and 'macOS refused to read pictures (exit 75)::NOT CHECKED' in note[0] and '1 of the tests (eye.py)' in note[0], (r, n)
    r, n, note = pictures('raise SystemExit(75 if n == 0 else 0)'); assert r.returncode == 0 and n == 2 and not note and 'done' in r.stdout, (r, n)
    # ---- a built.html that bundle.py would not make from the page files now stops the run at once
    first = re.search(r"(?ms)^\"\$P\" -I - <<'PY'\n(.*?)^PY$", real)[1]; g = t / 'stale'; (g / 'tests').mkdir(parents=True); (g / 'studio.py').write_text('x = 1\n'); (g / 'release.py').write_text('x = 1\n')
    (g / 'bundle.py').write_text("def build(): return 'the page of now'\n")
    for text, stops in (('the page of now', False), ('the page of before', True)):
        (g / 'built.html').write_text(text); r = subprocess.run([sys.executable, '-I', '-c', first], cwd=g, capture_output=True, text=True); assert bool(r.returncode) == stops and ('run bundle.py first' in r.stderr) == stops, (text, r)
    # ---- a test that ran only in part is named, and is no pass unless the computer is said to be unable to do that part
    c = real.index('PARTLY=()\n'); d = real.index('\n}\n', c) + 3; said = re.findall(r'(?m)^(?:\(\( ! \$#PARTLY.*|if \(\( \$#PARTLY.*)\n', real)
    assert len(said) == 2 and all(re.search(r'(?m)^part tests/%s\.py$' % n, real) for n in ('test_video', 'test_control', 'test_targets'))
    (t / 'check.command').write_text('#!/bin/zsh\nset -eu\nP="%s"\n%spart half.py\n"$P" -I good.py\n%secho done\n' % (sys.executable, real[c:d], ''.join(said)))
    for text, unable, code in (('PASS half (PARTIAL: nothing was pressed)', '', 75), ('SKIPPED the part with a real file', '', 75), ('PASS half (PARTIAL: nothing was pressed)', '1', 0), ('PASS all of it', '', 0)):
        (t / 'half.py').write_text('print(%r)' % text); r = subprocess.run(['/bin/zsh', '-f', str(t / 'check.command')], cwd=t, capture_output=True, text=True, env=dict(PATH='/usr/bin:/bin', HOME=str(t), DENBOX_PARTIAL_OK=unable))
        assert r.returncode == code and 'PASS good one' in r.stdout and ('NOT CHECKED in full: half.py' in r.stdout) == ('PASS all' not in text), (text, unable, r.returncode, r.stdout)
    (t / 'half.py').write_text('raise SystemExit(3)'); r = subprocess.run(['/bin/zsh', '-f', str(t / 'check.command')], cwd=t, capture_output=True, text=True, env=dict(PATH='/usr/bin:/bin', HOME=str(t))); assert r.returncode == 3 and 'PASS good one' not in r.stdout, r
    for code in (1, 'a wrong reading'): r, n, note = pictures('raise SystemExit(75 if n == 0 else %r)' % code); assert r.returncode == 1 and n == 2 and 'failed at eye.py (exit 1)' in note[0] and 'good one' not in r.stdout, (r, n)
    # every test that has macOS read pictures says so by this way, and is run by it
    others = {f.name: f.read_text('utf-8') for f in (ROOT / 'tests').glob('test_*.py') if f.name not in ('test_workflows.py', 'test_refused.py')}   # the second has made-up refusals only
    users = {n for n, text in others.items() if "tests/real_vision.py'" in text}; assert users == set(re.findall(r'(?m)^vision tests/(\S+)$', real)) and len(users) == 8, users
    assert [n for n in users if "['put'](" not in others[n]] == ['test_ocr.py'], 'one of them has no ocr.py that says when macOS refuses'
    loose = [n for n, text in others.items() if re.search(r"'ocr\.py'[^\n]*(?:\n[^\n]*)?copy", text)]; assert not loose, loose
# ---- the release steps themselves, run with made-up files, a made-up history and a stand-in for gh
GH = """import hashlib, json, pathlib, re, sys
a = sys.argv[1:]; here = pathlib.Path(__file__).parent; store = here / 'assets.json'; assets = json.loads(store.read_text()) if store.exists() else {}
jq = a[a.index('--jq') + 1] if '--jq' in a else ''
if a[:2] == ['release', 'upload']:
    d = pathlib.Path(a[3]).read_bytes(); assets[a[3]] = [len(d), 'sha256:' + hashlib.sha256(d).hexdigest()]; store.write_text(json.dumps(assets))
elif a[0] == 'release': pass
elif 'PATCH' in a: (here / 'published').write_text('yes'); print('https://example.invalid/release')
elif a[1].endswith('/assets'):
    if jq == '.[].name': print('\\n'.join(assets))
    else:
        name = re.search(r'name == "([^"]*)"', jq)[1]
        if name in assets: print('1 %s uploaded' % assets[name][1] if '.id)' in jq else '%d %s uploaded' % tuple(assets[name]))
elif (here / 'draft').exists(): print('7 true' if '.draft)' in jq else '7')
"""
with tempfile.TemporaryDirectory() as t:
    t = pathlib.Path(t).resolve(); tools = t / 'tools'; tools.mkdir(); (tools / 'gh.py').write_text(GH); (tools / 'draft').touch()
    (tools / 'gh').write_text('#!/bin/sh\nexec "%s" -I "%s" "$@"\n' % (sys.executable, tools / 'gh.py')); (tools / 'stat').write_text('#!/bin/sh\nwc -c < "$3" | tr -d " "\n')   # the step runs on Linux, where stat -c %s gives the size
    for f in tools.iterdir(): f.chmod(0o755)
    env = dict(PATH='%s:%s' % (tools, os.environ['PATH']), HOME=str(t), GITHUB_OUTPUT=str(t / 'out'), GIT_CONFIG_GLOBAL='/dev/null', GIT_CONFIG_NOSYSTEM='1')
    def step(job, word, cwd, **more):
        (t / 'step.sh').write_text(next(s for s in jobs[job]['steps'] if word in s.get('run', ''))['run'])
        return subprocess.run(['/bin/bash', str(t / 'step.sh')], cwd=cwd, env=dict(env, **more), capture_output=True, text=True)
    # publish: a draft that holds only what was built is published; one with a file of another run or added by hand stays a draft
    made = t / 'made'; (made / 'release').mkdir(parents=True); (made / 'release/a.dmg').write_bytes(b'image'); (made / 'release/RELEASE_NOTES.md').write_text('notes')
    (made / 'release/SHA256SUMS.txt').write_text(hashlib.sha256(b'image').hexdigest() + '  a.dmg\n')
    more = dict(TAG='v9.9.9', CHANNEL='preview', TITLE='x', GH_REPO='o/r', GH_TOKEN='none')
    r = step('publish', 'gh release upload', made, **more); assert r.returncode == 0 and (tools / 'published').exists(), r
    (tools / 'published').unlink(); (tools / 'assets.json').write_text(json.dumps({'older build.dmg': [1, 'sha256:0']}))
    r = step('publish', 'gh release upload', made, **more); assert r.returncode == 1 and not (tools / 'published').exists() and "did not build: 'older build.dmg'" in r.stdout, r
    # validate: where README.md names what the version corrects, the tag needs the section of SECURITY.md that says it
    (tools / 'draft').unlink(); g = t / 'history'; (g / 'docs').mkdir(parents=True)
    git = lambda *a: subprocess.run(['git', '-c', 'user.name=Test', '-c', 'user.email=test@example.invalid', *a], cwd=g, env=env, check=True, capture_output=True)
    git('init', '-q'); (g / 'docs/CHANGELOG.md').write_text('## 9.9.9 (developer preview)\n'); (g / 'docs/RELEASE-9.9.9.md').write_text('notes')
    for n, (readme, security, passes) in enumerate((('has faults that v9.9.9 corrects', '## Corrected in 9.9.8', False), ('has faults that v9.9.9 corrects', '## Corrected in 9.9.9', True), ('new things only', '## Corrected in 9.9.8', True))):
        [(g / name).write_text(text + '\n') for name, text in zip(('README.md', 'SECURITY.md'), (readme, security))]; git('add', '-A'); git('commit', '-qm', str(n)); git('update-ref', 'refs/remotes/origin/main', 'HEAD'); git('tag', '-f', 'v9.9.9')
        r = step('validate', 'git merge-base', g, TAG='v9.9.9', DRY_RUN='false', REPO='o/r'); assert (r.returncode == 0) == passes and ('no \'## Corrected in 9.9.9\' section' in r.stdout) == (not passes), (readme, security, r)
    # build.command: what the checks print is kept aside; the parts that could not run are named, and a failure shows its last lines
    built = (ROOT / 'package/build.command').read_text(); a = built.index('L=$(mktemp '); b = built.index('rm -f "$L"\n', a) + 11
    for code, body in ((0, 'echo "PASS quiet"; echo "PASS half (PARTIAL: nothing was pressed)"; echo "NOT CHECKED in full: half ran only in part." >&2'), (1, 'echo "the reason" >&2; exit 75')):
        (t / 'check.command').write_text('#!/bin/sh\n%s\n' % body); (t / 'check.command').chmod(0o755)
        r = subprocess.run(['/bin/zsh', '-f', '-c', 'set -eu\n' + built[a:b] + 'echo goes on\n'], cwd=t, env=dict(env, TMPDIR=str(t)), capture_output=True, text=True)
        assert r.returncode == code, r
        if code: assert 'the reason' in r.stdout and 'nothing built' in r.stdout and 'goes on' not in r.stdout, r
        else: assert 'PARTIAL: nothing was pressed' in r.stdout and 'NOT CHECKED in full' in r.stdout and 'PASS quiet' not in r.stdout and 'goes on' in r.stdout and not list(t.glob('DenboxCheck.*')), r
    # BUILD_VERIFICATION.md repeats those lines
    assert 'grep -aE \'^NOT CHECKED|PARTIAL|SKIPPED\' "$RUNNER_TEMP/build.log"' in next(s['run'] for s in jobs['build']['steps'] if 'BUILD_VERIFICATION.md' in s.get('run', ''))
print('PASS workflows: %d files keep the rules, %d spoiled ones are refused, %d documents start the check because a test reads them, a failing test is named' % (len(files), len(spoiled), len(read)))

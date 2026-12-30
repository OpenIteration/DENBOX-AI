"""What other local AI programs can do, and what of it DENBOX AI can: checks the index of this folder and writes COVERAGE.md from it.

  python3 .engineering/coverage/audit.py            check; the exit code says whether something is missing
  python3 .engineering/coverage/audit.py --write    also write COVERAGE.md
  python3 .engineering/coverage/audit.py --row ID   one row with everything known about it

upstream.json   what the others offer, read from their source at a fixed commit: their claim, not our proof
denbox.json     what DENBOX AI can do, with files, tests, evidence and limits. `parity` names the rows of parity.json in the Windows repository, whose IDs and meanings stay
map.tsv         which of ours answers which of theirs, or why none does; the first line that fits counts
Nothing is contacted and nothing of the others is run."""
import collections, json, pathlib, re, sys

HERE = pathlib.Path(__file__).resolve().parent; REPO = HERE.parents[1]
STATUS = ('verified', 'partial', 'implemented', 'untested', 'unbuilt', 'blocked', 'unavailable')   # the words of parity.json
RESULTS = dict(have='has it', part='has a part', gap='missing', no='does not apply')


def load(here=HERE):
    up, own = (json.loads((here / f).read_text()) for f in ('upstream.json', 'denbox.json')); rules = []
    for n, line in enumerate((here / 'map.tsv').read_text().splitlines(), 1):
        if line and not line.startswith('#'): rules.append(dict(zip(('pattern', 'result', 'rows', 'note'), (line + '\t\t\t').split('\t')), line=n))
    return up, own, rules


def assign(up, rules):
    """upstream ID → its rule. A row without one is not in the result."""
    tests = [(re.compile(r['pattern']), r) for r in rules]; return {r['id']: m for r in up['rows'] if (m := next((q for t, q in tests if t.fullmatch(r['id'])), None))}


def side(rule, own, which):
    """How far DENBOX is with an upstream row on one system, in the words of parity.json. It never says more than the weakest of our rows that it names."""
    if rule['result'] == 'no': return 'unavailable'
    if rule['result'] == 'gap': return 'unbuilt'
    got = [own[i][which]['status'] for i in rule['rows'].split()]; weakest = max(got, key=('verified', 'implemented', 'partial', 'untested', 'blocked', 'unavailable', 'unbuilt').index)
    if which == 'windows' and weakest in ('unbuilt', 'unavailable'): return 'unbuilt'
    return 'partial' if rule['result'] == 'part' and weakest in ('verified', 'implemented') or len(set(got)) > 1 and weakest == 'unbuilt' else weakest


def places(repo=REPO):
    """What our own code offers from outside the window: addresses of serve.py and forms.py, commands and flags of cli.py."""
    out = set(); c = repo / 'cli.py'
    for s in (repo / 'serve.py', repo / 'forms.py'): out |= {m for m in re.findall(r"'(/(?:v1|api|denbox|healthz|openapi)[a-z0-9/_.-]*)'", s.read_text())} if s.exists() else set()
    if c.exists(): t = c.read_text(); out |= {'denbox ' + m for m in re.findall(r"\badd\('([a-z]+)'", t)} | set(re.findall(r"'(--[a-z-]+)'", t))
    return out


def problems(up, own, rules, repo=REPO):
    out, rows, mine = [], up['rows'], {r['id']: r for r in own['rows']}; found = assign(up, rules); used = collections.Counter(r['line'] for r in found.values())
    for name, ids in (('upstream', [r['id'] for r in rows]), ('denbox', [r['id'] for r in own['rows']])): out += ['%s: %s is there %d times' % (name, i, n) for i, n in collections.Counter(ids).items() if n > 1]
    shas = {s['id']: s for s in up['sources']}
    for r in rows:
        if r['id'] not in found: out.append('no line of map.tsv for ' + r['id'])
        if r['source'] not in shas or not re.search(r'/blob/[0-9a-f]{40}/', r['link']) : out.append('no fixed link: ' + r['id'])
    for q in rules:
        if q['result'] not in RESULTS: out.append('map.tsv %d: unknown result %r' % (q['line'], q['result']))
        if not used[q['line']]: out.append('map.tsv %d fits nothing' % q['line'])
        out += ['map.tsv %d names %s, which is not in denbox.json' % (q['line'], i) for i in q['rows'].split() if i not in mine]
        if q['result'] in ('have', 'part') and not q['rows'].split(): out.append('map.tsv %d says yes without one of our rows' % q['line'])
        if q['result'] == 'no' and not q['note']: out.append('map.tsv %d excludes without a reason' % q['line'])
    for r in own['rows']:
        for which in ('mac', 'windows'):
            s = r[which]
            if s['status'] not in STATUS: out.append('%s: unknown status %r' % (r['id'], s['status']))
            if s['status'] in ('verified', 'implemented', 'partial') and not (s.get('evidence') or s.get('tests')): out.append('%s (%s): %s without evidence' % (r['id'], which, s['status']))
            if s['status'] == 'verified' and not s.get('tests'): out.append('%s (%s): verified without a test' % (r['id'], which))
        out += ['%s: %s is gone' % (r['id'], f) for f in r['mac']['files'] + r['mac'].get('tests', []) if not (repo / f.split(':')[0]).exists()]
    told = {e for r in own['rows'] for e in r['mac'].get('outside', [])}; here = places(repo)
    out += ['not in the index: ' + p for p in sorted(here - told)] + ['the index names %s, which the code does not have' % p for p in sorted(told - here)]
    return out


def count(up, own, rules):
    mine = {r['id']: r for r in own['rows']}; found = assign(up, rules); return {w: collections.Counter(side(q, mine, w) for q in found.values()) for w in ('mac', 'windows')}, {w: collections.Counter(r[w]['status'] for r in own['rows']) for w in ('mac', 'windows')}


def page(up, own, rules):
    found, theirs, ours = assign(up, rules), *count(up, own, rules); mine = {r['id']: r for r in own['rows']}; out = []; put = out.append; total = len(up['rows']); cell = lambda t: str(t).replace('|', '\\|').replace('\n', ' ')
    put('# What other local AI programs can do, and what of it DENBOX AI can\n\nWritten by `audit.py` from the files beside it; do not edit it by hand. The rows of the others come from reading their source at one commit. That is what they say, not something that was tried here.')
    put('A row counts as *verified* only if every row of ours that it names is. “Does not apply” is counted, too, and each has its reason in `map.tsv`.\n')
    put('## In numbers\n\n| | ' + ' | '.join(STATUS) + ' | all |\n|---|' + '---:|' * (len(STATUS) + 1))
    for name, c, n in (('Features of the others, on the Mac', theirs['mac'], total), ('Features of the others, on Windows', theirs['windows'], total), ('Features of DENBOX AI, on the Mac', ours['mac'], len(mine)), ('Features of DENBOX AI, on Windows', ours['windows'], len(mine))): put('| %s | %s | %d |' % (name, ' | '.join(str(c[s]) for s in STATUS), n))
    put('\nMac: DENBOX AI %s, made from commit `%s`. Windows: %s, commit `%s`.\n' % (own['mac_version'], own['mac_commit'][:12], own['windows_version'], own['windows_commit'][:12]))
    put('## Where the rows come from\n\n| Source | Read at | Licence | Rows | has it | has a part | missing | does not apply |\n|---|---|---|---:|---:|---:|---:|---:|')
    for s in up['sources']:
        c = collections.Counter(found[r['id']]['result'] for r in up['rows'] if r['source'] == s['id']); put('| %s | %s | %s | %d | %s |' % (cell(s['id']), cell('no release' if s.get('stable_tag') in (None, 'none') else s['stable_tag']) + ' `%s`' % (s['default_sha'] if s.get('stable_sha') in (None, 'none') else s['stable_sha'])[:12], cell(s['licence']), sum(c.values()), ' | '.join(str(c[k]) for k in RESULTS)))
    put('\n## What is missing, and what comes next\n\n| Rows | Example | What comes next |\n|---:|---|---|'); gaps = collections.defaultdict(list)
    for r in up['rows']:
        if found[r['id']]['result'] == 'gap': gaps[found[r['id']]['line']].append(r)
    for n, v in sorted(gaps.items(), key=lambda x: -len(x[1])): q = next(r for r in rules if r['line'] == n); put('| %d | %s | %s |' % (len(v), cell(', '.join(r['name'] for r in v[:3])), cell(q['note'] or 'open')))
    put('\n## What does not apply\n\n| Rows | Example | Why |\n|---:|---|---|')
    for q in rules:
        v = [r for r in up['rows'] if found[r['id']] is q]
        if q['result'] == 'no': put('| %d | %s | %s |' % (len(v), cell(', '.join(r['name'] for r in v[:3])), cell(q['note'])))
    put('\n## What DENBOX AI can do\n\n| ID | Feature | Mac | Windows | Limits |\n|---|---|---|---|---|')
    for r in own['rows']: put('| `%s` | %s | %s | %s | %s |' % (r['id'], cell(r['feature']), r['mac']['status'], r['windows']['status'], cell(r['limits'])))
    return '\n'.join(out) + '\n'


def main(args):
    up, own, rules = load()
    if '--row' in args:
        i = args[args.index('--row') + 1]; r = next((x for x in up['rows'] + own['rows'] if x['id'] == i), None); q = assign(up, rules).get(i); print(json.dumps(dict(row=r, answer=q), indent=1, ensure_ascii=False)); return 0 if r else 1
    bad = problems(up, own, rules); text = page(up, own, rules) if not bad else ''; at = HERE / 'COVERAGE.md'
    if '--write' in args and not bad: at.write_text(text)
    if not bad and (not at.exists() or at.read_text() != text): bad.append('COVERAGE.md is not what audit.py writes: run it with --write')
    for b in bad[:60]: print('NO  ' + b)
    a, b = count(up, own, rules) if not bad else ({}, {}); [print(w, dict(c)) for w, c in a.items()]; print('%d problems' % len(bad) if bad else 'PASS coverage: %d features of others, %d of DENBOX AI, every one assigned' % (len(up['rows']), len(own['rows']))); return bool(bad)


if __name__ == '__main__': sys.exit(main(sys.argv[1:]))

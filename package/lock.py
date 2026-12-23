"""The list of every Python package the app and its disk image are built with: version, exact file and its SHA-256.

    python3 -I package/lock.py check                    the lists against the direct packages and against each other (no network)
    python3 -I package/lock.py runtime                  this Python holds exactly the lists, in the files they name (no network)
    python3 -I package/lock.py licences                 a licence for each package
    python3 -I package/lock.py renew [--newest | --raise NAME …] [--start FILE]     writes the lists anew (docs/DEPENDENCIES.md, "Renewing the lists")

renew asks only pypi.org and files.pythonhosted.org, and only for descriptions (JSON and .metadata files). It never downloads a package. It
keeps every version that still fits; --newest takes the newest that fits for what the direct packages bring along, --raise for these names
only; --start gives versions to begin with (NAME==VERSION in each line). The versions of the direct packages change only by hand, in
runtime-requirements.txt and in TOOLS below."""
import concurrent.futures, hashlib, importlib.metadata, json, pathlib, re, sys, urllib.request
from email.parser import HeaderParser
from packaging.markers import default_environment
from packaging.requirements import Requirement
from packaging.specifiers import SpecifierSet
from packaging.tags import compatible_tags, cpython_tags, mac_platforms, parse_tag
from packaging.utils import canonicalize_name as plain, parse_wheel_filename
from packaging.version import Version
HERE = pathlib.Path(__file__).resolve().parent
TOOLS = ['dmgbuild==2.0.0', 'ds-store==1.3.4', 'mac-alias==2.2.4']      # build machine only
APART = ('mlx', 'mlx-metal')                                            # offered for several macOS versions: the app needs the files for the oldest one
FILES = ('runtime.lock', 'runtime-macos14.lock', 'dmgbuild.lock')
LEFT_OUT = {'opencv-python': 'mlx-vlm asks for it, but its video libraries are under the GPL (docs/DEPENDENCIES.md); doctor.left_out names the few kinds of model that need it'}
BROUGHT = {'pip'}                                                       # comes inside the Python archive, whose SHA-256 is in runtime.command
MAC = list(mac_platforms((14, 0), 'arm64')); ORDER = {t: n for n, t in enumerate([*cpython_tags((3, 12), ['cp312'], MAC), *compatible_tags((3, 12), 'cp312', MAC)])}
WHERE = dict(default_environment(), python_version='3.12', python_full_version='3.12.16', implementation_version='3.12.16', implementation_name='cpython', platform_python_implementation='CPython',
             os_name='posix', sys_platform='darwin', platform_system='Darwin', platform_machine='arm64', platform_version='', extra='')
LINE = re.compile(r'# (.+) \| needs: (.+) \| (\S+\.whl)\n([a-z0-9-]+)==(\S+) --hash=sha256:([0-9a-f]{64})\n')


def licence(m):
    """What a package says about its own licence, in a few words, or None."""
    expr = m.get('License-Expression')
    if expr: return expr.strip()
    named = [c.split(' :: ')[-1] for c in m.get_all('Classifier') or [] if c.startswith('License ::')]
    if named: return ' AND '.join(sorted(set(named)))
    text = (m.get('License') or '').strip()
    return text.splitlines()[0][:80] if text else None


def direct(folder=HERE):
    """The packages chosen by hand, for the app and for the tools."""
    def pins(lines):
        out = {}
        for l in lines:
            m = re.fullmatch(r'([A-Za-z0-9._-]+)==([\w.]+)', l.strip()); assert m, 'not pinned to one version: ' + l; out[plain(m[1])] = m[2]
        return out
    return pins(l for l in (folder / 'runtime-requirements.txt').read_text().splitlines() if l.strip() and l[0] != '#'), pins(TOOLS)


def read(file):
    """One list as {name: dict(version, sha256, file, needs, licence)}. Anything it does not know is an error."""
    text = file.read_text(); head = re.match(r'(?:#[^|\n]*\n)*\n', text); assert head, file.name + ' has no heading'; at, out = head.end(), {}
    while at < len(text):
        m = LINE.match(text, at); assert m, '%s: not understood, or without a hash: %s' % (file.name, text[at:].split('\n# ')[0][:200]); at = m.end()
        assert m[4] not in out, 'twice: ' + m[4]; out[m[4]] = dict(licence=m[1], needs=[] if m[2] == 'nothing' else m[2].split(', '), file=m[3], version=m[5], sha256=m[6])
    return out


def lists(folder=HERE):
    """(what is in the app, what only the build machine uses), checked."""
    a, b, tools = (read(folder / f) for f in FILES); assert not set(a) & set(b) and set(b) == set(APART), 'mlx and mlx-metal belong in runtime-macos14.lock, and nothing else'
    for all_, chosen in zip(({**a, **b}, tools), direct(folder)):
        for n in LEFT_OUT: assert n not in all_ and n not in chosen, '%s is left out of the app on purpose: %s' % (n, LEFT_OUT[n])
        for n, v in chosen.items(): assert n in all_, 'missing: ' + n; assert all_[n]['version'] == v, '%s is %s in the list and %s among the direct packages' % (n, all_[n]['version'], v)
        reached, todo = set(), list(chosen)
        while todo:
            n = todo.pop()
            if n in reached or n in LEFT_OUT: continue
            assert n in all_, 'missing: %s, needed by %s' % (n, ', '.join(k for k, p in all_.items() if n in p['needs'])); reached.add(n); todo += all_[n]['needs']
        assert reached == set(all_), 'nothing needs ' + ', '.join(sorted(set(all_) - reached))
        for n, p in all_.items():
            name, version, _, tags = parse_wheel_filename(p['file']); assert (name, version) == (n, Version(p['version'])), '%s names the file of another package: %s' % (n, p['file'])
            assert any(t in ORDER for t in tags), 'not for macOS 14 on Apple silicon: ' + p['file']
    return {**a, **b}, tools


def differences(all_, path=None):
    """What differs between a list and what is installed. path: folders to look in instead of this Python's own."""
    found, out = {}, []
    for d in importlib.metadata.distributions(**(dict(path=path) if path else {})):
        n = plain(d.metadata['Name']); out += ['there twice: ' + n] if n in found else []; found[n] = d
    out += ['not installed: ' + n for n in sorted(set(all_) - set(found))] + ['not in the list: %s %s' % (n, found[n].version) for n in sorted(set(found) - set(all_) - BROUGHT)]
    for n in sorted(set(all_) & set(found)):
        d, p = found[n], all_[n]; tags = {t for l in re.findall(r'^Tag: (\S+)', d.read_text('WHEEL') or '', re.M) for t in parse_tag(l)}
        if Version(d.version) != Version(p['version']): out.append('%s is %s, the list has %s' % (n, d.version, p['version']))
        elif tags != set(parse_wheel_filename(p['file'])[3]): out.append('%s was installed from another file than %s' % (n, p['file']))
    return out


def ask(url, kind='application/json'):
    assert url.startswith(('https://pypi.org/', 'https://files.pythonhosted.org/')), url
    with urllib.request.urlopen(urllib.request.Request(url, headers={'Accept': kind}), timeout=60) as r: return r.read()


class Index:
    """What PyPI says about packages. Every answer is asked for once."""
    def __init__(self): self.pages, self.known = {}, {}

    def versions(self, name):
        """{version: the file for this Mac}, without files that were withdrawn."""
        if name not in self.pages:
            best = {}
            for f in json.loads(ask('https://pypi.org/simple/%s/' % name, 'application/vnd.pypi.simple.v1+json'))['files']:
                if not f['filename'].endswith('.whl') or f.get('yanked'): continue
                try:
                    _, v, build, tags = parse_wheel_filename(f['filename'])
                    if not SpecifierSet(f.get('requires-python') or '').contains('3.12.16'): continue
                except ValueError: continue
                rank = (min((ORDER[t] for t in tags if t in ORDER), default=None), [-x if isinstance(x, int) else x for x in build])
                if rank[0] is not None and (v not in best or rank < best[v][0]): best[v] = (rank, f)
            self.pages[name] = {v: f for v, (_, f) in best.items()}
        return self.pages[name]

    def about(self, name, version):
        """dict(version, file, sha256, licence, needs: requirements for this Mac, notices). The two answers of PyPI have to agree on the hash."""
        if (name, version) not in self.known:
            f = self.versions(name)[version]; text = ask(f['url'] + '.metadata'); want = f.get('core-metadata'); said = json.loads(ask('https://pypi.org/pypi/%s/%s/json' % (name, version)))
            assert isinstance(want, dict) and hashlib.sha256(text).hexdigest() == want['sha256'], 'the description of %s %s does not match its hash' % (name, version)
            assert [u['digests']['sha256'] for u in said['urls'] if u['filename'] == f['filename']] == [f['hashes']['sha256']], 'two hashes for ' + f['filename']
            m = HeaderParser().parsestr(text.decode('utf-8', 'replace')); assert plain(m['Name']) == name and Version(m['Version']) == version, (name, version, m['Name'], m['Version'])
            self.known[name, version] = dict(version=str(version), file=f['filename'], sha256=f['hashes']['sha256'], licence=(licence(m) or 'not declared').replace('|', '/'), wants=[Requirement(r) for r in m.get_all('Requires-Dist') or []], notices=[v for v in said.get('vulnerabilities') or [] if not v.get('withdrawn')])
        return self.known[name, version]


def solve(index, chosen, old, newest=()):
    """All packages the chosen ones need. Keeps the versions in old unless they do not fit or are in newest; never goes back on a decision, but says so."""
    picked, extras = {}, {}; crew = concurrent.futures.ThreadPoolExecutor(8)   # only to ask for many descriptions at a time
    for _ in range(50):
        rules, reached, todo, needs = {n: [SpecifierSet('==' + v)] for n, v in chosen.items()}, set(), list(chosen), {}
        while todo:
            n = todo.pop()
            if n in reached or n not in picked: continue
            reached.add(n); needs[n] = set()
            for r in index.about(n, picked[n])['wants']:
                if r.marker and not any(r.marker.evaluate(dict(WHERE, platform_release=mac, extra=e)) for mac in ('23.0.0', '27.0.0') for e in ('', *extras.get(n, ()))): continue
                k = plain(r.name); needs[n].add(k)
                if k in LEFT_OUT: continue
                rules.setdefault(k, []).append(r.specifier); new = set(r.extras) - extras.get(k, set())
                if new: extras.setdefault(k, set()).update(new); reached.discard(k)
                todo.append(k)
        now = {}; list(crew.map(index.versions, rules))
        for n, rs in rules.items():
            fit = [v for v in index.versions(n) if all(s.contains(v, prereleases=v.is_prerelease and n in chosen) for s in rs)]; assert fit, 'no version of %s fits %s' % (n, ', '.join(map(str, rs)))
            kept = Version(old[n]) if n in old and n not in newest else None; now[n] = kept if kept in fit else max(fit)
        if now == picked: return {n: dict(index.about(n, v), needs=sorted(needs[n] - {n})) for n, v in sorted(picked.items())}
        picked = now; list(crew.map(lambda n: index.about(n, picked[n]), picked))
    raise SystemExit('The versions do not settle. Pin one of them among the direct packages.')


def write(file, what, packages):
    file.write_text('# %s\n# Written by package/lock.py renew from what PyPI publishes. Do not edit by hand (docs/DEPENDENCIES.md).\n# Above each package: its licence as declared, what it needs, and the one file that is accepted.\n\n' % what
                    + ''.join('# %s | needs: %s | %s\n%s==%s --hash=sha256:%s\n' % (p['licence'], ', '.join(p['needs']) or 'nothing', p['file'], n, p['version'], p['sha256']) for n, p in packages.items()))


def renew(args, index=None, folder=HERE):
    """Returns what to write into the commit: every changed version, and every package with a public security notice."""
    index = index or Index(); old, start = [{}, {}], {}; say = []
    if '--start' in args: start = {plain(l.split('==')[0]): l.split('==')[1] for l in pathlib.Path(args[args.index('--start') + 1]).read_text().split()}
    elif (folder / FILES[0]).exists(): old = [{**read(folder / FILES[0]), **read(folder / FILES[1])}, read(folder / FILES[2])]
    raised = {plain(n) for n in args[args.index('--raise') + 1:]} if '--raise' in args else set(); done = []
    for before, chosen in zip(old, direct(folder)):
        was = {n: p['version'] for n, p in before.items()} or start; new = solve(index, chosen, was, set(was) if '--newest' in args else raised); done.append(new)
        for n in sorted({*was, *new} if before else new):
            a, b = was.get(n), new[n]['version'] if n in new else None
            if a != b: say.append('%s: %s' % (n, 'added, ' + b if not a else 'removed, was ' + a if not b else a + ' -> ' + b))
            elif before and before[n]['sha256'] != new[n]['sha256']: say.append('%s %s: another file, %s' % (n, b, new[n]['file']))
        for n, p in new.items():
            for v in p['notices']: say.append('SECURITY NOTICE %s %s: %s, fixed in %s. %s' % (n, p['version'], ', '.join([v['id'], *v.get('aliases', [])]), ', '.join(v.get('fixed_in') or []) or 'no version yet', (v.get('summary') or v.get('details') or '')[:160].replace('\n', ' ')))
    app, tools = done; assert set(APART) <= set(app)
    write(folder / FILES[0], 'Every Python package in the app, except mlx and mlx-metal (runtime-macos14.lock).', {n: p for n, p in app.items() if n not in APART})
    write(folder / FILES[1], 'mlx and mlx-metal in the files for macOS 14, the oldest macOS the app runs on.', {n: app[n] for n in APART})
    write(folder / FILES[2], 'dmgbuild, which lays out the disk image, and what it needs. Build machine only, not in the app.', tools)
    lists(folder); return say


if __name__ == '__main__':
    what = sys.argv[1] if len(sys.argv) > 1 else 'check'
    try:
        if what == 'renew': print('\n'.join(renew(sys.argv[2:])) or 'Nothing changed, and no public security notice.')
        app, tools = lists()
        if what == 'licences': print('\n'.join('%s==%s\t%s' % (n, p['version'], p['licence']) for n, p in sorted(app.items())))
        elif what == 'runtime':
            wrong = differences(app)
            if wrong: raise SystemExit('This runtime is not what package/runtime.lock says:\n' + '\n'.join(wrong))
            print('The runtime holds exactly the %d packages of the lists' % len(app))
        elif what in ('check', 'renew'): print('%d packages in the app and %d build tools, each with one file and its SHA-256' % (len(app), len(tools)))
        else: raise SystemExit(__doc__)
    except AssertionError as e: raise SystemExit('The lists are wrong: %s' % e)

"""The licence texts of everything in the app: checks that they are complete and copies them into it. No network.

    python3 -I package/licences.py check <runtime>              for example build/runtime
    python3 -I package/licences.py fill <runtime> <folder>      the same check, then writes the folder (package/build.command)

licences/index.json names every Python package, every native file, the libraries inside them and the parts of the page, with licence, version and text.
licences/rust.json does the same for the Rust libraries. Each text is stored with the address it comes from and its SHA-256. A new package, a new native
file, another version of a package with foreign parts, a part that was left out on purpose, or a missing or changed text stops the build: look at what is new, then add it (docs/DEPENDENCIES.md)."""
import fnmatch, hashlib, importlib.metadata, json, pathlib, re, shutil, sys
ROOT = pathlib.Path(__file__).resolve().parents[1]
OWN = re.compile(r'(?i)licen[cs]e|copying|notice|authors')
NATIVE = (b'\xcf\xfa\xed\xfe', b'\xce\xfa\xed\xfe', b'\xca\xfe\xba\xbe', b'\xca\xfe\xba\xbf', b'\x7fELF', b'!<ar', b'MTLB', b'\0asm', b'wOF2', b'wOFF', b'OTTO', b'ttcf', b'\0\1\0\0', b'GGUF')
FONTS = ('.ttf', '.otf', '.ttc', '.woff', '.woff2', '.pfb')


def plain(name): return re.sub(r'[-_.]+', '-', name).lower()


def load(root=ROOT):
    folder = pathlib.Path(root) / 'licences'
    return json.loads((folder / 'index.json').read_text()), json.loads((folder / 'rust.json').read_text())


def packages(runtime):
    """{name: (name as written, version, [its own licence files], its folder)}"""
    out = {}
    for d in importlib.metadata.distributions(path=[str(next(pathlib.Path(runtime).glob('lib/python3.*/site-packages')))]):
        info = pathlib.Path(d._path)
        own = [f for f in sorted(info.rglob('*')) if f.is_file() and f.stat().st_size and ('licenses' in f.relative_to(info).parts or OWN.search(f.name)) and f.suffix != '.json']
        out[plain(d.metadata['Name'])] = d.metadata['Name'], d.version, own, info
    return out


def native(runtime):
    """Every library, program and font, by what the file begins with, whatever it is called."""
    runtime = pathlib.Path(runtime)
    for p in sorted(runtime.rglob('*')):
        if p.is_symlink() or not p.is_file(): continue
        with open(p, 'rb') as r: head = r.read(4)
        if head in NATIVE or head[:2] == b'MZ' or p.suffix.lower() in FONTS: yield str(p.relative_to(runtime))


def problems(runtime, root=ROOT):
    """[what is missing or wrong], empty when all is there"""
    root = pathlib.Path(root); index, rust = load(root); texts, parts, known, out = index['texts'], index['parts'], index['packages'], []
    here = packages(runtime); runtime = pathlib.Path(runtime)

    def look(what, entry, own=()):
        if not entry.get('licence'): out.append('%s: no licence named' % what)
        if not entry.get('texts') and not own: out.append('%s: no licence text' % what)
        for t in entry.get('texts', []):
            if t.startswith('vendor:'):
                f = root / 'vendor' / t[7:]
                if not f.is_file() or not f.stat().st_size: out.append('%s: the text %s is missing' % (what, t))
            elif t == 'own' or t.startswith('own:'):
                if not (own if t == 'own' else (here.get(t[4:]) or ('', '', ()))[2]): out.append('%s: the package has no licence file of its own' % what)
            elif t not in texts: out.append('%s: the text %s is not in the list' % (what, t))
    for name, t in texts.items():
        f = root / 'licences/texts' / name
        if not f.is_file(): out.append('text missing: ' + name)
        elif hashlib.sha256(f.read_bytes()).hexdigest() != t.get('sha256'): out.append('text changed: ' + name)
        if not t.get('from'): out.append('text without an origin: ' + name)
    for f in sorted((root / 'licences/texts').rglob('*')):
        if f.is_file() and f.name != '.DS_Store' and str(f.relative_to(root / 'licences/texts')) not in texts: out.append('text not in the list: %s' % f.relative_to(root / 'licences/texts'))
    owned = {}
    for name, (_, version, own, _) in here.items():
        entry = known.get(name)
        if entry is None: out.append('new package: %s %s' % (name, version)); continue
        look('package ' + name, entry, own)
        if entry.get('version', version) != version: out.append('package %s is %s, the texts of its parts are for %s' % (name, version, entry['version']))
        for p in entry.get('parts', []): owned.setdefault(p, own)
    out += ['listed, but not in the app: package ' + n for n in known if n not in here]
    named = {p for e in known.values() for p in e.get('parts', [])} | {p for v in index['files'].values() if isinstance(v, list) for p in v}
    for p in sorted(named):
        if p.startswith('rust/') and p != 'rust/std':
            crates = rust['inside'].get(p[5:])
            if not crates: out.append('no list of Rust libraries for ' + p[5:])
            for c in crates or []:
                if c not in rust['crates']: out.append('Rust library not in the list: ' + c)
        elif p not in parts: out.append('part not in the list: ' + p)
    for p, e in parts.items():
        if p not in named and not e.get('files'): out.append('part that nothing contains: ' + p)
        look('part ' + p, e, owned.get(p, ()))
        for f in e.get('files', []) + ([e['own']] if 'own' in e else []):
            if not any((b / f).exists() for b in (runtime, *runtime.glob('lib/python3.*/site-packages'))): out.append('part %s: %s is not in the app' % (p, f))
    for c in sorted({c for v in rust['inside'].values() for c in v}): look('Rust library ' + c, rust['crates'].get(c, {}))
    seen = set(native(runtime))
    for f in sorted(seen):
        if f not in index['files']: out.append('new native file: ' + f)
        elif isinstance(index['files'][f], str) and index['files'][f] not in here: out.append('%s belongs to a package that is not in the app' % f)
    out += ['listed, but not in the app: ' + f for f in sorted(set(index['files']) - seen)]
    for e in index.get('left_out', []):
        out += ['left out on purpose, but in the app: %s (%s)' % (e['what'], f.relative_to(b)) for g in e['paths'] for b in runtime.glob('lib/python3.*/site-packages') for f in sorted(b.glob(g))]
    for f in sorted((root / 'vendor').rglob('*')):
        rel = str(f.relative_to(root / 'vendor'))
        if f.is_file() and f.suffix in ('.js', '.css', '.mjs', '.wasm') + FONTS and not any(fnmatch.fnmatch(rel, g) for e in index['page'].values() for g in e['files']): out.append('new part of the page: vendor/' + rel)
    for name, e in index['page'].items():
        look('part of the page ' + name, e)
        npm = next((json.loads(f.read_text()) for f in (root / 'vendor').glob('*.npm') if e.get('npm') and '"name":"%s"' % e['npm'] in f.read_text()), None)
        if e.get('npm') and (not npm or npm.get('version') != e['version']): out.append('part of the page %s: vendor/ holds %s, the list says %s' % (name, npm and npm.get('version'), e['version']))
    return out


def fill(runtime, target, root=ROOT):
    root, target = pathlib.Path(root), pathlib.Path(target); index, rust = load(root); here = packages(runtime)
    if target.exists(): shutil.rmtree(target)
    shutil.copytree(root / 'licences/texts', target / 'texts', ignore=shutil.ignore_patterns('.DS_Store'))
    for n in ('LICENSE', 'docs/ARTWORK-LICENSE.md', 'THIRD_PARTY_NOTICES.md'): shutil.copyfile(root / n, target / pathlib.Path(n).name)     # beside MIT at the top GitHub would no longer name MIT
    for e in index['page'].values():
        for t in e['texts']:
            if t.startswith('vendor:'): (target / 'page').mkdir(exist_ok=True); shutil.copyfile(root / 'vendor' / t[7:], target / 'page' / t[7:])
    folder = {}
    for name, (written, version, own, info) in here.items():
        folder[name] = 'packages/%s-%s' % (name, version)
        for f in own:
            to = target / folder[name] / re.sub(r'^licenses/', '', str(f.relative_to(info))); to.parent.mkdir(parents=True, exist_ok=True); shutil.copyfile(f, to)
    for p, e in index['parts'].items():
        if 'own' in e: (target / 'packages' / p).mkdir(parents=True, exist_ok=True); shutil.copyfile(pathlib.Path(runtime) / e['own'], target / 'packages' / p / pathlib.Path(e['own']).name)

    def where(texts, name=''):
        return ', '.join('page/' + t[7:] if t.startswith('vendor:') else folder.get(name, '') + '/' if t == 'own' else folder[t[4:]] + '/' if t.startswith('own:') else 'texts/' + t for t in texts)
    lines = ['Licences in DENBOX AI', '', "DENBOX AI's own code: MIT (LICENSE). The artwork of the character: Copyright (c) 2026 Lochan Pokharel, all rights reserved (ARTWORK-LICENSE.md). Everything below keeps its own licence. Each line: name, version, licence, and the file with the text.",
             'What each part is for, and where the source of some parts can be found: THIRD_PARTY_NOTICES.md.', '', '== The page', '']
    row = lambda e, tx, name='': '%s %s | %s | %s' % (e['name'], e['version'], e['licence'], where(tx, name)) + (' | source: ' + e['source'] if e.get('source') else '')
    lines += [row(e, e['texts']) for e in index['page'].values()] + ['', '== Python and what comes with it', '']
    named = {p for e in index['packages'].values() for p in e.get('parts', [])}
    apart = [(p, row(e, e['texts']) + (' | packages/%s/' % p if 'own' in e else '')) for p, e in index['parts'].items() if p not in named]; engine = [r for p, r in apart if p.split('/')[0] == 'llama']
    lines += [r for _, r in apart if r not in engine] + (['', '== The engine for GGUF models, and what is inside it', ''] + engine if engine else []) + ['', '== Python packages, and the libraries inside them', '']
    for name, (written, version, own, _) in sorted(here.items()):
        e = index['packages'][name]; lines.append('%s %s | %s | %s' % (written, version, e['licence'], ', '.join(x for x in ((folder[name] + '/') if own else '', where(e.get('texts', []), name)) if x)) + (' | source: ' + e['source'] if e.get('source') else ''))
        for p in e.get('parts', []): lines.append('    ' + ('%d Rust libraries, listed below' % len(rust['inside'][p[5:]]) if p.startswith('rust/') and p != 'rust/std' else row(index['parts'][p], index['parts'][p]['texts'], name)))
    lines += ['', '== Rust libraries', '', 'A list can name more than the finished library uses, because the packages publish it for all systems.', '']
    lines += ['%s | %s | in %s | %s | source: https://crates.io/crates/%s' % (c, e['licence'], ', '.join(k for k, v in rust['inside'].items() if c in v), where(e['texts']), '/'.join(c.split())) for c, e in rust['crates'].items()]
    lines += ['', '== Not complete', ''] + ['%s: %s' % (m['what'], m['why']) for m in index['incomplete']]
    lines += ['', '== Where the texts come from', ''] + ['texts/%s | %s%s%s | SHA-256 %s' % (n, t['from'], ', file ' + t['file'] if 'file' in t else '', ', lines ' + t['lines'] if 'lines' in t else '', t['sha256']) for n, t in index['texts'].items()]
    (target / 'LICENCES.txt').write_text('\n'.join(lines) + '\n')
    return target


def components(root=ROOT):
    """The same list for package/sbom.py: ({package: [what is inside it]}, [Python, Tcl and the parts of the page])"""
    index, rust = load(root); lic = lambda e: [dict(license=dict(name=e['licence']))]

    def one(ref, e, kind='library', purl=None):
        c = {'type': kind, 'name': e['name'], 'version': e['version'], 'licenses': lic(e), 'bom-ref': 'denbox:' + ref}
        if purl: c['purl'] = purl
        if e.get('source'): c['externalReferences'] = [dict(type='source-distribution', url=e['source'])]
        return c
    inside = {}
    for name, p in index['packages'].items():
        for part in p.get('parts', []):
            if part.startswith('rust/') and part != 'rust/std':
                for c in rust['inside'][part[5:]]:
                    n, v = c.split(); inside.setdefault(name, []).append({'type': 'library', 'name': n, 'version': v, 'purl': 'pkg:cargo/%s@%s' % (n, v), 'licenses': lic(rust['crates'][c]), 'bom-ref': 'denbox:%s/cargo/%s@%s' % (name, n, v)})
            else: inside.setdefault(name, []).append(one(name + '/' + part, index['parts'][part]))
    named = {p for e in index['packages'].values() for p in e.get('parts', [])}
    apart = [one(p, e) for p, e in index['parts'].items() if p not in named]
    apart += [one('page/' + n, e, 'data' if n.endswith('-fonts') else 'library', 'pkg:npm/%s@%s' % (e['npm'].replace('@', '%40'), e['version']) if e.get('npm') else None) for n, e in index['page'].items()]
    return inside, apart


if __name__ == '__main__':
    a = sys.argv[1:]
    if len(a) not in (2, 3) or a[0] != ('check' if len(a) == 2 else 'fill') or not pathlib.Path(a[1]).is_dir(): sys.exit(__doc__)
    bad = problems(a[1])
    for b in bad: print('LICENCES: ' + b)
    if bad: print('%d points; nothing written' % len(bad)); sys.exit(1)
    index, rust = load()
    if len(a) == 3: fill(a[1], a[2])
    print('Licences: %d packages, %d parts, %d Rust libraries, %d native files, %d parts of the page, each with its text; %d known gaps' % (len(index['packages']), len(index['parts']), len(rust['crates']), len(index['files']), len(index['page']), len(index['incomplete'])))

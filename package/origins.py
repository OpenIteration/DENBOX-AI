"""Takes out of the runtime what the app must not or need not contain, and stops a build at program code whose origin nobody has looked at. No network.

    python3 -I package/origins.py remove <runtime>     once, after installing (package/runtime.command). Changes the folder
    python3 -I package/origins.py check <runtime>      reads only; package/licences.py does the same in every build
    python3 -I package/origins.py looked <runtime>     prints the list `looked_at` for this runtime, after every new sentence was read

What goes: `left_out` in licences/index.json; the files of transformers that cannot start without PyTorch, which the app does not have; what is not in `only`; and three pieces that package/replaced.py replaces.
What may stay: licences/origins.json. Every kind of model with its origin and licence, and each place in the Python files that says where code comes from ("port of", "adapted from", a link to a source file)
or names a licence, kept as a short hash. When it stops: read the place, find the origin and its licence at the source, then add it, or leave it out (docs/DEPENDENCIES.md)."""
import ast, hashlib, io, json, pathlib, re, runpy, shutil, sys, tokenize
ROOT = pathlib.Path(__file__).resolve().parents[1]
FRAMES = {'torch', 'torchvision', 'torchaudio'}
STAY = ('image_processing', 'video_processing', 'processing', 'feature_extraction', 'tokenization', 'configuration')   # transformers finds these by name and then takes the one that runs without PyTorch
NOTE = '# Changed by DENBOX AI: this piece is its own version (package/replaced.py in its source), not the one of the package.\n'
SAYS = re.compile(r'''(?ix)
    \b(?:\w+[ -])?ports?\s+(?:of|from)\b
  | \b(?:ported|vendored|transcribed|translated|transliterated|borrowed|lifted|stolen|pasted|forked|backported|re-?implemented)\b[^.;]{0,60}?\b(?:from|of|by|after)\b
  | \b(?:adapted|adaptation|adaption|derived|dervied|derivative|derivation)\b[^.;]{0,60}?\b(?:from|of|by)\b
  | \b(?:copied|copy|copy/paste|copypasted?|copy-pasted?)\b[^.;]{0,40}?\bfrom\b
  | \b(?:taken|extracted|modified|rewritten|converted|inspired|inspiration)\b[^.;]{0,30}?\b(?:from|by)\b[^.;]{0,80}?(?:github|gitlab|huggingface|bitbucket|https?://|\b(?:repo\w*|project|source\s+code|implementation|original|upstream|reference)\b)
  | \bbased\s+(?:heavily\s+|largely\s+|closely\s+|loosely\s+)?(?:on|upon)\b[^.;]{0,60}?(?:github|gitlab|huggingface\.co|https?://|\b(?:code|implementations?|repo\w*|script|sources?)\b)
  | \b(?:source|original|origin|reference|upstream|credits?|thanks|courtesy|from|see|ref|implementation|code)\b[^.;]{0,24}?[:(<`\s]https?://(?:raw\.|gist\.|www\.)?(?:github|gitlab|bitbucket|githubusercontent|sourceforge)\S+
  | https?://(?:raw\.|www\.)?(?:github\.com|gitlab\.com|githubusercontent\.com|huggingface\.co|bitbucket\.org)/[\w.-]+/[\w.-]+/(?:blob|raw|tree|resolve)/\S+\.(?:py|cc?|cpp|h|hpp|cu|cuh|metal|js|ts|rs|jl|m|pl|perl|java|go)\b
  | https?://gist\.github(?:usercontent)?\.com/\S+''')
TERMS = re.compile(r'''(?ix) \b(?:a?gpl|lgpl)(?:[ -]?v?\d(?:\.\d)?)?\b | gnu\s+(?:affero|lesser|general|library) | \baffero\b | \bcopyleft\b | \bcc[- ]by\S* | creative\s+commons | \bnon-?commercial | research[- ]only | for\s+research\s+purposes? | research\s+licen[cs]e
  | community\s+licen[cs]e | \bopenrail\S* | \bsspl\b | \bbusl\b | business\s+source\s+licen | \bopenmdw\S* | \blicen[cs]e[ds]?\s+(?:under|agreement) | \bspdx-licen\S*\s*\S* | all\s+rights\s+reserved | \bpermission\s+is\s+hereby\s+granted | \bgoverned\s+by\b''')
PAPER = re.compile(r'(?i)^(?:licen[cs]e|copying|notice)')


def site(runtime): return next(pathlib.Path(runtime).glob('lib/python3.*/site-packages'))


def needs_torch(sp):
    """[files of transformers that cannot start without PyTorch, themselves or through another file of the package], without those named in STAY that ask only for PyTorch itself, and the templates (modular_*) from which some were made"""
    top = sp / 'transformers'; where, wants = {}, {}

    def first(body):   # what is imported whenever the file is loaded: not in functions, and not in "if" or "try"
        for n in body:
            if isinstance(n, ast.Import): yield from ((0, a.name, ()) for a in n.names)
            elif isinstance(n, ast.ImportFrom): yield n.level, n.module or '', [a.name for a in n.names]
            elif isinstance(n, (ast.With, ast.ClassDef)): yield from first(n.body)
    for f in sorted(top.rglob('*.py')):
        parts = ('transformers', *f.relative_to(top).with_suffix('').parts); package = parts[:-1]; name = '.'.join(package if parts[-1] == '__init__' else parts); where[name] = f
        wants[name] = [('.'.join((*package[:len(package) + 1 - n], *([m] if m else []))) if n else m, names) for n, m, names in first(ast.parse(f.read_bytes()).body)]
    bad = {n for n, v in wants.items() if any(m.split('.')[0] in FRAMES for m, _ in v)}; real = {n for n, f in where.items() if f.name != '__init__.py'}
    while more := {n for n, v in wants.items() if n not in bad and any((m in bad and m in real) or any('%s.%s' % (m, x) in bad for x in names) for m, names in v)}: bad |= more
    goes = {n for n in bad if not where[n].name.startswith(STAY)}; goes |= {n for n in real - goes if any(m in goes or m.startswith('transformers.') and m not in where for m, _ in wants[n])}   # nor what asks at once for a file that goes or is gone
    return sorted({where[n] for n in goes} | set(top.glob('models/*/modular_*.py')))


def pieces(sp):
    """[(file, its text now, the text it must have)] of the pieces in package/replaced.py"""
    path = ROOT / 'package/replaced.py'; ours = path.read_text(); lines = ours.splitlines(keepends=True); nodes = {n.name: ''.join(lines[n.lineno - 1:n.end_lineno]) for n in ast.parse(ours).body if hasattr(n, 'name')}
    for rel, (name, whole) in runpy.run_path(str(path))['PLACES'].items():
        f = sp / rel
        if not f.is_file(): continue
        now = f.read_text(); old = now.splitlines(keepends=True); n = next((n for n in ast.parse(now).body if getattr(n, 'name', '') == name), None)
        if n is None: raise SystemExit('%s has no %s any more: look at the new version, then change package/replaced.py' % (rel, name))
        a = n.lineno - 1; b = n.end_lineno
        while not whole and a and old[a - 1].startswith('#'): a -= 1   # the remark above it belongs to it
        yield f, now, NOTE + nodes[name] if whole else ''.join(old[:a]) + NOTE + nodes[name] + ''.join(old[b:])


def gone(runtime, root=ROOT):
    """[(what, file or folder)] that is in the runtime and must not be"""
    runtime = pathlib.Path(runtime); sp = site(runtime); index = json.loads((pathlib.Path(root) / 'licences/index.json').read_text())
    for e in index.get('left_out', []): yield from ((e['what'], f) for base, key in ((sp, 'paths'), (runtime, 'runtime')) for g in e.get(key, []) for f in sorted(base.glob(g)))
    for d, names in origins(root).get('only', {}).items(): yield from (('of %s the app needs %d files' % (d, len(names)), f) for f in sorted((sp / d).glob('*')) if f.name not in (*names, '__pycache__'))
    yield from (('needs PyTorch, which the app does not have', f) for f in needs_torch(sp))


def origins(root=ROOT): return json.loads((pathlib.Path(root) / 'licences/origins.json').read_text())


def said(sp):
    """{hash: (file, line, the words)} of every place that says where code comes from or names a licence, and of every licence file outside *.dist-info"""
    out = {}; key = lambda package, words: hashlib.sha256((package + '\n' + re.sub(r'[^a-z0-9]+', ' ', words.lower()).strip()).encode()).hexdigest()[:10]
    for f in sorted(sp.rglob('*')):
        rel = f.relative_to(sp); package = rel.parts[0]
        if package.endswith('.dist-info') or not f.is_file() or '__pycache__' in rel.parts: continue
        if f.suffix != '.py':
            if PAPER.match(f.name): words = '%s %s' % (rel, hashlib.sha256(f.read_bytes()).hexdigest()[:16]); out.setdefault(key(package, words), (rel, 1, 'a licence file'))
            continue
        rows, last = [], None
        try:
            for t in tokenize.tokenize(io.BytesIO(f.read_bytes()).readline):
                if t.type == tokenize.COMMENT:   # comment lines below each other are read as one text
                    s = t.string.lstrip('#').strip()
                    if last and (last[0], last[1]) == (t.start[0] - 1, t.start[1]): last[2].append(s); last[0] = t.start[0]
                    else: last = [t.start[0], t.start[1], [s]]; rows.append((t.start[0], last[2]))
                elif t.type in (tokenize.STRING, tokenize.FSTRING_MIDDLE): rows.append((t.start[0], [x.strip() for x in t.string.splitlines()]))
        except (tokenize.TokenError, SyntaxError): rows = [(1, f.read_text('utf-8', 'replace').splitlines())]
        for line, text in rows:
            for i, r in enumerate(text):
                two = r + (' ' + text[i + 1] if i + 1 < len(text) and re.search(r'(?:from|of|on|by|see|:|\()\s*$', r) else '')
                for rule in (SAYS, TERMS):
                    whole = two; m = rule.search(two)
                    if not m and i + 1 < len(text): whole = r + ' ' + text[i + 1]; m = rule.search(whole)   # the words may break anywhere
                    if m and m.start() < max(1, len(r)): words = whole[m.start():][:160]; out.setdefault(key(package, words), (rel, line + i, words))
    return out


def problems(runtime, root=ROOT):
    sp, o, out = site(runtime), origins(root), []; short = lambda f: f.relative_to(sp if sp in f.parents else runtime)
    out += ['left out on purpose, but in the app: %s (%s)' % (what, short(f)) for what, f in gone(runtime, root)]
    out += ['not replaced by the own version: %s' % short(f) for f, now, want in pieces(sp) if now != want]
    have = {str(p.relative_to(sp).with_suffix('')) for d in ('mlx_vlm/models', 'mlx_vlm/speculative/drafters', 'mlx_lm/models') for p in (sp / d).glob('*') if (p.is_dir() or p.suffix == '.py') and not p.name.startswith('_')}
    out += ['new model code without a known origin: ' + k for k in sorted(have - set(o['kinds']))] + ['listed, but not in the app: ' + k for k in sorted(set(o['kinds']) - have)]
    out += ['no origin or licence named: ' + k for k, e in o['kinds'].items() if not e.get('origin') or not e.get('licence')]
    return out + ['nobody has looked at this yet: %s:%d %s' % v for k, v in said(sp).items() if k not in set(o['looked_at'])]


def remove(runtime):
    n = 0
    for what, f in list(gone(runtime)):
        if f.is_symlink() or f.is_file(): f.unlink(); n += 1
        elif f.is_dir(): shutil.rmtree(f); n += 1
    for f, now, want in list(pieces(site(runtime))):
        if now != want: f.write_text(want)
    return n


if __name__ == '__main__':
    a = sys.argv[1:]
    if len(a) != 2 or a[0] not in ('remove', 'check', 'looked') or not list(pathlib.Path(a[1]).glob('lib/python3.*/site-packages')): sys.exit(__doc__)
    runtime = pathlib.Path(a[1]).resolve()
    if a[0] == 'remove': print('Taken out: %d files and folders' % remove(runtime))
    elif a[0] == 'looked': print(json.dumps(sorted(said(site(runtime)))))
    else:
        bad = problems(runtime)
        for b in bad: print('ORIGINS: ' + b)
        print('%d points' % len(bad) if bad else 'Origins: every kind of model and every named source is one that was looked at'); sys.exit(bool(bad))

"""Everything a person can reach in an older version, and where it is now. features.py OLD-COMMIT [OUT.md]
Read from the program text of both versions: menu bar, Commands, pages of Preferences, settings, buttons, entries of menus, start tiles, and the requests the page can
send to the app. A name that is gone must stand in GONE with its new name or a reason; otherwise this test fails."""
import collections, pathlib, re, subprocess, sys
R = pathlib.Path(__file__).resolve().parents[2]; old = sys.argv[1]
git = lambda *a: subprocess.run(['git', '-C', R, *a], capture_output=True, text=True, check=True).stdout
def files(rev): names = [n for n in (git('ls-tree', '--name-only', rev) if rev else '\n'.join(f.name for f in R.iterdir())).split('\n') if re.search(r'\.js$|^studio\.(html|py)$', n)]; return {n: git('show', f'{rev}:{n}') if rev else (R/n).read_text() for n in sorted(names)}
def args(text, i):       # the arguments of a call that begins at i, strings and brackets respected
    out, depth, start, quote = [], 0, i, ''
    while i < len(text) and i - start < 6000:
        c = text[i]
        if quote:
            if c == '\\': i += 1
            elif c == quote: quote = ''
        elif c in '\'"`': quote = c
        elif c in '([{': depth += 1
        elif c in ')]}':
            if not depth: out.append(text[start:i]); return [a.strip() for a in out]
            depth -= 1
        elif c == ',' and not depth: out.append(text[start:i]); start = i + 1
        i += 1
    return out
WORDS = r"""'((?:[^'\\\n]|\\.)*)'|"((?:[^"\\\n]|\\.)*)\""""
clean = lambda t: re.sub(r"\\(['\"])", r'\1', t).strip()
def words(x): return [clean(a or b) for a, b in re.findall(WORDS, x)]
def within(text, i):     # the function around a place
    m = None
    for m in re.finditer(r"(?:^|[\s;,{(])(?:async )?(?:function (\w+)\(|(?:const|let|,)?\s*(\w+)=(?:async ?)?(?:\([^()]*\)|\w+)=>|([A-Z]\w+)\(\)\{)", text[max(0, i - 9000):i]): pass
    return next((g for g in m.groups() if g), '') if m else ''
def look(src):
    found = collections.OrderedDict()
    def add(kind, name, f, i):
        name = clean(name)
        if len(name) > 1 and re.search(r'[A-Za-z]', name): found.setdefault((kind, name), (f, src[f].count('\n', 0, i) + 1, within(src[f], i)))
    for f, t in src.items():
        if f == 'studio.py':
            a = t.index("menu=A.NSMenu.new()")
            for m in re.finditer(r"\('([^'\n]+)',(?:'[^'\n]*'|\"[^\"\n]*\"|None),'[^'\n]?'", t[a:a + 9000]): add('menu bar', m[1], f, a + m.start())
            for m in re.finditer(r"command\(\w+,'([^'\n]+)'", t): add('menu bar', m[1], f, m.start())
            for m in re.finditer(r"action==?'(\w+)'|action in \(([^)]*)\)", t):
                for n in [m[1]] if m[1] else words(m[2]): add('request to the app', n, f, m.start())
            continue
        for m in re.finditer(r"\b(btn|command|paneCommand|paneDropdown|paneToggle|toggle)\(", t):
            a = args(t, m.end()); k = m[1]
            if k == 'btn' and len(a) > 2:
                for x in (a[2], *a[4:5]): [add('button', w, f, m.start()) for w in words(x)]
            elif k in ('command', 'paneCommand') and len(a) > 1: [add('Commands' if k == 'command' else 'button', w, f, m.start()) for w in words(a[1])]
            elif k in ('paneDropdown', 'paneToggle') and len(a) > 1: [add('setting', w, f, m.start()) for w in words(a[0])]; [add('key of a setting', w, f, m.start()) for w in words(a[1])[:1]]
            if k == 'paneDropdown' and len(a) > 2: x = a[2] if a[2][:1] == '[' else (re.search(r'\b' + re.escape(a[2]) + r'=(\[[^\]]*\])', '\n'.join(src.values())) or [0, ''])[1]; [add('choice of a setting', w, f, m.start()) for w in words(x)]
        for m in re.finditer(r"\[(?:'[a-z0-9-]+'|[^\[\],]{1,40}\?'[a-z0-9-]+':'[a-z0-9-]+'),('(?:[^'\\\n]|\\.)+'|[^\[\]]{1,60}?'(?:[^'\\\n]|\\.)+')\s*,", t): [add('entry of a menu', w, f, m.start()) for w in words(m[1])]
        for m in re.finditer(r"setPref\('([\w.]+)'", t): add('key of a setting', m[1], f, m.start())
        for m in re.finditer(r"post\('(\w+)'|hubAsk\('(\w+)'", t): add('request to the app', m[1] or m[2], f, m.start())
        for m in re.finditer(r"\b(PAGES)=\{|\bPAGES\.(\w+)=|PAGES\['([^']+)'\]=", t):
            if m[1]:
                i, depth = m.end(), 0
                for n in re.finditer(r"[{}]|(?<![\w.])(['\w ]+?)\(\)(?=\{)", t[i:i + 60000]):
                    if n[0] == '{': depth += 1
                    elif n[0] == '}':
                        depth -= 1
                        if depth < 0: break
                    elif not depth: add('page of Preferences', n[1].strip("' "), f, i + n.start())
            else: add('page of Preferences', m[2] or m[3], f, m.start())
        if f == 'studio.html':
            for m in re.finditer(r"<(button|input|textarea|select)\b([^>]*)>([^<]*)", t):
                n = re.search(r'(?:title|aria-label|placeholder)=(?:"([^"]*)"|(\w+))', m[2]); add('button', (n and (n[1] or n[2])) or m[3], f, m.start())
        for m in re.finditer(r"data-lucide=[\w-]+></i>([A-Z][^<]{2,40})<", t): add('button', m[1], f, m.start())
    return found
GONE = {}
exec((pathlib.Path(__file__).with_name('features_gone.py')).read_text())
A, B = files(old), files(None); before, now = look(A), look(B); page = '\n'.join(B.values()); lines, bad, count = [], [], collections.Counter()
for (kind, name), (f, line, where) in before.items():
    count[kind] += 1; there = now.get((kind, name)); other = next(((k, v) for (k, n), v in now.items() if n == name), None)
    if there: at = '%s:%d %s' % there
    elif (kind, name) in GONE or name in GONE:
        to = GONE.get((kind, name)) or GONE[name]; at = to
        if to.startswith('now: '):
            n = to[5:].split(' | ')[0]; hit = next(((k, v) for (k, x), v in now.items() if x == n), None); assert hit or n in page, (name, 'its new name is not there', n); at = 'now "%s"%s%s' % (n, ' (%s:%d %s)' % hit[1] if hit else '', to[5 + len(n):].replace(' | ', ': '))
    elif other: at = 'as %s: %s:%d %s' % (other[0], *other[1])
    else: at = '**MISSING**'; bad.append((kind, name, '%s:%d %s' % (f, line, where)))
    lines.append((kind, name, '%s:%d %s' % (f, line, where), at))
new = collections.Counter(k for k, n in now if (k, n) not in before)
if len(sys.argv) > 2:
    cell = lambda t: t.replace('|', '\\|').replace('\n', ' '); o = ['# Everything a person can reach in %s, and where it is now' % old, '', 'Made by `.engineering/tests/features.py %s` from the program text of both versions (now: %s). It shows that a thing is there under its name or another; that it works is what the other tests are for.' % (old, git('describe', '--always', '--dirty').strip()), '', '| Kind | In the older version | Missing | New since |', '|---|---|---|---|']
    o += ['| %s | %d | %d | %d |' % (k, count[k], sum(b[0] == k for b in bad), new[k]) for k in count]
    for k in count: o += ['', '## ' + k, '', '| Name | %s | Now |' % old, '|---|---|---|'] + ['| %s | %s | %s |' % tuple(map(cell, l[1:])) for l in lines if l[0] == k]
    pathlib.Path(sys.argv[2]).write_text('\n'.join(o) + '\n')
for b in bad: print('MISSING', *b, sep=' | ')
print(dict(count), '%d missing' % len(bad)); sys.exit(bool(bad))

"""Text contrast of the colour tokens in every theme, by the WCAG 2.2 formula (4.5:1 for normal text).
Reads the tokens from studio.html, so a changed colour is checked the next time this runs."""
import pathlib, re, sys
ROOT = pathlib.Path(__file__).resolve().parents[3]
h = (ROOT / 'studio.html').read_text(); css = h[:h.index('<script')]
def tokens(sel):
    m = re.search(re.escape(sel) + r'\{([^}]*)\}', css); assert m, sel
    return dict(re.findall(r'--([a-z]+):(#[0-9a-fA-F]{3,8})', m.group(1)))
def rgb(c):
    c = c.lstrip('#'); c = ''.join(x * 2 for x in c) if len(c) == 3 else c
    return [int(c[i:i + 2], 16) / 255 for i in (0, 2, 4)]
def lum(c):
    return sum(w * (v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4) for w, v in zip((0.2126, 0.7152, 0.0722), rgb(c)))
def ratio(a, b):
    x, y = sorted((lum(a), lum(b)), reverse=True); return (x + 0.05) / (y + 0.05)
light = tokens(':root')
themes = {'light': light}
for name in ('dark', 'black', 'forest', 'dusk', 'lamp', 'lampdark', 'contrast'):
    t = dict(themes['dark']) if name in ('black', 'lampdark', 'contrast') else dict(light)
    t.update(tokens('.' + name)); themes[name] = t
accents = sorted(set(re.findall(r"#[0-9a-f]{6}", h[h.index("Accent"):h.index("Accent") + 0]) or re.findall(r"'(#[0-9a-f]{6})'", h[h.find("accent"):])))[:0]
acc = re.search(r"\[((?:'#[0-9a-f]{6}',?){3,})\]", h); accents = re.findall(r'#[0-9a-f]{6}', acc.group(1)) if acc else [light['accent']]
own = dict(zip(('forest', 'dusk'), re.findall(r"'(#[0-9a-f]{6})'", h[h.index("setProperty('--accent'"):h.index("setProperty('--accent'") + 120])))   # accents that only the Deep Forest and Dusk themes use by default
own.update(zip(('lampdark', 'lamp'), re.findall(r"lampNight\?'(#[0-9a-f]{6})':t\.startsWith\('Lighthouse'\)\?'(#[0-9a-f]{6})'", h)[0]))   # and those of Lighthouse
assert len(own) == 4, own
bad = 0; n = 0
def check(name, value, need):
    global bad, n; n += 1; ok = value >= need
    print(('PASS  ' if ok else 'FAIL  ') + '%-58s %.2f : 1 (needs %.1f)' % (name, value, need)); bad += not ok
for name, t in themes.items():
    for fg in ('text', 'muted'):
        for bg in ('bg', 'side', 'card'):
            check('%s: %s on %s' % (name, fg, bg), ratio(t[fg], t[bg]), 4.5)
def mix(a, pct, b='#ffffff'):
    return '#' + ''.join('%02x' % round(255 * (x * pct / 100 + y * (1 - pct / 100))) for x, y in zip(rgb(a), rgb(b)))
dark_ink = re.search(r'\.dark\{--ink:color-mix\(in srgb,var\(--accent\) (\d+)%,white\)', css)
assert dark_ink and '--ink:var(--accent)' in css, 'the foreground accent token (--ink) is missing'
assert not re.search(r'[^-]color:var\(--accent\)', css), 'text or icons coloured with --accent directly; use --ink'
for a in accents + list(own.values()):
    check('white label on accent button %s' % a, ratio('#ffffff', a), 4.5)
    for name, t in themes.items():
        if a in own.values() and own.get(name) != a: continue
        ink = a if name in ('light', 'lamp') else mix(a, int(dark_ink.group(1)))
        for bg in ('bg', 'card', 'side'):
            check('%s: link and icon colour for accent %s on %s' % (name, a, bg), ratio(ink, t[bg]), 4.5)
for bg in ('line',):   # in High Contrast a line colour is also a solid background
    for fg in ('text', 'muted'): check('contrast: %s on %s' % (fg, bg), ratio(themes['contrast'][fg], themes['contrast'][bg]), 4.5)
print('\ncontrast: %d passed, %d failed, %d total; accents checked: %s' % (n - bad, bad, n, ', '.join(accents)))
sys.exit(1 if bad else 0)

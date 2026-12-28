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
for name in ('dark', 'black', 'forest', 'dusk', 'lamp', 'lampdark', 'contrast', 'warm', 'warmdark'):
    t = dict(themes['dark']) if name in ('black', 'lampdark', 'contrast', 'warmdark') else dict(light)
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
warm_ink = re.search(r'\.warm\{--ink:color-mix\(in srgb,var\(--accent\) (\d+)%,black\)', css); assert warm_ink
assert dark_ink and '--ink:var(--accent)' in css, 'the foreground accent token (--ink) is missing'
assert not re.search(r'[^-]color:var\(--accent\)', css), 'text or icons coloured with --accent directly; use --ink'
for a in accents + list(own.values()):
    check('white label on accent button %s' % a, ratio('#ffffff', a), 4.5)
    for name, t in themes.items():
        if a in own.values() and own.get(name) != a: continue
        ink = a if name in ('light', 'lamp') else mix(a, int(warm_ink.group(1)), '#000000') if name == 'warm' else mix(a, int(dark_ink.group(1)))
        for bg in ('bg', 'card', 'side'):
            check('%s: link and icon colour for accent %s on %s' % (name, a, bg), ratio(ink, t[bg]), 4.5)
# The usual look has yellow buttons: dark text on them, links in the text colour, and roles of its own for focus and state.
sun = re.search(r"warmNight\?'(#[0-9a-f]{6})':warm\?'(#[0-9a-f]{6})'", h); assert sun, 'the yellow of the usual look is missing'
roles = lambda sel: dict(re.findall(r'--([a-z-]+):(#[0-9a-f]{3,8})', re.search(r'(?:^|\})' + re.escape(sel) + r'\{([^}]*)\}', css, re.M).group(1)))
sunny = roles('.sunny'); assert '--ink:var(--text)' in css and 'color:var(--on-accent)' in css
for name, yellow, hover in (('warmdark', sun[1], roles('.sunny.warmdark')['accent-hover']), ('warm', sun[2], sunny['accent-hover'])):
    t, r = themes[name], roles('.' + name)
    for label, c in (('button', yellow), ('button under the pointer', hover)):
        check('%s: dark text on the yellow %s' % (name, label), ratio(sunny['on-accent'], c), 4.5)
        assert lum(sunny['on-accent']) < lum(c), 'text on yellow must be the darker one'
    for bg in ('bg', 'side', 'card'):
        for fg in ('live', 'ok', 'wait', 'problem'): check('%s: %s on %s' % (name, fg, bg), ratio(r[fg], t[bg]), 4.5)
        for fg in ('focus', 'accent-edge'): check('%s: %s ring or edge on %s' % (name, fg, bg), ratio(r[fg], t[bg]), 3)
code = css + (ROOT / 'workspace.css').read_text(); shades = lambda dark: re.findall(r'(?:^|[},])' + ('\\.dark ' if dark else '') + r'\.hljs-(?:built_in|number)\{color:(#[0-9a-f]{6})\}', code, re.M); assert len(shades(False)) == len(shades(True)) == 2, (shades(False), shades(True))
assert not re.search(r'\.(?:warm|lamp) \.hljs-', code), 'a look with code colours of its own has to be checked here'
for name, t in themes.items():
    for fg in shades(name not in ('light', 'lamp', 'warm')): check('%s: code colour %s on side' % (name, fg), ratio(fg, t['side']), 4.5)
for bg in ('line',):   # in High Contrast a line colour is also a solid background
    for fg in ('text', 'muted'): check('contrast: %s on %s' % (fg, bg), ratio(themes['contrast'][fg], themes['contrast'][bg]), 4.5)
print('\ncontrast: %d passed, %d failed, %d total; accents checked: %s' % (n - bad, bad, n, ', '.join(accents)))
sys.exit(1 if bad else 0)

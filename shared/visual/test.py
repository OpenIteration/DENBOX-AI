"""Tests compare.py on the measurements in reference/, made by shoot.mjs from the app and the website: other letters pass, real changes are named."""
import copy, json, pathlib, runpy
HERE = pathlib.Path(__file__).resolve().parent
C = runpy.run_path(str(HERE / 'compare.py')); S = C['STATES']; read = C['read']
real = {side: read(HERE / 'reference' / (side + '.json')) for side in ('app', 'web')}; known = read(HERE / 'known.json')['gaps']

# The states: the same looks and the same names of parts on both sides, and what the card asks for is among the looks
for name, s in S['states'].items():
    assert list(s['app']['parts']) == list(s['web']['parts']) and s['text'] in s['app']['parts'], name
    assert s['app']['chat'] in ('empty', 'lamps') and not s['web']['at'].startswith('/'), name
looks = S['looks'].values()
assert {l['size'] for l in looks} == set(S['sizes']['app']) == set(S['sizes']['web']) and {l['scheme'] for l in looks} == {'light', 'dark'}
assert {l['motion'] for l in looks} == {'full', 'reduced'} and {l['text'] for l in looks} == {100, 125}
assert all(set(k) == {'side', 'state', 'looks', 'what', 'why'} and k['why'] and k['state'] in S['states'] and set(k['looks']) <= set(S['looks']) for k in known)

# What was measured keeps the rules, apart from the known gaps, and a known gap that is gone is noticed
for side, m in real.items():
    new, old, gone = C['sort'](side, C['rules'](m), known); assert not new and not gone and len(old) == sum(len(k['looks']) for k in known if k['side'] == side), (side, new, gone)
    assert C['differences'](m, m) == []
assert C['sort']('app', [], known)[2] and C['sort']('web', [], known)[2] == []

def letters(m, by):
    """The same page with letters that are wider by this share: longer lines where there is room, more lines where there is none."""
    m = copy.deepcopy(m)
    for looks in m['states'].values():
        for x in looks.values():
            down = 0
            for name, p in x['parts'].items():
                if name == 'menu': continue
                left, top, width, height = p['box']; more = 0
                if p['lines'] > 1: more = -(-p['lines'] * by // 1) if by > 0 else -(p['lines'] * -by // 1)
                elif left + width * (1 + by) < x['view'][0]: width *= 1 + by
                p['lines'] += int(more); p['box'] = [left, top + down, width, height + more * p['size'] * 1.5]; down += more * p['size'] * 1.5
    return m
for side, m in real.items():
    for by in (-.08, -.04, .04, .08): assert C['differences'](m, letters(m, by)) == [], (side, by, C['differences'](m, letters(m, by))[:3])

def spoil(side, state, look, change):
    m = copy.deepcopy(real[side]); x = m['states'][state][look]; change(x, x['parts']); return m
def named(side, state, look, change, rule=None, differs=None):
    m = spoil(side, state, look, change)
    if rule: found = C['sort'](side, C['rules'](m), known)[0]; assert (state, look, rule) in found, (rule, found)
    if differs:
        found = C['differences'](real[side], m); assert found and all(f[:2] == (state, look) for f in found) and any(f[2].startswith(differs) for f in found), (differs, found)
def put(part, i, by): return lambda x, p: p[part]['box'].__setitem__(i, p[part]['box'][i] + by)
def key(part, k, v): return lambda x, p: p[part].__setitem__(k, v)
named('app', 'start', 'normal-light', lambda x, p: p.pop('action'), 'action cannot be seen', 'action is gone')
named('web', 'reading', 'small-light', lambda x, p: x.update(sideways=True), 'the page is wider than the window', 'the page is wider')
named('web', 'start', 'normal-dark', lambda x, p: x.update(scheme='light'), 'is light, not dark', 'was dark, is light')
named('app', 'reading', 'normal-still', lambda x, p: x.update(moves=['.foam']), 'still moves with Reduce Motion: .foam')
named('web', 'privacy', 'small-dark-large-text-still', key('text', 'size', 17), 'text does not grow with larger text', 'text: letters of 17')
named('app', 'reading', 'wide-light', key('text', 'size', 10), 'text has letters of 10 points', 'text: letters of 10')
named('web', 'start', 'small-light', put('action', 0, 300), 'action leaves the window', 'action: left edge')
named('app', 'reading', 'small-light', key('title', 'cut', True), 'title is cut off', 'title is cut off')
named('web', 'nothing-found', 'normal-light', put('text', 1, 200), 'text stands below action', 'text: top')
named('app', 'privacy', 'normal-light', put('text', 0, -170), None, 'menu is no longer left of text')
named('app', 'start', 'wide-light', key('title', 'says', 'Welcome'), None, 'title says "Welcome"')
named('web', 'start', 'wide-light', put('text', 2, -150), None, 'text: width')
named('web', 'privacy', 'wide-light', key('text', 'lines', 9), None, 'text: 9 lines, were 3')
named('web', 'start', 'normal-light', lambda x, p: x.update(view=[1000, 700]), 'measured at 1000 x 700', 'the windows are not equally large')
less = copy.deepcopy(real['app']); del less['states']['start']['wide-light']; assert ('start', 'wide-light', 'was not measured') in C['rules'](less) and C['differences'](real['app'], less) == [('start', 'wide-light', 'was measured only before')]
try: C['differences'](real['app'], real['web']); raise AssertionError('the app was compared with the website')
except SystemExit: pass
print('PASS visual states: %d states in %d looks match by name, wider and narrower letters are no difference, 15 spoiled pages are named, %d known gaps' % (len(S['states']), len(S['looks']), sum(len(k['looks']) for k in known)))

"""Compares what shoot.mjs measured, and names what differs. Only the standard library.
   python compare.py <measured.json>                 against the rules every look must keep, on the app and on the website
   python compare.py <earlier.json> <later.json>     the same side twice: before and after a change, or on two systems

Two systems never draw letters equally wide: a line breaks elsewhere, and what stands below it moves. So places and sizes may
differ by a share of themselves, and the number of lines by one in five. What must stay is which parts are there, what they say,
how they stand to each other, the size of the letters, light or dark, and that nothing leaves the page.
Known gaps are in known.json with a reason. A known gap that is gone must be taken out there."""
import json, pathlib, sys

HERE = pathlib.Path(__file__).resolve().parent
read = lambda f: json.loads(pathlib.Path(f).read_text('utf-8'))
STATES = read(HERE / 'states.json')
WIDER, MOVED, PLACE = .12, .15, 12      # letters may be 12 percent wider, places below them move by 15 percent, and 12 points are never a difference
READABLE, GROWN = 11.5, 1.15            # the smallest letters for reading, and what large text (125 percent) must at least do to them


def rules(m):
    """What is wrong in one measured file: [(state, look, what)]. The same rules for both sides, that is what makes them match."""
    side, out = m['side'], []
    for name, state in STATES['states'].items():
        for look, l in STATES['looks'].items():
            say = lambda what: out.append((name, look, what))
            x = m['states'].get(name, {}).get(look)
            if x is None: say('was not measured'); continue
            if x['view'] != STATES['sizes'][side][l['size']]: say('measured at %s x %s' % tuple(x['view'])); continue
            for part in state[side]['parts']:
                if part not in x['parts']: say('%s cannot be seen' % part)
            if x['sideways']: say('the page is wider than the window')
            for part, p in x['parts'].items():
                left, width = p['box'][0], p['box'][2]
                if left < -1 or left + width > x['view'][0] + 1: say('%s leaves the window' % part)
                if p['cut']: say('%s is cut off' % part)
            order = [k for k in state[side]['parts'] if k != 'menu' and k in x['parts']]
            for a, b in zip(order, order[1:]):
                if side == 'web' and x['parts'][a]['box'][1] > x['parts'][b]['box'][1]: say('%s stands below %s' % (a, b))
            if l['motion'] == 'reduced' and x['moves']: say('still moves with Reduce Motion: ' + ', '.join(x['moves']))
            text = x['parts'].get(state['text'])
            if not text: continue
            if x['scheme'] != l['scheme']: say('is %s, not %s' % (x['scheme'], l['scheme']))
            if text['size'] < READABLE: say('%s has letters of %s points' % (state['text'], text['size']))
            if l['text'] > 100:
                usual = next((k for k, u in STATES['looks'].items() if u['size'] == l['size'] and u['text'] == 100), None)
                before = m['states'][name].get(usual, {}).get('parts', {}).get(state['text'])
                if before and text['size'] < before['size'] * GROWN: say('%s does not grow with larger text' % state['text'])
    return out


def places(a, b):
    """How part a stands to part b, as far as it is clear: beside or above, never both by a hair."""
    ax, ay, aw, ah = a['box']; bx, by, bw, bh = b['box']
    return dict(left=ax + aw <= bx + 1, right=bx + bw <= ax + 1, above=ay + ah <= by + 1, below=by + bh <= ay + 1)


def differences(a, b):
    """What differs between two measurements of the same side: [(state, look, what)]. a is the one to go by."""
    out = []
    if a['side'] != b['side']: raise SystemExit('One is the app and one is the website. Check each by itself: the rules are the same for both.')
    for name in STATES['states']:
        for look in STATES['looks']:
            say = lambda what: out.append((name, look, what))
            x, y = (m['states'].get(name, {}).get(look) for m in (a, b))
            if x is None and y is None: continue
            if x is None or y is None: say('was measured only ' + ('before' if y is None else 'later')); continue
            if x['view'] != y['view']: say('the windows are not equally large'); continue
            if x['scheme'] != y['scheme']: say('was %s, is %s' % (x['scheme'], y['scheme']))
            if x['sideways'] != y['sideways']: say('the page is wider than the window' if y['sideways'] else 'the page fits now')
            p, q = x['parts'], y['parts']
            for part in p.keys() - q.keys(): say('%s is gone' % part)
            for part in q.keys() - p.keys(): say('%s is new' % part)
            both = [k for k in p if k in q]
            for part in both:
                u, v = p[part], q[part]
                if (u['says'], u['length']) != (v['says'], v['length']): say('%s says "%s", not "%s"' % (part, v['says'], u['says']))
                if abs(u['size'] - v['size']) > .5: say('%s: letters of %s points, were %s' % (part, v['size'], u['size']))
                if abs(u['lines'] - v['lines']) > max(1, u['lines'] * .2): say('%s: %d lines, were %d' % (part, v['lines'], u['lines']))
                if u['cut'] != v['cut']: say('%s is %s' % (part, 'cut off' if v['cut'] else 'no longer cut off'))
                wide, view = u['box'][2], x['view'][0]
                line = max(u['size'], v['size']) * 1.7 * max(1, abs(u['lines'] - v['lines']))     # one line more makes the part that much higher
                above = sum(abs(p[k]['box'][3] - q[k]['box'][3]) for k in both if places(p[k], u)['above'])     # what grew above pushes this down
                for what, i, allowed in (('left edge', 0, PLACE + view * .02), ('width', 2, PLACE + wide * WIDER), ('top', 1, PLACE + u['box'][1] * MOVED + above), ('height', 3, PLACE + u['box'][3] * WIDER + line)):
                    if abs(u['box'][i] - v['box'][i]) > allowed + (wide * WIDER if i == 0 and wide < view / 4 else 0):
                        say('%s: %s %g, was %g' % (part, what, v['box'][i], u['box'][i]))
            for i, s in enumerate(both):
                for t in both[i + 1:]:
                    was, now = places(p[s], p[t]), places(q[s], q[t])
                    for k in was:
                        if was[k] and not now[k]: say('%s is no longer %s %s' % (s, {'left': 'left of', 'right': 'right of'}.get(k, k), t))
    return out


def sort(side, found, known):
    """Splits what was found into new and known, and adds the known gaps that no longer exist."""
    mine = {(k['state'], look, k['what']) for k in known if k['side'] == side for look in k['looks']}
    return [f for f in found if f not in mine], [f for f in found if f in mine], sorted(mine - set(found))


def main(files):
    if len(files) not in (1, 2): raise SystemExit(__doc__)
    m = [read(f) for f in files]; side = m[0]['side']
    if len(m) == 2: new, old, gone = differences(*m), [], []
    else: new, old, gone = sort(side, rules(m[0]), read(HERE / 'known.json')['gaps'])
    for tag, rows in (('known', old), ('GONE ', gone), ('FAIL ', new)):
        for state, look, what in rows: print('%s %s, %s, %s: %s' % (tag, side, state, look, what))
    print('%s: %d differences, %d known gaps%s' % (side, len(new), len(old), ', %d to take out of known.json' % len(gone) if gone else ''))
    return 1 if new or gone else 0


if __name__ == '__main__': sys.exit(main(sys.argv[1:]))

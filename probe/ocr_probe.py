"""Which cells of a large table does Apple Vision lose, and with which way of asking? For one run on GitHub's macOS 15. This branch is never merged.
Made-up pictures only. One line for each way: cells found, by column (Berth, rope, euros, 100 each), lines, confidence, size of the letters, seconds,
and the rows that are missing. Most important ways first; what does not fit into the time is named at the end."""
import collections, os, pathlib, platform, runpy, sys, tempfile, time
from PIL import Image, ImageDraw, ImageFont
import Foundation as F, Quartz, Vision as V
O = runpy.run_path(str(pathlib.Path(__file__).resolve().parents[1] / 'ocr.py')); G = O['read'].__globals__
FONT = '/System/Library/Fonts/Supplemental/Arial Unicode.ttf'; BEGAN = time.monotonic(); BUDGET = float(os.environ.get('PROBE_SECONDS', 660)); NAMES = ('Berth %d', 'rope %d', '%d euros')
out, left, found = [], [], {}


def say(text): out.append(text); print(text, flush=True)


def table(at=(200, 1600, 3000), names=NAMES, rows=100, size=(4400, 5400), font=44, step=53, more='', ruled=False):
    im = Image.new('RGB', size, 'white'); d = ImageDraw.Draw(im); f = ImageFont.truetype(FONT, font)
    for n in range(rows):
        for x, c in zip(at, names): d.text((x, 50 + step * n), c % (n + 101) + more, fill='black', font=f)
    if ruled:
        for x in at: d.line((x - 60, 0, x - 60, size[1]), fill='black', width=3)
    return im


def handler(p): return V.VNImageRequestHandler.alloc().initWithURL_options_(F.NSURL.fileURLWithPath_(str(p)), F.NSDictionary.dictionary())


def ask(h, regions, guess=True, languages=None, height=None, revision=None, correct=None, level=None, apart=False, device=None):
    """[(region, lines)] as ocr.py makes them, with one thing changed. apart: one call of Vision for each region instead of one for all."""
    reqs = O['_requests'](regions, guess)
    for r in reqs:
        if revision: r.setRevision_(revision)
        if languages: r.setRecognitionLanguages_(languages)
        if height is not None: r.setMinimumTextHeight_(height)
        if correct is not None: r.setUsesLanguageCorrection_(correct)
        if level is not None: r.setRecognitionLevel_(level)
        if device:
            for stage, able in r.supportedComputeStageDevicesAndReturnError_(None)[0].items():
                for d in able:
                    if device in type(d).__name__: r.setComputeDevice_forComputeStage_(d, stage)
    for group in ([[r] for r in reqs] if apart else [reqs]):
        ok, why = h.performRequests_error_(group, None)
        if not ok: say('      Vision refused: %s' % why)
    return [(r or (0, 0, 1, 1), O['_lines'](q, r or (0, 0, 1, 1))) for q, r in zip(reqs, regions)]


def spans(v):
    o = []
    for n in v:
        if o and o[-1][1] == n - 1: o[-1][1] = n
        else: o.append([n, n])
    return ','.join(str(a) if a == b else '%d-%d' % (a, b) for a, b in o[:9]) + (',…' if len(o) > 9 else '')


def tell(name, lines, seconds, more='', names=NAMES, rows=100, suffix=''):
    texts = collections.Counter(l[0] for l in lines); cols = [[n for n in range(rows) if c % (n + 101) + suffix in texts] for c in names]; found[name] = {(c, n) for c, col in enumerate(cols) for n in col}
    cells = {c % (n + 101) + suffix for c in names for n in range(rows)}; other = [l for l in lines if l[0] not in cells]; sure = [l[6] for l in lines]; twice = sum(texts[c] - 1 for c in cells if texts[c] > 1)
    miss = '; '.join('%s %s' % (c.replace('%d', '').strip(), spans([n + 1 for n in range(rows) if n not in col])) for c, col in zip(names, cols) if len(col) < rows)
    size = sorted(l[4] for l in lines)[len(lines) // 2] if lines else 0
    say('%-40s %3d = %s | lines %d%s%s | sure %.2f, least %.2f | size %.4f | %.1f s%s%s' % (name, sum(map(len, cols)), '+'.join(str(len(c)) for c in cols), len(lines), ', twice %d' % twice if twice else '', more, sum(sure) / max(1, len(sure)), min(sure, default=0), size, seconds,
        ' | missing ' + miss if miss else '', ' | other %d: %s' % (len(other), ', '.join('%r at %.2f %.2f sure %.2f' % (l[0][:24], l[1], l[2], l[6]) for l in other[:3])) if other else ''))


def way(name, f):
    if time.monotonic() - BEGAN > BUDGET: left.append(name); return
    t = time.monotonic()
    try: r = f()
    except Exception as e: say('%-40s broke off: %s: %s' % (name, type(e).__name__, str(e)[:200])); return
    lines, more = r if isinstance(r, tuple) else (r, {}); tell(name, lines, time.monotonic() - t, **more)


def grid(h, down, across, over=O['OVER'], **k):
    """Fields of the page; a line belongs to the field its middle is in. Says how many lines that rule drops."""
    cut = lambda n: [(max(0, i / n - over * (n > 1)), min(1, (i + 1) / n + over * (n > 1)), i / n, (i + 1) / n) for i in range(n)]
    fields = [(x, y) for y in cut(down) for x in cut(across)]; got = ask(h, [None if down == across == 1 else (x[0], y[0], x[1] - x[0], y[1] - y[0]) for x, y in fields], **k); kept, all_ = [], []
    for (x, y), (_, lines) in zip(fields, got):
        all_ += lines; kept += [l for l in lines if x[2] <= l[1] + l[3] / 2 < x[3] and y[2] <= l[2] + l[4] / 2 < y[3]]
    lost = {l[0] for l in all_} - {l[0] for l in kept}; return kept, dict(more=', dropped with the overlap %d%s' % (len(all_) - len(kept), ', never kept: %d %s' % (len(lost), sorted(lost)[:4]) if lost else ''))


def by_code(h, p):
    """ocr.py as it is, telling which reading it took."""
    steps = []; real = {n: G[n] for n in ('_whole', '_strips', '_better')}
    G['_whole'] = lambda *a: steps.append('whole %d' % len(r := real['_whole'](*a))) or r
    G['_strips'] = lambda h, g, n, *a: steps.append('strips %d: %d' % (n, len(r := real['_strips'](h, g, n, *a)))) or r
    G['_better'] = lambda a, b: steps.append('takes ' + ('strips' if (r := real['_better'](a, b)) is b else 'whole')) or r
    try: lines = O['_read'](h, p, True)
    finally: G.update(real)
    return lines, dict(more=' (%s)' % ', '.join(steps))


def cropped(p, n, zoom=1, across=1):
    """Real pieces of the picture instead of regions of interest."""
    im = Image.open(p); w, h = im.size; kept = []
    with tempfile.TemporaryDirectory() as t:
        for k in range(n):
            for j in range(across):
                piece = im.crop((max(0, int(w * j / across) - 90 * (across > 1)), max(0, int(h * k / n) - 60), min(w, int(w * (j + 1) / across) + 90 * (across > 1)), min(h, int(h * (k + 1) / n) + 60)))
                if zoom != 1: piece = piece.resize((round(piece.width * zoom), round(piece.height * zoom)), Image.LANCZOS)
                q = pathlib.Path(t) / ('%d-%d.png' % (k, j)); piece.save(q); kept += ask(handler(q), [None])[0][1]
    return kept


def ledger():
    """The other page of the test: 200 lines of running text in two columns."""
    im = Image.new('RGB', (4400, 5400), 'white'); d = ImageDraw.Draw(im); f = ImageFont.truetype(FONT, 44)
    for n in range(200): d.text((60 + 2200 * (n // 100), 50 + 53 * (n % 100)), LINE % (n + 1), fill='black', font=f)
    return im


LINE = 'Entry %d of the made-up harbour ledger lists ropes, timber and lamp oil.'
fields_of = {}


def filled(h, base, down, across, side, guess=True, over=.04):
    """A possible correction: what the app takes now, and from fields of the page only what stands where nothing was read. Words cut by a field are not taken."""
    if side: down, across = across, down
    cut = lambda n: [(max(0, i / n - over * (n > 1)), min(1, (i + 1) / n + over * (n > 1))) for i in range(n)]; fields = [(x[0], y[0], x[1] - x[0], y[1] - y[0]) for y in cut(down) for x in cut(across)]
    lines = list(base); covers = lambda a, b: a[1] - .001 <= b[1] + b[3] / 2 <= a[1] + a[3] + .001 and a[2] - .001 <= b[2] + b[4] / 2 <= a[2] + a[4] + .001; new = 0
    for (x, y, w, h_), got in ask(h, fields, guess):
        for l in got:
            if x > 0 and l[1] < x + .002 or x + w < 1 and l[1] + l[3] > x + w - .002 or y > 0 and l[2] < y + .001 or y + h_ < 1 and l[2] + l[4] > y + h_ - .001: continue
            if l[6] >= .75 and not any(covers(a, l) or covers(l, a) for a in lines): lines.append(l); new += 1
    return lines, new


def tried(name, im, cells, p, angles=(0, 90, 180, 270)):
    """The reading of the app for a turned page, and the same page with the possible correction, for several numbers of fields."""
    for a in angles:
        if time.monotonic() - BEGAN > BUDGET: left.append('%s turned %d' % (name, a)); continue
        im.rotate(a, expand=True).save(p); t = time.monotonic(); base = O['_read'](handler(p), p, True); took = time.monotonic() - t; count = lambda ls: len(set(cells) & {l[0] for l in ls}); words = ['now %d of %d, %d lines, %.1f s' % (count(base), len(cells), len(base), took)]
        side = O['_lie'](base)[0] if base else bool(a % 180)
        for d, c in ((5, 3), (3, 3), (4, 4), (3, 2), (1, 3)):
            t = time.monotonic(); ls, new = filled(handler(p), base, d, c, side); words.append('%d x %d: %d (%d new, %d of them wrong) %.1f s' % (d, c, count(ls), new, sum(l[0] not in cells for l in ls[len(base):]), time.monotonic() - t))
        say('%s turned %d | %s' % (name, a, ' | '.join(words)))


def main():
    r = V.VNRecognizeTextRequest; q = r.new()
    say('macOS %s, %s, %d processors, %.0f GB; Python %s' % (platform.mac_ver()[0], platform.machine(), os.cpu_count(), os.sysconf('SC_PAGE_SIZE') * os.sysconf('SC_PHYS_PAGES') / 2**30, platform.python_version()))
    revisions = [n for n in range(1, 9) if r.supportedRevisions().containsIndex_(n)]
    say('text recognition: revision %d of %s; languages at first %s; correction %s; least height %s' % (q.revision(), revisions, list(q.recognitionLanguages()), q.usesLanguageCorrection(), q.minimumTextHeight()))
    try: say('computes on: %s' % {str(k)[-12:]: [type(d).__name__ for d in v] for k, v in q.supportedComputeStageDevicesAndReturnError_(None)[0].items()})
    except Exception as e: say('computes on: not told (%s)' % type(e).__name__)
    with tempfile.TemporaryDirectory() as t:
        t = pathlib.Path(t).resolve()
        def put(name, im): p = t / (name + '.png'); im.save(p); return p
        plain = table(); p = put('table', plain); h = handler(p)
        say('\n-- the page of the test, as ocr.py reads it now'); way('ocr.py as it is', lambda: by_code(handler(p), p)); way('whole page', lambda: ask(h, [None])[0][1]); way('whole page, again', lambda: ask(handler(p), [None])[0][1])
        say('\n-- strips from side to side')
        for n in (5, 6, 2, 3, 4, 8, 10, 12, 7, 9, 11): way('strips %d' % n, lambda: grid(handler(p), n, 1))
        say('\n-- cut across the columns too: down x across')
        for a, b in ((5, 2), (5, 3), (3, 3), (3, 2), (1, 2), (1, 3), (2, 2), (4, 4), (8, 2), (8, 3)): way('fields %d x %d' % (a, b), lambda: grid(handler(p), a, b))
        say('\n-- each column alone')
        for k, x in enumerate((200, 1600, 3000)): way('column %d as region' % (k + 1), lambda: ask(h, [((x - 100) / 4400, 0, 700 / 4400, 1)])[0][1]); way('column %d in strips of 5' % (k + 1), lambda: [l for _, ls in ask(h, [((x - 100) / 4400, i / 5, 700 / 4400, .2) for i in range(5)]) for l in ls])
        for k in range(3): one = put('one%d' % k, table(at=(200, 1600, 3000)[k:k + 1], names=NAMES[k:k + 1])); way('only column %d on the page' % (k + 1), lambda: (ask(handler(one), [None])[0][1], dict(names=NAMES[k:k + 1])))
        say('\n-- two readings together (no new reading)')
        for a, b in (('whole page', 'strips 5'), ('whole page', 'strips 6'), ('strips 5', 'strips 6'), ('strips 5', 'strips 8'), ('strips 5', 'fields 1 x 3'), ('strips 5', 'fields 5 x 2'), ('whole page', 'fields 5 x 2'), ('strips 8', 'fields 5 x 3')):
            if a in found and b in found: say('%-40s %3d (%d and %d)' % (a + ' + ' + b, len(found[a] | found[b]), len(found[a]), len(found[b])))
        say('\n-- a possible correction: the reading of now, and from fields only what stands where nothing was read')
        tried('table', plain, [c % (n + 101) for c in NAMES for n in range(100)], t / 'tried.png'); tried('running text', ledger(), [LINE % (n + 1) for n in range(200)], t / 'tried.png')
        one = table(at=(3000,), names=NAMES[2:]); tried('one column', one, [NAMES[2] % (n + 101) for n in range(100)], t / 'tried.png', (0,))
        say('\n-- other settings')
        for name, k in (('no guess', dict(guess=False)), ('English fixed', dict(guess=False, languages=['en-US'])), ('least height .002', dict(height=.002)), ('least height .006', dict(height=.006)), ('least height .02', dict(height=.02)), ('no correction', dict(correct=False)), ('one call for each strip', dict(apart=True)),
                        *(('revision %d' % n, dict(revision=n, guess=n > 2)) for n in revisions if n != r.new().revision()), ('on the processor only', dict(device='CPU')), ('on the graphics chip only', dict(device='GPU')), ('fast level', dict(level=V.VNRequestTextRecognitionLevelFast, guess=False))):
            way('whole, ' + name, lambda: ask(handler(p), [None], **k)[0][1]); way('strips 5, ' + name, lambda: grid(handler(p), 5, 1, **k))   # a new handler: Vision remembers what it has read
        say('\n-- the place or the words? other gaps and other cells')
        for name, k in (('columns in another order', dict(names=('%d euros', 'Berth %d', 'rope %d'))), ('three times the same word', dict(names=('Berth %d', 'Berth 5%d', 'Berth 7%d'))), ('columns 700 apart', dict(at=(200, 900, 1600))), ('columns 1000 apart', dict(at=(200, 1200, 2200))), ('longer cells', dict(more=' at the old pier')), ('lines between the columns', dict(ruled=True)), ('50 rows, twice as far apart', dict(rows=50, step=106)), ('letters half as large again', dict(font=66, step=80, rows=66))):
            q = put('other', table(**k)); see = dict(names=k.get('names', NAMES), rows=k.get('rows', 100), suffix=k.get('more', ''))
            way(name + ', whole', lambda: (ask(handler(q), [None])[0][1], see)); way(name + ', strips 5', lambda: (grid(handler(q), 5, 1)[0], see))
        say('\n-- the rest of tests/test_ocr.py that has not been reached there')
        def turned(angle, blind=False):
            q = put('turned', plain.rotate(angle, expand=True)); real = G['_whole']
            if blind: G['_whole'] = lambda *a: []
            try: return O['_read'](handler(q), q, True)
            finally: G['_whole'] = real
        for a in (90, 180, 270): way('ocr.py, turned by %d' % a, lambda: turned(a))
        for a in (0, 90, 180, 270): way('ocr.py without a whole page, %d' % a, lambda: turned(a, True))
        for a in (90, 180, 270):
            q = put('side', plain.rotate(a, expand=True)); way('turned %d, whole' % a, lambda: ask(handler(q), [None])[0][1]); way('turned %d, fields %s' % (a, '3 x 5' if a % 180 else '5 x 3'), lambda: grid(handler(q), *((3, 5) if a % 180 else (5, 3))))
        say('\n-- real pieces of the picture instead of regions')
        for name, a in (('5 pieces', (5,)), ('5 pieces, twice as large', (5, 2)), ('5 pieces, half as large', (5, .5)), ('5 x 3 pieces', (5, 1, 3))): way(name, lambda: cropped(p, *a))
    say('\n%.0f seconds; not run for lack of time: %s' % (time.monotonic() - BEGAN, ', '.join(left) or 'nothing'))
    if os.environ.get('GITHUB_ACTIONS'):   # the same text where it can be read without signing in: up to ten notes of a step are kept
        text, k = '\n'.join(out), 0
        while text and k < 9:
            cut = len(text) if len(text) <= 3800 else text.rfind('\n', 0, 3800); part, text = text[:cut], text[cut + 1:]; k += 1
            print('::notice title=ocr probe %d::%s' % (k, part.replace('%', '%25').replace('\r', '').replace('\n', '%0A')), flush=True)


main()

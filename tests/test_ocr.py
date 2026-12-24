"""Text recognition (ocr.py, Apple Vision) on pictures drawn here: known words and numbers, languages, turned pages, nothing to read.
On GitHub one region takes 1.5 to 3 seconds. So by itself this test uses smaller pages and asks Vision only once about the same region of the same picture;
`.engineering/tests/ocrlong.zsh` runs it with `long`: every case on pages of 4400 x 5400 pixels, each question asked anew."""
import hashlib, pathlib, runpy, sys, tempfile, time
from PIL import Image, ImageDraw, ImageFont
import Foundation as F, Vision as V
O = runpy.run_path('ocr.py'); REAL = runpy.run_path(str(pathlib.Path.cwd() / 'tests/real_vision.py'))
FONT = ImageFont.truetype('/System/Library/Fonts/Supplemental/Arial Unicode.ttf', 44)
LONG = 'long' in sys.argv[1:]; G = O['reading'].__globals__; began = time.time(); spent = [0, 0.0]   # regions Vision was really asked for, and seconds of waiting for it
known = V.VNRecognizeTextRequest.new().supportedRecognitionLanguagesAndReturnError_(None)[0]


def page(lines, size=(1240, 1000)):
    im = Image.new('RGB', size, 'white'); d = ImageDraw.Draw(im)
    for k, line in enumerate(lines): d.text((90, 120 + k * 90), line, fill='black', font=FONT)
    return im


def counted(handler, regions, guess=True, ask=G['_ask']):
    t = time.time()
    try: return ask(handler, regions, guess)
    finally: spent[0] += len(regions); spent[1] += time.time() - t
G['_ask'] = counted
G['_apart'] = lambda p, wait: None; G['HERE'], G['SHUT'] = len(G['PAUSES']), 0   # the lines are judged by their places, which only this process has; so it has all pauses itself (tests/test_refused.py has the other process)
def reading(p, *a, ask=O['reading']):
    """When macOS itself refuses for good, the rest cannot be checked. A made-up refusal is one of the cases below."""
    got = ask(p, *a); real = [f for f in O['faults'] if 'made-up' not in f]
    if got[1] == O['NOW'] and real: REAL['mark'].write_text(real[-1]); REAL['stop']()
    return got
O['reading'] = reading
def so_far(what): print('   %4.0f s, %d regions in %.0f s of Vision: %s' % (time.time() - began, *spent, what), flush=True)


def once():
    """The same region of the same picture gets the same answer, so it is asked once. A stand-in for the handler is always asked."""
    handler_of, ask, of, answers = G['_handler'], G['_ask'], {}, {}
    def handler(p):
        h = handler_of(p); of[id(h)] = h, hashlib.sha256(p.read_bytes()).digest(); return h
    def answer(h, regions, guess=True):
        if id(h) not in of: return ask(h, regions, guess)
        key = lambda r: (of[id(h)][1], r, guess); new = [r for r in regions if key(r) not in answers]
        if new:
            reqs = ask(h, new, guess)
            if not reqs: return []
            answers.update(zip(map(key, new), reqs))
        return [answers[key(r)] for r in regions]
    class Page(G['_Page']):
        kept = {}   # what a picture shows without Vision, kept as well
        def __new__(cls, grey): return cls.kept.setdefault((grey.shape, hashlib.sha256(grey.tobytes()).digest()), super().__new__(cls))
        def __init__(self, grey):
            if not hasattr(self, 'letters'): super().__init__(grey)
    G['_handler'], G['_ask'], G['_Page'] = handler, answer, Page
if not LONG: once()
BIG, ROWS, AT, STEP, SIZE = ((4400, 5400), 100, (200, 1600, 3000), 53, 44) if LONG else ((2640, 3240), 50, (120, 960, 1800), 53, 40)   # both are large for ocr.py, with small print


# What is promised for text read from a picture. Lost: print is there, but no line at its place, or one with fewer letters ("8 euros" for "118 euros"):
# never, on no page, unless the reader is told that something is missing. Misread: a line stands there in full, but single letters are wrong ("robe 102"). Vision
# can be sure of these, so nothing can tell; they are counted, and the note that stands with every text from a picture is for them.
# A letter short: exactly one letter is missing and the rest is right. Such a loss is real and cannot always be noticed ("ope 112" for "rope 112", docs/KNOWN_ISSUES.md), so it has a count of its own.
SHORT = 1 if LONG else 0   # such cells on a page: none on the pages of the short form on macOS 15 and 27, 1 of 300 on one page of the long form on macOS 27; never on the faint page
FAINT = 4   # misread cells of 54 on the faint page: macOS 15 gave 4 in each of four readings (run 51381930258), macOS 27 none
def turned_by(box, angle):
    """Where a box (left, bottom, width, height, from the lower left corner) lies when the page is turned."""
    for _ in range(angle // 90): x, y, w, h = box; box = 1 - y - h, x, h, w
    return box


def off(a, b):
    """How many letters are wrong, missing or too many"""
    row = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        last, row[0] = row[:], i
        for j, y in enumerate(b, 1): row[j] = min(last[j] + 1, row[j - 1] + 1, last[j - 1] + (x != y))
    return row[-1]


def judged(places, lines, angle=0):
    """(cells lost, cells a letter short, [(cell, what was read instead)]). places: {cell: its box on the upright page}; lines: as ocr.py has them, on the page as it was given.
    Two wrong letters in a cell are a misreading, more are a loss; in a sentence one in ten, and one letter fewer."""
    texts = {l[0] for l in lines}; free = [l for l in lines if l[0] not in places]; lost, short, misread = [], [], []
    for cell, box in places.items():
        if cell in texts: continue
        x, y, w, h = turned_by(box, angle); most = max(2, len(cell) // 10); on = lambda l: abs(l[1] + l[3] / 2 - x - w / 2) < w / 2 and abs(l[2] + l[4] / 2 - y - h / 2) < h / 2
        there = [l for l in free if on(l) and off(cell, l[0]) <= most and (len(l[0]) >= len(cell) - most // 3 or off(cell, l[0]) == 1)]
        if there: free.remove(there[0]); (misread if len(there[0][0]) >= len(cell) - most // 3 else short).append((cell, there[0][0]))
        else: lost.append(cell)
    return lost, short, misread


def broken(places, lines, missing, angle=0, faint=False, most=.05):
    """What of the promise does not hold, or ''. Outside the faint page the limits are those of before: 5% of the cells not as drawn, unless it is said."""
    lost, short, misread = judged(places, lines, angle)
    if (lost or len(short) > (0 if faint else SHORT)) and not missing: return 'lost and not said: %s' % (lost + short)
    if faint: return 'more misread than on any Mac so far: %s' % misread if len(misread) > FAINT * len(places) / 54 else ''
    return 'too many not as drawn: %s' % misread if not missing and len(lost + short + misread) > most * len(places) else ''


def box_of(d, at, text, font, size): a, b, c, e = d.textbbox(at, text, font=font); return a / size[0], 1 - e / size[1], (c - a) / size[0], (e - b) / size[1]


def boxes(rows, at, step, font, size, ways=('Berth %d', 'rope %d', '%d euros')):
    """{cell: its box} of a table as table() below draws it"""
    d = ImageDraw.Draw(Image.new('L', (9, 9))); f = ImageFont.truetype(FONT.path, font); return {way % (n + 101): box_of(d, (x, 50 + step * n), way % (n + 101), f, size) for x, way in zip(at, ways) for n in range(rows)}


def the_measure():
    """The measure itself, on the logged last answers of macOS 15, none of which said that something is missing: it must find fault with the older versions of ocr.py, and not be soft."""
    photo, faint = (boxes(rows, (120, 620, 1120), 60, 26, (1654, 2339)) for rows in (36, 18))
    def answer(places, instead):   # the text was logged, not each box: what stands instead of a cell starts where the cell starts and is as long as its letters
        return [(c, *b) for c, b in places.items() if c not in instead] + [(text, b[0], b[1], b[2] * len(text) / len(c), b[3]) for c, texts in instead.items() for text in texts for b in (places[c],)]
    robes = {'rope 102': ['robe 1021'], 'rope 104': ['robe 1041'], 'rope 105': ['robe 105'], 'rope 114': ['robe 114']}; cut = {'Berth 107': ['107', 'Berth 1('], 'Berth 132': ['132', 'Berth 1:']}
    old = {**cut, **{'Berth %d' % n: ['Berth 10'] for n in range(101, 107)}}
    for name, places, instead, dim, *want in (('4a26376, photo', photo, old, False, 2, 6, 0), ('55c30f5, photo', photo, cut, False, 2, 0, 0), ('55c30f5, faint', faint, {**robes, '118 euros': ['8 euros']}, True, 1, 0, 4), ('d44fc3a, photo', photo, {}, False, 0, 0, 0), ('d44fc3a, faint', faint, robes, True, 0, 0, 4)):
        lines = answer(places, instead); got = judged(places, lines); why = broken(places, lines, False, faint=dim); print('   the measure, macOS 15 with %s: %d lost, %d a letter short, %d misread, %s' % (name, *map(len, got), 'refused' if why else 'accepted'))
        assert [len(g) for g in got] == want and bool(why) == bool(want[0]), (name, got, why)
    refused = lambda places, instead, **how: broken(places, answer(places, instead), how.pop('missing', False), **how)
    assert refused(faint, {'rope 102': []}, faint=True) and refused(faint, {'rope 102': ['rope 10']}, faint=True) and refused(faint, {'rope 102': ['robe 1Q7']}, faint=True), 'one cell without a line, with a letter fewer or with three wrong ones is lost, also on the faint page'
    assert refused(faint, {**robes, 'rope 106': ['robe 106']}, faint=True) and refused(faint, {**robes, 'rope 106': ['robe 106']}, faint=True, missing=True), 'a fifth misread cell is too many there'
    assert refused(photo, {'rope %d' % n: ['robe %d' % n] for n in range(101, 107)}) and not refused(photo, {'rope %d' % n: ['robe %d' % n] for n in range(101, 106)}), 'elsewhere 5% as before'
    assert bool(refused(photo, {'rope 102': ['ope 102']})) == (not LONG) and refused(photo, {'rope 102': ['ope 102'], 'rope 103': ['rope 10']}), 'a letter short'
    assert refused(faint, robes) and not refused(photo, {'rope 102': []}, missing=True)
    lines = answer(photo, {'rope 102': []}) + [('robe 102', .7, .1, .06, .01)]; assert broken(photo, lines, False), 'a line at another place does not count'


def without_vision():
    """Whether print is noticed that no line has, on pages whose right reading is known from the drawing. The lines reach as far past their letters as on macOS 15."""
    from collections import Counter
    short = ['12', '7', '340', '1 of 9', '88.5', '4,120', 'yes', 'no', 'No 41', '1 mm', '3 kg', '0', '1', '118 euros', 'Berth 107', 'x = 4']; wrong = Counter(); number = Counter()
    pages = {'short': (short, 4, 30), 'prose': (['The gate opens at 06:40; “late” boats wait outside.', 'Total (incl. 19% tax): 1,284.50 euros', 'Fifty-five fjords, filled with fine fog & ice'], 1, 30),
             'lists': (['• ropes and lines', '– lamp oil', '☐ paid', '1. First', 'a) third', '→ next page', '★ best', 'Total ........ 12', '5 €', 'Menu ›'], 2, 30), 'german': (['Der Schlüssel hängt über dem Türrahmen.', 'Öl für 3 Lampen', 'Fähre 7'], 2, 30), 'chinese': (['温室的钥匙挂在蓝色的钩子上。', '川小八林', '第 12 号'], 2, 30)}
    fonts = '/System/Library/Fonts/Supplemental/'
    for face in ('Arial.ttf', 'Times New Roman.ttf', 'Courier New.ttf', 'Verdana.ttf', 'Arial Unicode.ttf')[0 if LONG else 2:]:
        for kind, (texts, columns, size) in pages.items():
            if kind in ('lists', 'chinese') and face != 'Arial Unicode.ttf': continue
            im = Image.new('L', (1654, 2339), 'white'); d = ImageDraw.Draw(im); f = ImageFont.truetype(fonts + face, size); lines = []; W, H = im.size
            def line(text, x, y, full=None): a, b, c, e = d.textbbox((x, y), text, font=f); return text, (a - 6) / W, 1 - (e + 5) / H, (c - a + 19) / W, (e - b + 10) / H, (0, -(e - b + 10) / H), 1.0
            for n in range(30):
                for c in range(columns): x, y, text = 100 + c * 1500 // columns, 80 + 60 * n, texts[(n + 7 * c) % len(texts)]; d.text((x, y), text, fill='black', font=f); lines.append((line(text, x, y), x, y))
            im = im.resize((1273, 1800), 1); im.save(p := pathlib.Path(tempfile.gettempdir()) / ('denbox-ocr-%d.png' % __import__('os').getpid())); page = O['_Page'](O['_grey'](p)); p.unlink(); every = [l for l, _, _ in lines]
            said = lambda ls: any(page.cut(ls)) or O['_doubt'](page.left(ls, every)[0], ls); assert not said(every), ('a complete page', face, kind, page.cut(every))
            for k, (l, x, y) in list(enumerate(lines))[:48:1 if LONG else 5]:
                text = l[0]; rest = every[:k] + every[k + 1:]; number[kind, 'gone'] += 1; wrong[kind, 'gone'] += not said(rest)
                if kind == 'short' and text in ('Berth 107', '118 euros', '4,120', 'No 41', 'yes'):
                    for part, at in ((text[2:], x + d.textlength(text[:2], font=f)), (text[:-2], x)) if len(text) > 3 else ((text[1:], x + d.textlength(text[:1], font=f)),):
                        if part == part.strip(): number['cut'] += 1; wrong['cut'] += not said(rest + [line(part, at, y)])
    print('without Vision:', ', '.join('%s: %d of %d noticed' % (' '.join(k) if type(k) is tuple else k, number[k] - wrong[k], number[k]) for k in number), flush=True)
    assert not wrong['cut'] and not wrong['prose', 'gone'] and wrong['short', 'gone'] <= .05 * number['short', 'gone'], wrong


the_measure(); without_vision(); so_far('pages without Vision')
with tempfile.TemporaryDirectory() as t:
    p = pathlib.Path(t) / 'page.png'; again, last = G['_again'], []
    def kept(handler, p, lines, *a): last[:] = lines; got = again(handler, p, lines, *a); last[:] = got[0]; return got   # the lines with their places, which reading() gives as text only
    G['_again'], told = kept, [False]
    def seen(im): im.save(p); text, told[0] = O['reading'](p); return text
    def promised(name, places, angle=0, end='', **how):
        """Of the page read last: whatever was lost is said. end: a full stop after each line does not count, as before"""
        lines = [(l[0].removesuffix(end), *l[1:]) for l in last]; lost, short, misread = judged(places, lines, angle); why = broken(places, lines, told[0], angle, **how)
        print('%s: %d of %d cells, %d lost%s, %d a letter short, %d misread' % (name, len(places) - len(lost + short + misread), len(places), len(lost), ', and it is said that something is missing' if told[0] else '', len(short), len(misread)), *(short + misread)[:6]); assert not why, (name, why, [l[0] for l in last][-20:])
    english = page(['The harbour gate opens at 06:40 for vessel K-7731.', 'Invoice total 1,284.50 euros, due 14 March 2027.'])
    text = seen(english)
    assert text.splitlines() == ['The harbour gate opens at 06:40 for vessel K-7731.', 'Invoice total 1,284.50 euros, due 14 March 2027.'], text
    for angle in (90, 180, 270):
        text = seen(english.rotate(angle, expand=True)); assert 'K-7731' in text and '1,284.50' in text, (angle, text)
    # Without being told the language. Before 23 Dec 2026 a Chinese or Japanese page gave no text at all.
    for code, line, words in (('de-DE', 'Der Schlüssel hängt über dem grünen Türrahmen.', 'Schlüssel hängt über'), ('fr-FR', 'Le reçu a été signé à Besançon le 3 février.', 'reçu a été signé à Besançon'),
                              ('ru-RU', 'Ключ от теплицы висит на синем крючке.', 'теплицы висит'), ('zh-Hans', '温室的钥匙挂在蓝色的钩子上。', '钥匙挂在蓝色'), ('ja-JP', '温室の鍵は青いフックに掛かっています。', '青いフック')):
        if code not in known: print('not tested, this macOS does not read', code); continue
        text = seen(page([line])); assert words in text, (code, text, 'Vision said:', O['faults'], 'said that something is missing:', O['reading'](p)[1])
    assert seen(Image.new('RGB', (1240, 1000), 'white')) == ''
    # Small print: read whole, Vision loses most of these 200 lines without a word. How much text is passed on is decided, and said, by its user.
    line = 'Entry %d of the made-up harbour ledger lists ropes, timber and lamp oil' if LONG else 'Entry %d of the made-up ledger lists lamp oil'
    im = Image.new('RGB', BIG, 'white'); d = ImageDraw.Draw(im); f = ImageFont.truetype(FONT.path, SIZE)
    many = 100 if LONG else 25; places = {}   # lines in each of two columns
    for n in range(2 * many): at = AT[0] * .3 + BIG[0] // 2 * (n // many), 50 + STEP * (n % many); d.text(at, line % (n + 1) + '.', fill='black', font=f); places[line % (n + 1)] = box_of(d, at, line % (n + 1) + '.', f, BIG)
    for angle in (0, 90, 180, 270):
        text = seen(im.rotate(angle, expand=True)); there = [n for n in range(1, 2 * many + 1) if line % n in text]
        assert len(there) >= 1.8 * many and len(text) < 160 * many, (angle, len(there), len(text), text[-200:])
        at = [text.index(line % n) for n in there]; assert at == sorted(at), ('the first column comes before the second', angle); promised('small print turned by %d' % angle, places, angle, end='.', most=.1)
    so_far('languages and small print')
    # Cells of a table are short: they are not taken for columns of text, and none is lost.
    im = Image.new('RGB', (4400, 5400), 'white'); d = ImageDraw.Draw(im); cells = [c % (n + 101) for n in range(100) for c in ('Berth %d', 'rope %d', '%d euros')]
    for k, cell in enumerate(cells): d.text((200 + 1400 * (k % 3), 50 + 53 * (k // 3)), cell, fill='black', font=FONT)
    text = seen(im).split('\n')   # this page is full and large in both versions
    if len(set(cells) & set(text)) < 270:
        handler = O['_handler'](p); how = {guess: (len(l), round(sum(len(x[0]) * x[6] for x in l) / max(1, sum(len(x[0]) for x in l)), 2)) for guess in (True, False) for l in [O['_read'](handler, p, guess)]}
        raise AssertionError((len(set(cells) & set(text)), 'lines and confidence with and without guessing the language', how, text[:9]))
    promised('a full table', boxes(100, (200, 1600, 3000), 53, 44, (4400, 5400)), most=.1)
    tell = O['reading']; ways = ('Berth %d', 'rope %d', '%d euros')
    def table(at=AT, ways=ways, rows=ROWS, size=BIG, font=SIZE, step=STEP, frames=False, ink='black', ground='white'):
        im = Image.new('RGB', size, ground); d = ImageDraw.Draw(im); f = ImageFont.truetype(FONT.path, font)
        for n in range(rows):
            for x, c in zip(at, ways):
                d.text((x, 50 + step * n), c % (n + 101), fill=ink, font=f)
                if frames: d.rectangle((x - 20, 44 + step * n, x + 330, 44 + step * (n + 1)), outline=ink, width=2)
        return im, boxes(rows, at, step, font, size, ways)
    # The same when the page as a whole gives nothing, or two lines of nonsense, as on macOS 15: also turned.
    im, cells = table(rows=100 if LONG else 25); whole = G['_whole']; many = lambda cells, text: len(set(cells) & set(text.split('\n')))
    try:
        for turn, first in enumerate(([], [('何他仍似4怎506171879他們但但814' * 20, .1, 0, .1, 1, (.1, 0), .3)] * 2)):
            G['_whole'] = lambda handler, guess: list(first)
            for angle in (0, 90, 180, 270) if LONG else (90 + 90 * turn,):
                there = many(cells, seen(im.rotate(angle, expand=True))); assert there >= .9 * len(cells), ('read in strips only', angle, len(first), there); promised('in strips only, turned by %d' % angle, cells, angle, most=.1)
            if not first: G['BLIND'], strips = G['BLIND'] if LONG else 2, G['BLIND']; assert seen(Image.new('RGB', BIG, 'white')) == ''; G['BLIND'] = strips
    finally: G['_whole'] = whole
    so_far('tables, and pages read in strips only')
    # An error of Vision, or an empty answer without a reason, is asked again; when it stays, that is said. An unsure reading of one line is kept.
    # (23 Dec 2026: a line of Japanese came back empty on macOS 15, "HARBOR TEST 4417" once on macOS 27)
    real_lines, real_handler = G['_lines'], G['_handler']; calls = []
    class Broken:
        """A stand-in for Vision's handler that answers with an error the first `times` times."""
        def __init__(self, p, times): self.real, self.times = real_handler(p), times
        def performRequests_error_(self, reqs, _):
            calls.append(1)
            return (False, F.NSError.errorWithDomain_code_userInfo_('com.apple.vis', 9, {F.NSLocalizedDescriptionKey: 'made-up failure'})) if len(calls) <= self.times else self.real.performRequests_error_(reqs, None)
    lines = ('HARBOR TEST 4417', 'Der Schlüssel hängt über dem grünen Türrahmen.', 'Ключ от теплицы висит на синем крючке.', '温室的钥匙挂在蓝色的钩子上。', '温室の鍵は青いフックに掛かっています。')
    try:
        for line in lines:
            page([line]).save(p); G['_lines'] = real_lines; text = O['reading'](p)[0]; assert text, line
            G['_lines'] = lambda *a: [l[:6] + (.4,) for l in real_lines(*a)]; assert O['reading'](p)[0], ('an unsure reading is kept', line)
            calls.clear(); G['_lines'] = lambda *a: calls.append(1) or ([] if len(calls) == 1 else real_lines(*a)); assert O['reading'](p) == (text, False), ('empty once, then read', line, O['reading'](p))
            G['_lines'] = lambda *a: []; assert O['reading'](p) == ('', True), ('always empty: it is said', line)
        G['_lines'] = real_lines
        pauses = G['PAUSES']
        for times, want in ((1, (text, False)), (4, (text, False)), (10 ** 6, ('', O['NOW']))):   # the service behind Vision is shared: when it fails for some seconds, it is asked again after a pause
            calls.clear(); G['PAUSES'] = pauses if times == 1 else (.02,) * len(pauses); G['_handler'] = lambda p: Broken(p, times); got = O['reading'](p); assert got == want and 'made-up failure' in O['faults'][0], (times, got, O['faults'][:2])
        G['_handler'], G['PAUSES'] = real_handler, pauses; Image.new('RGB', (1240, 1000), 'white').save(p); assert O['reading'](p) == ('', False) and not [f for f in O['faults'] if 'CRImageReaderError' not in f], 'an empty page is an empty page'
    finally: G['_lines'], G['_handler'] = real_lines, real_handler
    so_far('errors and empty answers')
    # What Vision left out is found again from the picture itself, or it is said that something is missing. (macOS 15 lost 102 of 300 cells, 23 Dec 2026)
    def whole(name, im, cells, angle=0, **how): text = seen(im.rotate(angle, expand=True)); promised(name, cells, angle, **how); return text, told[0]
    im, cells = table()
    for angle in (90, 180, 270) if LONG else (90,): whole('table turned by %d' % angle, im, cells, angle)
    whole('one column alone', *table(AT[2:], ways[2:]))
    small = dict(at=(120, 620, 1120), rows=36, size=(1654, 2339), font=26)
    fewer = small if LONG else dict(small, rows=18)
    whole('table with frames', *table(step=60, frames=True, **fewer)); whole('light on dark', *table(step=60, ink=(225, 228, 235), ground=(20, 24, 40), **fewer)); whole('faint', *table(step=60, ink=(195, 195, 195), **fewer), faint=True)
    # Vision is made to lose blocks: once, as with an unlucky division of the page, and for good.
    first, lines_of = G['_read'], G['_lines']; gone = {'Berth %d' % n for n in range(117, 151)} | {'rope %d' % n for n in range(134, 151)} | {'%d euros' % n for n in range(117, 134)}
    im, cells = table()
    try:
        G['_read'] = lambda *a: [l for l in first(*a) if l[0] not in gone]
        text, missing = whole('blocks lost in the first reading', im, cells); got = text.split('\n')
        assert missing or len(gone & set(got)) >= .95 * len(gone); at = [got.index(c) for c in list(cells)[:ROWS] if c in got]; assert at == sorted(at), 'the cells found again stand at their places'
        G['_read'] = lambda *a: []; text, missing = whole('everything lost in the first reading', im, cells, 90)
        got = text.split('\n'); at = [got.index(c) for c in cells if c in got]; assert at == sorted(at) or missing, 'column after column, each from its head'
        G['_read'], G['_lines'] = first, lambda *a: [l for l in lines_of(*a) if l[0] not in gone and l[0][:3] not in ('1', '14', '15', 'rop')]
        im, few = table(step=60, **fewer); im.save(p); text, missing = tell(p); assert missing and not gone & set(text.split('\n')), 'what stays lost is said'
        assert tell(p, 0)[1], 'also when there is no time to look again'
        G['_lines'] = lines_of; G['_rows'], keep = None, G['_rows']; assert tell(p)[1] and many(few, tell(p)[0]) > .83 * len(few), 'a fault in looking for more loses nothing that was read, and says so'; G['_rows'] = keep
    finally: G['_read'], G['_lines'] = first, lines_of
    so_far('what Vision left out')
    # Nothing is said where nothing is missing: complete pages, forms, drawings, patterns.
    def drawing(n):
        im = Image.new('RGB', (1654, 2339), 'white'); d = ImageDraw.Draw(im); r = __import__('random').Random(n)
        if n == 0: [d.rectangle((80 + 300 * c, 80 + 54 * k, 380 + 300 * c, 134 + 54 * k), outline='black', width=2) for c in range(5) for k in range(40)]
        if n == 1: [d.line([(x, 200 + r.randint(0, 900)) for x in range(100, 1500, 60)], fill=(90, 140, 200), width=3) for _ in range(6)]
        if n == 2: [d.ellipse((x, y, x + 14, y + 14), fill=(200, 60, 60)) for x, y in ((r.randint(50, 1550), r.randint(50, 2250)) for _ in range(300))]
        if n == 3: [d.rectangle((x, y, x + 27, y + 27), fill='black') for x in range(200, 1000, 28) for y in range(200, 1000, 28) if r.random() < .5]
        if n == 4: [d.rectangle((120 + 58 * k, 900 - r.randint(50, 700), 160 + 58 * k, 900), fill=(70, 120, 200)) for k in range(24)]
        return im
    for n in range(5): drawing(n).save(p); assert not tell(p)[1], ('a warning for nothing', n)
    for im in (english, table(step=60, frames=True, **fewer)[0]): im.save(p); assert not tell(p)[1], tell(p)
    # A photo as a camera stores it: lying on its side, with a note to turn it.
    note = Image.Exif(); note[0x112] = 6; turned = pathlib.Path(t) / 'turned.jpg'; im, few = table(step=60, **small); im.rotate(90, expand=True).save(turned, exif=note, quality=92)
    text, missing = tell(turned); told[0] = missing; promised('photo turned by its note', few); got = text.split('\n'); there = many(few, text); how = dict(found=there, of=len(few), said=missing, absent=[c for c in few if c not in got], other=[x for x in got if x not in few])
    assert missing or there >= .95 * len(few), ('lost and not said', how); assert there >= .95 * len(few) and not missing, how
    # Print that a line only seems to cover. On that photo macOS 15 gave 100 of 108 cells and nothing was said (23 Dec 2026). Whatever Vision makes of
    # six cells, once or always: they are read again, or it is said. A cell misread with full confidence, in its own direction, cannot be known.
    gone = ['rope %d' % n for n in range(110, 116)]; first, lines_of = G['_read'], G['_lines']
    def one(ls, text, side, sure, many):
        """`many` cells at a time become one line around them"""
        cells, out = [l for l in ls if l[0] in gone], [l for l in ls if l[0] not in gone]
        for g in (cells[k:k + many] for k in range(0, len(cells), many)):
            x, y = min(l[1] for l in g), min(l[2] for l in g); w, h = max(l[1] + l[3] for l in g) - x, max(l[2] + l[4] for l in g) - y; out.append((text, x, y, w, h, (w, 0) if side else (0, -h), sure))
        return out
    each = lambda ls, change: [change(l) if l[0] in gone else l for l in ls]; head = lambda l: (-l[5][0], -l[5][1])
    faults = {'lost': lambda ls: [l for l in ls if l[0] not in gone], 'lost, and every line is said to run up': lambda ls: [l[:5] + ((.01, 0), l[6]) for l in ls if l[0] not in gone],
              'cut to two letters': lambda ls: each(ls, lambda l: ('ro',) + l[1:]), 'upside down': lambda ls: each(ls, lambda l: ('oll adol',) + l[1:5] + (head(l), 1.0)),
              **{'one line %s %d cells, confidence %s' % ('up' if side else 'over', n, sure): lambda ls, side=side, n=n, sure=sure: one(ls, 'rope 11', side, sure, n) for side, n, sures in ((True, 6, (1.0, .5, .3)), (False, 2, (1.0, .5, .3)), (False, 3, (1.0, .5, .3))) for sure in (sures if LONG else sures[n % 2:][:1])},
              **{'misread, confidence %s' % sure: lambda ls, sure=sure: each(ls, lambda l: ('oll adol',) + l[1:6] + (sure,)) for sure in (.5, .3)}}
    try:
        for name, fault in faults.items():
            for always in (False, True):
                G['_read'], G['_lines'] = (first, lambda *a: fault(lines_of(*a))) if always else (lambda *a: fault(first(*a)), lines_of)
                text, missing = tell(turned); back = len(set(gone) & set(text.split('\n'))); print('%s%s: %d of 6 back%s' % (name, ', always' if always else '', back, ', said' if missing else '')); assert missing or back == 6, ('lost and not said', name, always, text)
    finally: G['_read'], G['_lines'] = first, lines_of
    # The answers of macOS 15 to that photo (run 51356900547): twelve cells lost behind a line of nonsense, of two the number alone. The second reading had all of
    # them, but "107" kept "Berth 107" out, and nothing was said. Then the same with a second reading that ends too early, and other cells cut at either end.
    behind = ['Berth %d' % n for n in (*range(101, 108), *range(132, 137))]; stubs = [('a amauam', .112, .829, .029, .150, (.029, 0), .3), ('107', .112, .808, .035, .021, (0, -.021), 1.0), ('132', .112, .167, .035, .021, (0, -.021), 1.0)]
    def short(ls, cells, a, b):
        out = []
        for l in ls:
            if l[0] in cells: n = len(l[0]); part = l[0][a:n + b]; l = (part.strip(), l[1] + a / n * l[3], l[2], len(part) / n * l[3]) + l[4:]
            out.append(l)
        return out
    log = lambda ls: [l for l in ls if l[0] not in behind] + stubs; same = lambda ls: ls
    cases = {'as macOS 15 read it': (log, same), 'and the second reading ends too early': (log, lambda ls: short(ls, ('Berth 107', 'Berth 132'), 0, -2))}
    for a, b in ((2, 0), (0, -2), (4, 0), (0, -4))[:4 if LONG else 2]: cases['cut %d, %d' % (a, b)] = (lambda ls, a=a, b=b: short(ls, ('118 euros', 'rope 112', 'Berth 120'), a, b)), same; cases['cut %d, %d, always' % (a, b)] = same, (lambda ls, a=a, b=b: short(ls, ('118 euros', 'rope 112', 'Berth 120'), a, b))
    try:
        for name, (once_, always) in cases.items():
            G['_read'], G['_lines'] = (lambda *a: once_(first(*a))), (lambda *a: always(lines_of(*a))); text, missing = tell(turned); lack = [c for c in few if c not in text.split('\n')]
            print('%s: %d of %d cells%s' % (name, len(few) - len(lack), len(few), ', said' if missing else '')); assert missing or not lack, ('lost and not said', name, lack, text)
    finally: G['_read'], G['_lines'] = first, lines_of
    # The first answer of macOS 15 to the faint page (run 51381930258): 24 cells without a line, "8 euros" for "118 euros", and four with a wrong letter that it is sure of. The lost
    # ones come back, or it is said. The others stay as they are: nobody can tell from the picture. For them the note goes with the text, to the reader and to the model.
    im, few = table(step=60, ink=(195, 195, 195), **dict(small, rows=18)); im.save(p); page_ = lambda text, x, y, w, h, sure=1.0: (text, x, y, w, h, (0, -h), sure)
    odd = {'rope 102': ('robe 1021', .3720, .9418, .0640, .0065), 'rope 104': ('robe 1041', .3720, .8901, .0640, .0065), 'rope 105': ('robe 105', .3719, .8641, .0641, .0067), 'rope 107': ('горе 107', .3716, .8099, .0624, .0119, .5),
           'rope 114': ('robe 114', .3720, .6336, .0640, .0066), '118 euros': ('8 euros', .6941, .5250, .0471, .0208)}; none = {'Berth %d' % n for n in range(101, 119)} | {'%d euros' % n for n in range(101, 107)}
    given = [page_(*odd[c]) if c in odd else page_(c, x - .0027, y - .002, w + .0087, h + .004) for c, (x, y, w, h) in few.items() if c not in none]
    A = runpy.run_path('attachments.py'); A['read_all'].__globals__['runpy'] = __import__('types').SimpleNamespace(run_path=lambda f, *a: O if f == 'ocr.py' else runpy.run_path(f, *a))   # the same reading
    try:
        G['_read'] = lambda *a: list(given); text, told[0] = tell(p); promised('faint, as macOS 15 read it', few, faint=True); assert 'robe 105' in text.split('\n') and '118 euros' in text.split('\n') or told[0], text
        block = A['read_all']([dict(path=str(p), name='page.png', kind='image')], vision=False)[0]; words = A['wording']()
        assert text in block and words['TOLD'] in block.split('\n')[0] and words['CAREFUL'] in A['careful'](block) and '“page.png”' in A['careful'](block), ('a text from a picture carries the note', block[:600])
    finally: G['_read'] = first
    so_far('forced faults')
    # Nonsense in a wrong language can be longer than the text. What counts is what Vision is sure of. (macOS 15 on GitHub, 23 Dec 2026)
    row = lambda text, sure: (text, 0, 0, .1, .01, (0, -1), sure); right, wrong = [row('Berth 101', 1.0)] * 30, [row('何他仍似4怎506171879他們但但814', .3)] * 30
    assert O['_better'](wrong, right) is right and O['_better'](right, wrong) is right and O['_sure'](right) and not O['_sure'](wrong)
    pieces = [row('Berth', 1.0), row('101', 1.0)] * 30; assert O['_better'](pieces, [row('Berth 101', 1.0)] * 30) != pieces
    p.write_bytes(b'\x89PNG\r\n\x1a\nnot a picture'); assert O['reading'](p)[0] == ''
print('PASS text recognition: English, German, French, Russian, Chinese and Japanese, turned pages, small print, what Vision left out, empty and broken pictures (%s, %d seconds%s)' % ('long' if LONG else 'short', time.time() - began, ', %d regions, %.0f of the seconds in Vision' % tuple(spent)))

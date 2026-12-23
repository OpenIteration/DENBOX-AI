"""Text recognition (ocr.py, Apple Vision) on pictures drawn here: known words and numbers, languages, turned pages, nothing to read."""
import os, pathlib, runpy, tempfile
from PIL import Image, ImageDraw, ImageFont
import Foundation as F, Vision as V
O = runpy.run_path('ocr.py'); read = O['read']
FONT = ImageFont.truetype('/System/Library/Fonts/Supplemental/Arial Unicode.ttf', 44)
known = V.VNRecognizeTextRequest.new().supportedRecognitionLanguagesAndReturnError_(None)[0]


def page(lines, size=(1240, 1000)):
    im = Image.new('RGB', size, 'white'); d = ImageDraw.Draw(im)
    for k, line in enumerate(lines): d.text((90, 120 + k * 90), line, fill='black', font=FONT)
    return im


with tempfile.TemporaryDirectory() as t:
    p = pathlib.Path(t) / 'page.png'
    def seen(im): im.save(p); return read(p)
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
    line = 'Entry %d of the made-up harbour ledger lists ropes, timber and lamp oil'
    im = Image.new('RGB', (4400, 5400), 'white'); d = ImageDraw.Draw(im)
    for n in range(200): d.text((60 + 2200 * (n // 100), 50 + 53 * (n % 100)), line % (n + 1) + '.', fill='black', font=FONT)
    for angle in (0, 90, 180, 270):
        text = seen(im.rotate(angle, expand=True)); there = [n for n in range(1, 201) if line % n in text]
        assert len(there) >= 180 and len(text) < 16000, (angle, len(there), len(text), text[-200:])
        at = [text.index(line % n) for n in there]; assert at == sorted(at), ('the first column comes before the second', angle)
    # Cells of a table are short: they are not taken for columns of text, and none is lost.
    im = Image.new('RGB', (4400, 5400), 'white'); d = ImageDraw.Draw(im); cells = [c % (n + 101) for n in range(100) for c in ('Berth %d', 'rope %d', '%d euros')]
    for k, cell in enumerate(cells): d.text((200 + 1400 * (k % 3), 50 + 53 * (k // 3)), cell, fill='black', font=FONT)
    text = seen(im).split('\n'); handler = V.VNImageRequestHandler.alloc().initWithURL_options_(F.NSURL.fileURLWithPath_(str(p.resolve())), F.NSDictionary.dictionary())
    how = {guess: (len(l), round(sum(len(x[0]) * x[6] for x in l) / max(1, sum(len(x[0]) for x in l)), 2)) for guess in (True, False) for l in [O['_read'](handler, p, guess)]}
    assert len(set(cells) & set(text)) >= 270, (len(set(cells) & set(text)), 'lines and confidence with and without guessing the language', how, text[:9])
    # The same when the page as a whole gives nothing, or two lines of nonsense, as on macOS 15: also turned.
    G = O['read'].__globals__; whole = G['_whole']; many = lambda cells, text: len(set(cells) & set(text.split('\n')))
    try:
        for first in ([], [('何他仍似4怎506171879他們但但814' * 20, .1, 0, .1, 1, (.1, 0), .3)] * 2):
            G['_whole'] = lambda handler, guess: list(first)
            for angle in (0, 90, 180, 270):
                there = many(cells, seen(im.rotate(angle, expand=True))); assert there >= 270, ('read in strips only', angle, len(first), there)
            assert seen(Image.new('RGB', (4400, 5400), 'white')) == '' or first
    finally: G['_whole'] = whole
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
        for times, want in ((1, (text, False)), (10 ** 6, ('', True))):
            calls.clear(); G['_handler'] = lambda p: Broken(p, times); got = O['reading'](p); assert got == want and 'made-up failure' in O['faults'][0], (times, got, O['faults'][:2])
        G['_handler'] = real_handler; Image.new('RGB', (1240, 1000), 'white').save(p); assert O['reading'](p) == ('', False) and not O['faults'], 'an empty page is an empty page'
    finally: G['_lines'], G['_handler'] = real_lines, real_handler
    # What Vision left out is found again from the picture itself, or it is said that something is missing. (macOS 15 lost 102 of 300 cells, 23 Dec 2026)
    tell = O['reading']; ways = ('Berth %d', 'rope %d', '%d euros')
    def table(at=(200, 1600, 3000), ways=ways, rows=100, size=(4400, 5400), font=44, step=53, frames=False, ink='black', ground='white'):
        im = Image.new('RGB', size, ground); d = ImageDraw.Draw(im); f = ImageFont.truetype('/System/Library/Fonts/Supplemental/Arial Unicode.ttf', font)
        for n in range(rows):
            for x, c in zip(at, ways):
                d.text((x, 50 + step * n), c % (n + 101), fill=ink, font=f)
                if frames: d.rectangle((x - 20, 44 + step * n, x + 330, 44 + step * (n + 1)), outline=ink, width=2)
        return im, [c % (n + 101) for c in ways for n in range(rows)]
    def whole(name, im, cells, most=.05):   # misread cells are not lost ones; a few of 300 are misread, as before
        im.save(p); text, missing = tell(p); there = many(cells, text); print('%s: %d of %d cells%s' % (name, there, len(cells), ', and it is said that something is missing' if missing else ''))
        assert missing or there >= (1 - most) * len(cells), (name, there, text[-200:]); return text, missing
    for angle in (90, 180, 270): whole('table turned by %d' % angle, table()[0].rotate(angle, expand=True), cells)
    whole('one column alone', *table((3000,), ways[2:]))
    small = dict(at=(120, 620, 1120), rows=36, size=(1654, 2339), font=26)
    whole('table with frames', *table(step=60, frames=True, **small)); whole('light on dark', *table(step=60, ink=(225, 228, 235), ground=(20, 24, 40), **small)); whole('faint', *table(step=60, ink=(195, 195, 195), **small))
    # Vision is made to lose blocks: once, as with an unlucky division of the page, and for good.
    first, lines_of = G['_read'], G['_lines']; gone = {'Berth %d' % n for n in range(117, 151)} | {'rope %d' % n for n in range(134, 151)} | {'%d euros' % n for n in range(117, 134)}
    im, cells = table()
    try:
        G['_read'] = lambda *a: [l for l in first(*a) if l[0] not in gone]
        text, missing = whole('blocks lost in the first reading', im, cells); got = text.split('\n')
        assert missing or len(gone & set(got)) >= .95 * len(gone); at = [got.index(c) for c in cells[:100] if c in got]; assert at == sorted(at), 'the cells found again stand at their places'
        G['_read'] = lambda *a: []; text, missing = whole('everything lost in the first reading', im.rotate(90, expand=True), cells)
        got = text.split('\n'); at = [got.index(c) for c in cells if c in got]; assert at == sorted(at) or missing, 'column after column, each from its head'
        G['_read'], G['_lines'] = first, lambda *a: [l for l in lines_of(*a) if l[0] not in gone and l[0][:3] not in ('1', '14', '15', 'rop')]
        im, few = table(step=60, **small); im.save(p); text, missing = tell(p); assert missing and not gone & set(text.split('\n')), 'what stays lost is said'
        assert tell(p, 0)[1], 'also when there is no time to look again'
        G['_lines'] = lines_of; G['_letters'], keep = None, G['_letters']; assert tell(p)[1] and many(few, tell(p)[0]) > 90, 'a fault in looking for more loses nothing that was read, and says so'; G['_letters'] = keep
    finally: G['_read'], G['_lines'] = first, lines_of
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
    for im in (english, table(step=60, frames=True, **small)[0]): im.save(p); assert not tell(p)[1], tell(p)
    # A photo as a camera stores it: lying on its side, with a note to turn it.
    note = Image.Exif(); note[0x112] = 6; turned = pathlib.Path(t) / 'turned.jpg'; im, few = table(step=60, **small); im.rotate(90, expand=True).save(turned, exif=note, quality=92)
    text, missing = tell(turned); assert many(few, text) >= .95 * len(few) and not missing, (many(few, text), missing)
    # Nonsense in a wrong language can be longer than the text. What counts is what Vision is sure of. (macOS 15 on GitHub, 23 Dec 2026)
    row = lambda text, sure: (text, 0, 0, .1, .01, (0, -1), sure); right, wrong = [row('Berth 101', 1.0)] * 30, [row('何他仍似4怎506171879他們但但814', .3)] * 30
    assert O['_better'](wrong, right) is right and O['_better'](right, wrong) is right and O['_sure'](right) and not O['_sure'](wrong)
    pieces = [row('Berth', 1.0), row('101', 1.0)] * 30; assert O['_better'](pieces, [row('Berth 101', 1.0)] * 30) != pieces
    p.write_bytes(b'\x89PNG\r\n\x1a\nnot a picture'); assert read(p) == ''
print('PASS text recognition: English, German, French, Russian, Chinese and Japanese, turned pages, small print, what Vision left out, empty and broken pictures')

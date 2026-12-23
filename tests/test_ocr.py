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
        text = seen(page([line])); assert words in text, (code, text)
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
    # Nonsense in a wrong language can be longer than the text. What counts is what Vision is sure of. (macOS 15 on GitHub, 23 Dec 2026)
    row = lambda text, sure: (text, 0, 0, .1, .01, (0, -1), sure); right, wrong = [row('Berth 101', 1.0)] * 30, [row('何他仍似4怎506171879他們但但814', .3)] * 30
    assert O['_better'](wrong, right) is right and O['_better'](right, wrong) is right and O['_sure'](right) and not O['_sure'](wrong)
    pieces = [row('Berth', 1.0), row('101', 1.0)] * 30; assert O['_better'](pieces, [row('Berth 101', 1.0)] * 30) != pieces
    p.write_bytes(b'\x89PNG\r\n\x1a\nnot a picture'); assert read(p) == ''
print('PASS text recognition: English, German, French, Russian, Chinese and Japanese, turned pages, small print, empty and broken pictures')

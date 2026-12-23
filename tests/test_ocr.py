"""Text recognition (ocr.py, Apple Vision) on pictures drawn here: known words and numbers, languages, turned pages, nothing to read."""
import os, pathlib, runpy, tempfile
from PIL import Image, ImageDraw, ImageFont
import Vision as V
read = runpy.run_path('ocr.py')['read']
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
    # A dense page is read to its end; how much of it is passed on is decided, and said, by whoever uses it.
    im = Image.new('RGB', (4400, 5400), 'white'); d = ImageDraw.Draw(im)
    for n in range(200): d.text((60 + 2200 * (n // 100), 50 + 53 * (n % 100)), 'Entry %d of the made-up harbour ledger lists ropes, timber and lamp oil.' % (n + 1), fill='black', font=FONT)
    text = seen(im); assert len(text) > 10000 and 'Entry 200 of' in text, (len(text), text[-200:])
    p.write_bytes(b'\x89PNG\r\n\x1a\nnot a picture'); assert read(p) == ''
print('PASS text recognition: English, German, French, Russian, Chinese and Japanese, turned pages, empty and broken pictures')

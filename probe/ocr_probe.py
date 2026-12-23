"""Is the text of a page complete on GitHub's macOS 15, or does ocr.py say that something is missing? This branch is never merged. Made-up pictures only.
The photo turned by its note and the faint page of tests/test_ocr.py, a table of short numbers and a page of sentences: what Vision answers at first, line by line where it
is no cell, and what the earlier ocr.py (probe/ocr_before.py, 55c30f5) and the new one make of it. Before that: what a request costs, the first one and later ones.
Then tests/test_ocr.py, which prints its seconds and regions."""
import collections, os, pathlib, platform, runpy, subprocess, sys, tempfile, time
from PIL import Image, ImageDraw, ImageFont
ROOT = pathlib.Path(__file__).resolve().parents[1]; NEW, OLD = runpy.run_path(str(ROOT / 'ocr.py')), runpy.run_path(str(ROOT / 'probe' / 'ocr_before.py'))
FONT = '/System/Library/Fonts/Supplemental/Arial Unicode.ttf'; out = []; BEGAN = time.monotonic(); AT = 120, 620, 1120
COLUMNS = [[c % (n + 101) for n in range(36)] for c in ('Berth %d', 'rope %d', '%d euros')]; CELLS = {c for col in COLUMNS for c in col}


def say(text): out.append(text); print(text, flush=True)
def line(l): return '%r confidence %.2f, x %.4f y %.4f w %.4f h %.4f, down (%.4f, %.4f)' % (l[0], l[6], *l[1:5], *l[5])
def absent(texts, cells): return [c for c in dict.fromkeys(cells) if c not in texts]


def cost(p):
    """Seconds of single requests: is it the start of Vision, or each question?"""
    row = []   # a new handler each time: the same one answers the same question from memory
    for name, r in (('whole page', None), ('whole page again', None), ('whole page, third time', None), ('a third of it', (0, .6, 1, .33)), ('a column of 7 cells', (.05, .8, .15, .19)), ('one cell', (.05, .955, .15, .03)), ('one cell again', (.05, .955, .15, .03)), ('an empty corner', (.9, 0, .1, .1))):
        t = time.monotonic(); q = NEW['_ask'](NEW['_handler'](p), [r]); row.append('%s %.2f s (%d lines)' % (name, time.monotonic() - t, len(q[0].results() or []) if q else -1))
    say('one request after the other: ' + ', '.join(row))


def first(p, cells):
    for guess in (True, False):
        t = time.monotonic(); lines = NEW['_whole'](NEW['_handler'](p), guess); texts = {l[0] for l in lines}
        say('  Vision, %s guessing the language, %.1f s: %d lines; confidence %s; not found: %s' % ('with' if guess else 'without', time.monotonic() - t, len(lines), dict(collections.Counter(round(l[6], 2) for l in lines)), absent(texts, cells)[:40]))
        for l in [l for l in lines if l[0] not in cells][:16]: say('    no cell: ' + line(l))
    page = NEW['_Page'](NEW['_grey'](p)); cut, alone = page.cut(lines)
    say('  new, after this answer: cut %s; alone in a row %d; unread rows %d; print seen without Vision %d rows; shapes %d dark, %d light' % ([(c[0][0], [int(v) for v in c[1][:4]]) for c in cut][:12], len(alone), len(page.left(lines)[0]), len(page.every[0]), *(len(b) for b, _ in page.letters)))


def whole(name, O, p, times, cells):
    G = O['reading'].__globals__; ask, asked = G['_ask'], []; want = collections.Counter(cells)
    G['_ask'] = lambda h, regions, *a: asked.append(len(regions)) or ask(h, regions, *a)
    try:
        for n in range(times):
            asked.clear(); t = time.monotonic(); text, missing = O['reading'](p); got = collections.Counter(text.split('\n')); lack = want - got
            say('  %s, no. %d, %.1f s, %d regions: %d of %d cells, missing something: %s%s; not in the text %s; other lines %s; errors %s' % (name, n + 1, time.monotonic() - t, sum(asked), sum(want.values()) - sum(lack.values()), sum(want.values()), 'said' if missing else 'NOT said', '  <-- SILENT LOSS' if lack and not missing else '', dict(lack) if len(lack) < 40 else len(lack), list((got - want))[:14], O['faults'][:2]))
    finally: G['_ask'] = ask


def main():
    say('macOS %s, %s; Python %s' % (platform.mac_ver()[0], platform.machine(), platform.python_version()))
    font = ImageFont.truetype(FONT, 26); note = Image.Exif(); note[0x112] = 6
    def page(cols, ink='black', step=60, at=AT):
        im = Image.new('RGB', (1654, 2339), 'white'); d = ImageDraw.Draw(im)
        for col, x in zip(cols, at):
            for n, c in enumerate(col): d.text((x, 50 + step * n), c, fill=ink, font=font)
        return im, [c for col in cols for c in col]
    short = ['12', '7', '340', '1 of 9', '88.5', '4,120', 'yes', 'no', 'No 41', '1 mm', '3 kg', '0']; prose = ['The gate opens at 06:40, late boats wait outside.', 'Total with tax 1,284.50 euros, paid in March.', 'Fog over the fifth pier, no lamp oil left.']
    with tempfile.TemporaryDirectory() as t:
        t = pathlib.Path(t).resolve(); shown = page(COLUMNS)[0]; shown.save(t / 'a.png'); cost(t / 'a.png')
        pages = [('photo turned by its note', *page(COLUMNS)), ('faint, 18 rows', *page([c[:18] for c in COLUMNS], (195, 195, 195))), ('short numbers', *page([[short[(n + 5 * k) % 12] for n in range(24)] for k in range(3)])), ('sentences', *page([[prose[n % 3] for n in range(24)]]))]
        for name, im, cells in pages:
            p = t / 'page.png'
            if 'turned' in name: p = t / 'turned.jpg'; im.rotate(90, expand=True).save(p, exif=note, quality=92)
            else: im.save(p)
            say('\n%s, %d cells' % (name, len(cells))); first(p, cells); whole('55c30f5', OLD, p, 1, cells); whole('new', NEW, p, 2, cells)
    say('\n%.0f seconds\n\ntests/test_ocr.py:' % (time.monotonic() - BEGAN))
    with subprocess.Popen([sys.executable, '-I', '-u', 'tests/test_ocr.py'], cwd=ROOT, stdout=-1, stderr=-2, text=True) as run:
        for l in run.stdout: 'made-up failure' in l or say('  %4.0f s  %s' % (time.monotonic() - BEGAN, l.rstrip()[:1500]))
    say('exit %d, %.0f seconds in all' % (run.returncode, time.monotonic() - BEGAN))
    if os.environ.get('GITHUB_ACTIONS'):   # the same text where it can be read without signing in
        text, k = '\n'.join(out), 0
        while text and k < 9:
            cut = len(text) if len(text) <= 3800 else text.rfind('\n', 0, 3800); cut = cut if cut > 0 else 3800; part, text = text[:cut], text[cut:].lstrip('\n'); k += 1
            print('::notice title=ocr probe 5, %d::%s' % (k, part.replace('%', '%25').replace('\r', '').replace('\n', '%0A')), flush=True)
    sys.exit(run.returncode)


main()

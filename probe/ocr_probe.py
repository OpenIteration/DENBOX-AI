"""Which cells of a photo turned by its note are lost on GitHub's macOS 15, and why was nothing said? This branch is never merged. Made-up pictures only.
The photo of tests/test_ocr.py (3 columns of 36 cells): what Vision answers at first, line by line where it is not a cell; what the earlier ocr.py
(probe/ocr_before.py, 4a26376) and the new one make of it, round by round; the same page upright; then tests/test_ocr.py."""
import collections, os, pathlib, platform, runpy, subprocess, sys, tempfile, time
from PIL import Image, ImageDraw, ImageFont
ROOT = pathlib.Path(__file__).resolve().parents[1]; NEW, OLD = runpy.run_path(str(ROOT / 'ocr.py')), runpy.run_path(str(ROOT / 'probe' / 'ocr_before.py'))
FONT = '/System/Library/Fonts/Supplemental/Arial Unicode.ttf'; out = []; BEGAN = time.monotonic(); AT = 120, 620, 1120
COLUMNS = [[c % (n + 101) for n in range(36)] for c in ('Berth %d', 'rope %d', '%d euros')]; CELLS = {c for col in COLUMNS for c in col}


def say(text): out.append(text); print(text, flush=True)
def absent(texts): return ' | '.join('%s: %s' % (name, ', '.join(c for c in col if c not in texts) or 'none') for name, col in zip(('column 1', 'column 2', 'column 3'), COLUMNS))
def line(l): return '%r confidence %.2f, x %.3f y %.3f w %.3f h %.3f, down (%.3f, %.3f)' % (l[0], l[6], *l[1:5], *l[5])


def true(n, x):
    """A cell as a line where it was drawn: what a perfect reading would give."""
    f = ImageFont.truetype(FONT, 26); c = COLUMNS[x][n]; return c, AT[x] / 1654, 1 - (50 + 60 * n + 33) / 2339, f.getlength(c) / 1654, 29 / 2339, (0, -.012), 1.0


def first(p):
    """Vision's first answer, and which of the print the two programs hold for unread after it."""
    for guess in (True, False):
        t = time.monotonic(); lines = NEW['_whole'](NEW['_handler'](p), guess); texts = {l[0] for l in lines}
        say('  Vision, %s guessing the language, %.1f s: %d lines, %d of 108 cells; confidence %s; not found, %s' % ('with' if guess else 'without', time.monotonic() - t, len(lines), len(texts & CELLS), dict(collections.Counter(round(l[6], 2) for l in lines)), absent(texts)))
        for l in [l for l in lines if l[0] not in CELLS][:24]: say('    no cell: ' + line(l))
    old, new = OLD['_Page'](OLD['_grey'](p)), NEW['_Page'](NEW['_grey'](p)); every = [true(n, x) for x in range(3) for n in range(36)]
    say('  print seen without Vision: %d rows across, %d rows up or down; with all 108 cells read %d rows stay' % (*map(len, new.rows()), len(new.left(every)[0])))
    for name, O, page in (('4a26376', OLD, old), ('new', NEW, new)):
        rows, side = page.left(lines); say('  %s: unread after this answer: %d rows, page on its side: %s, how it lies %s' % (name, len(rows), side, O['_lie'](lines) if lines else None))
    nonsense, less = new.judged(lines); say('  new: nonsense %s; less than the print under it %s; upside down %s' % ([l[0] for l in nonsense][:9], [l[0] for l in less][:9], [l[0] for l in NEW['_against'](lines, lines)][:9]))


def whole(name, O, p, times):
    G = O['reading'].__globals__; ask, lines_of = G['_ask'], G['_lines']; asked, got = [], []
    G['_ask'] = lambda h, regions, *a: asked.append(len(regions)) or ask(h, regions, *a)
    def noted(*a): ls = lines_of(*a); got.append(ls); return ls
    G['_lines'] = noted
    try:
        for n in range(times):
            asked.clear(); got.clear(); t = time.monotonic(); text, missing = O['reading'](p); texts = text.split('\n')
            say('  %s, no. %d, %.1f s, %d regions: %d of 108 cells, %d lines, said that something is missing: %s; not in the text, %s; other lines %s' % (name, n + 1, time.monotonic() - t, sum(asked), len(CELLS & set(texts)), len(texts), missing, absent(set(texts)), [x for x in texts if x not in CELLS][:12]))
            if n == 0: say('    lines of each answer: %s' % [(len(ls), len({l[0] for l in ls} & CELLS), sum(l[6] < .75 for l in ls)) for ls in got][:40] + ' (lines, cells, unsure)')
    finally: G['_ask'], G['_lines'] = ask, lines_of


def main():
    say('macOS %s, %s; Python %s' % (platform.mac_ver()[0], platform.machine(), platform.python_version()))
    im = Image.new('RGB', (1654, 2339), 'white'); d = ImageDraw.Draw(im); font = ImageFont.truetype(FONT, 26); note = Image.Exif(); note[0x112] = 6
    for col, x in zip(COLUMNS, AT):
        for n, c in enumerate(col): d.text((x, 50 + 60 * n), c, fill='black', font=font)
    with tempfile.TemporaryDirectory() as t:
        t = pathlib.Path(t).resolve(); photo, upright = t / 'turned.jpg', t / 'upright.png'; im.rotate(90, expand=True).save(photo, exif=note, quality=92); im.save(upright)
        for name, p in (('photo turned by its note', photo), ('the same page upright', upright)):
            say('\n' + name); first(p); whole('4a26376', OLD, p, 2); whole('new', NEW, p, 3)
    say('\n%.0f seconds\n\ntests/test_ocr.py:' % (time.monotonic() - BEGAN))
    with subprocess.Popen([sys.executable, '-I', '-u', 'tests/test_ocr.py'], cwd=ROOT, stdout=-1, stderr=-2, text=True) as run:
        for l in run.stdout: 'made-up failure' in l or say('  %4.0f s  %s' % (time.monotonic() - BEGAN, l.rstrip()[:1500]))
    say('exit %d, %.0f seconds in all' % (run.returncode, time.monotonic() - BEGAN))
    if os.environ.get('GITHUB_ACTIONS'):   # the same text where it can be read without signing in
        text, k = '\n'.join(out), 0
        while text and k < 9:
            cut = len(text) if len(text) <= 3800 else text.rfind('\n', 0, 3800); cut = cut if cut > 0 else 3800; part, text = text[:cut], text[cut:].lstrip('\n'); k += 1
            print('::notice title=ocr probe 4, %d::%s' % (k, part.replace('%', '%25').replace('\r', '').replace('\n', '%0A')), flush=True)
    sys.exit(run.returncode)


main()

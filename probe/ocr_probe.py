"""tests/test_ocr.py with the new ocr.py on GitHub's macOS 15, and what reading a page costs. This branch is never merged. Made-up pictures only.
For each page: cells found by the first reading and at the end, whether the app says that something is missing, what each round of looking again
found, and seconds. The test comes first; the pages follow also when it fails."""
import os, pathlib, platform, runpy, subprocess, sys, tempfile, time
from PIL import Image, ImageDraw, ImageFont
ROOT = pathlib.Path(__file__).resolve().parents[1]; O = runpy.run_path(str(ROOT / 'ocr.py')); G = O['reading'].__globals__
FONT = '/System/Library/Fonts/Supplemental/Arial Unicode.ttf'; BEGAN = time.monotonic(); BUDGET = float(os.environ.get('PROBE_SECONDS', 1300)); WAYS = ('Berth %d', 'rope %d', '%d euros'); out = []


def say(text): out.append(text); print(text, flush=True)


def table(at=(200, 1600, 3000), ways=WAYS, rows=100, size=(4400, 5400), font=44, step=53, frames=False, ink='black', ground='white'):
    im = Image.new('RGB', size, ground); d = ImageDraw.Draw(im); f = ImageFont.truetype(FONT, font)
    for n in range(rows):
        for x, c in zip(at, ways):
            d.text((x, 50 + step * n), c % (n + 101), fill=ink, font=f)
            if frames: d.rectangle((x - 20, 44 + step * n, x + 330, 44 + step * (n + 1)), outline=ink, width=2)
    return im, [c % (n + 101) for c in ways for n in range(rows)]


def ledger():
    line = 'Entry %d of the made-up harbour ledger lists ropes, timber and lamp oil.'; im = Image.new('RGB', (4400, 5400), 'white'); d = ImageDraw.Draw(im); f = ImageFont.truetype(FONT, 44)
    for n in range(200): d.text((60 + 2200 * (n // 100), 50 + 53 * (n % 100)), line % (n + 1), fill='black', font=f)
    return im, [line % (n + 1) for n in range(200)]


def letter():
    lines = ['Line %d of a made-up letter about ropes, timber and lamp oil.' % n for n in range(1, 41)]; im = Image.new('RGB', (1240, 1754), 'white'); d = ImageDraw.Draw(im); f = ImageFont.truetype(FONT, 24)
    for n, l in enumerate(lines): d.text((110, 100 + 38 * n), l, fill='black', font=f)
    return im, lines


def page(name, made, angle, p):
    if time.monotonic() - BEGAN > BUDGET: return say('%-30s not run for lack of time' % name)
    im, cells = made; im.rotate(angle, expand=True).save(p); real = {n: G[n] for n in ('_read', '_again', '_placed', '_fields_of') if n in G}; first, spent, rounds = [], [], []
    def read(*a): t = time.monotonic(); r = real['_read'](*a); first[:] = r; spent.append(time.monotonic() - t); return r
    def placed(lines, new, *a): rounds.append('+%d after %.1f s' % (len(new), time.monotonic() - t0)); return real['_placed'](lines, new, *a)
    G.update(_read=read, _placed=placed); t0 = time.monotonic()
    try: text, missing = O['reading'](p); took = time.monotonic() - t0
    except Exception as e: return say('%-30s broke off: %s: %s' % (name, type(e).__name__, e))
    finally: G.update(real)
    there = lambda texts: len(set(cells) & set(texts)); got = text.split('\n')
    say('%-30s first %3d, at the end %3d of %d | %s | first reading %.1f s, in all %.1f s | rounds: %s | not in the page: %d %s' % (name, there([l[0] for l in first]), there(got), len(cells),
        'SAYS that parts are missing' if missing else 'says nothing', sum(spent), took, ', '.join(rounds) or 'none that found something', len(set(got) - set(cells)), sorted(set(got) - set(cells))[:3]))


def main():
    say('macOS %s, %s, %d processors, %.0f GB; Python %s' % (platform.mac_ver()[0], platform.machine(), os.cpu_count(), os.sysconf('SC_PAGE_SIZE') * os.sysconf('SC_PHYS_PAGES') / 2**30, platform.python_version()))
    say('\ntests/test_ocr.py:')
    with subprocess.Popen([sys.executable, '-I', '-u', 'tests/test_ocr.py'], cwd=ROOT, stdout=-1, stderr=-2, text=True) as run:
        for line in run.stdout: say('  ' + line.rstrip()[:900])
    say('exit %d after %.0f s\n' % (run.returncode, time.monotonic() - BEGAN))
    small = dict(at=(120, 620, 1120), rows=36, size=(1654, 2339), font=26, step=60)
    with tempfile.TemporaryDirectory() as t:
        p = pathlib.Path(t).resolve() / 'page.png'
        page('warm-up', letter(), 0, p); page('letter', letter(), 0, p); page('table', table(), 0, p)
        for k, c in enumerate(WAYS): page('only column %d' % (k + 1), table((200 + 1400 * k,), (c,)), 0, p)
        page('small table with frames', table(frames=True, **small), 0, p); page('small table, light on dark', table(ink=(225, 228, 235), ground=(20, 24, 40), **small), 0, p); page('small table, faint', table(ink=(195, 195, 195), **small), 0, p)
        for a in (90, 180, 270): page('table turned by %d' % a, table(), a, p)
        page('running text', ledger(), 0, p); page('running text turned by 90', ledger(), 90, p); page('empty page', (Image.new('RGB', (4400, 5400), 'white'), []), 0, p)
    say('%.0f seconds in all' % (time.monotonic() - BEGAN))
    if os.environ.get('GITHUB_ACTIONS'):   # the same text where it can be read without signing in
        text, k = '\n'.join(out), 0
        while text and k < 9:
            cut = len(text) if len(text) <= 3800 else text.rfind('\n', 0, 3800); part, text = text[:cut], text[cut + 1:]; k += 1
            print('::notice title=ocr probe 2, %d::%s' % (k, part.replace('%', '%25').replace('\r', '').replace('\n', '%0A')), flush=True)
    sys.exit(run.returncode)


main()

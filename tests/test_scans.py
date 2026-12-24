"""Scanned pages and pictures: what is on them is read or it is said what was not, and nothing of them stays behind. Pages made here. Most of it with a
stand-in for the recognition, which writes down what it was given; the parts marked “macOS” are read by Apple Vision itself. No model is loaded."""
import io, json, os, pathlib, runpy, shutil, signal, subprocess, sys, tempfile, time, types
from PIL import Image, ImageDraw, ImageFont
source = pathlib.Path.cwd(); P = pathlib.Path; bad = 0; REAL = runpy.run_path(str(source / 'tests/real_vision.py'))
FONT = '/System/Library/Fonts/Supplemental/Arial Unicode.ttf'


def check(name, test):
    global bad
    try: got = test(); ok = got is True
    except Exception as e: got, ok = '%s: %s' % (type(e).__name__, e), False
    if REAL['refused'](): REAL['stop'](bad)
    bad += not ok; print(('PASS ' if ok else 'FAIL ') + name + ('' if ok else ' | ' + str(got)[:900]), flush=True)


STAND_IN = """import io, json, pathlib, tempfile, time
from PIL import Image
NOW = 'now'
def reading(p, wait=40):
    # the grey of the page is its number
    n = round(Image.open(io.BytesIO(p) if isinstance(p, bytes) else p).convert('L').getpixel((100, 100)) / 4)
    lying = sorted(str(f) for f in pathlib.Path(tempfile.gettempdir()).rglob('*') if f.is_file())
    with open('seen', 'a') as f: f.write(json.dumps([n, lying]) + chr(10))
    while pathlib.Path('slow').exists(): time.sleep(.02)
    words = pathlib.Path('words'); return (words.read_text() if words.exists() else 'Sheet %d names the code Q%d.') % (n, n), False
"""
FILES = ('knowledge.py', 'own.py', 'caseingest.py', 'casestore.py', 'attachments.py', 'importfile.py', 'health.py', 'video.py')


def scan(path, pages, stamp=''):
    """A scanned document: one picture over each page, in a grey that gives its number, and if wanted a typed line on it."""
    from reportlab.pdfgen import canvas
    from reportlab.lib.utils import ImageReader
    c = canvas.Canvas(str(path), pagesize=(595, 842))
    for n in range(1, pages + 1):
        c.drawImage(ImageReader(Image.new('RGB', (1000, 1414), (4 * n,) * 3)), 0, 0, 595, 842)
        if stamp: c.setFont('Helvetica', 8); c.drawString(20, 20, stamp % n)
        c.showPage()
    c.save(); return path


def seen(): return [json.loads(l) for l in P('seen').read_text().splitlines()] if P('seen').exists() else []


with tempfile.TemporaryDirectory(prefix='scans-') as folder:
    folder = P(folder).resolve(); os.chdir(folder); [shutil.copy(source / n, folder) for n in FILES]; [P(d).mkdir() for d in ('own', 'artifacts', 'empty')]; own = P('own'); P('ocr.py').write_text(STAND_IN)
    load = lambda n: types.SimpleNamespace(**runpy.run_path(n))
    three = scan(own / 'three.pdf', 3)

    # ---- the picture of a private page is in no file: not while it is read, and not after Stop or Quit
    env = dict(os.environ, TMPDIR=str(folder / 'empty') + '/', HARBOR_CASE='Test')
    ways = {'Knowledge': (['knowledge.py', 'add'], [[str(three), 'three.pdf']]), 'a legal case': (['importfile.py'], [1, str(three), 'three.pdf']),
            'a chat': (['-c', "import json, runpy, sys; json.loads(input()); print(runpy.run_path('attachments.py')['read_all']([dict(name='three.pdf', path='own/three.pdf', kind='pdf')])[0])"], [])}
    for name, (program, request) in ways.items():
        P('seen').unlink(missing_ok=True); P('slow').touch(); p = subprocess.Popen([sys.executable, '-I', *program], stdin=-1, stdout=-1, stderr=-1, text=True, env=env, start_new_session=True)
        p.stdin.write(json.dumps(request) + '\n'); p.stdin.close(); end = time.monotonic() + 30
        while not seen() and p.poll() is None and time.monotonic() < end: time.sleep(.02)
        during = seen(); os.killpg(p.pid, signal.SIGTERM); p.wait(10); after = sorted(str(f.relative_to(folder)) for d in ('empty', 'artifacts') for f in P(folder, d).rglob('*'))
        check('%s: while a scanned page is read, and after Stop, no picture of it lies in a file' % name, lambda: (len(during) == 1 and during[0][1] == [] and after == []) or (during, after, p.stderr.read()[-300:]))
        P('slow').unlink()

    # ---- each page is given back before the next one is read, and one reader reads them all, so that it remembers when macOS refuses
    P('ocr.py').write_text("import objc, Foundation as F\nkept = []\ndef reading(p, wait=40):\n    kept.append(objc.WeakRef(F.NSMutableData.dataWithLength_(9))); return 'page %d, %d earlier pages kept' % (len(kept), sum(r() is not None for r in kept[:-1])), False\n")
    R = load('caseingest.py'); check('what macOS made for a page does not stay until the end', lambda: (g := R.read_pages(three)[0]) == [['page %d, 0 earlier pages kept' % n] for n in (1, 2, 3)] or g)
    K = load('knowledge.py'); kept = []
    class Meaning:   # a stand-in for the sentence model of macOS
        def embeddingResultForString_language_error_(self, text, *a): import objc, Foundation as F; kept.append(objc.WeakRef(F.NSMutableData.dataWithLength_(9))); return self, None
        def enumerateTokenVectorsInRange_usingBlock_(self, r, block): import Foundation as F; block(F.NSArray.arrayWithArray_([1.0, 2.0]), (0, 4), None)
    K._tokens.__globals__['_model'][:] = [Meaning()]
    check('nor what it made for a passage of a long document', lambda: ([len(K.sentence_vectors('The tide turns at nine.')) for _ in range(3)], [r() is None for r in kept]) == ([1] * 3, [True] * 3) or [r() is None for r in kept])

    # ---- macOS: a page in memory is read like a file, also by the process that is asked when macOS refuses this one
    REAL['put'](folder, source); O = load('ocr.py'); im = Image.new('RGB', (1000, 1414), 'white'); d = ImageDraw.Draw(im)
    for k in range(14): d.text((70, 90 + 80 * k), 'Row %d: the keeper noted %d lamps.' % (k + 1, 31 * k + 7), fill='black', font=ImageFont.truetype(FONT, 34))
    im.save('page.png'); page = P('page.png').read_bytes(); got = O.reading(P('page.png'))
    check('macOS: a page in memory reads like the same page in a file', lambda: 'Row 14: the keeper noted 410 lamps.' in got[0] and O.reading(page) == got or (got, O.reading(page)))
    check('macOS: a new process reads the page in memory, too', lambda: O._apart(page, 5) == got or (got, O._apart(page, 5)))

if bad: print('%d checks failed' % bad); sys.exit(1)
print('PASS: scanned pages and pictures')

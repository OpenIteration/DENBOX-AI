"""Why did one Japanese line come back empty on GitHub's macOS 15? This branch is never merged. Made-up pictures only.
First what macOS says about languages and the font; then the line 20 times: what Vision itself answers, its error and confidence, and what the
earlier ocr.py (probe/ocr_before.py, bb5bd0a) and the new one make of it; the same for other lines, fewer times; then tests/test_ocr.py."""
import collections, hashlib, os, pathlib, platform, runpy, subprocess, sys, tempfile, time
from PIL import Image, ImageDraw, ImageFont
import Foundation as F, Vision as V
ROOT = pathlib.Path(__file__).resolve().parents[1]; NEW, OLD = runpy.run_path(str(ROOT / 'ocr.py')), runpy.run_path(str(ROOT / 'probe' / 'ocr_before.py'))
FONT = '/System/Library/Fonts/Supplemental/Arial Unicode.ttf'; out = []; BEGAN = time.monotonic()


def say(text): out.append(text); print(text, flush=True)


def vision(p, guess, languages=None):
    """(finished, error, [(text, confidence)] or None, seconds) of one new request with a new handler."""
    r = V.VNRecognizeTextRequest.new(); r.setRecognitionLevel_(V.VNRequestTextRecognitionLevelAccurate); r.setAutomaticallyDetectsLanguage_(guess)
    if languages: r.setRecognitionLanguages_(languages)
    h = V.VNImageRequestHandler.alloc().initWithURL_options_(F.NSURL.fileURLWithPath_(str(p)), F.NSDictionary.dictionary()); t = time.monotonic(); ok, why = h.performRequests_error_([r], None)
    return bool(ok), why and '%s %s: %s' % (why.domain(), why.code(), why.localizedDescription()), None if r.results() is None else [(str(o.topCandidates_(1)[0].string()), round(float(o.topCandidates_(1)[0].confidence()), 2)) for o in r.results()], time.monotonic() - t


def main():
    say('macOS %s, %s; Python %s' % (platform.mac_ver()[0], platform.machine(), platform.python_version()))
    q = V.VNRecognizeTextRequest.new(); known, why = q.supportedRecognitionLanguagesAndReturnError_(None); say('languages of revision %d: %s%s' % (q.revision(), list(known or []), ', error %s' % why if why else ''))
    font = ImageFont.truetype(FONT, 44); say('font: %s, %d bytes, sha256 %s' % (font.getname(), os.path.getsize(FONT), hashlib.sha256(pathlib.Path(FONT).read_bytes()).hexdigest()[:16]))
    line = '温室の鍵は青いフックに掛かっています。'; look = lambda c: bytes(font.getmask(c)); shapes = {c: look(c) for c in line}
    say('letters of the line: %d, drawn as different pictures: %d, drawn as the box for a missing letter: %s' % (len(set(line)), len(set(shapes.values())), [c for c in shapes if shapes[c] == look('\uffff')] or 'none'))
    with tempfile.TemporaryDirectory() as t:
        p = pathlib.Path(t).resolve() / 'line.png'
        def draw(text): im = Image.new('RGB', (1240, 1000), 'white'); ImageDraw.Draw(im).text((90, 120), text, fill='black', font=font); im.save(p)
        for text, times in ((line, 20), ('温室的钥匙挂在蓝色的钩子上。', 5), ('Ключ от теплицы висит на синем крючке.', 5), ('Der Schlüssel hängt über dem grünen Türrahmen.', 5), ('HARBOR TEST 4417', 20)):
            draw(text); say('\n%s\n  picture: sha256 %s' % (text, hashlib.sha256(p.read_bytes()).hexdigest()[:16])); same = collections.Counter()
            for n in range(times):
                ok, why, got, took = vision(p, True); before, now = OLD['reading'](p), NEW['reading'](p); row = 'finished %s, error %s, read %s | before %r | now %r%s' % (ok, why, got, before, now, ', faults %s' % NEW['faults'] if NEW['faults'] else '')
                same[row] += 1
                if same[row] == 1: say('  no. %d, %.1f s: %s' % (n + 1, took, row))
            say('  of %d: %s' % (times, ', '.join('%d as first seen %d.' % (c, k) for k, c in enumerate(same.values(), 1))))
            say('  without guessing: %s' % (vision(p, False)[:3],)); say('  told Japanese: %s' % (vision(p, False, ['ja-JP'])[:3],)) if text == line else None
    say('\n%.0f seconds\n\ntests/test_ocr.py:' % (time.monotonic() - BEGAN))
    with subprocess.Popen([sys.executable, '-I', '-u', 'tests/test_ocr.py'], cwd=ROOT, stdout=-1, stderr=-2, text=True) as run:
        for l in run.stdout: 'made-up failure' in l or say('  ' + l.rstrip()[:900])
    say('exit %d, %.0f seconds in all' % (run.returncode, time.monotonic() - BEGAN))
    if os.environ.get('GITHUB_ACTIONS'):   # the same text where it can be read without signing in
        text, k = '\n'.join(out), 0
        while text and k < 9:
            cut = len(text) if len(text) <= 3800 else text.rfind('\n', 0, 3800); part, text = text[:cut], text[cut + 1:]; k += 1
            print('::notice title=ocr probe 3, %d::%s' % (k, part.replace('%', '%25').replace('\r', '').replace('\n', '%0A')), flush=True)
    sys.exit(run.returncode)


main()

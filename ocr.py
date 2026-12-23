"""Text in a picture, read by Apple Vision on this Mac.

Vision scales a picture down before it reads it, so of a page full of small print it silently loses lines: on a dense test page
38 of 200 lines came out right on macOS 27, and less than a third of the text on a macOS 15 runner. So a page with small letters is
read a second time in overlapping strips, and the fuller of the two readings is used.

Fuller means text that Vision is sure of. On macOS 15 it took a table of short English cells for Chinese and gave a long text of
nonsense, with a low confidence. If the best reading is that unsure, the page is read once more without guessing the language."""
import Vision as V, Foundation as F, Quartz
LARGE = 2600       # pixels: smaller pictures are read completely as they are
SMALL = .016        # letters lower than this part of the picture are small print
GOOD = .05          # and strips are made so that they are about this part of a strip
BLIND = 6           # strips for a large page of which the first reading gave nothing
OVER = .02          # each strip reaches this far into its neighbours: a line cut by one edge is whole in the next strip


SURE = .75          # a reading in the wrong language has a confidence of about .3 to .5, a right one of .9 and more


def _requests(regions, guess=True):
    out = []
    for r in regions:
        req = V.VNRecognizeTextRequest.new(); req.setRecognitionLevel_(V.VNRequestTextRecognitionLevelAccurate)
        req.setAutomaticallyDetectsLanguage_(guess)  # otherwise Chinese, Japanese and Arabic pages give no text at all
        if r: req.setRegionOfInterest_(((r[0], r[1]), (r[2], r[3])))
        out.append(req)
    return out


def _lines(req, r=(0, 0, 1, 1)):
    """[(text, x, y, width, height, down, confidence)] in parts of the whole picture, y from the bottom; down: where the foot of the letters points."""
    out = []
    for o in req.results() or []:
        b, top, foot = o.boundingBox(), o.topLeft(), o.bottomLeft()
        best = o.topCandidates_(1)[0]
        out.append((str(best.string()), r[0] + b.origin.x * r[2], r[1] + b.origin.y * r[3], b.size.width * r[2], b.size.height * r[3],
                    ((foot.x - top.x) * r[2], (foot.y - top.y) * r[3]), float(best.confidence())))
    return out


def _size(p):
    source = Quartz.CGImageSourceCreateWithURL(F.NSURL.fileURLWithPath_(str(p.absolute())), None); about = source and Quartz.CGImageSourceCopyPropertiesAtIndex(source, 0, None) or {}
    return int(about.get('PixelWidth') or 0), int(about.get('PixelHeight') or 0)


def _middle(v): return sorted(v)[len(v) // 2]


def _columns(lines, side):
    """Two columns of running text one after the other. A table keeps its order: its cells are short."""
    a, w = (2, 4) if side else (1, 3)
    if len(lines) < 16 or _middle([l[w] for l in lines]) < .25: return lines
    edges = sorted((l[a], l[a] + l[w]) for l in lines); reach = 0
    for k, (start, end) in enumerate(edges):
        if k >= 8 and len(edges) - k >= 8 and start > reach:
            first, second = [l for l in lines if l[a] < start], [l for l in lines if l[a] >= start]
            turned = _middle([l[5][0] for l in lines]) < 0 if side else _middle([l[5][1] for l in lines]) > 0
            return second + first if turned else first + second
        reach = max(reach, end)
    return lines


def _weight(lines): return sum(len(l[0]) * l[6] for l in lines)


def _sure(lines): return _weight(lines) >= SURE * sum(len(l[0]) for l in lines)


def _better(whole, strips):
    """The reading that holds more text Vision is sure of. A line cut in two by a strip counts twice, so strips have to win clearly or join pieces."""
    a, b = _weight(whole), _weight(strips)
    return strips if b > 1.03 * a or b >= a and len(whole) > 1.2 * len(strips) else whole


def _whole(handler, guess):
    whole = _requests([None], guess)
    return _lines(whole[0]) if handler.performRequests_error_(whole, None)[0] else []


def _strips(handler, guess, n, side, back):
    """The page read in n overlapping strips, from its head to its foot. side: the lines run up or down; back: the head is at the other end."""
    regions = []
    for k in range(n):
        lo, hi = max(0, k / n - OVER), min(1, (k + 1) / n + OVER); regions.append((lo, 0, hi - lo, 1) if side else (0, lo, 1, hi - lo))
    parts = _requests(regions, guess)
    if not handler.performRequests_error_(parts, None)[0]: return []
    kept = []
    for k, (req, r) in enumerate(zip(parts, regions)):
        mid = lambda l: l[1] + l[3] / 2 if side else l[2] + l[4] / 2
        kept.append([l for l in _lines(req, r) if k / n <= mid(l) < (k + 1) / n or k == n - 1 and mid(l) >= 1])   # a line belongs to the strip its middle is in
    if back: kept.reverse()      # from the head of the page to its foot
    return _columns([l for part in kept for l in part], side)


def _lie(lines):
    """(whether the page lies on its side, whether its head is at the other end)"""
    dx, dy = _middle([l[5][0] for l in lines]), _middle([l[5][1] for l in lines]); side = abs(dx) > abs(dy)
    return side, (dx if side else dy) < 0


def _size_of(lines):
    side = _lie(lines)[0]; return _middle([l[3] if side else l[4] for l in lines])


def _fitting(handler, guess, lines):
    """The page once more in strips that fit its letters, if that finds more."""
    return _better(lines, _strips(handler, guess, min(8, max(2, round(GOOD / max(_size_of(lines), .001)))), *_lie(lines)))


def _read(handler, p, guess):
    lines = _whole(handler, guess); large = max(_size(p)) >= LARGE
    if len(lines) < 12:
        if not large or lines and _sure(lines): return lines
        # Nothing, or nonsense: macOS 15 gives up on some large pages as a whole. How the page lies is not known either.
        for side in (False, True):
            found = _strips(handler, guess, BLIND, side, not side)
            if len(found) >= 4 and _sure(found): return _fitting(handler, guess, found)   # now the size and the direction are known
        return lines
    return _fitting(handler, guess, lines) if large and _size_of(lines) < SMALL else lines


def read(p):
    handler = V.VNImageRequestHandler.alloc().initWithURL_options_(F.NSURL.fileURLWithPath_(str(p.absolute())), F.NSDictionary.dictionary())
    lines = _read(handler, p, True)
    if not _sure(lines) or not lines and max(_size(p)) >= LARGE:
        plain = _read(handler, p, False)
        if _weight(plain) > _weight(lines): lines = plain
    return '\n'.join(l[0] for l in lines)

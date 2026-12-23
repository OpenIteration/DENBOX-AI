"""Text in a picture, read by Apple Vision on this Mac.

Vision scales a picture down before it reads it, so of a page full of small print it silently loses lines: on a dense test page
38 of 200 lines came out right on macOS 27, and less than a third of the text on a macOS 15 runner. So a page with small letters is
read a second time in overlapping strips, and the fuller of the two readings is used."""
import Vision as V, Foundation as F, Quartz
LARGE = 2600       # pixels: smaller pictures are read completely as they are
SMALL = .016        # letters lower than this part of the picture are small print
GOOD = .05          # and strips are made so that they are about this part of a strip
OVER = .02          # each strip reaches this far into its neighbours: a line cut by one edge is whole in the next strip


def _requests(regions):
    out = []
    for r in regions:
        req = V.VNRecognizeTextRequest.new(); req.setRecognitionLevel_(V.VNRequestTextRecognitionLevelAccurate)
        req.setAutomaticallyDetectsLanguage_(True)   # otherwise Chinese, Japanese and Arabic pages give no text at all
        if r: req.setRegionOfInterest_(((r[0], r[1]), (r[2], r[3])))
        out.append(req)
    return out


def _lines(req, r=(0, 0, 1, 1)):
    """[(text, x, y, width, height, down)] in parts of the whole picture, y from the bottom; down: where the foot of the letters points."""
    out = []
    for o in req.results() or []:
        b, top, foot = o.boundingBox(), o.topLeft(), o.bottomLeft()
        out.append((str(o.topCandidates_(1)[0].string()), r[0] + b.origin.x * r[2], r[1] + b.origin.y * r[3], b.size.width * r[2], b.size.height * r[3],
                    ((foot.x - top.x) * r[2], (foot.y - top.y) * r[3])))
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


def read(p):
    handler = V.VNImageRequestHandler.alloc().initWithURL_options_(F.NSURL.fileURLWithPath_(str(p.absolute())), F.NSDictionary.dictionary())
    whole = _requests([None])
    if not handler.performRequests_error_(whole, None)[0]: return ''
    lines = _lines(whole[0]); text = '\n'.join(l[0] for l in lines)
    if len(lines) < 12: return text
    dx, dy = _middle([l[5][0] for l in lines]), _middle([l[5][1] for l in lines]); side = abs(dx) > abs(dy)   # side: the page lies on its side
    size = _middle([l[3] if side else l[4] for l in lines])
    if size >= SMALL or max(_size(p)) < LARGE: return text
    n = min(8, max(2, round(GOOD / max(size, .001)))); regions = []
    for k in range(n):
        lo, hi = max(0, k / n - OVER), min(1, (k + 1) / n + OVER); regions.append((lo, 0, hi - lo, 1) if side else (0, lo, 1, hi - lo))
    parts = _requests(regions)
    if not handler.performRequests_error_(parts, None)[0]: return text
    kept = []
    for k, (req, r) in enumerate(zip(parts, regions)):
        mid = lambda l: l[1] + l[3] / 2 if side else l[2] + l[4] / 2
        kept.append([l for l in _lines(req, r) if k / n <= mid(l) < (k + 1) / n or k == n - 1 and mid(l) >= 1])   # a line belongs to the strip its middle is in
    if (dx if side else dy) < 0: kept.reverse()      # from the head of the page to its foot
    again = '\n'.join(l[0] for l in _columns([l for part in kept for l in part], side))
    return again if len(again) > 1.03 * len(text) or len(again) >= len(text) and len(lines) > 1.2 * sum(map(len, kept)) else text

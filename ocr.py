"""Text in a picture, read by Apple Vision on this Mac.

Vision scales a picture down before it reads it, so of a page full of small print it silently loses lines: on a dense test page
38 of 200 lines came out right on macOS 27, and less than a third of the text on a macOS 15 runner. So a page with small letters is
read a second time in overlapping strips, and the fuller of the two readings is used.

Fuller means text that Vision is sure of. On macOS 15 it took a table of short English cells for Chinese and gave a long text of
nonsense, with a low confidence. If the best reading is that unsure, the page is read once more without guessing the language.

Vision also leaves out whole blocks of a page, with full confidence in the rest. So the picture is searched for print that no line covers,
those places are read again, and if some stay unread the caller is told (`reading`)."""
import sys
import Vision as V, Foundation as F, Quartz
LARGE = 2600       # pixels: smaller pictures are read completely as they are
SMALL = .016        # letters lower than this part of the picture are small print
GOOD = .05          # and strips are made so that they are about this part of a strip
BLIND = 6           # strips for a large page of which the first reading gave nothing
OVER = .02          # each strip reaches this far into its neighbours: a line cut by one edge is whole in the next strip


SURE = .75          # a reading in the wrong language has a confidence of about .3 to .5, a right one of .9 and more
POOR = .45          # Vision answers .3, .5 or 1; a right line of Japanese has .5 on macOS 15, so for Chinese, Japanese and Korean that is enough


def _requests(regions, guess=True):
    out = []
    for r in regions:
        req = V.VNRecognizeTextRequest.new(); req.setRecognitionLevel_(V.VNRequestTextRecognitionLevelAccurate)
        req.setAutomaticallyDetectsLanguage_(guess)  # otherwise Chinese, Japanese and Arabic pages give no text at all
        if r: req.setRegionOfInterest_(((r[0], r[1]), (r[2], r[3])))
        out.append(req)
    return out


faults = []         # what Vision answered in place of a reading, for the reader of the log and for reading()
PAUSES = .3, 1, 3, 6, 12   # seconds before Vision is asked again after an error. macOS keeps its reading model ready for all apps in one place; when it is missing there, every
# request fails until it is built again. On 23 Dec 2026 that happened 25 times on one Mac, for 1 to 22 seconds, two times for about 75, and once a program was refused for
# 4 minutes, until it ended. Programs started meanwhile could read at once. So after the first pauses a process of its own is asked (`_apart`).
HERE = 3            # pauses in this process before that
SHUT = 60           # seconds after a refusal by both in which the next pictures (a long scan) are asked for without pauses and without another process
NOW = 'now'         # what reading() says in place of True when macOS refused: the same picture can be read later
patience = [sum(PAUSES)]   # seconds of waiting left for this picture
given_up = []       # questions that stayed without an answer
shut = [None]       # when macOS last refused this process and a new one
lame = [False]      # macOS refused this process and not a new one: then there is no use in waiting here
refused = []        # those of them that macOS may answer later; a damaged picture is none of them


def _ask(handler, regions, guess=True):
    """The finished requests, one for each region. An error of Vision is written down and asked again after a pause, at least once; [] when it stays."""
    import time
    for n in range(len(PAUSES) + 1):
        reqs = _requests(regions, guess); ok, why = handler.performRequests_error_(reqs, None)
        if ok and all(q.results() is not None for q in reqs): return reqs
        faults.append('%s %s: %s' % (why.domain(), why.code(), why.localizedDescription()) if why else 'no error and no result'); print('Text recognition:', faults[-1], file=sys.stderr, flush=True)
        broken = bool(why) and (str(why.domain()), int(why.code())) == ('com.apple.Vision', 13)   # no picture: waiting does not help
        if n and (broken or patience[0] <= 0) or n == len(PAUSES): break
        if not broken and patience[0] > 0: nap = min(PAUSES[n], patience[0]); patience[0] -= nap; time.sleep(nap)
    given_up.append(len(regions)); refused.extend([] if broken else [len(regions)]); return []


def _lines(req, r=(0, 0, 1, 1)):
    """[(text, x, y, width, height, down, confidence)] in parts of the whole picture, y from the bottom; down: where the foot of the letters points."""
    out = []
    for o in req.results() or []:
        b, top, foot = o.boundingBox(), o.topLeft(), o.bottomLeft()
        best = o.topCandidates_(1)[0]
        out.append((str(best.string()), r[0] + b.origin.x * r[2], r[1] + b.origin.y * r[3], b.size.width * r[2], b.size.height * r[3],
                    ((foot.x - top.x) * r[2], (foot.y - top.y) * r[3]), float(best.confidence())))
    return out


def _source(p):
    """The picture for Quartz. `p` is a file, or the bytes of a picture: a page of a scan is never written to the disk."""
    return Quartz.CGImageSourceCreateWithData(p, None) if isinstance(p, bytes) else Quartz.CGImageSourceCreateWithURL(F.NSURL.fileURLWithPath_(str(p.absolute())), None)


def _size(p):
    source = _source(p); about = source and Quartz.CGImageSourceCopyPropertiesAtIndex(source, 0, None) or {}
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
    whole = _ask(handler, [None], guess); return _lines(whole[0]) if whole else []


def _strips(handler, guess, n, side, back):
    """The page read in n overlapping strips, from its head to its foot. side: the lines run up or down; back: the head is at the other end."""
    regions = []
    for k in range(n):
        lo, hi = max(0, k / n - OVER), min(1, (k + 1) / n + OVER); regions.append((lo, 0, hi - lo, 1) if side else (0, lo, 1, hi - lo))
    parts = _ask(handler, regions, guess); kept = []
    if not parts: return []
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

# ---- What Vision left out. It loses whole blocks without a word: on a macOS 15 runner 102 of 300 cells of a table, one column alone completely.
# Which ones depends on how the page is divided. So the picture itself is asked where print is, without Vision, and those places are read again.
FINE = 1800         # pixels of the longer side in which print is looked for
AGAIN = 20, 7, 2     # rows of print in one field, round by round: each round divides the places in another way
CALM = .35          # on test pages with noise, stains and frames print stays below .1, chance rows in 60 photos lie above .18
FIELDS = 40         # fields in one round
WAIT = 8, 40        # seconds for reading again: at least and at most; between them twice the time of the first reading


def _grey(p):
    """The picture in grey and small, turned as Vision turns it: as the camera noted in the file."""
    import numpy as np
    source = _source(p)
    small = source and Quartz.CGImageSourceCreateThumbnailAtIndex(source, 0, {Quartz.kCGImageSourceCreateThumbnailFromImageAlways: True, Quartz.kCGImageSourceThumbnailMaxPixelSize: FINE, Quartz.kCGImageSourceCreateThumbnailWithTransform: True})
    if not small: return None
    w, h = Quartz.CGImageGetWidth(small), Quartz.CGImageGetHeight(small); c = Quartz.CGBitmapContextCreate(None, w, h, 8, w, Quartz.CGColorSpaceCreateDeviceGray(), 0)
    Quartz.CGContextSetGrayFillColor(c, 1, 1); Quartz.CGContextFillRect(c, ((0, 0), (w, h))); Quartz.CGContextDrawImage(c, ((0, 0), (w, h)), small)
    return np.frombuffer(bytes(Quartz.CGDataProviderCopyData(Quartz.CGImageGetDataProvider(Quartz.CGBitmapContextCreateImage(c)))), np.uint8).reshape(h, w)


def _runs(mask):
    import numpy as np
    d = np.diff(np.pad(mask.astype(np.int8), ((0, 0), (1, 1))), axis=1); y, a = np.nonzero(d == 1); return y, a, np.nonzero(d == -1)[1]


def _shapes(mask):
    """The connected shapes of a mask: (boxes x0 y0 x1 y1, points, a function that tells the shape at given points)."""
    import numpy as np
    y, a, b = _runs(mask); wide = mask.shape[1] + 2; name = np.arange(len(y)); start, end = y * wide + a, y * wide + b
    if not len(y): return np.zeros((0, 4), int), np.zeros(0), None
    first = np.searchsorted(end, start + wide); many = np.maximum(0, np.searchsorted(start, end + wide, 'right') - first)   # the pieces touching it in the next row
    i = np.repeat(np.arange(len(y)), many); j = np.arange(many.sum()) - np.repeat(np.cumsum(many) - many, many) + np.repeat(first, many)
    while (apart := name[i] != name[j]).any():
        i, j = i[apart], j[apart]; p, q = name[i], name[j]; np.minimum.at(name, np.maximum(p, q), np.minimum(p, q))
        while (name[name] != name).any(): name = name[name]
    name = np.unique(name, return_inverse=True)[1]; n = name.max() + 1; box = np.zeros((n, 4), int); box[:, :2] = max(mask.shape) + 2
    np.minimum.at(box[:, 0], name, a); np.minimum.at(box[:, 1], name, y); np.maximum.at(box[:, 2], name, b); np.maximum.at(box[:, 3], name, y + 1)
    return box, np.bincount(name, b - a), lambda x, y: name[np.searchsorted(start, y * wide + x, 'right') - 1]


def _around(v, r=20):
    """The mean of the points around each point."""
    import numpy as np
    for _ in 0, 1:
        s = np.cumsum(np.pad(v, ((1, 0), (0, 0))), 0, dtype=np.float64); n = np.arange(len(v)); lo, hi = np.maximum(0, n - r), np.minimum(len(v), n + r + 1)
        v = ((s[hi] - s[lo]) / (hi - lo)[:, None]).T
    return v


def _letters(grey):
    """Shapes that can be letters, dark ones and light ones: [(boxes, points)]. Rules, frames and edges are taken away first."""
    import numpy as np
    v = grey.astype(np.float64); mean = _around(v); apart = np.maximum(14, .5 * np.sqrt(np.maximum(0, _around(v * v) - mean * mean))); out = []
    for mask in (v < mean - apart, v > mean + apart):
        for m in (mask, mask.T):
            y, a, b = _runs(m); far = b - a > 60
            for k, p, q in zip(y[far], a[far], b[far]): m[k, p:q] = False
        box, n, _ = _shapes(mask); size = box[:, 2:] - box[:, :2]; most = size.max(1); ok = (most >= 5) & (most <= 110) & (n >= 5); out.append((box[ok], n[ok]))
    return out


def _rows(grey, box, n, light):
    """Letters standing in rows: [(x0, y0, x1, y1, height, number)]. Print has an even foot or head, letters of like height and a calm ground, and is not one shape repeated."""
    import numpy as np
    w, h = box[:, 2] - box[:, 0], box[:, 3] - box[:, 1]; ok = (h >= 4) & (h <= 90) & (w <= 14 * h); box, n, h = box[ok], n[ok], h[ok]; out = []
    if not 4 <= len(box) <= 40000: return out   # more is a pattern or noise, not print
    near = np.zeros(grey.shape, bool)
    for (x0, y0, x1, y1), t in zip(box.tolist(), h.tolist()): near[y0 + t // 4:y1 - t // 4, max(0, x0 - max(2, 3 * t // 4)):x1 + max(2, 3 * t // 4)] = True
    row = _shapes(near)[2]((box[:, 0] + box[:, 2]) // 2, (box[:, 1] + box[:, 3]) // 2); order = np.lexsort((box[:, 0], row))
    for k in np.split(order, np.flatnonzero(np.diff(row[order])) + 1):
        if len(k) < 4: continue
        b, m = box[k], n[k]; new = np.flatnonzero(np.r_[True, b[1:, 0] > np.maximum.accumulate(b[:, 2])[:-1]])   # where the next character begins: one of Chinese or with an accent has several shapes
        whole = np.stack([b[new, 0], np.minimum.reduceat(b[:, 1], new), np.maximum.reduceat(b[:, 2], new), np.maximum.reduceat(b[:, 3], new)], 1)
        for b, m in ((b, m), (whole, np.add.reduceat(m, new))):
            tall = b[:, 3] - b[:, 1]; size = np.median(tall); ok = (tall > .5 * size) & (tall < 1.9 * size); b, m = b[ok], m[ok]; step = max(1, .13 * size)
            if len(b) > 3 and max((abs(np.diff(b[:, side])) <= step).mean() for side in (1, 3)) >= .5 and m.std() >= .07 * m.mean(): break
        else: continue
        x0, y0, x1, y1 = b[:, 0].min(), b[:, 1].min(), b[:, 2].max(), b[:, 3].max()
        deep, dark, half, pale, bright = np.percentile(grey[y0:y1, x0:x1], (4, 15, 50, 85, 96)); ground, ink = (dark, bright) if light else (pale, deep)
        if abs(ground - ink) < 25 or abs(ground - half) > .35 * abs(ground - ink): continue
        m = max(2, int(size / 2)); edge = np.concatenate([grey[max(0, y0 - m):y0, x0:x1].ravel(), grey[y1:y1 + m, x0:x1].ravel()])   # above and below: calm beside print, not in a photo
        if len(edge) and np.subtract(*np.percentile(edge, (90, 25))) > CALM * abs(ground - ink): continue
        out.append((x0, y0, x1, y1, float(size), len(b)))
    return out


class _Page:
    """Where the page has print, and which of it is in no line that was read."""
    def __init__(self, grey):
        import numpy as np
        self.grey, self.shape, self.letters, self.every, self.known = grey, grey.shape, _letters(grey), None, {}; box = np.concatenate([b for b, _ in self.letters]).astype(int); ink = np.repeat((0, 1), [len(b) for b, _ in self.letters])
        order = np.argsort(box[:, 1] + box[:, 3]); box = box[order]; self.points = np.concatenate([n for _, n in self.letters])[order]; self.shapes = box, ink[order], (box[:, 0] + box[:, 2]) / 2, (box[:, 1] + box[:, 3]) / 2

    def over(self, l, x, y, end=2):
        """Which of these points of the small picture, counted from the top, lie on the line. A slanting line is no upright box: that would also cover its neighbours."""
        h, w = self.shape; cx, cy, wide, high = (l[1] + l[3] / 2) * w, (1 - l[2] - l[4] / 2) * h, l[3] * w, l[4] * h; dx, dy = l[5][0] * w, -l[5][1] * h; tall = (dx * dx + dy * dy) ** .5
        if not tall: return (abs(x - cx) <= wide / 2 + end) & (abs(y - cy) <= high / 2 + 2)
        dx, dy = dx / tall, dy / tall; tall = min(tall, max(wide, high)); long = 2 * self.half(l)
        return (abs((x - cx) * dy - (y - cy) * dx) <= long / 2 + end) & (abs((x - cx) * dx + (y - cy) * dy) <= tall / 2 + 2)

    def half(self, l):
        """Half the length of a line, along its letters."""
        h, w = self.shape; dx, dy = l[5][0] * w, -l[5][1] * h; tall = (dx * dx + dy * dy) ** .5; wide, high = l[3] * w, l[4] * h
        if not tall: return wide / 2
        dx, dy = abs(dx / tall), abs(dy / tall); tall = min(tall, max(wide, high)); return ((wide - tall * dx) / dy if dy > dx else (high - tall * dy) / dx) / 2

    def judged(self, lines):
        """(lines that are nonsense, lines that are less than the print under them). Nonsense: an unsure line over several rows, as when a column of short cells is
        taken for one line from top to bottom. Less: over two rows, or over clearly more characters than it has."""
        import numpy as np
        if self.every is None: self.every = self.rows()
        h, w = self.shape; nonsense, less = [], []
        every = [np.array(rows, float).reshape(-1, 6) for rows in self.every]
        for l in lines:
            box = (l[1] * w - 3, (1 - l[2] - l[4]) * h - 3, (l[1] + l[3]) * w + 3, (1 - l[2]) * h + 3); chars = len(''.join(l[0].split())); most = beside = 0
            for side, rows in enumerate(every):
                a, b, c, d = (box[1], box[0], box[3], box[2]) if side else box; part = (np.minimum(rows[:, 2], c) - np.maximum(rows[:, 0], a)) / (rows[:, 2] - rows[:, 0])
                middle = (rows[:, 0] + rows[:, 2]) / 2, (rows[:, 1] + rows[:, 3]) / 2; mine = rows[(part > .6) & (rows[:, 1] >= b) & (rows[:, 3] <= d) & self.over(l, *(middle[::-1] if side else middle))]
                count, foot, n = 0, -1, 0
                for r in mine[np.argsort(mine[:, 3])]:
                    n += r[5]
                    if r[1] >= foot: count, foot = count + 1, r[3]
                most, beside = max(most, count), max(beside, n)
            if most > 2 and l[6] < SURE: nonsense.append(l)
            elif most > 1 or beside > (2 * chars + 3 if _signs(l) else 1.5 * chars + 2): less.append(l)
        return nonsense, less

    def seen(self, lines):
        """(the shapes on each line, for each line its letters and how it stands, the shapes that are on no line and in no row of print)"""
        import numpy as np
        box, ink, x, y, h, w = *self.shapes, *self.shape; on = np.zeros((len(lines), len(x)), bool); rows = []
        for k, l in enumerate(lines): a, b = np.searchsorted(y, ((1 - l[2] - l[4]) * h - 3, (1 - l[2]) * h + 3)); on[k, a:b] = self.over(l, x[a:b], y[a:b], 0)
        if self.every is None: self.every = self.rows()
        stray = ~on.any(0)
        for side, found in enumerate(self.every):
            for q in found: stray &= ~((x >= q[side]) & (x <= q[2 + side]) & (y >= q[1 - side]) & (y <= q[3 - side]))
        way = [complex(l[5][0] * w, -l[5][1] * h) for l in lines]; way = [d / abs(d) if d else 1j for d in way]
        for k, l in enumerate(lines):
            d = sorted((d for d in way if (d / way[k]).real > .99), key=lambda d: (d / way[k]).imag); d = d[len(d) // 2]; dx, dy = d.real, d.imag; side = abs(dx) > abs(dy)   # the page says better than one short line how it lies
            wide, tall = box[:, 2] - box[:, 0], box[:, 3] - box[:, 1]
            if side: wide, tall = tall, wide
            part = self.grey[max(0, int((1 - l[2] - l[4]) * h)):int((1 - l[2]) * h) + 1, max(0, int(l[1] * w)):int((l[1] + l[3]) * w) + 1]
            if not on[k].any() or not part.size: rows.append(None); continue
            deep, half, bright = np.percentile(part, (3, 50, 97)); mine = on[k] & (ink == (bright - half > half - deep))   # light letters or dark ones
            if mine.any(): mine = mine & (tall >= .45 * np.percentile(tall[mine], 90)); size = np.median(tall[mine]); mine &= (tall >= .5 * size) & (tall <= 1.9 * size)   # not the specks
            if not mine.any(): rows.append(None); continue
            deep, at = x * dx + y * dy, x * dy - y * dx; head, foot = deep - tall / 2, deep + tall / 2   # in the direction of this line: its height, and along it
            light = bool(ink[mine][0]); some = np.flatnonzero(mine); some = some[::max(1, len(some) // 12)]; x0, y0, x1, y1 = *box[some][:, :2].min(0), *box[some][:, 2:].max(0)
            ground = np.median(self.grey[y0:y1, x0:x1]) * (1 if light else -1); full = np.median([self.strong(i) for i in some]) - ground
            rows.append((mine, size, head, foot, at - wide / 2, at + wide / 2, wide, tall, np.median(foot[mine]), np.percentile(head[mine], 10), lambda i, ground=ground, full=full: self.strong(i) - ground >= .6 * full, side, (dx, dy)))
        return on, rows, stray

    def strong(self, i): box, ink = self.shapes[:2]; x0, y0, x1, y1 = box[i]; part = self.grey[y0:y1, x0:x1]; return float(part.max()) if ink[i] else -float(part.min())

    def cut(self, lines):
        """_cut(), worked out once for the same lines"""
        key = tuple(lines)
        if key not in self.known: self.known[key] = self._cut(lines)
        return self.known[key]

    def _cut(self, lines):
        """([(line, the row it stands in, up or down)], [(row, up or down)]). First the lines beside which the print of their row goes on, read by no other line: "107" of
        "Berth 107", "8 euros" of "118 euros"; or under which more separate letters stand than were read, for the box of a line reaches a little further than its letters;
        or whose end runs through a letter. Lines that lie over each other do not vouch for each other. Then print that stands alone in the row of a line, like a short
        number in a table: as strong, as high and on the same foot. One square shape is a bullet, a box to tick or a symbol."""
        import numpy as np
        if not lines or not len(self.shapes[0]): return [], []
        box, ink = self.shapes[:2]; h, w = self.shape; on, rows, stray = self.seen(lines); out, alone = [], np.zeros(len(box), bool); groups, points = [], self.points
        def row(k, side, size): b = box[k][:, [1, 0, 3, 2]] if side else box[k]; return *b[:, :2].min(0), *b[:, 2:].max(0), float(size), len(k)
        for r in rows:
            if r is None: continue
            mine, size, head, foot, near, far, wide, tall, base, cap, strong, side, _ = r; high = tall / (base - cap); here = stray & ~alone & (ink == ink[mine][0]) & (abs(foot - base) <= .1 * (base - cap) + 1)
            here &= (abs(high - .72) < .08) | (abs(high - 1) < .12) | (abs(high - 1.39) < .12); k = [i for i in np.flatnonzero(here) if strong(i)]; k.sort(key=lambda i: near[i]); group = []
            for i in k + [None]:
                if group and (i is None or near[i] - max(far[g] for g in group) > 1.3 * size + 1):
                    boxes = all(wide[g] >= .85 * tall[g] for g in group) and (len(group) == 1 or np.ptp(points[group]) <= .07 * points[group].mean())   # empty boxes of a form are all alike
                    if not boxes: groups.append((row(group, side, size), side)); alone[group] = True
                    group = []
                if i is not None: group.append(i)
        loose = (stray & ~alone).sum()
        if loose > 200 + .25 * on.any(0).sum(): groups = [g for g in groups if g[0][5] > 1]   # so many loose shapes are grain, dirt or a drawing, and so may be a single one in the row
        speckled = loose > 50 + .25 * on.any(0).sum()   # paper with grain or dirt: a speck or two beside a line say nothing there
        for k, l in enumerate(lines):
            if rows[k] is None or not any(map(str.isalnum, l[0])): continue   # a dot among blocks is no word
            mine, size, head, foot, near, far, wide, tall, base, cap, strong, side, (dx, dy) = rows[k]; others = [j for j, o in enumerate(lines) if j != k and not _meet(o, l)]; top, low = head[mine].min(), foot[mine].max(); more = []
            free = (tall >= .5 * size) & (tall <= 1.9 * size) & ~on[k] & (ink == ink[mine][0]) & ~on[others].any(0) & (near < far[mine].max() + 12 * size) & (far > near[mine].min() - 12 * size)
            free &= np.minimum(foot, low) - np.maximum(head, top) >= .6 * np.minimum(tall, low - top)   # letters like p reach below the row
            level = np.minimum.reduce([abs(foot - base), *(abs(head - v) for v in (np.median(head[mine]), cap, base - .72 * (base - cap)))])   # on the foot of the line, or as high as a tall or a small letter
            free &= level <= .15 * size + 1; free[free] = [strong(i) for i in np.flatnonzero(free)]
            for start_, end_ in ((near, far), (-far, -near)):
                end = end_[mine].max(); first = None; found, chars = [], 0
                for i in sorted(np.flatnonzero(free & (end_ > end)), key=lambda i: start_[i]):
                    gap = start_[i] - end
                    if gap > 1.3 * size + 1: break
                    if first is None: first = gap
                    chars += gap >= 0 or not found; found.append(i); end = max(end, end_[i])
                if found and (chars > 3 if speckled else chars > 1 or first < .4 * size or wide[found[0]] < .85 * tall[found[0]]): more += found
            order = np.argsort(near[mine]); letters = 1 + int((near[mine][order][1:] >= np.maximum.accumulate(far[mine][order])[:-1]).sum()); read = sum(2 if c in _TWO else 1 for c in l[0] if not c.isspace())
            middle = (l[1] + l[3] / 2) * w * dy - (1 - l[2] - l[4] / 2) * h * dx; half = self.half(l); torn = max(far[mine].max() - middle, middle - near[mine].min()) - half > .15 * size + 1 + .02 * half
            k = np.r_[np.flatnonzero(mine), np.array(more, int)]
            if len(k) > 2 and (wide[k] >= .85 * tall[k]).all() and np.ptp(points[k]) <= .07 * points[k].mean(): continue   # a row of boxes read as letters
            if more or torn or not _signs(l) and letters > 1.04 * read: out.append((l, row(k, side, size), side))
        return out, groups

    def rows(self, lines=()):
        """The rows of print that are on none of the lines, for print that runs across and for print that runs up or down."""
        import numpy as np
        found = ([], [])
        for light, (box, n) in enumerate(self.letters):
            if lines and len(box):
                x, y = (box[:, 0] + box[:, 2]) / 2, (box[:, 1] + box[:, 3]) / 2; order = np.argsort(y); x, y = x[order], y[order]; free = np.ones(len(y), bool)
                for l in lines:
                    a, b = np.searchsorted(y, ((1 - l[2] - l[4]) * self.shape[0] - 3, (1 - l[2]) * self.shape[0] + 3)); free[a:b] &= ~self.over(l, x[a:b], y[a:b])
                box, n = box[order[free]], n[order[free]]
            found[0].extend(_rows(self.grey, box, n, light)); found[1].extend(_rows(self.grey.T, box[:, [1, 0, 3, 2]], n, light))
        return found

    def left(self, lines, all_=None):
        """(rows of print that are on none of the lines, whether they run up or down). all_: every line of the page, which tells how it lies."""
        found = self.rows(lines); lines = all_ or lines
        if self.every is None: self.every = self.rows()
        flat, tall = [sum(r[5] for r in rows) for rows in self.every]; side = bool(_lie(lines)[0]) if len(lines) > 2 else tall > flat
        if (flat if side else tall) > 3 * (tall if side else flat) + 20: side = not side   # the picture says clearly that it lies the other way
        return found[side], side

    def fields(self, rows, side, many):
        """Regions around these rows, for Vision: rows of one column that follow each other, at most so many together. A row is taken as long as it is in the picture:
        a region that ends within it makes "Berth 10" of "Berth 107"."""
        groups, whole = [], []; every = self.every[side] if self.every else []
        for r in rows:
            same = [q for q in every if min(q[3], r[3]) - max(q[1], r[1]) > .6 * min(q[3] - q[1], r[3] - r[1]) and min(q[2], r[2]) > max(q[0], r[0])] + [r]
            r = (min(q[0] for q in same), min(q[1] for q in same), max(q[2] for q in same), max(q[3] for q in same), r[4], r[5])
            if r not in whole: whole.append(r)
        rows = whole
        for r in sorted(rows, key=lambda r: r[1]):
            for g in groups:
                e = g[-1]
                if len(g) < many and 0 <= r[1] - e[1] < 6 * r[4] and min(r[2], e[2]) - max(r[0], e[0]) > .3 * min(r[2] - r[0], e[2] - e[0]): g.append(r); break
            else: groups.append([r])
        for g in groups:
            m = max(r[4] for r in g); x0, y0, x1, y1 = min(r[0] for r in g) - 1.5 * m, min(r[1] for r in g) - .5 * m, max(r[2] for r in g) + 1.5 * m, max(r[3] for r in g) + .5 * m
            if side: x0, y0, x1, y1 = y0, x0, y1, x1
            h, w = self.shape; x0, y0, x1, y1 = max(0, x0 / w), max(0, y0 / h), min(1, x1 / w), min(1, y1 / h); yield x0, 1 - y1, x1 - x0, y1 - y0


def _on(l, x, y): return l[1] - .001 <= x <= l[1] + l[3] + .001 and l[2] - .001 <= y <= l[2] + l[4] + .001


def _meet(a, b):
    """Whether two lines stand on the same print. Their middles need not: a column taken for one line is narrower than its cells."""
    return all(min(a[i] + a[i + 2], b[i] + b[i + 2]) - max(a[i], b[i]) > .3 * min(a[i + 2], b[i + 2]) for i in (1, 2))


def _whole_in(l, r):
    """Not cut by an edge of the region, unless that is the edge of the page."""
    return not (r[0] > 0 and l[1] < r[0] + .001 or r[1] > 0 and l[2] < r[1] + .0005 or r[0] + r[2] < .9999 and l[1] + l[3] > r[0] + r[2] - .001 or r[1] + r[3] < .9999 and l[2] + l[4] > r[1] + r[3] - .0005)


def _placed(lines, new, side, back):
    """The added lines at their places in the order of the page: after the line above in the same column, or before the one below; a new column before the columns after it."""
    along, across = (2, 1) if side else (1, 2); sign = -1 if back else 1; on = 1 if side != back else -1   # from the head of the page to its foot, and along a line
    first, last = lambda l: l[along], lambda l: l[along] + l[along + 2]; down = lambda l: sign * (l[across] + l[across + 2] / 2); lines = list(lines)
    for l in sorted(new, key=down):
        same = [(down(o), k) for k, o in enumerate(lines) if min(last(o), last(l)) - max(first(o), first(l)) > .3 * min(o[along + 2], l[along + 2])]
        above, below = [s for s in same if s[0] <= down(l)], [s for s in same if s[0] > down(l)]
        after = [k for k, o in enumerate(lines) if (first(o) >= last(l) if on > 0 else last(o) <= first(l))]
        lines.insert(max(above)[1] + 1 if above else min(below)[1] if below else min(after) if after else len(lines), l)
    return _columns(lines, side)


_TWO = '"“”„«»ыЫ'     # characters of two parts that stand beside each other
def _signs(l): return any('\u3040' <= c <= '\u9fff' or '\uac00' <= c <= '\ud7af' for c in l[0])   # Chinese, Japanese, Korean: a character has several parts


def _against(lines, page):
    """The lines that stand on their head beside those of the page: short cells are read so at times, "rope 106" as "901 adol"."""
    if len(page) < 3: return []
    dx, dy = _middle([l[5][0] for l in page]), _middle([l[5][1] for l in page]); return [l for l in lines if l[5][0] * dx + l[5][1] * dy < -.7 * ((l[5][0] ** 2 + l[5][1] ** 2) * (dx * dx + dy * dy)) ** .5]


def _doubt(rows, lines):
    """Whether these rows are probably text. A photo has a few chance rows of four or five spots; so a short row counts beside others or among print of its size."""
    like = _middle([r[4] for r in rows]) if rows else 0
    return any(r[5] > 6 for r in rows) or sum(like / 1.5 < r[4] < like * 1.5 for r in rows) > 2 or bool(rows) and sum(l[6] >= SURE for l in lines) > 2


def _again(handler, p, lines, began, wait):
    """(the lines with what was found at places with print but no line, whether such places are left)"""
    import time
    grey = _grey(p)
    if grey is None: return lines, False
    page = _Page(grey); until = time.monotonic() + min(wait, WAIT[1], max(WAIT[0], 2 * (time.monotonic() - began))); rows, side = page.left(lines)
    if not lines and wait > 0 and any(len(box) > 3 for box, _ in page.letters):   # nothing read, but shapes like letters: Vision is asked once more from the start, for it has happened without a reason
        handler = _handler(p); lines = [] if max(_size(p)) >= LARGE else _whole(handler, True) or _whole(handler, False)   # a large page is asked in fields, below
    odd, less = page.judged(lines); lines = [l for l in lines if l not in odd]; turned = _against(lines, lines); cut = page.cut(lines)[0]; fewer = less; less = less + turned + [c[0] for c in cut]
    weak = lambda l: l[6] < SURE or l in less   # read again, and replaced by a sure and full reading
    def places():
        rows, side = page.left([l for l in lines if not weak(l)], lines); more = [r for l, r, s in cut if s == side and l in lines] + [r for r, s in page.cut(lines)[1] if s == side]; return rows + [r for r in more if not any(_inside(r, q) for q in rows)], side
    rows, side = places(); stubs = []
    for turn, many in enumerate(AGAIN):
        new = []
        for r in list(page.fields(rows, side, many))[:FIELDS]:
            if time.monotonic() > until: break
            got = [l for q in _ask(handler, [r]) for l in _lines(q, r)]; got = [l for l in got if l[6] >= SURE and _whole_in(l, r)]; short = [c[0] for c in page.cut(got)[0]]
            stubs += [l for l in got if l in short]; got = [l for l in got if l not in page.judged(got)[1] + _against(got, lines) + short]
            firm = [o for o in lines + new if not weak(o)]; got = [l for l in got if not any(_meet(o, l) for o in firm)]
            for o in [o for o in lines if weak(o)]:
                mine = [l for l in got if _meet(o, l)]
                if sum(len(l[0]) for l in mine) >= (len(o[0]) + 1 if o in fewer else len(o[0]) if o in less and o not in turned else .7 * len(o[0])): lines.remove(o)
                else: got = [l for l in got if l not in mine]
            new += got
        if new: lines = _placed(lines, new, *_lie(lines + new)); rows, side = places()
        if not rows or turn and not new or time.monotonic() > until: break   # the first division may be the unlucky one, so a second one is always tried
    for l in stubs:   # a part of a line is better than nothing, but only where nothing else stands, and it is said
        if not any(_meet(o, l) for o in lines): lines = _placed(lines, [l], *_lie(lines + [l]))
    cut, alone = page.cut(lines); rows, side = page.left([l for l in lines if l[6] >= (POOR if _signs(l) else SURE) and l not in less], lines)   # what was read poorly stays in the text, and it is said
    return lines, _doubt(rows, lines) or bool(odd and rows) or bool(alone) or any(c[0][6] >= SURE for c in cut)


def _inside(r, q): return q[0] - 3 <= r[0] and q[1] - 3 <= r[1] and r[2] <= q[2] + 3 and r[3] <= q[3] + 3


def _handler(p):
    new, none = V.VNImageRequestHandler.alloc(), F.NSDictionary.dictionary()
    return new.initWithData_options_(p, none) if isinstance(p, bytes) else new.initWithURL_options_(F.NSURL.fileURLWithPath_(str(p.absolute())), none)


def _apart(p, wait):
    """The same reading by a new process, or None. macOS gives a new process its reading model when it goes on refusing an old one."""
    import json, pathlib, subprocess
    page = p if isinstance(p, bytes) else None   # through a pipe, see _source
    try: text, missing = json.loads(subprocess.run([sys.executable, '-I', str(pathlib.Path(__file__).absolute()), '-' if page else str(p.absolute()), str(wait)], input=page, capture_output=True, timeout=90).stdout)
    except (OSError, ValueError, TypeError, subprocess.SubprocessError): return None
    return str(text), missing


def reading(p, wait=WAIT[1], apart=True):
    """(the text, whether parts with probable text could not be read). Whoever uses the text says so to the reader and to the model.
    NOW in place of True: macOS refused to read, so nothing is known about the text that is missing, and it can be tried again later.
    wait: seconds for looking again, for a caller with many pages. apart: whether a new process may be asked when macOS refuses this one."""
    import time
    began = time.monotonic(); handler = _handler(p); faults.clear(); given_up.clear(); refused.clear()
    closed = apart and shut[0] is not None and began - shut[0] < SHUT
    patience[0] = 0 if closed or lame[0] and apart else min(sum(PAUSES[:HERE] if apart else PAUSES), max(1, wait))
    lines = _read(handler, p, True)
    if not _sure(lines) or not lines and max(_size(p)) >= LARGE:
        plain = _read(handler, p, False)
        if _weight(plain) > _weight(lines): lines = plain
    try: lines, missing = _again(handler, p, lines, began, wait)
    except Exception: missing = True   # not known, so it is said; what Vision read is kept
    text = '\n'.join(l[0] for l in lines)
    if apart and not refused: shut[0], lame[0] = None, False
    if refused and apart and not closed:
        other = _apart(p, wait); lame[0] = bool(other) and other[1] != NOW; shut[0] = None if lame[0] else time.monotonic()
        if other and (lame[0] or len(other[0]) > len(text)): return other
    return text, NOW if refused else missing or bool(given_up)


def read(p): return reading(p)[0]


if __name__ == '__main__':   # _apart
    import json, pathlib
    print(json.dumps(reading(sys.stdin.buffer.read() if sys.argv[1] == '-' else pathlib.Path(sys.argv[1]), float(sys.argv[2]), apart=False)))

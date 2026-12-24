"""Looking at a video and listening to a recording without losing parts of it silently. Runs no language model.

A video is never "watched". Its whole length is scanned for changes, then still pictures are taken where something changes and, so that
no stretch is left out, also in between. The pictures go to the model as sheets with the time on each one. Speech gets real times.
What does not fit into one look is handed over in parts, and look() always says how much was covered.
"""
import functools, json, os, pathlib, re, shutil, struct, subprocess, time
from concurrent.futures import ThreadPoolExecutor

P = pathlib.Path
FOLDER = P('watching')        # pictures of the video being read; emptied before and after each use
LEVELS = {'Quick': (12, 900), 'Balanced': (36, 3600), 'Thorough': (108, 10800)}   # still pictures, seconds of sound
CELLS = 9                     # pictures on one sheet, three by three
ROOM = 30_000                 # characters of transcript the model gets in one go
PART = 12_000                 # and in one part, when it is read in parts
SMALL = (128, 72)
SAFE = ['-hide_banner', '-loglevel', 'error', '-protocol_whitelist', 'file']


def clock(s):
    s = int(s)
    return '%d:%02d:%02d' % (s // 3600, s // 60 % 60, s % 60) if s >= 3600 else '%d:%02d' % (s // 60, s % 60)


def scan(exe, src, length, limit=240):
    """How much the picture changes over time: (samples per second, [difference to the sample before], seconds scanned)."""
    import numpy as np
    rate = min(4.0, max(.2, 4000 / length))
    # Long videos: only complete pictures (keyframes) are decoded, which is many times faster and still finds every cut encoders mark.
    keys = ['-skip_frame', 'nokey'] if length > 900 else []
    size, out, last, began = SMALL[0] * SMALL[1], [], None, time.monotonic()
    p = subprocess.Popen([exe, *SAFE, *keys, '-i', src, '-an', '-sn', '-vf', 'fps=%.4f,scale=%d:%d,format=gray' % (rate, *SMALL), '-f', 'rawvideo', '-'],
                         stdout=-1, stderr=subprocess.DEVNULL)
    try:
        while len(raw := p.stdout.read(size)) == size and time.monotonic() - began < limit:
            now = np.frombuffer(raw, np.uint8).astype(np.int16)
            # the area that changed most counts, not the average: a new line of text on a slide is a change too
            out.append(float(np.abs(now - last).reshape(9, 8, 8, 16).mean((1, 3)).max()) if last is not None else 0.0)
            last = now
    finally:
        p.kill()
        p.wait()
    return rate, out, min(length, len(out) / rate)


def choose(diffs, rate, length, budget):
    """Moments to look at: the start of every scene if they fit, and the rest spread by time and by how much happens.
    Returns (sorted seconds, scenes found, scenes without a picture)."""
    if not diffs:
        return [length * (k + .5) / budget for k in range(budget)], 0, 0
    level = sorted(diffs)[len(diffs) // 2]
    bar = max(7.0, level * 4)
    cuts = [k for k, d in enumerate(diffs) if d > bar and d == max(diffs[max(0, k - 1):k + 2])]
    starts = [0, *cuts]
    strong = starts if len(starts) <= budget * .85 else sorted([0, *sorted(cuts, key=lambda k: -diffs[k])[:int(budget * .85) - 1]])
    ends = {a: b for a, b in zip(starts, [*starts[1:], len(diffs)])}
    # a little after the cut, so that a fade is over
    picked = {min(a + max(0, min(int(rate), (ends[a] - a) // 4)), len(diffs) - 1) for a in strong}
    total, run, measure = sum(diffs) or 1, 0, []
    for k, d in enumerate(diffs):
        run += d
        measure.append(.6 * (k + 1) / len(diffs) + .4 * run / total)
    if len(starts) < budget:
        picked.add(len(diffs) - 1)
    while len(picked) < min(budget, len(diffs)):   # always the widest stretch without a picture
        marks = sorted({0, len(diffs) - 1} | picked)
        a, b = max(zip(marks, marks[1:]), key=lambda ab: measure[ab[1]] - measure[ab[0]])
        if b - a < 2:
            break
        want = (measure[a] + measure[b]) / 2
        picked.add(min(range(a + 1, b), key=lambda k: abs(measure[k] - want)))
    kept, held = [], None   # leave out a picture if nothing moved since the one before
    for k in sorted(picked):
        if held is None or k == max(picked) or max(diffs[held + 1:k + 1]) > 3 or (k - held) / rate > max(60, length / 8):
            kept.append(k)
            held = k
    covered = sum(any(a <= k < ends[a] for k in kept) for a in starts)
    return [k / rate for k in kept], len(starts), len(starts) - covered


def about(exe, src):
    """What ffmpeg says a file holds."""
    return subprocess.run([exe, '-hide_banner', '-protocol_whitelist', 'file', '-i', src], capture_output=True, timeout=30).stderr.decode('utf-8', 'replace')


def mixed(exe, src):
    """The arguments that put all sound tracks of a file into one: a call recorded with each side on a track of its own is heard whole."""
    tracks = len(re.findall(r'(?m)^\s*Stream #\d+:\d+.*?: Audio:', about(exe, src)))
    return ['-filter_complex', 'amix=inputs=%d:duration=longest' % tracks] if tracks > 1 else []


def stills(exe, src, moments, folder):
    """The picture that is on the screen at each moment. A screen recording stores a picture only when something changes, so the
    one on the screen was stored before the moment, maybe long before: the next one stored shows what came later."""
    started = re.search(r'Duration: [^,\n]+, start: (-?\d+(?:\.\d+)?)', about(exe, src))
    start = float(started[1]) if started else 0.0
    small = "scale='min(1280,iw)':-2"

    @functools.cache
    def ended():
        """Where the last picture of the file begins. Its pictures are only counted through, not decoded."""
        said = subprocess.run([exe, '-hide_banner', '-protocol_whitelist', 'file', '-i', src, '-map', '0:v:0', '-c', 'copy', '-f', 'null', '-'], capture_output=True, timeout=60)
        times = re.findall(rb'time=(\d+):(\d+):(\d+(?:\.\d+)?)', said.stderr)
        return int(times[-1][0]) * 3600 + int(times[-1][1]) * 60 + float(times[-1][2]) if times else float('inf')

    def one(item):
        k, at = item
        to = folder / ('still-%03d.png' % k)
        taken = lambda *before, after: subprocess.run([exe, *SAFE, *before, '-i', src, *after, '-y', str(to)], capture_output=True, timeout=60)
        taken('-noaccurate_seek', '-ss', '%.3f' % at, '-copyts', after=['-frames:v', '1', '-vf', 'fps=10,trim=start=%.3f,%s' % (start + at, small)])
        if not (to.is_file() and to.stat().st_size) and at >= (last := ended()):   # after the last picture, for example when the sound goes on: it stays on the screen
            taken('-noaccurate_seek', '-ss', '%.3f' % last, after=['-an', '-vf', small, '-update', '1'])
        return (at, to) if to.is_file() and to.stat().st_size else None
    with ThreadPoolExecutor(4) as pool:
        return [x for x in pool.map(one, enumerate(moments)) if x]


def sheets(pictures, folder):
    """[(path, [seconds])]: few pictures stay as they are, many go together on sheets with the time under each."""
    from PIL import Image, ImageDraw, ImageFont
    if len(pictures) <= 4:
        return [(str(p), [at]) for at, p in pictures]
    out = []
    for n in range(0, len(pictures), CELLS):
        group = pictures[n:n + CELLS]
        with Image.open(group[0][1]) as im:
            w, h = im.size
        cell = (500, max(120, min(880, 500 * h // w)))
        cols = 3
        sheet = Image.new('RGB', (cols * cell[0], -(-len(group) // cols) * (cell[1] + 30)), 'white')
        draw, font = ImageDraw.Draw(sheet), ImageFont.load_default(22)
        for k, (at, p) in enumerate(group):
            x, y = k % cols * cell[0], k // cols * (cell[1] + 30)
            with Image.open(p) as im:
                im = im.convert('RGB')
                im.thumbnail((cell[0] - 6, cell[1]))
                sheet.paste(im, (x + (cell[0] - im.width) // 2, y))
            draw.text((x + 8, y + cell[1] + 2), clock(at), fill='black', font=font)
        to = folder / ('sheet-%02d.png' % (n // CELLS))
        sheet.save(to)
        out.append((str(to), [at for at, _ in group]))
    return out


def pictures(exe, src, length, level):
    """The sheets of one video and what they cover."""
    count = LEVELS[level][0]
    folder = FOLDER / ('v%d' % len(list(FOLDER.iterdir())) if FOLDER.is_dir() else 'v0')
    folder.mkdir(mode=0o700, parents=True)
    rate, diffs, scanned = scan(exe, src, length)
    seconds, scenes, missed = choose(diffs, rate, scanned or length, max(3, min(count, int(length) + 1)))
    # The scan of a long video ends at its last complete picture, and it can run out of time. What comes after is looked at evenly, up
    # to the very end, so that the end of a video is never left out unnoticed.
    end, tail = length - min(.5, length / 20), length - (scanned or length)
    more = 1 if tail < 5 else min(6, 2 + int(tail // 60))
    seconds = sorted({*seconds, *(end - max(0, end - scanned) * k / more for k in range(more))})
    got = stills(exe, src, seconds, folder)
    marks = [0, *(at for at, _ in got), length]
    return sheets(got, folder), dict(length=length, count=len(got), scenes=scenes, unscanned=tail if tail > max(60, length * .03) else 0, missed=missed, scanned=scanned, gap=max(b - a for a, b in zip(marks, marks[1:])))


def listen(exe, src, length, level, tell=lambda s: None):
    """Speech with times, from Whisper on this Mac: ([(from, to, text)], seconds listened to, [stretches that could not be understood])."""
    most = min(length or LEVELS[level][1], LEVELS[level][1])
    sound = subprocess.Popen([exe, *SAFE, '-t', '%d' % (most + 1), '-i', src, *mixed(exe, src), '-vn', '-ar', '16000', '-ac', '1', '-f', 's16le', '-'], stdout=-1, stderr=subprocess.DEVNULL)
    ear = subprocess.Popen(['speech/bin/python', '-I', 'listen.py'], stdin=sound.stdout, stdout=-1, stderr=subprocess.DEVNULL, text=True, env={**os.environ, 'HF_HUB_OFFLINE': '1'})
    sound.stdout.close()
    said, upto, ended, lost = [], 0, False, []
    try:
        for line in ear.stdout:
            try:
                v = json.loads(line)
            except ValueError:
                continue
            said += [tuple(x) for x in v.get('said', [])]
            lost += [tuple(x) for x in v.get('lost', [])]
            upto, ended = v.get('at', upto), v.get('end', ended)
            tell('Listening · %s of %s' % (clock(upto), clock(most)) if length else 'Listening · ' + clock(upto))
        if ear.wait(timeout=20) or not ended:
            raise ValueError('the speech engine stopped at %s' % clock(upto))
    finally:
        for p in (ear, sound):
            p.kill()
            p.wait()
    return said, min(upto, length) if length else upto, lost


def lines(said):
    """Transcript with a time at the start of each line; short pieces are joined."""
    out = []
    for a, b, text in said:
        if out and a - out[-1][1] < 2 and len(out[-1][2]) < 160:
            out[-1] = (out[-1][0], b, out[-1][2] + ' ' + text)
        else:
            out.append((a, b, text))
    return ['[%s] %s' % (clock(a), text) for a, b, text in out], [a for a, _, _ in out]


def parts(name, views, said, length):
    """The whole video in stretches, each with its sheet and what is said meanwhile, short enough for one reading."""
    text, at = lines(said)
    edges = [0.0, *(v[1][0] for v in views[1:]), max(length, (at or [0])[-1]) + 1] if views else [0.0, max(length, (at or [0])[-1]) + 1]
    out = []
    for k, (a, b) in enumerate(zip(edges, edges[1:])):
        here = [(t, l) for t, l in zip(at, text) if a <= t < b]
        picture, block, start = views[k] if views else None, [], a
        for t, l in here:
            if sum(map(len, block)) + len(l) > PART:
                out.append(dict(name=name, start=start, end=t, sheet=picture and picture[0], times=picture[1] if picture else [], text='\n'.join(block)))
                picture, block, start = None, [], t
            block.append(l)
        out.append(dict(name=name, start=start, end=min(b, length or b), sheet=picture and picture[0], times=picture[1] if picture else [], text='\n'.join(block)))
    return out


def clear():
    shutil.rmtree(FOLDER, ignore_errors=True)

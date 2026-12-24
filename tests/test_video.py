"""Choosing moments, times of speech, reading in parts, and what is said about coverage. Made-up video and sound; no model."""
import json, os, pathlib, runpy, subprocess, sys, tempfile
import numpy as np
P = pathlib.Path; here = P.cwd(); V, L, A = (runpy.run_path(str(here / f)) for f in ('video.py', 'listen.py', 'attachments.py')); choose, clock = V['choose'], V['clock']
assert [clock(s) for s in (0, 61.9, 3599, 3600, 7325)] == ['0:00', '1:01', '59:59', '1:00:00', '2:02:05']
# every scene gets a picture if they fit; a still video needs few; the widest stretch stays bounded
d = [0.3] * 1200
for k in (100, 103, 640, 1100): d[k] = 60
at, scenes, missed = choose(d, 1.0, 1200, 36); assert scenes == 5 and missed == 0 and any(103 <= a < 110 for a in at) and max(b - a for a, b in zip([0, *at], [*at, 1200])) < 200, at
at, scenes, missed = choose([0.0] * 1200, 1.0, 1200, 36); assert scenes == 1 and 4 <= len(at) <= 12, at
many = [0.3] * 1200
for k in range(10, 1200, 10): many[k] = 60
at, scenes, missed = choose(many, 1.0, 1200, 12); assert len(at) <= 12 and scenes == 120 and missed >= 100, (len(at), scenes, missed)   # what is missed is counted
assert choose([], 1, 90, 3)[0] == [15, 45, 75]
# times of speech survive the removal of silence, over several stretches, and no word is cut at the end of a stretch
rate = 16000; x = np.zeros(rate * 700, np.int16); beeps = [(5, 7), (200, 201), (298, 304), (650, 652)]; tone = (9000 * np.sin(np.arange(rate * 10) / 8)).astype(np.int16)
for a, b in beeps: x[a * rate:b * rate] = tone[:(b - a) * rate]
raw, got, calls = x.tobytes(), [], []; place = [0]
def read(n): place[0] += n; return raw[place[0] - n:place[0]]
def hear(s):
    calls.append(len(s) / rate); on = np.flatnonzero(np.abs(s) > .01); cuts = np.flatnonzero(np.diff(on) > 1600 * 2); a = [on[0], *on[cuts + 1]]; b = [*on[cuts], on[-1]]
    return [dict(start=p / rate, end=q / rate, text='word', no_speech_prob=0, avg_logprob=-.1, compression_ratio=1) for p, q in zip(a, b)]
L['run'](read, hear, got.append); said = [s for v in got for s in v['said']]
assert len(said) == 4 and all(abs(s[0] - a) < .3 and abs(s[1] - b) < .3 for s, (a, b) in zip(said, beeps)), said
assert sum(calls) < 20 and got[-1]['end'] and abs(got[-1]['at'] - 700) < .2 and [v['end'] for v in got[:-1]] == [False] * (len(got) - 1), (calls, got)
quiet = []; L['run'](lambda n: b'', lambda s: 1 / 0, quiet.append); assert quiet == [dict(said=[], at=0, end=True)]
# a stretch on which Whisper never ends: tried again in short pieces without chance; what still hangs is named, with the right times
import time, signal
def sticky(s, temperature=None):
    if temperature is None or len(tries) == 2: tries.append('hang'); time.sleep(30)
    tries.append(temperature); return [dict(start=1.0, end=2.0, text='piece', no_speech_prob=0, avg_logprob=-.1, compression_ratio=1)]
small = L['within']; G = L['patient'].__globals__; tries = []; began = time.time()
G['within'] = lambda seconds, f, *a, **k: small(.3, f, *a, **k)
try: out, lost = L['patient'](sticky, np.zeros(rate * 70, np.float32))
finally: G['within'] = small
assert time.time() - began < 5, 'the time limit did not hold'
assert [s['start'] for s in out] == [1.0, 57.0] and lost == [(28.0, 56.0)], (tries, out, lost)
G = A['read_all'].__globals__; keep = {k: G[k] for k in ('duration', 'viewer', 'ffmpeg')}; V2 = dict(V); long_ = [(float(k * 10), k * 10 + 9.0, 'word ' * 25) for k in range(170)]; V2['listen'] = lambda *a: (long_, 1700.0, [])
import os as os_, tempfile as tf
with tf.TemporaryDirectory() as box:
    was = os_.getcwd(); os_.chdir(box); P('speech/bin').mkdir(parents=True); P('speech/bin/python').touch(); P('whisper').mkdir(); P('a.txt').write_text('late words ' * 4000)
    G.update(duration=lambda p: (1700.0, 'Stream #0:0 Audio:'), viewer=lambda: V2, ffmpeg=lambda: 'x')
    try:
        more = {}; block, _, notes = A['read_all']([dict(name='one.m4a', path='one.m4a', kind='sound'), dict(name='two.m4a', path='two.m4a', kind='sound')], more=more); given = block + ''.join(p['text'] for p in more.get('parts', [])); assert given.count('word ' * 24) == 340 and len(block) <= 40_000 and {p['name'] for p in more['parts']} == {'two.m4a'}, (len(block), more.get('cover'))
        more = {}; block, _, notes = A['read_all']([dict(name='one.m4a', path='one.m4a', kind='sound'), dict(name='a.txt', path='a.txt', kind='text')], more=more); assert len(block) <= 40_000 and any(c.startswith('a.txt: the end of its text was left out') for c in more['cover']), more
    finally: G.update(keep); os_.chdir(was)
limit, note = A['heard']([1], 0, 3600, (), 3600); assert 'Only the first 1:00:00' in limit and 'does not say how long' in note and 'all of' not in note; assert A['heard']([1], 0, 900, (), 3600)[1] == 'all of the sound transcribed'
assert A['heard']([1], 100, 100, [(28, 56)]) == ('The sound from 0:28 to 0:56 could not be transcribed. Say so when it matters.', 'all of the sound transcribed (1:40), except 0:28 to 0:56, which could not be transcribed')
# parts: nothing said is lost or doubled, whatever the length
talk = [(i * 4.0, i * 4 + 3.0, 'Sentence number %d is here to fill the room. ' % i * 3) for i in range(900)]; views = [('sheet-%02d.png' % i, [i * 900.0, i * 900 + 800]) for i in range(4)]
ps = V['parts']('a.mp4', views, talk, 3600); joined = '\n'.join(p['text'] for p in ps)
assert all(joined.count('number %d is' % i) == 3 for i in range(900)) and max(len(p['text']) for p in ps) <= V['PART'] + 200 and [p['sheet'] for p in ps if p['sheet']] == [v[0] for v in views] and ps[0]['start'] == 0 and ps[-1]['end'] == 3600
assert all(a['end'] <= b['start'] + .01 for a, b in zip(ps, ps[1:])) and len(V['parts']('b.m4a', [], talk, 3600)) > 2 and len(V['parts']('c.mp4', [], [], 50)) == 1
# the worker's walk through the parts, with a stand-in for the model
watch = {}; src = P('worker4.py').read_text(); exec('import json,signal\n' + src[src.index('def clock('):src.index('def main():')], watch); seen = []; R = type('R', (), {})
def run(system, text, pics): seen.append((text, pics)); r = R(); r.text = ('RELEVANT' if 'Sentence number 300' in text else 'NOT RELEVANT') + '\n0:01 note %d' % len(seen); return [r]
text, pics = watch['watch'](ps, 'What is number 300?', [], lambda **k: None, run); __import__('signal').alarm(0)
assert len(seen) == len(ps) and all('note %d' % (i + 1) in text for i in range(len(ps))) and len(pics) <= 1 and text.count('matters for the question') == 1 and 'What is number 300?' in seen[0][0]
with tempfile.TemporaryDirectory() as t:
    tools = [f for root in (P('.'), P.home() / 'Library/Application Support/HarborLocal') for f in root.glob('.venv/lib/python*/site-packages/imageio_ffmpeg/binaries/ffmpeg-*')]
    if not tools: print('SKIPPED the part with a real file: no decoder on this Mac'); sys.exit(print('PASS video and recordings, without a real file'))
    exe = str(tools[0].absolute()); A['read_all'].__globals__['ffmpeg'] = lambda: exe; os.chdir(t)
    def make(name, *a): subprocess.run([exe, '-loglevel', 'error', *a, '-y', name], check=True)
    # a real file: 16 minutes of one colour with a red stretch of 4 seconds, which evenly spread pictures would miss
    make('long.mp4', '-f', 'lavfi', '-i', 'color=c=gray:s=320x180:r=10:d=960', '-vf', "drawbox=c=red:t=fill:enable='between(t,611,615)'", '-g', '50', '-pix_fmt', 'yuv420p')
    sheets, got = V['pictures'](exe, 'long.mp4', 960.0, 'Balanced'); times = [x for _, s in sheets for x in s]
    assert any(611 <= x <= 615.5 for x in times) and got['scenes'] == 3 and not got['missed'], (times, got)
    from PIL import Image
    assert all(Image.open(p).size[0] <= 1500 for p, _ in sheets) and oct(P('watching').stat().st_mode)[-3:] in ('755', '700')
    # slides that differ only in a line of text are different scenes
    from PIL import ImageDraw, ImageFont
    for k in range(12): im = Image.new('RGB', (960, 540), '#f4f1ea'); ImageDraw.Draw(im).text((60, 200), 'Chapter %d is about %s' % (k, 'abcdefghijkl'[k] * 9), fill='black', font=ImageFont.load_default(36)); im.save('s%02d.png' % k)
    P('l.txt').write_text(''.join("file 's%02d.png'\nduration 20\n" % k for k in range(12))); make('slides.mp4', '-f', 'concat', '-i', 'l.txt', '-r', '10', '-t', '240', '-pix_fmt', 'yuv420p')
    sheets, got = V['pictures'](exe, 'slides.mp4', 240.0, 'Balanced'); times = [x for _, s in sheets for x in s]; assert got['scenes'] >= 11 and all(   # the last count may miss one faint change; what matters is that every slide is seen
        any(k * 20 <= x < k * 20 + 20 for x in times) for k in range(12)), (got, times)
    # the end of a long video: only complete pictures are scanned, and the last one can lie well before the end
    make('end.mp4', '-f', 'lavfi', '-i', 'color=c=gray:s=320x180:r=5:d=1200', '-vf', "drawbox=c=red:t=fill:enable='gte(t,1150)'", '-g', '5000', '-sc_threshold', '0', '-pix_fmt', 'yuv420p')
    sheets, got = V['pictures'](exe, 'end.mp4', 1200.0, 'Balanced'); times = [x for _, s in sheets for x in s]; assert any(x > 1150 for x in times) and times[-1] > 1198 and 1200 - got['length'] == 0 and got['unscanned'] > 0, (got, times)
    # through the reader, as the app calls it: coverage is always stated; nothing is claimed about sound that is not there
    more = {}; block, images, notes = A['read_all']([dict(path='long.mp4', name='long.mp4', kind='sound')], more=more)
    assert images and len(images) <= 4 and 'no sound track' in more['cover'][0] and '3 scenes' in more['cover'][0] and '16:00' in more['cover'][0] and 'not seen anything between' in block and not more.get('parts'), (block, more)
    more = {}; block, images, notes = A['read_all']([dict(path='long.mp4', name='long.mp4', kind='sound')], vision=False, more=more); assert not images and 'not seen its pictures' in block and 'pictures were not seen' in more['cover'][0]
    P('bad.mp4').write_bytes(b'\0\0\0\x18ftypmp42' + b'x' * 5000); more = {}; block, images, notes = A['read_all']([dict(path='bad.mp4', name='bad.mp4', kind='sound')], more=more); assert not images and ('not' in block), block
    # a screen recording stores a picture only when the screen changes: each still shows what was on the screen at its time, not what came next
    colours = dict(A=(200, 0, 0), B=(0, 200, 0), C=(0, 0, 200), D=(200, 200, 0), E=(0, 0, 0))
    for n, c in colours.items(): Image.new('RGB', (320, 180), c).save('%s.png' % n)
    P('v.txt').write_text(''.join("file '%s.png'\nduration %d\n" % x for x in zip('ABCDE', (3, 30, 3, 24, 1))) + "file 'E.png'\n")
    make('screen.mov', '-f', 'concat', '-i', 'v.txt', '-fps_mode', 'vfr', '-pix_fmt', 'yuv420p', '-c:v', 'libx264', '-g', '250', '-sc_threshold', '0')
    shown = lambda path: min(colours, key=lambda n: sum(abs(a - b) for a, b in zip(Image.open(path).convert('RGB').getpixel((100, 90)), colours[n])))
    P('one').mkdir(); times = [.75, 4.0, 25.0, 33.75, 40.0]; got = V['stills'](exe, 'screen.mov', times, P('one'))
    assert [(at, shown(f)) for at, f in got] == list(zip(times, 'ABBCD')), [(at, shown(f)) for at, f in got]
    # when the sound goes on after the picture has ended, the last picture is what stays
    make('tail.mp4', '-f', 'lavfi', '-i', 'color=c=red:s=320x180:r=10:d=4', '-f', 'lavfi', '-i', 'sine=d=12', '-pix_fmt', 'yuv420p'); P('two').mkdir()
    got = V['stills'](exe, 'tail.mp4', [2.0, 9.0], P('two')); assert [(at, shown(f)) for at, f in got] == [(2.0, 'A'), (9.0, 'A')], got
    # a call with each side on a sound track of its own: both are heard
    make('call.mov', '-f', 'lavfi', '-i', 'sine=frequency=300:d=2', '-f', 'lavfi', '-i', 'sine=frequency=2000:d=3', '-map', '0:a', '-map', '1:a', '-c:a', 'aac')
    assert not V['mixed'](exe, 'tail.mp4') and V['mixed'](exe, 'call.mov')
    sound = np.frombuffer(subprocess.run([exe, *V['SAFE'], '-i', 'call.mov', *V['mixed'](exe, 'call.mov'), '-vn', '-ar', '16000', '-ac', '1', '-f', 's16le', '-'], capture_output=True, check=True).stdout, np.int16)
    power = np.abs(np.fft.rfft(sound[:16000].astype(float))); assert len(sound) > 16000 * 2.8 and min(power[300], power[2000]) > 100 * np.median(power), (len(sound), power[300], power[2000])
    V['clear'](); assert not P('watching').exists(); os.chdir(here)
print('PASS video and recordings: scenes, spread, speech times, parts without loss, stated coverage')

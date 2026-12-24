"""Live voice without a microphone or a model: turn detection, session endings, what is read aloud, and noise filtering."""
import json, os, pathlib, queue, runpy, socket, struct, subprocess, sys, tempfile, threading, time, wave
import numpy as np
V, T = runpy.run_path('voice.py'), runpy.run_path('transcribe.py'); Turns = V['Turns']; rng = np.random.default_rng(3); R = 16000
def noise(sec, level): return rng.normal(0, level, int(sec * R))
def heard(sound, step=700):
    t = Turns(); s = np.clip(sound, -32768, 32767).astype(np.int16); return [e for i in range(0, len(s), step) for e in t.feed(s[i:i + step]) if e[0] != 'level']
with tempfile.TemporaryDirectory() as d:
    f = d + '/a.wav'; subprocess.run(['/usr/bin/say', '-o', f, '--data-format=LEI16@16000', 'Please tell me about the red kettle.'], check=True)
    with wave.open(f) as w: spoken = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(float)
for level in (3, 30, 150):  # silent, normal and noisy rooms
    for gain in (1, .25):
        if level == 150 and gain == .25: continue
        s = np.concatenate([noise(2, level), spoken * gain + noise(len(spoken) / R, level)[:len(spoken)], noise(2, level), spoken * gain + noise(len(spoken) / R, level)[:len(spoken)], noise(2, level)])
        e = [x for x in heard(s) if x[0] == 'turn']; assert len(e) == 2 and all(len(spoken) * .7 < len(x[1]) < len(spoken) + 2 * R for x in e), (level, gain, [len(x[1]) / R for x in e], len(spoken) / R)
assert not heard(noise(20, 30)) and not heard(np.zeros(R * 5))
# the owner's first real try: the microphone starts with pure silence, then an ordinary, not very quiet room
def db(v): return 32768 * 10 ** (v / 20)
loud = db(0) * np.sqrt(np.mean((spoken / 32768) ** 2))
for lead in (0, .2, 1):
    for room, voice in ((-70, -50), (-60, -45), (-54, -40), (-50, -38), (-46, -32), (-40, -25)):
        s = np.concatenate([np.zeros(int(lead * R)), noise(1.5, db(room)), spoken * db(voice) / loud + noise(len(spoken) / R + 1, db(room))[:len(spoken)], noise(4, db(room))])
        e = [x for x in heard(s) if x[0] == 'turn']; assert len(e) == 1 and len(e[0][1]) < len(spoken) + 2.5 * R, (lead, room, voice, [len(x[1]) / R for x in e])
rumble = 4000 * np.sin(np.arange(12 * R) * 2 * np.pi * 50 / R) + noise(12, 20); rumble[3 * R:3 * R + len(spoken)] += spoken * .5; assert len([x for x in heard(rumble) if x[0] == 'turn']) == 1
t = Turns(); list(t.feed(sound16 := np.concatenate([noise(1.5, 30), spoken]).clip(-32768, 32767).astype(np.int16)[:int(2.6 * R)])); assert t.speech; t.cut = True; assert [x[0] for x in t.feed(noise(.06, 30).astype(np.int16))][0] == 'turn'  # Done talking
click = noise(3, 20); click[R:R + 600] += 12000; assert not [x for x in heard(click) if x[0] == 'turn']
fan = np.concatenate([noise(3, 20), noise(60, 400)]); assert len([x for x in heard(fan) if x[0] == 'turn']) <= 1  # a fan switching on does not keep it busy
long = spoken.tolist() * 60; assert max(len(x[1]) for x in heard(np.array(long)[:R * 100]) if x[0] == 'turn') <= 61 * R

# the list of voices is read once and kept, so that reading an answer aloud does not wait for it each time
runs, real = [], V['voices'].__globals__['subprocess']
V['voices'].__globals__['subprocess'] = type('Say', (), dict(run=staticmethod(lambda *a, **k: (runs.append(a), type('R', (), dict(stdout='Anna                de_DE    # Hallo\n')))[1])))
try: assert V['voices']() == V['voices']() == [['Anna', 'de_DE']] and len(runs) == 1 and V['voices'](True) and len(runs) == 2, runs
finally: V['voices'].__globals__['subprocess'] = real
studio = (pathlib.Path.cwd() / 'studio.py').read_text(); assert "elif op=='voices':threading.Thread(" in studio and "threading.Thread(target=speech['voices'],daemon=True).start()" in studio, 'the window waits for the list of voices'

say = V['sayable']
assert say('**Hi** there, see [the page](https://x.y/z) or https://a.b.') == 'Hi there, see the page or a link'
out = say('# Title\n\n- one\n- two\n\n```py\nrm -rf /\n```\n\n| a | b |\n|---|---|\n| 1 | 2 |\n\nDone [[rate 900]] `x`.'); assert 'rm' not in out and '|' not in out and '[[' not in out and '#' not in out and 'one' in out and 'Done' in out and 'in the chat' in out, out
assert len(say('Long sentence here. ' * 400)) < 1900 and say('```\ncode') == 'The rest is in the chat.' and say('---') == ''
assert V['plain']('What is seven plus five?') and V['plain']('Write me a short greeting') and not any(map(V['plain'], ('Make a PDF about herons', 'Search the web for herons', 'Calculate 4*5', 'Draw a picture')))
w = runpy.run_path('talkworker.py')['messages'](dict(q='now', past=[['q', 'a', '[]'], ['Read x', 'y' * 20000, '["f"]']], notes=['likes tea'], instructions='Be kind')); assert [m['role'] for m in w] == ['system', 'user', 'assistant', 'user', 'assistant', 'user'] and 'likes tea' in w[0]['content'] and 'Be kind' in w[0]['content'] and len(w[4]['content']) < 12100 and w[-1]['content'] == 'now'
seg = lambda t, n, a, c=1.2: dict(text=t, no_speech_prob=n, avg_logprob=a, compression_ratio=c)
assert T['keep'](dict(segments=[seg(' Hello', .01, -.2), seg(' Thank you.', .9, -.8)])) == 'Hello' and T['keep'](dict(segments=[seg(' ...', .1, -.2)])) == '' and T['keep'](dict(segments=[seg('la la la', .1, -.3, 9)])) == ''

# sessions, with a scripted helper and a scripted Whisper
os.environ['TMPDIR'] = '/tmp'; here = pathlib.Path.cwd()
FAKE = 'import sys,struct,json\nwhile h:=sys.stdin.buffer.read(4):\n n=struct.unpack(">I",h)[0];sys.stdin.buffer.read(n);print(json.dumps(dict(text="heard %d"%(n//32000))),flush=True)'
def session(script, ready=lambda: True, command=(sys.executable, '-I', '-c', FAKE)):
    out = queue.Queue(); folder = []
    def helper(path):
        folder.append(os.path.dirname(path)); assert os.stat(folder[0]).st_mode & 0o77 == 0
        def play():
            s = socket.socket(socket.AF_UNIX); s.connect(path)
            try: script(lambda k, d: s.sendall(k + struct.pack('>I', len(d)) + d), s)
            except OSError: pass
            s.close()
        threading.Thread(target=play, daemon=True).start()
    v = V['Voice'](out.put, ready, helper, command); return v, out, folder
def events(out):
    got = []
    while True:
        e = out.get(timeout=30)
        if 'level' not in e: got.append(e)
        if 'ended' in e: return got
sound = lambda *p: np.concatenate(p).clip(-32768, 32767).astype(np.int16)
def talk(send, s):
    send(b'J', b'{"status":"listening"}')
    for i in range(2):
        a = sound(noise(1, 20), spoken, noise(1.5, 20))
        for j in range(0, len(a), 1600): send(b'A', a[j:j + 1600].tobytes()); time.sleep(.005)
        time.sleep(.5)
v, out, folder = session(talk); e = events(out); assert [x for x in e if 'heard' in x] and e[-1] == dict(ended='lost') and not os.path.exists(folder[0]), e
v, out, _ = session(talk, ready=lambda: False); e = events(out); assert not any('heard' in x or x.get('state') == 'hearing' for x in e), e  # nothing is heard while an answer is prepared or read
def muted(send, s):
    send(b'J', b'{"status":"listening"}')
    for i in range(60): send(b'A', bytes(3200))
v, out, _ = session(muted); e = events(out); assert dict(state='mute') in e, e
v, out, _ = session(lambda send, s: send(b'J', b'{"status":"denied"}')); assert events(out)[-1] == dict(ended='denied')
v, out, folder = session(lambda send, s: (send(b'J', b'{"status":"listening"}'), time.sleep(20))); out.get(timeout=5); t = time.time(); v.stop(); assert events(out)[-1] == dict(ended='ended') and time.time() - t < 2 and not os.path.exists(folder[0])
v, out, _ = session(talk, command=(sys.executable, '-I', '-c', 'pass')); assert events(out)[-1] == dict(ended='broken')
def missing(path): raise OSError
out = queue.Queue(); V['Voice'](out.put, lambda: True, missing); assert events(out)[-1] == dict(ended='nohelper')
# What macOS says about the microphone, asked for by "Check now": the helper is told to look only, and never to listen or to open the question
asked = []
def says(script):
    def helper(path, *more):
        asked.append(more); threading.Thread(target=lambda: (s := socket.socket(socket.AF_UNIX), s.connect(path), script(s), s.close()), daemon=True).start()
    return V['permission'](helper, wait=1)
word = lambda t: lambda s: s.sendall(b'J' + struct.pack('>I', len(t)) + t)
for w in ('allowed', 'denied', 'restricted', 'notasked'): assert says(word(b'{"status":"%s"}' % w.encode())) == w
for odd in (word(b'{"status":"listening"}'), word(b'[]'), word(b'{'), lambda s: None, lambda s: s.sendall(b'J\0\0'), lambda s: s.sendall(b'J\xff\xff\xff\xff'), lambda s: time.sleep(2)): assert says(odd) == ''
assert V['permission'](lambda *a: None, wait=.2) == '' and set(asked) == {('check',)}
def nobody(*a): raise OSError
assert V['permission'](nobody) == ''
swift = (here / 'microphone/main.swift').read_text(); look = swift.index('arguments[2] == "check"'); assert swift.index('requestAccess') > look and 'listen()' not in swift[look:swift.index('} else if', look)]
import plistlib
app = here / 'microphone/DENBOX Microphone.app'; info = plistlib.loads((app / 'Contents/Info.plist').read_bytes()); assert info['NSMicrophoneUsageDescription'] and subprocess.run(['codesign', '--verify', '--strict', app], capture_output=True).returncode == 0
assert (app / 'Contents/Info.plist').read_bytes() == (here / 'microphone/Info.plist').read_bytes()
# a build signed for others (hardened runtime) signs this helper as one that records, else macOS gives it no microphone
assert plistlib.loads((here / 'package/microphone.entitlements').read_bytes()) == {'com.apple.security.device.audio-input': True}
signed = [l for l in (here / 'package/build.command').read_text().splitlines() if 'DENBOX Microphone.app' in l and '--options runtime' in l]; assert signed and '--entitlements package/microphone.entitlements' in signed[0], signed
print('PASS voice turns in quiet and noisy rooms, sessions, endings, spoken text and noise filter')

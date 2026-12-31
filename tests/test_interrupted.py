"""Voice, pictures, sound and video that are interrupted: Stop, another chat, Quit, a microphone that is refused, gone or silent, an engine
that is killed, hangs or is missing. Only stand-ins and made-up sound: no microphone, nothing is recorded, no engine and no model is used."""
import ast, json, os, pathlib, queue, runpy, shutil, signal, socket, struct, subprocess, sys, tempfile, threading, time, types
import numpy as np
sys.dont_write_bytecode = True   # a freshly built runtime has no compiled files yet, and Python would write its own in the middle of a session; the app has them from build.command
here = pathlib.Path.cwd(); os.environ['TMPDIR'] = '/tmp'; tempfile.tempdir = None; bad = []
def check(name, ok, detail=''):
    if not ok: bad.append(name); print('FAIL', name, '|', str(detail)[:300], flush=True)
def until(f, seconds=5):
    end = time.monotonic() + seconds
    while not f() and time.monotonic() < end: time.sleep(.02)
    return bool(f())
def alive(pid):
    try: os.kill(pid, 0)
    except ProcessLookupError: return False
    return subprocess.run(['/bin/ps', '-o', 'stat=', '-p', str(pid)], capture_output=True, text=True).stdout.strip()[:1] not in ('', 'Z')
started = []                                                        # process numbers written down by the stand-ins, so that nothing outlives this test
def pids(f, n=1):
    until(lambda: f.exists() and len(f.read_text().split()) >= n); got = [int(x) for x in f.read_text().split()] if f.exists() else []; started.extend(got); return got
STUBBORN = 'import os,signal,sys,time\nsignal.signal(signal.SIGTERM,signal.SIG_IGN);open(sys.argv[1],"a").write("%d\\n"%os.getpid())\n'

# ---- live voice
V = runpy.run_path('voice.py'); G = V['Voice'].work.__globals__; R = 16000
rng = np.random.default_rng(3); t = np.arange(R) / R
speech = (6000 * np.sin(2 * np.pi * 700 * t) * (1 + np.sin(2 * np.pi * 5 * t)) / 2 + rng.normal(0, 20, R))      # a made-up sound that counts as speech
TURN = np.concatenate([rng.normal(0, 20, R), speech, rng.normal(0, 20, 2 * R)]).clip(-32768, 32767).astype(np.int16).tobytes()
ANSWER = 'import sys,struct,json\nwhile h:=sys.stdin.buffer.read(4):\n sys.stdin.buffer.read(struct.unpack(">I",h)[0]);print(json.dumps(dict(text="made up")),flush=True)'
wrote = []; watching = [False]
def hook(event, a):
    if watching[0] and event == 'open' and isinstance(a[0], (str, bytes)) and (isinstance(a[1], str) and set(a[1]) & set('wax+') or isinstance(a[2], int) and a[2] & (os.O_WRONLY | os.O_RDWR | os.O_CREAT)) and str(a[0]) != os.devnull: wrote.append(a[0])
sys.addaudithook(hook)
class Session:
    """A session with a made-up microphone. script(send, socket) plays its part."""
    def __init__(self, script, command=(sys.executable, '-I', '-c', ANSWER), delay=0, ready=lambda: True):
        self.out, self.folder, self.joined, self.closed = queue.Queue(), [], threading.Event(), threading.Event()
        def helper(path):
            self.folder.append(os.path.dirname(path))
            def play():
                time.sleep(delay); s = socket.socket(socket.AF_UNIX)
                try: s.connect(path)
                except OSError: return
                self.joined.set()
                def ear():                                          # as in main.swift: the end of the connection means stop
                    try:
                        while s.recv(1): pass
                    except OSError: pass
                    self.closed.set()
                threading.Thread(target=ear, daemon=True).start()
                try: script(lambda k, d: s.sendall(k + struct.pack('>I', len(d)) + d), s)
                except OSError: pass
            threading.Thread(target=play, daemon=True).start()
        self.voice = V['Voice'](self.out.put, ready, helper, command)
    def end(self, seconds=8):
        """What it said before it ended, and the reason; None if it did not end in time."""
        got, by = [], time.monotonic() + seconds
        while (left := by - time.monotonic()) > 0:
            try: e = self.out.get(timeout=left)
            except queue.Empty: break
            if 'ended' in e: return got, e['ended']
            if 'level' not in e: got.append(e)
        return got, None
status = lambda s: json.dumps(dict(status=s)).encode()
def speak(send, s):
    send(b'J', status('listening'))
    for k in range(0, len(TURN), 3200): send(b'A', TURN[k:k + 3200])
with tempfile.TemporaryDirectory() as d:
    d = pathlib.Path(d).resolve(); watching[0] = True
    s = Session(speak); until(lambda: s.voice.count['wrote'], 10); proc = s.voice.proc; s.voice.stop(); got, why = s.end()
    check('a turn is written down', dict(heard='made up') in got, got); check('Stop ends the session', why == 'ended', why)
    check('Stop closes the microphone, the engine and the folder', s.closed.wait(2) and until(lambda: proc.poll() is not None) and not os.path.exists(s.folder[0]))
    # Stop while the microphone still starts: it must not be switched on afterwards
    s = Session(speak, delay=1.5); until(lambda: s.folder); a = time.monotonic(); s.voice.stop(); why = s.end(4)[1]
    check('Stop while the microphone starts ends at once', why == 'ended' and time.monotonic() - a < 1, (why, time.monotonic() - a))
    check('a microphone that starts late finds nobody', not s.joined.wait(2.2)); check('its folder is gone', not os.path.exists(s.folder[0]))
    # Quit does not wait for the background thread, so Stop itself has to clear up
    s = Session(lambda send, s: time.sleep(9), delay=9); until(lambda: s.folder); s.voice.stop(); check('Stop itself removes the folder', not os.path.exists(s.folder[0])); s.end(1)
    # Stop in the moment in which the engine is being started
    real = subprocess.Popen; late = []
    def popen(*a, **k): s.voice.stop(); p = real(*a, **k); late.append(p); started.append(p.pid); return p
    G['subprocess'] = types.SimpleNamespace(**{**vars(subprocess), 'Popen': popen}); s = Session(speak, (sys.executable, '-I', '-c', 'import time;time.sleep(30)')); why = s.end()[1]; G['subprocess'] = subprocess
    check('an engine that starts during Stop is ended', why == 'ended' and until(lambda: all(p.poll() is not None for p in late), 2), (why, late))
    # an engine that does not listen to a polite request, and what it started
    f = d / 'pids'; kid = STUBBORN + 'import subprocess\nif len(sys.argv)<3:subprocess.Popen([sys.executable,"-I","-c",%r,sys.argv[1],"kid"])\ntime.sleep(60)' % (STUBBORN + 'time.sleep(60)')
    s = Session(speak, (sys.executable, '-I', '-c', kid, str(f))); two = pids(f, 2); s.voice.stop(); why = s.end(3)[1]
    check('a stuck engine ends with Stop, with what it started', why == 'ended' and len(two) == 2 and until(lambda: not any(map(alive, two)), 2), (why, [alive(x) for x in two]))
    # an engine that never answers, without anybody pressing Stop
    G['ENGINE_LIMIT'] = 1; f = d / 'mute'; s = Session(speak, (sys.executable, '-I', '-c', STUBBORN + 'time.sleep(60)', str(f))); why = s.end(6)[1]; one = pids(f)
    check('an engine that never answers ends the session by itself', why == 'broken' and until(lambda: not any(map(alive, one)), 2), why); s.voice.stop(); G['ENGINE_LIMIT'] = 240
    # the engine is killed while it works
    f = d / 'killed'; s = Session(speak, (sys.executable, '-I', '-c', 'import os,sys,time\nopen(sys.argv[1],"w").write(str(os.getpid()))\ntime.sleep(60)', str(f))); one = pids(f); os.kill(one[0], signal.SIGKILL); why = s.end()[1]
    check('a killed engine ends the session', why == 'broken' and s.closed.wait(2), why)
    s = Session(speak, (str(d / 'nothere'),)); why = s.end()[1]; check('an engine that is gone ends the session', why == 'broken' and s.closed.wait(2), why)
    s = Session(speak, (sys.executable, '-I', '-c', ANSWER.replace('dict(text="made up")', '[]'))); why = s.end()[1]; check('nonsense from the engine is an error, not a normal end', why == 'broken' and until(lambda: s.voice.proc.poll() is not None), why)
    # the microphone
    for said in ('denied', 'restricted', 'nodevice', 'changed'):
        s = Session(lambda send, s: send(b'J', status(said))); why = s.end()[1]; check('microphone: ' + said, why == said and s.closed.wait(2), why)
    s = Session(lambda send, s: (send(b'J', status('listening')), s.shutdown(2))); why = s.end()[1]; check('a microphone helper that ends', why == 'lost', why)
    G['DEAF'] = 1; s = Session(lambda send, s: send(b'J', status('listening'))); why = s.end(4)[1]; check('a microphone that sends nothing any more does not hang', why == 'lost' and s.closed.wait(2), why); s.voice.stop()
    s = Session(lambda send, s: send(b'J', status('asking'))); why = s.end(2.5)[1]; check('macOS may ask for as long as it takes', why is None, why); s.voice.stop(); s.end(2)
    s = Session(lambda send, s: (send(b'J', status('listening')), send(b'A', bytes(960)), time.sleep(1.6), send(b'A', bytes(960)))); why = s.end(2.6)[1]; check('silence of the helper after sound counts too', why == 'lost', why); s.voice.stop(); G['DEAF'] = 10
    for junk in (b'[]', b'{}', b'{"status":[]}'):
        s = Session(lambda send, s: send(b'J', junk)); why = s.end(2)[1]; check('nonsense from the microphone helper %s' % junk, why == 'broken', why); s.voice.stop()
    watching[0] = False; check('no sound and nothing else was written to the disk', not wrote, wrote)

# ---- the app around it: Stop, another chat, Quit
src = (here / 'release.py').read_text(); tree = ast.parse(src)
code = {n.name: ast.get_source_segment(src, n) for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)}
def app(folder, *names, **more):
    told = []; env = dict(os=os, signal=signal, subprocess=subprocess, time=time, threading=threading, json=json, pathlib=pathlib, sys=sys, traceback=types.SimpleNamespace(print_exc=lambda: told.append('error')), told=told,
        send=told.append, AppHelper=types.SimpleNamespace(callAfter=lambda f, *a: f(*a)), store=types.SimpleNamespace(prefs={}, setting=lambda *a: None, current=1, streamed=lambda s: s), job=None, talk=None, dictating=None, measuring={}, computing={}, compute=types.SimpleNamespace(**runpy.run_path(str(here / 'compute.py'))), voice=None, warm=None, stopped=set(),
        chatting=lambda: False, agent=types.SimpleNamespace(stop=lambda: told.append('agent'), busy=lambda: False), adding=[None], lastline=[0], unsaved={}, health=types.SimpleNamespace(gone=lambda c: 'ended by %d' % -c)); env.update(more)
    for name in names:
        if name in code: exec(__import__('textwrap').dedent(code[name]), env)
    return env
own = lambda body, *a: subprocess.Popen([sys.executable, '-I', '-c', body, *map(str, a)], stdin=-1, stdout=-1, text=True, start_new_session=True)
LEADER = 'import subprocess,sys,time\nsubprocess.Popen([sys.executable,"-I","-c",%r,sys.argv[1]],stdout=subprocess.DEVNULL)\ntime.sleep(60)' % (STUBBORN + 'time.sleep(60)')   # as the coordinator with a picture engine
with tempfile.TemporaryDirectory() as d:
    d = pathlib.Path(d).resolve(); parts = ('quell', 'stop', 'cool', 'knowstop')
    for what, key in (('stop', 'job'), ('cool', 'warm'), ('knowstop', 'adding')):
        f = d / what; p = own(LEADER, f); kids = pids(f); e = app(d, *parts); e[key] = [p] if key == 'adding' else p; a = time.monotonic(); e[what]()
        check(what + ' also ends an engine that ignores the first request', p.poll() is not None and until(lambda: not any(map(alive, kids)), 1), kids); check(what + ' does not take long', time.monotonic() - a < 5)
    # macOS answers EPERM for a group whose leader has just ended
    for what, key in (('stop', 'job'), ('cool', 'warm'), ('knowstop', 'adding')):
        p = own('import time;time.sleep(60)'); started.append(p.pid); os_ = types.SimpleNamespace(**vars(os))
        def refused(n, s): os.kill(p.pid, 9); raise PermissionError
        os_.killpg = refused; e = app(d, *parts, os=os_); e[key] = [p] if key == 'adding' else p
        try: e[what](); ok = p.poll() is not None
        except Exception as x: ok = repr(x)
        check(what + ' survives a process that ends in the same moment', ok is True, ok); p.kill(); p.wait()
    # the coordinator is killed from outside while the picture engine works
    f = d / 'crash'; p = own(LEADER, f); kids = pids(f); done = []; e = app(d, 'quell', 'cutshort', 'run', finish=lambda *a: done.append(a), progress=lambda *a: None)
    os.kill(p.pid, signal.SIGKILL); e['run'](p, 1, [1, 'q', []]); check('an engine does not go on alone when what started it is killed', done and until(lambda: not any(map(alive, kids)), 2), kids)
    for body, end in (('', 9), ('print(json.dumps(dict(stream="Half")),flush=True)', 9), ('', 15)):   # the engine of voice chat is ended from outside; 15: by the app, as when voice chat ends
        p = own('import json,os,sys\nsys.stdin.readline()\n%s\nos.kill(os.getpid(),%d)' % (body, end)); done = []; e = app(d, 'cutshort', 'converse', finish=lambda *a: done.append(a), progress=lambda *a: None, warm=p if end == 9 else None); e['converse'](p, 1, []); p.wait(); said = done[0][2]['answer']
        check('voice chat: the engine is ended: the reason is said, unless DENBOX did it', ('ended by 9' in said and said.startswith('Half' if body else 'Could not finish')) if end == 9 else said == 'Stopped or interrupted.', said)
    p = own('import json,sys\nsys.stdin.readline()\nprint("[WARNING] Generating with a model that requires 14971 MB.\\n5")\nprint(json.dumps(dict(stream="Hello")))\nprint(json.dumps(dict(answer="Hello there.")),flush=True)'); done = []; e = app(d, 'cutshort', 'converse', finish=lambda *a: done.append(a), progress=lambda *a: None, warm=p); e['converse'](p, 1, []); p.wait()
    check('voice chat: a warning of a library is no answer, and does not end one', done[0][2]['answer'] == 'Hello there.', done[0][2])
    for body, want in (('print(json.dumps(dict(stream="Half")),flush=True)', 'Half\n\n*lost*\n\n*Stopped before this answer was finished.*'), ('', 'Could not finish: lost')):
        p = own('import json,sys\nsys.stdin.readline()\n%s\nprint(json.dumps(dict(answer="Could not finish: lost")),flush=True)' % body); done = []; e = app(d, 'cutshort', 'converse', finish=lambda *a: done.append(a), progress=lambda *a: None, warm=p); e['converse'](p, 1, []); p.wait()
        check('voice chat: the engine gives up: what was said stays', done[0][2]['answer'] == want, done[0][2])
    # an engine that could not go on is not asked again: it is counted, and the next spoken question gets a new one. One that answered stays
    for how, line, counted in (('broke', 'print(json.dumps(dict(answer="Could not finish: no memory",broke=1)),flush=True)\nsys.stdin.readline()', 'failed'), ('refused', 'print(json.dumps(dict(answer="Could not finish: too long")),flush=True)\nsys.stdin.readline()', 'worked'),
                               ('answered', 'print(json.dumps(dict(answer="Hello.")),flush=True)\nsys.stdin.readline()', 'worked'), ('killed', 'os.kill(os.getpid(),9)', 'failed')):
        p = own('import json,os,sys\nsys.stdin.readline()\n' + line); started.append(p.pid); order = []; kept = []; note = lambda n, back=None: lambda *a: (order.append(n), back)[1]; none = lambda *a: None; far = types.SimpleNamespace
        e = app(d, 'quell', 'cool', 'cutshort', 'converse', 'finish', lookups={}, job=p, warm=p, talk=dict(state='thinking'), background=None, answered_by={}, stayed={}, noteover=none, sweep=none, history=none, talkanswer=none, companion=none, answerwaiting=none, powermode=lambda: ('Auto', ''), perf=far(remember=none),
                breaker=far(failed=note('failed', 'HEALTHY'), worked=note('worked')), heat=note('heat'), db=far(execute=lambda *a: far(fetchone=none)), keepanswer=lambda i, text, *a: (kept.append(text), True)[1])
        e['store'].plain = str; e['converse'](p, 1, []); stays = p.poll() is None and e['warm'] is p
        check('voice chat: an engine that %s is counted right' % how, order == [counted, 'heat'], order); check('voice chat: an engine that %s %s' % (how, 'stays' if counted == 'worked' else 'is let go'), stays is (counted == 'worked'), e['warm']); p.kill(); p.wait()
    # Quit: one step that fails must not keep the rest from ending
    end = types.SimpleNamespace; e = app(d, 'quell', 'sweep', 'keeptyped', 'applicationWillTerminate_'); order = []; step = lambda n, fail=False: lambda *a: (order.append(n), 1 / 0 if fail else None)
    say = own('import time;time.sleep(60)'); started.append(say.pid)
    e.update(typed={}, link=end(close=step('link', True)), health=end(end=step('health')), quitting=threading.Event(), talkstop=step('talk', True), agent=end(stop=step('agent', True)), turns=end(close=step('turns')), meter=end(close=step('meter')), webwin=end(close=step('web')), appwin=end(close=step('app')), stop=step('stop', True),
        endmeasure=step('measurement', True), endtest=step('test'), knowstop=step('know'), cool=step('cool'), dev=end(shut=step('dev')), voice=say, db=end(commit=step('commit'), close=step('close')), store=end(current=1, drop_temporary=step('temporary')))
    try: e['applicationWillTerminate_'](None, None)
    except ZeroDivisionError: pass
    check('Quit goes through every step, whatever fails', order == ['measurement', 'link', 'health', 'talk', 'agent', 'turns', 'meter', 'web', 'app', 'stop', 'test', 'know', 'cool', 'dev', 'temporary', 'commit', 'close'] and e['quitting'].is_set(), order)
    check('Quit ends the reading aloud', until(lambda: say.poll() is not None, 1)); say.kill(); say.wait()
    # a voice session in the app: how it ends for every reason
    for why in ('ended', 'moved', 'denied', 'restricted', 'nodevice', 'changed', 'lost', 'broken', 'nohelper'):
        kept, say = own('import time;time.sleep(60)'), own('import time;time.sleep(60)'); started.extend((kept.pid, say.pid)); ended = []
        e = app(d, 'quell', 'cool', 'talkstop', 'talkheard', warm=kept, voice=say); talk = e['talk'] = dict(room=1, hold=False, reading=True, turn=1, state='speaking', live=end(stop=lambda: ended.append(1)))
        e['talkstop']() if why == 'ended' else e['talkstop'](why) if why == 'moved' else e['talkheard'](talk, dict(ended=why))
        check('voice chat over (%s): nothing listens, speaks or keeps a model' % why, ended and e['talk'] is None and until(lambda: kept.poll() is not None and say.poll() is not None, 2) and e['told'][-1] == dict(talk=dict(ended=why)), e['told'])
        e['talkheard'](talk, dict(heard='too late')); check('words that come after the end are dropped', e['told'][-1] == dict(talk=dict(ended=why)), e['told']); kept.kill(); say.kill()
    # the speech engine is missing: said at once, nothing started
    os.chdir(d); made = []; e = app(d, 'talkstart', 'talkstate', speech=dict(Voice=lambda *a: made.append(a)), hub=end(active=lambda: None), heat=lambda: made.append('heat')); a = time.monotonic(); e['talkstart']()
    check('a missing speech engine is said at once', not made and e['talk'] is None and 'not installed' in e['told'][-1]['notice'] and time.monotonic() - a < .5, (made, e['told'])); os.chdir(here)

# ---- pictures, sound and video with made-up engines
def room(d):
    for n in ('media.py', 'flight.py', 'online.py', 'render.py', 'registry.py', 'resolve.py', 'motion.py', 'coordinator.py', 'outgoing.py', 'said.py', 'redact.py', 'servers.py', 'importfile.py', 'backends.py', 'research.py', 'video.py', 'attachments.py'): shutil.copy(here / n, d / n)
    (d / 'artifacts').mkdir(); (d / 'image/bin').mkdir(parents=True); (d / 'flux').mkdir(); return d
def engine(d, body):
    f = d / 'image/bin/mflux-generate-flux2'; f.write_text('#!%s -I\n%s' % (sys.executable, body)); f.chmod(0o755)
PLAN = dict(title='Boat', paragraphs=['A boat.'], _request='a boat')
RENDER = 'import json,runpy,sys\nrunpy.run_path("render.py")["render"](7,json.loads(sys.argv[1]),json.loads(sys.argv[2]))'
with tempfile.TemporaryDirectory() as d:
    d = room(pathlib.Path(d).resolve()); os.chdir(d); f = d / 'pids'
    engine(d, STUBBORN.replace('sys.argv[1]', repr(str(f))) + 'open(sys.argv[sys.argv.index("--output")+1],"wb").write(b"half")\ntime.sleep(60)')
    for how in ('Stop', 'Quit', 'the next start'):
        f.unlink(missing_ok=True); p = own(RENDER, json.dumps(['wav', 'png']), json.dumps(PLAN)); kids = pids(f); until(lambda: list(d.glob('artifacts/*/*.png')))
        half = [x.name for x in d.glob('artifacts/*/*')]; e = app(d, 'quell', 'stop', 'sweep'); e['job'] = p; e['stop'](); check('the engine is gone after ' + how, until(lambda: not any(map(alive, kids)), 2), kids)
        if 'sweep' in e: e['sweep']()
        check('half a picture and a spoken recording were there and are removed after ' + how, len(half) == 2 and not list(d.glob('artifacts/*')), (half, list(d.glob('artifacts/*'))))
        for x in d.glob('artifacts/*'): shutil.rmtree(x)
        for x in kids:
            if alive(x): os.kill(x, 9)
    check('it is swept after an answer, at the start and at Quit', all('sweep' in x for x in (code['finish'], code['applicationWillTerminate_'], src[src.index('app.setMainMenu_'):])))
    # an engine that is damaged or killed: the words name it, not the file format
    sent = (here / 'coordinator.py').read_text(); last = next(n for n in ast.parse(sent).body if isinstance(n, ast.If) and ast.get_source_segment(sent, n).startswith('if plan and'))
    for what, body in (('killed', 'import os\nos.kill(os.getpid(),9)'), ('failing', 'raise SystemExit(3)'), ('damaged', None)):
        engine(d, body or '')
        if body is None: os.chmod(d / 'image/bin/mflux-generate-flux2', 0)
        said = []; env = dict(plan=[['png'], dict(PLAN)], p=types.SimpleNamespace(returncode=0), runpy=runpy, json=json, subprocess=subprocess, resources=dict(sample=lambda *a: None, admit=lambda *a: None), found=None, i=7, print=lambda s, **k: said.append(json.loads(s)))
        exec(compile(ast.Module([last], []), 'coordinator', 'exec'), env)
        check('a %s picture engine is named' % what, said[-1]['answer'].startswith('Render failed') and 'engine' in said[-1]['answer'] and not list(d.glob('artifacts/*')), said[-1:])
    # a longer video from the last picture
    site = d / 'site/imageio_ffmpeg'; site.mkdir(parents=True); ff = d / 'ffmpeg'; ff.write_text('#!/bin/sh\nfor x; do :; done\n[ "$x" = - ] || echo made > "$x"\n'); ff.chmod(0o755)
    (site / '__init__.py').write_text('def get_ffmpeg_exe():return %r\ndef count_frames_and_secs(p):return 48,2.0\n' % str(ff)); (d / 'artifacts/Harbor-1.mp4').write_text('old'); (d / 'motion.py').write_text('def motion(out,prompt,source=None,**k):out.write_text("more")')
    (d / 'resources.py').write_text('def admit(*a):pass\ndef sample(*a):pass\n'); sys.path.insert(0, str(site.parent))
    media = runpy.run_path('media.py'); quiet = media['make'].__globals__; quiet['print'] = lambda *a, **k: None
    for op in ('extend', 'slow', 'mute'):
        f = d / 'artifacts/Harbor-2.mp4'; f.unlink(missing_ok=True)
        try: media['make'](f, 'mp4', dict(PLAN, _video='Harbor-1.mp4', _operation=op, motion='on')); why = ''
        except Exception as x: why = repr(x)
        check('an earlier video can be changed: ' + op, f.exists() and not why, why)
    sys.path.pop(0)
    # what is missing is said before a model is loaded
    shutil.rmtree('image'); (d / 'active-model.json').write_text('{}'); q = d / 'q4run'; q.write_text('#!/bin/sh\ntouch loaded\n'); q.chmod(0o755); (d / 'research.py').write_text('def search(q,*a):return None\n')
    (d / 'backends.py').write_text('def chosen():return dict(runtime="bundled",kind="text")\ndef need(e,*a):return "a model",1\nLONGEST=32768\ndef tokens(*t):return 1\ndef own(r):return True\n')
    for n in ('outgoing.py', 'said.py'):
        if (here / n).exists(): shutil.copy(here / n, d / n)
    def ask(q, past=()):
        (d / 'loaded').unlink(missing_ok=True); r = subprocess.run([sys.executable, '-I', 'coordinator.py'], input=json.dumps([7, q, past]) + '\n', capture_output=True, text=True, timeout=30, env={k: v for k, v in os.environ.items() if not k.startswith('HARBOR')})
        return ''.join(json.loads(l).get('answer', '') for l in r.stdout.splitlines()), (d / 'loaded').exists(), r.stderr
    for q in ('Make an image of a boat', 'Create a short video of the sea'):
        a, loaded, err = ask(q); check('missing engine, said without loading a model: ' + q, 'not installed' in a and not loaded, (a, loaded, err[-300:]))
    a, loaded, err = ask('Make the video longer', [['Create a video', 'Here', '["Harbor-1.mp4"]']]); check('a missing video engine is said for a change to a video too', 'not installed' in a and not loaded, (a, loaded, err[-300:]))
    for q in ('Create a PDF about boats', 'Make a PDF with an image of a boat', 'Explain how to make a video', 'What is a boat?'): a, loaded, err = ask(q); check('anything else goes to the model: ' + q, loaded and not a, (a, loaded, err[-300:]))
    # a dropped recording without the engines
    (d / 'talk.wav').write_bytes(b'RIFF'); r = subprocess.run([sys.executable, '-I', 'importfile.py'], input=json.dumps([1, 'talk.wav', 'talk.wav']) + '\n', capture_output=True, text=True, timeout=30, env={k: v for k, v in os.environ.items() if not k.startswith('HARBOR')})
    check('a dropped recording says which engine is missing', 'not installed' in r.stdout, r.stdout + r.stderr[-300:])
    # a picture that is being read when the person presses Stop or quits
    from PIL import Image
    [shutil.copy(here / n, d) for n in ('casestore.py', 'own.py') if not (d / n).exists()]
    Image.new('RGB', (64, 48), 'red').save(d / 'pass.png'); (d / 'ocr.py').write_text('def reading(p): return "", False\n'); q4 = (d / 'q4run'); old = q4.read_bytes() if q4.exists() else None; q4.unlink(missing_ok=True); lay = lambda: sorted(p.name for p in (d / 'artifacts').rglob('*') if p.is_file() and p.name.startswith('Harbor-77.'))
    for how in ('stopped', 'finished'):
        q4.write_text('#!/bin/sh\n' + ('touch reading; exec sleep 60\n' if how == 'stopped' else 'echo A red picture\n')); q4.chmod(0o755); p = subprocess.Popen([sys.executable, '-I', 'importfile.py'], stdin=-1, stdout=-1, text=True, start_new_session=True); started.append(p.pid)
        p.stdin.write(json.dumps([77, 'pass.png', 'pass.png']) + '\n'); p.stdin.close(); end = time.time() + 30
        if how == 'stopped':
            while not (d / 'reading').exists() and time.time() < end: time.sleep(.05)
            os.killpg(p.pid, signal.SIGKILL); p.wait(); [shutil.rmtree(f) for f in (d / 'artifacts').glob('making-*')]   # what sweep() in studio.py does then
            check('a picture whose reading was stopped does not stay', (d / 'reading').exists() and not lay(), lay())
        else: said = p.stdout.read(); p.wait(); check('a picture that was read is kept', lay() == ['Harbor-77.png'] and 'A red picture' in said and not list((d / 'artifacts').glob('making-*')), (lay(), said[-300:]))
    q4.unlink(); old is not None and (q4.write_bytes(old), q4.chmod(0o755))
    os.chdir(here)
for pid in set(started):
    if alive(pid): bad.append('left behind'); print('FAIL left behind', pid); os.kill(pid, signal.SIGKILL)
if bad: sys.exit('%d of the checks FAILED' % len(bad))
print('PASS interrupted voice, pictures, sound and video: nothing keeps listening, running or lying around; missing engines are said at once')

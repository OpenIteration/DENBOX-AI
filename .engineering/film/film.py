"""Runs in the throwaway folder made by film.zsh."""
import json, os, pathlib, runpy, shutil, signal, subprocess, sys, threading, time
import Quartz
P = pathlib.Path; out, rec, stop = P(sys.argv[1]), sys.argv[2], int(sys.argv[3]); out.mkdir(parents=True, exist_ok=True); clip = out / 'clip.mp4'; assert not clip.exists(), 'there is a take already'
def questions():   # names of programs that show a question or a notice of macOS, never what is in it
    ask = {'UserNotificationCenter', 'SecurityAgent', 'CoreServicesUIAgent', 'universalAccessAuthWarn', 'Notification Center', 'NotificationCenter', 'coreautha'}
    return sorted({w['kCGWindowOwnerName'] for w in Quartz.CGWindowListCopyWindowInfo(Quartz.kCGWindowListOptionOnScreenOnly, 0) if w.get('kCGWindowOwnerName') in ask})
if questions(): sys.exit('STOPPED before the take: %s has a window on the screen' % questions())
runpy.run_path('store.py')['Store']().setting('setup.done', '1'); place = P(os.environ.get('FILM_APP') or 'appbox'); place.name == 'appbox' or place.mkdir(mode=0o700); made = runpy.run_path('makeapp.py')['make'](str(place), 'garden.swift'); P('fakeapp.json').write_text(json.dumps(made))   # the first question shows this folder. A new one is made, never one that is there
P('agentworker.py').write_text(r'''import json,re,sys
job=json.loads(sys.stdin.readline())   # SIMULATED model: always asks for the same steps
def do(name,**a):
    print(json.dumps(dict(call=dict(name=name,args=a))),flush=True);return json.loads(sys.stdin.readline())['result']
def at(text,label):
    m=re.search(r'\[(\d+) [a-z ]+ "%s'%re.escape(label),text);return m[1] if m else '0'
r=do('use_app',app='Garden Notes');r=do('type_text',number=at(r,'Title'),text='Plant the tulips on Monday')
do('adjust',number=at(r,'Greenhouse'),direction='up',times='20');print(json.dumps(dict(answer='Finished.')),flush=True)
''')
P('q4run').write_text('#!/bin/zsh\nexec ./denbox-runtime/bin/python3 -IB "$@"\n'); os.chmod('q4run', 0o755)
s = P('stageapp.py').read_text()
def swap(a, b):
    global s
    assert s.count(a) == 1, (s.count(a), a); s = s.replace(a, b)
swap("  m=hub.active() or {}\n", "  m=dict(runtime='bundled',kind='vision',key='fixture');hub.TESTED['look']=lambda k,e:dict(state='passed',text='',again=False,can=dict(tools=True,controls=True))\n")
last = s.rindex('window.orderBack_(None)'); s = s[:last] + "window.setFrame_display_(((34,146),(1150,870)),True);window.orderFrontRegardless()" + s[last + len('window.orderBack_(None)'):]   # beside the made-up app, both in full view
P('stageapp.py').write_text(s)
subprocess.run(['/usr/bin/open', '-n', '-g', made['path'], '--args', '1214', '330', '470', '560'], check=True)
here, box, marks, said, stopped = str(P('.').resolve()), str(place.resolve()), {}, [], []; over = threading.Event(); helpers = set()
def pids(what, *more): return [p for p in subprocess.run(['pgrep', *more, '-f', what], capture_output=True, text=True).stdout.split() if int(p) != os.getpid()]
app = subprocess.Popen([sys.executable, '-IB', 'stageapp.py', 'film.html', str(stop)], stdout=-1, stderr=open('err.log', 'w'), text=True); recorder = None
def follow():   # only these three programs may be in the picture. A question or notice of macOS is never in it, and ends the take
    while not over.is_set():
        control = pids('DENBOX Control.app/Contents/MacOS', '-P', str(app.pid)); helpers.update(control); P('pids.new').write_text('\n'.join([str(app.pid), *pids(box + '/Garden Notes.app/Contents/MacOS'), *control])); os.replace('pids.new', 'pids')
        if (q := questions()) and not stopped: stopped.extend(q); app.kill()
        time.sleep(.05)
threading.Thread(target=follow, daemon=True).start(); alarm = threading.Timer(200, app.kill); alarm.start(); result = None
try:
    for l in app.stdout:
        now = time.monotonic()
        if l.startswith('MARK '):
            m = l[5:].strip(); marks[m] = now; print('%.3f %s' % (now, m), flush=True)
            if m == 'LOADED': recorder = subprocess.Popen([rec, str(clip), '14', '33', '1700', '956', 'pids'])
            if m == 'START' and recorder.poll() is not None: print('the recorder ended: %s' % recorder.poll()); break
            if m == 'END': P(str(clip) + '.stop').touch(); recorder.wait(30)
        elif l.startswith('SAID '): said = json.loads(l[5:])
        elif l.startswith('[['): result = json.loads(l)
finally:
    alarm.cancel(); app.kill() if app.poll() is None else None
    if recorder and recorder.poll() is None: P(str(clip) + '.stop').touch(); recorder.wait(30)
    over.set(); time.sleep(1); P(str(clip) + '.stop').unlink(missing_ok=True)
    for p in pids(box): os.kill(int(p), signal.SIGTERM)
happened = [l.split(' ', 1) for l in (place / 'app.log').read_text().splitlines()]; happened = [(float(a), b) for a, b in happened]; place.name == 'appbox' or shutil.move(str(place), 'appbox-used'); at = marks.get('stop pressed', 0)
take = dict(result=result, stopped_by_macos=stopped, marks=marks, app=happened, denbox_said=said, stop_after_ms=stop, helpers=sorted(helpers), helpers_left=[p for p in helpers if subprocess.run(['ps', '-p', p], capture_output=True).returncode == 0], recorder=recorder and recorder.returncode, moves_before_stop=sum(b.startswith('heat') and a <= at for a, b in happened), moves_after_stop_ms=[round((a - at) * 1000, 1) for a, b in happened if b.startswith('heat') and a > at])
(out / 'take.json').write_text(json.dumps(take, indent=1, ensure_ascii=False)); print(json.dumps({k: take[k] for k in ('result', 'stopped_by_macos', 'recorder', 'moves_before_stop', 'moves_after_stop_ms', 'helpers_left')}, ensure_ascii=False)); print(P('err.log').read_text()[-1500:]); sys.exit(bool(stopped) or not clip.exists() or take['recorder'] != 0 or not (result and result[0][1]))

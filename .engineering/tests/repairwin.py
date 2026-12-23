"""Started by repairwin.zsh in a staged folder. Two runs of the real window: the first ends by force in the middle of a repair, the second finds
what it left. The worker and the answers of macOS are stand-ins."""
import json, os, pathlib, runpy, signal, sqlite3, subprocess, sys, time
P = pathlib.Path; bad = 0
def report(name, ok, detail=''):
    global bad
    print(('ok   ' if ok else 'FAIL ') + name, '' if ok else '| ' + str(detail)[:600]); bad += not ok
st = runpy.run_path('store.py')['Store'](); st.setting('setup.done', '1'); st.setting('theme', 'Light'); st.setting('motion', 'Reduced'); st.db.close()
P('coordinator.py').unlink(); P('coordinator.py').write_text("import json,sys,time\nsys.stdin.readline()\nprint(json.dumps({'stream':'Begun '}),flush=True)\ntime.sleep(30)\n")
def old(name, text): P(name).parent.mkdir(exist_ok=True); P(name).write_text(text); os.utime(name, (time.time() - 3 * 86400,) * 2)
for i in range(5): old('drafts/copy-%d.pdf' % i, 'Zebrafinch %d' % i)
old('imports/copy-1.pdf', 'another')
s = P('stageapp.py').read_text()
def swap(a, b):
    global s
    assert s.count(a) == 1, (a, s.count(a)); s = s.replace(a, b)
swap("import runpy,shutil,tempfile", """# Failures in the middle of a repair, on request: from the n-th move on the disk refuses, or the app is ended by force.
moves=[0]
def middle(event,args):
 if event=='subprocess.Popen' and any(w in str(args[1]) for w in ('Microphone.app','DENBOX Control','tccutil','plctl','osascript')) or event=='socket.connect' and not isinstance(args[1],(str,bytes)):open('reached','a').write(str(args[:2])+'\\n')
 if event=='os.rename' and 'repair-holding' in str(args[1]):
  moves[0]+=1
  if moves[0]>2 and os.path.exists('test-full'):raise OSError(28,'No space left on device')
  if moves[0]>2 and os.path.exists('test-kill'):os.kill(os.getpid(),9)
sys.addaudithook(middle)
import runpy,shutil,tempfile""")
swap("   if x.get('type'):\n", """   if x.get('front'):app.activateIgnoringOtherApps_(True);window.makeKeyAndOrderFront_(None)
   if x.get('keys'):
    window.makeFirstResponder_(view)
    for c,code,flags in x['keys']:
     e=A.NSEvent.keyEventWithType_location_modifierFlags_timestamp_windowNumber_context_characters_charactersIgnoringModifiers_isARepeat_keyCode_(A.NSEventTypeKeyDown,(0,0),flags,0,window.windowNumber(),None,c,c,False,code)
     if not (flags&A.NSEventModifierFlagCommand and app.mainMenu().performKeyEquivalent_(e)):window.sendEvent_(e)
     window.sendEvent_(A.NSEvent.keyEventWithType_location_modifierFlags_timestamp_windowNumber_context_characters_charactersIgnoringModifiers_isARepeat_keyCode_(A.NSEventTypeKeyUp,(0,0),flags,0,window.windowNumber(),None,c,c,False,code))
   if x.get('put'):
    moves[0]=0
    for n,t in x['put'].items():
     p=pathlib.Path(n)
     if t is None:p.unlink(missing_ok=True)
     else:p.parent.mkdir(exist_ok=True);p.write_text(t)
     if n.startswith('drafts/'):os.utime(n,(1,1))
   if x.get('picture'):
    skip=('.png','built.html','resources.jsonl','app.log');out={}
    for d,_,fs in os.walk('.'):
     if '__pycache__' in d:continue
     out[d]=''
     for n in fs:
      f=os.path.join(d,n)
      if n.endswith(skip) or os.path.islink(f):continue
      i=os.stat(f);out[f]=[oct(i.st_mode),i.st_mtime_ns,hashlib.sha256(open(f,'rb').read()).hexdigest()]
    send({'dev':{'id':x['picture'],'ok':out}})
   if x.get('type'):
""")
swap('   model=hub.active()', "   model=dict(runtime='bundled',key='fixture')")
swap("v=appwin.ask('status',quitting)", "v=json.loads(pathlib.Path('hands-allowed').read_text())")
P('stageapp.py').write_text(s)
def run(part):
    r = subprocess.run([sys.executable, '-IB', 'stageapp.py', 'repairwin.html', part], capture_output=True, text=True, timeout=280)
    for l in r.stdout.splitlines():
        if not l.startswith(('[[', 'snapshot', 'STEP')): print('PAGE', l[:300])
    for name, ok, detail in json.loads(next((l for l in reversed(r.stdout.splitlines()) if l.startswith('[[')), '[["no result",false,""]]')): report(name, ok, detail)
    if bad: print(r.stderr[-1200:])
    return r
r = run('first'); report('the app was ended by force in the middle of a repair', r.returncode == -signal.SIGKILL and P('repair-doing.json').exists() and len(list(P('drafts').iterdir())) < 6, (r.returncode, r.stderr[-300:]))
P('test-kill').unlink(missing_ok=True); run('second')
report('all copies are where they were, with their content', sorted(p.read_text() for p in P('drafts').iterdir()) == ['Zebrafinch %d' % i for i in range(5)] + ['late'] and P('imports/copy-1.pdf').read_text() == 'another', list(P('.').glob('*/*.pdf')))
report('no helper, permission or other program was reached', not P('reached').exists(), P('reached').read_text() if P('reached').exists() else ''); report('nothing went to the Trash', not P('trashed').exists())
print('PASS repairs in the window; worker and answers of macOS simulated' if not bad else '%d FAILED' % bad); sys.exit(bool(bad))

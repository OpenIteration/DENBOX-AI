#!/bin/zsh
set -eu
umask 077
cd "${0:A:h:h:h}"
D=$(mktemp -d "${TMPDIR:-/tmp}/DENBOXReview.XXXXXXXX")
D=${D:A}
echo "Synthetic profile $D"
mkdir "$D"/{fixtures,artifacts,hf-local}
cp -R donate microphone browser control "$D/"
cp *.py q4run built.html Harbor.icns tests/* .engineering/tests/*.html "$D/"
ln -s "$PWD/build/runtime" "$D/denbox-runtime"
PY="$PWD/build/runtime/bin/python3"
cd "$D"
touch gpu.lock
"$PY" -I stage.py
"$PY" -IB - <<'PY'
# Live voice in the real window, interrupted in every way that needs no real microphone. The microphone helper, Whisper and the model are
# stand-ins; the sound is made by the computer. Nothing may listen, run or lie around afterwards.
import glob,json,os,pathlib,runpy,signal,subprocess,sys,tempfile,time
P=pathlib.Path;st=runpy.run_path('store.py')['Store']();st.setting('setup.done','1');st.db.close()
P('speech/bin').mkdir(parents=True);P('whisper').mkdir();note="import json,os,signal,struct,sys,time\nopen('pids','a').write('%d %s\\n'%(os.getpid(),os.path.basename(sys.argv[0])))\n"
stuck=" if os.path.exists('hung'):signal.signal(signal.SIGTERM,signal.SIG_IGN);time.sleep(60)\n"
P('speech/bin/python').write_text('#!%s -I\n'%sys.executable+note+"while h:=sys.stdin.buffer.read(4):\n sys.stdin.buffer.read(struct.unpack('>I',h)[0])\n"+stuck+" print(json.dumps(dict(text='Tell me something made up.')),flush=True)\n");os.chmod('speech/bin/python',0o755)
P('talkworker.py').write_text(note+"print(json.dumps(dict(warm=True)),flush=True)\nfor l in sys.stdin:\n if os.path.exists('slow'):print(json.dumps(dict(stream='Half an')),flush=True);signal.signal(signal.SIGTERM,signal.SIG_IGN);time.sleep(60)\n print(json.dumps(dict(answer='A made-up answer that is read aloud.')),flush=True)\n")
s=P('fakemic.py').read_text();assert s.count('s.connect(sys.argv[1]);')==1
P('fakemic.py').write_text(note+s.replace('s.connect(sys.argv[1]); ','\ntry:s.connect(sys.argv[1])\nexcept OSError:sys.exit(3)   # as main.swift, when nobody waits any more\n'))
s=P('stageapp.py').read_text()
def swap(a,b):
 global s
 assert s.count(a)==1,(a,s.count(a));s=s.replace(a,b)
swap("downloads={};download_gate=","""def prevent_network(event,args):
 if event in ('socket.connect','socket.getaddrinfo') and not isinstance(args[1] if len(args)>1 else '',str):
  pathlib.Path('network-attempt').touch();raise AssertionError('Unexpected network request')
sys.addaudithook(prevent_network)
downloads={};download_gate=""")
swap("   if x.get('fsmonitor')","   if x.get('mode'):pathlib.Path(x['mode']).touch() if x.get('set') else pathlib.Path(x['mode']).unlink()\n   if x.get('fsmonitor')")
swap("   model=hub.active()\n","   model=dict(runtime='omlx')\n");P('stageapp.py').write_text(s)
bad=0;room=lambda:set(glob.glob(tempfile.gettempdir()+'/dv*'));before=room()
def check(name,ok,detail=''):
 global bad;print(('PASS ' if ok else 'FAIL ')+name+('' if ok else ' | '+str(detail)[:900]));bad+=not ok
def running():
 out=[]
 for l in P('pids').read_text().splitlines():
  n,name=l.split();c=subprocess.run(['/bin/ps','-o','stat=,command=','-p',n],capture_output=True,text=True).stdout.strip()
  if c and c[0]!='Z' and os.path.basename(name).split('.')[0] in c:out.append((n,c))
 return out
for part in ('first','writing','answering','speaking'):
 r=subprocess.run([sys.executable,'-IB','stageapp.py','voicewin.html',part],capture_output=True,text=True,timeout=170);out=r.stdout.splitlines();time.sleep(.5)
 print('\n'.join(l for l in out if l.startswith(('PASS','FAIL','STEP'))) or 'FAIL no result: '+r.stdout[-600:]+r.stderr[-900:]);bad+=not any(l.startswith('PASS') for l in out) or any(l.startswith('FAIL') for l in out)
 check('no Python error ('+part+')','Traceback' not in r.stderr,r.stderr[-900:]);left=running();check('nothing keeps running after Quit ('+part+')',not left,left)
 for n,_ in left:os.kill(int(n),signal.SIGKILL)
 for m in ('hung','slow'):P(m).unlink(missing_ok=True)
names={l.split()[1] for l in P('pids').read_text().splitlines()};check('microphone, Whisper and voice model were all in use',names=={'fakemic.py','python','talkworker.py'},names)
check('no folder of a session is left',room()==before,room()-before);check('no sound of a session is on the disk',not [p for p in P('.').rglob('*') if p.suffix in ('.wav','.raw','.pcm') and p.parts[0]!='mic' and not any(q.is_symlink() for q in p.parents)])
check('no network attempt',not P('network-attempt').exists());print(('PASS' if not bad else 'FAIL')+' interrupted voice in the window');sys.exit(1 if bad else 0)
PY

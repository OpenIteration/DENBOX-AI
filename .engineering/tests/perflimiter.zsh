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
# PerfLimiter in the real window, with a made-up plctl that is signed like the real one. The real plctl is never started here.
# Every program the app starts is written down, and only programs that read may be among them. No model, no heat, no load.
import json,os,pathlib,re,runpy,subprocess,sys,time
st=runpy.run_path('store.py')['Store']();st.setting('setup.done','1');st.db.close()
P=pathlib.Path;here=P.cwd()
(here/'bin').mkdir(mode=0o755);fake=here/'bin/plctl';(here/'bin/mb').write_text('38338');(here/'bin/mode').write_text('ok')
fake.write_text('#!/bin/sh\nd="${0%/*}"\necho "$$ $*" >> "$d/asked"\n[ "$(cat "$d/mode")" = hung ] && exec sleep 61\ncat "$d/mb"; echo\n');fake.chmod(0o755)
subprocess.run(['/usr/bin/codesign','-s','-','-i','com.perflimiter.plctl',str(fake)],check=True,capture_output=True);fake.rename(here/'bin/away')
P('mac.json').write_text(json.dumps(dict(heat=0,low=False,pressure=1,battery=80,plugged=True)))
p=P('stageapp.py');s=p.read_text()
def swap(a,b):
 global s
 assert s.count(a)==1,(a,s.count(a));s=s.replace(a,b)
swap("import runpy,shutil,tempfile","""def noted(event,args):
 if event in ('socket.connect','socket.getaddrinfo'):
  open('network-attempt','w').close();raise AssertionError('Unexpected network request')
 if event in ('subprocess.Popen','os.system','os.posix_spawn','os.exec'):
  with open('commands.log','a') as f:f.write(json.dumps([event,[str(a) for a in args[1]] if len(args)>1 and isinstance(args[1],(list,tuple)) else str(args)])+'\\n')
sys.addaudithook(noted)
import runpy,shutil,tempfile""")
swap("link=companion_perf['Link'](store.prefs.get('perflimiter')=='1')","link=companion_perf['Link'](store.prefs.get('perflimiter')=='1',lambda:companion_perf['read']([%r],%r,total=49152,wait=20))"%(str(fake),str(here)))
swap("store.prefs.get('adaptive.hold')=='1')","store.prefs.get('adaptive.hold')=='1',lambda:10*time.monotonic());perf.sense=lambda:json.loads(pathlib.Path('mac.json').read_text());policy.CALM=dict(policy.CALM,heat=120);companion_perf['Link'].refresh.__globals__['RETRY']=9")   # made-up readings; ten minutes pass in one, and shorter waits, so the suite ends in time
swap("   if x.get('fsmonitor')","""   if x.get('fake'):
    v=x['fake'];b=pathlib.Path('bin')
    for k in ('mb','mode'):
     if k in v:(b/k).write_text(v[k])
    if 'there' in v:os.rename(*((b/'away',b/'plctl') if v['there'] else (b/'plctl',b/'away')))
    if 'heat' in v:pathlib.Path('mac.json').write_text(json.dumps(dict(json.loads(pathlib.Path('mac.json').read_text()),heat=v['heat'])))
   if x.get('fsmonitor')""")
swap("   elif op=='recommend':","   elif op=='recommend':reply(dict(listing(),recommended=[]))\n   elif op=='search':reply(dict(rows=[]))\n   elif False:")
swap("   job=subprocess.Popen([sys.executable,'-I','coordinator.py'],env=env,stdin=-1,stdout=-1,text=True,start_new_session=True)\n","   pathlib.Path('started.log').open('a').write(env['HARBOR_POWER']+'\\n')\n   job=subprocess.Popen([sys.executable,'-I','coordinator.py'],env=env,stdin=-1,stdout=-1,text=True,start_new_session=True)\n")
swap("   model=hub.active()\n","   model=dict(runtime='omlx')\n");p.write_text(s)
P('coordinator.py').write_text("import json,sys,time,os\nopen('engine.pid','w').write(str(os.getpid()))\nif 'Slow' in sys.stdin.readline():time.sleep(60)\nprint(json.dumps(dict(answer='Made-up test answer.',stats=dict(tokens=40,speed=61.5,read=10,load=2.5))))\n")
bad=0
def check(name,ok,detail=''):
 global bad;print(('PASS ' if ok else 'FAIL ')+name+('' if ok else ' | '+str(detail)[:900]));bad+=not ok
def alive(n):
 try:os.kill(n,0);return True
 except OSError:return False
def settings():
 """The settings of this Mac that a performance tool could change: power management and the limit for GPU memory."""
 return [subprocess.run(c,capture_output=True,text=True).stdout for c in (['/usr/bin/pmset','-g','custom'],['/usr/sbin/sysctl','iogpu.wired_limit_mb','iogpu.wired_lwm_mb','debug.lowpriority_throttle_enabled'])]
before=settings()
for mode in ('first','second'):
 t=time.time();r=subprocess.run([sys.executable,'-IB','stageapp.py','perflimiter.html',mode],capture_output=True,text=True,timeout=170);out=r.stdout.strip().splitlines()
 print('\n'.join(l for l in out if l.startswith(('PASS','FAIL','STEP'))) or 'FAIL no result: '+r.stdout[-600:]+r.stderr[-900:]);bad+=not any(l.startswith('PASS') for l in out) or any(l.startswith('FAIL') for l in out)
 check('no Python error (%s, %.0f s)'%(mode,time.time()-t),'Traceback' not in r.stderr,r.stderr[-900:])
 if mode=='first':
  time.sleep(1);asked=[l.split(None,1) for l in P('bin/asked').read_text().splitlines()]
  check('quitting while PerfLimiter is asked and an answer is written leaves nothing running',not any(alive(int(a)) for a,_ in asked) and not alive(int(P('engine.pid').read_text())),[a for a,_ in asked if alive(int(a))])
  P('bin/mode').write_text('ok')
asked=[l.split(None,1)[1] for l in P('bin/asked').read_text().splitlines()]
check('PerfLimiter was only ever asked "gpu-memory now" (%d times)'%len(asked),len(asked)>5 and set(asked)=={'gpu-memory now'},set(asked))
check('the mode in use reached the answers',P('started.log').read_text().split('\n')[:2]==['Battery saver','Maximum performance'],P('started.log').read_text())
# What may be started: programs that read, DENBOX's own workers, and caffeinate for as long as an answer is written.
ran=[json.loads(l) for l in P('commands.log').read_text().splitlines()];ok=re.compile('|'.join('(?:%s)'%c for c in (
 r'/usr/bin/pmset -g batt',r'/usr/sbin/sysctl -n [\w.]+',r'/usr/bin/vm_stat',r'/usr/bin/top -l 2 -n 0 -s 1',r'/usr/sbin/ioreg -r -d 1 -c IOAccelerator',r'/usr/bin/caffeinate -i -w \d+',
 re.escape(str(fake))+' gpu-memory now',r'/bin/ls -lde .*',r'/usr/bin/codesign --verify --strict -R=identifier "com\.perflimiter\.plctl" .*',re.escape(sys.executable)+r' -I coordinator\.py',
 re.escape(sys.executable+' -I '+str(P('guard.py').resolve())))))   # the guard: ends what is left when the app is gone
other=sorted({' '.join(c) if isinstance(c,list) else c for e,c in ran if e!='subprocess.Popen' or not isinstance(c,list) or not ok.fullmatch(' '.join(c))})
check('the app started %d programs, all of them allowed'%len(ran),len(ran)>20 and not other,other)
kinds=sorted({os.path.basename(c[0])+' '+' '.join(c[1:3]) for _,c in ran if isinstance(c,list) and 'codesign' not in c[0] and '/ls' not in c[0]});print('  '+'; '.join(kinds))
awake=[c for _,c in ran if isinstance(c,list) and 'caffeinate' in c[0]];left=subprocess.run(['/bin/ps','-axo','command'],capture_output=True,text=True).stdout
check('the Mac was kept awake only for the answer in Maximum performance, and that has ended',len(awake)==1 and ' '.join(awake[0]) not in left,awake)
check('power settings and the memory limit of this Mac are the same as before',settings()==before,(before,settings()))
check('no network attempt',not P('network-attempt').exists())
print('PASS PerfLimiter in the window' if not bad else 'FAIL PerfLimiter in the window');sys.exit(1 if bad else 0)
PY

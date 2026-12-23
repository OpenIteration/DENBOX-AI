#!/bin/zsh
set -eu
umask 077
cd "${0:A:h:h:h}"
D=$(mktemp -d "${TMPDIR:-/tmp}/DENBOXReview.XXXXXXXX")
echo "Synthetic profile $D"
mkdir "$D"/{fixtures,artifacts,hf-local}
cp -R donate microphone browser control "$D/"
cp *.py q4run built.html Harbor.icns tests/* .engineering/tests/*.html "$D/"
ln -s "$PWD/build/runtime" "$D/denbox-runtime"
PY="$PWD/build/runtime/bin/python3"
cd "$D"
touch gpu.lock
"$PY" -I stage.py
cat > coordinator.py <<'PY'
# Stand-in engine that is still working when the signal arrives. It records its process id.
import sys, json, time, os, pathlib
sys.stdin.readline()
pathlib.Path('engine.pid').write_text(str(os.getpid()))
print(json.dumps({'stream': 'Partial answer '}), flush=True)
time.sleep(60)
PY
"$PY" -IB - <<'PY'
# The app is told to end by a terminate signal (as "kill", a forced log-out or an updater would do) a moment
# after typing. Nothing typed may be lost, the ending must count as clean, and a temporary chat must be gone.
import subprocess,sys,pathlib,json,os,signal,threading,time,runpy,sqlite3
st=runpy.run_path('store.py')['Store']();st.setting('setup.done','1');st.db.close()
p=pathlib.Path('stageapp.py');s=p.read_text()
needle="downloads={};download_gate="
assert s.count(needle)==1
p.write_text(s.replace(needle,"""def prevent_network(event,args):
 if event in ('socket.connect','socket.getaddrinfo'):
  pathlib.Path('network-attempt').touch()
  raise AssertionError('Unexpected network request')
sys.addaudithook(prevent_network)
"""+needle).replace('   model=hub.active()', "   model=dict(runtime='bundled',key='fixture')"))
bad=0
def check(name,ok,detail=''):
 global bad;print(('PASS ' if ok else 'FAIL ')+name+('' if ok else ' | '+str(detail)[:400]));bad+=not ok
def run(mode,sig=None):
 proc=subprocess.Popen([sys.executable,'-IB','stageapp.py','sigterm.html',mode],stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
 # However the page fares, the app never outlives this: a run that never got its signal once stayed open for an hour.
 late=threading.Timer(60,proc.kill);late.daemon=True;late.start();lines=[];sent=None
 for line in proc.stdout:
  lines.append(line.strip())
  if 'TYPED-NOW' in line and sig:
   sent=time.time();proc.send_signal(sig);break
  if 'NOT-BUSY' in line or 'NO-TEMP-CHAT' in line:proc.kill();lines.append('no signal was sent: the page never got that far');break
 try:code=proc.wait(timeout=15)
 except subprocess.TimeoutExpired:proc.kill();code='did not end in 15 s'
 late.cancel()
 lines+= [l.strip() for l in proc.stdout.read().splitlines()]
 return code,lines,(time.time()-sent if sent else None),proc.stderr.read()
code,lines,took,err=run('write',signal.SIGTERM)
check('ends by itself after the terminate signal (%s s)'%(round(took,2) if took else '?'),code in (0,-15,143) and took is not None and took<10,(code,err[-300:]))
check('no Python error while ending','Traceback' not in err,err[-500:])
sess=json.loads(pathlib.Path('session.json').read_text())
check('the ending is recorded as clean',sess.get('clean') is True,sess)
db=sqlite3.connect(next(pathlib.Path('.').glob('*.db')))
draft=db.execute('select draft from rooms where temp=0 order by id limit 1').fetchone()[0];db.close()
check('the text typed a moment before the signal is in the database','typed just before the signal' in (draft or ''),repr(draft))
code,lines,_,err=run('check')
check('after reopening, the composer holds the full text',any(l.startswith('PASS restored') for l in lines),[l for l in lines if l.startswith(('PASS','FAIL'))])
ev=pathlib.Path('health.jsonl').read_text() if pathlib.Path('health.jsonl').exists() else ''
check('the next start does not count it as a crash','abnormal_end' not in ev,ev[-300:])
# a second signal while a quit question would be open must not hang: here nothing is unsaved, so just end again
code,lines,took,err=run('temp',signal.SIGTERM)
check('with a temporary chat open: ends cleanly again',took is not None and code in (0,-15,143) and json.loads(pathlib.Path('session.json').read_text()).get('clean') is True,(code,lines[-3:]))
db=sqlite3.connect(next(pathlib.Path('.').glob('*.db')))
check('the temporary chat and its text are gone from the database',db.execute('select count(*) from rooms where temp=1').fetchone()[0]==0 and not db.execute("select count(*) from rooms where draft like '%temporary chat%'").fetchone()[0],db.execute('select id,title,temp,draft from rooms').fetchall());db.close()
code,lines,took,err=run('busy',signal.SIGTERM)
check('while an answer is being written: ends cleanly',took is not None and code in (0,-15,143) and json.loads(pathlib.Path('session.json').read_text()).get('clean') is True,(code,lines[-3:],err[-300:]))
pid=int(pathlib.Path('engine.pid').read_text()) if pathlib.Path('engine.pid').exists() else 0
time.sleep(0.5)
def alive(n):
 try:os.kill(n,0);return True
 except OSError:return False
check('the engine process the app started is gone',pid and not alive(pid),pid)
db=sqlite3.connect(next(pathlib.Path('.').glob('*.db')))
row=db.execute("select question from turns order by id desc limit 1").fetchone();d=db.execute('select draft from rooms where id=1').fetchone()[0];db.close()
check('the question that was sent is kept, and so is the text typed during the answer',row and 'engine works' in row[0] and 'typed while the answer' in (d or ''),(row,d))
check('no network attempt',not pathlib.Path('network-attempt').exists())
print('PASS terminate signal' if not bad else 'FAIL terminate signal')
sys.exit(1 if bad else 0)
PY

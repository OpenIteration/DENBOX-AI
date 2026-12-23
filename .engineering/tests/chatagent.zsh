#!/bin/zsh
# Tasks for the agent started from the CHAT BOX, in the REAL window with the REAL helper (DENBOX Control) on the MADE-UP app Garden Notes.
# SIMULATED: the model. The agent's steps and the chat answer come from fixed scripts. Part "second" is killed in the middle of a task;
# part "third" reopens the app with no model at all. The helper has the macOS permissions of the program that starts this test.
set -eu
umask 077
cd "${0:A:h:h:h}"
D=$(mktemp -d "${TMPDIR:-/tmp}/DENBOXReview.XXXXXXXX")
echo "Synthetic profile $D"
mkdir "$D"/{fixtures,artifacts,hf-local,saved,appbox}
cp -R donate microphone browser control "$D/"
cp *.py q4run built.html Harbor.icns tests/* .engineering/tests/*.html "$D/"
ln -s "$PWD/build/runtime" "$D/denbox-runtime"
PY="$PWD/build/runtime/bin/python3"
OUT="${DENBOX_SHOTS:-}"
cd "$D"
touch gpu.lock
"$PY" -I stage.py
"$PY" -IB - "$OUT" <<'PY'
import contextlib,json,os,pathlib,runpy,shutil,signal,subprocess,sys,time
P=pathlib.Path;runpy.run_path('store.py')['Store']().setting('setup.done','1')
P('fakeapp.json').write_text(json.dumps(runpy.run_path('makeapp.py')['make']('appbox','fakeapp.swift')))
P('agentworker.py').write_text('''import json,re,sys
job=json.loads(sys.stdin.readline());task=job['task'].rsplit('Current task:',1)[-1]
def do(name,**a):
    print(json.dumps(dict(call=dict(name=name,args=a))),flush=True);return json.loads(sys.stdin.readline())['result']
def at(text,label):
    m=re.search(r'\\[(\\d+) [a-z ]+ "%s'%re.escape(label),text);return m[1] if m else '0'
r=do('use_app',app='Garden Notes')
if 'TIDY' in task:
    r=do('type_text',number=at(r,'Title'),text='Tulips');r=do('type_text',number=at(r,'Note'),text='Plant in October');r=do('press',number=at(r,'Show details'));do('press',number=at(r,'Add note'))
if 'LOOP' in task:
    for i in range(300):r=do('read_app');do('press',number=at(r,'Remind me'))
if 'DELETE' in task:
    do('press',number=at(r,'Delete all'));do('choose_menu',menu='Plants > Delete all');do('press_key',key='return')
print(json.dumps(dict(answer='Finished.')),flush=True)
''')
P('q4run').write_text('#!/bin/zsh\nexec ./denbox-runtime/bin/python3 -IB "$@"\n');os.chmod('q4run',0o755)
s=P('stageapp.py').read_text()
line=" m=hub.active() or {}\n";a="  m=hub.active() or {}\n";assert s.count(a)==1
b='   model=hub.active()\n';assert s.count(b)==1
P('stageapp-model.py').write_text(s.replace(a,"  m=dict(runtime='bundled',kind='vision',key='fixture');hub.TESTED['look']=lambda k,e:dict(state='passed',text='',again=False,can=dict(tools=True,controls=True))\n").replace(b,"   model=dict(runtime='omlx')\n"))
P('coordinator.py').write_text('import json,pathlib,time\ni,q,past=json.loads(input())\npathlib.Path("seen.jsonl").open("a").write(json.dumps([q,past])+chr(10));time.sleep(1.5 if "SLOW" in q else 0)\nprint(json.dumps(dict(answer="Made-up test answer.")),flush=True)\n')
bad=0
def check(name,ok,detail=''):
 global bad;print(('PASS ' if ok else 'FAIL ')+name+('' if ok else ' | '+str(detail)[:1200]),flush=True);bad+=not ok
log=P('appbox/app.log');acts=lambda:log.read_text().splitlines() if log.exists() else []
box=str(P('appbox').resolve());mine=lambda:[int(p) for p in subprocess.run(['pgrep','-f',box],capture_output=True,text=True).stdout.split()]
import sqlite3
def ask(sql):
 with contextlib.closing(sqlite3.connect('history.db')) as d:return d.execute(sql).fetchall()
try:
 for part,app in (('first','stageapp-model.py'),('second','stageapp-model.py'),('third','stageapp.py')):
  if part=='third':q=P('q4run');q.write_text('#!/bin/zsh\ntouch model-was-started\nexit 1\n')
  err=open('err.log','w');p=subprocess.Popen([sys.executable,'-IB',app,'chatagent.html',part],stdout=-1,stderr=err,text=True);line=None;out=[]
  import threading;alarm=threading.Timer(400,p.kill);alarm.start()
  for l in p.stdout:
   out.append(l)
   if l.startswith('INFO KILL'):p.kill();line='[]';break
   if l.startswith('INFO '):print(l[:900],end='',flush=True)
   if l.startswith('[['):line=l
  p.wait();alarm.cancel();check(part+': the page reported its result',bool(line),''.join(out)[-700:]+P('err.log').read_text()[-1200:])
  for name,ok,detail in json.loads(line or '[]'):check(part+': '+name,ok,detail)
  if part=='first':
   check('first: the app got the note, and no deletion',any('pressed Add note|Tulips|Plant in October' in l for l in acts()) and not any('Delete' in l for l in acts()),acts()[-8:])
   seen=[json.loads(l) for l in P('seen.jsonl').read_text().splitlines()];past=json.dumps(next(p for q,p in seen if q=='What did you do?'))
   check('first: the next normal message knows what the agent reported, marked as data','The agent did this in Mac apps' in past and 'Finished.' in past,past[-700:])
   check('first: the agent task never went to the chat model',not any('TIDY' in q for q,_ in seen),[q for q,_ in seen])
  elif part=='second':
   for _ in range(100):
    if not subprocess.run(['pgrep','-f',str(P('.').resolve())+'.*DENBOX Control'],capture_output=True).stdout:break
    time.sleep(.1)
   check('second: the app was killed during the task',ask("select count(*) from turns where kind='agent' and response is null")==[(1,)] and ask("select count(*) from agent_runs where state='running'")==[(1,)])
  else:
   check('third: no model was started',not P('model-was-started').exists())
   left={json.loads(s)['run'] for s, in ask("select stats from turns where kind='agent'")};runs={i for i, in ask('select id from agent_runs')}
   check('third: with the messages the task records went too',left==runs,(left,runs))
   check('third: and their action records',{int(f.stem) for f in P('agent-journal').glob('*.jsonl')}<=runs,list(P('agent-journal').glob('*')))
 here=str(P('.').resolve());check('no helper is left running',not subprocess.run(['pgrep','-f',here+'.*DENBOX Control'],capture_output=True).stdout)
finally:
 for p in mine():
  with contextlib.suppress(OSError):os.kill(p,signal.SIGTERM)
if sys.argv[1]:
 for f in P('.').glob('chat-*.png'):shutil.copy(f,sys.argv[1])
print(('PASS' if not bad else 'FAIL')+' agent tasks from the chat box');sys.exit(1 if bad else 0)
PY

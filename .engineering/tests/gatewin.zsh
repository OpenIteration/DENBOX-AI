#!/bin/zsh
# Computer mode in the REAL window with the REAL helper (DENBOX Control) on the MADE-UP app Garden Notes.
# SIMULATED: the model. Part "first" uses a script that asks for fixed steps; part "second" reopens the app with no model at all.
# The save panel is replaced by a fixed file. The helper has the macOS permissions of the program that starts this test.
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
import contextlib,json,os,pathlib,runpy,shutil,signal,subprocess,sys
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
if 'BADLY' in task:
    n=at(r,'Delete all')
    for call in (dict(name='press',args=dict(number=n,sure=True)),dict(name='press',args=dict(number=n),count=2),dict(name='press',args=dict(number=99999)),dict(name='press',args=dict(number=n))):
        print(json.dumps(dict(call=call)),flush=True)
        if not sys.stdin.readline():sys.exit()
if 'LOOP' in task:
    for i in range(300):r=do('read_app');do('press',number=at(r,'Remind me'))
if 'DELETE' in task:
    do('press',number=at(r,'Delete all'));do('choose_menu',menu='Plants > Delete all');do('press_key',key='return')
print(json.dumps(dict(answer='Finished.')),flush=True)
''')
P('q4run').write_text('#!/bin/zsh\nexec ./denbox-runtime/bin/python3 -IB "$@"\n');os.chmod('q4run',0o755)
s=P('stageapp.py').read_text()
line=" m=hub.active() or {}\n";a="  m=hub.active() or {}\n";assert s.count(a)==1
P('stageapp-model.py').write_text(s.replace(a,"  m=dict(runtime='bundled',kind='vision',key='fixture');hub.TESTED['look']=lambda k,e:dict(state='passed',text='',again=False,can=dict(tools=True,controls=True))\n"))
for f in ('stageapp.py','stageapp-model.py'):
 t=P(f).read_text();old="     panel=A.NSSavePanel.savePanel();panel.setNameFieldStringValue_('DENBOX actions.json')\n     if panel.runModal()==A.NSModalResponseOK:store.save_export(panel.URL().path(),text);return True\n"
 assert t.count(old)==1;P(f).write_text(t.replace(old,"     store.save_export('record.json',text);return True\n"))
bad=0
def check(name,ok,detail=''):
 global bad;print(('PASS ' if ok else 'FAIL ')+name+('' if ok else ' | '+str(detail)[:1200]),flush=True);bad+=not ok
log=P('appbox/app.log');acts=lambda:log.read_text().splitlines() if log.exists() else []
box=str(P('appbox').resolve());mine=lambda:[int(p) for p in subprocess.run(['pgrep','-f',box],capture_output=True,text=True).stdout.split()]
try:
 for part,app in (('first','stageapp-model.py'),('second','stageapp.py'),('third','stageapp.py')):
  had=len(acts())
  if part=='third':
   for p in mine():os.kill(p,signal.SIGTERM)
  if part=='second':q=P('q4run');q.write_text('#!/bin/zsh\ntouch model-was-started\nexit 1\n')
  r=subprocess.run([sys.executable,'-IB',app,'gatewin.html',part],timeout=400,capture_output=True,text=True)
  for l in r.stdout.splitlines():
   if l.startswith('INFO '):print(l[:600])
  line=next((l for l in r.stdout.splitlines() if l.startswith('[[')),None);check(part+': the page reported its result',bool(line),r.stdout[-500:]+r.stderr[-1200:])
  for name,ok,detail in json.loads(line or '[]'):check(part+': '+name,ok,detail)
  now=acts()[had:]
  if part=='first':
   check('first: the app got the note, and no deletion',any('pressed Add note|Tulips|Plant in October' in l for l in now) and not any('Delete' in l for l in now),now[-8:])
   v=json.loads(P('record.json').read_text()) if P('record.json').exists() else {};text=json.dumps(v)
   check('first: the exported record names the steps and their results and holds no typed text',len(v.get('tasks',[]))>=3 and 'Add note' in text and 'verified' in text and 'declined' in text and 'Plant in October' not in text,text[:600])
  elif part=='second':check('second: the steps after the one without effect were not done',not any('Add note' in l for l in now),now[-8:])
  else:
   check('third: the repeated steps reached the app, without a model process',any('pressed Add note|Tulips|Plant in October' in l for l in now) and not P('model-was-started').exists(),now[-8:])
   check('third: the record is erased',not list(P('agent-journal').glob('*')),list(P('agent-journal').glob('*')))
 here=str(P('.').resolve());check('no helper is left running',not subprocess.run(['pgrep','-f',here+'.*DENBOX Control'],capture_output=True).stdout)
finally:
 for p in mine():
  with contextlib.suppress(OSError):os.kill(p,signal.SIGTERM)
if sys.argv[1]:
 for f in P('.').glob('gate-*.png'):shutil.copy(f,sys.argv[1])
print(('PASS' if not bad else 'FAIL')+' gate in the window');sys.exit(1 if bad else 0)
PY

#!/bin/zsh
# Injected faults in the real window: damaged settings, a damaged history file, a full disk. Synthetic profile only.
# Usage: faultswin.zsh settings|garbage|cut|diskfull
set -eu
umask 077
MODE=${1:?mode}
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
# Stand-in engine: answers. No model.
import sys, json, time
sys.stdin.readline()
print(json.dumps({'stream': 'Made-up test '}), flush=True)
time.sleep(0.5)
print(json.dumps({'answer': 'Made-up test answer.'}), flush=True)
PY
"$PY" -IB - "$MODE" <<'PY'
import subprocess,sys,pathlib,json,sqlite3,hashlib,os
mode=sys.argv[1]
fixture=__import__('runpy').run_path('store.py')['Store'](); fixture.setting('setup.done','1')
db=fixture.db
before=None
if mode=='settings':
    db.execute("insert into turns(question,response,files,room,slot,active,attached) values('SEED-QUESTION','SEED-ANSWER','[]',1,1,1,'{not json')")
    pathlib.Path('drafts').mkdir(mode=0o700,exist_ok=True);pathlib.Path('drafts/kept.txt').write_text('kept')
    good=dict(id='k1',name='kept.txt',size=4,label='4 bytes',kind='text',sha256='0'*64,file='kept.txt',ext='.txt',mime='text/plain')
    db.execute("insert into staged values('k1',1,?,1)",(json.dumps(good),))
    db.execute("insert into staged values('bad',1,'{not json',2)")
    db.execute("insert into staged values('odd',1,'[1,2]',3)")
    for k,v in (('current','abc'),('lastturn','xyz'),('theme','<img src=x onerror="window.__ran=1">'),('size','huge'),('width','-5'),('accent',None),('density','\x00\x01'),('sort','"}]);window.__ran=2;//'),('send','')):
        db.execute('insert or replace into settings values(?,?)',(k,v))
if mode in('garbage','cut'):
    for n in range(30): db.execute("insert into turns(question,response,files,room,slot,active) values(?,?,'[]',1,?,1)",('OLD-QUESTION %d'%n,'OLD-ANSWER '*200,n+1))
db.commit();db.close()
h=pathlib.Path('history.db')
if mode=='garbage': h.write_bytes(bytes((7*n+3)%256 for n in range(16384)))
if mode=='cut':
    data=h.read_bytes();assert len(data)>40000,len(data);h.write_bytes(data[:len(data)//2-100])
if mode in('garbage','cut'): before=hashlib.sha256(h.read_bytes()).hexdigest()
if mode in('garbage','cut'):
    # The owner of a damaged history already has a model chosen: a small synthetic one stands in for it.
    K='fixture__Fault@aaaaaaaaaaaa';root=pathlib.Path('models');folder=root/K;folder.mkdir(parents=True)
    w=bytes(4096);c=b'{"model_type":"fixture"}';(folder/'model.safetensors').write_bytes(w);(folder/'config.json').write_bytes(c)
    row=dict(repo='fixture/Fault',commit='a'*40,path=str(folder.resolve()),runtime='bundled',kind='text',state='READY',size=len(w),
             files=[dict(name='model.safetensors',size=len(w),sha256=hashlib.sha256(w).hexdigest()),dict(name='config.json',size=len(c),sha256=hashlib.sha256(c).hexdigest())])
    (root/'registry.json').write_text(json.dumps({K:row}))
    pathlib.Path('active-model.json').write_text(json.dumps(dict(key=K,runtime='bundled',path=row['path'],kind='text',repo=row['repo'],commit=row['commit'])))
p=pathlib.Path('stageapp.py');s=p.read_text()
needle="downloads={};download_gate="
assert s.count(needle)==1 and s.count('   model=hub.active()')==1
s=s.replace(needle,"""def prevent_network(event,args):
 if event in ('socket.connect','socket.getaddrinfo'):
  open('network-attempt','a').write(repr(args)[:200]+'\\n')
  raise AssertionError('Unexpected network request')
sys.addaudithook(prevent_network)
"""+needle)
s=s.replace('   model=hub.active()', "   model=dict(runtime='bundled',key=%r)"%(K if mode in('garbage','cut') else 'fixture'))   # the model the page shows: nothing is asked of another one
if mode=='diskfull':
    # The disk is never filled. The three places that save raise the errors a full disk gives, for marked inputs only.
    opened="store,set_aside=runpy.run_path('store.py')['opened']()\n"
    assert s.count(opened)==1
    s=s.replace(opened,opened+"""_submit,_setting,_stage=store.submit,store.setting,attachments.stage
def full_submit(text,*a,**k):
 if 'DISKFULL' in text:raise sqlite3.OperationalError('database or disk is full')
 return _submit(text,*a,**k)
def full_setting(k,v):
 if k=='pace':raise sqlite3.OperationalError('database or disk is full')
 return _setting(k,v)
def full_stage(source,name):
 if name.startswith('full-'):raise OSError(28,'No space left on device')
 return _stage(source,name)
store.submit,store.setting,attachments.stage=full_submit,full_setting,full_stage
""")
p.write_text(s)
r=subprocess.run([sys.executable,'-IB','stageapp.py','faultswin.html',mode],timeout=150,capture_output=True,text=True)
line=next((l for l in r.stdout.splitlines() if l.startswith('[[')),None)
for l in r.stdout.splitlines():
 if 'INFO ' in l:print(l[l.index('INFO '):][:600])
bad=0
def check(name,ok,detail=''):
 global bad;print(('PASS ' if ok else 'FAIL ')+name+('' if ok else ' | '+str(detail)[:900]));bad+=not ok
if not line: print('FAIL no result',r.stdout[-1200:],r.stderr[-1800:]);sys.exit(1)
result=json.loads(line)
for name,ok,detail in result:
 if name!='aside':check(name,ok,detail)
check('no page error was reported',not any('Error' in l and not l.startswith('[[') and 'INFO' not in l for l in r.stdout.splitlines()),[l for l in r.stdout.splitlines() if 'Error' in l][:3])
if mode in('garbage','cut'):
 name=next((d for n,o,d in result if n=='aside'),'')
 kept=pathlib.Path(name) if name else None
 check('the damaged file is kept byte for byte under the name shown',bool(kept) and kept.is_file() and hashlib.sha256(kept.read_bytes()).hexdigest()==before,name)
 d=sqlite3.connect('file:history.db?mode=ro',uri=True)
 asked=[q for (q,) in d.execute('select question from turns order by id')]
 check('the new history is a sound database holding the new message, and what could be read',d.execute('pragma quick_check').fetchone()[0]=='ok' and asked[-1:]==['NEW-HISTORY message'] and (len(asked)>5 if mode=='cut' else len(asked)==1),len(asked))
 d.close()
 again=__import__('runpy').run_path('store.py')['opened']()
 d=sqlite3.connect('file:history.db?mode=ro',uri=True);check('setup is not asked for again: a model was already chosen',d.execute("select v from settings where k='setup.done'").fetchone()==('1',));d.close()
 check('opening again keeps the new history and sets nothing else aside',again[1] is None and len(list(pathlib.Path('.').glob('history.damaged-*.db')))==1);again[0].db.close()
 H=__import__('runpy').run_path('health.py')['database']()
 print('INFO diagnostics:',json.dumps(H)[:400])
 check('Diagnostics names the file that was set aside',name in json.dumps(H),H)
if mode=='settings':
 d=sqlite3.connect('file:history.db?mode=ro',uri=True);prefs=dict(d.execute('select k,v from settings'))
 check('the damaged settings were repaired by use: current chat is a number, theme is Dark',prefs.get('current','').isdigit() and prefs.get('theme')=='Dark',{k:prefs.get(k) for k in('current','theme','lastturn')})
 check('the old message is still stored',d.execute("select count(*) from turns where question='SEED-QUESTION'").fetchone()[0]==1);d.close()
if mode=='diskfull':
 d=sqlite3.connect('file:history.db?mode=ro',uri=True)
 qs=[q for (q,) in d.execute('select question from turns')]
 check('stored: only the message sent after space was freed',qs==['SPACE-FREED the same message'],qs)
 check('stored: the setting that could not be saved is absent',d.execute("select count(*) from settings where k='pace'").fetchone()[0]==0);d.close()
 left=[f.name for f in pathlib.Path('drafts').glob('*')] if pathlib.Path('drafts').exists() else []
 check('nothing left behind in the drafts folder',not left,left)
check('no network attempt',not pathlib.Path('network-attempt').exists(),pathlib.Path('network-attempt').read_text() if pathlib.Path('network-attempt').exists() else '')
print(('PASS' if not bad else 'FAIL')+' injected fault: '+mode)
sys.exit(1 if bad else 0)
PY

#!/bin/zsh
# “Do the rest” from its tab to Undo in the REAL app (release.py's twin, page, helper) with a REAL model, eight real PDFs, and the REAL TextEdit, which is started hidden to read the index.
# The window of DENBOX is transparent and TextEdit stays hidden, so nothing is seen. If TextEdit is open already, the test does not run: it belongs to the owner then.
# Changed for the test: the file panel gives the made-up files, and TextEdit is opened hidden.        Usage: restwin.zsh <folder of Qwen3-VL-4B-Instruct-4bit> [folder for pictures]
set -eu
umask 077
cd "${0:A:h:h:h}"
MODEL="${1:A}"; OUT="${2:-}"
D=$(mktemp -d "${TMPDIR:-/tmp}/DENBOXReview.XXXXXXXX")
trap 'rm -rf "$D"' EXIT
mkdir "$D"/{fixtures,artifacts,hf-local,saved,appbox,models}
cp -R donate microphone browser control "$D/"
cp *.py *.json q4run built.html Harbor.icns tests/*.py .engineering/tests/restwin.html "$D/"
rm -f "$D/active-model.json"
ln -s "$PWD/build/runtime" "$D/denbox-runtime"
PY="$PWD/build/runtime/bin/python3"; ROOT="$PWD"
cd "$D"
touch gpu.lock
"$PY" -I stage.py
DENBOX_NO_KEYCHAIN=1 "$PY" -IB - "$OUT" "$MODEL" "$ROOT" <<'PY'
import csv,io,json,os,pathlib,runpy,shutil,sqlite3,subprocess,sys,threading,time
sys.path.insert(0,os.getcwd());P=pathlib.Path;out,model=sys.argv[1:3];bad=0
def edits():return [int(l) for l in subprocess.run(['pgrep','-x','TextEdit'],capture_output=True,text=True).stdout.split()]
if edits():raise SystemExit('BLOCKED: TextEdit is open and is left alone')
runpy.run_path('store.py')['Store']().setting('setup.done','1')
commit=next(r['revision'].split()[1] for r in json.load(open('tested.json'))['rows'] if r['probe']=='commands-1');K='mlx-community__Qwen3-VL-4B-Instruct-4bit@'+commit[:12]
row=dict(repo='mlx-community/Qwen3-VL-4B-Instruct-4bit',commit=commit,path=model,runtime='bundled',kind='vision',state='READY',installed=time.time(),license='apache-2.0',size=sum(f.stat().st_size for f in P(model).iterdir()))
P('models/registry.json').write_text(json.dumps({K:row}));P('active-model.json').write_text(json.dumps(dict(key=K,runtime='bundled',path=model,kind='vision',repo=row['repo'],commit=commit)))
T=runpy.run_path(sys.argv[3]+'/tests/test_rest.py');box=P('receipts').resolve();box.mkdir()
for name,*r in T['DEMO']:(box/(name+'.pdf')).write_bytes(T['receipt'](*r))
files=[str(box/(d[0]+'.pdf')) for d in T['DEMO']];before={p.name:p.read_bytes() for p in box.iterdir()}
P('restwin.html').write_text('<script>window.PICKS='+json.dumps(files)+'</script>'+P('restwin.html').read_text())
s=P('stageapp.py').read_text()
def swap(a,b,n=1):
 global s
 assert s.count(a)==n,(a,s.count(a));s=s.replace(a,b)
swap('marked();window.orderBack_(None)','window.setAlphaValue_(0);window.setIgnoresMouseEvents_(True);window.orderBack_(None)',2);swap('app.setActivationPolicy_(0)','app.setActivationPolicy_(1)')
swap('c.setActivates_(False);c.setAddsToRecentItems_(False)',"c.setActivates_(False);c.setAddsToRecentItems_(False);c.setHides_(True);c.setArguments_(['-ApplePersistenceIgnoreState','YES'])")
swap("   if x.get('fsmonitor')","   if x.get('edit'):\n    o=pathlib.Path('receipts/Named copies');print('MADE',json.dumps({p.name:p.read_bytes().hex() for p in o.iterdir()}),flush=True);(o/'2026-04-06 — Cedar — 207.pdf').write_bytes(b'my own remarks')\n   if x.get('fsmonitor')")
P('stageapp.py').write_text(s)
def check(name,ok,detail=''):
 global bad;print(('PASS ' if ok else 'FAIL ')+name+('' if ok else ' | '+str(detail)[:1500]),flush=True);bad+=not ok
err=open('err.log','w');line=made=None;said=[]
p=subprocess.Popen([sys.executable,'-IB','stageapp.py','restwin.html','all'],stdout=-1,stderr=err,text=True);alarm=threading.Timer(95,p.kill);alarm.start()
try:
 for l in p.stdout:
  if l.startswith('MADE '):made={k:bytes.fromhex(v) for k,v in json.loads(l[5:]).items()};continue
  said.append(l)
  if l.startswith('INFO '):print(l[:600],end='',flush=True)
  if l.startswith('[['):line=l
 p.wait();check('the page reported its result',bool(line),''.join(said)[-900:]+P('err.log').read_text()[-1500:])
 for name,ok,detail in json.loads(line or '[]'):check(name,ok,detail)
 want={'2026-04-02 — Maple — 104.pdf':0,'2026-04-06 — Cedar — 207.pdf':1,'2026-04-09 — Birch — 310.pdf':2,'2026-04-12 — Oak — 512.pdf':5,'Elm — client copy.pdf':6,'2026-04-22 — Ash — 714.pdf':7};made=made or {}
 check('each copy holds the bytes of its original',{k:v for k,v in made.items() if k!='Index.csv'}=={k:before[P(files[n]).name] for k,n in want.items()},list(made));rows=list(csv.reader(io.StringIO(made.get('Index.csv',b'').decode('utf-8-sig'))));check('the index lists all eight files',len(rows)==9 and {r[0] for r in rows[1:]}==set(before),rows[:3])
 check('the originals are untouched',{x.name:x.read_bytes() for x in box.iterdir() if x.is_file()}==before);o=box/'Named copies';check('after Undo only the edited copy is there',o.exists() and [x.name for x in o.iterdir()]==['2026-04-06 — Cedar — 207.pdf'] and next(o.iterdir()).read_bytes()==b'my own remarks',list(o.iterdir()) if o.exists() else 'gone')
 kept=[f for f in P('rest').rglob('*') if f.is_file()];rule=[f for f in kept if f.parent!=P('rest')];check('the remembered rule holds no value of a real file, and the records are only for the owner',rule and not any(w.encode() in f.read_bytes() for f in rule for w in ('Maple','Cedar','Birch','Oak','Elm','Ash','receipts')) and all(f.stat().st_mode&0o77==0 for f in kept if f not in rule),kept);check('the model of the app is the one it was',json.load(open('active-model.json'))['key']==K)
finally:
 alarm.cancel();p.poll() is None and p.kill()
 for n in edits():os.kill(n,15)
time.sleep(1);check('TextEdit is closed again and no helper is left',not edits() and not subprocess.run(['pgrep','-f',str(P('.').resolve())+'.*DENBOX Control'],capture_output=True).stdout)
if out:
 P(out).mkdir(parents=True,exist_ok=True)
 for f in P('.').glob('restwin-*.png'):shutil.copy(f,out)
print(('PASS' if not bad else 'FAIL')+' Do the rest in the real app with a real model and the real TextEdit');sys.exit(1 if bad else 0)
PY

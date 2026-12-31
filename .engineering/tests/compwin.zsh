#!/bin/zsh
# A task in an app, from an ordinary message to its result, in the REAL app (release.py's twin, page, helper) with a REAL model, on the MADE-UP app Comp Trial.
# Both windows are transparent, so nothing is seen. The helper has the macOS permissions of the program that starts this test. Changed for the test: the app's list of open
# apps also names Comp Trial, which has no icon in the Dock.        Usage: compwin.zsh <folder of Qwen3-VL-4B-Instruct-4bit> [folder for pictures]
set -eu
umask 077
cd "${0:A:h:h:h}"
MODEL="${1:A}"; OUT="${2:-}"
D=$(mktemp -d "${TMPDIR:-/tmp}/DENBOXReview.XXXXXXXX")
trap 'rm -rf "$D"' EXIT
mkdir "$D"/{fixtures,artifacts,hf-local,saved,appbox,models}
cp -R donate microphone browser control "$D/"
cp *.py *.json q4run built.html Harbor.icns tests/*.py .engineering/tests/compwin.html "$D/"
rm -f "$D/active-model.json"
ln -s "$PWD/build/runtime" "$D/denbox-runtime"
PY="$PWD/build/runtime/bin/python3"; SRC="$PWD/tests/compapp.swift"
cd "$D"
touch gpu.lock
"$PY" -I stage.py
DENBOX_NO_KEYCHAIN=1 "$PY" -IB - "$OUT" "$MODEL" "$SRC" <<'PY'
import json,os,pathlib,plistlib,runpy,secrets,shutil,sqlite3,subprocess,sys,threading,time
P=pathlib.Path;out,model,src=sys.argv[1:4]
runpy.run_path('store.py')['Store']().setting('setup.done','1')
commit=next(r['revision'].split()[1] for r in json.load(open('tested.json'))['rows'] if r['probe']=='commands-1');K='mlx-community__Qwen3-VL-4B-Instruct-4bit@'+commit[:12]
row=dict(repo='mlx-community/Qwen3-VL-4B-Instruct-4bit',commit=commit,path=model,runtime='bundled',kind='vision',state='READY',installed=time.time(),license='apache-2.0',size=sum(f.stat().st_size for f in P(model).iterdir()))
P('models/registry.json').write_text(json.dumps({K:row}));P('active-model.json').write_text(json.dumps(dict(key=K,runtime='bundled',path=model,kind='vision',repo=row['repo'],commit=commit)))
app=P('appbox').resolve()/'Comp Trial.app';(app/'Contents/MacOS').mkdir(parents=True);bundle='example.comp.trial.r'+secrets.token_hex(4)
(app/'Contents/Info.plist').write_bytes(plistlib.dumps(dict(CFBundleExecutable='Comp Trial',CFBundleIdentifier=bundle,CFBundleName='Comp Trial',CFBundlePackageType='APPL',LSMinimumSystemVersion='14.0')))
subprocess.run(['swiftc','-swift-version','5',src,'-o',app/'Contents/MacOS/Comp Trial'],check=True,stderr=subprocess.DEVNULL);subprocess.run(['codesign','--force','--sign','-',app],check=True,capture_output=True)
s=P('stageapp.py').read_text()
def swap(a,b,n=1):
 global s
 assert s.count(a)==n,(a,s.count(a));s=s.replace(a,b)
swap('marked();window.orderBack_(None)','window.setAlphaValue_(0);window.setIgnoresMouseEvents_(True);window.orderBack_(None)',2);swap('app.setActivationPolicy_(0)','app.setActivationPolicy_(1)');swap(' if p.activationPolicy()==0]',' if p.activationPolicy()==0 or p.localizedName()=="Comp Trial"]')
P('stageapp.py').write_text(s)
log=P('app.log');bad=0
def check(name,ok,detail=''):
 global bad;print(('PASS ' if ok else 'FAIL ')+name+('' if ok else ' | '+str(detail)[:1500]),flush=True);bad+=not ok
made=subprocess.Popen([app/'Contents/MacOS/Comp Trial',str(log.resolve())]);time.sleep(1);err=open('err.log','w');line=None;said=[]
p=subprocess.Popen([sys.executable,'-IB','stageapp.py','compwin.html','all'],stdout=-1,stderr=err,text=True);alarm=threading.Timer(85,p.kill);alarm.start()
try:
 for l in p.stdout:
  said.append(l)
  if l.startswith('INFO '):print(l[:900],end='',flush=True)
  if l.startswith('[['):line=l
 p.wait();check('the page reported its result',bool(line),''.join(said)[-900:]+P('err.log').read_text()[-1200:])
 for name,ok,detail in json.loads(line or '[]'):check(name,ok,detail)
 did=log.read_text().splitlines() if log.exists() else [];check('the other app got exactly the keys of the plan, once',did==['key 2','key 4','key Multiply','key 7','key Equals','result 168'],did)
 d=sqlite3.connect('history.db');check('no chat message holds the readings of the window',not d.execute("select count(*) from turns where question like '%Main display%' or response like '%Main display%'").fetchone()[0]);d.close()
 check('the model of the app is the one it was',json.load(open('active-model.json'))['key']==K)
finally:
 alarm.cancel();made.kill();p.poll() is None and p.kill()
time.sleep(.5);check('no helper is left running',not subprocess.run(['pgrep','-f',str(P('.').resolve())+'.*DENBOX Control'],capture_output=True).stdout)
if bad:print(P('err.log').read_text()[-2500:])
if out:
 P(out).mkdir(parents=True,exist_ok=True)
 for f in P('.').glob('compwin-*.png'):shutil.copy(f,out)
print(('PASS' if not bad else 'FAIL')+' a task in an app from an ordinary message, in the real app with a real model');sys.exit(1 if bad else 0)
PY

#!/bin/zsh
# Many turns in one chat in the real window with a stand-in engine: short questions, a small attachment on some, and
# Stop in the middle of a long answer on every fifth. The same page drives the real-model soak (real/realsoak.zsh).
set -eu
umask 077
ROUNDS=${1:-40}
cd "${0:A:h:h:h}"
D=$(mktemp -d "${TMPDIR:-/tmp}/DENBOXReview.XXXXXXXX")
echo "Synthetic profile $D"
mkdir "$D"/{fixtures,artifacts,hf-local}
cp -R donate microphone browser control "$D/"
cp *.py q4run built.html Harbor.icns tests/* .engineering/tests/real/realsoak.html "$D/"
ln -s "$PWD/build/runtime" "$D/denbox-runtime"
PY="$PWD/build/runtime/bin/python3"
cd "$D"
touch gpu.lock
"$PY" -I stage.py
cat > coordinator.py <<'PY'
import sys, json, time, os, re
request=json.loads(sys.stdin.readline())
question=request[1];attached=json.loads(os.environ.get('HARBOR_ATTACH') or '[]')
if 'dredged' in question:
    text=''
    for n in range(400):
        text+='Dredging keeps the channel deep enough for ships. ';print(json.dumps({'stream':text}),flush=True);time.sleep(0.05)
    print(json.dumps({'answer':text}),flush=True)
elif attached:
    words=open(attached[0]['path']).read();print(json.dumps({'answer':re.search(r'crate number is (\d+)',words).group(1)}),flush=True)
else:
    print(json.dumps({'answer':str(int(re.search(r'What is (\d+) plus 1',question).group(1))+1)}),flush=True)
PY
"$PY" -IB - "$ROUNDS" <<'PY'
import pathlib,sqlite3,sys,subprocess,json
rounds=sys.argv[1]
import runpy; fixture=runpy.run_path('store.py')['Store'](); fixture.setting('setup.done','1'); fixture.db.close()
p=pathlib.Path('stageapp.py');s=p.read_text()
assert s.count('   model=hub.active()')==1
p.write_text(s.replace('   model=hub.active()', "   model=dict(runtime='bundled',key='fixture')"))
try:r=subprocess.run([sys.executable,'-IB','stageapp.py','realsoak.html',rounds+',150'],timeout=30+int(rounds)*4,capture_output=True,text=True);out,err=r.stdout,r.stderr
except subprocess.TimeoutExpired as e:out,err=(e.stdout or b'').decode(),(e.stderr or b'').decode();print('FAIL the window stopped responding; last line: '+(out.strip().splitlines() or ['none'])[-1][:200])
line=next((l for l in out.splitlines() if l.startswith('[[')),None)
for l in out.splitlines():
    if l.startswith('INFO '):print(l[:400])
bad=0
def check(name,ok,detail=''):
    global bad;print(('PASS ' if ok else 'FAIL ')+name+('' if ok else ' | '+str(detail)[:700]));bad+=not ok
check('the page reported its result',bool(line),err[-900:])
for name,ok,detail in json.loads(line or '[]'):check(name,ok,detail)
d=sqlite3.connect('file:history.db?mode=ro',uri=True)
n,stopped=d.execute("select count(*),sum(response like '%Stopped before this answer was finished%') from turns").fetchone();d.close()
check('every turn is stored (%s turns, %s stopped)'%(n,stopped),n==int(rounds) and stopped==int(rounds)//5,(n,stopped))
print(('PASS' if not bad else 'FAIL')+' many turns in one chat: %s rounds'%rounds)
sys.exit(1 if bad else 0)
PY

#!/bin/zsh
# The window never shows a 'Files: [...]' line the model copies at the end of an answer, while writing or after Stop.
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
import sys, json, time, os
json.loads(sys.stdin.readline())
base='Total is 318.'
tail='\nFiles: ["invoice.pdf"]'
for n in range(len(tail)+1):
    print(json.dumps({'stream':base+tail[:n]}),flush=True);time.sleep(0.06)
if os.getenv('HARBOR_VARY'):
    print(json.dumps({'answer':'Second total is 25.'+tail}),flush=True)
else:
    time.sleep(12)
PY
"$PY" -IB - <<'PY'
import pathlib,sqlite3,sys,subprocess
import runpy; fixture=runpy.run_path('store.py')['Store'](); fixture.setting('setup.done','1'); fixture.db.close()
p=pathlib.Path('stageapp.py')
s=p.read_text()
assert s.count('   model=hub.active()')==1
p.write_text(s.replace('   model=hub.active()', "   model=dict(runtime='bundled',key='fixture')"))
r=subprocess.run([sys.executable,'-IB','stageapp.py','fileslinewin.html','files'],timeout=30,capture_output=True,text=True)
print(r.stdout,r.stderr[-500:])
assert r.returncode==0 and 'PASS files line hidden' in r.stdout.splitlines()
db=sqlite3.connect('history.db')
rows=db.execute('select response,partial from turns order by id').fetchall()
print(rows)
assert rows==[('Total is 318.\n\n*Stopped before this answer was finished.*',None),('Second total is 25.',None)], rows
print('PASS stored answers clean')
PY

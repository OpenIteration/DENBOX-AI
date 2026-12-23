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
# Stand-in engine: answers after a pause long enough for the test to kill it. No model.
# The project's test asks for the word "lantern"; the stand-in supplies it, so that check shows the recovery state only.
import sys, json, time
sys.stdin.readline()
print(json.dumps({'stream': 'Made-up test '}), flush=True)
time.sleep(4)
print(json.dumps({'answer': 'Made-up test answer: lantern.'}), flush=True)
PY
"$PY" -IB - <<'PY'
# The project's own diagnostics window test (tests/health.html, three launches with injected crashes),
# run offline on a synthetic profile with a stand-in engine. A private marker is planted in a chat first.
import subprocess,sys,pathlib,runpy
st=runpy.run_path('store.py')['Store']();st.setting('setup.done','1')
st.db.execute("insert into rooms(id,title) values(2,'PRIVATE-MARKER-7731 title')")
st.db.execute("insert into turns(room,question,response,files) values(2,'PRIVATE-MARKER-7731 my question','PRIVATE-MARKER-7731 the answer','[]')");st.db.commit();st.db.close()
p=pathlib.Path('stageapp.py');s=p.read_text()
needle="downloads={};download_gate="
assert s.count(needle)==1 and s.count('   model=hub.active()')==1
s=s.replace(needle,"""def prevent_network(event,args):
 if event in ('socket.connect','socket.getaddrinfo'):
  pathlib.Path('network-attempt').touch()
  raise AssertionError('Unexpected network request')
sys.addaudithook(prevent_network)
"""+needle)
p.write_text(s.replace('   model=hub.active()', "   model=dict(runtime='bundled',key='fixture')"))
r=subprocess.run([sys.executable,'-IB','verify_health.py'],capture_output=True,text=True,timeout=600)
print(r.stdout[-6000:],r.stderr[-800:])
bad=r.returncode!=0
rep=pathlib.Path('report.txt').read_text() if pathlib.Path('report.txt').exists() else ''
log=pathlib.Path('health.jsonl').read_text() if pathlib.Path('health.jsonl').exists() else ''
for name,ok in [('the saved report holds no chat text','PRIVATE-MARKER' not in rep and len(rep)>200),('the event history holds no chat text','PRIVATE-MARKER' not in log and 'Say hello' not in log),('no network attempt',not pathlib.Path('network-attempt').exists())]:
 print(('PASS ' if ok else 'FAIL ')+name);bad|=not ok
print('PASS diagnostics window offline' if not bad else 'FAIL diagnostics window offline')
sys.exit(1 if bad else 0)
PY

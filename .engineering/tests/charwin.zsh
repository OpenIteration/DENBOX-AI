#!/bin/zsh
# Characters in the real window with a stand-in for the model that answers with the instructions it was given.
# Made-up chats in a throwaway folder; no network; speech goes into files. DENBOX_RT: runtime folder with bin/python3.
set -eu
umask 077
cd "${0:A:h:h:h}"
RT="${DENBOX_RT:-$PWD/build/runtime}"; PY="$RT/bin/python3"
D=$(mktemp -d "${TMPDIR:-/tmp}/DENBOXReview.XXXXXXXX")
echo "Synthetic profile $D"
mkdir "$D"/{fixtures,artifacts,hf-local}
cp -R donate microphone browser control "$D/"
cp *.py q4run built.html Harbor.icns tests/* .engineering/tests/*.html "$D/"
ln -s "$RT" "$D/denbox-runtime"
cd "$D"; touch gpu.lock
"$PY" -I stage.py
cat > coordinator.py <<'PY'
import sys, json, os
q = json.loads(sys.stdin.readline())[1]
print(json.dumps({'answer': 'Could not finish this one.' if 'fail' in q else 'Instructions: ' + os.environ.get('HARBOR_INSTRUCTIONS', '')}), flush=True)
PY
"$PY" -IB - <<'PY'
import subprocess, sys, pathlib, runpy, json
fixture = runpy.run_path('store.py')['Store'](); fixture.setting('setup.done', '1'); fixture.db.close()
p = pathlib.Path('stageapp.py'); s = p.read_text()
needle = 'downloads={};download_gate='
behind = 'window.orderBack_(None)'   # stage.py keeps the window behind the owner's. A covered page gets no pictures, and this test counts movements, so WebKit is told not to look whether it is covered
assert behind in s
assert s.count(needle) == 1 and s.count('   model=hub.active()') == 1 and s.count("  if action=='harness':\n") == 1
s = s.replace(behind, 'view._setWindowOcclusionDetectionEnabled_(False);' + behind).replace(needle, """def prevent_network(event,args):
 if event in ('socket.connect','socket.getaddrinfo'):
  pathlib.Path('network-attempt').touch()
  raise AssertionError('Unexpected network request')
sys.addaudithook(prevent_network)
""" + needle).replace('   model=hub.active()', "   model=dict(runtime='bundled',key='fixture')")
s = s.replace("  if action=='harness':\n", "  if action=='charprobe':\n   if x.get('seen'):print('PROBE',x['k'],x['v'],int(window.level()),bool(tray),flush=True)\n   return\n  if action=='harness':\n")
p.write_text(s)
r = subprocess.run([sys.executable, '-IB', 'stageapp.py', 'charwin.html', ''], timeout=90, capture_output=True, text=True)
lines = r.stdout.splitlines(); bad = 0
result = next((l for l in lines if l.startswith('[[')), None)
if not result: print(r.stdout[-1500:], r.stderr[-1500:]); sys.exit(1)
rows = json.loads(result); seen = [l for l in lines if l.startswith('PROBE')]
rows.append(['on top and menu bar follow their settings', seen == ['PROBE top On 3 False', 'PROBE top Off 0 False', 'PROBE menubar On 0 True', 'PROBE menubar Off 0 False'], seen])
rows.append(['one answer was read aloud, into a file', len(list(pathlib.Path('.').glob('spoken-*.aiff'))) == 1, ''])
rows.append(['no network', not pathlib.Path('network-attempt').exists(), ''])
rows.append(['no error on the Python side', 'Traceback' not in r.stderr, r.stderr[-900:]])
for l in lines:
    if l != result and not l.startswith(('PROBE', 'snapshot')): print('PAGE', l[:300])
for name, ok, detail in rows: print(('ok   ' if ok else 'FAIL ') + name, '' if ok else '| %s' % str(detail)[:900]); bad += not ok
print('PASS characters window' if not bad else '%d FAILED' % bad); sys.exit(bool(bad))
PY

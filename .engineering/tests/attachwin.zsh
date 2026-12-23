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
# Stand-in engine: records exactly what it was asked, then answers. No model.
import sys, json, time, pathlib
req = sys.stdin.readline()
log = pathlib.Path('engine-requests.jsonl')
import os
att = json.loads(os.environ.get('HARBOR_ATTACH') or '[]')   # how the app hands attachments to the engine
for a in att:
    f = pathlib.Path(a['path']); a['exists'] = f.is_file(); a['head'] = f.read_bytes()[:80].decode('latin-1') if a['exists'] else ''
with log.open('a') as f: f.write(json.dumps({'request': json.loads(req), 'attached': att}) + '\n')
print(json.dumps({'stream': 'Made-up test '}), flush=True)
time.sleep(0.8)
print(json.dumps({'answer': 'Made-up test answer.'}), flush=True)
PY
"$PY" -IB - <<'PY'
import subprocess,sys,pathlib,json
fixture=__import__('runpy').run_path('store.py')['Store'](); fixture.setting('setup.done','1'); fixture.db.close()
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
r=subprocess.run([sys.executable,'-IB','stageapp.py','attachwin.html',''],timeout=150,capture_output=True,text=True)
line=next((l for l in r.stdout.splitlines() if l.startswith('[[')),None)
bad=0
if not line: print('FAIL no result',r.stdout[-800:],r.stderr[-800:]);sys.exit(1)
for name,ok,detail in json.loads(line):
 print(('PASS ' if ok else 'FAIL ')+name+('' if ok else ' | '+detail));bad+=not ok
# what the engine was really asked: one request per Send, text and attachments together, nothing before Send
reqs=[json.loads(l) for l in pathlib.Path('engine-requests.jsonl').read_text().splitlines()] if pathlib.Path('engine-requests.jsonl').exists() else []
flat=[json.dumps(q) for q in reqs]
def check(name,ok,detail=''):
 global bad;print(('PASS ' if ok else 'FAIL ')+name+('' if ok else ' | '+str(detail)[:600]));bad+=not ok
check('engine: exactly two requests, one per Send',len(reqs)==2,len(reqs))
if len(reqs)==2:
 check('engine: first request holds the typed text and both kept files, not the removed one','JUNIPER-QUESTION' in json.dumps(reqs[0]['request']) and sorted(a['name'] for a in reqs[0]['attached'])==['note-a.txt','sign.png'] and all(a['exists'] for a in reqs[0]['attached']),flat[0])
 check('engine: the files handed over hold the real contents (text, and a PNG or JPEG picture)',any('meeting room is called Juniper' in a['head'] for a in reqs[0]['attached']) and any(a['head'][:4] in ('\x89PNG','\xff\xd8\xff\xe0','\xff\xd8\xff\xe1','\xff\xd8\xff\xdb') for a in reqs[0]['attached']),flat[0])
 check('engine: the removed and the refused file were never handed over','removed.txt' not in flat[0]+flat[1] and 'fake.png' not in flat[0]+flat[1] and 'should never be sent' not in flat[0]+flat[1],flat[0])
 check('engine: second request is the attachment-only message',[a['name'] for a in reqs[1]['attached']]==['only.txt'] and 'attachment-only body' in reqs[1]['attached'][0]['head'],flat[1])
check('no network attempt',not pathlib.Path('network-attempt').exists())
sys.exit(1 if bad else 0)
PY

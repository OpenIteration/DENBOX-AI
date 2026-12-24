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
# PDF attachments in the real window with a stand-in engine: a PDF plus a question travel as one message,
# a damaged and a password-protected PDF are handled without losing the typed text, and files stay with their chat.
import subprocess,sys,pathlib,json,base64,io
def pdf(text):
    objs=[b'<< /Type /Catalog /Pages 2 0 R >>',b'<< /Type /Pages /Kids [3 0 R] /Count 1 >>',
          b'<< /Type /Page /Parent 2 0 R /MediaBox [0 0 400 200] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>',None,
          b'<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>']
    s=b'BT /F1 14 Tf 30 120 Td (%s) Tj ET'%text.encode();objs[3]=b'<< /Length %d >>\nstream\n%s\nendstream'%(len(s),s)
    out=b'%PDF-1.4\n';offs=[]
    for n,o in enumerate(objs,1):offs.append(len(out));out+=b'%d 0 obj\n%s\nendobj\n'%(n,o)
    x=len(out);out+=b'xref\n0 6\n0000000000 65535 f \n'+b''.join(b'%010d 00000 n \n'%o for o in offs)+b'trailer\n<< /Size 6 /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n'%x
    return out
good=pdf('Synthetic invoice 4471: the total due is 318 units.')
from pypdf import PdfReader,PdfWriter
assert 'total due is 318' in PdfReader(io.BytesIO(good)).pages[0].extract_text()
w=PdfWriter(clone_from=PdfReader(io.BytesIO(pdf('LOCKED-CONTENT must not appear'))));w.encrypt('synthetic-fixture-password');b=io.BytesIO();w.write(b);locked=b.getvalue()
damaged=good[:120]+b'\x00garbage'*20
arg=json.dumps({k:base64.b64encode(v).decode() for k,v in dict(good=good,locked=locked,damaged=damaged).items()})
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
r=subprocess.run([sys.executable,'-IB','stageapp.py','pdfwin.html',arg],timeout=150,capture_output=True,text=True)
line=next((l for l in r.stdout.splitlines() if l.startswith('[[')),None)
for l in r.stdout.splitlines():
 if 'INFO ' in l:print(l[l.index('INFO '):][:600])
bad=0
if not line: print('FAIL no result',r.stdout[-800:],r.stderr[-800:]);sys.exit(1)
for name,ok,detail in json.loads(line):
 print(('PASS ' if ok else 'FAIL ')+name+('' if ok else ' | '+detail));bad+=not ok
reqs=[json.loads(l) for l in pathlib.Path('engine-requests.jsonl').read_text().splitlines()] if pathlib.Path('engine-requests.jsonl').exists() else []
def check(name,ok,detail=''):
 global bad;print(('PASS ' if ok else 'FAIL ')+name+('' if ok else ' | '+str(detail)[:900]));bad+=not ok
flat=json.dumps(reqs)
if reqs:print('INFO first request:',json.dumps(reqs[0])[:1500])
check('engine: one request per Send',len(reqs)==int(next((d for n,o,d in json.loads(line) if n=='sends'),'-1')),len(reqs))
if reqs:
 a=reqs[0]
 check('engine: the first request holds the question and the PDF together','PDF-QUESTION' in json.dumps(a['request']) and [x['name'] for x in a['attached']]==['invoice.pdf'],json.dumps(a)[:900])
 check('engine: the PDF handed over is the real file',a['attached'][0]['head'].startswith('%PDF-'),a['attached'][0]['head'][:20])
check('engine: the protected and the damaged PDF were never handed over','locked.pdf' not in flat and 'damaged.pdf' not in flat and 'LOCKED-CONTENT' not in flat,flat[:900])
check('engine: the other chat\'s file did not travel with this chat',all('chat-b.pdf' not in json.dumps(q) or 'CHAT-B' in json.dumps(q['request']) for q in reqs),flat[:900])
check('no network attempt',not pathlib.Path('network-attempt').exists())
print(('PASS' if not bad else 'FAIL')+' PDF attachments in the window')
sys.exit(1 if bad else 0)
PY

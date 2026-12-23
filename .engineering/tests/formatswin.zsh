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
# Stand-in engine: records exactly what it was asked and the text the model would be given, then answers. No model.
import sys, json, time, pathlib, os
req = sys.stdin.readline()
log = pathlib.Path('engine-requests.jsonl')
att = json.loads(os.environ.get('HARBOR_ATTACH') or '[]')   # how the app hands attachments to the engine
A = __import__('runpy').run_path('attachments.py')
for a in att:
    f = pathlib.Path(a['path']); a['exists'] = f.is_file(); a['magic'] = f.read_bytes()[:8].hex() if a['exists'] else ''
    try: a['text'] = '' if a['kind'] in ('image', 'sound') else A['extract'](f)[:300]
    except Exception as e: a['text'] = 'EXTRACT FAILED %s' % type(e).__name__
with log.open('a') as f: f.write(json.dumps({'request': json.loads(req), 'attached': att}) + '\n')
print(json.dumps({'stream': 'Made-up test '}), flush=True)
time.sleep(0.8)
print(json.dumps({'answer': 'Made-up test answer.'}), flush=True)
PY
"$PY" -IB - <<'PY'
# Word, Excel, PowerPoint, HEIC and CSV attachments in the real window with a stand-in engine.
# Each accepted file reaches the engine with its text readable; damaged and protected documents are refused when attached.
import subprocess,sys,pathlib,json,base64,io,zipfile,os
import docx as D, openpyxl, pptx
from PIL import Image
def save(o):
    b=io.BytesIO();o.save(b);return b.getvalue()
d=D.Document();d.add_paragraph('Word note: the room is Juniper-W.');word=save(d)
w=openpyxl.Workbook();w.active['A1']='Juniper-X';w.active['B1']=42;sheet=save(w)
p=pptx.Presentation();s=p.slides.add_slide(p.slide_layouts[0]);s.shapes.title.text='Juniper-P slide';slides=save(p)
Image.new('RGB',(320,200),(200,30,30)).save('h-src.png')
r=subprocess.run(['/usr/bin/sips','-s','format','heic','h-src.png','--out','h.heic'],capture_output=True,timeout=60)
assert r.returncode==0,'this Mac could not write a HEIC test picture'
heic=pathlib.Path('h.heic').read_bytes();os.unlink('h-src.png');os.unlink('h.heic')
def rezip(data,part,new):
    o=io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(data)) as z, zipfile.ZipFile(o,'w') as y:
        for i in z.infolist(): y.writestr(i, new if i.filename==part else z.read(i))
    return o.getvalue()
import wave
b=io.BytesIO()
with wave.open(b,'wb') as wv: wv.setnchannels(1);wv.setsampwidth(2);wv.setframerate(8000);wv.writeframes(bytes(8000))
files={'tone.wav':b.getvalue(),'clip.mp4':b'\x00\x00\x00\x18ftypisom'+bytes(600),'note.docx':word,'sheet.xlsx':sheet,'slides.pptx':slides,'photo.heic':heic,'table.csv':b'room,seats\nJuniper-C,8\n',
 'broken.docx':rezip(word,'word/document.xml',b'<w:document><broken'),
 'broken.xlsx':rezip(sheet,'xl/worksheets/sheet1.xml',b'<worksheet><oops'),
 'cut.docx':word[:len(word)//2],
 'protected.docx':bytes.fromhex('d0cf11e0a1b11ae1')+bytes(3000),   # the container Office uses for password-protected and pre-2007 files
 'junk.heic':b'\x00\x00\x00\x18ftypheic'+bytes(range(256))*12}
arg=json.dumps({k:base64.b64encode(v).decode() for k,v in files.items()})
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
r=subprocess.run([sys.executable,'-IB','stageapp.py','formatswin.html',arg],timeout=180,capture_output=True,text=True)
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
check('engine: one request per Send',len(reqs)==int(next((d for n,o,d in json.loads(line) if n=='sends'),'-1')),len(reqs))
if reqs:
 a=reqs[0];got={x['name']:x for x in a['attached']}
 print('INFO handed over:',json.dumps([[x['name'],x['kind'],x['magic'],x['text'][:60]] for x in a['attached']]))
 check('engine: the question and exactly the seven good files together','FORMATS-QUESTION' in json.dumps(a['request']) and sorted(got)==['clip.mp4','note.docx','photo.heic','sheet.xlsx','slides.pptx','table.csv','tone.wav'],sorted(got))
 for n,word in (('note.docx','Juniper-W'),('sheet.xlsx','Juniper-X'),('slides.pptx','Juniper-P'),('table.csv','Juniper-C,8')):
  check('engine: text of %s is readable'%n,n in got and word in got[n]['text'],got.get(n))
 check('engine: the recording and the video arrive as sound-or-video files',all(n in got and got[n]['kind']=='sound' for n in ('tone.wav','clip.mp4')),[got.get('tone.wav'),got.get('clip.mp4')])
 check('engine: the HEIC picture arrives as a PNG picture','photo.heic' in got and got['photo.heic']['kind']=='image' and got['photo.heic']['magic'].startswith('89504e47'),got.get('photo.heic'))
check('engine: no refused file was handed over',not any(n in flat for n in ('broken.docx','broken.xlsx','cut.docx','protected.docx','junk.heic')),flat[:900])
left=[f.name for f in pathlib.Path('drafts').glob('*')] if pathlib.Path('drafts').exists() else []
check('nothing left in the drafts folder after sending',not left,left)
check('no network attempt',not pathlib.Path('network-attempt').exists())
print(('PASS' if not bad else 'FAIL')+' Office, HEIC and CSV attachments in the window')
sys.exit(1 if bad else 0)
PY

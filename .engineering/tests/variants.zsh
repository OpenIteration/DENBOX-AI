#!/bin/zsh
# One GGUF variant in the real window: details, download, pause, resume, tests, in use. Hugging Face is a stand-in.
# DENBOX_GGUF=<a .gguf file on this Mac>: that file is served by the stand-in and really tested by llama.cpp (take the GPU lock first).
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
"$PY" -IB - <<'PY'
import os,struct,subprocess,sys,pathlib
src=pathlib.Path('test_doctor.py').read_text();space=dict(struct=struct);exec(src[src.index('def gguf('):src.index('with tempfile.TemporaryDirectory()')],space)
real=os.environ.get('DENBOX_GGUF')
if not real:
 f=pathlib.Path('served.gguf');space['gguf'](f,arch='qwen3',names=['t'],dims=(2**21,),more={'qwen3.context_length':4096,'qwen3.block_count':2,'qwen3.attention.head_count':4,'qwen3.attention.head_count_kv':4,'qwen3.embedding_length':32});f.write_bytes(f.read_bytes()[:-32]+bytes(2**23))
if real:q=pathlib.Path('variants.html');q.write_text(q.read_text().replace('SMALL=true','SMALL=false'))
p=pathlib.Path('stageapp.py')
s=p.read_text()
needle="downloads={};download_gate="
assert s.count(needle)==1
s=s.replace(needle,"""store.setting('setup.done','1')
def prevent_network(event,args):
 if event=='socket.getaddrinfo' and args[0] not in ('127.0.0.1','localhost'):
  pathlib.Path('network-attempt').touch()
  raise AssertionError('Unexpected network request')
sys.addaudithook(prevent_network)
import hashlib
SERVED=pathlib.Path(%r);SUM=hashlib.file_digest(open(SERVED,'rb'),'sha256').hexdigest();file_requests=[]
class Answer:
 def __init__(self,path,start):
  self.f=open(path,'rb');self.f.seek(start);n=path.stat().st_size;self.status=206 if start else 200;self.slow=n<2**25
  self.headers={'Content-Length':str(n-start),**({'Content-Range':'bytes %%d-%%d/%%d'%%(start,n-1,n)} if start else {})}
 def read(self,n=-1):
  if self.slow:time.sleep(.25)
  return self.f.read(n)
 def __enter__(self):return self
 def __exit__(self,*a):self.f.close()
class Fixture:
 def open(self,req,timeout=None):
  import io
  u=req.full_url;assert u.startswith('https://huggingface.co/') and not req.has_header('Authorization')
  if '/revision/' in u:return io.BytesIO(json.dumps(dict(id='fixture/Tiny-GGUF',sha='b'*40,cardData=dict(license='apache-2.0'),gguf=dict(architecture='qwen3'),siblings=[dict(rfilename=n,size=SERVED.stat().st_size,lfs=dict(sha256=SUM)) for n in ('Tiny-Q8_0.gguf',)]+[dict(rfilename='Tiny-Q2_K-00001-of-00002.gguf',size=9,lfs=dict(sha256=SUM))])).encode())
  if u.endswith(('config.json','README.md')):raise hub.HubError('That model or file was not found.')
  assert '/resolve/'+'b'*40+'/Tiny-Q8_0.gguf' in u,u
  r=req.get_header('Range');file_requests.append(r);pathlib.Path('asked.json').write_text(json.dumps(file_requests));return Answer(SERVED,int(r[6:-1]) if r else 0)
hub.search.__globals__['_opener']=Fixture()
"""%(real or 'served.gguf')+needle)
if not real:s=s.replace("def smoke(key):","def probe(key,e,tests):\n time.sleep(.3);return dict(text=dict(ok=True,why='',answer='yes',tokens_per_s=9.0,load_s=.1,peak_gb=.1,kind='text'))\ndef smoke(key):",1)
s=s.replace(" def token():"," def token():\n  return None")
p.write_text(s)
r=subprocess.run([sys.executable,'-IB','stageapp.py','variants.html',''],timeout=100,capture_output=True,text=True)
print(r.stdout,r.stderr[-1500:])
asked=pathlib.Path('asked.json').read_text();print('file requests',asked)
assert not pathlib.Path('network-attempt').exists()
assert r.returncode==0 and 'PASS variants in the window' in r.stdout.splitlines()
assert real or __import__('json').loads(asked)[0] is None and __import__('json').loads(asked)[1].startswith('bytes=')
PY

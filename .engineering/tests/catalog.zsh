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
"$PY" -IB - <<'PY'
import subprocess,sys,pathlib
p=pathlib.Path('stageapp.py')
s=p.read_text()
needle="downloads={};download_gate="
assert s.count(needle)==1
s=s.replace(needle,"""store.setting('setup.done','1')
def prevent_network(event,args):
 if event in ('socket.connect','socket.getaddrinfo'):
  pathlib.Path('network-attempt').touch()
  raise AssertionError('Unexpected network request')
sys.addaudithook(prevent_network)
class CatalogFixture:
 def __init__(self):self.failed=False
 def open(self,req,timeout=None):
  import io,urllib.parse
  if not pathlib.Path('test.opened').exists():pathlib.Path('asked-early').touch()
  if pathlib.Path('test.away').exists():raise hub.HubError('No connection to Hugging Face. (fixture)')
  args=urllib.parse.parse_qs(urllib.parse.urlsplit(req.full_url).query)
  assert not req.has_header('Authorization')
  if '/fixture/g0/revision/' in req.full_url:
   big=lambda n,g:dict(rfilename=n,size=int(g*2**30),lfs=dict(sha256='a'*64))
   return io.BytesIO(json.dumps(dict(id='fixture/g0',sha='b'*40,gated=False,cardData=dict(license='apache-2.0',base_model='origin/model'),gguf=dict(architecture='qwen3vl',context_length=4096),siblings=[big('g0-Q4_K_M.gguf',4),big('g0-Q8_0-00001-of-00002.gguf',5),big('g0-Q8_0-00002-of-00002.gguf',3),big('g0-F16-00001-of-00002.gguf',5),big('g0-F32.gguf',9999),big('mmproj-g0-F16.gguf',1),dict(rfilename='g0-Q2_K.gguf',size=2**30)])).encode())
  if '/revision/' in req.full_url:
   return io.BytesIO(json.dumps(dict(id='fixture/m0',sha='a'*40,config=dict(model_type='fake'),siblings=[dict(rfilename='config.json',size=32),dict(rfilename='model.safetensors')])).encode())
  if req.full_url.endswith('config.json'):return io.BytesIO(b'{"model_type":"fake"}')
  if req.full_url.endswith('README.md'):return io.BytesIO(b'Fixture description')
  assert req.full_url.startswith('https://huggingface.co/api/models?')
  if args['filter']==['gguf']:
   f=io.BytesIO(json.dumps([dict(id='fixture/g%d'%n,downloads=9-n,pipeline_tag='text-generation',tags=['gguf'],gguf=dict(architecture='llama' if n else 'madeup'),siblings=[dict(rfilename='x.gguf')]) for n in range(3)]).encode());f.headers={};return f
  skip=int(args.get('skip',['0'])[0])
  if skip and not self.failed:
   self.failed=True
   raise hub.HubError('Offline fixture. Try again.')
  items=[] if args.get('search')==['empty'] else [dict(id='fixture/m%d'%n,pipeline_tag='text-generation',tags=['license:mit' if n%2 else 'license:apache-2.0'],gated=n==3,
   siblings=[dict(rfilename='model.gguf' if n==4 else 'model.safetensors')],**({} if n in (0,4) else dict(safetensors=dict(parameters=dict(U32=(1 if n==7 else 4096)*2**28) if n in (7,9) else dict(F16=(1 if n!=5 else 4096)*2**29))))) for n in range(skip,min(skip+30,33))]
  f=io.BytesIO(json.dumps(items).encode());f.headers={}
  return f
hub.search.__globals__['_opener']=CatalogFixture()
"""+needle)
s=s.replace("def supported():","def supported():\n return dict(lm={'fake'},vlm=set())")
s=s.replace(" def token():"," def token():\n  return None")
s=s.replace("   elif op=='recommend':","   elif op=='testflag':f=pathlib.Path(x['name']);f.unlink() if f.exists() else f.touch();reply(1)\n   elif op=='recommend':reply(dict(listing(),recommended=[]))\n   elif False:")
p.write_text(s)
r=subprocess.run([sys.executable,'-IB','stageapp.py','catalog.html',''],timeout=24,capture_output=True,text=True)
print(r.stdout,r.stderr[-400:])
assert not pathlib.Path('network-attempt').exists()
assert not pathlib.Path('asked-early').exists(),'asked before the catalogue was opened'
assert r.returncode==0 and 'PASS catalog paging' in r.stdout.splitlines()
PY

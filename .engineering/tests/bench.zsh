#!/bin/zsh
# Measuring two models in the real window: start, refusals meanwhile, Stop, the result with a disturbed run, the page.
# DENBOX_GGUF=<a .gguf file on this Mac>: that file is really measured by llama.cpp under two names (take the GPU lock first).
# DENBOX_ROUNDS=full: all 6 rounds with their pauses, about 15 minutes. Otherwise a quick look.
set -eu
umask 077
cd "${0:A:h:h:h}"
D=$(mktemp -d "${TMPDIR:-/tmp}/DENBOXReview.XXXXXXXX")
echo "Synthetic profile $D"
mkdir "$D"/{fixtures,artifacts,hf-local,A,B,models}
cp -R donate microphone browser control shared "$D/"
cp *.py q4run built.html Harbor.icns tests/* .engineering/tests/*.html "$D/"
ln -s "$PWD/build/runtime" "$D/denbox-runtime"
PY="$PWD/build/runtime/bin/python3"
if [[ -n "${DENBOX_GGUF:-}" ]]; then cp -c "$DENBOX_GGUF" "$D/A/First-Q8_0.gguf"; cp -c "$DENBOX_GGUF" "$D/B/Second-Q8_0.gguf"; fi
cd "$D"
touch gpu.lock
"$PY" -I stage.py
"$PY" -IB - <<'PY'
import os,pathlib,re,subprocess,sys
real=bool(os.environ.get('DENBOX_GGUF'));full=os.environ.get('DENBOX_ROUNDS')=='full';p=pathlib.Path('stageapp.py');s=p.read_text()
def swap(a,b):
 global s
 assert s.count(a)==1,a;s=s.replace(a,b)
swap("downloads={};download_gate=","""store.setting('setup.done','1')
def prevent_network(event,args):
 if event=='socket.getaddrinfo' and args[0] not in ('127.0.0.1','localhost'):
  pathlib.Path('network-attempt').touch()
  raise AssertionError('Unexpected network request')
sys.addaudithook(prevent_network)
"""+("""for d in 'AB':
 k=hub.import_folder(str(pathlib.Path(d).resolve()),dict(lm=set(),vlm=set(),gguf=True));hub.update(k,state='READY')
""" if real else """for d,n in (('A','First'),('B','Second')):
 f=pathlib.Path(d,n+'-Q8_0.gguf');f.write_bytes(n.encode()*99);hub.update('import:'+n,repo='local/'+n+'-Q8_0',commit=None,path=str(f.parent.resolve()),file=f.name,runtime='llama',kind='text',size=f.stat().st_size,context=8192,kv=1024,state='READY',imported=True)
""")+"downloads={};download_gate=")
if not real:
 pathlib.Path('llamacpp.py').open('a').write('''
class Model:   # stand-in: nothing is loaded
    layers = [29, 29]
    def __init__(self, entry, measure=False): assert measure; time.sleep(.6); self.pid = os.getpid(); self.context = window(entry)
    def stream(self, messages, limit, temperature, think):
        time.sleep(.5)   # long enough that the noise of this Mac stays far below the 20% of the rules
        for i in range(1, 201): time.sleep(.003); yield Chunk('light ', i, 1000.0, 28)
    def close(self): pass
''')
 swap("bench.keep(v);end=","v['rounds']==bench.FULL or time.sleep(.5);bench.keep(v);end=")
 swap("perf.measure,tell,RUNTIME,stop=stop,admit=admit,**(dict(pause=2,patience=20) if quick else {}))","calm,tell,RUNTIME,stop=stop,admit=admit,settle=0,pause=.05,patience=0)")
 swap("def pair(keys,quick,stop):","""looks=[0]
def calm():
 looks[0]+=1;return dict(cpu=3,gpu=0,pressure='normal',swap=0.0,heat=2 if looks[0]==4 else 0,low=False,plugged=True)
def pair(keys,quick,stop):""")
p.write_text(s)
q=pathlib.Path('bench.html');q.write_text(q.read_text().replace('REAL=false','REAL='+str(real).lower()).replace('FULL=false','FULL='+str(full).lower()))
r=subprocess.run([sys.executable,'-IB','stageapp.py','bench.html',''],timeout=2400 if full else 110 if not real else 500,capture_output=True,text=True)
print(r.stdout,r.stderr[-1500:])
assert not pathlib.Path('network-attempt').exists()
assert r.returncode==0 and 'PASS measuring two models in the window' in r.stdout.splitlines()
left=subprocess.run(['/bin/ps','-axo','command'],capture_output=True,text=True).stdout;assert os.getcwd() not in left.replace(os.getcwd()+'/stageapp','') or not re.search(re.escape(os.getcwd())+r'\S*(bench|llama)',left)
PY

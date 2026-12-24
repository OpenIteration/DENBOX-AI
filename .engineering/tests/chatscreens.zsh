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
OUT="${DENBOX_SHOTS:?set DENBOX_SHOTS to an output folder}"
cd "$D"
touch gpu.lock
"$PY" -I stage.py
cat > coordinator.py <<'PY'
import sys, json, time, os
json.loads(sys.stdin.readline())
ANSWER = """Here is a made-up example for the screen review.

| Tide | Height | Time |
|---|---|---|
| High | 3.2 m | 06:14 |
| Low | 0.4 m | 12:31 |

```python
def mean(values):
    return sum(values) / len(values)
```

The range is $R = H_{high} - H_{low}$, so here $R = 2.8$ m.

1. First point
2. Second point with a [link](https://example.com)
"""
print(json.dumps({'stream': ANSWER[:60]}), flush=True)
time.sleep(float(os.getenv('FIXTURE_WAIT', '1.6')))
if os.getenv('FIXTURE_HANG'): time.sleep(30)
print(json.dumps({'answer': ANSWER}), flush=True)
PY
"$PY" -IB - "$OUT" <<'PY'
import subprocess,sys,pathlib,shutil,runpy,os
fixture=runpy.run_path('store.py')['Store'](); fixture.setting('setup.done','1'); fixture.db.close()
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
r=subprocess.run([sys.executable,'-IB','stageapp.py','chatscreens.html',''],timeout=120,capture_output=True,text=True)
print(r.stdout,r.stderr[-600:])
assert not pathlib.Path('network-attempt').exists()
assert r.returncode==0 and any(l.startswith('PASS chat screens') for l in r.stdout.splitlines())
out=pathlib.Path(sys.argv[1]);out.mkdir(parents=True,exist_ok=True)
n=0
for f in sorted(pathlib.Path('.').glob('shot-*.png')):shutil.copy(f,out/f.name[5:]);n+=1
print('copied',n,'captures to',out)
PY

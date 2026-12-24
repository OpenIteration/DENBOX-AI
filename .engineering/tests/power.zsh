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
# The Performance page with real readings of this Mac, and what a message is started with in each mode. No model.
import subprocess,sys,pathlib,runpy
st=runpy.run_path('store.py')['Store']();st.setting('setup.done','1');st.db.close()
p=pathlib.Path('stageapp.py');s=p.read_text()
needle="downloads={};download_gate="
assert s.count(needle)==1
s=s.replace(needle,"""def prevent_network(event,args):
 if event in ('socket.connect','socket.getaddrinfo'):
  pathlib.Path('network-attempt').touch()
  raise AssertionError('Unexpected network request')
sys.addaudithook(prevent_network)
"""+needle)
s=s.replace("   elif op=='recommend':","   elif op=='recommend':reply(dict(listing(),recommended=[]))\n   elif op=='search':reply(dict(rows=[]))\n   elif False:")
needle="   job=subprocess.Popen([sys.executable,'-I','coordinator.py'],env=env,stdin=-1,stdout=-1,text=True,start_new_session=True)\n"
assert s.count(needle)==1
s=s.replace(needle,"   pathlib.Path('started.log').open('a').write(json.dumps({k:env.get(k) for k in ('HARBOR_POWER','HARBOR_DEPTH','HARBOR_VIDEO','HARBOR_THINK')})+'\\n')\n"+needle)
p.write_text(s)
s=p.read_text();b='   model=hub.active()\n';assert s.count(b)==1;p.write_text(s.replace(b,"   model=dict(runtime='omlx')\n"))
pathlib.Path('watching/v0').mkdir(parents=True)
pathlib.Path('coordinator.py').write_text("import json,sys,os,time\nprint(json.dumps(dict(left=os.path.exists('watching'))),file=open('left.log','a'));os.makedirs('watching/v0')\nsys.stdin.readline();print(json.dumps(dict(answer='Made-up test answer.',stats=dict(tokens=40,speed=61.5,read=10,load=2.5))))\n")
r=subprocess.run([sys.executable,'-IB','stageapp.py','power.html',''],capture_output=True,text=True,timeout=90)
out=r.stdout.strip().splitlines()
print('\n'.join(l for l in out if l.startswith(('PASS','FAIL'))) or 'FAIL no result: '+r.stdout[-400:]+r.stderr[-400:])
ok=any(l.startswith('PASS') for l in out) and not any(l.startswith('FAIL') for l in out) and not pathlib.Path('network-attempt').exists()
import json
rows=[json.loads(l) for l in pathlib.Path('started.log').read_text().splitlines()] if pathlib.Path('started.log').exists() else []
want=[['Maximum performance','Auto','Thorough','16384'],['Battery saver','Quick','Quick','8192'],['Battery saver','Deep','Quick','8192']]
import json as j
left=[j.loads(l)['left'] for l in pathlib.Path('left.log').read_text().splitlines()]
print('PASS pictures of a video are gone at start and after each answer' if left==[False]*3 and not pathlib.Path('watching').exists() else 'FAIL pictures left '+str(left));ok=ok and left==[False]*3
good=[list(r.values()) for r in rows]==want
print('PASS each mode starts a message with its own settings' if good else 'FAIL '+str(rows))
sys.exit(0 if ok and good else 1)
PY

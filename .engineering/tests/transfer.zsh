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
"$PY" -I - <<'PY'
import subprocess,sys,pathlib
st=__import__('runpy').run_path('store.py')['Store']();st.setting('setup.done','1');st.db.close()   # otherwise the window for the first start opens over the page under test
p=pathlib.Path('stageapp.py')
s=p.read_text().replace("if x.get('type'):", """if x.get('nav') in ('tab','back','escape'):
    window.makeFirstResponder_(view)
    window.sendEvent_(key(chr(27),53) if x['nav']=='escape' else key(chr(9),48,A.NSEventModifierFlagShift if x['nav']=='back' else 0))
   if x.get('type'):""")
needle="   elif op=='list':reply(listing())"
assert s.count(needle)==1
s=s.replace(needle,"""   elif op=='list':
    downloads['fixture__Small@abc']=__import__('types').SimpleNamespace(done=450,total=1000)
    reply(listing())
   elif op=='search':reply(dict(rows=[]))
   elif op=='recommend':reply(dict(listing(),recommended=[]))""")
p.write_text(s)
r=subprocess.run([sys.executable,'-IB','stageapp.py','transfer.html',''],timeout=25,stdout=subprocess.PIPE,text=True,check=True)
print(r.stdout)
assert 'PASS active transfer progress' in r.stdout.splitlines()
PY

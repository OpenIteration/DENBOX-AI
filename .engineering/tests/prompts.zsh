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
import subprocess,sys,sqlite3
import pathlib
st=__import__('runpy').run_path('store.py')['Store']();st.setting('setup.done','1');st.db.close()   # otherwise the window for the first start opens over the page under test
p=pathlib.Path('stageapp.py')
s=p.read_text()
assert s.count("db=store.db\n")==1
p.write_text(s.replace("db=store.db\n",'''db=store.db
db.execute("create trigger simulate_disk_error before insert on prompts when new.title='Reject' begin select raise(abort,'test storage error'); end")
'''))
r=subprocess.run([sys.executable,'-IB','stageapp.py','prompts.html',''],timeout=24,capture_output=True,text=True)
print(r.stdout,r.stderr[-400:])
assert r.returncode==0 and 'PASS prompt library' in r.stdout.splitlines()
with sqlite3.connect('history.db') as db:
 assert db.execute('select count(*) from turns').fetchone()==(0,)
 assert db.execute('select count(*) from prompts').fetchone()==(0,)
 assert db.execute('select count(*) from prompt_history').fetchone()==(0,)
PY

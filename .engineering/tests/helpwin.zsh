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
OUT="${HELP_SHOTS:-}"
cd "$D"
touch gpu.lock
"$PY" -I stage.py
"$PY" -IB - "$OUT" <<'PY'
# Help in the real window, without an AI model and without a network: a connection to anything but the one closed port on this Mac
# ends the test. The states are made up in this throwaway folder; PerfLimiter, Ollama, the disk and the microphone are not touched.
import json,pathlib,shutil,socket,subprocess,sys,time
P=pathlib.Path;q=socket.socket();q.bind(('127.0.0.1',0));port=q.getsockname()[1]   # held but not listening, so nothing answers there
st=__import__('runpy').run_path('store.py')['Store']();st.setting('perm.microphone','denied');st.setting('perflimiter','1');st.db.close()
P('servers.json').write_text(json.dumps(dict(ollama=dict(address='http://127.0.0.1:%d'%port,confirmed=False))))
p=P('stageapp.py');s=p.read_text()
def swap(a,b):
 global s
 assert s.count(a)==1,(a,s.count(a));s=s.replace(a,b)
swap("import runpy,shutil,tempfile","""def noted(event,args):
 if event=='socket.getaddrinfo' and args[0]!='127.0.0.1' or event=='socket.connect' and args[1]!=('127.0.0.1',%d):
  open('network-attempt','a').write(repr(args)+'\\n');raise AssertionError('Unexpected network request')
 if event=='subprocess.Popen' and any(w in str(args[1]) for w in ('coordinator.py','qwen.py','q4run','llama-server','plctl')):open('model-attempt','a').write(str(args[1])+'\\n')
sys.addaudithook(noted)
import runpy,shutil,tempfile"""%port)
swap("link=companion_perf['Link'](store.prefs.get('perflimiter')=='1')","link=companion_perf['Link'](store.prefs.get('perflimiter')=='1',lambda:companion_perf['read']([str(pathlib.Path('no-plctl').resolve())],str(pathlib.Path.cwd())))")
swap("guide=runpy.run_path('guide.py')","""guide=runpy.run_path('guide.py');realfree=shutil.disk_usage
shutil.disk_usage=lambda path:realfree(path)._replace(free=2*10**9) if pathlib.Path('full').exists() else realfree(path)
def looked(version,f,page=guide['page']):
 if pathlib.Path('broken').exists():raise OSError('made-up fault')
 return page(version,f)
guide['page']=looked""")
swap("checks=health.check(VERSION,*planned()) if op=='run'","checks=(time.sleep(1.5),health.check(VERSION,*planned()))[1] if op=='run'")   # so that Help points at a control while the checks still run
swap("   if x.get('fsmonitor')","""   if x.get('make'):
    for n in x['make']:pathlib.Path(n).parent.mkdir(exist_ok=True);pathlib.Path(n).write_text('{}')
   if x.get('fsmonitor')""")
swap("   elif op=='recommend':","   elif op=='recommend':reply(dict(listing(),recommended=[]))\n   elif op=='search':reply(dict(rows=[]))\n   elif False:")
swap("board=A.NSPasteboard.generalPasteboard()","board=A.NSPasteboard.pasteboardWithName_('denbox-help-test');pathlib.Path('copied.txt').write_text(x['text'])")   # not the clipboard of this Mac
p.write_text(s);bad=0
for mode in ('setup','damaged'):
 if mode=='damaged':
  # A chosen model with a file cut short, and an app without its engine.
  shutil.rmtree('restore-pending');P('full').unlink();P('denbox-runtime').unlink();P('model').mkdir();P('model/m.gguf').write_bytes(bytes(10))
  row=dict(repo='fixture/Cut',commit='a'*40,path=str(P('model').resolve()),runtime='llama',kind='text',state='READY',size=99,file='m.gguf',files=[dict(name='m.gguf',size=99,sha256='0'*64)])
  P('models').mkdir(exist_ok=True);P('models/registry.json').write_text(json.dumps({'fixture__Cut@aaaaaaaaaaaa':row}))
  P('active-model.json').write_text(json.dumps(dict(key='fixture__Cut@aaaaaaaaaaaa',**{k:row[k] for k in ('runtime','path','kind','repo','commit','file')})))
 if mode=='damaged':P('speed.json').write_text(json.dumps([dict(at=round(time.time())-7200,mode='Balanced',speed=61.5,tokens=40,load=2)]))
 t=time.time();r=subprocess.run([sys.executable,'-IB','stageapp.py','helpwin.html',mode],capture_output=True,text=True,timeout=80);out=r.stdout.strip().splitlines()
 print('\n'.join(l for l in out if l.startswith(('PASS','FAIL','NOTE'))) or 'FAIL no result: '+r.stdout[-600:]+r.stderr[-900:]);bad+=not any(l.startswith('PASS') for l in out) or any(l.startswith('FAIL') for l in out)
 extra=[l for l in r.stderr.splitlines() if l.startswith('Traceback')];print('NOTE %s took %.0f s'%(mode,time.time()-t));bad+=bool(extra)
 if extra:print('FAIL Python error',r.stderr[-900:])
for f,what in (('network-attempt','no network was asked for'),('model-attempt','no model and no PerfLimiter was started')):
 ok=not P(f).exists();print(('PASS ' if ok else 'FAIL ')+what+('' if ok else ' '+P(f).read_text()[:600]));bad+=not ok
t=P('copied.txt').read_text();ok=t.startswith('DENBOX AI Help, version') and 'Memory in use' in t and 'Speed of the last answer' not in t and str(P.home()) not in t;print(('PASS ' if ok else 'FAIL ')+'the copied report is the one that was shown, without the deleted line');bad+=not ok
if sys.argv[1]:
 o=P(sys.argv[1]);o.mkdir(parents=True,exist_ok=True)
 for f in P('.').glob('help-*.png'):shutil.copy(f,o)
sys.exit(1 if bad else 0)
PY

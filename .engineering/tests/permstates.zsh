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
OUT="${DENBOX_SHOTS:-}"
cd "$D"
touch gpu.lock
"$PY" -I stage.py
"$PY" -IB - "$OUT" <<'PY'
# SIMULATED permission states. Nothing here reads or changes a real macOS permission: the control helper is replaced
# by a stand-in that answers from a script, and the microphone state is a setting stored in the synthetic profile.
import subprocess,sys,pathlib,json,shutil,runpy
p=pathlib.Path('stageapp.py');s=p.read_text()
needle="downloads={};download_gate="
old=next(l for l in s.splitlines() if l.startswith("webwin=browse['Window'](") and ";appwin=control['Window'](" in l)   # the line that creates the real helper link
assert s.count(needle)==1 and s.count(old)==1
s=s.replace(old,old.split(";appwin=")[0]+"""
appwin=type('StandInHelper',(),dict(n=0,close=lambda self:None,
 ask=lambda self,request,*a,**k:self.answer(request,k)))()
def _answer(what,k,self=appwin):
 script=json.loads(pathlib.Path('perm-script.json').read_text())
 with open('perm-calls.log','a') as f:f.write(json.dumps([what,k.get('what')])+'\\n')
 if what!='status':return {}
 v=script[min(type(self).n,len(script)-1)];type(self).n+=1
 if v=='fail':raise RuntimeError('DENBOX Control could not be started.')
 return v
type(appwin).answer=staticmethod(_answer)""")
real_open="A.NSWorkspace.sharedWorkspace().openURL_("
assert real_open in s
s=s.replace(real_open,"(lambda url:pathlib.Path('opened-system-settings').write_text(str(url)))(")   # belt and braces: System Settings cannot open from this copy
p.write_text(s.replace(needle,"""def prevent_network(event,args):
 if event in ('socket.connect','socket.getaddrinfo'):
  pathlib.Path('network-attempt').touch()
  raise AssertionError('Unexpected network request')
sys.addaudithook(prevent_network)
"""+needle))
F,T_=dict(access=False,screen=False,hotkey=True),dict(access=True,screen=False,hotkey=True)
pathlib.Path('perm-script.json').write_text(json.dumps([F,T_,dict(access=True,screen=True,hotkey=True),'fail',dict(access=False,screen=False,hotkey=False),dict(access=True,screen=False,hotkey=False),'fail']))
bad=0
def check(name,ok,detail=''):
    global bad;print(('PASS ' if ok else 'FAIL ')+name+('' if ok else ' | '+str(detail)[:700]));bad+=not ok
def run(mic):
    st=runpy.run_path('store.py')['Store']();st.setting('setup.done','1')
    if mic is not None:st.setting('perm.microphone',mic)
    st.db.close()
    r=subprocess.run([sys.executable,'-IB','stageapp.py','permstates.html',mic or 'not asked'],timeout=90,capture_output=True,text=True)
    line=next((l for l in r.stdout.splitlines() if 'RESULT ' in l),None)
    if not line:print('FAIL no result',r.stdout[-400:],r.stderr[-600:]);return {}
    return json.loads(line[line.index('RESULT ')+7:])
v=run(None)
check('never asked: Microphone shows Not requested; the two helper permissions show Not checked',v.get('setup',{}).get('Microphone')=='Not requested'and v['setup'].get('Accessibility')=='Not checked'and v['setup'].get('Screen Recording')=='Not checked',v)
check('the fixed rows say what they are (files Not needed, camera and notifications Not used, network Optional, keychain On request)',[v.get('setup',{}).get(k) for k in('Files and folders','Camera','Notifications','Network','Keychain')]==['Not needed','Not used','Not used','Optional','On request'],v.get('setup'))
check('Microphone row says why it is needed and what happens if declined','Live voice chat' in v.get('micText','')and'If you decline: Voice chat is unavailable; typing works as before.' in v.get('micText',''),v.get('micText'))
check('only the three real permissions offer Open System Settings; every button is named',v.get('settingsButtons')==['Microphone','Accessibility','Screen Recording']and v.get('unnamed')==0,v)
st=v.get('steps',[{}]*3)
check('Check now, helper says neither: both Not granted',len(st)==3 and st[0].get('Accessibility')=='Not granted'and st[0].get('Screen Recording')=='Not granted',st)
check('Check now, Accessibility only: Granted and Not granted',len(st)==3 and st[1].get('Accessibility')=='Granted'and st[1].get('Screen Recording')=='Not granted',st)
check('Check now, both: both Granted (a revoked permission would show on the next check the same way)',len(st)==3 and st[2].get('Accessibility')=='Granted'and st[2].get('Screen Recording')=='Granted',st)
check('helper cannot start: the reason is shown and the last known states stay',v.get('helperError')=='DENBOX Control could not be started.'and v.get('unsolved') and v.get('afterError')==st[-1],v)
check('an unknown System Settings page is refused',v.get('unknownPage')=='Unknown settings page',v.get('unknownPage'))
c1,c2=v.get('cu1',[{}, {}]),v.get('cu2',[{}, {}])
check('Computer use page, nothing allowed: says not allowed, offers Ask macOS and Open System Settings for both',[x.get('t') for x in c1]==['Accessibility: not allowed','Screen Recording: not allowed']and all(x.get('ask')and x.get('open') for x in c1),c1)
check('the stop shortcut being taken by another app is explained','is taken by another app' in v.get('cu1text',''),v.get('cu1text'))
check('after asking: Accessibility allowed has no Ask button; Screen Recording still offers it',c2[0].get('t')=='Accessibility: allowed'and not c2[0].get('ask')and c2[1].get('t')=='Screen Recording: not allowed'and c2[1].get('ask'),c2)
check('Computer use page, helper cannot start: reason shown, last states stay',v.get('cuError')=='DENBOX Control could not be started.'and v.get('cuAfterError')==c2,v)
calls=[json.loads(l) for l in pathlib.Path('perm-calls.log').read_text().splitlines()]
check('the stand-in was asked once, for Accessibility, only after the Ask macOS click',[c for c in calls if c[0]=='ask']==[['ask','access']],calls)
check('no error in the page script',not v.get('error'),v.get('error'))
for mic,want in(('granted','Granted'),('denied','Denied'),('restricted','Restricted'),('something-else','Not requested')):
    v=run(mic);check('stored microphone state "%s" shows as %s'%(mic,want),v.get('setup',{}).get('Microphone')==want and not v.get('error'),v)
check('System Settings was never opened and no network attempt was made',not pathlib.Path('opened-system-settings').exists()and not pathlib.Path('network-attempt').exists())
if sys.argv[1]:
    for f in pathlib.Path('.').glob('shot-perm-*.png'):shutil.copy(f,sys.argv[1])
print(('PASS' if not bad else 'FAIL')+' simulated permission states')
sys.exit(1 if bad else 0)
PY

"""'Discard changes and continue' discards only when another folder is really opened. After Cancel in the folder panel, or the same folder again, the changes are
still there and still marked as not saved. The real page in WebKit without a window (pagerig.py); the app's answers are made up here."""
import json, os, pathlib, runpy, sys, tempfile
sys.dont_write_bytecode = True; HERE = pathlib.Path(__file__).resolve().parents[1]; os.chdir(HERE); Page = runpy.run_path('tests/pagerig.py')['Page']; wrong = []
def check(name, ok, detail=''): print(('ok   ' if ok else 'FAIL ') + name, '' if ok else '| %s' % (detail,)); ok or wrong.append(name)
T = tempfile.TemporaryDirectory(); os.chdir(T.name); S = runpy.run_path(str(HERE / 'store.py'))['Store'](); STATE = json.loads(json.dumps(S.packet())); os.chdir(HERE)
SHOP = dict(name='shop', path='/made/up/shop', shown='shop', trusted=False, state={}); answer = []; asked = []
def app(page, x):
    if x['action'] != 'dev' or 'id' not in x: return
    op = x['op']; asked.append(op); ok = answer[0] if op in ('choose', 'open') else dict(entries=[]) if op == 'tree' else {}
    page.say(dict(dev=dict(id=x['id'], ok=ok)))
p = Page(app, STATE)
p.js("dev.on=true;document.body.classList.add('code');codepane.hidden=false;dev.folder=%s;dev.tabs=[{kind:'file',path:'a.txt',name:'a.txt',text:'new',saved:'old',dirty:true,box:el(document.body,'div')}];dev.active=dev.tabs[0];drawTabs();1" % json.dumps(SHOP))
def discard(answered):
    answer[:] = [answered]; asked.clear(); p.js('chooseFolder();1'); p.until("modal.open&&/Save your changes first/.test(modal.innerText)", 'the question')
    p.js("[...modal.querySelectorAll('button')].find(b=>b.innerText.trim()==='Discard changes and continue').click();1"); p.turn(.6)
    return p.js("JSON.stringify([dev.tabs.length,dev.tabs.filter(t=>t.dirty).length,unsaved().length])")
got = discard(None); check('Cancel in the folder panel: the changes stay marked as not saved', got == '[1,1,1]', got)
got = discard(dict(folder=SHOP, recent=[])); check('the same folder again: they stay too', got == '[1,1,1]', got)
got = discard(dict(folder=dict(SHOP, name='other', path='/made/up/other'), recent=[])); check('another folder: they are gone', got == '[0,0,0]', got)
T.cleanup()
if wrong: sys.exit('%d failed' % len(wrong))
print('PASS discarding changes')

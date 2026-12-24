"""The Code page with the agent panel open in a small window, also a usual window with everything at 150%: the editor keeps room to work in and the buttons above it
stay in view. The real page in WebKit without a window (pagerig.py); what the folder holds is made up here."""
import json, os, pathlib, runpy, sys, tempfile
sys.dont_write_bytecode = True; HERE = pathlib.Path(__file__).resolve().parents[1]; os.chdir(HERE); Page = runpy.run_path('tests/pagerig.py')['Page']; wrong = []
def check(name, ok, detail=''): print(('ok   ' if ok else 'FAIL ') + name, '' if ok else '| %s' % (detail,)); ok or wrong.append(name)
T = tempfile.TemporaryDirectory(); os.chdir(T.name); S = runpy.run_path(str(HERE / 'store.py'))['Store'](); STATE = json.loads(json.dumps(S.packet())); os.chdir(HERE)
SIZES = """JSON.stringify((()=>{let w=s=>{let e=document.querySelector(s);return e&&e.offsetParent!==null?Math.round(e.getBoundingClientRect().width):0},edge=document.querySelector('.devmain').getBoundingClientRect().right
 return{editor:w('#devbody,.devmain'),area:w('.codearea'),files:w('.devside'),agent:w('#agentpane'),window:innerWidth,cut:[...document.querySelectorAll('.devmain>.tabs button')].filter(b=>b.offsetParent!==null&&!b.closest('.strip')&&b.getBoundingClientRect().right>edge+1).map(b=>b.id||b.title)}})())"""
for width in (760, 820, 980, 1230):
    p = Page(None, STATE, size=(width, 700))
    p.js("dev.on=true;document.body.classList.add('code');codepane.hidden=false;dev.folder={name:'shop',path:'/made/up',shown:'shop',trusted:false};dev.list='files';dev.cache=new Map([['',{entries:[['a.txt',false,false]]}]]);let t={kind:'file',path:'a.txt',name:'a.txt',text:'one',saved:'one',box:document.createElement('div')};t.box.className='editbox';makeEditor(t);dev.tabs=[t];agentUI.on=false;layout();drawSide();activate(t);1"); p.turn(.3)
    closed = json.loads(p.js(SIZES)); p.js('agentUI.on=true;layout();1'); p.turn(.3); s = json.loads(p.js(SIZES))
    check('%d wide: the editor has room beside the agent' % width, s['editor'] >= 260 and s['agent'] >= 250, s); check('%d wide: no button above the editor is cut off' % width, not s['cut'], s)
    check('%d wide: without the agent the files are listed' % width, closed['files'] > 150, closed)
    if width < 1000:
        p.js("showList('search');1"); p.turn(.3); got = p.js("JSON.stringify([!!devlist.offsetParent,document.activeElement.id,agentUI.on])")
        check('%d wide: a search in all files asked for beside the agent is shown' % width, got == '[true,"devfind",false]', got)
    if width >= 1100: check('%d wide: there is room for both, so the files stay' % width, s['files'] > 150, s)
T.cleanup()
if wrong: sys.exit('%d failed' % len(wrong))
print('PASS the Code page in a small window')

"""The Code page with the keyboard only: its files can be renamed and removed, and the editor can be left. The real page in WebKit without a window (pagerig.py);
no model and no folder: the app's answers are made up here."""
import json, os, pathlib, runpy, sys, tempfile
sys.dont_write_bytecode = True; HERE = pathlib.Path(__file__).resolve().parents[1]; os.chdir(HERE); Page = runpy.run_path('tests/pagerig.py')['Page']; wrong = []
def check(name, ok, detail=''): print(('ok   ' if ok else 'FAIL ') + name, '' if ok else '| %s' % (detail,)); ok or wrong.append(name)
T = tempfile.TemporaryDirectory(); os.chdir(T.name); S = runpy.run_path(str(HERE / 'store.py'))['Store'](); STATE = json.loads(json.dumps(S.packet())); os.chdir(HERE)
p = Page(None, STATE)
p.js("dev.on=true;document.body.classList.add('code');codepane.hidden=false;dev.folder={name:'shop',path:'/made/up',shown:'shop',trusted:true};dev.list='files';dev.cache=new Map([['',{entries:[['site',true,false],['a.txt',false,false]]}]]);drawSide();1")
ROW = "devlist.querySelector('.leaf[data-path=\"a.txt\"]')"
MENU = "JSON.stringify([...document.querySelectorAll('#menu button')].map(b=>b.innerText.trim()))"
check('every row has a button for what can be done with it', p.js("[...devlist.querySelectorAll('.leaf')].map(a=>a.querySelector('button[aria-label^=\"Options for\"]')?.getAttribute('aria-label')).join()") == 'Options for site,Options for a.txt', p.js("devlist.innerHTML.slice(0,400)"))
SEEN_ = "[...devlist.querySelectorAll('.leaf .opts')].map(b=>getComputedStyle(b).opacity).join()"
check('that button does not stand out in rows that are not pointed at', p.js(SEEN_) == '0,0', p.js(SEEN_))
p.js("%s.querySelector('[aria-label^=\"Options\"]')?.click();1" % ROW); m = json.loads(p.js(MENU)); check('it opens the menu of the row', 'Rename or move' in m and 'Move to Trash' in m, m); p.js('closeMenu();1')
p.js("%s.querySelector('button').dispatchEvent(new KeyboardEvent('keydown',{key:'F10',shiftKey:true,bubbles:true,cancelable:true}));1" % ROW); m = json.loads(p.js(MENU)); check('Shift-F10 does too', 'Rename or move' in m, m); p.js('closeMenu();1')
p.js("window.t={kind:'file',path:'a.txt',name:'a.txt',text:'one\\ntwo',saved:'one\\ntwo',box:el(document.body,'div')};makeEditor(t);t.area.focus();1")
check('VoiceOver reads the text once, without numbers and the coloured copy', p.js("[t.gutter,t.paint.parentNode].map(x=>x.getAttribute('aria-hidden')).join()") == 'true,true', p.js('t.box.innerHTML.slice(0,300)'))
key = lambda k, shift='false': p.js("(()=>{let e=new KeyboardEvent('keydown',{key:'%s',shiftKey:%s,bubbles:true,cancelable:true});t.area.dispatchEvent(e);return e.defaultPrevented})()" % (k, shift))
p.js('t.area.setSelectionRange(0,0);1'); check('Tab indents', key('Tab') and p.js('t.area.value') != 'one\ntwo', p.js('t.area.value'))
for shift in ('false', 'true'):
    was = p.js('t.area.value'); key('Escape'); key('Shift', shift); got = key('Tab', shift); check('after Escape, %sTab moves on' % ('Shift-' if shift == 'true' else ''), not got and p.js('t.area.value') == was, (got, p.js('t.area.value')))
was = p.js('t.area.value'); key('Escape'); key('a'); check('any other key takes that back', key('Tab') and p.js('t.area.value') != was, p.js('t.area.value'))
# Replace and Replace all work on the text as it is, also with letters whose small form is longer than they are
BEFORE = '// \u0130stanbul \u0130zmir\nconst total = price + PRICE (1)\n'
p.js("window.u={kind:'file',path:'b.js',name:'b.js',text:%s,saved:'',box:el(editorBox,'div')};makeEditor(u);dev.active=u;findIn();window.fields=[...document.querySelectorAll('#findbar input')];fields[0].value='ice +';fields[0].oninput();fields[1].value='ost +';1" % json.dumps(BEFORE))
check('Find selects what was asked for, after a capital with a dot', p.js('u.area.value.slice(u.area.selectionStart,u.area.selectionEnd)') == 'ice +', p.js('[u.area.selectionStart,u.area.selectionEnd].join()'))
PRESS = "[...document.querySelectorAll('#findbar button')].find(b=>b.innerText.trim()===%s).click();1"
p.js(PRESS % "'Replace'"); check('Replace changes it', p.js('u.area.value') == BEFORE.replace('price +', 'prost +'), p.js('u.area.value'))
p.js("u.area.value=%s;u.area.oninput?.();fields[0].value='price';fields[1].value='cost';1" % json.dumps(BEFORE)); p.js(PRESS % "'All'")
check('Replace all changes every match and nothing else', p.js('u.area.value') == BEFORE.replace('price', 'cost').replace('PRICE', 'cost'), p.js('u.area.value'))
p.js("fields[0].value='(1)';fields[1].value='$&';1"); p.js(PRESS % "'All'"); check('signs are searched for and put in as they are', p.js('u.area.value').endswith('cost $&\n'), p.js('u.area.value'))
p.js("$('findbar').remove();1")
p.js("modal.close();palette();1"); MARK = "JSON.stringify([...modal.querySelectorAll('#cmds button')].slice(0,2).map(b=>[b.getAttribute('aria-selected'),getComputedStyle(b).outlineStyle,getComputedStyle(b).outlineWidth]))"; m = json.loads(p.js(MARK))
check('the command that Return runs has a ring around it, the others have none', m[0] == ['true', 'solid', '2px'] and m[1][1] == 'none', m); p.js('modal.close();1')
check('the list of shortcuts says how', p.js("settings('Shortcuts');modal.innerText.includes('Leave the code editor')"), p.js('modal.innerText.slice(0,300)'))
T.cleanup()
if wrong: sys.exit('%d failed' % len(wrong))
print('PASS the Code page by keyboard')

"""The Code page when another folder is opened while Git is slow: nothing of the old folder may stay usable. The real page in WebKit without a window (pagerig.py);
the app, its two folders and Git are made up here."""
import json, os, pathlib, runpy, sys, tempfile
sys.dont_write_bytecode = True; HERE = pathlib.Path(__file__).resolve().parents[1]; os.chdir(HERE); Page = runpy.run_path('tests/pagerig.py')['Page']; wrong = []
T = tempfile.TemporaryDirectory(); os.chdir(T.name); STATE = json.loads(json.dumps(runpy.run_path(str(HERE / 'store.py'))['Store']().packet())); os.chdir(HERE)
def check(name, ok, detail=''): print(('ok   ' if ok else 'FAIL ') + name, '' if ok else '| %s' % (detail,)); ok or wrong.append(name)
FILES = dict(alpha=['alpha.txt', 'readme.txt'], beta=['beta.txt', 'readme.txt']); at = ['alpha']; held = []; slow = [False]; CUT = [False]; SAVED = dict(alpha={}, beta={})
def folder(): return dict(folder=dict(path='/x/' + at[0], name=at[0].title(), shown='~/' + at[0], trusted=True, state=SAVED[at[0]]), recent=[['/x/' + n, n.title(), True] for n in FILES])
def status(n): return dict(trusted=True, repo=True, branch=n, prefix='', staged=[[n + '.txt', 'M']], changed=[], conflicts=[], upstream='', ahead=0, behind=0)
def app(page, x):
    if x['action'] != 'dev' or 'id' not in x: return
    op, a, here = x['op'], x.get('args') or {}, (x.get('root') or '').split('/')[-1]; ok = {}
    if op == 'open': at[0] = a['path'].split('/')[-1]; ok = folder()
    elif op == 'start': ok = folder()
    elif op == 'tree': ok = dict(entries=[[f, False, False] for f in FILES[here]], more=0)
    elif op == 'status': ok = status(here)
    elif op == 'read': ok = dict(text=here + ': ' + a['path'], hash='h', ends='lf')
    elif op == 'search': ok = dict(hits=[['found-in-%s.txt' % here, 1, 0, 'Miller']], files=1)
    elif op == 'log': ok = dict(log=[])
    elif op == 'names': ok = dict(files=[], cut=CUT[0])
    elif op == 'tools': ok = dict(said='macOS asks now, in a window of its own.')
    elif op == 'commit': ok = dict(commit='abc')
    page.asked.append((op, a)); answer = dict(dev=dict(id=x['id'], ok=ok))
    held.append((here, answer)) if slow[0] == op or op == 'status' and slow[0] is True else page.say(answer)
def release(): slow[0] = False; [p.say(a) for _, a in held]; held.clear(); p.turn(.2)
# The window tests copy tests/ beside the app: a file with the name of one of the app's would take its place there.
both = sorted({f.name for f in HERE.glob('tests/*.*')} & {f.name for f in HERE.glob('*.*')}); check('no test file has the name of a file of the app', not both, both)
SEEN = "$('foldername').textContent+' | '+[...devlist.querySelectorAll('.leaf')].map(a=>a.textContent).join(' ')+' | '+devlist.innerText"
def go(name): p.js("void openFolder('/x/%s');1" % name); p.turn(.3)
Page.asked = []; p = Page(app, STATE); p.js('void codeMode(true);1'); p.until("dev.status&&!!dev.cache.get('')", 'the first folder'); p.turn(.2); s = p.js(SEEN); check('the first folder', 'Alpha' in s and 'alpha.txt' in s, s)

slow[0] = True; go('beta'); s = p.js(SEEN); check('Git is slow: title and list are those of the new folder at once', s.startswith('Beta') and 'beta.txt' in s and 'alpha.txt' not in s, s)
release(); check('and Git comes later', p.js("dev.status?.branch") == 'beta', p.js("dev.status?.branch"))
p.js("dev.list='git';drawSide();$('commitbox').value='New prices for Miller';$('commitbox').oninput();1"); go('alpha'); p.js("dev.list='git';drawSide();1"); check('a commit message begun in one folder is not offered in another', p.js("$('commitbox').value") == '', p.js("$('commitbox').value"))
go('beta'); p.js("dev.list='git';drawSide();1"); check('it is there again in its own', p.js("$('commitbox').value") == 'New prices for Miller', p.js("$('commitbox').value"))
for n in SAVED: SAVED[n] = dict(list='search')
p.js("showList('search');$('devfind').value='Miller';$('devfind').dispatchEvent(new KeyboardEvent('keydown',{key:'Enter'}));1"); p.until("devlist.innerText.includes('found-in-beta')", 'hits'); go('alpha'); s = p.js(SEEN); check('nor what was found in the other', 'found-in-beta' not in s and p.js("$('devfind')?.value") == '', s)
# Git of the first folder answers after the second one is open
for n in SAVED: SAVED[n] = dict(list='files', open=[FILES[n][0]])
slow[0] = True; p.js("dev.list='files';void refreshAll();1"); p.turn(.1); go('beta'); slow[0] = False; late = [a for h, a in held if h == 'alpha']; mine = [a for h, a in held if h == 'beta']; held.clear(); [p.say(a) for a in mine]; p.turn(.1); [p.say(a) for a in late]; p.turn(.2)
check('a late answer about the old folder is not shown for the new one', p.js("dev.status?.branch") == 'beta', p.js("dev.status?.branch"))
check('files that were open come back although Git is slow', p.js("dev.tabs.map(t=>t.text).join()") == 'beta: beta.txt', p.js("dev.tabs.map(t=>t.text).join()"))
slow[0] = True; go('alpha'); check('also then', p.js("dev.tabs.map(t=>t.text).join()") == 'alpha: alpha.txt', p.js("dev.tabs.map(t=>t.text).join()")); go('beta'); release()
check('two changes in a row end with one folder', p.js("dev.tabs.map(t=>t.text).join()") == 'beta: beta.txt' and p.js(SEEN).startswith('Beta') and 'alpha.txt' not in p.js(SEEN), (p.js("dev.tabs.map(t=>t.text).join()"), p.js(SEEN)))
FILES['beta'].append('new.txt'); slow[0] = True; p.js('void refreshAll();1'); p.turn(.2); check('a new file appears although Git is slow', 'new.txt' in p.js(SEEN), p.js(SEEN)); release()
check('a full folder is never called empty while it is read', p.js("(()=>{let k=dev.cache;dev.cache=new Map();drawSide();let s=devlist.innerText;dev.cache=k;drawSide();return !s.includes('empty')})()"))
# a project of its own inside the folder: Git names it with a sign at the end
p.js("dev.status={...dev.status,staged:[],changed:[['parts/inner/','?'],['alone.txt','M']]};dev.list='git';drawSide();1"); s = p.js(SEEN); names = "[...devlist.querySelectorAll('.leaf')].filter(a=>a.textContent.includes('%s')).map(a=>[...a.querySelectorAll('button')].map(b=>b.title).join('|')).join()"
check('a project inside the folder has its name in the list', 'inner' in s, s); check('and no button that throws the whole project away', 'Discard' not in p.js(names % 'inner') and 'Discard' in p.js(names % 'alone'), (p.js(names % 'inner'), p.js(names % 'alone')))

# ---- what Git needs and does, in words
def git(**more):
    p.js("modal.open&&modal.close();dev.message='';dev.status=%s;dev.list='git';devlist.replaceChildren();drawSide();1" % json.dumps(dict(status('beta'), **more))); p.asked.clear()
def press(where, label): p.js("[...%s.querySelectorAll('button')].find(b=>b.innerText.trim()===%s).click();1" % (where, json.dumps(label))); p.turn(.2)
ALL = '$("devlist").innerText'
git(); p.js("dev.status={trusted:true,tools:false};devlist.replaceChildren();drawSide();1"); check('without Apple\'s tools: one sentence and a button', "Git needs Apple's free command line tools" in p.js(ALL) and 'xcode' not in p.js(ALL).lower(), p.js(ALL))
press('devlist', "Install Apple's tools"); check('the button asks macOS for them', [o for o, _ in p.asked if o == 'tools'] == ['tools'] and 'macOS asks now' in p.js('notice.innerText'), (p.asked, p.js('notice.innerText')))
git(prefix='shop/', staged=[['shop/in.txt', 'M'], ['prices/secret.txt', 'A']], stagedMore=3); s = p.js(ALL).replace('OUTSIDE THIS FOLDER', 'outside this folder'); check('files outside the folder are named as such, with their place', 'outside this folder' in s and 'prices/secret.txt' in s and s.index('in.txt') < s.index('outside this folder') < s.index('prices/secret.txt'), s); check('the button counts everything that goes into the commit', 'Commit 5 files' in s, s); check('and says that more is not shown', '3 more are not shown' in s, s)
git(prefix='shop/', staged=[['prices/secret.txt', 'A']], stagedMore=0); s = p.js(ALL).replace('OUTSIDE THIS FOLDER', 'outside this folder'); check('also when nothing inside is part of it', 'outside this folder' in s and 'Commit 1 file' in s, s)
git(staged=[], inner=['shop', 'tools/x']); s = p.js(ALL); check('projects of their own are named', 'shop' in s and 'tools/x' in s and 'of their own' in s and 'Nothing has changed' in s, s)
git(staged=[], inner=['shop']); check('one of them, in the singular', 'it is a project of its own: shop' in p.js(ALL), p.js(ALL))
git(who=dict(name='cool', email='', known=False)); p.js("$('commitbox').value='First';$('commitbox').oninput();1"); press('devlist', 'Commit 1 file'); s = p.js("modal.open?modal.innerText:''")
check('before the first commit it asks for a name, and says who can read it', 'everyone who gets a copy' in s and not [o for o, _ in p.asked if o == 'commit'] and p.js("[...modal.querySelectorAll('input')].map(i=>i.value).join('|')") == 'cool|', (s, p.asked))
p.js("let who=modal.querySelectorAll('input');who[0].value=' ';who[0].oninput();1"); check('no commit without a name', p.js("[...modal.querySelectorAll('button')].find(b=>b.innerText.trim()==='Save and commit').disabled"))
p.js("who[0].value='Ada';who[0].oninput();who[1].value='ada@example.test';1"); press('modal', 'Save and commit'); check('then the commit follows', [(o, a) for o, a in p.asked if o in ('identify', 'commit')] == [('identify', dict(name='Ada', email='ada@example.test')), ('commit', dict(text='First'))], p.asked)
git(who=dict(name='Ada', email='', known=True)); p.js("$('commitbox').value='Second';$('commitbox').oninput();1"); slow[0] = 'commit'; press('devlist', 'Commit 1 file'); check('a known name: no question', not p.js('modal.open') and [o for o, _ in p.asked if o == 'commit'] == ['commit'], p.asked)
check('it cannot be pressed twice', p.js("[...devlist.querySelectorAll('button')].find(b=>b.innerText.trim()==='Commit 1 file').disabled")); check('no word about waiting at first', 'Git is working' not in p.js(ALL)); p.turn(1.2); check('a long step says that Git is working', 'Git is working' in p.js(ALL), p.js(ALL)); release(); p.turn(.3); check('and no longer when it is done', 'Git is working' not in p.js(ALL) and 'Committed abc' in p.js('notice.innerText'), (p.js(ALL), p.js('notice.innerText')))
for cut, word in ((True, 'not every file was looked at'), (False, 'No file has that name.')):
    CUT[0] = cut; p.js("modal.open&&modal.close();quickOpen();1"); p.turn(.2); check('no hit by name' + (', in a folder that is too large' if cut else ''), word in p.js('modal.innerText'), p.js('modal.innerText'))
p.js('modal.close();1')
T.cleanup(); print('PASS the Code page and another folder' if not wrong else '%d FAILED' % len(wrong)); sys.exit(bool(wrong))

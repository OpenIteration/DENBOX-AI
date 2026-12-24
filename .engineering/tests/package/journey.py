"""The way of a person with the packaged apps: a new installation, an update over an older version with chats, files, settings and a chosen model, the
way back, a removal, and data brought back from a backup. Usage: journey.py <older .dmg or .app> <newer .dmg or .app> [--no-window]
Not part of the regression: it needs built images. Everything happens in one temporary folder, and nothing is installed.
REAL: both apps as they come out of the image, with their own launcher, Python and model engine; every start and end; the window of the newer one.
SIMULATED: the person. The home folder is made up, on the same Mac and for the same user; "Applications" is a folder in it. The older version's own code
writes the data, instead of somebody typing. The Trash is a folder. The model is tiny, with random weights, so its answers mean nothing;
DENBOX_MODEL_FOLDER=<folder> takes a real MLX model instead (cloned, never changed).
NOT SHOWN by it: what macOS says about a downloaded app, /Applications, another Mac or user, older macOS.
A sandbox denies the network, the Keychain, the Trash and the real data folders. DENBOX_GPU_LOCK=<folder> is made while a real model answers."""
import hashlib, json, os, pathlib, plistlib, pwd, shutil, signal, sqlite3, subprocess, sys, tempfile, time, zipfile
P = pathlib.Path; old, new = (P(a).resolve() for a in sys.argv[1:3]); repo = P(__file__).resolve().parents[3]; real = P(pwd.getpwuid(os.getuid()).pw_dir); bad = 0
T = P(tempfile.mkdtemp(prefix='DENBOXJourney.')).resolve(); home = T / 'home'; spot = home / 'Applications/DENBOX AI.app'; data = home / 'Library/Application Support/DENBOX AI'
OWN = [real / 'Library/Application Support/DENBOX AI', real / 'Library/Application Support/HarborLocal', real / '.omlx']
BOX = '(version 1)(allow default)(deny network*)(allow network* (local unix))(deny mach-lookup (global-name "com.apple.SecurityServer") (global-name "com.apple.securityd.xpc") (global-name "com.apple.securityd"))(deny process-exec (literal "/usr/bin/security"))' + \
    ''.join('(deny file-read* file-write* (subpath "%s"))' % p for p in (*OWN, real / 'Library/Keychains', real / '.Trash'))
base = {k: v for k, v in os.environ.items() if not k.startswith(('HARBOR_', 'PYTHON', 'DENBOX_'))} | dict(HOME=str(home), CFFIXED_USER_HOME=str(home), DENBOX_HOME=str(data), DENBOX_RUNTIME=str(T / 'none'), DENBOX_NO_KEYCHAIN='1', TMPDIR=str(T))
own = lambda: [(p.exists(), p.stat().st_mtime if p.exists() else 0) for p in OWN]


def check(name, ok, detail=''):
    global bad; print(('PASS  ' if ok else 'FAIL  ') + name + ('' if ok else ' | ' + str(detail)[:900]), flush=True); bad += not ok


def put(src):
    """Replaces the app at its place, as dragging another version over it does. Returns the version it says it is."""
    shutil.rmtree(spot, ignore_errors=True); spot.parent.mkdir(parents=True, exist_ok=True); mnt = T / 'mnt'; mnt.mkdir(exist_ok=True); image = src.suffix == '.dmg'
    if image: subprocess.run(['hdiutil', 'attach', '-quiet', '-nobrowse', '-readonly', '-mountpoint', mnt, src], check=True)
    try: subprocess.run(['ditto', mnt / 'DENBOX AI.app' if image else src, spot], check=True)
    finally: image and subprocess.run(['hdiutil', 'detach', '-quiet', mnt])
    return plistlib.loads((spot / 'Contents/Info.plist').read_bytes())['CFBundleShortVersionString']


def picture():
    """Who the app is for macOS, and the colours of the picture that Finder and the Dock get for it: asked by a new process each time, as after a restart."""
    code = ('import AppKit as A,json,sys;i=A.NSWorkspace.sharedWorkspace().iconForFile_(sys.argv[1]);r=A.NSBitmapImageRep.alloc().initWithBitmapDataPlanes_pixelsWide_pixelsHigh_bitsPerSample_samplesPerPixel_hasAlpha_isPlanar_colorSpaceName_bytesPerRow_bitsPerPixel_(None,64,64,8,4,True,False,A.NSDeviceRGBColorSpace,0,0);'
            'A.NSGraphicsContext.setCurrentContext_(A.NSGraphicsContext.graphicsContextWithBitmapImageRep_(r));i.drawInRect_(((0,0),(64,64)));c=[r.colorAtX_y_(x,y) for x in range(64) for y in range(64)];c=[(k.redComponent(),k.greenComponent(),k.blueComponent()) for k in c if k.alphaComponent()>.8];'
            'print(json.dumps([sum(q>.6 and g>.4 and b<.45 for q,g,b in c)/len(c),sum(b>q+.22 and b>g+.12 for q,g,b in c)/len(c)]))')
    r = subprocess.run([sys.executable, '-IB', '-c', code, spot], capture_output=True, text=True)
    return plistlib.loads((spot / 'Contents/Info.plist').read_bytes())['CFBundleIdentifier'], *([round(x, 2) for x in json.loads(r.stdout)] if r.returncode == 0 else [r.stderr[-300:], 1])


left = lambda: [l for l in subprocess.run(['ps', '-axo', 'pid=,command='], capture_output=True, text=True).stdout.splitlines() if str(T) in l and 'journey.py' not in l]


def start(force=0):
    """Opens the app and quits it. force: ends it by force after that many seconds. Returns whether all was well, and the details."""
    log = data / 'app.log'; size = log.stat().st_size if log.exists() else 0
    p = subprocess.Popen(['/usr/bin/sandbox-exec', '-p', BOX, str(spot / 'Contents/MacOS/DENBOX AI')], env=base | dict(DENBOX_HEADLESS='1'), start_new_session=True, stdout=-3, stderr=-3, cwd='/'); time.sleep(force or 9); up = p.poll() is None
    if up: os.killpg(p.pid, signal.SIGKILL if force else signal.SIGTERM)
    try: p.wait(timeout=10); how = 'ended'
    except subprocess.TimeoutExpired: os.killpg(p.pid, signal.SIGKILL); p.wait(); how = 'had to be killed'
    for _ in range(30):
        if not left(): break
        time.sleep(.3)
    said = log.read_text()[size:] if log.exists() else 'no log'; s = data / 'session.json'; clean = s.exists() and json.loads(s.read_text()).get('clean') is True
    return up and how == 'ended' and (clean or bool(force)) and 'Traceback' not in said and not left(), (up, how, clean, left(), said[-600:])


def run(where, code, *a, seconds=115):
    """Runs a few lines with the Python and the program files of the app that is installed, in the data folder `where`."""
    r = subprocess.run(['/usr/bin/sandbox-exec', '-p', BOX, str(spot / 'Contents/Resources/runtime/bin/python3'), '-IB', '-c', code, *map(str, a)], cwd=where, env=base, capture_output=True, text=True, timeout=seconds)
    if r.returncode: sys.exit('A step of the test itself did not work:\n' + r.stderr[-1500:])
    return r.stdout.strip()


def content(where=None):
    """What belongs to the person: every row of every database, and every file with its checksum. Not the links to the program, logs and marks of a session."""
    where = where or data; rows, files = {}, {}
    for f in sorted(where.rglob('*')):
        n = str(f.relative_to(where))
        if f.is_symlink() or not f.is_file() or n.split('/')[0] in ('Backups', 'trashed') or n in ('app.log', 'app.log.1', 'health.jsonl', 'resources.jsonl', 'speed.json', 'session.json', 'instance', 'gpu.lock') or n.endswith(('-wal', '-shm', '-journal')): continue
        if f.suffix != '.db': files[n] = hashlib.sha256(f.read_bytes()).hexdigest() if f.stat().st_size < 2**28 else f.stat().st_size; continue
        db = sqlite3.connect(f); db.execute('pragma query_only=1'); db.row_factory = sqlite3.Row
        try:
            assert db.execute('pragma integrity_check').fetchone()[0] == 'ok', n
            for t, bare in db.execute("select name,wr from pragma_table_list where schema='main' and type='table' and name not like 'sqlite_%'").fetchall():   # not the search index, which is made from the rest
                rows[n + ' ' + t] = [{'#': i} | dict(r) for i, r in enumerate(db.execute('select * from "%s"' % t))] if bare else [dict(r) for r in db.execute('select rowid as "#",* from "%s"' % t)]
        finally: db.close()
    return rows, files


def lost(was, now):
    """Everything that was there and is not there any more, or not the same. What a newer version adds is no loss."""
    out = [n for n in was[1] if now[1].get(n) != was[1][n]]
    for t, rows in was[0].items():
        by = 'k' if t == 'history.db settings' else '#'   # a setting is known by its name. One that the app writes again, as local.seen at every start, gets another row number
        have = {r[by]: r for r in now[0].get(t, [])}
        for r in rows: out += [(t, r[by], k, v if len(str(v)) < 80 else '…', have.get(r[by], {}).get(k, 'gone')) for k, v in r.items() if (k != '#' or by == '#') and have.get(r[by], {}).get(k, 'gone') != v]
    return out


# What somebody has after some weeks, written by the older version's own code. All of it is made up.
MADE = r'''
import json,os,pathlib,runpy,shutil,sys,types
P=pathlib.Path;mod=lambda n:types.SimpleNamespace(**runpy.run_path(n));S=mod('store.py');s,aside=S.opened();assert not aside;db=s.db;at=mod('attachments.py');do=lambda a,**k:s.manage(dict(action=a,**k));P('in').mkdir()
def say(q,a,files=(),chosen=(),kind='',**stats):
 i=s.submit(q,None,list(chosen),[],at.DRAFTS)[0] if chosen else s.insert(q,None,kind);kept=json.loads(db.execute('select files from turns where id=?',(i,)).fetchone()[0])
 for end,body in files:n='Harbor-%d%s'%(i,end);P('artifacts',n).write_bytes(body.encode());kept.append(n)
 db.execute('update turns set partial=null,response=?,files=?,stats=? where id=?',(a,json.dumps(kept),json.dumps(dict(dict(model='Small',tokens=9,speed=40.0),**stats)),i));db.commit();return i
def new(title,**k):
 do('new',**k)
 if title:do('update',id=s.current,key='title',value=title)
 return s.current
def add(name,body):
 p=P('in',name);p.write_bytes(body);c=at.stage(p,name);s.stage(s.current,c);return c
g=s.current;first=say('What do I plant in March?','Radishes, spinach and carrots: Zwiebelturm.');do('update',id=g,key='title',value='The garden');do('update',id=g,key='project',value='House & garden');do('update',id=g,key='pin',value=1)
from PIL import Image
Image.new('RGB',(40,30),(20,120,60)).save('in/bed.png');add('Plan äöü.txt','Bed 1: carrots Zwiebelturm\n'.encode());add('bed.png',P('in/bed.png').read_bytes());say('What does the plan say?','Carrots.',chosen=s.staged());say('As a table','Done.',files=[('.csv','Bed;Plant Zwiebelturm\n1;Carrots\n')])
do('branch',id=first);say('And in summer?','Tomatoes.')
new('From my documents');say('How long?','Twenty minutes [1].\n\n**Sources**\n\n- [1] Recipes.txt, page 1');new('',project='Case: Kestrel');say('Add the declaration','Added to case “Kestrel” as D1.')
new('Old things');say('Old?','An archived answer.');do('update',id=s.current,key='archive',value=1);new('Thrown away');say('Gone?','In the Trash.');do('trash',ids=[s.current]);new('');do('draft',id=s.current,text='A half-written “thought”');add('later.md',b'# Soup\n')
do('assistantSave',name='Cook',instructions='You cook.',docs=[]);do('promptSave',title='Letter',text='Write to {Name}.');do('memoryAdd',text='My name is Mira.',project='')
for k,v in {'setup.done':'1','theme':'Dark','size':'Large','send':'Return','power':'Balanced','hub.context':'8192'}.items():s.setting(k,v)
P('skills/mine').mkdir(parents=True);P('skills/mine/SKILL.md').write_text('---\nname: mine\ndescription: My tone\n---\nBe brief.\n')
kn=mod('knowledge.py');K=kn.connect();rd=mod('caseingest.py');P('in/Recipes.txt').write_text('Onion soup: 500 g of onions.\n\nCook for twenty minutes, says Zwiebelturm.\n');kn.add(K,P('in/Recipes.txt'),'Recipes.txt',rd);K.close()
P('in/Declaration.txt').write_text('Declaration of Mira Kestrel\n\n1. I live at 1 Example Street.\n2. The rope was cut on 3 March.\n');print(rd.ingest('Kestrel','in/Declaration.txt','Declaration.txt')[:40])
x=mod('extend.py').Extend(db,print,vault=object());i=x.save(dict(name='Garden shop',kind='program',target='/bin/echo hello',net=True));db.execute('update links set isOn=1 where id=?',(i,))
key,kind=sys.argv[1:];hub=mod('models.py');at_=P('models',key);hub.update(key,repo='made-up/Small',commit='c'*40,path=str(at_.resolve()),kind=kind,runtime='bundled',size=sum(f.stat().st_size for f in at_.rglob('*') if f.is_file()),state='READY');hub.set_active(key)
db.commit();db.close();shutil.rmtree('in')
v=mod('backup.py').make('../../../backup.zip','older');print(v['chats'],'chats',v['messages'],'messages')
'''
# The tiny model of tests/qualify_mlx.py, made on the processor
TINY = '''import ast,json,os,pathlib,sys
import mlx.core as mx
mx.set_default_device(mx.cpu);P=pathlib.Path;ns=dict(mx=mx,json=json,P=P,os=os,pathlib=pathlib)
for n in ast.parse(open(sys.argv[1]).read()).body:
 if isinstance(n,ast.FunctionDef) and n.name in ('tokenizer','tiny') or isinstance(n,ast.Assign) and any(getattr(x,'id','') in ('CALLS','MARKS','TEMPLATES') for x in n.targets):exec(compile(ast.Module([n],[]),'tiny','exec'),ns)
ns['tiny'](P(sys.argv[2]),'text')'''
KEY = 'made-up__Small@' + 'c' * 12
PAGE = """<script>const wait=ms=>new Promise(r=>setTimeout(r,ms)),log=[],check=(n,ok,d='')=>log.push([n,!!ok,String(d).slice(0,400)]);
const until=async(f,what,ms=20000)=>{let t=Date.now();while(!f()){if(Date.now()-t>ms)throw Error('timeout: '+what+' | '+(modal.open?modal.innerText:document.body.innerText).slice(0,250));await wait(80)}await wait(150)},row=t=>[...rooms.querySelectorAll('.room')].find(r=>r.innerText.trim()===t);
setTimeout(async()=>{try{
 await until(()=>all.length&&route,'the chats');await wait(900);check('no question or first screen is in the way',!modal.open,modal.innerText);
 check('the typed text and the file that waited are at the message box',q.value==='A half-written “thought”'&&attachbar.innerText.includes('later.md'),q.value+' | '+attachbar.innerText);
 check('the look and the size of the text are as chosen',prefs.theme==='Dark'&&prefs.size==='Large',JSON.stringify(prefs).slice(0,200));
 row('The garden').querySelector('button').click();await until(()=>heading.textContent==='The garden','the chat');let a=[...thread.querySelectorAll('.assistant')].map(x=>x.innerText);
 check('the chat shows its answers and its files',a.length===3&&a[0].includes('Zwiebelturm')&&thread.innerText.includes('Plan äöü.txt')&&thread.innerText.includes('.csv'),thread.innerText.slice(0,300));
 check('the chosen model is still the chosen one',JSON.stringify(route).includes('Small'),JSON.stringify(route).slice(0,300));post('snapshot',{file:'journey'});await wait(900);
 q.value='What do I plant in April?';q.oninput();go.click();await until(()=>busy||rows.length===4,'the question is taken');await until(()=>!busy&&rows.length===4&&rows.at(-1)[2],'an answer',80000);let r=rows.at(-1);
 check('it answers a new question in the old chat',r[2].length>0&&!/could not|not enough|needs about|choose a model/i.test(r[2]),r[2].slice(0,200)+' | '+notice.textContent);log.push(['answer',true,r[2].slice(0,120)])
}catch(e){log.push(['the window',false,e.message])}post('test',{result:JSON.stringify(log)})},900)</script>"""


def window():
    """The real window with the program files, the Python and the engine of the installed app, on a copy of the data. Only the hooks of tests/stage.py are added."""
    d = T / 'window'; d.mkdir(); links = lambda w, names: [n for n in names if P(w, n).is_symlink() or n in ('app.log', 'instance')]; shutil.copytree(data, d, dirs_exist_ok=True, ignore=links)
    for f in (repo / 'tests').iterdir():
        if f.is_file(): shutil.copy(f, d)
    for f in (spot / 'Contents/Resources/denbox').iterdir():
        if f.name not in ('MANIFEST.sha256', '__pycache__'): (shutil.copytree if f.is_dir() else shutil.copy)(f, d / f.name)
    shutil.copy(repo / 'bundle.py', d); shutil.copy(d / 'release.py', d / 'studio.py'); (d / 'denbox-runtime').symlink_to(spot / 'Contents/Resources/runtime'); (d / 'gpu.lock').touch(); [(d / x).mkdir(exist_ok=True) for x in ('fixtures', 'artifacts', 'hf-local')]
    for f in (d / 'models/registry.json', d / 'active-model.json'): f.write_text(f.read_text().replace(str(data), str(d)))
    go = lambda *a, seconds: subprocess.run(['/usr/bin/sandbox-exec', '-p', BOX, str(d / 'denbox-runtime/bin/python3'), *a], cwd=d, env=base, capture_output=True, text=True, timeout=seconds); go('-I', 'stage.py', seconds=30).check_returncode()
    s = (d / 'stageapp.py').read_text(); a = "extends['Vault'](str(pathlib.Path('test.keychain').resolve()))"; assert s.count(a) == 1   # no keychain at all, not even a throwaway one
    (d / 'stageapp.py').write_text(s.replace(a, "type('V',(),dict(kept={},get=lambda s,k:s.kept.get(k),put=lambda s,k,v:s.kept.update({k:v}),drop=lambda s,k:s.kept.pop(k,None)))()")); (d / 'journey.html').write_text(PAGE)
    r = shared(lambda: go('-IB', 'stageapp.py', 'journey.html', 'run', seconds=150)); rows = json.loads(next((l for l in r.stdout.splitlines() if l.startswith('[[')), '[["the window gives a result",false,""]]'))
    for n, ok, why in rows: print('      it said: ' + repr(why)) if n == 'answer' else check('window: ' + n, ok, why + r.stderr[-300:])
    keep = os.environ.get('DENBOX_SHOTS')
    if keep: P(keep).mkdir(parents=True, exist_ok=True); [shutil.copy(p, keep) for p in d.glob('journey*.png')]
    return content(d)


def shared(what):
    lock = os.environ.get('DENBOX_GPU_LOCK')
    if not lock or not os.environ.get('DENBOX_MODEL_FOLDER'): return what()   # the tiny one answers in a moment
    for _ in range(300):
        try: os.mkdir(lock); break
        except FileExistsError: time.sleep(2)
    else: sys.exit('Somebody else uses the model hardware. Nothing more was run.')
    try: return what()
    finally: os.rmdir(lock)


before = own()
try:
    home.mkdir(); print('PART  a new installation')
    v = put(new); ok, why = start(); check(v + ' starts without data, then Quit: nothing left running', ok, why)
    c = content(); check('it made an empty history and chose no model by itself', c[0].get('history.db turns') == [] and not (data / 'active-model.json').exists() and not list(data.glob('models/*@*')), c[1])
    check('the data folder is for this user only', data.stat().st_mode & 0o77 == 0, oct(data.stat().st_mode)); ok, why = start(); check('it starts a second time', ok, why)
    shutil.rmtree(home); home.mkdir()

    print('PART  an update over the older version'); u = put(old); ok, why = start(); check(u + ' starts without data', ok, why); (data / 'models').mkdir(exist_ok=True); given = os.environ.get('DENBOX_MODEL_FOLDER')
    if given: subprocess.run(['/bin/cp', '-cRL', given, data / 'models' / KEY], check=True)
    else: run(data, TINY, repo / 'tests/qualify_mlx.py', data / 'models' / KEY)
    kind = 'vision' if given and 'vision_config' in json.loads((data / 'models' / KEY / 'config.json').read_text()) else 'text'; print('      ' + run(data, MADE, KEY, kind).replace('\n', '; '))
    was = picture(); ok, why = start(); check(u + ' runs with chats, files, settings and a chosen model', ok, why); want = content(); print('      %d rows in %d tables, %d files' % (sum(map(len, want[0].values())), len(want[0]), len(want[1])))
    same = lambda now: lost(want, now)
    v = put(new); ok, why = start(force=2); check(v + ' over it: the first start is ended by force after two seconds', ok, why); check('nothing is lost by that', not same(content()), same(content()))
    now = picture(); check('it is the same app for macOS, and its picture is Denbo, not the one before', now[0] == was[0] == 'local.denbox.ai' and isinstance(now[1], float) and now[1] > .05 and now[2] < .05, (was, now)); print('      yellow and blue in the picture: %s before, %s now' % (was[1:], now[1:]))
    ok, why = start(); check(v + ' starts, then Quit: nothing left running', ok, why); check('every chat, file and setting and the chosen model are as they were', not same(content()), same(content()))
    if '--no-window' in sys.argv: print('SKIP  the window')
    else:
        d = [x for x in same(window()) if x not in ('models/registry.json', 'active-model.json') and not (isinstance(x, tuple) and (x[0] == 'history.db settings' or x[0] == 'history.db rooms' and x[2] == 'updated'))]   # those hold the place of the copy, the open chat and the time of the new question
        check('after using the window, every earlier message and file is still there', not d, d)
    print('PART  the way back'); put(old); ok, why = start(); check(u + ' starts with data that ' + v + ' used', ok, why); check('every chat, file and setting is there', not same(content()), same(content())); put(new); ok, why = start(); check(v + ' once more', ok and not same(content()), (why, same(content())))

    print('      ' + run(data, "import runpy;v=runpy.run_path('backup.py')['make']('../../../backup-new.zip','newer');print(v['chats'],'chats',v['messages'],'messages in a backup of the newer version')"))

    print('PART  a removal'); shutil.rmtree(spot); check('without the app, the data stays', not same(content()), same(content())); outside = sorted(str(p.relative_to(home)) for p in (home / 'Library').rglob('*') if p.is_file() and data not in p.parents); print('      beside the data folder: ' + (', '.join(sorted({'/'.join(n.split('/')[:3]) for n in outside})) or 'nothing'))
    put(new); ok, why = start(); check('installed again, it opens the same data', ok and not same(content()), (why, same(content())))
    word = 'Zwiebelturm'.encode(); check('nothing of the chats lies beside the data folder', not [n for n in outside if word in (home / n).read_bytes()], outside); there = lambda: sorted(str(f.relative_to(data)) for f in data.rglob('*') if f.is_file() and not f.is_symlink() and word in f.read_bytes())
    check('the test sees what is in the data', len(there()) >= 4, there()); trashed = T / 'trashed'; trashed.mkdir()
    print('      ' + run(data, "import json,pathlib,runpy,shutil,sys;B=runpy.run_path('backup.py');B['schedule_removal'](list(B['_GROUP']));r=B['apply_removal'](lambda p:shutil.move(str(p),sys.argv[1]+'/'+pathlib.Path(p).name));print(json.dumps(dict(groups=r['groups'],failed=r['failed'])));assert not r['failed']", trashed))
    check('"Remove data", everything ticked: no word of the chats, files, documents or cases is left', not there(), there()); check('no model is left', not list(data.glob('models/*@*')), list(data.glob('models/*'))); check('it all lies in the Trash, from where it can be put back', all((trashed / n).exists() for n in ('history.db', 'artifacts', 'cases', 'knowledge', 'models', 'skills')), os.listdir(trashed))
    ok, why = start(); check('the next start is like the first one', ok and content()[0].get('history.db turns') == [] and not there(), (why, there()))

    print('PART  data brought back on a new installation')
    for name, by in (('backup.zip', u), ('backup-new.zip', v)):
        shutil.rmtree(data); ok, why = start(); check(v + ' starts without data', ok, why); inside = set(zipfile.ZipFile(home / name).namelist())
        run(data, "import runpy,sys;B=runpy.run_path('backup.py');B['stage'](sys.argv[1]);B['confirm']()", home / name); ok, why = start(); check('the start after "Restore" brings the backup made by ' + by + ' back', ok, why)
        d = same(content()); gone = sorted(x for x in d if isinstance(x, str) and x not in inside and not x.startswith(('models/', 'active-model'))); d = [x for x in d if not isinstance(x, str) or x in inside]
        off = [x for x in d if isinstance(x, tuple) and x[0] == 'history.db links' and x[2:] == ('isOn', 1, 0)]; d = [x for x in d if x not in off]; check('the connection is there and off until the person switches it on', len(off) == 1, d); check('every chat, document and case is there, and every file that was in the backup', not d, d); print('      not in this backup: ' + (', '.join(gone) or 'nothing but the models'))
        if by == v: check('a backup of ' + v + ' leaves out nothing of the person but the models', not gone, gone)
        check('the app does not pretend that a model is there', not list(data.glob('models/*@*')) and not (data / 'active-model.json').exists())
    check('the app itself is unchanged', subprocess.run(['codesign', '--verify', '--strict', '--deep', spot], capture_output=True).returncode == 0); check('nothing is left running', not left(), left()); check('the real DENBOX, Harbor and oMLX folders were not touched', own() == before)
finally:
    for l in left(): os.kill(int(l.split()[0]), signal.SIGKILL)   # only processes started from this temporary folder
    shutil.rmtree(T, ignore_errors=True)
print('PASS the way of a person, simulated on one Mac' if not bad else '%d FAILED' % bad); sys.exit(bool(bad))

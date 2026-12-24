"""The Code page together with the real devspace.py and Git: a folder inside a project, a project inside it, the first name, a commit. Everything is in a made-up folder; the page
runs in WebKit without a window (pagerig.py); macOS is not asked for anything."""
import json, os, pathlib, queue, runpy, sqlite3, subprocess, sys, tempfile
sys.dont_write_bytecode = True; HERE = pathlib.Path(__file__).resolve().parents[1]; os.chdir(HERE); Page = runpy.run_path('tests/pagerig.py')['Page']; wrong = []
def check(name, ok, detail=''): print(('ok   ' if ok else 'FAIL ') + name, '' if ok else '| %s' % (detail,)); ok or wrong.append(name)
T = tempfile.TemporaryDirectory(); t = pathlib.Path(T.name).resolve(); os.environ.update(HOME=str(t), GIT_CONFIG_NOSYSTEM='1', GIT_CONFIG_GLOBAL=os.devnull)
os.chdir(T.name); S = runpy.run_path(str(HERE / 'store.py'))['Store'](); S.db.execute("insert into turns(id,room,slot,question,response,files) values(1,?,1,'Hello','Hi','[]')", (S.current,)); S.db.commit(); STATE = json.loads(json.dumps(S.packet())); os.chdir(HERE)
root = t / 'shop'; (root / 'site').mkdir(parents=True); (root / 'site/index.html').write_text('new\n'); (root / 'prices.txt').write_text('1\n'); inner = root / 'site/tool'; inner.mkdir(); (inner / 'x.txt').write_text('x\n')
g = lambda *a, at=root: subprocess.run(['git', *a], cwd=at, check=True, capture_output=True, text=True).stdout
g('init', '-q'); g('init', '-q', at=inner); g('-c', 'user.name=a', '-c', 'user.email=a@example.test', 'commit', '-qm', 'x', '--allow-empty', at=inner); g('add', 'prices.txt', 'site/index.html')
out = queue.Queue(); dev = runpy.run_path('devspace.py')['Dev'](sqlite3.connect(t / 'dev.db', check_same_thread=False), out.put, lambda p: None); FOLDER = dev.open(str(root / 'site')); dev.trust()
def app(page, x):
    if x['action'] == 'dev': dev.handle(x)
p = Page(app, STATE)
def turn(s):
    for _ in range(int(s / .05)):
        p.turn(.05)
        while not out.empty(): p.say(out.get())
def until(code, what):
    for _ in range(200):
        if p.js('!!(' + code + ')'): return
        turn(.05)
    raise AssertionError('timeout: ' + what + ' | ' + p.js('$("devlist").innerText'))
def press(where, label): p.js("[...%s.querySelectorAll('button')].find(b=>b.innerText.trim()===%s).click();1" % (where, json.dumps(label)))
p.js('void codeMode(true);1'); until('dev.status', 'the status'); p.js("dev.list='git';drawSide();1"); until("$('commitbox')", 'the Git page'); s = p.js('$("devlist").innerText').lower()
check('the file outside the folder is part of the commit and is named as outside', 'outside this folder' in s and 'prices.txt' in s and 'index.html' in s and 'commit 2 files' in s, s); check('the project inside is named, not offered', 'a project of its own: ' in s and 'tool' in s.split('a project of its own: ')[-1], s)
p.js("$('commitbox').value='First';$('commitbox').oninput();1"); press('devlist', 'Commit 2 files'); turn(.3); check('no name is known: it asks', p.js("modal.open&&modal.innerText.includes('everyone who gets a copy')"), p.js('JSON.stringify(dev.status.who)'))
p.js("{let i=modal.querySelectorAll('input');i[0].value='Ada';i[0].oninput();i[1].value='not an address'}1"); press('modal', 'Save and commit'); turn(1); check('an address that is none is refused, and the question stays', p.js('modal.open') and not p.js("notice.hidden"), p.js('notice.innerText')); s = p.js('notice.innerText'); check('the reason is above the dialog', p.js('modal.contains(notice)'), s)
p.js("modal.querySelectorAll('input')[1].value='ada@example.test';1"); press('modal', 'Save and commit'); until("!modal.open&&$('devlist').innerText.includes('Nothing has changed')", 'the commit'); check('committed, with that name', g('log', '-1', '--format=%an %ae %s').strip() == 'Ada ada@example.test First', g('log', '--format=%an %ae %s')); check('with both files and nothing of the inner project', sorted(g('show', '--name-only', '--format=', 'HEAD').split()) == ['prices.txt', 'site/index.html'], g('show', '--name-only', '--format=', 'HEAD'))
(root / 'site/index.html').write_text('newer\n'); g('add', '-A', 'site/index.html'); p.js('refreshGit().then(drawSide);1'); until("$('devlist').innerText.includes('Commit 1 file')", 'the second change'); p.js("$('commitbox').value='Second';$('commitbox').oninput();1"); press('devlist', 'Commit 1 file'); until("$('devlist').innerText.includes('Nothing has changed')", 'the second commit'); check('the second time it does not ask', g('log', '-1', '--format=%s').strip() == 'Second')
T.cleanup(); print('PASS the Code page with the real Git' if not wrong else '%d FAILED' % len(wrong)); sys.stdout.flush(); os._exit(bool(wrong))

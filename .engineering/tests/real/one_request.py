"""One request, three ways, with a real model: the app's own window, the command line and the local API on one data folder. Usage: one_request.py <folder of an MLX model>
Not part of the regression: it needs a model that is on this Mac already. Nothing is downloaded; the model is linked, not copied or changed.
REAL: the model and its test by the app's own code, the engine, the memory check, the program files, the window of the app with its page, the command line, the local API.
SIMULATED: the person (a script in the page presses Send and Stop). The window is transparent and not in the Dock. The data folder is made here and removed at the end.
A sandbox shuts every connection but 127.0.0.1, the Keychain, the Trash and the owner's data folders: what answers here answers without the internet."""
import http.client, json, os, pathlib, pwd, shutil, signal, socket, subprocess, sys, tempfile, time
P = pathlib.Path; repo = P(__file__).resolve().parents[3]; model = P(sys.argv[1]).resolve(); real = P(pwd.getpwuid(os.getuid()).pw_dir); T = P(tempfile.mkdtemp(prefix='DENBOXOne.')).resolve(); D = T / 'data'; bad = 0; numbers = {}
BOX = '(version 1)(allow default)(deny network*)(allow network* (local unix))(allow network-bind (local ip "localhost:*"))(allow network-inbound (local ip "localhost:*"))(allow network-outbound (remote ip "localhost:*"))(deny mach-lookup (global-name "com.apple.SecurityServer") (global-name "com.apple.securityd.xpc") (global-name "com.apple.securityd"))(deny process-exec (literal "/usr/bin/security"))' + \
    ''.join('(deny file-read* file-write* (subpath "%s"))' % p for p in (real / 'Library/Application Support/DENBOX AI', real / 'Library/Application Support/HarborLocal', real / '.omlx', real / 'Library/Keychains', real / '.Trash'))
env = {k: v for k, v in os.environ.items() if not k.startswith(('HARBOR_', 'PYTHON', 'DENBOX_'))} | dict(HOME=str(T / 'home'), CFFIXED_USER_HOME=str(T / 'home'), DENBOX_HOME=str(D), DENBOX_RUNTIME=str(T / 'none'), DENBOX_NO_KEYCHAIN='1')
signal.signal(signal.SIGINT, signal.default_int_handler)   # started in the background, a program would inherit that Control-C is ignored
def check(name, ok, detail=''):
    global bad; print(('PASS  ' if ok else 'FAIL  ') + name + ('' if ok else ' | ' + str(detail)[:900]), flush=True); bad += not ok
boxed = lambda *a: ['/usr/bin/sandbox-exec', '-p', BOX, str(D / 'denbox-runtime/bin/python3'), '-IB', *map(str, a)]
def go(*a, seconds=110, **k): return subprocess.run(boxed(*a), cwd=D, env=env, capture_output=True, text=True, timeout=seconds, **k)
cli = lambda *a, **k: go(D / 'cli.py', *a, stdin=subprocess.DEVNULL, **k); says = lambda *a: json.loads(cli(*a, '--json').stdout or 'null')
last = lambda r: json.loads(r.stdout.splitlines()[-1])
ADOPT = """import runpy,sys,json
D=runpy.run_path('desk.py')['Desk']('cli');M,H=D.models,D.hub;k=H['import_folder'](sys.argv[1],M.supported());r=M.test(k,D.link['Job']('test'),D.engine,lambda **v:None);H['set_active'](k);D.close();print(json.dumps(dict(r,key=k)))"""
PAGE = """<script>const wait=ms=>new Promise(r=>setTimeout(r,ms)),log=[],check=(n,ok,d='')=>log.push([n,!!ok,String(d).slice(0,400)]);
const until=async(f,what,ms=60000)=>{let t=Date.now();while(!f()){if(Date.now()-t>ms)throw Error('timeout: '+what+' | '+(modal.open?modal.innerText:document.body.innerText).slice(0,250));await wait(20)}};
const ask=async t=>{q.value=t;q.oninput();await until(()=>composerState()==='READY','ready');let n=rows.length;go.click();await until(()=>rows.length>n&&busy,'taken');return performance.now()};
setTimeout(async()=>{try{await until(()=>route,'the chats');await wait(900);let old=OLD;check('the chat of the last start is there',!old||rows.length===old,rows.length);
 if(!old){let t=await ask('What is the capital of France? Answer with one word.');await until(()=>!busy&&rows.at(-1)[2],'an answer');check('it answers',/Paris/.test(rows.at(-1)[2]),rows.at(-1)[2]);log.push(['whole answer in ms',true,Math.round(performance.now()-t)]);
  await ask('Write a very long story about a lighthouse, at least two thousand words.');await wait(60);let before=thread.innerText.length;await until(()=>thread.innerText.length>before+300||!busy,'words of the story');check('the story comes in pieces',busy,rows.length);t=performance.now();go.click();await until(()=>!busy,'Stop');check('Stop ends it',performance.now()-t<6000,performance.now()-t);log.push(['Stop in ms',true,Math.round(performance.now()-t)]);
  await ask('What is 2 + 3? Answer with the number only.');await until(()=>!busy&&rows.at(-1)[2],'an answer');check('the next question is answered',/5/.test(rows.at(-1)[2]),rows.at(-1)[2])}
}catch(e){log.push(['the window',false,e.message])}post('test',{result:JSON.stringify(log)})},900)</script>"""
def window(old=0):
    (D / 'one.html').write_text(PAGE.replace('OLD', str(old), 1)); r = go('stageapp.py', 'one.html', 'run', seconds=170); rows = json.loads(next((l for l in r.stdout.splitlines() if l.startswith('[[')), '[["the window gives a result",false,""]]'))
    for n, ok, why in rows:
        if n.endswith(' ms'): numbers['app: ' + n] = int(why)
        else: check('app: ' + n, ok, why + r.stderr[-500:])
try:
    # ---------- a data folder as the app has it
    D.mkdir(mode=0o700); (T / 'home').mkdir()
    for f in (repo / 'tests').iterdir():
        if f.is_file(): shutil.copy(f, D)
    for f in repo.iterdir():
        if f.name.startswith('.') or f.name in ('build', 'tests', 'docs', 'dist', 'package'): continue
        (shutil.copytree if f.is_dir() else shutil.copy)(f, D / f.name)
    (D / 'denbox-runtime').symlink_to((repo / 'build/runtime').resolve()); (D / 'gpu.lock').touch(); [(D / x).mkdir(exist_ok=True) for x in ('fixtures', 'artifacts', 'hf-local', 'models')]
    go('stage.py', seconds=30).check_returncode(); s = (D / 'stageapp.py').read_text()
    for a, b in (("extends['Vault'](str(pathlib.Path('test.keychain').resolve()))", "type('V',(),dict(kept={},get=lambda s,k:s.kept.get(k),put=lambda s,k,v:s.kept.update({k:v}),drop=lambda s,k:s.kept.pop(k,None)))()"),
                 ('marked();window.orderBack_(None)', 'marked();window.setAlphaValue_(0);window.setIgnoresMouseEvents_(True);window.orderBack_(None)'), ('app.setActivationPolicy_(0)', 'app.setActivationPolicy_(2)')): assert a in s, a; s = s.replace(a, b)
    (D / 'stageapp.py').write_text(s)
    r = go('-c', "import socket\ntry:socket.create_connection(('1.1.1.1',443),3);print('open')\nexcept OSError as e:print('shut',e)"); check('the internet is shut for everything here', r.stdout.startswith('shut'), r.stdout + r.stderr)
    r = go('-c', ADOPT, model); v = last(r) if r.returncode == 0 else {}; check('the model is linked and passes the test of the app', v.get('ok'), r.stdout + r.stderr[-600:]); key = v.get('key'); d = cli('doctor'); check('doctor finds everything', d.returncode == 0, d.stdout)
    digest = says('show', 'denbox')['digest']; check('list, show and fit', [(m['key'], m['usable'], m['digest'], bool(m['need'])) for m in says('list')['models']] == [(key, True, digest, True)] and len(digest) == 64, says('list'))

    # ---------- the command line
    r = cli('run', 'denbox', 'What is the capital of France? Answer with one word.', '--json'); one = last(r); pieces = len(r.stdout.splitlines()) - 1; check('command line: it answers', 'Paris' in one['answer'] and one['digest'] == digest, one)
    numbers.update({'command line: first word, with loading, s': round(one['first'], 2), 'command line: tokens a second': one['speed']})
    p = subprocess.Popen(boxed(D / 'cli.py', 'run', 'denbox', 'Write a very long story about a lighthouse, at least two thousand words.', '--max-tokens', '4000', '--json'), cwd=D, env=env, stdin=subprocess.DEVNULL, stdout=-1, stderr=-1, text=True); lines = [json.loads(p.stdout.readline()) for _ in range(20)]
    t = time.time(); p.send_signal(signal.SIGINT); out, err = p.communicate(timeout=30); numbers['command line: Control-C, s'] = round(time.time() - t, 2); check('command line: Control-C stops it in the middle', p.returncode == 130 and '"done"' not in out, (p.returncode, out[-200:], err[-300:])); cut = lines[0]['id']
    r = cli('run', 'denbox', 'What is 2 + 3? Answer with the number only.', '--json'); check('command line: the next question is answered', '5' in last(r)['answer'], r.stdout)

    # ---------- the local API
    with socket.socket() as s: s.bind(('127.0.0.1', 0)); port = s.getsockname()[1]
    k, boss = says('keys', 'new', 'client'), says('keys', 'new', 'owner', '--admin'); check('local API: starts when told to', (says('server', 'start', '--port', str(port)) or {}).get('port') == port)
    def api(method, path, body=None, key=k['key'], stream=False):
        c = http.client.HTTPConnection('127.0.0.1', port, timeout=110); c.request(method, path, None if body is None else json.dumps(body), {'Authorization': 'Bearer ' + key}); a = c.getresponse(); return (c, a) if stream else (a.status, json.loads(a.read()), a.getheader('X-Request-Id'))
    say = lambda t, **m: dict(model='denbox', messages=[dict(role='user', content=t)], **m)
    s, v, i = api('POST', '/v1/chat/completions', say('What is the capital of France? Answer with one word.')); check('local API: it answers', s == 200 and 'Paris' in v['choices'][0]['message']['content'], v); run = api('GET', '/denbox/v1/runs/' + i)[1]
    t = time.time(); c, a = api('POST', '/v1/chat/completions', say('Write a very long story about a lighthouse, at least two thousand words.', stream=True, max_tokens=4000), stream=True); got = []; first = None
    while len(got) < 30:
        l = a.readline()
        if l.startswith(b'data: ') and (w := json.loads(l[6:])['choices'][0]['delta'].get('content')): first = first or time.time() - t; got.append(w)
    i2 = a.getheader('X-Request-Id'); t = time.time(); check('local API: Stop by its number', api('POST', '/denbox/v1/runs/%s/cancel' % i2, {})[1]['found']); rest = a.read().decode(); c.close(); numbers.update({'local API: first word, model loaded, s': round(first, 2), 'local API: Stop, s': round(time.time() - t, 2)})
    check('local API: a stopped answer does not look whole', '[DONE]' not in rest and 'cancelled' in rest and api('GET', '/denbox/v1/runs/' + i2)[1]['state'] == 'cancelled', rest[-300:])
    s, v, _ = api('POST', '/api/chat', dict(model='denbox', messages=[dict(role='user', content='What is 2 + 3? Answer with the number only.')], stream=False)); check('local API: the next question is answered, in the form of Ollama', '5' in v['message']['content'], v)

    # ---------- the window of the app, while the service holds the same model in memory
    check('the service holds the model', api('GET', '/denbox/v1/status')[1]['loaded'] is not None); window()
    cli('keys', 'revoke', k['id']); check('a key taken back counts at once', api('GET', '/v1/models')[0] == 401)
    runs = api('GET', '/denbox/v1/runs', key=boss['key'])[1]['runs']; by = {w: [r for r in runs[::-1] if r['surface'] == w] for w in ('app', 'cli', 'api')}
    check('one record: each way has its answer, its stopped one and the next', {w: [r['state'] for r in v] for w, v in by.items()} == dict.fromkeys(by, ['done', 'cancelled', 'done']), {w: [r['state'] for r in v] for w, v in by.items()})
    check('one fingerprint of the model on every way', {r['digest'] for r in runs} == {digest} and {r['model'] for r in runs} == {key}, runs[:3]); check('the numbers of the runs are the ones the clients were told', {one['id'], cut} <= {r['id'] for r in by['cli']} and {i, i2} <= {r['id'] for r in by['api']} and len({r['id'] for r in runs}) == 9)
    text = (D / 'runs.jsonl').read_text(); check('no words in the record', not any(w in text for w in ('Paris', 'France', 'lighthouse')))
    numbers['app: tokens a second'] = by['app'][0].get('speed'); numbers['local API: tokens a second'] = run.get('speed')

    # ---------- after a restart
    check('the service stops', cli('server', 'stop').returncode == 0 and cli('server', 'status').returncode == 1); window(3)
    check('after a restart the command line sees the same runs', [(r['id'], r['state']) for r in says('runs')['runs']] == [(r['id'], r['state']) for r in runs])
finally:
    subprocess.run(boxed(D / 'cli.py', 'server', 'stop'), cwd=D, env=env, capture_output=True) if (D / 'cli.py').exists() else None
    left = [l for l in subprocess.run(['ps', '-axo', 'pid=,command='], capture_output=True, text=True).stdout.splitlines() if str(T) in l and 'one_request.py' not in l]; check('nothing is left running', not left, left)
    shutil.rmtree(T) if not bad else print('kept: ' + str(T))
print(json.dumps(numbers, indent=1)); print('%s one request, three ways, a real model' % ('FAIL' if bad else 'PASS')); sys.exit(bool(bad))

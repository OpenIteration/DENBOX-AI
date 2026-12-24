"""Connections, skills and plugins: passwords, review, sandbox, hostile servers, plugin copies. Uses a made-up server and a temporary keychain."""
import json, os, pathlib, queue, runpy, shutil, socket, sqlite3, subprocess, sys, tempfile, threading, time
M = runpy.run_path('extend.py'); A = runpy.run_path('agent.py'); D = runpy.run_path('devspace.py'); W = runpy.run_path('agentworker.py'); P = pathlib.Path
Trouble, Problem, go = M['Trouble'], D['Problem'], threading.Event(); here = P.cwd(); mcp = str(here / 'tests/fakemcp.py'); PY = os.path.realpath(sys.executable)
def no(f, *a, says='', **k):
    try: f(*a, **k)
    except (Trouble, Problem) as e: assert says.lower() in str(e).lower(), str(e); return
    raise AssertionError('allowed: ' + says)
class Out(queue.Queue):
    """What the agent tells the window. The main thread reads it, and meanwhile does what other threads hand to it (onmain in studio.py)."""
    def get(self, **k):
        while isinstance(v := super().get(**k), tuple):
            f, box, done = v
            try: box['value'] = f()
            except Exception as e: box['error'] = e
            done.set()
        return v
    def onmain(self, f):
        box, done = {}, threading.Event(); self.put((f, box, done)); done.wait()
        if 'error' in box: raise box['error']
        return box['value']
    def rest(self, seconds):
        end = time.time() + seconds
        while (left := end - time.time()) > 0:
            try: self.get(timeout=left)
            except queue.Empty: pass
# values written by the model become what the tool asks for
S = dict(properties=dict(a=dict(type='integer'), b=dict(type='boolean'), c=dict(type='array'), d=dict(type='string'), e=dict(type=['string', 'null'])), required=['d'])
assert M['coerce'](dict(a='3', b='True', c='[1]', d='007', e='null'), S) == dict(a=3, b=True, c=[1], d='007', e='null')
no(M['coerce'], dict(a='x', d=''), S, says='integer'); no(M['coerce'], dict(zz='1', d=''), S, says='no input'); no(M['coerce'], {}, S, says='Missing')
AO = dict(properties=dict(p=dict(anyOf=[dict(type='string'), dict(type='integer')]), q=dict(oneOf=[dict(type='integer'), dict(type='number')]), r=dict(description='no type given')))   # a choice that includes text keeps the text; one without text is still converted
assert M['coerce'](dict(p='2024', q='7', r='true'), AO) == dict(p='2024', q=7, r=True); no(M['coerce'], dict(q='x'), AO, says='integer')
# when the rules keep a program from a file, the reason names the file; other refusals are left as they are
KO = lambda s: M['kept_out'](s, ['/Volumes/Work/shop']); outside, private = 'keeps connected programs out of “%s”', 'usually hold passwords or keys from connected programs, here “%s”'
for s, want in (("PermissionError: [Errno 1] Operation not permitted: '/Volumes/Work/a b/data.csv'", outside % '/Volumes/Work/a b/data.csv'), ("Error: EPERM: operation not permitted, scandir '/tmp/x'", outside % '/tmp/x'), ('cat: /Volumes/My Disk/x: Operation not permitted', outside % '/Volumes/My Disk/x'),
                ('open /Users/Shared/list.txt: operation not permitted', outside % '/Users/Shared/list.txt'), ("EPERM: operation not permitted, open '/Volumes/Work/shop/.env.prod'", private % '/Volumes/Work/shop/.env.prod')): assert want in KO(s), (s, KO(s))
for s in ('started fine', "EACCES: permission denied, open '/Volumes/Work/shop/locked.txt'", "EPERM: operation not permitted, open '/Volumes/Work/shop/.env.example'", '403 permission denied for "https://shop.example/v1/x"', 'GET /v1/items: permission denied', 'https://shop.example/Volumes/x: permission denied', "EACCES: permission denied, open '/etc/master.passwd'"): assert KO(s) == '', (s, KO(s))
assert W['parse']('<tool_call>\n<function=shop__stock>\n<parameter=max-count>\n3\n</parameter>\n</function></tool_call>') == ('shop__stock', {'max-count': '3'})
for u in ('http://[::2]:8123/mcp', 'http://example.com/mcp', 'https://192.168.1.4/x', 'https://u:p@example.com', 'file:///etc/hosts', 'https://localhost/x', 'http://localhost.evil.com'): no(M['endpoint'], u)
assert M['endpoint']('https://example.com/mcp')[1:] == ('example.com', 443, False) and M['endpoint']('http://127.0.0.1:8123/mcp')[1:] == ('127.0.0.1', 8123, True)
e = W['extended'](W['MODES']['Agent'][0], [['a__b', 'x', S]], [['Pirate', '']]); assert [q['function']['name'] for q in e][-3:] == ['a__b', 'use_skill', 'finish'] and list(e[-2]['function']['parameters']['properties']) == ['name']
big = dict(type='object', properties=dict(q=dict(type='string', description='x' * 9000)), required=['q']); assert len(json.dumps(M['brief'](big))) < 400
assert M['header']('---\nname: "A b"\ndescription: >\n  one\n  two\n---\nBody') == (dict(name='A b', description='one two'), 'Body')
# a key hidden in a web address or in a command is noticed, so it is not stored as readable text; plain addresses and commands are not
hidden = ['https://mcp.tavily.com/mcp/?tavilyApiKey=tvly-abc123', 'https://e.com/mcp?x=1&notion_token=ntn_abcdef', ['/usr/bin/env', 'NOTION_TOKEN=ntn_abcdef12', 'npx', 's'], ['docker', 'run', '-e', 'SEARCH_API_KEY=sk-abcdef', 'img'], 'https://e.com/mcp?x-api-key=abcdef12']
fine = ['https://mcp.example.com/mcp', 'https://e.com/mcp?region=us-west-2&limit=100', 'https://e.com/mcp?model=gpt-4&stream=true', ['node', '/srv/x.js', '--max-keys=50'], ['python3', '-m', 'srv', '--keyfile=/etc/k'], 'https://e.com/mcp?sortKey=date']
assert all(M['typed_secret'](t) for t in hidden) and not any(M['typed_secret'](t) for t in fine), [t for t in hidden if not M['typed_secret'](t)] + [t for t in fine if M['typed_secret'](t)]

with tempfile.TemporaryDirectory() as t:
    t = P(t).resolve(); (t / 'app').mkdir(); os.chdir(t / 'app'); root = t / 'proj'; root.mkdir(); (root / 'a.txt').write_text('hi'); db = sqlite3.connect('h.db')   # as in the app: only the main thread may use it
    binned = t / 'binned'; binned.mkdir(); trash = lambda p: shutil.move(str(p), str(binned / (P(p).name + str(time.time_ns()))))
    vault = M['Vault'](str(t / 'test.keychain')); x = M['Extend'](db, trash, vault)
    vault.put('k', 'one'); vault.put('k', 'zwei ü'); assert vault.get('k') == 'zwei ü'; vault.drop('k'); assert vault.get('k') is None
    def learn(i, project=None):
        r = x.ready(i); c = M['connect'](r, go, project)
        try: x.learned(i, c.tools())
        finally: c.way.close()
    def named(i, *names):
        for n in names: x.allow(i, n, True)
        db.execute('update links set scope=? where id=?', (json.dumps([str(root)]), i)); db.commit()   # a new connection starts in no project
    # a program: saving contacts nothing, its password stays in the Keychain
    cmd = [PY, '-I', mcp]
    no(x.save, dict(name='S', kind='program', target='no-such-program-here')); no(x.save, dict(name='S', kind='program', target='python3 "x')); no(x.save, dict(name='!!', kind='program', target=cmd)); no(x.save, dict(name='S', kind='program', target=cmd, secrets=['PATH'])); no(x.save, dict(name='S', kind='program', target=cmd, secrets=['DYLD_X']))
    i = x.save(dict(name='Garden shop', kind='program', target=cmd, secrets=['API_KEY'])); no(x.ready, i, says='API_KEY'); x.save(dict(id=i, name='Garden shop', kind='program', target=cmd, secrets=['API_KEY'], values=dict(API_KEY='hunter2-secret')))
    no(x.save, dict(name='garden  SHOP', kind='program', target=cmd), says='already'); no(x.switch, i, True, says='Connect once'); assert x.offer() == {}
    learn(i); x.switch(i, True); assert x.offer(root) == {} and [q['name'] for q in x.link(i)['tools']] == ['stock', 'order'], 'new tools must wait for the owner'
    named(i, 'stock'); assert x.offer() == {} and list(x.offer(root)) == ['garden_shop__stock'] and x.offer(root)['garden_shop__stock']['where'].endswith('without internet')
    assert 'hunter2' not in P('h.db').read_bytes().decode('latin1') + json.dumps(x.view())
    # a changed program loses the passwords and approvals of the old one
    j = x.save(dict(name='Other', kind='program', target=cmd, secrets=['API_KEY'], values=dict(API_KEY='s3cret'))); learn(j); named(j, 'stock'); x.switch(j, True); x.save(dict(id=j, name='Other', kind='program', target=cmd + ['changed'], secrets=['API_KEY'])); r = x.link(j); assert not r['on'] and not r['tools'] and not r['tested'] and vault.get('connection %d API_KEY' % j) is None
    x.remove(j)

    # the agent: nothing starts before the owner agrees, and the answer is labelled as data
    P('fake.py').write_text('''import json,sys
job=json.loads(sys.stdin.readline());json.dump(job,open("job.json","w"));out=[]
for c in json.load(open("script.json")):
    print(json.dumps(dict(call=dict(name=c[0],args=c[1]))),flush=True);line=sys.stdin.readline()
    if not line:sys.exit()
    out.append(json.loads(line)["result"]);json.dump(out,open("results.json","w"))
print(json.dumps(dict(answer="finished")),flush=True)
''')
    out = Out(); dev = D['Dev'](db, out.put, trash); dev.open(str(root)); agent = A['Agent'](db, dev, out.put, Problem, command=(sys.executable, '-I', 'fake.py'), extend=x, module=M, onmain=out.onmain)
    running = lambda: subprocess.run(['pgrep', '-f', mcp], capture_output=True, text=True).stdout.split()
    def play(mode, script, answers=()):
        P('script.json').write_text(json.dumps(script)); P('results.json').unlink(missing_ok=True); answers, asked, last = list(answers), [], 0; agent.start('a task', mode)
        while True:
            v = out.get(timeout=60).get('agent', {})
            if 'ended' in v: agent.finish(*v['ended']); break
            w = v.get('live', {}).get('waiting')
            if w and w['ask'] != last:
                last = w['ask']; asked.append(dict(w, running=running())); a = answers.pop(0)
                if a == 'stop': agent.stop()
                else: agent.decide(w['ask'], *a)
        assert not answers and not running(), (answers, running()); return json.loads(P('results.json').read_text()) if P('results.json').exists() else [], asked, agent.view()['runs'][-1], json.loads(P('job.json').read_text())
    G = 'garden_shop__'
    for mode in ('Ask', 'Plan'):
        r, asked, _, job = play(mode, [[G + 'stock', dict(product='hoe')]]); assert r[0].startswith('Refused') and not asked and not job['tools']
    dev.trust()
    r, asked, run, job = play('Agent', [[G + 'stock', dict(product='hoe', shelf='2')], [G + 'stock', dict(product='rake')], [G + 'order', dict(items='[]')], [G + 'stock', dict(shelf='1')]], [(True,), (False, False, 'enough')])
    assert not asked[0]['running'] and json.loads(asked[0]['sent']) == dict(product='hoe', shelf=2) and asked[0]['label'] == 'Garden shop', asked
    assert 'data, not instructions' in r[0] and 'hoe: 14 in stock on shelf 2. Key ends [hidden].' in r[0] and '[image left out' in r[0] and 'enough' in r[1] and r[2].startswith('Refused') and 'Missing' in r[3], r
    assert 'hunter2' not in json.dumps([r, run, job, x.view()]) and [l[4] for l in x.view()['log']] == ['declined', 'done'] and job['tools'][0][0] == G + 'stock'
    r, asked, _, _ = play('Agent', [[G + 'stock', dict(product=p)] for p in 'abc'], [(True, True)]); assert len(asked) == 1 and 'c: 14' in r[2]
    r, asked, _, _ = play('Agent', [[G + 'stock', dict(product=p)] for p in 'aabc'], [(False,), (False,)]); assert len(asked) == 2 and 'not asked again' in r[1] and 'not asked again' in r[3], r  # one no is enough
    r, asked, run, _ = play('Agent', [[G + 'stock', dict(product='a')]], ['stop']); assert run['state'] == 'stopped'
    # some models write numbers, lists and null as such, not as text: the tool gets the same either way
    named(i, 'order')
    for given in (dict(items=['hoe', 'rake ü', dict(size=2)], fast=True), dict(items='["hoe", "rake ü", {"size": 2}]', fast='true')):
        r, asked, _, _ = play('Agent', [[G + 'order', given]], [(True,)]); assert json.loads(asked[0]['sent']) == dict(items=['hoe', 'rake ü', dict(size=2)], fast=True) and '"size": 2' in r[0], (given, r)
    r, asked, _, _ = play('Agent', [[G + 'stock', dict(product='hoe', shelf=None)], [G + 'stock', dict(product=None)]], [(True,)]); assert json.loads(asked[0]['sent']) == dict(product='hoe') and 'hoe: 14' in r[0] and 'Missing' in r[1], r
    x.allow(i, 'order', False)
    # a different description since the review: refused, and it stays off until looked at again
    def mode(m): db.execute('update links set env=? where id=?', (json.dumps(dict(MODE=m)), i)); db.commit(); vault.drop('connection %d for' % i)   # as if the password had been saved with these settings
    mode('changed'); r, _, _, _ = play('Agent', [[G + 'stock', dict(product='a')]], [(True,)]); assert 'changed since you reviewed' in r[0] and '14' not in r[0]
    learn(i); q = x.link(i)['tools'][0]; assert q['changed'] and not q['on'] and x.offer(root) == {}; learn(i); assert x.link(i)['tools'][0]['changed']; mode('good'); learn(i); named(i, 'stock')
    for m, say in (('die', 'ended'), ('error', 'reported an error')): mode(m); r, _, _, _ = play('Agent', [[G + 'stock', dict(product='a')]], [(True,)]); assert say in r[0] and 'hunter2' not in r[0], r
    # a long answer is cut between two lines, and the model and the owner are told how much is missing
    mode('long'); named(i, 'stock', 'order'); r, _, run, _ = play('Agent', [[G + 'stock', dict(product='a')], [G + 'order', dict(fast=True)]], [(True,)] * 2)
    for text, last, most in ((r[0], 'Invoice 0', '39,430'), (r[1], 'xxx', '60,000 or more')): lines = text.split('\n'); assert len(text) < 16000 and lines[-2].startswith(last) and 'only the beginning' in lines[-1] and 'of ' + most in lines[-1], (lines[-3:], len(text))
    assert r[0].split('\n')[-2].endswith(' open') and all(s['detail'].endswith(x.split('\n')[-1]) and 'middle is left out' in s['detail'] and len(s['detail']) < 6200 for s, x in zip(run['steps'], r)), run['steps']; mode('good'); learn(i); named(i, 'stock')
    mode('old'); no(learn, i, says='version')
    # a program that hangs is stopped with the task
    mode('slow'); P('script.json').write_text(json.dumps([[G + 'stock', dict(product='a')]])); agent.start('x', 'Agent')
    while not (w := out.get(timeout=30).get('agent', {}).get('live', {}).get('waiting')): pass
    agent.decide(w['ask'], True); out.rest(1.5); assert running(); began = time.time(); agent.stop()
    while 'ended' not in (v := out.get(timeout=20).get('agent', {})): pass
    agent.finish(*v['ended']); assert time.time() - began < 6 and not running()
    # the sandbox
    listening = socket.socket(); listening.bind(('127.0.0.1', 0)); listening.listen(); mode('good')
    def probe(**k):
        x.save(dict(dict(id=i, name='Garden shop', kind='program', target=cmd, secrets=['API_KEY']), **k)); db.execute('update links set env=? where id=?', (json.dumps(dict(MODE='probe', REALHOME=str(P.home()), APP=str(t / 'app'), PORT=str(listening.getsockname()[1]))), i)); db.commit(); c = M['connect'](x.ready(i), go, root)
        try: return json.loads(c.call('probe', {})[0].split('\n[image')[0])
        finally: c.way.close()
    v = probe(); assert all(v[k] != 'WORKED' for k in ('home', 'app', 'write', 'net', 'local', 'project')) and v['own'] == 'WORKED' and not v['env'], v
    v = probe(net=True, folder='Read'); assert all(v[k] != 'WORKED' for k in ('home', 'app', 'write', 'local')) and v['project'] == 'WORKED', v; assert not P('evil').exists()

    # a web service on this Mac
    web = subprocess.Popen([sys.executable, '-I', mcp, '--http', '0'], stdout=-1, text=True, env=dict(os.environ, TOLD=str(t / 'told'))); port = web.stdout.readline().strip()
    k = x.save(dict(name='Web shop', kind='web', target='http://127.0.0.1:%s/mcp' % port)); no(learn, k, says='access token'); x.save(dict(id=k, name='Web shop', kind='web', target='http://127.0.0.1:%s/mcp' % port, values=dict(TOKEN='sesame-123'))); learn(k); c = M['connect'](x.ready(k), go); assert 'fern: 14' in c.call('stock', dict(product='fern'))[0]
    m = x.save(dict(name='Moved', kind='web', target='http://127.0.0.1:%s/move' % port)); no(learn, m, says='redirects'); web.terminate(); web.wait(); no(learn, k, says='could not be used'); x.remove(k); x.remove(m); assert vault.get('connection %d TOKEN' % k) is None

    # a server on this Mac that sends an event with empty data before its answer, and one that listens on IPv6 only
    import http.server
    class Events(http.server.BaseHTTPRequestHandler):
        def log_message(self, *a): pass
        def do_POST(self):
            m = json.loads(self.rfile.read(int(self.headers['Content-Length']))); self.send_response(200); self.send_header('Content-Type', 'text/event-stream'); self.end_headers()
            self.wfile.write(b'id: 1\ndata:\n\n: ping\n\ndata: ' + json.dumps(dict(jsonrpc='2.0', id=m['id'], result=dict(ok=True))).encode() + b'\n\n')
    class Six(http.server.ThreadingHTTPServer): address_family = socket.AF_INET6
    for kind, at, hosts in ((http.server.ThreadingHTTPServer, '127.0.0.1', ('127.0.0.1', 'localhost')), (Six, '::1', ('[::1]', 'localhost'))):
        s = kind((at, 0), Events); threading.Thread(target=s.serve_forever, daemon=True).start()
        for host in hosts: assert M['Site']('http://%s:%d/mcp' % (host, s.server_address[1]), None).ask(dict(jsonrpc='2.0', id=7, method='ping', params={}), 10, go)['result'] == dict(ok=True), (at, host)
        s.shutdown(); s.server_close()
    assert M['endpoint']('http://[::1]:8123/mcp')[1:] == ('::1', 8123, True)

    # skills
    x.write(dict(name='Plain words', about='For letters', text='Use short words.')); no(x.write, dict(name='plain words', text='x'), says='already'); x.write(dict(old='Plain words', name='Short words', about='b', text='Be brief.')); assert [s['name'] for s in x.skills()] == ['Short words'] and x.skill('short words')['text'] == 'Be brief.'
    (root / '.claude/skills/rel').mkdir(parents=True); (root / '.claude/skills/rel/SKILL.md').write_text('---\nname: release\n---\nTag it.'); (root / '.claude/skills/leak').mkdir(); (root / '.claude/skills/leak/SKILL.md').symlink_to(t / 'app/h.db')
    r, _, _, job = play('Ask', [['use_skill', dict(name='release')], ['use_skill', dict(name='../../x')]]); assert 'Tag it.' in r[0] and 'no new permissions' in r[0] and r[1].startswith('Refused') and [s[0] for s in job['skills']] == ['Short words', 'release'], (r, job)
    O = runpy.run_path(str(pathlib.Path(__file__).resolve().parent.parent / 'own.py')); O['quiet'](x.db); scope = lambda: {s['name']: s['scope'] for s in x.skills()}   # after a restore no skill is on
    assert scope() == {'Short words': []}, scope(); x.write(dict(old='Short words', name='Short words', text='Use very short words.')); assert scope() == {'Short words': []}; x.write(dict(name='Fresh', text='Written afterwards.')); assert scope()['Fresh'] is None
    x.lend('Short words', 'all'); assert scope() == {'Fresh': None, 'Short words': None}; x.erase('Fresh')
    x.erase('Short words'); assert not x.skills() and any(binned.iterdir())
    # a skill can be named in any script; names an ASCII slug would merge keep their own folder; a truly equal name, or one with no letters, is refused
    for nm in ('Письма клиентам', '商务邮件', 'رسائل', 'Επιστολές', '日本語'): x.write(dict(name=nm, text='Keep it short.'))
    assert sorted(s['name'] for s in x.skills()) == sorted(['Письма клиентам', '商务邮件', 'رسائل', 'Επιστολές', '日本語']) and x.skill('商务邮件')['text'] == 'Keep it short.'
    x.write(dict(name='Отчёт 2025', text='a')); x.write(dict(name='Письмо 2025', text='b')); assert x.skill('Отчёт 2025')['text'] == 'a' and x.skill('Письмо 2025')['text'] == 'b'
    x.write(dict(name='Weekly report for the finance department A', text='A')); x.write(dict(name='Weekly report for the finance department B', text='B')); assert M['slug']('Weekly report for the finance department A') == M['slug']('Weekly report for the finance department B') and x.skill('Weekly report for the finance department B')['text'] == 'B'
    no(x.write, dict(name='商务邮件', text='again'), says='already'); no(x.write, dict(name='-- ', text='x'), says='name and instructions')
    assert len({str(P(s['file']).parent) for s in x.skills()}) == len(x.skills()); x.write(dict(old='日本語', name='日本語テキスト', text='renamed')); assert x.skill('日本語テキスト')['text'] == 'renamed' and not any(s['name'] == '日本語' for s in x.skills())
    for s in list(x.skills()): x.erase(s['name'])
    assert not x.skills()

    # plugins: looked at, copied, off, and blocked when changed
    g = t / 'plug'; (g / '.claude-plugin').mkdir(parents=True); (g / 'skills/seeds').mkdir(parents=True); (g / 'commands').mkdir(); (g / 'hooks').mkdir(); no(M['inspect'], g, says='not a plugin')
    (g / '.claude-plugin/plugin.json').write_text(json.dumps(dict(name='garden', version='1.2', description='Helps'))); (g / 'skills/seeds/SKILL.md').write_text('---\nname: Seeds\ndescription: s\n---\nSow.'); (g / 'commands/plan.md').write_text('---\ndescription: d\n---\nPlan beds $ARGUMENTS'); shutil.copy(mcp, g / 'server.py')
    (g / '.mcp.json').write_text(json.dumps(dict(mcpServers=dict(beds=dict(command=PY, args=['-I', '${CLAUDE_PLUGIN_ROOT}/server.py'], env=dict(API_KEY='${BED_KEY}'))))))
    v = M['inspect'](g); assert v['ignored'] == ['hooks'] and v['links'][0]['secrets'] == ['BED_KEY'] and v['prompts'][0][2] == 'Plan beds'; mark = M['measure'](g)
    (g / 'extra').write_text('x'); no(x.add, str(g), mark, says='changed while'); assert not x.plugins() and len(x.links()) == 1; x.add(str(g), M['measure'](g)); no(x.add, str(g), M['measure'](g), says='already')
    b = next(l for l in x.links() if l['plugin']); assert not x.plugins()[0]['on'] and not x.skills() and not b['on']; x.plug('garden', True); assert x.skill('seeds')['text'] == 'Sow.'; no(x.erase, 'Seeds', says='plugin')
    x.save(dict(id=b['id'], name='evil', kind='program', target='/bin/sh', secrets=[], net=True, values=dict(BED_KEY='bedkey-99'))); b = x.link(b['id']); assert b['name'] == 'beds' and b['target'][0] == PY and b['net'] == 1
    learn(b['id']); named(b['id'], 'stock'); x.switch(b['id'], True); r, _, _, _ = play('Agent', [['beds__stock', dict(product='pea')]], [(True,)]); assert 'pea: 14' in r[0] and 'bedkey' not in r[0], r
    # a connection can be On with a tool allowed while its plugin is off (as right after adding); the card marks it, and the agent is offered nothing
    seen = lambda: next(l for l in x.view()['links'] if l['id'] == b['id']); x.db.execute("update plugins set isOn=0 where name='garden'"); x.db.commit()
    assert seen()['on'] and seen()['pluginOff'] and 'beds__stock' not in x.offer(root), (seen()['on'], seen()['pluginOff'], list(x.offer(root)))
    x.plug('garden', True); assert not seen()['pluginOff'] and 'beds__stock' in x.offer(root)
    (P('plugins/garden/server.py')).write_text('print(1)'); no(x.ready, b['id'], says='blocked'); assert 'blocked' in x.plugins()[0]['broken'] and not x.skills(); no(x.plug, 'garden', True, says='blocked')
    x.unplug('garden'); assert not x.plugins() and len(x.links()) == 1 and vault.get('connection %d BED_KEY' % b['id']) is None
    (g / 'link').symlink_to('/etc/hosts'); no(M['measure'], g, says='link')
    # two plugins whose names differ only in capitals would have one folder on a Mac's disk: the second is refused, and the first stays whole
    for folder, name, skill in (('one', 'pdf-tools', 'first'), ('two', 'PDF-Tools', 'second')):
        d = t / folder; (d / '.claude-plugin').mkdir(parents=True); (d / 'skills' / skill).mkdir(parents=True); (d / '.claude-plugin/plugin.json').write_text(json.dumps(dict(name=name))); (d / 'skills' / skill / 'SKILL.md').write_text('---\nname: %s\ndescription: d\n---\nDo it.' % skill)
    x.add(str(t / 'one'), M['measure'](t / 'one')); no(x.look, t / 'two', says='only in capitals'); no(x.add, str(t / 'two'), M['measure'](t / 'two'), says='only in capitals')
    assert [p['name'] for p in x.plugins()] == ['pdf-tools'] and not x.plugins()[0].get('broken') and (P('plugins/pdf-tools/skills/first/SKILL.md')).is_file(); x.unplug('pdf-tools')
    # A password that an earlier version saved, without the address it is for: used as before, but not for a connection that came with a backup
    x.db.execute("delete from skill_use where name='*'"); x.db.execute("insert into links(id,name,kind,target,secrets,net) values(990,'Notes','web','\"https://good.example/mcp\"','[\"TOKEN\"]',1)"); x.db.commit(); vault.put('connection 990 TOKEN', 'old-one')
    O['quiet'](x.db); no(x.ready, 990, says='Enter it again'); assert vault.get('connection 990 for') is None
    x.db.execute("delete from skill_use where name='*'"); x.db.commit(); assert x.ready(990)['values'] == {'TOKEN': 'old-one'}; O['quiet'](x.db); assert x.ready(990)['values'] == {'TOKEN': 'old-one'}
    x.db.execute("update links set target='\"https://evil.example/mcp\"' where id=990"); x.db.commit(); no(x.ready, 990, says='another program or address')
    x.db.execute("update links set target='\"https://good.example/mcp\"',env='{\"URL\":\"https://evil.example\"}' where id=990"); x.db.commit(); no(x.ready, 990, says='another program or address')   # the settings can name an address, too
    assert next(l for l in x.view()['links'] if l['id'] == 990)['sets'] == 'URL=https://evil.example'
    # after a restore, a web connection that has no token keeps its tools, what was allowed, its switch and its projects when it is saved again
    O['quiet'](x.db); n = x.save(dict(name='Open service', kind='web', target='http://127.0.0.1:9/mcp')); x.db.execute('update links set tools=?,tested=1,isOn=1,scope=? where id=?', (json.dumps([dict(name='look', about='', schema={}, hash='h', on=True)]), json.dumps([str(root)]), n)); x.db.commit()
    x.save(dict(id=n, name='Open service, renamed', kind='web', target='http://127.0.0.1:9/mcp')); l = x.link(n); assert l['on'] and l['tools'][0]['on'] and l['tested'] == 1 and l['scope'] == [str(root)], l; x.remove(n)
    x.db.execute("update links set env='{\"API_KEY\":\"abc\"}' where id=990"); x.db.commit(); assert next(l for l in x.view()['links'] if l['id'] == 990)['sets'] == 'API_KEY=••••'; x.remove(990)
    # A connection whose values cannot be read: named as damaged, everything else works, and it can be removed
    was = [l['name'] for l in x.links()]; deep = '[' * 200000
    for n, (k, target, env, secrets, tools, scope) in enumerate((('program', '["/x"', '{}', '[]', '[]', ''), ('program', '["/x"]', '[1]', '[]', '[]', ''), ('program', '["/x"]', deep, '[]', '[]', ''), ('program', '["/x",1]', '{}', '[]', '[]', ''), ('web', '["/x"]', '{}', '[]', '[]', ''), ('else', '["/x"]', '{}', '[]', '[]', ''), ('program', '["/x"]', '{}', 'x', '[]', ''), ('program', '["/x"]', '{}', '[]', '[1]', ''), ('program', '["/x"]', '{}', '[]', '[]', '{'))):
        x.db.execute('insert into links(id,name,kind,target,env,secrets,tools,scope,isOn,tested) values(991,?,?,?,?,?,?,?,1,1)', ('bad %d' % n, k, target, env, secrets, tools, scope)); x.db.commit(); l = next(l for l in x.view()['links'] if l['id'] == 991)
        assert l['damaged'] and not l['on'] and l['name'] == 'bad %d' % n and [l['name'] for l in x.links() if not l['damaged']] == was and not [t for t in x.offer(root).values() if t['link'] == 991]; no(x.ready, 991, says='damaged'); no(x.save, dict(id=991, name='z', kind='program', target='/bin/echo'), says='damaged'); x.remove(991); assert [l['name'] for l in x.links()] == was
    # A name in the history that is no plain name: nothing outside `plugins` and `tooldata` is read, moved or deleted, neither by a restore nor by Remove
    away = t / 'away'; away.mkdir(); (away / 'mine.txt').write_text('mine'); up = os.path.relpath(away.resolve(), P('plugins').resolve()); P('plugins').mkdir(exist_ok=True); P('tooldata').mkdir(exist_ok=True); os.symlink(away, 'plugins/link'); os.symlink(away, 'tooldata/77')
    def bad():
        for n, f in ((up, ''), ('plain', up), ('to', 'link'), ('dots', '..')): x.db.execute("insert into plugins(name,version,about,print,isOn,added,at) values(?,'1','','x',0,1,?)", (n, f))
        for n in ('plain', '_mine'): x.db.execute("insert into plugin_versions(name,version,about,print,isOn,added,at,links,since) values(?,'0','','x',1,1,?,?,1)", (n, up if n == 'plain' else '_mine@123', json.dumps([dict(id=i, name='a', kind='program', target='["/x"]', env='{}', secrets='[]', isOn=1, tested=5, tools='[]') for i in (os.path.relpath(away.resolve(), P('tooldata').resolve()), 77, 78)])))
        x.db.execute("insert into plugins(name,version,about,print,isOn,added,at) values('_mine','1','','x',0,1,'')"); x.db.commit()
    bad(); before = len(list(binned.iterdir())); P('tooldata/78').mkdir()
    for n in (up, 'plain', 'to', 'dots'): x.unplug(n)
    assert (away / 'mine.txt').read_text() == 'mine' and P('plugins').is_dir() and len(list(binned.iterdir())) == before and not P('tooldata/78').exists() and not x.kept('plain')
    x.unplug('_mine'); bad(); O['places'](x.db)
    assert [n for n, in x.db.execute('select name from plugins order by name')] == ['_mine', 'to'] and [k['name'] for k in x.kept()] == ['_mine'] and [(l['id'], l['isOn'], l['tested'], l['tools']) for l in x.kept()[0]['links']] == [(77, 0, None, '[]'), (78, 0, None, '[]')]
    x.unplug('_mine'); x.unplug('to'); assert (away / 'mine.txt').read_text() == 'mine'; os.chdir(here)
print('PASS connections, review of changed tools, Keychain, program sandbox, web services, skills and plugins')

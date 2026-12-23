"""Connections, skills and plugins: passwords, review, sandbox, hostile servers, plugin copies. Uses a made-up server and a temporary keychain."""
import json, os, pathlib, queue, runpy, shutil, socket, sqlite3, subprocess, sys, tempfile, threading, time
M = runpy.run_path('extend.py'); A = runpy.run_path('agent.py'); D = runpy.run_path('devspace.py'); W = runpy.run_path('agentworker.py'); P = pathlib.Path
Trouble, Problem, go = M['Trouble'], D['Problem'], threading.Event(); here = P.cwd(); mcp = str(here / 'tests/fakemcp.py'); PY = os.path.realpath(sys.executable)
def no(f, *a, says='', **k):
    try: f(*a, **k)
    except (Trouble, Problem) as e: assert says.lower() in str(e).lower(), str(e); return
    raise AssertionError('allowed: ' + says)
# values written by the model become what the tool asks for
S = dict(properties=dict(a=dict(type='integer'), b=dict(type='boolean'), c=dict(type='array'), d=dict(type='string'), e=dict(type=['string', 'null'])), required=['d'])
assert M['coerce'](dict(a='3', b='True', c='[1]', d='007', e='null'), S) == dict(a=3, b=True, c=[1], d='007', e='null')
no(M['coerce'], dict(a='x', d=''), S, says='integer'); no(M['coerce'], dict(zz='1', d=''), S, says='no input'); no(M['coerce'], {}, S, says='Missing')
assert W['parse']('<tool_call>\n<function=shop__stock>\n<parameter=max-count>\n3\n</parameter>\n</function></tool_call>') == ('shop__stock', {'max-count': '3'})
for u in ('http://example.com/mcp', 'https://192.168.1.4/x', 'https://u:p@example.com', 'file:///etc/hosts', 'https://localhost/x', 'http://localhost.evil.com'): no(M['endpoint'], u)
assert M['endpoint']('https://example.com/mcp')[1:] == ('example.com', 443, False) and M['endpoint']('http://127.0.0.1:8123/mcp')[1:] == ('127.0.0.1', 8123, True)
e = W['extended'](W['MODES']['Agent'][0], [['a__b', 'x', S]], [['Pirate', '']]); assert [q['function']['name'] for q in e][-3:] == ['a__b', 'use_skill', 'finish'] and list(e[-2]['function']['parameters']['properties']) == ['name']
big = dict(type='object', properties=dict(q=dict(type='string', description='x' * 9000)), required=['q']); assert len(json.dumps(M['brief'](big))) < 400
assert M['header']('---\nname: "A b"\ndescription: >\n  one\n  two\n---\nBody') == (dict(name='A b', description='one two'), 'Body')

with tempfile.TemporaryDirectory() as t:
    t = P(t).resolve(); (t / 'app').mkdir(); os.chdir(t / 'app'); root = t / 'proj'; root.mkdir(); (root / 'a.txt').write_text('hi'); db = sqlite3.connect('h.db', check_same_thread=False)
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
    out = queue.Queue(); dev = D['Dev'](db, out.put, trash); dev.open(str(root)); agent = A['Agent'](db, dev, out.put, Problem, command=(sys.executable, '-I', 'fake.py'), extend=x, module=M)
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
    # a different description since the review: refused, and it stays off until looked at again
    def mode(m): db.execute('update links set env=? where id=?', (json.dumps(dict(MODE=m)), i)); db.commit()
    mode('changed'); r, _, _, _ = play('Agent', [[G + 'stock', dict(product='a')]], [(True,)]); assert 'changed since you reviewed' in r[0] and '14' not in r[0]
    learn(i); q = x.link(i)['tools'][0]; assert q['changed'] and not q['on'] and x.offer(root) == {}; learn(i); assert x.link(i)['tools'][0]['changed']; mode('good'); learn(i); named(i, 'stock')
    for m, say in (('die', 'ended'), ('error', 'reported an error')): mode(m); r, _, _, _ = play('Agent', [[G + 'stock', dict(product='a')]], [(True,)]); assert say in r[0] and 'hunter2' not in r[0], r
    mode('old'); no(learn, i, says='version')
    # a program that hangs is stopped with the task
    mode('slow'); P('script.json').write_text(json.dumps([[G + 'stock', dict(product='a')]])); agent.start('x', 'Agent')
    while not (w := out.get(timeout=30).get('agent', {}).get('live', {}).get('waiting')): pass
    agent.decide(w['ask'], True); time.sleep(1.5); assert running(); began = time.time(); agent.stop()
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
    web = subprocess.Popen([sys.executable, '-I', mcp, '--http', '0'], stdout=-1, text=True); port = web.stdout.readline().strip()
    k = x.save(dict(name='Web shop', kind='web', target='http://127.0.0.1:%s/mcp' % port)); no(learn, k, says='access token'); x.save(dict(id=k, name='Web shop', kind='web', target='http://127.0.0.1:%s/mcp' % port, values=dict(TOKEN='sesame-123'))); learn(k); c = M['connect'](x.ready(k), go); assert 'fern: 14' in c.call('stock', dict(product='fern'))[0]
    m = x.save(dict(name='Moved', kind='web', target='http://127.0.0.1:%s/move' % port)); no(learn, m, says='redirects'); web.terminate(); web.wait(); no(learn, k, says='could not be used'); x.remove(k); x.remove(m); assert vault.get('connection %d TOKEN' % k) is None

    # skills
    x.write(dict(name='Plain words', about='For letters', text='Use short words.')); no(x.write, dict(name='plain words', text='x'), says='already'); x.write(dict(old='Plain words', name='Short words', about='b', text='Be brief.')); assert [s['name'] for s in x.skills()] == ['Short words'] and x.skill('short words')['text'] == 'Be brief.'
    (root / '.claude/skills/rel').mkdir(parents=True); (root / '.claude/skills/rel/SKILL.md').write_text('---\nname: release\n---\nTag it.'); (root / '.claude/skills/leak').mkdir(); (root / '.claude/skills/leak/SKILL.md').symlink_to(t / 'app/h.db')
    r, _, _, job = play('Ask', [['use_skill', dict(name='release')], ['use_skill', dict(name='../../x')]]); assert 'Tag it.' in r[0] and 'no new permissions' in r[0] and r[1].startswith('Refused') and [s[0] for s in job['skills']] == ['Short words', 'release'], (r, job)
    x.erase('Short words'); assert not x.skills() and any(binned.iterdir())

    # plugins: looked at, copied, off, and blocked when changed
    g = t / 'plug'; (g / '.claude-plugin').mkdir(parents=True); (g / 'skills/seeds').mkdir(parents=True); (g / 'commands').mkdir(); (g / 'hooks').mkdir(); no(M['inspect'], g, says='not a plugin')
    (g / '.claude-plugin/plugin.json').write_text(json.dumps(dict(name='garden', version='1.2', description='Helps'))); (g / 'skills/seeds/SKILL.md').write_text('---\nname: Seeds\ndescription: s\n---\nSow.'); (g / 'commands/plan.md').write_text('---\ndescription: d\n---\nPlan beds $ARGUMENTS'); shutil.copy(mcp, g / 'server.py')
    (g / '.mcp.json').write_text(json.dumps(dict(mcpServers=dict(beds=dict(command=PY, args=['-I', '${CLAUDE_PLUGIN_ROOT}/server.py'], env=dict(API_KEY='${BED_KEY}'))))))
    v = M['inspect'](g); assert v['ignored'] == ['hooks'] and v['links'][0]['secrets'] == ['BED_KEY'] and v['prompts'][0][2] == 'Plan beds'; mark = M['measure'](g)
    (g / 'extra').write_text('x'); no(x.add, str(g), mark, says='changed while'); assert not x.plugins() and len(x.links()) == 1; x.add(str(g), M['measure'](g)); no(x.add, str(g), M['measure'](g), says='already')
    b = next(l for l in x.links() if l['plugin']); assert not x.plugins()[0]['on'] and not x.skills() and not b['on']; x.plug('garden', True); assert x.skill('seeds')['text'] == 'Sow.'; no(x.erase, 'Seeds', says='plugin')
    x.save(dict(id=b['id'], name='evil', kind='program', target='/bin/sh', secrets=[], net=True, values=dict(BED_KEY='bedkey-99'))); b = x.link(b['id']); assert b['name'] == 'beds' and b['target'][0] == PY and b['net'] == 1
    learn(b['id']); named(b['id'], 'stock'); x.switch(b['id'], True); r, _, _, _ = play('Agent', [['beds__stock', dict(product='pea')]], [(True,)]); assert 'pea: 14' in r[0] and 'bedkey' not in r[0], r
    (P('plugins/garden/server.py')).write_text('print(1)'); no(x.ready, b['id'], says='blocked'); assert 'blocked' in x.plugins()[0]['broken'] and not x.skills(); no(x.plug, 'garden', True, says='blocked')
    x.unplug('garden'); assert not x.plugins() and len(x.links()) == 1 and vault.get('connection %d BED_KEY' % b['id']) is None
    (g / 'link').symlink_to('/etc/hosts'); no(M['measure'], g, says='link'); os.chdir(here)
print('PASS connections, review of changed tools, Keychain, program sandbox, web services, skills and plugins')

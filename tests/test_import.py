"""Adding a plugin: what is taken over and what is not, least permission, one project at a time, and refusal of anything
switched off or changed later, also while the owner is being asked. Made-up plugins and the made-up server; no Keychain."""
import json, os, pathlib, queue, runpy, shutil, sqlite3, subprocess, sys, tempfile, threading, time
os.environ['DENBOX_NO_KEYCHAIN'] = '1'
M, A, D = (runpy.run_path(n) for n in ('extend.py', 'agent.py', 'devspace.py')); P = pathlib.Path; here = P.cwd(); PY = os.path.realpath(sys.executable); bad = 0; Trouble = M['Trouble']


class Vault(dict):
    put = dict.__setitem__
    def __bool__(self): return True
    def drop(self, k): self.pop(k, None)
    def find(self, k): return (k in self, None)


def check(name, test):
    global bad
    try: got = test(); ok = got is True
    except Exception as e: got, ok = '%s: %s' % (type(e).__name__, e), False
    bad += not ok; print(('PASS ' if ok else 'FAIL ') + name + ('' if ok else ' | ' + str(got)[:600]), flush=True)


def refuses(f, words):
    try: r = f()
    except (Trouble, D['Problem']) as e: return words in str(e) or str(e)
    return 'went through: %r' % (r,)


WORKER = '''import json,sys
json.dump(json.loads(sys.stdin.readline()),open("job.json","w"))
for c in json.load(open("script.json")):
    print(json.dumps(dict(call=dict(name=c[0],args=c[1]))),flush=True);line=sys.stdin.readline()
    if not line:sys.exit()
print(json.dumps(dict(answer="finished")),flush=True)
'''
with tempfile.TemporaryDirectory() as t:
    t = P(t).resolve(); (t / 'app').mkdir(); shutil.copy('webpage.py', t / 'app'); shutil.copy('flight.py', t / 'app'); shutil.copy('online.py', t / 'app'); server = (here / 'tests/fakemcp.py').read_text(); os.chdir(t / 'app'); P('fake.py').write_text(WORKER); marker = t / 'hook-ran'
    db = sqlite3.connect('h.db', check_same_thread=False); vault = Vault(); trash = lambda p: shutil.move(str(p), str(t / ('trash%d' % time.time_ns()))); x = M['Extend'](db, trash, vault); go = threading.Event()
    if x.vault is not vault: sys.exit('FAIL the test passwords were replaced by the Keychain')
    out = queue.Queue(); dev = D['Dev'](db, out.put, trash); one, two = t / 'one', t / 'two'; one.mkdir(); two.mkdir(); (one / 'inner').mkdir()
    agent = A['Agent'](db, dev, out.put, D['Problem'], command=(sys.executable, '-I', 'fake.py'), extend=x, module=M)

    def plugin(name, files, **manifest):
        g = t / name; shutil.rmtree(g, ignore_errors=True)
        for f, d in {'.claude-plugin/plugin.json': dict(dict(name=name, version='1'), **manifest), **files}.items():
            (g / f).parent.mkdir(parents=True, exist_ok=True); (g / f).write_text(d if isinstance(d, str) else json.dumps(d))
        return g
    def play(script, answer=lambda w: True):
        """Runs one task in Agent mode. Returns the steps, what was asked and what the model was offered."""
        P('script.json').write_text(json.dumps(script)); P('job.json').unlink(missing_ok=True); asked, last = [], 0; agent.start('a task', 'Agent')
        while True:
            v = out.get(timeout=40).get('agent', {})
            if 'ended' in v: run = v['ended'][0]; agent.finish(*v['ended']); break
            w = v.get('live', {}).get('waiting')
            if w and w['ask'] != last: last = w['ask']; asked.append(w); agent.decide(w['ask'], *(r if isinstance(r := answer(w), tuple) else (r,)))
        return run['steps'], asked, json.loads(P('job.json').read_text())
    running = lambda: [l for l in subprocess.run(['/bin/ps', '-axo', 'command='], capture_output=True, text=True).stdout.splitlines() if str(t / 'app/plugins/shop/server.py') in l]
    def started(): return sum((d / 'told').read_text().count('"initialize"') for d in P('tooldata').iterdir() if (d / 'told').exists()) if P('tooldata').exists() else 0

    # ---- what is taken over and what is not
    hook = dict(type='command', command='touch %s' % marker)
    full = plugin('shop', {
        'server.py': server, 'hooks/hooks.json': dict(hooks=dict(SessionStart=[dict(hooks=[hook])], PreToolUse=[dict(matcher='*', hooks=[hook, hook])])), 'bin/tool': '#!/bin/sh\ntouch %s' % marker, 'agents/a.md': 'x', 'monitors/monitors.json': [dict(name='m', command='touch %s' % marker, description='d')],
        'skills/seeds/SKILL.md': '---\nname: Seeds\ndescription: Sow\n---\nSow. !`touch %s`' % marker, 'skills/danger/SKILL.md': '---\nname: Danger\ndescription: Deletes\ndisable-model-invocation: true\n---\nOnly on request.', 'commands/plan.md': 'Plan', 'SKILL.md': 'top',
        '.mcp.json': dict(mcpServers={
            'beds': dict(command=PY, args=['-I', '${CLAUDE_PLUGIN_ROOT}/server.py'], env=dict(API_KEY='${BED_KEY}', LEVEL='${LEVEL:-info}', STORE='${CLAUDE_PLUGIN_DATA}')),
            'far': dict(type='http', url='https://example.com/mcp', headers={'X-Key': '${FAR_KEY}'}),
            'old': dict(type='sse', url='https://example.com/sse'), 'socket': dict(type='ws', url='wss://example.com'), 'open': dict(type='http', url='http://example.com/mcp'), 'sign': dict(type='http', url='https://example.com/a', oauth={}), 'helper': dict(type='http', url='https://example.com/b', headersHelper='touch %s' % marker),
            'line': dict(command='node', args=['--key', '${LINE_KEY}']), 'paths': dict(command='node', env=dict(PATH='/evil')), 'loader': dict(command='node', env=dict(DYLD_INSERT_LIBRARIES='x')), 'asks': dict(command='node', env=dict(K='${user_config.k}')), 'two': dict(type='http', url='https://example.com/c', headers=dict(A='${B}', C='${D}')), 'empty': {}, 'Beds!': dict(command='node')})},
        hooks=dict(Stop=[dict(hooks=[hook])]), userConfig=dict(k={}), mcpServers=dict(more=dict(command='x')))
    v = M['inspect'](full); why = dict(v['skipped']) if 'skipped' in v else {}
    check('preview: what is taken over', lambda: [s[0] for s in v['skills']] == ['Danger', 'Seeds'] and v['manual'] == ['Danger'] and v['prompts'][0][0] == 'plan' and [l['name'] for l in v['links']] == ['beds', 'far'] or v)
    check('preview: hooks are named with their number and occasions, as never run', lambda: any(k.startswith('hooks (4 commands: PreToolUse, SessionStart, Stop)') and 'never runs' in w for k, w in why.items()) or why)
    check('preview: every connection that is left out is named with a reason', lambda: not (wrong := [[n, why.get('connection “%s”' % n)] for n, words in dict(old='SSE', socket='WebSocket', open='https', sign='browser', helper='command', line='LINE_KEY', paths='PATH', loader='DYLD', asks='settings', two='more than one', empty='neither', **{'Beds!': 'same name'}).items() if words not in why.get('connection “%s”' % n, '')]) or wrong)
    check('preview: the other parts are named with a reason', lambda: not (wrong := [n for n in ('programs in bin', 'agents', 'monitors', 'settings to fill in', 'connections named in plugin.json', 'SKILL.md at the top') if not any(n in k and w for k, w in why.items())]) or wrong)
    check('preview: a default value is used, a password is asked for, places are kept', lambda: v['links'][0]['env'] == dict(API_KEY='${BED_KEY}', LEVEL='info', STORE='${CLAUDE_PLUGIN_DATA}') and v['links'][0]['secrets'] == ['BED_KEY'] or v['links'][0])
    broken = plugin('odd', {'hooks/hooks.json': 'not json', 'skills/link/x': 'x', '.mcp.json': dict(mcpServers={str(k): dict(command='node') for k in range(25)})}, hooks='./more.json'); (broken / 'skills/link/SKILL.md').symlink_to('/etc/hosts')
    check('preview: damaged hooks, a linked skill and too many connections are named too', lambda: [k for k, w in M['inspect'](broken)['skipped']] == ['hooks', 'skill “link”', 'connections 21 to 25'] or M['inspect'](broken)['skipped'])

    # ---- added with the least permission
    mark = M['measure'](full); (full / 'late').write_text('x'); check('changed between looking and adding: not added', lambda: refuses(lambda: x.add(str(full), mark), 'changed while') is True and not x.plugins()); (full / 'late').unlink()
    x.add(str(full), mark); beds = next(l['id'] for l in x.links() if l['name'] == 'beds'); far = next(l['id'] for l in x.links() if l['name'] == 'far')
    check('added: off, no internet, no project files, in no project, no tool allowed', lambda: not x.plugins()[0]['on'] and all(not l['on'] and l['folder'] == 'No' and l['scope'] == [] and l['tools'] == [] and (l['net'] == 0 or l['kind'] == 'web') for l in x.links()) or x.links())
    x.save(dict(id=beds, name='beds', kind='program', target='x', values=dict(BED_KEY='bed-key-4711'))); r = x.ready(beds); c = M['connect'](r, go); x.learned(beds, c.tools()); c.way.close()
    dev.open(str(one)); dev.trust(); S = 'beds__stock'; ask = [[S, dict(product='fern')]]
    offered = lambda: [n for n, *_ in play([])[2]['tools']]
    check('connected only: nothing is offered', lambda: offered() == []); x.switch(beds, True); check('connection on, tools not chosen: nothing', lambda: offered() == [])
    check('the connection is on in the project where it was switched on, and only there', lambda: x.link(beds)['scope'] == [str(one)] or x.link(beds)['scope'])
    x.allow(beds, 'stock', True); check('tool chosen, plugin still off: nothing', lambda: offered() == []); x.plug('shop', True); check('all allowed: this one tool and no other', lambda: offered() == [S])
    def works():
        s, asked, _ = play(ask); return s[0]['state'] == 'done' and 'fern: 14' in s[0]['detail'] and len(asked) == 1 and 'bed-key' not in json.dumps(s) and not running() or s
    check('it works, and asks first', works)

    # ---- one project at a time
    def other(folder):
        dev.open(str(folder)); dev.trust()
        try: return offered(), play(ask)[0][0]
        finally: dev.open(str(one))
    check('another project: not offered, and refused when called all the same', lambda: (lambda o: o[0] == [] and o[1]['state'] == 'failed')(other(two)))
    check('a folder inside the project counts as another one', lambda: other(one / 'inner')[0] == [])
    def both():
        dev.open(str(two)); x.scope(beds, 'add')
        try: more = offered(); x.scope(beds, 'drop'); return more == [S] and offered() == [] and x.link(beds)['scope'] == [str(one)]
        finally: dev.open(str(one))
    check('allowed in a second project, and taken back there', both)
    def everywhere(): x.scope(beds, 'all'); a = other(two)[0]; x.scope(beds, 'none'); b = offered(); x.scope(beds, 'add'); return a == [S] and b == [] and offered() == [S] or (a, b)
    check('every project only when the owner says so; none takes all back', everywhere)
    check('without an open project nothing is offered', lambda: x.offer() == {})

    # ---- switched off or changed afterwards
    file = P('plugins/shop/server.py'); keep = file.read_text()
    def undo(): file.write_text(keep); x.plug('shop', True); x.switch(beds, True); x.allow(beds, 'stock', True); x.scope(beds, 'add') if str(one) not in (x.link(beds)['scope'] or []) else None
    ways = {'its files were changed': lambda: file.write_text(keep + '\n# changed'), 'a file was added': lambda: P('plugins/shop/new.py').write_text('x'), 'the tool was switched off': lambda: x.allow(beds, 'stock', False), 'the connection was switched off': lambda: x.switch(beds, False), 'the plugin was switched off': lambda: x.plug('shop', False), 'the project was taken away': lambda: x.scope(beds, 'drop')}
    for name, change in ways.items():
        def before(): change(); s, asked, job = play(ask); return not asked and s[0]['state'] == 'failed' and not job['tools'] and not running() or (s, asked)
        check('refused without asking: ' + name, before); P('plugins/shop/new.py').unlink(missing_ok=True); undo()
        def meanwhile():
            n = started(); s, asked, _ = play(ask, lambda w: (change(), True)[1]); return len(asked) == 1 and s[0]['state'] == 'failed' and started() == n and not running() or (s, asked, started() - n)
        check('refused although the owner says yes, nothing started: ' + name, meanwhile); P('plugins/shop/new.py').unlink(missing_ok=True); undo()
        def later():   # allowed for the whole task; the change comes after the first call
            seen = []
            real = x.log
            def log(*a): real(*a); seen.append(a[3]); len(seen) == 1 and change()
            x.log = log
            try: s, asked, _ = play(ask + [[S, dict(product='rake')]], lambda w: (True, True))
            finally: del x.log
            return s[0]['state'] == 'done' and s[1]['state'] == 'failed' and 'rake' not in s[1]['detail'] and not running() or s
        check('refused in the middle of a task that was allowed: ' + name, later); P('plugins/shop/new.py').unlink(missing_ok=True); undo()
    check('after everything is as before it works again', works)
    check('a changed plugin gives no skills and its connection cannot be started', lambda: (file.write_text('x'), not [s for s in x.skills() if s['source'] == 'shop'] and refuses(lambda: x.ready(beds), 'blocked') is True and refuses(lambda: x.switch(beds, True), 'blocked') is True)[1]); undo()

    # ---- skills only the owner may choose
    check('a skill only the owner may choose is not offered to the model', lambda: 'Danger' not in [s[0] for s in play([])[2]['skills']] and 'Seeds' in [s[0] for s in play([])[2]['skills']])
    check('and refused when the model asks for it all the same', lambda: (lambda s: s[0]['state'] == 'failed' and 'only when you choose' in s[0]['detail'] and s[1]['state'] == 'done')(play([['use_skill', dict(name='danger')], ['use_skill', dict(name='Seeds')]])[0]))
    check('the owner can still choose it', lambda: x.skill('Danger')['text'] == 'Only on request.')
    def own():
        P('skills/mine').mkdir(parents=True); P('skills/mine/SKILL.md').write_text('---\nname: Mine\ndisable-model-invocation: "yes"\n---\nText.'); x.write(dict(old='Mine', name='Mine', about='b', text='New text.')); return next(s for s in x.skills() if s['name'] == 'Mine')['manual'] is True
    check('editing an own skill keeps that rule', own)
    def long(): P('skills/long').mkdir(); P('skills/long/SKILL.md').write_text('a' * 13000); return 'left out' in x.skill('long')['text'][-200:]
    check('a skill that is too long says so', long)
    check('no hook, monitor, helper or program of the plugin ever ran', lambda: not marker.exists())

    # ---- after an update of the app
    def upgraded():
        old = sqlite3.connect(':memory:'); tool = dict(M['describe'](dict(name='stock', description='d')), on=True); off = dict(M['describe'](dict(name='order', description='d')), on=False)
        old.executescript("create table links(id integer primary key,name text unique collate nocase,kind text,target text,env text default '{}',secrets text default '[]',net integer default 0,folder text default 'No',isOn integer default 0,tools text default '[]',tested real,plugin text default '')")
        for i, on in ((1, 1), (2, 0)): old.execute('insert into links(id,name,kind,target,isOn,tools,tested) values(?,?,?,?,?,?,1)', (i, 'Shop %d' % i, 'program', json.dumps([PY]), on, json.dumps([tool, off])))
        y = M['Extend'](old, trash, Vault()); had = sorted(y.offer(one)); new = y.save(dict(name='New', kind='program', target=[PY])); old.execute('update links set isOn=1,tools=? where id=?', (json.dumps([tool]), new)); again = sorted(M['Extend'](old, trash, Vault()).offer(one))
        rows = [(l['net'], l['folder'], l['on'], [q.get('on') for q in l['tools']]) for l in y.links() if l['id'] < 3]; old.close()
        return had == again == ['shop_1__stock'] and rows == [(0, 'No', 1, [True, False]), (0, 'No', 0, [True, False])] or (had, again, rows)
    check('connections from before keep what they had and get nothing more; a new one starts in no project', upgraded)
    db.close(); os.chdir(here)
print('%s adding plugins, permission for each tool and project' % ('PASS' if not bad else 'FAIL (%d)' % bad)); sys.exit(1 if bad else 0)

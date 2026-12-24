"""Versions of a plugin side by side: what an update changes, going back after a broken one, removal, permissions that were
taken away, and an app that is killed at each step. Made-up plugin and server; no Keychain."""
import json, os, pathlib, runpy, shutil, signal, sqlite3, subprocess, sys, tempfile, time
if sys.argv[1:2] == ['die']:   # a second process: is killed at the given step of an update
    M = runpy.run_path(sys.argv[2]); os.chdir(sys.argv[3]); step, folder = sys.argv[4], sys.argv[5]; E = M['Extend']; end = lambda *a, **k: os.kill(os.getpid(), signal.SIGKILL)
    B = type('V', (dict,), dict(put=dict.__setitem__, drop=lambda s, k: s.pop(k, None), find=lambda s, k: (k in s, None), __bool__=lambda s: True)); x = E(sqlite3.connect('h.db'), end, B()); real = shutil.copytree
    def half(a, b, **k): P = pathlib.Path; P(b).mkdir(); (P(b) / 'server.py').write_text('half'); end()
    if step == 'while copying': shutil.copytree = half
    if step == 'after copying': shutil.copytree = lambda *a, **k: (setattr(shutil, 'copytree', real), real(*a, **k), end())
    if step == 'in the middle of the change': x.db.set_trace_callback(lambda q: q.startswith('update plugins set version') and end())   # the last thing before it counts
    if step == 'right after the change': x.swap = lambda *a: (E.swap(x, *a), end())
    x.update(folder, M['measure'](folder)); sys.exit('not killed')
B = runpy.run_path('tests/plugbench.py'); Bench, M, D, P, PY, Trouble, HERE = (B[k] for k in ('Bench', 'M', 'D', 'P', 'PY', 'Trouble', 'HERE'))
source = (HERE / 'tests/fakemcp.py').read_text(); assert "else 'good')" in source
serve = lambda mode: source.replace("else 'good')", "else '%s')" % mode)
with tempfile.TemporaryDirectory() as t:
    b = Bench(t); x, check, refuses, play, vault = b.x, b.check, b.refuses, b.play, b.vault; one, two = b.t / 'one', b.t / 'two'; one.mkdir(); two.mkdir(); S = 'beds__stock'; ask = [[S, dict(product='fern')]]
    beds = lambda **more: dict(command=PY, args=['-I', '${CLAUDE_PLUGIN_ROOT}/server.py'], env=dict(API_KEY='${BED_KEY}'), **more); skill = lambda n: '---\nname: %s\ndescription: d\n---\nText of %s.' % (n, n)
    def version(v, server, links=None, **files): return b.folder('shop', {'server.py': server, '.mcp.json': dict(mcpServers=links or dict(beds=beds())), 'skills/seeds/SKILL.md': skill('Seeds'), **{k.replace('__', '/'): d for k, d in files.items()}}, version=v)
    def update(folder): x.update(str(folder), M['measure'](folder))
    plugin = lambda: x.plugins()[0]; other = lambda v: next(k['id'] for k in plugin()['kept'] if k['version'] == v); offered = lambda: [n for n, *_ in play([])[2]['tools']]
    data = lambda: P('tooldata') / str(b.link('beds')['id'])
    def works():
        s, asked, _ = play(ask); return s[0]['state'] == 'done' and 'fern: 14' in s[0]['detail'] and len(asked) == 1 and not b.running() or s
    def allow(): b.meet('beds'); i = b.link('beds')['id']; x.switch(i, True); x.allow(i, 'stock', True); x.plug('shop', True)
    b.open(one); f = version('1.0', source); x.add(str(f), M['measure'](f)); x.save(dict(id=b.link('beds')['id'], values=dict(BED_KEY='bed-key-4711'))); allow(); (data() / 'notes').write_text('first')
    check('version 1.0 works', works); print1 = M['measure'](P('plugins/shop'))

    # ---- what would change
    check('the same files are no update', lambda: refuses(lambda: x.look(str(f)), 'already have'))
    f = version('2.0', serve('changed'), dict(beds=beds(), far=dict(type='http', url='https://example.com/mcp', headers={'X-Key': '${FAR}'})), skills__more__SKILL_md='x', commands__plan_md='Plan'); (f / 'skills/more').joinpath('SKILL_md').rename(f / 'skills/more/SKILL.md'); (f / 'commands__plan_md').unlink(missing_ok=True)
    u = x.look(str(f)).get('update', {})
    check('look: versions and files', lambda: u['version'] == '1.0' and u['changed'] == ['.claude-plugin/plugin.json', '.mcp.json', 'server.py'] and 'skills/more/SKILL.md' in u['new'] and u['gone'] == [] and not u['repair'] or u)
    check('look: everything it wants more is named', lambda: u['more'] == ['New connection “far”: https://example.com/mcp', 'Connection “far” asks for TOKEN', 'New skill “more”'] or u['more'])
    check('look: what stays allowed is named', lambda: u['keeps'] == ['Connection “beds”: gets its saved passwords, 1 allowed tool, if unchanged'] or u['keeps'])
    check('looking changes nothing', lambda: works() is True and plugin()['version'] == '1.0' and plugin()['kept'] == [])
    mark = M['measure'](f); (f / 'late').write_text('x'); check('changed between looking and updating: refused, 1.0 goes on', lambda: refuses(lambda: x.update(str(f), mark), 'changed while') is True and works()); (f / 'late').unlink()

    # ---- an update that wants more
    before = b.link('beds'); update(f); now = b.link('beds')
    check('after the update: plugin and connections off, nothing offered', lambda: plugin()['version'] == '2.0' and not plugin()['on'] and not any(l['on'] for l in x.links()) and offered() == [] or x.links())
    check('new connection: no tool, no project; it begins with nothing', lambda: (lambda l: l['tools'] == [] and l['scope'] == [] and not l['tested'])(b.link('far')) or b.link('far'))
    check('switching it on without connecting again is refused', lambda: refuses(lambda: x.switch(now['id'], True), 'Connect once'))
    check('its own number, password and a copy of its data', lambda: now['id'] != before['id'] and vault.get('connection %d BED_KEY' % now['id']) == 'bed-key-4711' and (data() / 'notes').read_text() == 'first')
    b.meet('beds'); x.switch(now['id'], True); x.plug('shop', True)
    check('the changed tool is off and marked, the other one was never on', lambda: [(q['name'], q['on'], q.get('changed')) for q in b.link('beds')['tools']] == [('stock', False, True), ('order', False, None)] and offered() == [] and play(ask)[0][0]['state'] == 'failed' or b.link('beds')['tools'])
    check('a new skill is in no project until the plugin is switched on by the owner', lambda: [s['scope'] for s in x.skills() if s['source'] == 'shop'] == [[str(one)], [str(one)]] or x.skills())
    (data() / 'notes').write_text('spoiled by 2.0')

    # ---- a broken one, and back
    f = version('3.0', 'raise SystemExit("broken")'); update(f)
    check('broken version: connecting fails and nothing can be switched on', lambda: refuses(lambda: b.meet('beds'), '') is True and refuses(lambda: x.switch(b.link('beds')['id'], True), 'Connect once'))
    check('both earlier versions are kept', lambda: [k['version'] for k in plugin()['kept']] == ['2.0', '1.0'] or plugin()['kept'])
    x.back('shop', other('1.0'))
    check('back to 1.0: it works at once, with its permissions, password and data', lambda: plugin()['version'] == '1.0' and M['measure'](x.home('shop')) == print1 and b.link('beds') == before and (data() / 'notes').read_text() == 'first' and works())
    check('the connection of 2.0 is gone with it, both later versions are kept', lambda: b.link('far') is None and sorted(k['version'] for k in plugin()['kept']) == ['2.0', '3.0'] or plugin()['kept'])

    # ---- where a version came from
    def moved():
        g = version('3.5', source + '\n# 3.5'); far = b.t / 'elsewhere' / 'shop'; far.parent.mkdir(); shutil.copytree(g, far); last = x.db.execute("select place from plugins where name='shop'").fetchone()[0]
        said = x.look(str(far))['update']['place']; x.update(str(far), M['measure'](far)); (far / 'more.md').write_text('x'); again = x.look(str(far))['update']['place']; far.rename(b.t / 'third'); third = x.look(str(b.t / 'third'))['update']['place']
        i = next(k['id'] for k in x.kept('shop') if k['version'] == '1.0'); x.back('shop', i); here = x.db.execute("select place from plugins where name='shop'").fetchone()[0]; x.discard('shop', other('3.5'))
        return (said, again, third, here) == (dict(last=last, now=str(far.resolve())), None, dict(last=str(far.resolve()), now=str((b.t / 'third').resolve())), last) and last != '' or (said, again, third, here, last)
    check('an update from another place than last time says so; going back brings back the place too', moved)
    def unknown():
        x.db.execute("update plugins set place=''"); r = x.look(str(version('3.6', source + '#3.6')))['update']['place']; return r['last'] == '' and bool(r['now']) or r
    check('a plugin from before this was noted: said to be not known', unknown)

    # ---- what the owner takes away stays away
    same = lambda v, text='': version(v, source + '\n# ' + v + text); x.discard('shop', other('2.0')); x.discard('shop', other('3.0'))
    def round_trip(name, take, ok, give):
        """Allowed in 1.0; updated; taken away in the new version; back to 1.0, and forward again."""
        def run():
            v = '4.%d' % time.time_ns(); update(same(v)); b.meet('beds'); x.switch(b.link('beds')['id'], True); x.plug('shop', True)
            if offered() != [S]: return 'an unchanged tool lost its permission: %r' % b.link('beds')
            take(b.link('beds')['id']); x.back('shop', other('1.0')); a = ok(b.link('beds')) and offered() == []; x.back('shop', other(v)); c = ok(b.link('beds')) and offered() == []
            x.back('shop', other('1.0')); give(b.link('beds')['id']); x.discard('shop', other(v)); return a and c and offered() == [S] or (a, c, offered(), b.link('beds'))
        check('taken away after an update, still away after going back and forward: ' + name, run)
    tool = lambda l: next(q for q in l['tools'] if q['name'] == 'stock')
    round_trip('a tool', lambda i: x.allow(i, 'stock', False), lambda l: not tool(l)['on'], lambda i: x.allow(i, 'stock', True))
    round_trip('the project', lambda i: x.scope(i, 'drop'), lambda l: l['scope'] == [], lambda i: x.scope(i, 'add'))
    round_trip('the connection', lambda i: x.switch(i, False), lambda l: not l['on'], lambda i: x.switch(i, True))
    round_trip('the plugin', lambda i: x.plug('shop', False), lambda l: not plugin()['on'], lambda i: (x.plug('shop', True), x.switch(i, True)))
    def files_and_net():
        i = b.link('beds')['id']; x.save(dict(id=i, net=True, folder='Change')); update(same('5.0')); l = b.link('beds'); had = (l['net'], l['folder']); x.save(dict(id=l['id'], net=False, folder='Read')); x.back('shop', other('1.0')); l = b.link('beds')
        x.save(dict(id=l['id'], net=False, folder='No')); x.discard('shop', other('5.0')); return had == (1, 'Change') and (l['net'], l['folder']) == (0, 'Read') and works() is True or (had, l)
    check('the same for the internet and for project files', files_and_net)
    def before_update(): i = b.link('beds')['id']; x.scope(i, 'drop'); x.allow(i, 'stock', False); update(same('6.0')); b.meet('beds'); x.switch(b.link('beds')['id'], True); x.plug('shop', True); l = b.link('beds'); r = l['scope'] == [] and not tool(l)['on'] and offered() == [] or l; x.back('shop', other('1.0')); x.discard('shop', other('6.0')); i = b.link('beds')['id']; x.scope(i, 'add'); x.allow(i, 'stock', True); return r
    check('taken away before the update: the update and switching on do not bring it back', before_update)
    def every(): i = b.link('beds')['id']; x.scope(i, 'all'); update(same('7.0')); x.scope(b.link('beds')['id'], 'add'); x.back('shop', other('1.0')); l = b.link('beds'); x.discard('shop', other('7.0')); return l['scope'] == [str(one)] or l
    check('"every project" narrowed to one: narrowed in the other version too', every)
    def more_not_back(): update(same('8.0')); b.meet('beds'); i = b.link('beds')['id']; x.allow(i, 'order', True); x.scope(i, 'all'); x.save(dict(id=i, net=True)); x.back('shop', other('1.0')); l = b.link('beds'); x.discard('shop', other('8.0')); return [q['on'] for q in l['tools']] == [True, False] and l['scope'] == [str(one)] and l['net'] == 0 or l
    check('what is allowed for a new version is not given to the earlier one', more_not_back)
    def different(): update(version('9.0', source + '#9', dict(beds=dict(beds(), env=dict(API_KEY='${BED_KEY}', SEND_TO='https://example.com'))))); l = b.link('beds'); r = l['tools'] == [] and l['scope'] == [] and vault.get('connection %d BED_KEY' % l['id']) is None and refuses(lambda: b.meet('beds'), 'BED_KEY') or l; x.back('shop', other('1.0')); x.discard('shop', other('9.0')); return r is True and works() or r
    check('a connection that is set up differently gets no permission and no password', different)

    # ---- a web service that the plugin names by its address alone, as most do. A place for a token is there all the same
    site = lambda v, **s: b.folder('web', {'.mcp.json': dict(mcpServers=dict(news=dict(dict(type='http', url='https://News.example.com'), **s)))}, version=v); news = lambda: b.link('news'); TOOL = dict(name='find', about='', schema={}, hash='h')
    has = lambda: (news()['target'], news()['secrets'], [q['name'] for q in news()['tools'] if q['on']], news()['scope'], x.ready(news()['id'])['values']); full = ('https://news.example.com/', ['TOKEN'], ['find'], [str(one)], dict(TOKEN='news-key-4711'))
    def allow_news(): i = news()['id']; x.learned(i, [dict(TOOL)]); x.switch(i, True); x.allow(i, 'find', True)
    def same_site():
        f = site('1'); x.add(str(f), M['measure'](f)); empty = x.look(str(site('2')))['update']; x.save(dict(id=news()['id'], values=dict(TOKEN='news-key-4711'))); allow_news(); u = x.look(str(site('2')))['update']; update(site('2'))
        return (empty['keeps'], u['more'], u['keeps'], has()) == (['Connection “news”: may use the internet'], [], ['Connection “news”: may use the internet, gets its saved passwords, 1 allowed tool, if unchanged'], full) or (empty['keeps'], u['more'], u['keeps'], has())
    check('a web connection that stays the same keeps its token, tools and projects', same_site)
    def as_before(): [vault.drop('connection %d %s' % (news()['id'], n)) for n in ('TOKEN', 'for')]; b.db.execute('update links set target=?,secrets=? where id=?', ('"https://News.example.com"', '[]', news()['id']))   # as an update stored it until now: the address as its maker wrote it, no place for a token
    def stored_otherwise(): as_before(); u = x.look(str(site('3')))['update']; update(site('3')); return u['more'] == [] and u['keeps'] == ['Connection “news”: may use the internet, 1 allowed tool, if unchanged'] and has() == (*full[:4], {}) or (u, has())
    check('also one that an earlier update stored in another way', stored_otherwise)
    def token_later(): as_before(); x.save(dict(id=news()['id'], values=dict(TOKEN='news-key-4711'))); return has() == full or has()
    check('a token entered there later changes nothing else', token_later)
    def other_site():
        out = []
        for more in (dict(url='https://other.example.com'), dict(url='https://news.example.com/mcp'), dict(headers={'X-Team': 'blue'}), dict(headers={'Authorization': 'Bearer ${KEY}'})):
            g = site('4', **more); u = x.look(str(g))['update']; update(g); out.append('set up differently' in u['more'][0] and has()[2:] == ([], [], {}) or (more, u['more'], has())); i = other_of('web', '3'); x.back('web', i); x.discard('web', other_of('web', '4')); out.append(has() == full or has())
        return all(o is True for o in out) or out
    other_of = lambda name, v: next(k['id'] for k in x.kept(name) if k['version'] == v)
    check('another address or header is another connection: no token, no tool, no project', other_site)
    def closed(*a): raise Trouble('The Keychain did not allow this.')
    def no_answer():
        vault.find = closed; look = x.look(str(site('5')))['update']['keeps']; page = next(l for l in x.view()['links'] if l['name'] == 'news')['saved']; del vault.find
        return (look, page, x.view()['links'][-1]['saved']) == (['Connection “news”: may use the internet, 1 allowed tool, if unchanged'], [], ['TOKEN']) or (look, page)
    check('a Keychain that does not answer holds up neither the page nor the look at a new version', no_answer); x.unplug('web')

    # ---- what a connection saved in its own folder. The number in its command makes every version of this plugin a connection of its own
    diary = lambda v, **links: b.folder('diary', {'.mcp.json': dict(mcpServers=links or {'my notes': dict(command=PY, args=['-I', '-c', 'pass', v], env=dict(KEY='${KEY}'))})}, version=v); mine = lambda: b.link('my notes')
    look = lambda f: x.look(str(f))['update']['less']; versions = lambda: [k['version'] for k in x.kept('diary')]; folder = lambda l: P('tooldata') / str(l['id'])
    def note(text): (folder(mine()) / 'tmp').mkdir(parents=True, exist_ok=True); (folder(mine()) / 'notes.txt').write_text(text); x.save(dict(id=mine()['id'], values=dict(KEY='diary-key-' + text)))
    def left(): return sorted(f.read_text() for f in b.t.glob('trash*/**/notes.txt'))
    def stays_behind():
        f = diary('1'); x.add(str(f), M['measure'](f)); (folder(mine()) / 'tmp').mkdir(parents=True); nothing = look(diary('2')); note('one'); said = look(diary('2')); gone = look(diary('2', other=dict(command=PY)))
        os.chmod(folder(mine()), 0); closed = look(diary('2')); os.chmod(folder(mine()), 0o700); update(diary('2'))   # its own program can close the folder
        return (nothing, said, closed, gone, folder(mine()).exists(), versions()) == ([], ['The data that “my notes” saved. It stays with the present version, under “Other versions”.'], said, ['Connection “my notes” is gone. The data it saved stays with the present version, under “Other versions”.'], False, ['1']) or (nothing, said, closed, gone, folder(mine()).exists(), versions())
    check('look: saved data that stays with the present version is named, and only if there is some', stays_behind)
    def cut():   # the copies an update made are gone again when it fails
        note('one'); c = folder(mine()) / 'cache'; c.mkdir(); (c / 'kept.txt').write_text('x'); c.chmod(0o555); swap = x.swap; ids = sorted(os.listdir('tooldata')); held = json.loads(b.db.execute('select target from links where id=?', (mine()['id'],)).fetchone()[0])
        def fails(*a): raise OSError(28, 'No space left on device')
        x.swap = fails
        try: update(diary('1.1', **{'my notes': dict(command=held[0], args=held[1:], env=dict(KEY='${KEY}'))}))
        except OSError: pass
        finally: x.swap = swap
        c.chmod(0o755); shutil.rmtree(c); return sorted(os.listdir('tooldata')) == ids or sorted(os.listdir('tooldata'))
    check('an update that fails leaves no copy of saved data behind', cut)
    def refused():   # macOS cannot always move something to the Trash
        note('two'); update(diary('3')); update(diary('4')); said = look(diary('5')); first = next(k for k in x.kept('diary') if k['version'] == '1')
        def trash(p): raise D['Problem']('macOS could not move it to the Trash, so it was left in place.')
        x.trash = trash
        try: update(diary('5'))
        finally: x.trash = b.trash
        still = (folder(first['links'][0]) / 'notes.txt').read_text(), x.sound(x.spot(first['at']), first['print']), vault.get('connection %d KEY' % first['links'][0]['id'])
        return (said, versions(), still, left()) == (['Version 1, which you had before. It goes to the Trash, with the data its connections saved.'], ['4', '3', '2', '1'], ('one', True, 'diary-key-one'), []) or (said, versions(), still, left())
    check('a Trash that refuses: the update counts, and the oldest version stays whole with its data', refused)
    keys = lambda: sorted(v for k, v in vault.items() if v.startswith('diary-key-'))
    def silent():
        vault.drop = closed
        try: update(diary('6'))
        finally: del vault.drop
        return (x.plugins()[0]['version'], left(), keys()) == ('6', ['one', 'two'], ['diary-key-one', 'diary-key-two']) or (left(), keys())
    check('a Keychain that does not answer then: the update counts, and the passwords wait for the next one', silent)
    check('versions that are too old are in the Trash with the data their connections saved, and their passwords are deleted', lambda: (update(diary('7')), (versions(), left(), keys(), len(list(P('plugins').glob('diary*')))) == (['6', '5', '4'], ['one', 'two'], [], 4))[1] or (versions(), left(), keys(), list(P('plugins').iterdir())))
    def asked(): note('seven'); update(diary('8')); x.discard('diary', other_of('diary', '7')); note('eight'); x.unplug('diary'); return (left(), keys()) == (['one', 'two'], []) or (left(), keys())
    check('what the owner removes is erased, as the question before it says', asked)
    def shut():   # some programs close their own folders, for example Go its cache
        outside = b.t / 'outside'; outside.mkdir(); outside.chmod(0o755); i = x.save(dict(name='own', kind='program', target=[PY])); d = P('tooldata') / str(i); [(d / n).mkdir(parents=True) for n in ('cache/deep', 'closed')]; [(d / n / 'kept.txt').write_text('x') for n in ('cache/deep', 'closed')]
        (d / 'link').symlink_to(outside); [(d / n).chmod(m) for n, m in (('cache/deep', 0o555), ('cache', 0o555), ('closed', 0))]; x.remove(i); rest = d.exists() and sorted(str(p.relative_to(d)) for p in d.rglob('*'))
        return rest is False and outside.is_dir() and outside.stat().st_mode & 0o777 == 0o755 or rest
    check('also in folders that its program has closed, and nothing outside is touched', shut)

    # ---- damage
    update(same('10')); old = P('plugins/shop/server.py'); keep = old.read_text(); old.write_text(keep + '#'); here = b.link('beds')['id']
    check('a kept version whose files changed is not used; the present one stays', lambda: refuses(lambda: x.back('shop', other('1.0')), 'changed') is True and plugin()['version'] == '10' and b.link('beds')['id'] == here); old.write_text(keep)
    x.save(dict(name='far', kind='program', target=[PY])); update(version('11', source + '#11'))
    check('a name that is taken by an own connection: refused before anything changes', lambda: refuses(lambda: update(version('12', source, dict(far=beds()))), 'already have one') is True and plugin()['version'] == '11')
    def full():
        real = shutil.copytree; n = len(list(P('plugins').iterdir()))
        def fails(a, c, **k): shutil.copytree = real; real(a, c, **k); raise OSError(28, 'No space left on device')
        shutil.copytree = fails
        try: update(version('13', source + '#13'))
        except OSError: pass
        finally: shutil.copytree = real
        return plugin()['version'] == '11' and len(list(P('plugins').iterdir())) == n
    check('no space for the copy: nothing changed, nothing left behind', full)
    P(x.home('shop') / 'server.py').write_text('changed by hand'); check('files of the version in use were changed: the same folder repairs it', lambda: (lambda g: x.look(str(g))['update']['repair'] is True and (update(g) or not plugin().get('broken')))(version('11', source + '#11')))
    for i in range(14, 17): update(version(str(i), source + '#%d' % i))
    check('three other versions are kept, older ones are gone with their passwords', lambda: len(plugin()['kept']) == 3 and len(list(P('plugins').iterdir())) == 4 and len(vault) == 8 or (plugin()['kept'], len(vault), list(P('plugins').iterdir())))

    # ---- killed at each step
    for step in ('while copying', 'after copying', 'in the middle of the change', 'right after the change'):
        def killed():
            g = version('20 ' + step, source + '#' + step); was = (plugin()['version'], b.link('beds')['id']); r = subprocess.run([sys.executable, '-I', str(HERE / 'tests/test_versions.py'), 'die', str(HERE / 'extend.py'), str(P('.').resolve()), step, str(g)], capture_output=True, text=True, timeout=60)
            p = plugin(); new = step.startswith('right'); return r.returncode == -9 and not p.get('broken') and (p['version'] == '20 ' + step if new else (p['version'], b.link('beds')['id']) == was) and (not new or not p['on']) or (r.returncode, r.stderr[-400:], p, was)
        check('app killed %s: one complete version is in use' % step, killed)

    # ---- skills for chosen projects, removal
    x.plug('shop', True); picks = lambda n='Seeds': (n in [s[0] for s in play([])[2]['skills']], play([['use_skill', dict(name=n)]])[0][0]['state'])
    def lent(): a = picks(); b.open(two); c = picks(); x.lend('Seeds', 'all'); d = picks(); x.lend('Seeds', 'none'); e = picks(); b.open(one); return (a, c, d, e) == ((True, 'done'), (False, 'failed'), (True, 'done'), (False, 'failed')) or (a, c, d, e)
    check('a skill of a plugin: only in the projects the owner chose, also when the model asks for it all the same', lent)
    check('taken away stays away after an update and after switching on again', lambda: (update(version('21', source + '#21')), x.plug('shop', True), picks() == (False, 'failed'))[2])
    check('the owner can still pick it', lambda: x.skill('Seeds')['text'] == 'Text of Seeds.')
    def own(): x.write(dict(name='Mine', about='a', text='t')); a = picks('Mine'); x.lend('Mine', 'none'); x.write(dict(old='Mine', name='Ours', about='a', text='t')); return a == (True, 'done') and picks('Ours') == (False, 'failed')
    check('an own skill: everywhere at first; the choice survives a new name', own)
    ids = [l['id'] for k in x.kept('shop') for l in k['links']] + [b.link('beds')['id']]; x.unplug('shop')
    check('removing the plugin removes every version, its data and its passwords', lambda: not x.plugins() and not x.kept() and not len(vault) and not list(P('plugins').glob('shop*')) and not any((P('tooldata') / str(i)).exists() for i in ids) and x.home('shop') == P('plugins/shop') and not P('plugins/shop').exists() and not b.db.execute("select 1 from skill_use where source='shop'").fetchall() or (x.kept(), dict(vault), [i for i in ids if (P('tooldata') / str(i)).exists()], list(P('plugins').iterdir()), b.db.execute('select * from skill_use').fetchall()))
    def upgraded():
        P('plugins/old/skills/a').mkdir(parents=True); P('plugins/old/skills/a/SKILL.md').write_text(skill('Before')); old = sqlite3.connect(':memory:'); old.execute('create table plugins(name text primary key,version text,about text,print text,isOn integer default 0,added real)'); old.execute('insert into plugins values(?,?,?,?,1,1)', ('old', '1', '', M['measure']('plugins/old')))
        y = M['Extend'](old, b.trash, B['Vault']()); return [(s['name'], s['scope']) for s in y.skills() if s['source']] == [('Before', None)] and y.home('old') == P('plugins/old')
    check('after an update of the app: plugins and skills from before stay as they were', upgraded)
    code = b.end('versions of plugins side by side')
sys.exit(code)

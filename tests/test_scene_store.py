"""3D scenes in the history, on made-up data in a temporary folder: revisions, assets, checkpoints, conflicts, limits, a save that fails half way,
deletion with the chat, and that own.py takes the three tables for the app's own, so a backup and a rescued history keep them."""
import base64, copy, hashlib, json, os, pathlib, re, runpy, sqlite3, sys, tempfile, types

here = pathlib.Path(__file__).resolve().parent.parent
S, B, L = (runpy.run_path(str(here / n)) for n in ('store.py', 'backup.py', 'scene_store.py'))
TABLES = ('scenes', 'scene_revisions', 'scene_assets')
PNG = b'\x89PNG\r\n\x1a\n' + bytes(range(256)); SHA = hashlib.sha256(PNG).hexdigest(); B64 = base64.b64encode(PNG).decode()


def state(angle=0, **more):
    return dict(schema=1, name='Lamp', units='m', next=3, objects=dict(o1=dict(id='o1', name='Base', kind='group', parent=None, visible=True, transform=dict(t=[0, 0, 0], r=[0, angle, 0], s=[1, 1, 1])),
                o2=dict(id='o2', name='Shade', kind='mesh', parent='o1', mat='m1', source=dict(shape='cone'))), materials=dict(m1=dict(name='Warm ivory', color=[.9, .85, .7], alpha=1)),
                lights={}, camera=dict(eye=[1, 1, 1], target=[0, 0, 0], up=[0, 1, 0], fov=40), anim=dict(length=2, fps=60, tracks=[dict(id='o2', path='transform.r.0', keys=[dict(t=0, v=0, ease='linear'), dict(t=2, v=90, ease='linear')])]), links=[], **{'assets': {}, **more})
def textured(**k): return state(assets=dict(a1=dict(type='image/png', sha256=SHA, **k)))
def rows(s): return {t: s.db.execute('select * from %s order by id' % t).fetchall() for t in TABLES}


with tempfile.TemporaryDirectory() as d:
    os.chdir(d); s = S['Store'](); room = s.current
    def op(name, data=None, base=None, sid=None, chat=None):
        out = L['handle'](s.db, chat or room, name, None if data is None else json.dumps(data), base, sid); assert len(out) == 1 and set(out[0]) == {'scene'}
        return json.loads(json.dumps(out[0]['scene'], allow_nan=False))
    def refused(words, *a, **k):
        before = rows(s); got = op(*a, **k); assert 'error' in got and words in got['error']['message'], (words, got); assert rows(s) == before; return got

    v = op('create', dict(title='  Desk\nlamp ', state=state()))['view']; sid = v['id']; first = v['rev']
    assert v['title'] == 'Desk lamp' and v['state'] == state() and v['assets'] == {} and v['missing'] == [] and v['linked'] is None
    assert op('open', sid=sid)['view'] == v and [x['id'] for x in op('list')['list']['scenes']] == [sid]
    second = op('save', dict(state=state(45), kind='edit'), first, sid)['saved']['rev']
    assert second > first and op('open', sid=sid)['view']['state'] == state(45) and op('save', dict(state=state(45), kind='edit'), second, sid)['saved']['rev'] == second
    got = refused('changed since', 'save', dict(state=state(90), kind='edit'), first, sid); assert got['error']['kind'] == 'conflict' and got['view']['rev'] == second and got['view']['state'] == state(45)
    print('PASS a scene is saved as revisions, one that is as it was gives none, and a late save gets the scene as it is now')

    refused('is missing', 'save', dict(state=textured(), kind='edit'), second, sid)
    refused('arrive whole', 'save', dict(state=textured(), kind='edit', assets={SHA: base64.b64encode(PNG[1:]).decode()}), second, sid)
    third = op('save', dict(state=textured(), kind='edit', assets={SHA: B64}), second, sid)['saved']['rev']
    fourth = op('save', dict(state={**textured(), 'name': 'Lamp 2'}, kind='edit'), third, sid)['saved']['rev']   # the bytes are sent once
    v = op('open', sid=sid)['view']; assert v['assets'] == {SHA: B64} and 'bytes' not in v['state']['assets']['a1'] and len(rows(s)['scene_assets']) == 1
    other = op('create', dict(title='Two', state=textured(bytes=B64)))['view']; assert other['assets'] == {SHA: B64} and 'bytes' not in rows(s)['scene_revisions'][-1][-1]
    print('PASS the bytes of a picture are checked, kept once for a scene, and not in its revisions')

    assert op('checkpoint', dict(label='Before the party'), fourth, sid)['revisions']['list'][0]['label'] == 'Before the party'
    v = op('restore', dict(rev=first), fourth, sid)['view']; assert v['state'] == state() and v['rev'] > fourth
    assert [r['kind'] for r in op('revisions', sid=sid)['revisions']['list']] == ['restore', 'edit', 'edit', 'edit', 'create'] and op('restore', dict(rev=fourth), v['rev'], sid)['view']['assets'] == {SHA: B64}
    refused('not there', 'restore', dict(rev=other['rev']), op('open', sid=sid)['view']['rev'], sid)
    assert op('rename', dict(title='Reading lamp'), sid=sid)['list']['scenes'][0]['title'] in ('Reading lamp', 'Two')
    print('PASS checkpoints and restore, and nothing in the history is rewritten')

    big = op('create', dict(title='Large files', state=state()))['view']; at = big['rev']
    for n in range(5):   # each file is used by one state only: together they are more than one state may hold
        data = bytes([n]) * (25 << 20); sha = hashlib.sha256(data).hexdigest(); ask = dict(state=state(assets=dict(a1=dict(type='image/png', sha256=sha))), kind='edit', assets={sha: base64.b64encode(data).decode()})
        got = op('save', ask, at, big['id']); assert 'saved' in got, got; at = got['saved']['rev']
    old = [hashlib.sha256(bytes([n]) * (25 << 20)).hexdigest() for n in range(5)]
    refused('larger than 96 MB', 'save', dict(state=state(assets={'a%d' % n: dict(type='image/png', sha256=x) for n, x in enumerate(old)}), kind='edit'), at, big['id']); op('delete', sid=big['id'])
    print('PASS files of earlier states do not count against what a scene may hold')

    head = op('open', sid=sid)['view']['rev']; put = lambda words, st: refused(words, 'save', dict(state=st, kind='edit'), head, sid)
    loop = state(); loop['objects']['o1']['parent'] = 'o2'; put('inside itself', loop)
    odd = state(); odd['objects']['o1']['kind'] = 'script'; put('cannot be read', odd)
    look = dict(environment='evening', brightness=1, exposure=.42, bloom=.7, grain=.5, sky=False, backdrop=[.055, .05, .052], focus=dict(object='o2', blur=.35)); put('cannot be read', state(look=[]))
    assert json.loads(L['_checked'](state(look=look))[0])['look'] == look
    deep = []
    for _ in range(40): deep = [deep]
    put('too large', state(extra=deep)); put('too large', state(extra=[0] * 400_001)); put('too long', state(extra='x' * 70_000)); put('more than 2000', {**state(), 'objects': {'o%d' % i: dict(kind='mesh') for i in range(2001)}})
    put('newer version', {**state(), 'schema': 2}); put('out of range', state(extra=2 ** 60)); put('cannot be read', state(extra='\ud800')); put('cannot be read', []); put('cannot be read', {**state(), 'schema': True})
    before = rows(s)
    for bad in ('NaN', 'Infinity', '1e999', '[' * 100_000, '{"a":'):
        got = L['handle'](s.db, room, 'save', '{"kind":"edit","state":%s}' % json.dumps(state(extra='@')).replace('"@"', bad), head, sid)[0]['scene']; assert 'error' in got, bad
    assert rows(s) == before
    for a in (('nothing',), (['list'],), ('save', dict(state=state()), head, sid), ('save', dict(state=state(), kind='edit', path='/etc'), head, sid), ('save', dict(state=state(), kind='a b'), head, sid), ('open', None, None, True), ('open', None, None, '1'), ('save', dict(state=state(), kind='edit'), None, sid)): refused('', *a)
    print('PASS loops, odd kinds, depth, counts, long texts, NaN, newer and torn scenes are refused in words, and nothing is written')

    # what the page accepts can be kept: its limits are these or narrower ones
    line = next(l for l in (here / 'scene' / 'model.mjs').read_text().split('\n') if l.startswith('export const LIMITS')); page = {k: int(v) for k, v in re.findall(r'(\w+): (\d+)', line)}
    for k, n in dict(L['MOST'], fileBytes=L['ASSET'], assetBytes=L['ASSETS'], state=L['STATE'], values=L['VALUES']).items(): assert 0 < page[k] <= n, (k, page[k], n)
    print('PASS the page allows no more than can be saved')

    # no space, or a crash, half way through a save with a new asset
    more = PNG + b'2'; sha = hashlib.sha256(more).hexdigest(); s.db.execute('create temp trigger stop before update on scenes begin select raise(abort, "stopped"); end')
    sys.stderr = open(os.devnull, 'w')
    refused('could not be saved', 'save', dict(state=state(assets=dict(b=dict(type='image/png', sha256=sha))), kind='edit', assets={sha: base64.b64encode(more).decode()}), head, sid)
    sys.stderr = sys.__stderr__; s.db.execute('drop trigger stop')
    # bytes that were lost do not hold up the next save, and are named
    s.db.execute('update scene_assets set bytes=? where scene=?', ('AAAA', other['id'])); s.db.commit(); v = op('open', sid=other['id'])['view']; assert v['assets'] == {} and v['missing'] == [SHA]
    s.db.execute('delete from scene_assets where scene=?', (other['id'],)); s.db.commit(); assert 'saved' in op('save', dict(state={**textured(), 'name': 'x'}, kind='edit'), other['rev'], other['id'])
    print('PASS a save that fails half way leaves nothing, and lost bytes are named without holding up work')

    # a scene may change its files again and again: only those that a state uses count as its size, and those of its history have a wider limit
    g = L['_keep'].__globals__; was = g['ASSETS'], g['HISTORY']; g['ASSETS'], g['HISTORY'] = 1000, 3000
    def blob(n, size=600): raw = bytes([n]) * size; return hashlib.sha256(raw).hexdigest(), base64.b64encode(raw).decode()
    def using(*blobs): return dict(state=state(assets={'b%d' % i: dict(type='image/png', sha256=h) for i, (h, _) in enumerate(blobs)}), kind='edit', assets=dict(blobs))
    v = op('create', {k: x for k, x in dict(title='Changing', **using(blob(1))).items() if k != 'kind'})['view']; at = v['rev']
    for n in range(2, 6): at = op('save', using(blob(n)), at, v['id'])['saved']['rev']
    refused('larger than', 'save', using(blob(5), blob(6)), at, v['id'])
    got = refused('earlier states', 'save', using(blob(6)), at, v['id']); assert got['error']['kind'] == 'full'
    new = op('create', {k: x for k, x in dict(title='Changed', **using(blob(6))).items() if k != 'kind'})['view']; assert new['assets'] and op('save', dict(state=state(), kind='edit'), at, v['id'])['saved']['rev'] > at
    op('delete', sid=v['id']); op('delete', sid=new['id']); g['ASSETS'], g['HISTORY'] = was
    # the project of a scene can be deleted before the scene is saved
    s.db.execute("insert into linked(room,title) values(?,'Gone')", (room,)); gone = s.db.execute('select max(id) from linked').fetchone()[0]; s.db.execute('delete from linked where id=?', (gone,)); s.db.commit()
    v = op('create', dict(title='Without', state=state(), linked=gone))['view']; assert v['linked'] is None; op('delete', sid=v['id'])
    print('PASS files that a scene no longer uses do not stop it, and neither does a project that was deleted')

    s.manage(dict(action='new')); away = s.current; mine = op('create', dict(title='Other chat', state=textured(bytes=B64)), chat=away)['view']['id']
    refused('another chat', 'open', sid=sid, chat=away); s.db.execute("insert into linked(room,title) values(?,'Here')", (room,)); other_ = s.db.execute('select max(id) from linked').fetchone()[0]; s.db.commit(); refused('another chat', 'create', dict(title='x', state=state(), linked=other_), chat=away); refused('another chat', 'create', dict(title='x', state=state(), linked='1')); s.db.execute('delete from linked'); s.db.commit()
    s.manage(dict(action='new', temp=True)); refused('temporary', 'create', dict(title='x', state=state()), chat=s.current); s.manage(dict(action='open', id=room))
    s.manage(dict(action='trash', ids=[away])); refused('no longer available', 'open', sid=mine, chat=away); s.manage(dict(action='restore', ids=[away])); assert 'view' in op('open', sid=mine, chat=away)
    kept = rows(s); assert not B['own'].foreign(s.db); s.db.close(); s = S['Store'](); assert not s.cleaned and rows(s) == kept
    B['_rescue'](s.db, 'mended.db'); m = sqlite3.connect('mended.db'); assert rows(types.SimpleNamespace(db=m)) == kept; m.close(); s.db.close()
    B['make']('backup.zip', 'test'); s = S['Store'](); s.db.execute('delete from scene_revisions'); s.db.commit(); s.db.close()
    B['stage']('backup.zip'); B['confirm'](); assert not B['apply_pending']().get('error'); s = S['Store'](); assert rows(s) == kept
    s.manage(dict(action='trash', ids=[away])); s.manage(dict(action='purge', ids=[away]))
    assert not s.db.execute('select 1 from scenes where id=?', (mine,)).fetchone() and not any(s.db.execute('select 1 from %s where scene=?' % t, (mine,)).fetchone() for t in TABLES[1:]) and len(rows(s)['scenes']) == 2
    s.db.execute('delete from rooms where id=?', (room,)); s.db.commit(); s.db.close(); s = S['Store'](); assert rows(s) == dict.fromkeys(TABLES, [])   # erased by a version from before the 3D workspace
    print('PASS a scene stays in its chat, survives restart, backup, restore and a rescued history, and leaves no row when its chat is deleted for good')
    s.db.close(); os.chdir('/')

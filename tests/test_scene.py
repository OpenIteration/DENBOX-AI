"""The app's side of the 3D workspace, cut out of release.py, with stand-ins for macOS and the model: importing and saving through the file windows
of the app, and a question that only a model of this computer gets. Nothing is shown and no model is loaded."""
import ast, base64, hashlib, json, os, pathlib, runpy, shutil, sqlite3, subprocess, sys, tempfile, threading, traceback, types

here = pathlib.Path(__file__).resolve().parent.parent; ns = types.SimpleNamespace
S, L = runpy.run_path(str(here / 'store.py')), runpy.run_path(str(here / 'scene_store.py'))
source = (here / 'release.py').read_text(); assert source == (here / 'studio.py').read_text() and "action in ('scene','sceneImport','sceneSave'):sceneact(action,x)" in source
mine = [n for n in ast.parse(source).body if isinstance(n, ast.FunctionDef) and n.name in ('sceneact', 'sceneask', 'scenerun', 'sceneended', 'linkedroute', 'linkedbusy')]; assert len(mine) == 6
tmp = pathlib.Path(tempfile.mkdtemp()).resolve(); os.chdir(tmp); s = S['Store'](); room = s.current
sent, later, threads, panel, asked = [], [], [], dict(ok=1), []
PNG = b'\x89PNG\r\n\x1a\n' + bytes(99); b64 = lambda raw: base64.b64encode(raw).decode()
STATE = dict(schema=1, name='Lamp', units='m', next=1, objects={}, materials={}, lights={}, camera={}, anim=dict(length=2, fps=60, tracks=[]), links=[], assets={})


class Thread:
    def __init__(self, target, args=(), daemon=None): self.run = lambda: target(*args)
    def start(self): threads.append(self)


answer = [json.dumps(dict(status='Reading your files')), 'stray', json.dumps(dict(outputs=dict(scene='{"edits":[]}')))]
class Worker:
    def __init__(self, args, **k): self.pid = 0; self.args = args; self.stdin = ns(write=lambda t: asked.append((args, json.loads(t))), close=lambda: None); self.stdout = [l + '\n' for l in answer]
    def wait(self, timeout=None): return 0


class Panel:
    savePanel = openPanel = classmethod(lambda c: c())
    def setNameFieldStringValue_(self, n): panel['name'] = n
    def setAllowedFileTypes_(self, t): panel['types'] = t
    def runModal(self): return panel['ok']
    def URL(self): return ns(path=lambda: str(panel['path']))


route, case = dict(model=None, why=''), {}
g = dict(json=json, os=os, pathlib=pathlib, tempfile=tempfile, traceback=traceback, store=s, db=s.db, SCENE=L, sceneasking=[None], job=None, background=None, talk=None, stopped=set(), lastline=[0], threading=ns(Thread=Thread),
         AppHelper=ns(callAfter=lambda f, *a: later.append((f, a))), send=lambda v: sent.append(json.loads(json.dumps(v))), routes=ns(decide=lambda *a, **k: route, env=lambda r: {}), hub=ns(active=lambda: None, ENGINE=dict(own=lambda r: r == 'bundled')),
         agent=ns(busy=lambda: False), measuring={}, caseenv=lambda: case, cool=lambda: None, giveway=lambda: None, tuned=lambda: {}, ours=lambda m: False, heat=lambda: None, quell=lambda p: None, answerwaiting=lambda: None,
         subprocess=ns(Popen=Worker), time=ns(monotonic=lambda: 0), A=ns(NSSavePanel=Panel, NSOpenPanel=Panel, NSModalResponseOK=1))
exec(compile(ast.Module(body=mine, type_ignores=[]), 'release.py', 'exec'), g)


def pump():
    while threads or later:
        if threads: threads.pop(0).run()
        else: f, a = later.pop(0); f(*a)
def act(action, **x):
    sent.clear(); g['sceneact'](action, x); pump(); return [m['scene'] for m in sent]
def error(got, words): assert words in got[-1]['error']['message'], got


sid = act('scene', op='create', data=json.dumps(dict(title='Desk: lamp/one', state=STATE)))[0]['view']['id']
case['HARBOR_CASE'] = 'Alder'; error(act('scene', op='create', data='{}'), 'legal case'); case.clear()
print('PASS a scene is made through the app, and not in a legal case')

for name, raw, kind in (('a.png', PNG, 'png'), ('b.JPEG', b'\xff\xd8\xff\xe0' + bytes(9), 'jpg'), ('c.glb', b'glTF' + bytes(20), 'glb'), ('d.ply', b'ply\nformat ascii 1.0\n', 'ply'), ('e.xyz', b'0 0 1\n', 'xyz')):
    panel['path'] = tmp / name; panel['path'].write_bytes(raw); got = act('sceneImport', id=sid)[0]['imported']
    assert got == dict(id=sid, name=name, type=kind, size=len(raw), sha256=hashlib.sha256(raw).hexdigest(), bytes=b64(raw)) and str(tmp) not in json.dumps(got)
whole = {**STATE, 'assets': {'p': {'type': 'image/png', 'sha256': hashlib.sha256(PNG).hexdigest(), 'bytes': b64(PNG)}}}; back = lambda s, name='Desk.denbox-scene.json': (panel.update(path=tmp / name), panel['path'].write_bytes(s if isinstance(s, bytes) else json.dumps(s).encode()), act('sceneImport', id=sid))[2]
got = back(whole)[0]['imported']; assert (got['type'], got['name'], json.loads(base64.b64decode(got['bytes']))) == ('json', 'Desk.denbox-scene.json', whole)
broken = json.loads(json.dumps(whole)); broken['assets']['p']['bytes'] = b64(PNG + b'x'); lost = json.loads(json.dumps(whole)); del lost['assets']['p']['bytes']
error(back(broken), 'did not arrive whole'); error(back(lost), 'is missing'); error(back(b'{"a":NaN}'), 'cannot be read'); error(back(b'[]'), 'cannot be read'); error(back({**whole, 'schema': 99}), 'newer version')
print('PASS a whole scene that was saved to a file comes back; one that is broken, incomplete or newer is refused')
for name, raw in (('f.glb', PNG), ('g.xyz', b'\xff\xfe\0\0'), ('h.ply', b''), ('i.png', b'glTF')): panel['path'] = tmp / name; panel['path'].write_bytes(raw); error(act('sceneImport', id=sid), 'is not a GLB')
panel['path'] = tmp / 'big.glb'
with panel['path'].open('wb') as f: f.write(b'glTF'); f.truncate(L['ASSET'] + 1)
error(act('sceneImport', id=sid), 'larger than 32 MB'); panel['path'] = tmp / 'gone.glb'; error(act('sceneImport', id=sid), 'could not be read')
panel['ok'] = 0; assert act('sceneImport', id=sid) == [dict(imported=dict(id=sid, cancelled=True))]; panel['ok'] = 1; error(act('sceneImport', id=99), 'no longer available')
print('PASS a chosen file comes as its last name, kind and bytes; too large, wrong and missing ones are refused, Cancel is answered')

whole = json.dumps({**STATE, 'assets': dict(a=dict(type='image/png', sha256=hashlib.sha256(PNG).hexdigest(), bytes=b64(PNG)))}).encode()
for format, raw, name in (('png', PNG, 'Desk lamp one.png'), ('glb', b'glTF123', 'Desk lamp one.glb'), ('frames', b'PK\x03\x04..', 'Desk lamp one frames.zip'), ('scene', whole, 'Desk lamp one.denbox-scene.json')):
    panel['path'] = tmp / 'out.bin'; got = act('sceneSave', id=sid, format=format, data=b64(raw)); assert got == [dict(saved=dict(id=sid, format=format, file='out.bin'))] and panel['name'] == name and panel['path'].read_bytes() == raw, (got, panel)
for format, data, words in (('png', b64(b'glTF'), 'arrive whole'), ('exe', b64(PNG), 'cannot be made'), (['png'], b64(PNG), 'cannot be made'), ('png', None, 'larger'), ('scene', b64(b'{"schema":1'), ''), ('scene', b64(whole.replace(b'"bytes"', b'"byte"')), 'is missing')): error(act('sceneSave', id=sid, format=format, data=data), words)
panel['path'] = tmp / 'none' / 'x.png'; error(act('sceneSave', id=sid, format='png', data=b64(PNG)), 'Could not save the file'); panel['ok'] = 0; assert act('sceneSave', id=sid, format='png', data=b64(PNG))[0]['saved']['cancelled']; panel['ok'] = 1
s.db.execute("update rooms set local='mended'"); s.db.commit(); error(act('sceneSave', id=sid, format='png', data=b64(PNG)), 'not allowed to leave'); s.db.execute("update rooms set local=''"); s.db.commit()
assert not [p for p in tmp.iterdir() if p.name.startswith('tmp')]
print('PASS a picture, model, frames and whole scene are saved where the person says, and only if they arrived whole')

ask = lambda text='Make the shade copper', **x: act('scene', op='ask', id=sid, data=json.dumps(dict(prompt=text)), **x)
error(ask(), 'controls'); route['model'] = dict(runtime='cloud', key='c'); error(ask(), 'controls'); route.update(model=dict(runtime='bundled', key='k'), why='too large'); error(ask(), 'controls'); assert not asked; route['why'] = ''
got = ask(); assert got == [dict(busy='Waiting for the model'), dict(busy='Working out the change'), dict(busy=None), dict(reply='{"edits":[]}', id=sid)], got
assert asked == [(['./q4run', 'linkedworker.py'], dict(prompts=[dict(name='scene', text='Make the shade copper', limit=1500)]))] and g['job'] is None and g['background'] is None and g['sceneasking'] == [None]
error(ask(' '), 'fewer words'); error(ask('x' * 40_001), 'fewer words'); error(act('scene', op='ask', id=99, data='{"prompt":"x"}'), 'no longer available')
g['job'] = object(); error(ask(), 'busy'); g['job'] = None; case['HARBOR_CASE'] = 'Alder'; error(ask(), 'legal case'); case.clear()
answer[:] = [json.dumps(dict(error='No room.'))]; error(ask(), 'No room.'); answer[:] = []; error(ask(), 'without an answer')
answer[:] = [json.dumps(dict(outputs=dict(scene='late')))]; sent.clear(); g['sceneact']('scene', dict(op='ask', id=sid, data='{"prompt":"x"}')); assert g['background'][0] == room; g['sceneact']('scene', dict(op='stop')); pump()
assert not any('reply' in m['scene'] or 'error' in m['scene'] for m in sent) and g['job'] is None and not g['stopped'] and g['sceneasking'] == [None]
sent.clear(); g['sceneact']('scene', dict(op='ask', id=sid, data='{"prompt":"x"}')); s.manage(dict(action='new')); pump(); assert not any('reply' in m['scene'] for m in sent)
print('PASS only a model of this computer is asked, one question at a time; stop, failure and a chat that was left give no change')
s.db.close(); os.chdir('/'); shutil.rmtree(tmp)

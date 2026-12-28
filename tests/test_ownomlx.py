"""The model in the owner's own oMLX: it may start tasks in apps and on the web untested, marked as such, and is tested only when somebody presses
the button. oMLX is made up here: a script in its place that notes each start. No real oMLX, no port and no model is touched."""
import ast, fcntl, json, os, pathlib, plistlib, runpy, shutil, signal, subprocess, sys, tempfile, threading, time, types
here = pathlib.Path.cwd(); P = pathlib.Path; KEY = 'local:own/Big-35B'
MODEL = '''import json, os, pathlib, re, sys, time
pathlib.Path("loads").open("a").write("%d %s\\n" % (os.getpid(), json.loads(os.environ["HARBOR_MODEL"])["runtime"]))
class Step:
    def __init__(self, text): self.text = text
class Model:
    sees = vision = True
    def ids(self, messages, think=False, tools=None): self.last = messages; return [1]
    def close(self): pass
    def run(self, ids, limit):
        how = pathlib.Path("how").read_text(); q, seen = self.last[1]["content"], self.last[-1]["content"]; at = lambda name: re.search(r'\\[(\\d+) [a-z ]+ "%s"\\]' % name, seen)[1]; names = re.findall("“(.+?)”", q)
        if how == "slow": time.sleep(60)
        if how == "missing": import a_part_this_omlx_does_not_have
        if how == "die": os._exit(9)
        if how == "talks": return [Step("I would press it.")]
        name, args = ("finish", dict(summary=re.search(r"costs (\\d+)", seen)[1])) if "cost" in q else ("type_text", dict(number=at(names[1]), text=names[0])) if "type “" in q else ("press", dict(number=at(names[0])))
        return [Step("<think>so</think>I do it.\\n<tool_call>\\n<function=%s>\\n" % name), Step("".join("<parameter=%s>\\n%s\\n</parameter>\\n" % p for p in args.items()) + "</function>\\n</tool_call><|im_end|>")]
def load4():
    if pathlib.Path("how").read_text() == "noload": raise ValueError("File changed")
    return Model(), None
'''
tree = ast.parse(P('studio.py').read_text()); code = compile(ast.Module([n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name in ('probe', 'controltest', 'giveway', 'endtest')], []), 'studio.py', 'exec')
calls = [n for n in ast.walk(tree) if isinstance(n, ast.Call) and getattr(n.func, 'id', '') == 'controltest']; assert len(calls) == 1, 'only the button may start this test'
def until(f, s=15):
    end = time.time() + s
    while time.time() < end:
        if f(): return True
        time.sleep(.02)
with tempfile.TemporaryDirectory(prefix='ownomlx-') as t:
    for f in [*here.glob('*.py'), here / 'q4run']: shutil.copy(f, t)
    os.chdir(t); P('tested.json').write_text('{"rows": []}'); P('qwen.py').write_text(MODEL); P('mlx').mkdir(); P('mlx/__init__.py').touch(); P('mlx/core.py').write_text('def get_peak_memory(): return 21e9\n'); P('how').write_text('good')
    P('Big-35B').mkdir(); P('Big-35B/config.json').write_text('{"vision_config": {}}'); P('q4.json').write_text(json.dumps(dict(id='own/Big-35B', sha='c' * 40, siblings=[])))
    exe = P('oMLX.app/Contents/MacOS/omlx-cluster-python'); exe.parent.mkdir(parents=True); exe.write_text('#!/bin/sh\necho started >>engine\nexec "%s" "$@"\n' % sys.executable); exe.chmod(0o755)
    def release(v): P('oMLX.app/Contents/Info.plist').write_bytes(plistlib.dumps(dict(CFBundleShortVersionString=v, CFBundleVersion='7')))
    release('1.4'); hub = types.SimpleNamespace(**runpy.run_path('models.py')); quit_ = threading.Event(); sent = []; asked = []
    app = dict(admit=lambda *a: asked.append(a), checking={}, warm=None, job=None, talk=None, agent=types.SimpleNamespace(busy=lambda: False), Trouble=RuntimeError, quitting=quit_, hub=hub, RUNTIME='/nonexistent', json=json, os=os, subprocess=subprocess, threading=threading, fcntl=fcntl, send=sent.append,
               AppHelper=types.SimpleNamespace(callAfter=lambda f, *a: f(*a)), onmain=lambda f: f(), quell=lambda p, s=1: p and (p.kill(), p.wait())); exec(code, app); test = app['controltest']
    look = lambda: hub.TESTED['look'](KEY, hub.installed()[KEY]); A = runpy.run_path('agent.py'); own = lambda: hub.installed()[KEY]; starts = lambda: len(P('engine').read_text().splitlines()) if P('engine').exists() else 0
    may = lambda: A['fit'](own(), look()['can'], 'Browse'); note = lambda: A['unproven'](own(), look()['can'])
    # listed, looked at, chosen: nothing is started
    v = look(); assert v['can'] == dict(controls=None) and not v['again'] and 'Not tested by DENBOX AI for working with controls' in v['text'] and may() == '' and 'not tested by DENBOX AI' in note() and not starts() and not P('models/tested.json').exists(), v
    before = {p: p.read_bytes() for p in [*P('oMLX.app').rglob('*'), *P('Big-35B').rglob('*'), P('q4.json')] if p.is_file()}
    # nothing that says nothing about the model counts against it
    for how, says in (('missing', 'ModuleNotFoundError'), ('die', 'Not tested'), ('noload', 'File changed')): P('how').write_text(how); got = test(KEY); assert 'Not tested' in got and says in got and look()['can'] == dict(controls=None) and may() == '', (how, got)
    # pressed: once, in a process of its own with the engine every answer uses
    P('how').write_text('good'); P('loads').unlink(missing_ok=True); n = starts(); got = test(KEY); assert got.startswith('Passed') and starts() == n + 1 and P('loads').read_text().split()[1] == 'omlx' and look()['can'] == dict(controls=True) and not note() and may() == '' and asked[-1][1] == 25, (got, look())
    assert 'oMLX 1.4 (7)' in look()['text'] and KEY not in hub.registry(), 'the owner\'s model gets no record in the list of downloads'
    release('1.5'); assert look()['can'] == dict(controls=None) and note(), 'another version: not known again'
    P('how').write_text('talks'); got = test(KEY); assert got.startswith('Failed') and 'instead of doing it' in got and look()['can'] == dict(controls=False) and 'failed the test' in may() and not note() and A['fit'](own(), look()['can'], 'Agent') == '', got
    P('how').write_text('good'); assert test(KEY).startswith('Passed') and may() == ''
    release('1.4'); assert look()['can'] == dict(controls=True); release('1.6')
    # a question goes first: the test ends without a result and does not begin again by itself
    P('how').write_text('slow'); n = starts(); out = []; th = threading.Thread(target=lambda: out.append(test(KEY))); th.start(); assert until(lambda: app['checking'].get(KEY) and app['checking'][KEY][0] and starts() == n + 1); second = test(KEY); assert 'already running' in second
    pid = app['checking'][KEY][0].pid; app['giveway'](); th.join(10); assert out and 'ended without a result, because you asked' in out[0], out; time.sleep(.5); assert starts() == n + 1 and look()['can'] == dict(controls=None) and not app['checking'] and subprocess.run(['/bin/ps', '-p', str(pid)], capture_output=True).returncode
    # refused while something else runs, without a version, too little memory, and for any other model
    n = starts(); app['job'] = 1; assert 'Wait until' in test(KEY); app['job'] = None; app['agent'].busy = lambda: True; assert 'Wait until' in test(KEY); app['agent'].busy = lambda: False
    P('oMLX.app/Contents/Info.plist').write_text('junk'); assert 'version' in test(KEY); release('1.4'); assert 'Preferences' in test('other')
    def short(*a): raise RuntimeError('It needs more memory.')
    app['admit'] = short; release('1.7'); assert 'needs more memory' in test(KEY) and look()['can'] == dict(controls=None) and starts() == n; release('1.4')
    # its config.json is damaged: this model says so, and every other one works as before
    sound = P('Big-35B/config.json').read_bytes(); P('models/other').mkdir(parents=True, exist_ok=True); hub.update('other@1', path='models/other', runtime='bundled', state='READY', kind='text', repo='a/other', commit='1')
    for broken in (b'{"vision_config":', b'[]', b'\xff\xfe', b'[' * 100000):
        hub.ACTIVE.unlink(missing_ok=True); P('Big-35B/config.json').write_bytes(broken); assert own()['state'] == 'FAILED' and 'config.json' in own()['error'] and hub.active() is None and not hub.ACTIVE.exists(), own()   # not chosen by itself while it cannot answer
        hub.set_active('other@1'); assert hub.active()['key'] == 'other@1' and hub.trouble() == '' and hub.installed()['other@1']['state'] == 'READY'
        try: hub.set_active(KEY); raise AssertionError('chosen')
        except hub.HubError: pass
        hub._write_active(hub._record(KEY, own())); assert hub.active() is None and 'config.json' in hub.trouble(), hub.trouble()
        P('Big-35B/config.json').write_bytes(sound); assert own()['state'] == 'READY' and hub.active()['key'] == KEY
    q4 = P('q4.json').read_bytes(); P('q4.json').write_text('[]'); assert KEY not in hub.installed(); P('q4.json').write_bytes(q4)
    # oMLX is not there now, and the files of the model are: said as it is, the same everywhere, and Help leads to the article about it
    N = types.SimpleNamespace; G = runpy.run_path('guide.py')
    def helps():
        f = G['facts']('1', N(check=lambda *a: []), hub, N(pending=lambda: None, REMOVE=P('no')), N(refresh=lambda s: None, mb=lambda: None, view=lambda: dict(on=False, state='off')), 'HEALTHY', False, 'granted', lambda k: '', N(measure=dict, speeds=list)); return {r['key']: (r['state'], r['article']) for r in G['look'](f)}
    assert hub.active() and helps()['model'][0] == 'ok'; exe.rename('put-aside'); why = 'This model runs with your own oMLX, which is not on this Mac now.'
    assert hub.active() is None and hub.trouble().startswith(why) and 'Preferences, Models' in hub.trouble() and hub.ACTIVE.exists(), hub.trouble()
    try: hub.ENGINE['chosen'](); raise AssertionError('chosen')
    except hub.ENGINE['EngineError'] as e: assert str(e) == hub.trouble()
    assert why in runpy.run_path('health.py')['model_quick']()['detail']; v = helps(); assert v['engine'] == ('problem', 'engine-missing') and v['model'] == ('unknown', 'engine-missing'), v
    P('put-aside').rename(exe); P('Big-35B').rename('put-aside'); assert 'no longer on this Mac' in hub.trouble() and helps()['model'] == ('problem', 'model-record'); P('put-aside').rename('Big-35B'); assert hub.active()['key'] == KEY and not hub.trouble()
    assert all(p.read_bytes() == b for p, b in before.items()), 'something of the owner was changed'; os.chdir(here)
print('PASS the model in the owner\'s oMLX: starts as before with a mark, tested only by a press, nothing of theirs changed')

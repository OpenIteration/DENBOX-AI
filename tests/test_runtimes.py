"""Which engine runs a model (docs/RUNTIMES.md): q4run and qwen.py on made-up records, with a stand-in for the owner's private
oMLX that leaves a mark when it is started or its loader is called. Made-up data; no model is loaded."""
import json, os, pathlib, runpy, shutil, subprocess, sys, tempfile

here = pathlib.Path.cwd()
P = pathlib.Path
OMLX = 'oMLX.app/Contents/MacOS/omlx-cluster-python'
OWN = dict(runtime='omlx', key='local:own/model', path='model', kind='vision', repo='own/model')
MLX = dict(runtime='bundled', key='a__b@0', path='nowhere', kind='text')


def script(path, text):
    path.parent.mkdir(parents=True, exist_ok=True); path.write_text(text); path.chmod(0o755)


def setup(d):
    """A data folder with an owner's checkpoint and oMLX, as on the build Mac: the setting in which a fallback would start it."""
    for f in [*here.glob('*.py'), here / 'q4run']: shutil.copy(f, d)
    script(d / 'denbox-runtime/bin/python3', '#!/bin/sh\necho bundled >>engine\nexec "%s" "$@"\n' % sys.executable)
    script(d / OMLX, '#!/bin/sh\necho omlx >>engine\nexec "%s" "$@"\n' % sys.executable)
    (d / 'model').mkdir(); (d / 'model/config.json').write_text('{"vision_config": {}}')
    (d / 'q4.json').write_text(json.dumps(dict(id='own/model', sha='b' * 40, siblings=[])))
    script(d / 'omlx/utils/model_loading.py', 'open("loader-called", "w").close()\ndef maybe_apply_pre_load_patches(*a, **k): raise SystemExit("private loader")\n')
    (d / 'omlx/model_settings.py').write_text('class ModelSettings:\n def __init__(self, **k): pass\n')
    (d / 'load.py').write_text('from qwen import load4\ntry: load4()\nexcept Exception as e: print(type(e).__name__, e)\n')


def run(d, active=None, one=None):
    """(the interpreter q4run started, whether the private loader was reached, what the worker said)."""
    for f in ('engine', 'loader-called', 'active-model.json'): (d / f).unlink(missing_ok=True)
    if active is not None: (d / 'active-model.json').write_text(active if isinstance(active, str) else json.dumps(active))
    env = {k: v for k, v in os.environ.items() if k != 'HARBOR_MODEL'}
    if one is not None: env['HARBOR_MODEL'] = one if isinstance(one, str) else json.dumps(one)
    r = subprocess.run(['./q4run', 'load.py'], cwd=d, env=env, capture_output=True, text=True, timeout=120)
    return (d / 'engine').read_text().strip(), (d / 'loader-called').exists(), r.stdout + r.stderr


with tempfile.TemporaryDirectory() as t:
    d = P(t).resolve(); setup(d)
    # Named and present: the owner's installation keeps working, for the app-wide choice and for one answer.
    for a, one in ((OWN, None), (MLX, OWN)):
        assert run(d, a, one)[:2] == ('omlx', True), (a, one)
    # Nothing else ever starts it. Each of these did until this test was written (docs/RUNTIMES.md).
    bad = {'no record': None, 'empty file': '', 'not JSON': '{"runtime": "om', 'a list': '[]', 'null': 'null', 'no ID': dict(key='import:1', path='x'), 'null ID': dict(runtime=None),
           'number': dict(runtime=7), 'table': dict(runtime=dict(omlx=1)), 'list ID': dict(runtime=['omlx']), 'unknown': dict(runtime='mystery'), 'other case': dict(runtime='OMLX'),
           'spaces': dict(runtime=' omlx '), 'two lines': dict(runtime='omlx\nx'), 'path': dict(runtime='../oMLX.app')}
    for name, record in bad.items():
        for a, one in ((record, None), *([(OWN, record)] if record else [])):   # the app-wide record; the record of one answer
            engine, private, said = run(d, a, one)
            assert engine == 'bundled' and not private, (name, engine, private)
            assert 'Preferences, Models' in said and 'Traceback' not in said, (name, said)
    print('ok   a missing, damaged or unknown engine never starts oMLX, and the worker says where to repair it')
    # Named but not there: nothing falls over, nothing else is loaded instead.
    (d / OMLX).unlink(); engine, private, said = run(d, OWN)
    assert engine == 'bundled' and not private, (engine, private, said)
    print('ok   the owner\'s oMLX runs only when named and present')

# The hub's side: upgrading an owner's installation, a damaged record, a damaged list entry.
E = runpy.run_path('backends.py')
with tempfile.TemporaryDirectory() as t:
    d = P(t).resolve(); setup(d); os.chdir(d)
    M = runpy.run_path('models.py'); A = P('active-model.json')
    # An installation from before the hub: checkpoint and oMLX, no record. The choice is written down by name and keeps working.
    M['recover'](); own = json.loads(A.read_text())
    assert own['runtime'] == 'omlx' and own['key'] == 'local:own/model' and M['active']()['runtime'] == 'omlx' and not M['trouble']()
    assert run(d, own)[:2] == ('omlx', True)
    # A record written by 0.16 stays byte for byte, and an owner who chose another model keeps that one.
    old = '{"key": "local:own/model", "runtime": "omlx", "path": "model", "kind": "vision", "repo": "own/model", "commit": "%s"}' % ('b' * 40)
    A.write_text(old); M['recover'](); assert M['active']()['key'] == 'local:own/model' and A.read_text() == old
    f = P('mine'); f.mkdir(); (f / 'model.safetensors').write_bytes(b'x')
    M['update']('import:1', repo='local/mine', path=str(f), runtime='bundled', kind='text', state='READY', imported=True, size=1)
    M['set_active']('import:1'); M['recover'](); assert M['active']()['runtime'] == 'bundled'
    print('ok   owner installations keep working: with no record yet, with a 0.16 record, and with another model chosen')
    # A damaged record is not replaced by the owner's checkpoint; the reason is given; choosing again repairs it.
    for bad in ('', '{"key": "import:1"}', '{"key": "import:1", "runtime": "llama9"}', '[1]', '{"key": "import:1", "runtime": "omlx"}', '{"key": "gone", "runtime": "bundled"}', '{"key": ["x"], "runtime": "bundled"}'):
        A.write_text(bad); M['recover']()
        assert M['active']() is None and 'Preferences, Models' in M['trouble']() and A.read_text() == bad, bad
        M['set_active']('import:1'); assert M['active']()['key'] == 'import:1' and not M['trouble']()
    # A list entry with no usable engine: shown as failed, not selectable, repaired from its own files and never to oMLX.
    for runtime in (None, 'mystery', 7):
        M['update']('import:1', runtime=runtime)
        assert M['installed']()['import:1']['state'] == 'FAILED' and M['active']() is None
        try: M['set_active']('import:1'); raise SystemExit('chose a model without an engine')
        except M['HubError']: pass
        M['repair']('import:1'); assert M['registry']()['import:1']['runtime'] == 'bundled' and M['active']()
    # No model chosen (the one in use was removed) is not a fault.
    M['remove']('import:1'); assert M['active']() is None and M['trouble']() == ''
    print('ok   a damaged record or list entry opens a repair path and never selects the owner\'s oMLX')
    os.chdir(here)
# One list: the launcher names no engine but the one it treats apart, and the page offers no other.
assert set(E['ENGINES']) >= {'bundled', 'omlx', 'cloud'} and (here / 'q4run').read_text().count('==') == 1 and E['OMLX'] == OMLX
print('PASS runtimes')

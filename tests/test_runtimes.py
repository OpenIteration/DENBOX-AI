"""Which engine runs a model (docs/RUNTIMES.md): q4run and qwen.py on made-up records, with a stand-in for the owner's private
oMLX that leaves a mark when it is started or its loader is called. Made-up data; no model is loaded."""
import json, os, pathlib, shutil, subprocess, sys, tempfile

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
print('PASS runtimes')

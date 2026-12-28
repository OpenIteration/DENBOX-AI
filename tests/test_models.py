"""Model hub rules on made-up files, offline: integrity checks, compatibility, safe deletion, the active model."""
import hashlib, json, os, pathlib, re, runpy, struct, tempfile

here = pathlib.Path.cwd()
M = runpy.run_path(str(here / 'models.py'))
P = pathlib.Path
SUP = dict(lm={'qwen3', 'llama'}, vlm={'qwen3_vl'})


def tensors(path, n=64, pad=b''):
    header = json.dumps({'w': dict(dtype='F32', shape=[n], data_offsets=[0, 4 * n])}).encode()
    path.write_bytes(struct.pack('<Q', len(header)) + header + b'\0' * (4 * n) + pad)


with tempfile.TemporaryDirectory() as d:
    os.chdir(d)
    # Safetensors headers: good, truncated, padded, garbage
    tensors(P('ok.safetensors')); M['_check_safetensors'](P('ok.safetensors'))
    for name, make in (('short', lambda p: p.write_bytes(P('ok.safetensors').read_bytes()[:-10])),
                       ('padded', lambda p: tensors(p, pad=b'x')), ('junk', lambda p: p.write_bytes(os.urandom(64)))):
        make(P(name + '.safetensors'))
        try: M['_check_safetensors'](P(name + '.safetensors')); raise SystemExit('accepted ' + name)
        except M['HubError']: pass

    # A download stage whose shard does not match the published SHA-256 is rejected and the bad file removed
    info = dict(repo='x/y', commit='a' * 40, size=0, files=[], download=[])
    dl = M['Download'](info, lambda v: None)
    dl.stage.mkdir(parents=True); tensors(dl.stage / 'model.safetensors')
    good = hashlib.sha256((dl.stage / 'model.safetensors').read_bytes()).hexdigest()
    f = dict(name='model.safetensors', size=(dl.stage / 'model.safetensors').stat().st_size, sha256=good, blob=None)
    dl._verify(f)
    with open(dl.stage / 'model.safetensors', 'r+b') as h: h.seek(40); h.write(b'\x01')
    try: dl._verify(f); raise SystemExit('corrupt shard accepted')
    except M['HubError'] as e: assert 'checksum' in str(e) and not (dl.stage / 'model.safetensors').exists()
    # Small files are checked against their git blob id
    (dl.stage / 'config.json').write_text('{"model_type": "qwen3"}')
    raw = (dl.stage / 'config.json').read_bytes(); blob = hashlib.sha1(b'blob %d\0' % len(raw) + raw).hexdigest()
    dl._verify(dict(name='config.json', size=len(raw), sha256=None, blob=blob))
    try: dl._verify(dict(name='config.json', size=len(raw), sha256=None, blob='0' * 40)); raise SystemExit('changed config accepted')
    except M['HubError']: pass

    # Compatibility decisions, with reasons
    M['estimate'].__globals__['memory_gb'] = lambda: 48   # the same Mac everywhere: the result must not depend on the one that runs this test
    base = dict(files=[dict(name='model.safetensors', size=2 * 2**30)], size=2 * 2**30, gated=False, custom_code=False, model_type='qwen3')
    assert M['compatibility'](base, SUP, {'model_type': 'qwen3'})[0] == 'supported'
    assert M['compatibility'](base, SUP, {'model_type': 'qwen3_vl', 'vision_config': {}})[2] == 'vision'
    M['estimate'].__globals__['memory_gb'] = lambda: 8; layers = dict(model_type='qwen3', num_hidden_layers=28, num_key_value_heads=8, head_dim=128, torch_dtype='bfloat16')   # a small Mac
    assert M['compatibility'](base, SUP, layers)[0] == 'supported' and 'not known' in M['compatibility'](base, SUP, {'model_type': 'qwen3'})[1][0] and M['compatibility'](dict(base, size=8 * 2**30), SUP, layers)[1][0].startswith('Needs about')
    why = M['compatibility'](dict(base, size=8 * 2**30), SUP, layers)[1][0]; assert 'DENBOX AI plans with 6.4 GB for a model on this Mac' in why, why   # the figure that was compared
    M['estimate'].__globals__['memory_gb'] = lambda: 48
    s, why, _ = M['compatibility'](dict(base, custom_code=True), SUP, {'model_type': 'qwen3'}); assert s == 'incompatible' and 'program code' in why[0]
    s, why, _ = M['compatibility'](dict(base, gated=True), SUP, {'model_type': 'qwen3'}); assert 'approval' in why[0]
    s, why, _ = M['compatibility'](dict(base, files=[dict(name='pytorch_model.bin', size=1)]), SUP, {'model_type': 'qwen3'}); assert s == 'incompatible' and any('pickle' in w for w in why)
    s, why, _ = M['compatibility'](base, SUP, {'model_type': 'mamba9'}); assert s == 'incompatible' and 'not supported' in why[0]
    s, why, _ = M['compatibility'](dict(base, size=900 * 2**30), SUP, {'model_type': 'qwen3'}); assert s == 'incompatible' and 'GB' in why[-1]
    assert M['compatibility'](dict(base, model_type=None), SUP, None)[0] == 'unknown'
    # Memory estimate counts every weight (also for mixture-of-experts) plus the attention cache
    cfg = dict(num_hidden_layers=36, num_key_value_heads=8, head_dim=128)
    assert M['estimate'](dict(size=10 * 2**30), cfg, 8192) > 10 and M['estimate'](dict(size=10 * 2**30), None) == 25 and M['estimate'](dict(size=40 * 2**30), None) > 40   # a config that says nothing counts as a large model

    # Only huggingface.co over HTTPS; names are validated
    for bad in ('http://huggingface.co/api/models', 'https://evil.example/x', 'https://huggingface.co.evil.example/x'):
        try: M['_get'](bad); raise SystemExit('fetched ' + bad)
        except M['HubError']: pass
    for name in ('../etc', 'a/b/c', 'a', 'a/..', ''):
        try: M['details'](name); raise SystemExit('accepted ' + name)
        except M['HubError']: pass

    # Registry, active model, deletion only inside the models folder
    assert M['active']() is None
    try: M['set_active']('nope'); raise SystemExit('activated unknown model')
    except M['HubError']: pass
    folder = M['ROOT'] / 'x__y@aaaaaaaaaaaa'; folder.mkdir(parents=True); tensors(folder / 'model.safetensors')
    M['update']('x__y@aaaaaaaaaaaa', repo='x/y', commit='a' * 40, path=str(folder), runtime='bundled', kind='text', state='INSTALLED', size=1)
    try: M['set_active']('x__y@aaaaaaaaaaaa'); raise SystemExit('activated a model that did not pass its test answer')
    except M['HubError']: pass
    M['update']('x__y@aaaaaaaaaaaa', state='READY'); M['set_active']('x__y@aaaaaaaaaaaa')
    assert M['active']()['key'] == 'x__y@aaaaaaaaaaaa' and json.loads(P('active-model.json').read_text())['runtime'] == 'bundled'
    outside = P('precious'); outside.mkdir(); (outside / 'keep.txt').write_text('mine')
    M['update']('evil', repo='e/v', path=str(outside), state='READY')
    try: M['remove']('evil'); raise SystemExit('deleted outside the models folder')
    except M['HubError']: assert (outside / 'keep.txt').exists()
    try: M['remove']('local:j4n4/x'); raise SystemExit('deleted the owner checkpoint')
    except M['HubError']: pass
    assert M['remove']('x__y@aaaaaaaaaaaa') is True and not folder.exists() and M['active']() is None   # no silent switch afterwards
    # Paths: no '..' or hidden parts, even in the middle
    for bad in ('a/../../x.json', '../x.json', '.git/config', 'a/.hidden.json', '/abs.json'):
        assert not M['SAFE_FILE'].match(bad), bad
    assert M['SAFE_FILE'].match('sub/model-00001-of-00002.safetensors')
    # A file without a published checksum or size is refused, not trusted
    for f in (dict(name='config.json', size=len(raw), sha256=None, blob=None), dict(name='config.json', size=None, sha256=None, blob=blob)):
        try: dl._verify(f); raise SystemExit('accepted a file that cannot be checked')
        except M['HubError']: pass
    # Quitting mid-download: the entry comes back as paused and can be discarded with its partial files
    M['update']('q__r@bbbbbbbbbbbb', repo='q/r', commit='b' * 40, state='DOWNLOADING', path=str(M['ROOT'] / 'q__r@bbbbbbbbbbbb'))
    (M['STAGING'] / 'q__r@bbbbbbbbbbbb').mkdir(parents=True); (M['STAGING'] / 'q__r@bbbbbbbbbbbb' / 'part').write_bytes(b'x')
    M['recover'](); assert M['registry']()['q__r@bbbbbbbbbbbb']['state'] == 'PAUSED'
    G = M['update'].__globals__; save = G['_save']
    def full(reg):   # a full disk: the list can be saved only once the partial files are gone
        if (M['STAGING'] / 'q__r@bbbbbbbbbbbb').exists(): raise OSError(28, 'No space left on device')
        save(reg)
    G['_save'] = full; M['discard']('q__r@bbbbbbbbbbbb'); G['_save'] = save; assert 'q__r@bbbbbbbbbbbb' not in M['registry']() and not (M['STAGING'] / 'q__r@bbbbbbbbbbbb').exists()
    for state in ('CANCELED', 'PAUSED', 'DOWNLOADING'):   # a second download of a model that is here was ended, by a person or with the app: the model is still here
        (M['ROOT'] / 'q__r@cccccccccccc').mkdir(exist_ok=True); M['update']('q__r@cccccccccccc', state=state, installed=1.0, path=str(M['ROOT'] / 'q__r@cccccccccccc')); M['recover'](); e = M['installed']()['q__r@cccccccccccc']; assert e['state'] == 'FAILED' and 'Check again' in e['error'], (state, e)
    M['remove']('q__r@cccccccccccc')
    os.remove('active-model.json')

    # Cloud choice is recorded as cloud, never as local
    M['set_active'](cloud=dict(model='org/model', provider='HF')); assert M['active']()['runtime'] == 'cloud'
    os.remove('active-model.json')

    # Leftover partial downloads are cleaned, paused ones are kept
    (M['STAGING'] / 'old@1').mkdir(parents=True); (M['STAGING'] / 'old@1' / 'f').write_bytes(b'x' * 100)
    (M['STAGING'] / 'keep@2').mkdir(); M['update']('keep@2', state='PAUSED')
    assert M['cleanup_partials']() == 100 and (M['STAGING'] / 'keep@2').exists()

    # Importing a folder: refused when it needs repository code, accepted otherwise, never copied
    imp = P('mine'); imp.mkdir(); tensors(imp / 'model.safetensors'); (imp / 'config.json').write_text('{"model_type": "qwen3"}'); (imp / 'tokenizer.json').write_text('{}')
    key = M['import_folder'](imp, SUP); assert M['registry']()[key]['path'] == str(imp.resolve())
    M['remove'](key); assert (imp / 'model.safetensors').exists() and key not in M['registry']()   # forgotten, never deleted
    (imp / '._model.safetensors').write_bytes(b'\0\5\26\7 Mac OS X'); (imp / '._config.json').write_bytes(b'\0\5\26\7')   # what macOS leaves beside each file on an exFAT disk
    key = M['import_folder'](imp, SUP); assert M['registry']()[key]['state'] == 'INSTALLED'; M['remove'](key); [(imp / n).unlink() for n in ('._model.safetensors', '._config.json')]
    (imp / 'modeling_x.py').write_text('print(1)')     # a stray file nothing asks for: still never run, no longer a reason to refuse
    key = M['import_folder'](imp, SUP); M['remove'](key)
    (imp / 'config.json').write_text('{"model_type": "qwen3", "auto_map": {"AutoModel": "modeling_x.X"}}')
    try: M['import_folder'](imp, SUP); raise SystemExit('imported a model needing custom code')
    except M['HubError'] as e: assert 'Python code' in str(e)

    # The owner's existing oMLX checkpoint stays the default until another is chosen
    q = P('Qwen4-test'); q.mkdir(); (q / 'config.json').write_text('{"vision_config": {}}')
    P('q4.json').write_text(json.dumps(dict(id='j4n4/Qwen4-test', sha='b' * 40, siblings=[dict(rfilename='config.json', size=21)])))
    P('oMLX.app/Contents/MacOS').mkdir(parents=True); P('oMLX.app/Contents/MacOS/omlx-cluster-python').write_text('')
    a = M['active'](); assert a['runtime'] == 'omlx' and a['kind'] == 'vision'
    os.chdir(here)
print('PASS models: file checks, corrupt and truncated weights, compatibility reasons, HTTPS-only, safe deletion, imports, active model')

gib = 2**30
space = M['download_space']
import io, ssl, types, urllib.error
G = M['_get'].__globals__; opener = G['_opener']; waits = []; G['time'] = types.SimpleNamespace(sleep=waits.append, time=__import__('time').time)
def refused(error, token=None):
    def no(req, timeout=None): raise error
    G['_opener'] = types.SimpleNamespace(open=no)
    try: M['_json']('https://huggingface.co/api/models/a/b', token)
    except M['HubError'] as e: return e
    finally: G['_opener'] = opener
http = lambda code: urllib.error.HTTPError('https://huggingface.co', code, 'no', {}, io.BytesIO())
strange = ssl.SSLCertVerificationError(1, '[SSL: CERTIFICATE_VERIFY_FAILED] certificate verify failed: self-signed certificate')
for error in (urllib.error.URLError(strange), strange): e = refused(error); assert 'really huggingface.co' in str(e) and 'another network' in str(e) and 'internet connection' not in str(e) and e.retry, str(e)   # another certificate: a company network, a sign-in page, a wrong date
for number in (50, 65):   # the network is down, no route to the host: urllib does not wrap them when they come with the answer
    def no(req, timeout=None, number=number): raise OSError(number, 'made up')
    G['_opener'] = types.SimpleNamespace(open=no)
    try: M['_get']('https://huggingface.co/a/b'); raise SystemExit('fetched')
    except M['HubError'] as e: assert 'internet connection' in str(e) and e.retry, str(e)
    finally: G['_opener'] = opener
assert 'internet connection' in str(refused(urllib.error.URLError(OSError(51, 'Network is unreachable')))) and 'internet connection' in str(refused(ssl.SSLError(1, 'UNEXPECTED_EOF')))
assert 'no longer on Hugging Face, or it is not public' in str(refused(http(401))) and 'access token' in str(refused(http(401), 'hf_made_up')) and refused(http(401)).status == 401
# A file that anybody may have written, with lists inside each other a hundred thousand times: refused like any other that cannot be read
DEEP = b'[' * 99000 + b']' * 99000
class Answer(io.BytesIO): status = 200; headers = {}; length = 0
G['_opener'] = types.SimpleNamespace(open=lambda req, timeout=None: Answer(DEEP))
try:
    try: M['_json']('https://huggingface.co/a/b/resolve/%s/config.json' % ('c' * 40), most=200000); raise SystemExit('taken')
    except M['HubError'] as e: assert 'could not be read' in str(e), e
    assert M['config'](dict(repo='a/b', commit='c' * 40)) is None   # as for a model without one
finally: G['_opener'] = opener
G['time'] = __import__('time'); print('PASS why Hugging Face could not be used is said as it is')
with tempfile.TemporaryDirectory() as t:
    w = pathlib.Path(t, 'model.safetensors'); w.write_bytes(len(DEEP).to_bytes(8, 'little') + DEEP + b'1234')
    try: M['_check_safetensors'](w); raise SystemExit('taken')
    except M['HubError'] as e: assert 'damaged header' in str(e), e
    dl = object.__new__(M['Download']); dl.stop = __import__('threading').Event(); dl.stage = pathlib.Path(t); (dl.stage / 'config.json').write_bytes(DEEP); dl._progress = lambda *a, **k: None
    try: dl._verify(dict(name='config.json', size=len(DEEP), sha256=hashlib.sha256(DEEP).hexdigest(), blob=None)); raise SystemExit('taken')
    except M['HubError'] as e: assert 'not valid JSON' in str(e), e
print('PASS files of a model that are nested too deep are refused with a sentence')

keep = M['KEEP']; assert keep > int(re.search(r"\['available_disk'\]<(\d+)\*G", (here / 'resources.py').read_text())[1]) * gib   # what a download leaves free is enough to start the model afterwards
assert space(3*gib, 3*gib+keep) == dict(required=3*gib+keep, shortfall=0)
assert space(3*gib, 3*gib+keep-1)['shortfall'] == 1
assert space(3*gib, 2*gib+keep, gib)['shortfall'] == 0
assert space(3*gib, 0, 4*gib)['required'] == keep
print('PASS storage reserve, fresh and resumed downloads')

choices = [
    dict(tier='compact',repo='a/vision',min_gb=16,status='supported',storage={'shortfall':0}),
    dict(tier='balanced',repo='a/text',min_gb=24,status='supported',storage={'shortfall':0}),
    dict(tier='small',repo='a/light',min_gb=8,status='supported',storage={'shortfall':0}),
]
choose=M['recommended_repo']
assert choose(choices,8)=='a/light'
assert choose(choices,48)=='a/vision'
choices[0]['storage']['shortfall']=1
assert choose(choices,48)=='a/text'
choices[1]['status']='unknown'
assert choose(choices,48)=='a/light'
choices[2]['status']='incompatible'
assert choose(choices,48) is None
choices[2]['min_gb'],choices[1]['status']=16,'supported'
assert choose([dict(c,status='supported',storage={'shortfall':0}) for c in choices[:2]],8) is None   # none is meant for so little memory
print('PASS model defaults respect memory guidance, runtime support and free storage')

# Which kinds of models the built-in runtime can load: those with code of their own, and those that its libraries load with the code of another one
with tempfile.TemporaryDirectory() as t:
    for lib, kinds, other in (('mlx_lm', ('llama.py', 'qwen3.py', '_part.py'), dict(mistral='llama', gone='removed')), ('mlx_vlm', ('qwen3_vl', '_parts'), {'qwen-old-vl': 'qwen3_vl', 'lost': 'removed_vl'})):
        at = pathlib.Path(t, lib, 'models'); at.mkdir(parents=True); (at.parent / '__init__.py').write_text(''); (at.parent / 'utils.py').write_text('MODEL_REMAPPING = %r\n' % other)
        for k in kinds: (at / k).write_text('') if k.endswith('.py') else (at / k).mkdir()
    import subprocess, sys; r = subprocess.run([sys.executable, str(here / 'modelcheck.py'), 'supported'], capture_output=True, text=True, env=dict(os.environ, PYTHONPATH=t), timeout=60)
    assert json.loads(r.stdout) == dict(lm=['llama', 'mistral', 'qwen3'], vlm=['qwen-old-vl', 'qwen3_vl']), (r.stdout, r.stderr[-300:])
print('PASS kinds of models that a library loads with the code of another kind are known, and none whose code is missing')

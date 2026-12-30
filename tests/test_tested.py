"""The record of tested models (tested.py): a result counts for one exact combination only. Made-up models and engines; nothing is run."""
import json, os, pathlib, runpy, tempfile
here = pathlib.Path.cwd(); P = pathlib.Path; T = runpy.run_path('tested.py')
look, identity, record = T['look'], T['identity'], T['record']; GOOD = dict(ok=True, answer='ready', load_s=.4, tokens_per_s=300.0, peak_gb=1.2)


def test(key, e, result=GOOD, what='text'): return record(key, e, identity(key, e, True, what), result)


def engine(name, version, site=P(T['SITE'])):
    for old in site.glob(name.replace('-', '_') + '-*.dist-info'): (old / 'METADATA').unlink(); old.rmdir()
    d = site / ('%s-%s.dist-info' % (name.replace('-', '_'), version)); d.mkdir(parents=True); (d / 'METADATA').write_text('Metadata-Version: 2.1\nName: %s\nVersion: %s\n' % (name, version))


with tempfile.TemporaryDirectory() as t:
    os.chdir(t)
    for n, v in (('mlx', '1.0'), ('mlx-lm', '2.0'), ('mlx-vlm', '3.0'), ('transformers', '4.0')): engine(n, v)
    P('denbox-runtime/llama').mkdir(); V = P('denbox-runtime/llama/VERSION'); V.write_text('llama.cpp 1 (b1), llama-b1.tar.gz, SHA-256 aa')
    os.environ.pop('HARBOR_CONTEXT', None); os.environ.pop('HARBOR_BENCH_LIMIT', None)

    # A download: commit, engine, engine version, settings, kind of test. Each one alone makes the old result count no more
    down = dict(runtime='bundled', repo='a/Down', commit='a' * 40, path='models/x', kind='text', state='READY'); K = 'a__Down@' + 'a' * 12
    assert look(K, down)['state'] == 'untested' and look(K, down)['again'] and 'did not record' in look(K, dict(down, check=GOOD))['text']   # a listing or an old check is no result
    row = test(K, down); v = look(K, down); assert (v['state'], v['again']) == ('passed', True) and 'mlx 1.0, mlx-lm 2.0, transformers 4.0' in v['text'] and 'Passed: text. Not tested: answers as data (JSON), tools, controls by number in apps and web pages.' in v['text'] and v['can'] == dict(text=True, structured=None, tools=None, controls=None) and row['revision'] == 'commit ' + 'a' * 40, v
    def lost(why, key=K, e=down): v = look(key, e); assert v['state'] == 'untested' and v['again'] and why in v['text'] and 'Not tested' in v['text'], (why, v)
    lost('files are different', e=dict(down, commit='b' * 40)); lost('other settings', e=dict(down, kind='text2')); assert look(K, dict(down, kind='vision'))['state'] == 'untested'
    for n, a, b in (('mlx', '1.0', '1.1'), ('mlx-lm', '2.0', '2.1'), ('transformers', '4.0', '4.1')):
        engine(n, b); lost('another version'); engine(n, a); assert look(K, down)['state'] == 'passed'   # the same combination again: the result is true again
    ids = T['PROBE']; ids['text'] = 'text-9'; lost('test has changed'); ids['text'] = 'text-2'
    # Each ability has a result of its own: one does not stand for another, and a failed or outdated one takes nothing else away
    test(K, down, what='structured'); test(K, down, what='controls'); test(K, down, dict(ok=False, why='It only talked.'), 'tools'); v = look(K, down); assert v['state'] == 'passed' and v['can'] == dict(text=True, structured=True, tools=False, controls=True) and v['text'].endswith('Passed: text, answers as data (JSON), controls by number in apps and web pages. Failed: tools (It only talked). Number of questions: text 1, answers as data (JSON) 1, tools 1, controls by number in apps and web pages 4. With so few, a model, above all a small one, can pass or fail by chance.') and v['again']
    ids['tools'] = 'tools-9'; assert look(K, down)['can'] == dict(text=True, structured=True, tools=None, controls=True); ids['tools'] = 'tools-1'; test(K, down, what='tools'); v = look(K, down); assert all(v['can'].values()) and not v['again'] and 'ailed' not in v['text']
    see = dict(down, kind='vision', commit='c' * 40); test('v', see); v = look('v', see); assert 'Not tested: pictures,' in v['text'] and 'questions: text 1. With' in v['text'] and v['can']['picture'] is None and 'mlx-vlm 3.0' in v['text']; test('v', see, dict(ok=False), 'picture'); v = look('v', dict(see, kind='text', blind=True)); assert v['state'] == 'passed' and v['can']['picture'] is False and 'text 1, pictures 3. With' in v['text']   # the same model with pictures switched off
    bad = dict(down, commit='d' * 40); test('d', bad, dict(ok=False)); assert look('d', bad)['state'] == 'failed'; test('d', bad); assert look('d', bad)['state'] == 'passed' and sum(r['key'] == 'd' for r in json.loads(P('models/tested.json').read_text())['rows']) == 1
    print('ok   another commit, engine, engine version, setting or kind of test: the old result does not count and the page says why')

    # The owner's own files: the content counts, not the name
    P('own').mkdir(); f = P('own/m.gguf'); f.write_bytes(b'weights-1'); own = dict(runtime='llama', repo='local/m', commit=None, path=str(P('own').resolve()), file='m.gguf', size=9, context=8192, kv=100, kind='text', imported=True)
    assert identity('i', own)['revision'] is None and look('i', own)['state'] == 'untested'; r = test('i', own); import hashlib
    assert r['revision'] == 'sha256 ' + hashlib.sha256(b'weights-1').hexdigest() and r['config']['context'] == 8192 and '--no-ui' in r['config']['options'] and look('i', own)['state'] == 'passed'
    s = f.stat(); f.write_bytes(b'weights-2'); lost('files are different', 'i', own); os.utime(f, ns=(s.st_atime_ns, s.st_mtime_ns + 1)); lost('files are different', 'i', own)
    f.write_bytes(b'weights-1'); lost('files are different', 'i', own); identity('i', own, True); assert look('i', own)['state'] == 'passed'   # read again: the tested content
    os.environ['HARBOR_CONTEXT'] = '4096'; lost('other settings', 'i', own); del os.environ['HARBOR_CONTEXT']
    was = V.read_text(); V.write_text(was.replace('aa', 'ab')); lost('another version', 'i', own); V.unlink(); assert 'unknown' in look('i', own)['text']; V.write_text(was); assert look('i', own)['state'] == 'passed'
    P('mlx').mkdir(); [P('mlx', n).write_text(n) for n in ('config.json', 'a.safetensors')]; many = dict(runtime='bundled', repo='local/mlx', commit=None, path=str(P('mlx').resolve()), kind='text', imported=True)
    test('m', many); assert look('m', many)['state'] == 'passed'; P('mlx/config.json').write_text('{"x": 1}'); lost('files are different', 'm', many)
    print('ok   the owner\'s own files count by content; a changed file, context or engine package ends the result')

    # What changes during the test is not known to be tested
    before = identity('i', own, True); V.write_text('llama.cpp 2 (b2)'); assert record('i', own, before, GOOD) is None; V.write_text(was)
    before = identity('i', own, True); f.write_bytes(b'weights-3'); assert record('i', own, before, GOOD) is None
    for r in ('omlx', 'cloud', 'ollama', 'lmstudio'):
        e = dict(runtime=r, repo='x/y', commit='e' * 40, path='own', kind='text'); assert test(r, e) is None and look(r, e)['state'] == 'untested' and not look(r, e)['again'], r
    for junk in ('{', '[]', '{"rows": [1, {"ok": 1}, {}], "prints": 5}', '[' * 100000): P('models/tested.json').write_text(junk); assert look(K, down)['state'] == 'untested', junk[:20]
    assert test(K, down) and look(K, down)['state'] == 'passed' and look('z', dict(own, context='x', size=[]))['state'] == 'untested'
    print('ok   changes during a test, engines DENBOX AI cannot see into, damaged records')

# The results that come with DENBOX AI: complete, about combinations it has, and the same in the documentation
os.chdir(here); shipped = json.loads(P('tested.json').read_text())['rows']; assert {r['probe'] for r in shipped} == {T['PROBE'][w] for w in T['PROBE']} and T['table']() in P('docs/MODEL_COMPATIBILITY.md').read_text()
for r in shipped: assert all(r[k] for k in T['PARTS'] + ('name', 'date', 'mac', 'peak_gb')) and type(r['ok']) is bool and (r['ok'] or r['why']) and 'key' not in r and str(P.home()) not in json.dumps(r), r
assert [(r['name'], r['probe']) for r in shipped if not r['ok']] == [('Qwen3-VL-4B-Instruct-4bit', 'controls-1')]   # what failed is shipped too, so the app says it before anybody tries
assert {r['name'] for r in shipped if r['probe'].startswith('picture') or r['config']['kind'] == 'vision'} == {'Qwen3-VL-4B-Instruct-4bit'} and any('GGUF models with a picture part' in u for u in json.loads(P('tested.json').read_text())['untested'])   # until a real picture was tried with one
with tempfile.TemporaryDirectory() as t:   # on another Mac with the same model, engine and settings it is shown, but as another Mac's result
    r = next(r for r in shipped if r['runtime'] == 'llama'); os.chdir(t); P('denbox-runtime/llama').mkdir(parents=True); P('denbox-runtime/llama/VERSION').write_text(r['version']); P('m.gguf').write_bytes(b'x'); s = P('m.gguf').stat(); P('models').mkdir()
    P('models/tested.json').write_text(json.dumps(dict(rows=[], prints=dict(k=dict(stamp=[['m.gguf', s.st_size, s.st_mtime_ns, s.st_ino]], revision=r['revision'])))))
    v = look('k', dict(runtime='llama', path='.', file='m.gguf', size=1, context=r['config']['context'], kv=1, kind='text', imported=True)); assert v['state'] == 'passed' and 'another Mac' in v['text'] and v['again'], v; os.chdir(here)
# The recommended picture model on a new Mac: chats and pictures yes, tasks in apps and on the web no, before a test here, after an update of the engine and after a failed test; a test passed here opens them
with tempfile.TemporaryDirectory() as t:
    fit = runpy.run_path('agent.py')['fit']; os.chdir(t); r = next(r for r in shipped if not r['ok']); parts = [x.split(' ') for x in r['version'].split(', ')]; [engine(*x) for x in parts]
    e = dict(runtime='bundled', repo='mlx-community/' + r['name'], commit=r['revision'].split(' ')[1], path='models/x', kind='vision', state='READY'); may = lambda: [fit(e, look('v', e)['can'], m) for m in ('Computer', 'Browse')]
    v = look('v', e); assert v['state'] == 'passed' and v['again'] and v['can'] == dict(text=True, picture=True, structured=True, tools=True, controls=False, commands=True) and 'another Mac' in v['text'] and '25 of 25 rounds' in v['text'], v
    assert all('failed the test' in x for x in may()) and fit(e, v['can'], 'Agent') == ''
    engine('mlx-vlm', '99'); assert look('v', e)['state'] == 'untested' and all('not been tested' in x or 'not know' in x for x in may()), may(); [engine(*x) for x in parts]
    test('v', e, what='text'); assert all('not been tested' in x for x in may()), may()   # tested here for text only: the result of the other Mac does not fill the gap
    test('v', e, dict(GOOD, ok=False, why='No.'), 'controls'); assert all('failed the test' in x for x in may()); test('v', e, what='tools'); test('v', e, what='controls'); assert may() == ['', '']; os.chdir(here)
print('ok   the results that come with DENBOX AI are complete, match the documentation and are shown as those of another Mac')
print('PASS tested models')

"""Readings in Help (guide.py): each says where it comes from and how old it is, what is not known is called so, no estimate looks like a
measurement, and nothing private is on the page or in a copied report. Every value is made up here; this Mac is not read."""
import copy, json, pathlib, re, runpy, time
G = runpy.run_path('guide.py'); NOW = 1_800_000_000.0; HELP = json.loads(pathlib.Path('help.json').read_text()); ARTICLES = {a['id'] for a in HELP['articles']}
ok = lambda key, detail='x', status='OK': dict(key=key, label=key, status=status, detail=detail, fix='')
CHECKS = dict(os='macOS 27.3', chip='Apple M4 Max', memory='48 GB unified memory', pressure='Normal', disk='200.0 GB free', write='Writable: ~/x', database='Intact · 9 messages', runtime='Built-in runtime present', model='m', integrity='i', network='n', crashes='2')
G30 = 2**30
MAC = dict(cpu=12, gpu=3, memory=20 * G30, total=48 * G30, pressure='normal', swap=0.0, heat=0, low=False, free=200e9, disk=1000e9, battery=71, plugged=False)
FIT = dict(parts=[dict(name='model', source='measured', low=2 * G30, high=2 * G30), dict(name='work', source='estimate', low=0, high=G30)], low=2 * G30, high=3 * G30, room=36 * G30, context=8192, verdict='fits')
FINE = dict(now=NOW, checks={k: ok(k, v) for k, v in CHECKS.items()}, model=dict(runtime='bundled', repo='maker/Small-1', kind='text'), trouble='', engine='HEALTHY', engine_there=True, broken=0, paused=0, servers=[], answers={},
            link=dict(on=True, state='ready', mb=38338, age=90, used=True), mic='granted', restore=False, removal=False, safe=False, mac=MAC, fit=FIT, speeds=[dict(at=NOW - 7200, speed=61.5, tokens=40)],
            tested=dict(state='passed', text='', can=dict(text=True, structured=False, tools=None), date='2026-12-22', here=True))
def page(**change): f = copy.deepcopy(FINE); f.update(change); return G['page']('0.16.1', f)
def reading(v, key): return next(r for r in v['readings'] if r['key'] == key)

# Each reading: a value or "Not known", its kind, its source, its time.
v = page(); keys = [r['key'] for r in v['readings']]
assert keys == ['os', 'chip', 'memory', 'used', 'pressure', 'heat', 'power', 'disk', 'limit', 'speed', 'need', 'tested', 'crashes'], keys
for r in v['readings']:
    assert set(r) == {'key', 'name', 'value', 'kind', 'source', 'at', 'day', 'page', 'label'} and r['source'] and r['kind'] in G['KINDS'], r
    assert (r['kind'] == 'unknown') == (r['value'] == 'Not known'), r
says = {r['key']: r['value'] for r in v['readings']}
assert says['os'] == '27.3' and says['used'] == '20.0 GB of 48 GB' and says['heat'] == 'normal' and says['power'] == '71%, on battery' and says['disk'] == '200 GB of 1000 GB free' and says['limit'] == '37.4 GB' and says['speed'] == '61.5 tokens a second' and says['crashes'] == '2 in 7 days', says
assert reading(v, 'speed')['at'] == NOW - 7200 and reading(v, 'limit')['at'] == NOW - 90 and reading(v, 'heat')['at'] == NOW and reading(v, 'tested')['day'] == '2026-12-22' and reading(v, 'tested')['at'] is None
assert says['tested'] == 'Passed: text. Failed: answers as data. Not tested: tools.' and 'this Mac' in reading(v, 'tested')['source'] and 'another Mac' in reading(page(tested=dict(FINE['tested'], here=False)), 'tested')['source']
# An estimate says so in the value itself, is a kind of its own, and is a range; also when a part of it was measured.
need = reading(v, 'need'); assert need['kind'] == 'estimate' and need['value'] == 'Estimate: about 2.0 to 3.0 GB with a conversation of 8,192 tokens' and 'calculation' in need['source'], need
assert [r['key'] for r in v['readings'] if r['kind'] == 'estimate'] == ['need'] and all('stimate' not in r['value'] and 'about' not in r['value'] for r in v['readings'] if r['kind'] != 'estimate')
for high in (None,): assert reading(page(fit=dict(FIT, high=high)), 'need')['value'] == 'Estimate: at least about 2.0 GB with a conversation of 8,192 tokens'
# The upper end is the figure of the check before an answer, need(model, tokens, pictures), for every length, engine and kind of model
import os, tempfile; here = pathlib.Path.cwd()
with tempfile.TemporaryDirectory() as t:
    os.chdir(t); [pathlib.Path(n).write_text((here / n).read_text()) for n in ('models.py', 'flight.py', 'online.py', 'backends.py', 'servers.py', 'tested.py', 'llamacpp.py', 'doctor.py')]; M = runpy.run_path('models.py'); shape = dict(model_type='llama', num_hidden_layers=32, num_attention_heads=32, num_key_value_heads=8, hidden_size=4096, dtype='bfloat16')
    for key, kind, more in (('small', 'text', {}), ('sees', 'vision', dict(vision_config=dict(patch_size=16, hidden_size=1024, num_heads=16, spatial_merge_size=2)))):
        d = pathlib.Path('models', key); d.mkdir(parents=True); (d / 'config.json').write_text(json.dumps(dict(shape, **more))); (d / 'model.safetensors').write_bytes(b'0'); M['update'](key, repo='maker/' + key, commit='a' * 40, path=str(d.resolve()), runtime='bundled', kind=kind, state='READY', size=2 * G30)
    d = pathlib.Path('models/gguf'); d.mkdir(); (d / 'm.gguf').write_bytes(b'0'); M['update']('gguf', repo='maker/gguf', commit='a' * 40, path=str(d.resolve()), file='m.gguf', runtime='llama', kind='text', state='READY', size=3 * G30, context=32768, kv=100000)
    for key in ('small', 'sees', 'gguf'):
        for tokens in (4096, 8192, 32768):
            M['set_active'](key); r = reading(page(fit=M['fits'](tokens)[key]), 'need')['value']; gb = M['ENGINE']['need'](M['active'](), tokens, 1)[1]; assert ' to %.1f GB with' % gb in r and gb < 15, (key, tokens, gb, r)
    os.chdir(here)
line = next(l for l in v['report'].split('\n') if l.startswith('- Memory the chosen model needs')); assert 'Estimate' in line and 'not measured' in line and 'measured' not in line.replace('not measured', ''), line

# What is not there is not known: no zero, no guess, no old number shown as new.
blank = page(mac={k: None for k in MAC}, fit=None, speeds=[], tested=None, checks={}, link=dict(on=False, state='off', mb=None, age=None, used=False))
assert all(r['value'] == 'Not known' and r['kind'] == 'unknown' and r['at'] is None and r['day'] is None for r in blank['readings']), [r for r in blank['readings'] if r['value'] != 'Not known']
assert page(mac=None)['readings'] and reading(page(mac=None), 'used')['value'] == 'Not known'
part = page(mac=dict(MAC, memory=None, battery=None, plugged=True, heat=None)); assert reading(part, 'used')['value'] == 'Not known' and reading(part, 'heat')['value'] == 'Not known' and reading(part, 'power')['value'] == 'No battery'
old = reading(page(link=dict(on=True, state='hung', mb=38338, age=4000, used=False)), 'limit'); assert old['value'] == '37.4 GB' and 'does not answer now' in old['source'] and old['at'] == NOW - 4000, old
assert reading(page(link=dict(on=True, state='missing', mb=None, age=None, used=False)), 'limit')['value'] == 'Not known'
for bad in (dict(at=None, speed=5.0, tokens=2), dict(at=NOW + 9999, speed=5.0, tokens=2), dict(at='x', speed=5.0, tokens=2)): r = reading(page(speeds=[bad]), 'speed'); assert r['value'] == '5.0 tokens a second' and r['at'] is None, r   # a time in the future is no age
assert reading(page(speeds=[dict(at=NOW, speed=float('nan'), tokens=1)]), 'speed')['value'] == 'Not known'
for m in (None, dict(runtime='cloud', model='x/y'), dict(runtime='ollama', model='mine')): r = page(model=m, engine_there=None, fit=None, tested=None); assert reading(r, 'need')['value'] == reading(r, 'tested')['value'] == 'Not known'

# Nothing private: a name of a person, a folder, a chat, a file, a model the owner named, an address, a key. In every place where one could come in.
SECRET = ['marta.example', 'Marta', 'Divorce-Notes', 'hf_' + 'A' * 34, 'sk-ant-abcdefghijkl123', 'marta@example.org', '10.11.12.13', 'Secret-Folder', 'Project Falcon']
dirt = '/Users/marta.example/Secret-Folder/Divorce-Notes.pdf Marta marta@example.org 10.11.12.13 Project Falcon token=hf_%s sk-ant-abcdefghijkl123' % ('A' * 34)
def dirty(status): return {k: dict(ok(k, dirt, status), label=dirt, fix=dirt) for k in CHECKS}
seen = set()
for status in ('OK', 'WARN', 'FAIL'):
    for state in ('ready', 'missing', 'old', 'denied', 'hung', 'malformed', 'asking', dirt):
        for engine in ('HEALTHY', 'DEGRADED', dirt):
            v = page(checks=dirty(status), model=dict(runtime='bundled', repo=dirt, model=dirt, path=dirt, kind=dirt, file=dirt), trouble=dirt if engine == 'DEGRADED' else '', engine=engine, broken=2, paused=1, mic=dirt, safe=True, restore=True, removal=True,
                     link=dict(on=True, state=state, why=dirt, mb=38338, age=5, used=True), servers=[dict(kind=k, name=n, address='http://10.11.12.13:1', local=l) for k, n, l in (('ollama', 'Ollama', True), ('lmstudio', 'LM Studio', False))],
                     answers=dict(ollama=dirt), speeds=[dict(at=NOW, speed=5.0, tokens=1, mode=dirt)], tested=dict(state='failed', text=dirt, can=dict(text=False, tools=None), date=dirt, here=True), mac=dict(MAC, pressure=dirt, heat=2), fit=dict(FIT, verdict=dirt))
            everything = json.dumps(v, ensure_ascii=False); found = [s for s in SECRET if s in everything]; assert not found, (found, status, state, engine, [r for r in v['rows'] + v['readings'] if any(s in json.dumps(r) for s in found)])
            assert all(r['article'] in ARTICLES for r in v['rows'] if r['state'] == 'problem'); seen |= {r['key'] for r in v['rows']}
assert {'model', 'engine', 'broken', 'download', 'disk', 'perflimiter', 'ollama', 'lmstudio', 'mic', 'restore', 'removal', 'safe', 'write', 'database', 'integrity', 'crashes'} <= seen, seen

# The report is what the page shows, in plain lines, with the time of each reading.
v = page(broken=1); text = v['report']; assert text.startswith('DENBOX AI Help, version 0.16.1') and all(r['name'] in text and r['value'] in text for r in v['readings']) and all(r['name'] in text and r['text'] in text for r in v['rows'] if r['state'] == 'problem'), text
assert '- Temperature: normal (stated by macOS (it gives a level, not degrees), now)' in text and '- Memory in use: 20.0 GB of 48 GB (measured, from macOS, now)' in text and '(it would come from PerfLimiter' in blank['report'], text
assert text.count(time.strftime('%Y-%m-%d %H:%M', time.localtime(NOW - 7200))) == 1 and 'Not in it' in text and len(text) < 6000
assert all(isinstance(r['value'], str) and '\n' not in r['value'] and len(r['value']) < 120 for r in v['readings'])
# The places it names exist (the same rule as for the articles).
FILES = dict(Performance=['health.js'], Model=['hub.js', 'servers.js'], Diagnostics=['health.js'], Setup=['health.js'])
for r in v['readings']: assert r['page'] is None or any("'%s" % r['label'] in pathlib.Path(f).read_text() for f in FILES[r['page']]), r
# The page itself: a report is shown before it can be copied, and what is copied is what stands there.
js = pathlib.Path('help.js').read_text(); assert len(re.findall(r"post\('copy'", js)) == 1 and re.search(r"post\('copy',\{text:(\w+)\.value\}\)", js), 'the copied text has to be the shown one'
print('PASS readings in Help: source, age and kind of each, not known where nothing is known, nothing private on the page or in the report')

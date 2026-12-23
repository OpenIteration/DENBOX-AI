"""How much free memory a local answer asks for: what the chosen model needs, on made-up Macs of 8 to 48 GB, and never less than what was measured. Prints what each Mac says."""
import json, os, pathlib, runpy, subprocess, sys, tempfile, types
here = pathlib.Path.cwd(); GB = 2**30; mac = {}
def fresh():
    R = runpy.run_path(str(here / 'resources.py')); G = R['admit'].__globals__; G['time'] = types.SimpleNamespace(sleep=lambda s: None, time=lambda: 0)
    G['sample'] = lambda l: dict(pressure=mac.get('p', 1), free_inactive_bytes=mac['free'] * GB, available_disk=mac.get('disk', 99) * GB, total=mac['total'] * GB); return R
with tempfile.TemporaryDirectory() as t:
    os.chdir(t); [pathlib.Path(f).symlink_to(here / f) for f in ('models.py',)]
    R = fresh(); cfg = lambda n: dict(model_type='qwen3', num_hidden_layers=n, num_key_value_heads=8, head_dim=128, torch_dtype='bfloat16')
    def model(name, size, c, **k):
        p = pathlib.Path(name); p.mkdir(exist_ok=True); (p / 'config.json').write_text(json.dumps(c)); f = (p / 'model.safetensors').open('wb'); f.truncate(int(size * GB)); f.close()   # an empty file of that length takes no disk space
        pathlib.Path('active-model.json').write_text(json.dumps(dict(runtime='bundled', path=str(p), repo='org/' + name, kind='text') | k))
    def ask(request='["hello"]', label='Qwen4', amount=25):
        try: R['admit'](label, amount, request); return ''
        except RuntimeError as e: return str(e)
    got = {}
    for total, idle, busy in ((8, 4, 1.5), (16, 9.5, 4), (24, 16, 5), (32, 23, 8.5), (48, 38, 9)):
        for state, free in (('idle', idle), ('busy', busy)):
            for name, size, n in (('small', 1.0, 28), ('middle', 4.6, 36), ('large', 40.0, 64)):
                model(name, size, cfg(n)); mac.update(total=total, free=free); w = ask(); got[total, state, name] = not w; print(total, 'GB,', free, 'free,', name + ':', w or 'answers')
    assert {k for k, v in got.items() if v} == {(t, 'idle', 'small') for t in (8, 16, 24, 32, 48)} | {(t, 'busy', 'small') for t in (16, 24, 32, 48)} | {(t, 'idle', 'middle') for t in (16, 24, 32, 48)} | {(t, 'busy', 'middle') for t in (32, 48)}
    mac.update(total=48, free=40); model('small', 1.0, cfg(28)); assert not ask()
    mac['p'] = 2; assert 'memory is short' in ask(); mac['p'] = 1; mac['disk'] = 4; assert 'disk' in ask(); mac['disk'] = 99
    need = R['need']; long = need('word ' * 40000)[1]; assert long > need('hi')[1] + 2.5 and need()[1] > 4.4, (long, need())       # a long conversation counts; agent, voice and cases count the longest
    for c in ({}, dict(cfg(28), num_key_value_heads=None), dict(cfg(28), kv_lora_rank=512)): model('odd', 1.0, c); assert need('x')[1] == 25 and 'not known' in need('x')[0]
    model('odd', 40.0, {}); assert need('x')[1] > 40; model('empty', 0, cfg(28)); assert need('x')[1] == 25; pathlib.Path('active-model.json').write_text('{bad'); assert need('x')[1] == 25; pathlib.Path('active-model.json').unlink(); assert need('x')[1] == 25
    model('own', 1.0, cfg(28), runtime='omlx'); assert need('x')[1] == 25; model('own', 1.0, cfg(28), runtime='cloud'); assert need('x')[1] == 1
    model('eyes', 3.0, dict(text_config=cfg(36), vision_config={})); a = need('x')[1]; os.environ['HARBOR_IMAGES'] = '["a","b","c"]'; assert abs(need('x')[1] - a - 2.6) < .01; del os.environ['HARBOR_IMAGES']
    # Never below what the whole process took on an M4 Max: (layers, key-value heads, width, size in GB, tokens, picture part, GB)
    estimate = runpy.run_path(str(here / 'models.py'))['estimate']; MEASURED = [(28, 8, 128, .9, 2042, 0, 2.22), (28, 8, 128, .9, 8186, 0, 2.93), (28, 8, 128, .9, 32781, 0, 5.41), (48, 16, 64, .36, 2042, 0, 1.86), (48, 16, 64, .36, 32781, 0, 7.43),
        (8, 8, 128, 1.13, 2042, 0, 2.26), (8, 8, 128, 1.13, 32781, 0, 3.22), (16, 8, 128, 1.82, 8187, 1, 3.79), (16, 8, 128, 1.82, 32782, 1, 5.05)]
    for n, heads, wide, size, tokens, eye, whole in MEASURED:
        c = dict(model_type='x', num_hidden_layers=n, num_key_value_heads=heads, head_dim=wide, torch_dtype='bfloat16') | (dict(vision_config={}) if eye else {}); assert estimate(dict(size=size * GB), c, tokens) >= whole + .2, (n, tokens, whole)
    source = (here / 'qwen.py').read_text(); assert 'mx.set_cache_limit(128*2**20)' in source   # without it MLX keeps nearly a second copy of a long conversation
    mac.update(total=48, free=9); assert ask(label='image', amount=13).startswith('image needs about 13.0 GB'); os.chdir(here)
print('PASS memory a model needs, on five sizes of Mac, never below what was measured')

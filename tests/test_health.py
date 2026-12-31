"""Health checks detect what they claim to detect, on made-up data in a temporary folder."""
import hashlib, json, os, pathlib, runpy, sqlite3, subprocess, tempfile, time, types

here = pathlib.Path.cwd()
with tempfile.TemporaryDirectory() as d:
    os.chdir(d)
    import shutil; [shutil.copy(here / f, f) for f in ('models.py', 'flight.py', 'online.py', 'backends.py', 'servers.py', 'tested.py')]
    H = runpy.run_path(str(here / 'health.py'))
    P = pathlib.Path
    status = lambda checks, key: next(c for c in checks if c['key'] == key)['status']

    # Sessions: a clean quit is not reported; a missing quit is; three in half an hour is a crash loop
    b = H['begin']('t'); assert not b['abnormal'] and not b['loop']
    H['end'](); b = H['begin']('t'); assert not b['abnormal']
    b = H['begin']('t'); assert b['abnormal'] and not b['loop']           # previous one never ended
    b = H['begin']('t'); b = H['begin']('t'); assert b['abnormal'] and b['loop']
    H['end']()
    R = runpy.run_path(str(here / 'repairs.py')); fix = R['Repairs'](types.SimpleNamespace(**runpy.run_path(str(here / 'backup.py'))), types.SimpleNamespace(**H), lambda: ['keep.png'], {})
    def repair(what): return fix.do(what, fix.plan(what)['token'])
    repair('safe'); b = H['begin']('t'); assert b['safe'] and not b['abnormal']; repair('unsafe'); H['end']()
    assert not H['begin']('t')['safe']; H['end']()

    # The failure counter opens after three failures and closes after a success
    br = H['Breaker'](limit=3, window=60)
    assert br.failed('x') == 'HEALTHY' and br.failed('x') == 'HEALTHY' and br.failed('x') == 'DEGRADED'
    br.restarting(); assert br.state == 'RECOVERY ATTEMPT'; br.worked(); assert br.state == 'RECOVERED'; br.worked(); assert br.state == 'HEALTHY'
    kinds = [e['kind'] for e in H['events'](100)]
    assert kinds.count('abnormal_end') == 3 and 'degraded' in kinds and 'recovered' in kinds and 'restart_engine' in kinds

    # The journal stays bounded and holds no message text
    for k in range(H['KEEP'] + 50): H['record']('x', 'n%d' % k)
    assert len(P('health.jsonl').read_text().splitlines()) == H['KEEP'] and oct(P('health.jsonl').stat().st_mode)[-3:] == '600'
    H['record']('abnormal_end', 'made up')
    with open('health.jsonl', 'a') as f: f.write('{ damaged line\n')
    assert H['events'](5)[-1]['kind'] == 'abnormal_end'          # a damaged line does not hide the rest

    # A made-up model and runtime
    root = P('Qwen4-test'); root.mkdir()
    big = os.urandom(300_000); (root / 'model-1.safetensors').write_bytes(big); (root / 'config.json').write_text('{"vision_config": {}}')
    P('q4.json').write_text(json.dumps(dict(id='x/Qwen4-test', siblings=[dict(rfilename='model-1.safetensors', size=len(big), lfs=dict(sha256=hashlib.sha256(big).hexdigest())),
                                                                       dict(rfilename='config.json', size=len('{"vision_config": {}}'))])))
    for f in ('.venv/bin/python', 'oMLX.app/Contents/MacOS/omlx-cluster-python', 'speech/bin/python'):
        P(f).parent.mkdir(parents=True, exist_ok=True); P(f).write_text('')
    P('whisper').mkdir()
    db = sqlite3.connect('history.db'); db.execute('create table turns(id integer primary key, attached text, extract text, slot int, active int)'); db.commit(); db.close()
    c = H['check']('t')
    assert {x['key'] for x in c} >= {'os', 'chip', 'memory', 'pressure', 'disk', 'write', 'database', 'runtime', 'model', 'integrity', 'network', 'crashes'}
    assert status(c, 'database') == 'OK' and status(c, 'runtime') == 'OK' and status(c, 'model') == 'OK' and 'text and pictures' in str(c)
    assert status(c, 'crashes') == 'WARN' and status(c, 'os') == 'OK' and status(c, 'chip') == 'OK'
    assert H['verify_models']()['status'] == 'OK'

    # Each fault is found
    with open(root / 'model-1.safetensors', 'r+b') as f: f.seek(1000); f.write(b'\xff\x00\xff')     # same size, changed bytes
    assert status(H['check']('t'), 'model') == 'OK' and H['verify_models']()['status'] == 'FAIL'
    (root / 'model-1.safetensors').write_bytes(big[:-10])                                           # interrupted download
    assert status(H['check']('t'), 'model') == 'FAIL'
    P('q4.json').write_text('{ damaged')                                                              # damaged configuration
    assert status(H['check']('t'), 'model') == 'FAIL'
    P('.venv/bin/python').unlink()
    assert status(H['check']('t'), 'runtime') == 'FAIL'                                               # no runtime at all
    P('oMLX.app/Contents/MacOS/omlx-cluster-python').unlink(); os.remove('q4.json')
    assert status(H['check']('t'), 'model') == 'WARN'                                                 # no model chosen
    lock = sqlite3.connect('history.db', timeout=0); lock.execute('pragma locking_mode=exclusive'); lock.execute('begin exclusive')
    t = time.time(); r = H['database'](); lock.rollback(); lock.close()
    assert r['status'] == 'FAIL' and 'locked' in r['detail'] and time.time() - t < 5, r               # a locked database
    P('history.db').write_bytes(b'SQLite format 3\x00' + os.urandom(4000))                            # a damaged database
    assert H['database']()['status'] == 'FAIL'
    os.remove('history.db'); db = sqlite3.connect('history.db'); db.execute('create table turns(id integer primary key)'); db.commit(); db.close()
    assert H['database']()['status'] == 'WARN'                                                          # an older layout

    # A packaged app whose files were changed is reported, and its broken signature too
    app = P('Fake.app/Contents/Resources/denbox'); app.mkdir(parents=True)
    P('Fake.app/Contents/Info.plist').write_text('<plist/>')
    (app / 'release.py').write_text('print(1)\n'); (app / 'store.py').write_text('x=1\n')
    (app / 'MANIFEST.sha256').write_text(''.join('%s  %s\n' % (hashlib.sha256((app / n).read_bytes()).hexdigest(), n) for n in ('release.py', 'store.py')))
    os.symlink(app / 'release.py', 'release.py')
    assert H['bundle']().name == 'Fake.app' and H['integrity'](quick=True)['status'] == 'OK'
    assert H['integrity']()['status'] == 'FAIL' and 'signature' in H['integrity']()['detail']           # never signed
    (app / 'store.py').write_text('x=2\n')
    os.unlink('release.py')

    # Memory: the figure is the one asked for before an answer, for this model and this length, not one figure for every model
    M = runpy.run_path('models.py'); folder = P('models/k'); folder.mkdir(parents=True); (folder / 'model.safetensors').write_bytes(b'0'); shape = dict(model_type='llama', num_hidden_layers=32, num_attention_heads=32, num_key_value_heads=8, hidden_size=4096, dtype='bfloat16')
    (folder / 'config.json').write_text(json.dumps(shape)); M['update']('k', repo='maker/Secret-Name', commit='a' * 40, path=str(folder.resolve()), runtime='bundled', kind='text', state='READY', size=4 * 2**30); M['set_active']('k')
    memory = lambda *a: next(c for c in H['check']('t', *a) if c['key'] == 'memory'); M_ = M['ENGINE']['need']; whole = M['room']() / 2**30
    small = M_(M['active'](), 8192, 1)[1]; assert small < 10 and memory()['status'] == ('OK' if small <= whole else 'WARN')
    for tokens in ('4096', '32768'):   # a limit just below and just above what it needs
        gb = M_(M['active'](), int(tokens), 1)[1]; low, high = (int((gb + d) * 1024) for d in (-.1, .1)); r = memory(tokens, low); assert r['status'] == 'WARN' and 'about %.1f GB with a conversation of %s tokens' % (gb, format(int(tokens), ',')) in r['fix'] and 'Secret' not in str(r), (gb, r)
        assert memory(tokens, high)['status'] == ('OK' if gb <= min(high / 1024, M['room'](high) / 2**30) else 'WARN') and '25 GB' not in str(r)
    (folder / 'config.json').write_text('{}'); assert M_(M['active'](), 8192, 1)[1] >= 25 and memory(None, 4096)['status'] == 'OK'   # not known is not called too large
    P('active-model.json').unlink(); assert memory(None, 4096)['status'] == 'OK'

    # Repair only does safe, reversible things
    P('drafts').mkdir(); old = P('drafts/abc.pdf'); old.write_text('copy'); os.utime(old, (time.time() - 3 * 86400,) * 2)
    keep = P('drafts/keep.png'); keep.write_text('waiting'); os.utime(keep, (time.time() - 3 * 86400,) * 2)
    fresh = P('drafts/new.txt'); fresh.write_text('recent')
    done = repair('tidy')
    held = list(P('repair-holding').glob('*/abc.pdf'))
    assert held and held[0].read_text() == 'copy' and keep.exists() and fresh.exists() and not old.exists() and P('artifacts').is_dir(), done

    # The report has no keys and no home folder
    H['record']('note', 'token sk-abcdefghijklmnop and ' + str(P.home()) + '/secret')
    text = H['report']('t', H['check']('t'), 'HEALTHY')
    assert 'sk-abc' not in text and str(P.home()) not in text and '[removed]' in text and 'no chats' in text
    os.chdir(here)
print('PASS health: crash and crash-loop detection, failure counter, model, runtime, database and app checks, safe repair and private report')

"""Adding a model from a folder, the guided check: what is missing, cut, linked, unfinished, changed or asks for its own code is said with the
next step; after that step the same folder is added. Made-up folders, offline. Nothing in them is ever run, and nothing outside them is opened."""
import json, os, pathlib, runpy, shutil, signal, struct, sys, tempfile, types

here = pathlib.Path.cwd(); T = (here / 'tests/test_doctor.py').read_text(); H = {'__name__': 'helpers'}
exec(T[:T.index('with tempfile.TemporaryDirectory() as t:')], H); st, good, codes, gguf, D, P, SUP = (H[k] for k in ('st', 'good', 'codes', 'gguf', 'D', 'P', 'SUP'))
sys.path.insert(0, str(here)); failed = 0
def check(name, run):
    global failed
    signal.alarm(20)   # a pipe that is opened would wait for ever
    try: r = run()
    except Exception as e: r = '%s: %s' % (type(e).__name__, e)
    signal.alarm(0); failed += r is not True; print('ok  ' if r is True else 'FAIL', name, '' if r is True else '| %s' % (r,))
signal.signal(signal.SIGALRM, lambda *a: (_ for _ in ()).throw(TimeoutError('something was opened that must not be')))
real_usage = shutil.disk_usage

with tempfile.TemporaryDirectory() as t:
    t = P(t).resolve(); os.chdir(t); shutil.disk_usage = lambda p: types.SimpleNamespace(free=10**12)
    M = runpy.run_path(str(here / 'models.py')); M['estimate'].__globals__['memory_gb'] = lambda: 48   # the same Mac everywhere: the result must not depend on the one that runs this test
    G = M['doctor']()['inspect'].__globals__; registry = lambda: M['registry']() if P('models/registry.json').exists() else {}
    def add(folder):
        """(codes that block, all texts) or the record of the added model."""
        n = len(registry())
        try: k = M['import_folder'](folder, SUP); return registry()[k]
        except M['DoctorBlocked'] as e:
            assert len(registry()) == n and all(f['action'] for f in e.report['findings']) and str(t) not in json.dumps(e.report); return codes(e.report, 'blocker'), ' '.join(f['text'] for f in e.report['findings'])
    def refused(folder, code, *words): r = add(folder); return (isinstance(r, tuple) and r[0] == [code] and all(w in r[1] for w in words)) or r
    def added(folder): r = add(folder); return (isinstance(r, dict) and r['path'] == str(P(folder).resolve()) and r['state'] == 'INSTALLED') or r
    def shards(name, total=None, n=3):
        d = good(t / name); (d / 'model.safetensors').unlink(); w = {}
        for i in range(1, n + 1): f = 'model-%05d-of-%05d.safetensors' % (i, n); st(d / f, {'t%d' % i: ('F32', [256])}); w['t%d' % i] = f
        (d / 'model.safetensors.index.json').write_text(json.dumps(dict(metadata=dict(total_size=total or n * 1024), weight_map=w))); return d

    # ---- missing, cut, wrong size
    a = shards('missing'); part = a / 'model-00002-of-00003.safetensors'; kept = part.read_bytes(); part.unlink()
    check('a missing shard: named, nothing added', lambda: refused(a, 'COMPANION_MISSING', '1 of 3', part.name))
    check('a cut shard: named, nothing added', lambda: (part.write_bytes(kept[:-100]), refused(a, 'INTEGRITY_FAILED', part.name, 'cut short'))[1])
    check('a shard that is too long', lambda: (part.write_bytes(kept + b'xx'), refused(a, 'INTEGRITY_FAILED', part.name, 'padded'))[1])
    check('an empty shard', lambda: (part.write_bytes(b''), refused(a, 'INTEGRITY_FAILED', part.name))[1])
    check('a placeholder of Git in place of the shard', lambda: (part.write_bytes(b'version https://git-lfs.github.com/spec/v1\noid sha256:0\nsize 5\n'), refused(a, 'INTEGRITY_FAILED', 'placeholder of Git'))[1])
    check('a web page saved in place of the shard', lambda: (part.write_bytes(b'<!DOCTYPE html><title>Sign in</title>'), refused(a, 'INTEGRITY_FAILED', 'web page'))[1])
    def half(): part.unlink(); f = a / (part.name + '.part'); f.write_bytes(kept[:50]); r = refused(a, 'COMPANION_MISSING', 'not to be finished', f.name); f.unlink(); return r
    check('a download that is still running is named', half)
    check('the shard put back: the same folder is added', lambda: (part.write_bytes(kept), added(a))[1])
    def less(): d = shards('less', 9999); r = D['inspect'](d, SUP, 64); return (r['verdict'], codes(r, 'warning')) == ('attention', ['SIZE_DIFFERS']) or r['findings']
    check('the list of the shards expects more than the files hold: a warning', less)
    check('it expects less: no warning, publishers count in other ways', lambda: codes(D['inspect'](shards('more', 10), SUP, 64), 'warning') == [])

    # ---- program code and wrong formats
    trace = t / 'RAN'; code = 'open(%r,"w").write("x")\n' % str(trace)
    for f, k in (('config.json', 'model_file'), ('config.json', 'auto_map'), ('processor_config.json', 'auto_map')):
        def asks(f=f, k=k):
            d = good(t / ('asks-%s-%s' % (f, k))); c = json.loads((d / f).read_text()) if (d / f).exists() else {}; (d / f).write_text(json.dumps(dict(c, **{k: 'own.py' if k == 'model_file' else dict(AutoModel='own.M')}))); (d / 'own.py').write_text(code)
            return refused(d, 'CUSTOM_CODE', f, 'own.py') is True and not trace.exists() or add(d)
        check('code asked for by %s (%s): refused, not run' % (f, k), asks)
    def engine():
        import mlxengine; d = good(t / 'engine', model_file='own.py', vision_config={}); (d / 'own.py').write_text(code); sys.modules['mlx_vlm'] = types.SimpleNamespace(load=lambda *a, **k: exec(code) or (1, 2))
        try: mlxengine.load(str(d), True); return 'loaded'
        except ValueError as e: return 'does not run' in str(e) and not trace.exists()
        finally: del sys.modules['mlx_vlm']
    check('the engine refuses such a model too, before the library sees it', engine)
    def unused(): d = good(t / 'unused'); [(d / f).write_text(code) for f in ('setup.py', 'sitecustomize.py', 'json.py', 'conftest.py')]; return added(d) is True and not trace.exists()
    check('program files that nothing asks for: added, never run', unused)
    def pickled(): d = good(t / 'pickled'); (d / 'model.safetensors').rename(d / 'pytorch_model.bin'); return refused(d, 'UNSAFE_FORMAT')
    check('a format that can hold code', pickled)
    check('a folder without a model', lambda: ((t / 'photos').mkdir(), (t / 'photos/a.jpg').write_bytes(b'x'), isinstance(add(t / 'photos'), tuple))[2])

    # ---- links. What they lead to is a pipe: whoever opens it hangs
    away = t / 'away'; away.mkdir(); os.mkfifo(away / 'pipe'); os.mkfifo(away / 'w.safetensors')
    def linked(name, at, to, code, *words): d = good(t / name); f = d / at; f.unlink(missing_ok=True); f.symlink_to(to); return refused(d, code, at, *words)
    check('weights that are a link out of the folder', lambda: linked('l1', 'model.safetensors', away / 'w.safetensors', 'LINK_OUTSIDE'))
    check('a settings file that is a link out of the folder', lambda: linked('l2', 'config.json', away / 'pipe', 'LINK_OUTSIDE'))
    check('a relative link out of the folder', lambda: linked('l3', 'README.md', '../away/pipe', 'LINK_OUTSIDE'))
    check('a folder that is a link out of the folder', lambda: linked('l4', 'more', away, 'LINK_OUTSIDE'))
    check('a link to nothing', lambda: linked('l5', 'model.safetensors', 'gone', 'LINK_BROKEN'))
    check('a link to itself', lambda: linked('l6', 'model.safetensors', 'model.safetensors', 'LINK_BROKEN'))
    def pipe(): d = good(t / 'l7'); os.mkfifo(d / 'extra.json'); return refused(d, 'FILE_ODD', 'extra.json')
    check('a pipe in the folder is not opened', pipe)
    def within(): d = good(t / 'l8'); (d / 'model.safetensors').rename(d / 'w'); (d / 'model.safetensors').symlink_to('w'); return added(d)
    check('a link inside the folder is fine', within)
    def cache(name, spoil=None):
        r = t / name; d = good(r / 'snapshots/abc'); (r / 'blobs').mkdir()
        for i, f in enumerate(sorted(d.iterdir())): f.rename(r / 'blobs' / str(i)); f.symlink_to('../../blobs/%d' % i)
        if spoil: spoil(r, d)
        return d
    check('the download cache of Hugging Face, all links, is fine', lambda: added(cache('hub1')))
    check('a link from there to another place is not', lambda: refused(cache('hub2', lambda r, d: ((d / 'x.json').symlink_to(away / 'pipe'))), 'LINK_OUTSIDE', 'x.json'))
    check('nor a store that is itself a link', lambda: (lambda r: isinstance(r, tuple) and r[0] == ['LINK_OUTSIDE'] or r)(add(cache('hub3', lambda r, d: ((r / 'blobs').rename(t / 'elsewhere'), (r / 'blobs').symlink_to(t / 'elsewhere'))))))

    # ---- space, and files that change meanwhile
    def space():
        d = good(t / 'space'); shutil.disk_usage = lambda p: types.SimpleNamespace(free=2 * 10**8); r = refused(d, 'NO_SPACE', '200 MB'); shutil.disk_usage = lambda p: types.SimpleNamespace(free=10**12); return r is True and added(d) or r
    check('no space: said, and added once there is some', space)
    def meanwhile(name, where, do):
        """The file changes at the moment `where` is first called."""
        d = good(t / name); g = G if where in G else M['import_folder'].__globals__; real = g[where]; once = []
        def then(*a, **k):
            if not once: once.append(1); do(d)
            return real(*a, **k)
        g[where] = then
        try: r = add(d)
        finally: g[where] = real
        return (r[0] if isinstance(r, tuple) else r), d
    grow = lambda d: st(d / 'model.safetensors', {'w': ('F32', [32])})
    check('a file written during the check', lambda: (lambda r: 'CHANGED' in r[0] and added(r[1]))(meanwhile('c1', '_license', grow)))
    def alone():
        d = good(t / 'c0'); real = G['_license']; G['_license'] = lambda c: (grow(d), real(c))[1]
        try: return codes(M['doctor']()['inspect'](d, SUP, 64), 'blocker') == ['CHANGED']
        finally: G['_license'] = real
    check('the same when a folder is only checked', alone)
    check('a file written after the check, before it is added', lambda: (lambda r: r[0] == ['CHANGED'] and added(r[1]) or r)(meanwhile('c2', '_check_safetensors', grow)))
    check('a file that appeared meanwhile', lambda: (lambda r: r[0] == ['CHANGED'] or r)(meanwhile('c3', '_check_safetensors', lambda d: (d / 'new.py').write_text(code))))
    def swapped(d): f = d / 'model.safetensors'; s = f.stat(); n = d.parent / 'n'; n.write_bytes(f.read_bytes()); os.utime(n, ns=(s.st_atime_ns, s.st_mtime_ns)); n.replace(f)
    check('a file exchanged for one with the same size and time', lambda: (lambda r: r[0] == ['CHANGED'] or r)(meanwhile('c4', '_check_safetensors', swapped)))
    def beside():
        d = t / 'downloads'; d.mkdir(); (d / 'a-Q4.gguf').write_bytes(b'x'); (d / 'other.gguf').write_bytes(b'1'); m = G['mark'](d / 'a-Q4.gguf'); (d / 'other.gguf').write_bytes(b'22'); same = G['mark'](d / 'a-Q4.gguf') == m
        (d / 'a-Q4.gguf').write_bytes(b'yy'); return same and G['mark'](d / 'a-Q4.gguf') != m
    check('one GGUF file: another download in the same folder does not count, the file itself does', beside)
    os.chdir(here); shutil.disk_usage = real_usage
print('PASS adding a model from a folder' if not failed else '%d FAILED' % failed); sys.exit(bool(failed))

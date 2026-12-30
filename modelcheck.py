"""Runs inside the bundled runtime. `supported`: which model types this runtime can load.
`probe <ability,ability> <folder> [record of a GGUF model]`: loads the model with its own tokenizer and chat template for these tests
(probes.py). Prints one JSON line for each. Never imports code from the model folder (trust_remote_code stays off)."""
import json, os, pathlib, runpy, sys, time
HERE = pathlib.Path(__file__).resolve().parent
os.environ.update(HF_HUB_OFFLINE='1', TRANSFORMERS_OFFLINE='1', HF_HUB_DISABLE_TELEMETRY='1')


def supported():
    import mlx_lm.utils, mlx_vlm.utils
    lm = {p.stem for p in (pathlib.Path(mlx_lm.__file__).parent / 'models').glob('*.py') if not p.stem.startswith('_')}
    vlm = {p.name for p in (pathlib.Path(mlx_vlm.__file__).parent / 'models').iterdir() if p.is_dir() and not p.name.startswith('_')}
    also = lambda library, have: have | {k for k, v in getattr(library.utils, 'MODEL_REMAPPING', {}).items() if v in have}   # kinds that the library loads with the code of another one, such as mistral
    return dict(lm=sorted(also(mlx_lm, lm)), vlm=sorted(also(mlx_vlm, vlm)))


def broken(e): return dict(broke=1) if getattr(e, 'broke', 0) else {}   # the engine itself could not go on: no result


def probes(tests, folder, entry=None):
    """Tests of several abilities with the model loaded once, one result after another. entry: the record of a GGUF model. A model that cannot
    be loaded raises; one that fails a test says why. After a failed test of text or pictures, or one that broke off, the rest is left out:
    the app runs it with the model loaded anew, so that no test starts from what another one left behind."""
    known = runpy.run_path(str(HERE / 'probes.py'))['PROBES']; t = time.time()
    own = bool(entry) and entry.get('runtime') == 'omlx'
    if own:   # the owner's oMLX: the model is loaded in this process, the way it is for every answer (qwen.py)
        import mlx.core as mx
        from qwen import load4
        vision = entry.get('kind') == 'vision'; m, _ = load4(); peak = mx.get_peak_memory
    elif entry and not entry.get('adapter'):
        M = runpy.run_path(str(HERE / 'llamacpp.py')); vision = bool(entry.get('mmproj'))
        try: m = M['Model'](entry)
        except ValueError as e:
            if not vision: raise
            yield dict(what=tests[0], ok=False, unpaired=str(e), **broken(e)); return   # tried again without the picture part
        peak = lambda: M['footprint'](m.pid) + entry['size']
    else:
        import mlx.core as mx
        vision = isinstance(json.loads((pathlib.Path(folder) / 'config.json').read_text()).get('vision_config'), dict); m = runpy.run_path(str(HERE / 'mlxengine.py'))['load'](folder, vision, **(dict(adapter=entry['adapter']) if (entry or {}).get('adapter') else {})); peak = mx.get_peak_memory
    load = time.time() - t
    try:
        for what in tests:
            if what == 'picture' and not vision and len(tests) > 1: continue
            broke = False; e_ = None
            try: v = known[what](m)
            except Exception as e: e_ = e; broke = not isinstance(e, ValueError); v = dict(ok=False, why='The test stopped: %s: %s' % (type(e).__name__, str(e)[:200]) if broke else str(e)[:300])
            if broken(e_) or broke and own: raise e_   # an engine that ended or had no memory, and a missing part of an installation that is not ours, say nothing about the model
            yield dict(v, what=what, load_s=round(load, 1), peak_gb=round(peak() / 1e9, 1), kind='vision' if vision else 'text')
            if broke or not v['ok'] and what in ('text', 'picture'): return
    finally: m.close()


def probe(what, folder, entry=None): return list(probes([what], folder, entry))[0]


if __name__ == '__main__':
    try:
        if sys.argv[1] == 'supported': print(json.dumps(supported()), flush=True)
        else:
            for v in probes(sys.argv[2].split(','), sys.argv[3], *map(json.loads, sys.argv[4:])): print(json.dumps(v), flush=True)   # at once: a crash later cannot take it back
    except Exception as e:
        print(json.dumps(dict(ok=False, error=str(e)[:300] if broken(e) else '%s: %s' % (type(e).__name__, str(e)[:300]), **broken(e))), flush=True); sys.exit(1)

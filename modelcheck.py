"""Runs inside the bundled runtime. `supported`: which model types this runtime can load.
`probe <ability> <folder> [record of a GGUF model]`: loads the model with its own tokenizer and chat template for one test (probes.py).
Prints one JSON line. Never imports code from the model folder (trust_remote_code stays off)."""
import json, os, pathlib, runpy, sys, time
HERE = pathlib.Path(__file__).resolve().parent
os.environ.update(HF_HUB_OFFLINE='1', TRANSFORMERS_OFFLINE='1', HF_HUB_DISABLE_TELEMETRY='1')


def supported():
    import mlx_lm, mlx_vlm
    lm = {p.stem for p in (pathlib.Path(mlx_lm.__file__).parent / 'models').glob('*.py') if not p.stem.startswith('_')}
    vlm = {p.name for p in (pathlib.Path(mlx_vlm.__file__).parent / 'models').iterdir() if p.is_dir() and not p.name.startswith('_')}
    return dict(lm=sorted(lm), vlm=sorted(vlm))


def probe(what, folder, entry=None):
    """One test of one ability. entry: the record of a GGUF model. A model that cannot be loaded raises; one that fails the test says why."""
    test = runpy.run_path(str(HERE / 'probes.py'))['PROBES'][what]; t = time.time()
    if entry:
        M = runpy.run_path(str(HERE / 'llamacpp.py')); vision = bool(entry.get('mmproj'))
        try: m = M['Model'](entry)
        except ValueError as e:
            if not vision: raise
            return dict(ok=False, unpaired=str(e))   # tried again without the picture part
        peak = lambda: M['footprint'](m.pid) + entry['size']
    else:
        import mlx.core as mx
        vision = 'vision_config' in json.loads((pathlib.Path(folder) / 'config.json').read_text()); m = runpy.run_path(str(HERE / 'mlxengine.py'))['load'](folder, vision); peak = mx.get_peak_memory
    load = time.time() - t
    try:
        try: v = test(m)
        except Exception as e: v = dict(ok=False, why=str(e)[:300] if isinstance(e, ValueError) else 'The test stopped: %s: %s' % (type(e).__name__, str(e)[:200]))
        return dict(v, load_s=round(load, 1), peak_gb=round(peak() / 1e9, 1), kind='vision' if vision else 'text')
    finally: m.close()


if __name__ == '__main__':
    try:
        print(json.dumps(supported() if sys.argv[1] == 'supported' else probe(sys.argv[2], sys.argv[3], *map(json.loads, sys.argv[4:]))), flush=True)
    except Exception as e:
        print(json.dumps(dict(ok=False, error='%s: %s' % (type(e).__name__, str(e)[:300]))), flush=True); sys.exit(1)

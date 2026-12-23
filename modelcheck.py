"""Runs inside the bundled runtime. `supported`: which model types this runtime can load.
`smoke <folder> [record of a GGUF model]`: loads the model with its own tokenizer and chat template and asks for one short answer.
Prints one JSON line. Never imports code from the model folder (trust_remote_code stays off)."""
import json, os, pathlib, runpy, sys, time
HERE = pathlib.Path(__file__).resolve().parent
os.environ.update(HF_HUB_OFFLINE='1', TRANSFORMERS_OFFLINE='1', HF_HUB_DISABLE_TELEMETRY='1')


def supported():
    import mlx_lm, mlx_vlm
    lm = {p.stem for p in (pathlib.Path(mlx_lm.__file__).parent / 'models').glob('*.py') if not p.stem.startswith('_')}
    vlm = {p.name for p in (pathlib.Path(mlx_vlm.__file__).parent / 'models').iterdir() if p.is_dir() and not p.name.startswith('_')}
    return dict(lm=sorted(lm), vlm=sorted(vlm))


def smoke_gguf(entry):
    M = runpy.run_path(str(HERE / 'llamacpp.py')); t = time.time(); m = M['Model'](entry); load = time.time() - t
    try:
        out = ''
        for r in m.stream([dict(role='user', content='Reply with exactly the word: ready')], 24): out += r.text
        return dict(ok='ready' in out.lower(), answer=out.strip()[:80], load_s=round(load, 1), tokens_per_s=round(r.generation_tps, 1), peak_gb=round((M['footprint'](m.pid) + entry['size']) / 1e9, 1), kind='text')
    finally: m.close()


def smoke(folder):
    import mlx.core as mx
    vision = 'vision_config' in json.loads((pathlib.Path(folder) / 'config.json').read_text())
    t = time.time(); m = runpy.run_path(str(HERE / 'mlxengine.py'))['load'](folder, vision); load = time.time() - t; out = ''; tps = 0
    for r in m.stream([dict(role='user', content='Reply with exactly the word: ready')], 24): out += r.text; tps = r.generation_tps
    ok = 'ready' in out.lower()
    return dict(ok=ok, answer=out.strip()[:80], load_s=round(load, 1), tokens_per_s=round(tps, 1), peak_gb=round(mx.get_peak_memory() / 1e9, 1),
                kind='vision' if vision else 'text')


if __name__ == '__main__':
    try:
        print(json.dumps(supported() if sys.argv[1] == 'supported' else smoke_gguf(json.loads(sys.argv[3])) if len(sys.argv) > 3 else smoke(sys.argv[2])), flush=True)
    except Exception as e:
        print(json.dumps(dict(ok=False, error='%s: %s' % (type(e).__name__, str(e)[:300]))), flush=True); sys.exit(1)

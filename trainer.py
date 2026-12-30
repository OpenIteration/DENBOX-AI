"""Trains, measures or tests a personal version: the only program of Model Lab that loads a model (lab.py starts it, one at a time, behind the same lock as every answer).
It gets one line of JSON and writes lines of JSON. It reads the model, the copied examples of its job and nothing else, writes only into the folder of the job, and asks no network.
job: what = 'measure' (one real step, thrown away), 'train' or 'judge'. The training is LoRA: the weights of the model stay frozen, only the added numbers are learned."""
import fcntl, hashlib, json, math, os, pathlib, runpy, shutil, signal, sys, threading, time
P = pathlib.Path; HERE = P(__file__).resolve().parent; sys.path.insert(0, str(HERE))
os.environ.update(HF_HUB_OFFLINE='1', TRANSFORMERS_OFFLINE='1', HF_HUB_DISABLE_TELEMETRY='1', HF_DATASETS_OFFLINE='1')
A = runpy.run_path(str(HERE / 'adapter.py')); stop = threading.Event()
CALM = float(os.environ.get('DENBOX_LAB_LOOK', '5'))   # seconds between two looks at memory, disk and heat


def say(**v):
    try: print(json.dumps(v), flush=True)
    except OSError:   # the app is gone: what was learned so far is saved, and then this ends
        stop.set(); os.dup2(os.open(os.devnull, os.O_WRONLY), 1)
def durable(path):
    fd = os.open(path, os.O_RDONLY)
    try: os.fsync(fd)
    finally: os.close(fd)


class Halt(Exception):
    """Training ends here on purpose, with everything saved. why: for the owner."""
    def __init__(self, why, state='interrupted'): super().__init__(why); self.state = state


def state_of_mac():
    """Why training must not go on now, or '' - and whether it only has to wait."""
    try: r = runpy.run_path(str(HERE / 'resources.py'))['sample']('training')
    except Exception: return '', False   # not known: the limit at the start still holds
    if r['pressure'] >= 4: return 'macOS reported that memory is very short.', False
    if r['available_disk'] < 3 * 2**30: return 'Less than 3 GB of disk space is free.', False
    heat = runpy.run_path(str(HERE / 'perf.py'))['heat']()
    if heat is not None and heat >= 3: return 'This Mac is very hot.', False
    return ('This Mac is hot, so training waits.', True) if heat == 2 or r['pressure'] == 2 else ('', False)


def rows_of(folder, part):
    p = P(folder) / (part + '.jsonl'); return [json.loads(l)['messages'] for l in p.read_text(encoding='utf-8').splitlines() if l.strip()] if p.exists() else []


def pairs(tok, rows):
    """[(tokens, where the answer begins)]: only the answer is learned, the question is read."""
    ids = runpy.run_path(str(HERE / 'mlxengine.py'))['token_ids']; out = []
    for m in rows:
        make = lambda ms, **k: ids(tok.apply_chat_template(ms, tokenize=True, enable_thinking=False, **k))
        whole, ask = make(m), make(m[:-1], add_generation_prompt=True); n = 0
        while n < min(len(whole), len(ask)) and whole[n] == ask[n]: n += 1
        out.append((whole, max(1, n)))
    return out


def fitted(data, longest): return [d for d in data if len(d[0]) <= longest and len(d[0]) > d[1]]


def batch(items):
    import mlx.core as mx, numpy as np
    n = max(len(t) for t, _ in items); n = 1 + 32 * ((n + 30) // 32); a = np.zeros((len(items), n), np.int32)
    for i, (t, _) in enumerate(items): a[i, :len(t)] = t
    return mx.array(a), mx.array([[at, len(t) - 1] for t, at in items])   # which targets count: from the first token of the answer to its end


def loss_of(model, tokens, spans):
    """Mean surprise per token of the answers, and how many there were."""
    import mlx.core as mx, mlx.nn as nn
    logits, targets = model(tokens[:, :-1]), tokens[:, 1:]; at = mx.arange(1, targets.shape[1] + 1)
    mask = mx.logical_and(at >= spans[:, 0:1], at <= spans[:, 1:]); n = mask.sum(); return (nn.losses.cross_entropy(logits, targets) * mask).astype(mx.float32).sum() / n, n


def order(n, size, seed, step):
    """Which rows step `step` takes. It depends on nothing but these numbers, so a training that goes on takes the same ones as one that was never stopped."""
    import numpy as np
    full = max(1, math.ceil(n / size)); epoch, at = divmod(step, full); p = np.random.RandomState([seed, epoch]).permutation(n); return [int(p[i % n]) for i in range(at * size, at * size + size)]


def opened(job, adapter=None):
    """The model as an answer gets it, with the version it starts from if there is one."""
    import mlx.core as mx, mlxengine
    m = mlxengine.load(job['base'], False, **({'adapter': adapter} if adapter else {})); mx.reset_peak_memory(); return m


def prepared(job):
    """The model with new, empty places to learn in its last layers. The model itself is frozen."""
    import mlx.core as mx
    from mlx.utils import tree_flatten
    from mlx_lm.tuner.utils import linear_to_lora_layers
    r = job['recipe']; mx.random.seed(r['seed']); m = opened(job); model = m.model; model.freeze(); layers = min(r['layers'], len(model.layers)); linear_to_lora_layers(model, layers, dict(rank=r['rank'], scale=r['scale'], dropout=0.0))
    if job.get('from'): A['sealed'](job['from'], job['base']); model.load_weights(str(P(job['from']) / A['WEIGHTS']), strict=False); A['applied'](model, job['from'])
    learn = tree_flatten(model.trainable_parameters()); assert learn and all(k.endswith(('.lora_a', '.lora_b')) for k, _ in learn)
    if r.get('sparing'):
        from mlx_lm.tuner.trainer import grad_checkpoint
        grad_checkpoint(model.layers[0])
    mx.eval(model.parameters()); return m, model, layers, sum(v.size for _, v in learn)


def one(model, items, size):
    """Loss and gradients of these rows, `size` at a time, as if they had been one batch."""
    import mlx.core as mx, mlx.nn as nn
    from mlx.utils import tree_map
    step, total, count, grads = nn.value_and_grad(model, loss_of), 0.0, 0, None
    for i in range(0, len(items), size):
        (loss, n), g = step(model, *batch(items[i:i + size])); mx.eval(loss, n, g); k = n.item(); total += loss.item() * k; count += k
        grads = tree_map(lambda x: x * k, g) if grads is None else tree_map(lambda x, y: x + y * k, grads, g); mx.eval(grads)
    return total / max(1, count), tree_map(lambda x: x / max(1, count), grads), count


def watched(model, data, size):
    """The loss on rows that are never learned from."""
    import mlx.core as mx
    total = count = 0
    for i in range(0, len(data), size): loss, n = loss_of(model, *batch(data[i:i + size])); mx.eval(loss, n); total += loss.item() * n.item(); count += n.item()
    return total / count if count else None


def save_adapter(model, to, layers, r):
    """Both files of an adapter, whole or not at all."""
    import mlx.core as mx
    from mlx.utils import tree_flatten
    to = P(to); tmp = to.with_name(to.name + '.new'); shutil.rmtree(tmp, ignore_errors=True); tmp.mkdir(mode=0o700, parents=True)
    mx.save_safetensors(str(tmp / A['WEIGHTS']), dict(tree_flatten(model.trainable_parameters())))
    (tmp / A['CONFIG']).write_text(json.dumps(dict(fine_tune_type='lora', num_layers=layers, lora_parameters=dict(rank=r['rank'], scale=r['scale'], dropout=0.0)))); return tmp


def settle(tmp, to):
    for f in tmp.iterdir(): durable(f)
    durable(tmp); old = to.with_name(to.name + '.old'); shutil.rmtree(old, ignore_errors=True)
    if to.exists(): os.replace(to, old)
    os.replace(tmp, to); durable(to.parent); shutil.rmtree(old, ignore_errors=True)


def sums(folder, names): return {n: hashlib.sha256((P(folder) / n).read_bytes()).hexdigest() for n in names}


def checkpoint(job, model, opt, step, layers, history, best, seconds):
    """Everything that is needed to go on exactly here: what was learned, the memory of the optimizer and where the training stood."""
    import mlx.core as mx
    from mlx.utils import tree_flatten
    to = P(job['folder']) / 'checkpoint'; tmp = save_adapter(model, to, layers, job['recipe']); mx.save_safetensors(str(tmp / 'optimizer.safetensors'), dict(tree_flatten(opt.state)))
    (tmp / 'state.json').write_text(json.dumps(dict(mark=job['mark'], step=step, history=history, best=best, seconds=seconds, sums=sums(tmp, (A['WEIGHTS'], 'optimizer.safetensors'))))); settle(tmp, to); say(saved=step)


def resumed(job):
    """The last whole checkpoint of exactly this job, or None."""
    for name in ('checkpoint', 'checkpoint.old'):
        at = P(job['folder']) / name
        try: s = json.loads((at / 'state.json').read_text()); ok = s['mark'] == job['mark'] and s['sums'] == sums(at, s['sums'])
        except (OSError, ValueError, KeyError, TypeError): continue
        if ok: return at, s
    return None


def measure(job):
    """One real step with the longest examples. Nothing of it is kept. It says what training takes on this Mac."""
    import mlx.core as mx, mlx.optimizers as optim
    r = job['recipe']; say(status='Loading the model'); m, model, layers, count = prepared(job); tok = m.tokenizer; parts = {s: pairs(tok, rows_of(job['folder'], s)) for s in ('train', 'valid', 'test')}
    use = {s: fitted(v, r['length']) for s, v in parts.items()}; lens = sorted(len(t) for t, _ in parts['train']); out = dict(tokens=sum(len(t) for t, _ in use['train']), learned=sum(len(t) - at for t, at in use['train']), longest=lens[-1], middle=lens[len(lens) // 2], rows={s: len(v) for s, v in use.items()}, left={s: len(v) - len(use[s]) for s, v in parts.items()}, layers=layers, numbers=count, adapter_bytes=count * 4)
    if not use['train']: return say(done=dict(out, why='Every example is longer than %d tokens, so there is nothing to learn from.' % r['length']))
    if stop.is_set(): raise Halt('You stopped it.', 'stopped')
    loaded = mx.get_active_memory(); say(status='Trying one step'); most = sorted(use['train'], key=lambda d: -len(d[0]))[:r['batch']]; opt = optim.Adam(learning_rate=r['rate']); took = []
    for n in range(3):
        began = time.monotonic(); loss, g, _ = one(model, (most * r['gather'])[:max(1, len(most)) * r['gather']], r['batch']); opt.update(model, g); mx.eval(model.parameters(), opt.state); took.append(time.monotonic() - began)
        if stop.is_set(): raise Halt('You stopped it.', 'stopped')
    say(done=dict(out, loss=round(loss, 4), finite=math.isfinite(loss), model_bytes=loaded, peak_bytes=mx.get_peak_memory(), step_seconds=round(min(took[1:]), 3), checkpoint_bytes=count * 12))


def train(job):
    import mlx.core as mx, mlx.optimizers as optim
    from mlx.utils import tree_unflatten
    r, home = job['recipe'], P(job['folder']); say(status='Loading the model'); m, model, layers, count = prepared(job)
    data, watch = (fitted(pairs(m.tokenizer, rows_of(home, s)), r['length']) for s in ('train', 'valid'))
    if not data: raise ValueError('No example is short enough to learn from.')
    opt, step, history, best, had = optim.Adam(learning_rate=r['rate']), 0, [], None, 0.0; opt.init(model.trainable_parameters())
    if got := resumed(job):
        at, s = got; model.load_weights(str(at / A['WEIGHTS']), strict=False); opt.state = tree_unflatten(list(mx.load(str(at / 'optimizer.safetensors')).items())); step, history, best, had = s['step'], s['history'], s['best'], s['seconds']; mx.eval(model.parameters(), opt.state); say(resumed=step)
    began, looked, size, quiet = time.monotonic() - had, 0.0, r['batch'] * r['gather'], 0
    def keep(): checkpoint(job, model, opt, step, layers, history, best, round(time.monotonic() - began, 1))
    def look(name='best'):
        nonlocal best, quiet
        v = watched(model, watch, r['batch'])
        if v is None: return None
        if best is None or v < best['loss']: best, quiet = dict(step=step, loss=v), 0; settle(save_adapter(model, home / name, layers, r), home / name)
        else: quiet += 1
        return v
    if step == 0:
        first = watched(model, watch, r['batch']); best = None; history.append(dict(step=0, loss=None, valid=first)); say(step=0, of=r['steps'], loss=None, valid=first)
    try:
        while step < r['steps']:
            if stop.is_set(): raise Halt('You stopped it.', 'stopped')
            if time.monotonic() - looked > CALM:
                looked, waited = time.monotonic(), 0
                while (now := state_of_mac())[0]:
                    if not now[1] or waited > 300: raise Halt(now[0].replace(', so training waits', '') + ' What was learned is saved.')
                    say(status=now[0]); stop.wait(10); waited += 10
                    if stop.is_set(): raise Halt('You stopped it.', 'stopped')
            loss, g, _ = one(model, [data[i] for i in order(len(data), size, r['seed'], step)], r['batch'])
            if not math.isfinite(loss): raise ValueError('The training got out of hand at step %d: the loss is not a number. Try a lower learning rate.' % (step + 1))
            opt.update(model, g); mx.eval(model.parameters(), opt.state); step += 1; last = step == r['steps']; valid = look() if step % r['look'] == 0 or last else None
            if step % r['tell'] == 0 or last or valid is not None:
                took = time.monotonic() - began; history.append(dict(step=step, loss=round(loss, 4), valid=valid)); say(step=step, of=r['steps'], loss=round(loss, 4), valid=valid, seconds=round(took, 1), left=round(took / step * (r['steps'] - step), 1), peak_bytes=mx.get_peak_memory())
            if step % r['save'] == 0 or last: keep()
            if r['patience'] and quiet >= r['patience']: say(status='The held-back examples got no better, so it ends here'); keep(); break
    except Halt: keep(); raise
    if best is None: settle(save_adapter(model, home / 'best', layers, r), home / 'best'); best = dict(step=step, loss=None)
    got = A['verify'](home / 'best', job['base']); say(done=dict(step=step, best=best, history=history, adapter=got, seconds=round(time.monotonic() - began, 1), peak_bytes=mx.get_peak_memory(), numbers=count))


def judge(job):
    """The held-back examples and the fixed tests, answered through the same way as any message. With an adapter it also shows that it reaches the answers."""
    import mlx.core as mx
    say(status='Loading the model'); m = opened(job, job.get('adapter')); out = dict(rows=[], probes=[], echoes=[]); tests = rows_of(job['folder'], 'test')[:200]
    if job.get('adapter'):
        parts = [x for _, x in m.model.named_modules() if hasattr(x, 'lora_b')]; ids = mx.array([m.ids([dict(role='user', content='Say hello.')])]); on = m.model(ids)[0, -1].astype(mx.float32); had = [x.scale for x in parts]
        for x in parts: x.scale = 0.0
        off = m.model(ids)[0, -1].astype(mx.float32); mx.eval(on, off)
        for x, s in zip(parts, had): x.scale = s
        out['moves'] = round(mx.max(mx.abs(on - off)).item(), 5)
    data = pairs(m.tokenizer, tests); fit = fitted(data, 8192); out['loss'] = watched(m.model, fit, 1)
    for n, row in enumerate(tests):
        if stop.is_set(): raise Halt('You stopped it.', 'stopped')
        say(status='Answering held-back example %d of %d' % (n + 1, len(tests))); began = time.monotonic(); text, count, first = '', 0, None
        for s in m.stream(row[:-1], job['limit'], 0.0, False):
            first = first or time.monotonic() - began; text, count = text + s.text, s.count
        out['rows'].append(dict(said=text.rpartition('</think>')[2].replace('<|im_end|>', '').strip(), tokens=count, seconds=round(time.monotonic() - began, 3), first=round(first or 0, 3)))
    known = runpy.run_path(str(HERE / 'probes.py'))['PROBES']
    for what in ('text', 'structured', 'tools'):
        if stop.is_set(): raise Halt('You stopped it.', 'stopped')
        say(status='Test: ' + what)
        try: v = known[what](m)
        except Exception as e: v = dict(ok=False, why=str(e)[:200])
        out['probes'].append(dict(what=what, ok=v['ok'], why=v.get('why', '')))
    for ask in job.get('asks', []): out['echoes'].append(''.join(s.text for s in m.stream([dict(role='user', content=ask)], 200, 0.0, False)))
    say(done=dict(out, peak_bytes=mx.get_peak_memory()))


def main():
    job = json.loads(sys.stdin.readline())
    def hear():
        for line in sys.stdin:
            if line.strip() == 'stop': stop.set()
        stop.set()   # the app is gone
    threading.Thread(target=hear, daemon=True).start(); signal.signal(signal.SIGTERM, lambda *a: stop.set())
    say(status='Waiting for the model'); gate = open('gpu.lock', 'w')
    while True:
        try: fcntl.flock(gate, fcntl.LOCK_EX | fcntl.LOCK_NB); break
        except BlockingIOError:
            if stop.wait(.2): return say(ended='stopped', why='You stopped it.')
    try:
        if os.environ.get('DENBOX_LAB_CPU') == '1': import mlx.core as mx; mx.set_default_device(mx.cpu)   # tests
        runpy.run_path(str(HERE / 'resources.py'))['admit'](job['who'], job['needs']); {'measure': measure, 'train': train, 'judge': judge}[job['what']](job)
    except Halt as e: say(ended=e.state, why=str(e))
    except Exception as e: say(ended='failed', why=str(e)[:400] if isinstance(e, (ValueError, RuntimeError)) else 'It stopped because of a fault: %s.' % type(e).__name__)


if __name__ == '__main__': main()

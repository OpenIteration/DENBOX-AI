"""Adapters: small sets of numbers beside a model that change how it answers (LoRA). The model itself is never changed. This file says whether an adapter is whole and belongs to
exactly this model, before anything is loaded, and once more afterwards. Only two files are ever read: adapter_config.json, of which a few numbers are taken, and
adapters.safetensors, which can hold nothing but numbers. A script, a pickle or a path in either is not used."""
import hashlib, json, os, pathlib, re, runpy, struct
P = pathlib.Path
DOCTOR = runpy.run_path(str(P(__file__).resolve().with_name('doctor.py')))
CONFIG, WEIGHTS, SEAL = 'adapter_config.json', 'adapters.safetensors', 'version.json'
NAME = re.compile(r'(model\.layers\.(\d{1,4})\.([A-Za-z_][\w.]{0,80}))\.(lora_a|lora_b)')
KINDS = ('F32', 'F16', 'BF16'); MOST = 2 * 2**30   # bytes of an adapter
SMALL = 32 * 2**20


class Bad(ValueError):
    """The adapter cannot be used. The text is for the owner."""


def files(folder):
    """The files of a model that count for an answer: everything but hidden ones and descriptions."""
    return sorted((p for p in P(folder).iterdir() if p.is_file() and not p.name.startswith('.') and p.suffix in ('.safetensors', '.json', '.jinja', '.model', '.txt', '.tiktoken')), key=lambda p: p.name)


def quick(folder):
    """A mark of a model in a moment: small files whole, of each file with weights its size, its table of contents and 256 pieces spread over the numbers. Another model gives another
    mark, also one of the same shape (a fine-tune). A few numbers changed between two pieces do not: whole() finds that."""
    h = hashlib.sha256()
    for p in files(folder):
        n = p.stat().st_size; own = hashlib.sha256()
        with open(p, 'rb') as f:
            if n <= SMALL and p.suffix != '.safetensors': own.update(f.read())
            else:
                raw = f.read(8); own.update(raw)
                if len(raw) == 8: own.update(f.read(min(struct.unpack('<Q', raw)[0], DOCTOR['MAX_ST_HEADER'])))
                start = f.tell(); room = max(0, n - start)
                for i in range(256): f.seek(start + room * i // 256); own.update(f.read(1024))
        h.update(('%s %d ' % (p.name, n)).encode() + own.digest())
    return h.hexdigest()


def whole(folder):
    """The same with every byte of the weights."""
    h = hashlib.sha256()
    for p in files(folder):
        with open(p, 'rb') as f: h.update(p.name.encode() + b' ' + hashlib.file_digest(f, 'sha256').digest())
    return h.hexdigest()


def words(folder):
    """A mark of the tokenizer and the chat template alone."""
    h = hashlib.sha256()
    for p in files(folder):
        if 'token' in p.name or 'template' in p.name or p.name in ('vocab.json', 'merges.txt'): h.update(p.name.encode() + b' ' + hashlib.sha256(p.read_bytes()).digest())
    return h.hexdigest()


def settings(folder):
    """The few numbers of adapter_config.json, checked. Everything else in it is ignored."""
    v, bad = DOCTOR['_read_json'](P(folder) / CONFIG, 2**20)
    if bad or not isinstance(v, dict): raise Bad('The file %s %s.' % (CONFIG, bad or 'is not a table of settings'))
    if v.get('peft_type') or 'target_modules' in v: raise Bad('This adapter is written for another program (PEFT). DENBOX AI reads adapters of mlx-lm only and does not convert them.')
    if v.get('fine_tune_type', 'lora') != 'lora': raise Bad('This is not a LoRA adapter (“%s”). Only that kind is supported.' % DOCTOR['_safe'](v.get('fine_tune_type'), 20))
    p, n = v.get('lora_parameters'), v.get('num_layers')
    if not isinstance(p, dict) or type(n) is not int or not (1 <= n <= 1000 or n == -1): raise Bad('The settings of this adapter do not say which layers it changes.')
    r, s, d, keys = p.get('rank'), p.get('scale'), p.get('dropout', 0.0), p.get('keys')
    if type(r) is not int or not 1 <= r <= 256: raise Bad('The rank of this adapter is missing or not possible.')
    if type(s) not in (int, float) or not 0 < s <= 1000: raise Bad('The scale of this adapter is missing or not possible. In mlx-lm it is called “scale”, not “alpha”.')
    if type(d) not in (int, float) or not 0 <= d < 1: raise Bad('The dropout of this adapter is not possible.')
    if keys is not None and (not isinstance(keys, list) or not 1 <= len(keys) <= 64 or not all(isinstance(k, str) and re.fullmatch(r'[A-Za-z_][\w.]{0,80}', k) for k in keys)): raise Bad('The list of parts that this adapter changes is not possible.')
    return dict(num_layers=n, rank=r, scale=float(s), dropout=float(d), keys=keys)


def plain(folder):
    """Both files are there as ordinary files in this folder."""
    for n in (CONFIG, WEIGHTS):
        p = P(folder) / n
        if p.is_symlink() or not p.is_file(): raise Bad('The file %s is missing or is only a link.' % n)
    if (P(folder) / WEIGHTS).stat().st_size > MOST: raise Bad('This adapter is larger than DENBOX AI takes (2 GB).')


def finite(path, table):
    """Every number is a number, and lora_b is not nothing but zeros (then the adapter changes no answer)."""
    import numpy as np
    n = struct.unpack('<Q', open(path, 'rb').read(8))[0]; some = False
    data = np.memmap(path, dtype=np.uint8, mode='r', offset=8 + n)
    for name, (kind, shape, a, b) in table.items():
        raw = data[a:b]
        if kind == 'BF16': v = raw.view('<u2') if a % 2 == 0 else np.frombuffer(raw.tobytes(), '<u2'); bad = ((v & 0x7F80) == 0x7F80).any(); live = (v & 0x7FFF).any()
        else: v = np.frombuffer(raw.tobytes(), '<f4' if kind == 'F32' else '<f2'); bad = not np.isfinite(v).all(); live = v.any()
        if bad: raise Bad('This adapter holds values that are not numbers (%s).' % DOCTOR['_safe'](name))
        if name.endswith('.lora_b') and live: some = True
    if not some: raise Bad('This adapter is empty: it would not change a single answer.')


def shapes(base):
    """(in, out) of each part of the model that an adapter can change, by name."""
    cfg = DOCTOR['_read_json'](P(base) / 'config.json')[0]; cfg = cfg if isinstance(cfg, dict) else {}; pack = cfg.get('quantization') if isinstance(cfg.get('quantization'), dict) else {}; out = {}
    for p in files(base):
        if p.suffix != '.safetensors': continue
        table, _, bad = DOCTOR['safetensors_header'](p)
        if bad: raise Bad('The model %s.' % bad)
        for name, (kind, shape, _, _) in table.items():
            if name.endswith('.weight') and len(shape) == 2:
                part = name[:-7]; own = pack.get(part) if isinstance(pack.get(part), dict) else pack; bits = own.get('bits')
                out[part] = (shape[1] * 32 // bits if kind == 'U32' and type(bits) is int and bits else shape[1], shape[0])
    return out, cfg.get('num_hidden_layers')


def verify(folder, base, numbers=True):
    """Whether this adapter is whole and fits this model. Returns what it is. Raises Bad."""
    plain(folder); s = settings(folder); table, _, bad = DOCTOR['safetensors_header'](P(folder) / WEIGHTS)
    if bad: raise Bad('The file %s %s.' % (WEIGHTS, bad))
    if not table: raise Bad('This adapter holds nothing.')
    have, layers = shapes(base); parts = {}
    if type(layers) is not int: raise Bad('The model does not say how many layers it has, so the adapter cannot be compared with it.')
    for name, (kind, shape, _, _) in table.items():
        m = NAME.fullmatch(name)
        if not m: raise Bad('This adapter changes something that is no layer of a text model (%s).' % DOCTOR['_safe'](name))
        if kind not in KINDS or len(shape) != 2: raise Bad('The numbers of %s have a form that is not used here.' % DOCTOR['_safe'](name))
        parts.setdefault(m[1], {})[m[4]] = shape
    first = layers - s['num_layers'] if s['num_layers'] != -1 else 0; first = max(0, first); seen = {}
    for part, v in parts.items():
        if set(v) != {'lora_a', 'lora_b'}: raise Bad('One half of %s is missing, so this adapter is not whole.' % part)
        if part not in have: raise Bad('This adapter was made for another model: this one has no part named %s.' % part)
        into, out = have[part]
        if v['lora_a'] != [into, s['rank']] or v['lora_b'] != [s['rank'], out]: raise Bad('This adapter was made for another model: the size of %s does not fit.' % part)
        _, _, n, key = re.match(r'(model)\.(layers)\.(\d+)\.(.+)', part).groups()
        if int(n) < first: raise Bad('This adapter changes layer %s, which its own settings leave out.' % n)
        seen.setdefault(int(n), set()).add(key)
    want = set(s['keys']) if s['keys'] else set().union(*seen.values())
    for n in range(first, layers):
        if lost := {k for k in want if 'model.layers.%d.%s' % (n, k) in have} - seen.get(n, set()): raise Bad('This adapter is not whole: layer %d has no %s.' % (n, sorted(lost)[0]))
    if numbers: finite(P(folder) / WEIGHTS, table)
    return dict(s, parts=len(parts), layers=len(seen), numbers=sum(a[0] * a[1] + b[0] * b[1] for a, b in ((v['lora_a'], v['lora_b']) for v in parts.values())), bytes=(P(folder) / WEIGHTS).stat().st_size, sha256=hashlib.sha256((P(folder) / WEIGHTS).read_bytes()).hexdigest())


def sealed(folder, base):
    """Right before every load: the version is the one that was tested, and the model is the one it was made for."""
    try: v = json.loads((P(folder) / SEAL).read_text())
    except (OSError, ValueError, RecursionError): raise Bad('The record of this personal version is missing or damaged, so it was not loaded. Choose another model in Preferences, Models.')
    if quick(base) != v.get('base', {}).get('quick'): raise Bad('The model under this personal version is another one now, so nothing was loaded. Choose the version before it in Model Lab.')
    got = verify(folder, base)
    if json.loads(json.dumps(got)) != v.get('adapter'): raise Bad('The adapter of this personal version was changed since it was tested, so nothing was loaded. Choose the version before it in Model Lab.')
    return v


def applied(model, folder):
    """After the load: every number of the adapter is in the model. mlx-lm leaves out without a word what finds no place."""
    import mlx.core as mx
    from mlx.utils import tree_flatten
    there = dict(tree_flatten(model.parameters())); mine = mx.load(str(P(folder) / WEIGHTS))
    lost = [k for k, v in mine.items() if k not in there or there[k].shape != v.shape or not mx.array_equal(there[k], v.astype(there[k].dtype)).item()]
    extra = [k for k in there if k.endswith(('.lora_a', '.lora_b')) and k not in mine]
    if lost or extra: raise Bad('The adapter was not taken in completely (%d parts are missing), so the model was not used.' % len(lost + extra))
    return len(mine)

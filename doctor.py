"""Compatibility doctor (DNA V6: VIS-02, VIS-14, FLEX-01/02/04). Looks at a model folder on this Mac and says, in one report,
everything that stands between it and a working model in DENBOX AI, each with a stable code and what to do about it.

It only reads. Nothing from the folder is imported, executed, converted or sent anywhere: not Python files, not the model
card's commands, not a chat template. Every read is bounded (header sizes, counts, string lengths, number of files), so a
damaged or hostile file gives a finding instead of a crash or a huge allocation. The report names files only relative to the
folder and the folder only by its name, so it can be saved and shared without private paths or config values.
"""
import datetime, json, os, pathlib, re, struct

SCHEMA = 1
MAX_FILES = 20000                 # files looked at in one folder
MAX_JSON = 64 * 2**20             # config, index and tokenizer files read whole only up to this size
MAX_ST_HEADER = 100 * 2**20       # safetensors JSON header
MAX_CARD = 256 * 1024             # model card text read for its license line
GGUF_MAX_KV = 65536
GGUF_MAX_TENSORS = 1 << 24
GGUF_MAX_STRING = 16 * 2**20
GGUF_MAX_HEADER = 512 * 2**20     # bytes of GGUF metadata walked before giving up

ST_DTYPES = {'BOOL': 1, 'U8': 1, 'I8': 1, 'F8_E4M3': 1, 'F8_E5M2': 1, 'F8_E8M0': 1, 'U16': 2, 'I16': 2, 'F16': 2, 'BF16': 2,
             'U32': 4, 'I32': 4, 'F32': 4, 'U64': 8, 'I64': 8, 'F64': 8}
TOKENIZERS = ('tokenizer.json', 'tokenizer.model', 'tiktoken.model', 'spiece.model', 'vocab.txt')
PROCESSORS = ('preprocessor_config.json', 'processor_config.json', 'image_processor_config.json')
TEMPLATES = ('chat_template.jinja', 'chat_template.json')
PICKLES = ('.bin', '.pt', '.pth', '.pkl', '.ckpt')
SHARD = re.compile(r'^(.*)-(\d{5})-of-(\d{5})\.safetensors$')
SHELL = re.compile(r'(?m)^\s*(\$ |pip3? install|python3? |bash |sh |curl |wget |git clone|chmod |sudo )')

# What each code means for the owner, and what to do. The text is fixed here; findings only add names and numbers.
ACTIONS = {
    'WEIGHTS_MISPLACED': 'Choose the folder that holds model.safetensors (or model-00001-of-…) directly. Adapter-only folders and weights in subfolders are not loaded.',
    'FOLDER_UNREADABLE': 'Choose the model folder itself (the one holding config.json), and check that it can be opened in Finder.',
    'FORMAT_UNKNOWN': 'Choose a folder with an MLX model in safetensors format. Hugging Face lists many under mlx-community.',
    'UNSAFE_FORMAT': 'Use a safetensors version of this model. Pickle files can run code when loaded, so DENBOX AI never loads them.',
    'ENGINE_MISSING': 'Look for an MLX version of the same model in Preferences, Models (search its name). DENBOX AI has no engine for this format.',
    'CONFIG_INVALID': 'Download the model again: its config.json is damaged or missing.',
    'ARCH_UNRECOGNIZED': 'This architecture is not in the built-in MLX runtime. A later DENBOX AI with a newer runtime may add it; until then choose a model of a supported family.',
    'LIBRARY_LEFT_OUT': 'Choose another model, for example one of those that Preferences, Models recommends.',
    'CUSTOM_CODE': 'Choose a version that works without the publisher\'s own Python code. DENBOX AI never runs code that comes with a model.',
    'INTEGRITY_FAILED': 'Download the damaged file again. If it keeps failing, the files on Hugging Face may be incomplete.',
    'COMPANION_MISSING': 'Download the missing file(s) from the same model page and put them in this folder.',
    'TOKENIZER_MISMATCH': 'Check that the tokenizer files belong to this exact model; answers may not stop where they should.',
    'TEMPLATE_MISSING': 'Answers may be badly formatted. Prefer a version whose tokenizer_config.json has a chat_template.',
    'VISION_INCOMPLETE': 'Pictures stay off for this model. Add the picture processor file from the same model page to use them.',
    'MEMORY_ADMISSION_DENIED': 'Choose a smaller or more compressed version (for example 4-bit) of this model.',
    'LICENSE_UNKNOWN': 'Read the model page for its license before sharing anything you make with it. DENBOX AI does not decide this for you.',
    'CARD_COMMANDS': 'Nothing to do: DENBOX AI shows the model card as text and never runs commands written in it.',
    'CODE_IGNORED': 'Nothing to do: DENBOX AI never runs code that comes with a model.',
    'PICKLE_IGNORED': 'Nothing to do: the safetensors files are used and the pickle files are never opened.',
    'TOO_MANY_FILES': 'Choose the model folder itself rather than a folder that holds many models.',
}


def _f(code, level, text, **extra):
    return dict(code=code, level=level, text=text, action=ACTIONS[code], **extra)


def _safe(s, n=80):
    """A short printable version of a name taken from a file, so a report never carries control characters or huge strings."""
    s = ''.join(ch for ch in str(s) if ch.isprintable())
    return s if len(s) <= n else s[:n] + '…'


def own_code(folder):
    """[(file, what)] for every settings file of a model that asks for Python code: `model_file` (the MLX libraries run that file as the
    model, mlx-vlm without asking) or `auto_map` (classes for the transformers library), also nested. Word lists are left out by name."""
    folder, out = pathlib.Path(folder), []
    for p in sorted({*folder.glob('*.json'), *folder.glob('*/*.json')}):
        if p.name in ('tokenizer.json', 'vocab.json') or p.name.endswith('.index.json'): continue
        try:
            if p.stat().st_size > MAX_JSON: out.append((str(p.relative_to(folder)), 'too large')); continue
            left = [json.loads(p.read_bytes())]
        except (OSError, ValueError, RecursionError): continue   # what cannot be read here, the libraries cannot read either
        while left:
            v = left.pop()
            if isinstance(v, dict):
                left += v.values()
                for k in ('model_file', 'auto_map'):
                    if v.get(k) and isinstance(v[k], str if k == 'model_file' else (dict, list, str)): out.append((str(p.relative_to(folder)), v[k] if k == 'model_file' else dict(auto_map=v[k])))
            elif isinstance(v, list): left += v
    return out


def left_out(cfg, folder=None):
    """A sentence if this model needs something the app does not contain since 0.16.3 because of its licence (docs/DEPENDENCIES.md), else None. Janus and DeepSeek-VL
    (multi_modality) cannot load without OpenCV. MiniCPM-OCR needs it for every picture, but only if its settings ask to measure small writing, which they do not as published."""
    if not isinstance(cfg, dict): return None
    kind, text = str(cfg.get('model_type') or '').lower(), lambda v: v if isinstance(v, str) else ''; auto = cfg.get('auto_map'); archs = cfg.get('architectures')
    if kind in ('d1', 'd1_omni', 'd1_lfm3_vl', 'd1_lfm3_omni', 'sapiens2', 'tipsv2_dpt') or kind in ('lfm2_vl', 'lfm3_vl', 'lfm3_omni') and ('D1Model' in (archs if isinstance(archs, list) else ()) or text(auto.get('AutoModel') if isinstance(auto, dict) else '').endswith('D1Model')):
        return 'Models of type %s need program parts which DENBOX AI does not contain.' % (kind.removeprefix('d1_') + ' (D1)' if 'lfm' in kind else kind)
    needs = kind == 'multi_modality'
    for name in ('preprocessor_config.json', 'processor_config.json') if kind == 'minicpm_ocr' and folder is not None else ():
        v = _read_json(pathlib.Path(folder) / name)[0]; needs |= isinstance(v, dict) and any(isinstance(d, dict) and bool(d.get('adaptive_small_image_upsize')) for d in (v, v.get('image_processor')))
    return 'Models of type %s need the picture library OpenCV%s, which DENBOX AI does not contain.' % (kind, '' if kind == 'multi_modality' else ' with the settings in this folder') if needs else None


def safe_to_load(folder):
    """Right before every load, also of models added earlier: raises RuntimeError, which every worker shows, if code from the folder could run. An auto_map whose file is not
    there, and is not named in another repository (--), starts nothing: such models worked before and still do."""
    folder = pathlib.Path(folder)
    def there(v):
        if isinstance(v, (dict, list)): return any(map(there, v.values() if isinstance(v, dict) else v))
        return isinstance(v, str) and ('--' in v or (folder / (v.rsplit('.', 1)[0] + '.py')).exists())
    for name, what in own_code(folder):
        if not isinstance(what, dict) or there(what['auto_map']):
            raise RuntimeError('This model asks to run its own program code (%s). DENBOX AI never does that. Choose another model in Preferences, Models, and remove this one there.' % _safe(name, 40))
    why = left_out(_read_json(folder / 'config.json')[0], folder)
    if why: raise RuntimeError(why + ' Choose another model in Preferences, Models, and remove this one there.')


def _read_json(p, limit=MAX_JSON):
    """(value, problem). Never raises."""
    try:
        size = p.stat().st_size
        if size > limit: return None, 'is %d MB, more than DENBOX AI reads' % (size >> 20)
        with open(p, 'rb') as r: return json.loads(r.read(limit)), None
    except (OSError, ValueError, UnicodeDecodeError, RecursionError) as e:
        return None, 'is not valid JSON' if not isinstance(e, OSError) else 'cannot be read'


def safetensors_header(p):
    """(tensors {name: (dtype, shape, start, end)}, data_bytes, problem). Checks every tensor: a known dtype, a shape of
    non-negative whole numbers, offsets that fit its shape exactly, inside the file, without overlapping another tensor."""
    try:
        size = p.stat().st_size
        with open(p, 'rb') as r:
            raw = r.read(8)
            if len(raw) < 8: return None, 0, 'is shorter than a safetensors header'
            n = struct.unpack('<Q', raw)[0]
            if n == 0 or n > min(size - 8, MAX_ST_HEADER): return None, 0, 'has a header length (%d bytes) that does not fit the file' % n
            header = json.loads(r.read(n))
    except (OSError, ValueError, UnicodeDecodeError, RecursionError):
        return None, 0, 'has a damaged header'
    if not isinstance(header, dict): return None, 0, 'has a header that is not a table of tensors'
    data = size - 8 - n
    out, spans = {}, []
    for name, t in header.items():
        if name == '__metadata__': continue
        if not isinstance(t, dict): return None, data, 'describes tensor %s badly' % _safe(name)
        dt, shape, off = t.get('dtype'), t.get('shape'), t.get('data_offsets')
        if dt not in ST_DTYPES: return None, data, 'uses an unknown number type %s for %s' % (_safe(dt, 20), _safe(name))
        if not isinstance(shape, list) or len(shape) > 16 or any(type(d) is not int or d < 0 for d in shape):
            return None, data, 'has an invalid shape for %s' % _safe(name)
        if not (isinstance(off, list) and len(off) == 2 and all(type(o) is int for o in off) and 0 <= off[0] <= off[1]):
            return None, data, 'has invalid offsets for %s' % _safe(name)
        count = 1
        for d in shape: count *= d
        need = count * ST_DTYPES[dt]
        if need >= 2**63 or off[1] >= 2**63: return None, data, 'claims a size for %s that overflows 64-bit arithmetic' % _safe(name)
        if off[1] - off[0] != need: return None, data, 'gives %s %d bytes where its shape needs %d' % (_safe(name), off[1] - off[0], need)
        if off[1] > data: return None, data, 'places %s beyond the end of the file' % _safe(name)
        out[name] = (dt, shape, off[0], off[1]); spans.append((off[0], off[1], name))
    spans.sort()
    for (a0, a1, an), (b0, b1, bn) in zip(spans, spans[1:]):
        if b0 < a1: return None, data, 'has tensors %s and %s overlapping' % (_safe(an), _safe(bn))
    end = spans[-1][1] if spans else 0
    if end != data: return None, data, 'is %s: %d bytes of tensor data expected, %d present' % ('truncated' if end > data else 'padded', end, data)
    return out, data, None


class _Reader:
    """Bounded little-endian reader over an open file, for GGUF."""
    def __init__(self, r, size): self.r, self.size, self.pos = r, size, 0
    def take(self, n):
        if n < 0 or self.pos + n > self.size or self.pos + n > GGUF_MAX_HEADER: raise ValueError('runs past the end of the file')
        b = self.r.read(n); self.pos += n
        if len(b) != n: raise ValueError('runs past the end of the file')
        return b
    def skip(self, n):
        if n < 0 or self.pos + n > self.size: raise ValueError('runs past the end of the file')
        self.r.seek(n, 1); self.pos += n
    def u32(self): return struct.unpack('<I', self.take(4))[0]
    def u64(self): return struct.unpack('<Q', self.take(8))[0]
    def string(self, keep=True):
        n = self.u64()
        if n > GGUF_MAX_STRING: raise ValueError('holds a %d-byte string' % n)
        if not keep: self.skip(n); return None
        return self.take(n).decode('utf-8', 'replace')


_GGUF_FIXED = {0: 1, 1: 1, 2: 2, 3: 2, 4: 4, 5: 4, 6: 4, 7: 1, 10: 8, 11: 8, 12: 8}
_GGUF_FORMAT = {0: '<B', 1: '<b', 2: '<H', 3: '<h', 4: '<I', 5: '<i', 6: '<f', 7: '<?', 10: '<Q', 11: '<q', 12: '<d'}


def _gguf_value(rd, t, keep):
    if t in _GGUF_FIXED:
        b = rd.take(_GGUF_FIXED[t])
        return struct.unpack(_GGUF_FORMAT[t], b)[0] if keep else None
    if t == 8: return rd.string(keep)
    if t == 9:
        inner, n = rd.u32(), rd.u64()
        if inner == 9: raise ValueError('nests arrays, which GGUF metadata does not use')
        if inner in _GGUF_FIXED:
            if n * _GGUF_FIXED[inner] > rd.size - rd.pos: raise ValueError('declares an array larger than the file')
            rd.skip(n * _GGUF_FIXED[inner]); return n
        if inner != 8: raise ValueError('uses an unknown value type %d' % inner)
        if n > rd.size - rd.pos: raise ValueError('declares an array larger than the file')
        for _ in range(n): rd.string(False)
        return n
    raise ValueError('uses an unknown value type %d' % t)


def gguf_header(p):
    """(facts, problem). Reads the GGUF header: version, counts, the metadata it needs, and each tensor's place, all bounded."""
    try:
        size = p.stat().st_size
        with open(p, 'rb') as r:
            rd = _Reader(r, size)
            if rd.take(4) != b'GGUF': return None, 'does not start with the GGUF signature'
            version = rd.u32()
            if version not in (2, 3): return None, 'uses GGUF version %d, which is not known' % version
            tensors, kvs = rd.u64(), rd.u64()
            # every tensor entry takes at least 8+1+4+8+4+8 bytes and every key at least 8+1+4+1
            if tensors > GGUF_MAX_TENSORS or tensors * 33 > size: return None, 'claims %d tensors, more than a %d-byte file can hold' % (tensors, size)
            if kvs > GGUF_MAX_KV or kvs * 14 > size: return None, 'claims %d metadata entries, more than the file can hold' % kvs
            keep = {'general.architecture', 'general.name', 'general.license', 'general.alignment', 'tokenizer.ggml.model', 'tokenizer.chat_template'}
            meta = {}
            for _ in range(kvs):
                k = rd.string(); t = rd.u32()
                v = _gguf_value(rd, t, k in keep and k != 'tokenizer.chat_template')
                if k in keep: meta[k] = True if k == 'tokenizer.chat_template' else v
            align = meta.get('general.alignment') or 32
            if not isinstance(align, int) or align <= 0 or align & (align - 1): return None, 'declares an invalid alignment'
            offsets = []
            for _ in range(tensors):
                rd.string(False); dims = rd.u32()
                if dims > 8: return None, 'gives a tensor %d dimensions' % dims
                for _ in range(dims): rd.u64()
                rd.u32(); offsets.append(rd.u64())
            start = -(-rd.pos // align) * align
            if any(o >= 2**63 or start + o > size for o in offsets): return None, 'places a tensor beyond the end of the file'
    except ValueError as e:
        return None, str(e)
    except OSError:
        return None, 'cannot be read'
    return dict(version=version, tensors=tensors, architecture=meta.get('general.architecture'), name=meta.get('general.name'),
                license=meta.get('general.license'), tokenizer=meta.get('tokenizer.ggml.model'),
                template=bool(meta.get('tokenizer.chat_template'))), None


def _license(card):
    m = re.match(r'---\s*\n(.*?)\n---', card, re.S)
    if m:
        k = re.search(r'(?m)^license:\s*["\']?([A-Za-z0-9._+-]{1,60})', m.group(1))
        if k: return k.group(1)
    return None


def _eos_ids(cfg, gen):
    ids = set()
    for src in (cfg, (cfg.get('text_config') if isinstance(cfg.get('text_config'), dict) else {}), gen):
        v = src.get('eos_token_id') if isinstance(src, dict) else None
        for i in (v if isinstance(v, list) else [v]):
            if type(i) is int: ids.add(i)
    return ids


def inspect(folder, supported=None, memory_gb=None):
    """The report for one folder. supported: {'lm': [...], 'vlm': [...]} model types the built-in runtime loads, or None
    if that is not known. memory_gb: this Mac's memory. Returns a plain dict that can be saved as JSON."""
    folder = pathlib.Path(folder)
    findings, facts = [], dict(format=None, architecture=None, kind=None, weights_bytes=0, files=0, quantization=None, license=None)
    caps = {}
    report = dict(schema=SCHEMA, scope='built-in MLX runtime of DENBOX AI on this Mac', folder=_safe(folder.name, 120), checked=datetime.datetime.now().astimezone().isoformat(timespec='seconds'),
                  facts=facts, capabilities=caps, findings=findings)

    def finish():
        blockers = [f for f in findings if f['level'] == 'blocker']
        report['verdict'] = 'blocked' if blockers else 'attention' if any(f['level'] == 'warning' for f in findings) else 'passed'
        order = dict(blocker=0, warning=1, note=2)
        findings.sort(key=lambda f: order[f['level']])
        return report

    try:
        if not folder.is_dir(): raise OSError
        names = []
        for root, dirs, files in os.walk(folder):
            dirs[:] = [d for d in dirs if not d.startswith('.')]
            for f in files:
                if not f.startswith('.'): names.append(str(pathlib.Path(root, f).relative_to(folder)))
                if len(names) > MAX_FILES: break
            if len(names) > MAX_FILES: break
    except (OSError, ValueError):
        findings.append(_f('FOLDER_UNREADABLE', 'blocker', 'The folder could not be opened.'))
        return finish()
    if len(names) > MAX_FILES:
        findings.append(_f('TOO_MANY_FILES', 'blocker', 'The folder holds more than %d files.' % MAX_FILES))
        return finish()
    facts['files'] = len(names)
    top = {n for n in names if '/' not in n}
    lower = {n.lower(): n for n in names}

    card = ''
    for c in ('README.md', 'readme.md', 'MODEL_CARD.md'):
        if c in top:
            try:
                with open(folder / c, 'rb') as r: card = r.read(MAX_CARD).decode('utf-8', 'replace')
            except OSError: pass
            break
    if card and SHELL.search(card):
        findings.append(_f('CARD_COMMANDS', 'note', 'The model card contains commands to run. They were treated as text.'))
    facts['license'] = _safe(_license(card), 60) if _license(card) else None

    st = sorted(n for n in names if n.endswith('.safetensors'))
    gg = sorted(n for n in names if n.lower().endswith('.gguf'))
    pk = sorted(n for n in names if n.lower().endswith(PICKLES))

    # ---- GGUF: inspected so the report can name the model, but there is no engine for it here ----
    if gg and not st:
        facts['format'] = 'GGUF'
        for n in gg[:8]:
            g, bad = gguf_header(folder / n)
            if bad: findings.append(_f('INTEGRITY_FAILED', 'blocker', '%s %s.' % (n, bad), file=n)); continue
            facts['architecture'] = facts['architecture'] or (_safe(g['architecture'], 60) if g['architecture'] else None)
            facts['license'] = facts['license'] or (_safe(g['license'], 60) if isinstance(g['license'], str) else None)
            facts['weights_bytes'] += (folder / n).stat().st_size
        arch = facts['architecture']
        findings.append(_f('ENGINE_MISSING', 'blocker', 'This is a GGUF model%s. GGUF needs a llama.cpp-type engine, which DENBOX AI does not include.'
                           % (' (architecture %s)' % arch if arch else '')))
        caps['text'] = dict(status='unsupported', why='No engine for GGUF in DENBOX AI.')
        if not facts['license']: findings.append(_f('LICENSE_UNKNOWN', 'note', 'No license is stated in the files.'))
        return finish()

    if not st:
        facts['format'] = 'pickle' if pk else None
        if pk: findings.append(_f('UNSAFE_FORMAT', 'blocker', 'Only pickle-based weights (%s). They can run code when loaded.' % ', '.join(pk[:3])))
        else: findings.append(_f('FORMAT_UNKNOWN', 'blocker', 'No model weights in a format DENBOX AI reads (safetensors).'))
        caps['text'] = dict(status='unsupported', why='No readable weights.')
        return finish()
    facts['format'] = 'safetensors'
    if pk: findings.append(_f('PICKLE_IGNORED', 'note', 'Pickle files are present as well (%s) and will not be opened.' % ', '.join(pk[:3])))

    # ---- config.json: the architecture key and what the model says about itself ----
    cfg, bad = _read_json(folder / 'config.json') if 'config.json' in top else (None, 'is missing')
    if not isinstance(cfg, dict):
        findings.append(_f('CONFIG_INVALID', 'blocker', 'config.json %s.' % (bad or 'does not hold a table of settings')))
        cfg = {}
    mt = cfg.get('model_type')
    archs = cfg.get('architectures') if isinstance(cfg.get('architectures'), list) else []
    facts['architecture'] = _safe(mt, 60) if isinstance(mt, str) and mt.strip() else None
    vision = isinstance(cfg.get('vision_config'), dict)
    facts['kind'] = 'vision' if vision else 'text'
    q = cfg.get('quantization') if isinstance(cfg.get('quantization'), dict) else cfg.get('quantization_config') if isinstance(cfg.get('quantization_config'), dict) else None
    if q: facts['quantization'] = {k: q[k] for k in ('bits', 'group_size', 'mode') if type(q.get(k)) in (int, str)}
    why = left_out(cfg, folder)
    if why: findings.append(_f('LIBRARY_LEFT_OUT', 'blocker', why))
    elif cfg and not facts['architecture']:
        findings.append(_f('ARCH_UNRECOGNIZED', 'blocker', 'config.json does not name a model type%s.'
                           % (' (it lists %s)' % ', '.join(_safe(a, 40) for a in archs[:3]) if archs else '')))
    elif facts['architecture'] and supported is not None:
        known = set(supported.get('vlm' if vision else 'lm') or ()) | (set() if vision else set(supported.get('vlm') or ()))
        if mt not in known:
            findings.append(_f('ARCH_UNRECOGNIZED', 'blocker', 'Model type "%s" is not supported by the built-in MLX runtime%s.'
                               % (facts['architecture'], ' as a picture model' if vision else ''), key=facts['architecture']))
    py = sorted(n for n in names if n.endswith('.py'))
    asks = sorted({n for n, _ in own_code(folder)})
    if asks:
        findings.append(_f('CUSTOM_CODE', 'blocker', '%s ask%s for the publisher\'s own Python code%s, which the built-in runtime does not run.'
                           % (' and '.join(asks), 's' if len(asks) == 1 else '', ' (%s)' % ', '.join(py[:3]) if py else '')))
    elif py:
        findings.append(_f('CODE_IGNORED', 'note', 'Python files are present (%s). Nothing asks for them and they will not be run.' % ', '.join(py[:3])))

    # ---- weights: where the runtime reads them (the top of the folder: model*.safetensors, or any for picture models) ----
    usable = [n for n in st if '/' not in n and (vision or n.startswith('model'))]
    if not usable:
        findings.append(_f('WEIGHTS_MISPLACED', 'blocker', 'Its safetensors files are not where the built-in runtime looks for model weights (found: %s).'
                           % ', '.join(_safe(n, 60) for n in st[:3])))
    # ---- weights: every header checked; shards complete; the index agrees with the files ----
    headers = {}
    for n in st:
        t, data, bad = safetensors_header(folder / n)
        if bad: findings.append(_f('INTEGRITY_FAILED', 'blocker', '%s %s.' % (n, bad), file=n)); continue
        headers[n] = t; facts['weights_bytes'] += data
    sets = {}
    for n in st:
        m = SHARD.match(pathlib.Path(n).name)
        if m: sets.setdefault((str(pathlib.Path(n).parent), m.group(1), int(m.group(3))), set()).add(int(m.group(2)))
    named = set()                         # missing files already reported, so the index check does not repeat them
    for (parent, stem, total), got in sets.items():
        missing = ['%s-%05d-of-%05d.safetensors' % (stem, i, total) for i in range(1, total + 1) if i not in got]
        if missing:
            missing = [str(pathlib.Path(parent, m)) if parent != '.' else m for m in missing]; named.update(missing)
            findings.append(_f('COMPANION_MISSING', 'blocker', '%d of %d weight shards missing: %s.'
                               % (len(missing), total, ', '.join(_safe(m) for m in missing[:4]) + ('…' if len(missing) > 4 else ''))))
    for idx in sorted(n for n in names if n.endswith('.safetensors.index.json')):
        j, bad = _read_json(folder / idx)
        wm = j.get('weight_map') if isinstance(j, dict) else None
        if not isinstance(wm, dict):
            findings.append(_f('INTEGRITY_FAILED', 'blocker', '%s %s.' % (idx, bad or 'has no weight map'), file=idx)); continue
        base = pathlib.Path(idx).parent
        files = {str(base / v) if str(base) != '.' else v for v in wm.values() if isinstance(v, str)}
        absent = sorted(f for f in files if f not in names and f not in named)
        if absent:
            findings.append(_f('COMPANION_MISSING', 'blocker', '%s lists %d weight file%s that %s not in the folder: %s.'
                               % (idx, len(absent), 's' if len(absent) > 1 else '', 'are' if len(absent) > 1 else 'is', ', '.join(absent[:4]) + ('…' if len(absent) > 4 else ''))))
        wrong = [k for k, v in wm.items() if isinstance(v, str) and (str(base / v) if str(base) != '.' else v) in headers
                 and k not in headers[str(base / v) if str(base) != '.' else v]]
        if wrong:
            findings.append(_f('INTEGRITY_FAILED', 'blocker', '%s names %d tensor%s that %s not in the file it points to (first: %s).'
                               % (idx, len(wrong), 's' if len(wrong) > 1 else '', 'are' if len(wrong) > 1 else 'is', _safe(wrong[0])), file=idx))

    # ---- tokenizer, special tokens and chat template ----
    tok = [n for n in TOKENIZERS if n in top] + sorted(n for n in top if n.endswith('.tiktoken'))
    if 'vocab.json' in top and 'merges.txt' in top: tok.append('vocab.json + merges.txt')
    if not tok:
        findings.append(_f('COMPANION_MISSING', 'blocker', 'No tokenizer file (tokenizer.json, tokenizer.model or vocab.json with merges.txt).'))
    tcfg, _ = _read_json(folder / 'tokenizer_config.json') if 'tokenizer_config.json' in top else (None, None)
    tcfg = tcfg if isinstance(tcfg, dict) else {}
    if 'tokenizer.json' in top:
        tj, bad = _read_json(folder / 'tokenizer.json')
        if not isinstance(tj, dict): findings.append(_f('INTEGRITY_FAILED', 'blocker', 'tokenizer.json %s.' % (bad or 'is not a tokenizer'), file='tokenizer.json'))
        else:
            eos = tcfg.get('eos_token'); eos = eos.get('content') if isinstance(eos, dict) else eos
            added = {a.get('content'): a.get('id') for a in tj.get('added_tokens') or [] if isinstance(a, dict)}
            gen, _ = _read_json(folder / 'generation_config.json') if 'generation_config.json' in top else (None, None)
            ids = _eos_ids(cfg, gen if isinstance(gen, dict) else {})
            if isinstance(eos, str) and eos in added and ids and added[eos] not in ids:
                findings.append(_f('TOKENIZER_MISMATCH', 'warning', 'The end token %s is number %s in the tokenizer, but the model config expects %s.'
                                   % (_safe(eos, 30), added[eos], ', '.join(str(i) for i in sorted(ids)[:4]))))
    if not (isinstance(tcfg.get('chat_template'), (str, list)) and tcfg.get('chat_template')) and not any(t in top for t in TEMPLATES):
        findings.append(_f('TEMPLATE_MISSING', 'warning', 'No chat template was found.'))

    # ---- pictures: declared by the config, possible only with the processor file ----
    if vision:
        if not any(p in top for p in PROCESSORS):
            findings.append(_f('VISION_INCOMPLETE', 'blocker', 'The config describes a picture model, but the picture processor file (preprocessor_config.json) is missing, so it cannot load.'))
            caps['pictures'] = dict(status='unsupported', why='Picture processor file missing.')
        else:
            caps['pictures'] = dict(status='declared', why='Described by the model; confirmed only by the load test after import.')
    blocked_text = any(f['level'] == 'blocker' for f in findings)
    if blocked_text and caps.get('pictures', {}).get('status') == 'declared':
        caps['pictures'] = dict(status='unsupported', why='The model cannot load until the problems below are fixed.')
    caps['text'] = dict(status='unsupported' if blocked_text else 'declared',
                        why='See the problems below.' if blocked_text else 'Files check out; a real test answer is made when you use the folder.')

    # ---- memory: weights plus a working margin, against this Mac ----
    if memory_gb and facts['weights_bytes']:
        need = facts['weights_bytes'] * 1.15 / 2**30 + 1.5
        facts['memory_estimate_gb'] = round(need, 1)
        if need > memory_gb * 0.8:
            findings.append(_f('MEMORY_ADMISSION_DENIED', 'blocker', 'Needs about %.0f GB of memory while answering (estimate: weights plus 15%% and 1.5 GB); this Mac has %.0f GB.' % (need, memory_gb)))
    if not facts['license']: findings.append(_f('LICENSE_UNKNOWN', 'note', 'No license is stated in the model card.'))
    return finish()


def markdown(r):
    """The report as a readable file. Holds only what inspect() put in the report."""
    words = dict(blocked='Cannot be used yet', attention='Can be used, with warnings', passed='Passed the file checks')
    f = r['facts']
    out = ['# DENBOX AI compatibility report', '', 'Folder: %s  ' % r['folder'], 'Checked: %s, for the %s  ' % (r['checked'], r.get('scope', 'built-in runtime')),
           'Result: **%s**' % words.get(r.get('verdict'), r.get('verdict')), '',
           '| Fact | Value |', '|---|---|']
    for k, label in (('format', 'Format'), ('architecture', 'Architecture'), ('kind', 'Kind'), ('quantization', 'Quantization'),
                     ('weights_bytes', 'Weights'), ('memory_estimate_gb', 'Memory estimate'), ('license', 'License'), ('files', 'Files')):
        v = f.get(k)
        if k == 'weights_bytes': v = '%.2f GB' % (v / 2**30) if v else None
        if k == 'memory_estimate_gb' and v: v = 'about %s GB (estimate, not measured)' % v
        if isinstance(v, dict): v = ', '.join('%s %s' % kv for kv in v.items())
        out.append('| %s | %s |' % (label, v if v not in (None, '') else 'not known'))
    out += ['', '## Capabilities', '']
    for k, c in r['capabilities'].items(): out.append('- %s: %s. %s' % (k, c['status'], c['why']))
    out += ['', '## Findings', '']
    if not r['findings']: out.append('None.')
    for x in r['findings']: out.append('- **%s** (%s): %s  \n  What to do: %s' % (x['code'], x['level'], x['text'], x['action']))
    out += ['', 'Made on this Mac by reading the files only. No code from the folder was run and nothing was sent anywhere.', '']
    return '\n'.join(out)

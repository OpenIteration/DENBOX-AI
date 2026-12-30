"""Where a request for an answer goes, whether the command line (cli.py) or the local API (serve.py) brings it: which model, is it allowed, is there room, in what order.
docs/LOCAL_API.md has the whole agreement.

The engine, its lock, the memory check and the rules for giving way to the app are those of assistantlink.py; the models are those of models.py. A request here gets text,
or the proposal to call a tool of whoever asked. Nothing is ever called here: there is no way from here to a tool, a file or a chat of DENBOX AI, to a cloud model or another program. The model chosen in the app is read (its name here is "denbox") and never written."""
import base64, collections, contextlib, hashlib, json, os, pathlib, re, runpy, subprocess, threading, time, types, urllib.parse

HERE = pathlib.Path(__file__).resolve().parent
WINDOW = 8192                 # tokens of a conversation with its answer, unless the owner starts the service with more
LEAST, LARGEST = 2048, 32768
ANSWER = 1024                 # tokens of an answer when nobody says a number
HOUR = 3600                   # seconds that one request may keep a model loaded
WAITING = 8                   # requests that may wait for the engine
CHARS = 400_000               # characters of one conversation: a first limit, before anything is counted
CHOSEN = 'denbox'
PICTURES, PICTURE = 4, 12 << 20   # pictures of one request, and bytes of one of them in base64
TOOLS, SCHEMA = 64, 200_000       # tools of one request, and characters of what describes them, or of the schema of an answer
MEANING, TEXTS = 'macos-sentences', 256   # the sentence model that comes with macOS, and how many texts one request may hold
KINDS = (b'\x89PNG\r\n', b'\xff\xd8\xff', b'RIFF')


class No(Exception):
    """The answer to a request is no. code and status: for the program that asked. The text is for the person."""
    def __init__(self, text, code='invalid', status=400, param=None): super().__init__(text); self.code, self.status, self.param = code, status, param


CODES = dict(tools=500, schema=400, long=400, gone=404, incompatible=409, untested=409, memory=503, busy=503, load=500, model=500, crash=500, slow=504, stopped=409)


def number(v, low, high, name, whole=True):
    if type(v) not in ((int,) if whole else (int, float)) or not low <= v <= high: raise No('%s has to be a %s from %s to %s.' % (name, 'whole number' if whole else 'number', low, high), param=name)
    return v


def described(v, what):
    """A JSON schema as it came, if it is one that can be handed on. Nothing it names elsewhere is ever fetched."""
    if not isinstance(v, dict): raise No('%s has to be a JSON schema (an object).' % what, 'schema', param=what)
    try: size = len(json.dumps(v))
    except (ValueError, RecursionError): size = SCHEMA + 1
    if size > SCHEMA: raise No('%s is too large.' % what, 'too_long', param=what)
    left = [v]
    while left:
        x = left.pop()
        if isinstance(x, dict):
            if isinstance(x.get('$ref'), str) and not x['$ref'].startswith('#'): raise No('A schema may only point into itself, not to another address.', 'schema', param=what)
            left += x.values()
        elif isinstance(x, list): left += x
    circles(v, what); return v


def circles(v, what):
    """Refuses a schema in which something is only said to be itself. One that holds itself, such as a list of lists, is fine."""
    def at(p):
        x = v
        for n in p[1:].split('/')[1:]:
            n = urllib.parse.unquote(n).replace('~1', '/').replace('~0', '~'); x = x.get(n) if isinstance(x, dict) else x[int(n)] if isinstance(x, list) and n.isdecimal() and len(n) < 7 and int(n) < len(x) else None
        return x
    left, right = [v], set()
    while left:
        x = left.pop(); left += [y for k, y in x.items() if k not in ('enum', 'const', 'default', 'examples')] if isinstance(x, dict) else x if isinstance(x, list) else (); way = {}
        while isinstance(x, dict) and isinstance(x.get('$ref'), str) and id(x) not in right:
            if id(x) in way: raise No('The schema points only to itself (%s).' % x['$ref'][:80], 'schema', param=what)
            way[id(x)] = 1; x = at(x['$ref']) if x['$ref'][:2] in ('#', '#/') else None
        right.update(way)


def offered(v):
    """The tools of a request: [{name, description, parameters}] in the form of the chat templates."""
    if v is None or v == []: return []
    if not isinstance(v, list) or len(v) > TOOLS: raise No('tools has to be a list of up to %d tools.' % TOOLS, param='tools')
    out = []
    for t in v:
        if not isinstance(t, dict) or not isinstance(t.get('name'), str) or not re.fullmatch(r'[A-Za-z0-9_.-]{1,128}', t['name']): raise No('Each tool needs a name of letters, digits, _ . and -.', param='tools')
        if not isinstance(t.get('description') or '', str): raise No('The description of a tool has to be text.', param='tools')
        out.append(dict(type='function', function=dict(name=t['name'], description=t.get('description') or '', parameters=described(t.get('parameters') or dict(type='object', properties={}), 'tools'))))
    if len({t['function']['name'] for t in out}) < len(out): raise No('Two tools have the same name.', param='tools')
    if len(json.dumps(out)) > SCHEMA: raise No('The tools are too long.', 'too_long', param='tools')
    return out


def picture(v):
    """A picture that came inside the request, in base64. An address is never opened: a request reaches neither the web nor a file."""
    if not isinstance(v, str) or not v or len(v) > PICTURE: raise No('A picture has to be in the request itself, in base64, with up to %d MB.' % (PICTURE >> 20), 'picture', param='messages')
    try: raw = base64.b64decode(v, validate=True)
    except ValueError: raise No('A picture is not valid base64. Addresses of pictures are not opened here.', 'picture', param='messages')
    if not raw.startswith(KINDS) or raw[:4] == b'RIFF' and raw[8:12] != b'WEBP': raise No('Pictures have to be PNG, JPEG or WebP.', 'picture', param='messages')
    return v


def conversation(v):
    """What was said, from a form of forms.py: [{role: system | user | assistant | tool, content: text, pictures: [base64], calls: [(id, name, inputs)], id: of the call that a tool answers}].
    Returns it as the chat templates of the models want it, and the pictures by themselves in their order."""
    if not isinstance(v, list) or not 1 <= len(v) <= 512: raise No('messages has to be a list of 1 to 512 messages.', param='messages')
    out, shown, size, asked = [], [], 0, {}; short = lambda i: hashlib.sha256(i.encode()).hexdigest()[:9]   # some chat templates insist on ids of nine letters and digits
    for m in v:
        role, c = m['role'], m['content']; size += len(c)
        if m.get('pictures'):
            if role != 'user': raise No('Only messages of the user may hold pictures.', 'unsupported', param='messages')
            shown += [picture(p) for p in m['pictures']]; out.append(dict(role=role, content=[*(dict(type='image') for _ in m['pictures']), *([dict(type='text', text=c)] if c else [])]))
        elif m.get('calls'):
            for i, name, given in m['calls']:
                if not isinstance(given, dict) or not isinstance(name, str) or not isinstance(i, str): raise No('A tool call in the conversation is not whole.', param='messages')
                asked[i] = name; size += len(json.dumps(given))
            out.append(dict(role='assistant', content=c, tool_calls=[dict(id=short(i), type='function', function=dict(name=name, arguments=given)) for i, name, given in m['calls']]))
        elif role == 'tool':
            if not isinstance(m.get('id'), str) or m['id'] not in asked: raise No('The result of a tool has to follow the call it belongs to.', param='messages')
            out.append(dict(role='tool', tool_call_id=short(m['id']), name=asked[m['id']], content=c))
        elif role == 'system' and out and all(x['role'] == 'system' for x in out): out[0]['content'] += '\n\n' + c   # most chat templates know one, at the beginning
        else: out.append(dict(role=role, content=c))
    if size > CHARS: raise No('This conversation is too long.', 'too_long', param='messages')
    if len(shown) > PICTURES: raise No('A request may hold up to %d pictures.' % PICTURES, 'picture', param='messages')
    if out[-1]['role'] not in ('user', 'tool'): raise No('The last message has to be from the user, or the result of a tool.', param='messages')
    return out, shown


def ends(v):
    v = [v] if isinstance(v, str) else v if v is not None else []
    if not isinstance(v, list) or len(v) > 8 or not all(isinstance(s, str) and 1 <= len(s) <= 100 for s in v): raise No('stop has to be a text or up to 8 texts.', param='stop')
    return v


class Desk:
    def __init__(self, surface, window=WINDOW, keep=None, start=None):
        self.link = runpy.run_path(str(HERE / 'assistantlink.py')); self.hub = runpy.run_path(str(HERE / 'models.py')); res = runpy.run_path(str(HERE / 'resources.py'))
        self.window, self.surface = number(window, LEAST, LARGEST, 'context'), surface; self.record = runpy.run_path(str(HERE / 'runs.py'))['Record']()
        self.engine = self.link['Engine'](start or self._start, res['admit']); self.engine.keep = self.link['KEEP'] if keep is None else keep
        self.models = self.link['Models'](self.hub, None, res); self.line, self.turn, self.jobs = collections.deque(), threading.Condition(), {}; self.reading, self.words = threading.Lock(), []; self.presets = types.SimpleNamespace(**runpy.run_path(str(HERE / 'presets.py')))

    def _start(self, record):
        return subprocess.Popen(['./q4run', 'assistantworker.py'], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, start_new_session=True,
                                env={**os.environ, 'HARBOR_MODEL': json.dumps(record), 'HARBOR_BENCH_LIMIT': str(self.window)})

    # ---------- which model
    def digest(self, key, e):
        """One fingerprint for the same files, whoever asks: the SHA-256 of the exact revision (the commit whose files were checked, or the sums of the owner's own files). None while it is not known."""
        r = self.hub['TESTED']['revision'](key, e); return hashlib.sha256(r.encode()).hexdigest() if r else None

    def view(self, key, e):
        r = self.models.row(key, e); ready = r['usable'] and e.get('state') == 'READY'
        return dict(key=key, name=r['name'], repo=e.get('repo'), variant=e.get('variant'), format=r['format'].lower(), parameters=r['parameters'], quantization=r['quantization'], size=r['size'], need=r['need'], license=r['license'], installed=e.get('installed'), context=min(self.window, e.get('context') or self.window),
                    state=e.get('state'), usable=ready, why=r['why'] or ('' if ready else 'It has not passed its test on this computer yet. Test it in DENBOX AI: Preferences, Models.'), digest=self.digest(key, e), revision=e.get('commit'), denbox=r['denbox'], abilities=self.can(key, e))

    def can(self, key, e):
        """What it can do here besides writing: pictures if its picture part is loaded, tools only after it passed the tool test of DENBOX AI with this engine."""
        T = self.hub['TESTED']; return ['text', *(['pictures'] if T['sees'](e) and not e.get('blind') else []), *(['tools'] if (T['look'](key, e).get('can') or {}).get('tools') else [])]

    def list(self): return [self.view(k, e) for k, e in self.hub['installed']().items() if self.hub['ENGINE']['own'](e.get('runtime')) and e.get('runtime') != 'omlx']

    def preset(self, name):
        """The preset of this name, or None. A model of the same name comes first: a preset cannot take its place."""
        n = name.lower().removesuffix(':latest') if isinstance(name, str) else ''
        if not self.presets.NAME.fullmatch(n) or self.known(name): return None   # so a damaged presets.json never stands in the way of a model
        try: return self.presets.everything().get(n)
        except self.presets.Wrong as e: raise No(str(e), 'not_ready', 409, 'model')

    def settle(self, name, v, force=False):
        """Keeps a preset of the owner, checked. Another one of its name is written over only with force."""
        name = self.presets.named(name); v = self.presets.good(v)
        if self.known(name) or name == MEANING: raise self.presets.Wrong('There is already a model with this name. Choose another one.')
        if self.preset(v['model']): raise self.presets.Wrong('A preset has to stand on a model, not on another preset.')
        self.find(v['model'])   # says which models of this name there are, or that there is none
        with self.presets.change() as rows:
            if name in rows and not force: raise No('There is already a preset with this name.', 'exists', 409, 'name')
            rows[name] = v
        return v

    def unsettle(self, name):
        with self.presets.change() as rows: return rows.pop(name, None) is not None

    def named(self):
        """[(name, preset, view of its model)] of every preset whose model can answer."""
        try: rows = self.presets.everything()
        except self.presets.Wrong: return []
        out = []
        for n, p in sorted(rows.items()):
            if self.known(n): continue
            try: m = self.view(*self.find(p['model']))
            except No: continue
            if m['usable']: out.append((n, p, dict(m, digest=self.presets.digest(m['digest'], p))))
        return out

    def known(self, name):
        try: self.find(name); return True
        except No as e: return e.code != 'model_not_found' or name.lower() == CHOSEN

    def find(self, name):
        """The one model a name means: its whole key, "publisher/name", "name", each also with ":file" for one of several GGUF files, or "denbox" for the one chosen in the app."""
        if not isinstance(name, str) or not name or len(name) > 300: raise No('Say which model.', param='model')
        have = {k: e for k, e in self.hub['installed']().items() if self.hub['ENGINE']['own'](e.get('runtime')) and e.get('runtime') != 'omlx'}
        if name in have: return name, have[name]
        if name.lower() == MEANING: raise No('“%s” only turns texts into numbers (embeddings). It cannot answer.' % MEANING, 'unsupported', param='model')
        if name.lower() == CHOSEN:
            k = self.hub['chosen']()
            if k in have: return k, have[k]
            raise No('No model that DENBOX AI runs itself is chosen in the app.', 'model_not_found', 404, 'model')
        base, _, file = name.lower().removesuffix(':latest').partition(':')
        got = [(k, e) for k, e in have.items() if base in (str(e.get('repo') or '').lower(), str(e.get('repo') or '').split('/')[-1].lower()) and (not file or file == str(e.get('variant') or '').lower())]
        if len(got) == 1: return got[0]
        if got: raise No('Several models here have this name. Use one of: %s.' % ', '.join(k for k, _ in got), 'ambiguous', 409, 'model')
        raise No('The model “%s” is not on this computer.' % ''.join(c for c in name if c.isprintable())[:80], 'model_not_found', 404, 'model')

    # ---------- numbers for texts
    def meaning(self):
        """What is known of the sentence model of macOS, or None where this Mac does not have it. It is the one that Knowledge searches with; nothing is downloaded for it."""
        with self.reading:
            if not self.words: K = runpy.run_path(str(HERE / 'knowledge.py')); m = K['_embedder'](); self.words.append(m and dict(ask=K['meant'], size=int(m.dimension()), most=int(m.maximumSequenceLength()) - 1, languages=[str(l) for l in m.languages()], digest=hashlib.sha256(('%s:%s' % (m.modelIdentifier(), m.revision())).encode()).hexdigest()))
        return self.words[0]

    def embed(self, model, texts, size=None, who=None, named=lambda i: None):
        """One list of numbers for each text. A text that is too long is refused, never cut."""
        if not isinstance(model, str) or model.lower().removesuffix(':latest') != MEANING: raise No('Embeddings are made by the model “%s” here.' % MEANING, 'model_not_found', 404, 'model')
        texts = [texts] if isinstance(texts, str) else texts
        if not isinstance(texts, list) or not 1 <= len(texts) <= TEXTS or not all(isinstance(t, str) and t.strip() for t in texts): raise No('input has to be a text or a list of up to %d texts, none of them empty.' % TEXTS, param='input')
        m = self.meaning()
        if not m: raise No('This Mac does not have the sentence model of macOS. Without it there are no embeddings here.', 'not_ready', 409, 'model')
        if size not in (None, m['size']) or type(size) is bool: raise No('This model gives %d numbers for a text and no other length.' % m['size'], 'unsupported', param='dimensions')
        i = self.record.begin(self.surface, model=MEANING, name=MEANING, digest=m['digest'], who=who); named(i); began, out, state, facts = time.monotonic(), [], 'failed', {}
        try:
            self.note(i, 'running')
            for n, t in enumerate(texts):
                with self.reading: v = m['ask'](t) if len(t) <= CHARS // 20 else None
                if v is None: facts = dict(code='too_long'); state = 'refused'; raise No('Text %d is too long: this model reads up to %d tokens, about 150 words. Nothing was cut; send it in parts.' % (n + 1, m['most']), 'too_long', param='input')
                out.append(v)
            state = 'done'; facts = dict(read=sum(n for _, n in out), tokens=0, seconds=time.monotonic() - began); return dict(facts, id=i, vectors=[v for v, _ in out])
        finally: self.note(i, state, **facts)

    # ---------- the answer
    def note(self, i, state, **facts):
        """The next step of a run in the record. A full disk ends neither an answer nor the queue; the run then stands there without an end."""
        with contextlib.suppress(OSError): self.record.step(i, state, **facts)

    def shape(self, model, messages, limit=None, temperature=None, stop=None, tools=None, schema=None, count=False, top_p=None, seed=None, plain=None, words=None, keep=None):
        """A checked request. Nothing has been started when this refuses. Instead of messages: plain, a text to go on with as it is, or words, {text} or {tokens} to turn one into the other."""
        bare = plain is not None or words is not None
        if p := self.preset(model):
            model = p['model']; limit, temperature, top_p, seed, stop = (p.get(k) if x is None else x for k, x in (('limit', limit), ('temperature', temperature), ('top_p', top_p), ('seed', seed), ('stop', stop)))
            limit = min(limit, self.window // 2) if type(limit) is int and limit == p.get('limit') else limit
            if p.get('system') and not bare and isinstance(messages, list) and not any(m['role'] == 'system' for m in messages): messages = [dict(role='system', content=p['system']), *messages]
        if plain is not None and not (isinstance(plain, str) and plain): raise No('prompt has to be a text here.', param='prompt')
        if words is not None:
            t = words.get('text', words.get('tokens'))
            if 'text' in words and not isinstance(t, str): raise No('text has to be a text.', param='text')
            if 'tokens' in words and not (isinstance(t, list) and len(t) <= LARGEST and all(type(n) is int and 0 <= n < 2 ** 31 for n in t)): raise No('tokens has to be a list of up to %d whole numbers.' % LARGEST, param='tokens')
        if len(plain or '') + len((words or {}).get('text') or '') > CHARS: raise No('This text is too long.', 'too_long')
        messages, shown = ([], []) if bare else conversation(messages); tools = offered(tools); limit = min(ANSWER, self.window // 2) if limit is None else number(limit, 1, self.window // 2, 'max_tokens'); temperature = 0.0 if temperature is None else float(number(temperature, 0, 2, 'temperature', False)); stop = ends(stop)
        vary = dict(top_p=1.0 if top_p is None else float(number(top_p, .01, 1, 'top_p', False)), **({} if seed is None else dict(seed=number(seed, 0, 2 ** 32 - 1, 'seed'))))
        if schema is not None: schema = described(schema, 'the schema of the answer')
        if (bool(shown) + bool(tools or any(m['role'] == 'tool' for m in messages)) + (schema is not None)) > 1 and not (shown and schema is not None and not tools): raise No('Tools cannot be used together with pictures or a schema for the answer here yet.', 'unsupported')
        if tools and stop: raise No('stop cannot be used together with tools here yet.', 'unsupported', param='stop')
        if count and shown: raise No('Tokens of pictures cannot be counted beforehand here.', 'unsupported', param='messages')
        most = max(HOUR, self.engine.keep)   # a program may hold the memory of this Mac for an hour; longer only the owner decides
        if keep is not None and not (type(keep) in (int, float) and 0 <= keep <= most): raise No('keep_alive can be from 0 to %d seconds here, also written like “10m”. For longer, the owner starts the service with --keep.' % most, 'unsupported', param='keep_alive')
        key, e = self.find(model); row = self.view(key, e)
        if not row['usable']: raise No(row['why'], 'not_ready', 409, 'model')
        if shown and 'pictures' not in row['abilities']: raise No('This model reads text only.', 'no_pictures', 400, 'model')
        more = {k: x for k, x in dict(pictures=shown, tools=tools, schema=schema, count=count, plain=plain, words=words).items() if x not in ([], None, False)} | (dict(vary=vary) if temperature else {})   # without temperature the likeliest word is always taken
        return dict(key=key, entry=e, row=row, messages=messages, limit=limit, temperature=temperature, stop=stop, keep=keep, more=more)

    def ask(self, x, tell=lambda **v: None, who=None, job=None, named=lambda i: None):
        """One answer for a checked request, in its turn. tell gets state= and text=. Returns what is known at its end, or raises No. Every run gets a number (named) and exactly one end in the record."""
        job = job or self.link['Job']('chat'); job.keep = x.get('keep'); began = time.monotonic(); marks = {}
        with self.turn:
            if len(self.line) > WAITING: raise No('Too many requests wait already. Try again in a moment.', 'busy', 503)
            i = self.record.begin(self.surface, model=x['key'], name=x['row']['name'], digest=x['row']['digest'], who=who); job.run, job.who = i, who; self.line.append(job); self.jobs[i] = job
        named(i); state, facts = 'failed', {}
        def told(**v):
            if v.get('state') == 'loading': marks['load'] = time.monotonic(); self.note(i, 'loading')
            elif v.get('state') == 'reading': marks['read'] = time.monotonic(); self.note(i, 'running')
            elif 'text' in v: marks.setdefault('first', time.monotonic())
            tell(**v)
        try:
            with self.turn:
                while self.line[0] is not job and not job.off.is_set(): self.turn.wait(.2)
            if job.off.is_set(): state = 'cancelled'; raise No('The answer was cancelled.', 'cancelled', 409)   # here, and not in the engine: that one is busy with another answer, and the place is free now
            rec = self.hub['shorter'](self.hub['_record'](x['key'], x['entry'])); rec = dict(rec, context=min(self.window, x['entry'].get('context') or self.window)) if rec.get('runtime') == 'llama' else rec
            v = self.engine.ask(job, rec, self.hub['need'](rec, self.window, len(x['more'].get('pictures', ()))), x['messages'], x['limit'], told, temperature=x['temperature'], ends=x['stop'], **x['more'])
            if v.get('stopped'):
                state = 'cancelled'
                raise No('macOS reports that memory is critically short, so the answer was stopped.', 'memory', 503) if job.why == 'memory' else No('The answer was cancelled.', 'cancelled', 409)
            state = 'done'; end = time.monotonic(); speed = v.get('speed'); first = marks.get('first', end)
            facts = dict(tokens=v.get('tokens') or 0, read=v.get('read') or 0, speed=speed, seconds=end - began, first=first - began, cut=bool(v.get('cut')))
            return dict(facts, id=i, answer=v['text'], ids=v.get('ids'), hit=v.get('hit'), calls=[('call_%s%02d' % (i[4:], n), name, given) for n, (name, given) in enumerate(v.get('calls') or [])], loading=marks['read'] - marks['load'] if 'load' in marks and 'read' in marks else 0.0, reading=max(0.0, first - marks.get('read', first)))
        except self.link['Refused'] as e:
            state = 'refused' if e.code in ('long', 'memory', 'incompatible', 'gone', 'untested') else 'failed'; facts = dict(code=e.code); raise No(str(e), e.code, CODES.get(e.code, 500))
        except No as e: facts = dict(code=e.code); raise
        finally:
            with self.turn: self.line.remove(job); self.jobs.pop(i, None); self.turn.notify_all()
            self.note(i, state, **facts)

    def cancel(self, i, who=None):
        j = self.jobs.get(i)
        if not j or who is not None and j.who != who: return False
        j.off.set(); return True

    def loaded(self):
        e = self.engine; key, size = e.key, e.bytes
        return dict(key=key, memory=size, answering=bool(e.now), left=None if e.now else e.left()) if key and e.alive() else None

    def close(self):
        for j in list(self.jobs.values()): j.off.set()
        got = self.engine.turn.acquire(timeout=4)
        try: self.engine.drop('stopped')
        finally:
            if got: self.engine.turn.release()

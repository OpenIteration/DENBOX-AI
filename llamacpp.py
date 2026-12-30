"""Runs a GGUF model with the llama-server of llama.cpp that is packaged with DENBOX AI (package/llama.command).

Three processes, all in the process group of the answer, so Stop reaches each of them:
  the worker (worker4.py and the others, through qwen.py)  ->  a small guard (this file, started as `guard`)  ->  llama-server
The guard holds a pipe from the worker. When the worker ends in any way, also by a crash or kill -9, the pipe closes and the guard
kills the server at once. The server listens on 127.0.0.1 only, on a free port macOS picks, wants a key made for this start, and
runs in a macOS sandbox: no connection out, no writing, no reading of the owner's files except the model.
The conversation travels only in the body of a request to it, never on a command line, and is not logged or saved here."""
import atexit, http.client, json, os, pathlib, re, runpy, secrets, signal, subprocess, sys, threading, time

HERE = pathlib.Path(__file__).resolve().parent
SERVER = pathlib.Path('denbox-runtime/llama/llama-server')   # in the data folder, like the rest of the runtime
WINDOW = 32768     # tokens of conversation and answer together, unless set otherwise
GB = 2 ** 30
PICTURE = GB       # an estimate, not measured: what reading a picture takes besides the picture part itself
CACHE = 'com.denbox.ai.llama'
OPTIONS = ('--parallel', '1', '--cache-ram', '0', '--no-ui', '--no-slots', '--offline', '--no-warmup', '--cors-origins', 'localhost', '--no-cors-credentials', '--log-colors', 'off', '--log-verbosity', '3')   # a test result counts only for these (tested.py)


class EngineError(ValueError):
    """The text is for the owner."""


class Schema(EngineError): "The JSON schema of a request cannot be followed."


class Unreadable(EngineError):
    """The model wrote a tool call that nobody can read. Asking again may help."""


class Broke(EngineError):
    """The engine itself ended, or had no memory left. That says nothing about the model or the question (broke: read by the workers)."""
    broke = 1


SHORT = 'There is not enough free memory for this model. Close unused applications, or choose a smaller model.'
STOPPED = 'The GGUF engine stopped in the middle of the answer. This Mac may be short of memory: close unused applications and try again.'


def files(entry):
    """The .gguf file of a record, or all parts of a split model; and last the picture part, if it has one."""
    folder = pathlib.Path(entry['path'])
    return [folder / n for n in runpy.run_path(str(HERE / 'doctor.py'))['_parts'](str(entry.get('file') or '')) + ([entry['mmproj']] if entry.get('mmproj') else [])]


def window(entry, total=None):
    """The context: what is set (HARBOR_CONTEXT, else the limit all local models have), never more than the model was made for,
    and less if this Mac's memory could not hold it (the whole context is reserved when the model starts)."""
    try: want = int(os.environ.get('HARBOR_CONTEXT') or os.environ.get('HARBOR_BENCH_LIMIT') or WINDOW)
    except ValueError: want = WINDOW
    want = max(512, min(want, entry.get('context') or want))
    total = total or os.sysconf('SC_PHYS_PAGES') * os.sysconf('SC_PAGE_SIZE'); each = entry.get('kv') or 0
    if each: want = min(want, max(4096, int((min(total * .75, total - 5 * GB) - (entry.get('size') or 0) * 1.05 - GB - (PICTURE if entry.get('mmproj') else 0)) / each)))
    return want // 256 * 256


def shaders():
    """Where macOS keeps the compiled Metal code of the server: a folder of its own, apart from that of other programs. Without
    it each start compiles for about four seconds."""
    p = pathlib.Path(os.confstr(65538)).resolve() / CACHE   # _CS_DARWIN_USER_CACHE_DIR
    p.mkdir(mode=0o700, exist_ok=True); return p


def profile(server, models):
    """What the server may do. It reads a file from the internet, so it gets nothing it does not need."""
    q = lambda p: json.dumps(str(p), ensure_ascii=False); home = pathlib.Path.home().resolve()
    seen = sorted({str(p) for m in models for p in (m, m.resolve())})
    return '\n'.join([
        '(version 1)', '(allow default)', '(deny network*)', '(allow network-bind network-inbound (local ip "localhost:*"))',
        '(deny appleevent-send)', '(deny job-creation)', '(deny process-fork)', '(deny process-exec*)', f'(allow process-exec* (literal {q(server)}))',
        '(deny signal)', '(allow signal (target self))', '(deny file-write*)', f'(allow file-write* (literal "/dev/null") (subpath {q(shaders())}))',
        f'(deny file-read-data (subpath {q(home)}) (subpath "/Volumes"))', f'(allow file-read-data (subpath {q(server.parent)}) {" ".join(f"(literal {q(p)})" for p in seen)})'])


def guard():
    """Starts llama-server and stays between it and the worker. Reads one line (what to start), answers one line (the port, or
    what went wrong), then waits: for the server to end, for the worker's end of the pipe to close, or for Stop."""
    job = json.loads(sys.stdin.readline()); server = None; over = False

    def end(*_):
        nonlocal over
        over = True
        if server: server.kill()   # it has nothing to save, and killed it gives the memory back at once
    signal.signal(signal.SIGTERM, end); signal.signal(signal.SIGINT, end)
    server = subprocess.Popen(['/usr/bin/sandbox-exec', '-p', job['rules'], *job['command']], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
                              env=dict(PATH='/usr/bin:/bin', HOME=str(pathlib.Path.home()), LANG='en_US.UTF-8', LLAMA_API_KEY=job['key'], DIRHELPER_USER_DIR_SUFFIX=CACHE))
    if over: server.kill()

    def watch():
        while os.read(0, 4096): pass
        end()
    threading.Thread(target=watch, daemon=True).start()
    told = False; last = []; layers = threads = None
    for raw in server.stderr:   # read to the end, or the server would block; kept only until it has started
        if told: continue
        line = raw.decode('utf-8', 'replace').strip(); last = (last + [line])[-30:]
        found = re.search(r'offloaded (\d+)/(\d+) layers to GPU', line); layers = [int(found[1]), int(found[2])] if found else layers
        found = re.search(r'system_info: n_threads = (\d+)(?: \(n_threads_batch = (\d+)\))?', line); threads = [int(found[1]), int(found[2] or found[1])] if found else threads
        found = re.search(r'listening on http://127\.0\.0\.1:(\d+)', line)
        if found: told = True; print(json.dumps(dict(port=int(found[1]), pid=server.pid, layers=layers, threads=threads)), flush=True)
    code = server.wait()
    if not told: print(json.dumps(dict(error=why(last, code))), flush=True)
    os._exit(0)   # not through Python's own shutdown, which would wait for the thread that reads the pipe


def why(log, code):
    """One sentence for the owner from the last lines of a server that did not start."""
    text = '\n'.join(log)
    if code == -signal.SIGKILL or re.search(r'failed to allocate|out of memory|OutOfMemory|insufficient memory', text, re.I): return SHORT   # killed: macOS does that when memory runs out
    if re.search(r'mismatch between .*mmproj|unknown projector type', text): return 'The picture part (mmproj) does not belong to this model.'
    if 'unknown model architecture' in text: return 'The built-in llama.cpp engine does not support this kind of model.'
    if 'chat template parsing error' in text: return 'The chat template of this model cannot be read, so the GGUF engine did not start it.'
    # The engine names the reason once and then says several times that it failed. The path of the file is left out
    found = re.search(r'error loading model: (?!llama_model_loader: failed to load)(?:error loading model \w+: )?(.+)|gguf_init_from_\w+: (.+)', text)
    said = next(filter(None, found.groups())) if found else next((x for l in reversed(log) if re.search(r'error|failed', l, re.I) for x in [re.sub(r'^.*?(?:error|failed)', lambda m: m[0][-6:].strip(), l, flags=re.I)] if ' ' in x), '')
    said = ' '.join(re.sub(r"'?/(?:[^'\n]*/)?([^'/\n]+)'?", r'\1', said).split())
    return 'The GGUF engine could not load this model (%s).' % (said[:110] or 'ended with code %s' % code)


class Chunk:
    """One step of an answer, in the shape MLX gives: text, speed and prompt size; and here also the tokens so far and whether
    the answer was cut off, because a step can hold more or less than one token."""
    cut = thought = False; cached = 0   # thought: a step of reasoning. cached: tokens of the prompt that were still there from the request before

    def __init__(self, text, count, tps=0.0, prompt_tokens=0): self.text, self.count, self.generation_tps, self.prompt_tokens = text, count, tps, prompt_tokens


def png(im):
    import base64, io
    b = io.BytesIO(); im.save(b, 'PNG'); return base64.b64encode(b.getvalue()).decode()


class Model:
    sees = False   # until it is started with a picture part
    layers = None  # [on the graphics chip, all], only known with measure or with an option of the owner
    threads = None # [for writing, for reading], as the engine itself says at its start

    def __init__(self, entry, measure=False):
        """measure: for bench.py. Every request is read afresh, and the server says at its start how much of the model is on the graphics chip."""
        parts = files(entry); server = SERVER.resolve()
        if not server.is_file(): raise EngineError('This copy of DENBOX AI is missing the built-in llama.cpp engine. Download the app again.')
        if not parts or not all(p.is_file() for p in parts): raise EngineError('The files of this model are not where they were. Open Preferences, Models and add it again.')
        if entry.get('size') and sum(p.stat().st_size for p in parts) != entry['size']: raise EngineError('The files of this model changed since they were checked. Open Preferences, Models and add it again.')
        if not os.access('/usr/bin/sandbox-exec', os.X_OK): raise EngineError('The macOS sandbox is not available, so the model was not started.')
        self.measure = measure; self.context = window(entry); self.key = secrets.token_urlsafe(32); self.sees = bool(entry.get('mmproj')); self.pid = self.port = None
        chosen = os.environ.get('HARBOR_LLAMA'); mine = runpy.run_path(str(HERE / 'compute.py'))['options'](chosen) if chosen else []   # what the owner set with Compute; without it the start is as ever
        command = [str(server), '--model', str(parts[0]), '--host', '127.0.0.1', '--port', '0', '--ctx-size', str(self.context), *(OPTIONS[:-1] + ('4',) if measure or mine else OPTIONS), *(['--mmproj', str(parts[-1])] if self.sees else []), *mine]
        self.guard = subprocess.Popen([sys.executable, '-I', str(HERE / 'llamacpp.py'), 'guard'], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
        atexit.register(self.close)
        threading.Thread(target=self._orphan, args=(os.getppid(),), daemon=True).start()
        try:
            self.guard.stdin.write(json.dumps(dict(command=command, rules=profile(server, parts), key=self.key)) + '\n'); self.guard.stdin.flush()
            said = json.loads(self.guard.stdout.readline())
        except (OSError, ValueError): said = {}
        if 'port' not in said:
            self.close(); raise (Broke if said.get('error') in (None, SHORT) else EngineError)(said.get('error') or 'The GGUF engine did not start. Try again.')
        self.port, self.pid, self.layers = said['port'], said['pid'], said.get('layers')
        self.threads = said.get('threads')

    def took(self):
        """What the engine itself said it runs with, for the receipt of Compute (compute.py). What it did not say is not there."""
        return dict(context=self.context, **(dict(threads=self.threads[0], prompt_threads=self.threads[1]) if self.threads else {}), **(dict(gpu_layers=self.layers[0]) if self.layers else {})), self.layers and self.layers[1]

    def _orphan(self, parent):
        """If what started this worker is gone, nobody will read the answer: end here too, and with it the guard and the server.
        If the guard is gone, the server ends as well: it does not run unguarded."""
        while os.getppid() == parent and self.guard.poll() is None: time.sleep(.25)
        gone = os.getppid() != parent; self.close()
        if gone: os._exit(1)

    def close(self):
        """Unloads the model: returns when the server has ended and its memory is free."""
        atexit.unregister(self.close)
        if self.guard.poll() is None:
            try: self.guard.stdin.close()
            except OSError: pass
            try: self.guard.wait(5)
            except subprocess.TimeoutExpired: self.guard.kill(); self.guard.wait()
        pid, self.pid = self.pid, None
        if self.guard.returncode and pid:   # the guard was killed before it could end the server
            try: os.kill(pid, signal.SIGKILL)
            except OSError: pass

    def _post(self, path, body):
        c = http.client.HTTPConnection('127.0.0.1', self.port, timeout=600)   # straight to this Mac: no proxy settings are used
        c.request('POST', path, json.dumps(body).encode(), {'Authorization': 'Bearer ' + self.key, 'Content-Type': 'application/json'})
        return c, c.getresponse()

    def _refused(self, raw):
        try: e = json.loads(raw)['error']; text, kind = str(e.get('message') or ''), e.get('type')
        except (ValueError, KeyError, TypeError, AttributeError): text, kind = '', None
        if re.match(r'Compute error|failed to (?:process|encode|decode) ', text): return Broke(STOPPED)   # what it says when the graphics chip had no memory left. It can do nothing more after that
        if kind == 'exceed_context_size_error': return EngineError('This is too long for the model: it can take in about %d words at once. Shorten the message or start a new chat.' % (self.context * 2 // 3 // 100 * 100))
        if re.search(r'json.?schema|grammar', text, re.I): return Schema('This JSON schema cannot be followed here: ' + ' '.join(text.split())[:160])
        return EngineError('The GGUF engine refused the request: %s' % (text[:140] or 'no reason given'))

    def room(self, limit):
        """Tokens a conversation and its answer may have together."""
        return self.context

    def count(self, messages, think=False):
        """Tokens the model reads for these messages: the engine writes them out with the model's own template and counts."""
        body = dict(messages=self._calls(messages), chat_template_kwargs=dict(enable_thinking=bool(think)))
        try:
            for path, take in (('/apply-template', lambda v: dict(content=v['prompt'], add_special=True, parse_special=True)), ('/tokenize', lambda v: len(v['tokens']))):
                c, r = self._post(path, body)
                try:
                    if r.status != 200: raise self._refused(r.read(4000))
                    body = take(json.loads(r.read()))
                finally: c.close()
            return body
        except (OSError, http.client.HTTPException, ValueError, KeyError, TypeError) as e:
            if isinstance(e, EngineError): raise
            raise Broke('The GGUF engine stopped before the answer. This Mac may be short of memory: close unused applications and try again.')

    def _pieces(self, body, path='/v1/chat/completions'):
        """What the engine sends for one answer, piece by piece, until it says that the answer has ended."""
        c = end = None
        try:
            c, r = self._post(path, dict(body, stream=True))
            if r.status != 200: raise self._refused(r.read(4000))
            for raw in r:
                if not raw.startswith(b'data:') or raw[5:].strip() == b'[DONE]': continue
                v = json.loads(raw[5:])
                if 'error' in v: raise self._refused(raw[5:])
                choice = (v.get('choices') or [{}])[0]; end = choice.get('finish_reason') or end; yield choice.get('delta') or (dict(content=choice['text']) if choice.get('text') else {}), end, v.get('timings')
        except (OSError, http.client.HTTPException, ValueError) as e:
            if isinstance(e, EngineError): raise
            raise Broke(STOPPED)
        finally:
            if c: c.close()   # also when the answer is not read to the end: the server then stops writing it
        if end is None: raise Broke(STOPPED)

    def stream(self, messages, limit, temperature=0.0, think=False, images=(), schema=None, vary=None, plain=None):
        """The answer, step by step. Reasoning comes first and ends with </think>, as with the other engines; when it was not
        asked for it is left out. The last step has no text, only the final numbers. images, schema, vary and plain: as in mlxengine.py."""
        if images:   # only as data in this request: the server may not open files or addresses named in a message
            if not self.sees: raise EngineError('This model reads text only. Choose a model that reads pictures in Preferences, Models.')
            shown = [dict(type='image_url', image_url=dict(url='data:image/png;base64,' + png(im))) for im in images]
            if any(isinstance(m.get('content'), list) for m in messages): left = iter(shown); messages = [dict(m, content=[next(left) if p['type'] == 'image' else p for p in m['content']]) if isinstance(m.get('content'), list) else m for m in messages]
            else: messages = messages[:-1] + [dict(role='user', content=[*shown, dict(type='text', text=messages[-1]['content'])])]
        body = dict(**(dict(messages=self._calls(messages), chat_template_kwargs=dict(enable_thinking=bool(think))) if plain is None else dict(prompt=plain)), max_tokens=int(limit), temperature=float(temperature), **(vary or {}), timings_per_token=True, **(dict(cache_prompt=False) if self.measure else {}), **(dict(response_format=dict(type='json_schema', json_schema=dict(schema=schema))) if schema is not None else {}))
        count = 0; open_, said, reasoned, end, t = bool(think), False, False, None, {}
        for delta, end, times in self._pieces(body, *(['/v1/completions'] if plain is not None else [])):
            t = times or t; thought, text = delta.get('reasoning_content') or '', delta.get('content') or ''
            if not thought and not text: continue
            count = max(count + 1, t.get('predicted_n') or 0); reasoned = reasoned or bool(thought); out = thought if think else ''
            if text:
                if open_: out += '</think>'; open_ = False
                out += text; said = True
            step = Chunk(out, count, t.get('predicted_per_second') or 0.0, (t.get('prompt_n') or 0) + (t.get('cache_n') or 0)); step.thought = bool(thought) and not text; yield step
        if reasoned and not said and not think and limit >= 1000: raise EngineError('This model used the whole answer for its reasoning. Ask a narrower question, or choose another model.')
        last = Chunk('', t.get('predicted_n') or count, t.get('predicted_per_second') or 0.0, (t.get('prompt_n') or 0) + (t.get('cache_n') or 0)); last.cut = end == 'length'; last.cached = t.get('cache_n') or 0
        yield last

    def _calls(self, messages):
        """A conversation with tool calls as the server reads it: what a call was given has to be text."""
        out = lambda m: dict(m, tool_calls=[dict(c, function=dict(c['function'], arguments=json.dumps(c['function']['arguments']))) for c in m['tool_calls']]) if m.get('tool_calls') else m
        return [out(m) for m in messages]

    def _given(self, messages, tools, think): return dict(messages=self._calls(messages), tools=tools, chat_template_kwargs=dict(enable_thinking=bool(think)))

    def _reply(self, path, body):
        c = None
        try:
            c, r = self._post(path, body); raw = r.read()
            if r.status != 200: raise self._refused(raw)
            return json.loads(raw)
        except (OSError, http.client.HTTPException, json.JSONDecodeError): raise Broke(STOPPED)
        finally:
            if c: c.close()

    def tokens(self, text): return self._reply('/tokenize', dict(content=text, add_special=True, parse_special=True))['tokens']

    def text(self, tokens): return self._reply('/detokenize', dict(tokens=tokens))['content']

    def size(self, messages, tools, think=False):
        """How many tokens the prompt of call() has, counted by the server itself."""
        return len(self._reply('/tokenize', dict(content=self._reply('/apply-template', self._given(messages, tools, think))['prompt'], add_special=True, parse_special=True))['tokens'])

    def call(self, messages, tools, limit, think=False, alive=None, temperature=0.0, vary=None):
        """One turn in which the model may use tools: (what it says, [(name, arguments)]). Nothing is run here. alive: called for every piece the model
        writes, so that who waits can tell a slow model from an engine that hangs."""
        said, calls = '', {}; self.told = None
        try:
            for delta, end, t in self._pieces(dict(self._given(messages, tools, think), max_tokens=int(limit), temperature=float(temperature), **(vary or {}))):
                if t: self.told = t.get('predicted_n') or 0, t.get('predicted_per_second'), (t.get('prompt_n') or 0) + (t.get('cache_n') or 0)
                self.cut = end == 'length'
                if alive: alive()
                said += delta.get('content') or ''
                for x in delta.get('tool_calls') or []:   # a call comes in pieces too: its name once, its arguments as text that goes on
                    c = calls.setdefault(x.get('index') or 0, ['', '']); f = x.get('function') or {}; c[0] += f.get('name') or ''; c[1] += f.get('arguments') or ''
            return said.strip(), [(name, json.loads(given or '{}')) for name, given in calls.values()]
        except (ValueError, RecursionError) as e:
            if isinstance(e, EngineError) and not re.search(r'does not match the expected|Invalid diff', str(e)): raise   # the engine's own words for a call it cannot read
            raise Unreadable('It wrote a tool call that cannot be read.') from None


def footprint(pid):
    """The most memory a process had at once, in bytes, as macOS accounts it (proc_pid_rusage). The mapped model file is not in it."""
    import ctypes
    b = (ctypes.c_uint64 * 64)()
    return int(b[30]) if ctypes.CDLL('/usr/lib/libproc.dylib').proc_pid_rusage(pid, 4, ctypes.byref(b)) == 0 else 0


if __name__ == '__main__' and sys.argv[1:] == ['guard']: guard()

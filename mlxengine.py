"""MLX models behind the interface every engine has (docs/RUNTIMES.md): text models run with mlx_lm, picture models with mlx_vlm.
What the model reads is made here and nowhere else: the model's own chat template, then its own tokenizer or picture processor."""
import json, os, pathlib, runpy


class Unreadable(ValueError):
    """The model wrote a tool call that nobody can read. Asking again may help."""


class Broke(ValueError):
    """MLX itself could not go on. That says nothing about the model or the question (broke: read by the workers). The text is for the owner."""
    broke = 1


def _told(run):
    """MLX's steps. When there is no memory left it says so in its own terms, with numbers of bytes; the owner gets a sentence that helps."""
    try: yield from run
    except RuntimeError as e: raise Broke('The AI engine had to stop. This Mac may be short of memory: close unused applications and try again.') from e


class Schema(ValueError): "The JSON schema of a request cannot be followed."


class Step:
    """One step of an answer, as from every engine: its text, the tokens so far, speed, size of the prompt, and whether the answer
    has used all the room it was given."""
    __slots__ = ('text', 'count', 'generation_tps', 'prompt_tokens', 'cut')

    def __init__(self, text, count, tps, prompt_tokens, cut): self.text, self.count, self.generation_tps, self.prompt_tokens, self.cut = text, count, tps, prompt_tokens, cut


def token_ids(x):
    """Token ids from apply_chat_template(tokenize=True): a plain list, or (transformers 5) a BatchEncoding holding input_ids."""
    if hasattr(x, 'keys') and 'input_ids' in x.keys(): x = x['input_ids']
    if hasattr(x, 'tolist'): x = x.tolist()
    if x and isinstance(x[0], list): x = x[0]
    return list(x)


LONGEST = 32768   # tokens a prompt may have, unless HARBOR_BENCH_LIMIT says another number


class Model:
    def __init__(self, model, processor, vision, sees=None, made=0):
        self.model, self.processor, self.vision = model, processor, vision   # vision: which library runs it
        self.made = made; self.context = min(made or LONGEST, LONGEST)       # made: the tokens the model was made for, or 0
        self.sees = vision if sees is None else sees
        self.tokenizer = processor.tokenizer if vision else processor
        t = getattr(self.tokenizer, 'chat_template', None); self.thinks = not isinstance(t, str) or '<think>' in t or 'enable_thinking' in t   # whether it can be asked to think

    def ids(self, messages, think=False, **more):
        """The exact prompt. more: tools, for the agent."""
        return token_ids(self.tokenizer.apply_chat_template(messages, tokenize=True, add_generation_prompt=True, enable_thinking=think, **more))

    def count(self, messages, think=False):
        """Tokens the model reads for these messages."""
        return len(self.ids(messages, think))

    def run(self, ids, limit, temperature=0.0, vary=None, **more):
        """MLX's own steps for a prompt without pictures. more: a prompt cache, for the agent."""
        how = self._vary(vary)
        if self.vision:
            import mlx.core as mx, mlx_vlm
            return _told(mlx_vlm.stream_generate(self.model, self.processor, '', input_ids=mx.array([ids]), max_tokens=limit, temperature=temperature, **how, **more))
        import mlx_lm
        from mlx_lm.sample_utils import make_sampler
        return _told(mlx_lm.stream_generate(self.model, self.tokenizer, ids, max_tokens=limit, sampler=make_sampler(temp=temperature, **how), **more))

    def _vary(self, vary):
        """vary: top_p, how much of the likely words may be chosen, and seed, for the same choice again. Returns what MLX is told; the seed is set here."""
        vary = vary or {}
        if vary.get('seed') is not None: import mlx.core as mx; mx.random.seed(vary['seed'])
        return dict(top_p=vary['top_p']) if vary.get('top_p') is not None else {}

    def stream(self, messages, limit, temperature=0.0, think=False, images=(), schema=None, vary=None, plain=None):
        """plain: a text to go on with, as it is, without the chat template; messages are not read then. images: opened pictures, placed before the text of the last message, or, where a message already holds {'type': 'image'}, at these places in their
        order. schema: a JSON schema the answer has to follow. The words that would break it are not there for the model to choose."""
        more = {}
        if schema is not None:
            from mlx_vlm.structured import build_json_schema_logits_processor as build
            words = self.tokenizer._tokenizer if type(self.tokenizer).__name__ == 'TokenizerWrapper' else self.tokenizer   # mlx_lm puts its own around that of transformers
            try: more = dict(logits_processors=[build(words, schema)])
            except ValueError as e: raise Schema('This JSON schema cannot be followed here: ' + ' '.join(str(e).split())[:160])
        if images:
            if not self.sees: raise ValueError('This model reads text only. Choose a model that reads pictures in Preferences, Models.')
            import mlx_vlm
            if not any(isinstance(m.get('content'), list) for m in messages): messages = messages[:-1] + [dict(role='user', content=[*({'type': 'image', 'image': im} for im in images), {'type': 'text', 'text': messages[-1]['content']}])]
            self._fits(self.ids(messages, think))   # the words; each picture adds what it needs
            prompt = self.tokenizer.apply_chat_template(messages, tokenize=False, add_generation_prompt=True, enable_thinking=think)
            return self._steps(_told(mlx_vlm.stream_generate(self.model, self.processor, prompt, image=list(images), max_tokens=limit, temperature=temperature, **self._vary(vary), **more)), limit, think)
        ids = self.ids(messages, think) if plain is None else self.tokens(plain)
        self._fits(ids); self.inside = self._inside(ids)
        return self._steps(self.run(ids, limit, temperature, **(dict(vary=vary) if vary else {}), **more), limit, think)

    def tokens(self, text):
        """The numbers of a text as this model reads it, with the mark that some models want at the beginning."""
        return token_ids(self.tokenizer.encode(text))

    def text(self, tokens):
        """The text of such numbers."""
        if any(not 0 <= n < len(getattr(self.tokenizer, '_tokenizer', self.tokenizer)) for n in tokens): raise ValueError('One of these numbers is no token of this model.')
        return self.tokenizer.decode(tokens)

    def _inside(self, ids):
        """Whether the chat template has begun the reasoning itself: then the model writes only its end mark (read by bench.py)."""
        decode = getattr(self.tokenizer, 'decode', None); return bool(decode) and str(decode(ids[-8:])).rstrip().endswith('<think>')

    def _fits(self, ids):
        if len(ids) > int(os.environ.get('HARBOR_BENCH_LIMIT', LONGEST)): raise ValueError('This is too long for this AI model to read at once. Send a shorter message or fewer files, or ask about one part at a time.')

    def room(self, limit):
        """Tokens a conversation and an answer of `limit` tokens may have together: the prompt as above, and never more than the model was made for. After
        that it writes nonsense, and the memory asked for it (fit() in models.py) ends there."""
        most = int(os.environ.get('HARBOR_BENCH_LIMIT', LONGEST)) + limit; return min(most, self.made or most)

    def size(self, messages, tools, think=False):
        """How many tokens the prompt of call() has."""
        return len(self.ids(messages, think, tools=tools))

    def call(self, messages, tools, limit, think=False, alive=None, temperature=0.0, vary=None):
        """One turn in which the model may use tools: (what it says, [(name, arguments)]). Nothing is run here. alive: called for every token, so that
        who waits can tell a slow model from an engine that hangs. told: tokens written, tokens a second, tokens read."""
        text = ''; self.told = None
        for n, r in enumerate(self.run(self.ids(messages, think, tools=tools), limit, temperature, **(dict(vary=vary) if vary else {})), 1):
            text += r.text; self.told = getattr(r, 'generation_tokens', n), getattr(r, 'generation_tps', None), getattr(r, 'prompt_tokens', None); self.cut = getattr(r, 'generation_tokens', n) >= limit
            if alive: alive()
        return self.read(text, tools)

    def calls(self):
        """The name of the form in which this model's chat template calls tools, or None."""
        from mlx_lm.tokenizer_utils import _infer_tool_parser
        return _infer_tool_parser(self.tokenizer)

    def read(self, text, tools):
        """What a finished turn says and which tools it calls, in the form of the model's own chat template: (what it says, [(name, arguments)])."""
        import importlib
        kind = self.calls()
        if not kind: raise ValueError('The chat template of this model does not say how it calls tools.')
        form = importlib.import_module('mlx_lm.tool_parsers.' + kind); start, end = form.tool_call_start, form.tool_call_end
        said, *parts = text.rpartition('</think>')[2].split(start); calls = []
        for p in parts:
            try: got = form.parse_tool_call(p.split(end)[0] if end else p, tools); calls += [(c['name'], json.loads(c['arguments']) if isinstance(c['arguments'], str) else c['arguments']) for c in (got if isinstance(got, list) else [got])]
            except Exception: raise Unreadable('It wrote a tool call that cannot be read.')   # also one without a name, or with something else in the place of its inputs
        return said.strip(), calls

    def _steps(self, run, limit, think=False):
        """With think an answer comes after </think>, from every engine. A model that knows no thinking answers at once, so the mark is put first."""
        mark = '</think>' if think and not self.thinks else ''
        for n, r in enumerate(run, 1):
            n = getattr(r, 'generation_tokens', n); yield Step(mark + r.text, n, r.generation_tps, r.prompt_tokens, n >= limit); mark = ''   # mlx_vlm ends with a step that is no token

    def close(self): self.model = self.processor = self.tokenizer = None   # MLX frees the memory when nothing holds the model


KEEP = 128 * 2**20   # bytes MLX may hold back of memory it no longer uses. Without a limit it keeps nearly a second copy of a long conversation (docs/BENCHMARKS.md); with this one it is as fast


def _made(folder):
    """The most tokens the model was made for, as its config.json says, or 0."""
    try: c = json.loads((pathlib.Path(folder) / 'config.json').read_bytes()); c = c.get('text_config') or c; n = c.get('max_position_embeddings')
    except (OSError, ValueError, AttributeError, RecursionError): return 0
    return n if type(n) is int and n >= 1024 else 0


def load(folder, vision, sees=None, adapter=None, **more):
    """A model folder. sees=False: a picture model that failed its picture test, for text only. Code that comes with a model is never run (more: only the owner's own checkpoint in their oMLX asks for it).
    adapter: the folder of a personal version (lab.py). It is checked before and after, and without it nothing is loaded in its place."""
    if not more.get('trust_remote_code'): runpy.run_path(str(pathlib.Path(__file__).resolve().with_name('doctor.py')))['safe_to_load'](folder)   # before the libraries see it: mlx_vlm runs a model_file without asking
    if not more: __import__('mlx.core').core.set_cache_limit(KEEP)   # WORK in models.py counts on it
    if vision:
        if adapter: raise ValueError('Personal versions are made for text models only.')
        import mlx_vlm
        return Model(*mlx_vlm.load(folder, **{'trust_remote_code': False, **more}), True, sees, _made(folder))
    import mlx_lm
    if adapter:
        own = runpy.run_path(str(pathlib.Path(__file__).resolve().with_name('adapter.py'))); own['sealed'](adapter, folder); m, t = mlx_lm.load(folder, adapter_path=str(adapter)); own['applied'](m, adapter)
        return Model(m, t, False, made=_made(folder))
    return Model(*mlx_lm.load(folder), False, made=_made(folder))

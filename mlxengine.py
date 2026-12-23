"""MLX models behind the interface every engine has (docs/RUNTIMES.md): text models run with mlx_lm, picture models with mlx_vlm.
What the model reads is made here and nowhere else: the model's own chat template, then its own tokenizer or picture processor."""
import json, os, pathlib, runpy


class Unreadable(ValueError):
    """The model wrote a tool call that nobody can read. Asking again may help."""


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


class Model:
    def __init__(self, model, processor, vision, sees=None):
        self.model, self.processor, self.vision = model, processor, vision   # vision: which library runs it
        self.sees = vision if sees is None else sees
        self.tokenizer = processor.tokenizer if vision else processor
        t = getattr(self.tokenizer, 'chat_template', None); self.thinks = not isinstance(t, str) or '<think>' in t or 'enable_thinking' in t   # whether it can be asked to think

    def ids(self, messages, think=False, **more):
        """The exact prompt. more: tools, for the agent."""
        return token_ids(self.tokenizer.apply_chat_template(messages, tokenize=True, add_generation_prompt=True, enable_thinking=think, **more))

    def count(self, messages, think=False):
        """Tokens the model reads for these messages."""
        return len(self.ids(messages, think))

    def run(self, ids, limit, temperature=0.0, **more):
        """MLX's own steps for a prompt without pictures. more: a prompt cache, for the agent."""
        if self.vision:
            import mlx.core as mx, mlx_vlm
            return mlx_vlm.stream_generate(self.model, self.processor, '', input_ids=mx.array([ids]), max_tokens=limit, temperature=temperature, **more)
        import mlx_lm
        from mlx_lm.sample_utils import make_sampler
        return mlx_lm.stream_generate(self.model, self.tokenizer, ids, max_tokens=limit, sampler=make_sampler(temp=temperature), **more)

    def stream(self, messages, limit, temperature=0.0, think=False, images=()):
        """images: opened pictures, placed before the text of the last message."""
        if images:
            if not self.sees: raise ValueError('This model reads text only. Choose a model that reads pictures in Preferences, Models.')
            import mlx_vlm
            messages = messages[:-1] + [dict(role='user', content=[*({'type': 'image', 'image': im} for im in images), {'type': 'text', 'text': messages[-1]['content']}])]
            self._fits(self.ids(messages, think))   # the words; each picture adds what it needs
            prompt = self.tokenizer.apply_chat_template(messages, tokenize=False, add_generation_prompt=True, enable_thinking=think)
            return self._steps(mlx_vlm.stream_generate(self.model, self.processor, prompt, image=list(images), max_tokens=limit, temperature=temperature), limit, think)
        ids = self.ids(messages, think)
        self._fits(ids)
        return self._steps(self.run(ids, limit, temperature), limit, think)

    def _fits(self, ids):
        if len(ids) > int(os.environ.get('HARBOR_BENCH_LIMIT', '32768')): raise ValueError('Request too long')

    def size(self, messages, tools, think=False):
        """How many tokens the prompt of call() has."""
        return len(self.ids(messages, think, tools=tools))

    def call(self, messages, tools, limit, think=False):
        """One turn in which the model may use tools: (what it says, [(name, arguments)]). Nothing is run here."""
        import importlib
        from mlx_lm.tokenizer_utils import _infer_tool_parser
        kind = _infer_tool_parser(self.tokenizer)
        if not kind: raise ValueError('The chat template of this model does not say how it calls tools.')
        form = importlib.import_module('mlx_lm.tool_parsers.' + kind); start, end = form.tool_call_start, form.tool_call_end
        said, *parts = ''.join(r.text for r in self.run(self.ids(messages, think, tools=tools), limit)).rpartition('</think>')[2].split(start); calls = []
        for p in parts:
            try: got = form.parse_tool_call(p.split(end)[0] if end else p, tools)
            except Exception: raise Unreadable('It wrote a tool call that cannot be read.')
            calls += [(c['name'], json.loads(c['arguments']) if isinstance(c['arguments'], str) else c['arguments']) for c in (got if isinstance(got, list) else [got])]
        return said.strip(), calls

    def _steps(self, run, limit, think=False):
        """With think an answer comes after </think>, from every engine. A model that knows no thinking answers at once, so the mark is put first."""
        mark = '</think>' if think and not self.thinks else ''
        for n, r in enumerate(run, 1):
            n = getattr(r, 'generation_tokens', n); yield Step(mark + r.text, n, r.generation_tps, r.prompt_tokens, n >= limit); mark = ''   # mlx_vlm ends with a step that is no token

    def close(self): self.model = self.processor = self.tokenizer = None   # MLX frees the memory when nothing holds the model


KEEP = 128 * 2**20   # bytes MLX may hold back of memory it no longer uses. Without a limit it keeps nearly a second copy of a long conversation (docs/BENCHMARKS.md); with this one it is as fast


def load(folder, vision, sees=None, **more):
    """A model folder. sees=False: a picture model that failed its picture test, for text only. Code that comes with a model is never run (more: only the owner's own checkpoint in their oMLX asks for it)."""
    if not more.get('trust_remote_code'): runpy.run_path(str(pathlib.Path(__file__).resolve().with_name('doctor.py')))['safe_to_load'](folder)   # before the libraries see it: mlx_vlm runs a model_file without asking
    if not more: __import__('mlx.core').core.set_cache_limit(KEEP)   # WORK in models.py counts on it
    if vision:
        import mlx_vlm
        return Model(*mlx_vlm.load(folder, **{'trust_remote_code': False, **more}), True, sees)
    import mlx_lm
    return Model(*mlx_lm.load(folder), False)

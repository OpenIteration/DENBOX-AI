"""MLX models behind the interface every engine has (docs/RUNTIMES.md): text models run with mlx_lm, picture models with mlx_vlm.
What the model reads is made here and nowhere else: the model's own chat template, then its own tokenizer or picture processor."""
import os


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
    def __init__(self, model, processor, sees):
        self.model, self.processor, self.sees = model, processor, sees
        self.tokenizer = processor.tokenizer if sees else processor

    def ids(self, messages, think=False, **more):
        """The exact prompt. more: tools, for the agent."""
        return token_ids(self.tokenizer.apply_chat_template(messages, tokenize=True, add_generation_prompt=True, enable_thinking=think, **more))

    def run(self, ids, limit, temperature=0.0, **more):
        """MLX's own steps for a prompt without pictures. more: a prompt cache, for the agent."""
        if self.sees:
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
            prompt = self.tokenizer.apply_chat_template(messages, tokenize=False, add_generation_prompt=True, enable_thinking=think)
            return self._steps(mlx_vlm.stream_generate(self.model, self.processor, prompt, image=list(images), max_tokens=limit, temperature=temperature), limit)
        ids = self.ids(messages, think)
        if len(ids) > int(os.environ.get('HARBOR_BENCH_LIMIT', '32768')): raise ValueError('Request too long')
        return self._steps(self.run(ids, limit, temperature), limit)

    def _steps(self, run, limit):
        for n, r in enumerate(run, 1): yield Step(r.text, n, r.generation_tps, r.prompt_tokens, n >= limit)

    def close(self): self.model = self.processor = self.tokenizer = None   # MLX frees the memory when nothing holds the model


def load(folder, vision, **more):
    """A model folder. Code that comes with a model is never run (more: only the owner's own checkpoint in their oMLX asks for it)."""
    if vision:
        import mlx_vlm
        return Model(*mlx_vlm.load(folder, **{'trust_remote_code': False, **more}), True)
    import mlx_lm
    return Model(*mlx_lm.load(folder), False)

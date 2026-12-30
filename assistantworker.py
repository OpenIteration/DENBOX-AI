"""The model half of assistantlink.py: keeps one model loaded and answers with it, until its input closes. It has no tools, files or network. It
runs through ./q4run with the interpreter the engine needs. HARBOR_MODEL names the model for this process alone, so the model chosen in DENBOX AI
stays as it is. The memory check and the engine lock are the business of assistantlink.py, which starts it.

In:  {n, messages, limit} for an answer, {stop: n} to end that answer at once. From desk.py also temperature; vary: top_p and seed; ends: texts that end it; pictures: PNG, JPEG or WebP in
     base64, for the places marked {type: image} in the messages; schema: a JSON schema the answer follows; tools: what the model may propose to call; count: only count.
     plain: a text to go on with, instead of messages, whose answer is given exactly as it is written; words: {text} or {tokens}, to turn one into the other.
Out: {ready, memory}, then for each answer {n, text} for every piece and {n, done} or {n, error} at its end. A proposed call is text for whoever asked; nothing runs it here."""
import json, os, pathlib, queue, runpy, signal, sys, threading
os.environ.update(HF_HUB_OFFLINE='1', TRANSFORMERS_OFFLINE='1', HF_HUB_DISABLE_TELEMETRY='1')
HERE = pathlib.Path(__file__).resolve().parent
END = '<|im_end|>'


def emit(**v): print(json.dumps(v), flush=True)


class Inbox:
    """Questions in their order, and which answer is to stop. Reading goes on while the model writes, so that Stop is seen at once."""

    def __init__(self, lines):
        self.jobs, self.stopped, self.lines = queue.Queue(), set(), lines

    def read(self):
        for line in self.lines:
            try: v = json.loads(line)
            except ValueError: continue
            if 'stop' in v: self.stopped.add(v['stop'])
            else: self.jobs.put(v)
        os._exit(0)   # nobody listens any more


class Said:
    """What may be shown of the text so far: nothing before the end of the reasoning, and no piece of a mark that is not complete yet."""

    def __init__(self): self.whole, self.sent = '', 0

    def clean(self): return self.whole.rpartition('</think>')[2].replace(END, '')

    def add(self, piece, last=False):
        self.whole += piece
        if '<think>' in self.whole and '</think>' not in self.whole: return ''
        text = self.clean().lstrip()
        if not last:   # held back: what could be the beginning of a mark
            at = max((n for n in range(1, len(END)) if text.endswith(END[:n])), default=0)
            if at: text = text[:-at]
        new = text[self.sent:]; self.sent = max(self.sent, len(text)); return new


class Written(Said):
    """For a plain text: everything as it was written, with its spaces and marks."""
    def clean(self): return self.whole
    def add(self, piece, last=False): self.whole += piece; return piece


class Until:
    """Ends an answer before the first of these texts. What could be the beginning of one is held back until that is clear."""

    def __init__(self, ends): self.ends, self.held, self.hit = ends, '', None

    def add(self, new, last=False):
        text = self.held + new; self.held = ''; at, hit = min(((n, e) for n, e in ((text.find(e), e) for e in self.ends) if n >= 0), default=(-1, None))
        if at >= 0: self.hit = hit; return text[:at]
        if not last:
            k = max((n for e in self.ends for n in range(1, len(e)) if text.endswith(e[:n])), default=0)
            if k: self.held = text[-k:]; text = text[:-k]
        return text


def memory(model):
    """Bytes the loaded model takes now, or None where that cannot be read."""
    try:
        if getattr(model, 'pid', None): return runpy.run_path(str(HERE / 'llamacpp.py'))['footprint'](model.pid)
        import mlx.core as mx
        return mx.get_active_memory()
    except Exception: return None


class Stopped(Exception): "The answer is to end now."


def propose(model, job, inbox):
    """An answer in which the model may ask for tools. It comes in one piece, because a call can be read only when it is whole."""
    n = job['n']; tools = job['tools']; names = {t['function']['name'] for t in tools}
    if hasattr(model, 'calls') and not model.calls(): raise ValueError('The chat template of this model does not say how it calls tools. Choose another model.')
    if model.size(job['messages'], tools) + job['limit'] > model.room(job['limit']): raise ValueError('This is too long for this AI model to read at once, together with the tools.')
    def alive():
        signal.alarm(120)
        if n in inbox.stopped: raise Stopped
    try: said, got = model.call(job['messages'], tools, job['limit'], False, alive=alive, temperature=job.get('temperature', 0.0), vary=job.get('vary'))
    except Stopped: return emit(n=n, done=dict(stopped=True, text=''))
    if any(name not in names or not isinstance(given, dict) for name, given in got): raise ValueError('The model called a tool that it was not given.')
    said = said.replace(END, '').strip()
    if said: emit(n=n, text=said)
    tokens, speed, read = model.told or (0, None, None); emit(n=n, done=dict(text=said, calls=[[name, given] for name, given in got], tokens=tokens, speed=round(speed, 1) if speed else None, read=read, cut=bool(model.cut), memory=memory(model)))


def answer(model, job, inbox):
    if job.get('count'): return emit(n=job['n'], done=dict(text='', tokens=0, read=model.size(job['messages'], job['tools']) if job.get('tools') else model.count(job['messages'])))
    if job.get('words'): w = job['words']; ids = model.tokens(w['text']) if 'text' in w else w['tokens']; return emit(n=job['n'], done=dict(text=model.text(ids) if 'tokens' in w else '', ids=ids, tokens=0, read=len(ids)))
    if job.get('tools'): return propose(model, job, inbox)
    if job.get('pictures'): from qwen import inline; more = dict(images=inline(job['pictures']))
    else: more = {}
    more = {**more, **{k: job[k] for k in ('schema', 'vary', 'plain') if job.get(k) is not None}}; plain = job.get('plain') is not None
    said, n, r, until, whole = Written() if plain else Said(), job['n'], None, Until(job.get('ends') or []), ''
    for r in model.stream(job['messages'], job['limit'], job.get('temperature', 0.0), False, **more):
        signal.alarm(120)   # for an engine that is silent; while it writes it may go on
        if n in inbox.stopped: return emit(n=n, done=dict(stopped=True, text=said.clean().strip()))
        new = until.add(said.add(r.text)); whole += new
        if new: emit(n=n, text=new)
        if until.hit: break
    if not until.hit:
        new = until.add(said.add('', last=True), last=True); whole += new
        if new: emit(n=n, text=new)
    emit(n=n, done=dict(text=whole if plain else whole.strip() if until.ends else said.clean().strip(), tokens=r.count if r else 0, speed=round(r.generation_tps, 1) if r else None, read=r.prompt_tokens if r else None, cut=bool(r and r.cut and not until.hit), hit=until.hit, memory=memory(model)))


def main():
    inbox = Inbox(sys.stdin); threading.Thread(target=inbox.read, daemon=True).start()
    from backends import chosen, own
    entry = chosen()
    if not own(entry.get('runtime')) or entry['runtime'] == 'omlx': raise ValueError('Only a model that DENBOX AI runs itself answers here.')
    from qwen import load4
    model, _ = load4()
    emit(ready=True, memory=memory(model))
    while True:
        job = inbox.jobs.get(); signal.alarm(240)   # reading a long question gives no sign of life
        try: answer(model, job, inbox)
        except Exception as e:
            if job.get('schema') is not None and 'LLGuidance' in str(e): emit(n=job.get('n'), error='This JSON schema cannot be followed here.', kind='Schema')   # noticed only while it writes
            else: emit(n=job.get('n'), error=str(e)[:300] if isinstance(e, (ValueError, RuntimeError)) else 'The answer stopped (%s).' % type(e).__name__, kind=type(e).__name__, **(dict(broke=1) if getattr(e, 'broke', 0) else {}))
        signal.alarm(0)


if __name__ == '__main__':
    try: main()
    except (ValueError, RuntimeError) as e: emit(failed=str(e)[:300])
    except ImportError as e: emit(failed='The engine of this model could not be loaded (%s).' % type(e).__name__)

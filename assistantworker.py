"""The model half of assistantlink.py: keeps one model loaded and answers with it, until its input closes. It has no tools, files or network. It
runs through ./q4run with the interpreter the engine needs. HARBOR_MODEL names the model for this process alone, so the model chosen in DENBOX AI
stays as it is. The memory check and the engine lock are the business of assistantlink.py, which starts it.

In:  {n, messages, limit} for an answer, {stop: n} to end that answer at once.
Out: {ready, memory}, then for each answer {n, text} for every piece and {n, done} or {n, error} at its end."""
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


def memory(model):
    """Bytes the loaded model takes now, or None where that cannot be read."""
    try:
        if getattr(model, 'pid', None): return runpy.run_path(str(HERE / 'llamacpp.py'))['footprint'](model.pid)
        import mlx.core as mx
        return mx.get_active_memory()
    except Exception: return None


def answer(model, job, inbox):
    said, n, r = Said(), job['n'], None
    for r in model.stream(job['messages'], job['limit'], 0.0, False):
        signal.alarm(120)   # for an engine that is silent; while it writes it may go on
        if n in inbox.stopped: return emit(n=n, done=dict(stopped=True, text=said.clean().strip()))
        new = said.add(r.text)
        if new: emit(n=n, text=new)
    new = said.add('', last=True)
    if new: emit(n=n, text=new)
    emit(n=n, done=dict(text=said.clean().strip(), tokens=r.count if r else 0, speed=round(r.generation_tps, 1) if r else None, read=r.prompt_tokens if r else None, cut=bool(r and r.cut), memory=memory(model)))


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
        except Exception as e: emit(n=job.get('n'), error=str(e)[:300] if isinstance(e, (ValueError, RuntimeError)) else 'The answer stopped (%s).' % type(e).__name__, **(dict(broke=1) if getattr(e, 'broke', 0) else {}))
        signal.alarm(0)


if __name__ == '__main__':
    try: main()
    except (ValueError, RuntimeError) as e: emit(failed=str(e)[:300])
    except ImportError as e: emit(failed='The engine of this model could not be loaded (%s).' % type(e).__name__)

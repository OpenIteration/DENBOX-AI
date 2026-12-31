"""The model half of Linked Artifacts on the Mac: one job in, one answer out, then it ends. It runs through ./q4run with the interpreter the engine
needs, and only with a model that DENBOX runs itself. It reads {prompts: [{name, text, limit}]} and writes {status} lines, {outputs: {name: reply}} for each reply
as soon as it is complete, and {error} if it could not go on. It holds no tools and reads no file of the owner: linked_extract.py checks what comes back."""
import fcntl, json, os, runpy, signal, sys, traceback
os.environ.update(HF_HUB_OFFLINE='1', TRANSFORMERS_OFFLINE='1', HF_HUB_DISABLE_TELEMETRY='1')


def emit(**v):
    print(json.dumps(v), flush=True)


def ask(model, text, limit):
    out = ''
    for r in model.stream([dict(role='user', content=text)], limit, 0.0, False):
        out += r.text
        signal.alarm(480)   # the limit is for an engine that is silent
    return out.rpartition('</think>')[2].replace('<|im_end|>', '').strip()


def main():
    job = json.loads(sys.stdin.readline())
    emit(status='Waiting for the model')
    gate = open('gpu.lock', 'w')
    fcntl.flock(gate, fcntl.LOCK_EX)
    signal.alarm(480)
    try:
        from backends import chosen, need, own, tokens
        entry = chosen()
        if not own(entry.get('runtime')): return emit(error='Only a model that DENBOX runs on this Mac reads these files.')
        emit(used=entry.get('key'))   # which model answers here, for the owner of the job to compare
        size = max((tokens(p['text']) + p['limit'] for p in job['prompts']), default=0)
        runpy.run_path('resources.py')['admit'](*need(entry, size))
        emit(status='Loading the model')
        from qwen import load4
        model, _ = load4()
        emit(status='Reading your files')
        for p in job['prompts']: emit(outputs={p['name']: ask(model, p['text'], p['limit'])})
    except (ValueError, RuntimeError) as e: emit(error=str(e))   # these are written for the owner
    except Exception as e:
        traceback.print_exc()
        emit(error='The model could not be used (%s).' % type(e).__name__)


if __name__ == '__main__':
    main()

"""The engines that can run a model, by ID. This is the one list: the hub (models.py), the workers (qwen.py, coordinator.py)
and the doctor's advice all ask here. A record whose ID is missing, damaged or not in the list runs nothing: there is no
default engine and no fallback, only a message that says how to repair the choice (docs/RUNTIMES.md)."""
import json, os, pathlib, runpy

BUILTIN = 'denbox-runtime/bin/python3'
OMLX = 'oMLX.app/Contents/MacOS/omlx-cluster-python'   # the owner's private installation; q4run starts it only when named
ENGINES = {
    'bundled': dict(name='the built-in MLX engine', needs=BUILTIN),
    'llama': dict(name='the built-in llama.cpp engine', needs='denbox-runtime/llama/llama-server'),   # GGUF files (llamacpp.py)
    'omlx': dict(name='your own oMLX', needs=OMLX),
    'cloud': dict(name='Hugging Face', needs=None, own=False),
    'ollama': dict(name='Ollama', needs=None, own=False),   # a program the owner runs and connected (servers.py)
    'lmstudio': dict(name='LM Studio', needs=None, own=False),
}
REPAIR = ' Open Preferences, Models and choose a model.'
DAMAGED = 'The record of the chosen model is damaged, so nothing was loaded.' + REPAIR


class EngineError(ValueError):
    """The model cannot run as recorded. The text is for the owner."""


def fault(entry):
    """What is wrong with the engine a record names, or ''."""
    if not isinstance(entry, dict): return DAMAGED
    r = entry.get('runtime')
    if r == 'none': return 'No AI model is chosen.' + REPAIR   # what the hub writes when the model in use was removed
    if not isinstance(r, str) or not r: return 'The record of this model does not say which engine runs it, so nothing was loaded.' + REPAIR
    if r not in ENGINES:
        return 'This model is recorded for an engine this DENBOX AI does not have (“%s”), so nothing was loaded.' % ''.join(c for c in r if c.isprintable())[:24] + REPAIR
    return ''


def own(engine):
    """Whether DENBOX runs this engine itself, on this Mac. Only then is it certain where a conversation goes, so only these answer
    legal cases, Knowledge, live voice and coding tasks. An unknown engine is not one of them."""
    return engine in ENGINES and ENGINES[engine].get('own', True)


def need(entry):
    """GB of free memory wanted before an answer: what this program itself will use. Another program counts its own."""
    if not own(entry.get('runtime')): return 1
    return runpy.run_path(str(pathlib.Path(__file__).resolve().parent / 'llamacpp.py'))['need'](entry) if entry['runtime'] == 'llama' else 25


def present(engine):
    """Whether what the engine needs is on this Mac (paths in the data folder)."""
    needs = ENGINES[engine]['needs']
    return needs is None or pathlib.Path(needs).exists()


def chosen():
    """The checked record of the model for this process: the one given for this answer alone, or the one chosen in the app."""
    one = os.environ.get('HARBOR_MODEL')
    try: entry = json.loads(one if one else pathlib.Path('active-model.json').read_text())
    except FileNotFoundError: raise EngineError('No AI model is chosen.' + REPAIR)
    except (OSError, ValueError, RecursionError): raise EngineError(DAMAGED)
    bad = fault(entry)
    if bad: raise EngineError(bad)
    r = entry['runtime']
    if not present(r):
        raise EngineError('This model runs with your own oMLX, which is not on this Mac now.' + REPAIR if r == 'omlx' else
                          'This copy of DENBOX AI is missing %s. Download the app again.' % ENGINES[r]['name'])
    if r in ('ollama', 'lmstudio') and not all(isinstance(entry.get(k), str) and entry[k] for k in ('model', 'address')): raise EngineError(DAMAGED)
    if own(r) and r != 'omlx' and not (isinstance(entry.get('path'), str) and entry['path']): raise EngineError(DAMAGED)
    if r == 'llama' and not all(isinstance(n, str) and n and '/' not in n for n in (entry.get('file'), entry.get('mmproj') or 'none')): raise EngineError(DAMAGED)
    return entry

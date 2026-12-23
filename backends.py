"""The engines that can run a model, by ID. This is the one list: the hub (models.py), the workers (qwen.py, coordinator.py)
and the doctor's advice all ask here. A record whose ID is missing, damaged or not in the list runs nothing: there is no
default engine and no fallback, only a message that says how to repair the choice (docs/RUNTIMES.md)."""
import json, os, pathlib

BUILTIN = 'denbox-runtime/bin/python3'
OMLX = 'oMLX.app/Contents/MacOS/omlx-cluster-python'   # the owner's private installation; q4run starts it only when named
ENGINES = {
    'bundled': dict(name='the built-in MLX engine', needs=BUILTIN),
    'llama': dict(name='the built-in llama.cpp engine', needs='denbox-runtime/llama/llama-server'),   # GGUF files (llamacpp.py)
    'omlx': dict(name='your own oMLX', needs=OMLX),
    'cloud': dict(name='Hugging Face', needs=None),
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
    if r not in ('cloud', 'omlx') and not (isinstance(entry.get('path'), str) and entry['path']): raise EngineError(DAMAGED)
    if r == 'llama' and not (isinstance(entry.get('file'), str) and entry['file'] and '/' not in entry['file']): raise EngineError(DAMAGED)
    return entry

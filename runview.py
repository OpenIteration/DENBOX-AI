"""“How this answer was made”: what is kept with one answer, what was measured, and what the app can look up now about the model that wrote it. Read only. A fact that nobody
recorded is said to be not known; it is not filled in from the settings of today. Nothing here is a thought of the model, a key or the hidden instructions."""
import json, pathlib, re
P = pathlib.Path; KEPT, MEASURED, NOW, UNKNOWN = 'kept with the answer', 'measured', 'as it is installed now', 'not known'
ENGINES = dict(bundled='MLX, built in', llama='llama.cpp, built in', omlx='your own oMLX', ollama='Ollama', lmstudio='LM Studio', cloud='a cloud provider')
ENDS = dict(done='completed', ok='completed', failed='failed', refused='refused', declined='refused', skipped='cancelled', stopped='cancelled')   # every other word a task wrote: unknown


class Denied(ValueError):
    """The text is for the owner."""


def whole(v): return v if type(v) is int and v >= 0 else None
def number(v): return v if type(v) in (int, float) and 0 <= v < 1e12 else None
def count(n, one): return '%s %s%s' % (format(n, ','), one, '' if n == 1 else 's')


def config(entry):
    """What the files of the model say about it. Only a few plain values, whatever else stands there."""
    try:
        f = P(str(entry.get('path') or '')) / 'config.json'
        if not entry.get('path') or f.stat().st_size > 2**20: return {}
        c = json.loads(f.read_text()); c = c if isinstance(c, dict) else {}
    except (OSError, ValueError, RecursionError): return {}
    inner = c.get('text_config') if isinstance(c.get('text_config'), dict) else {}; q = c.get('quantization') or inner.get('quantization'); kind = c.get('model_type')
    return dict(family=kind if isinstance(kind, str) and re.fullmatch(r'[\w.-]{1,40}', kind) else None, bits=q.get('bits') if isinstance(q, dict) and type(q.get('bits')) is int else None, layers=whole(c.get('num_hidden_layers') or inner.get('num_hidden_layers')), plain=bool(c) and not q)


def made(turn, room, entry=None, steps=None, tools=()):
    """turn: dict(id, room, kind, stats, files, attached). room: the chat that is open. An answer of another chat is not shown, whoever asks.
    entry: the record of the model as it is installed now, if it still is. steps: those of a task. tools: the real entries of toolindex.py, for the names."""
    if not turn or turn['room'] != room: raise Denied('That answer does not belong to the open chat.')
    try: s = json.loads(turn['stats'] or '{}')
    except ValueError: s = {}
    s = s if isinstance(s, dict) else {}; e = entry or {}; c = config(e) if e else {}; use = s.get('compute') if isinstance(s.get('compute'), dict) else {}; took = use.get('took') if isinstance(use.get('took'), dict) else {}; own = e.get('runtime') in ('bundled', 'llama')
    row = lambda name, value, how, why='': dict(name=name, value=None if value is None else str(value)[:300], how=UNKNOWN if value is None else how, why=why if value is None else '')
    model = [row('Model', s.get('model'), KEPT, 'This answer was kept without the name of its model.'), row('Family', c.get('family') or e.get('family'), NOW, 'Its files do not say it, or it is no longer installed.'), row('Run by', ENGINES.get(e.get('runtime')), NOW, 'The model is no longer in the list.'),
             row('Revision', e.get('commit') if isinstance(e.get('commit'), str) and e['commit'] else None, NOW, 'No exact revision is recorded for it.'),
             row('Weights stored in', '%d bits' % c['bits'] if c.get('bits') else e.get('variant') or ('full size, not quantized' if c.get('plain') else None), NOW, 'Its files do not say it.')]
    if e.get('adapter'): model.append(row('Your version', 'the base model with trained numbers of yours, ' + str(e.get('commit') or ''), NOW))
    read, wrote, limit = whole(s.get('read')), whole(s.get('tokens')), whole(took.get('context'))
    room_ = [row('Read', None if read is None else count(read, 'token'), MEASURED, 'The engine did not count them.'), row('Written', None if wrote is None else count(wrote, 'token'), MEASURED, 'The engine did not count them.'),
             row('Room for the conversation', None if limit is None else count(limit, 'token'), 'what the engine took', 'It is recorded only for answers with settings from Compute.')]
    if s.get('older'): room_.append(row('Left out', 'older messages did not fit and were not sent', KEPT))
    if s.get('cut'): room_.append(row('End', 'the answer reached its length limit', KEPT))
    first, speed, memory, load = (number(s.get(k)) for k in ('first', 'speed', 'memory', 'load'))
    cost = [row('Loading the model', None if load is None else '%.1f s' % load if load else 'it was loaded already', MEASURED, 'Only measured for engines built into DENBOX AI.'), row('Until the first word', None if first is None else '%.1f s' % first, MEASURED, 'It was not measured for this answer.'),
            row('Speed', None if speed is None else '%s tokens per second' % speed, MEASURED, 'It was not measured for this answer.'), row('Memory', None if memory is None else '%s GB' % memory, MEASURED, 'It was not measured for this answer.'),
            row('Share of processor and graphics chip', None, '', 'macOS gives no share for one answer, so none is shown.')]
    sources = [dict(n=x.get('n'), name=str(x.get('name') or '')[:200], place=str(x.get('place') or '')[:80]) for x in s.get('sources') or [] if isinstance(x, dict)][:60]; count_files = lambda t: len([x for x in json.loads(t or '[]')])
    names = {(t['modes'][0] if len(t['modes']) == 1 else '', t['name']): t['id'] for t in tools if t['modes']}; names.update({(m, t['name']): t['id'] for t in tools for m in t['modes']})
    acts = [dict(tool=names.get((s.get('mode'), x.get('name'))) or str(x.get('name') or '')[:80], target=str(x.get('target') or '')[:160], state=ENDS.get(x.get('state'), 'unknown')) for x in steps or [] if isinstance(x, dict)][:200]
    where = 'stayed on this Mac' if own else 'went to %s' % ENGINES[e['runtime']] if e.get('runtime') in ENGINES else None
    given = [row('Your message and this chat', where, 'by the engine this model has now', 'Which engine ran the model is no longer recorded.'), row('Files sent with it', count(count_files(turn['attached']), 'file') if count_files(turn['attached']) else 'none', KEPT), row('Passages from Knowledge', count(len(sources), 'passage') if sources else 'none', KEPT)]
    if isinstance(s.get('skill'), str): given.append(row('Skill', s['skill'], KEPT))
    return dict(v=1, id=turn['id'], kind=turn['kind'] or '', mode=s.get('mode') if turn['kind'] else '', run=whole(s.get('run')), status='kept', groups=[dict(name='The model', rows=model), dict(name='What it was given', rows=given), dict(name='Length', rows=room_), dict(name='What it took', rows=cost)],
                sources=sources, tools=acts, asked=bool(turn['kind']), local=own, learned=False)

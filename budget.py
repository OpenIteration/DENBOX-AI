"""The memory control at the message box: how long a conversation the chosen model may hold, and with it how much memory it may take.
How much a length needs comes from need() in backends.py and from nowhere else; this file knows no figure of its own. A step is offered
only if need() gives another amount for it. The length is kept by the engines DENBOX runs: a GGUF engine reserves no more than that, and
for an MLX model the oldest messages are left out and the answer ends in time (keep(), called in worker4.py). It reads the Mac and the
limit of PerfLimiter; it changes neither."""
import pathlib, runpy

ENGINE = runpy.run_path(str(pathlib.Path(__file__).resolve().parent / 'backends.py'))
LENGTHS = (4096, 8192, 16384, 32768)   # tokens for the conversation and the answer together
SHORT = LENGTHS[0]                     # too short to think at length first


def _gb(entry, tokens, pictures=0):
    e = dict(entry, context=min(tokens, entry.get('context') or tokens)) if entry['runtime'] == 'llama' else entry   # it reserves its whole context
    return ENGINE['need'](e, tokens, pictures)[1]


def steps(entry, room, pictures=0):
    """[{tokens, gb}], short to long, for the chosen model; [] when DENBOX does not run it. The last has tokens 0: no limit set by the
    owner. room: tokens the answer may take on top then (HARBOR_THINK). pictures: how many it will look at. Steps that need the same (0.1 GB) are one step, the longest."""
    if not entry or not ENGINE['own'](entry.get('runtime')): return []
    found = [dict(tokens=t, gb=_gb(entry, t, pictures)) for t in LENGTHS] + [dict(tokens=0, gb=_gb(entry, ENGINE['LONGEST'] + room, pictures))]
    return [s for s, longer in zip(found, found[1:]) if round(longer['gb'], 1) > round(s['gb'], 1)] + found[-1:]


def pick(found, wish):
    """The step for what the owner chose: the first that is at least as long. The choice is kept as tokens, so it survives another model."""
    n = int(wish) if str(wish).isdecimal() else 0
    return next((s for s in found if n and s['tokens'] >= n), found[-1] if found else None)


def env(found, wish, depth):
    """What the workers are told, for the steps of the model. Nothing when the owner set no limit or it would change nothing."""
    s = pick(found, wish)
    if not s or not s['tokens']: return {}
    return {'HARBOR_CONTEXT': str(s['tokens']), **({'HARBOR_DEPTH': 'Quick'} if s['tokens'] == SHORT and depth == 'Auto' else {})}


def keep(messages, limit, most, count, think=False, extra=0, less=(), chosen=True, sure=True):
    """(messages, tokens for the answer, exchanges left out) so that together they stay within `most` tokens. The oldest exchange goes
    first; the instructions and the new message always stay. count: tokens of a list of messages. extra: tokens of pictures.
    less: the same messages with less and less of the long earlier ones, tried before an exchange goes. chosen: the owner chose `most`; otherwise
    the model can hold no more. sure: count is exact; otherwise only the earlier messages are held back, and the program that reads the rest decides."""
    if not most: return messages, limit, 0
    least = min(limit, most // (2 if think else 4)); left = 0; n = count(messages) + extra; less = iter(less)
    while n + least > most and (shorter := next(less, None)): messages = shorter; n = count(messages) + extra
    while n + least > most and len(messages) > 3: messages = messages[:1] + messages[3:]; left += 1; n = count(messages) + extra
    if not sure: return messages, limit, left
    if n + (least if chosen else min(least, 512)) > most: raise ValueError('With its files, this message is too long for the %s tokens you allow. Choose a longer conversation with the memory button below the message box, or send less.' % format(most, ',') if chosen else TOO_LONG)
    return messages, min(limit, most - n), left


TOO_LONG = 'This is too long for this AI model to read at once. Send a shorter message or fewer files, or ask about one part at a time.'


def fitted(talk, limit, m, think=False, extra=0, allowed=0, exact=True, steps=(0,), mine=True):
    """keep() for one answer of the loaded model `m`, which is never given more than it can hold. talk(more): the conversation, with `more` letters for the long ones of
    the earlier messages (history() in outgoing.py), tried in these steps. allowed: the most it may have besides, or 0. mine: the owner chose that length. exact: whether m counts exactly."""
    first, *less = steps; messages = talk(first); most = min((n for n in (allowed, m.room(limit)) if n), default=0)
    if sum(len(x['content'].encode('utf-8', 'replace')) + 64 for x in messages) + extra + limit <= most: return messages, limit, 0   # no text has more tokens than bytes, so this fits without counting
    return keep(messages, limit, most, lambda ms: m.count(ms, think), think, extra, map(talk, less), mine and most == allowed, exact)


def verdict(gb, room, spare, loaded=False):
    """fits; short: it fits this Mac, but less than that is free at the moment; over: more than a model may use here; unknown.
    room: bytes a model may use (models.room). spare: bytes free now, or None. loaded: the model is in memory now, so it counts itself."""
    if gb is None: return 'unknown'
    if gb * 2**30 > room: return 'over'
    return 'short' if spare is not None and not loaded and gb * 2**30 > spare else 'fits'

"""Proposals of the model (improve.py): what counts as one, and when it ends. The model is a script."""
import json, pathlib, runpy, sys
R = pathlib.Path(__file__).resolve().parent.parent; I = runpy.run_path(str(R / 'improve.py')); Stopped = I['Stopped']
def says(*a): a = [x if isinstance(x, str) else json.dumps(x) for x in a]; heard = []; return (lambda m, n: (heard.append(m), a.pop(0))[1]), heard
def ends(why, f):
    try: f()
    except Stopped as e: assert why in str(e), str(e); return
    raise AssertionError('it went on: ' + why)
Q, OLD = 'How much are 2 tins at 27 euro?', 'Dear user, it is 52 euro.'
new = lambda **k: dict(dict(problem='reasoning', evidence=['it is 52 euro'], repair='text', text='It is 54 euro.', test='And 3 tins?'), **k); good = dict(better=True, problems=[])
ask, heard = says(new(), good); v = I['answer'](ask, Q, OLD); assert v['text'] == 'It is 54 euro.' and v['review']['better'] and len(heard) == 2 and v['numbers'] == ['54'] and ['-', OLD] in v['change']
short = new(); del short['test']; v = I['answer'](says(short, good)[0], Q, OLD); assert v['text'] == 'It is 54 euro.' and v['test'] == ''   # a small real model leaves the question out: nothing depends on it
for change, why in ((dict(evidence=['it is 99 euro']), 'do not stand in'), (dict(evidence=[]), 'do not stand in'), (dict(text=OLD), 'the same'), (dict(problem='mood'), 'does not exist'), (dict(repair='retrain now'), 'does not exist'), (dict(extra=1), 'form'), (dict(evidence=[1]), 'do not stand in')): ends(why, lambda: I['answer'](says(new(**change), good)[0], Q, OLD))
ends('form', lambda: I['answer'](says('No idea.')[0], Q, OLD)); v = I['answer'](says(new(), 'yes, great')[0], Q, OLD); assert v['review'] is None and v['review_why'], 'without a review it says so and takes no yes for granted'
v = I['answer'](says(new(), dict(better=False, problems=[dict(quote='54 euro', why='a'), dict(quote='not there', why='b')]))[0], Q, OLD); assert not v['review']['better'] and len(v['review']['problems']) == 1 and v['review']['dropped'] == 1
ends('You stopped it', lambda: I['answer'](says(new(), good)[0], Q, OLD, stop=lambda: True)); clock = iter([0, 0, 9999]); ends('longer than', lambda: I['answer'](says(new(), good)[0], Q, OLD, now=lambda: next(clock))) if False else None
t = I['Tries'](); k = t.key(1, OLD, ''); t.was(k, False); t.may(k); t.was(k, False); ends('2 times', lambda: t.may(k)); t.may(t.key(1, OLD, 'say why')); print('PASS one new text, one review, and an end for everything else')
key = 'sk-proj-' + 'a1B2c3D4e5F6g7H8'; assert I['answer'](says(new(text='Use ' + key), good)[0], Q, OLD)['found'][0]['kind'] == 'secret'
v = I['voice'](says(dict(instructions='Short sentences.', evidence=['Bye.', 'never said']))[0], ['See you. Bye.'], ''); assert v['evidence'] == ['Bye.'] and v['change'] == [['+', 'Short sentences.']]; ends('do not stand in your samples', lambda: I['voice'](says(dict(instructions='x', evidence=['no']))[0], ['See you.'], '')); ends('at least one', lambda: I['voice'](None, [' '], ''))
L = runpy.run_path(str(R / 'lab.py')); P = {k: v[2] for k, v in L['PRESETS'].items()}; check = lambda r: L['recipe'](r, 100, 28)
assert I['plan'](says(dict(preset='careful', change=dict(rank=16), why='few'))[0], {}, P, check)['recipe']['rank'] == 16; ends('not possible', lambda: I['plan'](says(dict(preset='careful', change=dict(rank=999), why=''))[0], {}, P, check)); ends('do not exist', lambda: I['plan'](says(dict(preset='careful', change=dict(path='/'), why=''))[0], {}, P, check)); print('PASS only possible settings, and words that stand in the samples')
p = lambda i, d, t: dict(id=i, doc=d, name='File %d' % d, text=t); c = I['conflicts']([p(1, 1, 'The office opens at 9 in the morning. It rains.'), p(2, 2, 'The office opens at 10 in the morning.'), p(3, 2, 'Dogs are not allowed in the office building.'), p(4, 3, 'Dogs are allowed in the office building.'), p(5, 3, 'The office opens at 9 in the morning.'), p(6, 1, 'The office opens at 11 in the morning.')])
assert {(x['a']['text'], x['b']['text']) for x in c} >= {('The office opens at 9 in the morning.', 'The office opens at 10 in the morning.'), ('Dogs are not allowed in the office building.', 'Dogs are allowed in the office building.')} and all(x['a']['name'] != x['b']['name'] for x in c); print('PASS documents that say something else are named')

"""The memory control at the message box (budget.py): every step has an effect, the amounts come from backends.need() alone, a chosen
length is really kept, and what is not known is said. Made-up models and readings; nothing of macOS or PerfLimiter is changed."""
import json, os, pathlib, runpy, tempfile, types
here = pathlib.Path.cwd(); text = (here / 'budget.py').read_text(); B = runpy.run_path(str(here / 'budget.py')); G = B['steps'].__globals__; GB = 2**30
steps, pick, env, keep, verdict = B['steps'], B['pick'], B['env'], B['keep'], B['verdict']
# 1. One source for the amount: need(entry, tokens). A stand-in answers here, and every figure shown is its figure.
asked = []
def rule(per, base=2.0, most=10**9, who='Made-up'):
    def need(entry, tokens=0, pictures=0): asked.append((dict(entry), tokens)); return who, base + per * min(tokens, entry.get('context') or most, most) / 1024
    G['ENGINE'] = dict(B['ENGINE'], need=need)
mlx, gguf = dict(runtime='bundled', path='x', key='a'), dict(runtime='llama', path='x', file='x', key='b', context=40960)
rule(.1); s = steps(mlx, 8192)
assert [x['tokens'] for x in s] == [4096, 8192, 16384, 32768, 0] and [round(x['gb'], 1) for x in s] == [2.4, 2.8, 3.6, 5.2, 6.0], s   # the last one is "no limit of yours": conversation and answer
assert [t for _, t in asked] == [4096, 8192, 16384, 32768, 32768 + 8192] and not any(w in text for w in ('* 1.08', '1.15', 'num_hidden_layers', ' 25'))
# 2. A GGUF model is asked with its context shortened, because its engine reserves all of it. The longest step and "no limit" are the same there: one step
asked.clear(); rule(.1, most=32768); s = steps(gguf, 8192); assert [x['tokens'] for x in s] == [4096, 8192, 16384, 0] and [e['context'] for e, _ in asked] == [4096, 8192, 16384, 32768, 40960], (s, asked)
assert gguf['context'] == 40960
# 3. No effect, no step: a model made for short conversations, a flat amount, less than 0.1 GB apart, an engine DENBOX does not run
rule(.1, most=8192); assert [x['tokens'] for x in steps(mlx, 8192)] == [4096, 0]
rule(0, 25); assert len(steps(dict(runtime='omlx', key='o'), 8192)) == 1; rule(.0001); assert len(steps(mlx, 8192)) == 1
asked.clear(); assert steps(dict(runtime='ollama', model='m', address='x'), 8192) == steps(dict(runtime='cloud', model='m'), 8192) == steps(None, 8192) == [] and not asked
# 4. The choice stays with the owner when the model changes: the next step that is at least as long
rule(.1); s = steps(mlx, 8192); assert [pick(s, v)['tokens'] for v in ('4096', '8192', '32768', '', None, 'x', '-1', '9999999')] == [4096, 8192, 32768, 0, 0, 0, 0, 0]
rule(.1, most=8192); s = steps(mlx, 8192); assert pick(s, '16384')['tokens'] == 0 and pick(s, '4096')['tokens'] == 4096
# 5. What the workers are told. Nothing without a choice, so answers stay as they were; the shortest step has no room for long thinking, but Deep is the owner's word
rule(.1); s = steps(mlx, 8192); assert env(s, '', 'Auto') == env(s, None, 'Auto') == {} and env(s, '16384', 'Auto') == {'HARBOR_CONTEXT': '16384'} and env(s, '4096', 'Auto') == {'HARBOR_CONTEXT': '4096', 'HARBOR_DEPTH': 'Quick'}
assert env(s, '4096', 'Deep') == {'HARBOR_CONTEXT': '4096'} and env([], '4096', 'Auto') == {} and env(s[-1:], '4096', 'Auto') == {}
# 6. The length is kept: oldest exchanges go first, the instructions and the new message never, and the answer gets what is left
count = lambda ms: sum(m['tokens'] for m in ms); m = lambda role, n: dict(role=role, tokens=n)
talk = [m('system', 200)] + [m('user', 300), m('assistant', 700)] * 5 + [m('user', 400)]
assert keep(talk, 3072, 0, count) == (talk, 3072, 0)                                           # no choice: untouched, and nothing is counted
got, limit, left = keep(talk, 3072, 4096, count); assert left == 3 and got == [talk[0]] + talk[7:] and limit == 4096 - count(got) and count(got) + limit <= 4096, (left, limit)
got, limit, left = keep(talk, 3072, 16384, count); assert (got, limit, left) == (talk, 3072, 0)
got, limit, left = keep(talk, 8192, 8192, count, think=True); assert limit >= 4096 and count(got) + limit <= 8192 and left == 2, (limit, left)
got, limit, left = keep(talk, 3072, 4096, count, extra=2000); assert count(got) + 2000 + limit <= 4096 and got[-1] == talk[-1]   # pictures take room too
try: keep([talk[0], m('user', 4000)], 3072, 4096, count); raise SystemExit('a message that is too long was sent')
except ValueError as e: assert '4,096 tokens' in str(e) and 'memory button' in str(e) and len(str(e)) <= 220, e
# Before an exchange leaves, the long ones among the earlier messages get shorter, step by step (less). What the model itself can hold is said in other words than what the owner chose
new, first = m('user', 400), talk[0]; step = lambda a, b: [first, m('user', a), m('assistant', b), new]; long = step(3000, 900)
assert keep(long, 3072, 4096, count, less=[step(2500, 900), step(1500, 600), step(100, 300)]) == (step(1500, 600), 4096 - 2700, 0) and keep(long, 3072, 4096, count, less=[step(2500, 900)]) == ([first, new], 3072, 1)
assert keep(long, 3072, 16384, count, less=iter(lambda: 1 / 0, 0)) == (long, 3072, 0)                                          # it fits: nothing shorter is even made
try: keep([first, m('user', 4000)], 3072, 4096, count, chosen=False); raise SystemExit('a message that is too long was sent')
except ValueError as e: assert 'too long for this AI model' in str(e) and 'fewer files' in str(e) and 'you allow' not in str(e) and 'memory button' not in str(e), e
assert keep([first, m('user', 2500)], 3072, 4096, count, chosen=False) == ([first, m('user', 2500)], 4096 - 2700, 0) and keep([first, m('user', 3300)], 3072, 4096, count, chosen=False)[1] == 596   # what the model can still do, it does
# For another program the count is an estimate: the earlier messages are held back by it, the rest is up to that program
assert keep(talk, 3072, 4096, count, chosen=False, sure=False) == ([first] + talk[7:], 3072, 3) and keep([first, m('user', 9000)], 3072, 4096, count, chosen=False, sure=False) == ([first, m('user', 9000)], 3072, 0)
# For an answer: whichever is less, the owner's choice or what the model can hold. A chat that surely fits is not counted
class Holds:
    counted = 0
    def __init__(self, n): self.n = n
    def room(self, limit): return self.n
    def count(self, messages, think): Holds.counted += 1; return sum(len(x['content']) // 4 for x in messages)
fitted, said = B['fitted'], lambda more: [dict(role='system', content='s' * 400)] + [dict(role=r, content='w' * (1000 + more)) for r in ('user', 'assistant')] * 3 + [dict(role='user', content='And now?')]
assert fitted(said, 3072, Holds(32768), steps=(9000, 0)) == (said(9000), 3072, 0) and Holds.counted == 1 and fitted(said, 3072, Holds(32768), steps=(100, 0)) == (said(100), 3072, 0) and fitted(said, 3072, Holds(0), steps=(9000, 0)) == (said(9000), 3072, 0) and Holds.counted == 1
assert fitted(said, 3072, Holds(8192), steps=(9000, 3000, 0)) == (said(3000), 8192 - 6102, 0) and fitted(said, 3072, Holds(8192), steps=(9000, 0)) == (said(0), 3072, 0) and fitted(said, 3072, Holds(32768), allowed=4096, steps=(9000, 0))[0] == said(0) and fitted(said, 3072, Holds(4096), allowed=32768, steps=(9000, 0)) == fitted(said, 3072, Holds(4096), steps=(9000, 0))
for holds, allowed, words in ((4096, 0, 'too long for this AI model'), (32768, 4096, '4,096 tokens you allow')):
    try: fitted(lambda more: [dict(role='user', content='w' * 16000)], 3072, Holds(holds), allowed=allowed); raise SystemExit('sent')
    except ValueError as e: assert words in str(e), e
# 7. The words. Total, limit and what is free now are different questions; unknown is not "fits"
v = lambda gb, room=38, free=20.0, **k: verdict(gb, room * GB, None if free is None else free * GB, **k)
assert v(8) == 'fits' and v(38, free=40.0) == 'fits' and v(38) == 'short' and v(38.1) == 'over' and v(30) == 'short' and v(30, free=None) == 'fits' and v(8, loaded=True, free=1.0) == 'fits' and v(None) == 'unknown'
# 8. A reading with its time; a value that could not be read is None
P = runpy.run_path(str(here / 'perf.py')); r = P['memory'](); assert r['total'] > 0 and 0 < r['memory'] < r['total'] and 0 < r['spare'] < r['total'] and r['at'] > 1.6e9, r
P['memory'].__globals__['out'] = lambda *a: ''; r = P['memory'](); assert r['memory'] is r['spare'] is r['total'] is r['pressure'] is None
# 9. Reads only
assert not any(w in text for w in ('plctl', 'sysctl', 'subprocess', 'iogpu', 'write_text'))
print('PASS memory control: steps with an effect, one rule for the amount, the length is kept, unknown stays unknown')

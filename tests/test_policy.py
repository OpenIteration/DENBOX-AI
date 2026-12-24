"""DENBOX adapts to this Mac (perf.Policy): with a clock and readings made up here. No heat, no load, no battery is touched."""
import ast, json, pathlib, re, runpy, types
F = runpy.run_path('perf.py'); Policy = F['Policy']; B, M, S = F['MODES']; OK = dict(heat=0, low=False, pressure=1, battery=80, plugged=True)
class Mac:
    """A policy, its clock, and the mode the owner chose."""
    def __init__(self, on=True, held=False, mode=B): self.t = 5e4; self.p = Policy(on, held, lambda: self.t); self.mode = mode; self.said = []; self.flips = 0; self.look()
    def look(self, **r):
        was = self.p.effect(self.mode)[0]; self.p.see({**OK, **r}, self.mode); self.said += self.p.news(); self.flips += was != self.now; return self
    def run(self, seconds, step=20, **r):
        for _ in range(int(seconds // step)): self.t += step; self.look(**r)
        return self
    now = property(lambda self: self.p.effect(self.mode)[0]); waits = property(lambda self: self.p.effect(self.mode)[1])

# Off until the owner turns it on: nothing happens, whatever is read.
m = Mac(on=False).run(3600, heat=3, pressure=4, battery=2, plugged=False, low=True); assert (m.now, m.waits, m.said, m.p.why(), m.p.waits()) == (B, False, [], '', False) and m.p.view() == dict(on=False, held=False, waits=False, log=[])
# Hot: a moment does not count, half a minute does, and the worst counts at once. Every change is told with its reason, once.
m = Mac().run(20, heat=2); assert m.now == B and m.p.waits() and not m.said   # nothing heavy starts meanwhile
m.run(20, heat=0); assert not m.p.waits(); m.run(40, heat=2); assert m.now == B; m.run(20, heat=2); assert (m.now, m.waits) == (S, True) and m.said == ['This Mac is hot, so DENBOX saves power and scheduled tasks wait until it has cooled down.'], m.said
assert m.p.why() == m.said[0] and m.p.view()['log'][0]['text'] == m.said[0]; m.run(200, heat=1); assert m.now == S and 'If it stays so, DENBOX goes back to Balanced in about 2 min.' in m.p.why(), m.p.why()
m.run(100, heat=1); assert m.now == S; m.run(20, heat=1); assert (m.now, m.waits, m.p.why()) == (B, False, '') and m.said[1:] == ['This Mac has cooled down, so DENBOX is back to Balanced and scheduled tasks run again.'], m.said
assert Mac().look(heat=3).now == S and Mac().look(pressure=4).now == S and Mac().look(battery=4, plugged=False).now == S and Mac(mode=M).look(heat=3).now == S
# A temperature that goes up and down: every minute for six hours is one change, not hundreds.
m = Mac()
for n in range(360): m.run(60, heat=2 if n % 2 else 1)
assert m.now == S and m.flips == 1 and len(m.said) == 1, (m.flips, m.said)
m = Mac()                                                     # one reading in three is hot: never long enough to count
for n in range(1000): m.run(20, heat=2 if n % 3 == 0 else 1)
assert m.flips == 0
# Slower than the pause: the pause doubles each time, so the changes get rarer. Without that there would be 72 in twelve hours.
m = Mac(); marks = []
for n in range(72):
    was = m.flips; m.run(120, heat=2).run(480, heat=0); marks.append(m.flips - was)
assert marks[0] == 2 and sum(marks) <= 6 and sum(marks[4:]) == 0, marks
m.run(3700); assert m.now == B; m.run(1900).run(60, heat=2); assert m.p.calm('heat') == 300   # after half an hour of quiet it starts afresh
# Unplugging and plugging in. 20% is low, but only 30% is enough again; a loose cable does not make it flicker.
m = Mac().run(120, battery=21, plugged=False); assert m.now == B; m.run(60, battery=20, plugged=False); assert m.now == S and m.said[0].startswith('The battery is at 20%, so DENBOX saves power')
m.run(300, battery=25, plugged=False); assert m.now == S; m.run(40, battery=25); assert m.now == S; m.run(40, battery=25); assert m.now == B and 'charging' in m.said[-1]
m = Mac().run(60, battery=18, plugged=False)
for n in range(100): m.run(40, battery=18, plugged=n % 2 == 0)
assert m.now == S and m.flips == 1
# Low Power Mode of macOS: saves power, but scheduled tasks run, because it can stay on for days. Several reasons together: one change, and the gravest is named.
m = Mac().run(60, low=True); assert (m.now, m.waits, m.p.waits()) == (S, False, False) and m.said == ['Low Power Mode is on in macOS, so DENBOX saves power until it is off.'], m.said
m.run(60, low=True, pressure=2); assert m.waits and m.said[1:] == ['Memory on this Mac is short, so scheduled tasks wait until enough is free again.'], m.said
m.run(320, low=True); assert (m.now, m.waits) == (S, False) and m.said[2:] == ['Enough memory is free again, so scheduled tasks run again.'] and m.p.why().startswith('Low Power Mode is on') and m.flips == 1, m.said
m = Mac(mode=S).run(60, low=True); assert not m.said and not m.p.why(); m.run(60, heat=2); assert m.said == ['This Mac is hot, so scheduled tasks wait until it has cooled down.']   # nothing to save on top of Battery saver
# A choice made by hand wins, at once and for as long as the owner wants, also after a restart of DENBOX. Then it starts from nothing.
m = Mac().run(60, heat=3); assert m.now == S; m.p.hold(True); m.mode = M; assert (m.now, m.waits, m.p.waits(), m.p.why()) == (M, False, False, ''); m.run(86400, heat=3); assert m.now == M and len(m.said) == 1
n = Mac(held=True, mode=M).run(3600, heat=3); assert n.now == M and not n.said; m.p.hold(False); assert m.now == M; m.look(heat=2); assert m.now == M; m.run(60, heat=2); assert m.now == S
m.p.switch(False); assert m.now == M and not m.p.active; m.p.switch(True); assert not m.p.held
# Readings that are missing start nothing. They do not end anything either, until macOS has said nothing for a quarter of an hour; that is told too.
none = dict.fromkeys(OK); m = Mac().run(7200, **none); assert m.now == B and not m.said and not m.p.waits(); assert Mac().run(600, battery=None, plugged=False).now == B
m = Mac().run(60, heat=2).run(600, heat=None); assert m.now == S and 'no new reading' in m.p.why(); m.run(360, heat=None); assert m.now == B and m.said[1].startswith('macOS no longer tells the temperature, so DENBOX is back to Balanced'), m.said
m = Mac().run(60, heat=2)
for n in range(20): m.run(20, heat=0).run(20, heat=None)      # good readings with holes between them still count
assert m.now == B; m = Mac().run(60, heat=2).run(200, heat=None).run(20, heat=2).run(800, heat=None); assert m.now == S
assert Mac().look().p.effect('nonsense') == (B, False); Mac().p.see({}, None)
# Sleep: the clock goes on, but what happened meanwhile was not seen. Waking is not "hot for hours" and not "cool for hours".
m = Mac().run(20, heat=2); m.t += 8 * 3600; m.look(heat=2); assert m.now == B; m.run(40, heat=2); assert m.now == S
m = Mac().run(60, heat=2).run(20, heat=0); m.t += 8 * 3600; m.look(heat=0); assert m.now == S; m.run(280, heat=0); assert m.now == S; m.run(20, heat=0); assert m.now == B
m = Mac().run(60, heat=2).run(20, heat=None); m.t += 8 * 3600; m.look(heat=None); assert m.now == S   # asleep is not the same as "macOS says nothing"
assert len(m.p.log) <= 20 and 'time.time()' not in re.search(r'def see.*?def calm', pathlib.Path('perf.py').read_text(), re.S)[0]   # a changed clock of the Mac changes nothing

# Real readings of this Mac have the right shape, and nothing is made up when macOS does not answer.
r = F['sense'](); assert set(r) == set(OK) and r['heat'] in (0, 1, 2, 3, None) and r['low'] in (True, False, None) and r['pressure'] in (1, 2, 4, None) and r['plugged'] in (True, False), r
g = F['sense'].__globals__; real = g['out']; g['out'] = lambda *a: ''; r = F['sense'](); assert r['pressure'] is r['battery'] is r['plugged'] is None; g['out'] = lambda *a: "Now drawing from 'AC Power'\n"; r = F['sense'](); assert r['plugged'] is True and r['battery'] is None; g['out'] = real
# It can only read: no program it starts could change a setting, and the policy itself starts none.
text = pathlib.Path('perf.py').read_text(); tree = ast.parse(text); part = lambda n: next(ast.get_source_segment(text, x) for x in tree.body if getattr(x, 'name', '') == n)
assert not re.search(r'subprocess|out\(|os\.|open\(|plctl|setting\(', part('Policy')) and set(re.findall(r"'(/usr/\S+?)'(.*?)\)", part('sense'))) == {('/usr/bin/pmset', ", '-g', 'batt'"), ('/usr/sbin/sysctl', ", '-n', 'kern.memorystatus_vm_pressure_level'")}

# The app around it: release.py's own functions with everything else made up.
app = pathlib.Path('release.py').read_text(); fn = lambda n: next(ast.get_source_segment(app, x) for x in ast.parse(app).body if getattr(x, 'name', '') == n); ns = types.SimpleNamespace
def host(**k):
    t = [0.0]; sent, ran, cooled = [], [], []; prefs = dict(adaptive='1', power=B); mac = dict(OK)
    e = dict(perf=ns(**{**F, 'sense': lambda: dict(mac), 'heat': lambda: mac['heat'], 'power': lambda: dict(battery=mac['battery'], plugged=mac['plugged'])}), store=ns(prefs=prefs), send=sent.append, cool=lambda: cooled.append(1), perform=ran.append,
             plans=ns(due=lambda: (7, 'Morning news', 'x', 1)), job=None, talk=None, measuring={}, agent=ns(busy=lambda: False), boot=dict(safe=False), toldpower=[False], held=None, **k)
    e['policy'] = Policy(prefs['adaptive'] == '1', False, lambda: t[0])
    for n in ('powermode', 'announce', 'modenow', 'tuned', 'due'): exec(fn(n), e)
    def go(n): 
        for _ in range(n): t[0] += 20; e['due'](dict(mac))
    return ns(e=e, mac=mac, sent=sent, ran=ran, cooled=cooled, go=go, prefs=prefs)
h = host(); h.mac.update(heat=2); h.go(5); told = [s['notice'] for s in h.sent]; assert not h.ran and len(told) == 2 and told[0].startswith('This Mac is hot') and told[1].startswith('“Morning news” waits. This Mac is hot') and h.cooled, told
assert h.e['tuned']()['HARBOR_POWER'] == S and len(h.sent) == 2; h.mac.update(heat=0); h.go(20); assert h.ran and h.e['tuned']()['HARBOR_POWER'] == B and 'back to Balanced' in h.sent[2]['notice']   # it was late, not lost
h = host(); h.e['job'] = object(); h.mac.update(heat=3); h.go(5); assert not h.cooled and not h.ran and h.e['powermode']()[0] == S          # an answer being written keeps its model
h = host(); h.e['policy'].switch(False); h.mac.update(heat=2); h.go(5); assert len(h.ran) == 5 and h.e['powermode']() == F['effective'](B, 2)  # off: exactly as before
h = host(); h.e['policy'].hold(True); h.mac.update(heat=3); h.e['due'](); assert h.ran and h.e['powermode']() == (B, '')
assert app.index('perf=__import__') < app.index('policy=perf.Policy(')
assert "action=='pref' and x.get('key')=='power' and policy.on:policy.hold(True);store.setting('adaptive.hold','1')" in app and "policy=perf.Policy(store.prefs.get('adaptive')=='1',store.prefs.get('adaptive.hold')=='1')" in app
print('PASS adapting to this Mac: off by default, oscillation, unplugging, manual choice, missing readings, sleep; only DENBOX itself changes')

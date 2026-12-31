"""A stand-in for a perfect model does whole tasks in the MADE-UP app, through the REAL helper, the real rules and the real loop (skydive.py). It knows what to do, but it can only
answer in the forms it is given: a task that fails here fails because of the tool, never because of a model. No model runs, so this says nothing about how well one does.
Run: build/runtime/bin/python3 -IB .engineering/tests/perfect.py [words of a task]"""
import contextlib, json, os, pathlib, re, runpy, subprocess, sys, tempfile, threading, time
os.chdir(pathlib.Path(__file__).resolve().parents[2])
P = pathlib.Path; C, K = runpy.run_path('control.py'), runpy.run_path('skydive.py'); IDLE = runpy.run_path('browse.py')['Person']().ago()
if IDLE < 120: sys.exit('SKIPPED: somebody used this Mac %d s ago, and this test brings a made-up app to the front for moments' % IDLE)


def fits(v, f):
    """Whether an answer has the form the model was held to."""
    if 'anyOf' in f: return any(fits(v, x) for x in f['anyOf'])
    if 'const' in f: return v == f['const']
    if 'enum' in f: return v in f['enum']
    if f.get('type') == 'object': return isinstance(v, dict) and set(v) == set(f['properties']) and all(fits(v[k], x) for k, x in f['properties'].items())
    if f.get('type') == 'array': return isinstance(v, list) and len(v) <= f['maxItems'] and all(fits(x, f['items']) for x in v)
    if f.get('type') == 'integer': return type(v) is int and f['minimum'] <= v <= f['maximum']
    return isinstance(v, str) and len(v) <= f.get('maxLength', 9999)


class Perfect:
    """steps: what the task needs, in order, as steps of a plan or, where a plan cannot say it, as commands with names for numbers. It sends each as soon as a form has room for it."""
    def __init__(self, steps, answer): self.left, self.answer, self.calls = list(steps), answer, 0
    def tell(self, messages, limit, schema):
        self.calls += 1; rules, asks = messages[0]['content'], messages[-1]['content']; v = self.think(rules, asks, schema)
        if not fits(v, schema): raise AssertionError('the form has no room for ' + json.dumps(v, ensure_ascii=False))
        return json.dumps(v, ensure_ascii=False)
    def think(self, rules, asks, schema):
        if rules.startswith(K['PLAN']):
            one, out = schema['properties']['steps']['items'], []
            names = {x for f in one['anyOf'] for p in f['properties'].values() for x in p.get('enum', [])}   # “Fern” is there twice, and its name says so
            real = lambda s: {k: next((n for n in names if n.startswith(v + ', in the window “Workshop')), v) if isinstance(v, str) and v not in names and k in ('press', 'field', 'list', 'double', 'right', 'drag', 'to', 'scroll', 'move') else v for k, v in s.items()}
            while self.left and 'verb' not in self.left[0] and fits(real(self.left[0]), one): out.append(real(self.left.pop(0)))
            return dict(steps=out)
        if rules == K['ANSWER']: return dict(answer=self.answer)
        if rules == K['CHECK']: return dict(outcome='continue' if self.left else 'completed', evidence='', missing=json.dumps(self.left[0]) if self.left else '')
        if rules == K['PART']: return dict(answer='yes')
        if not self.left: return dict(verb='done', text=self.answer)
        s = self.left[0]; lines = json.loads(asks.split('\n\nYour last command')[0])['controls']
        num = lambda name: next(int(m[1]) for l in lines if (m := re.match(r'\[(\d+) [a-z ]+ "%s' % re.escape(name), l)))
        v = {k: num(x) if k in ('number', 'to') else x for k, x in s.items()}
        if 'verb' in v and fits(v, schema): self.left.pop(0); return v
        raise AssertionError('no form for ' + json.dumps(s, ensure_ascii=False))


TASKS = [   # (the owner's sentence, what it takes, what the app has to report, the result)
    ('Set the size to “Extra large”', [dict(list='Size', choose='Extra large')], ['size Extra large'], 'Extra large'),
    ('Choose the smallest size', [dict(list='Size', choose='Tiny'), dict(verb='pick', number='Size', item='Small')], ['size Small'], 'Small'),
    ('Open the fern with a double click', [dict(double='Fern, water weekly')], ['opened Fern'], 'open'),
    ('Right-click the cactus and rename it', [dict(right='Cactus, water monthly', choose='Rename')], ['Rename Cactus'], 'renamed'),
    ('Drag the basket to the compost', [dict(drag='Basket', to='Compost')], ['dragged Basket to Compost'], 'there'),
    ('Make a note', [dict(menu='Plants > New note')], ['menu New note'], 'made'),
    ('Use the shortcut for a new note', [dict(key='command+n')], ['menu New note'], 'made'),
    ('Use the shortcut command and J', [dict(key='command+j')], ['shortcut j'], 'done'),
    ('Load it, wait until it is there, and go on', [dict(press='Load'), dict(wait=10), dict(press='Next')], ['load', 'pressed Next||Old text'], 'next'),
    ('Press Count five times', [dict(press='Count')] * 5, ['pressed Count||Old text'] * 5, '5'),
    ('Make it warmer by three', [dict(move='Warmth', direction='up', times=3)], ['warmth 6', 'warmth 7', 'warmth 8'], '8'),
    ('Write “Line one\nand line two” into the memo', [dict(field='Memo', text='Line one\nand line two')], [], 'written'),
    ('Go down to the last tool and select it', [dict(scroll='Tools', direction='bottom'), dict(press='Tool 60')], [], 'Tool 60'),
    ('When does the workshop open?', [], [], 'It opens at 9.'),
    ('Set the size to “Large”, press “Count” and make a note', [dict(list='Size', choose='Large'), dict(press='Count'), dict(menu='Plants > New note')], ['size Large', 'pressed Count||Old text', 'menu New note'], 'all three')]
bad = 0; kids = []; pid = 0; took = []
with tempfile.TemporaryDirectory() as t:
    made = runpy.run_path('tests/makeapp.py')['make'](t); log = P(t + '/app.log'); stop = threading.Event(); asked = []
    def ask(**q): asked.append(q); return True, False, ''
    w = C['Window'](lambda e: None, lambda path: kids.append(subprocess.Popen(['control/DENBOX Control.app/Contents/MacOS/DENBOX Control', path])))
    try:
        can = w.ask('status', stop)
        if not (can['access'] and can['screen']): sys.exit('SKIPPED: this program has no Accessibility or Screen Recording permission')
        c = C['Control'](w, stop, ask, find=lambda n: dict(made) if n == 'Garden Notes' else None); c.act('use_app', dict(app='Garden Notes')); pid = c.app['pid']; time.sleep(2); c.act('read_app', {}); c.act('choose_menu', dict(menu='Plants > Open workshop')); time.sleep(.5); c.gate.actions = 999
        for goal, steps, want, result in TASKS:
            if not all(x.lower() in goal.lower() for x in sys.argv[1:]): continue
            c.gate.tried.clear(); c.gate.doubts.clear(); c.agreed = []; brain = Perfect(steps, result); log.write_text(''); asked.clear(); began, why, told = time.time(), '', []
            def step(name, args, said):
                try: r = c.act(name, {k: str(v) for k, v in args.items()}); got = r[0]
                except C['Trouble'] as e: got = 'Not done: ' + str(e) + '\n' + c.page()[0]
                told.append((name, args, got.split('\nApp: ')[0][:300])); return got
            def agree(plan): lines, cover = c.outline(plan); told.append(('plan', lines)); c.agree(cover); return 'all'
            try: v = K['Task'](goal, 'Garden Notes', brain.tell, step, agree=agree).run(c.page()[0])
            except Exception as e: v, why = dict(met='no', answer=''), type(e).__name__ + ': ' + str(e)[:500]
            time.sleep(.3); got = [l for l in log.read_text().splitlines() if l]; ok = v and v['met'] == 'yes' and result in v['answer'] and got == want and not brain.left
            if ok and goal.startswith('Write'): ok = '"Memo" = "Line one' in c.page()[0]
            took.append(time.time() - began); bad += not ok
            print(('PASS ' if ok else 'FAIL ') + '%s | %.1f s, %d answers, %d questions' % (goal.replace('\n', ' '), took[-1], brain.calls, len(asked)) + ('' if ok else ' | %s | %s | app: %s | left: %s | %s' % (why, v, got, brain.left, told)), flush=True)
    finally:
        with contextlib.suppress(Exception): w.close()
        if pid:
            with contextlib.suppress(OSError): os.kill(pid, 9)
        for k in kids:
            with contextlib.suppress(Exception): k.wait(5)
print('%d of %d whole tasks done' % (len(took) - bad, len(took))); sys.exit(bool(bad))

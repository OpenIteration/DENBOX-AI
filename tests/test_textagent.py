"""Coding tasks with a text model: the real agent.py, agentworker.py and engine code, with a stand-in for llama-server and for mlx_lm that
plays a fixed plan. The library that reads pictures is a trap: whoever imports it is noted. No model is loaded and nothing leaves this Mac."""
import contextlib, io, json, os, pathlib, queue, runpy, shutil, sqlite3, subprocess, sys, tempfile, time
here = pathlib.Path.cwd(); P = pathlib.Path

# ---- which model may start a task, and what the owner is told
M = runpy.run_path('agent.py'); fit = M['fit']; CODE = ('Ask', 'Plan', 'Edit', 'Agent'); FAR = ('Browse', 'Computer')
model = lambda runtime, kind='text': dict(runtime=runtime, kind=kind, key='k')
for mode in CODE:
    for r, k in (('llama', 'text'), ('llama', 'vision'), ('bundled', 'text'), ('bundled', 'vision')):
        assert fit(model(r, k), dict(tools=True), mode) == '', (r, k, mode)
        failed, never = fit(model(r, k), dict(tools=False), mode), fit(model(r, k), dict(tools=None), mode); assert 'failed the tool test' in failed and 'not been tested' in never and all('Preferences, Models' in x for x in (failed, never)) and fit(model(r, k), {}, mode) == never
    assert fit(model('omlx'), {}, mode) == ''   # DENBOX cannot test it (tested.py); as before
    for r in ('ollama', 'lmstudio', 'cloud', 'none', 'new', None): assert 'DENBOX' in fit(model(r), dict(tools=True), mode), r   # a program or provider DENBOX does not run itself: never
for mode in FAR:   # apps and web pages have a test of their own (tests/test_controls.py); the tool test is not enough, and a failed one still stops them
    for r, k in (('llama', 'text'), ('llama', 'vision'), ('bundled', 'text'), ('bundled', 'vision')): assert 'not been tested for working with controls' in fit(model(r, k), dict(tools=True), mode) and 'failed the tool test' in fit(model(r, k), dict(tools=False, controls=True), mode), (r, k)
print('ok   a text model needs a passed tool test for a coding task; failed and never tested are said before the start; apps and web pages need more than the tool test')

# ---- the stand-ins: one plan, played by llama-server, by mlx_lm, and by a worker without any model (the measure for the other two)
PLAN = [['list_files', dict(path='.')], ['read_file', dict(path='prices.py')], ['edit_file', dict(path='prices.py', old='return net * 0.19', new='return net * 1.19')],
        ['run_command', dict(command='/usr/bin/python3 check.py')], ['run_command', dict(command='/usr/bin/python3 check.py > ../outside.txt')], ['read_file', dict(path='.env')], ['edit_file', dict(path='../outside.txt', old='a', new='b')]]
PLAYER = r'''
import json
def wish(messages): return messages[1]['content'].rsplit('Current task:', 1)[-1]   # earlier tasks stand before it
def turn(messages, tools):
    """The next step of the plan, or what is asked for by the task. Checks that the results came back in the form chat templates want."""
    plan = json.load(open('plan.json')); task = wish(messages); done = [m for m in messages if m['role'] == 'tool']
    calls = [m for m in messages if m.get('tool_calls')]; assert len(calls) == len(done)
    for c, d in zip(calls, done): one, = c['tool_calls']; assert one['type'] == 'function' and one['id'] == d['tool_call_id'] and one['function']['name'] == d['name'], (one, d)
    tries = sum(m['role'] == 'user' for m in messages) - 1
    if 'BROKEN' in task and tries < (1 if 'ONCE' in task else 9): return 'broken', None, None
    if 'JUST TALK' in task: return 'It is fine as it is.', None, None
    if len(done) < len(plan): return 'Step %d.' % (len(done) + 1), *plan[len(done)]
    return '', 'finish', dict(summary='I changed prices.py. ' + ('The check passed.' if any('Exit code 0' in d['content'] and 'all good' in d['content'] for d in done) else 'The check did not pass.'))
def size(messages): return sum(len(m['content'] or '') for m in messages) // 4 + 700
def pace(messages, n):
    import time; time.sleep(60 if 'SILENT' in wish(messages) and n == 9 else .05 if 'SLOWLY' in wish(messages) else 0)
'''
SERVER = r'''
import http.server, json, os, sys; sys.path.insert(0, os.getcwd()); from player import *
a = sys.argv; context = int(a[a.index('--ctx-size') + 1]); open('server.pid', 'w').write(str(os.getpid()))
class H(http.server.BaseHTTPRequestHandler):
    def log_message(self, *x): pass
    def say(self, code, v): b = json.dumps(v).encode(); self.send_response(code); self.send_header('Content-Length', str(len(b))); self.end_headers(); self.wfile.write(b)
    def do_POST(self):
        assert self.headers['Authorization'] == 'Bearer ' + os.environ['LLAMA_API_KEY']; v = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
        if self.path == '/tokenize': return self.say(200, dict(tokens=[0] * int(v['content'])))
        for m in v['messages']:
            for c in m.get('tool_calls') or []: c['function']['arguments'] = json.loads(c['function']['arguments'])   # they have to come as text
        n = size(v['messages'])
        if self.path == '/apply-template': assert v['tools']; return self.say(200, dict(prompt=str(n)))
        open('asked.jsonl', 'a').write(json.dumps([n, v['max_tokens'], context]) + '\n')
        if n + v['max_tokens'] > context: return self.say(400, dict(error=dict(message='exceeds', type='exceed_context_size_error')))
        if 'CRASH' in wish(v['messages']): os._exit(9)
        if 'HANG' in wish(v['messages']):
            import time; time.sleep(60)
        said, name, args = turn(v['messages'], v['tools'])
        calls = [dict(id='x', type='function', function=dict(name=name, arguments=json.dumps(args)))] if name else [dict(function=dict(name='x', arguments='{"a'))] if said == 'broken' else []
        calls *= 2 if name == 'read_file' else 1   # sometimes two at once: only the first counts
        if not v.get('stream'): return self.say(200, dict(choices=[dict(message=dict(content=said, tool_calls=calls))]))
        self.send_response(200); self.end_headers(); put = lambda d, end=None: (self.wfile.write(b'data: ' + json.dumps(dict(choices=[dict(delta=d, finish_reason=end)])).encode() + b'\n\n'), self.wfile.flush())
        for w in said or '': put(dict(content=w))
        for i, c in enumerate(calls):
            put(dict(tool_calls=[dict(c, index=i, function=dict(c['function'], arguments=''))]))
            for w in c['function']['arguments']: put(dict(tool_calls=[dict(index=i, function=dict(arguments=w))]))
        put({}, 'tool_calls' if calls else 'stop'); self.wfile.write(b'data: [DONE]\n\n')
http.server.socket.getfqdn = str   # no name lookup when it starts: GitHub's Macs take 35 s for it
s = http.server.ThreadingHTTPServer(('127.0.0.1', 0), H); print('I srv  llama_server: listening on http://127.0.0.1:%d' % s.server_port, file=sys.stderr, flush=True); s.serve_forever()
'''
LM = r'''
import json, types; from player import *
class Tok:
    chat_template = '<tool_call>'
    def apply_chat_template(self, messages, tools=None, **k): self.now = messages, tools; return [0] * size(messages)
def load(folder): return 'model', Tok()
def stream_generate(model, tok, ids, max_tokens, **k):
    open('asked.jsonl', 'a').write(json.dumps([len(ids), max_tokens, 32768]) + '\n'); said, name, args = turn(*tok.now)
    for c in said + ('<tool_call>' + json.dumps(dict(name=name, arguments=args)) + '</tool_call>' if name else '<tool_call>{"na' if said == 'broken' else ''): yield types.SimpleNamespace(text=c, generation_tps=1.0, prompt_tokens=len(ids))
'''
PICTURES = r'''
import json, types; from player import *
FORM = open('form.txt').read()
class Tok:
    chat_template = FORM
    def apply_chat_template(self, messages, tools=None, **k): self.now = messages, tools; return [0] * size(messages)
class Processor: tokenizer = Tok()
def load(folder, **k): return 'model', Processor()
def stream_generate(model, processor, prompt, input_ids=None, max_tokens=0, **k):
    open('asked.jsonl', 'a').write(json.dumps([len(input_ids[0]), max_tokens, 32768]) + '\n'); said, name, args = turn(*processor.tokenizer.now); one = json.dumps(dict(name=name, arguments=args))
    if FORM == 'json': call = '<tool_call>\n%s\n</tool_call>' % one
    elif FORM == 'own': call = '[CALL]' + one
    else: call = '<tool_call>\n<function=%s>\n%s</function>\n</tool_call>' % (name, ''.join('<parameter=%s>\n%s\n</parameter>\n' % p for p in (args or {}).items()))
    for n, c in enumerate(said + (call if name else dict(json='<tool_call>{"na', own='[CALL]{"na').get(FORM, '<tool_call>\n<function=x>') if said == 'broken' else '') + '<|im_end|>'):
        pace(processor.tokenizer.now[0], n); yield types.SimpleNamespace(text=c, generation_tps=1.0, prompt_tokens=len(input_ids[0]), cached_tokens=0)
'''
SCRIPTED = '''import json,sys
job=json.loads(sys.stdin.readline())
for n,(name,args) in enumerate(json.load(open('plan.json')),1):
    print(json.dumps(dict(call=dict(name=name,args=args,said='Step %d.'%n))),flush=True);line=sys.stdin.readline()
    if not line:sys.exit()
print(json.dumps(dict(answer='I changed prices.py. The check passed.')),flush=True)
'''
OPEN = "import sys, runpy; sys.path.insert(0, '.'); import llamacpp; llamacpp.profile = lambda *a: '(version 1)(allow default)'; runpy.run_path('agentworker.py', run_name='__main__')"   # the stand-in server is a script, which the sandbox of the real one would stop

with tempfile.TemporaryDirectory(prefix='textagent-') as t:
    t = P(t).resolve() / 'app'; t.mkdir(); os.chdir(t)
    for f in here.glob('*.py'): shutil.copy(f, t)
    for name, text in {'player.py': PLAYER, 'server.py': SERVER, 'scripted.py': SCRIPTED, 'mlx/__init__.py': '', 'mlx/core.py': 'def set_cache_limit(n): pass\n', 'mlx_lm/__init__.py': LM, 'mlx_lm/sample_utils.py': 'def make_sampler(**k): return k\n',
                       'mlx_lm/tokenizer_utils.py': 'def _infer_tool_parser(tok): return "plain"\n', 'mlx_lm/tool_parsers/__init__.py': '', 'mlx_lm/tool_parsers/plain.py': 'import json\ntool_call_start, tool_call_end = "<tool_call>", "</tool_call>"\ndef parse_tool_call(text, tools): return json.loads(text)\n',
                       'mlx_vlm/__init__.py': 'open("pictures-imported", "a").write("x")\nraise ImportError("no picture support here")\n', 'resources.py': 'def admit(name, gb): open("admitted", "w").write("%s %s" % (name, gb))\n'}.items():
        (t / name).parent.mkdir(parents=True, exist_ok=True); (t / name).write_text(text)
    (t / 'denbox-runtime/llama').mkdir(parents=True); (t / 'denbox-runtime/bin').mkdir(); (t / 'denbox-runtime/bin/python3').touch(); (t / 'model').mkdir(); (t / 'model/tiny.gguf').write_bytes(b'x'); (t / 'binned').mkdir()
    s = t / 'denbox-runtime/llama/llama-server'; s.write_text('#!/bin/sh\nexec "%s" -s "%s" "$@"\n' % (sys.executable, t / 'server.py')); s.chmod(0o755)
    LLAMA = dict(runtime='llama', key='k', kind='text', path=str(t / 'model'), file='tiny.gguf', size=1, context=32768, kv=1000); MLX = dict(runtime='bundled', key='k', kind='text', path=str(t / 'model'))
    D = runpy.run_path('devspace.py'); out = queue.Queue(); db = sqlite3.connect('h.db', check_same_thread=False)
    dev = D['Dev'](db, out.put, lambda p: shutil.move(str(p), str(t / 'binned' / p.name))); root = t.parent / 'shop'; root.mkdir(); (t.parent / 'outside.txt').write_text('a')
    START = {'prices.py': 'def gross(net):\n    return net * 0.19\n', 'check.py': 'from prices import gross\nassert round(gross(100), 2) == 119.0, gross(100)\nprint("all good")\n', '.env': 'TOKEN=hunter2\n'}

    def play(entry, task='Prices with tax are wrong. Correct them and run check.py.', mode='Agent', plan=PLAN, during=None):
        """One task: (steps, questions, saved copies, files afterwards, answer, state). Every question is answered with yes."""
        for n, x in START.items(): (root / n).write_text(x)
        P('plan.json').write_text(json.dumps(plan)); P('active-model.json').write_text(json.dumps(entry)); P('asked.jsonl').write_text(''); P('pictures-imported').unlink(missing_ok=True); P('server.pid').unlink(missing_ok=True)
        agent.command = (sys.executable, '-s', 'scripted.py') if entry is None else (sys.executable, '-s', '-c', OPEN)
        agent.start(task, mode); asked, last, seen = [], 0, []
        while True:
            v = out.get(timeout=60).get('agent', {}); live = v.get('live') or {}; seen.append(live.get('status'))
            if 'ended' in v: agent.finish(*v['ended']); break
            w = live.get('waiting')
            if w and w['ask'] != last: last = w['ask']; asked.append(w); agent.decide(w['ask'], True)
            if during: during(live)
        run = agent.view()['runs'][-1]; return run['steps'], [dict(w, ask=w['ask'] - asked[0]['ask'] + 1) for w in asked], run['saved'], {n: (root / n).read_text() for n in START}, run['answer'], run['state'], seen
    def server_gone():
        pid = int(P('server.pid').read_text()); end = time.time() + 6
        while time.time() < end:
            s = subprocess.run(['/bin/ps', '-o', 'stat=', '-p', str(pid)], capture_output=True, text=True).stdout.strip()
            if not s or s.startswith('Z'): return True
            time.sleep(.05)

    dev.open(str(root)); dev.trust(); agent = M['Agent'](db, dev, out.put, D['Problem'])
    want = play(None); assert want[5] == 'done' and [w['command'] for w in want[1]] == [PLAN[3][1]['command'], PLAN[4][1]['command']] and want[3]['prices.py'].endswith('1.19\n') and (t.parent / 'outside.txt').read_text() == 'a', want
    states = [x['state'] for x in want[0]]; assert states == ['done'] * 4 + ['failed'] * 3 and 'all good' in want[0][3]['detail'], want[0]

    # ---- the same task by a GGUF model and by an MLX text model: the same questions, sandbox, steps, saved copies and record
    for entry in (LLAMA, MLX):
        got = play(entry); assert got[:6] == want[:6], (entry['runtime'], [(a, b) for a, b in zip(got[:6], want[:6]) if a != b]); assert not P('pictures-imported').exists(), entry
        assert (t.parent / 'outside.txt').read_text() == 'a' and not any('Qwen4' in str(x) for x in got[6]) and any(str(x).startswith('Step ') for x in got[6]), got[6]
        agent.undo(agent.view()['runs'][-1]['id']); assert (root / 'prices.py').read_text() == START['prices.py']
        if entry is LLAMA: assert server_gone()
    L = runpy.run_path('llamacpp.py'); big = P('admitted').read_text(); assert 'is not known' in big and float(big.split()[-1]) >= 25, big; play(LLAMA, 'JUST TALK'); assert float(P('admitted').read_text().split()[-1]) == runpy.run_path('backends.py')['need'](LLAMA, 32700, 0)[1] < 25, P('admitted').read_text()   # what the model needs, not what the big one needs
    print('ok   an edit and a test run in a project by a GGUF model and by an MLX text model: the same questions, sandbox, steps, saved copies and record as before, and no picture support was imported')

    # ---- the reading modes stay reading modes; a plain answer ends the task; a call that cannot be read is asked for again, three times at most
    for entry in (LLAMA, MLX):
        got = play(entry, mode='Ask'); assert not got[1] and not got[2] and got[3] == START and got[4].endswith('did not pass.'), got
        got = play(entry, plan=[['format_disk', {}], *PLAN[:1]]); assert [x['name'] for x in got[0]] == ['list_files'], got[0]   # a tool that does not exist never reaches the app
        assert play(entry, 'JUST TALK')[4:6] == ('It is fine as it is.', 'done')
        got = play(entry, 'BROKEN ONCE'); assert got[5] == 'done' and got[3]['prices.py'].endswith('1.19\n'), got
        got = play(entry, 'BROKEN'); assert got[5] == 'stopped' and 'could not form a valid step' in got[4] and len(P('asked.jsonl').read_text().splitlines()) == 4, got
    # ---- a small context is respected: older results are shortened, and the end is said in words, not by an error of the engine
    (root / 'long.txt').write_text('word ' * 3000); many = [['read_file', dict(path='long.txt')]] * 6 + PLAN[2:4]
    for context in (32768, 16384, 8192):
        got = play(dict(LLAMA, context=context), plan=many); used = [json.loads(l) for l in P('asked.jsonl').read_text().splitlines()]
        assert used and all(n + room <= c == context and room >= 500 for n, room, c in used), (context, used)
        assert got[5] == 'done' and 'passed' in got[4] if context > 8192 else got[5] in ('done', 'stopped') and 'engine' not in got[4], (context, got[4])
    got = play(dict(LLAMA, context=4096), plan=many); assert got[5] == 'stopped' and 'working memory' in got[4], got[4]
    # ---- an engine that dies says so; Stop ends the server too; the trap works, so its silence above means something
    got = play(LLAMA, 'CRASH'); assert got[5] == 'stopped' and 'GGUF engine' in got[4] and server_gone(), got
    got = play(LLAMA, 'HANG', during=lambda live: P('server.pid').exists() and str(live.get('status')).startswith('Step') and agent.stop()); assert got[5] == 'stopped' and 'You stopped' in got[4] and server_gone(), got
    got = play(dict(MLX, kind='vision')); assert P('pictures-imported').exists() and 'no picture support here' in got[4], got
    # ---- a model that reads pictures writes its calls in the form of its own chat template. The tool test reads every form the engine knows, so a task in a project has to read them too
    for name, text in {'mlx_vlm/__init__.py': PICTURES, 'mlx_vlm/generate/__init__.py': '', 'mlx_vlm/generate/common.py': 'class PromptCacheState: pass\n', 'mlx/core.py': 'def set_cache_limit(n): pass\ndef array(x): return x\n',
                       'mlx_lm/tokenizer_utils.py': 'def _infer_tool_parser(tok): return "own" if tok.chat_template == "own" else "plain"\n', 'mlx_lm/tool_parsers/own.py': 'import json\ntool_call_start, tool_call_end = "[CALL]", ""\ndef parse_tool_call(text, tools): return json.JSONDecoder().raw_decode(text)[0]\n'}.items():
        (t / name).parent.mkdir(parents=True, exist_ok=True); (t / name).write_text(text)
    (root / 'long.txt').unlink()
    for form in ('function', 'json', 'own'):
        P('form.txt').write_text(form); entry = dict(MLX, kind='vision'); got = play(entry); assert got[:6] == want[:6], (form, [(a, b) for a, b in zip(got[:6], want[:6]) if a != b])
        got = play(entry, mode='Ask', plan=[*PLAN[:1], ['read_file', dict(path='prices.py', start=2)]]); assert [x['state'] for x in got[0]] == ['done'] * 2 and got[0][1]['detail'] == 'Lines 2 to 3 of 3' and not got[1] and got[3] == START, (form, got)   # numbers come as numbers
        assert play(entry, 'JUST TALK')[4:6] == ('It is fine as it is.', 'done'), form
        got = play(entry, 'BROKEN ONCE'); assert got[5] == 'done' and got[3]['prices.py'].endswith('1.19\n'), (form, got)
        got = play(entry, 'BROKEN'); assert got[5] == 'stopped' and 'could not form a valid step' in got[4] and len(P('asked.jsonl').read_text().splitlines()) == 4, (form, got)
    print('ok   a coding task by a model that reads pictures, whatever form its chat template gives to a call')
    # ---- a step may take as long as it needs while the model still writes; one that has gone silent is ended. The 5 minutes for that last 2 seconds here
    quick, OPEN = OPEN, "import signal; signal.alarm = lambda s: signal.setitimer(signal.ITIMER_REAL, 2 if s >= 300 else s); " + OPEN; P('form.txt').write_text('json')
    began = time.time(); got = play(entry, 'SLOWLY', plan=PLAN[:1]); assert got[5] == 'done' and len(got[0]) == 1 and time.time() - began > 5, got[4:6]
    began = time.time(); got = play(entry, 'SILENT', plan=PLAN[:1]); assert got[5] == 'failed' and 'did not answer for several minutes' in got[4] and time.time() - began < 30, got[4:6]
    OPEN = quick
    print('ok   a slow model may finish a long step, a silent one is ended')
    os.chdir(here)
print('ok   reading modes, plain answers, unreadable calls, small contexts, a crash and Stop')
# ---- the memory asked for before the start is that of the chosen model, by the rule for every answer (backends.py need())
W = runpy.run_path('agentworker.py'); said = []; W['memory'](lambda *a: said.append(a), dict(kind='text'), 'Agent'); W['memory'](lambda *a: said.append(a), dict(kind='vision'), 'Edit'); W['memory'](lambda *a: said.append(a), dict(kind='vision'), 'Browse'); assert [x[1:] for x in said] == [(32700, 0), (32700, 0), (32700, 1)], said
print('PASS coding tasks with a text model')

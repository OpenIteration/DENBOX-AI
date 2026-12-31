"""Every engine behind one interface (docs/RUNTIMES.md): sees, stream(messages, limit, temperature, think, images), close(). And what
exactly the MLX libraries are given. Stand-ins for mlx, mlx_lm and mlx_vlm: no model is loaded, but the picture stand-in really looks at the picture."""
import inspect, json, os, pathlib, runpy, shutil, subprocess, sys, tempfile, types
here = pathlib.Path.cwd(); P = pathlib.Path
FAKE = '''
import json, os, signal, time, types
LOG = open('calls.jsonl', 'a')
def note(*a): LOG.write(json.dumps(a) + '\\n'); LOG.flush()
class Tok:
    chat_template = os.environ.get('TEMPLATE')
    def apply_chat_template(self, messages, **k):
        note('template', [dict(role=m['role'], content=m['content'] if isinstance(m['content'], str) else [c['type'] if c['type'] == 'image' else c['text'] for c in m['content']]) for m in messages], k)
        said = json.dumps([m['content'] if isinstance(m['content'], str) else 'PICTURES' for m in messages])
        return dict(input_ids=[[ord(c) for c in said]]) if k['tokenize'] else said
def repeat(said): return [json.loads(said)[-1].split(": ")[1]] if "exactly these words" in said else []
def steps(words):
    if os.environ.get('CLOCK') == 'wait': os.environ['CLOCK'] = 'fast'; signal.setitimer(signal.ITIMER_REAL, signal.getitimer(signal.ITIMER_REAL)[0] / 240)   # from the first word on (below)
    for w in words * int(os.environ.get('TIMES', 1)): time.sleep(float(os.environ.get('SLOW', 0))); yield types.SimpleNamespace(text=w, generation_tps=50.0, prompt_tokens=9)
    if os.environ.get('FULL'): raise RuntimeError('[metal::malloc] Attempting to allocate 17592186044416 bytes which is greater than the maximum allowed buffer size of 30150672384 bytes.')   # the library's own words
'''
STUBS = {'mlx/__init__.py': '', 'mlx/core.py': 'class random:\n seed = staticmethod(lambda n: None)\ndef clear_cache(): pass\ndef set_cache_limit(n): open("limit", "w").write(str(n))\ndef get_peak_memory(): return 1e9\ndef array(x): return ["array", x]\n',
         'mlxfake.py': FAKE,
         'mlx_lm/__init__.py': 'from mlxfake import *\ndef load(folder): note("load lm", folder); return "model", Tok()\ndef stream_generate(model, tok, ids, **k): note("lm", model, "".join(map(chr, ids)), {**k, "sampler": k["sampler"]}); return steps(repeat("".join(map(chr, ids))) or ["Hel", "lo", "", " ready"][:k["max_tokens"]])\n',
         'mlx_lm/sample_utils.py': 'def make_sampler(**k): return ["sampler", k]\n',
         'mlx_vlm/__init__.py': '''from mlxfake import *
class Processor: tokenizer = Tok()
def load(folder, **k): note("load vlm", folder, k); return "vision model", Processor()
def look(im):
    seen = []
    for name, rgb in (("red", (255, 0, 0)), ("blue", (0, 0, 255))):
        xs = [x for x in range(0, im.width, 8) if im.getpixel((x, im.height // 2)) == rgb]
        if xs: seen.append((min(xs), name))
    return " then ".join(n for _, n in sorted(seen))
def stream_generate(model, processor, prompt, image=None, input_ids=None, **k):
    note("vlm", model, prompt, [[im.width, im.height, im.mode] for im in image or []], input_ids and "".join(map(chr, input_ids[1][0])), k)
    return steps(["I see ", " and ".join(map(look, image)) + "."] if image else repeat("".join(map(chr, input_ids[1][0]))) or ["Hello", " ready"])
'''}


def data(d):
    for f in here.glob('*.py'): shutil.copy(f, d)
    for n, t in STUBS.items(): (d / n).parent.mkdir(exist_ok=True); (d / n).write_text(t)
    (d / 'denbox-runtime/bin').mkdir(parents=True); (d / 'denbox-runtime/bin/python3').touch()   # only looked for
    (d / 'resources.py').write_text('def admit(*a, **k): pass\ndef sample(l): return dict(free_inactive_bytes=2**40)\n')
    from PIL import Image, ImageDraw
    im = Image.new('RGB', (1600, 800), 'white'); w = ImageDraw.Draw(im); w.rectangle((100, 100, 500, 700), fill=(255, 0, 0)); w.rectangle((900, 100, 1300, 700), fill=(0, 0, 255)); im.save(d / 'known.png'); im.resize((3000, 1500), 0).save(d / 'sheet-1.png')


with tempfile.TemporaryDirectory() as t:
    d = P(t).resolve(); data(d); os.chdir(d)
    (d / 'bin').mkdir(); (d / 'bin/sysctl').write_text('#!/bin/sh\necho 1\n'); (d / 'bin/sysctl').chmod(0o755); os.environ['PATH'] = str(d / 'bin') + ':/usr/bin:/bin:/usr/sbin:/sbin'   # worker4.py asks whether memory is short: here never, whatever this Mac says
    def run(script, kind, text='', args=(), **env):
        P('active-model.json').write_text(json.dumps(dict(runtime='bundled', key='k', path=str(d), kind=kind))); P('calls.jsonl').write_text('')
        r = subprocess.run([sys.executable, '-s', script, *args], input=text, capture_output=True, text=True, timeout=60, env={**{k: v for k, v in os.environ.items() if not k.startswith('HARBOR')}, **env})
        return r.stdout, [json.loads(l) for l in P('calls.jsonl').read_text().splitlines()], r.stderr
    last = lambda out: json.loads(out.splitlines()[-1])
    ask = json.dumps([1, 'What colours are there?', [['Hi', 'Hello.', '[]']]]) + '\n'

    # What MLX may hold back is limited before a model is loaded, by every worker (the estimate of its memory counts on it)
    for script, kind, given in (('worker4.py', 'text', ask), ('worker4.py', 'vision', ask), ('talkworker.py', 'text', ''), ('visual.py', 'vision', '')):
        P('limit').unlink(missing_ok=True); run(script, kind, given, args=['known.png'] if script == 'visual.py' else ()); assert P('limit').read_text() == str(128 * 2**20), (script, kind)
    P('config.json').write_text('{}'); P('limit').unlink(missing_ok=True); run('modelcheck.py', 'text', args=['probe', 'text', str(d)]); assert P('limit').read_text() == str(128 * 2**20)
    for kind in ('text', 'vision'):
        P('limit').unlink(missing_ok=True); out, _, err = run('bench.py', kind, json.dumps(dict(entry=dict(runtime='bundled', path=str(d), kind=kind), message='Hello', context=4096, at=0)) + '\n', ['worker']); assert P('limit').exists() and P('limit').read_text() == str(128 * 2**20), (kind, out, err)
    # Text: the messages go through the template once, as token ids; the most likely word unless another answer is wanted
    out, calls, err = run('worker4.py', 'text', ask); v = last(out); assert [c[0] for c in calls] == ['load lm', 'template', 'lm'], (calls, out, err)
    assert v['answer'] == 'Hello ready' and v['stats'] == dict(tokens=4, speed=50.0, read=9, load=v['stats']['load'], cut=False, first=v['stats']['first'], memory=v['stats']['memory']) and 0 <= v['stats']['first'] < 30 and 0 <= v['stats']['memory'] < 20, v
    messages, how = calls[1][1:]; assert [m['role'] for m in messages] == ['system', 'user', 'assistant', 'user'] and messages[-1]['content'] == 'What colours are there?' and how == dict(tokenize=True, add_generation_prompt=True, enable_thinking=False)
    assert messages[0]['content'].startswith('You are DENBOX AI, a private assistant running on this Mac.')
    assert json.loads(calls[2][2]) == [m['content'] for m in messages] and calls[2][3] == dict(max_tokens=3072, sampler=['sampler', dict(temp=0.0)])
    out, calls, _ = run('worker4.py', 'text', ask, HARBOR_VARY='1', HARBOR_DEPTH='Deep'); assert calls[1][2]['enable_thinking'] is True and calls[2][3] == dict(max_tokens=8192, sampler=['sampler', dict(temp=0.9)])
    out, calls, _ = run('worker4.py', 'text', ask, HARBOR_BENCH_LIMIT='50'); assert 'too long' in last(out)['answer'] and calls[-1][0] == 'template'   # nothing reaches the model
    # A chat that is longer than the model can hold goes on: the oldest messages leave and the answer says how many. A single message that is too long gets advice, not a word of a program
    many = [['Question %d. ' % n + 'word ' * 230, 'Answer %d. ' % n + ''.join('w%03d ' % k for k in range(590)), '[]'] for n in range(8)]; chat = lambda q='What colours are there?', *more: json.dumps([1, q, many, *more]) + '\n'
    out, calls, err = run('worker4.py', 'text', chat()); v, sent = last(out), calls[-1][2]; assert v['answer'] == 'Hello ready' and v['stats']['older'] == 1, (v, err[-300:])
    assert len(sent) <= 32768 and all(('Question %d.' % n in sent) is (n > 0) and ('Answer %d.' % n in sent) is (n > 0) for n in range(8)) and calls[-1][3]['max_tokens'] == 3072, len(sent)
    out, calls, _ = run('worker4.py', 'text', json.dumps([1, 'Sum it up', [], 'number ' * 6000]) + '\n'); assert last(out)['answer'] == 'Could not finish: This is too long for this AI model to read at once. Send a shorter message or fewer files, or ask about one part at a time.' and calls[-1][0] == 'template', last(out)
    # A model that was made for fewer tokens gets no more than that, with its answer. The long texts are shortened before a message leaves
    P('config.json').write_text(json.dumps(dict(text_config=dict(max_position_embeddings=8192)))); out, calls, _ = run('worker4.py', 'text', chat()); v, sent = last(out), calls[-1][2]
    assert v['answer'] == 'Hello ready' and v['stats']['older'] == 7 and len(sent) + calls[-1][3]['max_tokens'] <= 8192 and calls[-1][3]['max_tokens'] >= 2048 and 'Question 7.' in sent and 'Question 6.' not in sent, (v, len(sent), calls[-1][3])
    one = [['Read this. ' + 'word ' * 2300, 'I read it.', '[]']]; out, calls, _ = run('worker4.py', 'text', json.dumps([1, 'And now?', one]) + '\n'); v, sent = last(out), calls[-1][2]
    assert v['answer'] == 'Hello ready' and v['stats']['older'] is True and 'Read this.' in sent and 'I read it.' in sent and 'characters in the middle of this message are left out here' in sent and len(sent) + calls[-1][3]['max_tokens'] <= 8192, (v, len(sent))
    P('config.json').unlink(); out, calls, _ = run('worker4.py', 'text', json.dumps([1, 'And now?', one]) + '\n'); assert one[0][0] in calls[-1][2] and 'older' not in last(out)['stats']   # nothing is missing, nothing is said
    # Messages that were left out before the worker got the chat are missing as well (Store.beyond)
    for script, line, env in (('worker4.py', json.dumps([1, 'And now?', one]) + '\n', dict(HARBOR_LEFT='12')), ('talkworker.py', json.dumps(dict(q='And now?', past=one, left=12)) + '\n', {})): assert last(run(script, 'text', line, **env)[0])['stats']['older'] is True, script
    # A length the owner chose is named; one that comes from the memory that is free now is not called their choice
    much = json.dumps([1, 'Sum it up', [], 'number ' * 900]) + '\n'
    for more, words in (({}, 'too long for the 4,096 tokens you allow'), (dict(HARBOR_HELD='1'), 'too long for this AI model')): out, calls, _ = run('worker4.py', 'text', much, HARBOR_CONTEXT='4096', **more); assert words in last(out)['answer'], last(out)
    P('config.json').write_text(json.dumps(dict(text_config=dict(max_position_embeddings=8192))))
    # Live voice holds to the same rules: a pasted text is there for a spoken question, and a long chat gets shorter
    said = json.dumps(dict(q='What did I ask first?', past=many)) + '\n'; out, calls, err = run('talkworker.py', 'text', said); v, sent = last(out), calls[-1][2]; assert v['answer'] == 'Hello ready' and v['stats']['older'] == 7 and len(sent) + calls[-1][3]['max_tokens'] <= 8192, (out[-300:], err[-300:])
    P('config.json').unlink(); out, calls, _ = run('talkworker.py', 'text', said, HARBOR_BENCH_LIMIT='15000'); v, sent = last(out), calls[-1][2]; assert v['answer'] == 'Hello ready' and 0 < v['stats']['older'] < 7 and len(sent) <= 15000, (v, len(sent))
    out, calls, _ = run('talkworker.py', 'text', json.dumps(dict(q='And now?', past=one)) + '\n'); assert one[0][0] in calls[-1][2] and last(out)['answer'] == 'Hello ready' and 'older' not in last(out)['stats']
    for script, line in (('worker4.py', ask), ('talkworker.py', json.dumps(dict(q='And now?', past=one)) + '\n')):   # an answer that goes round in circles ends long before the limit, and says so
        out, _, err = run(script, 'text', line, TIMES='300'); v = last(out); assert v['answer'].count('ready') < 12 and 'began to repeat itself' in v['answer'], (script, v, err[-300:])
    # Pictures: placed before the words of the last message, 1024 points at most, a sheet of stills 1536
    out, calls, err = run('worker4.py', 'vision', ask, HARBOR_IMAGES='["known.png", "sheet-1.png"]'); chat = [c for c in calls if c[0] == 'vlm' and c[3]]
    assert calls[0][2] == dict(trust_remote_code=False) and last(out)['answer'] == 'I see red then blue and red then blue.', (out, err)
    assert chat[0][3] == [[1024, 512, 'RGB'], [1536, 768, 'RGB']] and chat[0][4] is None and chat[0][5] == dict(max_tokens=3072, temperature=0.0)
    asked = next(c for c in calls if c[0] == 'template' and c[2]['tokenize'] is False); assert asked[1][-1] == dict(role='user', content=['image', 'image', 'What colours are there?']) and asked[1][1]['content'] == 'Hi'
    out, calls, _ = run('worker4.py', 'vision', ask); assert calls[-1][2] == '' and calls[-1][3] == [] and calls[-1][4] and calls[-1][5] == dict(max_tokens=3072, temperature=0.0)   # no picture: token ids
    out, calls, _ = run('visual.py', 'vision', args=['known.png']); assert out.strip() == 'I see red then blue.' and calls[-1][3] == [[768, 384, 'RGB']] and calls[-1][5]['max_tokens'] == 350
    out, calls, _ = run('visual.py', 'text', args=['known.png']); assert 'Not described' in out and [c[0] for c in calls] == ['load lm']
    out, calls, _ = run('worker4.py', 'text', ask, HARBOR_IMAGES='["known.png"]'); assert 'reads text only' in last(out)['answer'] and [c[0] for c in calls] in (['load lm'], ['load lm', 'template', 'lm'])
    for kind, lib in (('text', 'lm'), ('vision', 'vlm')):
        P('config.json').write_text(json.dumps(dict(vision_config={}) if kind == 'vision' else {})); out, calls, err = run('modelcheck.py', kind, args=['probe', 'text', str(d)]); assert last(out)['ok'] and last(out)['kind'] == kind and calls[-1][0] == lib, (out, err)
        out, calls, err = run('modelcheck.py', kind, args=['probe', 'picture', str(d)]); assert not last(out)['ok'] and ('reads text only' if kind == 'text' else 'did not recognise') in last(out)['why'], (out, err)   # this stand-in looks for two shapes, not one
    out, calls, _ = run('worker4.py', 'vision', ask, HARBOR_IMAGES='["known.png"]', HARBOR_BENCH_LIMIT='50'); assert 'too long' in last(out)['answer'] and not [c for c in calls if c[0] == 'vlm' and c[3]], out   # with a picture too
    # Asked to think: a model whose chat template knows nothing of thinking answers at once, and that is its answer. One that can think and never ends has none
    for template, says in (('<|im_start|>', 'Hello ready'), ("{% if enable_thinking is false %}<think>", 'The reasoning budget was reached.')):
        out, calls, _ = run('worker4.py', 'text', ask, HARBOR_DEPTH='Deep', TEMPLATE=template); assert last(out)['answer'].startswith(says), (template, out); assert ('stream' in out) == (says == 'Hello ready'), out
    # The time limit is for an engine that is silent. A slow one that goes on writing is not ended, however long the whole answer takes: here 480 seconds are 2, and voice's 240 are 1, from the first word on
    P('quick.py').write_text("import os, signal, runpy, sys; signal.alarm = lambda s: signal.setitimer(signal.ITIMER_REAL, s / (240 if os.environ['CLOCK'] == 'fast' else 1)); runpy.run_path(sys.argv[1], run_name='__main__')")
    for kind, extra, env, says in (('text', [], {}, 'ready'), ('vision', [], dict(HARBOR_IMAGES='["known.png"]'), 'then blue.'),
                                   ('vision', ['', [dict(name='film.mp4', start=0, end=60, text='Hello', sheet='sheet-1.png', times=[1, 2])]], {}, 'Hello ready')):
        out, _, err = run('quick.py', kind, json.dumps([1, 'What colours are there?', [], *extra]) + '\n', ['worker4.py'], CLOCK='wait', SLOW='0.3', TIMES='2' if kind == 'text' else '4', **env); assert last(out).get('answer', '').endswith(says), (kind, env, out[-300:], err[-300:])
    out, _, err = run('quick.py', 'text', '{"q": "Hello", "past": []}\n', ['talkworker.py'], CLOCK='wait', SLOW='0.3', TIMES='2'); assert last(out).get('answer', '').endswith('ready'), (out[-300:], err[-300:])
    out, _, _ = run('quick.py', 'text', ask, ['worker4.py'], CLOCK='wait', SLOW='9'); assert 'answer' not in last(out), out   # one that says nothing is ended, as before
    # No memory left in the middle: a sentence that helps, and the app is told that the engine itself could not go on. A question that is refused is not that
    for kind, script, given in (('text', 'worker4.py', ask), ('vision', 'worker4.py', ask), ('text', 'talkworker.py', '{"q": "Hello", "past": []}\n')):
        out, _, err = run(script, kind, given, FULL='1'); v = last(out); assert v == dict(answer='Could not finish: The AI engine had to stop. This Mac may be short of memory: close unused applications and try again.', broke=1), (script, kind, out[-300:], err[-300:])
    out, _, _ = run('worker4.py', 'text', ask, HARBOR_BENCH_LIMIT='50'); assert 'too long' in last(out)['answer'] and 'broke' not in last(out)
    P('q.json').write_text('{}'); out, _, _ = run('modelcheck.py', 'text', args=['probe', 'text', str(d)], FULL='1'); assert last(out) == dict(ok=False, error='The AI engine had to stop. This Mac may be short of memory: close unused applications and try again.', broke=1), out   # and it is no result of a test
    print('ok   an answer that is still being written is not ended by the time limit, and an engine that is silent is')
    print('ok   MLX text and pictures: the exact prompt, settings and picture sizes; a known picture is answered by a stand-in that looks at it')

    # One interface. A worker needs to know nothing else about an engine
    sys.path.insert(0, str(d)); import cloud, llamacpp, mlxengine, servers
    for M in (mlxengine.Model, llamacpp.Model, servers.Model, cloud.Model):
        p = inspect.signature(M.stream).parameters; own = M in (mlxengine.Model, llamacpp.Model); assert list(p) == ['self', 'messages', 'limit', 'temperature', 'think', 'images', *(['schema', 'vary', 'plain'] if own else [])] and [q.default for q in list(p.values())[3:]] == [0.0, False, (), *([None, None, None] if own else [])] and callable(M.close), M   # schema: only what DENBOX AI runs itself can be held to one
    for M in (mlxengine.Model, llamacpp.Model): assert list(inspect.signature(M.call).parameters) == ['self', 'messages', 'tools', 'limit', 'think', 'alive', 'temperature', 'vary']
    for M in (llamacpp.Model, servers.Model, cloud.Model):   # they read text only, and say so instead of leaving the picture out
        assert M.sees is False
        try: list(M.stream(object.__new__(M), [dict(role='user', content='x')], 9, images=['p'])); raise SystemExit('a picture was left out in silence')
        except ValueError as e: assert 'ictures' in str(e)
        except cloud.CloudError as e: assert 'ictures' in str(e)
    for s in (mlxengine.Step('a', 1, 2.0, 3, False), llamacpp.Chunk('a', 1, 2.0, 3), servers.Step('a', 1, 2.0, 3)): assert (s.text, s.count, s.generation_tps, s.cut) == ('a', 1, 2.0, False) and s.prompt_tokens in (0, 3)
    assert issubclass(cloud.Model, servers.Told) and issubclass(servers.Model, servers.Told)   # both give a servers.Step
    # A picture model that failed its picture test (blind) is still run by the picture library, but gets no picture
    P('active-model.json').write_text(json.dumps(dict(runtime='bundled', key='k', path=str(d), kind='text', blind=True))); P('calls.jsonl').write_text('')
    r = subprocess.run([sys.executable, '-s', 'worker4.py'], input=ask, capture_output=True, text=True, timeout=60, env={**os.environ, 'HARBOR_IMAGES': '["known.png"]'}); assert 'reads text only' in last(r.stdout)['answer'], (r.stdout, r.stderr)
    r = subprocess.run([sys.executable, '-s', 'worker4.py'], input=ask, capture_output=True, text=True, timeout=60); assert last(r.stdout)['answer'] == 'Hello ready' and 'load vlm' in P('calls.jsonl').read_text(), (r.stdout, r.stderr)
    # Tool calls, in the form of the model's own template (read by mlx_lm, here a stand-in); nothing else is taken for one
    form = types.SimpleNamespace(tool_call_start='<tool_call>', tool_call_end='</tool_call>', parse_tool_call=lambda text, tools: json.loads(text)); sys.modules.update({'mlx_lm': types.ModuleType('mlx_lm'), 'mlx_lm.tokenizer_utils': types.SimpleNamespace(_infer_tool_parser=lambda t: t.form), 'mlx_lm.tool_parsers': types.ModuleType('t'), 'mlx_lm.tool_parsers.json': form})
    def called(text, form='json'): m = mlxengine.Model(None, types.SimpleNamespace(form=form, apply_chat_template=lambda *a, **k: [1]), False); m.run = lambda ids, limit, *more: [mlxengine.Step(c, 1, 1.0, 1, False) for c in text]; came = []; got = m.call([], [], 9, alive=lambda: came.append(1)); assert len(came) == len(text); return got   # who waits is told of every token
    one = '<tool_call>{"name": "f", "arguments": {"a": "1"}}</tool_call>'; assert called('<think>' + one + '</think>I look.' + one + '<|im_end|>') == ('I look.', [('f', dict(a='1'))]) and called(one * 2)[1] == [('f', dict(a='1'))] * 2 and called('I call f with a = 1.') == ('I call f with a = 1.', [])
    for text, form, why in (('<tool_call>{"name', 'json', 'cannot be read'), ('<tool_call>{"tool": "f"}</tool_call>', 'json', 'cannot be read'), ('<tool_call>{"name": "f", "arguments": "a = 1"}</tool_call>', 'json', 'cannot be read'), ('<tool_call>7</tool_call>', 'json', 'cannot be read'), ('x', None, 'does not say how')):
        try: called(text, form); raise SystemExit('accepted')
        except ValueError as e: assert why in str(e)
    os.chdir(here)
for f in ('worker4.py', 'legalworker.py', 'talkworker.py', 'visual.py', 'agentworker.py', 'qwen.py'): assert 'stream_generate' not in P(f).read_text() and 'mlx_vlm.load' not in P(f).read_text(), f
print('ok   every engine has the same interface, and no worker calls MLX around it')
print('PASS engines behind one interface')

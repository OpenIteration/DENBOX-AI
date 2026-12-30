"""The real client libraries of OpenAI, Anthropic and Ollama against the local API, with a real model.
Usage: clients.py <folder of an MLX model that reads pictures> <python with openai, anthropic and ollama> [<folder with node_modules/openai and node_modules/ollama>]
Not part of the regression: it needs a model and libraries that are on this Mac already. Nothing is downloaded here; the model is linked, not copied or changed.
REAL: the model and its tests by the app's own code, the engine, the memory check, the service, the libraries as their makers publish them. SIMULATED: nothing; no window is involved.
A sandbox shuts every connection but 127.0.0.1, the Keychain and the owner's data folders, for the service and for the clients."""
import json, os, pathlib, pwd, shutil, socket, subprocess, sys, tempfile, time
P = pathlib.Path; repo = P(__file__).resolve().parents[3]; model, python = P(sys.argv[1]).resolve(), sys.argv[2]; node = sys.argv[3] if len(sys.argv) > 3 else None
real = P(pwd.getpwuid(os.getuid()).pw_dir); T = P(tempfile.mkdtemp(prefix='DENBOXClients.')).resolve(); D = T / 'data'; bad = 0
BOX = '(version 1)(allow default)(deny network*)(allow network* (local unix))(allow network-bind (local ip "localhost:*"))(allow network-inbound (local ip "localhost:*"))(allow network-outbound (remote ip "localhost:*"))' + ''.join('(deny file-read* file-write* (subpath "%s"))' % p for p in (real / 'Library/Application Support/DENBOX AI', real / 'Library/Application Support/HarborLocal', real / '.omlx', real / 'Library/Keychains'))
env = dict(PATH='/usr/bin:/bin:/usr/sbin:/opt/homebrew/bin:/usr/local/bin', HOME=str(T / 'home'), DENBOX_HOME=str(D), DENBOX_NO_KEYCHAIN='1', LANG='en_US.UTF-8')
def run(*a, seconds=300, at=None, **more): return subprocess.run(['/usr/bin/sandbox-exec', '-p', BOX, *map(str, a)], cwd=at or D, env=env | more, capture_output=True, text=True, timeout=seconds, stdin=subprocess.DEVNULL)
def check(name, ok, detail=''):
    global bad; print(('PASS  ' if ok else 'FAIL  ') + name + ('' if ok else ' | ' + str(detail)[-900:]), flush=True); bad += not ok
ADOPT = """import runpy,sys,json
D=runpy.run_path('desk.py')['Desk']('cli');M,H=D.models,D.hub;k=H['import_folder'](sys.argv[1],M.supported());r=M.test(k,D.link['Job']('test'),D.engine,lambda **v:None);H['set_active'](k);D.close();print(json.dumps(dict(r,key=k,can=D.can(k,H['installed']()[k]))))"""
PY = r'''
import base64, io, json, sys, time, openai, anthropic, ollama
from PIL import Image, ImageDraw
base, key = sys.argv[1:]
def shot(kind):
    im = Image.new('RGB', (480, 320), 'white'); d = ImageDraw.Draw(im); (d.ellipse if kind == 'circle' else d.rectangle)((140, 60, 340, 260), fill='red' if kind == 'circle' else 'blue'); b = io.BytesIO(); im.save(b, 'PNG'); return base64.b64encode(b.getvalue()).decode()
A, B = shot('circle'), shot('square'); FR = 'What is the capital of France? Answer with one word.'
def check(n, ok, d=''): print(json.dumps([n, bool(ok), str(d)[:600]]), flush=True)
def case(n, f):
    try: r = f(); check(n, r[0] if isinstance(r, tuple) else r, r[1] if isinstance(r, tuple) else '')
    except Exception as e: check(n, False, '%s: %s' % (type(e).__name__, e))
o = openai.OpenAI(base_url=base + '/v1', api_key=key, max_retries=0); a = anthropic.Anthropic(base_url=base, api_key=key, max_retries=0); l = ollama.Client(host=base, headers={'Authorization': 'Bearer ' + key}); M = 'denbox'
props = dict(type='object', properties=dict(number=dict(type='string', description='Number of the parcel')), required=['number']); fn = dict(name='find_parcel', description='Tells on which shelf a parcel is stored.', parameters=props); Q = 'On which shelf is parcel number 48213? Use a tool to find out, then tell me the name of the shelf.'
form = dict(type='object', properties=dict(shape=dict(enum=['circle', 'square', 'triangle']), color=dict(type='string')), required=['shape', 'color'], additionalProperties=False)

def chat():
    r = o.chat.completions.create(model=M, messages=[dict(role='user', content=FR)]); return 'Paris' in r.choices[0].message.content and r.model == M and r.usage.total_tokens > 5, r
case('openai: Chat Completions', chat)
def stream():
    s = o.chat.completions.create(model=M, messages=[dict(role='user', content='Count from 1 to 10.')], stream=True, stream_options=dict(include_usage=True)); c = list(s); t = ''.join(x.choices[0].delta.content or '' for x in c if x.choices); return '10' in t and len(c) > 8 and c[-1].usage.completion_tokens > 5, t
case('openai: Chat Completions in pieces', stream)
def tools():
    m = [dict(role='user', content=Q)]; r = o.chat.completions.create(model=M, messages=m, tools=[dict(type='function', function=fn)]); c = r.choices[0].message.tool_calls[0]
    if json.loads(c.function.arguments).get('number') != '48213': return False, r
    m += [r.choices[0].message, dict(role='tool', tool_call_id=c.id, content='Shelf: Amber 7')]; r = o.chat.completions.create(model=M, messages=m, tools=[dict(type='function', function=fn)]); return 'Amber 7' in (r.choices[0].message.content or ''), r
case('openai: a tool is proposed, and its result is used', tools)
def toolstream():
    with o.chat.completions.stream(model=M, messages=[dict(role='user', content=Q)], tools=[dict(type='function', function=fn)]) as s: r = s.get_final_completion()
    return json.loads(r.choices[0].message.tool_calls[0].function.arguments) == dict(number='48213'), r
case('openai: a tool is proposed in pieces, put together by the library', toolstream)
def schema():
    from pydantic import BaseModel
    class City(BaseModel): city: str; country: str; capital: bool
    r = o.chat.completions.parse(model=M, messages=[dict(role='user', content='Describe Paris.')], response_format=City); p = r.choices[0].message.parsed; return p.city == 'Paris' and p.capital is True, r
case('openai: an answer in the shape of a class', schema)
def shots():
    m = lambda x: dict(type='image_url', image_url=dict(url='data:image/png;base64,' + x)); got = []
    for x in (A, B): r = o.chat.completions.create(model=M, messages=[dict(role='user', content=[m(x), dict(type='text', text='Which shape is in the picture, and which color has it?')])], response_format=dict(type='json_schema', json_schema=dict(name='s', schema=form, strict=True))); got.append(json.loads(r.choices[0].message.content))
    return [(g['shape'], g['color'].lower()) for g in got] == [('circle', 'red'), ('square', 'blue')], got
case('openai: a picture, answered as checked JSON', shots)
def many():
    m = lambda x: dict(type='image_url', image_url=dict(url='data:image/png;base64,' + x)); r = o.chat.completions.create(model=M, messages=[dict(role='user', content=[m(A), dict(type='text', text='Remember this picture. What shape is it?')]), dict(role='assistant', content='A circle.'), dict(role='user', content=[m(B), dict(type='text', text='Name the color of the first picture and the color of this second picture, in this order.')])]); t = r.choices[0].message.content.lower(); return 'red' in t and 'blue' in t and t.index('red') < t.index('blue'), t
case('openai: pictures at two places of a conversation', many)
def responses():
    r = o.responses.create(model=M, instructions='Answer with one word.', input='What is the capital of France?'); return 'Paris' in r.output_text and r.status == 'completed', r
case('openai: Completions, whole and in pieces', lambda: (lambda r, c: ('Paris' in r.choices[0].text and r.object == 'text_completion' and ''.join(x.choices[0].text for x in c) == r.choices[0].text and len(c) > 2, r))(o.completions.create(model=M, prompt='The capital of France is', max_tokens=8), list(o.completions.create(model=M, prompt='The capital of France is', max_tokens=8, stream=True))))
case('openai: Responses', responses)
def respstream():
    with o.responses.stream(model=M, input='Count from 1 to 10.') as s: kinds = [e.type for e in s]; r = s.get_final_response()
    return '10' in r.output_text and kinds[0] == 'response.created' and kinds[-1] == 'response.completed' and kinds.count('response.output_text.delta') > 5, kinds
case('openai: Responses in pieces', respstream)
def resptools():
    t = [dict(type='function', strict=False, **fn)]; r = o.responses.create(model=M, input=Q, tools=t); c = next(x for x in r.output if x.type == 'function_call'); r2 = o.responses.create(model=M, tools=t, input=[dict(role='user', content=Q), *[x.model_dump(exclude_none=True) for x in r.output], dict(type='function_call_output', call_id=c.call_id, output='Shelf: Amber 7')]); return 'Amber 7' in r2.output_text, (r, r2)
case('openai: Responses with a tool', resptools)
def hang():
    s = o.chat.completions.create(model=M, messages=[dict(role='user', content='Write a very long story about a lighthouse, at least two thousand words.')], max_tokens=4000, stream=True); n = 0
    for x in s:
        n += 1
        if n > 20: break
    s.close(); t = time.time(); r = o.chat.completions.create(model=M, messages=[dict(role='user', content='What is 2 + 3? Answer with the number only.')]); return '5' in r.choices[0].message.content and time.time() - t < 8, time.time() - t
case('openai: hanging up stops the answer, and the next one works', hang)
def errors():
    out = []
    for f, e in ((lambda: o.chat.completions.create(model='none', messages=[dict(role='user', content='x')]), openai.NotFoundError), (lambda: o.chat.completions.create(model=M, messages=[dict(role='user', content='x')], logprobs=True), openai.BadRequestError), (lambda: openai.OpenAI(base_url=base + '/v1', api_key='wrong', max_retries=0).models.list(), openai.AuthenticationError),
                 (lambda: a.messages.create(model='none', max_tokens=5, messages=[dict(role='user', content='x')]), anthropic.NotFoundError), (lambda: anthropic.Anthropic(base_url=base, api_key='wrong', max_retries=0).models.list(), anthropic.AuthenticationError), (lambda: l.chat(model='none', messages=[dict(role='user', content='x')]), ollama.ResponseError)):
        try: f(); out.append('no error')
        except e as x: out.append(getattr(x, 'status_code', 0))
    return out == [404, 400, 401, 404, 401, 404], out
case('every library gives its own kind of error', errors)
case('openai and anthropic: the list of models', lambda: ([m.id for m in o.models.list()] == [m.id for m in a.models.list()] and [m.id for m in o.models.list() if 'text' in m.abilities] == [o.models.list().data[0].id], list(a.models.list())))
W = 'macos-sentences'
if any(m.id == W for m in o.models.list()): case('openai and ollama: the same numbers for a text', lambda: (lambda x, y, z: (len(x) == 512 and max(abs(p - q) for p, q in zip(x, y)) < 1e-6 and max(abs(p - q) for p, q in zip(y, z)) < 1e-6, x[:4]))(o.embeddings.create(model=W, input='The cat sleeps.').data[0].embedding, list(l.embed(model=W, input='The cat sleeps.').embeddings[0]), list(l.embeddings(model=W, prompt='The cat sleeps.').embedding)))

case('anthropic: Messages', lambda: (lambda r: ('Paris' in r.content[0].text and r.stop_reason == 'end_turn' and r.usage.input_tokens > 5, r))(a.messages.create(model=M, max_tokens=50, system='You answer briefly.', messages=[dict(role='user', content=FR)])))
def astream():
    with a.messages.stream(model=M, max_tokens=100, messages=[dict(role='user', content='Count from 1 to 10.')]) as s: t = list(s.text_stream); r = s.get_final_message()
    return '10' in ''.join(t) and len(t) > 5 and r.usage.output_tokens > 5 and r.stop_reason == 'end_turn', r
case('anthropic: Messages in pieces', astream)
def atools():
    t = [dict(name=fn['name'], description=fn['description'], input_schema=props)]; m = [dict(role='user', content=Q)]
    with a.messages.stream(model=M, max_tokens=300, tools=t, messages=m) as s: r = s.get_final_message()
    c = next(x for x in r.content if x.type == 'tool_use')
    if r.stop_reason != 'tool_use' or c.input != dict(number='48213'): return False, r
    r = a.messages.create(model=M, max_tokens=300, tools=t, messages=m + [dict(role='assistant', content=r.content), dict(role='user', content=[dict(type='tool_result', tool_use_id=c.id, content='Shelf: Amber 7')])]); return 'Amber 7' in r.content[0].text, r
case('anthropic: a tool is proposed in pieces, and its result is used', atools)
case('anthropic: a picture', lambda: (lambda r: ('red' in r.content[0].text.lower() and 'circle' in r.content[0].text.lower(), r))(a.messages.create(model=M, max_tokens=60, messages=[dict(role='user', content=[dict(type='image', source=dict(type='base64', media_type='image/png', data=A)), dict(type='text', text='Which shape is this, and which color has it?')])])))
def count():
    m = [dict(role='user', content=FR)]; n = a.messages.count_tokens(model=M, messages=m).input_tokens; r = a.messages.create(model=M, max_tokens=9, messages=m).usage.input_tokens; return n == r, (n, r)
case('anthropic: counted tokens are the tokens that are read', count)

case('ollama: chat', lambda: (lambda r: ('Paris' in r.message.content and r.eval_count > 0, r))(l.chat(model=M, messages=[dict(role='user', content=FR)])))
case('ollama: chat in pieces', lambda: (lambda c: ('10' in ''.join(x.message.content or '' for x in c) and len(c) > 8 and c[-1].done, c[-1]))(list(l.chat(model=M, messages=[dict(role='user', content='Count from 1 to 10.')], stream=True))))
def otools():
    def find_parcel(number: str) -> str:
        """Tells on which shelf a parcel is stored.

        Args:
            number: Number of the parcel
        """
    m = [dict(role='user', content=Q)]; r = l.chat(model=M, messages=m, tools=[find_parcel]); c = r.message.tool_calls[0]
    if c.function.name != 'find_parcel' or c.function.arguments['number'] != '48213': return False, r
    r = l.chat(model=M, messages=m + [r.message, dict(role='tool', tool_name='find_parcel', content='Shelf: Amber 7')], tools=[find_parcel]); return 'Amber 7' in r.message.content, r
case('ollama: a Python function as a tool, and its result is used', otools)
case('ollama: a picture, answered in a schema', lambda: (lambda r: (json.loads(r.message.content) == dict(shape='square', color='blue'), r))(l.chat(model=M, messages=[dict(role='user', content='Which shape is in the picture, and which color has it?', images=[base64.b64decode(B)])], format=form)))
case('ollama: a raw prompt', lambda: (lambda r: ('Paris' in r.response, r))(l.generate(model=M, prompt='The capital of France is', raw=True, options=dict(num_predict=8))))
case('ollama: generate, list, show and ps', lambda: ('Paris' in l.generate(model=M, prompt=FR).response and len(l.list().models) == 1 and 'vision' in l.show(M).capabilities and len(l.ps().models) == 1, l.show(M)))
'''
JS = r'''
import OpenAI from 'openai'; import { Ollama } from 'ollama';
const [base, key] = process.argv.slice(2), M = 'denbox', FR = 'What is the capital of France? Answer with one word.', Q = 'On which shelf is parcel number 48213? Use a tool to find out.';
const check = (n, ok, d = '') => console.log(JSON.stringify([n, !!ok, String(typeof d === 'string' ? d : JSON.stringify(d)).slice(0, 600)]));
const it = async (n, f) => { try { const [ok, d] = await f(); check(n, ok, d) } catch (e) { check(n, false, e.stack || e) } };
const o = new OpenAI({ baseURL: base + '/v1', apiKey: key, maxRetries: 0 }), l = new Ollama({ host: base, headers: { Authorization: 'Bearer ' + key } });
const tool = { type: 'function', function: { name: 'find_parcel', description: 'Tells on which shelf a parcel is stored.', parameters: { type: 'object', properties: { number: { type: 'string', description: 'Number of the parcel' } }, required: ['number'] } } };
await it('openai for JavaScript: in pieces', async () => { let t = '', n = 0; for await (const c of await o.chat.completions.create({ model: M, stream: true, messages: [{ role: 'user', content: 'Count from 1 to 10.' }] })) { t += c.choices[0]?.delta?.content || ''; n++ } return [t.includes('10') && n > 8, t] });
await it('openai for JavaScript: a tool', async () => { const r = await o.chat.completions.create({ model: M, messages: [{ role: 'user', content: Q }], tools: [tool] }); return [JSON.parse(r.choices[0].message.tool_calls[0].function.arguments).number === '48213', r] });
await it('openai for JavaScript: Responses', async () => { const r = await o.responses.create({ model: M, input: FR }); return [r.output_text.includes('Paris'), r] });
await it('ollama for JavaScript: whole', async () => { const r = await l.chat({ model: M, messages: [{ role: 'user', content: FR }] }); return [r.message.content.includes('Paris'), r] });
await it('ollama for JavaScript: in pieces, a tool', async () => { let c = [], done; for await (const p of await l.chat({ model: M, stream: true, messages: [{ role: 'user', content: Q }], tools: [tool] })) { c.push(...(p.message.tool_calls || [])); done = p.done } return [done && c.length === 1 && c[0].function.arguments.number === '48213', c] });
'''
def heard(r, who):
    rows = [json.loads(x) for x in r.stdout.splitlines() if x.startswith('[')]
    for n, ok, d in rows: check(n, ok, d)
    check('%s ran to its end' % who, r.returncode == 0 and rows, r.stderr[-900:])
try:
    D.mkdir(mode=0o700); (T / 'home').mkdir(); (D / 'gpu.lock').touch(); (D / 'models').mkdir()
    for f in repo.glob('*.py'): (D / f.name).symlink_to(f)
    for n in ('q4run', 'tested.json', 'help.json'): (D / n).symlink_to(repo / n) if (repo / n).exists() else None
    (D / 'denbox-runtime').symlink_to((repo / 'build/runtime').resolve()); inner = D / 'denbox-runtime/bin/python3'
    r = run(inner, '-I', '-c', ADOPT, model); v = json.loads(r.stdout.splitlines()[-1]) if r.returncode == 0 else {}; check('the model is linked and passes the test of the app', v.get('ok'), r.stdout + r.stderr); print('      what its tests say it can do:', v.get('can'))
    cli = lambda *a: json.loads(run(inner, '-I', D / 'cli.py', *a, '--json').stdout or 'null'); key = cli('keys', 'new', 'clients')['key']
    with socket.socket() as s: s.bind(('127.0.0.1', 0)); port = s.getsockname()[1]
    check('the service starts', (cli('server', 'start', '--port', str(port)) or {}).get('port') == port); base = 'http://127.0.0.1:%d' % port; t = time.time()
    heard(run(python, '-I', '-c', PY, base, key), 'Python')
    if node: (D / 'clients.mjs').write_text(JS); (D / 'node_modules').symlink_to(P(node).resolve() / 'node_modules'); heard(run('/usr/bin/env', 'node', D / 'clients.mjs', base, key), 'JavaScript')
    if shutil.which('claude'):   # Claude Code itself, in a throwaway project, with a service of its own that has room for it. The fence around it lets nothing out of this Mac
        run(inner, '-I', D / 'cli.py', 'server', 'stop'); there = T / 'project'; there.mkdir(); (there / 'notes.txt').write_text('Parcel 48213 lies on shelf B7.\nParcel 100 lies on shelf C1.\n'); (there / 'price.py').write_text('PRICE = 10\n')
        go = lambda *a: run(inner, '-I', D / 'cli.py', 'launch', 'claude', '--port', str(port), '--', *a, at=there, PATH=env['PATH'] + ':' + str(P(shutil.which('claude')).parent), CLAUDE_CONFIG_DIR=str(T / 'claude'), ANTHROPIC_BASE_URL='https://example.invalid', ANTHROPIC_AUTH_TOKEN='not to be passed on')
        r = go('-p', '--output-format', 'json', 'On which shelf is parcel 48213? Read the file notes.txt to find out.'); v = json.loads(r.stdout or '{}'); check('Claude Code reads a file and answers', r.returncode == 0 and 'B7' in str(v.get('result')) and v.get('num_turns', 0) > 1, r.stdout + r.stderr); print('     ', str(v.get('result'))[:200])
        r = go('-p', '--permission-mode', 'acceptEdits', 'In the file price.py change the price from 10 to 12. Read the file first, then edit it.'); check('Claude Code changes a file', (there / 'price.py').read_text().strip() == 'PRICE = 12', (there / 'price.py').read_text() + r.stdout + r.stderr)
        check('its key and the service of the run are gone', cli('keys', 'list')['keys'] and all('Launched' not in k['name'] for k in cli('keys', 'list')['keys']) and not cli('server', 'status')['running'])
    print('      %.0f s for all clients' % (time.time() - t)); left = [r for r in cli('runs')['runs'] if r['state'] not in ('done', 'cancelled', 'failed', 'refused')]; check('every run has its end in the record', not left, left)
finally:
    r = run(D / 'denbox-runtime/bin/python3', '-I', D / 'cli.py', 'server', 'stop'); shutil.rmtree(T, ignore_errors=True)
print('PASS real clients' if not bad else '%d FAILED' % bad); sys.exit(bool(bad))

"""denbox: DENBOX AI in a terminal. `denbox help` lists the commands; docs/CLI.md explains them with examples.

Results go to stdout and everything else to stderr, so that a pipe holds only the result. With --json every result is JSON, one object on a line for an answer in pieces.
It uses the models, the engine, the checks and the data folder of the app. It asks for text and gets text: no command here runs what a model writes.

Exit codes: 0 done · 1 it did not work · 2 the command is not written right · 3 refused, the text says why · 4 there is no such model, run or key · 130 stopped with Control-C."""
import argparse, base64, contextlib, json, os, pathlib, re, runpy, select, shutil, signal, subprocess, sys, threading, time

HERE = pathlib.Path(__file__).resolve().parent
DATA = pathlib.Path(os.environ.get('DENBOX_HOME') or pathlib.Path.home() / 'Library/Application Support/DENBOX AI')
FILES, TEXT = 8, 200_000


class Bad(Exception):
    def __init__(self, text, code=1): super().__init__(text); self.code = code


def note(text): print(text, file=sys.stderr, flush=True)
def out(args, v, text): print(json.dumps(v) if args.json else text, flush=True)
def size(n): return '–' if not isinstance(n, (int, float)) or n <= 0 else '%.1f GB' % (n / 1e9) if n >= 1e9 else '%.0f MB' % max(1, n / 1e6)
def clean(t): return ''.join(c for c in str(t) if c.isprintable())
def shown(t): return ''.join(c for c in t if c in '\n\t' or c.isprintable())   # an answer cannot send orders to the terminal


def table(head, rows):
    rows = [[clean(c) for c in r] for r in rows]; wide = [max(len(r[n]) for r in [head, *rows]) for n in range(len(head))]
    return '\n'.join('  '.join(c.ljust(w) for c, w in zip(r, wide)).rstrip() for r in [head, *rows])


def desk(**more):
    try: return runpy.run_path(str(HERE / 'desk.py'))['Desk']('cli', **more)
    except OSError as e: raise Bad('The data folder of DENBOX AI cannot be used: %s' % e.strerror, 3)
def serving(): return runpy.run_path(str(HERE / 'serve.py'))
def flight(): return runpy.run_path(str(HERE / 'flight.py'))['shared']()


# ---------- commands
def version(a): v = runpy.run_path(str(HERE / 'assistantlink.py'))['appversion'](); out(a, dict(version=v), v)


def models(a):
    d = desk(); rows = d.list(); own = [dict(name=n, preset=True, model=m['name'], digest=m['digest']) for n, p, m in d.named()]
    out(a, dict(models=rows, presets=own), table(['NAME', 'FORMAT', 'SIZE', 'NEEDS', 'STATE', 'FINGERPRINT'], [[m['name'] + (' (chosen in the app)' if m['denbox'] else ''), m['format'], size(m['size']), '%.1f GB' % m['need'] if m['need'] else '–', 'ready' if m['usable'] else 'not usable', (m['digest'] or 'not known')[:12]] for m in rows] + [[p['name'], 'preset', '–', '–', 'of ' + p['model'], (p['digest'] or 'not known')[:12]] for p in own]) if rows else 'No models yet. Get one in DENBOX AI: Preferences, Models.')


def basis(d, name): p = d.preset(name); return d.view(*d.find(p['model'] if p else name))   # what is known of a model, or of the one a preset stands on


def show(a):
    d = desk(); p = d.preset(a.model)
    if p: return out(a, dict(p, name=a.model.lower(), preset=True), '\n'.join('%-13s %s' % (k, shown(str(v))) for k, v in dict(p, stop=', '.join(map(repr, p.get('stop', []))) or '–').items()))
    m = d.view(*d.find(a.model)); out(a, m, '\n'.join('%-13s %s' % (k, clean('–' if v is None else v)) for k, v in m.items() if k not in ('why',) or v))


def sure(a, what):
    """The owner's yes. Without a terminal to ask in, only --yes is one."""
    if a.yes: return
    if not sys.stdin.isatty(): raise Bad(what + ' Nothing was done: say yes with --yes.', 3)
    print(what + ' [y/N] ', end='', file=sys.stderr, flush=True)
    if sys.stdin.readline().strip().lower() not in ('y', 'yes'): raise Bad('Nothing was done.', 3)


@contextlib.contextmanager
def working():
    """While a command downloads or tests a model: the app then leaves that model alone when it starts (recover in models.py)."""
    import fcntl
    with open('cli.lock', 'a') as f: fcntl.flock(f, fcntl.LOCK_SH); yield


def held(a, f):
    """f(job), which Control-C ends in good order."""
    d = a.desk; job, box, over = d.link['Job'](a.command), {}, threading.Event()
    def work():
        try: box['r'] = f(job)
        except BaseException as e: box['e'] = e
        finally: over.set()
    threading.Thread(target=work, daemon=True).start(); asked = False
    while not over.is_set():
        try: over.wait(.1)
        except KeyboardInterrupt: job.off.set(); asked = True
    if asked: raise KeyboardInterrupt
    if 'e' in box: raise box['e']
    return box['r']


def search(a):
    r = desk().models.search(' '.join(a.words)[:80], 0, None, 'gguf' if a.gguf else 'mlx'); rows = r['models']
    out(a, dict(models=rows, more=r['more']), table(['NAME', 'SIZE', 'FORMAT', 'HERE'], [[m['repo'], size(m['size']), str(m['format']).upper(), str(m['blocked'] or {True: 'fits', False: 'too large'}.get(m['fits'] if isinstance(m['fits'], bool) else None, ''))] for m in rows]) if rows else 'Nothing was found.')
    if r['warning'] and not a.json: note(r['warning'])


def pull(a):
    """Downloads one model from Hugging Face after a yes, checks every file, and tests it."""
    d = a.desk = desk(); M = d.models; repo, _, variant = a.model.partition(':'); i = M.details(repo); kind = None
    if variant or not i['key'] and i['format'] == 'GGUF':
        kind = next((v for v in i['variants'] if v['id'].lower() == variant.lower()), None)
        if not kind: raise Bad('Say which file: %s' % ', '.join('%s:%s (%s)' % (repo, v['id'], size(v['size'])) for v in i['variants'] if not v['blocked']) if i['variants'] else 'This model has no such file.', 2)
        if kind['blocked']: raise Bad(clean(kind['blocked']), 3)
    elif i['key'] and (d.hub['installed']().get(i['key']) or {}).get('state') != 'FAILED': return out(a, dict(key=i['key'], state='HERE'), 'This model is already on this Mac.')
    elif i['status'] != 'supported': raise Bad(clean(i['why']) or 'This model cannot be used here.', 3)
    big = kind['size'] if kind else i['size']
    if not a.quiet: note('%s%s\nLicence: %s · revision %s · from huggingface.co\nSize: %s · memory it needs: %s · free on this disk: %s' % (repo, ':' + kind['id'] if kind else '', clean(i['license'] or 'not said'), i['commit'][:12], size(big), '%.1f GB' % i['need'] if i.get('need') else 'known after the download', size(M.free())))
    sure(a, 'Download it?'); last = [0]
    def tell(**v):
        if a.json: print(json.dumps(v), flush=True)
        elif not a.quiet and (v.get('note') or time.monotonic() - last[0] > 1): last[0] = time.monotonic(); done, total = v.get('done') or 0, v.get('total') or big or 0; note(clean(v['note']) if v.get('note') else '%3d %%  %s of %s%s' % (100 * done // total if total else 0, size(done), size(total), '  %s a second' % size(v['speed']) if v.get('speed') else ''))
    def go(job):
        threading.Thread(target=lambda: (job.off.wait(), [M.pause(k) for k in list(M.going) if k != '…']), daemon=True).start(); return M.download(repo, tell, None, i['commit'], kind and kind['id'])
    try:
        with working(): r = held(a, go)
    except KeyboardInterrupt: note('Paused. What is here is kept; the same command goes on with it.'); raise
    if r['state'] not in ('INSTALLED', 'HERE'): raise Bad(clean(r.get('message') or 'It is not whole yet (%s). The same command goes on with it.' % str(r['state']).lower()))
    if a.no_test: return out(a, dict(r, tested=False), 'It is here and its files are right. It answers after its test: denbox test %s' % repo)
    return tested(a, r['key'])


def tested(a, key):
    a.quiet or a.json or note('Testing it: it has to answer on this Mac before it can be used…')
    try:
        with working(): v = held(a, lambda job: a.desk.models.test(key, job, a.desk.engine, lambda **k: None))
    finally: a.desk.close()
    out(a, dict(key=key, state='READY' if v['ok'] else 'FAILED', **v), 'It answers%s.%s' % (', %.0f tokens a second' % v['speed'] if v.get('speed') else '', {True: ' It can answer as JSON.', False: ' It did not pass the test for answers as JSON.'}.get(v.get('structured'), '')) if v['ok'] else 'It did not pass its test: %s' % clean(v['why'] or 'no usable answer')); return 0 if v['ok'] else 1


def test(a): a.desk = desk(); return tested(a, a.desk.find(a.model)[0])


def create(a):
    """A preset: a model with instructions and settings under a name of its own."""
    d = desk(); P = d.presets; at = lambda f: pathlib.Path(a.cwd, f).expanduser()
    def read(f):
        try: raw = at(f).read_bytes() if at(f).is_file() and at(f).stat().st_size <= TEXT else None
        except OSError as e: raise Bad('%s: %s' % (clean(f), e.strerror), 2)
        try: return raw.decode('utf-8')
        except (AttributeError, UnicodeDecodeError): raise Bad('%s is not a text file, or too large.' % clean(f), 2)
    try:
        name = P.named(a.name.lower()); v = P.modelfile(read(a.modelfile)) if a.modelfile else {}; given = dict(model=a.base, system=read(a.system_file) if a.system_file else a.system, temperature=a.temperature, top_p=a.top_p, seed=a.seed, limit=a.max_tokens, stop=a.stop or None)
        v = P.good({**v, **{k: x for k, x in given.items() if x is not None}}); return kept(a, d, name, v)
    except P.Wrong as e: raise Bad(str(e), 2)


def kept(a, d, name, v):
    try: d.settle(name, v, a.force)
    except Exception as e:
        if getattr(e, 'code', '') == 'exists': raise Bad('There is already a preset with this name. --force writes over it.', 3)
        raise
    out(a, dict(created=name, **v), 'Made. Use it like a model: denbox run %s "your question"' % name)


def copy(a):
    d = desk(); p = d.preset(a.model)
    try: return kept(a, d, d.presets.named(a.name.lower()), p or dict(model=d.find(a.model)[0]))
    except d.presets.Wrong as e: raise Bad(str(e), 2)


def remove(a):
    d = desk()
    if d.preset(a.model):
        n = a.model.lower().removesuffix(':latest'); sure(a, 'Delete the preset %s, with its instructions and settings? Its model stays.' % n)
        d.unsettle(n)
        return out(a, dict(removed=n, preset=True), 'Deleted. Its model stays.')
    key, e = d.find(a.model); m = d.view(key, e); H = d.hub; mine = H['registry']()
    if e.get('personal'): raise Bad('This is a personal version. Delete it in the app: Model Lab.', 3)
    if [k for k, v in mine.items() if isinstance(v, dict) and v.get('personal') and k != key and v.get('path') == e.get('path')]: raise Bad('A personal version stands on this model. Delete that one first, in the app: Model Lab.', 3)
    if m['denbox']: raise Bad('This is the model chosen in the app. Choose another one there first.', 3)
    sure(a, 'Forget %s? Its folder is your own and stays.' % clean(m['name']) if e.get('imported') else 'Delete %s from this Mac (%s)? It can be downloaded again.' % (clean(m['name']), size(m['size'])))
    if ((serving()['running']() or {}).get('loaded') or {}).get('key') == key: serving()['unload']()
    job = d.link['Job']('remove'); gate = d.engine.lock(job, lambda **v: note('Waiting: an answer is being written…'))
    if gate is None: raise KeyboardInterrupt
    try: H['remove'](key)
    finally: gate.close()
    out(a, dict(removed=key), 'It is off the list; your folder is untouched.' if e.get('imported') else 'Deleted.')


def doctor(a):
    link = runpy.run_path(str(HERE / 'assistantlink.py')); rows = []
    def look(name, good, text): rows.append(dict(check=name, ok=bool(good), text=text))
    why = link['ready'](); look('set up', not why, why or 'This command belongs to the DENBOX AI that is set up here.')
    if not why:
        d = desk(); have = d.list(); usable = [m for m in have if m['usable']]; E = d.hub['ENGINE']
        for n in ('bundled', 'llama'): look(E['ENGINES'][n]['name'], E['present'](n), 'there' if E['present'](n) else 'missing: download the app again')
        look('models', usable, '%d of %d can answer' % (len(usable), len(have)) if have else 'None yet. Get one in DENBOX AI: Preferences, Models. Or: denbox search qwen3, then denbox pull.')
        room, G = d.hub['room']() / 2 ** 30, 2 ** 30; look('memory', link['pressure']() == 1, 'a model may use up to %.1f GB; macOS calls the memory %s' % (room, {1: 'normal', 2: 'tight', 4: 'critical'}.get(link['pressure'](), 'unknown')))
        free = d.models.free(); look('disk', free > 5 * G, '%s free' % size(free)); r = serving()['running'](); look('local API', True, 'running on 127.0.0.1:%s' % r['port'] if r else 'off')
    good = all(r['ok'] for r in rows); out(a, dict(ok=good, checks=rows), '\n'.join('%s %-28s %s' % ('ok  ' if r['ok'] else 'NO  ', r['check'], r['text']) for r in rows)); return 0 if good else 1


def words(a):
    """The question: the words of the command, then the files, then what came through a pipe."""
    parts = [' '.join(a.prompt)] if a.prompt else []
    if len(a.file) > FILES: raise Bad('At most %d files.' % FILES, 2)
    for f in a.file:
        p = pathlib.Path(a.cwd, f).expanduser()
        try: raw = p.read_bytes() if p.is_file() and p.stat().st_size <= TEXT else None
        except OSError as e: raise Bad('%s: %s' % (clean(f), e.strerror), 2)
        if raw is None: raise Bad('%s is not a file, or is larger than %d KB.' % (clean(f), TEXT // 1000), 2)
        try: parts.append('File %s:\n%s' % (p.name, raw.decode('utf-8')))
        except UnicodeDecodeError: raise Bad('%s is not a text file. Attach it in the app instead.' % clean(f), 2)
    if not sys.stdin.isatty():
        if not a.quiet and not select.select([sys.stdin], [], [], 2)[0]: note('Waiting for the text from the pipe. If there is none, end the command with: < /dev/null')
        given = sys.stdin.read(TEXT + 1)
        if len(given) > TEXT: raise Bad('The text from the pipe is longer than %d characters.' % TEXT, 2)
        if given.strip(): parts.append(given)
    return '\n\n'.join(parts)


def looked(a):
    """The pictures of the command, and the schema of its answer."""
    shown = []
    for f in a.picture:
        p = pathlib.Path(a.cwd, f).expanduser()
        try: raw = p.read_bytes() if p.is_file() and p.stat().st_size <= 9 << 20 else None
        except OSError as e: raise Bad('%s: %s' % (clean(f), e.strerror), 2)
        if raw is None: raise Bad('%s is not a file, or is larger than 9 MB.' % clean(f), 2)
        shown.append(base64.b64encode(raw).decode())
    if a.schema is None: return shown, None
    try: v = json.loads(a.schema if a.schema.lstrip().startswith('{') else pathlib.Path(a.cwd, a.schema).expanduser().read_text('utf-8'))
    except (OSError, ValueError, RecursionError): raise Bad('%s is not a JSON schema that can be read.' % clean(a.schema)[:80], 2)
    return shown, v


def once(d, a, messages, schema=None):
    """One answer to stdout. Control-C ends it, and the command says so with its exit code."""
    x = d.shape(a.model, messages, a.max_tokens, a.temperature, a.stop or None, schema=schema, top_p=a.top_p, seed=a.seed); job = d.link['Job']('chat'); box, seen, over = {}, [None], threading.Event()
    def tell(**v):
        if 'text' in v: print(json.dumps(dict(id=job.run, text=v['text'])) if a.json else shown(v['text']), end='\n' if a.json else '', flush=True)
        elif not a.quiet and v['state'] != seen[0]: seen[0] = v['state']; {'loading': lambda: note('Loading %s…' % clean(x['row']['name'])), 'waiting': lambda: note('Waiting: DENBOX AI uses the engine…')}.get(v['state'], lambda: None)()
    def work():
        try: box['r'] = d.ask(x, tell, job=job)
        except BaseException as e: box['e'] = e
        finally: over.set()
    threading.Thread(target=work, daemon=True).start()
    while not over.is_set():   # not join(): after Control-C Python 3.12 can take a thread for ended that is not
        try: over.wait(.1)
        except KeyboardInterrupt: job.off.set()
    if 'e' in box:
        if job.off.is_set() and getattr(box['e'], 'code', '') == 'cancelled': raise KeyboardInterrupt
        raise box['e']
    r = box['r']; end = {k: r[k] for k in ('id', 'answer', 'tokens', 'read', 'speed', 'seconds', 'first', 'cut')}
    if a.json: print(json.dumps(dict(end, state='done', model=x['key'], digest=x['row']['digest'])), flush=True)
    else:
        print(flush=True)
        if a.verbose: note('%s · %d tokens read, %d written · %s tokens a second · first word after %.1f s' % (r['id'], r['read'], r['tokens'], r['speed'], r['first']))
        if r['cut'] and not a.quiet: note('The answer reached its length. --max-tokens gives it more room.')
    return r


HELP = '/clear  begin again    /model NAME  another model    /system TEXT  instructions    /stats  the last answer in numbers\n"""  begins and ends a question of several lines    /bye  end    Control-C  stop an answer'
def talk(d, a):
    past, last = [], None; system = a.system; m = basis(d, a.model); note('%s. Your words stay on this Mac, and this conversation is not kept. /help for more.' % clean(m['name']))
    while True:
        try: line = input('> ')
        except EOFError: note(''); return
        except KeyboardInterrupt: note(''); continue
        if line.startswith('"""'):
            many = [line[3:]]
            while not many[-1].endswith('"""'):
                try: many.append(input('… '))
                except (EOFError, KeyboardInterrupt): many = ['"""']; break
            many[-1] = many[-1][:-3]; line = '\n'.join(many)
        elif line.startswith('/'):
            c, _, rest = line.partition(' ')
            if c in ('/bye', '/exit', '/quit'): return
            if c == '/clear': past = []; note('Begun again.')
            elif c == '/system': system = rest.strip() or None; note('Kept for this conversation.')
            elif c == '/stats': note(json.dumps(last) if last else 'There is no answer yet.')
            elif c == '/model':
                try: m = d.view(*d.find(rest.strip())); a.model = m['key']; note(clean(m['name']))
                except d_no(d) as e: note(str(e))
            else: note(HELP)
            continue
        if not line.strip(): continue
        said = past + [dict(role='user', content=line)]
        try: r = once(d, a, ([dict(role='system', content=system)] if system else []) + said)
        except KeyboardInterrupt: note('Stopped.'); continue
        except d_no(d) as e: note(str(e)); continue
        past = said + [dict(role='assistant', content=r['answer'])]; last = {k: r[k] for k in ('id', 'tokens', 'read', 'speed', 'seconds', 'first')}


def d_no(d): return type(d).ask.__globals__['No']


def run(a):
    text = words(a); shown, schema = looked(a)
    if not text and (shown or schema is not None): raise Bad('Say what you want to know, for example: denbox run denbox --picture photo.jpg "What is in it?"', 2)
    if not text and (not sys.stdin.isatty() or a.json): raise Bad('Say something: denbox run MODEL "your question".', 2)
    runpy.run_path(str(HERE / 'guard.py'))['begin'](); d = desk(window=a.context, keep=0 if text else None)
    try: once(d, a, ([dict(role='system', content=a.system)] if a.system else []) + [dict(role='user', content=text, **(dict(pictures=shown) if shown else {}))], schema) if text else talk(d, a)
    finally: d.close()


def serve(a):
    S = serving(); code = []
    def say(**v):
        if 'refused' in v: code.append(v['refused']); return
        r = v['ready']; out(a, r, 'The local API of DENBOX AI is on: http://127.0.0.1:%d/v1 and http://127.0.0.1:%d/api. Only this Mac reaches it.' % (r['port'], r['port']))
        if not a.json and not S['Keys']().read(): note('Nobody has a key yet. Make one with: denbox keys new NAME')
    n = S['main'](a.port or S['PORT'], a.context, a.keep, say, os.environ.pop('DENBOX_LAUNCHED', '') == '1')
    if code: raise Bad(code[0], n)


def server(a):
    S = serving(); r = S['running']()
    if a.do == 'status':
        out(a, dict(running=bool(r), **(r or {})), 'The local API is on: 127.0.0.1:%s, process %s.%s' % (r['port'], r['pid'], ' %s waiting.' % r['waiting'] if r.get('waiting') else '') if r else 'The local API is off.'); return 0 if r else 1
    try:
        if a.do == 'stop': n = S['end'](); return out(a, dict(stopped=n), 'The local API is off.' if n else 'The local API was not running.')
        if a.do == 'restart' and r: S['end'](); a.port = a.port or r['port']; a.context = a.context or r.get('context'); a.keep = r.get('keep') if a.keep is None else a.keep
        v = S['begin'](a.port or S['PORT'], a.context, a.keep)
    except ValueError as e: raise Bad(str(e))
    out(a, v, 'The local API is on: http://127.0.0.1:%d. It ends with “denbox server stop” or when this Mac restarts.' % v['port'])


def embed(a):
    """One list of numbers for each text: a line of JSON each."""
    texts = a.texts or [l for l in sys.stdin.read(TEXT + 1).splitlines() if l.strip()]
    if sum(map(len, texts)) > TEXT: raise Bad('That is more than %d characters.' % TEXT, 2)
    r = desk().embed(a.model, texts); print(json.dumps(dict(model=a.model, embeddings=r['vectors'], read=r['read'])) if a.json else '\n'.join(json.dumps(v) for v in r['vectors']), flush=True)


def tokenize(a):
    """The numbers of a text as a model reads it, or with --back the text of such numbers."""
    text = words(a)
    if a.back:
        try: given = dict(tokens=[int(n) for n in re.findall(r'[^\s,\[\]]+', text)])
        except ValueError: raise Bad('With --back give numbers, for example: denbox tokenize MODEL --back 9707 1879', 2)
    else: given = dict(text=text)
    if not text: raise Bad('Say a text: denbox tokenize MODEL "your text".', 2)
    runpy.run_path(str(HERE / 'guard.py'))['begin'](); d = desk(keep=0)
    try: r = d.ask(d.shape(a.model, None, words=given))
    finally: d.close()
    out(a, dict(model=a.model, text=r['answer']) if a.back else dict(model=a.model, tokens=r['ids'], count=len(r['ids'])), shown(r['answer']) if a.back else ' '.join(map(str, r['ids'])))


class Over(BaseException): "The terminal was closed, or this program was asked to end."


def launch(a):
    """Starts a program of the owner with a model of this Mac. It gets the address and a key in its environment, for this one run: no settings of it are changed, so there is nothing to undo."""
    S = serving(); d = desk(); m = basis(d, a.model); means = a.model.lower() if d.preset(a.model) else m['key']; path = shutil.which('claude')
    if not m['usable']: raise Bad(m['why'], 3)
    if 'tools' not in m['abilities']: raise Bad('%s has not passed the tool test of DENBOX AI, and Claude Code cannot work without tools. Choose another model (denbox list, denbox show MODEL), or test this one again: denbox test MODEL.' % m['name'], 3)
    r = S['running'](); port, context = (r or {}).get('port') or a.port or S['PORT'], (r or {}).get('context') or a.context
    if context < 8192: raise Bad('The local API runs with %d tokens for a conversation, and Claude Code needs at least 8192. Start it again: denbox server restart --context 32768' % context, 3)
    context = min(context, d.hub['installed']()[m['key']].get('context') or context)
    given = dict(ANTHROPIC_BASE_URL='http://127.0.0.1:%d' % port, ANTHROPIC_API_KEY='…', **{k: means for k in ('ANTHROPIC_MODEL', *('ANTHROPIC_DEFAULT_%s_MODEL' % n for n in ('OPUS', 'SONNET', 'HAIKU', 'FABLE')), 'CLAUDE_CODE_SUBAGENT_MODEL')},   # every name it knows for a model means this one, so nothing of this run is asked elsewhere
                 **{n: ','.join(dict.fromkeys([*filter(None, os.environ.get(n, '').split(',')), '127.0.0.1', 'localhost'])) for n in ('NO_PROXY', 'no_proxy')},   # what it asks here never goes to a proxy
                 CLAUDE_CODE_MAX_CONTEXT_TOKENS=str(context), CLAUDE_CODE_MAX_OUTPUT_TOKENS=str(min(4096, context // 4)), CLAUDE_CODE_EFFORT_LEVEL='unset', **{'CLAUDE_CODE_' + n: '1' for n in ('DISABLE_THINKING', 'DISABLE_EXPERIMENTAL_BETAS', 'DISABLE_NONESSENTIAL_TRAFFIC')})
    line = ['claude', '--bare', *a.rest]   # --bare: the short instructions, which a small model can follow, and no sign-in of the owner is read
    if a.show: return out(a, dict(program=path, line=line, environment=given, service=bool(r)), '\n'.join(['%s=%s' % x for x in given.items()] + [' '.join(line)]))
    try: flight().ask('D35', here=True)
    except ValueError as e: raise Bad(str(e), 3)
    if not path: raise Bad('Claude Code is not installed on this Mac, or not in the PATH of this terminal. DENBOX AI does not install it.', 4)
    K = S['Keys'](); key = p = go = None
    try: K.tidy()
    except ValueError as e: raise Bad(str(e), 3)
    ends = (signal.SIGTERM, signal.SIGHUP)
    def ended(n, _):
        for s in ends: signal.signal(s, signal.SIG_IGN)
        raise Over(n)
    was = {signal.SIGINT: signal.signal(signal.SIGINT, signal.SIG_IGN), **{s: signal.signal(s, ended) for s in ends if signal.getsignal(s) != signal.SIG_IGN}}   # Control-C is for the program
    try:
        key = K.new('Launched Claude Code (%d)' % os.getpid(), by=os.getpid()); given['ANTHROPIC_API_KEY'] = key['key']; r = S['running']()   # the key first: a service that was launched stays while one of them counts
        if r and r.get('launched'): time.sleep(.3); r = S['running']()
        for _ in range(100):   # one that ends or begins just now
            if not r or r['pid'] and not r.get('ending'): break
            time.sleep(.1); r = S['running']()
        else: raise Bad('The local API does not say where it runs. Stop it (denbox server stop) and try again.')
        if not r:
            try: r = S['begin'](port, context, launched=True)
            except ValueError as e:   # another launch may have been quicker by a moment
                for _ in range(50):
                    r = S['running']()
                    if r and r['pid'] and r.get('launched'): break
                    time.sleep(.1)
                else: raise Bad(str(e))
        given['ANTHROPIC_BASE_URL'] = 'http://127.0.0.1:%d' % r['port']
        note('Claude Code answers with %s on this Mac. What it reads, changes and runs follows its own rules and questions, not those of DENBOX AI. A small model makes more mistakes than the ones it was made for.' % m['name'])
        env = {k: v for k, v in os.environ.items() if not re.match(r'ANTHROPIC_|AWS_BEARER_TOKEN_BEDROCK$|CLAUDE_CODE_(USE|SKIP)_|CLAUDE_.*(OAUTH|TOKEN|KEY|AUTH|CREDENTIAL)', k)} | given
        signal.pthread_sigmask(signal.SIG_BLOCK, ends)   # until the program stands: an end in between would leave it alone. And the thread that watches flight mode never gets one, or this one would sleep on in wait()
        def fresh(): signal.signal(signal.SIGINT, signal.SIG_DFL); signal.pthread_sigmask(signal.SIG_UNBLOCK, ends)
        try: go = flight().out('D35', here=True); p = subprocess.Popen([path, *line[1:]], env=env, cwd=a.cwd, umask=a.umask, preexec_fn=fresh, pass_fds=(go.fd,)); go.ends(p.terminate)
        finally: signal.pthread_sigmask(signal.SIG_UNBLOCK, ends)
        return p.wait() % 256
    except Over as e: return 128 + e.args[0]
    finally:
        for s in ends: signal.signal(s, signal.SIG_IGN)
        if p and p.poll() is None:
            p.terminate()
            try: p.wait(3)
            except subprocess.TimeoutExpired: p.kill()
        if go: go.close()
        if key: K.revoke(key['id'])
        for _ in range(100):   # a service that was started for this ends by itself, unless another launched program still uses it
            r = S['running']()
            if not r or r['pid'] and not r.get('launched') or K.launched(): break
            time.sleep(.1)
        for s, f in was.items(): signal.signal(s, f)


def fly(a):
    """Flight mode of all of DENBOX AI: the app, this command, the local API and the link of PerfLimiter."""
    F = flight(); old = F.state()
    if a.other_programs and a.do != 'on': raise Bad('--other-programs goes with: denbox flight on', 2)
    if (a.do in ('stop', 'allow')) != bool(a.group): raise Bad('For one group: denbox flight stop GROUP, or denbox flight allow GROUP. Groups: %s' % ', '.join(F.GROUPS), 2)
    v = F.look() if a.do == 'status' else F.turn(group=(a.group, a.do == 'allow')) if a.group else F.turn(a.do == 'on', *([a.other_programs == 'yes'] if a.other_programs else []))
    names = [F.WAYS[w] for w in v['left']]
    if v['damaged']: said = 'The file of flight mode cannot be read, so DENBOX AI stays off the internet. Choose again: denbox flight on, or denbox flight off'
    elif not v['on']: said = 'Flight mode is off. ' + ('DENBOX AI may go online again when you ask for something that needs it. Nothing goes on by itself.' if old['on'] and a.do == 'off' else 'DENBOX AI goes online only for what you ask it to.')
    elif names: said = 'Flight mode is not complete yet. Nothing new goes online, but still connected: %s. End that, then look again: denbox flight status' % ', '.join(names)
    else: said = 'Flight mode is on. DENBOX AI makes no internet connections. Other apps and macOS are not changed by this.' + (' Other programs on this Mac that DENBOX AI works with may still go online by themselves.' if v['others'] else '')
    if v['stopped'] and not v['damaged']: said += '\nSwitched off by themselves%s: %s.' % (', also when flight mode is off' if v['on'] else '', ', '.join('%s (%s)' % (F.GROUPS[g][0], g) for g in v['stopped'])) + (' Still connected: %s.' % ', '.join(names) if names and not v['on'] else '')
    out(a, dict(v, left=names), said); return 1 if a.do in ('on', 'stop') and names else 0


def ps(a):
    r = serving()['running'](); l = (r or {}).get('loaded'); rows = [dict(l, waiting=r.get('waiting', 0))] if l else []
    out(a, dict(models=rows), table(['NAME', 'MEMORY', 'STATE', 'WAITING'], [[m['name'], size(m['memory']), 'answering' if m['answering'] else 'loaded', str(m['waiting'])] for m in rows]) if rows else 'The local API has no model loaded.' if r else 'The local API is off, so it holds no model.')


def unload(a):
    try: n = serving()['unload']()
    except ValueError as e: raise Bad(str(e))
    out(a, dict(unloaded=n), 'The model is out of memory. The next request loads it again.' if n else 'The local API has no model loaded.')


def completion(a):
    """What a shell needs to complete the commands. It is printed, never installed."""
    p = parser(); s = next(x for x in p._actions if isinstance(x, argparse._SubParsersAction)).choices; names = ' '.join(sorted(s)); flags = {n: ' '.join(sorted(o for x in c._actions for o in x.option_strings if o.startswith('--'))) for n, c in s.items()}
    picks = {n: ' '.join(v for x in c._actions if not x.option_strings for v in x.choices or ()) for n, c in s.items()}; cases = '\n'.join('    %s) w="%s %s" ;;' % (n, picks[n], flags[n]) for n in sorted(s))
    body = '_denbox() {\n  local w\n  if [ "$COMP_CWORD" -le 1 ]; then w="%s"; else case "${COMP_WORDS[1]}" in\n%s\n  esac; fi\n  COMPREPLY=($(compgen -W "$w" -- "${COMP_WORDS[COMP_CWORD]}"))\n}\ncomplete -o default -F _denbox denbox' % (names, cases)
    fish = '\n'.join(["complete -c denbox -n __fish_use_subcommand -xa '%s'" % names, *("complete -c denbox -n '__fish_seen_subcommand_from %s' -a '%s %s'" % (n, picks[n], flags[n]) for n in sorted(s))])
    print({'bash': body, 'zsh': 'autoload -U +X compinit && compinit\nautoload -U +X bashcompinit && bashcompinit\n' + body, 'fish': fish}[a.shell])


def keys(a):
    K = serving()['Keys']()
    if a.do == 'new': k = K.new(' '.join(a.which) or 'key', a.admin); out(a, k, k['key']); a.json or note('This is the only time the key is shown. It is for %s. Take it back with: denbox keys revoke %s' % ('answers and administration' if a.admin else 'answers', k['id'])); return
    if a.do == 'revoke':
        if bool(a.which) == a.all: raise Bad('Say which key (denbox keys list), or --all.', 2)
        n = sum(K.revoke(w) for w in (['*'] if a.all else a.which))
        if not n and not a.all: raise Bad('There is no such key.', 4)
        return out(a, dict(revoked=n), '%d taken back.' % n)
    rows = [{k: v for k, v in r.items() if k not in ('sum', 'by')} for r in K.read() if not K.over(r)]; out(a, dict(keys=rows), table(['ID', 'NAME', 'FOR', 'MADE'], [[r['id'], r['name'], r['scope'], time.strftime('%Y-%m-%d', time.localtime(r['made']))] for r in rows]) if rows else 'No keys.')


def runs(a):
    R = runpy.run_path(str(HERE / 'runs.py'))['Record']()
    if a.do == 'show':
        r = R.one(a.id or '')
        if not r: raise Bad('There is no such run.', 4)
        return out(a, dict(r, events=R.events(a.id)), '\n'.join('%-9s %s' % (k, clean(v)) for k, v in r.items()))
    rows = R.all()[:a.last]; out(a, dict(runs=rows), table(['ID', 'WHEN', 'FROM', 'MODEL', 'STATE', 'TOKENS'], [[r['id'], time.strftime('%m-%d %H:%M', time.localtime(r['began'])), r.get('surface', '–'), r.get('name', ''), r['state'], str(r.get('tokens', '–'))] for r in rows]) if rows else 'No runs yet.')


def parser():
    p = argparse.ArgumentParser(prog='denbox', description='DENBOX AI in a terminal. Everything runs on this computer.', epilog='Examples: denbox list · denbox run Qwen3-4B-4bit "Say hello" · cat notes.txt | denbox run denbox "Summarize this" · denbox serve', allow_abbrev=False)
    s = p.add_subparsers(dest='command', metavar='COMMAND', required=True)
    def add(name, f, text, *other):
        c = s.add_parser(name, help=text, description=text, aliases=other, allow_abbrev=False); c.set_defaults(f=f); c.add_argument('--json', action='store_true', help='the result as JSON'); return c
    add('version', version, 'The version of DENBOX AI.'); add('doctor', doctor, 'Looks whether everything needed for an answer is there. Changes nothing.'); add('list', models, 'The models on this computer.', 'ls')
    add('show', show, 'What is known of one model.').add_argument('model')
    c = add('search', search, 'Looks for models on Hugging Face. Your words go to huggingface.co.'); c.add_argument('words', nargs='+'); c.add_argument('--gguf', action='store_true', help='GGUF models instead of MLX')
    c = add('pull', pull, 'Downloads a model from Hugging Face after your yes, checks every file and tests it.', 'get'); c.add_argument('model', help='publisher/name, or publisher/name:FILE for one GGUF file'); c.add_argument('--yes', action='store_true', help='do not ask'); c.add_argument('--no-test', action='store_true', help='only download'); c.add_argument('--quiet', action='store_true')
    c = add('test', test, 'Lets a model answer a few short questions. Only what passes can be used.'); c.add_argument('model'); c.add_argument('--quiet', action='store_true')
    c = add('create', create, 'Makes a preset: a model with instructions and settings under a name of its own.'); c.add_argument('name', help='small letters, digits, dots and dashes'); c.add_argument('--from', dest='base', help='a model of this Mac'); c.add_argument('--modelfile', help='takes FROM, SYSTEM and PARAMETER from a Modelfile of Ollama')
    c.add_argument('--system', help='instructions for the model'); c.add_argument('--system-file', help='instructions from a text file'); c.add_argument('--temperature', type=float); c.add_argument('--top-p', type=float); c.add_argument('--seed', type=int); c.add_argument('--max-tokens', type=int); c.add_argument('--stop', action='append'); c.add_argument('--force', action='store_true', help='writes over a preset of this name')
    c = add('cp', copy, 'A second name for a model, or a copy of a preset. No files of a model are copied.', 'copy'); c.add_argument('model'); c.add_argument('name'); c.add_argument('--force', action='store_true', help='writes over a preset of this name')
    c = add('rm', remove, 'Deletes a model from this Mac after your yes. A folder of your own is only taken off the list.', 'remove'); c.add_argument('model'); c.add_argument('--yes', action='store_true', help='do not ask')
    c = add('run', run, 'Asks a model. Without a question it is a conversation.', 'chat'); c.add_argument('model', help='a name from “denbox list”, or denbox for the model chosen in the app'); c.add_argument('prompt', nargs='*', help='the question')
    c.add_argument('--system', help='instructions for the model'); c.add_argument('--file', action='append', default=[], help='a text file to read with the question; more than once if you like'); c.add_argument('--picture', action='append', default=[], help='a PNG, JPEG or WebP picture for a model that sees; up to 4'); c.add_argument('--top-p', type=float, help='0.01 to 1, with a temperature: only the likely words that make up this share'); c.add_argument('--seed', type=int, help='the same number gives the same answer again, with a temperature'); c.add_argument('--schema', help='a file with a JSON schema, or the schema itself: the answer is JSON of that form'); c.add_argument('--max-tokens', type=int, help='the longest answer'); c.add_argument('--temperature', type=float, help='0 (the same answer again) to 2'); c.add_argument('--stop', action='append', default=[], help='a text that ends the answer')
    c.add_argument('--context', type=int, default=8192, help='tokens of the conversation with its answer'); c.add_argument('--verbose', action='store_true', help='numbers of the answer, on stderr'); c.add_argument('--quiet', action='store_true', help='nothing but the answer')
    for name, f, text in (('serve', serve, 'Turns the local API on until Control-C.'), ('server', server, 'The local API in the background: start, stop, restart, status.')):
        c = add(name, f, text)
        if name == 'server': c.add_argument('do', choices=['start', 'stop', 'restart', 'status'])
        c.add_argument('--port', type=int, help='11633 if not said'); c.add_argument('--context', type=int, help='tokens of a conversation with its answer (2048 to 32768; 8192 if not said)'); c.add_argument('--keep', type=int, help='seconds a model stays loaded without a question (120 if not said)')
    c = add('embed', embed, 'Turns texts into numbers that stand for their meaning, one line for each, with the sentence model of macOS.'); c.add_argument('texts', nargs='*', help='the texts, or one on each line of a pipe'); c.add_argument('--model', default='macos-sentences')
    c = add('tokenize', tokenize, 'The numbers of a text as a model reads it. Nothing is answered.'); c.add_argument('model'); c.add_argument('prompt', nargs='*', help='the text, or from a pipe'); c.add_argument('--back', action='store_true', help='turns numbers into their text'); c.set_defaults(file=[], quiet=False)
    c = add('launch', launch, 'Starts Claude Code with a model of this Mac, for one run. Its settings stay as they are.'); c.add_argument('program', choices=['claude']); c.add_argument('rest', nargs='*', help='after --: what the program gets')
    c.add_argument('--model', default='denbox', help='denbox (the model chosen in the app) if not said'); c.add_argument('--show', action='store_true', help='only shows what would be given to it'); c.add_argument('--port', type=int, help='for a local API that is started for this run'); c.add_argument('--context', type=int, default=32768, help='tokens of the conversation')
    c = add('flight', fly, 'Flight mode: keeps DENBOX AI off the internet, with the app and everything it starts.'); c.add_argument('do', nargs='?', choices=['on', 'off', 'status', 'stop', 'allow'], default='status'); c.add_argument('group', nargs='?', choices=list(flight().GROUPS), help='with stop and allow: one group of ways online'); c.add_argument('--other-programs', choices=['yes', 'no'], help='whether Ollama, LM Studio, Claude Code and services on this Mac may be used meanwhile. DENBOX AI cannot see what they send on')
    add('ps', ps, 'The model that the local API holds in memory.'); add('unload', unload, 'Puts that model out of memory. The next request loads it again.')
    c = add('completion', completion, 'Prints what a shell needs to complete these commands.'); c.add_argument('shell', choices=['zsh', 'bash', 'fish'])
    c = add('keys', keys, 'Keys for programs that use the local API: new, list, revoke.'); c.add_argument('do', choices=['new', 'list', 'revoke']); c.add_argument('which', nargs='*', help='a name for a new key, or the ID of one to take back'); c.add_argument('--admin', action='store_true', help='the key may also administer the service'); c.add_argument('--all', action='store_true', help='take back every key')
    c = add('runs', runs, 'The record of answers: which model, when, how it ended. Never what was said.', 'jobs'); c.add_argument('do', nargs='?', choices=['list', 'show'], default='list'); c.add_argument('id', nargs='?'); c.add_argument('--last', type=int, default=20)
    s.add_parser('help', help='This list.').set_defaults(f=lambda a: p.print_help(), json=False); return p


def main(words_=None):
    a = parser().parse_args(words_); a.cwd = os.getcwd(); a.umask = os.umask(0o077)
    if getattr(a, 'port', None) is not None and not 1024 <= a.port <= 65535: raise Bad('The port has to be a number from 1024 to 65535.', 2)
    if getattr(a, 'keep', None) is not None and not 0 <= a.keep <= 86400: raise Bad('--keep has to be 0 to 86400 seconds.', 2)
    if a.command not in ('version', 'help', 'completion'):
        try: os.chdir(DATA)
        except OSError: raise Bad('DENBOX AI has not been set up on this Mac yet. Open the app once.', 3)
        if a.command != 'doctor':
            why = runpy.run_path(str(HERE / 'assistantlink.py'))['ready']()
            if why: raise Bad(why, 3)
    return a.f(a) or 0


def start():
    try: return main()
    except KeyboardInterrupt: note('Stopped.'); return 130
    except BrokenPipeError: os.dup2(os.open(os.devnull, os.O_WRONLY), 1); return 1
    except Bad as e: note(str(e)); return e.code
    except Exception as e:
        if type(e).__name__ in ('HubError', 'NotTested', 'DoctorBlocked', 'Refused'): note(clean(e)); return 4 if getattr(e, 'status', None) in (401, 404) else 3 if getattr(e, 'code', '') in ('incompatible', 'memory') else 1
        if type(e).__name__ != 'No': raise
        note(str(e)); return {404: 4, 400: 2}.get(e.status, 3 if e.status == 409 else 1)


if __name__ == '__main__': sys.exit(start())

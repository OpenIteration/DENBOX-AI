"""The local API of DENBOX AI: other programs on this computer ask the models here for text, in the forms of OpenAI,
Anthropic and Ollama (forms.py). docs/LOCAL_API.md.

It is off. It runs only after the owner starts it (`denbox serve`, `denbox server start`) and until it is stopped; nothing starts it at login. It listens on 127.0.0.1
alone. Every request needs a key the owner made (`denbox keys new`). A page of a website gets nothing: a request that names another host or comes from a page is refused,
and no header ever invites one. A key for answers gives answers. It cannot administer, reach a file, a chat, a tool or the choice of the app.
A model may propose to call a tool of the program that asked. That proposal is part of the answer, and nothing here ever acts on it.

What a client asks for and this cannot do is refused by name; nothing is left out in silence."""
import contextlib, datetime, fcntl, hashlib, hmac, http.server, json, os, pathlib, re, runpy, secrets, select, signal, socket, subprocess, sys, tempfile, threading, time, urllib.parse

HERE = pathlib.Path(__file__).resolve().parent
KEYS, STATE, ALONE = pathlib.Path('serve-keys.json'), pathlib.Path('serve.json'), pathlib.Path('serve.lock')
PORT, HOST = 11633, '127.0.0.1'
MOST = 52 << 20           # bytes of one request: four pictures and a long conversation
CLIENTS = 32              # connections at a time
STRANGER, READS = 5, 5    # seconds that a connection without a valid key, and a client that does not read its answer, may take
LARGE = 4 << 20           # requests above this are read and understood two at a time, because they take many times their size in memory
SCOPES = ('answers', 'admin')
D_OLLAMA = runpy.run_path(str(HERE / 'presets.py'))['FROM_OLLAMA']
born = runpy.run_path(str(HERE / 'guard.py'))['born']
FORMS, M = runpy.run_path(str(HERE / 'forms.py'))['AT'], runpy.run_path(str(HERE / 'desk.py'))


# ---------- the keys
class Keys:
    """serve-keys.json: the sums of the keys, never a key. A key taken away counts from the next request on."""
    def __init__(self, path=KEYS): self.path = pathlib.Path(path)

    def read(self):
        try: v = json.loads(self.path.read_text())
        except FileNotFoundError: return []
        except (OSError, ValueError, RecursionError): raise ValueError('The list of keys is damaged. Remove it with “denbox keys revoke --all” and make new ones.')
        rows = v.get('keys') if isinstance(v, dict) else None
        return [k for k in rows if isinstance(k, dict) and isinstance(k.get('sum'), str) and isinstance(k.get('id'), str) and k.get('scope') in SCOPES] if isinstance(rows, list) else []

    @contextlib.contextmanager
    def change(self, damaged=False):
        with open(self.path.with_name('.serve-keys.lock'), 'a') as gate:
            fcntl.flock(gate, fcntl.LOCK_EX)
            try: rows = self.read()
            except ValueError:
                if not damaged: raise
                rows = []
            yield rows; tmp = self.path.with_name('.serve-keys.tmp')
            with open(os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC | os.O_NOFOLLOW, 0o600), 'w') as f: f.write(json.dumps(dict(keys=rows), indent=1)); f.flush(); os.fsync(f.fileno())
            tmp.replace(self.path)

    def new(self, name, admin=False, by=None):
        """by: the number of the program that the key is for. The key counts only while that program lives."""
        key = 'dbx-' + secrets.token_urlsafe(32); row = dict(id=secrets.token_hex(4), name=' '.join(''.join(c for c in name if c.isprintable()).split())[:60] or 'key', scope='admin' if admin else 'answers', made=int(time.time()), sum=hashlib.sha256(key.encode()).hexdigest(), **(dict(by=[by, *born(by)]) if by else {}))
        with self.change() as rows: rows.append(row)
        return dict({k: v for k, v in row.items() if k not in ('sum', 'by')}, key=key)

    def revoke(self, which):
        with self.change(which == '*') as rows: n = len(rows); rows[:] = [r for r in rows if which != '*' and r['id'] != which]; return n - len(rows)

    @staticmethod
    def over(row):
        """Whether the program that this key was made for has ended."""
        b = row.get('by')
        if b is None: return False
        try: return born(b[0]) != tuple(b[1:])
        except Exception: return True

    def launched(self):
        """The keys of programs that denbox launch started and that still run."""
        try: return [r for r in self.read() if r.get('by') and not self.over(r)]
        except ValueError: return []

    def tidy(self):
        """Takes back the keys of programs that were cut off."""
        if any(self.over(r) for r in self.read()):
            with self.change() as rows: rows[:] = [r for r in rows if not self.over(r)]

    def who(self, key):
        """The row of a key, or None. Every sum is compared, so the time says nothing."""
        s, got = hashlib.sha256(str(key or '').encode('utf-8', 'replace')).hexdigest(), None
        try: rows = self.read()
        except ValueError: return None
        for r in rows:
            if hmac.compare_digest(r['sum'], s): got = r
        return got if got and not self.over(got) else None


def running():
    """What is known of the service that runs now, or None. The lock says that it runs; the file says where."""
    try:
        with open(ALONE) as f: fcntl.flock(f, fcntl.LOCK_SH | fcntl.LOCK_NB)
        return None
    except BlockingIOError: pass
    except OSError: return None
    try:
        v = json.loads(STATE.read_text())
        # A new service holds the lock a moment before it has put away what one before it had written. Until then that number may belong to anybody.
        if type(v.get('pid')) is int and type(v.get('port')) is int and ('born' not in v or list(born(v['pid']) or ()) == v['born']): return v   # one of before 0.23.0 did not write it down
        return dict(pid=None, port=None)
    except (OSError, ValueError, AttributeError): return dict(pid=None, port=None)


def begin(port=PORT, context=None, keep=None, free=lambda p: None, launched=False):
    """Starts the service in the background, on the owner's word. It goes on when the app is closed, and ends with end() or when the Mac restarts.
    free: in the app, what lets a program outlive it (guard.py). launched: for denbox launch; the service then ends by itself with the last program that was launched."""
    r = running()
    if r: raise ValueError('The local API is already running on port %s.' % r['port'])
    for name, v, low, high in (('port', port, 1024, 65535), ('context', context, 2048, 32768), ('keep', keep, 0, 86400)):
        if v is None and name != 'port' or type(v) is int and low <= v <= high: continue
        raise ValueError('The %s has to be a number from %d to %d.' % (dict(port='port', context='conversation', keep='time a model stays loaded')[name], low, high))
    said = tempfile.TemporaryFile('w+')   # not a pipe: nobody reads one after the start
    p = subprocess.Popen([sys.executable, '-I', str(HERE / 'cli.py'), 'serve', '--json', '--port', str(port), *(['--context', str(context)] if context else []), *(['--keep', str(keep)] if keep is not None else [])],
                         stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=said, text=True, start_new_session=True, env={**os.environ, **({'DENBOX_LAUNCHED': '1'} if launched else {})}); free(p); threading.Thread(target=p.wait, daemon=True).start()
    line = p.stdout.readline(); p.stdout.close(); said.seek(0); why = said.read().strip(); said.close()
    if not line: raise ValueError(why or 'It did not start.')
    return json.loads(line)


def end():
    """Ends the service: whether there was one."""
    r = running()
    if not r: return False
    told = None
    for _ in range(100):
        if not r: return True
        if r['pid'] and r['pid'] != told: told = r['pid']; os.kill(told, signal.SIGTERM)   # the lock it holds says that this number is still its own. One that is only starting has none yet
        time.sleep(.1); r = running()
    raise ValueError('The local API did not end within ten seconds.')


def unload():
    """Asks the service to put its model out of memory, after the answer it may be writing: whether one was loaded."""
    r = running()
    if not r or not r['pid'] or not r.get('loaded'): return False
    os.kill(r['pid'], signal.SIGUSR1)
    for _ in range(100):
        if not (running() or {}).get('loaded'): return True
        time.sleep(.1)
    raise ValueError('An answer is being written. The model leaves memory after it.')


def view():
    """What Preferences shows: whether it runs, the keys, and the last answers of other programs. No key and no word of an answer is in it."""
    who = {}; rows = runpy.run_path(str(HERE / 'runs.py'))['Record']().all()
    for r in rows: who.setdefault(r.get('who'), r['began'])   # the newest first
    try: keys, damaged = Keys().read(), ''
    except ValueError as e: keys, damaged = [], 'The list of keys is damaged. No program can use the local API until you take all keys back and make new ones.'
    names = {k['id']: k['name'] for k in keys}
    return dict(on=running(), port=PORT, damaged=damaged, keys=[dict(id=k['id'], name=k['name'], scope=k['scope'], made=k['made'], used=who.get(k['id'])) for k in keys if not Keys.over(k)],
                runs=[dict(id=r['id'], began=r['began'], who='denbox' if r.get('surface') == 'cli' else names.get(r.get('who'), 'a key you took back'), model=r.get('name'), state=r['state'], tokens=r.get('tokens'), speed=r.get('speed')) for r in rows if r.get('surface') in ('api', 'cli')][:8])


def presets(put=None, drop=None):
    """Preferences: the owner's presets and the models one can stand on. put: {name, model, system, temperature, limit, old}; old is the name of the preset that was opened to change it. Its other settings (from the terminal) stay."""
    M = runpy.run_path(str(HERE / 'desk.py')); D = M['Desk']('app'); P = D.presets; have = P.everything()
    if drop is not None: D.unsettle(str(drop))
    if put is not None:
        old = have.get(put.get('old')); v = dict(old or {}, **{k: put.get(k) for k in ('model', 'system', 'temperature', 'limit')}); name = str(put.get('name') or '').strip().lower(); D.settle(name, v, force=bool(old) and name == put['old'])
        if old and name != put['old']: D.unsettle(put['old'])
    models = [m for m in D.list() if m['usable']]; names = {m['key']: m['name'] for m in models}
    def of(v):
        try: k = D.find(v['model'])[0]; return dict(key=k, on=names.get(k), why='' if k in names else 'Its model is not ready.')
        except M['No'] as e: return dict(key=None, on=None, why=str(e))
    return dict(models=[dict(key=m['key'], name=m['name']) for m in models], presets=[dict(v, name=n, more=sorted(set(v) & {'top_p', 'seed', 'stop'}), **of(v)) for n, v in sorted(P.everything().items())])


# ---------- reading what a client sends
def _once(pairs):
    v = dict(pairs)
    if len(v) != len(pairs): raise ValueError('a field is there twice')
    return v
def _never(c): raise ValueError('%s is not a number here' % c)


day = lambda t: datetime.datetime.fromtimestamp(t if isinstance(t, (int, float)) and 0 < t < 4e9 else 0, datetime.timezone.utc).isoformat().replace('+00:00', 'Z')


class Gone(Exception): "The client has hung up."


class Handler(http.server.BaseHTTPRequestHandler):
    protocol_version, timeout, server_version, sys_version = 'HTTP/1.1', STRANGER, 'DENBOX-AI', ''

    def log_message(self, *a): pass   # no address, path or key goes into a log

    def setup(self):
        """A connection has STRANGER seconds in all to show a valid key, however slowly it speaks."""
        super().setup(); self.patience = threading.Timer(STRANGER, self.enough); self.patience.daemon = True; self.patience.start()

    def enough(self):
        with contextlib.suppress(OSError): self.connection.shutdown(socket.SHUT_RDWR)

    def finish(self): self.patience.cancel(); super().finish()

    def rest(self):
        """After a refusal: what the client still sends is taken for a moment and thrown away. Otherwise it would lose the connection before it has read why."""
        with contextlib.suppress(OSError):
            self.connection.shutdown(socket.SHUT_WR); self.connection.settimeout(1); end = time.monotonic() + 3
            while time.monotonic() < end and self.connection.recv(1 << 20): pass

    # ---------- answers
    def out(self, status, v, head=()):
        data = json.dumps(v).encode(); self.begin(status, 'application/json', [('Content-Length', str(len(data))), *head])
        with contextlib.suppress(OSError):
            if self.command != 'HEAD': self.wfile.write(data)

    def begin(self, status, kind, head=()):
        self.send_response(status); self.send_header('Content-Type', kind); self.send_header('Cache-Control', 'no-store'); self.send_header('X-Content-Type-Options', 'nosniff')
        for k, x in head: self.send_header(k, x)
        if self.close_connection: self.send_header('Connection', 'close')
        self.end_headers()

    def no(self, e, head=()):
        kind = {401: 'authentication_error', 403: 'permission_error', 404: 'not_found_error', 503: 'overloaded_error'}.get(e.status, 'invalid_request_error' if e.status < 500 else 'server_error')
        head = [*head, *([('WWW-Authenticate', 'Bearer')] if e.status == 401 else []), *([('Retry-After', '2')] if e.status == 503 else [])]
        if self.path.startswith('/v1/messages'): return self.out(e.status, dict(type='error', error=dict(type={413: 'request_too_large', 500: 'api_error', 504: 'timeout_error'}.get(e.status, kind), message=str(e)), request_id=getattr(self, 'run', None)), head)
        self.out(e.status, dict(error=str(e)) if self.path.startswith('/api/') else dict(error=dict(message=str(e), type=kind, code=e.code, param=e.param)), head)

    def piece(self, text):
        if text: self.chunk(text)   # an empty one would end the answer

    def chunk(self, text):
        try: d = text.encode(); self.wfile.write(b'%x\r\n%s\r\n' % (len(d), d)); self.wfile.flush()
        except OSError: raise Gone

    # ---------- one request
    def do_GET(self): self.serve('GET')
    def do_POST(self): self.serve('POST')
    def do_DELETE(self): self.serve('DELETE')
    def do_PUT(self): self.serve('PUT')
    def do_PATCH(self): self.serve('PATCH')
    def do_HEAD(self): self.serve('HEAD')
    def do_OPTIONS(self): self.serve('OPTIONS')

    def serve(self, method):
        S = self.server; No = S.No; self.path = self.path[:2000]
        stay, self.close_connection = self.close_connection, True   # until everything that belongs to this request was read: the rest would be taken for the next one
        try:
            port = S.server_address[1]
            if (self.headers.get('Host') or '').lower() not in ('127.0.0.1:%d' % port, 'localhost:%d' % port): raise No('This address is not served here.', 'host', 403)
            if self.headers.get('Origin') is not None or (self.headers.get('Sec-Fetch-Site') or 'none') not in ('none', 'same-origin'): raise No('Pages of websites cannot use this service.', 'origin', 403)
            try: u = urllib.parse.urlsplit(self.path)
            except ValueError: raise No('This is not an address.', 'address')
            path, query = u.path.rstrip('/') or '/', urllib.parse.parse_qs(u.query)
            if path == '/healthz' and method == 'GET': return self.out(200, dict(ok=True))
            word = self.headers.get('Authorization') or ''; word = word[7:].strip() if word[:7].lower() == 'bearer ' else self.headers.get('x-api-key') or ''
            self.who = S.keys.who(word)
            if not self.who: raise No('This service needs a key. Its owner makes one with “denbox keys new”.', 'key', 401)   # what a stranger sends is not even read
            self.patience.cancel(); self.connection.settimeout(60)
            if method in ('POST', 'PUT', 'PATCH', 'DELETE'): body, self.close_connection = self.body(No), stay
            elif (self.headers.get('Content-Length') or '0') == '0' and not self.headers.get('Transfer-Encoding'): body, self.close_connection = None, stay
            else: raise No('A request of this kind has no content.', 'length')
            self.route(method, path, query, body)
        except No as e:
            self.no(e)
            if self.close_connection and self.command != 'HEAD' and (self.headers.get('Content-Length') or self.headers.get('Transfer-Encoding')): self.rest()
        except (Gone, ConnectionError, TimeoutError): self.close_connection = True
        except Exception as e:
            sys.stderr.write('%s: %s\n' % (method, type(e).__name__)); self.close_connection = True
            with contextlib.suppress(Exception): self.no(No('That did not work (%s).' % type(e).__name__, 'server', 500))

    def body(self, No):
        n = self.headers.get('Content-Length')
        if self.headers.get('Transfer-Encoding') or n is not None and not re.fullmatch('[0-9]{1,12}', n): raise No('Send the length of the request (Content-Length).', 'length', 411)
        n = int(n or 0)
        if n > MOST: raise No('The request is larger than %d MB.' % (MOST >> 20), 'too_large', 413)
        if n <= LARGE: return self.rfile.read(n)
        if not self.server.large.acquire(timeout=20): raise No('Too many large requests at once. Try again in a moment.', 'busy', 503)
        try: return self.json(self.rfile.read(n), No)
        finally: self.server.large.release()

    def json(self, raw, No):
        if isinstance(raw, dict): return raw
        try: v = json.loads(raw.decode('utf-8'), object_pairs_hook=_once, parse_constant=_never)
        except (ValueError, RecursionError) as e: raise No('The request is not valid JSON.', 'json')
        if not isinstance(v, dict): raise No('The request has to be a JSON object.', 'json')
        if re.search(rb'\\u[dD][89a-fA-F]', raw):   # half a character: no text, and no engine can read it
            try: json.dumps(v, ensure_ascii=False).encode()
            except UnicodeEncodeError: raise No('The request holds half a character (a lone surrogate).', 'json')
        return v

    def route(self, method, path, query, raw):
        D, No = self.server.desk, self.server.No; mine = None if self.who['scope'] == 'admin' else self.who['id']
        run = re.fullmatch(r'/denbox/v1/runs/(run-[0-9a-f]{24})(/events|/cancel)?', path); one = re.fullmatch(r'/v1/models/(.+)', path)
        want = 'POST' if path in FORMS or path == '/api/show' or path.startswith('/denbox/v1/admin/') or run and run[2] == '/cancel' else 'GET'
        there = path in FORMS or path in ('/api/show', '/v1/models', '/api/tags', '/api/ps', '/api/version', '/openapi.json', '/denbox/v1/runs', '/denbox/v1/status', '/denbox/v1/admin/unload', '/denbox/v1/admin/stop') or run or one
        if not there: raise No('There is nothing at this address.', 'not_found', 404)
        if method != want: raise No('This address wants %s.' % want, 'method', 405)
        if path.startswith('/denbox/v1/admin/'):
            if self.who['scope'] != 'admin': raise No('This key is for answers only.', 'scope', 403)
            if path.endswith('unload'):
                with D.engine.turn: D.engine.drop('asked')
            else: threading.Thread(target=self.server.over.set, daemon=True).start()
            return self.out(200, dict(ok=True))
        if path in FORMS: return self.answer(FORMS[path], self.json(raw, No))
        usable = lambda: [m for m in D.list() if m['usable']]
        if path == '/v1/models': return self.out(200, dict(object='list', data=[self.card(m) for m in usable()] + self.made(D) + self.words(D), has_more=False))
        if one and one[1].lower() == M['MEANING'] and self.words(D): return self.out(200, self.words(D)[0])
        if one and (own := [c for c in self.made(D) if c['id'] == one[1].lower()]): return self.out(200, own[0])
        if one: return self.out(200, self.card(D.view(*D.find(urllib.parse.unquote(one[1])))))
        if path == '/openapi.json': return self.out(200, runpy.run_path(str(HERE / 'openapi.py'))['made'](FORMS))
        if path == '/api/version': return self.out(200, dict(version=self.server.version))
        if path == '/api/tags': return self.out(200, dict(models=[self.tag(m) for m in usable()] + [dict(self.tag(m), name=n, model=n, digest=m['digest'] or '', details=dict(self.tag(m)['details'], parent_model=self.name(m))) for n, p, m in D.named()]))
        if path == '/api/ps':
            l = D.loaded(); have = dict(D.hub['installed']()); m = D.view(l['key'], have[l['key']]) if l and l['key'] in have else None
            return self.out(200, dict(models=[dict(self.tag(m), size_vram=l['memory'] or 0, expires_at=day(time.time() + (l['left'] if l['left'] is not None else D.engine.keep if D.engine.hold is None else D.engine.hold)))] if m else []))
        if path == '/api/show':
            n = self.json(raw, No).get('model'); p = D.preset(n) or {}; m = D.view(*D.find(p.get('model', n))); more = dict(system=p.get('system', ''), parameters='\n'.join('%s %s' % (k, json.dumps(x) if k == 'stop' else x) for k, x in self.settings(p))) if p else {}
            return self.out(200, dict(more, license=m['license'] or '', details=self.tag(m)['details'], model_info={'general.context': m['context']}, capabilities=[dict(text='completion', pictures='vision').get(a, a) for a in m['abilities']], modified_at=day(m['installed'])))
        if path == '/denbox/v1/status': return self.out(200, dict(version=self.server.version, loaded=D.loaded(), waiting=max(0, len(D.line) - 1), context=D.window, scope=self.who['scope'], models=len(usable())))
        if path == '/denbox/v1/runs': return self.out(200, dict(runs=[{k: v for k, v in r.items() if k != 'who'} for r in D.record.all(mine)[:100]]))
        r = D.record.one(run[1], mine)
        if not r: raise No('There is no such run.', 'not_found', 404)
        if run[2] == '/cancel': return self.out(200, dict(found=D.cancel(run[1], mine)))
        if run[2] == '/events':
            after = (query.get('after') or ['0'])[0]
            if not re.fullmatch('[0-9]{1,9}', after): raise No('after has to be a number.', param='after')
            return self.out(200, dict(events=[{k: v for k, v in e.items() if k != 'who'} for e in D.record.events(run[1], int(after))]))
        self.out(200, {k: v for k, v in r.items() if k != 'who'})

    def made(self, D): return [dict(self.card(m), id=n, display_name=n, parent=self.name(m)) for n, p, m in D.named()]

    def settings(self, p):
        """A preset in the words of Ollama."""
        back = {v: k for k, v in D_OLLAMA.items()}; return [(back[k], x) for k, v in p.items() if k in back for x in (v if k == 'stop' else [v])]

    def words(self, D):
        m = D.meaning(); n = M['MEANING']; return [dict(id=n, object='model', created=0, owned_by='apple', digest=m['digest'], key=n, context=m['most'], ready=True, abilities=['embeddings'], type='model', display_name=n, created_at=day(0), dimensions=m['size'], languages=m['languages'])] if m else []

    def name(self, m):
        """What a client calls a model: its short name where only one has it, else the whole key."""
        return m['name'] if sum(x['name'].lower() == m['name'].lower() for x in self.server.desk.list()) == 1 else m['key']

    def card(self, m): return dict(id=self.name(m), object='model', created=int(m['installed']) if isinstance(m['installed'], (int, float)) else 0, owned_by=(m['repo'] or 'local').split('/')[0], digest=m['digest'], key=m['key'], context=m['context'], ready=m['usable'], abilities=m['abilities'], type='model', display_name=m['name'], created_at=day(m['installed']))
    def tag(self, m): n = self.name(m); return dict(name=n, model=n, modified_at=day(m['installed']), size=m['size'] or 0, digest=m['digest'] or '', details=dict(format=m['format'], family='', families=None, parameter_size=m['parameters'] or '', quantization_level=m['quantization'] or ''))

    # ---------- answers of a model
    def watched(self, x, tell):
        """Asks, and ends the answer when the client hangs up: also while it waits or the model loads. tell gets the pieces as they come."""
        D = self.server.desk; job = D.link['Job']('chat'); over = threading.Event()
        def look():
            while not over.wait(.2):
                try:
                    if select.select([self.connection], [], [], 0)[0] and self.connection.recv(1, socket.MSG_PEEK) == b'': job.off.set(); return
                except (OSError, ValueError): job.off.set(); return
        threading.Thread(target=look, daemon=True).start()
        def told(**v):
            if 'text' not in v or job.off.is_set(): return
            try: tell(v['text'])
            except Gone: job.off.set()
        try: return D.ask(x, told, self.who['id'], job, lambda i: setattr(self, 'run', i))
        finally: over.set()

    def answer(self, F, v):
        """One request in one of the forms of forms.py, whole or in pieces."""
        No, D = self.server.No, self.server.desk; f = F(v, No, D.window)
        if F.embeds: r = D.embed(who=self.who['id'], named=lambda i: setattr(self, 'run', i), **f.x); return self.out(200, f.whole(r), [('X-Request-Id', self.run)])
        x = D.shape(**f.x); f.made = int(time.time()); open_ = [False]
        if not f.stream:
            r = self.watched(x, lambda t: None); f.run = self.run; return self.out(200, f.whole(r), [('X-Request-Id', self.run)])
        def start():
            if not open_[0]: open_[0] = True; self.connection.settimeout(READS); f.run = self.run; self.begin(200, f.kind, [('Transfer-Encoding', 'chunked'), ('X-Request-Id', self.run)]); self.piece(f.start())
        def piece(t): start(); self.piece(f.piece(t))
        try: r = self.watched(x, piece); start(); self.piece(f.last(r))
        except No as e:
            if not open_[0]: raise
            self.piece(f.broken(e))
        self.chunk(''); self.connection.settimeout(60)


class Server(http.server.ThreadingHTTPServer):
    daemon_threads, allow_reuse_address, request_queue_size = True, True, 16

    def __init__(self, port, desk, version, No):
        self.desk, self.version, self.No, self.keys, self.over, self.room = desk, version, No, Keys(), threading.Event(), threading.Semaphore(CLIENTS)
        self.large = threading.Semaphore(2)
        super().__init__((HOST, port), Handler)

    def server_bind(self): self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1); self.socket.bind(self.server_address); self.server_address = self.socket.getsockname()   # without looking up a name

    def process_request(self, request, client):
        if not self.room.acquire(blocking=False):
            with contextlib.suppress(OSError): request.sendall(b'HTTP/1.1 503 Service Unavailable\r\nConnection: close\r\nRetry-After: 2\r\nContent-Length: 0\r\n\r\n')
            return self.shutdown_request(request)
        super().process_request(request, client)

    def process_request_thread(self, request, client):
        try: super().process_request_thread(request, client)
        finally: self.room.release()

    def handle_error(self, request, client): pass


def main(port=PORT, window=None, keep=None, say=lambda **v: None, launched=False):
    """Serves until it is told to stop. say: gets ready= or refused= once. launched: until the last program ends that denbox launch started."""
    link = runpy.run_path(str(HERE / 'assistantlink.py')); why = link['ready']()
    if why: say(refused=why); return 3
    os.umask(0o077); alone = open(ALONE, 'a')
    try: fcntl.flock(alone, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError: say(refused='The local API is already running.'); return 1
    STATE.unlink(missing_ok=True)   # of one that was ended by force: its number may belong to another program by now
    runpy.run_path(str(HERE / 'guard.py'))['begin']()   # the worker ends with this program, however it ends
    try: desk = M['Desk']('api', **{k: v for k, v in dict(window=window, keep=keep).items() if v is not None}); server = Server(port, desk, link['appversion'](), M['No'])
    except M['No'] as e: say(refused=str(e)); return 2
    except OSError: say(refused='Port %d is already used by another program. Choose another one with --port.' % port); return 1
    v = dict(pid=os.getpid(), born=born(os.getpid()), address=HOST, port=server.server_address[1], since=int(time.time()), context=desk.window, keep=desk.engine.keep, version=server.version, **(dict(launched=True) if launched else {})); shown = [None]
    def show():
        """serve.json: where it runs, and which model is loaded. For the owner's own look at it, so without a secret and without a word of a request."""
        l = desk.loaded(); x = dict(v, waiting=max(0, len(desk.line) - 1), loaded=l and dict(key=l['key'], name=l['key'].split('@')[0].split('/')[-1], memory=l['memory'], answering=l['answering']))
        if x != shown[0]: shown[0] = x; tmp = STATE.with_name('.serve.tmp'); tmp.write_text(json.dumps(x)); tmp.replace(STATE)
    def drop():
        with desk.engine.turn: desk.engine.drop('asked')
    show(); signal.signal(signal.SIGUSR1, lambda *_: threading.Thread(target=drop, daemon=True).start())
    for s in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP): signal.signal(s, lambda *_: server.over.set())
    threading.Thread(target=server.serve_forever, kwargs=dict(poll_interval=.2), daemon=True).start(); say(ready=v)
    try:
        while not server.over.wait(.5):
            with contextlib.suppress(OSError): show()   # a full disk does not end the service
            if launched and not server.keys.launched(): break
    finally:
        v['ending'] = True
        with contextlib.suppress(OSError): show()
        server.shutdown(); desk.close(); server.server_close(); STATE.unlink(missing_ok=True); time.sleep(.2)
    return 0

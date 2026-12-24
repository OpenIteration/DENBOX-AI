"""Stand-ins for DL-01: a scripted model host and a disposable model folder.

models.py is loaded from the file given (main, or a patched copy) and run with the current folder set to a temporary
one, so its `models/` folder, registry and staging are disposable. Only its network function `_get` is replaced, by
FakeHub.get, which answers from memory. Each answer is real HTTP text handed to Python's own http.client.HTTPResponse,
so short bodies and broken chunks behave as they do from a real server. Nothing is ever sent or received.
"""
import hashlib, http.client, importlib.util, io, json, pathlib, shutil, threading, time, types, urllib.parse

MIB = 1 << 20
COMMIT = 'c' * 40
REPO = 'synthetic/tiny-model'


def safetensors(n, seed=b'DL-01'):
    """A valid safetensors file with n bytes of made-up tensor data."""
    header = json.dumps({'t': {'dtype': 'U8', 'shape': [n], 'data_offsets': [0, n]}}).encode()
    return len(header).to_bytes(8, 'little') + header + hashlib.shake_256(seed).digest(n)


FILES = {'config.json': json.dumps({'model_type': 'synthetic', 'hidden_size': 8}).encode(),
         'model.safetensors': safetensors(3 * MIB + 4096),
         'tokenizer.json': json.dumps({'version': '1.0', 'model': {'vocab': {'a': 0}}}).encode()}
BIG = 'model.safetensors'


def info(files=FILES):
    """What models.details() would return for this made-up model."""
    listed = [dict(name=n, size=len(b), sha256=hashlib.sha256(b).hexdigest(), blob=None) for n, b in files.items()]
    return dict(repo=REPO, commit=COMMIT, download=listed, size=sum(f['size'] for f in listed), license='mit', kind='text',
                source='https://huggingface.co/%s/tree/%s' % (REPO, COMMIT))


class _Body(io.BytesIO):
    """The bytes a server would put on the wire. `after` = (count, callback): run callback once that many body bytes are read."""
    def __init__(self, raw, after=None):
        super().__init__(raw)
        self.count, self.after = 0, after

    def _seen(self, n):
        self.count += n
        if self.after and self.count >= self.after[0]:
            callback, self.after = self.after[1], None
            callback()

    def read(self, n=-1):                                              # how Python 3.12 takes the body
        data = super().read(n)
        self._seen(len(data))
        return data

    def read1(self, n=-1):                                             # models.py takes what has arrived
        data = super().read1(n)
        self._seen(len(data))
        return data

    def readinto(self, b):                                             # how Python 3.9 takes the body
        n = super().readinto(b)
        self._seen(n)
        return n


class _Socket:
    def __init__(self, fp):
        self.fp = fp

    def makefile(self, *a, **k):
        return self.fp


class FakeHub:
    """Answers file requests from memory. `plan[name]` is a list of answers used in order; after that, a normal one.

    ('ok',)             the bytes asked for, with their true length
    ('ok', n, fn)       the same, and fn() is called once n body bytes have been read (to pause or cancel mid-file)
    ('cut', n)          promises the bytes asked for but the connection closes cleanly after n of them
    ('chunked-cut', n)  the same on a chunked answer, which Python reports as an error
    ('no-range',)       ignores the Range header: the whole file with status 200
    ('wrong',)          the right length, different bytes
    ('size', n)         the file has n bytes now, in the headers and in what is sent
    ('shift',)          a part of the file, but another one than the one asked for
    ('endless',)        no length is given, and more bytes come than the file has
    ('error', status)   the host refuses (404) or is unavailable (503), as models._get reports it
    """

    def __init__(self, module, files=FILES):
        self.m, self.files, self.plan, self.requests = module, files, {}, []

    def get(self, url, token=None, timeout=20, headers=None):
        u = urllib.parse.urlsplit(url)
        assert u.scheme == 'https' and u.hostname == 'huggingface.co', url
        name = urllib.parse.unquote(u.path.split('/resolve/%s/' % COMMIT, 1)[1])
        rng = (headers or {}).get('Range')
        start = int(rng[len('bytes='):-1]) if rng else 0
        answer = (self.plan.get(name) or [('ok',)]).pop(0) if self.plan.get(name) else ('ok',)
        self.requests.append(dict(name=name, range=rng, answer=answer[0], sent=0))
        if answer[0] == 'error':
            raise self.m.HubError('Hugging Face answered %d.' % answer[1], retry=answer[1] == 429 or answer[1] >= 500, status=answer[1])
        data = self.files[name]
        if answer[0] == 'no-range':
            start = 0
        if answer[0] == 'size':
            data = (data + bytes(answer[1]))[:answer[1]]
        body = data[start:]
        if answer[0] == 'wrong':
            body = bytes(b ^ 0x5A for b in body)
        status = '206 Partial Content' if start else '200 OK'
        head = 'HTTP/1.1 %s\r\n' % status + ('Content-Range: bytes %d-%d/%d\r\n' % (start, len(data) - 1, len(data)) if start else '')
        if answer[0] == 'shift':
            head = head.replace('bytes %d-' % start, 'bytes %d-' % (start + 1))
        after = (answer[1], answer[2]) if answer[0] == 'ok' and len(answer) == 3 else None
        if answer[0] == 'chunked-cut':
            raw = (head + 'Transfer-Encoding: chunked\r\n\r\n%x\r\n' % len(body)).encode() + body[:answer[1]]
        elif answer[0] == 'endless':
            raw = (head + 'Connection: close\r\n\r\n').encode() + body + bytes(MIB)
        else:
            sent = body[:answer[1]] if answer[0] == 'cut' else body
            raw = (head + 'Content-Length: %d\r\n\r\n' % len(body)).encode() + sent
        self.requests[-1]['sent'] = len(body[:answer[1]]) if answer[0] in ('cut', 'chunked-cut') else len(body)
        response = http.client.HTTPResponse(_Socket(_Body(raw, after)), method='GET')
        response.begin()
        return response

    def asked(self, name=None):
        return [r['range'] for r in self.requests if name in (None, r['name'])]


class QuickEvent(threading.Event):
    """The download's stop flag, with waits that return at once and are recorded instead of taking real seconds."""
    def __init__(self):
        super().__init__()
        self.waits = []

    def wait(self, timeout=None):
        self.waits.append(timeout)
        return self.is_set()


def load(models_py):
    """models.py from the given file, wired to a FakeHub. Call with the current folder set to a temporary one."""
    spec = importlib.util.spec_from_file_location('models_under_test', str(models_py))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    assert not pathlib.Path('models').is_absolute() and m.ROOT == pathlib.Path('models')
    hub = FakeHub(m)
    m._get = hub.get
    m._opener = None                                                   # any real request would fail at once
    sleeps = []
    m.time = types.SimpleNamespace(time=time.time, sleep=sleeps.append)        # no real waiting between retries
    m.shutil = types.SimpleNamespace(rmtree=shutil.rmtree, disk_usage=lambda p: types.SimpleNamespace(free=500 * 2**30))
    return m, hub, sleeps


class Run:
    """One run of Download.run(), as the app starts it, with what it reported."""
    def __init__(self, m, hub, sleeps, files=FILES, on_event=None):
        self.m, self.hub, self.events, self.escaped = m, hub, [], None
        self.d = m.Download(info(files), self._emit)
        self.d.stop = QuickEvent()
        self.on_event, self.sleeps = on_event, sleeps

    def _emit(self, v):
        self.events.append(dict(v))
        if self.on_event:
            self.on_event(v, self.d)

    def go(self):
        before = len(self.hub.requests)
        try:
            self.d.run()
        except Exception as e:                                         # in the app this would end the download thread silently
            self.escaped = e
        self.requests = self.hub.requests[before:]
        return self

    @property
    def state(self):
        return self.events[-1]['state'] if self.events else None

    @property
    def message(self):
        return self.events[-1].get('message') if self.events else None

    def waited(self):
        """Seconds the download asked to wait between retries, however it asked."""
        return [w for w in self.sleeps + self.d.stop.waits if w]

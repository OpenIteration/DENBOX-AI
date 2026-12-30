"""The record of runs: one line for every step of an answer, whoever asked for it (the app, the command line, the local API). docs/LOCAL_API.md.

It says which model answered, its fingerprint, when, how many tokens and how it ended. It never holds a word of a question or an answer. Temporary chats and
legal cases are not entered at all (the app leaves them out before it comes here).

Each run has steps numbered from 1 and exactly one end. A program that writes here holds a lock for as long as it lives. A run without an end whose
program is gone was cut off, and the next reader writes that down: it never looks as if it went on, and never as if it had worked."""
import contextlib, fcntl, json, os, pathlib, re, secrets, threading, time

FILE, GATE, LIVE = pathlib.Path('runs.jsonl'), pathlib.Path('runs.lock'), pathlib.Path('runs.live')
STEPS, ENDS = ('queued', 'loading', 'running'), ('done', 'cancelled', 'failed', 'refused', 'interrupted')
SURFACES = ('app', 'cli', 'api')
KEEP, MOST = 1000, 4 << 20      # runs that stay when the file gets longer than this many bytes
ID = re.compile(r'run-[0-9a-f]{24}')
FACTS = dict(model=str, digest=str, name=str, surface=str, who=str, tokens=int, read=int, speed=float, seconds=float, first=float, code=str, cut=bool)


def number(): return 'run-%011x%s' % (int(time.time() * 1000), secrets.token_hex(7)[:13])


class Record:
    def __init__(self, folder='.'):
        self.at = pathlib.Path(folder); self.pen = threading.RLock(); self.open, self.me, self.life = {}, None, None

    @contextlib.contextmanager
    def gate(self):
        with self.pen, open(self.at / GATE, 'a') as f:
            fcntl.flock(f, fcntl.LOCK_EX); yield

    def _alive(self):
        """The sign that this program lives: a file it keeps locked. macOS lets go of the lock however the program ends."""
        if self.life: return
        (self.at / LIVE).mkdir(mode=0o700, exist_ok=True); me = secrets.token_hex(6)
        self.life = open(self.at / LIVE / me, 'w'); fcntl.flock(self.life, fcntl.LOCK_EX); self.me = me

    def _gone(self, owner):
        if owner == self.me: return False
        if not isinstance(owner, str) or not re.fullmatch('[0-9a-f]{12}', owner): return True
        try:
            with open(self.at / LIVE / owner) as f: fcntl.flock(f, fcntl.LOCK_SH | fcntl.LOCK_NB)
        except BlockingIOError: return False
        except OSError: return True
        (self.at / LIVE / owner).unlink(missing_ok=True); return True

    def _add(self, rows):
        with open(os.open(self.at / FILE, os.O_RDWR | os.O_CREAT | os.O_APPEND | os.O_NOFOLLOW, 0o600), 'a') as f:
            size = os.fstat(f.fileno()).st_size; f.write('\n' if size and os.pread(f.fileno(), 1, size - 1) != b'\n' else '')   # after a line that was cut off: only that one is lost
            f.write(''.join(json.dumps(r) + '\n' for r in rows)); f.flush()

    def _rows(self):
        try: raw = (self.at / FILE).read_text(errors='replace')
        except FileNotFoundError: return []
        out = []
        for line in raw.splitlines():
            try: v = json.loads(line)
            except ValueError: continue   # a line cut off by a crash
            if isinstance(v, dict) and isinstance(v.get('id'), str) and ID.fullmatch(v['id']) and type(v.get('n')) is int and v.get('state') in STEPS + ENDS: out.append(v)
        return out

    def begin(self, surface, **facts):
        if surface not in SURFACES: raise ValueError(surface)
        with self.gate():
            self._alive(); self._tidy(); i = number(); self.open[i] = 1; self._add([dict(id=i, n=1, at=time.time(), state='queued', owner=self.me, surface=surface, **self._facts(facts))])
        return i

    @staticmethod
    def _facts(facts):
        out = {}
        for k, v in facts.items():
            if FACTS[k] is float and type(v) is int: v = float(v)
            if type(v) is FACTS[k]: out[k] = v[:300] if isinstance(v, str) else round(v, 3) if type(v) is float else v
        return out

    def step(self, i, state, **facts):
        """The next step, or the end. After an end nothing more is written, whoever asks: the first end counts."""
        with self.gate():
            if i not in self.open or state not in STEPS + ENDS: return False
            self.open[i] += 1; self._add([dict(id=i, n=self.open[i], at=time.time(), state=state, **self._facts(facts))])
            if state in ENDS: del self.open[i]
            return True

    def _tidy(self):
        """Writes the end of runs whose program is gone, and shortens a long file. Under the gate."""
        rows, last = self._rows(), {}
        for r in rows: last.setdefault(r['id'], []).append(r)
        cut = [dict(id=i, n=v[-1]['n'] + 1, at=time.time(), state='interrupted') for i, v in last.items() if not any(r['state'] in ENDS for r in v) and self._gone(v[0].get('owner'))]
        if cut: self._add(cut)
        try: long = (self.at / FILE).stat().st_size > MOST
        except OSError: long = False
        if long:
            for r in cut: last[r['id']].append(r)
            keep = {i for i, v in last.items() if v[-1]['state'] not in ENDS} | set(sorted(last, key=lambda i: last[i][0]['at'])[-KEEP:]); tmp = self.at / '.runs.tmp'
            with open(os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC | os.O_NOFOLLOW, 0o600), 'w') as f: f.writelines(json.dumps(r) + '\n' for v in last.values() if v[0]['id'] in keep for r in v); f.flush(); os.fsync(f.fileno())
            tmp.replace(self.at / FILE)

    def all(self, who=None):
        """Every run with what is known of it, the newest first. who: only those of one key."""
        with self.gate(): self._tidy(); rows = self._rows()
        out = {}
        for r in rows:
            v = out.setdefault(r['id'], dict(id=r['id'], began=r['at'])); v.update({k: x for k, x in r.items() if k not in ('at', 'owner')}, changed=r['at'])
        return sorted((v for v in out.values() if who is None or v.get('who') == who), key=lambda v: -v['began'])

    def one(self, i, who=None): return next((v for v in self.all(who) if v['id'] == i), None)

    def events(self, i, after=0):
        with self.gate(): self._tidy(); return [{k: x for k, x in r.items() if k != 'owner'} for r in self._rows() if r['id'] == i and r['n'] > after]

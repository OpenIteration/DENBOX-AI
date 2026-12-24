"""The one door every press, key, typed text and opened page goes through, and the record of what came of it.

A step reaches an app or the web only if, at that moment, the task is neither stopped nor paused, its limits are not used up, and there is
an unused permission for exactly this step. The intention is on disk before the step is sent. Afterwards the result is judged from what
the window shows, never from what the model says:
  verified   the window shows the effect
  unknown    it was sent, but nothing shows whether it worked (or the answer never came)
  failed     it was sent or tried, and the window shows that it did not work
  canceled   it was not sent
  declined   the owner said no
The record holds no typed text, only its length. It stays on this Mac.
"""
import contextlib, hashlib, json, os, pathlib, re, threading, time, unicodedata, urllib.parse

P = pathlib.Path
FOLDER = 'agent-journal'
KEEP = 30 * 86400
ACTIONS, SECONDS = 40, 900   # one task: steps that change something, and working time without the waits for the owner
FRESH = 60                   # seconds a permission stays usable
VERSION = 1


class Refused(Exception):
    """The step was not sent."""


def plain(text):
    return re.sub(r'\W+', ' ', str(text)).strip().lower()


def shape(text):
    """What a window shows, without the numbers that are handed out anew at each reading."""
    return re.sub(r'\[\d+ ', '[', text or '')


def mark(text):
    return hashlib.sha256(shape(text).encode()).hexdigest()[:16]


class Journal:
    """One file per task: one line when a step is about to be sent, one when its result is known."""
    def __init__(self, folder=FOLDER, clock=time.time):
        self.folder, self.clock, self.lock = P(folder), clock, threading.Lock()

    def file(self, run):
        return self.folder / ('%d.jsonl' % int(run))

    def write(self, run, **line):
        data = json.dumps(dict(line, v=VERSION, at=round(self.clock(), 3)), ensure_ascii=False).encode() + b'\n'
        with self.lock:
            self.folder.mkdir(mode=0o700, exist_ok=True)
            f = os.open(self.file(run), os.O_WRONLY | os.O_APPEND | os.O_CREAT | getattr(os, 'O_NOFOLLOW', 0), 0o600)
            try:
                os.write(f, data)
                os.fsync(f)
            finally:
                os.close(f)

    def steps(self, run):
        """The steps of a task in order. One without a result was cut short: whether it happened is unknown."""
        out = {}
        try:
            lines = self.file(run).read_text(errors='replace').splitlines()
        except OSError:
            return []
        for line in lines:
            with contextlib.suppress(ValueError, KeyError, TypeError):
                v = json.loads(line)
                if v['what'] == 'intent':
                    out[v['key']] = dict({k: v.get(k) for k in ('key', 'at', 'op', 'title', 'where', 'risk', 'engine')}, state='unknown', evidence='The task was cut short before the result was known.', took=None)
                elif v['key'] in out:
                    out[v['key']].update({k: v.get(k) for k in ('state', 'evidence', 'took')})
        return list(out.values())

    def open_end(self, run):
        """The last step, if nothing was written about its result."""
        steps = self.steps(run)
        return steps[-1] if steps and steps[-1]['took'] is None else None

    def all(self):
        runs = sorted((int(p.stem) for p in self.folder.glob('*.jsonl') if p.stem.isdigit()), reverse=True) if self.folder.is_dir() else []
        return [dict(run=r, steps=s) for r in runs if (s := self.steps(r))]

    def forget(self, run):
        with contextlib.suppress(OSError):
            self.file(run).unlink()

    def clear(self):
        for p in [*self.folder.glob('*.jsonl')] if self.folder.is_dir() else []:
            self.forget(p.stem)

    def prune(self):
        for p in [*self.folder.glob('*.jsonl')] if self.folder.is_dir() else []:
            with contextlib.suppress(OSError):
                if self.clock() - p.stat().st_mtime > KEEP:
                    p.unlink()


class Gate:
    """Guards one task. `stop` is the event that ends it, `hold` the one that pauses it."""
    def __init__(self, stop, journal=None, run=0, hold=None, actions=ACTIONS, seconds=SECONDS, clock=time.monotonic, engine=''):
        self.stop, self.hold = stop, hold or threading.Event()
        self.journal, self.run, self.engine, self.clock = journal, run, engine, clock
        self.actions, self.seconds, self.began, self.waited = actions, seconds, clock(), 0
        self.used, self.n, self.grant, self.receipt, self.tried, self.doubts, self.held = 0, 0, None, None, {}, {}, 0

    # ---- before a step
    def check(self):
        if self.stop.is_set():
            raise Refused('Stopped.')
        if self.hold.is_set():
            began = self.clock()
            while self.hold.is_set() and not self.stop.is_set():
                self.stop.wait(.05)
            self.waited += self.clock() - began
            self.grant, self.held = None, self.held + 1
            if self.stop.is_set():
                raise Refused('Stopped.')
            raise Refused('The owner paused the task here and may have changed something, so this was not done. Look at the window again before going on.')

    def limits(self):
        if self.used >= self.actions:
            raise Refused('This task has used all its %d steps. Finish now and say what is done and what is not.' % self.actions)
        if self.clock() - self.began - self.waited > self.seconds:
            raise Refused('This task has used all its time (%d minutes). Finish now and say what is done and what is not.' % (self.seconds // 60))

    @contextlib.contextmanager
    def owner(self):
        """Time spent waiting for the owner does not count as working time."""
        began = self.clock()
        try:
            yield
        finally:
            self.waited += self.clock() - began

    def permit(self, op, title, where, risk='ordinary', **bound):
        """One use, for exactly this step, for a short time. Given only by the rules in browse.py and control.py."""
        self.grant = dict(op=op, bound=bound, until=self.clock() + FRESH, title=title, where=where, risk=risk)

    def doubtful(self, title, where):
        """True if the same step was sent before in this task and nobody knows whether it worked."""
        return self.tried.get((plain(title), plain(where)), {}).get('state') == 'unknown'

    # ---- the step
    def effect(self, op, values, send, before='', judge=None):
        """Sends one step and returns the answer. `judge(answer)` gives (state, evidence) from what is visible afterwards."""
        g, self.grant, self.receipt = self.grant, None, None
        self.check()
        self.limits()
        if not g or g['op'] != op or any(values.get(k) != v for k, v in g['bound'].items()):
            raise Refused('There is no permission for this step, so it was not done.')
        if self.clock() > g['until']:
            raise Refused('The permission for this step is too old. Look at the window again and ask once more.')
        spot = (plain(g['title']), plain(g['where']))
        last = self.tried.get(spot)
        if last and last['before'] == mark(before) and last['times'] >= 2:
            raise Refused('The same step was already done twice from this same state without getting further. Do something else, or finish and say what is in the way.')
        # Sent twice and never confirmed: a third time could send the same message again, however the window looks and whichever way
        # leads to it (by number, by text in the picture or by place). Moving about in a window does no such harm.
        harmless = op in ('scroll', 'adjust') or op == 'key' and values.get('key') != 'return'
        if not harmless and self.doubts.get(spot, 0) >= 2:
            raise Refused('This was already sent twice and nothing shows whether it worked. Doing it again could repeat it, so it was not done. Do not try another way. Finish and say that it is not confirmed.')
        self.n += 1
        key = '%d-%d' % (self.run, self.n)
        self.note(what='intent', key=key, op=op, title=g['title'], where=g['where'], risk=g['risk'], engine=self.engine, seen=mark(before) if before else '')
        times = last['times'] + 1 if last and last['before'] == mark(before) else 1
        self.tried[spot] = dict(before=mark(before), times=times, state='unknown')
        began, state, evidence = self.clock(), 'unknown', 'No answer came, so it is not known whether this happened.'
        try:
            if self.stop.is_set():
                state, evidence = 'canceled', 'Stopped before it was sent.'
                raise Refused('Stopped.')
            self.used += 1
            answer = send()
            state, evidence = 'unknown', 'It was sent. Nothing visible shows whether it worked.'
            if judge:
                state, evidence = judge(answer)
            return answer
        except Exception as e:
            if getattr(e, 'nothing', False):   # the window was checked and nothing was pressed
                state, evidence = 'canceled', str(e)
                self.used -= 1
            raise
        finally:
            self.tried[spot]['state'] = state
            self.doubts[spot] = self.doubts.get(spot, 0) + (state == 'unknown')
            self.receipt = dict(key=key, title=g['title'], state=state, evidence=evidence, took=round(self.clock() - began, 3))
            with contextlib.suppress(OSError):
                self.note(what='result', **self.receipt)

    def declined(self, title, where):
        """The owner said no. That belongs in the record too."""
        self.n += 1
        key = '%d-%d' % (self.run, self.n)
        with contextlib.suppress(OSError):
            self.note(what='intent', key=key, op='ask', title=title, where=where, risk='', engine=self.engine)
            self.note(what='result', key=key, state='declined', evidence='You said no, so nothing was done.', took=0)

    def note(self, **line):
        if self.journal:
            self.journal.write(self.run, **line)


# ---- addresses. One rule for every agent that opens them
# Words of an address or a label that stand for doing something, in English, German, French and Spanish. First those that count anywhere, then those that count at the start of a word.
ACTS = re.compile(r"""confirm|checkout|purchas|subscri|unsub|optout|delet|remov(?!able)|authori[sz]|approv|cancel|activat|withdraw|transfer|transact|donat|regist(?:er|r)|publish|submit|upload|install|terminat|destroy|accept|agree|redeem|unfollow|execut|trigger|
    login|logout|logon|logoff|signin(?!g)|signout|signup|(?:place|new|re|pre|my|do|make|quick|fast|send|submit)order|orderno[wt]|(?:pre|re|auto|quick)pay|addto|
    bestätig|bestaetig|bestell|akzeptier|zustimm|lösch|loesch|abmeld|anmeld|kündig|kuendig|stornier|widerruf|überweis|ueberweis|bezahl|
    supprim|acheter|commander|valider|comprar|eliminar|borrar|aceptar|enviar|
    (?<![^\W\d_])(?:order(?!s(?![a-z])|ing|ly)|pay(?!roll|load|ment[\W_]*(?:method|option)s?(?![a-z]))|buy|sell(?!er)|bid(?![a-z])|book(?!s|let|shop|store|case|mark|ish)|trade(?!mark)|rent(?!al)|hire|charge(?!r)|refund|deposit|spend|tip(?![a-z])|
    send|post(?=[\W_]*$|[-_ ](?!\d)|(?:to|comment|reply|message)(?![a-z]))|shar(?:e(?![a-z])|ing)|repl(?:y|ies)|comment(?!ary)|vote|like(?!ly|ness)|follow(?!ing|er)|report[-_ ](?:it|this|user|abuse)|invit|join(?!t)|enrol|renew|reserv|sign[\W_]*(?:in|out|up|off|on|now)?(?![a-z])|log[\W_]*(?:in|out|on|off)(?![a-z])|opt[\W_]*(?:in|out)(?![a-z])|
    allow(?!ance)|grant(?!s(?![a-z]))|consent|permit|enable|disabl|paus(?:e|ing)|resume|suspend|restart|run(?![a-z])|stop(?![a-z])|start[-_ /]+(?=\w)|api(?![a-z])|verify|validate|claim(?!s(?![a-z]))|creat(?:e|ing)(?!d)|updat(?:e|ing)(?!s|d)|edit(?!ion|or)|sav(?:e|ing)(?!s)|chang(?:e|ing)(?!s|log)|set[-_ ]+(?=\w)|add(?![a-z])|apply|reset|clear(?!ance)|eras|empty|wipe|purge|drop(?!s|box)|kill|clos(?:e(?![a-z])|ing)|finish|complet(?:e|ing)(?!ly)|place[-_ ]+(?=\w)|proceed|perform|
    kauf(?!haus|leute|mann)|zahl(?:e|ung)(?!n)|entfern(?:e|t)|absend|abschick|buch(?:en|ung)(?!s)|spende|teile[nr]?(?![a-z])|payer|envoyer|pagar)""", re.X)
# What a query may hold and still be plainly for reading. Everything else is asked about.
READS = re.compile(r'page|p|q|query|search|sort|order_by|lang|tab|start|offset|limit|view|utm_\w+')


def acting(address, label=''):
    """Why opening this address may do more than show something, or ''. It goes by the words and by what is handed over: a site can do something at any address,
    and nobody can see that from here. Whether the owner named the address is for the caller to know."""
    def clear(text):
        for _ in range(8):
            text, was = urllib.parse.unquote(text), text
            if text == was: break
        else: raise ValueError
        text = ''.join(c for c in unicodedata.normalize('NFKC', text) if unicodedata.category(c) != 'Cf')
        if any(unicodedata.category(c) in ('Cc', 'Cn', 'Co') or c == '\ufffd' for c in text): raise ValueError
        return text

    def word(text):
        apart = re.sub(r'(?<=[^\W\d_])(?=\d)|(?<=[a-zäöüß\d])(?=[A-ZÄÖÜ])|(?<=[A-Z])(?=[A-Z][a-z])', ' ', text)
        found = ACTS.search(text.lower()) or ACTS.search(apart.lower())
        return 'It has the word “%s”.' % found[0].strip(' -_') if found else ''

    try:
        u = urllib.parse.urlsplit(str(address)); path, tail = clear(u.path), clear(u.fragment)
        pairs = [[clear(x.replace('+', ' ')) for x in p.partition('=')[::2]] for p in re.split('[&;]', u.query) if p]
        if why := word(path) or word(tail) or word(clear(str(label))): return why
    except ValueError: return 'It cannot be read in full.'
    if '=' in path + tail: return 'It hands something over to the site.'
    pairs = [(k.lower(), v) for k, v in pairs]
    if len({k for k, _ in pairs}) < len(pairs): return 'It hands over the same thing twice.'
    own = [k for k, _ in pairs if not k.startswith('utm_')]
    for k, v in pairs:
        if own == ['id'] == [k] and re.fullmatch('[0-9]{1,20}', v): continue
        if not READS.fullmatch(k): return 'It hands over “%s” to the site.' % k[:40]
        if k in ('q', 'query', 'search') or k.startswith('utm_'):          # what somebody looks for can be any word
            if '=' in v or len(v) > 200: return 'It hands over a long or unusual text to the site.'
        elif why := word(v): return why
        elif not re.fullmatch(r'[\w .,:-]{0,60}', v): return 'It hands over a long or unusual text to the site.'
    return ''


def changed(before, after):
    """(state, evidence) for a step that should change what the window shows."""
    if not before:
        return 'unknown', 'There was no earlier reading to compare with.'
    if mark(before) != mark(after):
        return 'verified', 'The window looks different from before.'
    return 'unknown', 'The window looks the same as before.'

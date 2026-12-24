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


def nothing(says):
    e = Refused(says)
    e.nothing = True
    return e


def plain(text):
    return re.sub(r'\W+', ' ', str(text)).strip().lower()


def shape(text):
    """What a window shows, without the numbers that are handed out anew at each reading."""
    return re.sub(r'\[\d+ ', '[', text or '')


def mark(text):
    return hashlib.sha256(shape(text).encode()).hexdigest()[:16]


# ---- what a step from the model must look like. It is used exactly as it came or not at all: nothing is guessed, cut short or corrected
class Malformed(Exception):
    """The step is not used. Says why, in words for the model and the owner."""


TURNS = re.compile('[\u061c\u200e\u200f\u202a-\u202e\u2066-\u2069]')   # invisible marks that make text show in another order than it is


def _whole(low, high):
    def take(v):
        if type(v) is not int and not (isinstance(v, str) and re.fullmatch(r'[0-9]{1,6}|\[[0-9]{1,6}\]', v)):
            raise Malformed('has to be one whole number, like 12')
        v = int(v.strip('[]')) if isinstance(v, str) else v
        if not low <= v <= high:
            raise Malformed('has to be a number from %d to %d' % (low, high))
        return str(v)
    return take


def _percent(v):
    if type(v) not in (int, float) and not (isinstance(v, str) and re.fullmatch(r'[0-9]{1,3}(\.[0-9]{1,4})?%?', v)) or not 0 <= float(v.rstrip('%') if isinstance(v, str) else v) <= 100:
        raise Malformed('has to be a number from 0 to 100')
    return v.rstrip('%') if isinstance(v, str) else str(v)


def _text(most, free=False):
    """free: what is typed into a field. It may be empty and have several lines."""
    def take(v):
        if not isinstance(v, str):
            raise Malformed('has to be text')
        if len(v) > most:
            raise Malformed('is too long. It can have {:,} characters at most'.format(most))
        if TURNS.search(v) or any(unicodedata.category(c) in ('Cc', 'Cs', 'Zl', 'Zp') and not (free and c in '\n\t') for c in v):
            raise Malformed('holds control characters')
        if not free and not v.strip():
            raise Malformed('is empty')
        return v
    return take


def _one(*words):
    def take(v):
        if not isinstance(v, str) or v.lower() not in words:
            raise Malformed('has to be one of these: ' + ', '.join(words))
        return v.lower()
    return take


NUMBER, PART, SKILL, LOOK = (True, _whole(0, 999999)), (False, _whole(1, 999999)), dict(name=(True, _text(200))), dict(question=(True, _text(500)))
STEPS = dict(   # the tools of agentworker.py: {input: (needed, check)}
    Browse=dict(open_page=dict(address=(True, _text(2000))), read_page=dict(part=PART), click=dict(number=NUMBER), type_text=dict(number=NUMBER, text=(True, _text(5000, True))), press_enter=dict(number=NUMBER), go_back={}, look=LOOK),
    Computer=dict(list_apps={}, use_app=dict(app=(True, _text(200))), read_app=dict(part=PART), press=dict(number=NUMBER), type_text=dict(number=NUMBER, text=(True, _text(20000, True))),
                  scroll=dict(number=NUMBER, direction=(True, _one('up', 'down', 'left', 'right', 'top', 'bottom'))), adjust=dict(number=NUMBER, direction=(True, _one('up', 'down')), times=(False, _whole(1, 20))),
                  read_menu=dict(menu=(False, _text(300))), choose_menu=dict(menu=(True, _text(300))), press_key=dict(key=(True, _one('return', 'escape', 'tab', 'space', 'up', 'down', 'left', 'right', 'page up', 'page down', 'home', 'end'))),
                  look=LOOK, read_picture={}, press_place=dict(across=(True, _percent), down=(True, _percent), what=(True, _text(120)))))
EYES = ('look', 'press_place')   # tools for a model that reads pictures. Without it, where something is would be a guess


def wellformed(mode, call, sees=True, given=None):
    """The inputs of one step outside the project, checked. given: the numbers in the newest text the model got. Raises Malformed."""
    count, name, args = call.get('count', 1), call.get('name'), call.get('args')
    if count != 1:
        raise Malformed('Send one step at a time, then wait for its result.' if count else 'The step could not be read. Send it again in the form of a tool call.')
    form = SKILL if name == 'use_skill' else STEPS[mode].get(name) if isinstance(name, str) else None
    if form is None:
        raise Malformed('There is no such tool here.')
    if not sees and name in EYES:
        raise Malformed('This model reads text only, so it gets no pictures and cannot point at a place in one. Use the names and numbers in the text.')
    if not isinstance(args, dict):
        raise Malformed('The inputs of this tool could not be read.')
    if more := [k for k in args if k not in form]:
        raise Malformed('This tool has no input “%s”.' % re.sub(r'[^\w-]', '?', str(more[0]))[:40])
    out = {}
    for k, (needed, check) in form.items():
        if k in args:
            try:
                out[k] = check(args[k])
            except Malformed as e:
                raise Malformed('“%s” %s.' % (k, e))
        elif needed:
            raise Malformed('The input “%s” is missing.' % k)
    if given is not None and 'number' in out and out['number'] not in given:
        raise Malformed('“number” is not in the newest text you got. Read it again and use a number from there.')
    return out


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


class Hold(threading.Event):
    """Pauses a task. Counts the pauses, so that one which is already over is noticed too: what was allowed before it counts no more."""
    n = 0

    def set(self):
        self.n += not self.is_set()
        super().set()


PAUSED = 'The owner paused the task here and may have changed something, so this was not done. Look at the window again before going on.'


class Gate:
    """Guards one task. `stop` is the event that ends it, `hold` the one that pauses it."""
    def __init__(self, stop, journal=None, run=0, hold=None, actions=ACTIONS, seconds=SECONDS, clock=time.monotonic, engine=''):
        self.stop, self.hold = stop, hold or Hold()
        self.at, self.person = self.hold.n, lambda: False   # person(): pauses the task if somebody has just used the app by hand
        self.journal, self.run, self.engine, self.clock = journal, run, engine, clock
        self.actions, self.seconds, self.began, self.waited = actions, seconds, clock(), 0
        self.used, self.n, self.grant, self.receipt, self.tried, self.doubts, self.held = 0, 0, None, None, {}, {}, 0

    # ---- before a step
    def check(self):
        """Before anything is done, and once more in the last moment before it is sent. Waits while the task is paused and refuses afterwards."""
        self.person()
        if self.stop.is_set():
            raise nothing('Stopped.')
        if self.hold.is_set() or self.hold.n != self.at:
            began = self.clock()
            while self.hold.is_set() and not self.stop.is_set():
                self.stop.wait(.05)
            self.waited += self.clock() - began
            self.grant, self.held, self.at = None, self.held + 1, self.hold.n
            raise nothing('Stopped.' if self.stop.is_set() else PAUSED)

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
        began, state, evidence, moved = self.clock(), 'unknown', 'No answer came, so it is not known whether this happened.', False
        try:
            if self.stop.is_set():
                state, evidence = 'canceled', 'Stopped before it was sent.'
                raise Refused('Stopped.')
            self.used += 1
            answer = send()
            state, evidence = 'unknown', 'It was sent. Nothing visible shows whether it worked.'
            if judge:
                state, evidence, *more = judge(answer)
                moved = state == 'verified' or bool(more)
            return answer
        except Exception as e:
            if getattr(e, 'nothing', False):   # the window was checked and nothing was pressed
                state, evidence = 'canceled', str(e)
                self.used -= 1
            raise
        finally:
            self.tried[spot]['state'] = state
            self.doubts[spot] = self.doubts.get(spot, 0) + (state == 'unknown' and not moved)
            self.receipt = dict(key=key, title=g['title'], state=state, evidence=evidence, moved=moved, took=round(self.clock() - began, 3))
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
        return 'It has the word “%s”.' % re.sub(r'[\W_]+', ' ', found[0]).strip() if found else ''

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
        if not READS.fullmatch(k): return 'It hands something over to the site.'
        if k in ('q', 'query', 'search') or k.startswith('utm_'):          # what somebody looks for can be any word
            if '=' in v or len(v) > 200: return 'It hands over a long or unusual text to the site.'
        elif why := word(v): return why
        elif not re.fullmatch(r'[\w .,:-]{0,60}', v): return 'It hands over a long or unusual text to the site.'
    return ''


def changed(before, after):
    """What a look at the window can say about a step without a result of its own to look for. That something is different is never proof: a clock, a
    message or another program changes a window too. The third value says that something did change: such a step is not counted as one without any effect."""
    if not before:
        return 'unknown', 'There was no earlier reading to compare with.'
    if mark(before) != mark(after):
        return 'unknown', 'The window looks different from before, but nothing shows that this step did it.', True
    return 'unknown', 'The window looks the same as before.'

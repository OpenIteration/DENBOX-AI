"""Live voice: listens through the microphone helper, finds where you start and stop talking, and has Whisper
write it down. Everything stays on this Mac, and sound is kept only in memory until it has been written down.

It does not listen while an answer is being prepared or read aloud, so it cannot hear itself.
"""
import json, os, pathlib, re, shutil, signal, socket, struct, subprocess, sys, tempfile, threading, time
import numpy as np

RATE, FRAME = 16000, 480            # 30 ms
HELPER = 'microphone/DENBOX Microphone.app'
QUIET_LIMIT = 300                   # seconds without speech before the microphone is switched off
DEAF = 15                           # seconds in which a microphone that is on sends nothing at all, not even silence
ENGINE_LIMIT = 240                  # seconds for writing down one turn, with loading Whisper and waiting for the graphics chip


class Turns:
    """Finds spoken turns in a stream of 16-bit sound.

    The room's background level is the quiet end of the last three seconds, also while someone talks. So a steady sound,
    however loud, becomes background after a moment and cannot hold a turn open. Digital silence, which a microphone
    sends while it starts, is not a room and is left out."""
    def __init__(self, pause=0.9):
        self.pause = round(pause / .03)
        self.room, self.floor, self.top, self.empty, self.cut = [], -45.0, -99.0, 0, False
        self.reset()

    def reset(self):
        self.rest, self.before, self.speech, self.recent, self.silent, self.loud = np.zeros(0, np.int16), [], None, [], 0, 0
        self.cut = False

    def feed(self, sound):
        """Yields ('level', 0-1), ('start',), ('nothing',) and ('turn', sound). Set `cut` to end a turn at once."""
        data = np.concatenate([self.rest, sound])
        whole = len(data) // FRAME * FRAME
        self.rest = data[whole:]
        for frame in data[:whole].reshape(-1, FRAME):
            # Loudness between 200 and 4000 Hz, where speech is. Rumble and hiss count less that way.
            band = np.abs(np.fft.rfft(frame.astype(np.float64))[6:121])
            db = 20 * np.log10(max(float(np.sqrt(2 * np.sum(band ** 2))) / FRAME, .1) / 32768)
            if not frame.any():
                self.empty += 1
            else:
                self.empty, self.top = 0, max(self.top, db)
                self.room = (self.room + [db])[-100:]
                self.floor = float(np.percentile(self.room, 10))
                if len(self.room) < 33:   # too early to know the room: someone may be talking already
                    self.floor = min(self.floor, -45.0)
            over = db - self.floor
            if self.speech is None:
                self.before = (self.before + [frame])[-14:]
                self.recent = (self.recent + [over > 9 and db > -66])[-6:]
                if sum(self.recent) >= 4:
                    self.speech, self.silent, self.loud, self.cut = list(self.before), 0, 4, False
                    yield ('start',)
            else:
                self.speech.append(frame)
                voiced = over > 6 and db > -68
                self.loud += voiced
                self.silent = 0 if voiced else self.silent + 1
                if self.cut or self.silent >= self.pause or len(self.speech) >= 60 / .03:
                    turn, loud = np.concatenate(self.speech), self.loud
                    self.speech, self.before, self.recent, self.cut = None, [], [], False
                    if loud >= 8:
                        yield ('turn', turn)
                    else:
                        yield ('nothing',)
            yield ('level', min(1.0, max(0.0, (over - 3) / 30)))


def sayable(text):
    """What to read aloud: prose without code, tables, links or symbols. Never speech commands."""
    text = re.sub(r'(`{3,}).*?(\1|$)', ' The rest is in the chat. ', text, flags=re.S)
    text = re.sub(r'\$\$.*?\$\$', ' There is a formula in the chat. ', text, flags=re.S)
    text = '\n'.join(l for l in text.split('\n') if not re.match(r'\s*\|', l) and not re.fullmatch(r'\s*([-*_]\s*){3,}', l))
    text = re.sub(r'!?\[([^\]]*)\]\([^)]*\)', r'\1', text)
    text = re.sub(r'https?://\S+', 'a link', text)
    text = re.sub(r'^\s*(#{1,6}|>|[-*+]|\d+\.)\s+', '', text, flags=re.M)
    text = re.sub(r'[*_`~#<>|\\]|\[\[|\]\]', '', text)
    text = re.sub(r'(The rest is in the chat\.\s*)+', r'\1', re.sub(r'[ \t]+', ' ', text)).strip()
    if len(text) > 1800:
        text = text[:1800].rsplit('. ', 1)[0] + '. The rest is in the chat.'
    return text


SPECIAL = re.compile(r'\b(make|create|generate|save|build|convert|export|render|draw|design|illustrate|compose|revise|document|spreadsheet|slides|presentation|pdf|png|mp4|xlsx|docx|pptx|csv|html|website|image|picture|photo|video|song|music|narrate|record|animate|chart|file|search|research|calculate|compute|evaluate|run python|extend|mute)\b', re.I)


def plain(text):
    """True for ordinary conversation, which the voice model can answer itself."""
    return not SPECIAL.search(text)


_heard = []   # the list as it was last read


def voices(again=False):
    """The voices of this Mac. `say` takes a while to list them, so the list is read once and kept; again: read anew."""
    if _heard and not again:
        return list(_heard)
    found = []
    for line in subprocess.run(['/usr/bin/say', '-v', '?'], capture_output=True, text=True).stdout.splitlines():
        m = re.match(r'(.+?)\s+([a-z]{2,3}[_-]\w+)\s+#', line)
        if m:
            found.append([m.group(1), m.group(2).replace('-', '_')])
    _heard[:] = found
    return found


def open_helper(path, *more):
    subprocess.run(['/usr/bin/open', '-n', '-g', str(pathlib.Path(HELPER).resolve()), '--args', path, *more], check=True, capture_output=True, timeout=20)


def permission(helper=open_helper, wait=10, ask='check', words=('allowed', 'denied', 'restricted', 'notasked')):
    """What macOS says about the microphone now: allowed, denied, restricted or notasked, or '' if there was no answer. The helper only
    looks: it does not listen, and no question of macOS appears."""
    with tempfile.TemporaryDirectory(prefix='dv') as d, socket.socket(socket.AF_UNIX) as door:
        try:
            door.bind(d + '/s'); door.listen(1); door.settimeout(wait); helper(d + '/s', ask); link, _ = door.accept()
            with link, link.makefile('rb') as f:
                link.settimeout(wait); head = f.read(5)
                if len(head) < 5 or head[:1] != b'J' or not 0 < (n := struct.unpack('>I', head[1:])[0]) < 1000: return ''
                word = json.loads(f.read(n))['status']
                return word if word in words else ''
        except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError): return ''


def canwrite(helper=open_helper, wait=10):
    """Whether this Mac writes speech down by itself in its language. False only if macOS says no; nothing listens and nothing is asked."""
    return permission(helper, wait, 'canwrite', ('speech', 'nospeech')) != 'nospeech'


class Dictation:
    """One spoken text, written down by the speech recognition of macOS on this Mac (microphone/main.swift, "write"). It needs no model of DENBOX.
    If this Mac or its language has no recognition on the device, it ends with `nospeech`; nothing is downloaded, and no sound goes to Apple."""
    WAIT, LONGEST = 20, 150   # seconds for the helper to start, and for one text

    def __init__(self, tell, helper=open_helper):
        self.tell, self.helper, self.link, self.over = tell, helper, None, False; self.folder = tempfile.mkdtemp(prefix='dv')
        threading.Thread(target=self.work, daemon=True).start()

    def stop(self):
        """Ends it at once, without a text."""
        self.over = True; shutil.rmtree(self.folder, ignore_errors=True)
        if self.link:
            try: self.link.shutdown(socket.SHUT_RDWR)
            except OSError: pass

    def done(self):
        """The person has finished: what was said so far is written down."""
        try: self.link and self.link.sendall(b'D')
        except OSError: pass

    def work(self):
        end = 'ended'
        try:
            with socket.socket(socket.AF_UNIX) as door:
                door.bind(self.folder + '/s'); door.listen(1); door.settimeout(.2)
                try: self.helper(self.folder + '/s', 'write')
                except (subprocess.SubprocessError, OSError): end = 'nohelper'; return
                by = time.monotonic() + self.WAIT
                while not self.link and not self.over:
                    try: self.link, _ = door.accept()
                    except TimeoutError:
                        if time.monotonic() > by: end = 'nohelper'; return
            if not self.over: end = self.hear()
        except Exception: end = 'broken'   # whatever the helper answered
        finally:
            if self.over: end = 'ended'
            self.stop()
            if self.link: self.link.close()
            self.tell(dict(ended=end))

    def hear(self):
        with self.link.makefile('rb') as f:
            self.link.settimeout(self.LONGEST)
            while not self.over:
                head = f.read(5)
                if len(head) < 5: return 'lost'
                if head[:1] != b'J' or not 0 < (n := struct.unpack('>I', head[1:])[0]) < 100000: return 'broken'
                v = json.loads(f.read(n)); word = v.get('status')
                if word in ('asking', 'listening', 'hearing', 'writing'): self.link.settimeout(None if word == 'asking' else self.LONGEST); self.tell(dict(state=word))
                elif word in ('denied', 'restricted', 'nodevice', 'changed', 'nospeech', 'speechdenied', 'nothing'): return word
                elif isinstance(v.get('partial'), str): self.tell(dict(partial=v['partial'][:4000]))
                elif isinstance(v.get('final'), str):
                    if self.over: return 'ended'
                    text = v['final'].strip()[:4000]
                    if not text: return 'nothing'
                    self.tell(dict(heard=text)); return 'ended'
                else: return 'broken'
        return 'ended'


class Voice:
    """One listening session. `tell(event)` is called from a background thread."""
    def __init__(self, tell, ready, helper=open_helper, command=('speech/bin/python', '-I', 'transcribe.py')):
        self.tell, self.ready, self.helper, self.command = tell, ready, helper, command
        self.over, self.link, self.proc, self.turns = False, None, None, Turns()
        self.folder, self.gate = tempfile.mkdtemp(prefix='dv'), threading.RLock()
        self.began, self.sound, self.count = time.time(), 0, dict(start=0, turn=0, nothing=0, wrote=0)
        threading.Thread(target=self.work, daemon=True).start()

    def stop(self):
        """Ends the session at once. Everything that matters happens here, because Quit leaves the background thread no time: without the
        folder a microphone helper that is still starting finds nobody and quits before it listens."""
        self.over = True
        shutil.rmtree(self.folder, ignore_errors=True)
        if self.link:
            try: self.link.shutdown(socket.SHUT_RDWR)
            except OSError: pass
        with self.gate: self.silence()

    def silence(self):
        """Ends Whisper with everything it started. By force: it has nothing to save, and one that hangs would not listen."""
        p = self.proc
        if p and p.poll() is None:
            # The helper can end between poll() and killpg(); macOS then answers EPERM for a group whose leader
            # has exited but is not yet reaped. Either way it is ending: fall back to the process itself.
            try: os.killpg(p.pid, signal.SIGKILL)
            except (ProcessLookupError, PermissionError):
                try: p.kill()
                except OSError: pass

    def done(self):
        """The person says this turn is finished, for rooms too noisy to hear a pause."""
        self.turns.cut = True

    def note(self, end):
        """One line about how the session went, for finding faults. Never what was said."""
        t = self.turns
        print(f'voice: {end} after {time.time() - self.began:.0f} s; {self.sound / RATE:.0f} s of sound, loudest {t.top:.0f} dB, room {t.floor:.0f} dB, '
              + ', '.join(f'{k} {v}' for k, v in self.count.items()), file=sys.stderr, flush=True)

    def write_down(self, sound):
        """Sends one turn to Whisper, which stays loaded for the session. Returns its text or ''."""
        with self.gate:   # Stop comes before the start or after it, never in between
            if self.over: return ''
            if not self.proc or self.proc.poll() is not None:
                self.proc = subprocess.Popen(self.command, stdin=-1, stdout=-1, stderr=subprocess.DEVNULL, start_new_session=True,
                                             env={**os.environ, 'HF_HUB_OFFLINE': '1', 'TRANSFORMERS_OFFLINE': '1'})
            if self.over: self.silence()
        data, late = sound.tobytes(), threading.Timer(ENGINE_LIMIT, self.silence); late.daemon = True; late.start()
        try:
            self.proc.stdin.write(struct.pack('>I', len(data)) + data)
            self.proc.stdin.flush()
            line = self.proc.stdout.readline()
        finally: late.cancel()
        if not line:
            raise RuntimeError('writing down failed')
        return json.loads(line)['text']

    def work(self):
        folder, end = self.folder, 'ended'
        try:
            with socket.socket(socket.AF_UNIX) as door:
                door.bind(folder + '/s'); door.listen(1); door.settimeout(.2)
                try: self.helper(folder + '/s')
                except (subprocess.SubprocessError, OSError): end = 'nohelper'; return
                by = time.monotonic() + 20
                while not self.link and not self.over:
                    try: self.link, _ = door.accept()
                    except TimeoutError:
                        if time.monotonic() > by: end = 'nohelper'; return
            if self.over: return
            end = self.hear() or 'ended'
        except Exception:   # whatever the helper or Whisper answered: the session ends, and it says that something went wrong
            end = 'broken'
        finally:
            if self.over: end = 'ended'
            self.stop()
            if self.link: self.link.close()
            shutil.rmtree(folder, ignore_errors=True)
            self.note(end)
            self.tell(dict(ended=end))

    def take(self, n):
        out = b''
        while len(out) < n:
            try: part = self.link.recv(n - len(out))
            except TimeoutError: return None
            if not part: return None
            out += part
        return out

    def hear(self):
        turns, last, shown, was, mute = self.turns, time.time(), 0, False, False
        self.link.settimeout(DEAF)
        while not self.over:
            head = self.take(5)
            if not head: return 'ended' if self.over else 'lost'
            size = struct.unpack('>I', head[1:])[0]
            if size > 1000000: return 'broken'
            body = self.take(size)
            if body is None: return 'lost'
            if head[:1] == b'J':
                state = json.loads(body)['status']
                if state in ('denied', 'restricted', 'nodevice', 'changed'): return state
                if state not in ('asking', 'listening'): return 'broken'
                self.link.settimeout(None if state == 'asking' else DEAF)   # the owner may take their time to answer macOS
                self.tell(dict(state=state)); last = time.time()
                continue
            self.sound += size // 2
            if not self.ready():
                if was: turns.reset(); was = False
                last = time.time()
                continue
            was = True
            for event in turns.feed(np.frombuffer(body, np.int16)):
                if event[0] in self.count: self.count[event[0]] += 1
                if event[0] == 'level':
                    if time.time() - shown > .08: shown = time.time(); self.tell(dict(level=round(event[1], 2)))
                elif event[0] == 'start': self.tell(dict(state='hearing'))
                elif event[0] == 'nothing': self.tell(dict(state='listening'))
                else:
                    self.tell(dict(state='writing'))
                    text = self.write_down(event[1])
                    last = time.time(); self.count['wrote'] += bool(text)
                    # Told only if still on: a turn finished while stopping must not be sent.
                    if self.over: return 'ended'
                    self.tell(dict(heard=text) if text else dict(state='listening', missed=True))
                    self.drain(); turns.reset()
                    break
            if (turns.empty > 100) != mute:   # three seconds of nothing at all: muted, or the wrong input
                mute = not mute; self.tell(dict(state='mute' if mute else 'listening'))
            if time.time() - last > QUIET_LIMIT: return 'quiet'

    def drain(self):
        """Drops sound that piled up while Whisper was working."""
        self.link.setblocking(False)
        try:
            kept = b''
            while True:
                part = self.link.recv(1 << 20)
                if not part: break
                kept += part
        except BlockingIOError: pass
        finally: self.link.settimeout(DEAF)
        while len(kept) >= 5:   # finish a message that was cut in half
            size = struct.unpack('>I', kept[1:5])[0]
            if len(kept) < 5 + size: self.take(5 + size - len(kept)); return
            kept = kept[5 + size:]
        if kept:
            rest = self.take(5 - len(kept))
            if rest: self.take(struct.unpack('>I', (kept + rest)[1:])[0])

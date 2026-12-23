"""How hard this Mac is working, and how hard DENBOX may work. Measures only; changes no system setting and needs no special rights.

Modes the owner chooses in Preferences, Performance:
- Balanced: the normal settings. If the Mac runs hot or the battery is nearly empty, DENBOX saves power until that has passed, and says so.
- Maximum performance: more room for deep thinking, more pictures of a video, and the Mac is kept awake while an answer is written.
- Battery saver: no automatic deep thinking, fewer pictures of a video, and the model for live voice is not kept loaded between turns.
The model and the quality of its weights are the same in every mode.

Policy, below, may do this by itself with every mode, once the owner lets it (docs/PERFORMANCE.md).
"""
import json, os, pathlib, re, shutil, subprocess, time

MODES = ('Balanced', 'Maximum performance', 'Battery saver')
HEAT = ('normal', 'warm', 'hot', 'too hot')
VIDEO = ('Quick', 'Balanced', 'Thorough')
SPEED = pathlib.Path('speed.json')   # times and token counts of the last answers, no text


def out(*cmd):
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=5).stdout
    except (OSError, subprocess.SubprocessError):
        return ''


def number(pattern, text, kind=float):
    m = re.search(pattern, text)
    return kind(m[1]) if m else None


def power(text=None):
    text = out('/usr/bin/pmset', '-g', 'batt') if text is None else text
    return dict(battery=number(r'(\d+)%', text, int), plugged='AC Power' in text or '%' not in text)


def heat():
    """What macOS says about the temperature: 0 normal to 3 too hot. None if it does not say."""
    try:
        import Foundation
        return int(Foundation.NSProcessInfo.processInfo().thermalState())
    except Exception:
        return None


def low():
    """Whether Low Power Mode is on in macOS. None if it does not say."""
    try:
        import Foundation
        return bool(Foundation.NSProcessInfo.processInfo().isLowPowerModeEnabled())
    except Exception:
        return None


def memory():
    """The memory of the Mac now, and when it was read. spare: what admit() in resources.py counts as free. What could not be read is None."""
    vm = out('/usr/bin/vm_stat')
    page = number(r'page size of (\d+)', vm, int)
    pages = lambda *names: (lambda n: None if None in (page, *n) else sum(n) * page)([number(r'Pages %s:\s+(\d+)' % k, vm, int) for k in names])
    total = number(r'(\d+)', out('/usr/sbin/sysctl', '-n', 'hw.memsize'), int)
    level = number(r'(\d+)', out('/usr/sbin/sysctl', '-n', 'kern.memorystatus_vm_pressure_level'), int)
    return dict(memory=pages('active', 'wired down', 'occupied by compressor'), spare=pages('free', 'inactive', 'speculative'), total=total,
                pressure={1: 'normal', 2: 'raised', 4: 'critical'}.get(level), at=time.time())


def measure():
    """One reading. A value that could not be measured is None, never a guess."""
    now = memory()
    idle = re.findall(r'CPU usage:.*?([\d.]+)% idle', out('/usr/bin/top', '-l', '2', '-n', '0', '-s', '1'))
    disk = shutil.disk_usage('.')
    return dict(cpu=round(100 - float(idle[-1])) if len(idle) > 1 else None,
                gpu=number(r'"Device Utilization %"=(\d+)', out('/usr/sbin/ioreg', '-r', '-d', '1', '-c', 'IOAccelerator'), int),
                memory=now['memory'], total=now['total'], pressure=now['pressure'],
                swap=number(r'used = ([\d.]+)M', out('/usr/sbin/sysctl', '-n', 'vm.swapusage')), heat=heat(), low=low(), free=disk.free, disk=disk.total, **power())


def effective(mode, heat_now=None, battery=None, plugged=True):
    """(the mode that applies now, why it differs from the chosen one or '')."""
    mode = mode if mode in MODES else MODES[0]
    if mode == MODES[0]:
        if heat_now is not None and heat_now >= 2:
            return MODES[2], 'This Mac is hot, so DENBOX saves power until it has cooled down.'
        if not plugged and battery is not None and battery <= 20:
            return MODES[2], 'The battery is at %d%%, so DENBOX saves power until it is charging.' % battery
    return mode, ''


def sense():
    """What the policy looks at: five values from macOS, each None if macOS does not give it. A few hundredths of a second."""
    batt = out('/usr/bin/pmset', '-g', 'batt'); now = power(batt)
    level = number(r'(\d+)', out('/usr/sbin/sysctl', '-n', 'kern.memorystatus_vm_pressure_level'), int)
    return dict(heat=heat(), low=low(), pressure=level if level in (1, 2, 4) else None, battery=now['battery'], plugged=now['plugged'] if 'drawing from' in batt else None)


class Policy:
    """DENBOX adapts to this Mac: off until the owner turns it on. It decides two things about DENBOX itself and nothing else: whether
    Battery saver applies instead of the chosen mode, and whether scheduled tasks wait. It has no way to change a setting of macOS or
    of another app, and it never touches an answer that is being written, a question or the chosen model.

    So that it does not go back and forth: a reason must last SURE seconds before it counts (the worst readings count at once), and must
    then be gone without a break for CALM seconds. If it comes back within AGAIN seconds, that wait doubles, up to MOST.
    What the owner chooses by hand wins: hold() leaves everything alone until the owner gives it back.
    see() is given every reading, so tests need no hot Mac. The clock goes on while the Mac sleeps; a gap is not counted as observed time."""
    SURE, GAP, LOST, AGAIN, MOST, LOW, ENOUGH = 30, 90, 900, 1800, 3600, 20, 30
    CALM = dict(heat=300, memory=300, battery=60, low=60)      # also their order: the first one that applies is the reason shown
    HEAVY = ('heat', 'memory', 'battery')                      # for these scheduled tasks wait; Low Power Mode can stay on for days
    TEXT = dict(heat=('This Mac is hot', 'it has cooled down', 'This Mac has cooled down', 'the temperature'),
                memory=('Memory on this Mac is short', 'enough is free again', 'Enough memory is free again', 'how short memory is'),
                battery=('The battery is at %s%%', 'it is charging', 'The battery is charging or has enough power', 'the state of the battery'),
                low=('Low Power Mode is on in macOS', 'it is off', 'Low Power Mode is off', 'whether Low Power Mode is on'))

    def __init__(self, on=False, held=False, clock=lambda: time.clock_gettime(time.CLOCK_MONOTONIC)):
        self.on, self.held, self.clock, self.log, self.fresh = on, held, clock, [], []
        self._reset()

    def _reset(self):
        self.active, self.mark, self.gone, self.bad, self.last, self.level = {}, {}, {}, set(), None, None
        self.ended, self.factor, self.chosen = None, 1, MODES[0]

    @property
    def live(self): return self.on and not self.held

    def switch(self, on): self.on, self.held = on, False; self._reset()

    def hold(self, held): self.held = held; self._reset()

    def _judge(self, kind, r):
        """(does this reason apply, is it so bad that it counts at once); None if that is not known."""
        if kind == 'heat': v = r.get('heat'); return (None if v is None else v >= 2), v == 3
        if kind == 'memory': v = r.get('pressure'); return (None if v is None else v >= 2), v == 4
        if kind == 'low': return r.get('low'), False
        if r.get('plugged'): return False, False
        if r.get('plugged') is None or r.get('battery') is None: return None, False
        return r['battery'] <= (self.ENOUGH if kind in self.active else self.LOW), r['battery'] <= 5

    def see(self, r, chosen=None):
        """One look at the Mac. chosen: the mode the owner picked."""
        if not self.live: return
        now, before = self.clock(), self.effect(chosen); self.chosen = chosen if chosen in MODES else MODES[0]; self.bad = set()
        if self.last is not None and now - self.last > self.GAP: self.mark, self.gone = {}, {}    # it slept or was busy: what happened then is not known
        self.last, why = now, ''
        for kind in self.CALM:
            v, urgent = self._judge(kind, r)
            if v and kind == 'battery': self.level = r['battery']
            if v: self.bad.add(kind)
            if v is None:                                          # not known: starts nothing, and ends an adjustment only after a long time
                if kind in self.active and now - self.gone.setdefault(kind, now) >= self.LOST:
                    del self.active[kind], self.gone[kind]; self.mark.pop(kind, None); why = why or 'macOS no longer tells ' + self.TEXT[kind][3]
                    if not self.active: self.ended = now
                continue
            self.gone.pop(kind, None)
            if v == (kind in self.active): self.mark.pop(kind, None); continue
            since = self.mark.setdefault(kind, now)
            if v and (urgent or now - since >= self.SURE):
                if not self.active: self.factor = self.factor * 2 if self.ended is not None and now - self.ended < self.AGAIN else 1
                self.active[kind] = now; self.mark.pop(kind)
            elif not v and now - since >= self.calm(kind):
                del self.active[kind]; self.mark.pop(kind); why = why or self.TEXT[kind][2]
                if not self.active: self.ended = now
        after = self.effect(chosen)
        if after != before: self._tell(before, after, why)

    def calm(self, kind): return min(self.CALM[kind] * self.factor, self.MOST)

    def effect(self, chosen=None):
        """(the mode that applies, whether scheduled tasks wait)"""
        chosen = chosen if chosen in MODES else MODES[0]
        return (MODES[2] if self.live and self.active else chosen), bool(self.live and any(k in self.active for k in self.HEAVY))

    def _reason(self):
        kind = next(k for k in self.CALM if k in self.active); a, b, *_ = self.TEXT[kind]
        return kind, a % self.level if '%s' in a else a, b

    def _tell(self, before, after, over):
        saves, waits = after[0] != before[0], after[1] != before[1]
        if self.active and (after[1] or not before[1]):
            _, a, b = self._reason(); what = [t for t, on in (('DENBOX saves power', saves), ('scheduled tasks wait', waits)) if on]
            text = '%s, so %s until %s.' % (a, ' and '.join(what), b)
        else:
            what = [t for t, on in (('DENBOX is back to %s' % after[0], saves), ('scheduled tasks run again', waits)) if on]
            text = '%s, so %s.' % (over, ' and '.join(what))
        self.log = (self.log + [dict(at=time.time(), mode=after[0], waits=after[1], text=text)])[-20:]; self.fresh.append(text)

    def news(self):
        """What changed since the last call, in words. Each change is told once."""
        fresh, self.fresh = self.fresh, []; return fresh

    def waits(self):
        """Whether a scheduled task should wait now: also for a reason that has only just appeared, so nothing heavy starts on a hot Mac."""
        return self.live and (self.effect()[1] or any(k in self.bad for k in self.HEAVY))

    def why(self):
        """Why the mode that applies is not the chosen one, and when that is expected to end; '' if nothing is adjusted."""
        saves, waits = self.effect(self.chosen)[0] != self.chosen, self.effect()[1]
        if not saves and not waits: return ''
        kind, a, b = self._reason(); left = [self.calm(k) - (self.last - self.mark[k]) for k in self.active if k in self.mark]
        if len(left) == len(self.active):
            return '%s. If it stays so, %s in about %d min.' % (self.TEXT[kind][2], 'DENBOX goes back to ' + self.chosen if saves else 'scheduled tasks run again', max(1, round(max(left) / 60)))
        return '%s, so %s until %s.' % (a, ' and '.join(t for t, on in (('DENBOX saves power', saves), ('scheduled tasks wait', waits)) if on), b) + (' macOS gives no new reading at the moment.' if kind in self.gone else '')

    def view(self): return dict(on=self.on, held=self.held, waits=self.effect()[1], log=self.log[::-1])


def settings(mode, depth='Auto', video='Balanced'):
    """What a mode changes, as the values the workers read."""
    k = VIDEO.index(video) if video in VIDEO else 1
    if mode == MODES[2]:
        return dict(HARBOR_DEPTH='Quick' if depth == 'Auto' else depth, HARBOR_VIDEO=VIDEO[max(0, k - 1)], HARBOR_THINK='8192')
    if mode == MODES[1]:
        return dict(HARBOR_DEPTH=depth, HARBOR_VIDEO=VIDEO[min(2, k + 1)], HARBOR_THINK='16384')
    return dict(HARBOR_DEPTH=depth, HARBOR_VIDEO=VIDEO[k], HARBOR_THINK='8192')


def remember(stats, mode):
    """Keeps the speed of the last 50 answers."""
    if not isinstance(stats, dict) or not stats.get('speed') or not stats.get('tokens'):
        return
    rows = speeds() + [dict(at=round(time.time()), mode=mode, speed=stats['speed'], tokens=stats['tokens'], load=stats.get('load'))]
    try:
        tmp = SPEED.with_suffix('.tmp')
        tmp.write_text(json.dumps(rows[-50:]))
        tmp.replace(SPEED)
    except OSError:
        pass


def speeds():
    try:
        rows = json.loads(SPEED.read_text())
        return [r for r in rows if isinstance(r, dict) and isinstance(r.get('speed'), (int, float))]
    except (OSError, ValueError, TypeError):
        return []


def awake(pid):
    """Keeps the Mac from falling asleep until this process ends. macOS ends it by itself."""
    try:
        return subprocess.Popen(['/usr/bin/caffeinate', '-i', '-w', str(pid)])
    except OSError:
        return None

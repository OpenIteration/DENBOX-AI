"""Ends what DENBOX AI has started when DENBOX AI itself is gone: ended by force, or crashed. Then nobody presses Stop any more, and an
engine, a command of the agent, a connection or another program that hangs could go on for as long as it likes.

begin() is called once in the app. From then on this file also runs as a small program of its own. It is told the number of every program
the app starts and waits for the end of its input, which macOS closes with the app, however that ends. It asks nobody and opens nothing."""
import ctypes, os, signal, struct, subprocess, sys, threading, time, weakref


def born(pid):
    """When this process started, or None if there is none. A number alone is not enough: macOS gives it to another program later."""
    raw = ctypes.create_string_buffer(136)   # struct proc_bsdinfo of libproc: the start is in its last 16 bytes
    return struct.unpack_from('QQ', raw, 120) if _info(pid, 3, 0, raw, 136) == 136 else None


_info = ctypes.CDLL('/usr/lib/libproc.dylib').proc_pidinfo; _info.argtypes = [ctypes.c_int, ctypes.c_int, ctypes.c_uint64, ctypes.c_void_p, ctypes.c_int]


def left(pid, start, whole):
    """Whether something of it is still there. A group keeps its number for as long as one of its programs lives."""
    now = born(pid)
    if now: return start in (None, now)
    if not whole: return False
    try: os.killpg(pid, 0); return True
    except (ProcessLookupError, PermissionError): return False


def finish(mine, patience=2):
    """Asks everything that is left to end, and ends it by force after a moment."""
    for number in (signal.SIGTERM, signal.SIGKILL):
        mine = [m for m in mine if left(*m)]
        for pid, _, whole in mine:
            try: (os.killpg if whole else os.kill)(pid, number)
            except (ProcessLookupError, PermissionError): pass
        end = time.monotonic() + patience
        while number == signal.SIGTERM and time.monotonic() < end and any(left(*m) for m in mine): time.sleep(.05)


def main():
    signal.signal(signal.SIGTERM, signal.SIG_IGN); signal.signal(signal.SIGINT, signal.SIG_IGN); mine = []
    for line in sys.stdin.buffer:
        pid, whole = (int(v) for v in line.split()); mine = [m for m in mine if m[0] != pid and left(*m)] + [(pid, born(pid), bool(whole))][:whole + 1]   # -1: let it go
    finish(mine)


def begin():
    """In the app, before it starts anything. Returns what lets a program go again, for the one that has to outlive the app."""
    plain, gate, known, own, me = subprocess.Popen, threading.Lock(), weakref.WeakSet(), [None], os.path.abspath(__file__)

    def tell(p, whole):
        with gate:
            known.add(p) if whole >= 0 else known.discard(p); p.guarded = b'%d %d\n' % (p.pid, whole)
            for again in (False, True):
                try:
                    if not own[0]: own[0] = plain([sys.executable, '-I', me], stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, bufsize=0, start_new_session=True)
                    own[0].stdin.write(b''.join(k.guarded for k in list(known) if k.returncode is None) if again else p.guarded); return
                except OSError:   # it is gone, or cannot be started: a new one learns what runs now. Without it everything works as before it existed
                    if own[0]: own[0].stdin.close(); own[0].poll()
                    own[0] = None

    class Popen(plain):
        def __init__(self, *a, **k):
            super().__init__(*a, **k); tell(self, k.get('start_new_session') is True)

    subprocess.Popen = Popen; return lambda p: tell(p, -1)


if __name__ == '__main__': main()

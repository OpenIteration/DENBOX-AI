"""For tests in which macOS itself reads pictures (Apple Vision). Now and then macOS refuses that for minutes (docs/KNOWN_ISSUES.md). Then nothing can be said about
the app: the test ends with NOT_CHECKED, which is not a pass, and check.command counts it. A wrong reading stays a failure.
put(folder) copies ocr.py there with a few lines that write down when macOS refused for good; from then on the test cannot pass."""
import atexit, os, pathlib, sys, tempfile
NOT_CHECKED = 75
mark = pathlib.Path(tempfile.gettempdir()) / ('denbox-refused-%d' % os.getpid())
WATCH = '''

_reading = reading
def reading(*a, **k):
    got = _reading(*a, **k)
    if got[1] == NOW:
        with open(%r, 'a') as f: f.write((faults or ['?'])[-1] + chr(10))
    return got
'''


def put(folder, source='.'): (pathlib.Path(folder) / 'ocr.py').write_text((pathlib.Path(source) / 'ocr.py').read_text() + WATCH % str(mark))


def refused(): return mark.is_file()


def stop(failed=0):
    """Ends the test at once. failed: checks that failed before macOS refused; then it is a failure."""
    why = mark.read_text().split('\n')[0] if refused() else ''; mark.unlink(missing_ok=True)
    print('%d checks failed, and then macOS refused to read a picture (%s)' % (failed, why) if failed else 'NOT CHECKED: macOS refused to read a picture (%s). This is no pass.' % why, flush=True)
    sys.stderr.flush(); os._exit(1 if failed else NOT_CHECKED)


atexit.register(lambda: refused() and stop())

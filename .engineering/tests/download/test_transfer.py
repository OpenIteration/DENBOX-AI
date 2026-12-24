"""Offline model download regression tests using temporary registries and in-memory HTTP."""
import hashlib, json, os, pathlib, sys, tempfile, types

HERE = pathlib.Path(__file__).resolve().parent
PROJECT = HERE.parents[2]
sys.path.insert(0, str(HERE))
import fakehub                                                        # noqa: E402
from fakehub import BIG, FILES, MIB, Run                                # noqa: E402

results = []
TOTAL = sum(len(b) for b in FILES.values())
KEY = 'synthetic__tiny-model@' + 'c' * 12
STAGE, FINAL = pathlib.Path('models/.partial') / KEY, pathlib.Path('models') / KEY
OTHER, OTHER_PAUSED = 'someone__other-model@aaaaaaaaaaaa', 'someone__paused-model@bbbbbbbbbbbb'
DROPPING = 'The connection kept dropping. Your progress is kept; try again later.'


def main(base):
    source = PROJECT / 'models.py'
    class World:
        """A temporary data folder holding the model registry, with two bystanders that no case may disturb."""
        def __init__(self):
            self.dir = pathlib.Path(tempfile.mkdtemp(prefix='data-', dir=str(base)))
            os.chdir(self.dir)
            self.m, self.hub, self.sleeps = fakehub.load(source)
            (pathlib.Path('models') / OTHER).mkdir(parents=True)
            (pathlib.Path('models') / OTHER / 'weights.bin').write_bytes(b'installed bystander')
            (pathlib.Path('models/.partial') / OTHER_PAUSED).mkdir(parents=True)
            (pathlib.Path('models/.partial') / OTHER_PAUSED / 'half.bin').write_bytes(b'paused bystander')
            self.m.update(OTHER, state='READY', path='models/' + OTHER, repo='someone/other-model')
            self.m.update(OTHER_PAUSED, state='PAUSED', path='models/' + OTHER_PAUSED, repo='someone/paused-model')

        def run(self, on_event=None, files=FILES):
            return Run(self.m, self.hub, self.sleeps, files, on_event).go()

        def entry(self):
            return self.m.registry().get(KEY)

        def bystanders_intact(self):
            reg = self.m.registry()
            assert (pathlib.Path('models') / OTHER / 'weights.bin').read_bytes() == b'installed bystander', 'the installed bystander changed'
            assert (pathlib.Path('models/.partial') / OTHER_PAUSED / 'half.bin').read_bytes() == b'paused bystander', 'the paused bystander changed'
            assert reg[OTHER]['state'] == 'READY' and reg[OTHER_PAUSED]['state'] == 'PAUSED', reg

    def case(name, fn):
        w = World()
        try:
            fn(w)
            w.bystanders_intact()
            results.append(('PASS', name, ''))
        except AssertionError as e:
            results.append(('FAIL', name, str(e) or 'assertion failed'))
        except Exception as e:
            results.append(('FAIL', name, '%s: %s' % (type(e).__name__, e)))

    def on_disk(name=BIG):
        p = STAGE / name
        return p.stat().st_size if p.exists() else None

    def installed_ok(w, r):
        assert r.escaped is None, 'the download thread died: %r' % r.escaped
        assert r.state == 'INSTALLED', 'ended %s: %s' % (r.state, r.message)
        for name, data in FILES.items():
            assert (FINAL / name).read_bytes() == data, name + ' is not the published file'
        assert not STAGE.exists() and w.entry()['state'] == 'INSTALLED'
        assert r.events[-1]['done'] == TOTAL == r.events[-1]['total'], 'reported %d of %d bytes' % (r.events[-1]['done'], TOTAL)
        assert all(0 <= e['done'] <= TOTAL for e in r.events if 'done' in e), 'a progress report was outside 0..total'

    def paused_at(w, chunks=1):
        """Pause from the app once `chunks` MiB of the big file have arrived."""
        w.hub.plan[BIG] = [('ok', chunks * MIB, lambda: w.paused.d.pause('paused'))]
        w.paused = Run(w.m, w.hub, w.sleeps)
        return w.paused.go()

    # ---- the defect: a connection that ends early without an error -------------------------------------------------
    def early_end_once(w):
        w.hub.plan[BIG] = [('cut', MIB + 500)]
        r = w.run()
        assert w.hub.asked(BIG) == [None, 'bytes=%d-' % (MIB + 500)], 'requests for the big file: %r; ended %s: %s' % (w.hub.asked(BIG), r.state, r.message)
        installed_ok(w, r)
        assert sum(q['sent'] for q in w.hub.requests) == TOTAL, 'bytes were transferred twice'

    def early_end_always(w):
        w.hub.plan[BIG] = [('cut', 1000)] * 6
        r = w.run()
        assert r.escaped is None and r.state == 'FAILED' and r.message == DROPPING, 'ended %s: %s' % (r.state, r.message)
        assert w.hub.asked('tokenizer.json') == [], 'went on to the next file with this one incomplete'
        assert on_disk() == 6000 and w.entry()['state'] == 'FAILED', (on_disk(), w.entry())
        assert w.hub.asked(BIG) == [None] + ['bytes=%d-' % (1000 * i) for i in range(1, 6)], w.hub.asked(BIG)
        installed_ok(w, w.run())                                      # trying again continues from the 6000 bytes kept
        assert w.hub.asked(BIG)[-1] == 'bytes=6000-'

    def patient(w):
        """The download of the first start: a connection that is gone for long is waited for, and what is said meanwhile is true."""
        w.hub.plan[BIG] = [('cut', 1000)] * 9 + [('error', 503)] * 9
        r = Run(w.m, w.hub, w.sleeps); r.d.patient = True; r.go()
        installed_ok(w, r)
        lost = [e for e in r.events if e.get('lost')]
        assert len(lost) == 18 and all(e['state'] == 'DOWNLOADING' and e['done'] >= 1000 for e in lost), lost
        assert max(r.waited()) <= 61 and sum(q['sent'] for q in w.hub.requests if 'sent' in q) == TOTAL, w.sleeps
        w2 = World(); w2.hub.plan[BIG] = [('error', 404)]; r = Run(w2.m, w2.hub, w2.sleeps); r.d.patient = True; r.go(); assert r.state == 'FAILED'   # an answer that will not change is not waited for

    def not_over_a_phone(w):
        """The connection is lost and the next one may cost money: the download stops there by itself, with everything kept."""
        w.hub.plan[BIG] = [('cut', MIB)]; r = Run(w.m, w.hub, w.sleeps); r.d.patient = True; r.d.dear = lambda: 'Through a phone.'; r.go()
        assert r.state == 'PAUSED' and on_disk() == MIB and len(w.hub.asked(BIG)) == 1, (r.state, r.message)
        installed_ok(w, w.run())

    def not_over_a_phone_after_a_gap(w):
        """The same when there was no connection at all for a while in between: macOS can say what kind it is only when there is one again."""
        for gone in (1, 2, 7):                                        # tries without any connection
            for late in (False, True):                                # late: it comes in the moment between that question and the next request
                w2 = World(); phone = []; w2.hub.plan[BIG] = [('cut', MIB)] + [('error', 503)] * gone; there = lambda: len(w2.hub.asked(BIG)) > gone and phone.append(1)
                r = Run(w2.m, w2.hub, w2.sleeps); r.d.patient = True; r.d.dear = lambda: 'Through a phone.' if phone else ''; wait = r.d.stop.wait
                if late: w2.m._get = lambda *a, **k: (there(), w2.hub.get(*a, **k))[1]
                else: r.d.stop.wait = lambda t=None: (there(), wait(t))[1]
                r.go(); assert r.state == 'PAUSED' and on_disk() == MIB and len(w2.hub.asked(BIG)) == 1 + gone + late, (gone, late, r.state, on_disk(), len(w2.hub.asked(BIG)))
                phone.clear(); w2.m._get = w2.hub.get; installed_ok(w2, w2.run())   # another network: it goes on from there

    def another_answers(w):
        """A hotel's sign-in page in the place of huggingface.co, in the middle of a download: it waits, says so, and goes on after that."""
        w.hub.plan[BIG] = [('cut', MIB)]; r = Run(w.m, w.hub, w.sleeps); r.d.patient = True; real, left = w.m._get, [3]
        def get(url, *a, **k):
            if w.hub.asked(BIG) and left[0]: left[0] -= 1; raise w.m.HubError(w.m.UNSAFE, retry=True)
            return real(url, *a, **k)
        w.m._get = get; r.go(); w.m._get = real; assert r.state == 'INSTALLED' and [s['lost'] for s in r.events if s.get("lost")] == [True] + [w.m.UNSAFE] * 3, (r.state, [s.get("lost") for s in r.events])

    def speed_is_measured(w):
        """Speed and time left are said only after five seconds of measuring, over the last half minute, and not across a sleep of the Mac."""
        d = Run(w.m, w.hub, w.sleeps).d; got = []; d.emit = got.append; clock = [1000.0]; real = w.m.time; w.m.time = types.SimpleNamespace(time=lambda: clock[0]); d.total = 1000 * MIB
        def at(t, done): clock[0] = 1000.0 + t; d.done = done * MIB; d._progress(); return got[-1]
        try:
            assert at(0, 500)['speed'] is None and at(4, 540)['eta'] is None                 # 500 MB from before the restart are not counted as speed
            v = at(6, 560); assert v['speed'] == 10 * MIB and v['eta'] == 44, v
            for t in range(7, 60): v = at(t, 560 + (t - 6))                                   # it became ten times slower
            assert abs(v['speed'] / MIB - 1) < .05, v['speed'] / MIB
            assert at(3600, 700)['eta'] is None                                               # woken from sleep: measured anew
        finally: w.m.time = real

    def chunked_end(w):
        w.hub.plan[BIG] = [('chunked-cut', MIB)]
        r = w.run()
        assert r.escaped is None, 'the download thread died with %s; the registry still says %s and no final report was sent' % (type(r.escaped).__name__, w.entry()['state'])
        installed_ok(w, r)

    def stop_during_wait(reason):
        def test(w):
            paused_at(w, 1)                                           # 1 MiB of the big file is already here
            w.hub.plan[BIG] = [('error', 503)]                        # on resume the host is unavailable: the download waits to retry
            before = len(w.hub.requests)

            def app(v, d):                                            # the person presses Pause/Cancel while it says "retrying"
                if v.get('note'):
                    d.pause(reason)
            r = w.run(on_event=app)
            assert r.escaped is None and r.state == ('PAUSED' if reason == 'paused' else 'CANCELED'), 'ended %s: %s' % (r.state, r.message)
            assert len(w.hub.requests) - before == 1, '%d more request(s) were made after the stop' % (len(w.hub.requests) - before - 1)
            assert w.sleeps == [], 'slept through the whole retry delay (%.1f s) with the stop already asked for' % w.sleeps[0]
            assert (on_disk() == MIB) if reason == 'paused' else not STAGE.exists(), on_disk()
        return test

    # ---- pause keeps partial data ------------------------------------------------------------------------------------
    def pause_keeps(w):
        r = paused_at(w, 2)
        assert r.state == 'PAUSED' and r.message == 'Paused. Files already received are kept.', (r.state, r.message)
        assert (STAGE / BIG).read_bytes() == FILES[BIG][:2 * MIB], 'the partial file is not the first 2 MiB'
        assert (STAGE / 'config.json').read_bytes() == FILES['config.json'] and on_disk('tokenizer.json') is None
        assert r.events[-1]['done'] == len(FILES['config.json']) + 2 * MIB, r.events[-1]
        assert w.entry()['state'] == 'PAUSED' and not FINAL.exists() and w.hub.asked('tokenizer.json') == []

    def resume_counts(w):
        paused_at(w, 2)
        before = len(w.hub.requests)
        r = w.run()
        asked = [(q['name'], q['range']) for q in w.hub.requests[before:]]
        assert asked == [(BIG, 'bytes=%d-' % (2 * MIB)), ('tokenizer.json', None)], asked
        assert r.d.base == len(FILES['config.json']) + 2 * MIB, 'counted %d bytes as already here' % r.d.base
        assert sum(q['sent'] for q in w.hub.requests[before:]) == TOTAL - r.d.base, 'bytes already here were transferred again'
        first = next(e for e in r.events if 'done' in e)
        assert first['done'] >= r.d.base, first
        installed_ok(w, r)

    def resume_twice(w):
        paused_at(w, 1)
        w.hub.plan[BIG] = [('ok', MIB, lambda: w.second.d.pause('paused'))]
        w.second = Run(w.m, w.hub, w.sleeps)
        r = w.second.go()
        assert r.state == 'PAUSED' and on_disk() == 2 * MIB and r.events[-1]['done'] == len(FILES['config.json']) + 2 * MIB, (r.state, on_disk(), r.events[-1])
        installed_ok(w, w.run())
        assert w.hub.asked(BIG) == [None, 'bytes=%d-' % MIB, 'bytes=%d-' % (2 * MIB)], w.hub.asked(BIG)

    def resume_after_quit(w):
        paused_at(w, 1)
        w.m.update(KEY, state='DOWNLOADING')                          # as left behind when the app quits mid-transfer
        w.m.recover()
        assert w.entry()['state'] == 'PAUSED' and on_disk() == MIB
        assert w.m.cleanup_partials() == 0 and on_disk() == MIB, 'start-up cleaning removed a paused download'
        installed_ok(w, w.run())
        assert w.hub.asked(BIG)[-1] == 'bytes=%d-' % MIB

    def resume_range_ignored(w):
        paused_at(w, 2)
        w.hub.plan[BIG] = [('no-range',)]
        r = w.run()
        installed_ok(w, r)                                            # includes: reported bytes never exceed the total

    def resume_oversize(w):
        paused_at(w, 1)
        (STAGE / BIG).write_bytes(FILES[BIG] + b'extra bytes from an interrupted write')
        r = w.run()
        assert w.hub.asked(BIG)[-1] is None, 'an oversize partial file was resumed instead of started again'
        installed_ok(w, r)

    # ---- explicit cancel cleans up -----------------------------------------------------------------------------------
    def cancel_running(w):
        w.hub.plan[BIG] = [('ok', MIB, lambda: w.c.d.pause('canceled'))]
        w.c = Run(w.m, w.hub, w.sleeps)
        r = w.c.go()
        assert r.state == 'CANCELED' and r.message == 'Canceled.', (r.state, r.message)
        assert not STAGE.exists() and not FINAL.exists(), 'files of the canceled download remain'
        assert w.entry()['state'] == 'CANCELED' and w.hub.asked('tokenizer.json') == []
        w.m.discard(KEY)
        assert w.entry() is None
        installed_ok(w, w.run())                                      # starting again afterwards begins from nothing
        assert w.hub.asked(BIG)[-1] is None

    def cancel_paused(w):
        paused_at(w, 2)
        w.m.discard(KEY)                                              # what the app does for Cancel on a paused download
        assert w.entry() is None and not STAGE.exists() and not FINAL.exists()

    def cancel_after_pause_requested(w):
        def both():
            w.c.d.pause('paused')
            w.c.d.pause('canceled')                                   # Pause, then Cancel before the transfer has stopped
        w.hub.plan[BIG] = [('ok', MIB, both)]
        w.c = Run(w.m, w.hub, w.sleeps)
        r = w.c.go()
        assert r.state == 'CANCELED' and not STAGE.exists(), (r.state, STAGE.exists())

    def discard_refuses_installed(w):
        installed_ok(w, w.run())
        for key in (KEY, OTHER):
            try:
                w.m.discard(key)
                raise AssertionError('discard removed an installed model: ' + key)
            except w.m.HubError:
                pass
        assert (FINAL / BIG).is_file()

    # ---- digest verification -----------------------------------------------------------------------------------------
    def digest_wrong_bytes(w):
        w.hub.plan[BIG] = [('wrong',)]
        r = w.run()
        assert r.state == 'FAILED' and 'does not match the checksum' in r.message, (r.state, r.message)
        assert not FINAL.exists() and on_disk() is None and on_disk('config.json') == len(FILES['config.json'])
        assert w.entry()['state'] == 'FAILED' and KEY not in w.m.installed()
        before = len(w.hub.requests)
        installed_ok(w, w.run())
        assert [(q['name'], q['range']) for q in w.hub.requests[before:]] == [(BIG, None)], 'only the bad file should be fetched again'

    def digest_damaged_partial(w):
        paused_at(w, 2)
        with open(STAGE / BIG, 'r+b') as f:                           # the kept part was damaged while paused
            f.seek(MIB)
            f.write(b'\0' * 64)
        r = w.run()
        assert w.hub.asked(BIG)[-1] == 'bytes=%d-' % (2 * MIB)
        assert r.state == 'FAILED' and 'does not match the checksum' in r.message and not FINAL.exists() and on_disk() is None, (r.state, r.message)
        installed_ok(w, w.run())

    def digest_missing(w):
        r = Run(w.m, w.hub, w.sleeps)
        for f in r.d.info['download']:
            if f['name'] == 'tokenizer.json':
                f['sha256'] = None                                    # the host published no checksum for it
        r.go()
        assert r.state == 'FAILED' and 'did not publish a checksum for tokenizer.json' in r.message and not FINAL.exists(), (r.state, r.message)

    def digest_small_file(w):
        w.hub.plan['config.json'] = [('wrong',)]
        r = w.run()
        assert r.state == 'FAILED' and 'config.json does not match the checksum' in r.message and not FINAL.exists(), (r.state, r.message)

    # ---- other failures keep what was received -----------------------------------------------------------------------
    def host_unavailable_then_back(w):
        w.hub.plan[BIG] = [('error', 503), ('error', 503)]
        r = w.run()
        installed_ok(w, r)
        assert w.hub.asked(BIG) == [None, None, None] and len(r.waited()) == 2, (w.hub.asked(BIG), r.waited())

    def pause_on_last_attempt(w):
        w.hub.plan[BIG] = [('error', 503)] * 5 + [('ok', MIB, lambda: w.c.d.pause('paused'))]
        w.c = Run(w.m, w.hub, w.sleeps)
        r = w.c.go()
        assert r.state == 'PAUSED' and on_disk() == MIB and len(r.waited()) == 5, (r.state, r.message, on_disk(), r.waited())

    def storage_failure(kind):
        def exercise(w):
            if kind == 'stage':
                # World already created another paused model. Obstruct only this transfer.
                STAGE.write_bytes(b'keep')
            elif kind == 'lock':
                (w.m.ROOT / '.lock').mkdir()
            else:
                def full(*args):
                    raise OSError(28, 'No space left on device')
                w.m._save = full
            r = w.run()
            assert r.escaped is None and r.state == 'FAILED' and len(r.events) == 1
            assert not r.requests and not FINAL.exists()
            if kind == 'stage':
                assert STAGE.read_bytes() == b'keep'
            if kind == 'registry':
                assert 'No space' in r.message
        return exercise

    for kind in ('stage', 'lock', 'registry'):
        case('Storage failure releases the download slot: ' + kind, storage_failure(kind))

    def cancel_in_final_request(w):
        w.hub.plan[BIG] = [('cut', MIB)] + [('error', 503)] * 5
        def get(*args, **kwargs):
            if len(w.hub.asked(BIG)) == 5:
                w.c.d.pause('canceled')
            return w.hub.get(*args, **kwargs)
        w.m._get = get
        w.c = Run(w.m, w.hub, w.sleeps)
        r = w.c.go()
        assert r.state == 'CANCELED' and not STAGE.exists(), (r.state, r.message)

    case('D6 cancel during final failed request wins over retry exhaustion', cancel_in_final_request)

    def host_refuses(w):
        paused_at(w, 1)
        w.hub.plan[BIG] = [('error', 404)]
        r = w.run()
        assert r.state == 'FAILED' and r.message == 'Hugging Face answered 404.' and on_disk() == MIB and r.waited() == [], (r.state, r.message, on_disk(), r.waited())

    def one_at_a_time(w):
        seen = []
        w.hub.plan[BIG] = [('ok', MIB, lambda: seen.append(w.run().state))]       # a second download starts while this one runs
        installed_ok(w, w.run())
        assert seen == ['BUSY'], seen

    case('D1 the connection ends early once, with no error: the file is continued from the bytes received and installed', early_end_once)
    case('D2 the connection ends early every time: fails as a dropped connection, keeps the bytes, fetches nothing further; trying again continues', early_end_always)
    case('D3 a chunked answer ends early: the download recovers instead of dying with the registry left at DOWNLOADING', chunked_end)
    case('D4 Pause while waiting to retry: stops at once, no new request, partial file kept', stop_during_wait('paused'))
    case('D5 Cancel while waiting to retry: stops at once, no new request, partial files removed', stop_during_wait('canceled'))
    case('P1 pause mid-file: the first 2 MiB and the finished file are kept, counts match the disk', pause_keeps)
    case('P2 resume: asks only for the missing bytes, transfers only those, counts start from what is on disk', resume_counts)
    case('P3 pause, resume, pause, resume: each resume starts where the last stopped', resume_twice)
    case('P4 quit mid-transfer: becomes paused at start-up, cleaning keeps it, resume continues', resume_after_quit)
    case('P5 the host ignores the resume point and sends the whole file: started again, bytes not counted twice', resume_range_ignored)
    case('P6 a partial file larger than the real one: started again from nothing', resume_oversize)
    case('P7 cancel mid-file: partial files removed, nothing installed, entry can be forgotten, a fresh start works', cancel_running)
    case('P8 cancel a paused download: partial files and the entry are removed', cancel_paused)
    case('P9 Pause then Cancel before it has stopped: ends canceled and cleaned', cancel_after_pause_requested)
    case('P10 forgetting a download refuses an installed model', discard_refuses_installed)
    case('P11 wrong bytes of the right length: refused, bad file removed, not installed; trying again fetches only that file', digest_wrong_bytes)
    case('P12 a kept partial file damaged while paused: caught by the checksum after resume, then fetched afresh', digest_damaged_partial)
    case('P13 no published checksum for a file: refused, nothing installed', digest_missing)
    case('P14 wrong bytes in a small file: refused, nothing installed', digest_small_file)
    case('P15 the host is unavailable twice, then answers: retried with waits and installed', host_unavailable_then_back)
    case('P18 pause during the sixth and last attempt: ends paused with the bytes kept, not failed', pause_on_last_attempt)
    case('P16 the host refuses the file (404) on resume: fails at once, the partial file is kept', host_refuses)
    case('P20 the first start waits for a lost connection as long as it takes, and goes on by itself', patient)
    case('P22 after a lost connection it does not go on over one that may cost money', not_over_a_phone)
    case('P23 nor when there was no connection at all in between', not_over_a_phone_after_a_gap)
    case('P24 something else answers in the place of huggingface.co: it waits and says so', another_answers)
    case('P21 speed and time left are measured, or not said', speed_is_measured)
    case('P17 a second download while one is running is told to wait and disturbs nothing', one_at_a_time)

    failed = [r for r in results if r[0] == 'FAIL']
    for kind, name, why in results:
        print('%-5s %s%s' % (kind, name, '' if not why else '\n      ' + why[:330]))
    print('\n%s: %d passed, %d failed, %d total' % ('models.py', len(results) - len(failed), len(failed), len(results)))
    return 1 if failed else 0


if __name__ == '__main__':
    start = os.getcwd()
    with tempfile.TemporaryDirectory(prefix='dl01-') as temp:
        try:
            code = main(pathlib.Path(temp).resolve())
        finally:
            os.chdir(start)
    sys.exit(code)

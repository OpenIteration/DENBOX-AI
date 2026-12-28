"""Offline streaming tests against the current release and temporary chat databases."""
import os, pathlib, signal, sys, tempfile

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import fakeworker                                                     # noqa: E402
from fakeworker import FakeWorker                                     # noqa: E402

results = []
NOTE = '\n\n*Stopped before this answer was finished.*'
PART1, PART2, FULL = 'The tide comes in', 'The tide comes in twice a day', 'The tide comes in twice a day, pulled by the moon.'
QUESTION = 'Why does the tide come in?'


def main(base):
    release = fakeworker.PROJECT / 'release.py'
    def case(name, fn):
        os.chdir(tempfile.mkdtemp(prefix='profile-', dir=str(base)))
        b = fakeworker.Backend(release)
        try:
            fn(b)
            assert not b.faults(), 'the rig is missing a stand-in: %r' % b.faults()
            real = [s for s in b.started if not isinstance(s['worker'], FakeWorker)]
            assert not real, 'something other than a fake worker was started'
            results.append(('PASS', name, ''))
        except AssertionError as e:
            results.append(('FAIL', name, str(e) or 'assertion failed'))
        except Exception as e:
            results.append(('FAIL', name, '%s: %s' % (type(e).__name__, e)))
        finally:
            b.close()

    def settled(b, i, expected, escaped=()):
        """The answer is stored, nothing is left generating, and the backend is free for the next message."""
        assert not escaped, 'the worker thread died with %s: %s' % (type(escaped[0]).__name__, escaped[0])
        got = b.turn(i)['response']
        assert got == expected, 'stored answer is %r, expected %r' % (got, expected)
        assert b.job is None, 'the backend still counts a worker as running'
        assert b.waiting() == [], 'message(s) %r are left waiting for an answer' % b.waiting()

    def streaming(*more, **kw):
        return FakeWorker([{'status': 'Thinking'}, {'stream': PART1}, {'stream': PART2}] + list(more), **kw)

    # ---- defects ------------------------------------------------------------------------------------------------
    def stop_cut_line(b):
        w = streaming(b.press_stop, {'stream': FULL}, tail='{"stream": "The tide comes in twice a day, pul')
        i = b.ask(QUESTION, w)
        settled(b, i, PART2 + NOTE, b.work())
        assert b.breaker == dict(worked=0, failed=0), b.breaker

    def stray_line(b):
        w = streaming('UserWarning: a library printed this on the worker\'s output', '', {'answer': FULL, 'stats': {'tokens': 12}})
        i = b.ask(QUESTION, w)
        settled(b, i, FULL, b.work())
        assert b.breaker == dict(worked=1, failed=0) and b.turn(i)['stats'] == '{"tokens": 12, "model": "mock", "key": "mock"}', (b.breaker, b.turn(i)['stats'])   # 0.14: the answering model is stored with the statistics

    def string_line(b):
        w = streaming('"a JSON string that happens to contain the word answer"')        # and then the worker ends
        i = b.ask(QUESTION, w)
        escaped = b.work()
        assert not escaped and b.job is None, 'the worker thread died with %s; the backend counts a worker as running for ever and message %r never gets an answer' % (type(escaped[0]).__name__ if escaped else None, b.waiting())
        settled(b, i, PART2 + NOTE)

    def odd_lines(b):
        w = streaming('3', 'null', '[1, 2]', '["answer"]', {'answer': None}, {'answer': {'text': 'nested'}})
        i = b.ask(QUESTION, w)
        settled(b, i, PART2 + NOTE, b.work())                         # no usable answer arrived: the partial text is what there is

    def lingering_worker(b):
        w = FakeWorker([{'stream': PART1}, {'answer': FULL}], lingers=True)
        i = b.ask(QUESTION, w)
        settled(b, i, FULL, b.work())
        assert w.killed and b.signals == [(w.pid, int(signal.SIGKILL))], 'the worker that would not exit was left running (signals: %r)' % b.signals

    def housekeeping_fails(b):
        def broken(*a):
            e = AttributeError('synthetic failure in the bookkeeping after an answer')
            e.injected = True
            raise e
        b.ns['breaker'].worked = broken
        i = b.ask(QUESTION, FakeWorker([{'answer': FULL}]))
        try:
            escaped = b.work()
        except Exception as e:
            escaped = [e]
        got = b.turn(i)['response']
        assert got == FULL, 'the answer was not stored (%r); message(s) %r are left waiting although no worker is running' % (got, b.waiting())
        assert b.job is None and b.waiting() == []

    def long_chat(b):
        told = []
        for n in range(20):
            b.ask('Fact %d: a number' % n, FakeWorker([{'answer': 'Noted.'}])); b.work()
            told.append(b.started[-1]['env'].get('HARBOR_LEFT'))
        assert told[:9] == [None] * 9 and told[9:] == [str(n) for n in range(1, 12)], told
        import json
        first = b.store.rows()[0][0]; w = FakeWorker([{'answer': 'It was 0.'}]); b.ask('What was the first?', w); b.work(); past = json.loads(w.received[0])[2]
        assert past[0][0].startswith('Fact 12') and b.started[-1]['env']['HARBOR_LEFT'] == '12', (past[0], b.started[-1]['env'].get('HARBOR_LEFT'))
        b.ask('Fact 0: a number', FakeWorker([{'answer': 'Noted.'}]), replace=first); b.work(); assert 'HARBOR_LEFT' not in b.started[-1]['env']   # nothing came before it
        assert b.store.beyond(away=True) == 0

    def unsaved_row(b):
        import json, sqlite3
        saved = b.ask(QUESTION, FakeWorker([{'answer': FULL, 'files': ['Harbor-1.txt']}])); b.work(); normal_ = next(r for r in b.sent[-1]['rows'] if r[0] == saved)
        def full(*a):
            e = sqlite3.OperationalError('database or disk is full'); e.injected = True; raise e
        b.ns['putanswer'] = full
        i = b.ask(QUESTION, FakeWorker([{'answer': FULL, 'files': ['Harbor-2.txt']}])); b.work()
        row = next(r for m in reversed(b.sent) if 'rows' in m for r in m['rows'] if r[0] == i)
        assert row[2] == FULL and type(row[3]) is type(normal_[3]) is str and json.loads(row[3]) == ['Harbor-2.txt'], row

    def stop_long_request(b):
        w = FakeWorker([], broken_stdin=True); i = b.ask(QUESTION, w); b.ns['stopped'].add(w); w.killed, w._rc = True, -15   # Stop ends the worker while the request is still being written
        settled(b, i, 'Stopped or interrupted.', b.work())
        assert b.breaker == dict(worked=0, failed=0) and not b.ns['stopped'], b.breaker

    # ---- behaviour to preserve ----------------------------------------------------------------------------------
    def normal(b):
        w = streaming({'stream': FULL}, {'answer': FULL, 'stats': {'tokens': 12}})
        i = b.ask(QUESTION, w)
        assert b.job is w and b.waiting() == [i] and b.started[0]['argv'][1:] == ['-I', 'coordinator.py']
        settled(b, i, FULL, b.work())
        assert b.streams() == [PART1, PART2, FULL] and b.breaker == dict(worked=1, failed=0) and b.signals == [], (b.streams(), b.breaker, b.signals)
        assert w.received and w.received[0].startswith('[%d, "%s"' % (i, QUESTION)), w.received

    def stop_clean(b):
        w = streaming(b.press_stop, {'stream': FULL}, {'answer': FULL})
        i = b.ask(QUESTION, w)
        settled(b, i, PART2 + NOTE, b.work())
        assert b.signals == [(w.pid, int(signal.SIGTERM))] and b.breaker == dict(worked=0, failed=0) and not b.ns['stopped'], (b.signals, b.breaker, b.ns['stopped'])
        assert b.streams() == [PART1, PART2]

    def stop_before_text(b):
        w = FakeWorker([{'status': 'Loading the model'}, b.press_stop, {'stream': PART1}])
        i = b.ask(QUESTION, w)
        settled(b, i, 'Stopped or interrupted.', b.work())
        assert b.breaker == dict(worked=0, failed=0) and b.streams() == []

    def stop_stubborn(b):
        w = streaming(b.press_stop, {'stream': FULL}, stubborn=True)
        i = b.ask(QUESTION, w)
        settled(b, i, PART2 + NOTE, b.work())
        assert b.signals == [(w.pid, int(signal.SIGTERM)), (w.pid, int(signal.SIGKILL))], b.signals

    def stop_idle_and_twice(b):
        b.press_stop()                                                # nothing is running
        w = streaming(b.press_stop, b.press_stop, {'stream': FULL})
        i = b.ask(QUESTION, w)
        settled(b, i, PART2 + NOTE, b.work())
        b.press_stop()                                                # after it has finished
        assert b.signals == [(w.pid, int(signal.SIGTERM))] and not b.ns['stopped'] and not b.errors, (b.signals, b.errors)

    def stop_then_retry(b):
        first = b.ask('What is a tide?', FakeWorker([{'answer': 'A regular rise and fall of the sea.'}]))
        b.work()
        i = b.ask(QUESTION, streaming(b.press_stop))
        b.work()
        retry = FakeWorker([{'stream': 'Because'}, {'answer': FULL}])
        j = b.ask(QUESTION, retry, replace=i)                         # what the page sends for Try again
        assert j != i and b.job is retry and b.waiting() == [j]
        settled(b, j, FULL, b.work())
        old, new = b.turn(i), b.turn(j)
        assert old['response'] == PART2 + NOTE and old['active'] == 0 and new['active'] == 1 and new['slot'] == old['slot'], (old, new)
        assert len(b.started) == 3 and b.started[2]['env'].get('HARBOR_VARY') == '1' and 'HARBOR_VARY' not in b.started[1]['env']
        import json
        past = json.loads(retry.received[0])[2]
        assert [p[0] for p in past] == ['What is a tide?'], 'the retry was given %r as the earlier conversation' % past
        assert [r[1] for r in b.store.rows()] == ['What is a tide?', QUESTION] and b.store.rows()[-1][5:7] == (2, 2), b.store.rows()

    def retry_while_running(b):
        w = streaming(lambda: b.ask(QUESTION, replace=1), lambda: b.ask('Another question'), {'answer': FULL})
        i = b.ask(QUESTION, w)
        settled(b, i, FULL, b.work())
        assert len(b.started) == 1 and b.store.db.execute('select count(*) from turns').fetchone()[0] == 1, 'a second worker or message was started while one was running'

    def stale_finish(b):
        i = b.ask(QUESTION, streaming(b.press_stop))
        old = b.job
        b.work()
        w = FakeWorker([{'stream': 'Because'}, lambda: b.ns['finish'](old, i, {'answer': 'late result from the stopped worker'}), {'answer': FULL}])
        j = b.ask('And why twice?', w)
        assert b.job is w
        escaped = b.work()
        settled(b, j, FULL, escaped)
        assert b.turn(i)['response'] == PART2 + NOTE, 'a late result overwrote the stopped answer'
        b.ns['finish'](w, j, {'answer': 'a second report from the same worker'})
        assert b.turn(j)['response'] == FULL and b.breaker['worked'] == 1

    def crash_with_partial(b):
        i = b.ask(QUESTION, streaming(rc=1))
        settled(b, i, PART2 + NOTE, b.work())
        assert b.breaker == dict(worked=0, failed=1), b.breaker

    def crash_at_start(b):
        i = b.ask(QUESTION, FakeWorker([], broken_stdin=True, rc=1))
        settled(b, i, 'Worker failed. Retry with a shorter request.', b.work())
        assert b.breaker == dict(worked=0, failed=1)
        j = b.ask(QUESTION, FakeWorker([{'answer': FULL}]), replace=i)
        settled(b, j, FULL, b.work())

    def ended_before_reading(b):
        w = FakeWorker([], broken_stdin=True, rc=-9)                  # a long request is still going through its pipe when the worker is killed
        i = b.ask(QUESTION, w); b.work(); said = b.turn(i)['response']
        assert said.startswith('Could not finish: ') and 'shorter request' not in said, said
        w = FakeWorker([], broken_stdin=True, rc=-15); j = b.ask(QUESTION, w, replace=i); b.press_stop()
        settled(b, j, 'Stopped or interrupted.', b.work())

    def quit_mid_stream(b):
        i = b.ask(QUESTION, streaming())
        b.close()                                                     # the app ends without the worker's thread ever finishing
        again = fakeworker.Backend(release)
        try:
            assert again.turn(i)['response'] == 'Interrupted. Send the request again to retry.' and again.waiting() == [] and again.job is None, again.turn(i)
        finally:
            again.close()

    def recovered_checkpoint(b):
        i = b.ask(QUESTION, streaming())
        progress = b.ns['progress']
        progress({'stream': PART1}, b.job, i, True)
        progress({'stream': 'stale'}, object(), i, True)
        assert b.waiting() and b.streams() == [PART1]
        b.close()
        again = fakeworker.Backend(release)
        try:
            assert again.turn(i)['response'] == PART1 + NOTE and not again.waiting()
            assert again.store.db.execute('select partial from turns where id=?', (i,)).fetchone()[0] is None
        finally:
            again.close()

    def late_output(b):
        i = b.ask(QUESTION, streaming({'stream': [1]}, {'answer': FULL, 'files': None}, {'stream':'late'}))
        settled(b, i, FULL, b.work())
        assert b.streams() == [PART1, PART2]
        assert b.store.db.execute('select partial from turns where id=?', (i,)).fetchone()[0] is None

    def pipe_failure(b):
        seen = []
        def broken_pipe():
            seen.append(b.store.db.execute('select partial from turns where id=?', (i,)).fetchone()[0])
            raise OSError('pipe closed')
        i = b.ask(QUESTION, streaming(broken_pipe))
        settled(b, i, PART2 + NOTE, b.work())
        assert seen == [PART1], seen

    case('First chunk is durable, broken pipe keeps most recent reply', pipe_failure)

    def private_turn(b):
        i = b.ask(QUESTION, streaming())
        b.store.db.execute('update rooms set temp=1')
        b.ns['progress']({'stream': PART1}, b.job, i, True)
        assert b.store.db.execute('select partial from turns where id=?', (i,)).fetchone()[0] is None

    case('Recovery restores a checkpoint and ignores stale workers', recovered_checkpoint)
    case('Malformed and late output cannot replace a completed answer', late_output)
    case('Temporary chats do not checkpoint', private_turn)

    def answer_after_stop(b):
        w = FakeWorker([{'stream': PART1}, {'answer': FULL}, b.press_stop])      # Stop lands just after the whole answer arrived
        i = b.ask(QUESTION, w)
        settled(b, i, FULL, b.work())
        assert b.breaker == dict(worked=0, failed=0) and not b.ns['stopped']

    case('D1 Stop while streaming, the worker\'s last line is cut off: the text received so far is kept', stop_cut_line)
    case('D2 a line that is not JSON (a library\'s warning, an empty line) during an answer: the answer is kept', stray_line)
    case('D3 the last line is a JSON string containing the word "answer": the chat ends with the partial text, not busy for ever', string_line)
    case('D4 lines that are JSON but not usable (numbers, lists, an answer that is not text): the chat still ends, with the partial text', odd_lines)
    case('D5 the worker gives its answer but does not exit: the answer is kept and the worker is not left running', lingering_worker)
    case('D6 the bookkeeping after an answer fails: the answer is still stored and the chat is not left waiting', housekeeping_fails)
    case('D7 a chat of more messages than are given: how many are left out goes along with the question', long_chat)
    case('D8 an answer that cannot be saved yet has the same shape for the page as any other', unsaved_row)
    case('D9 Stop while a long request is still being written: stored as stopped, not as a failure', stop_long_request)
    case('P1 a normal streamed answer: progress in order, answer and statistics stored, backend free', normal)
    case('P2 Stop while streaming: partial text kept with the stopped note, one polite signal, not counted as a failure', stop_clean)
    case('P3 Stop before any text: stored as stopped, not counted as a failure', stop_before_text)
    case('P4 Stop on a worker that ignores the polite signal: it is then killed, partial text kept', stop_stubborn)
    case('P5 Stop with nothing running, Stop twice, Stop after the end: one signal in all, no error', stop_idle_and_twice)
    case('P6 Stop, then Try again: a new version in the same place, the stopped text kept as the earlier version, not fed back to the model', stop_then_retry)
    case('P7 Try again or a new message while an answer is running: refused, no second worker or message', retry_while_running)
    case('P8 a late or repeated result from an earlier worker: ignored, the current worker and stored answers are untouched', stale_finish)
    case('P9 the worker dies mid-answer: partial text kept, counted as a failure', crash_with_partial)
    case('P10 the worker cannot be started properly: stored as failed, backend free, Try again works', crash_at_start)
    case('the worker ends before it has read a long request: the reason or the Stop is said', ended_before_reading)
    case('P11 the app ends before the first token; the message is marked interrupted and is not busy', quit_mid_stream)
    case('P12 Stop lands just after the complete answer arrived: the complete answer is kept', answer_after_stop)

    failed = [r for r in results if r[0] == 'FAIL']
    for kind, name, why in results:
        print('%-5s %s%s' % (kind, name, '' if not why else '\n      ' + why[:330]))
    print('\n%s: %d passed, %d failed, %d total' % ('release.py', len(results) - len(failed), len(failed), len(results)))
    return 1 if failed else 0


if __name__ == '__main__':
    start = os.getcwd()
    with tempfile.TemporaryDirectory(prefix='chat02a-') as temp:
        try:
            code = main(pathlib.Path(temp).resolve())
        finally:
            os.chdir(start)
    sys.exit(code)

"""Normal quit and window close tests on temporary profiles with simulated Cocoa events.
Run with python3 -IB .engineering/tests/composer/test_quit.py.
"""
import os, pathlib, sqlite3, sys, tempfile

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import rig                                                            # noqa: E402

results = []
SAVED, TEXT = 'Please compare', 'Please compare the two attached drafts and list what changed.'
MOCK = {'runtime': 'local', 'key': 'mock'}


def main(base):
    source = rig.PROJECT
    def case(name, fn):
        a = rig.App(pathlib.Path(tempfile.mkdtemp(prefix='profile-', dir=str(base))), release_py=source / 'release.py', studio_html=source / 'studio.html')
        try:
            fn(a)
            results.append(('PASS', name, ''))
        except AssertionError as e:
            results.append(('FAIL', name, str(e) or 'assertion failed'))
        except Exception as e:
            results.append(('FAIL', name, '%s: %s' % (type(e).__name__, e)))
        finally:
            a.close()

    def pause_then_more(a, saved=SAVED, text=TEXT):
        """Type, pause (this much is saved by the timer), then type the rest and do not pause."""
        a.type(saved)
        a.wait(600)
        a.type(text)
        return a.js('current')

    def text_is(a, expected, where='composer after reopening'):
        seen = a.composer()['text']
        assert seen == expected, '%s holds %r, expected %r' % (where, seen, expected)

    def on_disk(a, room):
        """The saved draft as a second, independent reader of history.db sees it."""
        other = sqlite3.connect('history.db')
        try:
            return other.execute('select draft from rooms where id=?', (room,)).fetchone()[0]
        finally:
            other.close()

    # ---- the gap ------------------------------------------------------------------------------------------------
    def quit_at_once(a):
        one = pause_then_more(a)
        assert a.quit() is True
        text_is(a, TEXT)
        assert a.stored(one)['draft'] == TEXT

    def close_at_once(a):
        pause_then_more(a)
        assert a.quit('close') is True
        text_is(a, TEXT)

    def quit_with_attachments(a):
        for name in ('draft-a.txt', 'draft-b.txt'):
            a.drop(name)
        a.wait(0)
        pause_then_more(a)
        a.quit()
        seen = a.composer()
        assert seen['text'] == TEXT and seen['files'] == ['draft-a.txt', 'draft-b.txt'], seen

    def quit_after_failed_send(a):
        a.type(TEXT)
        a.backend.ns['agent'].busy = lambda: True                      # the agent uses the model: the send is refused, the text handed back
        a.send()
        assert a.notices() == ['The agent is using the model. Stop it or wait for it to finish.'] and a.composer()['text'] == TEXT
        a.backend.ns['agent'].busy = lambda: False
        a.quit()
        text_is(a, TEXT)
        a.backend.model = None                                        # no model chosen: the question waits, also after quitting
        a.send()
        a.quit()
        text_is(a, '')
        assert a.js('waits.q') == TEXT

    def quit_after_clear(a):
        one = a.js('current')
        a.type(TEXT)
        a.wait(600)
        a.js('clearDraft()')
        a.quit()
        text_is(a, '')

    def quit_while_answering(a):
        a.type('First question.')
        a.send()
        assert a.js('busy') is True
        a.type('A follow-up, half typed')
        a.quit()
        text_is(a, 'A follow-up, half typed')

    def quit_other_chat_and_cap(a):
        one = a.js('current')
        a.type('x' * 13000)                                           # longer than a saved draft may be
        a.backend.handle({'action': 'typing', 'id': True, 'text': 'malformed'})            # True would pass for chat 1
        a.backend.handle({'action': 'typing', 'id': 987654, 'text': 'for a chat that does not exist'})
        a.backend.sent.clear()
        a.quit()
        text_is(a, 'x' * 12000)
        assert [r[0] for r in a.backend.store.db.execute('select id from rooms')] == [one], 'a chat appeared from nowhere'

    def quit_with_later_failure(a):
        pause_then_more(a)

        def broken():
            raise RuntimeError('synthetic failure in a later shutdown step')
        a.backend.ns['health'].end = broken
        try:
            a.backend.ns['app'].terminate_(None)
        except RuntimeError:
            pass
        a.page.close()
        a.backend.close()                                             # the process ends without the final commit
        a.start()
        text_is(a, TEXT)

    def crash_is_not_covered(a):
        pause_then_more(a)
        a.restart()                                                   # no quit handler runs
        text_is(a, SAVED, 'composer after an abrupt stop')

    # ---- behaviour to preserve ----------------------------------------------------------------------------------
    def keep_no_write_per_key(a):
        one = pause_then_more(a, text=SAVED)                          # 'Please compare' is saved
        db = a.backend.store.db
        writes = db.total_changes
        for i in range(len(SAVED) + 1, len(TEXT) + 1):                # the rest, one key at a time
            a.type(TEXT[:i])
        assert db.total_changes == writes, '%d database writes while typing %d characters' % (db.total_changes - writes, len(TEXT) - len(SAVED))
        assert not db.in_transaction and on_disk(a, one) == SAVED, 'the file changed while typing: %r' % on_disk(a, one)
        a.wait(600)
        assert db.total_changes == writes + 1 and on_disk(a, one) == TEXT, 'the timer saved %d times, file holds %r' % (db.total_changes - writes, on_disk(a, one))

    def keep_sent_not_restored(a):
        one = pause_then_more(a)
        a.send()                                                      # accepted
        assert [t['question'] for t in a.turns(one)] == [TEXT]
        a.quit()
        text_is(a, '')
        assert a.stored(one)['draft'] == '' and [t['question'] for t in a.turns(one)] == [TEXT]

    def keep_switch(a):
        one = pause_then_more(a)
        two = a.new_chat()
        a.type('A different thought.')
        a.quit()
        assert a.js('current') == two
        a.open_chat(one)
        text_is(a, TEXT, 'first chat after reopening')

    def keep_switch_back_empty(a):
        one = pause_then_more(a)
        a.new_chat()
        a.open_chat(one)
        a.type('')                                                    # emptied by hand, then quit after the timer
        a.wait(600)
        a.quit()
        text_is(a, '')

    def keep_queue(a):
        a.type('First question.')
        a.send()
        a.type('A follow-up to keep.')
        a.js('queueMessage()')
        assert a.composer()['text'] == ''
        a.quit()
        text_is(a, 'A follow-up to keep.')

    def keep_cancel_queue(a):
        a.type('First question.')
        a.send()
        a.type('A follow-up to keep.')
        a.js('queueMessage()')
        a.js("findButton(queueBar,'Cancel').click()")
        assert a.composer()['text'] == 'A follow-up to keep.'
        a.quit()
        text_is(a, 'A follow-up to keep.')

    def keep_edit_not_a_draft(a):
        one = a.js('current')
        a.type('First question.')
        a.send()
        a.backend.answer()
        a.pump()
        a.type('A draft in progress.')
        a.wait(600)
        a.js("setEditing(%d,'First question.')" % a.js('rows.at(-1)[0]'))
        a.type('First question, reworded.')                           # an edit of a sent message, not a draft
        a.quit()
        text_is(a, 'A draft in progress.')

    def keep_cancelled_quit(a):
        one = pause_then_more(a, text=SAVED)
        a.backend.ns['dev'].unsaved = 1                               # the app asks "Quit DENBOX AI?"; the answer is Cancel
        assert a.quit() is False and a.quit('close') is False and a.backend.alerts == 2
        assert a.composer()['text'] == SAVED and a.stored(one)['draft'] == SAVED
        a.type(TEXT)
        a.wait(600)                                                   # still running: the timer still saves
        assert on_disk(a, one) == TEXT

    def keep_queue_sent(a):
        one = a.js('current')
        a.type('First question.')
        a.send()
        a.type('A follow-up.')
        a.js('queueMessage()')
        a.backend.answer()                                            # the answer ends; the waiting message is sent by the page
        a.pump()
        assert [t['question'] for t in a.turns(one)] == ['First question.', 'A follow-up.'], a.turns(one)
        a.quit()
        text_is(a, '')

    def keep_quit_when_save_fails(a):
        pause_then_more(a)
        real = a.backend.ns['db']

        class Failing:                                                # the draft write fails; everything else works
            def execute(self, sql, *args):
                if sql.startswith('update rooms set draft'):
                    raise sqlite3.OperationalError('synthetic: disk full')
                return real.execute(sql, *args)

            def __getattr__(self, name):
                return getattr(real, name)
        a.backend.ns['db'] = Failing()
        a.backend.ns['app'].terminate_(None)                          # must not raise; asks, because the text would be lost
        assert a.backend.alerts == 1 and not a.backend.terminated and a.composer()['text'] == TEXT, 'Cancel keeps the app and the text'
        a.backend.alert_answer = 1001                                 # Quit Anyway
        a.backend.ns['app'].terminate_(None)
        assert a.backend.terminated, 'the app did not finish quitting'
        assert all(isinstance(e, sqlite3.OperationalError) for e in a.backend.errors), a.backend.errors
        a.page.close()
        a.backend.close()
        a.start()
        text_is(a, SAVED)                                             # what the timer had saved is intact

    def keep_quit_untouched(a):
        one = pause_then_more(a, text=SAVED)
        two = a.new_chat()
        a.open_chat(one)
        a.quit()
        text_is(a, SAVED)
        assert a.stored(two)['draft'] == ''

    def stale_room(a):
        first = a.js('current')
        a.type('Saved in first chat')
        a.wait(600)
        second = a.new_chat()
        a.type('Pending in second chat')
        a.backend.handle(dict(action='typing',id=first,text='Stale event'))
        assert a.quit()
        assert a.stored(first)['draft'] == 'Saved in first chat'
        assert a.stored(second)['draft'] == 'Pending in second chat'

    def failed_submit(a):
        a.type('Unsent message')
        a.backend.model = RuntimeError('Synthetic model failure')
        a.send()
        a.backend.errors.clear()
        assert a.quit()
        text_is(a,'Unsent message')

    case('Q9 delayed typing event cannot overwrite a different chat', stale_room)
    case('Q10 immediate quit after failed submission keeps unsent text', failed_submit)
    case('Q1 quit at once after typing: the full text is there on reopening', quit_at_once)
    case('Q2 close the window at once after typing: the full text is there on reopening', close_at_once)
    case('Q3 quit at once with two attachments waiting: text and attachments are there', quit_with_attachments)
    case('Q4 a refused send hands the text back, quit at once: the text is there', quit_after_failed_send)
    case('Q5 Clear draft, quit at once: the cleared text does not come back', quit_after_clear)
    case('Q6 type while an answer is running, quit at once: the text is there', quit_while_answering)
    case('Q7 13,000 characters and two malformed reports, quit at once: 12,000 kept as for any draft, nothing else written', quit_other_chat_and_cap)
    case('Q8 a later shutdown step fails: the text typed just before is still there', quit_with_later_failure)
    case('P1 typing 47 characters writes nothing to the database; the timer then saves once', keep_no_write_per_key)
    case('P2 successful send, quit at once: the sent text is in the chat and not back in the composer', keep_sent_not_restored)
    case('P3 switch chats, quit: the first chat still has its own text', keep_switch)
    case('P4 switch away and back, empty the box, quit after the timer: it stays empty', keep_switch_back_empty)
    case('P5 a waiting (queued) message, quit: its text is there', keep_queue)
    case('P6 cancel a waiting message, quit at once: its text is there', keep_cancel_queue)
    case('P7 editing a sent message, quit: the saved draft returns, the edit is not stored as a draft', keep_edit_not_a_draft)
    case('P8 quit and close answered Cancel: the app keeps running, text intact, the timer still saves', keep_cancelled_quit)
    case('P10 a waiting message is sent when the answer ends, then quit: it is not back in the composer', keep_queue_sent)
    case('P11 the save at quit itself fails: the app asks once, still quits and the earlier saved draft is intact', keep_quit_when_save_fails)
    case('L1 limit, stated as a test: after an abrupt stop only the text saved by the timer returns', crash_is_not_covered)
    case('P9 quit with nothing pending: saved drafts unchanged', keep_quit_untouched)

    failed = [r for r in results if r[0] == 'FAIL']
    for kind, name, why in results:
        print('%-5s %s%s' % (kind, name, '' if not why else '\n      ' + why[:300]))
    print('\n%s: %d passed, %d failed, %d total' % ('worktree', len(results) - len(failed), len(failed), len(results)))
    return 1 if failed else 0


if __name__ == '__main__':
    start = os.getcwd()
    with tempfile.TemporaryDirectory(prefix='chat01b-') as temp:
        try:
            code = main(pathlib.Path(temp).resolve())
        finally:
            os.chdir(start)
    sys.exit(code)

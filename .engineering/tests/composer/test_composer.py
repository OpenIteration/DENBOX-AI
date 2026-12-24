"""Composer preservation regressions using the real handler and a synthetic model.
Run with python3 -IB .engineering/tests/composer/test_composer.py.
"""
import os, pathlib, sys, tempfile
HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import rig                                                            # noqa: E402

MODE = 'worktree'
results = []
TEXT = 'Please compare the two attached drafts and list what changed.'


def main(base):
    release = rig.PROJECT / 'release.py'
    def app():
        profile = pathlib.Path(tempfile.mkdtemp(prefix='profile-', dir=str(base)))
        return rig.App(profile, release_py=release)

    def case(name, fn, known_gap=False):
        a = app()
        try:
            fn(a)
            results.append(('PASS' if not known_gap else 'CLOSED', name, ''))
        except AssertionError as e:
            results.append(('KNOWN GAP' if known_gap else 'FAIL', name, str(e) or 'assertion failed'))
        except Exception as e:
            results.append(('FAIL', name, '%s: %s' % (type(e).__name__, e)))
        finally:
            a.close()

    def compose(a, text=TEXT, files=('draft-a.txt', 'draft-b.txt'), settle=True):
        for name in files:
            a.drop(name, 'synthetic contents of %s\n' % name)
        a.wait(0)                                                     # the page reads the file, the handler prepares it
        a.type(text)
        if settle:
            a.wait(600)                                               # past the 500 ms draft timer
        return a.js('current')

    def expect(a, text, files, where='composer'):
        seen = a.composer()
        assert seen['text'] == text, '%s text is %r, expected %r' % (where, seen['text'], text)
        assert seen['files'] == list(files), '%s attachments are %r, expected %r' % (where, seen['files'], list(files))

    # ---- switching chats ----------------------------------------------------------------------------------------
    def switch_basic(a):
        one = compose(a, settle=False)                                # typed and switched within the 500 ms timer
        two = a.new_chat()
        expect(a, '', [], 'new chat')
        compose(a, 'A different thought.', ['other.txt'])
        a.open_chat(one)
        expect(a, TEXT, ['draft-a.txt', 'draft-b.txt'], 'first chat')
        assert a.stored(one) == {'draft': TEXT, 'files': ['draft-a.txt', 'draft-b.txt']}, a.stored(one)
        a.open_chat(two)
        expect(a, 'A different thought.', ['other.txt'], 'second chat')
        a.open_chat(one)
        expect(a, TEXT, ['draft-a.txt', 'draft-b.txt'], 'first chat again')

    def switch_while_preparing(a):
        one = a.js('current')
        a.type(TEXT)
        a.drop('slow.txt')
        a.js('advance(0)')                                            # read by the page; preparation still running
        a.new_chat()
        a.wait(0)                                                     # preparation finishes while the other chat is open
        expect(a, '', [], 'other chat')
        a.open_chat(one)
        expect(a, TEXT, ['slow.txt'], 'first chat')

    def switch_before_read(a):
        one = a.js('current')
        a.drop('late.txt', delay=100)                                 # the page has not finished reading it
        two = a.new_chat()
        a.wait(200)
        assert a.stored(one)['files'] == [] and a.stored(two)['files'] == [], 'the file landed in a chat'
        a.open_chat(one)
        assert a.js('chips()') == ['late.txt | You moved to another chat before this file was ready. Drop it again here. [chip failed]'], a.js('chips()')
        a.js("findButton(attachbar,'Try again').click()")
        a.wait(200)
        expect(a, '', ['late.txt'], 'first chat after Try again')

    # ---- failed submission --------------------------------------------------------------------------------------
    def fail_no_model(a):
        one = compose(a)
        a.backend.model = None
        a.send()
        assert a.notices() == [] and a.js('waits.q') == TEXT and a.js('waits.files.length') == 2
        expect(a, '', [])
        assert a.turns(one) == []
        a.wait(600)
        assert a.stored(one) == {'draft': '', 'files': []} and sorted(p.name for p in pathlib.Path('drafts').iterdir()) != [], a.stored(one)
        a.js("post('unwait',{room:current,edit:true})")               # taken back: the text and both files are in the message box again
        expect(a, TEXT, ['draft-a.txt', 'draft-b.txt'])
        assert a.composer()['state'] == 'READY' and a.js('waits') is None
        a.send()
        a.restart()
        a.backend.model = {'runtime': 'local', 'key': 'mock'}
        a.backend.ns['answerwaiting']()
        a.pump()
        assert a.turns(one) == [dict(question=TEXT, response=None, attached=['draft-a.txt', 'draft-b.txt'])], a.turns(one)
        expect(a, '', [])
        assert a.stored(one) == {'draft': '', 'files': []} and a.js('busy') is True
        assert sorted(p.name for p in pathlib.Path('drafts').iterdir()) == [] and len(list(pathlib.Path('artifacts').iterdir())) == 2

    def fail_attachment_gone(a):
        one = compose(a)
        gone = a.backend.store.staged(one)[0]
        a.backend.store.unstage(gone['id'])                           # removed behind the page's back
        a.send()
        assert a.notices() == ['An attachment is no longer there. Check the message and send again.']
        expect(a, TEXT, ['draft-b.txt'])
        assert a.turns(one) == []

    def internal_error(a, text=TEXT):
        """A send that fails inside the handler before the message is stored. The trigger is a stand-in (the model
        registry raises); what is under test is the handler's own catch-all, which is the same for any such error."""
        a.backend.model = RuntimeError('synthetic failure before the message is stored')
        a.send()
        assert len(a.backend.errors) == 1 and a.notices() == ['Could not send. Check your attachments and try again.']
        a.backend.model = {'runtime': 'local', 'key': 'mock'}

    def gap_error_keeps_composer(a):
        one = compose(a)
        internal_error(a)
        assert a.turns(one) == [], 'a message was stored'
        assert a.stored(one)['files'] == ['draft-a.txt', 'draft-b.txt'], 'the waiting attachments were lost on disk'
        expect(a, TEXT, ['draft-a.txt', 'draft-b.txt'], 'composer after the failed send')
        assert a.composer()['state'] == 'READY', 'composer is %s' % a.composer()['state']

    def gap_error_then_restart(a):
        one = a.js('current')
        a.drop('draft-a.txt')
        a.wait(0)
        a.type('Please compare')                                      # typed, then a pause: this much is saved
        a.wait(600)
        a.type(TEXT)                                                  # the rest is typed and sent straight away
        internal_error(a)
        a.wait(600)
        a.restart()
        expect(a, TEXT, ['draft-a.txt'], 'composer after failed send and restart')

    def gap_error_then_retry(a):
        one = compose(a)
        internal_error(a)
        assert a.composer()['state'] == 'READY', 'cannot retry: composer is %s with text %r' % (a.composer()['state'], a.composer()['text'])
        a.send()
        assert a.turns(one) == [dict(question=TEXT, response=None, attached=['draft-a.txt', 'draft-b.txt'])], a.turns(one)
        expect(a, '', [])

    def guard_stored_not_offered_twice(a):
        one = compose(a)
        def failed_process(*args, **kwargs):
            raise OSError('synthetic start failure')
        a.backend.ns['subprocess'].Popen = failed_process
        a.send()
        turns = a.turns(one)
        assert len(turns) == 1 and turns[0]['question'] == TEXT
        assert turns[0]['attached'] == ['draft-a.txt', 'draft-b.txt']
        assert turns[0]['response'] and not a.js('busy')
        expect(a, '', [])

    # ---- cancel -------------------------------------------------------------------------------------------------
    def cancel_queue(a):
        one = a.js('current')
        a.type('First question.')
        a.send()
        assert a.js('busy') is True
        a.type('A follow-up to keep.')
        a.js('queueMessage()')                                        # Enter while an answer is running
        assert a.composer()['text'] == '' and a.stored(one)['draft'] == 'A follow-up to keep.'
        a.js("findButton(queueBar,'Cancel').click()")
        assert a.composer()['text'] == 'A follow-up to keep.' and a.js('queued') is None

    def cancel_stop_with_queue(a):
        a.type('First question.')
        a.send()
        a.type('A follow-up to keep.')
        a.js('queueMessage()')
        a.send()                                                      # the same button is Stop while generating
        assert a.composer()['text'] == 'A follow-up to keep.' and a.js('stopping') is True
        a.backend.answer('Stopped or interrupted.')
        a.pump()
        assert a.composer()['text'] == 'A follow-up to keep.' and a.js('busy') is False and len(a.turns(a.js('current'))) == 1

    def cancel_clear(a):
        one = compose(a)
        a.js('clearDraft()')
        a.wait(600)
        expect(a, '', [])
        assert a.stored(one) == {'draft': '', 'files': []} and list(pathlib.Path('drafts').iterdir()) == [], (a.stored(one), list(pathlib.Path('drafts').iterdir()))

    def cancel_one_attachment(a):
        one = compose(a)
        a.js("findButton(attachbar,'Remove draft-a.txt').click()")
        expect(a, TEXT, ['draft-b.txt'])
        assert a.stored(one) == {'draft': TEXT, 'files': ['draft-b.txt']} and len(list(pathlib.Path('drafts').iterdir())) == 1

    def cancel_preparing(a):
        one = a.js('current')
        a.type(TEXT)
        a.drop('slow.txt')
        a.js('advance(0)')
        a.js("findButton(attachbar,'Cancel slow.txt').click()")       # cancelled while it is still being prepared
        a.wait(0)
        expect(a, TEXT, [])
        assert a.stored(one)['files'] == [] and list(pathlib.Path('drafts').glob('m*')) == [], a.stored(one)

    # ---- restart ------------------------------------------------------------------------------------------------
    def restart_basic(a):
        one = compose(a)
        two = a.new_chat()
        compose(a, 'A different thought.', ['other.txt'])
        a.restart()
        assert a.js('current') == two
        expect(a, 'A different thought.', ['other.txt'], 'open chat after restart')
        a.open_chat(one)
        expect(a, TEXT, ['draft-a.txt', 'draft-b.txt'], 'other chat after restart')
        assert all((pathlib.Path('drafts') / c['file']).is_file() for c in a.backend.store.staged(one))
        a.send()
        assert a.turns(one)[0]['attached'] == ['draft-a.txt', 'draft-b.txt']

    def restart_queued(a):
        a.type('First question.')
        a.send()
        a.type('A follow-up to keep.')
        a.js('queueMessage()')
        a.restart()
        assert a.composer()['text'] == 'A follow-up to keep.', a.composer()

    # ---- regression cases ----------------------------------------------------------
    def known_cancel_then_switch(a):
        one = a.js('current')
        a.drop('private.txt')
        a.js('advance(0)')
        a.js("findButton(attachbar,'Cancel private.txt').click()")
        a.new_chat()
        a.wait(0)                                                     # preparation finishes after the switch
        assert a.stored(one)['files'] == [], 'the cancelled file is waiting in the first chat again: %r' % a.stored(one)['files']

    def known_stored_then_failed(a):
        one = compose(a)
        card = a.backend.store.staged(one)[1]
        (pathlib.Path('drafts') / card['file']).unlink()
        a.send()
        assert not a.turns(one) and not a.js('busy')
        expect(a,TEXT,['draft-a.txt','draft-b.txt'])
        assert not list(pathlib.Path('artifacts').glob('Harbor-*'))
        first = a.backend.store.staged(one)[0]
        assert (pathlib.Path('drafts') / first['file']).is_file()
        a.js("findButton(attachbar,'Remove draft-b.txt').click()")
        a.send()
        assert len(a.turns(one)) == 1 and a.turns(one)[0]['attached'] == ['draft-a.txt']

    def known_quit_within_timer(a):
        one = a.js('current')
        a.type('Please compare')
        a.wait(600)
        a.type(TEXT)                                                  # still inside the 500 ms timer
        assert a.quit()
        assert a.composer()['text'] == TEXT, 'after restart the composer holds %r' % a.composer()['text']

    def known_failed_edit(a):
        one = a.js('current')
        a.type('First question.')
        a.send()
        a.backend.answer()
        a.pump()
        turn = a.js('rows.at(-1)[0]')
        a.js("setEditing(%d,'First question, reworded.')" % turn)
        a.backend.model = None
        a.send()
        assert a.composer()['text'] == 'First question, reworded.'
        assert a.js('editing') == turn, 'the text came back but no longer as an edit of message %d: sending it now adds a new message' % turn

    def no_cross_room_retry(a):
        old = compose(a)
        new = a.new_chat()
        a.backend.handle(dict(action='ask',room=old,q='old room text'))
        a.pump()
        assert not a.turns(old) and not a.turns(new)
        expect(a,'',[])

    def no_duplicate_cards(a):
        room=compose(a)
        card=a.backend.store.staged(room)[0]
        a.backend.handle(dict(action='ask',room=room,q=TEXT,files=[card['id'],card['id']]))
        a.pump()
        assert not a.turns(room)
        expect(a,TEXT,['draft-a.txt','draft-b.txt'])

    # ---- a chosen skill -----------------------------------------------------------------------------------------
    def skill_refused(a):
        a.js("pickSkill=n=>{chosenSkill=n};pickSkill('Short letters')"); a.backend.ns.update(measuring={'model': 'mock'}, MEASURES='A model is being tested.')
        a.type(TEXT); a.send(); expect(a, TEXT, []); assert a.js('chosenSkill') == 'Short letters', a.js('chosenSkill')
        a.backend.ns['measuring'] = {}; asked = []; a.backend.ns['extend'].skill = lambda name: asked.append(name) or {'text': 'Be brief.'}
        a.send(); assert asked == ['Short letters'] and a.js('chosenSkill') == '' and len(a.turns(a.js('current'))) == 1, (asked, a.js('chosenSkill'))

    def skill_gone(a):
        def gone(name): raise a.backend.ns['Trouble']('That skill is no longer there.')
        a.js("pickSkill=n=>{chosenSkill=n};pickSkill('Short letters')"); a.backend.ns['extend'].skill = gone
        a.type(TEXT); a.send(); expect(a, TEXT, []); assert a.notices() == ['That skill is no longer there.'] and a.js('chosenSkill') == '', (a.notices(), a.js('chosenSkill'))
        a.send(); assert len(a.turns(a.js('current'))) == 1

    # ---- what is typed belongs to the person: nothing that is asked by itself may erase it ----------------------
    def answering(a, other=''):
        a.type('First question'); a.send(); assert a.js('busy') is True, 'no answer is being written'
        if other: a.type(other); a.js('queueMessage()'); assert a.js('queued.text') == other
        a.type('Half a letter'); a.wait(600); assert a.stored(a.js('current'))['draft'] == 'Half a letter'

    def kept(a, text='Half a letter'):
        one = a.js('current'); a.wait(600); assert a.js('q.value') == text and a.stored(one)['draft'] == text, (a.js('q.value'), a.stored(one))
        a.restart(); assert a.js('q.value') == text, a.js('q.value')

    def typed_queue(a):
        answering(a, 'Second question'); a.backend.answer(); a.pump(); assert [t['question'] for t in a.turns(a.js('current'))] == ['First question', 'Second question'] and a.js('queued') is None; kept(a)

    def typed_queue_nothing(a):
        answering(a, 'Second question'); a.type(''); a.wait(600); a.backend.answer(); a.pump(); a.wait(600); assert a.js('q.value') == '' and a.stored(a.js('current'))['draft'] == '', 'the queued text came back as a draft'

    def typed_queue_refused(a):
        answering(a, 'Second question'); a.backend.ns.update(measuring={'model': 'mock'}, MEASURES='A model is being tested.'); a.backend.answer(); a.pump(); kept(a, 'Second question\n\nHalf a letter')

    def typed_queue_back(a):
        answering(a, 'Second question'); a.js("queueBar.children.find(c=>c.name==='button').click()"); kept(a, 'Second question\n\nHalf a letter')

    def typed_continue(a):
        a.type('First question'); a.send(); a.backend.answer(); a.pump(); a.type('Half a letter'); a.wait(600); a.js("post('ask',{q:'Continue exactly where your last answer stopped.',made:1})"); assert len(a.turns(a.js('current'))) == 2; kept(a)

    def typed_continue_refused(a):
        a.type('First question'); a.send(); a.backend.answer(); a.pump(); a.type('Half a letter'); a.wait(600); a.backend.ns.update(measuring={'model': 'mock'}, MEASURES='A model is being tested.')
        a.js("post('ask',{q:'Continue exactly where your last answer stopped.',made:1})"); kept(a)

    def typed_continue_no_model(a):
        a.type('First question'); a.send(); a.backend.answer(); a.pump(); a.type('Half a letter'); a.wait(600); a.backend.model = None; a.js("post('ask',{q:'Continue exactly where your last answer stopped.',made:1})"); kept(a)

    for name, fn in (('a queued message is asked', typed_queue), ('a queued message is asked and nothing else was typed', typed_queue_nothing), ('a queued message is refused', typed_queue_refused), ('a queued message is taken back', typed_queue_back),
                     ('Continue', typed_continue), ('Continue is refused', typed_continue_refused), ('Continue without a model', typed_continue_no_model)): case('typed text stays: ' + name, fn)
    case('a refused message comes back with its skill', skill_refused)
    case('a skill that is gone: the reason, and the text can be sent without it', skill_gone)
    case('D1 stale send never fills another room',no_cross_room_retry)
    case('D2 duplicate attachment IDs do not consume the draft',no_duplicate_cards)
    case('S1 switch: text typed a moment ago and two attachments stay with their chat, in both directions', switch_basic)
    case('S2 switch: an attachment still being prepared lands in the chat it was dropped on', switch_while_preparing)
    case('S3 switch: a file not yet read when the chat changes is refused with a retry, and retry works', switch_before_read)
    case('F1 no model chosen: text and attachments wait, can be taken back, survive a restart, and are sent once when there is a model', fail_no_model)
    case('F2 failed send (an attachment vanished): text and the remaining attachment return', fail_attachment_gone)
    case('G1 failed send (internal error before the message is stored): text and attachments return, composer usable', gap_error_keeps_composer)
    case('G2 the same failure followed by a restart: the full text and the attachment are restored', gap_error_then_restart)
    case('G3 the same failure followed by a retry: one message with the text and both attachments', gap_error_then_retry)
    case('F3 failure after the message was stored: the text is not offered a second time', guard_stored_not_offered_twice)
    case('C1 cancel a waiting (queued) message: its text returns to the composer', cancel_queue)
    case('C2 Stop with a message waiting: its text returns and survives the stopped answer', cancel_stop_with_queue)
    case('C3 Clear draft: text, attachments and their prepared copies are removed', cancel_clear)
    case('C4 remove one attachment: the text and the other attachment stay', cancel_one_attachment)
    case('C5 cancel an attachment while it is being prepared: it never appears and its copy is removed', cancel_preparing)
    case('R1 restart: text and attachments of the open chat and of another chat are restored and still send', restart_basic)
    case('R2 restart with a message waiting: its text is restored', restart_queued)
    case('K1 cancel an attachment being prepared, then switch chats: it must not come back', known_cancel_then_switch)
    case('K2 missing second attachment rolls back the first and allows retry', known_stored_then_failed)
    case('K3 quit within half a second of typing: the last words must survive', known_quit_within_timer)
    case('K4 failed send of an edited message: it must still be an edit when it returns', known_failed_edit)

    def allows(a):                                                    # the page's own notices, in place of the stand-in
        page = (rig.PROJECT / 'studio.html').read_text(); own = page[page.index('const saying='):page.index("modal.addEventListener('close'")]
        a.js("announce=E('announce')" + ''.join((' ' if l.startswith(' ') else ';') + l.removeprefix('const ') for l in own.split('\n') if not l.strip().startswith('//')))
        s = a.backend.store; shown = lambda: a.js('notice.children.map(n=>n.children.map(c=>c.textContent))'); first = a.new_chat(); room = a.new_chat(); s.db.execute("update rooms set local='mended'"); s.db.commit()
        a.js("post('exportChat')"); assert len(shown()) == 1 and shown()[0][1:] == ['Allow this chat', 'OK'] and 'wrong message' in shown()[0][0], shown()
        a.js('notice.children[0].children[2].click()'); assert not shown() and s.held([room]), 'OK allowed it'
        a.js("post('exportChat')"); a.open_chat(first); a.js('notice.children[0].children[1].click()'); assert s.held([first, room]) == [first], s.held()
        a.js("receive({notice:'Something else that is long enough to stay until it is closed by hand.'})"); assert shown()[0][1:] == ['OK'], shown()
    case('a chat of a damaged history: the notice has a button that allows this one, and OK does not', allows)

    failed = [r for r in results if r[0] == 'FAIL']
    for kind, name, why in results:
        print('%-9s %s%s' % (kind, name, '' if not why else '\n          ' + why))
    counted = [r for r in results if r[0] in ('PASS', 'FAIL')]
    print('\n%s: %d passed, %d failed, %d total; known gaps still open: %d, closed: %d' % (
        MODE, len(counted) - len(failed), len(failed), len(counted), sum(r[0] == 'KNOWN GAP' for r in results), sum(r[0] == 'CLOSED' for r in results)))
    return 1 if failed else 0


if __name__ == '__main__':
    start = os.getcwd()
    with tempfile.TemporaryDirectory(prefix='chat01a-') as temp:
        try:
            code = main(pathlib.Path(temp).resolve())
        finally:
            os.chdir(start)
    sys.exit(code)

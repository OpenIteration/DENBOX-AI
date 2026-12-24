"""Answer feedback integration with synthetic temporary chat databases."""
import json, os, pathlib, runpy, sqlite3, sys, tempfile

HERE = pathlib.Path(__file__).resolve().parent
PROJECT = HERE.parents[2]
results = []


def main(base):
    store_py = PROJECT / 'store.py'
    Store = runpy.run_path(str(store_py))['Store']
    def case(name, fn):
        os.chdir(tempfile.mkdtemp(prefix='profile-', dir=str(base)))
        os.mkdir('artifacts')
        try:
            fn()
            results.append(('PASS', name, ''))
        except AssertionError as e:
            results.append(('FAIL', name, str(e) or 'assertion failed'))
        except Exception as e:
            results.append(('FAIL', name, '%s: %s' % (type(e).__name__, str(e)[:200])))

    # ---- helpers ------------------------------------------------------------------------------------------------
    def chat(s, title, messages=(), temp=False):
        s.manage(dict(action='new', temp=temp))
        room = s.current
        ids = [say(s, q, a) for q, a in messages]
        s.db.execute('update rooms set title=? where id=?', (title, room))
        s.db.commit()
        return room, ids

    def say(s, question, answer, slot=None):
        i = s.insert(question, slot)
        if answer is not None:
            s.db.execute('update turns set response=? where id=?', (answer, i))
            s.db.commit()
        return i

    def mark(s, turn, value):
        reply = s.manage(dict(action='feedback', id=turn, value=value)) or {}
        assert 'feedback' in reply, 'there is no answer feedback'
        assert sorted(reply) == ['feedback'] and all(type(r) is list and len(r) == 2 and r[1] in (1, -1) for r in reply['feedback'])
        return {t: v for t, v in reply['feedback']}

    def marks(s):
        reply = s.manage(dict(action='feedback')) or {}
        assert 'feedback' in reply, 'there is no answer feedback'
        return {t: v for t, v in reply['feedback']}

    def on_disk():
        raw = sqlite3.connect('history.db')                           # a second reader sees only what was committed
        try:
            return dict(raw.execute('select turn,vote from feedback'))
        finally:
            raw.close()

    def everything_else(s):
        """All that the app, the page, the model and an export can see of the chats."""
        return dict(turns=s.db.execute('select * from turns order by id').fetchall(), rooms=s.db.execute('select * from rooms order by id').fetchall(),
                    packet=json.dumps(s.packet(), sort_keys=True, default=str), rows=s.rows(), past=s.past(), memory=s.memory(),
                    export=json.dumps(s.export(), sort_keys=True), library=json.dumps(s.library(), default=str), found=s.find('answer'))

    def reopen(s, cls=None):
        s.db.close()
        return (cls or Store)()

    # ---- new behaviour ------------------------------------------------------------------------------------------
    def mark_change_clear():
        s = Store()
        room, (a, b, c) = chat(s, 'Chat', [('q1', 'answer one'), ('q2', 'answer two'), ('q3', 'answer three')])
        assert marks(s) == {}
        assert mark(s, a, 'helpful') == {a: 1} and mark(s, b, 'unhelpful') == {a: 1, b: -1}
        assert mark(s, a, 'unhelpful') == {a: -1, b: -1}, 'changing a mark'
        assert mark(s, a, 'unhelpful') == {a: -1, b: -1}, 'the same mark twice'
        assert mark(s, a, '') == {b: -1} and mark(s, a, '') == {b: -1} and mark(s, c, '') == {b: -1}, 'clearing'
        assert on_disk() == {b: -1}, 'marks are saved at once: %r' % on_disk()
        before = marks(s)
        for bad in ('maybe', 'Helpful', 1, -1, 0, None, True, ['helpful'], {'v': 1}, 'helpful '):
            assert mark(s, c, bad) == before and mark(s, b, bad) == before, 'the value %r was accepted' % (bad,)
        assert s.manage(dict(action='feedback', id=c)) == dict(feedback=[[b, -1]])
        s.db.close()

    def wrong_room():
        s = Store()
        first, (a,) = chat(s, 'First', [('q', 'answer in the first chat')])
        second, (b,) = chat(s, 'Second', [('q', 'answer in the second chat')])
        assert s.current == second
        assert mark(s, a, 'helpful') == {}, 'an answer in another chat was marked'
        for bad in (987654, 2**80, 0, -1, str(b), None, 1.0 * b, [b], True):
            assert mark(s, bad, 'helpful') == {}, 'an answer number of %r was accepted' % (bad,)
        assert mark(s, b, 'helpful') == {b: 1} and on_disk() == {b: 1}
        s.manage(dict(action='select', id=first))
        assert marks(s) == {} and mark(s, b, '') == {} and mark(s, b, 'unhelpful') == {} and on_disk() == {b: 1}, 'a mark in another chat was changed or cleared'
        assert a == 1 and mark(s, True, 'helpful') == {}, 'True was taken for answer number 1'
        assert mark(s, a, 'unhelpful') == {a: -1} and s.feedback(second) == [[b, 1]] and s.feedback(first) == [[a, -1]]
        s.db.close()

    def incomplete_turn():
        s = Store()
        room, (a,) = chat(s, 'Chat', [('q1', 'answer one')])
        pending = say(s, 'q2', None)                                  # the answer is still being written
        assert mark(s, pending, 'helpful') == {} and mark(s, pending, 'unhelpful') == {} and on_disk() == {}, 'an unfinished answer was marked'
        s.db.execute("update turns set response='answer two' where id=?", (pending,)); s.db.commit()
        assert mark(s, pending, 'helpful') == {pending: 1}
        again = say(s, 'q2', None, s.replacing(pending))              # regenerating: the new version is not finished, the old one keeps its mark
        assert mark(s, again, 'unhelpful') == {pending: 1}
        assert mark(s, a, 'helpful') == {a: 1, pending: 1}
        s.db.close()

    def versions():
        s = Store()
        room, (a, v1) = chat(s, 'Chat', [('q1', 'answer one'), ('Draw a plan', 'first try')])
        mark(s, v1, 'helpful')
        v2 = say(s, 'Draw a plan', 'second try', s.replacing(v1))
        assert s.current == room and marks(s) == {v1: 1}, 'a new version took over or lost the mark of the earlier one: %r' % marks(s)
        assert mark(s, v2, 'unhelpful') == {v1: 1, v2: -1}
        v3 = say(s, 'Draw a plan', 'third try', s.replacing(v2))
        assert marks(s) == {v1: 1, v2: -1}
        for shown, step in ((v2, -1), (v1, -1), (v2, 1), (v3, 1)):
            s.manage(dict(action='version', id=s.rows()[-1][0], step=step))
            assert s.rows()[-1][0] == shown and marks(s) == {v1: 1, v2: -1}, 'switching versions changed the marks: %r' % marks(s)
        s.manage(dict(action='version', id=v3, step=-1))              # v2 is showing; an earlier version that is not showing can still be cleared
        assert mark(s, v1, '') == {v2: -1} and mark(s, v3, 'helpful') == {v2: -1, v3: 1}
        s.db.close()

    def restart_and_migration():
        old = Store()                                                   # a profile made and used by the released store
        room, (a, b) = chat(old, 'Old chat', [('q1', 'answer one'), ('q2', 'answer two')])
        b2 = say(old, 'q2', 'answer two again', old.replacing(b))
        seen = (old.rows(), old.db.execute('select * from turns order by id').fetchall())
        old.db.execute('drop table if exists feedback')
        old.db.close()
        s = Store()
        assert (s.rows(), s.db.execute('select * from turns order by id').fetchall()) == seen, 'messages changed on upgrade'
        assert marks(s) == {} and mark(s, a, 'helpful') == {a: 1} and mark(s, b, 'unhelpful') == {a: 1, b: -1}
        s = reopen(s)
        assert marks(s) == {a: 1, b: -1} and s.current == room
        s = reopen(s)
        assert mark(s, b2, 'helpful') == {a: 1, b: -1, b2: 1}
        old = reopen(s)                                          # and back: simulate deletion outside this app
        assert old.db.execute('select * from turns order by id').fetchall() == seen[1] and old.rows() == seen[0]
        c = say(old, 'q3', 'answer three')
        old.db.execute('delete from turns where id=?', (a,)); old.db.commit()                # it does not know about marks, so one is left behind
        s = reopen(old)
        assert marks(s) == {b: -1, b2: 1} and on_disk() == {b: -1, b2: 1}, 'a mark for a message deleted by the released store survived a restart: %r' % on_disk()
        assert mark(s, c, 'helpful') == {b: -1, b2: 1, c: 1}
        s.db.close()

    def deletion():
        s = Store()
        keep, (k1, k2) = chat(s, 'Keep', [('q', 'answer k1'), ('q', 'answer k2')])
        v2 = say(s, 'q', 'answer k2 again', s.replacing(k2))
        for t, v in ((k1, 'helpful'), (k2, 'unhelpful'), (v2, 'helpful')):
            mark(s, t, v)
        s.manage(dict(action='deleteMessage', id=v2))                 # removes the message with all its versions
        assert marks(s) == {k1: 1} and on_disk() == {k1: 1}, 'marks of a deleted message remain: %r' % on_disk()
        gone, (g1,) = chat(s, 'Goes', [('q', 'answer g1')])
        mark(s, g1, 'unhelpful')
        s.manage(dict(action='trash', ids=[gone]))
        assert on_disk() == {k1: 1, g1: -1}, 'a chat in the trash keeps its marks until it is deleted for good'
        s.manage(dict(action='restore', ids=[gone])); s.manage(dict(action='select', id=gone))
        assert marks(s) == {g1: -1}
        s.manage(dict(action='trash', ids=[gone])); s.manage(dict(action='purge', ids=[gone]))
        assert on_disk() == {k1: 1}, 'marks of a chat deleted for good remain: %r' % on_disk()
        temp, (t1,) = chat(s, 'Temporary chat', [('q', 'answer t1')], temp=True)
        assert mark(s, t1, 'helpful') == {t1: 1}
        s.manage(dict(action='select', id=keep))                      # leaving a temporary chat discards it
        assert on_disk() == {k1: 1} and marks(s) == {k1: 1}, 'marks of a discarded temporary chat remain: %r' % on_disk()
        new = say(s, 'q', 'a new answer')
        assert new > t1 and marks(s) == {k1: 1}, 'a new message inherited a mark'
        s.db.execute('insert into feedback values(987654,1,1.0)'); s.db.commit()
        s = reopen(s)
        assert on_disk() == {k1: 1}, 'a mark without a message survived a restart'
        s.manage(dict(action='trashAll')); s.manage(dict(action='emptyTrash'))
        assert on_disk() == {}
        s.db.close()

    def stays_private():
        s = Store()
        other, (o1,) = chat(s, 'Other', [('q', 'answer o1')])
        room, (a, b) = chat(s, 'Chat', [('q1', 'answer one'), ('q2', 'answer two')])
        s.manage(dict(action='memoryAdd', text='a note'))
        before = everything_else(s)
        mark(s, a, 'helpful'); mark(s, b, 'unhelpful'); mark(s, b, 'helpful'); mark(s, a, '')
        after = everything_else(s)
        for key in before:
            assert after[key] == before[key], 'marking answers changed %s' % key
        assert on_disk() == {b: 1}
        exported = json.dumps(s.export([room, other]))
        assert 'feedback' not in exported and 'helpful' not in exported and 'vote' not in exported
        assert all(len(r) == 10 for r in s.rows()) and sorted(s.packet()) == ['assistants', 'branches', 'cannot', 'current', 'more', 'parent', 'prefs', 'rooms', 'rows', 'saved', 'staged', 'waits']  # added on purpose: 'assistants' in 0.13.0, 'waits' and 'cannot' in 0.17.0
        assert s.past() == [('q1', 'answer one', '[]'), ('q2', 'answer two', '[]')]
        s.load(json.loads(exported))                                  # a round trip carries no marks
        assert on_disk() == {b: 1}
        s.manage(dict(action='select', id=room)); s.manage(dict(action='duplicate', id=room))
        assert s.current not in (room, other) and marks(s) == {} and on_disk() == {b: 1}, 'a copy of a chat carried marks'
        s.manage(dict(action='select', id=room)); s.manage(dict(action='branch', id=b))
        assert marks(s) == {} and on_disk() == {b: 1}
        s.db.close()

    # ---- unchanged ----------------------------------------------------------------------------------------------
    def as_before():
        s = Store()
        room, (a, b) = chat(s, 'Chat', [('q1', 'answer one'), ('q2', 'answer two')])
        b2 = say(s, 'q2', 'answer two again', s.replacing(b))
        assert [r[:7] for r in s.rows()] == [(a, 'q1', 'answer one', '[]', a, 1, 1), (b2, 'q2', 'answer two again', '[]', b, 2, 2)]
        assert all(len(r) == 10 for r in s.rows()) and sorted(s.packet()) == ['assistants', 'branches', 'cannot', 'current', 'more', 'parent', 'prefs', 'rooms', 'rows', 'saved', 'staged', 'waits']  # added on purpose: 'assistants' in 0.13.0, 'waits' and 'cannot' in 0.17.0
        s.manage(dict(action='version', id=b2, step=-1))
        assert s.rows()[-1][:7] == (b, 'q2', 'answer two', '[]', b, 1, 2)
        assert [c[1] for c in s.db.execute('pragma table_info(turns)')] == ['id', 'question', 'response', 'files', 'room', 'slot', 'active', 'kind', 'stats', 'attached', 'extract', 'partial', 'pick', 'known']
        s.manage(dict(action='deleteMessage', id=b))
        assert [r[0] for r in s.rows()] == [a] and s.db.execute('select count(*) from turns').fetchone()[0] == 1
        s = reopen(s)
        assert [r[:3] for r in s.rows()] == [(a, 'q1', 'answer one')]
        s.db.close()

    case('N1 an answer can be marked helpful or unhelpful, the mark changed and cleared; saved at once; any other value changes nothing', mark_change_clear)
    case('N2 wrong chat: an answer in another chat, an unknown number or a number in the wrong form cannot be marked, changed or cleared; each chat lists only its own marks', wrong_room)
    case('N3 an answer that is still being written cannot be marked, also while regenerating; once finished it can', incomplete_turn)
    case('N4 versions: each version of an answer has its own mark; regenerating and switching versions keep them; a version not showing can still be cleared', versions)
    case('N5 restart and migration: a profile from the released store opens unchanged with no marks; marks survive reopening; the released store still works on the profile', restart_and_migration)
    case('N6 deletion: marks go with a deleted message (all versions), a chat deleted for good and a discarded temporary chat; a trashed chat keeps them; leftovers are cleared on restart', deletion)
    case('N7 private: marking changes nothing in messages, rows, the page packet, what the model is given, search, the file list or exports; copies and branches carry no marks', stays_private)
    case('P1 messages as before: row shape, packet keys, versions, delete, the turns table and restart', as_before)
    failed = [r for r in results if r[0] == 'FAIL']
    for kind, name, why in results:
        print('%-5s %s%s' % (kind, name, '' if not why else '\n      ' + why[:300]))
    print('\n%s: %d passed, %d failed, %d total' % ('store', len(results) - len(failed), len(failed), len(results)))
    return 1 if failed else 0


if __name__ == '__main__':
    start = os.getcwd()
    with tempfile.TemporaryDirectory(prefix='chat13a-') as temp:
        try:
            code = main(pathlib.Path(temp).resolve())
        finally:
            os.chdir(start)
    sys.exit(code)

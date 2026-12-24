"""Chat JSON regression checks with isolated synthetic SQLite stores."""
import json, os, pathlib, runpy, sys, tempfile

HERE = pathlib.Path(__file__).resolve().parent
PROJECT = HERE.parents[2]
results = []
DAMAGED = 'The export is damaged, so nothing was imported.'
NOT_OURS = 'This is not a chat export made by this app.'

UNICODE = [
    ('Café ☕ notes', 'Projet Été', 'Réponds en français.\nSois bref.', [
        ('Où est la gare ?', 'Tout droit, puis à gauche.'),
        ('Emoji 👩‍👩‍👧‍👦 🏳️‍🌈 👍🏽 and a flag 🇯🇵', 'Astral 𝒳 𐍈, combining é and ñ, zero-width a​b')]),
    ('שלום عالم', '', '', [('من اليمين إلى اليسار ‮abc‬', 'עברית ועוד'), ('日本語のテキスト', '中文 한국어 ไทย')]),
    ('Quotes "and" \\ slashes', 'Tabs\tand', 'line one\r\nline two\n\n\tindented', [
        ('He said "hi" \\ {"json": [1, 2]} </script>', 'Line 1\nLine 2\r\nLine 3\ttab'),
        ('', ''), ('   leading and trailing spaces   ', '\n\nstarts with blank lines')]),
]


def main(base):
    store_py = PROJECT / 'store.py'
    Store = runpy.run_path(str(store_py))['Store']
    def case(name, fn, known=False):
        os.chdir(tempfile.mkdtemp(prefix='profile-', dir=str(base)))
        os.mkdir('artifacts')
        s = Store()
        try:
            fn(s)
            results.append(('KNOWN' if known else 'PASS', name, ''))
        except AssertionError as e:
            results.append(('FAIL', name, str(e) or 'assertion failed'))
        except Exception as e:
            results.append(('FAIL', name, '%s: %s' % (type(e).__name__, str(e)[:200])))
        finally:
            try:
                s.db.close()
            except Exception:
                pass

    # ---- fixtures -----------------------------------------------------------------------------------------------
    def chat(s, title, project='', instructions='', messages=(), temp=False):
        s.manage(dict(action='new', project=project, temp=temp))
        room = s.current
        s.db.execute('update rooms set title=?,project=?,instructions=? where id=?', (title, project, instructions, room))
        for q, a in messages:
            s.db.execute('update turns set response=? where id=?', (a, s.insert(q)))
        s.db.execute('update rooms set title=? where id=?', (title, room))      # the first message renames a new chat
        s.db.commit()
        return room

    def everything(s):
        """Every chat and message stored, and the counters, as a second reader of history.db sees them after a commit."""
        import sqlite3
        s.db.commit()
        other = sqlite3.connect('history.db')
        try:
            return (other.execute('select * from rooms order by id').fetchall(), other.execute('select * from turns order by id').fetchall(),
                    other.execute("select v from settings where k='current'").fetchall())
        finally:
            other.close()

    def through_a_file(data, ascii_only=False):
        """Write and read the export the way the app does."""
        text = json.dumps(data, indent=1, ensure_ascii=ascii_only)
        pathlib.Path('DENBOX chats.json').write_text(text, encoding='utf-8')
        return json.loads(pathlib.Path('DENBOX chats.json').read_text(encoding='utf-8'))

    def refused(s, data, message=None):
        try:
            s.load(data)
        except ValueError as e:
            assert message is None or str(e) == message, 'refused with %r, expected %r' % (str(e)[:120], message)
            return
        raise AssertionError('the import was accepted')

    def export_of(s, rooms):
        return [dict(c) for c in s.export(rooms)['chats']]

    def three_chats():
        return dict(format='denbox-chats', version=1, chats=[
            dict(title='First', project='', instructions='', messages=[dict(question='q1', answer='a1', files=[])]),
            dict(title='Second', project='', instructions='', messages=[dict(question='q2', answer='a2', files=[]), dict(question='q3', answer='a3', files=[])]),
            dict(title='Third', project='', instructions='', messages=[dict(question='fine', answer='fine', files=[]), dict(question='cut-off emoji \ud83d here', answer='a', files=[])])])

    # ---- problems -----------------------------------------------------------------------------------------------
    def partial_import(s):
        mine = chat(s, 'My own chat', messages=[('hello', 'hi')])
        before = everything(s)
        text = json.dumps(three_chats())                              # valid JSON: the half emoji is written as \\ud83d
        data = json.loads(text)
        try:
            s.load(data)
            raise AssertionError('the import was accepted')
        except ValueError as e:
            said = str(e)
        s.manage(dict(action='draft', id=mine, text=''))              # the next ordinary action saves whatever is pending
        after = everything(s)
        added = [r[1] for r in after[0] if r not in before[0]]
        assert after[0] == before[0] and after[1] == before[1], 'the import was refused (%r) but left %d chat(s) behind: %r, with %d message(s)' % (said[:60], len(added), added, len(after[1]) - len(before[1]))
        assert said == DAMAGED, 'refused with %r' % said

    def failure_while_writing(s):
        mine = chat(s, 'My own chat', messages=[('hello', 'hi')])
        before = everything(s)
        data = three_chats()
        data['chats'][2]['messages'][1]['question'] = 'all three chats are valid'
        prior = s.prefs.get('lastturn')
        real, calls = s.next_turn, []

        def failing():                                                # the third message cannot be written (a full disk, say)
            calls.append(1)
            if len(calls) == 3:
                import sqlite3
                raise sqlite3.OperationalError('synthetic: database or disk is full')
            return real()
        s.next_turn = failing
        try:
            s.load(data)
            raise AssertionError('the import reported success')
        except Exception as e:
            assert 'synthetic' in str(e), repr(e)
        s.next_turn = real
        assert s.prefs.get('lastturn') == prior
        s.manage(dict(action='draft', id=mine, text=''))
        after = everything(s)
        assert after[0] == before[0] and after[1] == before[1], 'the failed import left %d chat(s) and %d message(s) behind' % (len(after[0]) - len(before[0]), len(after[1]) - len(before[1]))
        assert s.load(data) == 3                                      # and the same file imports whole afterwards

    def wrong_types(s):
        chat(s, 'My own chat', messages=[('hello', 'hi')])
        before = everything(s)
        for field, value in (('title', 12345), ('title', ['a', 'list']), ('project', {'name': 'x'}), ('instructions', ['do', 'this']), ('instructions', True)):
            data = dict(format='denbox-chats', version=1, chats=[dict(title='T', project='', instructions='', messages=[dict(question='q', answer='a')])])
            data['chats'][0][field] = value
            try:
                refused(s, data, DAMAGED)
            except AssertionError:
                stored = s.db.execute('select title,project,instructions from rooms order by id desc limit 1').fetchone()
                raise AssertionError('a chat whose %s is %r was imported; stored as %r' % (field, value, stored))
        assert everything(s) == before

    def temporary_by_id(s):
        normal = chat(s, 'Ordinary', messages=[('q', 'a')])
        temp = chat(s, 'Temporary chat', messages=[('a private question', 'a private answer')], temp=True)
        got = export_of(s, [temp])
        assert got == [], 'a temporary chat was exported when asked for by number: %r' % [c['title'] for c in got]
        assert [c['title'] for c in export_of(s, [normal, temp])] == ['Ordinary']
        assert 'private' not in json.dumps(s.export([temp, normal, temp]))

    def unknown_id(s):
        normal = chat(s, 'Ordinary', messages=[('q', 'a')])
        assert [c['title'] for c in export_of(s, [normal, 987654])] == ['Ordinary']
        assert export_of(s, [987654]) == []

    # ---- behaviour to preserve ----------------------------------------------------------------------------------
    def unicode_round_trip(s):
        rooms = [chat(s, t, p, i, m) for t, p, i, m in UNICODE]
        original = export_of(s, rooms)
        assert [(c['title'], c['project'], c['instructions'], [(m['question'], m['answer']) for m in c['messages']]) for c in original] == [(t, p, i, m) for t, p, i, m in UNICODE]
        for ascii_only in (False, True):
            first = s.db.execute('select coalesce(max(id),0) from rooms').fetchone()[0]
            assert s.load(through_a_file(s.export(rooms), ascii_only)) == len(rooms)
            new = [r[0] for r in s.db.execute('select id from rooms where id>? order by id', (first,))]
            assert export_of(s, new) == original, 'the imported chats differ from the exported ones'
        raw = pathlib.Path('DENBOX chats.json').read_bytes()
        assert raw.isascii() and json.loads(raw) == s.export(rooms)

    def duplicate_names(s):
        a = chat(s, 'Shopping', 'Home', 'Be brief.', [('milk?', 'yes')])
        b = chat(s, 'Shopping', 'Home', 'Be brief.', [('eggs?', 'no'), ('bread?', 'yes')])
        c = chat(s, 'Shopping', '', '', [])
        data = through_a_file(s.export([a, b, c]))
        before = everything(s)
        assert s.load(data) == 3 and s.load(data) == 3                # the same file twice
        after = everything(s)
        assert after[0][:len(before[0])] == before[0] and after[1][:len(before[1])] == before[1], 'an existing chat changed'
        new = [r[0] for r in after[0][len(before[0]):]]
        assert len(new) == 6 and len(set(new)) == 6
        assert export_of(s, new) == data['chats'] * 2, 'chats with the same name were merged or mixed up'
        assert [len(s.db.execute('select 1 from turns where room=?', (r,)).fetchall()) for r in new] == [1, 2, 0, 1, 2, 0]

    def default_export(s):
        keep = chat(s, 'Kept', messages=[('q', 'a')])
        archived = chat(s, 'Archived', messages=[('q', 'a')])
        trashed = chat(s, 'Trashed', messages=[('secret in trash', 'a')])
        s.manage(dict(action='archiveMany', ids=[archived]))
        s.manage(dict(action='trash', ids=[trashed]))
        s.manage(dict(action='memoryAdd', text='a remembered note'))
        chat(s, 'Temporary chat', messages=[('a private question', 'a private answer')], temp=True)
        data = s.export()
        titles = [c['title'] for c in data['chats']]
        assert 'Kept' in titles and 'Archived' in titles and 'Trashed' not in titles and 'Temporary chat' not in titles, titles
        text = json.dumps(data)
        assert 'private' not in text and 'secret in trash' not in text and 'remembered note' not in text
        assert data['format'] == 'denbox-chats' and data['version'] == 1

    def malformed(s):
        chat(s, 'My own chat', messages=[('hello', 'hi')])
        before = everything(s)
        good = dict(question='q', answer='a')
        ok = lambda **chat_: dict(format='denbox-chats', version=1, chats=[dict(dict(title='T', messages=[good]), **chat_)])
        bad = [(None, NOT_OURS), ([], NOT_OURS), ('text', NOT_OURS), ({}, NOT_OURS), (dict(format='other', chats=[]), NOT_OURS),
               (dict(format='denbox-chats'), NOT_OURS), (dict(format='denbox-chats', chats={}), NOT_OURS), (dict(format='denbox-chats', chats='x'), NOT_OURS),
               (dict(format='denbox-chats', chats=[None]), DAMAGED), (dict(format='denbox-chats', chats=['a chat']), DAMAGED), (dict(format='denbox-chats', chats=[[]]), DAMAGED),
               (ok(messages=None), DAMAGED), (ok(messages={}), DAMAGED), (ok(messages=['m']), DAMAGED), (ok(messages=[None]), DAMAGED),
               (ok(messages=[dict(question='q')]), DAMAGED), (ok(messages=[dict(answer='a')]), DAMAGED), (ok(messages=[dict(question=1, answer='a')]), DAMAGED),
               (ok(messages=[dict(question='q', answer=None)]), DAMAGED), (ok(messages=[good, dict(question='q', answer=['a'])]), DAMAGED),
               (dict(format='denbox-chats', chats=[ok()['chats'][0], dict(title='second is bad', messages=[dict(question=[], answer='a')])]), DAMAGED)]
        for i, (data, message) in enumerate(bad):
            try:
                refused(s, data, message)
            except AssertionError as e:
                raise AssertionError('malformed file %d (%r): %s' % (i, json.dumps(data)[:80], e))
            assert everything(s) == before, 'malformed file %d changed the stored chats' % i
        assert s.load(ok()) == 1 and s.load(dict(format='denbox-chats', chats=[dict(messages=[])])) == 1      # the smallest valid files still import

    def import_is_additive(s):
        mine = chat(s, 'My own chat', 'P', 'I', [('hello', 'hi')])
        s.manage(dict(action='draft', id=mine, text='my draft'))
        before = everything(s)
        top = s.db.execute('select max(id) from turns').fetchone()[0]
        n = s.load(dict(format='denbox-chats', version=1, chats=[dict(title='In', project='Work', instructions='Be kind.', messages=[
            dict(question='q1', answer='a1', files=['Harbor-1.png']), dict(question='q2', answer='a2', files=[])])]))
        after = everything(s)
        assert n == 1 and after[0][:len(before[0])] == before[0] and after[1][:len(before[1])] == before[1] and after[2] == before[2], 'an existing chat or the open chat changed'
        room = after[0][-1][0]
        flags = s.db.execute('select temp,trashed,archive,pin,fav,draft from rooms where id=?', (room,)).fetchone()
        assert flags == (0, 0, 0, 0, 0, ''), flags
        rows = s.db.execute('select id,question,response,files,slot,active from turns where room=? order by slot', (room,)).fetchall()
        assert rows == [(top + 1, 'q1', 'a1', '[]', top + 1, 1), (top + 2, 'q2', 'a2', '[]', top + 2, 1)], rows
        assert s.current == mine and s.insert('next') == top + 3

    def survives_restart(s):
        rooms = [chat(s, t, p, i, m) for t, p, i, m in UNICODE]
        original = export_of(s, rooms)
        first = s.db.execute('select max(id) from rooms').fetchone()[0]
        s.load(through_a_file(s.export(rooms)))
        s.db.close()
        s2 = Store()
        try:
            new = [r[0] for r in s2.db.execute('select id from rooms where id>? order by id', (first,))]
            assert [dict(c) for c in s2.export(new)['chats']] == original and [dict(c) for c in s2.export(rooms)['chats']] == original
        finally:
            s2.db.close()

    def limits(s):
        s.load(dict(format='denbox-chats', chats=[dict(title='T' * 100, project='P' * 100, instructions='I' * 3000, messages=[dict(question='Q' * 20000, answer='A' * 200000)]), dict(title='', messages=[])]))
        rows = s.db.execute('select title,project,instructions from rooms order by id desc limit 2').fetchall()
        assert rows[0] == ('Imported chat', '', '') and [len(v) for v in rows[1]] == [64, 64, 1800], rows
        q, a = s.db.execute('select question,response from turns order by id desc limit 1').fetchone()
        assert (len(q), len(a)) == (20000, 200000)
        assert s.load(dict(format='denbox-chats', chats=[])) == 0

    # ---- metadata and export boundaries ---------------------------------------------------------------------------------------
    def metadata_roundtrip(s):
        room = chat(s, 'Rich chat', messages=[('first', 'one'), ('second', 'two, first try')])
        last = s.rows()[-1][0]
        i = s.insert('second', s.replacing(last))
        attached = [dict(file='Harbor-%d.txt' % i, name='note.txt', kind='text', label='Text', size=4, sha256='0' * 64)]
        s.db.execute("update turns set response='two, second try',files=?,attached=?,stats=?,kind='import',extract='x' where id=?", (json.dumps(['Harbor-%d.txt' % i]), json.dumps(attached), '{"tokens": 3}', i))
        s.db.execute("update rooms set pin=1,fav=1,archive=1,draft='half a message' where id=?", (room,))
        s.db.commit()
        exported = s.export([room])
        assert exported['chats'][0]['messages'][1] == dict(question='second', answer='two, second try', files=['Harbor-%d.txt' % i])
        assert sorted(exported['chats'][0]) == ['archive', 'fav', 'instructions', 'known', 'messages', 'pin', 'project', 'title']
        s.load(through_a_file(exported))
        new = s.db.execute('select max(id) from rooms').fetchone()[0]
        assert s.db.execute('select pin,fav,archive,draft from rooms where id=?', (new,)).fetchone() == (1, 1, 1, '')
        assert s.db.execute('select files,attached,stats,kind,extract from turns where room=? order by id desc limit 1', (new,)).fetchone() == ('[]', '[]', '', '', '')
        assert s.db.execute('select count(*) from turns where room=?', (new,)).fetchone()[0] == 2 and s.db.execute('select count(*) from turns where room=?', (room,)).fetchone()[0] == 3

    def invalid_metadata(s):
        before = everything(s)
        for v, extra in [(99, {}), (True, {}), (1, {'pin':1}), (1, {'parentIndex':0}), (1, {'parentIndex':-1})]:
            try:
                s.load(dict(format='denbox-chats', version=v, chats=[dict(messages=[], **extra)]))
                raise AssertionError('bad metadata accepted')
            except ValueError:
                assert everything(s) == before

    def branch_links(s):
        parent = chat(s, 'Source', messages=[('q', 'a')])
        s.manage(dict(action='branch', id=s.rows()[0][0]))
        child = s.current
        assert 'parentIndex' not in s.export([child])['chats'][0]
        assert s.export([])['chats'] == []
        assert s.load(through_a_file(s.export([child, parent]))) == 2
        last = s.db.execute('select max(id) from rooms').fetchone()[0]
        assert s.manage(dict(action='select', id=last))['parent'] == last - 1
        assert last - 1 != parent

    def transcript(s):
        room = chat(s, '<script>', instructions='private instruction', messages=[('🌊 <img src="x">', 'line 1\nline 2 & שלום')])
        data = s.transcript(room, html=True)
        assert '<script>' not in data and '<img' not in data and 'private instruction' not in data
        assert '&lt;img' in data and '🌊' in data and 'line 2 &amp; שלום' in data
        assert s.transcript(room).startswith('## 🌊')
        folder = pathlib.Path('artifacts')
        target = folder/'test.html'
        s.save_export(target, data)
        try:
            s.save_export(target, '\ud800')
            raise AssertionError('bad unicode accepted')
        except UnicodeEncodeError:
            assert list(folder.iterdir()) == [target] and target.read_text() == data

    case('HTML escaping and atomic save recovery', transcript)
    case('Branch links remapped within the imported set', branch_links)

    def known_case_project(s):
        s.load(dict(format='denbox-chats', chats=[dict(title='Smith', project='Case: Smith', messages=[])]))
        assert s.db.execute('select project from rooms order by id desc limit 1').fetchone() == ('Case: Smith',)

    case('D1 one message holds half an emoji (valid JSON, cannot be stored): the import is refused as damaged and leaves nothing behind', partial_import)
    case('D5 writing fails part-way through a valid file: nothing of it is left behind, and it imports whole afterwards', failure_while_writing)
    case('D2 a title, project or instructions that is not text: refused as damaged, nothing written', wrong_types)
    case('D3 a temporary chat asked for by its number: not exported, alone or among others', temporary_by_id)
    case('D4 a chat number that does not exist: skipped, the others are exported', unknown_id)
    case('P1 Unicode round trip (accents, emoji sequences, right-to-left, CJK, combining marks, quotes, line ends, empty text) through a file, plain and ASCII-escaped: identical', unicode_round_trip)
    case('P2 duplicate names: three chats called the same, imported twice: six separate new chats, each with its own messages, originals untouched', duplicate_names)
    case('P3 Export all: archived chats included; trashed and temporary chats and remembered notes left out', default_export)
    case('P4 twenty-one malformed files: each refused with the right message and nothing written; the smallest valid files still import', malformed)
    case('P5 import adds ordinary chats with new message numbers in order, leaves existing chats, drafts and the open chat alone', import_is_additive)
    case('P6 imported chats are still there, identical, after closing and reopening', survives_restart)
    case('P7 limits: over-long title, project and instructions are cut to the app\'s own limits; long messages are kept whole; an empty title gets a name; an empty file imports nothing', limits)
    case('Round trip keeps flags but excludes drafts, file content and alternative versions', metadata_roundtrip)
    case('Invalid metadata or future versions leave the database unchanged', invalid_metadata)
    case('K3 an imported chat whose project starts with "Case: " becomes a legal-case chat', known_case_project, known=True)

    failed = [r for r in results if r[0] == 'FAIL']
    counted = [r for r in results if r[0] != 'KNOWN']
    for kind, name, why in results:
        print('%-5s %s%s' % (kind, name, '' if not why else '\n      ' + why[:400]))
    print('\n%s: %d passed, %d failed, %d total; known and unchanged: %d' % ('store', len(counted) - len(failed), len(failed), len(counted), len(results) - len(counted)))
    return 1 if failed else 0


if __name__ == '__main__':
    start = os.getcwd()
    with tempfile.TemporaryDirectory(prefix='chat10a-') as temp:
        try:
            code = main(pathlib.Path(temp).resolve())
        finally:
            os.chdir(start)
    sys.exit(code)

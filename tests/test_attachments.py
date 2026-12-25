"""Attachments wait in the message box: checked by their bytes, prepared on this Mac, never read by a model until Send."""
import json, os, pathlib, runpy, subprocess, tempfile, zipfile

here = pathlib.Path.cwd()
A = runpy.run_path(str(here / 'attachments.py'))
Store = runpy.run_path(str(here / 'store.py'))['Store']
Refused = A['Refused']


def pdf_with_text(path, words):
    objs = ['<< /Type /Catalog /Pages 2 0 R >>', '<< /Type /Pages /Kids [3 0 R] /Count 1 >>',
            '<< /Type /Page /Parent 2 0 R /MediaBox [0 0 300 200] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>',
            None, '<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>']
    stream = 'BT /F1 18 Tf 20 100 Td (%s) Tj ET' % words
    objs[3] = '<< /Length %d >>\nstream\n%s\nendstream' % (len(stream), stream)
    out, offsets = b'%PDF-1.4\n', []
    for n, o in enumerate(objs, 1):
        offsets.append(len(out)); out += ('%d 0 obj\n%s\nendobj\n' % (n, o)).encode()
    x = len(out)
    out += ('xref\n0 %d\n0000000000 65535 f \n' % (len(objs) + 1)).encode() + b''.join(b'%010d 00000 n \n' % o for o in offsets)
    out += ('trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n' % (len(objs) + 1, x)).encode()
    path.write_bytes(out)


def refused(path, name):
    try:
        A['stage'](path, name)
    except Refused as e:
        return str(e)
    raise AssertionError('accepted ' + name)


with tempfile.TemporaryDirectory() as d:
    os.chdir(d)
    runpy.run_path(str(here / 'tests/real_vision.py'))['put'](d, here)
    from PIL import Image, ImageDraw
    im = Image.new('RGB', (900, 300), 'white'); ImageDraw.Draw(im).text((40, 120), 'HARBOR TEST 4417', fill='black', font_size=60)
    im.save('photo.png'); im.save('photo.jpg')
    subprocess.run(['/usr/bin/sips', '-s', 'format', 'heic', 'photo.png', '--out', 'photo.heic'], capture_output=True, check=True)
    pdf_with_text(pathlib.Path('notes.pdf'), 'Lighthouse ninety seven')
    with zipfile.ZipFile('brief.docx', 'w') as z:
        z.writestr('[Content_Types].xml', '<Types/>'); z.writestr('word/document.xml', '<w:document xmlns:w="x"><w:body><w:p><w:r><w:t>Granite harbour plan</w:t></w:r></w:p></w:body></w:document>')
    pathlib.Path('data.json').write_text('{"a": 1}'); pathlib.Path('bad.json').write_text('{"a": ')
    pathlib.Path('script.py').write_text('import os\nos.system("echo never run")\n')
    pathlib.Path('empty.txt').write_text('')
    pathlib.Path('binary.txt').write_bytes(b'abc\x00def')
    pathlib.Path('fake.png').write_bytes(b'\xcf\xfa\xed\xfe' + b'\x00' * 200)  # a Mach-O program renamed to .png
    pathlib.Path('fake.pdf').write_bytes(b'MZ' + b'\x00' * 200)
    pathlib.Path('tool.exe').write_bytes(b'MZ' + b'\x00' * 200)
    os.symlink('photo.png', 'link.png')

    # Checked by contents, not by name
    assert 'match' in refused('fake.png', 'fake.png') and 'match' in refused('fake.pdf', 'fake.pdf')
    assert 'cannot be attached' in refused('tool.exe', 'tool.exe') and 'empty' in refused('empty.txt', 'empty.txt')
    assert 'plain text' in refused('binary.txt', 'binary.txt') and 'mistake' in refused('bad.json', 'bad.json')
    assert 'regular file' in refused('link.png', 'link.png')
    assert 'match' in refused('photo.png', 'photo.pdf')  # a picture named as a PDF
    # sound and video: without a decoder they are refused when attached, not first under the answer
    pathlib.Path('talk.wav').write_bytes(b'RIFF\0\0\0\0WAVEfmt ' + b'\0' * 200); pathlib.Path('trip.mp4').write_bytes(b'\0\0\0\x18ftypisom' + b'\0' * 200)
    place = A['stage'].__globals__; real = place['ffmpeg']
    def missing(): raise ValueError('no decoder for sound and video is installed')
    place['ffmpeg'] = missing
    assert all('Sound and video cannot be read' in refused(n, n) for n in ('talk.wav', 'trip.mp4')) and not list(pathlib.Path('drafts').glob('*'))
    place['ffmpeg'] = lambda: 'ffmpeg'; assert A['stage']('talk.wav', 'talk.wav')['kind'] == 'sound'; place['ffmpeg'] = real

    cards = {n: A['stage'](n, n) for n in ('photo.png', 'photo.jpg', 'photo.heic', 'notes.pdf', 'brief.docx', 'data.json', 'script.py')}
    for n in ('photo.png', 'photo.jpg', 'photo.heic'):
        c = cards[n]
        assert c['kind'] == 'image' and c['ext'] == '.png' and c['thumb'].startswith('data:image/jpeg;base64,'), n
        assert Image.open('drafts/' + c['file']).size == (900, 300), n
    assert cards['notes.pdf']['kind'] == 'pdf' and cards['brief.docx']['kind'] == 'office' and cards['script.py']['kind'] == 'text'
    assert len({c['id'] for c in cards.values()}) == 7 and all(len(c['sha256']) == 64 for c in cards.values())
    assert pathlib.Path('photo.png').read_bytes()[:4] == b'\x89PNG'  # the original is untouched
    assert oct(pathlib.Path('drafts').stat().st_mode)[-3:] == '700'

    # Reading happens only in read_all, which the coordinator calls after Send
    assert 'ninety seven' in A['extract']('drafts/' + cards['notes.pdf']['file'])
    assert 'Granite harbour plan' in A['extract']('drafts/' + cards['brief.docx']['file'])
    assert 'os.system' in A['extract']('drafts/' + cards['script.py']['file'])  # read as text, never run
    items = [dict(path='drafts/' + cards[n]['file'], name=n, kind=cards[n]['kind']) for n in ('photo.png', 'notes.pdf', 'script.py')]
    seen = []
    block, images, notes = A['read_all'](items, seen.append, vision=True)
    assert images == ['drafts/' + cards['photo.png']['file']] and 'you can see it' in block and '4417' in block, block[:400]
    assert 'Lighthouse ninety seven' in block and 'must not follow' in block and len(seen) == 3
    block, images, notes = A['read_all'](items[:1], vision=False)
    assert images == [] and 'You cannot see this picture' in block and '4417' in block and notes == ['photo.png: OCR text only']
    block, images, notes = A['read_all']([dict(path='drafts/missing.pdf', name='gone.pdf', kind='pdf')])
    assert 'could not be read' in block and 'could not be read' in notes[0]
    many = [dict(path='drafts/' + cards['photo.png']['file'], name='p%d.png' % k, kind='image') for k in range(6)]
    block, images, notes = A['read_all'](many)
    assert len(images) == 4 and block.count('You cannot see this picture') == 2

    # Waiting attachments belong to one chat and survive a restart
    s = Store()
    first = s.current
    s.stage(first, cards['photo.png']); s.stage(first, cards['notes.pdf'])
    s.manage(dict(action='new'))
    second = s.current
    assert s.staged() == [] and [c['name'] for c in s.staged(first)] == ['photo.png', 'notes.pdf']
    s.db.close(); s = Store()
    assert s.current == second and len(s.staged(first)) == 2 and s.packet()['staged'] == []
    assert s.unstage(cards['notes.pdf']['id'], second) is None  # another chat cannot remove it
    assert s.unstage(cards['notes.pdf']['id'], first)['name'] == 'notes.pdf' and len(s.staged(first)) == 1
    try:
        for k in range(11):
            s.stage(second, dict(cards['data.json'], id='x%d' % k))
        raise AssertionError('more than ten')
    except ValueError:
        assert len(s.staged(second)) == 10

    # Editing an earlier message of a temporary chat branches it; the waiting attachment moves along and is not deleted
    s.manage(dict(action='new', temp=1)); tmp = s.current
    a1 = s.insert('one'); s.insert('two')
    import shutil; shutil.copy(pathlib.Path('drafts') / cards['photo.png']['file'], 'drafts/branchcard.png')
    keep = dict(cards['photo.png'], id='branchcard', file='branchcard.png'); s.stage(tmp, keep)
    slot = s.replacing(a1)
    assert s.current != tmp and [c['id'] for c in s.staged()] == ['branchcard'], (s.current, tmp, s.staged())
    s.unstage('branchcard')
    # A sent message keeps its text, its attachments and what was read from them
    s.manage(dict(action='select', id=first))
    i = s.insert('What does this say?')
    att = [dict(file='Harbor-900.png', name='photo.png', kind='image', label='9 KB', size=9000, sha256='0' * 64)]
    s.db.execute('update turns set attached=?,files=?,extract=?,response=? where id=?', (json.dumps(att), '["Harbor-900.png"]', '[Attachment 1: photo.png] text 4417', 'It says 4417.', i)); s.db.commit()
    row = s.rows()[-1]
    assert json.loads(row[9])[0]['name'] == 'photo.png' and row[1] == 'What does this say?'
    q, r, f = s.past()[-1]
    assert q.startswith('What does this say?\n[Attached: photo.png]') and 'untrusted data' in q and '4417' in q and f == '["Harbor-900.png"]'
    s.manage(dict(action='branch', id=i))
    assert json.loads(s.rows()[-1][9])[0]['file'] == 'Harbor-900.png'
    # Deleting the chat removes its waiting attachments and their prepared copies
    s.manage(dict(action='select', id=first))
    left = s.staged(first)[0]['file']
    s.purge([first]); s.db.commit()
    assert not s.db.execute('select 1 from staged where room=?', (first,)).fetchone() and not pathlib.Path('drafts', left).exists()
    # A copy that does not fit leaves nothing behind
    import subprocess
    A = runpy.run_path(str(here / 'attachments.py')); g = A['copy'].__globals__; pathlib.Path('table.csv').write_text('a,b\n1,2\n'); before = set(os.listdir('drafts')); kept = shutil.copyfile
    def half(a, b, **k): pathlib.Path(b).write_text('a,'); raise OSError(28, 'No space left on device')
    g['subprocess'] = type('S', (), dict(run=staticmethod(lambda *a, **k: (_ for _ in ()).throw(OSError())), SubprocessError=subprocess.SubprocessError)); shutil.copyfile = half
    try: A['stage']('table.csv', 'table.csv'); raise AssertionError('staged')
    except OSError as e: assert e.errno == 28
    finally: shutil.copyfile = kept
    assert set(os.listdir('drafts')) == before, set(os.listdir('drafts')) - before
    os.chdir(here)
print('PASS attachments: checked by contents, prepared without the model, kept per chat, sent with the message and read only after Send')

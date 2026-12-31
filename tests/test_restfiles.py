"""The files of “Do the rest” on a real disk: copies, index, changes, Undo, crashes at every step. An original must never change, and nobody's file is ever replaced."""
import csv, hashlib, io, os, pathlib, runpy, sys, tempfile, types
ROOT = pathlib.Path(__file__).resolve().parent.parent
F = types.SimpleNamespace(**runpy.run_path(str(ROOT / 'rest_files.py'))); G = F.shift.__globals__; Refused = G['Refused']
class Crash(BaseException): pass
def refused(f, *a, **k):
    try: f(*a, **k)
    except Refused as e: return str(e)
    raise AssertionError('not refused')
top = tempfile.TemporaryDirectory(); base = pathlib.Path(top.name).resolve(); count = [0]
def setup(n=4, folder=None):
    count[0] += 1; d = base / ('t%d' % count[0]); d.mkdir(); src = d / 'in'; src.mkdir()
    for i in range(n): (src / ('scan%d.pdf' % i)).write_bytes(b'%PDF-' + bytes([65 + i]) * (2000 + i))
    r = F.Record(d / 'records'); r.v['sources'] = {str(i): F.seen(src / ('scan%d.pdf' % i)) for i in range(n)}; r.v['dest'] = F.place(list(r.v['sources'].values()), folder); return d, src, r
def rows(r): return lambda out: [dict(source=s['name'], result='copied' if i in r.v['now'] else 'held', name=r.v['now'].get(i, {}).get('name'), why='', values={}, sha=s['sha']) for i, s in r.v['sources'].items()]
tree = lambda p: {str(x.relative_to(p)): x.read_bytes() for x in sorted(pathlib.Path(p).rglob('*')) if x.is_file()}
own = lambda p: {x.name: x.read_bytes() for x in sorted(p.iterdir()) if x.is_file()}   # the originals; the new folder is among them
def index(r): return list(csv.reader(io.StringIO((pathlib.Path(r.v['dest']) / r.v['index']['name']).read_text(encoding='utf-8-sig'))))

d, src, r = setup(); before = own(src); one = {'0': 'Maple.pdf', '1': 'Cedar.pdf', '2': 'Birch.pdf'}; got = F.shift(r, one, rows(r)); out = pathlib.Path(r.v['dest'])
assert got['state'] == 'done' and {x['state'] for x in got['items'].values()} == {'made'} and sorted(F.listing(out)) == ['Birch.pdf', 'Cedar.pdf', 'Index.csv', 'Maple.pdf'] and own(src) == before and out.name == 'Named copies'
assert (out / 'Cedar.pdf').read_bytes() == before['scan1.pdf'] and len(index(r)) == 5 and index(r)[2][:3] == ['scan1.pdf', 'copied', 'Cedar.pdf'] and index(r)[4][1] == 'held' and not list(out.glob('.denbox*'))
assert F.checked(r) == ({'0': 'same', '1': 'same', '2': 'same'}, 'same') and F.Record(d / 'records', r.id).v == r.v and oct((d / 'records' / (r.id + '.json')).stat().st_mode)[-3:] == '600'
# A change after the run: only what differs is touched. Two files that swap their names too
ino = (out / 'Maple.pdf').stat().st_ino; two = {'0': 'Maple.pdf', '1': 'Birch.pdf', '2': 'Cedar.pdf', '3': 'Oak.pdf'}; got = F.shift(r, two, rows(r))
assert got['state'] == 'done' and got['items']['0']['state'] == 'kept' and (out / 'Maple.pdf').stat().st_ino == ino and (out / 'Birch.pdf').read_bytes() == before['scan1.pdf'] and (out / 'Cedar.pdf').read_bytes() == before['scan2.pdf'] and index(r)[4][2] == 'Oak.pdf'
F.shift(r, one, rows(r)); assert sorted(F.listing(out)) == ['Birch.pdf', 'Cedar.pdf', 'Index.csv', 'Maple.pdf'] and (out / 'Cedar.pdf').read_bytes() == before['scan1.pdf'], 'one version back'
# Undo leaves what somebody changed, and what somebody added
(out / 'Cedar.pdf').write_bytes(b'my own notes'); (out / 'mine.txt').write_text('x'); got = F.shift(r, {}); assert got['state'] == 'partial' and got['items']['1']['state'] == 'edited' and tree(out) == {'Cedar.pdf': b'my own notes', 'mine.txt': b'x'} and own(src) == before, got
assert F.rescue(r, '1') == 'Cedar (as approved).pdf' and (out / 'Cedar (as approved).pdf').read_bytes() == before['scan1.pdf'] and (out / 'Cedar.pdf').read_bytes() == b'my own notes'
d, src, r = setup(); F.shift(r, one, rows(r)); assert F.shift(r, {})['state'] == 'done' and not pathlib.Path(r.v['dest']).exists(), 'the new folder goes when it is empty'
print('ok copies, a change, one version back, undo')

# Files that are there already
d, src, r = setup(); out = d / 'out'; out.mkdir(); (out / 'cedar.PDF').write_bytes(b'yours'); (out / 'Index.csv').write_bytes(b'yours too'); r.v['dest'] = str(out); got = F.shift(r, one, rows(r))
same = os.path.exists(out / 'CEDAR.pdf')   # a disk that takes large and small letters for the same
assert (out / 'cedar.PDF').read_bytes() == b'yours' and (out / 'Index.csv').read_bytes() == b'yours too' and r.v['index']['name'] == 'Index (2).csv'
if same: assert got['state'] == 'partial' and got['items']['1']['state'] == 'taken' and '1' not in r.v['now'] and index(r)[2][1] == 'held', 'partly done is said'
F.shift(r, {}); assert tree(out) == {'cedar.PDF': b'yours', 'Index.csv': b'yours too'}
# An index that somebody changed stays
d, src, r = setup(); F.shift(r, one, rows(r)); out = pathlib.Path(r.v['dest']); (out / 'Index.csv').write_bytes(b'my remarks'); got = F.shift(r, two, rows(r)); assert (out / 'Index.csv').read_bytes() == b'my remarks' and r.v['index']['name'] == 'Index (2).csv' and got['state'] == 'partial'
# An original that changed after the approval is not copied
d, src, r = setup(); (src / 'scan1.pdf').write_bytes(b'other'); (src / 'scan2.pdf').unlink(); got = F.shift(r, one, rows(r)); assert got['state'] == 'partial' and [got['items'][i]['state'] for i in '012'] == ['made', 'changed', 'changed'] and [x[1] for x in index(r)[1:]] == ['copied', 'held', 'held', 'held']
# A copy whose original is gone is not lost by a change that cannot be made
d, src, r = setup(); F.shift(r, one, rows(r)); (src / 'scan1.pdf').unlink(); got = F.shift(r, dict(one, **{'1': 'Other.pdf'}), rows(r)); assert (pathlib.Path(r.v['dest']) / 'Cedar.pdf').exists() and got['items']['1']['state'] == 'changed'
print('ok nothing is replaced')

# A crash at every step, then the same call again: every file once, nothing left over
steps = set()
for first, then in ((None, one), (one, two), (two, {}), (one, {'0': 'Cedar.pdf', '1': 'Maple.pdf'})):
    k = 0
    while True:
        d, src, r = setup(); before = own(src)
        if first: F.shift(r, first, rows(r))
        n = [0]
        def boom(at):
            steps.add(at); n[0] += 1
            if n[0] == k + 1: raise Crash(at)
        try: F.shift(r, then, rows(r) if then else None, _crash=boom); break
        except Crash: pass
        r = F.Record(d / 'records', r.id); assert r.v['moving'] and own(src) == before; got = F.shift(r, then, rows(r) if then else None); out = pathlib.Path(r.v['dest'])
        assert got['state'] == 'done' and r.v['moving'] is None, (first, then, k, got)
        assert {k_: v for k_, v in tree(out).items() if k_ != 'Index.csv'} == {name: before['scan%s.pdf' % i] for i, name in then.items()} and F.listing(out) == ([*sorted([*then.values(), 'Index.csv'])] if then else []), (first, then, k, F.listing(out))
        assert not out.exists() or not list(out.glob('.denbox*')); k += 1
    assert k > 5
assert steps == {'noted', 'copied', 'taken', 'placing', 'put', 'index'}, steps
# A crash, and somebody writes a file of that name before the next try
d, src, r = setup()
def boom(at):
    if at == 'placing': raise Crash
try: F.shift(r, one, rows(r), _crash=boom)
except Crash: pass
out = pathlib.Path(r.v['dest']); (out / 'Maple.pdf').write_bytes(b'yours'); r = F.Record(d / 'records', r.id); got = F.shift(r, one, rows(r)); assert got['items']['0']['state'] == 'taken' and (out / 'Maple.pdf').read_bytes() == b'yours' and '0' not in r.v['now']
print('ok a crash at any step')

# Stop in the middle: what is there is said, and the same call finishes it
d, src, r = setup(); n = [0]
def stop(): n[0] += 1; return n[0] > 4
got = F.shift(r, one, rows(r), stop=stop); made = [i for i, x in got['items'].items() if x['state'] == 'made']; assert got['state'] == 'stopped' and 0 < len(made) < 3 and r.v['moving'] and sum(x[1] == 'copied' for x in index(r)[1:]) == len(made); assert F.shift(r, one, rows(r))['state'] == 'done' and len(r.v['now']) == 3
# Names that lead elsewhere, links, a folder that is a link, two equal names
d, src, r = setup()
for bad in ('../x.pdf', 'a/b.pdf', '..', '', 'a\\b.pdf'): refused(F.shift, r, {'0': bad})
assert 'same name' in refused(F.shift, r, {'0': 'A.pdf', '1': 'a.pdf'}) and not pathlib.Path(r.v['dest']).exists()
os.symlink(src / 'scan0.pdf', d / 'link.pdf'); assert 'link' in refused(F.seen, d / 'link.pdf'); refused(F.seen, src); os.mkfifo(d / 'pipe'); refused(F.seen, d / 'pipe')
(d / 'real').mkdir(); os.symlink(d / 'real', d / 'way'); r.v['dest'] = str(d / 'way'); refused(F.shift, r, one)
r.v['dest'] = str(d / 'none' / 'deep'); assert 'not there' in refused(F.shift, r, one)
# A disk without hard links, one that is full, a folder that allows nothing
d, src, r = setup(); real = os.link; os.link = lambda *a, **k: (_ for _ in ()).throw(OSError(45, 'no'))
try: assert F.shift(r, one, rows(r))['state'] == 'done' and F.shift(r, two, rows(r))['state'] == 'done' and len(tree(r.v['dest'])) == 5
finally: os.link = real
d, src, r = setup(); real = G['shutil'].disk_usage; G['shutil'].disk_usage = lambda p: types.SimpleNamespace(free=10)
try: assert 'free space' in refused(F.shift, r, one)
finally: G['shutil'].disk_usage = real
# Values that a spreadsheet would run, and the mark of a download
assert F.cell('=HYPERLINK("x")')[0] == "'" and F.cell('-12.50') == '-12.50' and F.cell('@x')[0] == "'" and F.cell('a\nb') == 'a b'
if sys.platform == 'darwin':
    import subprocess
    d, src, r = setup(); subprocess.run(['/usr/bin/xattr', '-w', 'com.apple.quarantine', '0081;0;Test;', str(src / 'scan0.pdf')], check=True); F.shift(r, one, rows(r))
    assert subprocess.run(['/usr/bin/xattr', '-p', 'com.apple.quarantine', r.v['dest'] + '/Maple.pdf'], capture_output=True, text=True).stdout.startswith('0081'), 'the copy of a download is still marked as one'
(d / 'records' / '20260101-000000-abcdef.json').write_text('{'); assert [x.id for x in F.records(d / 'records')] == [r.id]; refused(F.Record, d / 'records', '../x')
print('ok stop, names, links and disks')
# As on Windows: a program that shows a file holds it. It stays, the rest is done, and the batch can be finished or undone later
d, src, r = setup(); F.shift(r, one, rows(r)); out = pathlib.Path(r.v['dest']); G['WINDOWS'] = True; real, open_ = os.rename, {'Cedar.pdf', 'Index.csv'}; before = own(src)
def rename(a, b):
    if pathlib.Path(a).name in open_: raise PermissionError(13, 'used by another process')
    real(a, b)
os.rename = rename
try:
    got = F.shift(r, {}); assert got['held'] and got['state'] == 'partial' and got['items']['1']['state'] == 'held' and 'open in another program' in got['items']['1']['why'] and sorted(F.listing(out)) == ['Cedar.pdf', 'Index.csv'] and r.v['moving'] and r.v['index'] and set(r.v['now']) == {'1'}
    got = F.shift(r, {'1': 'Oak.pdf'}, rows(r)); assert got['held'] and sorted(F.listing(out)) == ['Cedar.pdf', 'Index.csv'] and r.v['now']['1']['name'] == 'Cedar.pdf', 'a name that cannot change yet is not made twice'
    open_.clear(); got = F.shift(r, {'1': 'Oak.pdf'}, rows(r)); assert not got['held'] and got['state'] == 'done' and sorted(F.listing(out)) == ['Index.csv', 'Oak.pdf'] and not r.v['moving'] and len(index(r)) == 5
    got = F.shift(r, {}); assert got['state'] == 'done' and not out.exists() and own(src) == before
    r.v['dest'] = str(d / ('p' * 120)); n = 262 - len(r.v['dest']); assert 5 < n < 250, n; got = F.shift(r, {'0': 'n' * n + '.pdf', '1': 'Short.pdf'}, rows(r)); assert got['items']['0']['state'] == 'failed' and 'too long for Windows' in got['items']['0']['why'] and got['items']['1']['state'] == 'made', got
    (src / 'scan2.pdf:Zone.Identifier').write_bytes(b'[ZoneTransfer]\r\nZoneId=3'); x = pathlib.Path(r.v['dest']) / 'x.pdf'; F._copy(src / 'scan2.pdf', x, r.v['sources']['2']['sha']); assert pathlib.Path(str(x) + ':Zone.Identifier').read_bytes().endswith(b'ZoneId=3'), 'the mark of a download goes along (played: here it is a file of its own)'
finally: os.rename = real; G['WINDOWS'] = False
print('ok a file that another program holds')
# the window asks what is there while another thread takes copies away: the list may change in the middle of the look
many = {str(k): dict(name='%d.pdf' % k, sha='') for k in range(40)}; look = type('Rec', (), dict(v=dict(dest=str(top.name), now=many, index=None)))(); real_exists = os.path.lexists
def gone(p): many.pop(next(iter(many)), None); return real_exists(p)
os.path.lexists = gone
try: assert len(F.checked(look)[0]) == 40
finally: os.path.lexists = real_exists
print('ok what is there can be asked while copies go away')
top.cleanup(); print('PASS')

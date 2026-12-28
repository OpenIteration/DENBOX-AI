"""Comparing models and making pages: versions of one answer for side by side, choosing a version, the model given to one
request (q4run, qwen.active), and keeping only the page a model writes. Made-up data; no model is loaded."""
import json, os, pathlib, runpy, subprocess, tempfile
source = pathlib.Path.cwd()
Store = runpy.run_path('store.py')['Store']
page_only = runpy.run_path('textfile.py')['page_only']

# Only the page: text around it is dropped; nothing is invented when there is no complete page.
page = '<!DOCTYPE html><html><body><canvas></canvas><script>go()</script></body></html>'
assert page_only('Here it is:\n```html\n' + page + '\n```\n\n**How to play:** arrows') == page
assert page_only('<html><body>a</body></html>\n</html> trailing') == '<html><body>a</body></html>\n</html>'   # up to the last </html>
assert page_only('no page here') == 'no page here' and page_only('<html><body>cut off') == '<html><body>cut off'

# What a made page may hold: drawings and ordinary names pass; a frame, a form, a web address or a jump elsewhere does not.
T = runpy.run_path('textfile.py')
for fine in ('<svg xmlns="http://www.w3.org/2000/svg"></svg>', 'document.createElementNS("http://www.w3.org/2000/svg", "path")', 'const allocation = income * 0.3;', 'let ballLocation = 3; if (location == 2) {}', '<format>x</format>', 'cache.prefetch(1); window.openModal()'):
    assert not T['reaches_out']('<html><body>%s</body></html>' % fine), fine
for bad in ('<iframe src=x>', '<form action=x>', '<link rel=stylesheet>', '<object>', 'window.open("x")', 'location = "x"', 'window.location.href="x"', 'fetch("x")', '<img src="https://example.com/a.png">', 'src="http://www.w3.org/other"', 'src="http://www.w3.org.example.net/2000/svg"', '<meta http-equiv=refresh content=0>'):
    assert T['reaches_out']('<html><body>%s</body></html>' % bad), bad
# The policy stands behind the doctype, so the page is read in standards mode.
for page in ('<!DOCTYPE html><html></html>', '<!-- a game --><!doctype html>\n<html></html>', '<html></html>'):
    made = T['with_policy'](page, '<meta charset=utf-8>'); assert made.startswith('<!doctype html><meta charset=utf-8>') and made.lower().count('<!doctype') == 1 and made.endswith('<html></html>'), made
import time
at = time.monotonic(); T['with_policy']('<!-- a -->     ' * 3000 + '<html></html>', '<meta charset=utf-8>'); assert time.monotonic() - at < 2, 'many comments before a page without a doctype'

# Something to play with is a web page, by rule; other formats, plain writing and questions are left alone.
explicit = runpy.run_path('resolve.py')['explicit']
for q, want in [('Make me a snake game I can play', ['html']), ('Can you make a snake game I can play in a browser?', ['html']),
                ('Build a quiz about planets', ['html']), ('Create a game plan for my week', []), ('Write a review of the game Chess', []),
                ('Make a video of a snake game', ['mp4']), ('Make a PDF about chess games', ['pdf']), ('Explain how to make a game', []),
                ('Make a crossword puzzle as a PDF', ['pdf']), ('What games can I play?', [])]:
    assert explicit(q) == want, (q, explicit(q))

with tempfile.TemporaryDirectory() as d:
    os.chdir(d); os.mkdir('artifacts')
    s = Store()
    def answer(i, text, model):
        s.db.execute('update turns set response=?,stats=? where id=?', (text, json.dumps(dict(tokens=3, speed=90.0, model=model)), i)); s.db.commit()
    a = s.insert('What is 17 plus 25?', None); answer(a, '42', 'Qwen4')
    b = s.insert('What is 17 plus 25?', s.replacing(a)); answer(b, 'Forty-two.', 'gemma')
    # Versions of one answer, oldest first, each with its model.
    v = s.manage(dict(action='versions', id=b))['versions']
    assert v['id'] == b and [(x[0], x[1], x[2]['model']) for x in v['answers']] == [(a, '42', 'Qwen4'), (b, 'Forty-two.', 'gemma')]
    assert s.manage(dict(action='versions', id=a))['versions']['answers'] == v['answers']   # asked from either version
    # An unfinished version is not listed; a message of another chat or a bad number lists nothing.
    c = s.insert('What is 17 plus 25?', s.replacing(b))
    assert len(s.manage(dict(action='versions', id=c))['versions']['answers']) == 2
    s.db.execute('delete from turns where id=?', (c,)); s.db.execute('update turns set active=1 where id=?', (b,)); s.db.commit()
    assert s.manage(dict(action='versions', id='1'))['versions']['answers'] == [] and s.manage(dict(action='versions', id=10 ** 6))['versions']['answers'] == []
    # Choosing a version: that version is shown; a number from another message changes nothing.
    s.manage(dict(action='version', id=a, target=a)); assert s.rows()[-1][2] == '42'
    other = s.insert('Another question', None); answer(other, 'x', 'Qwen4')
    s.manage(dict(action='version', id=other, target=b)); assert s.rows()[-2][2] == '42' and s.rows()[-1][2] == 'x'
    s.manage(dict(action='version', id=b, target=b)); assert s.rows()[-2][2] == 'Forty-two.'
    s.manage(dict(action='new')); assert s.manage(dict(action='versions', id=b))['versions']['answers'] == []   # not the open chat
    s.db.close()

    # The model for one request: q4run picks the interpreter from HARBOR_MODEL before the app-wide choice.
    shutil = __import__('shutil'); shutil.copy(source / 'q4run', 'q4run')
    for p in ('denbox-runtime/bin/python3', 'oMLX.app/Contents/MacOS/omlx-cluster-python'):
        pathlib.Path(p).parent.mkdir(parents=True, exist_ok=True); pathlib.Path(p).write_text('#!/bin/sh\necho %s\n' % ('bundled' if 'denbox' in p else 'omlx')); os.chmod(p, 0o755)
    pathlib.Path('active-model.json').write_text(json.dumps(dict(runtime='omlx')))
    run = lambda extra: subprocess.run(['./q4run', 'x.py'], env=dict(os.environ, **extra), stdout=-1, text=True).stdout.strip()
    assert run({}) == 'omlx' and run(dict(HARBOR_MODEL=json.dumps(dict(runtime='bundled', path='gemma')))) == 'bundled'
    pathlib.Path('active-model.json').write_text(json.dumps(dict(runtime='bundled')))
    assert run(dict(HARBOR_MODEL=json.dumps(dict(runtime='omlx')))) == 'omlx' and run({}) == 'bundled'
    assert run(dict(HARBOR_MODEL='not json')) == 'bundled'   # unreadable: DENBOX's own runtime, which loads nothing and says so (test_runtimes.py)
    os.chdir(source)
# The line of figures below an answer: a time to load only where it was measured
line = next(l for l in (source / 'sidebyside.js').read_text().split('\n') if l.startswith('const statLine='))
with tempfile.TemporaryDirectory() as t:
    (js := pathlib.Path(t) / 'line.js').write_text(line + "\nfor(let s of [{tokens:300,speed:40},{tokens:300,speed:40,load:0},{tokens:300,speed:40,load:7.5}])print(statLine(s))\n")
    said = subprocess.run(['/System/Library/Frameworks/JavaScriptCore.framework/Versions/Current/Helpers/jsc', str(js)], stdout=-1, text=True).stdout.splitlines()
assert said == ['300 tokens · 40 per second'] * 2 + ['300 tokens · 40 per second · model loaded in 7.5 s'], said
print('PASS compare')

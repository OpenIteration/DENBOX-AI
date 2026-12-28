"""The page scripts share one global space. A repeated name silently replaces a library or an app function."""
import pathlib, re
names = {}
def add(where, text):
    for n in re.findall(r'^(?:async )?function\*? ?(\w+)', text, re.M) + re.findall(r'^class (\w+)', text, re.M): put(where, n)
    for line in re.findall(r'^(?:const|let|var) (.*)', text, re.M):
        depth, quote, flat = 0, '', ''
        for c in line:  # keep only text outside brackets and strings, so commas there separate declarations
            if quote: quote = '' if c == quote else quote; continue
            if c in '"\'`': quote = c; continue
            if c in '([{': depth += 1
            elif c in ')]}': depth -= 1
            elif not depth: flat += c
        for part in re.split(r',', flat):
            if m := re.match(r'\s*(\w+)\s*=(?!>)', part): put(where, m[1])
def put(where, n):
    assert n not in names, f'{n} is defined in both {names[n]} and {where}'
    names[n] = where
for lib in ('marked', 'hljs', 'katex', 'lucide', 'DOMPurify', 'renderMathInElement', 'receive_', 'parent', 'name', 'status', 'event', 'top', 'self', 'history', 'close', 'open', 'stop', 'focus_', 'print'): put('a library or the browser', lib)
for n in re.findall(r'\bid=(\w+)', pathlib.Path('studio.html').read_text()): names.setdefault('#' + n, 'page')
add('studio.html', re.findall(r'<script>(.*?)</script>', pathlib.Path('studio.html').read_text(), re.S)[0])
for f in ('terminal.js', 'workspace.js', *[p for p in ('agent.js','voice.js','tools.js','flow.js','linked.js','scene.js') if pathlib.Path(p).exists()]): add(f, pathlib.Path(f).read_text())
for n in ('codeMode', 'receive', 'Screen', 'dev', 'pasteBytes', 'find'): assert n in names, n
print('PASS no page name replaces another')

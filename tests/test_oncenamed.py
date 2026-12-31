"""A function, a class or a constant of a module is given its name once. A second one further down would replace the first for the code above it too, and nothing would say so.    build/runtime/bin/python3 -I tests/test_oncenamed.py"""
import ast, pathlib
HERE = pathlib.Path(__file__).resolve().parents[1]; DEFS = (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)


def twice(text):
    """[(name, first line, later line)]. A constant that is made from itself (X = sorted(X)) is one name, and so are the ways of one if or try."""
    out, tree = [], ast.parse(text)
    for scope in [tree] + [c for c in ast.walk(tree) if isinstance(c, ast.ClassDef)]:
        seen = {}
        for s in scope.body:
            names = [s.name] if isinstance(s, DEFS) else [(a.asname or a.name).split('.')[0] for a in s.names] if isinstance(s, (ast.Import, ast.ImportFrom)) else [n.id for t in (s.targets if isinstance(s, ast.Assign) else [s.target] if isinstance(s, ast.AnnAssign) else []) for n in ast.walk(t) if isinstance(n, ast.Name)]
            of = {n.id for n in ast.walk(s) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load)}; property_ = isinstance(s, DEFS) and any(isinstance(d, ast.Attribute) for d in s.decorator_list)   # @name.setter belongs to the first
            for n in set(names):
                firm = isinstance(s, DEFS) or n.isupper()
                if n in seen and (firm or seen[n][1]) and n not in of and not property_: out.append((n, seen[n][0], s.lineno))
                seen[n] = seen.get(n, (s.lineno, firm))[0], firm or seen.get(n, (0, False))[1]
    return out


assert twice("KEYS = 1\ndef f(): return KEYS\nKEYS = 2") == [('KEYS', 1, 3)] and twice('def f(): pass\ndef f(a): pass') == [('f', 1, 2)] and twice('class A:\n def f(self): pass\n def f(self, b): pass') == [('f', 2, 3)] and twice('def f(): pass\nf = 3') == [('f', 1, 2)] and twice('from a import B\nB = 2') == [('B', 1, 2)]
assert not twice("X = 'b a'\nX = sorted(X.split())\nif X: Y = 1\nelse: Y = 2\nt = 1\nt = 2\nclass A:\n @property\n def f(self): pass\n @f.setter\n def f(self, v): pass")
OWN = {('studio.py', 'stopped'), ('release.py', 'stopped'),   # what is called when the app cannot open was handed over already, before the set of that name
       ('browse.py', 'GRAVE')}   # a list of its own for pages, three lines below the one that comes with labels.py: no code stands between them
files = sorted(HERE.glob('*.py')); wrong = ['%s: %s in line %d again in line %d' % (p.name, *r) for p in files for r in twice(p.read_text(encoding='utf-8')) if (p.name, r[0]) not in OWN]
assert len(files) > 50 and not wrong, '; '.join(wrong)
print('PASS every function, class and constant of %d modules has its name once' % len(files))

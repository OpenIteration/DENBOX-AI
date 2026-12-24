"""probe-part.py check.command PART OF: the same script with every OF-th test. Everything before the first test and after the last one stays. A test that fails is named at the end."""
import re, sys
text = open(sys.argv[1]).read().splitlines(); part, of = map(int, sys.argv[2:])
test = re.compile(r'("\$P" -I|vision|\S*/jsc) \S'); mine = [i for i, l in enumerate(text) if test.match(l) and l != '"$P" -I bundle.py' and not l.startswith('"$P" -I - ')]
assert len(mine) > 90 and mine == list(range(mine[0], mine[-1] + 1)), 'check.command has another form: %d tests' % len(mine)   # nothing between the tests may be lost
run = [l for n, l in enumerate(text[i] for i in mine) if n % of == part - 1]
out = text[:mine[0]] + ['BAD=()'] + ["%s || { BAD+=('%s'); echo 'FAILS %s'; }; echo \"$(date +%%T) done: %s\"" % (l, *3 * (l.split(' ', 1)[1].replace("'", ''),)) for l in run]
print('\n'.join(out + ['echo "PART %d of %d: %d of %d tests, $#BAD failed: $BAD"' % (part, of, len(run), len(mine)), '(( $#BAD == 0 )) || exit 1'] + text[mine[-1] + 1:]))

"""Checks agent records: each one against schema.json, and together against the rules below.
   python check.py                   checks examples.json
   python check.py trail.json ...    checks lists of records of real tasks

problems(records) returns [(code, sentence)]. The codes are the same words in every app:
  schema      a field is missing, unknown or has the wrong form
  secret      a text looks like a key, a password or a private detail
  order       the times go backwards, or records of several tasks are mixed
  orphan      a question, answer, result or failure without the record it belongs to
  twice       a request, question, answer or outcome is there twice
  open        a request without an outcome
  permission  a step was sent without the permission it needed
  changed     what was allowed is not what was asked about or done
  again       the owner is asked once more about what they declined in this task
  evidence    "done" or "failed" without something the app saw
  retry       an unknown effect that may be tried again
"""
import pathlib, re, runpy, sys

HERE = pathlib.Path(__file__).resolve().parent
S = runpy.run_path(str(HERE.parent / 'schema.py'))
SCHEMA = S['strict']((HERE / 'schema.json').read_text('utf-8'))
# The shapes the Mac's redact.py removes, plus Windows paths and any long mix of letters and digits. A net, not a promise.
SECRET = re.compile('|'.join([
    r'\bhf_[A-Za-z0-9]{20,}', r'\bsk-[A-Za-z0-9_-]{12,}', r'\b(?:sk|rk|pk)_(?:live|test)_[A-Za-z0-9]{10,}', r'\bgh[pousr]_[A-Za-z0-9]{20,}', r'\bgithub_pat_\w{20,}',
    r'\bxox[baprs]-[A-Za-z0-9-]{10,}', r'\b(?:AKIA|ASIA)[0-9A-Z]{16}', r'\bAIza[\w-]{30,}', r'\beyJ[\w-]{10,}\.[\w-]{10,}', r'-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----',
    r'(?i:\b(?:bearer|basic)\s+(?!\[removed)[\w.~+/=-]{8,})', r'(?i:\b[a-z][a-z0-9+.-]*://[^/\s:@]+:[^/\s@]+@)', r'(?i:[?&](?:token|access_token|api_?key|key|sig|signature|password|secret)=(?!\[removed)[^&#\s]+)',
    r'(?i:(?<![A-Za-z0-9_])(?:(?:api|access|secret|private)[_-]?key|client[_-]?secret|(?:access|auth)[_-]?token|token|secret|password|passwd|pwd|passphrase|seed[_-]?phrase|mnemonic)["\']?\s*[=:]\s*["\']?(?!\[removed)[^\s"\',;}]{4,})',
    r'[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}', r'/(?:Users|home)/(?!Shared/|\[)[^/\s]+', r'(?i:\b[a-z]:\\+Users\\+(?!Public\\|\[)[^\\\s]+)', r'/var/folders/\w+', r'/Volumes/(?!\[)[^/\s]+',
    r'\b(?=\w*[a-z])(?=\w*[A-Z])(?=\w*\d)[A-Za-z0-9_-]{32,}\b']))
SENT = ('done', 'unknown', 'failed')


def texts(v):
    if isinstance(v, str): yield v
    elif isinstance(v, (dict, list)):
        for x in (v.values() if isinstance(v, dict) else v): yield from texts(x)


def problems(records):
    if type(records) is not list or not records: return [('schema', 'not a list of records')]
    out, say = [], lambda code, text: out.append((code, text))
    for n, r in enumerate(records):
        kind = r.get('kind') if type(r) is dict else None
        if type(kind) is not str or kind not in ('request', 'question', 'answer', 'result', 'failure'): say('schema', '$[%d] is no known record' % n); continue
        for e in S['errors'](r, SCHEMA['$defs'][kind], SCHEMA, '$[%d]' % n): say('schema', e)
        if any(SECRET.search(t) for t in texts(r)): say('secret', '$[%d] holds something that looks private' % n)
    if any(c == 'schema' for c, _ in out): return out   # the rules below need whole records
    if len({r['task'] for r in records}) > 1 or [r['at'] for r in records] != sorted(r['at'] for r in records): say('order', 'several tasks, or times that go backwards')

    asks, asked, replies, ended, declined = {}, {}, {}, set(), set()
    for r in records:
        kind = r['kind']
        if kind == 'request':
            if r['id'] in asks: say('twice', r['id'] + ' was requested before')
            asks[r['id']] = r
            if (r['permission'] == 'remembered') != (r['allowed_by'] is not None): say('permission', r['id'] + ': allowed_by belongs to remembered permissions, and only to them')
            continue
        if kind == 'question':
            if r['request'] not in asks or r['request'] in ended: say('orphan', r['id'] + ' asks about no open request'); continue
            if r['id'] in asked: say('twice', r['id'] + ' was asked before')
            if r['digest'] != asks[r['request']]['digest']: say('changed', r['id'] + ' shows something else than was requested')
            if r['digest'] in declined: say('again', r['id'] + ' was declined before')
            if asks[r['request']]['risk'] == 'grave' and r['remember'] is not None: say('permission', r['id'] + ' offers to remember a grave step')
            asked[r['id']] = r
            continue
        if kind == 'answer':
            q = asked.get(r['question'])
            if not q or q['request'] in ended: say('orphan', r['question'] + ' is no open question'); continue
            if r['question'] in replies: say('twice', r['question'] + ' was answered before')
            if r['digest'] != q['digest']: say('changed', r['question'] + ': the answer is about something else')
            if r['remember'] and (q['remember'] is None or not r['allowed']): say('permission', r['question'] + ': nothing to remember was offered or allowed')
            replies[r['question']] = r
            if not r['allowed']: declined.add(r['digest'])
            continue
        # A result or a failure ends its request.
        if r['request'] is None: continue
        a = asks.get(r['request'])
        if not a: say('orphan', r['request'] + ' was never requested'); continue
        if r['request'] in ended: say('twice', r['request'] + ' has an outcome already')
        ended.add(r['request'])
        mine = [replies[i]['allowed'] for i, q in asked.items() if q['request'] == a['id'] and i in replies]
        if kind == 'failure':
            sent = r['happened'] == 'unknown'
            if sent and r['next'] == 'try_again': say('retry', r['request'] + ' may have happened, so it must not be tried again unseen')
        else:
            e, sent = r['evidence'], r['state'] in SENT
            if r['sent'] != sent: say('evidence', r['request'] + ': sent does not fit the state')
            if r['state'] in ('done', 'failed') and (e['from'] in ('none', 'owner', 'changed_screen') or not e['says'].strip()): say('evidence', '%s is called %s, but nothing seen shows it' % (r['request'], r['state']))
            if r['state'] == 'done' and (e['from'] == 'file' and not e['sha256'] or e['from'] == 'exit_code' and e['exit_code'] != 0): say('evidence', r['request'] + ': the file or exit code does not show that it worked')
            if r['state'] == 'declined' and not (mine and not mine[-1] or a['digest'] in declined): say('permission', r['request'] + ' is called declined, but the owner was not asked')
        if not sent: continue
        if a['permission'] == 'none' and a['risk'] != 'read' and not (a['risk'] == 'change' and a['through'] == 'files' and a['undo']): say('permission', r['request'] + ' changes something without asking')
        if a['permission'] == 'ask' and not (mine and mine[-1]): say('permission', r['request'] + ' was sent without a yes')
        if a['permission'] == 'remembered':
            q, yes = asked.get(a['allowed_by']), replies.get(a['allowed_by'])
            if not q or not yes or not yes['allowed'] or not yes['remember'] or a['risk'] == 'grave': say('permission', r['request'] + ' relies on a yes that does not cover it')
            elif a['through'] != asks[q['request']]['through'] or a['where'] != asks[q['request']]['where'] or a['through'] == 'command' and a['digest'] != q['digest']: say('changed', r['request'] + ' is not what was allowed for the rest of the task')
    for i in sorted(asks.keys() - ended): say('open', i + ' has no outcome')
    return out


def main():
    if sys.argv[1:]:
        bad = [(f, *p) for f in sys.argv[1:] for p in problems(S['strict'](pathlib.Path(f).read_text('utf-8')))]
        print('\n'.join('%s: %s: %s' % b for b in bad) or 'PASS %d files' % len(sys.argv[1:]))
        return bool(bad)
    x, bad = S['strict']((HERE / 'examples.json').read_text('utf-8')), []
    for e in x['valid']: bad += ['%s: %s: %s' % (e['name'], *p) for p in problems(e['records'])]
    for e in x['invalid']:
        got = sorted({c for c, _ in problems(e['records'])})
        if got != e['expect']: bad.append('%s: expected %s, got %s' % (e['name'], e['expect'], got))
    print('\n'.join(bad) or 'PASS agent records: %d good examples, %d refused for the right reason' % (len(x['valid']), len(x['invalid'])))
    return bool(bad)


if __name__ == '__main__': sys.exit(main())

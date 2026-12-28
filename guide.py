"""What the Help page can say about this Mac without any AI model: it looks at the app's own state and names the article that fits.

The articles are fixed texts in help.json, built into the page by bundle.py. No model writes, chooses or changes them. This file only
reads: it repairs nothing, starts no download and changes no setting. What cannot be known is called unknown, never fine.

Nothing private leaves this file, neither for the page nor for a copied report: every line is one of the fixed texts below, filled only with
numbers and with words from a known list. Names of models, folders, files and addresses are never put in, because their owner may have chosen
them; so there is nothing to remove afterwards."""
import math, re, threading, time

ORDER = ('problem', 'unknown', 'off', 'ok')


def ask(servers, reach, wait=8):
    """Whether the other AI programs the owner connected answer now: {kind: '' or 'silent' or 'odd'}. Only programs on this Mac are asked,
    all at the same time. reach(kind, address) asks one and raises an error; what the error says is not passed on."""
    out = {}
    def one(s):
        try: reach(s['kind'], s['address']); out[s['kind']] = ''
        except Exception as e: out[s['kind']] = 'odd' if type(e).__name__ == 'ServerError' else 'silent'
    todo = [s for s in servers if s['address'] and s['local']]; threads = [threading.Thread(target=one, args=(s,), daemon=True) for s in todo]
    for t in threads: t.start()
    for t in threads: t.join(wait)
    return {s['kind']: out.get(s['kind'], 'silent') for s in todo}


# What a check of health.py means here. Its own words can hold names of files, so they are not used.
WRONG = dict(os='This version of macOS is too old.', chip='This Mac has no Apple processor.', memory='This Mac has little memory for AI models.', pressure='Memory is short at the moment.',
             write='DENBOX cannot write to its data folder.', database='The file with your chats is damaged or could not be read.', integrity='Files of the app are missing or changed, or there is no list to compare them with.',
             crashes='DENBOX AI ended unexpectedly in the last 7 days.')


def look(f):
    """The rows of "What DENBOX sees now", worst first. f holds what the app read about itself:
    checks (health.check, by key), model (the chosen one or None), trouble (why none can be used), broken (how many models failed),
    paused (how many downloads stopped), engine (state of the breaker), engine_there (None: not DENBOX's engine, or not known which), servers, answers (ask()),
    link (the view of PerfLimiter), mic (what macOS said last time), restore and removal (waiting for the next start), safe."""
    rows, c = [], f['checks']
    def row(key, name, state, text, article=None): rows.append(dict(key=key, name=name, state=state, text=text, article=article))
    m, own = f['model'], f['engine_there'] is not None
    # Why nothing answers, the most basic reason first.
    if f['trouble'] and f['engine_there'] is False: row('model', 'AI model', 'unknown', 'A model is chosen. It cannot be used or checked without its engine.', 'engine-missing')
    elif f['trouble']: row('model', 'AI model', 'problem', 'The chosen model is no longer there, or the note about it is damaged.', 'model-record')
    elif not m: row('model', 'AI model', 'problem', 'No model is chosen, so DENBOX cannot answer yet.', 'no-model')
    elif (c.get('model') or {}).get('status') == 'FAIL': row('model', 'AI model', 'problem', 'Files of the chosen model are missing or have the wrong size, or their list cannot be read.', 'model-damaged')
    else: row('model', 'AI model', 'ok', 'A model is chosen.' + (' Its files are all there, with the right size.' if own else ''))
    runtime = c.get('runtime') or {}
    if runtime.get('status') == 'FAIL' or f['engine_there'] is False: row('engine', 'AI engine', 'problem', 'The engine this model needs is missing.' if f['engine_there'] is False else 'The built-in engine is missing.', 'engine-missing')
    elif f['engine'] == 'DEGRADED': row('engine', 'AI engine', 'problem', 'It stopped several times in the last minutes.', 'engine-failing')
    elif not runtime: row('engine', 'AI engine', 'unknown', 'It could not be checked.', 'engine-missing')
    else: row('engine', 'AI engine', 'ok', 'It is there' + ('.' if f['engine'] == 'HEALTHY' else ', and was restarted a short while ago.'))
    if f['broken']: row('broken', 'Models on this Mac', 'problem', '%s did not pass the test answer.' % ('One model' if f['broken'] == 1 else '%d models' % f['broken']), 'model-failed')
    if f['paused']: row('download', 'Downloads', 'problem', '%s stopped before the end.' % ('One download' if f['paused'] == 1 else '%d downloads' % f['paused']), 'download-stopped')
    disk = c.get('disk')
    if not disk: row('disk', 'Free disk space', 'unknown', 'It could not be read.', 'disk-full')
    elif disk['status'] == 'OK': row('disk', 'Free disk space', 'ok', 'There is enough.')
    else: row('disk', 'Free disk space', 'problem', 'It is nearly used up.' if disk['status'] == 'WARN' else 'It is used up, or almost.', 'disk-full')
    v = f['link']
    if not v['on']: row('perflimiter', 'PerfLimiter', 'off', 'Not connected. It is optional.', 'perflimiter')
    elif v['state'] == 'ready': row('perflimiter', 'PerfLimiter', 'ok', 'Connected.')
    elif v['state'] == 'asking': row('perflimiter', 'PerfLimiter', 'unknown', 'It has not been asked yet.', 'perflimiter-missing')
    else: row('perflimiter', 'PerfLimiter', 'problem', dict(missing='It is connected here but was not found on this Mac.', old='The installed version is too old.', denied='The copy on this Mac did not pass the check that DENBOX makes before it starts another program.',
              hung='It did not answer.').get(v['state'], 'Its answer could not be used.'), 'perflimiter-missing')
    for s in f['servers']:
        if not s['address']: row(s['kind'], s['name'], 'off', 'Not connected. It is optional.', 'other-program'); continue
        why = f['answers'].get(s['kind'])
        if why is None: row(s['kind'], s['name'], 'unknown', 'It is on another computer, so Help does not ask it.', 'program-silent')
        elif why: row(s['kind'], s['name'], 'problem', 'It is connected but does not answer.' if why == 'silent' else 'It answers, but not in a way DENBOX can use.', 'program-silent')
        else: row(s['kind'], s['name'], 'ok', 'It answers.')
    if f['mic'] in ('denied', 'restricted'): row('mic', 'Microphone', 'problem', 'macOS did not allow it the last time.' if f['mic'] == 'denied' else 'This Mac does not allow microphone access.', 'microphone')
    elif f['mic'] == 'granted': row('mic', 'Microphone', 'ok', 'macOS allowed it the last time.')
    else: row('mic', 'Microphone', 'unknown', 'Not known before the first voice chat.', 'microphone')
    if f['restore']: row('restore', 'Restore', 'problem', 'A backup is ready and waits for the next start of DENBOX AI.', 'restore-waiting')
    else: row('restore', 'Restore', 'ok', 'No restore is waiting.')
    if f['removal']: row('removal', 'Removing data', 'problem', 'The data you chose is moved to the Trash at the next start.', 'removal-waiting')
    if f['safe']: row('safe', 'Safe mode', 'problem', 'DENBOX AI runs in safe mode.', 'safe-mode')
    # Said only when something is wrong; Preferences, Diagnostics lists them all.
    for key, name, article in (('os', 'macOS', 'this-mac'), ('chip', 'Processor', 'this-mac'), ('memory', 'Memory', 'which-model'), ('pressure', 'Memory pressure', 'slow'), ('write', 'Data folder', 'data-folder'),
                               ('database', 'Chats', 'history-damaged'), ('integrity', 'Application files', 'app-changed'), ('crashes', 'Unexpected endings', 'ends-unexpectedly')):
        if (c.get(key) or {}).get('status', 'OK') != 'OK': row(key, name, 'problem', WRONG[key], article)
    return sorted(rows, key=lambda r: ORDER.index(r['state']))


KINDS = dict(measured='measured', stated='stated', estimate='an estimate, not measured', counted='counted by DENBOX', result='result of a test', unknown='')
MACOS, DENBOX = 'macOS', 'DENBOX, while it wrote your last answer'
SAY = dict(text='text', picture='pictures', structured='answers as data', tools='tools')


def readings(f):
    """The numbers DENBOX has about this Mac: dict(key, name, value, kind, source, at, day, page, label). at: when it was read, in seconds since
    1970, or None; day: only the day is known. page and label: where the same number stands in Preferences. What is missing is "Not known"."""
    out, now, c, m = [], f['now'], f['checks'], f['mac'] or {}
    def add(key, name, value, kind, source, at=None, day=None, page=None, label=None):
        known = value is not None
        if not (real(at) and 0 < at <= now + 60): at = None   # a clock that was changed: no age is better than a wrong one
        out.append(dict(key=key, name=name, value=value if known else 'Not known', kind=kind if known else 'unknown', source=source, at=at if known else None, day=day if known else None, page=page, label=label))
    real = lambda v: type(v) in (int, float) and math.isfinite(v)
    def said(key, shape):   # from a check, only if it looks exactly as expected
        t = str((c.get(key) or {}).get('detail')); return t if re.fullmatch(shape, t, re.A) else None
    gb = lambda n: '%.*f GB' % (0 if n >= 100e9 else 1, n / 1e9); gib = lambda n: '%.1f GB' % (n / 2**30)   # disks are sold in units of 1000, memory in units of 1024
    has = lambda *k: all(real(m.get(x)) for x in k); load = dict(at=now, page='Performance', label='This Mac now')
    version = said('os', r'macOS \d[\d.]{0,9}'); add('os', 'macOS', version and version[6:], 'stated', MACOS, now, page='Setup', label='Permissions')
    add('chip', 'Processor', said('chip', r'(Apple|Intel)[\w ().@-]{1,40}'), 'stated', MACOS, now, page='Setup', label='Permissions')
    total = said('memory', r'\d{1,4} GB unified memory'); add('memory', 'Memory', total and total.replace(' unified memory', ''), 'stated', MACOS, now, page='Setup', label='Permissions')
    add('used', 'Memory in use', '%s of %d GB' % (gib(m['memory']), round(m['total'] / 2**30)) if has('memory', 'total') else None, 'measured', MACOS, **load)
    add('pressure', 'Memory pressure', m.get('pressure') if m.get('pressure') in ('normal', 'raised', 'critical') else None, 'stated', MACOS, **load)
    add('heat', 'Temperature', {0: 'normal', 1: 'warm', 2: 'hot', 3: 'too hot'}.get(m.get('heat')), 'stated', MACOS + ' (it gives a level, not degrees)', **load)
    add('power', 'Power', '%d%%, %s' % (m['battery'], 'plugged in' if m.get('plugged') else 'on battery') if has('battery') else 'No battery' if m.get('plugged') is True else None, 'stated', MACOS, **load)
    add('disk', 'Free disk space', '%s of %s free' % (gb(m['free']), gb(m['disk'])) if has('free', 'disk') else None, 'measured', MACOS, **load)
    v = f['link']; good = v['on'] and real(v.get('mb')) and real(v.get('age'))
    add('limit', 'Memory AI models may use', '%.1f GB' % (v['mb'] / 1024) if good else None, 'stated', ('PerfLimiter' if v['state'] == 'ready' else 'PerfLimiter, which does not answer now') if good else 'PerfLimiter, which gave no answer yet' if v['on'] else 'PerfLimiter, which is not connected',
        now - v['age'] if good else None, page='Performance', label='PerfLimiter (optional)')
    s = (f['speeds'] or [{}])[-1]
    add('speed', 'Speed of the last answer', '%.1f tokens a second' % s['speed'] if real(s.get('speed')) else None, 'measured', DENBOX if real(s.get('speed')) else 'DENBOX, which has not measured an answer yet', s.get('at'), page='Performance', label='Last answers')
    e = f['fit'] or {}; whole = real(e.get('high'))
    add('need', 'Memory the chosen model needs', 'Estimate: %s%s GB with a conversation of %s tokens' % ('about ' if whole else 'at least about ', '%.1f' % (e['low'] / 2**30) + (' to %.1f' % (e['high'] / 2**30) if whole else ''), format(int(e['context']), ',')) if real(e.get('low')) and real(e.get('context')) else None,
        'estimate', 'a calculation by DENBOX with the size of its files', now, page='Model', label='Memory')
    t = f['tested'] or {}; can = {k: v for k, v in (t.get('can') or {}).items() if k in SAY}; day = t.get('date') if re.fullmatch(r'\d{4}-\d\d-\d\d', str(t.get('date')), re.A) else None
    groups = [(head, [SAY[k] for k in SAY if k in can and can[k] is state]) for head, state in (('Passed', True), ('Failed', False), ('Not tested', None))]
    add('tested', 'What the chosen model can do', ' '.join('%s: %s.' % (head, ', '.join(names)) for head, names in groups if names) if any(x is not None for x in can.values()) else None, 'result',
        'a test by DENBOX ' + ('on this Mac' if t.get('here') else 'on another Mac') if any(x is not None for x in can.values()) else 'a test by DENBOX, which has not been done for this model as it is now', day=day, page='Model', label='On this Mac')
    n = said('crashes', r'\d{1,4}'); add('crashes', 'Unexpected endings', n and n + ' in 7 days', 'counted', 'the journal of DENBOX', now, page='Diagnostics', label='Recent events and crash history')
    return out


def report(version, now, rows, numbers):
    """The same in plain lines, to copy."""
    stamp = lambda t: time.strftime('%Y-%m-%d %H:%M', time.localtime(t))
    lines = ['DENBOX AI Help, version %s' % version, 'Made on %s' % stamp(now), 'Not in it: chats, files, names of models and folders, addresses, passwords and keys.', '', 'Needs attention:']
    lines += ['- %s: %s' % (r['name'], r['text']) for r in rows if r['state'] == 'problem'] or ['- Nothing was found.']
    lines += ['', 'Could not be checked:', *(['- %s: %s' % (r['name'], r['text']) for r in rows if r['state'] == 'unknown'] or ['- Nothing.']), '', 'Readings:']
    for r in numbers:
        when = ', ' + stamp(r['at']) if r['at'] and abs(now - r['at']) >= 60 else ', ' + r['day'] if r['day'] else ', now' if r['at'] else ', time not known' if r['kind'] != 'unknown' else ''
        lines.append('- %s: %s (%s%s%s)' % (r['name'], r['value'], KINDS[r['kind']] and KINDS[r['kind']] + (' by ' if r['kind'] == 'stated' else ', from ') or 'it would come from ', r['source'], when))
    return '\n'.join(lines)


def page(version, f):
    """All of it, for the page. version: that of the app."""
    version = version if re.fullmatch(r'[\d.]{1,20}( development)?', str(version)) else 'not known'
    rows, numbers = look(f), readings(f); return dict(version=version, now=f['now'], rows=rows, readings=numbers, report=report(version, f['now'], rows, numbers))


def facts(version, health, hub, backup, link, engine, safe, mic, token, perf, context=None):
    """What the app reads about itself, for page(). Takes a few seconds at most, so never on the main thread."""
    m, mac, trouble = hub.active(), {}, hub.trouble()
    def measure():
        try: mac.update(perf.measure())
        except Exception: pass   # nothing read: everything from it is not known
    beside = threading.Thread(target=measure, daemon=True); beside.start()
    servers = [hub.SERVER['state'](k) for k in hub.SERVER['KINDS']]; link.refresh(5); own = bool(m) and hub.ENGINE['own'](m['runtime'])
    v = dict(checks={c['key']: c for c in health.check(version, context, link.mb())}, model=m, trouble=trouble, engine=engine, safe=safe, mic=mic, engine_there=hub.ENGINE['present'](m['runtime']) if own else False if trouble == hub.ENGINE['NO_OMLX'] else None,
             broken=sum(e['state'] == 'FAILED' for e in hub.installed().values()), paused=sum(isinstance(e, dict) and e.get('state') in ('PAUSED', 'FAILED') and not (hub._folder(e) and hub._folder(e).is_dir()) for e in hub.registry().values()),
             servers=servers, answers=ask(servers, lambda kind, address: hub.SERVER['link'](kind, address, token(kind)).models()), restore=backup.pending() is not None, removal=backup.REMOVE.exists(), speeds=perf.speeds()[-1:],
             fit=hub.fits(int(context) if str(context).isdecimal() else None, link.mb()).get(m['key']) if own else None, tested=hub.TESTED['look'](m['key'], m) if own else None)
    beside.join(10); return dict(v, mac=dict(mac), link=link.view(), now=time.time())

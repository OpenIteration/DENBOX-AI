"""What the Help page can say about this Mac without any AI model: it looks at the app's own state and names the article that fits.

The articles are fixed texts in help.json, built into the page by bundle.py. No model writes, chooses or changes them. This file only
reads: it repairs nothing, starts no download and changes no setting. What cannot be known is called unknown, never fine."""
import threading

ORDER = ('problem', 'unknown', 'off', 'ok')


def ask(servers, reach, wait=8):
    """Whether the other AI programs the owner connected answer now: {kind: '' or why not}. Only programs on this Mac are asked, all at
    the same time. reach(kind, address) asks one and raises an error with the reason."""
    out = {}
    def one(s):
        try: reach(s['kind'], s['address']); out[s['kind']] = ''
        except Exception as e: out[s['kind']] = str(e) or s['name'] + ' does not answer.'
    todo = [s for s in servers if s['address'] and s['local']]; threads = [threading.Thread(target=one, args=(s,), daemon=True) for s in todo]
    for t in threads: t.start()
    for t in threads: t.join(wait)
    return {s['kind']: out.get(s['kind'], '%s did not answer within %d seconds.' % (s['name'], wait)) for s in todo}


def look(f):
    """The rows of "What DENBOX sees now", worst first. f holds what the app read about itself:
    checks (health.check, by key), model (the chosen one or None), trouble (why none can be used), broken (names of models that failed),
    paused (downloads that stopped), engine (state of the breaker), engine_there (None: not DENBOX's engine), servers, answers (ask()),
    link (the view of PerfLimiter), mic (what macOS said last time), restore and removal (waiting for the next start), safe."""
    rows, c = [], f['checks']
    def row(key, name, state, text, article=None): rows.append(dict(key=key, name=name, state=state, text=text, article=article))
    def check(key, article, name=None):
        v = c.get(key)
        if v and v['status'] != 'OK': row(key, name or v['label'], 'problem', v['detail'] + '.', article)
        return v
    m, own = f['model'], f['engine_there'] is not None
    # Why nothing answers, the most basic reason first.
    if f['trouble']: row('model', 'AI model', 'problem', f['trouble'].split(' Open Preferences')[0], 'model-record')
    elif not m: row('model', 'AI model', 'problem', 'No model is chosen, so DENBOX cannot answer yet.', 'no-model')
    elif (c.get('model') or {}).get('status') == 'FAIL': row('model', 'AI model', 'problem', c['model']['detail'] + '.', 'model-damaged')
    else: row('model', 'AI model', 'ok', '%s is chosen.' % (str(m.get('repo') or m.get('model') or 'A model').split('/')[-1]) + (' Its files are all there, with the right size.' if own else ''))
    runtime = c.get('runtime') or {}
    if runtime.get('status') == 'FAIL' or f['engine_there'] is False: row('engine', 'AI engine', 'problem', 'The engine this model needs is missing.' if f['engine_there'] is False else runtime['detail'] + '.', 'engine-missing')
    elif f['engine'] == 'DEGRADED': row('engine', 'AI engine', 'problem', 'It stopped several times in the last minutes.', 'engine-failing')
    elif not runtime: row('engine', 'AI engine', 'unknown', 'It could not be checked.', 'engine-missing')
    else: row('engine', 'AI engine', 'ok', 'It is there' + ('.' if f['engine'] == 'HEALTHY' else ', and was restarted a short while ago.'))
    if f['broken']: row('broken', 'Models on this Mac', 'problem', 'Not ready: %s.' % ', '.join(f['broken'][:3]), 'model-failed')
    if f['paused']: row('download', 'Downloads', 'problem', 'Stopped before the end: %s.' % ', '.join(f['paused'][:3]), 'download-stopped')
    disk = check('disk', 'disk-full')
    if not disk: row('disk', 'Free disk space', 'unknown', 'It could not be read.', 'disk-full')
    elif disk['status'] == 'OK': row('disk', disk['label'], 'ok', disk['detail'] + '.')
    v = f['link']
    if not v['on']: row('perflimiter', 'PerfLimiter', 'off', 'Not connected. It is optional.', 'perflimiter')
    elif v['state'] == 'ready': row('perflimiter', 'PerfLimiter', 'ok', 'Connected.')
    elif v['state'] == 'asking': row('perflimiter', 'PerfLimiter', 'unknown', 'It has not been asked yet.', 'perflimiter-missing')
    else: row('perflimiter', 'PerfLimiter', 'problem', dict(missing='It is connected here but was not found on this Mac.', old='The installed version is too old.', denied='DENBOX did not use the copy on this Mac. ' + v.get('why', ''),
              hung='It did not answer.').get(v['state'], 'Its answer could not be used.'), 'perflimiter-missing')
    for s in f['servers']:
        if not s['address']: row(s['kind'], s['name'], 'off', 'Not connected. It is optional.', 'other-program'); continue
        why = f['answers'].get(s['kind'])
        if why is None: row(s['kind'], s['name'], 'unknown', 'It is on another computer, so Help does not ask it.', 'program-silent')
        elif why: row(s['kind'], s['name'], 'problem', why.split(' Start ')[0], 'program-silent')
        else: row(s['kind'], s['name'], 'ok', 'It answers.')
    if f['mic'] in ('denied', 'restricted'): row('mic', 'Microphone', 'problem', 'macOS did not allow it the last time.' if f['mic'] == 'denied' else 'This Mac does not allow microphone access.', 'microphone')
    elif f['mic'] == 'granted': row('mic', 'Microphone', 'ok', 'macOS allowed it the last time.')
    else: row('mic', 'Microphone', 'unknown', 'Not known before the first voice chat.', 'microphone')
    if f['restore']: row('restore', 'Restore', 'problem', 'A backup is ready and waits for the next start of DENBOX AI.', 'restore-waiting')
    else: row('restore', 'Restore', 'ok', 'No restore is waiting.')
    if f['removal']: row('removal', 'Removing data', 'problem', 'The data you chose is moved to the Trash at the next start.', 'removal-waiting')
    if f['safe']: row('safe', 'Safe mode', 'problem', 'DENBOX AI runs in safe mode.', 'safe-mode')
    # Said only when something is wrong; Preferences, Diagnostics lists them all.
    for key, article in (('os', 'this-mac'), ('chip', 'this-mac'), ('memory', 'which-model'), ('pressure', 'slow'), ('write', 'data-folder'), ('database', 'history-damaged'), ('integrity', 'app-changed'), ('crashes', 'ends-unexpectedly')): check(key, article)
    return sorted(rows, key=lambda r: ORDER.index(r['state']))


def facts(version, health, hub, backup, link, engine, safe, mic, token):
    """What the app reads about itself, for look(). Takes a few seconds at most, so never on the main thread."""
    m, name = hub.active(), lambda k, v: (v.get('repo') or k.split('@')[0]).replace('__', '/').split('/')[-1]
    servers = [hub.SERVER['state'](k) for k in hub.SERVER['KINDS']]; link.refresh(5)
    return dict(checks={c['key']: c for c in health.check(version)}, model=m, trouble=hub.trouble(), engine=engine, safe=safe, mic=mic,
                engine_there=hub.ENGINE['present'](m['runtime']) if m and hub.ENGINE['own'](m['runtime']) else None,
                broken=[name(k, v) for k, v in hub.installed().items() if v['state'] == 'FAILED'],
                paused=[name(k, v) for k, v in hub.registry().items() if isinstance(v, dict) and v.get('state') in ('PAUSED', 'FAILED') and not (hub._folder(v) and hub._folder(v).is_dir())],
                servers=servers, answers=ask(servers, lambda kind, address: hub.SERVER['link'](kind, address, token(kind)).models()),
                link=link.view(), restore=backup.pending() is not None, removal=backup.REMOVE.exists())

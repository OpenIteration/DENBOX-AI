"""The first start: which model to suggest for a purpose on this Mac, and which model of the first start is still on its way.

Everything here is known without asking anyone: the memory and the disk of this Mac, the facts below and the results in tested.json.
huggingface.co is asked only after a button with the word Download was pressed, or a message was sent while no model can answer and the line
above the message box said that this starts the download (autostart() in studio.py). The real size and the real files are checked then."""
GB = 2 ** 30    # memory. Sizes of files and disks are written as macOS writes them, in units of 1e9 bytes
KEEP = 6e9      # bytes that stay free on the disk after a download, by itself or pressed (KEEP in models.py). With less than 5 GB of 2**30 bytes resources.py starts no model
# about: bytes of the download, rounded (docs/BENCHMARKS.md, docs/MODEL_HUB.md). need: GB while answering, by models.py estimate() from the
# published config, for 8,192 tokens and one picture: the figure of the check before an answer. why: the reason for each purpose, or what speaks against it.
# ran: tokens per second in a real run of ours on an M4 Max with 40 GPU cores (docs/BENCHMARKS.md); None: no real run of ours, so it is never taken by itself.
FACTS = {
    'mlx-community/Qwen3-VL-4B-Instruct-4bit': dict(about=3.1e9, need=7.2, ran=162, kind='vision', say='Qwen3-VL 4B', licence='Apache 2.0', why=dict(
        everyday='Answers questions, and reads pictures too.',
        documents='Reads your text, and also the pictures and charts in it.',
        coding='Explains and writes code in the chat, and reads pictures, such as a screenshot of an error. The coding agent can use it only if it passes the tool test on this Mac. In our tests it did 8 of 12 small coding tasks right, so check its work. It failed our test for tasks in Mac apps and on the web, so such tasks do not start with it unless it passes on this Mac.')),
    'mlx-community/Qwen3-8B-4bit': dict(about=4.6e9, need=7.5, ran=None, kind='text', say='Qwen3 8B', licence='Apache 2.0', why=dict(
        everyday='A larger model for writing and reasoning. Text only.',
        documents='The largest of the three, for writing and reasoning about long text. Text only; DENBOX AI reads the text in scans itself.',
        coding='Explains and writes code in the chat. The coding agent can use it only if it passes the tool test on this Mac, and it has not done a coding task in our tests.')),
    'mlx-community/Qwen3-1.7B-4bit': dict(about=1.0e9, need=3.6, ran=326, kind='text', say='Qwen3 1.7B', licence='Apache 2.0', why=dict(
        everyday='The smallest download. Quick, but it knows less and makes more mistakes.',
        documents='For short texts. It misses more in long ones.',
        coding='For short pieces of code in the chat. The coding agent can use it only if it passes the tool test on this Mac, and it has not done a coding task in our tests.')),
}
PURPOSES = [('everyday', 'Everyday questions', ('compact', 'small', 'balanced')), ('documents', 'My documents', ('balanced', 'compact', 'small')),
            ('coding', 'Coding', ('compact', 'balanced', 'small')), ('own', 'I have a model already', ())]


def proof(rows, name, version, probe):
    """The result of our own text test for exactly this model with the engine of this version, or None. rows: tested.json."""
    for r in rows[::-1]:
        if version and (r['name'], r['runtime'], r['version'], r['probe']) == (name, 'bundled', version, probe): return dict(ok=r['ok'], mac=r.get('mac'), date=r.get('date'))


def _tested(p):
    if not p: return 'No passed test yet with this version of DENBOX AI. It is tried on your Mac before it is used.'
    return '%s our text test on another Mac (%s, %s). It is also tried on your Mac before it is used.' % ('Passed' if p['ok'] else 'Failed', p['mac'], p['date'])


def choices(models, memory, room, free, proof, here=()):
    """For each purpose the models in the order to offer them; the first is the suggestion. models: RECOMMENDED of models.py. memory: GB of
    this Mac. room: bytes a model may use now. free: bytes on the disk. proof(name, kind): see above. here: repositories whose model is on this Mac already."""
    out = []
    for i, label, order in PURPOSES:
        options = []
        for m in sorted((m for m in models if m['tier'] in order), key=lambda m: order.index(m['tier'])):
            f = FACTS[m['repo']]; name = m['repo'].split('/')[-1]; short = 0 if m['repo'] in here else max(0, f['about'] + KEEP - free)
            # What is free never reads as enough: 6.97 GB is not written as 7.0 where 7.0 is needed
            doubt = ('It does not fit on the disk: the download needs %.1f GB free, with %d GB in reserve, and %.1f GB are free.' % ((f['about'] + KEEP) / 1e9, KEEP / 1e9, max(0, min(free // 1e8 / 10, round((f['about'] + KEEP) / 1e9, 1) - .1))) if short else
                     'Meant for Macs with %d GB of memory or more.' % m['min_gb'] if memory < m['min_gb'] else 'May not fit: DENBOX AI plans with %.1f GB for a model now.' % (room / GB) if f['need'] * GB > room else '')
            options.append(dict(repo=m['repo'], name=name, tier=m['tier'], about=f['about'], need=f['need'], kind=f['kind'], licence=f['licence'], short=short, doubt=doubt, why=f['why'][i], tested=_tested(proof(name, f['kind'])),
                                memory='Your Mac has %d GB of memory. This model needs about %.1f GB of it while answering (estimate).' % (round(memory), f['need'])))
        if all(o['doubt'] for o in options): options.sort(key=lambda o: o['need'])
        out.append(dict(id=i, label=label, options=sorted(options, key=lambda o: bool(o['doubt']))))
    return out


# The careful rule of pick(). Speed was measured on one chip only. The model writes from memory, and a chip with fewer cores has less of that speed, so it is
# taken as the share of the cores, and half of that. Nobody has checked this on another chip.
CORES, HALF, FLUENT = 40, .5, 15   # FLUENT: tokens per second, about twice as fast as one reads
SPARE = 1.2                        # the need is an estimate: a fifth more has to be there
SYSTEM = 14                        # the macOS that the built-in engine needs


def pick(mac, least, bad=(), facts=FACTS):
    """The model chosen for this Mac: the largest that runs well here, not the largest that fits. A pure function.

    mac: what was read on this Mac, None for what could not be read. memory: GB. limit: GB the graphics chip may use. room: GB a model may use now, with the
    limit of PerfLimiter. cores: of the graphics chip. free: bytes on the disk. system: main number of macOS.
    least: repository -> GB of memory it is meant for. bad: repositories that are not to be taken; then only smaller ones are.
    Returns dict(repo, because), or dict(repo=None, why='system', 'memory' or 'disk', lack=bytes missing on the disk)."""
    m = {k: mac.get(k) for k in ('memory', 'limit', 'room', 'cores', 'free', 'system')}
    if m['system'] and m['system'] < SYSTEM: return dict(repo=None, why='system', lack=0)
    most = min((facts[r]['need'] for r in bad if r in facts), default=1e9)
    ran = sorted((r for r in facts if facts[r]['ran'] and r not in bad and facts[r]['need'] < most), key=lambda r: -facts[r]['about'])
    unknown = [k for k, v in m.items() if not v and k != 'free'] + ['free'] * (m['free'] is None)
    if unknown: ran = [r for r in ran if r == min(facts, key=lambda r: facts[r]['about'])]
    memory = min([m['memory'] * .8 if m['memory'] else 1e9] + [m[k] for k in ('limit', 'room') if m[k]])
    fits = [r for r in ran if facts[r]['need'] * SPARE <= memory and least[r] <= round(m['memory'] or least[r])]
    well = [r for r in fits if unknown or facts[r]['ran'] * min(1, m['cores'] / CORES) * HALF >= FLUENT]
    if not well: return dict(repo=None, why='memory', lack=0)
    here = [r for r in well if m['free'] is None or facts[r]['about'] + KEEP <= m['free']]
    if not here: return dict(repo=None, why='disk', lack=facts[well[-1]]['about'] + KEEP - m['free'])
    return dict(repo=here[0], because='the smallest, because this Mac could not be read completely' if unknown else
                'chosen for %d GB of memory, %d graphics cores and %d GB of free storage' % (round(m['memory']), m['cores'], m['free'] / 1e9))


CAREFUL = dict(disk='A download that starts by itself leaves %d GB of storage free, and there is less here.' % (KEEP / 1e9), memory='It may be slow on this Mac or find too little memory.',
               system='The AI models need macOS %d or newer.' % SYSTEM)   # why no message starts a download, although a press does


def easy(models, mac, registry, skip=()):
    """The one model behind the big button, or None. auto: pick() chose it, so it may also come by itself after a message. Otherwise it is the first
    suggestion for everyday questions, and only a press starts it. After a model failed its test on this Mac only smaller ones are offered.
    skip: repositories that turned out not to fit when they were looked up. soon: only the storage is short, so with a question that waits this model comes by
    itself once there is enough. larger: the name and the bytes of the larger one that comes instead if there is room for it by then."""
    memory, room, free = mac.get('memory') or 8, (mac.get('room') or 6) * GB, 1e12 if mac.get('free') is None else mac['free']   # unknown storage: the download itself looks again
    bad = set(skip) | {v.get('repo') for v in registry.values() if isinstance(v, dict) and v.get('state') == 'FAILED' and v.get('installed')}
    most = min((FACTS[r]['need'] for r in bad if r in FACTS), default=1e9)
    least = {m['repo']: m['min_gb'] for m in models}; best = pick(mac, least, bad)
    for o in sorted(choices(models, memory, room, free, lambda *a: None)[0]['options'], key=lambda o: o['repo'] != best['repo']):
        if o['repo'] not in bad and o['need'] < most:
            f = FACTS[o['repo']]; later = lambda free: pick(dict(mac, free=free), least, bad)['repo'] if o['short'] else None; large = later(1e15)
            return dict(repo=o['repo'], say=f['say'], licence=f['licence'], about=o['about'], doubt=o['doubt'], short=o['short'], smaller=bool(bad), auto=o['repo'] == best['repo'], soon=later(o['about'] + KEEP) == o['repo'],
                        larger={k: FACTS[large][k] for k in ('say', 'about')} if large and large != o['repo'] else None, because=best.get('because', ''), careful=CAREFUL.get(best.get('why'), ''))
    return None


SHORT = {repo.split('/')[-1]: f['say'] for repo, f in FACTS.items()}   # what the window calls the suggested models in passing


def goes_on(first):
    """What a start of the app does with the setup somebody began: 'resume', 'check' or ''. Pressing Pause keeps it still, and so does
    a test answer during which the app ended twice: perhaps the load was what ended it."""
    if not first or first.get('held') or first.get('state') == 'INSTALLED' and (first.get('cut') or 0) > 1: return ''
    return {'PAUSED': 'resume', 'INSTALLED': 'check'}.get(first.get('state'), '')


def waiting(registry):
    """The model of the first start that is not ready yet: on its way, paused or failed. The mark is taken away when it is ready."""
    return next((dict(v, key=k) for k, v in registry.items() if isinstance(v, dict) and v.get('first') and v.get('state') != 'CANCELED'), None)

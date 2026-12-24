"""The first start: which model to suggest for a purpose on this Mac, and which model of the first start is still on its way.

Everything here is known without asking anyone: the memory and the disk of this Mac, the facts below and the results in tested.json.
huggingface.co is asked only after a button with the word Download was pressed. The real size and the real files are checked then."""
GB = 2 ** 30    # memory. Sizes of files and disks are written as macOS writes them, in units of 1e9 bytes
RESERVE = 2 * GB   # what a download leaves free (models.py, download_space)
# about: bytes of the download, rounded (docs/BENCHMARKS.md, docs/MODEL_HUB.md). need: GB while answering, by models.py estimate() from the
# published config, for 8,192 tokens and one picture: the figure of the check before an answer. why: the reason for each purpose, or what speaks against it.
FACTS = {
    'mlx-community/Qwen3-VL-4B-Instruct-4bit': dict(about=3.1e9, need=7.2, kind='vision', say='Qwen3-VL 4B', licence='Apache 2.0', why=dict(
        everyday='Answers questions, and reads pictures too.',
        documents='Reads your text, and also the pictures and charts in it.',
        coding='Explains and writes code in the chat, and reads pictures, such as a screenshot of an error. The coding agent can use it only if it passes the tool test on this Mac, and it has not done a coding task in our tests. It failed our test for tasks in Mac apps and on the web, so such tasks do not start with it unless it passes on this Mac.')),
    'mlx-community/Qwen3-8B-4bit': dict(about=4.6e9, need=7.5, kind='text', say='Qwen3 8B', licence='Apache 2.0', why=dict(
        everyday='A larger model for writing and reasoning. Text only.',
        documents='The largest of the three, for writing and reasoning about long text. Text only; DENBOX AI reads the text in scans itself.',
        coding='Explains and writes code in the chat. The coding agent can use it only if it passes the tool test on this Mac, and it has not done a coding task in our tests.')),
    'mlx-community/Qwen3-1.7B-4bit': dict(about=1.0e9, need=3.6, kind='text', say='Qwen3 1.7B', licence='Apache 2.0', why=dict(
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


def choices(models, memory, room, free, proof):
    """For each purpose the models in the order to offer them; the first is the suggestion. models: RECOMMENDED of models.py. memory: GB of
    this Mac. room: bytes a model may use now. free: bytes on the disk. proof(name, kind): see above."""
    out = []
    for i, label, order in PURPOSES:
        options = []
        for m in sorted((m for m in models if m['tier'] in order), key=lambda m: order.index(m['tier'])):
            f = FACTS[m['repo']]; name = m['repo'].split('/')[-1]; short = max(0, f['about'] + RESERVE - free)
            doubt = ('It does not fit on the disk: the download needs %.1f GB free, with 2 GB in reserve, and %.1f GB are free.' % ((f['about'] + RESERVE) / 1e9, free / 1e9) if short else
                     'Meant for Macs with %d GB of memory or more.' % m['min_gb'] if memory < m['min_gb'] else 'May not fit: DENBOX AI plans with %.1f GB for a model now.' % (room / GB) if f['need'] * GB > room else '')
            options.append(dict(repo=m['repo'], name=name, tier=m['tier'], about=f['about'], need=f['need'], kind=f['kind'], licence=f['licence'], short=short, doubt=doubt, why=f['why'][i], tested=_tested(proof(name, f['kind'])),
                                memory='Your Mac has %d GB of memory. This model needs about %.1f GB of it while answering (estimate).' % (round(memory), f['need'])))
        if all(o['doubt'] for o in options): options.sort(key=lambda o: o['need'])
        out.append(dict(id=i, label=label, options=sorted(options, key=lambda o: bool(o['doubt']))))
    return out


def easy(models, memory, room, free, registry, skip=()):
    """The one model behind the big button, or None. The first suggestion for everyday questions without a doubt. After a model failed its
    test on this Mac only smaller ones are offered. skip: repositories that turned out not to fit when they were looked up."""
    bad = set(skip) | {v.get('repo') for v in registry.values() if isinstance(v, dict) and v.get('state') == 'FAILED' and v.get('installed')}
    most = min((FACTS[r]['need'] for r in bad if r in FACTS), default=1e9)
    for o in choices(models, memory, room, free, lambda *a: None)[0]['options']:
        if o['repo'] not in bad and o['need'] < most:
            f = FACTS[o['repo']]
            return dict(repo=o['repo'], say=f['say'], licence=f['licence'], about=o['about'], doubt=o['doubt'], short=o['short'], smaller=bool(bad))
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

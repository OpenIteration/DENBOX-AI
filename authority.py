"""Retrieve legal authority from official sources for a legal case workspace.

Runs under the app interpreter, coordinator side. The model process stays offline.
Nothing is sent unless the owner has enabled online legal research for that case, and
a search is refused when it contains names or places taken from the case documents.

Sources that work without an account: eCFR (current regulation text and amendment
history) and the Federal Register (rules and notices with publication and effective
dates). Court decisions need a CourtListener token, which only the owner can create;
without it Harbor says so instead of guessing. No citator (later treatment) is available.
"""
import html, json, re, runpy, subprocess, tempfile, time, types, urllib.parse
from pathlib import Path

cs = types.SimpleNamespace(**runpy.run_path('casestore.py'))
AGENT = 'HarborLocal/1.0 (interactive legal reference lookup)'
CFR = re.compile(r'\b(\d{1,2})\s*C\.?\s?F\.?\s?R\.?\s*(?:§+|sections?|sec\.|part)?\s*(\d{1,4}\.\d{1,4}[a-z]?)', re.I)
COMMON = set('asylum withholding removal convention against torture persecution credibility corroboration nexus political '
             'opinion religion nationality race social group particular immigration court judge board appeals burden proof '
             'well founded fear past future internal relocation firm resettlement one year deadline bar federal register '
             'regulation regulations rule rules authority authorities section united states department homeland security '
             'justice employment authorization country conditions evidence standard standards officer officers police office district station clinic hospital government party member members unknown applicant witness'.split())

ORDINARY = set('the and but for nor not you she her his him its our their they them this that these those there here when where what who whom why how which while then than after before from with '
               'without into onto over under about are was were has had have did does will would can could may might must shall any all some each every both declaration affidavit statement exhibit page law act'.split())


def get(url, post=None):
    command = ['/usr/bin/curl', '-q', '-fsS', '--compressed', '--max-filesize', '6000000', '--max-time', '25', '-A', AGENT]
    if post:
        for key, value in post.items():
            command += ['--data-urlencode', f'{key}={value}']
    return subprocess.check_output(command + [url], stderr=subprocess.DEVNULL)


def online(db, cid):
    row = db.execute("select value from settings where case_id=? and key='online_research'", (cid,)).fetchone()
    return bool(row and row[0] == 'on')


def set_online(db, cid, enabled):
    db.execute("insert or replace into settings(case_id,key,value) values(?,'online_research',?)", (cid, 'on' if enabled else 'off'))
    cs.log(db, cid, 'online legal research ' + ('enabled' if enabled else 'disabled'))
    db.commit()


def private_terms(db, cid, query):
    """Words in `query` that also appear as names or places in the case evidence."""
    known = set()
    for row in db.execute('select actor,place from facts where case_id=?', (cid,)):
        known.update(w.lower() for w in re.findall(r"[^\W\d_]{4,}", (row[0] or '') + ' ' + (row[1] or '')))
    for row in db.execute('select text from passages p join documents d on d.id=p.doc_id where d.case_id=? and d.category not like ?', (cid, 'Legal authority%')):
        known.update(w.lower() for w in re.findall(r'(?<=[a-z,;] )[A-Z][a-z]{3,}\b', row[0]) if w.lower() not in COMMON)
    # Names also stand at the start of a sentence and in capitals: every word that these documents write with a capital and never without one.
    words = [w for row in db.execute('select text from passages p join documents d on d.id=p.doc_id where d.case_id=? and d.category not like ?', (cid, 'Legal authority%')) for w in re.findall(r"[^\W\d_]{3,}", row[0])]
    known |= {w.lower() for w in words if w[0].isupper()} - {w for w in words if w[0].islower()} - ORDINARY
    return sorted({w for w in re.findall(r"[^\W\d_]{3,}", query.lower()) if w in known and w not in COMMON})


def cfr_section(db, cid, title, section):
    """Fetch the current text of one CFR section from eCFR and store it in the case as a read-only authority."""
    titles = json.loads(get('https://www.ecfr.gov/api/versioner/v1/titles.json'))['titles']
    info = next((t for t in titles if str(t['number']) == str(int(title))), None)
    if not info or info.get('reserved'):
        raise LookupError(f'Title {title} is not available from eCFR.')
    as_of = info['up_to_date_as_of']
    query = urllib.parse.quote(section)
    try:
        raw = get(f'https://www.ecfr.gov/api/versioner/v1/full/{as_of}/title-{int(title)}.xml?section={query}')
    except subprocess.CalledProcessError:
        raise LookupError(f'eCFR has no current section {title} CFR {section}. It may have been removed, renumbered or mistyped.')
    text = raw.decode('utf-8', 'replace')
    head = re.search(r'<HEAD>(.*?)</HEAD>', text, re.S)
    heading = cs.norm(html.unescape(re.sub(r'<[^>]+>', '', head.group(1)))) if head else f'§ {section}'
    paragraphs = [cs.norm(html.unescape(re.sub(r'<[^>]+>', '', p))) for p in re.findall(r'<(?:P|FP|CITA)[^>]*>(.*?)</(?:P|FP|CITA)>', text, re.S)]
    paragraphs = [p for p in paragraphs if p]
    if not paragraphs:
        raise LookupError('eCFR returned the section without readable text.')
    amended = versions = None
    try:
        history = json.loads(get(f'https://www.ecfr.gov/api/versioner/v1/versions/title-{int(title)}.json?section={query}'))['content_versions']
        versions, amended = len(history), history[-1]['amendment_date']
    except Exception:
        pass
    url = f'https://www.ecfr.gov/current/title-{int(title)}/section-{section}'
    name = f'{int(title)} CFR {section} — eCFR as of {as_of}' + (f', last amended {amended}' if amended else '') + '.xml'
    with tempfile.NamedTemporaryFile(suffix='.xml') as tmp:
        tmp.write(raw)
        tmp.flush()
        row, new = cs.add_document(db, cid, tmp.name, name, [[heading] + paragraphs],
                                   f'Retrieved from {url} on {time.strftime("%Y-%m-%d")}', 'Legal authority (regulation, retrieved)')
    return dict(label=row['label'], heading=heading, as_of=as_of, amended=amended, versions=versions, url=url,
                paragraphs=paragraphs, new=new, citation=f'{int(title)} C.F.R. § {section}')


def cfr_search(query, limit=6):
    url = ('https://www.ecfr.gov/api/search/v1/results?query=' + urllib.parse.quote(query) +
           '&hierarchy%5Btitle%5D=8&per_page=20&date=current')
    seen, out = set(), []
    for r in json.loads(get(url)).get('results', []):
        section = r['hierarchy'].get('section')
        if not section or section in seen or r.get('ends_on'):
            continue
        seen.add(section)
        excerpt = cs.norm(html.unescape(re.sub(r'<[^>]+>', '', r.get('full_text_excerpt') or '')))[:260]
        out.append(dict(citation=f'8 C.F.R. § {section}', heading=cs.norm(html.unescape(re.sub(r'<[^>]+>', '', r['headings'].get('section') or ''))), in_force_since=r.get('starts_on'), excerpt=excerpt))
        if len(out) == limit:
            break
    return out


def register_search(query, limit=5):
    fields = ''.join('&fields%5B%5D=' + f for f in ('title', 'type', 'citation', 'publication_date', 'effective_on', 'html_url', 'agency_names'))
    url = ('https://www.federalregister.gov/api/v1/documents.json?conditions%5Bterm%5D=' + urllib.parse.quote(query) +
           '&conditions%5Btype%5D%5B%5D=RULE&conditions%5Btype%5D%5B%5D=PRORULE&per_page=' + str(limit) + '&order=newest' + fields)
    return [dict(title=d.get('title'), type=d.get('type'), citation=d.get('citation'), published=d.get('publication_date'),
                 effective=d.get('effective_on'), url=d.get('html_url'), agencies=', '.join(d.get('agency_names') or []))
            for d in json.loads(get(url)).get('results', [])
            if str(d.get('html_url', '')).startswith('https://www.federalregister.gov/')]


def court_token():
    """The owner's CourtListener token from the macOS Keychain, if they stored one. Never logged."""
    try:
        return subprocess.check_output(['/usr/bin/security', 'find-generic-password', '-s', 'HarborCourtListener', '-w'],
                                       stderr=subprocess.DEVNULL, timeout=10).decode().strip() or None
    except Exception:
        return None


CASE_CITE = re.compile(r'\b\d{1,3}\s+(?:U\.\s?S\.|S\.\s?Ct\.|F\.\s?(?:2d|3d|4th)|I\.\s?&\s?N\.\s?Dec\.)\s+\d{1,4}\b')


def handle(db, cid, question):
    """Deterministic online-research commands. Returns markdown, or None if the request is something else."""
    q = question.strip()
    switch = re.search(r'\b(enable|allow|turn on|disable|turn off|stop)\b.{0,30}\bonline\b.{0,20}\bresearch\b', q, re.I)
    if switch:
        enabled = switch.group(1).lower() in ('enable', 'allow', 'turn on')
        set_online(db, cid, enabled)
        return ('Online legal research is now **on** for this case. Harbor will contact ecfr.gov and federalregister.gov only when you ask '
                'for a regulation or an authority search, sends only the citation or the search words you type, and refuses a search that '
                'contains names or places from your documents. Say “disable online research” to turn it off.' if enabled else
                'Online legal research is now **off** for this case. Nothing will be sent anywhere.')
    cite = CFR.search(q)
    search = re.match(r'(?:please\s+)?(?:find|search|look up|research)\b.{0,40}?\b(?:authorit\w+|regulations?|rules?|cfr|federal register)\b\s*(?:on|about|for|regarding|concerning)?\s*(.{3,160})', q, re.I)
    wants_case = CASE_CITE.search(q) and re.search(r'\b(verify|check|look up|find|retrieve|show)\b', q, re.I)
    if not (cite or search or wants_case):
        return None
    if not online(db, cid):
        return ('That needs an online lookup, and online legal research is **off** for this case. Nothing was sent. '
                'If you want it, say “enable online research”. Only the citation or the general legal search words you type are sent, '
                'never your documents.')
    if wants_case and not cite:
        if not court_token():
            return ('Harbor cannot verify court or Board decisions yet: CourtListener requires a free account token, and only you can '
                    'create one. Nothing was sent. Until a token is stored in your Keychain under the name HarborCourtListener, treat every '
                    'case citation as **unverified** and confirm it with counsel or an official reporter.')
        return ('A CourtListener token is present, but case-law lookup has not been tested against the live service in this build, so it is '
                'switched off rather than risk a false “verified”. Treat the citation as **unverified**.')
    try:
        if cite:
            a = cfr_section(db, cid, cite.group(1), cite.group(2))
            body = '\n'.join('> ' + p for p in a['paragraphs'])
            if len(body) > 2600:
                body = body[:2600].rsplit('\n', 1)[0] + f'\n> … *(continues; the full text is stored in the case as {a["label"]})*'
            history = (f'last amended **{a["amended"]}** ({a["versions"]} recorded versions)' if a['amended'] else 'amendment history unavailable')
            return (f'**{a["citation"]} — {re.sub(r"^§\s*[\d.a-z]+\s*", "", a["heading"])}**\n\nRetrieved from eCFR, current as of **{a["as_of"]}**; {history}. '
                    f'Stored in this case as **{a["label"]}** ({"new" if a["new"] else "already stored, unchanged"}). [{a["url"]}]\n\n{body}\n\n'
                    '*This is the regulation text as published. eCFR is an editorial compilation, not the official legal edition. Whether and how '
                    'the section applies to this case, which version governed on a given filing date, and any court order affecting it are for '
                    'counsel. No citator check was done.*')
        topic = cs.norm(search.group(1)).rstrip('.?!')
        blocked = private_terms(db, cid, topic)
        if blocked:
            return ('Nothing was sent. Your search contains words that appear as names or places in this case’s documents: **' +
                    ', '.join(blocked[:8]) + '**. Rephrase it as a general legal topic, for example “corroboration requirement asylum”.')
        sections, rules = cfr_search(topic), register_search(topic)
        lines = [f'**Authority search · “{topic}”**', '', f'Sent to ecfr.gov and federalregister.gov: “{topic}” and nothing else.', '',
                 '**Current Title 8 regulations (eCFR)**']
        lines += [f'- **{s["citation"]}** — {s["heading"]} (text in force since {s["in_force_since"]}): “…{s["excerpt"]}…”' for s in sections] or ['- No matching current section.']
        lines += ['', '**Federal Register rules and proposed rules, newest first**']
        lines += [f'- {r["type"]}: **{r["title"]}**, {r["citation"]}, published {r["published"]}' + (f', effective {r["effective"]}' if r['effective'] else '') +
                  f' — {r["agencies"]}. {r["url"]}' for r in rules] or ['- No matching rule.']
        lines += ['', '*These are search results, not an analysis of what controls this case. Ask “show 8 CFR 208.13” to retrieve and store a section’s '
                      'full text. Statutes and court or Board decisions are not searched in this build.*']
        cs.log(db, cid, 'online search', topic)
        db.commit()
        return '\n'.join(lines)
    except LookupError as error:
        return str(error)
    except Exception as error:
        return 'The online source could not be reached or returned something unexpected (' + type(error).__name__ + '). Nothing was stored.'

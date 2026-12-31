"""Retrieve legal authority from official sources for a legal case workspace.

Runs under the app interpreter, coordinator side. The model process stays offline.
Nothing is sent unless the owner has enabled online legal research for that case, and
a search is refused when a name, a place, a date or a longer number from the case documents is recognised in it.

Sources that work without an account: eCFR (current regulation text and amendment
history) and the Federal Register (rules and notices with publication and effective
dates). Decisions of courts and of the Board, and statutes, cannot be checked: the answer says so
instead of guessing. No citator (later treatment) is available.
"""
import html, json, re, runpy, subprocess, tempfile, time, types, unicodedata, urllib.parse
from pathlib import Path

cs = types.SimpleNamespace(**runpy.run_path('casestore.py'))
FLIGHT = runpy.run_path(str(Path(__file__).with_name('flight.py')))['shared']()
ONLINE = __import__('runpy').run_path(str(__import__('pathlib').Path(__file__).with_name('online.py')))   # what to say when there is no internet
AGENT = 'HarborLocal/1.0 (interactive legal reference lookup)'
CFR = re.compile(r'\b(\d{1,2})\s*C\.?\s?F\.?\s?R\.?\s*(?:§+|sections?|sec\.|part)?\s*(\d{1,4}\.\d{1,4}[a-z]?)', re.I)
COMMON = set('asylum withholding removal convention against torture persecution credibility corroboration nexus political '
             'opinion religion nationality race social group particular immigration court judge board appeals burden proof '
             'well founded fear past future internal relocation firm resettlement one year deadline bar federal register '
             'regulation regulations rule rules authority authorities section united states department homeland security '
             'justice employment authorization country conditions evidence standard standards officer officers police office district station clinic hospital government party member members unknown applicant witness'.split())

ORDINARY = set('the and but for nor not you she her his him its our their they them this that these those there here when where what who whom why how which while then than after before from with '
               'without into onto over under about are was were has had have did does will would can could may might must shall any all some each every both declaration affidavit statement exhibit page law act '
               'in on at it we he my no so if as or by to of is an do go up us me be am'.split())


def get(url, post=None):
    command = ['/usr/bin/curl', '-q', '-fsS', '--compressed', '--max-filesize', '6000000', '--max-time', '25', '-A', AGENT]
    if post:
        for key, value in post.items():
            command += ['--data-urlencode', f'{key}={value}']
    return FLIGHT.output('D6', command + [url], stderr=subprocess.PIPE)


def online(db, cid):
    row = db.execute("select value from settings where case_id=? and key='online_research'", (cid,)).fetchone()
    return bool(row and row[0] == 'on')


def set_online(db, cid, enabled):
    db.execute("insert or replace into settings(case_id,key,value) values(?,'online_research',?)", (cid, 'on' if enabled else 'off'))
    cs.log(db, cid, 'online legal research ' + ('enabled' if enabled else 'disabled'))
    db.commit()


def spellings(word):
    """How a name can be typed: small letters without accents, ü also as ue, in the pieces between hyphens and apostrophes and as one word."""
    out = set()
    for form in (word, re.sub('[äöüßøæå]', lambda m: dict(zip('äöüßøæå', ('ae', 'oe', 'ue', 'ss', 'oe', 'ae', 'aa')))[m[0]], unicodedata.normalize('NFC', word).lower())):
        form = ''.join(c for c in unicodedata.normalize('NFKD', form).lower() if not unicodedata.combining(c)).replace('ß', 'ss').replace('ø', 'o').replace('æ', 'ae')
        for part in (form, *form.split('-')): out |= {re.sub(r"[-'’]", '', part), *re.split(r"[-'’]", part)}
    return {w for w in out if len(w) > 1}


def private_terms(db, cid, query):
    """What of `query` stands as a name, a place, a date or a longer number in the documents of the case, and every mail address."""
    word = re.compile(r"[^\W\d_][^\W\d_\u0300-\u036f]*(?:[\u0300-\u036f'’-]*[^\W\d_])*")
    texts = [str(r[0]) for r in db.execute('select text from passages p join documents d on d.id=p.doc_id where d.case_id=? and d.category<>?', (cid, cs.RETRIEVED))]
    known, big, small, numbers, days = set(), set(), set(), [re.sub(r'\D', '', t) for t in texts], [d for t in texts for d in cs.dates(t)]
    for row in db.execute('select actor,place from facts where case_id=?', (cid,)):
        for w in word.findall(f'{row[0] or ""} {row[1] or ""}'): known |= spellings(w)
    for t in texts:   # a capital inside a sentence, and every word that these documents write with a capital, or in a script without them, and never small
        plain = re.sub(r'(?<!\S)[^\s@]*@\S*|(?:https?://|www\.)\S+|(?:[\w-]+\.)+[^\W\d_]{2,}/\S*', lambda m: ' ' * len(m[0]), t, flags=re.I)   # place for place, without mail addresses and links
        for m in word.finditer(t):
            forms = spellings(m[0])
            if m[0][0].islower():   # the small letters of a mail address, a web address, a handle or a file name do not say that a name is an everyday word
                joined = t[max(0, m.start() - 1):m.start()], t[m.end():m.end() + 80]
                if '-' not in m[0] and plain[m.start()] != ' ' and not re.match(r'[\w.@/\\#~+-]', joined[0]) and not re.match(r'[\w@/\\~+-]|\.\w|\s*(?:@|[\[({]\s*(?:at|@)\s*[\])}])|\.\s*\n\s*[^\s@]*@', joined[1]): small |= forms
            else:
                big |= forms
                if re.search(r'[a-z,;] $', t[max(0, m.start() - 2):m.start()]): known |= forms
    known = (known | big - small - ORDINARY) - COMMON
    out = [m[0] for m in word.finditer(query) if any(f in known or len(f) > 4 and f[-1] == 's' and f[:-1] in known for f in spellings(m[0]) - COMMON)] + re.findall(r'\S+@\S+', query)
    out += [n for n in re.findall(r'\d(?:[\s./()-]?\d)+', query) if len(d := re.sub(r'\D', '', n)) > 4 and any(d in x for x in numbers)]
    return sorted({w.lower() for w in out + [d[3] for d in cs.dates(query) if all(d[:3]) and cs.dated(d, days)]})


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
    except subprocess.CalledProcessError as error:
        if error.returncode != 22 or not re.search(rb'error: 404\b', error.stderr or b''):   # only this answer says something about the section
            raise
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
                                   f'Retrieved from {url} on {time.strftime("%Y-%m-%d")}', cs.RETRIEVED)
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


# A lookup is a message that asks for nothing else. A question that only names a section, or the rules in a paper of the case, belongs to the documents.
_CITE = r'\d{1,2}\s*C\.?\s?F\.?\s?R\.?\s*(?:§+|sections?|sec\.|part)?\s*\d{1,4}\.\d{1,4}[a-z]?(?:\s?\([a-z0-9]{1,4}\))*'
_CITES = _CITE + r'(?:\s*(?:,\s*(?:and\b)?|;|\band\b|&)\s*(?:' + _CITE + r'|(?:§+\s*)?\d{1,4}\.\d{1,4}[a-z]?(?:\s?\([a-z0-9]{1,4}\))*|(?:\([a-z0-9]{1,4}\)\s?)+))*'   # also “8 CFR 208.13(b) and (c)” and “8 CFR 208.13 and 208.16”
_HOLDS = r'(?:(?:still|currently|really|actually)\s+)*(?:real|valid|current|in\s+(?:force|effect))'
_PLEASE = r'\W*(?:(?:please|ok(?:ay)?|now|and)\W+)*(?:(?:can|could|would|will)\s+you\s+)?(?:please\s+)?'
SHOW = re.compile(_PLEASE + r'(?:(?:show|retrieve|fetch|get|find|open|display|read|look\s+up|search(?:\s+for)?|verify|check|confirm|validate|cite|give|what\s+(?:is|does)|what[’\']s)\s+)?(?:me\s+)?(?:up\s+)?'
                  r'(?:the\s+)?(?:(?:current|full|exact|whole)\s+)*(?:(?:text|wording|version|regulation|rule)\s+)?(?:(?:of|at|in)\s+)?(?:the\s+)?'
                  + _CITES + r'(?:\s+(?:says?|states?|provides?|exists?|(?:is|still)\s+(?:in\s+force|valid|current)|for\s+me|again|now|please|online|(?:in|from|on|at)\s+(?:the\s+)?ecfr(?:\.gov)?))*\W*'
                  # whether a section is there at all, or still holds: only eCFR can say that
                  + '|' + _PLEASE + r'(?:(?:does|do)\s+' + _CITES + r'\s+(?:(?:still|really|actually)\s+)*exist|(?:is|are)\s+' + _CITES + r'\s+' + _HOLDS
                  + r'|(?:verify|check|confirm|validate|find\s+out|tell\s+me)\s+(?:that|whether|if)\s+' + _CITES + r'\s+(?:(?:still\s+|really\s+|actually\s+)*exists?|(?:is|are)\s+' + _HOLDS + r'))(?:\s+(?:now|today|please|online|(?:in|on|at)\s+(?:the\s+)?ecfr(?:\.gov)?))*\W*', re.I)
FIND = re.compile(_PLEASE + r'(?:find|search|look\s+up|research)\b(.{0,40}?)\b(?:authorit\w+|regulations?|rules?|cfr|federal register)\b\s*((?:on|about|for|regarding|concerning|governing)\b)?\s*(.{3,160})', re.I | re.S)
OWN = re.compile(r'\b(?:my|our|his|her|their|your)\b|\bD\s?\d|\b(?:the|this|these|that|those)\s+(?:[\w’\'-]+\s+)?(?:statement|declaration|affidavit|document|paper|case|letter|report|file|exhibit|evidence)s?\b', re.I)


def cited(q):
    """The sections that a lookup names, each with its title: “8 CFR 208.13 and 208.16” names two."""
    out, title = [], ''
    for m in re.finditer(CFR.pattern + r'|(?<![\d.])(\d{1,4}\.\d{1,4}[a-z]?)(?![\d.]*\d)', q, re.I):
        title = m[1] or title
        if title: out.append('%s CFR %s' % (title, m[2] or m[3]))
    return list(dict.fromkeys(out))


def searched(q):
    """The topic of a message that is a search for authority and nothing else, or None."""
    m = FIND.match(q)
    if not m or OWN.search(m[1] + ' ' + m[3]) or not m[2] and re.match(r'(?:of|that|which|who|whom|whose|in|to|from|the|a|an|they|we|i|you|he|she|it|is|are|was|were)\b', m[3], re.I):
        return None
    return m[3]


def kept(db, cid, title, section):
    """The copy of a section that was fetched into this case earlier, newest first, as text for the chat, or ''."""
    name = f'{int(title)} CFR {section} — '
    doc = next((d for d in reversed(cs.documents(db, cid)) if d['category'] == cs.RETRIEVED and d['filename'].lower().startswith(name.lower()) and not cs.state(d)), None)
    if not doc:
        return ''
    body = '\n'.join('> ' + p['text'] for p in cs.passages(db, doc['id']))
    if len(body) > 2600:
        body = body[:2600].rsplit('\n', 1)[0] + f'\n> … *(continues; the full text is stored in the case as {doc["label"]})*'
    return f'\n\n**The copy stored in this case as {doc["label"]}** ({doc["filename"].removesuffix(".xml")}). It can have changed since then.\n\n{body}'


def handle(db, cid, question):
    """Deterministic online-research commands. Returns markdown, or None if the request is something else."""
    q = question.strip()
    # On only when the whole message is that command: a question about it, or "do not enable", must not let anything out.
    # Off is read generously: it can only keep things on this Mac.
    what = r'(?:the\s+)?online\s+(?:legal\s+)?research(?:\s+(?:for|in)\s+this\s+case)?'
    on = re.fullmatch(rf'(?:please[,\s]+)?(?:(?:enable|allow|turn\s+on|switch\s+on)\s+{what}|(?:turn|switch)\s+{what}\s+on)(?:[,\s]+please)?\s*[.!]?', q, re.I)
    off = not on and re.search(r'\b(?:disable|turn off|switch off|stop)\b.{0,30}\bonline\b.{0,20}\bresearch\b|\b(?:turn|switch)\b.{0,10}\bonline\b.{0,20}\bresearch\b.{0,20}\boff\b', q, re.I)
    if on or off:
        enabled = bool(on)
        set_online(db, cid, enabled)
        return ('Online legal research is now **on** for this case. DENBOX AI will contact ecfr.gov and federalregister.gov only when you ask '
                'for a regulation or an authority search, sends only the citation or the search words you type, and refuses a search in which '
                'it recognises a name, a place, a date or a longer number from your documents. It cannot recognise every spelling, so type only general legal words. Say “disable online research” to turn it off.' if enabled else
                'Online legal research is now **off** for this case. Nothing will be sent anywhere.')
    named_cfr = CFR.search(q)
    cite = named_cfr if SHOW.fullmatch(q) else None
    search = None if named_cfr else searched(q)
    if cite and len(every := cited(q)) > 1:
        return '\n\n---\n\n'.join(handle(db, cid, 'show ' + c) for c in every[:5]) + ('\n\nOnly the first 5 sections were looked up.' if len(every) > 5 else '')
    named = [] if named_cfr or re.search(r'\bquot|\bD\s?\d', q, re.I) else [w for *_, w in cs.laws(q)]
    if named and (re.search(r'\b(verify|check|confirm|validate|real|exists?|valid|good law)\b', q, re.I) or
                  re.search(r'\b(look up|find|retrieve|show|cite|citation)\b', q, re.I) and not any(cs.standing(db, cid)(w, True) for w in named)):   # else it can be about a paper that names it
        return ('This version cannot check decisions of courts or of the Board of Immigration Appeals, or statutes, and nothing was sent. Treat such a citation as '
                '**unverified** until you or counsel have found it in an official reporter. What can be fetched here is a section of federal regulations, for example “show 8 CFR 208.13”.')
    if not (cite or search):
        return None
    if not online(db, cid):
        return ('That needs an online lookup, and online legal research is **off** for this case. Nothing was sent. '
                'If you want it, say “enable online research”. Only the citation or the general legal search words you type are sent, '
                'never your documents.' + (kept(db, cid, cite.group(1), cite.group(2)) if cite else ''))
    if FLIGHT.refused('D6'): return str(FLIGHT.Grounded('D6')) + (kept(db, cid, cite.group(1), cite.group(2)) if cite else '')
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
        topic = cs.norm(search).rstrip('.?!')
        blocked = private_terms(db, cid, topic)
        if blocked:
            return ('Nothing was sent. Your search contains names, places or numbers that stand in this case’s documents: **' +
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
        if ONLINE['connected']() is False: return ONLINE['AGAIN'] + ' Nothing was stored.' + (kept(db, cid, cite.group(1), cite.group(2)) if cite else '')
        if cite:
            return (f'eCFR could not be reached or did not answer as expected ({type(error).__name__}), so nothing new is known about {int(cite.group(1))} CFR {cite.group(2)}. Nothing was stored. Try again later.'
                    + kept(db, cid, cite.group(1), cite.group(2)))
        return 'The online source could not be reached or returned something unexpected (' + type(error).__name__ + '). Nothing was stored.'

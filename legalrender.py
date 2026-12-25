"""Turn stored case analyses into professional files and a chat summary.

Runs under the app interpreter. Reads only what legalworker.py validated and saved.
Every row and paragraph carries a pointer to the source passage (document, page, paragraph).
"""
import datetime, html, re, runpy, tempfile, types
from pathlib import Path

cs = types.SimpleNamespace(**runpy.run_path('casestore.py'))

BANNER = 'CONFIDENTIAL · DRAFT FOR REVIEW BY THE APPLICANT AND QUALIFIED COUNSEL'
DISCLAIMER = ('Prepared locally by DENBOX AI as an analytical aid. DENBOX AI is not an attorney and this is not legal advice. '
              'Importing a document does not authenticate it. Every statement must be verified by the applicant and '
              'reviewed by qualified counsel before it is relied on or filed. Nothing here predicts an outcome.')
AUTHORITY_NOTE = ('DENBOX AI did not apply any legal authority in this document. It cannot retrieve court or Board decisions '
                  'yet, and the language model is deliberately not allowed to cite law from memory. The provisions '
                  'below are the general statutory and regulatory framework for counsel to confirm for currency and '
                  'applicability: INA § 101(a)(42)(A), 8 U.S.C. § 1101(a)(42)(A) (refugee definition); INA § 208(b)(1)(B)(i)–(iii), '
                  '8 U.S.C. § 1158(b)(1)(B)(i)–(iii) (burden, "one central reason", corroboration, credibility); '
                  '8 C.F.R. §§ 208.13, 1208.13; INA § 241(b)(3), 8 U.S.C. § 1231(b)(3) (withholding of removal); '
                  '8 C.F.R. §§ 208.16–208.18, 1208.16–1208.18 (Convention Against Torture). Controlling circuit and '
                  'Board precedent depends on where the case is heard and was not determined.')
ASSESS = {'possible_translation_or_ocr': 'Possibly a translation or text-recognition difference',
          'approximate_recollection': 'Possibly an approximate recollection',
          'different_perspective': 'Possibly a difference of perspective',
          'omission': 'One document omits what another states',
          'unresolved_conflict': 'Unresolved conflict'}
BY_MODEL = 'Written by the model, meaning not checked: '   # stands right before every sentence of which that is true
COMPARED = ('Sentences behind the words “written by the model” are the model\'s. DENBOX AI compared the dates, times, numbers, names, sides of the body, quotations '
            'and laws in them with the passages they cite, and in the nexus analysis, when they cite none, with the evidence listed for the incident. What is not there '
            'is marked behind the sentence as NOT FOUND. A sentence with a law, a '
            'decision or a quotation that stands nowhere in this case was taken out, and a line says so. Whether a sentence means the same as its passage '
            'was not checked: read the passage.')


LISTED = 'Listed by the model, not checked:'


def compared(data):
    """One sentence for the chat: what was done with the model's sentences."""
    marked, gone = data.get('marked', 0), data.get('gone', 0)
    return ('The sentences in it are written by the model. Their dates, numbers, names, quotations and laws were compared with the passages they belong to' +
            (f': {marked} sentence(s) are marked because something was not found there, {gone} taken out' if marked or gone else ', and nothing was missing there') +
            '. Whether they mean the same was not checked, so read the passages.')


POINT_TITLES = (('occurred', '1. What allegedly occurred'), ('perpetrator', '2. Who allegedly committed the act'),
                ('identification', '3. Evidence identifying the perpetrator'),
                ('knowledge', '4. What the perpetrator demonstrably knew or believed'),
                ('communicated', '5. What was actually communicated'))


# ---------------------------------------------------------------- writers

def write_docx(path, title, case, blocks):
    from docx import Document
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    from docx.shared import Inches, Pt
    doc = Document()
    section = doc.sections[0]
    section.left_margin = section.right_margin = section.top_margin = section.bottom_margin = Inches(1)
    normal = doc.styles['Normal']
    normal.font.name = 'Times New Roman'
    normal.font.size = Pt(12)
    for name in ('Title', 'Heading 1', 'Heading 2'):
        doc.styles[name].font.name = 'Times New Roman'
    header = section.header.paragraphs[0]
    header.text = BANNER
    header.alignment = WD_ALIGN_PARAGRAPH.CENTER
    header.runs[0].font.size = Pt(8)
    footer = section.footer.paragraphs[0]
    footer.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = footer.add_run(f'{case} · Page ')
    run.font.size = Pt(9)
    for kind, text in (('begin', None), ('instr', 'PAGE'), ('end', None)):
        r = footer.add_run()
        r.font.size = Pt(9)
        if kind == 'instr':
            node = OxmlElement('w:instrText')
            node.set(qn('xml:space'), 'preserve')
            node.text = text
        else:
            node = OxmlElement('w:fldChar')
            node.set(qn('w:fldCharType'), kind)
        r._r.append(node)
    doc.add_heading(title, 0)
    for block in blocks:
        kind = block[0]
        if kind == 'h':
            doc.add_heading(block[1], 1)
        elif kind == 'h2':
            doc.add_heading(block[1], 2)
        elif kind == 'p':
            doc.add_paragraph(block[1])
        elif kind == 'note':
            doc.add_paragraph().add_run(block[1]).italic = True
        elif kind == 'bullets':
            for item in block[1]:
                doc.add_paragraph(item, style='List Bullet')
        elif kind == 'table':
            head, rows = block[1], block[2]
            table = doc.add_table(rows=1, cols=len(head))
            table.style = 'Table Grid'
            for cell, text in zip(table.rows[0].cells, head):
                cell.text = ''
                cell.paragraphs[0].add_run(text).bold = True
            for row in rows:
                for cell, text in zip(table.add_row().cells, row):
                    cell.text = str(text)
            for row in table.rows:
                for cell in row.cells:
                    for paragraph in cell.paragraphs:
                        for r in paragraph.runs:
                            r.font.size = Pt(9.5)
            doc.add_paragraph()
    doc.save(path)
    assert Document(path).paragraphs[0].text == title


def write_pdf(path, title, case, blocks):
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import letter
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    from reportlab.platypus import ListFlowable, ListItem, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
    fonts = '/System/Library/Fonts/Supplemental/Times New Roman'
    for name, suffix in (('HarborSerif', ''), ('HarborSerif-Bold', ' Bold'), ('HarborSerif-Italic', ' Italic')):
        pdfmetrics.registerFont(TTFont(name, fonts + suffix + '.ttf'))
    pdfmetrics.registerFontFamily('HarborSerif', normal='HarborSerif', bold='HarborSerif-Bold', italic='HarborSerif-Italic')
    body = ParagraphStyle('body', fontName='HarborSerif', fontSize=11.5, leading=15.5, spaceAfter=7)
    styles = dict(p=body,
                  note=ParagraphStyle('note', parent=body, fontName='HarborSerif-Italic', fontSize=10, leading=13.5),
                  h=ParagraphStyle('h', parent=body, fontName='HarborSerif-Bold', fontSize=13.5, leading=17, spaceBefore=12),
                  h2=ParagraphStyle('h2', parent=body, fontName='HarborSerif-Bold', fontSize=11.5, spaceBefore=6),
                  cell=ParagraphStyle('cell', parent=body, fontSize=8.8, leading=11, spaceAfter=0),
                  head=ParagraphStyle('head', parent=body, fontName='HarborSerif-Bold', fontSize=8.8, leading=11, spaceAfter=0),
                  title=ParagraphStyle('title', parent=body, fontName='HarborSerif-Bold', fontSize=17, leading=21, spaceAfter=12))
    esc = lambda text: html.escape(str(text))
    flow = [Paragraph(esc(title), styles['title'])]
    for block in blocks:
        kind = block[0]
        if kind in ('h', 'h2', 'p', 'note'):
            flow.append(Paragraph(esc(block[1]), styles[kind]))
        elif kind == 'bullets':
            flow.append(ListFlowable([ListItem(Paragraph(esc(x), body)) for x in block[1]], bulletType='bullet', leftIndent=16))
            flow.append(Spacer(1, 4))
        elif kind == 'table':
            head, rows = block[1], block[2]
            widths = block[3] if len(block) > 3 else [1 / len(head)] * len(head)
            data = [[Paragraph(esc(x), styles['head']) for x in head]] + [[Paragraph(esc(x), styles['cell']) for x in row] for row in rows]
            table = Table(data, colWidths=[w * 468 for w in widths], repeatRows=1)
            table.setStyle(TableStyle([('GRID', (0, 0), (-1, -1), .4, colors.Color(.55, .55, .55)),
                                       ('BACKGROUND', (0, 0), (-1, 0), colors.Color(.92, .92, .92)),
                                       ('VALIGN', (0, 0), (-1, -1), 'TOP'),
                                       ('LEFTPADDING', (0, 0), (-1, -1), 4), ('RIGHTPADDING', (0, 0), (-1, -1), 4)]))
            flow += [table, Spacer(1, 10)]

    def page(canvas, doc):
        canvas.setFont('HarborSerif', 7.5)
        canvas.drawCentredString(306, 760, BANNER)
        canvas.setFont('HarborSerif', 9)
        canvas.drawCentredString(306, 40, f'{case} · Page {doc.page}')

    SimpleDocTemplate(str(path), pagesize=letter, title=title, author='DENBOX AI (local draft)',
                      leftMargin=72, rightMargin=72, topMargin=80, bottomMargin=66).build(flow, onFirstPage=page, onLaterPages=page)
    assert path.read_bytes().rstrip().endswith(b'%%EOF')


# ---------------------------------------------------------------- shared pieces

def safe_cell(value):
    text = str(value)
    return "'" + text if text.lstrip().startswith(('=', '+', '-', '@')) else text


def source(f):
    return f"{f['label']} p.{f['page']} ¶{f['para']}"


def cite(ids, by_id):
    refs = list(dict.fromkeys(source(by_id[i]) for i in ids if i in by_id))
    return ' [' + '; '.join(refs) + ']' if refs else ' [no indexed evidence cited]'


def from_pictures(docs):
    """One sentence naming the documents (and pages) that were read from pictures, or ''."""
    read = [cs.named(d['filename'], pages, d['label']) for d in docs if (pages := cs.pictured(d['note'], d['pages']))]
    return '; '.join(read) + ': ' + cs.CAREFUL if read else ''


def document_blocks(docs):
    rows = [[d['label'], d['filename'], d['category'], str(d['pages']), d['sha256'][:16] + '…'] for d in docs]
    gone = [f"{d['label']} ({d['filename']}): its original is {s}" for d in docs if (s := cs.state(d))]
    part = [f"{d['label']} ({d['filename']}): page {', '.join(map(str, g))}" for d in docs if (g := cs.gaps(d['note']))]
    part += [f"{d['label']} ({d['filename']}): {u}" for d in docs if (u := cs.unseen(d['note']))]
    read = from_pictures(docs)
    return [('h', 'Documents reviewed'),
            ('table', ['ID', 'File', 'Category (suggested)', 'Pages', 'SHA-256'], rows, [.08, .37, .25, .08, .22]),
            ('note', 'Categories are suggestions from file names and wording. Originals are stored read-only and '
                     'identified by their SHA-256 fingerprint.')] + ([
            ('note', 'These originals can no longer be checked, so statements that cite them rest only on the text stored '
                     'earlier: ' + '; '.join(gone) + '.')] if gone else []) + ([
            ('note', read)] if read else []) + ([
            ('note', 'These files could not be read completely, so something may be missing in what this report says about them: ' +
                     '; '.join(part) + '.')] if part else [])


def date_key(text):
    """Best-effort sortable key for a date as written; '' when it cannot be read."""
    found = next((d for d in cs.dates(text) if d[1] and d[2]), None)
    if found:
        return '%04d-%02d-%02d' % (found[2], found[1], found[0] or 0)
    m = re.search(r'\b(19|20)\d{2}\b', text)
    return m.group(0) + '-00-00' if m else ''


# ---------------------------------------------------------------- what an analysis did not cover

AGAIN = 'There was no time for it. Send the same request again, and it goes on from there.'
OTHER = 'The model gave no complete answer, also not to a smaller part. Another model may manage it.'


def some(names, most=12):
    names = list(dict.fromkeys(names))
    return ', '.join(names[:most]) + (f' and {len(names) - most} more' if len(names) > most else '')


def unindexed(unread):
    """Sentences about documents and passages that no analysis could take into account."""
    silent, lost, _ = unread
    return ([f'No statement was indexed in {some(silent)}, so nothing in it was taken into account.'] if silent else []) + (
        [f'{len(lost)} passage(s) could not be indexed, so nothing in them was taken into account: {some(lost)}.'] if lost else [])


def not_compared(contra, unread):
    """Sentences that say what the contradiction review did not compare; [] when all indexed statements of different documents were compared."""
    lines = []
    if len(contra['labels']) < 2:
        lines.append(f'Nothing was compared. That needs indexed statements of two documents, and only {some(contra["labels"]) or "none"} has some.')
    for late, why in ((True, AGAIN), (False, OTHER)):
        groups = [' with '.join(labels) if len(labels) == 2 else ', '.join(labels) + ' with each other' for labels, over in contra['open'] if over == late]
        if groups:
            lines.append(f'Not compared, or not completely: {some(groups)}. {why}')
    return lines + unindexed(unread)


def not_analysed(data, by_id, unread):
    """The same for the nexus analysis."""
    lines, refs = [], lambda ids: some(source(by_id[i]) for i in ids if i in by_id)
    if not data['grouped']:
        return ['The statements were not sorted into incidents, so no incident was analysed. ' + (AGAIN if data['late'] else OTHER)] + unindexed(unread)
    if not data['all_grouped']:
        lines.append('The model\'s list of incidents broke off. There may be more incidents than the report shows.')
    for late, why in ((True, AGAIN), (False, OTHER)):
        names = [i['label'] for i in data['incidents'] if not i['analysis'] and i.get('late', False) == late]
        if names:
            lines.append(f'Not analysed: {some(names)}. {why}')
    if data['more']:
        lines.append(f'Only the first {len(data["incidents"])} incidents are analysed. Not analysed: {some(data["more"])}.')
    if data['loose']:
        lines.append(f'{len(data["loose"])} statement(s) about an event were not assigned to an incident: {refs(data["loose"])}.')
    if data['unseen']:
        lines.append(f'{data["unseen"]} further statement(s) about events were not shown to the model, because one request does not hold more.')
    if data['background'][0] < data['background'][1]:
        lines.append(f'Only {data["background"][0]} of {data["background"][1]} statements about the background of the applicant were shown to the model.')
    return lines + unindexed(unread)


def told_gaps(lines, title='Not covered'):
    """These sentences for the chat; '' without any."""
    return f'\n\n⚠️ **{title}**\n\n' + '\n'.join('- ' + line for line in lines) if lines else ''


def gap_blocks(lines, title='What was not covered'):
    return [('h', title), ('bullets', lines)] if lines else []


# ---------------------------------------------------------------- contradictions

def contradiction_report(case, docs, by_id, data, unread):
    items, gaps, count = data['items'], not_compared(data, unread), len(data['labels'])
    nothing = count > 1 and not items and len(data['open']) == data['parts']   # not one part came to an end
    blocks = [('note', DISCLAIMER),
              ('h', 'Scope and method'),
              ('p', f'DENBOX AI indexed {data["facts"]} factual assertions from {count} document(s) ({some(data["labels"])}), each matched word for word to its '
                    'source passage. The model was shown the assertions of different documents side by side and asked for differences. It can '
                    'overlook one. A difference listed here is a point to examine. It is not a finding that anyone was untruthful: dates may be '
                    'approximate, translations and text recognition can introduce errors, and witnesses see events differently.')
              ] + gap_blocks(gaps, 'What was not compared') + [
              ('h', f'Potential discrepancies ({len(items)})')]
    lines = []
    if not items:
        blocks.append(('p', ('No comparison came to an end, so nothing can be said about differences.' if nothing or count < 2 else 'The part that was compared shows no difference.' if gaps else 'No cross-document discrepancy was identified among the indexed assertions.') +
                            ' This does not establish that the documents are consistent; assertions that were not indexed, or that use '
                            'different wording for the same event, may have been missed.'))
    for n, item in enumerate(items, 1):
        a, b = by_id[item['a']], by_id[item['b']]
        blocks += [('h2', f'{n}. {item["issue"].capitalize()}'),
                   ('p', BY_MODEL + item['difference']),
                   ('table', [f'{source(a)} — {a["filename"]}', f'{source(b)} — {b["filename"]}'],
                    [['“' + a['quote'] + '”', '“' + b['quote'] + '”']], [.5, .5]),
                   ('p', 'Preliminary characterisation by the model: ' + ASSESS[item['assessment']] + '. This is a suggestion for review, not a conclusion.'),
                   ('p', 'Question for the applicant: ' + (item['question'] or 'Please explain the difference in your own words.'))]
        lines.append(f'{n}. **{item["issue"].capitalize()}** — {item["difference"]} *({source(a)} vs {source(b)}; {ASSESS[item["assessment"]].lower()})*')
    blocks += [('note', 'DENBOX AI does not supply explanations and does not change any declaration to remove a difference. '
                        'Only the applicant can explain what happened.')]
    blocks += document_blocks(docs)
    answer = (f'**Contradiction review · {case}**\n\n' + (f'The model looked for differences between the {data["facts"]} indexed assertions of {count} documents ({some(data["labels"])}). '
              f'{len(items)} potential discrepanc{"y" if len(items) == 1 else "ies"} found{" so far" if gaps else ""}. ' if count > 1 and not nothing else '') +
              ('The comparison did not come to an end, so it cannot be said whether the documents differ.' if nothing else 'Each is shown side by side with the original passages in the attached report. The descriptions are written by the model, so read the passages.' if items else
               'That does not mean that the documents agree: the model can overlook a difference, and only the indexed assertions were compared.' if count > 1 else '') +
              told_gaps(gaps, 'Not compared') + '\n\n' * bool(lines) + '\n'.join(lines[:12]) +
              ('\n\n…and more in the report.' if len(lines) > 12 else '') +
              '\n\n*These are points to examine, not findings of dishonesty. Not legal advice; documents are not authenticated by import.*')
    return 'Contradiction and Consistency Review', blocks, answer


# ---------------------------------------------------------------- nexus

def nexus_report(case, docs, by_id, data, unread):
    gaps = not_analysed(data, by_id, unread)
    blocks = [('note', DISCLAIMER),
              ('h', 'Scope and method'),
              ('p', 'For each incident DENBOX AI asks what the indexed evidence actually shows about who acted, what they '
                    'knew, what was said, and whether the harm is connected to a protected ground. Read each point together '
                    'with the passages it names; they are quoted under “Evidence cited”.'),
              ('p', COMPARED)] + gap_blocks(gaps, 'What was not analysed')
    lines = []
    for n, incident in enumerate(data['incidents'], 1):
        a = incident.get('analysis')
        blocks.append(('h', f'Incident {n}: {incident["label"]}'))
        blocks.append(('p', 'Indexed evidence for this incident:' + cite(incident['facts'], by_id)))
        if not a:
            blocks.append(('p', 'This incident was not analysed. ' + (AGAIN if incident.get('late') else OTHER)))
            lines.append(f'{n}. **{incident["label"]}** — not analysed.')
            continue
        for key, heading in POINT_TITLES:
            blocks += [('h2', heading), ('p', BY_MODEL + a[key]['text'] + cite(a[key]['facts'], by_id))]
        blocks += [('h2', '6. Protected ground that may be implicated'),
                   ('p', 'The model\'s assessment, not checked: ' + ', '.join(a['grounds']) + '. Basis: ' + a['inference_level'] + '.'),
                   ('h2', '7. Evidence supporting the causal connection'),
                   ('p', BY_MODEL + a['causal_link']['text'] + cite(a['causal_link']['facts'], by_id)),
                   ('h2', '8. Contrary interpretations'),
                   ('p', BY_MODEL + a['contrary']['text'] + cite(a['contrary']['facts'], by_id)),
                   ('h2', '9. Applicable legal authorities'), ('p', 'Not retrieved. See “Legal authorities” below.'),
                   ('h2', '10. What remains unproven'), ('note', LISTED), ('bullets', a['unproven'] or ['Nothing listed.']),
                   ('h2', '11. Additional genuine evidence that could be gathered if it exists'), ('note', LISTED),
                   ('bullets', a['additional_evidence'] or ['Nothing listed.'])]
        lines.append(f'{n}. **{incident["label"]}** — ground according to the model: {", ".join(a["grounds"])} ({a["inference_level"]}); '
                     f'{len(a["unproven"])} point(s) unproven.')
    if not data['incidents'] and data['grouped']:
        blocks.append(('p', 'No incident of harm or threat was found among the indexed assertions.'))
    blocks += [('h', 'Cumulative view'),
               ('p', 'Incidents are analysed one at a time above. Whether they should be considered cumulatively, and '
                     'what weight each carries, is a legal judgement for counsel.'),
               ('h', 'Legal authorities'), ('p', AUTHORITY_NOTE)]
    blocks += retrieved_authorities(docs)
    used = sorted({i for inc in data['incidents'] for i in inc['facts']} |
                  {i for inc in data['incidents'] if inc.get('analysis')
                               for k in ('occurred', 'perpetrator', 'identification', 'knowledge', 'communicated', 'causal_link', 'contrary')
                               for i in inc['analysis'][k]['facts']})
    rows = [[source(by_id[i]), '“' + by_id[i]['quote'] + '”'] for i in used if i in by_id]
    if rows:
        blocks += [('h', 'Evidence cited'), ('table', ['Source', 'Passage quoted from the original'], rows, [.2, .8])]
    blocks += document_blocks(docs)
    answer = (f'**Nexus analysis · {case}**\n\n{sum(bool(i["analysis"]) for i in data["incidents"])} incident(s) analysed against the eleven-point structure. '
              'The attached report names the passages behind each point. ' + compared(data) + told_gaps(gaps, 'Not analysed') + '\n\n' +
              '\n'.join(lines) +
              '\n\n*Legal authorities were not retrieved or verified in this build. Not legal advice; requires review by qualified counsel.*')
    return 'Protected-Ground Nexus Analysis', blocks, answer


def retrieved_authorities(docs):
    found = [d for d in docs if d['category'] == cs.RETRIEVED]
    if not found:
        return [('p', 'No authority has been retrieved into this case.')]
    return [('h2', 'Retrieved into this case from official sources'),
            ('bullets', [f'{d["label"]}: {d["filename"].rsplit(".", 1)[0]}. {d["note"]}.' for d in found]),
            ('note', 'Retrieval confirms the published wording on the retrieval date only. It does not establish that a provision applies, '
                     'which version governed on a filing date, or how courts have treated it.')]


# ---------------------------------------------------------------- adversarial review

def adversarial_report(case, docs, by_id, data, unread, contra, nexus):
    gaps = [('The perspective of the %s is missing. ' if len(gone) == 1 else 'These perspectives are missing: %s. ') % some(gone) + why for late, why in ((True, AGAIN), (False, OTHER))
            if (gone := [who for who, over in data['failed'] if over == late])]
    if data['shown'] < data['facts']:
        gaps.append(f'{data["shown"]} of the {data["facts"]} indexed assertions were shown to the model, some from every document. One request does not hold more.')
    gaps += ['The contradiction review, which this review uses: ' + line for line in not_compared(contra, unread)] if contra else []
    gaps += ['The nexus analysis, which this review uses: ' + line for line in not_analysed(nexus, by_id, ([], [], []))] if nexus else []
    blocks = [('note', DISCLAIMER),
              ('h', 'Purpose and limits'),
              ('p', 'This review tests the case file from six analytical perspectives so that weaknesses are found before an adjudicator '
                    'finds them. The perspectives are analytical devices. They are not predictions of what any officer, attorney, judge or '
                    'court will decide, and no probability of success is given. Adverse points are stated plainly on purpose.'),
              ('p', COMPARED)] + gap_blocks(gaps)
    lines, tally = [], {}
    for view in data['views']:
        blocks += [('h', view['who']), ('note', 'Focus: ' + view['focus'] + '.'), ('h2', 'Concerns'), ('note', BY_MODEL)]
        blocks.append(('bullets', [f'[{c["issue"].capitalize()}] {c["text"]}{cite(c["facts"], by_id)}' for c in view['concerns']] or ['None raised.']))
        blocks += [('h2', 'Possible responses from the existing evidence'), ('note', BY_MODEL),
                   ('bullets', [r['text'] + cite(r['facts'], by_id) for r in view['responses']] or ['None identified in the indexed evidence.'])]
        for c in view['concerns']:
            tally[c['issue']] = tally.get(c['issue'], 0) + 1
        lines.append(f'- **{view["who"]}** — {len(view["concerns"])} concern(s), {len(view["responses"])} response(s)')
    if data.get('removed_predictions'):
        blocks.append(('note', f'{data["removed_predictions"]} statement(s) were removed because they predicted an outcome or gave a probability.'))
    blocks += [('h', 'Legal authorities'), ('p', AUTHORITY_NOTE)] + retrieved_authorities(docs) + document_blocks(docs)
    top = ', '.join(f'{k} ({v})' for k, v in sorted(tally.items(), key=lambda kv: -kv[1])[:5]) or 'none'
    answer = (f'**Adversarial review · {case}**\n\n{len(data["views"])} of 6 analytical perspectives examined the indexed evidence. Most frequent concern areas: {top}.\n\n' +
              '\n'.join(lines) + '\n\nThe attached report names the passages behind each concern and each possible response. ' + compared(data) + told_gaps(gaps) +
              '\n\n*Analytical perspectives, not predictions. No probability of success is given. Legal authorities were not applied. Not legal advice.*')
    return 'Adversarial Case Review', blocks, answer


# ---------------------------------------------------------------- drafting

def conflict_notes(ids, by_id, contra):
    notes = []
    for item in (contra or {}).get('items', []):
        if item['a'] in ids or item['b'] in ids:
            other = by_id.get(item['b'] if item['a'] in ids else item['a'])
            if other:
                notes.append(f'{source(other)} ({other["category"]}) states: “{other["quote"]}” {BY_MODEL}{item["difference"]}')
    return list(dict.fromkeys(notes))


def told(facts):
    """The indexed statements in the order of the documents, sentences that follow each other taken together: [dict(text, facts=[ids], f=the first of them, date=sort key)].
    A draft consists of these. Nothing is reworded, so nothing can be added, changed or smoothed over on the way."""
    runs = []
    for at, f in sorted(((cs.norm(f['passage']).find(f['quote']), f) for f in facts), key=lambda pair: (pair[1]['doc_id'], pair[1]['page'], pair[1]['para'], pair[0], pair[1]['id'])):
        text, end, last = cs.norm(f['passage']), at + len(f['quote']), runs[-1] if runs else None
        if last and last['f']['passage_id'] == f['passage_id'] and not text[last['end']:at].strip():
            last['end'] = max(last['end'], end)
            last.update(text=text[last['start']:last['end']], facts=last['facts'] + [f['id']], date=last['date'] or date_key(f['date']))
        else:
            runs.append(dict(text=f['quote'], facts=[f['id']], f=f, date=date_key(f['date']), start=at, end=end))
    return runs


def untold(passages, runs):
    """[(passage, sentence)] of these passages that the draft does not contain, in any script. Short headings in capitals and bare numbers are none."""
    out = []
    for p in passages:
        text, at = cs.norm(p['text']), 0
        for s in cs.sentences(text):
            a = text.index(s, at); at = a + len(s)
            heading = s == s.upper() != s.lower() and len(s) <= 60 and not re.search(r'[.!?\u2026]["\')\]]*$', s)   # a short line in capitals that ends no sentence
            if sum(map(str.isalpha, s)) > 1 and not heading and not any(r['f']['passage_id'] == p['id'] and r['start'] < at and r['end'] > a for r in runs):
                out.append((p, s))
    return out


_PAGE = re.compile(r'(?:^|\s+)(?:-\s*)?(?:page\s+)?\d{1,4}(?:\s*(?:of|/)\s*\d{1,4})?(?:\s*-)?$', re.I)


# Words with which a line that introduces what follows also takes it back, or gives it as what somebody else says.
_DOUBT = re.compile(r"\b(?:not|never|no|nor|false(?:ly)?|untrue|wrong(?:ly)?|lie[sd]?|claim\w*|alleg\w*|accus\w*|den(?:y|ies|ied)|said|says|wrote|writes|reports?|reported|states|stated|according|contrary)\b|n't\b", re.I)
# Words of a sentence that is still going on, so that a short line with one of them is no heading.
_GOES_ON = re.compile(r"\b(?:(?-i:I)|we|you|he|she|it|they|me|that|is|are|was|were|am|be|been|did|does|do|has|have|had|will|would|can|cannot|could|should)\b"
                      r"|\b(?:the|a|an|and|or|but|of|to|in|on|at|for|with|from|by|as|if|than|because|when|who|which|while|after|before|until|my|your|his|her|their|our|its)$", re.I)


def heading(text):
    """Whether a paragraph is a heading such as "2. Arrest and detention": a short line with a capital first letter and no punctuation of a sentence."""
    text = re.sub(r'^(?:\(?(?:\d{1,3}|[IVXLC]{1,6}|[A-Z])[.)]\s+)+', '', text).rstrip(':').strip()
    if len(text) > 60 or len(text.split()) > 8 or re.search(r'[.!?,;:"\u2026]', text):
        return False
    return text == text.upper() != text.lower() or text[:1].isupper() and not _DOUBT.search(text) and not _GOES_ON.search(text)


ALSO = ' These words may also introduce the paragraphs that follow this one.'


def begun_before(run, passages):
    """A page or a long paragraph can end in the middle of a sentence, and what follows can say the opposite without its beginning.
    When a statement begins its passage and the text before it ends no sentence: the words that stand there, else ''. Headings and page numbers are
    looked past, and a line that introduces what follows with a colon, without taking it back, leaves it whole."""
    if run['start'] and not re.fullmatch(r'\(?\d{1,3}[.)]\s*', cs.norm(run['f']['passage'])[:run['start']]):
        return ''   # something other than the number of the paragraph stands before it
    at = next((n for n, p in enumerate(passages) if p['id'] == run['f']['passage_id']), 0)
    for p in reversed(passages[:at]):
        if not (text := _PAGE.sub('', cs.norm(p['text'])).strip()) or heading(text):
            continue   # only the number of a page, or a heading: what stands before it counts
        if re.search(r'[.!?\u2026\u3002\u061f\u06d4\u0964]["\')\]\u300d\u300f]*$', text) and not cs._SHORT.search(text) or text.endswith(':') and not _DOUBT.search(text):
            return ''   # a whole sentence, or an introduction such as "I declare as follows:"
        return ('\u2026 ' if len(text) > 90 else '') + text[-90:]
    return ''


def declaration_draft(case, docs, by_id, ctx):
    own = [d for d in docs if (d['label'] in ctx['named'] if ctx['named'] else d['category'] == 'Applicant declaration')]
    others = '; '.join(f'{d["label"]} ({d["filename"]}) is filed as “{d["category"]}”' for d in own if d['category'] != 'Applicant declaration')
    others = others and f'{others} and was used because your request names it. Make sure that these are the applicant\'s own words.'
    names = '; '.join(f'{d["label"]} ({d["filename"]})' for d in own)
    runs = told([f for f in by_id.values() if f['doc_id'] in {d['id'] for d in own}])
    gaps = not_compared(ctx['contra'], ctx['unread'])
    rest = untold([dict(p, label=d['label']) for d in own for p in ctx['passages'][d['id']]], runs)
    blocks = [('note', DISCLAIMER),
              ('note', f'WORKING DRAFT. The numbered paragraphs repeat, word for word and in the same order, what stands in {names}. DENBOX AI chose and '
                       'numbered the sentences. It reworded nothing and added no event, date, name, reason or feeling. Bracketed source '
                       'references and review notes are for checking and must be removed before the declaration is finalised. The applicant must '
                       'read every paragraph, correct anything that is not accurate in their own words, and add what is missing. DENBOX AI does not '
                       'sign, date or file anything.'),
              *([('note', others)] if others else []),
              ('p', 'I, [FULL NAME — to be confirmed by the applicant], declare as follows:')]
    flagged, cut = 0, []
    for n, run in enumerate(runs, 1):
        blocks.append(('p', f'{n}. {run["text"]}{cite(run["facts"], by_id)}'))
        if before := begun_before(run, ctx['passages'][run['f']['doc_id']]):
            cut.append(n)
            blocks.append(('note', f'[REVIEW NOTE for paragraph {n} — not part of the declaration: it may be only the end of a sentence. The text before it '
                                   f'breaks off: “{before}”.{ALSO if before.endswith(":") else ""} Read both together in the original, and keep the paragraph only if it says by itself what is meant.]'))
        for note in conflict_notes(run['facts'], by_id, ctx['contra']):
            flagged += 1
            blocks.append(('note', f'[REVIEW NOTE for paragraph {n} — not part of the declaration: {note} DENBOX AI has not changed your statement. '
                                   'Confirm in your own words what is accurate.]'))
    blocks += [('p', '[Closing statement under penalty of perjury, date, signature and, if the declaration was read to the applicant in another '
                     'language, the interpreter\'s certificate — to be completed by the applicant with counsel.]')]
    if rest:
        blocks += [('h', 'Not in this draft (remove before filing)'),
                   ('p', f'These {len(rest)} sentence(s) of {names} are not in the draft, because they were not indexed as statements. Add what belongs in it.'),
                   ('bullets', [f'{s} [{source(p)}]' for p, s in rest])]
    blocks += gap_blocks(gaps, 'What was not compared with this draft (remove before filing)') + document_blocks(docs)
    answer = (f'**Draft declaration · {case}**\n\n{len(runs)} numbered paragraph(s), word for word from {names}. Nothing was reworded or added.' + (' ' + others if others else '')
              + (f' {len(rest)} sentence(s) of these documents are not in the draft; they are listed at its end.' if rest else '')
              + f' {flagged} review note(s) mark places where another document differs; nothing was changed to reconcile them.'
              + (f' Paragraph(s) {some(map(str, cut))} may be only the end of a sentence; read the note there before you use the draft.' if cut else '') + told_gaps(gaps, 'Not compared, so a review note may be missing') + '\n\n'
              '*A working draft for the applicant and counsel. DENBOX AI does not sign or file, and is not an attorney.*')
    return 'Draft Declaration', blocks, answer


def in_time(runs):
    """In the order of their written dates. A statement without a date stays behind the one before it in its document, or stands first."""
    key, doc, order = '', None, []
    for n, run in enumerate(runs):
        if run['f']['doc_id'] != doc:
            key, doc = '', run['f']['doc_id']
        key = run['date'] or key
        order.append((key, n, run))
    return [run for _, _, run in sorted(order, key=lambda o: o[:2])]


def memo_draft(case, docs, by_id, ctx):
    contra, nexus, runs = ctx['contra'], ctx['nexus'], in_time(told(by_id.values()))
    differ, open_ = not_compared(contra, ctx['unread']), not_analysed(nexus, by_id, ([], [], []))
    blocks = [('note', DISCLAIMER),
              ('h', '1. Purpose and limits'),
              ('p', 'This internal memorandum organises the imported record for counsel. It states what each document says, where documents '
                    'differ, what the nexus analysis found and what remains open. It contains no legal argument, because DENBOX AI cannot yet '
                    'retrieve or verify court and Board decisions and does not cite law from memory.'),
              ('p', 'Parts 3, 4, 6 and 7 come from the contradiction review and the nexus analysis. ' + COMPARED),
              ('h', '2. Statement of facts as stated in the record'),
              ('note', 'Every statement repeats the words of its document. The order follows the dates that are written in the documents; a statement '
                       'without a written date stands behind the one before it in its document.')]
    for run in runs:
        blocks.append(('p', f'{run["f"]["category"]} ({run["f"]["label"]}) states: “{run["text"]}”{cite(run["facts"], by_id)}'))
        if before := begun_before(run, ctx['passages'][run['f']['doc_id']]):
            blocks.append(('note', f'This may be only the end of a sentence. The text before it breaks off: “{before}”.{ALSO if before.endswith(":") else ""} Read both together in the original.'))
    blocks.append(('h', f'3. Points of conflict in the record ({len(contra["items"])})'))
    blocks.append(('note', BY_MODEL))
    blocks.append(('bullets', [f'{c["difference"]} [{source(by_id[c["a"]])} vs {source(by_id[c["b"]])}] — {ASSESS[c["assessment"]]}.'
                               for c in contra['items'] if c['a'] in by_id and c['b'] in by_id] or ['None identified among the assertions that were compared.']))
    blocks += [('note', 'Not everything was compared:'), ('bullets', differ)] if differ else []
    blocks.append(('h', '4. Nexus summary by incident'))
    blocks += [('note', 'Not everything was analysed:'), ('bullets', open_)] if open_ else []
    open_items, gather = [], []
    for n, inc in enumerate(nexus['incidents'], 1):
        a = inc.get('analysis')
        if not a:
            blocks.append(('p', f'Incident {n}, {inc["label"]}: not analysed.'))
            continue
        blocks.append(('p', f'Incident {n}, {inc["label"]}: ground that may be implicated according to the model — {", ".join(a["grounds"])} ({a["inference_level"]}). '
                            f'{BY_MODEL}{a["causal_link"]["text"]}{cite(a["causal_link"]["facts"], by_id)}'))
        open_items += [f'{inc["label"]}: {u}' for u in a['unproven']]
        gather += a['additional_evidence']
    if not nexus['incidents'] and nexus['grouped']:
        blocks.append(('p', 'No incident of harm or threat was found among the indexed assertions.'))
    blocks += [('h', '5. Legal framework'), ('p', AUTHORITY_NOTE)] + retrieved_authorities(docs)
    laws = [d for d in docs if d['category'] == cs.RETRIEVED]
    for d in laws:
        text = ' '.join(p['text'] for p in ctx['passages'][d['id']][:4])
        blocks += [('h2', f'{d["label"]}: {d["filename"].rsplit(".", 1)[0]}'), ('p', 'Text as retrieved: “' + text[:1100] + ('…' if len(text) > 1100 else '') + '”')]
    blocks += [('h', '6. Open points'), ('note', LISTED), ('bullets', list(dict.fromkeys(open_items)) or ['None listed.']),
               ('h', '7. Genuine evidence to look for, if it exists'), ('note', LISTED), ('bullets', list(dict.fromkeys(gather)) or ['None listed.'])]
    blocks += document_blocks(docs)
    answer = (f'**Case preparation memorandum · {case}**\n\nStatement of facts in {len(runs)} paragraph(s), each in the words of its document, '
              f'{len(contra["items"])} point(s) of conflict, {sum(bool(i["analysis"]) for i in nexus["incidents"])} incident(s) summarised, '
              f'{len(laws)} retrieved regulation(s) quoted, and the open points. The points of conflict and the incidents are written by the model.'
              + told_gaps(differ + open_) +
              '\n\n*No legal argument is drafted: court and Board decisions cannot be verified in this build. Not legal advice.*')
    return 'Case Preparation Memorandum', blocks, answer


# ---------------------------------------------------------------- matrix workbook

MATRIX_COLUMNS = ['Incident ID', 'Date (as stated)', 'Location (chosen by the model)', 'Factual allegation', 'Source document', 'Page / paragraph',
                  'Alleged perpetrator (chosen by the model)', 'Protected ground (assessed by the model)', 'Nexus evidence (written by the model)', 'Nature of harm', 'Firsthand witnesses',
                  'Secondary witnesses', 'Medical evidence', 'Police evidence', 'Independent corroboration', 'Country conditions',
                  'Relevant precedent', 'Government response', 'Contradictions (written by the model)', 'Missing evidence (listed by the model)', 'Verification status',
                  'Legal significance (written by the model)']


def write_matrix(path, case, docs, facts, by_id, nexus, contra, unread):
    from openpyxl import Workbook, load_workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter
    book = Workbook()

    def sheet(title, head, rows, widths, first=False):
        ws = book.active if first else book.create_sheet()
        ws.title = title
        ws.append(head)
        for cell in ws[1]:
            cell.font = Font(bold=True, color='FFFFFF')
            cell.fill = PatternFill('solid', fgColor='2F3E55')
            cell.alignment = Alignment(wrap_text=True, vertical='top')
        for row in rows:
            ws.append([safe_cell(x) for x in row])
        for index, width in enumerate(widths, 1):
            ws.column_dimensions[get_column_letter(index)].width = width
        for row in ws.iter_rows(min_row=2):
            for cell in row:
                cell.alignment = Alignment(wrap_text=True, vertical='top')
        ws.freeze_panes = 'B2'
        if rows:
            ws.auto_filter.ref = ws.dimensions
        return ws

    differ, open_ = not_compared(contra, unread), not_analysed(nexus, by_id, ([], [], []))
    joined = lambda values: '; '.join(dict.fromkeys(v for v in values if v)) or 'Not stated'
    conflicts = {}
    for item in contra['items']:
        for side in ('a', 'b'):
            conflicts.setdefault(item[side], []).append(item)
    rows = []
    for n, incident in enumerate(nexus['incidents'], 1):
        fs = [by_id[i] for i in incident['facts'] if i in by_id]
        a = incident.get('analysis') or {}
        from_cat = lambda *cats: '; '.join(dict.fromkeys(source(f) for f in fs if f['category'] in cats)) or 'None imported'
        other = '; '.join(dict.fromkeys(source(f) for f in fs if f['category'] not in
                                        ('Applicant declaration', 'Immigration form', 'Witness declaration', 'Declaration (author unknown)', 'Medical record', 'Police report'))) or 'None imported'
        whose = from_cat('Declaration (author unknown)')
        quoted = lambda *types: ' '.join(f'“{run["text"]}”{cite(run["facts"], by_id)}' for run in told([f for f in fs if f['type'] in types]))
        issues = list({id(c): c for f in fs for c in conflicts.get(f['id'], [])}.values())
        rows.append([
            f'I-{n:02d}', joined(f['date'] for f in fs), joined(f['place'] for f in fs),
            incident['label'] + ': ' + quoted('incident', 'threat'),
            joined(f"{f['label']} {f['filename']}" for f in fs), joined(source(f) for f in fs),
            joined(f['actor'] for f in fs if f['type'] in ('incident', 'threat')),
            (', '.join(a['grounds']) + ' (' + a['inference_level'] + ')') if a else 'Not analysed',
            (a['causal_link']['text'] + cite(a['causal_link']['facts'], by_id)) if a else 'Not analysed',
            quoted('injury') or 'See allegation',
            from_cat('Witness declaration') + ('' if whose == 'None imported' else '. Whose declaration this is, is not known: ' + whose), 'Not determined by DENBOX AI', from_cat('Medical record'), from_cat('Police report'), other,
            'Not researched in this build', 'Not retrieved in this build',
            quoted('official_response') or 'Not stated in indexed evidence',
            ' | '.join(c['difference'] for c in issues) or ('None found, but not everything was compared: see Read me' if differ else 'None identified'),
            '; '.join(a.get('additional_evidence', [])) if a else '',
            'Quotes matched to source text. Documents not authenticated.' + (' Read from a picture: ' + seen + '. Compare important numbers with the original.' if (seen := '; '.join(dict.fromkeys(source(f) for f in fs if cs.marked(f)))) else ''),
            ('Unproven: ' + '; '.join(a['unproven'])) if a and a['unproven'] else ('For counsel to assess' if a else 'Not analysed')])
    sheet('Matrix', MATRIX_COLUMNS, rows, [10, 16, 18, 48, 26, 20, 22, 24, 44, 28, 20, 18, 20, 20, 22, 18, 18, 30, 40, 36, 28, 36], first=True)
    dated = sorted(((date_key(f['date']) or '9999', f) for f in facts if f['date']), key=lambda pair: (pair[0], pair[1]['id']))
    sheet('Chronology', ['Sort key', 'Date (as stated)', 'What the document states', 'Type', 'Source', 'Document'],
          [[k if k != '9999' else 'unreadable', f['date'], f['quote'], f['type'], source(f), f['filename']] for k, f in dated],
          [12, 20, 70, 16, 16, 34])
    sheet('Contradictions', ['Issue', 'Difference (written by the model)', 'Source A', 'Quote A', 'Source B', 'Quote B', 'Preliminary characterisation (by the model)', 'Question for applicant (written by the model)'],
          [[c['issue'], c['difference'], source(by_id[c['a']]), by_id[c['a']]['quote'], source(by_id[c['b']]), by_id[c['b']]['quote'],
            ASSESS[c['assessment']], c['question']] for c in contra['items']],
          [14, 44, 14, 50, 14, 50, 30, 44])
    sheet('Documents', ['ID', 'File', 'Category (suggested)', 'Pages', 'SHA-256', 'Imported', 'Notes'],
          [[d['label'], d['filename'], d['category'], d['pages'], d['sha256'],
            datetime.datetime.fromtimestamp(d['added']).strftime('%Y-%m-%d %H:%M'), (f'ORIGINAL {s.upper()}. ' if (s := cs.state(d)) else '') + d['note'] + ('. ' + cs.CAREFUL if cs.pictured(d['note'], d['pages']) else '')] for d in docs],
          [8, 40, 26, 8, 68, 18, 60])
    sheet('Read me', ['About this workbook'],
          [[DISCLAIMER], ['Dates are shown as written in the documents, and only where one is written: words such as “two days later” are not turned '
                          f'into a date. {len(facts) - len(dated)} of {len(facts)} indexed assertion(s) have no written date and are not in the chronology. '
                          'The sort key is a best-effort reading; dates in other calendars are not converted.'],
           ['Allegations are the words of the documents. The words under “Location” and “Alleged perpetrator” stand in these documents too, but the '
            'model chose them. Nobody checked whether they are the place and the person meant.'],
           [COMPARED],
           ['“None imported” means no document of that category in this case supports the incident; it does not mean no such evidence exists.'],
           [AUTHORITY_NOTE]] + [[line] for line in (['Not everything was compared:'] + differ if differ else []) + (['Not everything was analysed:'] + open_ if open_ else [])] + ([[read]] if (read := from_pictures(docs)) else []), [140])
    book.save(path)
    assert load_workbook(path)['Matrix'].max_row == len(rows) + 1
    return len(rows), len(dated), differ + open_


# ---------------------------------------------------------------- entry

def render(turn_id, kind, case_name, named=()):
    """Create the files for one finished analysis. named: the documents a request gave as the source of a draft. Returns (answer text, [file names])."""
    db = cs.connect()
    try:
        cid = cs.case_id(db, case_name, create=False)
        docs = cs.documents(db, cid)
        facts = cs.facts(db, cid)
        by_id = {f['id']: f for f in facts}
        contra, nexus, adverse = (cs.current(db, cid, k) for k in ('contradictions', 'nexus', 'adversarial'))
        unread = cs.unread(db, cid)
        passages = {d['id']: cs.passages(db, d['id']) for d in docs} if kind in ('declaration', 'memo') else {}
    finally:
        db.close()
    needed = dict(contradictions=[contra], nexus=[nexus], adversarial=[adverse], matrix=[contra, nexus], memo=[contra, nexus], declaration=[contra])[kind]
    if None in needed:
        return ('There is no result for the documents as they are now, so no file was made. The documents of this case changed in the meantime, or the analysis did not come '
                'to an end. Send the same request again.'), []
    Path('artifacts').mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir='artifacts', prefix='making-') as folder:
        made = []
        if kind == 'matrix':
            target = Path(folder) / f'Harbor-{turn_id}.xlsx'
            incidents, dated, gaps = write_matrix(target, case_name, docs, facts, by_id, nexus, contra, unread)
            made.append(target)
            answer = (f'**Corroboration matrix · {case_name}**\n\nThe workbook has {incidents} incident row(s) with every requested '
                      f'column, a chronology of {dated} dated assertion(s){f" ({len(facts) - dated} others have no written date)" if dated < len(facts) else ""}, the contradiction list and the document register. '
                      'Each row names its source pages and paragraphs. Columns that the model filled say so. Columns DENBOX AI cannot fill honestly yet '
                      f'(country conditions, precedent, secondary witnesses) say so instead of guessing.{told_gaps(gaps)}\n\n'
                      '*Not legal advice. Documents are not authenticated by import.*')
        else:
            if kind in ('declaration', 'memo'):
                title, blocks, answer = (declaration_draft if kind == 'declaration' else memo_draft)(case_name, docs, by_id, dict(contra=contra, nexus=nexus, passages=passages, unread=unread, named=named))
            elif kind == 'adversarial':
                title, blocks, answer = adversarial_report(case_name, docs, by_id, adverse, unread, contra, nexus)
            else:
                title, blocks, answer = (contradiction_report if kind == 'contradictions' else nexus_report)(case_name, docs, by_id, contra if kind == 'contradictions' else nexus, unread)
            for suffix, writer in (('.docx', write_docx), ('.pdf', write_pdf)):
                target = Path(folder) / f'Harbor-{turn_id}{suffix}'
                writer(target, title, case_name, blocks)
                made.append(target)
        for item in made:
            assert item.stat().st_size > 0
            item.rename(Path('artifacts') / item.name)
        return answer, [item.name for item in made]

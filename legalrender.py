"""Turn stored case analyses into professional files and a chat summary.

Runs under the app interpreter. Reads only what legalworker.py validated and saved.
Every row and paragraph carries a pointer to the source passage (document, page, paragraph).
"""
import datetime, html, re, runpy, tempfile, types
from pathlib import Path

cs = types.SimpleNamespace(**runpy.run_path('casestore.py'))

BANNER = 'CONFIDENTIAL · DRAFT FOR REVIEW BY THE APPLICANT AND QUALIFIED COUNSEL'
DISCLAIMER = ('Prepared locally by Harbor as an analytical aid. Harbor is not an attorney and this is not legal advice. '
              'Importing a document does not authenticate it. Every statement must be verified by the applicant and '
              'reviewed by qualified counsel before it is relied on or filed. Nothing here predicts an outcome.')
AUTHORITY_NOTE = ('Harbor did not apply any legal authority in this document. It cannot retrieve court or Board decisions '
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

    SimpleDocTemplate(str(path), pagesize=letter, title=title, author='Harbor (local draft)',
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
    read = from_pictures(docs)
    return [('h', 'Documents reviewed'),
            ('table', ['ID', 'File', 'Category (suggested)', 'Pages', 'SHA-256'], rows, [.08, .37, .25, .08, .22]),
            ('note', 'Categories are suggestions from file names and wording. Originals are stored read-only and '
                     'identified by their SHA-256 fingerprint.')] + ([
            ('note', 'These originals can no longer be checked, so statements that cite them rest only on the text stored '
                     'earlier: ' + '; '.join(gone) + '.')] if gone else []) + ([
            ('note', read)] if read else []) + ([
            ('note', 'These scans could not be read completely, so something may be missing in what this report says about them: ' +
                     '; '.join(part) + '.')] if part else [])


MONTHS = {m: i for i, m in enumerate('january february march april may june july august september october november december'.split(), 1)}
MONTHS.update({k[:3]: v for k, v in list(MONTHS.items())})


def date_key(text):
    """Best-effort sortable key for a date as written; '' when it cannot be read."""
    t = text.lower()
    m = re.search(r'\b(\d{4})-(\d{1,2})-(\d{1,2})\b', t)
    if m:
        return '%04d-%02d-%02d' % tuple(map(int, m.groups()))
    m = re.search(r'\b(\d{1,2})(?:st|nd|rd|th)?\s+([a-z]+)\.?,?\s+(\d{4})\b', t)
    if m and m.group(2) in MONTHS:
        return '%04d-%02d-%02d' % (int(m.group(3)), MONTHS[m.group(2)], int(m.group(1)))
    m = re.search(r'\b([a-z]+)\.?\s+(\d{1,2})(?:st|nd|rd|th)?,?\s+(\d{4})\b', t)
    if m and m.group(1) in MONTHS:
        return '%04d-%02d-%02d' % (int(m.group(3)), MONTHS[m.group(1)], int(m.group(2)))
    m = re.search(r'\b([a-z]+)\.?,?\s+(\d{4})\b', t)
    if m and m.group(1) in MONTHS:
        return '%04d-%02d-00' % (int(m.group(2)), MONTHS[m.group(1)])
    m = re.search(r'\b(19|20)\d{2}\b', t)
    return m.group(0) + '-00-00' if m else ''


# ---------------------------------------------------------------- contradictions

def contradiction_report(case, docs, by_id, data):
    items = data['items']
    blocks = [('note', DISCLAIMER),
              ('h', 'Scope and method'),
              ('p', f'Harbor indexed {data["facts"]} factual assertions from {data["documents"]} document(s), each matched '
                    'word-for-word to its source passage, and compared assertions across documents. A difference listed '
                    'here is a point to examine. It is not a finding that anyone was untruthful: dates may be approximate, '
                    'translations and text recognition can introduce errors, and witnesses see events differently.'),
              ('h', f'Potential discrepancies ({len(items)})')]
    lines = []
    if not items:
        blocks.append(('p', 'No cross-document discrepancy was identified among the indexed assertions. This does not '
                            'establish that the documents are consistent; assertions that were not indexed, or that use '
                            'different wording for the same event, may have been missed.'))
    for n, item in enumerate(items, 1):
        a, b = by_id[item['a']], by_id[item['b']]
        blocks += [('h2', f'{n}. {item["issue"].capitalize()}'),
                   ('p', item['difference']),
                   ('table', [f'{source(a)} — {a["filename"]}', f'{source(b)} — {b["filename"]}'],
                    [['“' + a['quote'] + '”', '“' + b['quote'] + '”']], [.5, .5]),
                   ('p', 'Preliminary characterisation: ' + ASSESS[item['assessment']] + '. This is a suggestion for review, not a conclusion.'),
                   ('p', 'Question for the applicant: ' + (item['question'] or 'Please explain the difference in your own words.'))]
        lines.append(f'{n}. **{item["issue"].capitalize()}** — {item["difference"]} *({source(a)} vs {source(b)}; {ASSESS[item["assessment"]].lower()})*')
    blocks += [('note', 'Harbor does not supply explanations and does not change any declaration to remove a difference. '
                        'Only the applicant can explain what happened.')]
    if data.get('batched'):
        blocks.append(('note', 'This case has more assertions than fit in one comparison; they were compared in parts, so '
                               'some cross-part differences may not have been examined.'))
    blocks += document_blocks(docs)
    answer = (f'**Contradiction review · {case}**\n\nCompared {data["facts"]} indexed assertions across {data["documents"]} documents. '
              f'{len(items)} potential discrepanc{"y" if len(items) == 1 else "ies"} found. Each is shown side by side with the original '
              'passages in the attached report.\n\n' + '\n'.join(lines[:12]) +
              ('\n\n…and more in the report.' if len(lines) > 12 else '') +
              '\n\n*These are points to examine, not findings of dishonesty. Not legal advice; documents are not authenticated by import.*')
    return 'Contradiction and Consistency Review', blocks, answer


# ---------------------------------------------------------------- nexus

def nexus_report(case, docs, by_id, data):
    blocks = [('note', DISCLAIMER),
              ('h', 'Scope and method'),
              ('p', 'For each incident Harbor asks what the indexed evidence actually shows about who acted, what they '
                    'knew, what was said, and whether the harm is connected to a protected ground. Statements are tied '
                    'to source passages. Where the evidence does not establish a point, the report says so rather than '
                    'filling the gap. Inferences are labelled as inferences.')]
    lines = []
    for n, incident in enumerate(data['incidents'], 1):
        a = incident.get('analysis')
        blocks.append(('h', f'Incident {n}: {incident["label"]}'))
        blocks.append(('p', 'Indexed evidence for this incident:' + cite(incident['facts'], by_id)))
        if not a:
            blocks.append(('p', 'The analysis for this incident did not complete. Run the nexus analysis again.'))
            continue
        for key, heading in POINT_TITLES:
            blocks += [('h2', heading), ('p', a[key]['text'] + cite(a[key]['facts'], by_id))]
        blocks += [('h2', '6. Protected ground that may be implicated'),
                   ('p', ', '.join(a['grounds']).capitalize() + '. Basis: ' + a['inference_level'] + '.'),
                   ('h2', '7. Evidence supporting the causal connection'),
                   ('p', a['causal_link']['text'] + cite(a['causal_link']['facts'], by_id)),
                   ('h2', '8. Contrary interpretations'),
                   ('p', a['contrary']['text'] + cite(a['contrary']['facts'], by_id)),
                   ('h2', '9. Applicable legal authorities'), ('p', 'Not retrieved. See “Legal authorities” below.'),
                   ('h2', '10. What remains unproven'), ('bullets', a['unproven'] or ['Nothing listed by the analysis.']),
                   ('h2', '11. Additional genuine evidence that could be gathered if it exists'),
                   ('bullets', a['additional_evidence'] or ['Nothing listed by the analysis.'])]
        lines.append(f'{n}. **{incident["label"]}** — ground: {", ".join(a["grounds"])} ({a["inference_level"]}); '
                     f'{len(a["unproven"])} point(s) unproven.')
    if not data['incidents']:
        blocks.append(('p', 'No incident of harm or threat was found among the indexed assertions.'))
    if data.get('truncated'):
        blocks.append(('note', 'More incidents were identified than this build analyses in one run; only the first 12 are shown.'))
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
    answer = (f'**Nexus analysis · {case}**\n\n{len(data["incidents"])} incident(s) analysed against the eleven-point structure. '
              'The attached report ties each statement to its source passage and separates evidence from inference.\n\n' +
              '\n'.join(lines) +
              '\n\n*Legal authorities were not retrieved or verified in this build. Not legal advice; requires review by qualified counsel.*')
    return 'Protected-Ground Nexus Analysis', blocks, answer


def retrieved_authorities(docs):
    found = [d for d in docs if d['category'].startswith('Legal authority')]
    if not found:
        return [('p', 'No authority has been retrieved into this case.')]
    return [('h2', 'Retrieved into this case from official sources'),
            ('bullets', [f'{d["label"]}: {d["filename"].rsplit(".", 1)[0]}. {d["note"]}.' for d in found]),
            ('note', 'Retrieval confirms the published wording on the retrieval date only. It does not establish that a provision applies, '
                     'which version governed on a filing date, or how courts have treated it.')]


# ---------------------------------------------------------------- adversarial review

def adversarial_report(case, docs, by_id, data):
    blocks = [('note', DISCLAIMER),
              ('h', 'Purpose and limits'),
              ('p', 'This review tests the case file from six analytical perspectives so that weaknesses are found before an adjudicator '
                    'finds them. The perspectives are analytical devices. They are not predictions of what any officer, attorney, judge or '
                    'court will decide, and no probability of success is given. Adverse points are stated plainly on purpose.')]
    lines, tally = [], {}
    for view in data['views']:
        blocks += [('h', view['who']), ('note', 'Focus: ' + view['focus'] + '.'), ('h2', 'Concerns')]
        blocks.append(('bullets', [f'[{c["issue"].capitalize()}] {c["text"]}{cite(c["facts"], by_id)}' for c in view['concerns']] or ['None raised.']))
        blocks += [('h2', 'Responses the existing evidence supports'),
                   ('bullets', [r['text'] + cite(r['facts'], by_id) for r in view['responses']] or ['None identified in the indexed evidence.'])]
        for c in view['concerns']:
            tally[c['issue']] = tally.get(c['issue'], 0) + 1
        lines.append(f'- **{view["who"]}** — {len(view["concerns"])} concern(s), {len(view["responses"])} response(s)')
    if data.get('removed_predictions'):
        blocks.append(('note', f'{data["removed_predictions"]} statement(s) were removed because they predicted an outcome or gave a probability.'))
    if data.get('facts_capped'):
        blocks.append(('note', 'This case has more indexed assertions than one review pass can hold; only the first 140 were considered.'))
    blocks += [('h', 'Legal authorities'), ('p', AUTHORITY_NOTE)] + retrieved_authorities(docs) + document_blocks(docs)
    top = ', '.join(f'{k} ({v})' for k, v in sorted(tally.items(), key=lambda kv: -kv[1])[:5]) or 'none'
    answer = (f'**Adversarial review · {case}**\n\nSix analytical perspectives examined the indexed evidence. Most frequent concern areas: {top}.\n\n' +
              '\n'.join(lines) + '\n\nThe attached report states each concern with its source passages, followed by the responses the existing evidence supports.'
              '\n\n*Analytical perspectives, not predictions. No probability of success is given. Legal authorities were not applied. Not legal advice.*')
    return 'Adversarial Case Review', blocks, answer


# ---------------------------------------------------------------- drafting

def conflict_notes(ids, by_id, contra):
    notes = []
    for item in (contra or {}).get('items', []):
        if item['a'] in ids or item['b'] in ids:
            other = by_id.get(item['b'] if item['a'] in ids else item['a'])
            if other:
                notes.append(f'{source(other)} ({other["category"]}) states: “{other["quote"]}” — {item["difference"]}')
    return list(dict.fromkeys(notes))


def declaration_draft(case, docs, by_id, data, ctx):
    blocks = [('note', DISCLAIMER),
              ('note', 'WORKING DRAFT. Harbor reorganised statements already made in the applicant\'s own imported document(s). It added '
                       'no event, date, name, reason or feeling. Bracketed source references and review notes are for checking and must be '
                       'removed before the declaration is finalised. The applicant must read every paragraph, correct anything that is not '
                       'accurate in their own words, and add what is missing. Harbor does not sign, date or file anything.'),
              ('p', 'I, [FULL NAME — to be confirmed by the applicant], declare as follows:')]
    rows, flagged = [], 0
    for n, para in enumerate(data['paragraphs'], 1):
        blocks.append(('p', f'{n}. {para["text"]}{cite(para["facts"], by_id)}'))
        for note in conflict_notes(para['facts'], by_id, ctx['contra']):
            flagged += 1
            blocks.append(('note', f'[REVIEW NOTE for paragraph {n} — not part of the declaration: {note} Harbor has not changed your statement. '
                                   'Confirm in your own words what is accurate.]'))
        for i in para['facts']:
            if i in by_id:
                rows.append([str(n), source(by_id[i]), '“' + by_id[i]['quote'] + '”', 'Source wording kept' if para['verbatim'] else 'Reworded; details checked'])
    blocks += [('p', '[Closing statement under penalty of perjury, date, signature and, if the declaration was read to the applicant in another '
                     'language, the interpreter\'s certificate — to be completed by the applicant with counsel.]'),
               ('h', 'Source table (remove before filing)'),
               ('table', ['¶', 'Source', 'Applicant\'s original words', 'How the paragraph was produced'], rows, [.06, .16, .56, .22]),
               ('note', '“Details checked” means every number, date word, name, side of the body and quotation in the paragraph appears in the '
                        'source words shown. It does not prove the rewording kept the full meaning; compare each paragraph with its source.')]
    blocks += document_blocks(docs)
    answer = (f'**Draft declaration · {case}**\n\n{len(data["paragraphs"])} numbered paragraph(s) built from {data["facts"]} statement(s) in the '
              f'applicant\'s own document(s). {data["written"]} were reworded and passed the detail check; '
              f'{len(data["paragraphs"]) - data["written"]} use the source wording unchanged'
              + (f' ({data["replaced"]} model paragraph(s) were rejected for adding or changing a detail)' if data['replaced'] else '') +
              f'. {flagged} review note(s) mark places where another document differs; nothing was changed to reconcile them.\n\n'
              '*A working draft for the applicant and counsel. Harbor added no facts, does not sign or file, and is not an attorney.*')
    return 'Draft Declaration', blocks, answer


def memo_draft(case, docs, by_id, data, ctx):
    contra, nexus = ctx['contra'] or {}, ctx['nexus'] or {}
    blocks = [('note', DISCLAIMER),
              ('h', '1. Purpose and limits'),
              ('p', 'This internal memorandum organises the imported record for counsel. It states what each document says, where documents '
                    'differ, what the nexus analysis found and what remains open. It contains no legal argument, because Harbor cannot yet '
                    'retrieve or verify court and Board decisions and does not cite law from memory.'),
              ('h', '2. Statement of facts as stated in the record')]
    for para in data['paragraphs']:
        blocks.append(('p', para['text'] + cite(para['facts'], by_id)))
    blocks.append(('note', f'{data["written"]} paragraph(s) were written by the local model and kept because every number, date word, name and '
                           f'quotation in them appears in the cited source words; {len(data["paragraphs"]) - data["written"]} quote the source directly.'))
    blocks.append(('h', f'3. Points of conflict in the record ({len(contra.get("items", []))})'))
    blocks.append(('bullets', [f'{c["difference"]} [{source(by_id[c["a"]])} vs {source(by_id[c["b"]])}] — {ASSESS[c["assessment"]]}.'
                               for c in contra.get('items', []) if c['a'] in by_id and c['b'] in by_id] or ['None identified among the indexed assertions.']))
    blocks.append(('h', '4. Nexus summary by incident'))
    open_items, gather = [], []
    for n, inc in enumerate(nexus.get('incidents', []), 1):
        a = inc.get('analysis')
        if not a:
            continue
        blocks.append(('p', f'Incident {n}, {inc["label"]}: ground that may be implicated — {", ".join(a["grounds"])} ({a["inference_level"]}). '
                            f'{a["causal_link"]["text"]}{cite(a["causal_link"]["facts"], by_id)}'))
        open_items += [f'{inc["label"]}: {u}' for u in a['unproven']]
        gather += a['additional_evidence']
    if not nexus.get('incidents'):
        blocks.append(('p', 'No incident analysis is stored for this case.'))
    blocks += [('h', '5. Legal framework'), ('p', AUTHORITY_NOTE)] + retrieved_authorities(docs)
    for label, name, texts in ctx['authorities']:
        blocks += [('h2', f'{label}: {name}'), ('p', 'Text as retrieved: “' + ' '.join(texts)[:1100] + ('…' if len(' '.join(texts)) > 1100 else '') + '”')]
    blocks += [('h', '6. Open points'), ('bullets', list(dict.fromkeys(open_items))[:24] or ['None listed.']),
               ('h', '7. Genuine evidence to look for, if it exists'), ('bullets', list(dict.fromkeys(gather))[:24] or ['None listed.'])]
    blocks += document_blocks(docs)
    answer = (f'**Case preparation memorandum · {case}**\n\nStatement of facts in {len(data["paragraphs"])} paragraph(s) from {data["facts"]} indexed '
              f'assertion(s), {len(contra.get("items", []))} point(s) of conflict, {len(nexus.get("incidents", []))} incident(s) summarised, '
              f'{len(ctx["authorities"])} retrieved regulation(s) quoted, and the open points.'
              + (f' {data["replaced"]} model paragraph(s) were rejected for adding or changing a detail and replaced with the source wording.' if data['replaced'] else '') +
              '\n\n*No legal argument is drafted: court and Board decisions cannot be verified in this build. Not legal advice.*')
    return 'Case Preparation Memorandum', blocks, answer


# ---------------------------------------------------------------- matrix workbook

MATRIX_COLUMNS = ['Incident ID', 'Date (as stated)', 'Location', 'Factual allegation', 'Source document', 'Page / paragraph',
                  'Alleged perpetrator', 'Protected ground (analysis)', 'Nexus evidence', 'Nature of harm', 'Firsthand witnesses',
                  'Secondary witnesses', 'Medical evidence', 'Police evidence', 'Independent corroboration', 'Country conditions',
                  'Relevant precedent', 'Government response', 'Contradictions', 'Missing evidence', 'Verification status',
                  'Legal significance']


def write_matrix(path, case, docs, facts, by_id, nexus, contra):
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

    joined = lambda values: '; '.join(dict.fromkeys(v for v in values if v)) or 'Not stated'
    conflicts = {}
    for item in (contra or {}).get('items', []):
        for side in ('a', 'b'):
            conflicts.setdefault(item[side], []).append(item)
    rows = []
    for n, incident in enumerate((nexus or {}).get('incidents', []), 1):
        fs = [by_id[i] for i in incident['facts'] if i in by_id]
        a = incident.get('analysis') or {}
        from_cat = lambda *cats: '; '.join(dict.fromkeys(source(f) for f in fs if f['category'] in cats)) or 'None imported'
        other = '; '.join(dict.fromkeys(source(f) for f in fs if f['category'] not in
                                        ('Applicant declaration', 'Immigration form', 'Witness declaration', 'Medical record', 'Police report'))) or 'None imported'
        issues = list({id(c): c for f in fs for c in conflicts.get(f['id'], [])}.values())
        rows.append([
            f'I-{n:02d}', joined(f['date'] for f in fs), joined(f['place'] for f in fs),
            incident['label'] + ': ' + ' '.join(dict.fromkeys(f['summary'] for f in fs if f['type'] in ('incident', 'threat')))[:900],
            joined(f"{f['label']} {f['filename']}" for f in fs), joined(source(f) for f in fs),
            joined(f['actor'] for f in fs if f['type'] in ('incident', 'threat')),
            (', '.join(a['grounds']) + ' (' + a['inference_level'] + ')') if a else 'Not analysed',
            (a['causal_link']['text'] + cite(a['causal_link']['facts'], by_id)) if a else 'Not analysed',
            ' '.join(dict.fromkeys(f['summary'] for f in fs if f['type'] == 'injury')) or 'See allegation',
            from_cat('Witness declaration'), 'Not determined by Harbor', from_cat('Medical record'), from_cat('Police report'), other,
            'Not researched in this build', 'Not retrieved in this build',
            ' '.join(dict.fromkeys(f['summary'] + ' [' + source(f) + ']' for f in fs if f['type'] == 'official_response')) or 'Not stated in indexed evidence',
            ' | '.join(c['difference'] for c in issues) or ('None identified' if contra else 'Not reviewed'),
            '; '.join(a.get('additional_evidence', [])) if a else '',
            'Quotes matched to source text. Documents not authenticated.' + (' Read from a picture: ' + seen + '. Compare important numbers with the original.' if (seen := '; '.join(dict.fromkeys(source(f) for f in fs if cs.marked(f)))) else ''),
            ('Unproven: ' + '; '.join(a['unproven'])) if a and a['unproven'] else ('For counsel to assess' if a else 'Not analysed')])
    sheet('Matrix', MATRIX_COLUMNS, rows, [10, 16, 18, 48, 26, 20, 22, 24, 44, 28, 20, 18, 20, 20, 22, 18, 18, 30, 40, 36, 28, 36], first=True)
    dated = sorted(((date_key(f['date']) or '9999', f) for f in facts if f['date']), key=lambda pair: (pair[0], pair[1]['id']))
    sheet('Chronology', ['Sort key', 'Date (as stated)', 'What the document states', 'Type', 'Source', 'Document'],
          [[k if k != '9999' else 'unreadable', f['date'], f['summary'], f['type'], source(f), f['filename']] for k, f in dated],
          [12, 20, 70, 16, 16, 34])
    sheet('Contradictions', ['Issue', 'Difference', 'Source A', 'Quote A', 'Source B', 'Quote B', 'Preliminary characterisation', 'Question for applicant'],
          [[c['issue'], c['difference'], source(by_id[c['a']]), by_id[c['a']]['quote'], source(by_id[c['b']]), by_id[c['b']]['quote'],
            ASSESS[c['assessment']], c['question']] for c in (contra or {}).get('items', [])],
          [14, 44, 14, 50, 14, 50, 30, 44])
    sheet('Documents', ['ID', 'File', 'Category (suggested)', 'Pages', 'SHA-256', 'Imported', 'Notes'],
          [[d['label'], d['filename'], d['category'], d['pages'], d['sha256'],
            datetime.datetime.fromtimestamp(d['added']).strftime('%Y-%m-%d %H:%M'), (f'ORIGINAL {s.upper()}. ' if (s := cs.state(d)) else '') + d['note'] + ('. ' + cs.CAREFUL if cs.pictured(d['note'], d['pages']) else '')] for d in docs],
          [8, 40, 26, 8, 68, 18, 60])
    sheet('Read me', ['About this workbook'],
          [[DISCLAIMER], ['Dates are shown as written in the documents. The sort key is a best-effort reading; '
                          'dates in other calendars are not converted.'],
           ['“None imported” means no document of that category in this case supports the incident; it does not mean no such evidence exists.'],
           [AUTHORITY_NOTE]] + ([[read]] if (read := from_pictures(docs)) else []), [140])
    book.save(path)
    assert load_workbook(path)['Matrix'].max_row == len(rows) + 1
    return len(rows), len(dated)


# ---------------------------------------------------------------- entry

def render(turn_id, kind, case_name):
    """Create the files for one finished analysis. Returns (answer text, [file names])."""
    db = cs.connect()
    try:
        cid = cs.case_id(db, case_name, create=False)
        docs = cs.documents(db, cid)
        facts = cs.facts(db, cid)
        by_id = {f['id']: f for f in facts}
        contra, _ = cs.latest(db, cid, 'contradictions')
        adverse, _ = cs.latest(db, cid, 'adversarial')
        nexus, _ = cs.latest(db, cid, 'nexus')
        drafts = {k: cs.latest(db, cid, k)[0] for k in ('declaration', 'memo')}
        authorities = [(d['label'], d['filename'].rsplit('.', 1)[0], [p['text'] for p in cs.passages(db, d['id'])[:4]])
                       for d in docs if d['category'].startswith('Legal authority')]
    finally:
        db.close()
    Path('artifacts').mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir='artifacts', prefix='making-') as folder:
        made = []
        if kind == 'matrix':
            target = Path(folder) / f'Harbor-{turn_id}.xlsx'
            incidents, dated = write_matrix(target, case_name, docs, facts, by_id, nexus, contra)
            made.append(target)
            answer = (f'**Corroboration matrix · {case_name}**\n\nThe workbook has {incidents} incident row(s) with every requested '
                      f'column, a chronology of {dated} dated assertion(s), the contradiction list and the document register. '
                      'Each cell points to its source page and paragraph. Columns Harbor cannot fill honestly yet '
                      '(country conditions, precedent, secondary witnesses) say so instead of guessing.\n\n'
                      '*Not legal advice. Documents are not authenticated by import.*')
        else:
            if kind in drafts:
                ctx = dict(contra=contra, nexus=nexus, authorities=authorities)
                title, blocks, answer = (declaration_draft if kind == 'declaration' else memo_draft)(case_name, docs, by_id, drafts[kind], ctx)
            else:
                builder, data = dict(contradictions=(contradiction_report, contra), nexus=(nexus_report, nexus), adversarial=(adversarial_report, adverse))[kind]
                title, blocks, answer = builder(case_name, docs, by_id, data)
            for suffix, writer in (('.docx', write_docx), ('.pdf', write_pdf)):
                target = Path(folder) / f'Harbor-{turn_id}{suffix}'
                writer(target, title, case_name, blocks)
                made.append(target)
        for item in made:
            assert item.stat().st_size > 0
            item.rename(Path('artifacts') / item.name)
        return answer, [item.name for item in made]

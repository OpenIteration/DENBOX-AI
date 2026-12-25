"""Checks plain text the model wrote before it is saved as a file."""
import csv, io, json, re


def bare(answer):
    """An earlier answer without the list of file names, and only the content if it was a text file."""
    answer = re.sub(r'\nFiles: \[.*\]$', '', answer)
    made = re.fullmatch(r'(?:TXT|MD|JSON|CSV) file\s+(`{3,})\n(.*?)\n\1\s*', answer, re.S)
    return made.group(2) if made else answer


def document(answer):
    """(title, paragraphs) of a document that holds an answer of the chat word for word. The marks of Markdown for headings, bold and code are taken away;
    a title is only what the answer itself has as a heading at its start."""
    title, blocks, now, code = '', [], [], False
    for line in re.sub(r'[\x00-\x08\x0b\x0c\x0e-\x1f\ufffe\uffff]', '', answer.replace('\r\n', '\n')).split('\n'):
        if re.match(r'\s*```', line):
            code = not code
            continue
        if not code:
            kept = []   # what stands between ` ` is code: its signs are no marks
            line = re.sub(r'`([^`\n]+)`', lambda m: kept.append(m.group(1)) or '\0%d\0' % (len(kept) - 1), line)
            head = re.fullmatch(r'\s{0,3}#{1,6}\s+(.+?)(?:\s+#+)?\s*', line) or re.fullmatch(r'\s*\*\*([^*]+)\*\*\s*', line)
            line = head.group(1) if head else line
            line = re.sub(r'\*\*(?=\S)(.+?)(?<=\S)\*\*', r'\1', line)
            line = re.sub('\0(\\d+)\0', lambda m: kept[int(m.group(1))], line)
            if head and not title and not blocks and not now and len(line) <= 160:
                title = line
                continue
        if line.strip():
            now.append(line.rstrip())
        elif now:
            blocks.append('\n'.join(now))
            now = []
    if now:
        blocks.append('\n'.join(now))
    return title, blocks


def clean(raw, ext):
    text = raw.strip('\n')
    fenced = re.fullmatch(r'\s*(`{3,})[^\n`]*\n(.*?)\n?\1\s*', text, re.S)
    if fenced:
        text = fenced.group(2)
    elif ext in ('json', 'csv'):
        blocks = re.findall(r'^(`{3,})[^\n`]*\n(.*?)\n\1\s*$', text, re.S | re.M)
        if len(blocks) == 1:
            text = blocks[0][1]
    if not text.strip():
        raise ValueError('The file would be empty.')
    if ext == 'json':
        try:
            json.loads(text)
        except ValueError as e:
            raise ValueError('The JSON has a mistake: ' + str(e))
    if ext == 'csv':
        rows = [r for r in csv.reader(io.StringIO(text)) if r]
        if len({len(r) for r in rows}) != 1:
            raise ValueError('The CSV rows do not all have the same number of columns.')
        out = io.StringIO()
        # A cell a spreadsheet would run as a formula is stored as text instead.
        csv.writer(out, lineterminator='\n').writerows([["'" + c if re.match(r'\s*[=+@-]', c) and not re.fullmatch(r'\s*[+-]?[\d.,]+(e[+-]?\d+)?%?\s*', c, re.I) else c for c in r] for r in rows])
        text = out.getvalue()
    return text.rstrip('\n') + '\n'


def reaches_out(page):
    """Whether a made page holds something that would leave it: a frame, a form, an address on the web, a jump elsewhere. The names that
    say what an SVG or MathML element is are addresses in looks only, and a variable named allocation is not the address bar."""
    return bool(re.search(r'<(?:iframe|form|object|embed|base|link)(?![\w-])|<meta[^>]+http-equiv|window\.open\s*\(|\blocation(?:\.href)?\s*=(?!=)|\bfetch\s*\('
                          r'|https?://(?!www\.w3\.org/(?:2000/svg|1999/xlink|1999/xhtml|1998/Math/MathML|XML/1998/namespace|2000/xmlns/)(?![\w./-]))', page, re.I))


def with_policy(page, meta):
    """The made page with `meta` at its start, behind a doctype of its own: anything before a doctype makes a browser ignore it."""
    # A comment ends at its first "-->": allowed to run on over later ones, a page with a few dozen comments would take for ever to look through.
    start = re.match(r'(?:\s|<!--[^-]*(?:-(?!->)[^-]*)*-->)*<!doctype[^>]*>', page, re.I)
    return '<!doctype html>' + meta + (page[start.end():] if start else page)


def page_only(text):
    """The HTML document alone: from <!doctype or <html to the last </html>. Text a model writes before or after the page
    (a code fence, "How to play" notes) would otherwise show on the page. Unchanged when there is no complete page."""
    start = re.search(r'<!doctype|<html', text, re.I)
    end = text.lower().rfind('</html>')
    return text[start.start():end + 7] if start and end > start.start() else text.strip()

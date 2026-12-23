"""Storage for Harbor's legal case workspaces.

Standard library only, so the same file runs under the app interpreter and the
model interpreter. Everything lives in ./cases: one SQLite file plus an
`originals` folder per case holding read-only copies of what was imported.

Rules this module enforces:
- An imported original is copied once, hashed, made read-only and never rewritten.
- Text is stored per page and paragraph so every later claim can point at a passage.
- A "fact" is only stored together with a verbatim quote found in its passage.
"""
import hashlib, json, os, re, shutil, sqlite3, time, unicodedata
from pathlib import Path

ROOT = Path('cases')
EXTRACTOR = 'facts-v1'
FACT_TYPES = ('incident', 'threat', 'injury', 'identity', 'date', 'relationship', 'political',
              'religious', 'travel', 'official_response', 'other')

SCHEMA = """
create table if not exists cases(id integer primary key, name text unique not null, created real);
create table if not exists documents(id integer primary key, case_id integer not null, label text,
  filename text, sha256 text, bytes integer, category text, pages integer, added real, stored text,
  note text default '', facts_version text default '', unique(case_id, sha256));
create table if not exists passages(id integer primary key, doc_id integer not null, page integer,
  para integer, text text);
create index if not exists passages_by_doc on passages(doc_id, page, para);
create virtual table if not exists passage_index using fts5(text, content='passages', content_rowid='id');
create table if not exists facts(id integer primary key, case_id integer, doc_id integer,
  passage_id integer, quote text, type text, date text, place text, actor text, summary text,
  extractor text);
create table if not exists analyses(id integer primary key, case_id integer, kind text, created real,
  input_hash text, result text);
create table if not exists settings(case_id integer, key text, value text, primary key(case_id, key));
create table if not exists audit(id integer primary key, case_id integer, at real, event text, detail text);
"""

CATEGORY_HINTS = (
    ('Immigration form', r'\bi-?589\b|\bform i-\d+|application for asylum'),
    ('Immigration notice', r'\breceipt notice\b|\bnotice of action\b|\bi-797\b|notice to appear|biometrics'),
    ('Witness declaration', r'witness (statement|declaration)|declaration of (?!the applicant)|affidavit of|i witnessed|i saw'),
    ('Applicant declaration', r'personal (statement|declaration)|declaration of the applicant|my declaration|applicant.s declaration'),
    ('Medical record', r'\bmedical\b|\bhospital\b|\bclinic\b|\bdiagnos|\bdischarge\b|\bphysician\b|\bx-ray\b'),
    ('Police report', r'\bpolice\b|first information report|\bfir\b|incident report'),
    ('Country-condition report', r'country (condition|report)|human rights (report|watch)|amnesty international'),
    ('Legal authority', r'\bmatter of\b|\bf\.\s?(2d|3d|4th)\b|\bu\.s\.c\.|\bc\.f\.r\.'),
    ('Correspondence', r'\bdear\b|\bsincerely\b|\bregards\b'),
)


def connect():
    ROOT.mkdir(exist_ok=True)
    os.chmod(ROOT, 0o700)
    db = sqlite3.connect(ROOT / 'cases.db')
    db.row_factory = sqlite3.Row
    db.executescript(SCHEMA)
    os.chmod(ROOT / 'cases.db', 0o600)
    return db


def norm(text):
    """Normalise for quote matching: Unicode form, quote marks, dashes, whitespace."""
    text = unicodedata.normalize('NFKC', str(text))
    text = text.translate({0x2018: "'", 0x2019: "'", 0x201c: '"', 0x201d: '"', 0x2013: '-', 0x2014: '-',
                           0xa0: ' ', 0xad: None})
    return re.sub(r'\s+', ' ', text).strip()


def log(db, case_id, event, detail=''):
    db.execute('insert into audit(case_id,at,event,detail) values(?,?,?,?)',
               (case_id, time.time(), event, str(detail)[:500]))


def case_id(db, name, create=True):
    name = ' '.join(str(name).split())[:60]
    row = db.execute('select id from cases where name=?', (name,)).fetchone()
    if row:
        return row['id']
    if not create or not name:
        return None
    cid = db.execute('insert into cases(name,created) values(?,?)', (name, time.time())).lastrowid
    log(db, cid, 'case created', name)
    db.commit()
    return cid


def guess_category(filename, text):
    probe = (filename + '\n' + text[:4000]).lower()
    for label, pattern in CATEGORY_HINTS:
        if re.search(pattern, probe):
            return label
    return 'Uncategorized'


def sha256_file(path):
    digest = hashlib.sha256()
    with open(path, 'rb') as handle:
        while block := handle.read(1 << 20):
            digest.update(block)
    return digest.hexdigest()


def state(doc):
    """'' when the kept original is the file that was imported, else 'missing' or 'changed'."""
    path = Path(doc['stored'])
    if path.is_symlink() or not path.is_file():
        return 'missing'
    return '' if path.stat().st_size == doc['bytes'] and sha256_file(path) == doc['sha256'] else 'changed'


def lost(db, cid):
    """{document id: (label, file name, 'missing' or 'changed')} for originals that can no longer back a citation."""
    return {d['id']: (d['label'], d['filename'], s) for d in documents(db, cid) if (s := state(d))}


# ---- macOS itself refuses to read a picture now and then, for seconds or minutes (ocr.py). That says nothing about the page, and it is read when it is tried again.
AGAIN = 'That does not mean that there is no text.'


def refused(pages=None, parts=False):
    """'macOS could not read pages 2, 5 just now', or with `parts` 'macOS could not read parts of …'; without pages it is about a picture. later() finds it again."""
    return 'macOS could not read %s%s just now' % ('parts of ' * parts, 'page%s %s' % ('s' * (len(pages) > 1), ', '.join(map(str, pages))) if pages else 'this picture')


def _pages(said):
    return sorted({n for pages in said for n in (map(int, pages.split(', ')) if pages else [1])})


def later(note):
    """The pages that macOS refused to read, all or in part, from the note caseingest.py wrote; a picture is page 1."""
    return _pages(re.findall(r'macOS could not read (?:parts of )?(?:pages? (\d+(?:, \d+)*)|this picture) just now', note or ''))


def gaps(note):
    """The pages of which parts could not be read, for any reason; a picture is page 1."""
    return _pages(re.findall(r'Parts of (?:pages? (\d+(?:, \d+)*)|this picture) could not be read', note or '') + [str(n) for n in later(note)])


def partly(db, cid):
    """One line for each document of the case with pages that could not be read completely."""
    out, pages = [], lambda g: f"page{'s' * (len(g) > 1)} {', '.join(map(str, g))}"
    for d in documents(db, cid):
        name, wait = f"{d['label']} ({d['filename']}): ", later(d['note'])
        if g := [n for n in gaps(d['note']) if n not in wait]: out.append(name + 'parts of ' + pages(g))
        if wait: out.append(name + 'macOS could not read ' + ('it' if d['filename'].lower().endswith(PICTURES) else pages(wait)) + ' when the file was added. Import the same file again to read it')
    return out


# ---- text read from a picture. One wording for attachments, Knowledge and cases: a lost or wrong character often cannot be noticed (ocr.py)
CAREFUL = 'This text was read from a picture. Single letters or digits can be wrong or missing, even without a warning. Compare important numbers with the original.'
TOLD = ('Single letters or digits in text read from a picture can be wrong or missing, even without a warning. Do not present numbers, names or '
        'dates from it as certain: say that they were read from a picture and should be compared with the original.')
PICTURES = ('.png', '.jpg', '.jpeg', '.webp')


def pictured(note, pages):
    """The pages whose text was read from a picture, from the note caseingest.py wrote. [0]: some, but a note of an older version does not say which."""
    note = note or ''
    if said := re.search(r'text recognition \(OCR\) was used on pages? (\d[\d, -]*)', note):
        return [n for a, b in re.findall(r'(\d+)(?:-(\d+))?', said[1]) for n in range(int(a), int(b or a) + 1)]
    if said := re.search(r'text recognition \(OCR\) was used on (\d+) page\(s\)', note):
        return list(range(1, pages + 1)) if int(said[1]) >= pages else [0]
    return [1] if note.startswith('image; only text recognised') else []


def spans(pages):
    """'page 3', 'pages 1-3, 7' or 'some pages'."""
    runs = []
    for n in sorted(set(pages)):
        if runs and n == runs[-1][1] + 1: runs[-1][1] = n
        else: runs.append([n, n])
    return 'some pages' if 0 in pages else 'page%s %s' % ('s' * (len(set(pages)) > 1), ', '.join('%d-%d' % (a, b) if b > a else str(a) for a, b in runs))


def named(name, pages, label=''):
    """'“scan.pdf”, page 3' or, in a case, 'D1 (scan.pdf), page 3'. A picture has no pages."""
    return ('%s (%s)' % (label, name) if label else '“%s”' % name).replace('*', '') + ('' if name.lower().endswith(PICTURES) else ', ' + spans(pages))


def careful(names, most=5):
    """The note below an answer, or '' when nothing in it was read from a picture."""
    names = list(dict.fromkeys(names))
    return '*%s: %s*' % ('; '.join(names[:most]) + (' and %d more' % (len(names) - most) if len(names) > most else ''), CAREFUL) if names else ''


def marked(row):
    """What the model is told beside one passage (or fact) of a page."""
    pages = pictured(row['note'], row['pages'])
    return 'read from a picture' if row['page'] in pages else 'may have been read from a picture' if 0 in pages else ''


def scans(db, cid, answer=None):
    """The documents of a case read from pictures, for careful(). With `answer`: only the pages it cites, or all of them when it cites none."""
    cited = {}
    for label, page in re.findall(r'\b(D\d+) p\.(\d+)', answer or ''): cited.setdefault(label, set()).add(int(page))
    found = {d['label']: (d['filename'], pages) for d in documents(db, cid) if (pages := pictured(d['note'], d['pages']))}
    if cited: found = {label: (name, use) for label, (name, pages) in found.items() if label in cited and (use := pages if 0 in pages else [n for n in pages if n in cited[label]])}
    return [named(name, pages, label) for label, (name, pages) in found.items()]


def keep(source, stored, digest):
    """Copy an original into the case, read-only, and check the copy."""
    stored.parent.mkdir(parents=True, exist_ok=True)
    if os.path.lexists(stored):
        stored.unlink()   # never through a link
    shutil.copyfile(source, stored)
    os.chmod(stored, 0o400)
    if sha256_file(stored) != digest:
        raise IOError('Stored copy does not match the original')


def add_document(db, cid, source, filename, pages, note='', category=None):
    """Copy `source` into the case as an immutable original and index its text.

    `pages` is a list of pages, each a list of paragraph strings.
    Returns (document row, True if newly added).
    """
    source = Path(source)
    digest = sha256_file(source)
    existing = db.execute('select * from documents where case_id=? and sha256=?', (cid, digest)).fetchone()
    if existing:
        if state(existing):   # the kept original was lost or altered: this identical file takes its place
            keep(source, Path(existing['stored']), digest)
            log(db, cid, 'original put back', existing['label'])
            db.commit()
        return existing, False
    number = db.execute('select count(*) from documents where case_id=?', (cid,)).fetchone()[0] + 1
    label = f'D{number}'
    stored = ROOT / str(cid) / 'originals' / f'{label}-{digest[:12]}{source.suffix.lower()}'
    keep(source, stored, digest)
    text = '\n'.join(p for page in pages for p in page)
    filename = Path(filename).name[:160]
    doc_id = db.execute(
        'insert into documents(case_id,label,filename,sha256,bytes,category,pages,added,stored,note) '
        'values(?,?,?,?,?,?,?,?,?,?)',
        (cid, label, filename, digest, source.stat().st_size, category or guess_category(filename, text), len(pages),
         time.time(), str(stored), note)).lastrowid
    _index(db, doc_id, pages)
    log(db, cid, 'document added', f'{label} {filename} sha256={digest}')
    db.commit()
    return db.execute('select * from documents where id=?', (doc_id,)).fetchone(), True


def read_again(db, doc, pages, note):
    """Put a new reading in the place of one that macOS had refused, unless the new one lacks a page that is there now. Returns whether it did."""
    if not set(later(note)) < set(later(doc['note'])) or len(pages) != doc['pages']:
        return False
    text = '\n'.join(p for page in pages for p in page)
    empty = not db.execute('select 1 from passages where doc_id=?', (doc['id'],)).fetchone()
    for row in passages(db, doc['id']):   # an index beside its table has to be told what it forgets
        db.execute("insert into passage_index(passage_index,rowid,text) values('delete',?,?)", (row['id'], row['text']))
    db.execute('delete from facts where doc_id=?', (doc['id'],))   # they are found anew: facts_version says so
    db.execute('delete from passages where doc_id=?', (doc['id'],))
    _index(db, doc['id'], pages)
    db.execute("update documents set note=?, facts_version='', category=? where id=?",
               (note, guess_category(doc['filename'], text) if empty else doc['category'], doc['id']))
    log(db, doc['case_id'], 'document read again', f"{doc['label']} {doc['filename']}")
    db.commit()
    return True


def _index(db, doc_id, pages):
    for page_number, page in enumerate(pages, 1):
        for para_number, para in enumerate(page, 1):
            pid = db.execute('insert into passages(doc_id,page,para,text) values(?,?,?,?)',
                             (doc_id, page_number, para_number, para)).lastrowid
            db.execute('insert into passage_index(rowid,text) values(?,?)', (pid, para))


def documents(db, cid):
    return db.execute('select * from documents where case_id=? order by id', (cid,)).fetchall()


def passages(db, doc_id):
    return db.execute('select * from passages where doc_id=? order by page,para', (doc_id,)).fetchall()


def ref(row):
    """Human-readable pointer such as 'D2 p.3 ¶4'."""
    return f"{row['label']} p.{row['page']} ¶{row['para']}"


STOP = set('the and for that with this from have has had was were are not but you your his her their they them '
           'what when where which who whom how why did does about into than then there here been being would '
           'could should'.split())


def search(db, cid, query, limit=12):
    """Full-text search over a case's passages, best matches first."""
    words = [w for w in re.findall(r'\w{3,}', query.lower()) if w not in STOP][:24]
    if not words:
        return []
    match = ' OR '.join('"' + w.replace('"', '') + '"' for w in dict.fromkeys(words))
    return db.execute(
        'select p.id,p.page,p.para,p.text,d.label,d.filename,d.category,d.note,d.pages from passage_index '
        'join passages p on p.id=passage_index.rowid join documents d on d.id=p.doc_id '
        'where passage_index match ? and d.case_id=? order by bm25(passage_index) limit ?',
        (match, cid, limit)).fetchall()


def facts(db, cid):
    return db.execute(
        'select f.*,d.label,d.filename,d.category,d.note,d.pages,p.page,p.para,p.text as passage from facts f '
        'join documents d on d.id=f.doc_id join passages p on p.id=f.passage_id '
        'where f.case_id=? order by f.id', (cid,)).fetchall()


def add_fact(db, cid, doc_id, passage, item):
    """Store one extracted fact if its quote really occurs in the passage. Returns True if stored."""
    quote = norm(item.get('quote', ''))
    if len(quote) < 12 or quote not in norm(passage['text']):
        return False
    kind = item.get('type') if item.get('type') in FACT_TYPES else 'other'
    field = lambda key, size: norm(item.get(key) or '')[:size]
    db.execute('insert into facts(case_id,doc_id,passage_id,quote,type,date,place,actor,summary,extractor) '
               'values(?,?,?,?,?,?,?,?,?,?)',
               (cid, doc_id, passage['id'], quote[:400], kind, field('date', 60), field('place', 120),
                field('actor', 160), field('summary', 400), EXTRACTOR))
    return True


def facts_hash(db, cid, extra=''):
    """Fingerprint of the current evidence, used to reuse an analysis until evidence changes."""
    ids = [str(r[0]) for r in db.execute('select id from facts where case_id=? order by id', (cid,))]
    return hashlib.sha256((EXTRACTOR + '|' + ','.join(ids) + '|' + extra).encode()).hexdigest()


def cached(db, cid, kind, input_hash):
    row = db.execute('select result from analyses where case_id=? and kind=? and input_hash=? order by id desc limit 1',
                     (cid, kind, input_hash)).fetchone()
    return json.loads(row['result']) if row else None


def latest(db, cid, kind):
    row = db.execute('select result,input_hash from analyses where case_id=? and kind=? order by id desc limit 1',
                     (cid, kind)).fetchone()
    return (json.loads(row['result']), row['input_hash']) if row else (None, None)


def save_analysis(db, cid, kind, input_hash, result):
    db.execute('insert into analyses(case_id,kind,created,input_hash,result) values(?,?,?,?,?)',
               (cid, kind, time.time(), input_hash, json.dumps(result)))
    log(db, cid, 'analysis saved', kind)
    db.commit()


CHECKED_WORDS = set('one two three four five six seven eight nine ten eleven twelve twenty thirty forty fifty hundred thousand first second third '
                    'january february march april may june july august september october november december monday tuesday wednesday '
                    'thursday friday saturday sunday left right never always only'.split())
OPENERS = set('the a an on in at after before during when while then later this that these those there it he she they we my his her their our '
              'its i one two three because as although however also by for from with without to of and but or if so not no since until '
              'according both each some several all any another other'.split())


def unsupported(text, sources, allowed=()):
    """Words in drafted `text` that its cited `sources` do not contain: every number, date word, side, name and quotation.
    An empty list means the paragraph adds no such detail. This checks details, not meaning."""
    source = norm(' '.join(sources)).lower()
    words = set(re.findall(r"[^\W_]+", source)) | {w.lower() for w in allowed}
    bad = []
    for token in re.findall(r"[^\W_]+", norm(text)):
        low = token.lower()
        if low in words:
            continue
        if any(ch.isdigit() for ch in token):
            if re.sub(r'(st|nd|rd|th)$', '', low) not in words:
                bad.append(token)
        elif low in CHECKED_WORDS:
            bad.append(token)
        elif token[0].isupper() and len(token) > 2 and low not in OPENERS:
            bad.append(token)
    for quoted in re.findall(r'"([^"]{12,})"', norm(text)):
        if quoted.lower().rstrip('.,;:!? ') not in source:
            bad.append('"' + quoted[:60] + '"')
    return list(dict.fromkeys(bad))


def find_quote(db, cid, quote, exclude_doc=None):
    """Return references of every passage containing `quote` verbatim (after normalisation)."""
    target = norm(quote)
    hits = []
    for row in db.execute('select p.page,p.para,p.text,d.label,d.id as doc_id from passages p '
                          'join documents d on d.id=p.doc_id where d.case_id=?', (cid,)):
        if row['doc_id'] != exclude_doc and target in norm(row['text']):
            hits.append(ref(row))
    return hits

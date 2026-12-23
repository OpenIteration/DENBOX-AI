"""Notes: a sample connection for DENBOX AI.

DENBOX AI starts this program and talks to it in lines of JSON: MCP over standard input and output. The program ends when its
input ends. It reads and writes only its own folder, which DENBOX AI gives it as HOME, and never uses the network.
"""
import json, os, pathlib, re, sys

FOLDER = pathlib.Path(os.environ['HOME']) / 'notes'
TEXT = {'type': 'string'}


def path(title):
    """The file of a note. The title becomes a plain file name, so it cannot point to another folder."""
    name = re.sub(r'[^\w -]', '', title).strip()[:80]
    if not name:
        raise ValueError('A note needs a title with letters or digits.')
    return FOLDER / (name + '.txt')


def list_notes():
    titles = sorted(f.stem for f in FOLDER.glob('*.txt'))
    return '\n'.join(titles) or 'There are no notes yet.'


def read_note(title):
    f = path(title)
    if not f.is_file():
        raise ValueError('There is no note called “%s”.' % f.stem)
    return f.read_text('utf-8')


def add_note(title, text):
    f = path(title)
    if len(text) > 20000:
        raise ValueError('A note can have 20,000 characters at most.')
    FOLDER.mkdir(exist_ok=True)
    try:
        with open(f, 'x', encoding='utf-8') as out:   # x: never writes over a note that is there
            out.write(text)
    except FileExistsError:
        raise ValueError('There is already a note called “%s”.' % f.stem)
    return 'Saved as “%s”.' % f.stem


# name: (what runs, what the model reads about it, its inputs)
TOOLS = {
    'list_notes': (list_notes, 'List the titles of the saved notes.', {}),
    'read_note': (read_note, 'Read one note.', {'title': TEXT}),
    'add_note': (add_note, 'Save a new note. A note that is already there is not changed.', {'title': TEXT, 'text': TEXT}),
}


# ---- MCP: the same in every connection

def answer(method, params):
    if method == 'initialize':
        return {'protocolVersion': '2025-06-18', 'capabilities': {'tools': {}}, 'serverInfo': {'name': 'notes', 'version': '1.0'}}
    if method == 'ping':
        return {}
    if method == 'tools/list':
        return {'tools': [{'name': n, 'description': about, 'inputSchema': {'type': 'object', 'properties': inputs, 'required': list(inputs)}} for n, (_, about, inputs) in TOOLS.items()]}
    if method == 'tools/call':
        try:
            run, _, inputs = TOOLS[params['name']]
            given = params.get('arguments') or {}
            text, failed = run(**{k: str(given[k]) for k in inputs}), False
        except KeyError as e:
            text, failed = 'Unknown tool or missing input: %s' % e, True
        except (ValueError, OSError) as e:
            text, failed = str(e), True
        return {'content': [{'type': 'text', 'text': text}], 'isError': failed}
    return None


for line in sys.stdin:
    message = json.loads(line)
    if 'id' in message:   # a message without a number wants no answer
        result = answer(message.get('method'), message.get('params') or {})
        reply = {'result': result} if result is not None else {'error': {'code': -32601, 'message': 'Not supported'}}
        print(json.dumps({'jsonrpc': '2.0', 'id': message['id'], **reply}), flush=True)

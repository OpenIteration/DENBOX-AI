"""Repository: a sample connection for DENBOX AI.

It lets the agent look into one git repository: the open project, if the owner allows this connection to read it. DENBOX AI then
gives the folder as DENBOX_PROJECT. The program reads files that git keeps track of, and the branch and the local record of
commits. It does not start git, because a repository can make git start other programs. It writes nothing and never uses the
network, so it needs no account and no token.
"""
import fnmatch, hashlib, json, os, pathlib, re, struct, sys, time

TEXT, NUMBER = {'type': 'string'}, {'type': 'integer'}
SECRET = ('.env', '.env.*', '*.pem', '*.key', '*.p12', '*.pfx', 'id_rsa*', 'id_ed25519*', 'id_ecdsa*', '.netrc', '.npmrc', '.pypirc', 'credentials', 'credentials.*', 'secrets.*')


def root():
    folder = os.environ.get('DENBOX_PROJECT')
    if not folder:
        raise ValueError('The project may not be read. The owner can allow it: Preferences, Tools, Edit, “Files of the open project”, Read only.')
    folder = pathlib.Path(folder).resolve()
    git = folder / '.git'
    if git.is_symlink() or not git.is_dir():
        raise ValueError('The open project is not the top folder of a git repository.')
    return folder


def inside(name):
    """A file of .git. A link is refused, because it could lead out of the repository."""
    f = root() / '.git' / name
    if f.resolve() != f:
        raise ValueError('This repository uses links in .git, which this sample does not follow.')
    return f


def tracked():
    """The files git keeps track of, from its index (versions 2 and 3). Without links, other repositories inside it and files that hold secrets."""
    f = inside('index')
    if not f.exists():
        return []
    data = f.read_bytes()
    mark, version, count = struct.unpack('>4sII', data[:12])
    if mark != b'DIRC' or version not in (2, 3) or hashlib.sha1(data[:-20]).digest() != data[-20:]:   # also not one with SHA-256
        raise ValueError('The index of this repository has a form this sample does not know.')
    names, at = [], 12
    for _ in range(count):
        mode, flags = struct.unpack('>I', data[at + 24:at + 28])[0], struct.unpack('>H', data[at + 60:at + 62])[0]
        start = at + (64 if flags & 0x4000 else 62)
        end = data.index(b'\0', start)
        name = data[start:end].decode('utf-8', 'replace')
        if mode >> 12 == 8 and not any(fnmatch.fnmatch(part.lower(), s) for part in name.split('/') for s in SECRET):   # 8: a plain file
            names.append(name)
        at += (end - at + 8) // 8 * 8
    return sorted(set(names))


def text_of(name):
    folder = root()
    f = folder / name
    if name not in tracked():
        raise ValueError('“%s” is not a file this connection may read. It reads only files that git keeps track of, and none that usually hold passwords.' % name[:200])
    if f.resolve() != f or not f.is_file():   # it became a link, or it is gone
        raise ValueError('“%s” is not there as a plain file.' % name[:200])
    if f.stat().st_size > 1_000_000:
        raise ValueError('“%s” is larger than 1 MB.' % name[:200])
    data = f.read_bytes()
    if b'\0' in data:
        raise ValueError('“%s” is not a text file.' % name[:200])
    return data.decode('utf-8', 'replace')


def list_files(folder=''):
    folder = folder.strip('/').removeprefix('.')
    names = [n for n in tracked() if not folder or n.startswith(folder + '/')]
    return '\n'.join(names[:500]) + ('\n[%d more files. Ask for one folder.]' % (len(names) - 500) if len(names) > 500 else '') or 'There are no such files.'


def read_file(path, start=1):
    lines, start = text_of(path).splitlines(), max(1, start)
    part = lines[start - 1:start + 399]
    return '\n'.join('%d\t%s' % (n, l[:2000]) for n, l in enumerate(part, start)) + ('\n[Goes on. The file has %d lines.]' % len(lines) if start + 399 < len(lines) else '')


def search(text):
    if len(text) < 2:
        raise ValueError('Search for at least two characters.')
    found = []
    for name in tracked():
        try:
            lines = text_of(name).splitlines()
        except (ValueError, OSError):
            continue
        for n, line in enumerate(lines, 1):
            if text.lower() in line.lower():
                found.append('%s:%d: %s' % (name, n, line.strip()[:300]))
                if len(found) == 100:
                    return '\n'.join(found) + '\n[Only the first 100 places.]'
    return '\n'.join(found) or 'Not found.'


def history(count=20):
    """The record git keeps on this Mac of what the branch pointed to. A fresh copy of a repository has one line only."""
    head = inside('HEAD').read_text().strip()
    log, out = inside('logs/HEAD'), []
    for line in reversed(log.read_text('utf-8', 'replace').splitlines() if log.is_file() else []):
        m = re.match(r'\w+ (\w+) .*? (\d+) [+-]\d{4}\t(.*)', line)   # the name and mail address in the middle are left out
        if m and len(out) < min(max(1, count), 100):
            out.append('%s  %s  %s' % (m[1][:10], time.strftime('%Y-%m-%d %H:%M', time.gmtime(int(m[2]))), m[3][:300]))
    return 'On %s\n%s' % (head.removeprefix('ref: refs/heads/'), '\n'.join(out) or 'No local record of commits.')


# name: (what runs, what the model reads about it, its inputs, how many of them are needed)
TOOLS = {
    'list_files': (list_files, 'List the files of the repository that git keeps track of.', {'folder': TEXT}, 0),
    'read_file': (read_file, 'Read a text file of the repository, 400 lines at a time.', {'path': TEXT, 'start': NUMBER}, 1),
    'search': (search, 'Find a piece of text in the files of the repository.', {'text': TEXT}, 1),
    'history': (history, 'The branch, and the newest commits recorded on this Mac.', {'count': NUMBER}, 0),
}


# ---- MCP: the same in every connection

def answer(method, params):
    if method == 'initialize':
        return {'protocolVersion': '2025-06-18', 'capabilities': {'tools': {}}, 'serverInfo': {'name': 'repository', 'version': '1.0'}}
    if method == 'ping':
        return {}
    if method == 'tools/list':
        return {'tools': [{'name': n, 'description': about, 'inputSchema': {'type': 'object', 'properties': inputs, 'required': list(inputs)[:needed]}} for n, (_, about, inputs, needed) in TOOLS.items()]}
    if method == 'tools/call':
        try:
            run, _, inputs, _ = TOOLS[params['name']]
            given = params.get('arguments') or {}
            text, failed = run(**{k: int(given[k]) if inputs[k] is NUMBER else str(given[k]) for k in inputs if k in given}), False
        except (KeyError, TypeError) as e:
            text, failed = 'Unknown tool or missing input: %s' % e, True
        except (ValueError, OSError, struct.error) as e:
            text, failed = str(e), True
        return {'content': [{'type': 'text', 'text': text}], 'isError': failed}
    return None


for line in sys.stdin:
    message = json.loads(line)
    if 'id' in message:   # a message without a number wants no answer
        result = answer(message.get('method'), message.get('params') or {})
        reply = {'result': result} if result is not None else {'error': {'code': -32601, 'message': 'Not supported'}}
        print(json.dumps({'jsonrpc': '2.0', 'id': message['id'], **reply}), flush=True)

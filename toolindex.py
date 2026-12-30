"""What DENBOX AI can do, as a list that can be searched: a record for each tool that a model can use, and for each place in the app a person can go to. The list runs nothing. Whoever wants to use a
tool asks gate() right before, and it is run where it always was (agent.py, work.py, extend.py). Those keep their own rules, and nothing here loosens one.
Names: work.read_file and agent.read.read_file are two tools with two sets of inputs, though both are called read_file where they run. A description comes from whoever made the tool. It is
looked at as words only: it gives no right, and saying “best tool” often does not bring it to the top."""
import collections, hashlib, json, os, pathlib, re, runpy, secrets, sqlite3, threading, time
HERE = pathlib.Path(__file__).resolve().parent
KINDS = ('tool', 'action', 'code')   # what a model can use, where a person can go, a place in the source. Only the first is ever handed to a model
FIELDS = dict(id=str, version=int, kind=str, name=str, about=str, aliases=list, input=dict, output=dict, engines=list, modes=list, scope=str, grant=str, data=str, network=str, effect=str, cost=str, cancel=str, timeout=(int, type(None)), idempotent=bool,
              evidence=str, failures=list, recovery=str, owner=str, test=str, on=bool)
ID = re.compile(r'[A-Za-z0-9_-]{1,60}(?:\.[A-Za-z0-9_:/-]{1,130}){1,3}'); OUTCOMES = ('completed', 'refused', 'failed', 'unknown', 'cancelled')
SHORT, FEW, LARGE = 160, 12, 60000
FILLER = frozenset('the and for with this that from into what which can you please how are was does its use der die das und mit für ein eine von'.split())   # say nothing about what is wanted


class Refused(ValueError):
    """The text is for the owner."""


def clean(s, n): return ' '.join(re.sub(r'[\x00-\x1f\x7f-\x9f\u200b-\u200f\u2028-\u202e\u2060-\u2069\ufeff]', ' ', str(s)).split())[:n]
def mark(r): return hashlib.sha256(json.dumps({k: v for k, v in r.items() if k != 'on'}, sort_keys=True).encode()).hexdigest()
def words(s): return re.findall(r'[^\W_]+', re.sub(r'(?<=[a-z0-9])(?=[A-Z])', ' ', s).casefold())


def record(**v):
    """A whole record, or an error. What was not said is said as not known, never guessed."""
    r = dict(dict(version=1, kind='tool', aliases=[], input=dict(type='object', properties={}), output={}, engines=[], modes=[], scope='', grant='', data='unknown', network='unknown', effect='unknown', cost='unknown', cancel='unknown', timeout=None, idempotent=False,
                  evidence='', failures=[], recovery='', owner='', test='', on=True), **v)
    if set(r) != set(FIELDS) or not all(isinstance(r[k], t) and (t is not int or type(r[k]) is int) for k, t in FIELDS.items()): raise Refused('A tool is described in a form that is not known.')
    if not ID.fullmatch(r['id']) or r['kind'] not in KINDS or len(json.dumps(r['input'])) > LARGE: raise Refused('A tool has a name or inputs that cannot be used.')
    r['about'], r['aliases'] = clean(r['about'], 700), [clean(a, 40) for a in r['aliases'] if isinstance(a, str)][:12]; return r


class Index:
    """In memory, made anew when it is needed. The words are searched by SQLite; what may be used is decided before anything is ranked."""
    def __init__(self):
        self.db, self.lock = sqlite3.connect(':memory:', check_same_thread=False), threading.RLock()
        self.db.executescript('''pragma temp_store=memory; create table r(n integer primary key, id text unique, kind text, live integer, grants text, scope text, mark text, body text);
            create table m(n integer, mode text, primary key(n,mode)) without rowid; create table e(n integer, engine text, primary key(n,engine)) without rowid;
            create virtual table f using fts5(name, aliases, about, content='', contentless_delete=1);''')

    def add(self, rows):
        """All of them or none. A name that is taken is an error: two tools never share one."""
        with self.lock, self.db:
            for r in rows:
                m = mark(r)
                try: n = self.db.execute('insert into r(id,kind,live,grants,scope,mark,body) values(?,?,?,?,?,?,?)', (r['id'], r['kind'], r['on'], r['grant'], r['scope'], m, json.dumps(r))).lastrowid
                except sqlite3.IntegrityError: raise Refused('Two tools have the same name: %s. Neither was added.' % r['id'][:80])
                self.db.executemany('insert or ignore into m values(?,?)', [(n, x) for x in r['modes']]); self.db.executemany('insert or ignore into e values(?,?)', [(n, x) for x in r['engines']])
                self.db.execute('insert into f(rowid,name,aliases,about) values(?,?,?,?)', (n, ' '.join(words(r['name'] + ' ' + r['id'].rpartition('.')[2])), ' '.join(words(' '.join(r['aliases']))), ' '.join(dict.fromkeys(words(r['about'][:400])))))   # each word of a description once: repeating it wins nothing
        return self

    def remove(self, i):
        with self.lock, self.db:
            row = self.db.execute('select n from r where id=?', (i,)).fetchone()
            if row:
                for t, k in (('f', 'rowid'), ('m', 'n'), ('e', 'n'), ('r', 'n')): self.db.execute('delete from %s where %s=?' % (t, k), row)
        return bool(row)

    def change(self, r): self.remove(r['id']); return self.add([r])
    def switch(self, i, on):
        with self.lock, self.db: self.db.execute('update r set live=? where id=?', (bool(on), i))

    def get(self, i):
        with self.lock: row = self.db.execute('select body,live,mark from r where id=?', (i,)).fetchone()
        return dict(json.loads(row[0]), on=bool(row[1]), mark=row[2]) if row else None

    def __len__(self): return self.db.execute('select count(*) from r').fetchone()[0]

    def why(self, r, mode=None, engine=None, grants=(), scope=None):
        """Why this cannot be used here and now, or ''."""
        if not r['on']: return 'It is switched off or not there.'
        if mode is not None and r['modes'] and mode not in r['modes']: return 'It does not belong to this kind of task.'
        if engine is not None and r['engines'] and engine not in r['engines']: return 'The engine of this model cannot use it.'
        if r['scope'] and scope is not None and r['scope'] != scope: return 'It belongs to another project.'
        if r['grant'] and r['grant'] not in grants: return 'You have not allowed it: ' + r['grant'] + '.'
        return ''

    def find(self, text, limit=FEW, kind='tool', mode=None, engine=None, grants=(), scope=None, all_=False):
        """Short descriptions of what fits best, best first. Only what can be used here, unless all_: then the reason stands with it (for the owner's page)."""
        ws = [w for w in dict.fromkeys(words(str(text)[:1000])) if (len(w) > 1 or w.isdigit()) and w not in FILLER][:24]
        if not ws or not 1 <= limit <= 100: return []
        use, got = [], ' and r.kind=?'; args = [' OR '.join('"%s"*' % w if len(w) > 3 else '"%s"' % w for w in ws), kind]
        if not all_:
            got += ' and r.live and (r.grants="" or r.grants in (%s))' % ','.join('?' * len(grants)); args += list(grants)
            if scope is not None: got += ' and r.scope in ("",?)'; args.append(scope)
            if mode is not None: got += ' and (not exists(select 1 from m where m.n=r.n) or exists(select 1 from m where m.n=r.n and m.mode=?))'; args.append(mode)
            if engine is not None: got += ' and (not exists(select 1 from e where e.n=r.n) or exists(select 1 from e where e.n=r.n and e.engine=?))'; args.append(engine)
        with self.lock: rows = self.db.execute('select r.body,r.live,r.mark from f join r on r.n=f.rowid where f match ?' + got + ' order by bm25(f,8.0,4.0,1.0),r.id limit ?', (*args, limit)).fetchall()
        for body, live, m in rows:
            r = dict(json.loads(body), on=bool(live)); use.append(dict(id=r['id'], name=r['name'], about=r['about'][:SHORT], owner=r['owner'], mark=m, **(dict(kind=r['kind'], network=r['network'], effect=r['effect'], grant=r['grant'], why=self.why(r, mode, engine, grants, scope)) if all_ else {})))
        return use

    def whole(self, ids, **now):
        """The inputs of the few that were chosen. One that went away meanwhile is not in the answer."""
        out = []
        for i in list(ids)[:FEW]:
            r = self.get(i)
            if r and r['kind'] == 'tool' and not self.why(r, **now): out.append(dict(id=i, name=r['name'], input=r['input'], output=r['output'], mark=r['mark']))
        return out

    def gate(self, i, args, seen, until=None, **now):
        """Right before a tool is run: it is still there, still the one that was looked at, still allowed, and the inputs fit. Returns the name it runs under. Raises Refused."""
        r = self.get(i)
        if not r or r['kind'] != 'tool': raise Refused('This tool is no longer there. Nothing was done.')
        if r['mark'] != seen: raise Refused('This tool was changed since it was chosen. Nothing was done; it has to be looked at again.')
        if why := self.why(r, **now): raise Refused(why + ' Nothing was done.')
        if r['grant'] and until is not None and time.time() > until: raise Refused('What you allowed has run out. Nothing was done.')
        fits(args, r['input']); return r['name']


def fits(v, schema, at='The inputs', deep=0):
    """The part of JSON Schema that the tools here use. A rule that is not known is not passed over: then nothing is run."""
    if deep > 8: raise Refused('The inputs are nested too deeply.')
    kinds = dict(string=str, integer=int, number=(int, float), boolean=bool, object=dict, array=list, null=type(None)); t = schema.get('type')
    if odd := set(schema) - {'type', 'properties', 'required', 'additionalProperties', 'enum', 'items', 'description', 'title', 'default', 'examples', '$schema', 'minimum', 'maximum', 'minLength', 'maxLength', 'maxItems', 'minItems', 'format'}: raise Refused('%s have a rule that is not known here (%s).' % (at, clean(sorted(odd)[0], 30)))
    if t is not None and not any(k in kinds and isinstance(v, kinds[k]) and not (isinstance(v, bool) and k in ('integer', 'number')) for k in (t if isinstance(t, list) else [t])): raise Refused('%s: expected %s.' % (at, t))
    if 'enum' in schema and v not in schema['enum']: raise Refused('%s: this value is not possible.' % at)
    if type(v) in (int, float) and not schema.get('minimum', v) <= v <= schema.get('maximum', v): raise Refused('%s: outside what is possible.' % at)
    if isinstance(v, str) and not schema.get('minLength', 0) <= len(v) <= schema.get('maxLength', len(v)) or isinstance(v, list) and not schema.get('minItems', 0) <= len(v) <= schema.get('maxItems', len(v)): raise Refused('%s: too short or too long.' % at)
    if isinstance(v, dict):
        known = schema.get('properties') or {}
        if lost := [k for k in schema.get('required') or [] if k not in v]: raise Refused('Missing input: %s.' % clean(lost[0], 60))
        if schema.get('additionalProperties') is False or known:
            if more := [k for k in v if k not in known]: raise Refused('There is no input called “%s”.' % clean(more[0], 60))
        for k, x in v.items(): fits(x, known.get(k) or {}, 'The input “%s”' % clean(k, 60), deep + 1)
    if isinstance(v, list) and isinstance(schema.get('items'), dict):
        for x in v[:1000]: fits(x, schema['items'], at, deep + 1)


class Receipts:
    """What became of each use, for one run: begun, and then exactly one ending. One that never ended is unknown, not done. No inputs and no results are kept."""
    def __init__(self): self.rows = collections.OrderedDict()
    def begin(self, tool): i = 'X-' + secrets.token_hex(6); self.rows[i] = dict(id=i, tool=tool, at=time.time(), state='unknown', proof=''); return i
    def end(self, i, state, proof=''):
        if state not in OUTCOMES: raise Refused('That is no ending.')
        if self.rows[i]['state'] != 'unknown': raise Refused('This use has ended already.')
        if state == 'completed' and not proof: state, proof = 'unknown', 'The program that ran it gave no result.'   # a claim is no receipt
        self.rows[i].update(state=state, proof=clean(proof, 200), took=round(time.time() - self.rows[i]['at'], 3)); return self.rows[i]
    def view(self): return list(self.rows.values())


# ---------- the real ones
def bare(p):
    """The top level of a file of this app that only lists things, with the environment as it was."""
    had = dict(os.environ)
    try: return runpy.run_path(str(HERE / p))
    finally: os.environ.clear(); os.environ.update(had)


AWAY = {'web_search': 'the services named in Preferences, Privacy', 'open_page': 'each site after you approved it', 'read_page': 'the site of the page'}
def built():
    """The tools that are part of DENBOX AI, read from the files that hand them to a model. Nothing is listed that is not there."""
    g, w, out = bare('agentworker.py'), bare('work.py'), []; own = ['bundled', 'llama']
    def put(group, tools, modes, **more):
        for t in tools:
            f = t['function']; n = f['name']; look = group in ('agent.read', 'agent.finish') or n.startswith(('list_', 'read_', 'search', 'look', 'calculate', 'web_search'))
            out.append(record(id=group + '.' + n, name=n, about=f['description'], input=f['parameters'], output=dict(type='text'), modes=modes, engines=own + ['omlx'], owner=group.split('.')[0] + ('.py' if '.' in group or group == 'work' else ''), effect='none' if look else more['effect'], idempotent=look, network=AWAY.get(n, 'none') if group in ('work', 'web') else 'none',
                              cancel='Stop ends it', cost='one step of the task', evidence='the steps of the task', failures=['refused', 'failed', 'stopped'], recovery='The model is told why and can try another way.', **{k: v for k, v in more.items() if k != 'effect'}))
    of = lambda part: [m for m, (tools, _) in g['MODES'].items() if part[0] in tools]
    put('agent.read', g['READ'], of(g['READ']), effect='none', data='files of the project', grant='project', test='tests/test_agent.py'); put('agent.change', g['WRITE'], of(g['WRITE']), effect='changes files of the project; each change can be taken back', data='files of the project', grant='project', test='tests/test_agent.py')
    put('agent.run', g['RUN'], of(g['RUN']), effect='runs a program in the project after your yes', data='files of the project', grant='project', test='tests/test_agent.py'); put('agent.finish', g['DONE'], list(g['MODES']), effect='none', data='the report', test='tests/test_agent.py')
    put('web', g['BROWSE'], ['Browse'], effect='acts on a page', data='the open page', grant='web', test='tests/test_gate.py'); put('mac', g['COMPUTER'], ['Computer'], effect='acts in an app you approved', data='the window of the app', grant='apps', test='tests/test_gate.py')
    put('work', w['TOOLS'], ['Work'], effect='writes only in the folder of the task', data='the folder of the task', test='tests/test_work.py')
    out.append(record(id='compute.inspect', name='compute.inspect', kind='action', about='Shows the settings, engine and limits that apply to a chat, and what the engine really used.', aliases=['compute', 'threads', 'context', 'memory'], input=dict(type='object', properties={}, additionalProperties=False), output=dict(fields=['runtime', 'scope', 'requested', 'accepted', 'observed', 'units', 'reason']), data='settings of the open chat', network='none', effect='none', idempotent=True, evidence='what the engine reported', recovery='What is not known is shown as unknown.', owner='compute.py', test='tests/test_compute.py'))
    for i, n, a, more in PLACES: out.append(record(id='app.' + i, name=n, kind='action', about=a, aliases=more.split(), data='on this Mac', network='none', effect='opens a page', idempotent=True, owner='the app', evidence='the page that opens'))
    return out


PLACES = (('compute', 'Compute', 'Settings for one answer, one chat or one model: length of the conversation, threads, how varied it writes.', 'speed gpu cpu temperature threads'), ('team', 'Team', 'One AI model works in two to four roles, one after the other.', 'agents planner writer reviewer roles'),
          ('lab', 'Model Lab', 'Your own versions of a model, from your instructions, files or examples.', 'train training lora adapter finetune personal'), ('knowledge', 'Knowledge', 'Answers from your documents, with sources.', 'documents files sources pdf search'), ('assistants', 'Assistants', 'Instructions and documents for a kind of task.', 'instructions persona style'),
          ('models', 'Models', 'Get, test and choose AI models.', 'download model huggingface gguf mlx choose'), ('tools', 'Tools', 'Connect programs and services that a task may use.', 'mcp plugin connect server'), ('privacy', 'Privacy', 'What leaves this Mac, and to whom.', 'internet data cloud'))


def connected(offer):
    """Tools of connections the owner switched on (extend.py): only what is offered in this project now."""
    out = []
    for n, t in offer.items():
        if n: out.append(record(id='extend.%s.%s' % (t['link'], re.sub(r'[^A-Za-z0-9_:/-]', '_', n)[:120]), name=n, about=t['about'], aliases=[t['label'], t['tool']], input=t['schema'], modes=['Agent'], owner=t['label'], grant='project', data='what the model writes into the inputs', network=t['where'] if t['where'].startswith('https') or t['net'] else 'none', effect='what that program does', cancel='Stop ends the waiting', evidence='the record in Preferences, Tools', failures=['refused', 'failed', 'stopped', 'unknown'], recovery='Look at the other program before trying again.', test=''))
    return out


def nearest(task, tools):
    """The order in which connected tools are taken when there are more than a model gets: what fits the task first, the rest as they were. tools: [(name, label, about)]."""
    x = Index().add([record(id='t.%d' % i, name=n, about=a, aliases=[l]) for i, (n, l, a) in enumerate(tools)]); first = [int(r['id'][2:]) for r in x.find(task, 100)]; seen = set(first); return first + [i for i in range(len(tools)) if i not in seen]

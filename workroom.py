"""Tasks that DENBOX works through alone, started in a chat. work.py does the work; this file puts it into the place of the agent (agent.py), so that there is
one task at a time, one Stop, one Pause, one way to ask and one record. Everything here but the thread of a task runs on the main thread of the app.

A task keeps its files and its state in checkpoints/<number>/work. They are erased with its message, like the undo copies of the other tasks. When the app was closed
in the middle, the message says so at the next start, and "Continue" goes on with what had been found, after a new yes."""
import json, os, pathlib, re, runpy, shutil, threading, time, types, urllib.parse
P = pathlib.Path
HERE = P(__file__).resolve().parent
WORK = runpy.run_path(str(HERE / 'work.py'))
MODE, STATE = 'Work', '.denbox-task.json'
READS = ('text', 'pdf', 'office')   # kinds of attachments (attachments.py) that work.py can read
OPS = ('add', 'result', 'show', 'source', 'searching', 'searchuse', 'searchdrop', 'searchtry', 'searchpage')   # what do() answers
NAMES = dict(web_search='work_search', read_page='work_page', list_files='work_files', read_file='work_file', search_files='work_find', write_file='work_write', calculate='work_sum', run_python='work_program')
many = WORK['many']

PUBLIC, SEARCH = WORK['WEB'], runpy.run_path(str(P(__file__).resolve().with_name('searchers.py')))
TRIAL = 'opening hours of a public library'   # what “Try it” searches for

def target(step):
    """What a step was about, in one line: the name of a file and not what stands in it, and nothing of a program. That can be opened (body)."""
    return {'run_python': '', 'write_file': step['what'] if 'body' in step else step['what'].split(' ')[0]}.get(step['do'], step['what'])


def steps_of(st):
    """The steps of a task as agent.py keeps and shows them. The words come from the record of the program, never from what the model says it did."""
    out = []
    for s in st['steps']:
        came = s['tries'][-1]['came'] if s['tries'] else ''
        state = {'working': 'working', 'done': 'done', 'waiting': 'skipped'}.get(s['state'], 'declined' if s['do'] != 'run_python' and WORK['turned_down'](s) else 'failed')
        out.append(dict(n=len(out) + 1, name=NAMES[s['do']], target=target(s), body=s.get('body', ''), said='', state=state, detail=came.replace('The owner', 'You').replace('the owner', 'you')))
    return out


def facts_of(st):
    """What stands under the result as recorded by the program: [text, [[name, note]]]."""
    out, tell = [], lambda n, one, more, names=(): n and out.append([many(n, one) if n == 1 or more is None else '%d %s' % (n, more), [[str(a), str(b)] for a, b in names]])
    tell(len(st['sources']), 'page was read', 'pages were read', [(s['url'], 'read on %s%s' % (s['at'], ', page from ' + s['when'] if s['when'] else '')) for s in st['sources']])
    lost = [s for s in st['sent'] if s.get('left') and s.get('came', '').startswith('The search did not answer')]
    tell(len(lost), 'search was tried and got no answer', 'searches were tried and got no answer', [(s['words'], 'to ' + ', '.join(s['to'])) for s in lost])
    sent = [s for s in st['sent'] if s.get('left') and s not in lost]
    tell(len(sent), 'search left this Mac', 'searches left this Mac', [(s['words'], 'to ' + ', '.join(s['to'])) for s in sent])
    sums = [r for r in st['results'] if r['sure'] and not r.get('head')]
    tell(len(sums), 'sum was calculated by the program', 'sums were calculated by the program', [('%s = %s' % (r['how'], r['value']), '') for r in sums[-12:]])
    if own := [r for r in st['results'] if r.get('head')]: out.append([WORK['by_model'](own).rstrip('.'), []])
    tell(len(st['files']), 'file was written', 'files were written', [(f['name'], 'new') for f in st['files']])
    asked = [q for q in st['asked'] if q['kind'] != 'start']
    tell(len(asked), 'question was put to you', 'questions were put to you', [(q['title'], 'you said yes' if q['yes'] else 'not answered' if q['yes'] is None else 'you said no') for q in asked])
    if st['held']: out.append(['The answer of the AI model was not backed, so it is not given as a result', []])
    for r in st['remarks']: out.append([r, []])
    return out


def noted(state, steps):
    """The record under the report, for agent.py: [dict(text, names)]."""
    kept = next((s['facts'] for s in steps or [] if s.get('facts') is not None), None)
    out = [dict(text='Stopped before the end', names=[])] if state in ('stopped', 'failed', 'interrupted') else []
    if kept is None: return out + [dict(text=many(len(steps or []), 'step') + ' in this record', names=[])]
    return out + [dict(text=t, names=[[n[:300], note] for n, note in names]) for t, names in kept] or [dict(text='Nothing was looked up, calculated or written', names=[])]


def told(st):
    """What stands in the chat as the answer. Only a result that is backed comes as one."""
    if st['state'] == 'done': return st['text']
    parts = [st.get('text') or ('You stopped this task. What was found so far is kept.' if st['state'] == 'stopped' else 'No answer came out of this.')]
    if st['open']: parts.append('**Not settled**\n\n' + '\n'.join('- ' + o for o in st['open']))
    return '\n\n'.join(parts)


class Works:
    """agent: the Agent of agent.py, whose place a task takes. staged(): the attachments in the message box; taken(ids) removes them. show(path) shows a file in the
    Finder, link(address) opens a page in the owner's browser. model and web: for tests with made-up ones. vault(): the Keychain (extend.py), store(): the settings (store.py), both for the search service of the owner."""
    def __init__(self, agent, agents, staged=lambda: [], taken=lambda ids: None, show=lambda p: None, link=lambda a: None, drafts='drafts', model=None, web=None, sandbox=WORK['own_sandbox'], limits=None, vault=None, store=None):
        self.agent, self.staged, self.taken, self.show, self.link, self.drafts, self.model, self.web, self.sandbox, self.limits, self.vault, self.store = agent, staged, taken, show, link, P(drafts), model, web or self.searched, sandbox, limits, vault, store
        self.work = None
        agent.far.setdefault(MODE, None)   # a task outside a project, with a pause; how it is started is start() below
        setattr(agents['noted'], MODE, noted); setattr(agents['fit'], MODE, self.fit)   # the words for its record and the check of the model, which agent.py asks for by the name of the mode
        self.recover()

    def folder(self, run): return P('checkpoints') / str(int(run)) / 'work'

    def state(self, run):
        try: st = json.loads((self.folder(run) / STATE).read_text(encoding='utf-8'))
        except (OSError, ValueError): return None
        return st if isinstance(st, dict) and st.get('v') == 2 else None

    def recover(self):
        """The app was closed in the middle of a task: what stands in its message until the owner goes on."""
        db = self.agent.db
        for run, in db.execute("select id from agent_runs where mode=? and state='interrupted' and answer like 'The app closed%'", (MODE,)).fetchall():
            st = self.state(run)
            if st:
                steps = steps_of(st); done = sum(s['state'] == 'done' for s in steps)
                says = 'DENBOX AI was closed before this task was finished. %s Press “Continue this task” to go on from there. You are asked again before anything leaves this Mac.' % ('%s done, and what came out of %s is kept.' % ('1 step was' if done == 1 else '%d steps were' % done, 'it' if done == 1 else 'them') if done else 'Nothing had been done yet.')
                steps.append(self.closing(st))
            else: steps, says = [], 'DENBOX AI was closed before this task was finished, and its notes cannot be read. Start it again.'
            db.execute('update agent_runs set answer=?,steps=?,noted=1 where id=?', (says, json.dumps(steps), run))
        db.commit()

    @staticmethod
    def closing(st): return dict(n=len(st['steps']) + 1, name='work_check', target='', said='', state='done', detail='', facts=facts_of(st))

    @staticmethod
    def fit(model, can):
        """Why this model cannot do such a task, for the owner, or ''."""
        if model.get('runtime') not in ('bundled', 'llama', 'omlx'): return 'Tasks that DENBOX does alone need a model that DENBOX AI runs itself on this Mac. Choose one in Preferences, Models.'
        if can.get('tools') is False: return 'This model failed the tool test on this Mac, so it cannot work through a task alone. Chats still work. Choose another model in Preferences, Models.'
        if can.get('tools') is not True and model['runtime'] != 'omlx': return 'This model has not been tested with tools on this Mac, so it is not known whether it can work through a task alone. Chats still work. Choose another model, or test it first, in Preferences, Models.'
        return ''

    # ---- main thread
    def start(self, task, resume=None):
        """Starts a task, or goes on with one. In that case `task` is either the old request or something the owner adds, such as the answer to a question."""
        agent, Problem = self.agent, self.agent.Problem
        task = str(task).strip()[:6000]
        if agent.busy(): raise Problem('The agent is already working. Stop it or wait.')
        if not task: raise Problem('Write a task first.')
        cards, state = self.staged(), None
        if other := [c['name'] for c in cards if c.get('kind') not in READS]: raise Problem('A task cannot read “%s” yet. It reads text, tables, Word, Excel, PowerPoint and PDF files. Remove it, or send this as a normal message.' % other[0])
        if resume is not None:
            row = agent.one(int(resume)); state = row and row['mode'] == MODE and self.state(resume)
            if not state: raise Problem('This task was already continued further down, or its notes are gone. Start it again.')
        web, db = self.web(), agent.db   # a search service that cannot be used is said before anything begins
        run = db.execute("insert into agent_runs(folder,task,mode,state,started) values(?,?,?,'running',?)", (MODE, task, MODE, time.time())).lastrowid
        home, new, ours, moved, brought = self.folder(run), False, False, False, []
        try:
            new = not os.path.lexists(home.parent)
            home.parent.mkdir(parents=True, exist_ok=True)
            if state: os.replace(self.folder(resume), home); moved = True
            else: home.mkdir(); ours = True
            for c in cards: self.bring(c, home.resolve(), brought)
            agent.stopping.clear(); agent.holding.clear()
            this = dict(id=run, root=None, task=task, mode=MODE, steps=[], saved=[], allowed=set(), status='Starting', stream='', waiting=None, refused=[], tools={}, skills=[], open={})
            maker = self.model or (lambda **k: WORK['Model'](env=agent.env, **k))
            model = maker(stop=agent.stopping, tell=lambda text: self.tell(this, text), born=agent.born)
            gate = WORK['GATE']['Gate'](agent.stopping, agent.journal, run, agent.holding, *((self.limits or {}).get(k, WORK[k.upper()]) for k in ('actions', 'seconds')), engine='DENBOX')   # the class that work.py knows, so that it knows its refusals too
            w = WORK['Work'](task, home.resolve(), lambda **shown: self.ask(this, w, shown), model, web, gate=gate, stop=agent.stopping, hold=agent.holding, state=WORK['taken_up'](state) if state else None, tell=lambda **v: self.tell(this, v['doing'], w), sandbox=self.sandbox())
            w.hears()   # what was added before the app was closed comes first
            if state and task != state['task'] and task not in state['said'][-1:] and not (task == (db.execute('select task from agent_runs where id=?', (int(resume),)).fetchone() or [''])[0] and task in state['said']): w.adds(task)   # “Continue” sends the words of the message itself: they are known
            w.save()   # from here on it can be taken up again
            db.commit()
        except Exception as e:
            # nothing has begun: what was made here goes again, and the notes and files of the earlier task go back to where they were
            try:
                for p in brought: p.unlink(missing_ok=True)
                if moved: os.replace(home, self.folder(resume))
                elif ours: shutil.rmtree(home, ignore_errors=True)
                if new: home.parent.rmdir()
            except OSError: pass
            db.rollback()
            if isinstance(e, OSError): raise Problem('The files for this task could not be prepared. Check the free space on this Mac.')
            raise
        this['hand'] = types.SimpleNamespace(gate=gate, where=lambda: '', done=lambda: None, task=task)
        agent.run, agent.proc, self.work = this, None, w
        agent.last = None
        threading.Thread(target=self.go, args=(this, w, [c['id'] for c in cards]), daemon=True).start()
        return agent.view()

    def bring(self, card, home, brought):
        """A copy of an attached file, under its own name, in the folder of the task. A long name is shortened before its ending, which says what the file is."""
        full = P(card['name']).name.lstrip('.')
        kind = P(full).suffix if len(P(full).suffix) <= 10 else ''
        name = WORK['line'](full[:len(full) - len(kind)], 90 - len(kind)) + WORK['line'](kind) or 'file'
        stem, dot, end = name.rpartition('.')
        n, to = 1, home / name
        while os.path.lexists(to): n += 1; to = home / ('%s (%d)%s%s' % (stem or end, n, dot if stem else '', end if stem else ''))
        brought.append(to)   # noted before: a copy that breaks off leaves a part of the file
        shutil.copyfile(self.drafts / P(card['file']).name, to, follow_symlinks=False)
        if card.get('kind') == 'text':   # programs and the steps of a task read UTF-8: this copy is written so, the owner's file stays as it is
            text, table = WORK['_of']('attachments.py')['plain'](to.read_bytes())
            if table: to.write_bytes(text.encode('utf-8'))

    # ---- the search service that the owner may add: one at a time. Its key lies in the Keychain and nowhere else
    def choice(self):
        p = self.store().prefs if self.store else {}
        return p.get('search.service') or '', p.get('search.address') or ''

    def searched(self):
        """The web of the next task: the service of the owner first, then the sources that need no key."""
        kind, address = self.choice()
        try: return PUBLIC['Web'](SEARCH['chosen'](dict(searx=address) if kind == 'searx' else dict(service=kind) if kind else {}, lambda name: self.vault().get('search.' + name), PUBLIC['SERVICES']))
        except SEARCH['Trouble'] as e: raise self.agent.Problem('%s See Preferences, Privacy, “Web search”.' % e)
        except Exception as e:
            if type(e).__name__ != 'Trouble': raise   # the Keychain says it in the same way
            raise self.agent.Problem('The key of your search service could not be read from the Keychain. See Preferences, Privacy, “Web search”.')

    def searching(self):
        """What Preferences show. The key itself is never handed to the page."""
        kind, address = self.choice()
        name = 'SearXNG at ' + address.split('://')[-1] if kind == 'searx' else SEARCH['KEYED'].get(kind, {}).get('name', '')
        return dict(kind=kind, name=name, most=WORK['GATE']['SEARCHES'], standard=[s['name'] for s in PUBLIC['SERVICES']], offers=[*(dict(kind=k, **{x: v[x] for x in ('name', 'told', 'setup', 'terms', 'privacy')}) for k, v in SEARCH['KEYED'].items()),
                    dict(kind='searx', name='SearXNG', told='Whoever runs it sees the search words and your internet address, and passes the words to other search engines.', setup='A free program that you or somebody you know runs on a computer. It has to give answers as JSON. Not for public ones whose owner you have not asked.', terms='', privacy='')])

    def use(self, kind, given):
        """Takes a service into use: the key goes into the Keychain first, and only then the choice counts. The key of the one before is removed."""
        Problem, given = self.agent.Problem, str(given or '').strip()
        if kind == 'searx':
            try: given = SEARCH['searx_address'](given)
            except SEARCH['Trouble'] as e: raise Problem(str(e))
            if len(given) > 120: raise Problem('That address is too long.')
        elif kind not in SEARCH['KEYED']: raise Problem('DENBOX does not know that search service.')
        elif not SEARCH['KEY'].fullmatch(given): raise Problem('That does not look like a key. Copy it once more from the page of %s.' % SEARCH['KEYED'][kind]['name'])
        else:
            try: self.vault().put('search.' + kind, given)
            except Exception: raise Problem('The key could not be saved in your Keychain, so nothing was changed.')
        before = self.choice()[0]
        self.store().setting('search.address', given if kind == 'searx' else ''); self.store().setting('search.service', kind)
        if before != kind: self.drop(before)

    def drop(self, kind):
        if kind not in SEARCH['KEYED']: return
        try: self.vault().drop('search.' + kind)
        except Exception: raise self.agent.Problem('%s is no longer used, but its key could not be removed from the Keychain. Look for “DENBOX AI connection” in the app Keychain Access.' % SEARCH['KEYED'][kind]['name'])

    def trial(self):
        """One search on the word of the owner, beside the window."""
        web = self.web()
        def work():
            s = web.services[0]
            try: n = len(s['ask'](TRIAL)); says = '%s answered with %s.' % (s['name'], WORK['many'](n, 'result')) if n else '%s answered, but found nothing.' % s['name']
            except Exception as e: says = str(e) if type(e).__name__ == 'Trouble' else '%s did not answer.' % s['name']
            self.agent.dev.emit({'notice': says})
        threading.Thread(target=work, daemon=True).start()

    OPS = OPS

    def do(self, op, a):
        """What the page asks for beyond start, stop, pause and answers, which are the agent's."""
        agent = self.agent
        if op.startswith('search'):
            if op == 'searchuse': self.use(a.get('kind'), a.get('given'))
            if op == 'searchdrop':
                self.store().setting('search.service', ''); self.store().setting('search.address', '')
                for kind in SEARCH['KEYED']: self.drop(kind)   # every one: after a backup came back no service is in use, and a key can still be there
            if op == 'searchtry': self.trial()
            if op == 'searchpage':   # only the pages that stand in searchers.py
                u = SEARCH['KEYED'].get(a.get('kind'), {}).get(a.get('page') if a.get('page') in ('terms', 'privacy') else '')
                if not u: raise agent.Problem('There is no such page.')
                self.link(u)
            return self.searching()
        if op == 'add':
            text = str(a.get('text', '')).strip()[:2000]
            if not agent.run or agent.run['mode'] != MODE or agent.run.get('over') or not self.work: raise agent.Problem('The task has ended. Use “Continue” below its result to add this.')
            if text and not self.work.add(text): raise agent.Problem('The task has ended. Use “Continue” below its result to add this.')
            return True
        run = int(a['run'])
        row = agent.one(run)
        if not row or row['mode'] != MODE: raise agent.Problem('That task is no longer listed.')
        st = self.state(run)
        if op == 'result': return dict(steps=row['steps'], state=row['state'], kept=bool(st), files=self.made(run, st), sources=[dict(title=s['title'], url=s['url'], at=s['at'], when=s['when'], quote=s.get('quote', ''), opens=self.opens(s['url'])) for s in st['sources']] if st else [])
        if not st: raise agent.Problem('The notes of this task are gone.')
        if op == 'show':
            if a.get('name') not in [f['name'] for f in self.made(run, st)]: raise agent.Problem('This file is no longer there.')
            self.show((self.folder(run) / a['name']).resolve())
        if op == 'source':   # only an address that was really read, and only by its number: the page cannot make up one
            n = a.get('n')
            if type(n) is not int or not 0 <= n < len(st['sources']): raise agent.Problem('That source is not in the record.')
            u = st['sources'][n]['url']
            if not self.opens(u): raise agent.Problem('This address may do more than show a page, so DENBOX does not open it again.')
            self.link(u)
        return True

    @staticmethod
    def opens(address):
        """Whether a source gets a button. The owner's browser is signed in at many places: an address that acts, and was allowed once in the task, would act there again."""
        return urllib.parse.urlsplit(address).scheme == 'https' and not WORK['GATE']['acting'](address)

    def made(self, run, st):
        out = []
        for f in (st or {}).get('files', []):
            p = self.folder(run) / f['name']
            if p.is_file() and not p.is_symlink():
                text = 'This is not a text file, so it is not shown here. It can be opened from the Finder.' if f.get('binary') else p.read_bytes()[:3000].decode('utf-8', 'replace') + ('\n\n[Only the beginning is shown here. Open the file from the Finder to read all of it.]' if p.stat().st_size > 3000 else '')
                out.append(dict(name=f['name'], size=p.stat().st_size, text=text))
        return out

    # ---- the thread of the task
    def tell(self, run, doing, w=None):
        run['status'] = doing
        if w: run['steps'] = steps_of(w.st)
        self.agent.push(run)

    def ask(self, run, w, shown):
        """A question of the task to the owner. One that was open when the task was paused is put again afterwards: nobody had answered it."""
        agent, kind = self.agent, shown.pop('kind')
        run['steps'] = steps_of(w.st)
        last = next((s for s in w.st['steps'][::-1] if s['state'] == 'working'), None)
        step = run['steps'][last['n'] - 1] if last else dict(n=0)
        if kind == 'start': shown['task'], shown['first'] = '\n'.join([w.st['task'], *w.own()]), [NAMES[last['do']], target(last)] if last else None   # the page has the words for it, the same as for the steps
        else: shown.update(yes='Yes, this once', note=' '.join(x for x in (shown.pop('why', ''), 'It goes to %s.' % shown['where'] if shown.get('where') and shown['where'] not in str(shown.get('note')) else '', shown.get('note', '')) if x))
        doing = run['status']
        while True:
            reply = agent.question(run, step, kind, **shown)
            if reply is not None:
                self.tell(run, 'Working' if doing.startswith('Waiting') else doing)   # not “Waiting for you” any more
                return reply[0] is True, False, reply[2]
            try: w.gate.check()   # waits until the owner goes on
            except Exception:
                if agent.stopping.is_set(): return False, False, ''

    def go(self, run, w, cards):
        answer, state = '', 'failed'
        try:
            if cards: self.agent.onmain(lambda: self.taken(cards))
            st = w.go()
            answer, state = told(st), st['state']
            if state == 'done' and st['held']: state = 'partly'
        except Exception as e:   # nothing that goes wrong here may leave the app busy for good
            answer = 'The task ended because of a fault in DENBOX AI (%s). What was found so far is kept.' % type(e).__name__
            w.model.close()
        run['over'] = True
        if self.agent.stopping.is_set(): state = 'stopped'
        run['steps'] = steps_of(w.st) + [self.closing(w.st)]
        self.work = None
        self.agent.emit({'agent': {'ended': (run, answer, state)}})

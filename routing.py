"""Which model answers: one decision for every way a request starts (docs/MODEL_HUB.md). The owner may choose a model for a project and a
kind of task, or for one message. Sending, Regenerate, Edit, a branch, a scheduled task, voice chat and the agent all ask decide(), and the
page shows its result before anything is sent. A model that was chosen and cannot answer is never replaced by another one: decide() then
returns no model and says why. Only models DENBOX runs itself can be chosen here, so no choice made here sends anything anywhere."""
import json, pathlib, runpy

TASKS = ('chat', 'documents', 'coding')
SAY = dict(chat='chats', documents='messages with documents', coding='coding and agent tasks')
FOLDER = 'folder:'
_AGENT = runpy.run_path(str(pathlib.Path(__file__).with_name('agent.py'))); FIT, UNPROVEN = _AGENT['fit'], _AGENT['unproven']
DOUBT = 'This model has not done coding tasks reliably in the tests of DENBOX AI, so check its work with care.'


def name(key, entry=None):
    """A short name for the owner, also for a model that is gone."""
    e = entry or {}
    return (str(e.get('repo') or e.get('model') or str(key or '').split('@')[0].replace('__', '/')).split('/')[-1] + (' · ' + str(e['variant']) if e.get('variant') else ''))[:80]


def where(scope):
    return '' if not scope else 'the folder “%s”' % scope.rstrip('/').split('/')[-1] if scope.startswith(FOLDER) else 'the case “%s”' % scope[6:].strip() if scope.startswith('Case: ') else 'the project “%s”' % scope


class Routes:
    def __init__(self, db, hub, prefs=lambda: {}, ceiling=lambda: None):
        self.db, self.hub, self.prefs, self.ceiling, self.tried = db, hub, prefs, ceiling, set()
        db.execute("create table if not exists routes(scope text,task text,key text,name text,primary key(scope,task))"); db.commit()

    # ---------- what the owner chose
    def set(self, scope, task, key):
        """Chooses the model of a project (or '' for everywhere) for a kind of task; '' takes the choice back."""
        if not isinstance(scope, str) or len(scope) > 1100 or task not in TASKS or not isinstance(key, str): raise ValueError('That choice was not understood. Nothing was changed.')
        if not key: self.db.execute('delete from routes where scope=? and task=?', (scope, task))
        else:
            e = self.hub.installed().get(key); bad = self.unfit(key, e, task)
            if bad: raise ValueError(bad)
            self.db.execute('insert or replace into routes values(?,?,?,?)', (scope, task, key, name(key, e)))
        self.db.commit()

    def unfit(self, key, e, task):
        """Why this model cannot do this kind of task at all, or ''."""
        if not e or e.get('state') != 'READY' or not self.hub.ENGINE['own'](e.get('runtime')): return 'That model is not ready on this Mac. Check it in Preferences, Models.'
        return self.able(dict(e, key=key)) if task == 'coding' else ''

    def able(self, e):
        """Why this model cannot do tasks in a project, or ''. A task in an app or on the web needs another test: see outside in view()."""
        return FIT(e, self.hub.TESTED['look'](e.get('key'), e)['can'], 'Agent')

    def doubt(self, task, m):
        """What the owner reads before a task in a project with a model that was not tried with such tasks, or failed some of them. It stops nothing."""
        return DOUBT if task == 'coding' and m and not self.hub.TESTED['coded'](m) else ''

    def outside(self, task, m):
        """For tasks in apps and on the web: why this model cannot do them, or what to know before."""
        can = self.hub.TESTED['look'](m.get('key'), m)['can'] if task == 'coding' and m else {}
        return dict(outside=FIT(m, can, 'Browse'), unproven=UNPROVEN(m, can)) if task == 'coding' and m else dict(outside='', unproven='')

    def all(self, folder=None):
        """The page with the choices: every project, what is chosen there, and which models can be chosen."""
        have = self.hub.installed(); rows = {}
        for s, t, k, n in self.db.execute('select scope,task,key,name from routes order by scope'):
            rows.setdefault(s, {})[t] = dict(key=k, name=n, bad=bool(t in TASKS and self.unfit(k, have.get(k), t)))
        names = [p for p, in self.db.execute("select distinct project from rooms where trashed=0 and project<>'' order by project collate nocase")]
        scopes = dict.fromkeys(['', *names, *([FOLDER + str(folder)] if folder else []), *rows])
        return dict(scopes=[dict(id=s, name=where(s) and where(s)[4].upper() + where(s)[5:], set=rows.get(s, {})) for s in scopes],
                    models=[dict(key=k, name=name(k, e), tasks=[t for t in TASKS if not self.unfit(k, e, t)]) for k, e in have.items() if not self.unfit(k, e, 'chat')])

    # ---------- the decision
    def kind(self, room, files=(), turn=None):
        """chat or documents: files with the message, a chat of an assistant with documents, Knowledge, a legal case."""
        project, helper = self.db.execute('select project,assistant from rooms where id=?', (room,)).fetchone() or ('', None)
        if files or (project or '').startswith('Case: ') or self.prefs().get('knowledge') == '1': return 'documents'
        docs = self.db.execute('select docs from assistants where id=?', (helper,)).fetchone() if helper else None
        if docs and docs[0] != '[]': return 'documents'
        sent = self.db.execute('select attached from turns where id=? and room=?', (turn, room)).fetchone() if type(turn) is int else None
        return 'documents' if sent and sent[0] not in (None, '', '[]') else 'chat'

    def picked(self, turn):
        """The model the owner chose for one message only. It stays with that message: retrying, editing and branching keep it."""
        row = self.db.execute('select pick from turns where id=?', (turn,)).fetchone() if type(turn) is int else None
        return row and row[0] or ''

    def decide(self, room, task, app, once=None, turn=None, scope=None, anyway=False, have=None, fits=None, able=True):
        """The model for one request. app: the model chosen for everything (hub.active()). once: a model for this message only, '' for the
        usual one; None takes what the message `turn` had. scope: instead of the project of the chat ('' for everywhere, or a folder). able: whether the test for tools counts; DENBOX CompControl asks for a test of its own. Returns model (None if it cannot answer), source, about, why, key, name, fit."""
        key = self.picked(turn) if once is None else once; source, at, kept = 'once', '', ''
        if not key:
            if scope is None: scope = (self.db.execute('select project from rooms where id=?', (room,)).fetchone() or [''])[0] or ''
            for at in dict.fromkeys((scope, '')):
                row = self.db.execute('select key,name from routes where scope=? and task=?', (at, task)).fetchone()
                if row: key, kept = row; source = 'project' if at else 'task'; break
        if not key: return dict(model=app or None, source='app', about='', why='', key=(app or {}).get('key'), name=name((app or {}).get('key'), app), fit=None)
        have = self.hub.installed() if have is None else have; e = have.get(key) if isinstance(key, str) else None
        said = name(key, e) if e else kept or name(key); about = 'only for this message' if source == 'once' else 'chosen for %s%s' % (SAY[task], ' in ' + where(at) if at else '')
        out = dict(model=None, source=source, about=about, why='', key=key if isinstance(key, str) else '', name=said, fit=None)
        if self.unfit(key, e, 'chat'):
            return dict(out, why='That model is no longer ready on this Mac, so nothing was asked: “%s”, %s. No other model was used instead. Choose another one, or check it in Preferences, Models.' % (said, about))
        bad = self.unfit(key, e, task) if able else ''
        if bad: return dict(out, why='“%s” is %s. %s' % (said, about, bad))
        if not anyway and key not in self.tried:
            f = (fits or self.fits)().get(key)
            if f and f['verdict'] == 'over':
                needs = f['high'] or max(25 * 2**30, f['low'])   # as the check before an answer counts (need() in models.py), for the length planned on the page
                return dict(out, fit=dict(needs=needs, room=f['room']), why='“%s”, %s, does not fit now: it needs about %.1f GB of memory and may use %.1f GB. Nothing was asked, and no other model was used instead.' % (said, about, needs / 2**30, f['room'] / 2**30))
        return dict(out, model=dict(e, key=key))

    def fits(self):
        size = str(self.prefs().get('hub.context') or '')
        return self.hub.fits(int(size) if size.isdecimal() else None, self.ceiling()) if hasattr(self.hub, 'fits') else {}

    def planned(self, tasks, app):
        """The scheduled tasks, each with the model that will answer it. Its chat decides, as for a message sent there."""
        ways = [self.decide(s[7], 'chat', app, anyway=True) for s in tasks]
        return [[*s, 'by ' + w['name'] + (', ' + w['about'] if w['about'] else '') + ('. It cannot answer now' if w['why'] else '') if w['name'] else ''] for s, w in zip(tasks, ways)]

    def env(self, route):
        """What a worker is told, if its model is not the one in active-model.json."""
        return {} if route['source'] == 'app' or not route['model'] else dict(HARBOR_MODEL=json.dumps(self.hub._record(route['key'], route['model'])))

    # ---------- what the page shows before sending
    def view(self, room, app, folder=None):
        """The decision for each kind of task in this chat, for each message with a model of its own, and for the open folder."""
        have = self.hub.installed(); memo = []
        def fits(): memo or memo.append(self.fits()); return memo[0]
        def say(task, **k):
            r = self.decide(room, task, app, have=have, fits=fits, **k); m = r['model']
            return dict({k: r[k] for k in ('source', 'about', 'why', 'key', 'name', 'fit')}, doubt=self.doubt(task, m), **self.outside(task, m), model=m and {k: m.get(k) for k in ('key', 'runtime', 'address', 'repo', 'model', 'kind', 'commit')})
        picks = {i: say('chat', once=k) for i, k in self.db.execute("select id,pick from turns where room=? and active=1 and pick<>''", (room,))}
        return dict(room=room, plain=self.kind(room), picks=picks, folder=say('coding', scope=FOLDER + str(folder)) if folder else None, away=say('coding', scope=''), **{t: say(t) for t in TASKS})

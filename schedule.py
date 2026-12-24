"""Scheduled tasks. They run only while the app is open; one missed while it was closed runs once at the next opening."""
import datetime, pathlib, re, runpy, time

EVERY = ('Once', 'Daily', 'Weekdays', 'Weekly')
number = runpy.run_path(str(pathlib.Path(__file__).with_name('own.py')))['number']


def following(every, start, after):
    """The first time later than `after`, counted in local wall-clock time from `start`. None when a one-off is over."""
    first, now = datetime.datetime.fromtimestamp(start), datetime.datetime.fromtimestamp(after)
    if first > now and not (every == 'Weekdays' and first.weekday() > 4):
        return start
    if every == 'Once':
        return None
    day = max(first, now.replace(hour=first.hour, minute=first.minute, second=0, microsecond=0))
    for _ in range(9):
        if day > now and (every == 'Daily' or every == 'Weekdays' and day.weekday() < 5 or every == 'Weekly' and day.weekday() == first.weekday()):
            return day.timestamp()
        day = datetime.datetime.combine(day.date() + datetime.timedelta(days=1), first.time())


class Schedule:
    def __init__(self, db):
        self.db = db
        db.execute('create table if not exists schedules(id integer primary key,title text,prompt text,every text,start real,next real,active integer default 1,room integer default 0,last real default 0)')
        # A task knows its chat by number, and versions before 0.17.0 gave the number of a deleted chat to the next one. A chat that has neither the name of the task
        # nor begins with its question is not its own. The next run makes one.
        if db.execute('pragma table_info(rooms)').fetchone():
            db.execute('update schedules set room=0 where last>0 and not exists(select 1 from rooms r where r.id=schedules.room and '
                       '(r.title=schedules.title or schedules.prompt=(select t.question from turns t where t.room=r.id order by t.id limit 1)))')
        db.commit()

    def view(self):
        return [list(r) for r in self.db.execute('select id,title,prompt,every,start,next,active,room,last from schedules order by title collate nocase,id')]

    def save(self, x, now=None):
        now = now or time.time()
        title, prompt, every, start = str(x.get('title', '')).strip()[:60], str(x.get('prompt', '')).strip()[:8000], x.get('every'), float(x.get('start') or 0)
        if not title or not prompt or every not in EVERY:
            raise ValueError('Give the task a name, what to do, and how often.')
        due = following(every, start, now)
        if not due or due > now + 400 * 86400:
            raise ValueError('Choose a time in the future.')
        if x.get('id'):
            self.db.execute('update schedules set title=?,prompt=?,every=?,start=?,next=?,active=1 where id=?', (title, prompt, every, start, due, int(x['id'])))
        else:
            self.db.execute('insert into schedules(id,title,prompt,every,start,next) values(?,?,?,?,?,?)', (number(self.db, 'schedules'), title, prompt, every, start, due))
        self.db.commit()

    def switch(self, i, on, now=None):
        row = self.db.execute('select every,start from schedules where id=?', (i,)).fetchone()
        due = row and following(row[0], row[1], now or time.time())
        if on and not due:
            raise ValueError('Its time has passed. Edit it to choose a new one.')
        self.db.execute('update schedules set active=?,next=? where id=?', (int(bool(on)), due or 0, i))
        self.db.commit()

    def remove(self, i):
        self.db.execute('delete from schedules where id=?', (i,))
        self.db.commit()

    def due(self, now=None):
        return self.db.execute('select id,title,prompt,room from schedules where active=1 and next<=? order by next limit 1', (now or time.time(),)).fetchone()

    def get(self, i):
        return self.db.execute('select id,title,prompt,room from schedules where id=?', (i,)).fetchone()

    def started(self, i, room, now=None, early=False):
        """Moves a task on before it runs, so a crash cannot make it run again and again."""
        now = now or time.time()
        every, start, due = self.db.execute('select every,start,next from schedules where id=?', (i,)).fetchone()
        if not early:
            due = following(every, start, now)
        self.db.execute('update schedules set room=?,last=?,next=?,active=case when ? then active else 0 end where id=?', (room, now, due or 0, bool(due), i))
        self.db.commit()

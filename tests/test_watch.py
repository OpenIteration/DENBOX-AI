"""A page that is looked at again later (watch.py), with a clock of its own: when it looks, what it reports, what it never does.    build/runtime/bin/python3 -I tests/test_watch.py"""
import datetime, pathlib, runpy, threading, types
HERE = next(p for p in pathlib.Path(__file__).resolve().parents if (p / 'watch.py').exists()); W = types.SimpleNamespace(**runpy.run_path(str(HERE / 'watch.py')))
now = datetime.datetime(2026, 12, 30, 16, 30); T0 = now.timestamp(); m = lambda n: T0 + n * 60
for text, minutes, words in (('Watch this for 15 minutes and tell me if it drops below $80.', 15, 'when it is below $80.00'), ('tell me when it changes', 60, 'when it changes'), ('keep an eye on it until 6 pm', 90, 'when it changes'), ('watch for half an hour', 30, 'when it changes'), ('monitor it for 3 days, over $100', 720, 'when it is above $100.00')):
    t = W.terms(text, now); assert (t['until'] - T0) / 60 == minutes and W.wanted(t['limit']) == words and 60 <= t['every'] <= 600, (text, t)
assert W.terms('for 3 days', now)['long'] and not W.terms('for 3 hours', now)['long']
LIMIT = W.terms('below $80', now)['limit']; assert W.met('$79.99', LIMIT) and not W.met('$80.00', LIMIT) and W.met('€70.00', LIMIT) is None and W.met('soon', LIMIT) is None
assert all(W.ENDS.fullmatch(x) for x in ('stop watching', 'Stop the watch.', 'cancel the alert')) and not W.ENDS.fullmatch('how do I stop watching TV')


class World:
    """page(minute) is the text of the page then, or an error. Time passes only while somebody waits. asleep: {minute: minutes that the Mac sleeps from then on}."""
    def __init__(self, page, minutes=15, limit=LIMIT, online=lambda n: True, asleep={}, there=lambda n: True, grounded=lambda n: False):
        self.at, self.looks, self.told, self.news, self.stopat = T0, [], [], [], None; done = threading.Event(); self.asleep = dict(asleep)
        n = lambda: (self.at - T0) / 60
        def read(url, stop):
            assert url == 'https://market.example/kit'; self.looks.append(round(n(), 2)); v = page(n())
            if isinstance(v, Exception): raise v
            return v
        def wait(stop, s):
            if self.stopat is not None and n() + s / 60 >= self.stopat: self.at = max(self.at, m(self.stopat)); self.stopat = None; self.w.stop(7)
            else: self.at += s
            for a in [a for a in self.asleep if a <= n()]: self.at += self.asleep.pop(a) * 60
            return stop.is_set()
        def tell(turn, view, news):
            if not there(n()): done.set(); return False
            self.told.append((round(n(), 2), view['state'], view['value'], view['note'], W.line(view, self.at))); self.news += [news] if news else []
            if view['state'] != 'on': done.set()
        self.w = W.Watches(read, tell, line=lambda: online(n()), grounded=lambda: grounded(n()), lost=lambda e: 'offline' in str(e), clock=lambda: self.at, wait=wait)
        self.view = dict(url='https://market.example/kit', title='Market Street', name='Market Street', what='total', value='$84.72', quote='Total $84.72 including tax', limit=limit, until=m(minutes), every=60, at=T0); self.done = done
    def run(self, stopat=None): self.stopat = stopat; assert self.w.start(7, self.view); assert self.done.wait(10), self.told[-3:]; return self
    end = property(lambda s: s.told[-1])


page = lambda price: 'Market Street\n65 W kit\nTotal %s including tax\nReady by 5:20 pm' % price
w = World(lambda n: page('$84.72')).run(); assert w.end[1] == 'ended' and w.looks == [float(i) for i in range(1, 15)] and not w.news and max(w.looks) < 15 and w.end[4] == ('The time was over at 4:45 pm. The last look at 4:44 pm showed $84.72.', ''), (w.looks, w.end)
w = World(lambda n: page('$84.72' if n < 6 else '$78.10')).run(); assert w.end[1:3] == ('met', '$78.10') and w.news == ['Market Street: $78.10 now.'] and max(w.looks) < 6.2, (w.looks, w.news)   # looked at twice, then never again
w = World(lambda n: page('$84.72' if n < 5 else '$82.00' if n < 9 else '$79.99')).run(); assert w.end[2] == '$79.99' and any(t[2] == '$82.00' and t[1] == 'on' for t in w.told) and len(w.news) == 1
w = World(lambda n: page('$12.00' if w_once.pop() else '$84.72') if n >= 3 and w_once else page('$84.72')); w_once = [True]; w.run(); assert w.end[1] == 'ended' and not w.news, 'a price that stood there for one moment was reported'
w = World(lambda n: page('$84.72' if n < 5 else '$90.00'), limit=None).run(); assert w.news == ['Market Street: $90.00 now (it was $84.72).'], w.news
w = World(lambda n: page('$84.72') if n < 5 else 'Market Street\nSold out').run(); assert w.end[1] == 'lost' and 'no longer shows' in w.news[0] and len([x for x in w.looks if x >= 5]) == 3, 'a figure was guessed on another page'
w = World(lambda n: page('$84.72') if n < 5 else 'Market Street\nSold out', limit=None).run(); assert w.end[1:3] == ('met', 'no longer stated'), w.end
# gaps are named and never counted: no connection, flight mode, sleep, an app that was closed
w = World(lambda n: page('$84.72'), online=lambda n: not 4.5 < n < 9).run(); assert not [x for x in w.looks if 4.5 < x < 9] and 'Nobody looked between 4:34 pm and 4:39 pm.' == w.end[4][1] and any('there is no internet connection' in t[4][0] for t in w.told), (w.looks, w.end)
w = World(lambda n: page('$84.72'), grounded=lambda n: n > 3.5).run(); assert max(w.looks) <= 3.5 and w.end[1] == 'ended' and '4:33 pm and 4:45 pm' in w.end[4][1], w.end
w = World(lambda n: page('$84.72' if n < 10 else '$70.00'), asleep={5: 6}).run(); assert w.end[1] == 'met' and 'Nobody looked between' in w.end[4][1], w.end
w = World(lambda n: page('$84.72'), asleep={5: 60}).run(); assert w.end[1] == 'ended' and max(w.looks) <= 6 and '4:45 pm' in w.end[4][1], (w.looks, w.end)   # it woke too late: nothing goes out
w = World(lambda n: page('$84.72')); w.at = m(5); w.w.again(7, dict(w.view, state='on', gaps=[], note='', first='$84.72', looks=3, at=m(1), away=None)); assert w.done.wait(10) and 'between 4:31 pm and 4:35 pm' in w.end[4][1] and min(w.looks) == 5, w.end
w = World(lambda n: page('$84.72')); w.at = m(40); w.w.again(7, dict(w.view, state='on', gaps=[], note='', first='$84.72', looks=3, at=m(1), away=None)); assert w.end[1] == 'ended' and not w.looks and '4:31 pm and 4:45 pm' in w.end[4][1], w.end
# a site with trouble is asked more and more seldom; one that comes back goes on
w = World(lambda n: RuntimeError('too busy') if n < 12 else page('$84.72'), minutes=40).run(); early = [x for x in w.looks if x < 12]; assert len(early) <= 4 and w.end[1] == 'ended', w.looks
# Stop, and a message that was deleted: nothing goes out any more
w = World(lambda n: page('$84.72')).run(stopat=4.5); n = len(w.looks); assert w.end[1] == 'stopped' and max(w.looks) <= 4.5 and not w.w.on, w.end
w = World(lambda n: page('$84.72'), there=lambda n: n < 3); assert w.w.start(7, w.view) and w.done.wait(10); assert max(w.looks) <= 3
hold = threading.Event(); x = W.Watches(lambda *a: '', lambda *a: None, wait=lambda stop, s: hold.wait(5)); base = dict(w.view); assert all(x.start(i, dict(base)) for i in range(3)) and not x.start(9, dict(base)) and not x.start(1, dict(base)); x.close(); hold.set()
# asked before each look whether it may: the message is gone, the chat is in the trash, or web access was switched off
w = World(lambda n: page('$84.72')); w.w.may = lambda turn: w.at < m(3.5); w.run(); assert w.end[1] == 'stopped' and max(w.looks) <= 3, (w.looks, w.end)
# until when, in more words; what was not understood is said
end = lambda t: (lambda x: ((x['until'] - T0) / 60, x['long'], x['unclear']))(W.terms(t, now))
for t, want in (('watch it until six', (90, False, False)), ('watch this until 6', (90, False, False)), ('watch it for an hour and a half', (90, False, False)), ('watch until tomorrow', (720, True, False)), ('watch it all day', (720, True, False)), ('watch it for a week', (720, True, False)), ('watch it until the cows come home', (60, False, True))): assert end(t) == want, (t, end(t))
assert W.bare('tell me when it falls below 50', 'EUR')['value'] == ('EUR', 5000) and W.bare('when it is not over 50', 'EUR')['rule'] == 'at most' and not W.bare('when it drops below 50 percent', 'EUR') and not W.bare('when it changes', 'EUR')
F = lambda q, **k: dict(source=dict(url='https://a.example/'), quote=q, what='price', **k); assert [k for k, _ in W.candidates(dict(a=F('$5'), b=F('$5', near='Lamp'), c=F('Lamp $5')))] == ['b', 'c']
print('PASS a page looked at again later: until when, twice before any news, gaps by name, Stop, never guessed')

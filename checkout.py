"""One order, paid at most once (docs/CHAT_AGENT.md, “Paying”). No shop and no payment provider is joined to it in the app: ADAPTERS is empty, so DENBOX itself never pays, and a shop's own page in the
person's window does (webforms.py). It is the part that an adapter would have to go through, and tests/test_checkout.py holds it against a made-up till.

A total counts only as whole minor units of a known currency, with everything that belongs to it. A yes is for exactly one such quote, one way to pay and one order, for a short time and once; it is void as
soon as anything changes. The order is written down before anything is sent. After that DENBOX only asks what became of it, and never sends it again: not after a lost answer, a crash, a second click or a restart."""
import dataclasses, hashlib, json, os, pathlib, re, secrets, tempfile, threading, time

ADAPTERS = {}      # name: a class with quote(order), pay(quote, method, key), look(key). None is in the app
FRESH = 120        # seconds that a yes is good for
UNITS = dict(USD=2, EUR=2, GBP=2, CHF=2, CAD=2, AUD=2, NZD=2, SEK=2, NOK=2, DKK=2, PLN=2, CZK=2, INR=2, JPY=0, KRW=0, CLP=0, ISK=0, KWD=3, BHD=3, OMR=3, JOD=3, TND=3)   # ISO 4217: digits after the point
ENDS = ('authorized', 'captured', 'declined', 'cancelled')   # what a provider can be sure of
OPEN = ('pending', 'unknown')
SAYS = dict(captured='Paid', authorized='The amount is reserved, and not charged yet', declined='The payment was declined. Nothing was charged', cancelled='The payment was cancelled. Nothing was charged',
            pending='The payment is still being worked on', unknown='I couldn’t confirm whether you were charged. I won’t retry')


class No(Exception):
    """Not paid, and nothing was sent. The words are for the person."""


class Changed(No):
    """The offer is another one now. `quote`: the new one, to be looked at."""
    def __init__(self, says, quote=None): super().__init__(says); self.quote = quote


@dataclasses.dataclass(frozen=True)
class Quote:
    order: str; merchant: str; host: str; recipient: str; lines: tuple; currency: str; tax: int; delivery: int; tip: int; total: int; handover: str; cancel: str; recurring: str; until: float

    def __post_init__(self):
        words = ('order', 'merchant', 'host', 'recipient', 'handover', 'cancel')
        if any(not isinstance(getattr(self, k), str) or not getattr(self, k).strip() for k in words) or not isinstance(self.recurring, str): raise No('The offer is not complete, so it cannot be paid here.')
        if self.currency not in UNITS: raise No('DENBOX does not know the currency of this offer.')
        whole = [self.tax, self.delivery, self.tip, self.total, *(x for l in self.lines for x in (l[1], l[2]))]
        if not self.lines or any(type(x) is not int or x < 0 for x in whole) or any(l[1] < 1 for l in self.lines) or self.total <= 0: raise No('The amounts of this offer are not complete.')
        if sum(n * each for _, n, each in self.lines) + self.tax + self.delivery + self.tip != self.total: raise No('The parts of this offer do not add up to its total.')

    def money(self, n):
        d = UNITS[self.currency]; t = str(n).rjust(d + 1, '0'); return '%s %s' % (t if not d else t[:-d] + '.' + t[-d:], self.currency)

    def digest(self): return hashlib.sha256(json.dumps({k: v for k, v in dataclasses.asdict(self).items() if k != 'until'}, sort_keys=True, ensure_ascii=False).encode()).hexdigest()

    def shown(self):
        """What the person sees before a yes: all of it."""
        return [*(('%s%s' % (name, ' × %d' % n if n > 1 else ''), self.money(n * each)) for name, n, each in self.lines), ('Tax', self.money(self.tax)), *([('Delivery', self.money(self.delivery))] if self.delivery else []), *([('Tip', self.money(self.tip))] if self.tip else []),
                ('Total', self.money(self.total)), ('Paid to', '%s (%s)' % (self.recipient, self.host)), ('Handed over', self.handover), ('Can be cancelled', self.cancel), *([('Comes again', self.recurring)] if self.recurring else [])]


class Orders:
    """orders.json: which order was sent, under which key, and what became of it. No card, no name, no address. Written before anything is sent, and never by two at a time."""
    def __init__(self, path): self.path, self.lock = pathlib.Path(path), threading.RLock()

    def all(self):
        try: v = json.loads(self.path.read_text()); assert isinstance(v, dict) and all(isinstance(x, dict) and x['state'] in ENDS + OPEN for x in v.values()); return v
        except FileNotFoundError: return {}
        except Exception: raise No('The record of earlier orders cannot be read, so nothing is paid: it could be the second time.')

    def put(self, name, **what):
        with self.lock:
            v = self.all(); v[name] = dict(v.get(name) or {}, **what); self.path.parent.mkdir(mode=0o700, parents=True, exist_ok=True); fd, tmp = tempfile.mkstemp(dir=self.path.parent, prefix='.orders-')
            try:
                with open(fd, 'w') as f: json.dump(v, f); f.flush(); os.fsync(f.fileno())
                os.replace(tmp, self.path)
            except BaseException:
                pathlib.Path(tmp).unlink(missing_ok=True); raise
            return v[name]


class Checkout:
    """adapter: one of a provider. task: whose yes it is. method: the reference of a way to pay (folder.py), never a card."""
    def __init__(self, adapter, orders, task, clock=time.time): self.adapter, self.orders, self.task, self.clock, self.grants, self.lock = adapter, orders, task, clock, {}, threading.Lock()

    def quote(self, order):
        q = self.adapter.quote(order)
        if not isinstance(q, Quote): raise No('The offer is not complete, so it cannot be paid here.')
        if self.clock() >= q.until: raise No('This offer is no longer valid.')
        return q

    def allow(self, q, method, revision):
        """After the person has pressed the button below q.shown(), and only then. The one place where a yes is made."""
        if not method: raise No('There is no way to pay for this order.')
        self.grants.clear()   # one yes at a time
        g = secrets.token_hex(16); self.grants[g] = dict(order=q.order, digest=q.digest(), method=method, revision=revision, task=self.task, until=min(self.clock() + FRESH, q.until)); return g

    def cancel(self): self.grants.clear()

    def pay(self, grant, revision):
        """Sends one order, once. Returns its record."""
        with self.lock: g = self.grants.pop(grant, None)   # used up, whatever comes now
        if not g or g['task'] != self.task: raise No('There is no yes for this payment, or it was used already.')
        if g['revision'] != revision: raise No('Your yes was for an earlier state of this order. Look at it once more.')
        if self.clock() >= g['until']: raise No('Your yes was too long ago. Look at the order once more.')
        q = self.quote(g['order'])   # what it costs at this moment
        if q.digest() != g['digest']: raise Changed('The offer has changed. Nothing was paid.', q)
        name = '%s|%s' % (q.host, q.order)
        with self.orders.lock:
            old = self.orders.all().get(name)
            if old and old['state'] not in ('declined', 'cancelled'): raise No('This order was sent before: %s. It is not sent again.' % SAYS[old['state']].rstrip('.').lower().replace('i ', 'I ', 1))
            key = secrets.token_hex(16); self.orders.put(name, state='pending', key=key, digest=g['digest'], total=q.money(q.total), at=self.clock())
        try: r = self.adapter.pay(q, g['method'], key)
        except Exception: r = None   # sent or not: nobody here can know
        return self.take(name, r)

    def take(self, name, r):
        """What a provider said, as far as it can be believed: about this order, this amount."""
        row = self.orders.all()[name]; state = r.get('state') if isinstance(r, dict) else None
        if state in ENDS and r.get('key') == row['key'] and (state in ('declined', 'cancelled') or r.get('total') == row['total'] and isinstance(r.get('reference'), str) and re.fullmatch(r'[\w-]{4,60}', r['reference'])): return self.orders.put(name, state=state, reference=r.get('reference') or '', done=self.clock())
        return self.orders.put(name, state='pending' if state == 'pending' and r.get('key') == row['key'] else 'unknown')

    def look(self):
        """After a lost answer or a restart: asks what became of open orders. It never pays."""
        out = {}
        for name, row in self.orders.all().items():
            if row['state'] in OPEN:
                try: r = self.adapter.look(row['key'])
                except Exception: r = None
                out[name] = self.take(name, r)
        return out


def told(row):
    """The sentence for the person."""
    end = '. ' if row['state'] in OPEN else ': %s, number %s. ' % (row['total'], row['reference']) if row['state'] in ('captured', 'authorized') else '. '
    return (SAYS[row['state']] + end + ('Look at the page of the shop or your bank before you try again.' if row['state'] in OPEN else 'To cancel it, send it back or get money back is a decision of its own.' if row['state'] in ('captured', 'authorized') else '')).strip()

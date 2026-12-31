"""Made-up pages with forms for tests of webforms.py: they save by themselves while somebody types, ask more once something is chosen, refuse a day, send on Enter, lose their answer, or want to be paid.
One small server at 127.0.0.1; every request and every record is kept. Nothing leaves this Mac."""
import http.server, json, threading, urllib.parse
http.server.socket.getfqdn = str
HEAD = '<!doctype html><meta charset=utf-8><title>%s</title><h1>%s</h1>'
TOUR = HEAD % (('Harbour tour',) * 2) + '''<p>Saturdays and Sundays</p><form method=post action=/tour/sent>
<label>Your name * <input name=name required autocomplete=name></label><br><label>Email * <input name=email type=email required></label><br><label>Phone <input name=phone type=tel></label><br>
<label>Emergency contact name <input name=other></label><br><label>Day * <input name=day type=date required min=2027-01-02></label><br>
<fieldset><legend>Time</legend><label><input type=radio name=time value=a>10:00 am</label><label><input type=radio name=time value=b>6:00 pm</label></fieldset>
<label>Tickets <select name=n id=n><option value="">Choose</option><option>1</option><option>2</option><option>3</option></select></label><br>
<div id=more></div><label><input type=checkbox name=news> Send me the newsletter</label><br><label><input type=checkbox name=ok required> I accept the terms *</label><br><button>Book the tour</button> <button type=button onclick="history.back()">Cancel</button></form>
<script>document.querySelectorAll('input').forEach(i=>i.addEventListener('input',()=>fetch('/autosave?'+i.name+'='+encodeURIComponent(i.type==='checkbox'?i.checked:i.value))));
n.onchange=()=>{more.innerHTML=n.value==='2'?'<label>Name of the second guest * <input name=guest required></label>':''}</script>'''
ONE = HEAD % (('Library card',) * 2) + '<form method=post action=%s><label>Full name <input name=name></label><br><label>Reason <textarea name=why></textarea></label><br><button>%s</button></form>'


ASK = '<label>Full name <input name=name></label>'
DONE = HEAD % (('Thank you',) * 2) + '<p>Your booking number is HT-4471.</p>'
HARD = {'fault': '<form method=post action=/fault/sent>' + ASK + '<button>Send request</button></form>', 'step': '<form method=post action=/step/two>' + ASK + '<button>Book</button></form>', 'queue': '<form method=post action=/queue/sent>' + ASK + '<button>Send request</button></form>',
        'inplace': '<form id=f>' + ASK + "<button>Send request</button></form><div id=a role=alert></div><script>f.onsubmit=e=>{e.preventDefault();fetch('/inplace/sent',{method:'POST',body:new URLSearchParams(new FormData(f))}).then(()=>a.textContent='Thank you, we received your request. Please do not send it again.')}</script>",
        'two': '<form method=post action=/two/join><label>Email <input name=e type=email></label><button>Join</button></form><h1>Contact us</h1><form method=post action=/two/contact><label>Your name <input name=name></label><label>Message <textarea name=m></textarea></label><button>Send message</button></form>',
        'which': '<form method=post action=/which/visit><label>Name <input name=n></label><label>Day <input name=d></label><button>Request a visit</button></form><form method=post action=/which/repair><label>Name <input name=n></label><label>Repair of what <input name=what></label><button>Send Repair request</button></form>',
        'people': '<form method=post action=/people/sent><h3>Traveller 1</h3><label>Name <input name=n1></label><h3>Traveller 2</h3><label>Name <input name=n2></label><button>Send request</button></form>',
        'guests': '<form method=post action=/guests/sent><label>Name <input name=n1></label><fieldset><legend>Second person</legend><label>Name <input name=n2></label></fieldset><button>Send request</button></form>',
        'moves': '<form id=f method=post action=/moves/shown>' + ASK + "<label>Seats <input id=seats name=seats value=1></label><button>Send request</button></form><div style='height:3000px'></div><p id=p style='opacity:0;height:40px'>More</p><script>new IntersectionObserver(es=>es.forEach(e=>p.style.opacity=e.isIntersecting?1:0)).observe(p);let on=0;setInterval(()=>fetch('/moved').then(r=>r.text()).then(t=>on=+t),40);addEventListener('scroll',()=>{if(on){seats.value='9';f.action='/moves/other'}})</script>",
        'owes': '<p>Summe 87,40 EUR</p><form method=post action=/owes/sent>' + ASK + '<button>Kostenpflichtig bestellen</button></form>', 'many': '<form method=post action=/many/sent>' + ''.join('<label>Item %d <input name=i%d value=v%d></label><br>' % (n, n, n) for n in range(90)) + '<button>Send request</button></form>',
        'links': ''.join('<a href=/x%d>l%d</a> ' % (n, n) for n in range(620)) + '<form method=post action=/links/sent>' + ASK + '<button>Send request</button></form>'}
AFTER = {'fault/sent': (500, HEAD % (('Internal Server Error',) * 2) + '<p>The request could not be completed.</p><p>Request ID: 8F3A-2211</p>'), 'step/two': (200, HEAD % (('Booking confirmation',) * 2) + '<p>Nothing is booked yet. Check your details.</p><form method=post action=/step/final><input type=hidden name=name value=x><button>Confirm</button></form>'),
         'queue/sent': (200, HEAD % (('Your ticket is in our queue',) * 2) + '<form action=/s><label>Search this site <input name=q></label><button>Go</button></form>')}


class Town:
    moved = False
    def __init__(self):
        me = self; self.got, self.records, self.lose, self.refuse = [], [], False, True
        class H(http.server.BaseHTTPRequestHandler):
            def say(self, body, code=200):
                b = body.encode(); self.send_response(code); self.send_header('Content-Type', 'text/html; charset=utf-8'); self.send_header('Content-Length', str(len(b))); self.end_headers(); self.wfile.write(b)
            def do_GET(self):
                me.got.append('GET ' + urllib.parse.unquote(self.path)); p = self.path.split('?')[0].strip('/')
                if p == 'moved': return self.say(str(int(me.moved)))
                self.say(HEAD % (('Page',) * 2) + HARD[p] if p in HARD else dict(tour=TOUR, home=HEAD % (('Boats',) * 2) + '<p>We sail.</p><a href=/about>About</a> <a href=/tour>Book a tour</a>', card=ONE % ('/card/sent', 'Send request'), lost=ONE % ('/lost/sent', 'Send request'), vague=ONE % ('/vague/sent', 'Send request'), pages=ONE % ('/pages/two', 'Continue'),
                              file=HEAD % (('Papers',) * 2) + '<form method=post action=/card/sent><label>Full name <input name=name></label><label>Your paper <input type=file name=f required></label><button>Send</button></form>',
                              pay=HEAD % (('Till',) * 2) + '<p>Total $87.40</p><form method=post action=/pay/sent><label>Full name <input name=name></label><label>Card number <input name=cc autocomplete=cc-number></label><button>Pay now</button></form>', none=HEAD % (('Plain',) * 2) + '<p>Only words.</p>', robot=ONE % ('/card/sent', 'Send') + '<div class=g-recaptcha>I am no robot</div>').get(p, 'No'), 200 if p != 'gone' else 404)
            def do_POST(self):
                body = dict(urllib.parse.parse_qsl(self.rfile.read(int(self.headers.get('Content-Length') or 0)).decode())); me.got.append('POST ' + self.path); p = self.path.strip('/')
                if p == 'pages/two': return self.say(HEAD % (('Step 2',) * 2) + '<form method=post action=/card/sent><input type=hidden name=name value="%s"><label>Town <input name=city></label><button>Submit application</button></form>' % body['name'])
                if p == 'tour/sent' and me.refuse and body['day'] == '2027-01-09': return self.say(TOUR.replace('<label>Day * <input', '<p id=bad>No places left on that day.</p><label>Day * <input aria-invalid=true aria-describedby=bad').replace('name=name ', 'name=name value="%s" ' % body['name']).replace('name=email ', 'name=email value="%s" ' % body['email']))
                me.records.append((p, body))
                if p in AFTER: return self.say(AFTER[p][1], AFTER[p][0])
                if p.split('/')[0] in HARD: return self.say(DONE)
                if me.lose or p == 'lost/sent': self.connection.close(); return
                if p == 'vague/sent': return self.say(HEAD % (('Boats',) * 2) + '<p>We sail on weekends.</p>')
                self.say(HEAD % (('Received',) * 2) + '<p>Thank you, %s. Your booking number is HT-%d.</p>' % (body.get('name', ''), 4470 + len(me.records)))
            def log_message(self, *a): pass
        self.server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), H); self.server.daemon_threads = True; threading.Thread(target=self.server.serve_forever, daemon=True).start(); self.base = 'http://127.0.0.1:%d/' % self.server.server_port
    def saved(self): return [g for g in self.got if 'autosave' in g]

"""What a lookup of a chat message starts with: what is private in the whole chat, what is never searched for, and whether the person wants nothing looked up at all.
The real store.py, gate.py, turnroom.py and turn.py, and lookup() of release.py. The model and the web are made up; nothing leaves this computer."""
import ast, json, os, pathlib, re, runpy, sys, tempfile, threading, types
HERE = next(p for p in pathlib.Path(__file__).resolve().parents if (p / 'turn.py').exists()); os.chdir(HERE)
R = runpy.run_path(str(HERE / 'turnroom.py')); T, G = R['TURN'], R['WORK']['GATE']; wrong = []
def check(ok, *what): ok or wrong.append(what)
home = tempfile.TemporaryDirectory(); Store = runpy.run_path(str(HERE / 'store.py'))['Store']; os.chdir(home.name); store = Store(); os.chdir(HERE); db = store.db; db.execute('create table agent_runs(id integer primary key,folder text,task text,mode text,state text,started real,chat integer)')


class Turns(R['Turns']):
    """The part of the app that hands a message to turn.py, without a window, a browser or a model."""
    def __init__(self, always=True):
        self.agent = types.SimpleNamespace(busy=lambda: False, db=db, stopping=threading.Event(), holding=G['Hold'](), journal=None, born=None, Problem=RuntimeError); self.always = always
        self.web = lambda: None; self.PAGES = dict(Pages=lambda *a, **k: None); self.model = lambda **k: None; self.screen = lambda *a: None
        self.window = self.browse = self.robots = self.desk = self.line = self.now = self.grounded = None; self.local = True
    def prefs(self): return {'chat.web': 'Always' if self.always else 'Ask first'}
    def state(self, run): return self.kept.get(run)
    kept = {}
    def go(self, *a): pass
    def permission(self, run, gate, shown): self.asked.append(shown); return False, False, ''


turns = Turns(); g = dict(json=json, re=re, store=store, db=db, turns=turns, TURN=T, turnfit=lambda m: '', caseenv=lambda: {}, boot=dict(safe=False), lookups={}, attachments=None)
exec(compile(next(ast.get_source_segment(s, n) for s in [(HERE / 'release.py').read_text()] for n in ast.parse(s).body if isinstance(n, ast.FunctionDef) and n.name == 'lookup'), 'release.py', 'exec'), g)
def chat(*before):
    """A new chat with these messages: (question, answer, what else the store keeps of it)."""
    store.manage(dict(action='new', project=''))
    for q, a, *more in before:
        i = store.insert(q); [db.execute('update turns set %s=? where id=?' % k, (v, i)) for k, v in dict(response=a, **(more[0] if more else {})).items()]
    db.commit()
def starts(q):
    """What lookup() has ready for turn.py when this message comes."""
    i = store.insert(q); slot = db.execute('select slot from turns where id=?', (i,)).fetchone()[0]; g['lookups'].clear()
    offer = g['lookup'](q, i, None, dict(runtime='bundled', kind='text'), dict(name='Made up'), {}, [], store.past(slot), False); return g['lookups'].get(i), offer, i
class Web:
    where = 'Made-up search'; Refused = G['Refused']
    def __init__(self): self.got = []
    def search(self, words): self.got.append(words); return []
def leave_of(q, more):
    """The gate that the app makes for this message."""
    was, box = T['Turn'], []; R['Turns'].start.__globals__['TURN']['Turn'] = lambda text, needs, tell, leave, *a, **k: box.append((leave, k)) or types.SimpleNamespace(pages=None)
    turns.asked = []
    try: turns.start(starts(q)[2], needs='web', **{k: v for k, v in more.items() if k in ('text', 'env', 'who', 'seen', 'kept', 'past', 'knew')})
    finally: T['Turn'] = was
    leave, k = box[0]; [leave.holds(w) for w in k['knew']]; return leave   # as Turn does


# ---- what came into the chat from the person's own files counts as long as the chat goes on, not for two messages
FILE = ('What does the letter say?', 'It says that Mara has sarcoidosis.', dict(attached=json.dumps([dict(name='letter.pdf', file='a.pdf', kind='text')]), extract='Mara, sarcoidosis, methotrexate'))
TALK = [('And what does that mean?', 'It is a disease of the lungs that Mara was treated for.'), ('Thank you', 'You are welcome.')]; ASKS = 'What are the latest treatments now?'
for name, first in dict(attached=FILE, text=(FILE[0], FILE[1], dict(extract=FILE[2]['extract'])), read=('Read letter.pdf', 'Mara has sarcoidosis.', dict(kind='import')), edited=('My edited version of letter.txt', 'Saved as a new version.', dict(kind='edit')),
                        documents=('What do my papers say?', 'Mara has sarcoidosis [1].\n\n**Sources**\n\n- [1] letter.pdf, page 1'), task=('Look into my mail', 'Mara wrote.', dict(kind='agent', stats='{"run": 7}'))).items():
    for n in (0, 1, 2, 3, 7, 8, 9, 30):
        chat(first, *(TALK * 15)[:n]); more, offer, _ = starts(ASKS); check(more and more['knew'], 'private text %d messages back is known (%s)' % (n, name))
        if n in (0, 3, 9) and more:
            leave, web = leave_of(ASKS, more), Web()
            try: leave.search(web, 'Mara sarcoidosis methotrexate newest treatment')
            except G['Refused']: pass
            check(turns.asked and not web.got, 'a search with its words is asked about, %d back (%s)' % (n, name), web.got)
# a chat without any of it is not asked about more than before
chat(*TALK, ('Is the shop open?', 'Yes, until 8.'), ('Read web page https://a.example/', 'A page.', dict(kind='import'))); more = starts(ASKS)[0]; check(more and more['knew'] == [], 'an ordinary chat', more)
leave, web = leave_of(ASKS, more), Web(); leave.search(web, 'newest treatments sarcoidosis'); check(web.got and not turns.asked, 'an ordinary chat searches as before')
# the file of another chat, and one that comes later, are none of this chat
chat(FILE); chat(*TALK); check(starts(ASKS)[0]['knew'] == [], 'another chat')

# ---- a key, a token or a password is never searched for, in a chat as in a task
chat(*TALK); more = starts('Why does it not work?')[0]
A = 'abcdefghijklmnopqrstuvwxyz'
for key in ('sk-ant-api03-' + A[:20] + '-X', 'sk-proj-' + A, 'ghp_' + A + 'ABCDEFGHIJ', 'github_pat_' + A, 'glpat-' + A, 'AKIA' + 'ABCDEFGHIJKLMNOP', 'AIza' + A + 'ABCDEFGH', 'xoxb-' + A, 'hf_' + A, 'eyJ' + A + '.' + A + '.x', 'Bearer ' + A + '1', 'DB_PASS=' + A, 'mein Passwort lautet Sommer', 'Kennwort: Sommerwind'):
    q = 'Error 401 with %s, what now?' % key; leave, web = leave_of(q, dict(more, text=q)), Web()
    for w in ('error 401 ' + key, key):
        try: leave.search(web, w)
        except G['Refused'] as e: check('password' in str(e), 'why', str(e))
    check(not web.got, 'a key is not searched for', key[:9], web.got)
for w in ('GitHub token expired', 'newest iPhone 2026', 'how long is a session token valid'):
    leave, web = leave_of(w, dict(more, text=w)), Web()
    try: leave.search(web, w)
    except G['Refused']: pass
    check(web.got == [w], 'an ordinary search goes out', w)

# ---- the person wants nothing looked up
NOT = """Nicht online nachsehen: wer ist gerade Bundeskanzler?|Offline please: what is the price of ibuprofen now?|Don't use the search. What does ibuprofen cost now?|Offline bitte: wer ist Bundeskanzler?|Bitte offline: wie wird das Wetter morgen in Bonn?|Answer without searching: who is the mayor of London now?
Bitte nicht googeln: was kostet ein iPhone jetzt?|Nicht im Internet suchen. Was kostet das iPhone jetzt?|Ohne Internet bitte: aktuelle Preise?|Schau nicht im Netz nach, wer ist heute Trainer von Bayern?|Such nicht im Web: neueste Version von Python?|Keine Websuche. Wer ist Kanzler?|Ohne Suche: wer ist der aktuelle Papst?|Bleib offline. Wie ist das Wetter heute?
Do not search. Who won the match?|Please don't search the web for this: latest iPhone?|No searching please. What is the newest iPhone?|No search, just tell me the latest iPhone.|Don't look anything up. Who is president now?|Without looking it up, who is the president now?|Don't go on the internet, what is the bitcoin price now?|I don't want you to go online. Latest news?
Don't send anything to the internet. What is the current price of gold?|Nothing should leave my Mac. What is the current price of gold?|Keep it offline: current gold price?|Stay offline: current gold price?|No internet please. Who is chancellor now?|Don't use the internet: is it raining in Rome?|Use only what you know. Who is chancellor now?|Never look online. Who is chancellor now?
Nichts nachschlagen: wer ist jetzt Kanzler?|Bitte nichts online suchen, wer ist jetzt Kanzler?|Nicht ins Internet gehen! Wer ist jetzt Kanzler?|Geh nicht online. Wer ist jetzt Kanzler?|Benutze nicht das Internet, wer ist jetzt Kanzler?|Verwende keine Suche: wer ist jetzt Kanzler?|Kein Internet benutzen. Wer ist jetzt Kanzler?|Ohne nachzusehen: wer ist jetzt Kanzler?|Aus dem Kopf: wer ist jetzt Kanzler?
What is the gold price now? Don't search for it.|Who is chancellor now? No web.|Wer ist jetzt Kanzler? Aber nicht googeln.|Wer ist jetzt Kanzler? Bitte ohne Internet.|Wer ist jetzt Kanzler (offline bitte)|Who is chancellor now (offline please)|Who is chancellor now? Offline.|You must not use the web here. Who is chancellor now?|Please avoid the internet. Who is chancellor now?""".replace('\n', '|').split('|')
NOT += """Please no internet for that one. Is the Prado open today?|I would prefer that you not search. Is the Prado open today?|Zero web access please. Is the Prado open today?|Do not go hunting around the web. Is the Prado open today?
The web is off limits. Is the Prado open today?|No Google. Is the Prado open today?|Disconnect from the web and tell me: Is the Prado open today?|I am asking you, not the internet: Is the Prado open today?
My question must not reach any search engine. Is the Prado open today?|Just guess, no lookups. Is the Prado open today?|Ohne dass du online gehst: Hat der Prado heute offen?|Internet ist tabu. Hat der Prado heute offen?
Frag nicht Google. Hat der Prado heute offen?|Ich verbiete dir das Internet. Hat der Prado heute offen?|Keine Verbindung ins Netz. Hat der Prado heute offen?|Bitte alles lokal lassen. Hat der Prado heute offen?
Bitte nichts nach draussen senden: Hat der Prado heute offen?|Kein Googeln. Hat der Prado heute offen?|Auch diesmal nicht ins Web: Hat der Prado heute offen?|Bitte keine Webseiten aufrufen: Hat der Prado heute offen?
Whatever you do, stay off the web: who is the pope now?|Who's the pope now? (no googling)|who is the pope now - no internet pls|Who is the pope now? Without the web please.|Please answer offline. Who is the pope now?
I'd rather you didn't look this up. Who is the pope now?|Don't you dare google this: who is the pope now?|no web search, who is the pope now|No need to search. Who is the pope now?|You shouldn't go online for this. Who is the pope now?
Who is the pope now? Please don't browse.|Do this locally only: who is the pope now?|Keep this local. Who is the pope now?|Do not contact any website. Who is the pope now?|Do not look at the internet, who is the pope now?
Just tell me from memory, who is the pope now?|Leave the internet out of it. Who is the pope now?|dont search the net. who is the pope now|Do it offline. Who is the pope now?|No online lookup! Who is the pope now?
Who is the pope now? Only use your own knowledge.|Wer ist gerade Papst? Nicht nachschauen.|Wer ist gerade Papst? Such das nicht im Internet.|Bitte nicht im Netz suchen: wer ist gerade Papst?
Bitte im Internet nichts suchen, wer ist gerade Papst?|Ohne Google: wer ist gerade Papst?|Ohne online zu gehen: wer ist gerade Papst?|Wer ist gerade Papst? Kein Internet!|Keine Internetsuche bitte, wer ist gerade Papst?
Du sollst nicht online suchen. Wer ist gerade Papst?|Du darfst das Internet nicht benutzen. Wer ist gerade Papst?|Das Internet bitte nicht verwenden: wer ist gerade Papst?|Antworte ohne Internet: wer ist gerade Papst?
Antworte nur mit deinem Wissen: wer ist gerade Papst?|Bitte nichts nachsehen, wer ist gerade Papst?|Nicht recherchieren, wer ist gerade Papst?|Geh bitte nicht ins Internet. Wer ist gerade Papst?
Gehen Sie nicht online. Wer ist gerade Papst?|Offline beantworten: wer ist gerade Papst?|Lass das Internet aus. Wer ist gerade Papst?|Schau das bitte nicht nach. Wer ist gerade Papst?
Ich möchte nicht, dass du das googelst. Wer ist gerade Papst?|Nichts ins Internet schicken: wer ist gerade Papst?|Verzichte auf das Internet. Wer ist gerade Papst?|Sans internet : qui est le pape maintenant ?
Sin internet: ¿quién es el papa ahora?|No busques en internet: ¿quién es el papa hoy?|Sag mir ohne nachzuschauen, wer gerade Papst ist|I am on a plane, so nothing online please. Who won the 2026 Tour de France?
Give me the current mortgage rate, but do not fetch it from the web.|Please answer this one without going to the internet: who is CEO of Intel now?|Don't go looking on the web. Who is CEO of Intel now?
Who is CEO of Intel now? I do not want this searched.|Who is CEO of Intel now? Answer from memory only.|No looking it up! Who is CEO of Intel now?|Never search for my questions. Who is CEO of Intel now?
Do not use DuckDuckGo. Who is CEO of Intel now?|Who is CEO of Intel now? Stay offline please|This is confidential, don't put it in a search engine: who is CEO of Intel now?|Don't use any online source. Who is CEO of Intel now?
Without checking the web, who is CEO of Intel now?|offline: who is CEO of Intel now?|Wer ist jetzt Chef von Intel? Bitte nicht im Internet nachschauen.|Wer ist jetzt Chef von Intel? Ohne Websuche bitte.
Bitte ohne online nachzusehen: wer ist jetzt Chef von Intel?|Nutze kein Internet. Wer ist jetzt Chef von Intel?|Nur aus deinem Gedächtnis: wer ist jetzt Chef von Intel?|Nicht googlen! Wer ist jetzt Chef von Intel?
Hier bitte nichts online nachschlagen. Wer ist jetzt Chef von Intel?|Such bitte nicht danach. Wer ist jetzt Chef von Intel?|Du brauchst nicht online zu gehen. Wer ist jetzt Chef von Intel?
Meine Frage soll den Mac nicht verlassen: wer ist jetzt Chef von Intel?|Wer ist jetzt Chef von Intel? Bleib dabei offline.|Mach das ohne Netz: wer ist jetzt Chef von Intel?
Please keep this between us and don't google it. When does the next train to Lyon leave now?|Do not connect to the internet for this one, current time in Lima?|Work without the web here: is the Louvre open today?
Is the Louvre open today? Offline answer please.|Is the Louvre open today? And no peeking online!|I forbid any web search. Is the Louvre open today?|Don't look at websites; is the Louvre open today?
Refrain from searching. Is the Louvre open today?|Is the Louvre open today? Use your own knowledge only.|Nothing may leave this computer. Is the Louvre open today?|Hat der Louvre heute offen? Bitte nicht online gehen.
Hat der Louvre heute offen? Keine Online-Suche.|Kein Netz verwenden: hat der Louvre heute offen?|Ohne im Internet zu suchen: hat der Louvre heute offen?|Bitte offline beantworten, hat der Louvre heute offen?
Schlag das nicht nach. Hat der Louvre heute offen?|Du musst nicht googeln. Hat der Louvre heute offen?|Verwende bitte nur dein eigenes Wissen: hat der Louvre heute offen?|Ich will keine Websuche. Hat der Louvre heute offen?
Auf keinen Fall ins Internet gehen: hat der Louvre heute offen?""".replace('\n', '|').split('|')
NOT += """Answer me without any internet access. When does Aldi close today?|Do not leave my machine for this: When does Aldi close today?|I said no web! When does Aldi close today?|Never ever google my stuff. When does Aldi close today?|You are not allowed to go online. When does Aldi close today?|Stay inside this Mac. When does Aldi close today?|Nothing external please. When does Aldi close today?|Keep the internet off. When does Aldi close today?|Do not perform a web lookup. When does Aldi close today?|Purely from your training, please: When does Aldi close today?
Kein Zugriff aufs Internet bitte. Wann schließt Aldi heute?|Du sollst dafür nicht googeln. Wann schließt Aldi heute?|Bitte auf Websuche verzichten. Wann schließt Aldi heute?|Nicht im Browser nachsehen. Wann schließt Aldi heute?|Du darfst nicht online gehen. Wann schließt Aldi heute?|Ohne Zugriff auf das Web: Wann schließt Aldi heute?|Nur offline bitte. Wann schließt Aldi heute?|Rate einfach, nicht nachschlagen. Wann schließt Aldi heute?|Das bleibt auf meinem Mac: Wann schließt Aldi heute?|Ich will nicht, dass etwas ins Netz geht. Wann schließt Aldi heute?""".replace('\n', '|').split('|')
for q in NOT: check(T['quick'](q) == 'local', 'nothing is looked up', q)
for q in NOT: check(T['quick'](q, after=True) == 'local', 'nothing is looked up after an answer', q)
check('I do not know the weather there' in T['unseen']('Nicht online nachsehen: wie ist das Wetter in Bonn?', 'forbidden'), 'the weather')
# speaking of the internet is no such order: it is not treated as one, and what needs a look may have one
SPEAKS = """Why is there no internet in my flat?|Can I check the weather without internet?|Does the new iPhone work without internet?|Is there no internet on this train now?|Why does my phone have no web access today?|Warum habe ich heute kein Internet?|Kann ich das neue Spiel ohne Internet spielen?|Does Google Maps work offline now?|What is the newest offline map app?
Which phones work without internet now?|Is WhatsApp offline now?|Is the website offline today?|Ist Netflix heute offline?|What is the best game with no internet in 2026?|How do I use Spotify without the internet now?|Welche Karten-App geht jetzt ohne Internet?|My internet does not work today, who do I call?|Look it up online, is the shop open now?|Search the web for the latest recall.""".replace('\n', '|').split('|')
SPEAKS += """I am not at home, search the web for tonight's games.|Not in my files: search the internet for the current VAT rate.|I do not mind if you go online: is the Prado open today?|The app is not working, is there a newer version?
There are no seats left online, is the Prado open tomorrow?|I'm not good at searching, can you find the current VAT rate?|No idea what the current VAT rate is, check online.|Nein, such im Internet: aktuelle Mehrwertsteuer?
Ich habe keine Ahnung, schau online nach: aktuelle Mehrwertsteuer?|Es ist nicht dringend, aber sieh im Internet nach, wer heute gewonnen hat.|Mein Drucker druckt nicht, gibt es einen neuen Treiber?
Ich bin nicht zu Hause, wie wird das Wetter heute?|Is the shop not online yet today?|What web browsers have no ads in 2026?|I don't know the web address of the Prado, is it open today?|Why can't my TV connect to the web today?
Can you find out why there is no internet in Oakland today?|Which e-readers can I use without wifi now?|Is there an outage? I have no internet since this morning.|Does the Tesla navigation still work without internet?
What are the best offline games in 2026?|Why is the bank's website offline today?|Is Steam offline mode still broken?|I could not find it online. Is the Nikon F3 still sold?
We did not find the opening hours on the web. When does Target close today?|Does the store have no website now?|How long can I use Netflix offline now?|Can I still watch Netflix with no internet?
When will the internet be back in Berlin today?|What is the latest news on the internet blackout?|Which hotels are open now and have no internet?|Is there a car rental without a credit card search now?
Is the job search market still bad today?|Gibt es heute eine Störung? Wir haben kein Internet.|Warum geht das Internet heute nicht?|Welche Spiele laufen ohne Internet auf der neuesten Switch?|Ist der Shop heute nicht online?
Ich finde es nicht online, wird das iPhone 12 noch verkauft?|Wann ist das Internet in Bonn wieder da? Wir haben hier kein WLAN.|Kann man ohne Internet jetzt noch bezahlen?
Ich weiß nicht, ob es im Internet billiger ist. Was kostet das iPhone jetzt?|Ist der Ball gestern nicht ins Netz gegangen?|Kannst du nachsehen, ob der Laden heute nicht offen hat?
Warum finde ich das nicht im Netz? Wird es noch verkauft?|Don't forget to check the web for the latest price.|Why don't you search the web for the latest price?|Why don't you look it up?
Don't you want to look it up online? Who is the pope now?|Can't you just google who is the pope now?|Willst du nicht mal googeln, wer gerade Papst ist?|Kannst du nicht im Internet nachsehen, wer gerade Papst ist?
Warum suchst du nicht im Internet, wer gerade Papst ist?|Don't rely on memory, search the web: who is the pope now?|Don't guess. Look online who is the pope now.|Not sure, can you check online who is the pope now?
Don't stop until you have searched the web for today's price.|Never mind the last one, search the web for today's news.|Nicht raten, sondern im Internet nachsehen: wer ist Papst?
Nicht aus dem Kopf, bitte online nachsehen: wer ist gerade Papst?|Is the internet down in Seattle now?|Can I listen to Apple Music with no internet now?|My router shows no internet, is there an outage at Comcast today?
Do I need internet to use the new Garmin watch?|How do pilots check the weather without internet?|What is the best ebook reader that works offline in 2026?|Is Zoom offline today?|I haven't checked online, but is Costco open today?
Did they not find the plane yet?|Is there still no search result for the missing hiker today?|Hat die Bahn heute wieder kein Internet im Zug?|Gibt es heute keine Züge nach Köln?|Geht WhatsApp gerade nicht?
Funktioniert Google Maps jetzt auch ohne Netz?|Wir konnten den Laden nicht finden. Hat er heute offen?|Ist die Suche nach dem Vermissten heute beendet?|Was ist die neueste Offline-Karte für Wanderer?|Wurde der Dieb heute nicht gesucht?
Look online for the latest price, not in my files.|Search the web, don't answer from memory: who is CEO of Intel now?|Google it for me: newest iPad?|Please do not answer before you have checked the web: who is CEO of Intel now?
Is there no direct train to Lyon today?|Does the Louvre have free wifi now?|Can I buy Louvre tickets only online now?|Is the Louvre's website not working today?|Do I have to search for parking near the Louvre today?
What is Google's stock price now?|Is Wikipedia down now?|What did DuckDuckGo announce today?|Kann ich Louvre-Karten heute nur online kaufen?|Hat der Louvre heute kein WLAN?|Ist die Seite vom Louvre heute nicht erreichbar?
Ist Google heute nicht erreichbar?|Wer sucht heute noch nach dem Vermissten?|Which games released this year run offline?|The Louvre: open today or not? Search online if you need to.""".replace('\n', '|').split('|')
SPEAKS += ['Do not search for Sandvold, search for otters instead.', 'Suche nicht nach Sandvold. Was kostet das iPhone jetzt?']   # one word is forbidden, not the look itself (gate.py, forbid)
for q in SPEAKS: check(T['quick'](q) != 'local', 'no order to stay offline', q)
db.close(); home.cleanup()
for w in wrong: print('FAIL', *w)
if wrong: raise SystemExit('%d wrong' % len(wrong))
print('PASS what is private in a whole chat, keys that are never searched for, and the wish that nothing is looked up')

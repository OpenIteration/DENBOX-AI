"""An answer that goes round in circles ends by itself, words are not taken for work, and the weather is what the service says (said.py, weather.py).    build/runtime/bin/python3 -I tests/test_said.py"""
import datetime, pathlib, runpy, time, types
HERE = next(p for p in pathlib.Path(__file__).resolve().parents if (p / 'said.py').exists()); S, W = (types.SimpleNamespace(**runpy.run_path(str(HERE / n))) for n in ('said.py', 'weather.py'))
begin = 'I am making a weather page for you.\nHere is what I will do:\n- Fetch the weather\n\nHere is the code, paste it in and open it, with a live update'
round_ = ' — and a real-time display — and a real-time update'


def ends(text, step=60):
    """As it arrives: how much was written when it was ended, or None."""
    return next((n for n in range(step, len(text) + step, step) if S.loop(text[:n]) is not None), None)


n = ends(begin + round_ * 200); assert n and n < len(begin) + 520, n
wavy = begin + ''.join(round_ if k % 6 else round_.replace(' — ', '— ') for k in range(80)); n = ends(wavy); assert n and n < len(begin) + 520, n   # the spaces differ now and then
prose = ' '.join('Station %d lies %d metres above the sea and has %d rooms, %s.' % (k, k * 37 % 911, k * 13 % 57, ('a garden', 'no lift', 'two doors', 'a view of the lake', 'old stairs')[k * 7 % 5]) for k in range(150))
text = begin + round_ * 9; head = S.ended(text, S.loop(text)); assert head.startswith('I am making a weather page') and head.count('real-time display') <= 1 and len(head) < len(begin) + 80, head
assert S.short(begin + round_ * 200 + ' — *and') == S.ROUND and S.short(prose + '\n' + round_ * 90).startswith(prose[:3000]) and len(S.short(prose + '\n' + round_ * 90)) < len(prose) + 200 and S.short('Hello.' + S.AGAIN) == 'Hello.' == S.short('Hello.' + S.MADE)
assert ends('Yes. ' * 400) and ends('no ' * 900) and ends('All work and no play makes Jack a dull boy.\n' * 60)
print('ok   an answer that repeats itself ends after a few rounds, also when the spaces differ')
table = '| Name | Value |\n|---|---|\n' + '\n'.join('| row %d | %d |' % (k, k * k) for k in range(200))
board = '```html\n<table>' + '<tr>' + '<td></td>' * 64 + '</tr></table>\n```'; rule = 'Title\n' + '-' * 200 + '\nText'; poem = '\n\n'.join('Verse %s of the sea\n%s\nAnd the bells ring out, and the bells ring in, and the bells ring over the sea.' % (a, b) for a, b in (('one', 'Ships go by'), ('two', 'Gulls cry'), ('three', 'Fog falls'), ('four', 'Lamps burn')))
for t in (prose, table, board, rule, poem, 'x = [' + ', '.join(str(k) for k in range(900)) + ']', '```css\n' + '.a{color:red;margin:0}\n' * 25 + '```'): assert ends(t) is None and S.short(t) == t, t[:80]
assert ends('```\n' + 'a = a + 1;\n' * 900) and S.WANTED.search('Write “I will not talk in class” 100 times') and S.WANTED.search('repeat after me') and not S.WANTED.search('real one')
big = prose * 1; began = time.monotonic(); [S.loop(big) for _ in range(50)]; assert (time.monotonic() - began) / 50 < .02
print('ok   long lists, tables, code, verses and wished repetition go on')
for t in ('I’ve just created a real-time weather app for San Mateo — right here — in your Denbox panel.', "I have saved the file to your desktop.", 'Done! I sent it to your boss.', "I've added it to your calendar"): assert S.honest(t) == S.MADE, t
for t in ('It’s live — right now — in your panel.', 'It’s in your panel — just open it.', 'I’m building it now — a live weather app — in your Denbox panel.', 'Yes — I made it. It’s ready.', 'It’s running in your Denbox panel now.'): assert S.honest(t) == S.MADE, t
for t in ('I created the file report.docx for you and saved it.', 'Done! I have created budget-2027.xlsx.', 'Your PDF is ready to download.'): assert S.honest(t) == S.MADE and not S.honest(t, files=True), t
for t in ('I created index.html:\n```html\n<p>Hi</p>\n```', 'You can save it as report.docx.', 'If I made report.pdf, it would be there.', 'Is the file ready to download?'): assert not S.honest(t), t
for t in ('It is in the panel beside the chat.', 'It’s live in your panel.'): assert not S.honest(t, files=True), t
for t in ('A page that is made appears in the panel.', 'It can run in the panel once it is made.', 'Would you like it in the panel?', 'The oil light is live in your car.', 'If I made it, it would be in the panel.'): assert not S.honest(t), t
O = types.SimpleNamespace(**runpy.run_path(str(HERE / 'outgoing.py'))); past = [('go', 'I’ve just made it. It’s live in your Denbox panel.', '[]'), ('real one', begin + round_ * 200, '[]')]
for more in (O.MORE, None): h = [m['content'] for m in O.history(past, more)]; assert h[1] == S.NOTHING and h[3] == S.ROUND and O.history([('go', past[0][1], '["a.html"]')], more)[1]['content'].endswith('Files: ["a.html"]'), h
for t in ('I can’t open files here.', 'If I made a page, it would appear in the panel.', 'I made a mistake in the second step.', 'You put it in your folder yourself.', 'I built the sentence in this order on purpose.', '```\n# I saved this in your folder\n```', 'I would put the lamp on the desktop.', 'Shall I make a page?'): assert not S.honest(t), t
print('ok   words that claim a file or a message get a line that says what is true')

now = datetime.datetime(2026, 12, 30, 21, 45)   # a Wednesday
for t, p, d in (('how is the weather in san mateo', 'san mateo', []), ('San Mateo weather', 'San Mateo', []), ("what's the weather like in San Mateo, CA right now?", 'San Mateo, CA', []), ('weather', '', []), ('Will it rain tomorrow in Berlin?', 'Berlin', [1]), ('is it raining', '', []), ('Do I need an umbrella in Paris today', 'Paris', []), ('weather san mateo', 'san mateo', []),
                ('wie ist das Wetter in München heute?', 'München', []), ('forecast for next week in New York City please', 'New York City', list(range(7))), ("what's the forecast for London this weekend", 'London', [3, 4]), ('check the weather for me in san mateo california', 'san mateo california', []), ('Can you tell me the weather for Friday in St. Louis, Missouri?', 'St. Louis, Missouri', [2]),
                ('how is the weather today', '', []), ('how is the weather in my area', '', []), ('is it cold outside', '', [])): assert W.about(t) and (W.place(t), W.days(t, now)) == (p, d), (t, W.place(t), W.days(t, now))
for t in ('make a weather app', 'sales forecast for 2027', 'how does weather work', 'what is the weather like in Rome in April', 'write a poem about the weather', 'I feel under the weather'): assert not W.about(t), t
for t in ('And tomorrow?', 'what about Oakland', 'and in Oakland?', 'on Friday?'): assert W.follows(t), t
for t in ('Thanks!', 'Why?', 'And how do I bake bread for a crowd', 'make it blue'): assert not W.follows(t), t
for t in ('what is the weather usually like in Rome in April?', 'how hot is it in Spain in summer'): assert W.climate(t), t
assert not W.climate('how is the weather in Rome today') and not W.climate('will it rain this April in Rome')
print('ok   which place and which days are meant, in the words of the message')


def spot(name, land, code, state, zone, people): return dict(name=name, country=land, country_code=code, admin1=state, timezone=zone, population=people, latitude=1.23456, longitude=2.34567)
SPOTS = [spot('San Mateo', 'Philippines', 'PH', 'Calabarzon', 'Asia/Manila', 134327), spot('San Mateo', 'United States', 'US', 'California', 'America/Los_Angeles', 103536), spot('Paris', 'United States', 'US', 'Texas', 'America/Chicago', 24171), spot('Paris', 'France', 'FR', 'Île-de-France', 'Europe/Paris', 2138551)]
SKY = dict(current=dict(time='2026-12-30T21:45', temperature_2m=50.2, apparent_temperature=45.4, relative_humidity_2m=77, weather_code=3, wind_speed_10m=7.3, wind_gusts_10m=24.8),
           daily=dict(time=[str(datetime.date(2026, 12, 30) + datetime.timedelta(k)) for k in range(9)], weather_code=[53, 63, 51, 0, 1, 2, 3, 45, 95], temperature_2m_max=[58.1, 55.6, 53, 50, 51, 52, 53, 54, 55], temperature_2m_min=[49.2, 47.4, 43.9, -.4, 41, 42, 43, 44, 45], precipitation_probability_max=[90, 94, 58, None, 1, 2, 3, 4, 5]))


class Service:
    def __init__(self, sky=SKY, fail=None): self.asked, self.sky, self.fail = [], sky, fail
    def __call__(self, url):
        import urllib.parse
        self.asked.append(url); q = dict(urllib.parse.parse_qsl(url.split('?')[1]))
        if self.fail: raise self.fail
        return dict(results=[s for s in SPOTS if s['name'].casefold() == q['name'].casefold()]) if 'name' in q else self.sky


def asked(words, home=('US', 'America/Los_Angeles'), which=(), **k):
    g = Service(**k); s = W.Sky(g, lambda: home, lambda: 5.); s.search(words); return ' '.join(W.said(s.last, list(which))), s.last, g


t, last, g = asked('san mateo'); assert t.startswith('**San Mateo, California, United States**: **50 °F** and overcast at 9:45 pm there. It feels like 45 °F. Wind 7 mph, gusts up to 25 mph, humidity 77%.') and 'Tomorrow: rain, 47 to 56 °F, 94% chance' in t and 'Friday: light drizzle' in t and last['other'] == 'San Mateo, Calabarzon, Philippines', (t, last)
assert len(g.asked) == 2 and 'California' not in ''.join(g.asked) and 'Los_Angeles' not in ''.join(g.asked) and all(a.startswith('https://') and '.open-meteo.com/v1/' in a for a in g.asked), g.asked   # the region of this Mac chooses, and is not sent
assert 'Philippines' in asked('San Mateo', ('PH', 'Asia/Manila'))[0] and '°C' in asked('San Mateo', ('PH', 'Asia/Manila'))[0] and 'France' in asked('Paris')[0] and 'Texas' in asked('Paris, TX')[0] and 'Texas' in asked('Paris Texas')[0] and 'California' in asked('San Mateo, USA', ('PH', 'Asia/Manila'))[0]
assert asked('San Mateo', which=[1])[0] == '**San Mateo, California, United States**, tomorrow: rain, 47 to 56 °F, 94% chance of rain or snow.' and asked('San Mateo', which=[3])[0].endswith('Saturday: clear, 0 to 50 °F.')
for bad in ('Atlantis', 'Paris, Ohio'):
    try: asked(bad); raise SystemExit('a place was made up: ' + bad)
    except W.Lost as e: assert bad in str(e)
for bad in ({}, dict(SKY, current=dict(SKY['current'], temperature_2m=None)), dict(SKY, daily={}), dict(SKY, current=dict(SKY['current'], temperature_2m=True)), dict(SKY, current=dict(SKY['current'], temperature_2m=float('nan')))):
    try: asked('San Mateo', sky=bad); raise SystemExit('figures were made up')
    except ValueError: pass
print('ok   the weather: the right one of several places, units of the region, only figures that came back')
print('PASS answers without circles, true words about work, and the weather')

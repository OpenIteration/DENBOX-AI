"""Four small tests of what a model can really do: text, pictures, answers as data and tools. modelcheck.py runs each one in a process
of its own, with the model loaded for it alone, and tested.py keeps each result by itself: a test that fails takes away that ability only.

What is asked is made up anew each time, so an answer cannot be remembered or guessed, and a model that only talks as if it could do
something is found out: it has to name what is in the pictures, and to use what only a real call of the tool can tell it.
Every test takes an engine (docs/RUNTIMES.md, "One interface") and returns dict(ok, why, answer, tokens_per_s)."""
import json, random, re

pick = random.SystemRandom()
THINGS = 'lantern kettle ladder violin anchor basket candle hammer mirror saddle teapot wagon'.split()
KINDS = 'copper wooden silver paper glass velvet marble woollen'.split()
NAMES = 'Marta Jonas Elif Pedro Ingrid Samuel Noor Tomasz Lucia Henrik'.split()
COLOURS = dict(red=(220, 20, 20), blue=(20, 60, 220), green=(20, 150, 40), yellow=(250, 220, 20), black=(0, 0, 0), purple=(130, 30, 160))
SHAPES = dict(circle=('circle', 'disc', 'disk', 'round', 'ball'), square=('square', 'rectangle'), triangle=('triangle', 'triangular'))
SHAPES_OF = {w: s for s, words in SHAPES.items() for w in words}


def result(ok, why, answer='', tps=0): return dict(ok=bool(ok), why='' if ok else why, answer=str(answer).strip()[:120], tokens_per_s=round(tps, 1) if tps else None)


def after(text): return re.sub(r'<\|[\w-]+\|>|</s>', '', text.rpartition('</think>')[2]).strip()   # without the reasoning and the marks that end an answer


def ask(m, text, limit, images=()):
    out = ''; tps = 0
    for r in m.stream([dict(role='user', content=text)], limit, images=images): out += r.text; tps = r.generation_tps or tps
    return after(out), tps


def text(m):
    """The model repeats three things nobody could guess together."""
    want = '%s %s %d' % (pick.choice(KINDS), pick.choice(THINGS), pick.randrange(100, 1000))
    out, tps = ask(m, 'Reply with exactly these words and nothing else: ' + want, 600)
    return result(want in ' '.join(re.findall(r'[a-z]+|\d+', out.lower())), 'It loaded, but did not repeat three given words.', out, tps)


def draw(colour, shape):
    from PIL import Image, ImageDraw
    im = Image.new('RGB', (448, 448), 'white'); d = ImageDraw.Draw(im); box = (90, 90, 358, 358); c = COLOURS[colour]
    d.ellipse(box, fill=c) if shape == 'circle' else d.rectangle(box, fill=c) if shape == 'square' else d.polygon([(224, 90), (358, 358), (90, 358)], fill=c)
    return im


def picture(m):
    """The model names the shape and the colour in three pictures, one at a time. The colours differ, so the same answer to each is wrong."""
    if not m.sees: return result(False, 'The model reads text only.')
    for colour in pick.sample(sorted(COLOURS), 3):
        shape = pick.choice(sorted(SHAPES))
        out, tps = ask(m, 'What shape is in this picture, and what colour is it? The shape is a circle, a square or a triangle. Answer with two words: the colour and the shape.', 600, [draw(colour, shape)])
        words = re.findall('[a-z]+', out.lower().replace('violet', 'purple'))
        if ({w for w in words if w in COLOURS}, {SHAPES_OF[w] for w in words if w in SHAPES_OF}) != ({colour}, {shape}): return result(False, 'It did not recognise plain test pictures.', out, tps)
    return result(True, '', out, tps)


def structured(m):
    """The model turns a sentence into a JSON object with given keys and types, and writes nothing else."""
    order, name, count, thing, paid = pick.randrange(10000, 100000), pick.choice(NAMES), pick.randrange(3, 90), pick.choice(THINGS), pick.choice((True, False))
    want = dict(order=order, customer=name, pieces=count, product=thing, paid=paid); keys = dict(order='number', customer='text', pieces='number', product='text', paid='true or false')
    names = pick.sample(sorted(want), 5)
    out, tps = ask(m, 'Note: The order has the number %d. The customer is %s. The product is "%s", and the number of pieces is %d. The order is %s.\n\nWrite this note as one JSON object with exactly these keys: %s. Answer with the JSON object and nothing else.'
                   % (order, name, thing, count, 'paid' if paid else 'not paid', ', '.join('"%s" (%s)' % (k, keys[k]) for k in names)), 1500)
    try: got = json.loads(re.sub(r'\A```(?:json)?\s*\n(.*)\n```\Z', r'\1', out, flags=re.S))
    except (ValueError, RecursionError): return result(False, 'Its answer was not plain JSON.', out, tps)
    same = isinstance(got, dict) and got.keys() == want.keys() and all(type(got[k]) is type(want[k]) and got[k] == want[k] for k in want)
    return result(same, 'Its JSON did not have the asked keys and values.', out, tps)


def tool(name, about, **params):
    return dict(type='function', function=dict(name=name, description=about, parameters=dict(type='object', properties={k: dict(type='string', description=v) for k, v in params.items()}, required=list(params))))


def tools(m):
    """The model has to call the right one of two tools with the right number, and then to answer with what only that call told it."""
    number = str(pick.randrange(10000, 100000)); name = pick.choice(('find', 'locate', 'look_up')) + '_' + pick.choice(('parcel', 'crate', 'box')); shelf = '%s %d' % (pick.choice(KINDS), pick.randrange(100, 1000)); thing = name.split('_')[-1]
    given = [tool(name, 'Tells on which shelf a %s is stored.' % thing, number='Number of the %s' % thing), tool('get_weather', 'Tells the weather in a city.', city='Name of the city')]
    pick.shuffle(given); messages = [dict(role='user', content='On which shelf is %s number %s? Use a tool to find out, then tell me the name of the shelf.' % (thing, number))]
    said, calls = m.call(messages, given, 1500)
    if not calls: return result(False, 'It wrote about the tool instead of calling it.' if name in said or 'tool' in said.lower() else 'It did not call the tool.', said)
    if len(calls) != 1 or calls[0][0] != name or not isinstance(calls[0][1], dict) or {k: str(v).strip() for k, v in calls[0][1].items()} != dict(number=number): return result(False, 'It called a tool in a wrong way.', json.dumps(calls))
    id = ''.join(pick.choices('abcdefghkmnpqrstuvwxyz23456789', k=9))   # the form some chat templates insist on
    messages += [dict(role='assistant', content='', tool_calls=[dict(id=id, type='function', function=dict(name=name, arguments=calls[0][1]))]), dict(role='tool', tool_call_id=id, name=name, content='Shelf: ' + shelf)]
    said, more = m.call(messages, given, 1500)
    return result(not more and shelf in ' '.join(re.findall(r'[a-z]+|\d+', said.lower())), 'It called the tool, but did not use its answer.', said or json.dumps(more))


PROBES = dict(text=text, picture=picture, structured=structured, tools=tools)

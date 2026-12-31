"""The description of the local API as OpenAPI 3.1, made from the tables of forms.py that also check every request: what is described is what is taken, and what is missing here is refused by name.
serve.py gives it at /openapi.json.    build/runtime/bin/python3 -I openapi.py    writes docs/openapi.json"""
import json, pathlib, runpy, sys

HERE = pathlib.Path(__file__).resolve().parent
text, whole, yes, thing = dict(type='string'), dict(type='integer'), dict(type='boolean'), dict(type='object')
many = lambda x: dict(type='array', items=x)
either = lambda *x: dict(anyOf=list(x))
FIELDS = dict(
    model=dict(text, description='A name from /v1/models, or "denbox" for the model chosen in the app.'),
    messages=dict(many(dict(thing, properties=dict(role=text), required=['role'])), minItems=1, maxItems=512, description='Text, pictures inside the request (base64; no addresses), tool calls and their results.'),
    input=dict(either(text, many(thing)), description='Text, or a list of messages, tool calls and their results.'), prompt=text, instructions=text, system=dict(either(text, many(thing)), description='Instructions for the model.'),
    stream=dict(yes, description='The answer in pieces.'), stream_options=dict(thing, description='include_usage'), max_tokens=dict(whole, minimum=1, description='At most half of the conversation the service was started with.'), max_completion_tokens=dict(whole, minimum=1), max_output_tokens=dict(whole, minimum=1),
    temperature=dict(type='number', minimum=0, maximum=2), raw=dict(yes, description='true: the prompt as it is, without the chat template.'), tokens=dict(many(whole), maxItems=32768), encoding_format=dict(enum=['float', 'base64']), dimensions=dict(enum=[512]), top_p=dict(type='number', minimum=.01, maximum=1, description='1 if nothing is said. Counts only with a temperature above 0.'), seed=dict(whole, minimum=0, maximum=2 ** 32 - 1, description='The same choice again, for the same model, engine and request.'), stop=dict(either(text, dict(many(text), maxItems=8)), description='Not together with tools.'), stop_sequences=dict(many(text), maxItems=8),
    tools=dict(many(thing), maxItems=64, description='Tools of the program that asks. The model may propose a call; nothing here ever carries one out.'), tool_choice=dict(description='auto or none.'), response_format=dict(thing, description='text, json_object or json_schema. The form is kept while the answer is written.'),
    text=dict(thing, description='format: text, json_object or json_schema.'), output_config=dict(thing, description='format: json_schema.'), thinking=dict(thing, description='disabled'), think=dict(yes, description='false'), format=dict(either(text, thing), description='"json" or a JSON schema.'),
    keep_alive=dict(description='How long the model stays loaded after this answer: seconds, or a time such as 10m. From 0 to one hour, or to the time of the service if that is longer.', anyOf=[dict(type='number', minimum=0), text]),
    options=dict(thing, description='num_predict, temperature, top_p, seed, stop, num_ctx.'), images=many(dict(text, description='base64')))
MORE = {'/denbox/v1/tokenize': dict(text=text), '/v1/embeddings': dict(input=dict(either(text, dict(many(text), maxItems=256)), description='Texts of up to 255 tokens each. A longer one is refused, never cut.'))}
WHAT = {'/v1/completions': ('OpenAI Completions: the model goes on with a text, without a chat template', ['model', 'prompt']), '/denbox/v1/tokenize': ('The numbers of a text as this model reads it', ['model', 'text']), '/denbox/v1/detokenize': ('The text of such numbers', ['model', 'tokens']), '/v1/embeddings': ('OpenAI Embeddings, by the sentence model of macOS', ['model', 'input']), '/api/embed': ('Ollama embeddings', ['model', 'input']), '/api/embeddings': ('The older form of Ollama', ['model', 'prompt']), '/v1/chat/completions': ('OpenAI Chat Completions', ['model', 'messages']), '/v1/responses': ('OpenAI Responses. Nothing is stored', ['model', 'input']), '/v1/messages': ('Anthropic Messages', ['model', 'messages', 'max_tokens']),
        '/v1/messages/count_tokens': ('How many tokens a conversation has', ['model', 'messages']), '/api/chat': ('Ollama chat', ['model', 'messages']), '/api/generate': ('Ollama generate', ['model'])}
LOOK = {'/healthz': 'Whether the service runs. The only address without a key', '/v1/models': 'The models that can answer', '/v1/models/{model}': 'One model, its fingerprint and abilities', '/api/tags': 'The models, for Ollama clients', '/api/ps': 'The model in memory, for Ollama clients', '/api/version': 'The version of DENBOX AI',
        '/denbox/v1/status': 'The model in memory, and how many requests wait', '/denbox/v1/runs': 'The record of the answers this key asked for. Never what was said', '/denbox/v1/runs/{run}': 'One of them', '/denbox/v1/runs/{run}/events': 'Its steps. ?after=N gives those after step N', '/openapi.json': 'This description'}
DO = {'/api/show': ('One model, for Ollama clients', True), '/denbox/v1/runs/{run}/cancel': ('Stops an answer of this key', False), '/denbox/v1/admin/unload': ('Puts the model out of memory. Only with a key for administration', False), '/denbox/v1/admin/stop': ('Ends the service. Only with a key for administration', False)}


def made(forms):
    no = {s: dict(description=t) for s, t in (('400', 'A field is wrong, unknown or not supported. The answer names it'), ('401', 'No key, or one that was taken back'), ('403', 'Another host name, a website, or a key without this right'), ('404', 'No such model, run or address'), ('409', 'The model is not ready, or the answer was cancelled'), ('413', 'The request is too large'), ('503', 'Memory is short, or too many requests wait. Retry-After says when'))}
    def op(what, *given, body=None, kinds=('application/json',)):
        v = dict(summary=what, responses={'200': dict(description='Done', content={k: {} for k in kinds}), **no})
        if given: v['parameters'] = [{'name': n, 'in': 'path', 'required': True, 'schema': text} for n in given]
        if body: v['requestBody'] = dict(required=True, content={'application/json': dict(schema=body)})
        return v
    paths = {}
    for p, F in forms.items():
        fields = {k: MORE.get('/v1/embeddings' if F.embeds else p, {}).get(k) or FIELDS[k] for k in sorted(F.TAKEN)}
        fields |= {k: dict(enum=list(x), description='Only with a value that changes nothing.') for k, x in sorted(F.NEUTRAL.items()) if x} | {k: dict(description='Accepted, and without effect here.') for k in sorted(F.IGNORED)}
        paths[p] = dict(post=op(WHAT[p][0], body=dict(thing, properties=fields, required=WHAT[p][1], additionalProperties=False), kinds=('application/json', F.kind.split(';')[0]) if 'stream' in F.TAKEN and not getattr(F, 'count', False) else ('application/json',)))
    names = lambda p: [x[1:-1] for x in p.split('/') if x[:1] == '{']
    for p, t in LOOK.items(): paths[p] = dict(get=op(t, *names(p)))
    paths['/healthz']['get']['security'] = []; paths['/denbox/v1/runs/{run}/events']['get']['parameters'].append({'name': 'after', 'in': 'query', 'schema': whole})
    for p, (t, b) in DO.items(): paths[p] = dict(post=op(t, *names(p), body=dict(thing, properties=dict(model=FIELDS['model']), required=['model']) if b else None))
    return dict(openapi='3.1.0', info=dict(title='The local API of DENBOX AI', version='1', description='Other programs on this computer ask the models of DENBOX AI. It listens on 127.0.0.1 only, is off until its owner starts it, and needs a key for everything but /healthz. docs/LOCAL_API.md has the limits.'),
                servers=[dict(url='http://127.0.0.1:{port}', variables=dict(port=dict(default='11633')))], security=[dict(bearer=[]), dict(key=[])], paths=paths, components=dict(securitySchemes=dict(bearer=dict(type='http', scheme='bearer'), key={'type': 'apiKey', 'in': 'header', 'name': 'x-api-key'})))


if __name__ == '__main__': (HERE / 'docs/openapi.json').write_text(json.dumps(made(runpy.run_path(str(HERE / 'forms.py'))['AT']), indent=1) + '\n')

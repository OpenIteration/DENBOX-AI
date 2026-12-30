"""The forms in which other programs ask the local API (serve.py) and get their answer: Chat Completions and Responses of OpenAI, Messages of Anthropic, and Ollama's.

Each form reads a request into one common shape, which desk.py checks and answers, and writes the answer in its own words, whole or in pieces. Nothing here knows a model,
a key or a connection. What a form does not know is refused by name; what is accepted without effect is said in docs/LOCAL_API.md."""
import base64, datetime, json, re, struct

PICTURE = re.compile(r'data:image/(?:png|jpeg|jpg|webp);base64,', re.I)
now = lambda: datetime.datetime.now(datetime.timezone.utc).isoformat().replace('+00:00', 'Z')
nano = lambda s: int(max(0.0, s) * 1e9)
some = lambda v: v is not None and v != '' and v != [] and v != {}   # 0 and False say something


class Form:
    """One request in one form. TAKEN: fields that count. NEUTRAL: fields that are accepted only with the values that change nothing. IGNORED: fields without a meaning here."""
    kind, end = 'text/event-stream; charset=utf-8', ''
    TAKEN, NEUTRAL, IGNORED = (), {}, ()

    def __init__(self, v, No, window):
        self.v, self.No, self.window, self.run, self.made = v, No, window, '', 0; self.name = v.get('model'); self.known(); self.stream = self.flag('stream', self.STREAMS); self.x = dict(model=self.name, **self.read(v))

    STREAMS = embeds = False

    def no(self, text, param=None, code='unsupported_parameter'): return self.No(text, code, param=param and str(param)[:60])

    def known(self):
        for k, x in self.v.items():
            if k in self.TAKEN or k in self.IGNORED or x is None: continue
            if k not in self.NEUTRAL: raise self.no('This service does not know “%s”.' % str(k)[:60], k, 'unknown_parameter')
            if not any(same(x, n) for n in self.NEUTRAL[k]): raise self.no('“%s” is not supported here yet with this value.' % k, k)

    def flag(self, k, default=False):
        x = self.v.get(k)
        if x is None: return default
        if type(x) is not bool: raise self.no('%s has to be true or false.' % k, k, 'invalid')
        return x

    def parts(self, c, words=('text',), picture=None):
        """(text, pictures) of the content of one message. picture: reads a part that is one, or gives None."""
        if c is None: return '', []
        if isinstance(c, str): return c, []
        if not isinstance(c, list): raise self.no('The content of a message has to be text or a list of parts.', 'messages', 'invalid')
        said, shown = [], []
        for p in c:
            if isinstance(p, dict) and p.get('type') in words and isinstance(p.get('text'), str): said.append(p['text']); continue
            got = picture(p) if picture and isinstance(p, dict) else None
            if got is None: raise self.no('Only text and pictures are supported in messages here yet: no sound, video or files.', 'messages', 'unsupported')
            shown.append(got)
        return '\n'.join(said), shown

    def inline(self, u):
        """The base64 of a picture in a data: address."""
        m = PICTURE.match(u) if isinstance(u, str) else None
        if not m: raise self.no('A picture has to be in the request itself, as data:image/png, jpeg or webp in base64. Addresses are not opened here.', 'messages', 'picture')
        return u[m.end():]

    def inputs(self, t):
        """The inputs of a tool call, which come as text in the forms of OpenAI."""
        try: v = json.loads(t or '{}')
        except (ValueError, TypeError, RecursionError): v = None
        if not isinstance(v, dict): raise self.no('The arguments of a tool call have to be a JSON object.', 'messages', 'invalid')
        return v

    def rows(self, v, roles, name='messages'):
        if not isinstance(v, list) or not v: raise self.no('%s has to be a list of messages.' % name, name, 'invalid')
        for m in v:
            if not isinstance(m, dict) or m.get('role') not in roles: raise self.no('Each message needs a role: %s.' % ', '.join(roles), name, 'invalid')
        return v

    def called(self, m):
        v = m.get('tool_calls') or []
        if not isinstance(v, list): raise self.no('tool_calls has to be a list.', 'messages', 'invalid')
        return v

    def choice(self, tools, c):
        """Whether the model may call tools. That it has to, or a certain one, cannot be promised here."""
        if c in (None, 'auto') or isinstance(c, dict) and c.get('type') == 'auto': return tools
        if c == 'none' or isinstance(c, dict) and c.get('type') == 'none': return []
        raise self.no('tool_choice may be auto or none here: that a model calls a tool cannot be forced yet.', 'tool_choice')

    def fact(self, r): return dict(prompt_tokens=r['read'], completion_tokens=r['tokens'], total_tokens=r['read'] + r['tokens'])
    def data(self, v): return 'data: ' + json.dumps(v) + '\n\n'
    def event(self, name, /, **v): return 'event: %s\ndata: %s\n\n' % (name, json.dumps(dict(type=name, **v)))


def same(x, n): return (type(x) in (int, float) if type(n) in (int, float) else type(x) is type(n)) and x == n


def schema_of(form, f, name):
    """The JSON schema an answer has to follow, from response_format or text.format, or None."""
    if f is None or isinstance(f, dict) and f.get('type') == 'text': return None
    if isinstance(f, dict) and f.get('type') == 'json_object': return dict(type='object')
    inner = f.get('json_schema') if isinstance(f, dict) and isinstance(f.get('json_schema'), dict) else f
    if isinstance(f, dict) and f.get('type') == 'json_schema' and isinstance(inner.get('schema'), dict): return inner['schema']
    raise form.no('%s may be text, json_object or json_schema with a schema.' % name, name, 'invalid')


class Chat(Form):
    """POST /v1/chat/completions"""
    TAKEN = {'model', 'messages', 'stream', 'stream_options', 'max_tokens', 'max_completion_tokens', 'temperature', 'top_p', 'seed', 'stop', 'tools', 'tool_choice', 'response_format'}
    IGNORED = {'user', 'metadata', 'safety_identifier', 'prompt_cache_key', 'parallel_tool_calls'}
    NEUTRAL = dict(presence_penalty=(0,), frequency_penalty=(0,), n=(1,), logprobs=(False,), functions=([],), store=(False,), logit_bias=({},), modalities=(['text'],))
    end = 'data: [DONE]\n\n'

    def read(self, v):
        more = v.get('stream_options') or {}
        if not isinstance(more, dict) or set(more) - {'include_usage', 'include_obfuscation'} or type(more.get('include_usage', False)) is not bool: raise self.no('stream_options may hold only include_usage.', 'stream_options')
        self.usage = bool(more.get('include_usage')); a, b = v.get('max_tokens'), v.get('max_completion_tokens')
        if a is not None and b is not None and a != b: raise self.no('max_tokens and max_completion_tokens say different things.', 'max_tokens', 'invalid')
        out = []; look = lambda p: self.inline((p.get('image_url') or {}).get('url') if isinstance(p.get('image_url'), dict) else None) if p.get('type') == 'image_url' else None
        for m in self.rows(v.get('messages'), ('system', 'developer', 'user', 'assistant', 'tool')):
            if any(some(m.get(k)) for k in ('function_call', 'audio', 'refusal')): raise self.no('A message holds something that is not supported here yet.', 'messages', 'unsupported')
            text, shown = self.parts(m.get('content'), picture=look); calls = []
            for c in self.called(m):
                f = c.get('function') if isinstance(c, dict) else None
                if not isinstance(f, dict): raise self.no('Only calls of functions are supported here.', 'messages', 'unsupported')
                calls.append((c.get('id'), f.get('name'), self.inputs(f.get('arguments'))))
            out.append(dict(role='system' if m['role'] == 'developer' else m['role'], content=text, pictures=shown, calls=calls, id=m.get('tool_call_id')))
        return dict(messages=out, limit=b if b is not None else a, temperature=v.get('temperature'), top_p=v.get('top_p'), seed=v.get('seed'), stop=v.get('stop'), schema=schema_of(self, v.get('response_format'), 'response_format'), tools=self.choice(functions(self, v.get('tools')), v.get('tool_choice')))

    def base(self, kind, **more): return dict(id='chatcmpl-' + self.run[4:], object=kind, created=self.made, model=self.name, **more)
    def why(self, r): return 'tool_calls' if r['calls'] else 'length' if r['cut'] else 'stop'
    def asked(self, r): return [dict(id=i, type='function', function=dict(name=n, arguments=json.dumps(g, ensure_ascii=False))) for i, n, g in r['calls']]

    def whole(self, r):
        m = dict(role='assistant', content=r['answer'] if r['answer'] or not r['calls'] else None, refusal=None)
        if r['calls']: m['tool_calls'] = self.asked(r)
        return self.base('chat.completion', choices=[dict(index=0, message=m, logprobs=None, finish_reason=self.why(r))], usage=self.fact(r))

    def bit(self, delta, why=None): return self.data(self.base('chat.completion.chunk', choices=[dict(index=0, delta=delta, finish_reason=why)], **(dict(usage=None) if self.usage else {})))
    def start(self): return self.bit(dict(role='assistant', content=''))
    def piece(self, t): return self.bit(dict(content=t))

    def last(self, r):
        calls = ''.join(self.bit(dict(tool_calls=[dict(index=n, **c)])) for n, c in enumerate(self.asked(r)))
        return calls + self.bit({}, self.why(r)) + (self.data(self.base('chat.completion.chunk', choices=[], usage=self.fact(r))) if self.usage else '') + self.end

    def broken(self, e): return self.data(dict(error=dict(message=str(e), type='server_error', code=e.code, param=None)))   # and no [DONE]: this answer is not whole


def functions(form, v, flat=False):
    """[{name, description, parameters}] from the tools of OpenAI's two forms and of Ollama."""
    if v is None: return []
    if not isinstance(v, list): raise form.no('tools has to be a list.', 'tools', 'invalid')
    out = []
    for t in v:
        f = t if flat else t.get('function') if isinstance(t, dict) else None
        if not isinstance(t, dict) or t.get('type', 'function') != 'function' or not isinstance(f, dict): raise form.no('Only tools of the type “function” are supported: this service has none of its own.', 'tools', 'unsupported')
        out.append(dict(name=f.get('name'), description=f.get('description'), parameters=f.get('parameters')))
    return out


class Responses(Form):
    """POST /v1/responses. Nothing is kept between two requests: the whole conversation comes along each time."""
    TAKEN = {'model', 'input', 'instructions', 'stream', 'max_output_tokens', 'temperature', 'top_p', 'tools', 'tool_choice', 'text'}
    IGNORED = {'user', 'metadata', 'safety_identifier', 'prompt_cache_key', 'parallel_tool_calls', 'store', 'stream_options'}   # store: nothing is ever stored, and the answer says so
    NEUTRAL = dict(truncation=('disabled',), include=([],), background=(False,), service_tier=('auto', 'default'), top_logprobs=(0,))

    def read(self, v):
        out = [dict(role='system', content=v['instructions'])] if isinstance(v.get('instructions'), str) and v['instructions'] else []
        if some(v.get('instructions')) and not out: raise self.no('instructions has to be text.', 'instructions', 'invalid')
        look = lambda p: self.inline(p.get('image_url')) if p.get('type') == 'input_image' else None; rows = [dict(role='user', content=v['input'])] if isinstance(v.get('input'), str) and v['input'] else v.get('input')
        if not isinstance(rows, list) or not rows: raise self.no('input has to be text or a list.', 'input', 'invalid')
        for m in rows:
            kind = m.get('type', 'message') if isinstance(m, dict) else None
            if kind == 'message':
                self.rows([m], ('system', 'developer', 'user', 'assistant'), 'input'); text, shown = self.parts(m.get('content'), ('input_text', 'output_text', 'text'), look); out.append(dict(role='system' if m['role'] == 'developer' else m['role'], content=text, pictures=shown))
            elif kind == 'function_call':
                if not (out and out[-1]['role'] == 'assistant'): out.append(dict(role='assistant', content=''))
                out[-1].setdefault('calls', []).append((m.get('call_id'), m.get('name'), self.inputs(m.get('arguments'))))
            elif kind == 'function_call_output': out.append(dict(role='tool', id=m.get('call_id'), content=self.parts(m.get('output'), ('input_text', 'output_text', 'text'))[0]))
            else: raise self.no('An item of the input is of a kind that is not supported here.', 'input', 'unsupported')
        text = v.get('text') or {}
        if not isinstance(text, dict) or set(text) - {'format', 'verbosity'} or text.get('verbosity') not in (None, 'medium'): raise self.no('text may hold only a format.', 'text')
        return dict(messages=out, limit=v.get('max_output_tokens'), temperature=v.get('temperature'), top_p=v.get('top_p'), schema=schema_of(self, text.get('format'), 'text.format'), tools=self.choice(functions(self, v.get('tools'), True), v.get('tool_choice')))

    def shell(self, state, output=(), r=None):
        v = self.v; return dict(id='resp_' + self.run[4:], object='response', created_at=self.made, status=state, background=False, error=None, incomplete_details=dict(reason='max_output_tokens') if state == 'incomplete' else None, instructions=v.get('instructions'), max_output_tokens=v.get('max_output_tokens'), model=self.name, output=list(output), parallel_tool_calls=True,
                previous_response_id=None, reasoning=dict(effort=None, summary=None), store=False, temperature=v.get('temperature'), text=v.get('text') or dict(format=dict(type='text')), tool_choice=v.get('tool_choice') or 'auto', tools=v.get('tools') or [], top_p=1.0 if v.get('top_p') is None else v['top_p'], truncation='disabled', metadata=v.get('metadata') or {}, user=None,
                usage=r and dict(input_tokens=r['read'], input_tokens_details=dict(cached_tokens=0), output_tokens=r['tokens'], output_tokens_details=dict(reasoning_tokens=0), total_tokens=r['read'] + r['tokens']))

    def message(self, text, state): return dict(id='msg_' + self.run[4:], type='message', status=state, role='assistant', content=[dict(type='output_text', text=text, annotations=[], logprobs=[])] if text or state != 'in_progress' else [])
    def call(self, c, state='completed'): return dict(id='fc_' + c[0][5:], type='function_call', status=state, call_id=c[0], name=c[1], arguments=json.dumps(c[2], ensure_ascii=False) if state == 'completed' else '')
    def state(self, r): return 'incomplete' if r['cut'] and not r['calls'] else 'completed'
    def items(self, r): return ([self.message(r['answer'], self.state(r))] if r['answer'] or not r['calls'] else []) + [self.call(c) for c in r['calls']]
    def whole(self, r): return self.shell(self.state(r), self.items(r), r)

    def say(self, name, /, **v): self.count = getattr(self, 'count', -1) + 1; return self.event(name, sequence_number=self.count, **v)

    def start(self):
        self.text = None; return self.say('response.created', response=self.shell('in_progress')) + self.say('response.in_progress', response=self.shell('in_progress'))

    def piece(self, t):
        out = ''
        if self.text is None:
            self.text = ''; at = dict(output_index=0); m = self.message('', 'in_progress'); out = self.say('response.output_item.added', item=m, **at) + self.say('response.content_part.added', item_id=m['id'], content_index=0, part=dict(type='output_text', text='', annotations=[], logprobs=[]), **at)
        self.text += t; return out + self.say('response.output_text.delta', item_id='msg_' + self.run[4:], output_index=0, content_index=0, delta=t, logprobs=[])

    def last(self, r):
        out = self.piece('') if self.text is None and not r['calls'] else ''; n = 0; items = self.items(r)
        if self.text is not None:
            m = items[0] if items[0]['type'] == 'message' else self.message(self.text, self.state(r)); part = m['content'][0]; at = dict(item_id=m['id'], output_index=0, content_index=0); n = 1
            out += self.say('response.output_text.done', text=part['text'], logprobs=[], **at) + self.say('response.content_part.done', part=part, **at) + self.say('response.output_item.done', output_index=0, item=m)
        for k, c in enumerate(r['calls'], n):
            done = self.call(c); at = dict(item_id=done['id'], output_index=k)
            out += self.say('response.output_item.added', output_index=k, item=self.call(c, 'in_progress')) + self.say('response.function_call_arguments.delta', delta=done['arguments'], **at) + self.say('response.function_call_arguments.done', name=done['name'], arguments=done['arguments'], **at) + self.say('response.output_item.done', output_index=k, item=done)
        return out + self.say('response.' + self.state(r), response=self.whole(r))

    def broken(self, e): return self.say('response.failed', response=dict(self.shell('failed'), error=dict(code='server_error', message=str(e))))


class Messages(Form):
    """POST /v1/messages, and /v1/messages/count_tokens"""
    TAKEN = {'model', 'messages', 'system', 'max_tokens', 'stream', 'temperature', 'top_p', 'stop_sequences', 'tools', 'tool_choice', 'thinking', 'output_config'}
    IGNORED = {'metadata'}
    NEUTRAL = dict(service_tier=('auto', 'standard_only'), container=(), mcp_servers=([],))
    count = False

    def read(self, v):
        if not self.count and v.get('max_tokens') is None: raise self.no('max_tokens is needed.', 'max_tokens', 'invalid')
        if some(v.get('thinking')) and not (isinstance(v['thinking'], dict) and v['thinking'].get('type') == 'disabled'): raise self.no('thinking is not supported here yet.', 'thinking')
        out = [dict(role='system', content=self.parts(v['system'])[0])] if some(v.get('system')) else []
        def look(p):
            if p.get('type') != 'image': return None
            s = p.get('source')
            if not isinstance(s, dict) or s.get('type') != 'base64': raise self.no('A picture has to be in the request itself, in base64. Addresses are not opened here.', 'messages', 'picture')
            return s.get('data')
        for m in self.rows(v.get('messages'), ('user', 'assistant')):
            c = m.get('content'); c = c if isinstance(c, list) else [dict(type='text', text=c)] if isinstance(c, str) else None
            if c is None or not all(isinstance(p, dict) for p in c): raise self.no('The content of a message has to be text or a list of blocks.', 'messages', 'invalid')
            back = [p for p in c if p.get('type') == 'tool_result']; calls = [(p.get('id'), p.get('name'), p.get('input')) for p in c if p.get('type') == 'tool_use']; rest = [p for p in c if p.get('type') not in ('tool_result', 'tool_use')]
            if back and m['role'] != 'user' or calls and m['role'] != 'assistant': raise self.no('Calls of tools belong to the assistant, and their results to the user.', 'messages', 'invalid')
            out += [dict(role='tool', id=p.get('tool_use_id'), content=('Error: ' if p.get('is_error') is True else '') + self.parts(p.get('content'))[0]) for p in back]
            text, shown = self.parts(rest, picture=look)
            if rest or calls or not back: out.append(dict(role=m['role'], content=text, pictures=shown, calls=calls))
        tools = v.get('tools') or []
        if not isinstance(tools, list) or not all(isinstance(t, dict) and t.get('type') in (None, 'custom') for t in tools): raise self.no('Only tools of your own are supported: this service has none.', 'tools', 'unsupported')
        o = v.get('output_config') or {}; f = o.get('format') if isinstance(o, dict) else None
        if not isinstance(o, dict) or set(o) - {'format'}: raise self.no('output_config may hold only a format.', 'output_config')
        return dict(messages=out, limit=v.get('max_tokens'), temperature=v.get('temperature'), top_p=v.get('top_p'), stop=v.get('stop_sequences'), schema=schema_of(self, f, 'output_config.format'), tools=self.choice([dict(name=t.get('name'), description=t.get('description'), parameters=t.get('input_schema')) for t in tools], v.get('tool_choice')), **(dict(count=True) if self.count else {}))

    def why(self, r): return 'tool_use' if r['calls'] else 'max_tokens' if r['cut'] else 'stop_sequence' if r.get('hit') else 'end_turn'
    def use(self, c): return dict(type='tool_use', id='toolu_' + c[0][5:], name=c[1], input=c[2])
    def head(self, content=(), r=None): return dict(id='msg_' + self.run[4:], type='message', role='assistant', model=self.name, content=list(content), stop_reason=r and self.why(r), stop_sequence=r and r.get('hit') or None, usage=dict(input_tokens=r['read'] if r else 0, output_tokens=r['tokens'] if r else 0))
    def whole(self, r): return dict(input_tokens=r['read']) if self.count else self.head(([dict(type='text', text=r['answer'])] if r['answer'] or not r['calls'] else []) + [self.use(c) for c in r['calls']], r)
    def start(self): self.open = False; return self.event('message_start', message=self.head())

    def piece(self, t):
        out = '' if self.open else self.event('content_block_start', index=0, content_block=dict(type='text', text='')); self.open = True
        return out + self.event('content_block_delta', index=0, delta=dict(type='text_delta', text=t))

    def last(self, r):
        n = int(self.open); out = self.event('content_block_stop', index=0) if self.open else ''
        for k, c in enumerate(r['calls'], n): out += self.event('content_block_start', index=k, content_block=dict(self.use(c), input={})) + self.event('content_block_delta', index=k, delta=dict(type='input_json_delta', partial_json=json.dumps(c[2], ensure_ascii=False))) + self.event('content_block_stop', index=k)
        return out + self.event('message_delta', delta=dict(stop_reason=self.why(r), stop_sequence=r.get('hit') or None), usage=dict(input_tokens=r['read'], output_tokens=r['tokens'])) + self.event('message_stop')   # what was read is known only now, not at message_start

    def broken(self, e): return self.event('error', error=dict(type='api_error', message=str(e)))


class Count(Messages): count = True


class Ollama(Form):
    """POST /api/chat"""
    kind, STREAMS = 'application/x-ndjson', True
    TAKEN = {'model', 'messages', 'stream', 'options', 'format', 'tools', 'think', 'keep_alive'}
    OPTIONS = dict(top_k=(0,), min_p=(0,), repeat_penalty=(1,), presence_penalty=(0,), frequency_penalty=(0,))

    def known(self):
        for k, x in self.v.items():
            if k not in self.TAKEN and x not in (None, '', [], False): raise self.no('“%s” is not supported here yet.' % str(k)[:60], k)

    def said(self, v):
        out, last = [], []
        for m in self.rows(v.get('messages'), ('system', 'user', 'assistant', 'tool')):
            text = self.parts(m.get('content'))[0] if isinstance(m.get('content') or '', str) else None; shown = m.get('images') or []; calls = []
            if text is None or not isinstance(shown, list) or some(m.get('thinking')): raise self.no('The content of a message has to be text, with pictures in base64 under images.', 'messages', 'invalid')
            for n, c in enumerate(self.called(m)):
                f = c.get('function') if isinstance(c, dict) else None
                if not isinstance(f, dict): raise self.no('A tool call in the conversation is not whole.', 'messages', 'invalid')
                calls.append((c.get('id') or 'c%d-%d' % (len(out), n), f.get('name'), f.get('arguments') if f.get('arguments') is not None else {}))
            i = m.get('tool_call_id')
            if calls: last = list(calls)
            if m['role'] == 'tool':   # often without a number: then it belongs to the first call of that name, or to the next one
                name = m.get('tool_name') or m.get('name'); at = next((c for c in last if (c[0] == i if i else c[1] == name if name else True)), None)
                if at: last.remove(at); i = at[0]
            out.append(dict(role=m['role'], content=text, pictures=shown, calls=calls, id=i))
        return out

    def keep(self, x):
        """How long the model stays in memory after this answer: seconds, or a time as Ollama writes it, such as “1h30m”."""
        if isinstance(x, str) and (m := re.fullmatch(r'0|(?:\d{1,6}(?:\.\d{1,3})?(?:ms|s|m|h)){1,4}', x)): return sum(float(n) * {'ms': .001, 's': 1, 'm': 60, 'h': 3600}[u] for n, u in re.findall(r'([\d.]+)(ms|s|m|h)', x))
        if x is None or type(x) in (int, float) and x >= 0: return x
        raise self.no('keep_alive has to be a number of seconds from 0, or a time such as “10m”. A model is not kept for ever here.', 'keep_alive', 'invalid')

    def read(self, v):
        if v.get('think') not in (None, False): raise self.no('“think” is not supported here yet.', 'think')
        o = v.get('options') or {}
        if not isinstance(o, dict): raise self.no('options has to be an object.', 'options', 'invalid')
        for k, x in o.items():
            if k in ('num_predict', 'temperature', 'top_p', 'seed', 'stop') or x is None or k == 'num_ctx' and type(x) is int and 0 < x <= self.window: continue
            if not (k in self.OPTIONS and any(same(x, n) for n in self.OPTIONS[k])): raise self.no('The option “%s” is not supported here with this value yet.' % str(k)[:60], k)
        f = v.get('format'); n = o.get('num_predict')
        if f not in (None, '', 'json') and not isinstance(f, dict): raise self.no('format may be “json” or a JSON schema.', 'format', 'invalid')
        return dict(messages=self.said(v), limit=None if n in (None, -1) and type(n) is not bool else n, temperature=o.get('temperature'), top_p=o.get('top_p'), seed=o.get('seed'), stop=o.get('stop'), keep=self.keep(v.get('keep_alive')), schema=dict(type='object') if f == 'json' else f or None, tools=functions(self, v.get('tools')))

    def body(self, t, calls=()): return dict(message=dict(role='assistant', content=t, **(dict(tool_calls=[dict(id=i, function=dict(name=n, arguments=g)) for i, n, g in calls]) if calls else {})))
    def row(self, t, calls=(), **m): return dict(model=self.name, created_at=now(), **self.body(t, calls), **m)
    def whole(self, r, text=None): return self.row(r['answer'] if text is None else text, r['calls'], done=True, done_reason='length' if r['cut'] else 'stop', total_duration=nano(r['seconds']), load_duration=nano(r['loading']), prompt_eval_count=r['read'], prompt_eval_duration=nano(r['reading']), eval_count=r['tokens'], eval_duration=nano(r['tokens'] / r['speed'] if r['speed'] else 0))
    def start(self): return ''
    def piece(self, t): return json.dumps(self.row(t, done=False)) + '\n'
    def last(self, r): return (json.dumps(self.row('', r['calls'], done=False)) + '\n' if r['calls'] else '') + json.dumps(self.whole(dict(r, calls=[]), '')) + '\n'
    def broken(self, e): return json.dumps(dict(error=str(e))) + '\n'


class Generate(Ollama):
    """POST /api/generate"""
    TAKEN = {'model', 'prompt', 'system', 'images', 'stream', 'options', 'format', 'think', 'raw', 'keep_alive'}

    def read(self, v):
        x = super().read(v)
        if not self.flag('raw'): return x
        if some(v.get('system')) or some(v.get('images')) or some(v.get('format')): raise self.no('With raw only prompt and options count: no system, images or format.', 'raw')
        return dict(plain=v['prompt'], messages=None, **{k: x[k] for k in ('limit', 'temperature', 'top_p', 'seed', 'stop', 'keep')})

    def said(self, v):
        if not isinstance(v.get('prompt'), str) or not v['prompt']: raise self.no('prompt has to be a text.', 'prompt', 'invalid')
        if not isinstance(v.get('system') or '', str): raise self.no('system has to be a text.', 'system', 'invalid')
        if not isinstance(v.get('images') or [], list): raise self.no('images has to be a list.', 'images', 'invalid')
        return ([dict(role='system', content=v['system'])] if v.get('system') else []) + [dict(role='user', content=v['prompt'], pictures=v.get('images') or [])]

    def body(self, t, calls=()): return dict(response=t)


class Plain(Chat):
    """POST /v1/completions: the model goes on with a text as it is, without a chat template."""
    TAKEN = {'model', 'prompt', 'stream', 'stream_options', 'max_tokens', 'temperature', 'top_p', 'seed', 'stop'}
    IGNORED = {'user'}
    NEUTRAL = dict(presence_penalty=(0,), frequency_penalty=(0,), n=(1,), best_of=(1,), echo=(False,), logit_bias=({},), suffix=('',))

    def read(self, v):
        p = v.get('prompt'); p = p[0] if isinstance(p, list) and len(p) == 1 else p
        if not isinstance(p, str): raise self.no('prompt has to be one text here. Several at once, or numbers of tokens, are not supported yet.', 'prompt', 'unsupported')
        x = super().read(dict(v, messages=[dict(role='user', content='')])); return dict(plain=p, messages=None, **{k: x[k] for k in ('limit', 'temperature', 'top_p', 'seed', 'stop')})

    def row(self, t, why=None): return dict(index=0, text=t, logprobs=None, finish_reason=why)
    def base(self, kind, **more): return dict(id='cmpl-' + self.run[4:], object='text_completion', created=self.made, model=self.name, **more)
    def whole(self, r): return self.base('', choices=[self.row(r['answer'], self.why(r))], usage=self.fact(r))
    def bit(self, delta, why=None): return self.data(self.base('', choices=[self.row(delta.get('content') or '', why)], **(dict(usage=None) if self.usage else {})))
    def start(self): return ''


class Words(Form):
    """POST /denbox/v1/tokenize: the numbers of a text, as one model reads it. The model has to be loaded for it."""
    TAKEN = {'model', 'text'}
    def read(self, v): return dict(messages=None, words=dict(text=v.get('text')))
    def whole(self, r): return dict(model=self.name, tokens=r['ids'], count=len(r['ids']))


class Back(Words):
    """POST /denbox/v1/detokenize"""
    TAKEN = {'model', 'tokens'}
    def read(self, v): return dict(messages=None, words=dict(tokens=v.get('tokens')))
    def whole(self, r): return dict(model=self.name, text=r['answer'])


class Embed(Form):
    """Embeddings of OpenAI: numbers that stand for the meaning of a text."""
    TAKEN, IGNORED, embeds = {'model', 'input', 'encoding_format', 'dimensions'}, {'user'}, True

    def read(self, v):
        if v.get('encoding_format') not in (None, 'float', 'base64'): raise self.no('encoding_format may be float or base64.', 'encoding_format', 'invalid')
        return dict(texts=v.get('input'), size=v.get('dimensions'))

    def whole(self, r):
        as_ = (lambda x: base64.b64encode(struct.pack('<%df' % len(x), *x)).decode()) if self.v.get('encoding_format') == 'base64' else lambda x: x
        return dict(object='list', data=[dict(object='embedding', index=n, embedding=as_(x)) for n, x in enumerate(r['vectors'])], model=self.name, usage=dict(prompt_tokens=r['read'], total_tokens=r['read']))


class OllamaEmbed(Form):
    TAKEN, NEUTRAL, embeds = {'model', 'input', 'dimensions'}, dict(truncate=(False,), options=({},)), True   # truncate: a text is never cut here
    def read(self, v): return dict(texts=v.get('input'), size=v.get('dimensions'))
    def whole(self, r): return dict(model=self.name, embeddings=r['vectors'], total_duration=nano(r['seconds']), load_duration=0, prompt_eval_count=r['read'])


class OldEmbed(OllamaEmbed):
    TAKEN = {'model', 'prompt'}
    def read(self, v):
        if not isinstance(v.get('prompt'), str): raise self.no('prompt has to be a text.', 'prompt', 'invalid')
        return dict(texts=v['prompt'])
    def whole(self, r): return dict(embedding=r['vectors'][0])


AT = {'/v1/embeddings': Embed, '/api/embed': OllamaEmbed, '/api/embeddings': OldEmbed, '/v1/chat/completions': Chat, '/v1/completions': Plain, '/denbox/v1/tokenize': Words, '/denbox/v1/detokenize': Back, '/v1/responses': Responses, '/v1/messages': Messages, '/v1/messages/count_tokens': Count, '/api/chat': Ollama, '/api/generate': Generate}

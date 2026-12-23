"""Cloud answers through Hugging Face Inference Providers, used only when the owner chose a cloud model.

Endpoint (OpenAI-compatible, documented at huggingface.co/docs/inference-providers/tasks/chat-completion):
  POST https://router.huggingface.co/v1/chat/completions   with  Authorization: Bearer <the owner's own token>
The token comes from the macOS Keychain through the app and a pipe to this one worker: never from a file, an environment or an
argument. Only text is sent, and only the text the owner saw and said yes to for this one answer (outgoing.py): without that
yes, `allow` was not called and nothing is sent, whichever worker asks. Pictures are not sent.
"""
import json, os, ssl, time, urllib.error, urllib.request
import outgoing, redact

ROUTER = 'https://router.huggingface.co/v1/chat/completions'


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """The token must reach only the router: a redirect is refused instead of followed."""
    def redirect_request(self, *a, **k): return None


_open = urllib.request.build_opener(_NoRedirect, urllib.request.HTTPSHandler(context=ssl.create_default_context())).open


class CloudError(Exception):
    pass


class Processor:
    cloud = True
    tokenizer = None

    def __init__(self, a): self.model = a.get('model')


class Chunk:
    def __init__(self, text, tps, prompt_tokens=0):
        self.text, self.generation_tps, self.prompt_tokens = text, tps, prompt_tokens


def _text(content):
    if isinstance(content, str): return content
    return '\n'.join(p.get('text', '') for p in content if isinstance(p, dict) and p.get('type') == 'text')


_yes = {}   # what the owner allowed for this one worker


def allow(grant, mark):
    """Opens the way for one answer. `mark` is computed by the worker from what it is about to send."""
    if not isinstance(grant, dict) or grant.get('mark') != mark:
        raise CloudError('What would be sent is not what you were shown, so nothing was sent. Send the message again to see it.')
    _yes.clear(); _yes.update(grant)


def request(model, messages, limit, temperature, token, stream=True):
    body = json.dumps(dict(model=model, messages=[dict(role=m['role'], content=_text(m['content'])) for m in messages],
                           max_tokens=int(limit), temperature=float(temperature), stream=stream)).encode()
    req = urllib.request.Request(ROUTER, data=body, method='POST',
                                 headers={'Authorization': 'Bearer ' + token, 'Content-Type': 'application/json', 'User-Agent': 'DENBOX-AI/1.0'})
    try:
        return _open(req, timeout=120)
    except urllib.error.HTTPError as e:
        detail = e.read(400).decode('utf-8', 'replace')
        raise CloudError({401: 'Hugging Face did not accept your token. Check it in Preferences, Models.',
                          402: 'Your Hugging Face account has no credit left for this provider. Add credit on huggingface.co or choose a model on this Mac.',
                          403: 'Your token is not allowed to use Inference Providers, or this model needs access approval.',
                          404: 'This model is not available from any inference provider right now.',
                          429: 'The provider is limiting requests. Wait a moment and try again.'}.get(e.code, 'The provider answered %d: %s' % (e.code, redact.redact(detail.replace(token, '[removed]'))[:160])))
    except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
        raise CloudError('The connection to Hugging Face failed, so no answer arrived. Check your connection and try again.')


class Model:
    def __init__(self, a):
        self.model = a['model']; self.token = _yes.get('token')
        if os.environ.get('HARBOR_CASE'): raise CloudError('Legal cases stay on this Mac, so nothing was sent to the cloud model.')
        if os.environ.get('HARBOR_KNOWLEDGE'): raise CloudError('Knowledge answers stay on this Mac, so nothing was sent to the cloud model.')
        if _yes.get('model') != self.model: raise CloudError('Nothing was sent. A cloud answer needs your yes after you have seen what would be sent to this model.')
        if not self.token: raise CloudError('No Hugging Face token is stored. Add one in Preferences, Models.')

    def stream(self, messages, limit, temperature=0.0):
        for m in messages:
            for s in outgoing.secrets(_text(m['content'])):
                if s['id'] not in _yes.get('secrets', ()): raise CloudError('Nothing was sent. The text holds something that looks like a %s (%s), and you have not decided about it.' % (s['kind'], s['hint']))
        start = time.time(); n = 0
        with request(self.model, messages, min(limit, 4096), temperature, self.token) as r:
            for raw in r:
                line = raw.decode('utf-8', 'replace').strip()
                if not line.startswith('data:'): continue
                data = line[5:].strip()
                if data == '[DONE]': break
                try: delta = json.loads(data)['choices'][0].get('delta', {}).get('content') or ''
                except (ValueError, KeyError, IndexError): continue
                if delta:
                    n += 1; yield Chunk(delta, n / max(0.01, time.time() - start))

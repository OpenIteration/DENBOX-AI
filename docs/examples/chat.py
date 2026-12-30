"""One question to the local API, answered in pieces. Only Python itself is needed. Before: export DENBOX_KEY=…  (denbox keys new python)"""
import json, os, urllib.request

url = os.environ.get('DENBOX_URL', 'http://127.0.0.1:11633')
ask = dict(model='denbox', stream=True, max_tokens=200, messages=[dict(role='user', content='Name three colours.')])
request = urllib.request.Request(url + '/v1/chat/completions', json.dumps(ask).encode(), {'Content-Type': 'application/json', 'Authorization': 'Bearer ' + os.environ['DENBOX_KEY']})
with urllib.request.urlopen(request) as answer:
    for line in answer:
        line = line.decode().strip()
        if line.startswith('data: ') and line != 'data: [DONE]':
            for choice in json.loads(line[6:])['choices']: print(choice['delta'].get('content') or '', end='', flush=True)
print()

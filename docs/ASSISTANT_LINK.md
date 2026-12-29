# The models of DENBOX AI for the assistant of PerfLimiter

PerfLimiter, a separate app, can have an assistant. It has no model of its own: it uses those of DENBOX AI on the same Mac. DENBOX AI does the
models, their downloads, tests and answers. PerfLimiter does the Mac: readings, permissions and changes. DENBOX AI gets text and gives text;
it knows no control of PerfLimiter and cannot change one.

## How they talk

PerfLimiter checks the app in `/Applications` (owner, rights, intact signature with the name `local.denbox.ai`) and starts, in the data folder
of DENBOX AI, `denbox-runtime/bin/python3 -I <app>/Contents/Resources/denbox/assistantlink.py`. They talk through the pipe of this start. There
is no port, no socket and no service, so nothing else can connect and nothing stays behind: when the pipe closes, downloads are paused with
everything received kept, the model is let go and the program ends. DENBOX AI itself does not have to be open. One copy runs at a time.

`assistantlink.py` looks at the program that started it: its running code must be intact and call itself `com.perflimiter.app`. Both apps are
signed ad hoc. That shows that a program is complete, not who made it.

## Requests

One JSON object on one line, at most 256 KB: `{"v": 1, "id": "a1", "op": "models"}`. Unknown requests, unknown, missing or repeated fields
and values outside their range are refused. Answers carry the same `id`: any number of `{"event": …}`, then one `{"ok": …}` or
`{"error": "for the person", "code": "for the program"}`. `hello` names the versions both know; the highest is used.

| Request | What it does |
|---|---|
| `hello`, `pair`, `unpair`, `bye` | Version and permission. `pair` needs `approved: true`, after the owner pressed Connect |
| `models`, `recommend` | Models here, and three recommended kinds. No connection is used unless `recommend` says `online: true` |
| `search`, `details`, `download`, `resume` | Hugging Face, each only with `approved: true` |
| `pause`, `discard`, `import`, `test`, `remove` | As in Preferences, Models. `test` is needed before a model answers. The model DENBOX AI uses cannot be removed from PerfLimiter |
| `chat`, `cancel`, `unload`, `status` | Answers in pieces, Stop, letting go of the model, and what is loaded now |

## What stays as it is

- The model chosen in DENBOX AI (`active-model.json`) is never written. PerfLimiter keeps its own choice.
- Model files are shared. A model that is here is not loaded a second time.
- The conversations of DENBOX AI go first. A question from PerfLimiter waits until the engine is free, and its idle model leaves memory as
  soon as DENBOX AI needs the engine. An answer PerfLimiter has begun is finished; DENBOX AI waits for it as for its own.
- A model is loaded only for a question, after the same memory check as in DENBOX AI, and leaves after two minutes without one (PerfLimiter
  can choose 0 seconds to an hour). When macOS reports that memory is short it leaves at once; at a critical level the answer ends too.
- Only models that DENBOX AI runs itself (MLX and GGUF) are used. Its Hugging Face token, cloud models, your own oMLX, Ollama and LM Studio are not.

## The permission

`assistant-link.json` holds whether PerfLimiter may ask, since when, and the SHA-256 of the word it has to say. Preferences → Performance
shows it. **Stop lending models** counts from the next request on, and PerfLimiter cannot give it back to itself. This keeps the two apps honest and you
informed. It is no wall against another program of your account, which could read the files of DENBOX AI anyway.

## Two programs, one list of models

`models/.registry-lock` lets one program at a time change the list. Rows PerfLimiter's requests work on carry `by: assistant`; at its start the
app leaves these alone while `assistant.lock` is held, and each program puts only its own cut-off downloads and tests right.

`tests/test_assistantlink.py` checks all of this with a made-up model and a made-up Hugging Face.

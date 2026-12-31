# The local API

Other programs on this Mac can ask the models of DENBOX AI for text, in the forms of OpenAI, Anthropic and Ollama that many of them already know. It is **off** until you
start it, it never starts by itself, and it ends when you stop it or when the Mac restarts. Closing the app does not end it.

In the app: **Preferences, Local API** starts, restarts and stops it, makes and takes back keys, and shows the model in memory and the last answers. In a terminal:

```
denbox keys new "my editor"        # shown once
denbox serve                       # or: denbox server start
curl http://127.0.0.1:11633/v1/chat/completions -H "Authorization: Bearer $KEY" -H "Content-Type: application/json" \
  -d '{"model": "denbox", "messages": [{"role": "user", "content": "Say hello"}]}'
```

`denbox` means the model chosen in the app. Any other name from `denbox list` works too.

## Who may ask

- It listens on 127.0.0.1 only. There is no setting for another address.
- Every request except `/healthz` needs a key (`Authorization: Bearer …` or `x-api-key`). Only the SHA-256 sum of a key is kept. `denbox keys revoke ID` counts from the next request on.
- A key gives answers. With `--admin` it may also let go of the model, stop the service and see the runs of all keys. Neither can change a setting, choose a model, download or remove one.
- Pages of websites are refused: a request with an `Origin`, or for another host name, gets 403, and no answer carries a header that would let a page read it.
- A request gets text from a model and nothing else: no tool, file, chat, clipboard, camera, microphone or screen. If a program offers tools of its own, the model may **propose** to call one. The proposal is part of the answer; DENBOX AI never carries it out. What the program does with it is up to that program and you.
- An address in a request is never opened: a picture has to be inside the request, and a schema may only point into itself.
- A program that asks is told apart by its key, not by what it says it is.

## Addresses

| Address | What it gives |
|---|---|
| `GET /healthz` | `{"ok": true}`, without a key |
| `GET /v1/models`, `/v1/models/{id}` | The models that can answer, with `digest`, `context` and the exact `key` |
| `POST /v1/chat/completions` | An answer, whole or with `"stream": true` as events that end with `[DONE]` |
| `POST /v1/responses` | The same in the newer form of OpenAI. Nothing is kept between two requests, whatever `store` says: send the whole conversation each time |
| `POST /v1/messages`, `/v1/messages/count_tokens` | The form of Anthropic |
| `POST /v1/completions` | Goes on with a text exactly as it is, without the chat template. With Ollama: `/api/generate` with `"raw": true`. One text in a request; no `suffix`, `echo` or `logprobs` |
| `POST /denbox/v1/tokenize`, `/denbox/v1/detokenize` | `{model, text}` gives `{tokens, count}`, and `{model, tokens}` gives `{text}`, as that model reads it. It loads the model |
| `POST /v1/embeddings`, `/api/embed`, `/api/embeddings` | Numbers that stand for the meaning of a text (below) |
| `GET /api/version`, `/api/tags`, `/api/ps`, `POST /api/show` | The forms of Ollama |
| `POST /api/chat`, `/api/generate` | An answer in pieces, one JSON object on a line, unless `"stream": false` |
| `GET /openapi.json` | This interface as OpenAPI 3.1, also in [openapi.json](openapi.json). It is made from the same tables that check a request |
| `GET /denbox/v1/status` | The loaded model, how many wait, the size of a conversation |
| `GET /denbox/v1/runs`, `/runs/{id}`, `/runs/{id}/events?after=N` | The record of runs (below); `after` picks up where a client left off |
| `POST /denbox/v1/runs/{id}/cancel` | Stop |
| `POST /denbox/v1/admin/unload`, `/admin/stop` | With an admin key |

## What is understood

| | Chat Completions | Responses | Messages | Ollama |
|---|---|---|---|---|
| Conversation | `messages` | `input`, `instructions` | `messages`, `system` | `messages`; `prompt`, `system` |
| Length, 1024 tokens if nothing is said | `max_completion_tokens`, `max_tokens` | `max_output_tokens` | `max_tokens` (needed) | `options.num_predict` |
| `temperature`, 0 to 2, **0 if nothing is said** | yes | yes | yes | in `options` |
| `top_p`, 0.01 to 1, 1 if nothing is said | yes | yes | yes | in `options` |
| `seed`, for the same choice again | yes | – | – | in `options` |
| Texts that end the answer, up to 8 | `stop` | – | `stop_sequences` | `options.stop` |
| Pictures, up to 4: PNG, JPEG, WebP in base64 | `image_url` with `data:` | `input_image` with `data:` | `image`, `base64` | `images` |
| Tools of your program, up to 64 | `tools` | `tools` | `tools` | `tools` in `/api/chat` |
| An answer that follows a JSON schema | `response_format` | `text.format` | `output_config.format` | `format` |

- **Pictures** need a model that reads them (`abilities` in `/v1/models`). They are made smaller, to at most 1024 points on the longer side: places in a larger picture have to be converted.
- **Tools** are proposed only by models that were made for it. `abilities` names `tools` once a model has passed the tool test of the app. A turn with tools comes in one piece at its end. `tool_choice` may be `auto` or `none`;
  that a model calls a tool, or a certain one, cannot be forced. The arguments are JSON, but nobody has checked them against your schema or for sense: do that before you act on them.
- **`top_p` and `seed`** count only with a `temperature` above 0. The same seed gives the same answer for the same request, model and engine on the same Mac; another version of the engine may choose differently.
- **A schema** is kept by the engine itself: words that would break it cannot be chosen. That says nothing about whether the content is true. An answer that reaches its length first is not whole JSON, and says so (`length`, `max_tokens`, `incomplete`).
- Tools cannot be used together with pictures, a schema or `stop` yet.
- **`keep_alive`** (in `/api/chat` and `/api/generate`) says how long the model stays loaded after this answer: seconds or a time such as `10m`, from 0 up to one hour, or up to `--keep` if that is longer. It counts until the next answer. A request without it uses the time of the service. The model also goes earlier when memory gets short or another part of DENBOX AI needs the room; `/api/ps` says what is true. “For ever” (a negative number) is refused, and so is an empty question that only loads or unloads.
- Several `system` or `developer` messages at the beginning become one, because most models know only one.
- Accepted without any effect: `user`, `metadata`, `safety_identifier`, `prompt_cache_key`, `parallel_tool_calls`, `store`, `detail` of a picture, `strict` of a tool, and `cache_control`.

Everything else is **refused by name** with 400, unless its value changes nothing (such as `n: 1`). Not there yet: sound, video and files, reranking, `previous_response_id`,
the reasoning of a model. A conversation that is too long is refused; nothing is cut out of it in silence. No other model and no cloud steps in for one that cannot answer.

## Embeddings

The model is `macos-sentences`: the sentence model that comes with macOS, the same one that Knowledge searches with. Nothing is downloaded, and it takes no turn from the engine. It gives 512 numbers for a text, of length one,
for texts in 20 languages with Latin letters. Up to 256 texts in a request, each up to 255 tokens (about 150 words). A longer one is **refused, not cut**, so `truncate: true` is refused too.
Compare its numbers only with each other. It is a small general model: it finds texts that are about the same thing, and it was not measured against larger ones. Texts that have nothing in common still get about 0.74, so look at the
order, not at a fixed limit. Embedding models from Hugging Face are not supported yet. A Mac without this part of macOS gets 409.

| Code | Why |
|---|---|
| 400 | The request is not right, too long, or wants something that is not there yet |
| 401, 403 | No valid key; a website, another host, or a key that may not do this |
| 404, 409 | No such model or run; a model that has not passed its test, a name that means several, or an answer that was stopped |
| 413 | More than 52 MB. Of those above 4 MB two are read at a time |
| 500 | The model or its engine failed, or wrote a tool call that cannot be read (`tools`) |
| 503 | Too little memory, or more than 8 requests wait. `Retry-After` says when to try again |

## One engine

There is one engine at a time on the Mac, and the app comes first: the service waits while DENBOX AI answers, and lets go of its model when the app needs the engine. Requests are answered one after the
other. The model stays loaded for 120 seconds after an answer (`--keep`). When macOS says that memory is critically short, the answer ends and says so. If the client hangs up, its answer ends and its place in the queue is free. So it does if a client reads nothing of its answer for five seconds.
A connection has five seconds to show a valid key; then it is closed.

## The record of runs

`runs.jsonl` in the data folder, for this account only, holds for each answer: a number (`run-…`, also in the header `X-Request-Id`), who asked for it (the app, the command line or the API, and which key), the model and
its fingerprint, the times, the number of tokens and how it ended. **It never holds a word of a question or an answer.** Temporary chats and legal cases leave no line. It keeps the last 1000. A run whose program
ended without saying how is shown as `interrupted`.

The fingerprint (`digest`) is the SHA-256 of the exact revision of a model: the commit its files were checked against, or the sums of your own files. The app, the command line and the API show the same one for the same files.

## Examples

In [examples](examples): `chat.sh` (curl), `chat.py` (Python, in pieces), `chat.mjs` (Node, JSON of a given form) and `chat.ps1` (PowerShell). They need nothing else and read the key from `DENBOX_KEY`. `tests/test_serve.py` runs
them as they stand there; the one for PowerShell only where PowerShell is installed. That is so on the Macs of GitHub; it was not tried on Windows.

Code: `desk.py` (one way for every request), `forms.py` (the words of each form), `serve.py`, `runs.py`; the engine is that of `assistantlink.py`. Proof: `tests/test_serve.py`, `tests/test_forms.py`, `tests/test_serveorder.py`, `tests/test_servepage.py`, and with a real model
`.engineering/tests/real/one_request.py` and `clients.py` (the libraries openai 2.48.0, anthropic 0.125.0 and ollama 0.6.5 for Python, openai 7.82.1 and ollama 0.6.4 for JavaScript).

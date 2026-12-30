# Which engine runs a model

Traced on 2026-12-22 at `cf333f0`, then corrected. `tests/test_runtimes.py` holds the rules below.

## The record

`active-model.json` (data folder) names the model chosen in the app: `key`, `runtime` (the engine), `path`, `kind`, `repo`, `commit`; for a GGUF model also `file`, `size`, `context`, `kv`, `mmproj`, `variant` (`models.RECORD`). `blind` marks an MLX picture model that failed its picture test: loaded as before, given no pictures.
`models.set_active()` is the only writer. For one answer, the same fields travel in the environment variable `HARBOR_MODEL` of
that answer's process, and win over the file. `q4run` reads `runtime` to pick the interpreter; `qwen.load4()` reads the whole record to load the model.

## Who asks for what

| Path | Chosen by | Record the worker sees |
|---|---|---|
| Normal answer | `studio.py` `ask` → `models.active()` | `active-model.json` |
| Scheduled task | `studio.py` `perform` | `active-model.json` |
| Answer again with another model (the one-answer override; Side by side only shows the results) | the page sends `model`, `ask` checks that it is READY and not cloud | `HARBOR_MODEL` |
| Try again, Regenerate, an edited message | `ask` with `replace` | `active-model.json`: the model chosen **now**, not the one that wrote the first version |
| Branch | copies the turns into a new chat, no model involved; its next answer is a normal answer | `active-model.json` |
| Agent task (project, Mac app, web) | `agent.fit()` decides before the start: a coding task needs oMLX, or a model of a built-in engine (MLX or GGUF) that passed the tool test; Mac apps and the web need a model of a built-in engine that passed the controls test, with or without pictures. A model in the owner's oMLX may start those untested, marked as such, because it did before the test existed; `controltest()` in `studio.py` tests it only on a press, through `q4run` as for an answer. Every step there is checked by `wellformed()` in `gate.py` before the owner, the app or the page sees it. Then `agent.py` starts `q4run agentworker.py` | `active-model.json`; there is no override for tasks |
| Live voice, "describe this picture" on import | `talkworker.py`, `visual.py` through `q4run` | `active-model.json` |
| Legal case | `coordinator.py` → `legalflow.py` → `q4run legalworker.py`; cloud is refused before it starts | as for an answer |
| Cloud answer | `ask` shows the text and waits for a yes (`outgoing.py`), then `coordinator.py` → `worker4.py` → `cloud.py`; no other worker can use the cloud | `active-model.json`, and the model named in the yes |
| Tests after a download or import (text, pictures, data, tools) | `modelcheck.py` with `probes.py`, one process for text and pictures and one for data and tools (one more after a test that broke off), always in the built-in runtime | the registry row (`models/registry.json`) |

## What was wrong

`q4run` started from "oMLX" and only left it for `bundled` and `cloud`. So a missing file, damaged JSON, a missing `runtime` or an
ID it did not know all started the owner's private oMLX with its own checkpoint, whatever model the app showed. `qwen.py` and
`coordinator.py` made the same assumption when the file could not be read.

## The rule now

The engines and their IDs are one list, `ENGINES` in `backends.py`:

| ID | Engine | Needs |
|---|---|---|
| `bundled` | MLX in DENBOX's own runtime | `denbox-runtime/bin/python3` |
| `llama` | llama.cpp (`llama-server`, Metal), for GGUF files | `denbox-runtime/llama/llama-server`, packaged by `package/llama.command` |
| `omlx` | the owner's private oMLX, for their own checkpoint only | an existing `oMLX.app`; never shipped, never offered |
| `ollama`, `lmstudio` | Ollama or LM Studio, run by the owner | a connection the owner made |
| `cloud` | Hugging Face Inference Providers, opt-in | the owner's token |

- `backends.fault()` says what is wrong with a record; `backends.chosen()` gives a worker its checked record or raises that text.
  There is no default ID and no fallback. `q4run` treats only `omlx` apart, and only if it is named and present.
- Repair: a damaged `active-model.json` is left as it is. `models.active()` then answers None and `models.trouble()` says why; the
  message box, Preferences, Models and Diagnostics show that text, and "Use this model" writes a good record. A registry row with
  no usable engine is listed as Failed, and "Check again" (`models.repair()`) sets the engine its files need, never oMLX.
- Migration: an installation with the owner's checkpoint and oMLX but **no** record (from before the hub) gets one written by name,
  once, when the app starts. Records written by 0.16 are valid as they are and are not rewritten.

## One interface

`qwen.load4()` gives a worker a `Model`, whatever the engine is: `mlxengine.py` (MLX text and pictures, also the owner's checkpoint in
oMLX), `llamacpp.py`, `servers.py` or `cloud.py`. A worker uses only these (`tests/test_adapters.py`):

- `sees`: whether the model itself gets pictures.
- `stream(messages, limit, temperature, think, images)`, and `schema` (a JSON schema the answer has to follow) for the two engines that DENBOX AI runs itself: steps with `text`, `count` (tokens so far), `generation_tps`, `prompt_tokens` and
  `cut` (all the room was used). Asked to think, every engine ends the reasoning with `</think>`; a model that cannot think has that mark before its first word. `images` are opened pictures (`qwen.pictures()`) for the
  last message; a model that does not see refuses them in words.
- `close()`: frees the memory, as far as it is DENBOX's own.
- What goes wrong is a `ValueError` whose text is for the owner. `broke` on it means that DENBOX's own engine ended or had no memory left (`Broke` in `llamacpp.py` and `mlxengine.py`):
  that says nothing about the model or the question, so it is no result of a test and counts as a failure of the engine.
- `room(limit)`: how many tokens a conversation and an answer of `limit` tokens may have together, or 0 if that is not known here (cloud). `count(messages, think)`: how
  many tokens a conversation has; an estimate for Ollama and LM Studio. With both, `fitted()` in `budget.py` makes a chat that is too long shorter before it is sent.
- `call(messages, tools, limit, think, alive)`, built-in engines only: one turn in which the model may use tools, as (what it says, the calls). It
  runs nothing. A call that nobody can read raises `Unreadable`, also when llama-server itself refuses it; asking again may help. `alive()` is called for
  every piece the model writes, so that who waits can tell a slow model from an engine that hangs. Used by the tool test (`probes.py`) and by the agent.
  `tests/test_llama.py` tries it with the packaged llama-server and a model made on the spot.
- `size(messages, tools, think)`, built-in engines only: how many tokens that prompt has. llama-server counts it itself.

**What a model gets of a chat** (`history()` in `outgoing.py`, the same for every engine and for voice): the last 8 questions and answers. Messages up to 1,200 letters and answers
up to 3,000 are whole; longer ones share 24,000 letters more, first the newest answer, because Continue goes on from its end, then what the owner wrote, from the newest back.
The text of the files sent last is there with up to 20,200 letters, that of older ones with 6,200. What does not fit keeps its beginning and its end, and the model is told how many
letters are missing in the middle. If that is still more than the model or the memory that is free now can hold, the long ones get shorter in steps, then the oldest question and
answer leave, and so on; the new message is never shortened. When the model did not get every word, a line below the answer says so (`older` in `stats`).

The agent (`agentworker.py`) has two ways to take a step. An MLX model that reads pictures uses `ids()`, the exact prompt with tools, and
`run()`, which can keep the read part of a conversation between steps. In a project `read()` of `mlxengine.py` reads what it wrote, as `call()`
does in the tool test. Every other built-in model uses `size()` and `call()`, and `mlx_vlm` is not imported for it. What the model asks for goes to `agent.py` in the same form both ways, so the questions, the sandbox, the undo
copies and the record do not depend on the model (`tests/test_textagent.py`). A context below 32,768 tokens is respected: older results
are shortened earlier, and a task that does not fit ends with a sentence that says so.

### Proposal, not built: MLX text models that keep what they have read

With an MLX text model, every step of a coding task reads the whole conversation again (card M40): `run()` starts mlx_lm without a cache.
mlx_lm can take one (`prompt_cache`) and cut it back (`trim_prompt_cache`). Tried on 2026-12-23 with Qwen3-0.6B, 14 steps up to 16,252 tokens: all 14
answers were the same as when read anew, and the waiting for the first words fell from 34.5 s to 9.3 s in total. It is safe only like this:

1. Keep the tokens that were read together with the cache. Before a step, compare them with the new prompt and cut the cache back to the common beginning.
   The beginning changes when an older result is shortened or the chat template drops earlier thinking; one step then reads most of it again.
2. Take the length from the cache (`offset`), not from counting words: after an answer that reached its limit it holds one token more than after one that ended by itself.
3. Only if `can_trim_prompt_cache()` is true, asked before every step. Many kinds of model keep a window or a running state that cannot be cut back
   (Gemma 3 and 4, gpt-oss, Qwen3.5, Mamba and others); they go on reading everything.
4. The cache lives in one worker process for one task, is never written to disk, and is thrown away after an error or a stop. Its memory grows with the
   conversation and has to be part of `need()`.

Ordinary answers gain nothing: each one loads the model anew. The place is `Model.call()` in `mlxengine.py`, with the picture engine's own cache as the pattern.

An engine that DENBOX AI does not run itself (`cloud.py`, `servers.py`) calls `outgoing.before()` in `stream()`, directly before each request.
It looks into the history again, so nothing goes out for a chat that is or has just become private, and nothing without the owner's yes
where one is needed. A new engine of this kind has to do the same; `backends.own()` counts an unknown one as not DENBOX AI's own.

## GGUF models (`llamacpp.py`)

Preferences, Models, "Use a model folder already on this Mac" takes a `.gguf` file, a folder with one, or any part of a split model. The
doctor checks it (docs/MODEL_COMPATIBILITY.md), it is linked where it is, and a test answer decides whether it is ready.

`qwen.load4()` starts the server and `predict()` streams from it, so chat, files, Knowledge, voice and legal cases take the same way as with an
MLX model: worker → guard → `llama-server`, all in the process group of the answer. Really run with Qwen3-0.6B on 2026-12-23: chat, an attached text, voice chat
(typed questions) and five requests in a made-up legal case. Knowledge was not run with a GGUF model. The way works, but so small a model is not fit for legal
cases: it answered one of four questions properly, gave only a reference for another, and took two for a request to analyse or to draft.

- **Private.** 127.0.0.1 on a port macOS picks; a new random key for each start, given in the environment of the server; web page, slots,
  tools, metrics and downloads off. The conversation is only in the body of the request, never on a command line or in a log.
- **Sandboxed.** No connection out, no other program, no writing except its own cache of compiled Metal code
  (`com.denbox.ai.llama` in the macOS cache folder, about 32 MB; without it each start takes seconds longer), and in the home folder and on
  other disks it can read only the model.
- **Never left behind.** The guard kills the server when its pipe from the worker closes (normal end, crash, kill -9) and on Stop. The
  worker ends when what started it is gone, and ends the server if the guard is gone.
- **Context.** 32,768 tokens for conversation and answer together, or `HARBOR_CONTEXT`; never more than the model was made for, and less
  on a Mac with little memory (at least 5 GB and a quarter of it stay for the rest). All of it is reserved at the start (`kv` is the bytes for one
  token), and counted before the model is loaded; if that much is not free, an answer gets only the context it can use (docs/MODEL_HUB.md).
- **Pictures** go to a model with a picture part that passed its test (`mmproj` in the record; docs/MODEL_COMPATIBILITY.md). They are sent as data
  inside the request; the server may not open files or addresses named in a message (`--media-path` is not set, and the sandbox allows neither).
  Not tested with a real picture model.
- **Coding tasks** after a passed tool test, in a project folder. Tasks in Mac apps and on the web need the controls test as well.
- Like every model it is loaded again for each answer; voice chat keeps it loaded.

## Other AI programs (`servers.py`)

**Neither is tested against the real program.** Ollama and LM Studio are not installed on the Mac this was written on. The tests use
stand-ins built from their published interfaces (`tests/fakeserver.py`).

- **Where.** One address for each program, typed by the owner, used only after Connect. No search for programs or ports, no redirects, no
  proxy settings. An address outside this Mac is not contacted before a second yes; a name counts as outside, except `localhost`.
- **What it sees.** The message, the recent conversation and text read from attachments, as with a cloud model. Because another program
  can keep or pass on what it gets, `backends.own()` keeps these engines (and cloud) away from legal cases, Knowledge, live voice and
  coding tasks. The same goes for a chat that holds any of them, and for their files (`rooms.local` and the checks in `outgoing.py`): the
  window refuses, and `worker4.py` checks again against the history. `servers.Model` sends nothing that did not pass there.
- **The question.** At an address on this Mac the connection is the yes, and the line below the message box names the program and the
  address. At any other address each answer is asked about first, as for the cloud, and look-alike keys and passwords need their own tick.
- **Can the text leave this Mac?** Yes, through LM Link, through a model Ollama runs online, or at another address: docs/DATA_PATHS.md.
- **Before each answer** the program is asked for the model again. If it is gone, or something else answers there, nothing is sent.
- **No fallback.** A program that is not running is named, and the choice stays as it is.
- **Memory.** The model is in the memory of the other program. DENBOX does not count, free or unload it.
- **Limits.** 16 MB for a list, 1 MB for one step, and an answer that runs far past the length asked for is ended. Pictures are not sent.

Ollama, read on 2026-12-22: docs.ollama.com/api/errors, docs.ollama.com/faq, docs.ollama.com/cloud, github.com/ollama/ollama
`docs/api.md` and `api/types.go` (main).

- `GET /api/version`, `GET /api/tags`, `POST /api/show`, `POST /api/chat` with `stream`; an error can come as a line in the stream, and a
  stream without `done: true` is incomplete.
- `num_ctx` is sent with each request, because the default of 4,096 tokens is small: 8, 16 or 32 thousand, whichever surely holds the
  conversation and the answer, or `HARBOR_CONTEXT`. Each digit and sign counts as a token of its own there (`tokens()` in `backends.py`), as in many models. `truncate` and `shift` are off, so a conversation that is too long gives an error. They are in
  `types.go` but not in the documentation; a version that ignores them could leave out the beginning without saying so.
- `think` is sent only to models that list the capability `thinking`.
- Models with `remote_host` or `remote_model`, or a name ending in `cloud`, run online at Ollama and are not offered; an answer that names
  a `remote_host` is ended.
- Stop closes the connection. That this ends the work in Ollama is its known behaviour, not something seen here.

LM Studio, read on 2026-12-22: lmstudio.ai/docs/developer/rest (and its pages list, chat, streaming-events),
.../developer/openai-compat (and chat-completions), .../developer/core/authentication, .../developer/api-changelog, and the LM Link FAQ in
github.com/lmstudio-ai/docs.

- `GET /api/v1/models` (LM Studio 0.4.0 and later) and `POST /v1/chat/completions` with `stream`. The chat of `/api/v1` is not used: it takes
  one message and continues a conversation that LM Studio stores.
- A key (API token) is sent if the owner entered one. It is kept in the Keychain, given to one worker through its pipe, never in an environment, and
  removed on Disconnect. A new connection starts without the old key.
- Not possible through this interface, and shown so: its version is always "unknown", its models have no fingerprint, and the context length is the one set in LM Studio.
  Reasoning can be switched off only in some versions and for some models, so DENBOX does not count on it: it is left out of the answer unless asked for, and a model that
  reasons before every answer (`capabilities.reasoning` in the list, `thinking.values` without `false` in Ollama, or seen while it answers, also with a cloud model) gets up to 8,192 tokens for that
  beside the words, but no more than the loaded length leaves (`Told` in `servers.py`). A conversation
  that surely does not fit the loaded length is not sent.
- With LM Link on, a model can run on another device of the owner, and the interface does not say so. The page tells the owner.

# Which engine runs a model

Traced on 2026-12-22 at `cf333f0`, then corrected. `tests/test_runtimes.py` holds the rules below.

## The record

`active-model.json` (data folder) names the model chosen in the app: `key`, `runtime` (the engine), `path`, `kind`, `repo`, `commit`; for a GGUF model also `file`, `size`, `context`, `kv` (`models.RECORD`).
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
| Agent task (project, Mac app, web) | `agentask` allows only oMLX, or the built-in engine with a picture model; then `agent.py` starts `q4run agentworker.py` | `active-model.json`; there is no override for tasks |
| Live voice, "describe this picture" on import | `talkworker.py`, `visual.py` through `q4run` | `active-model.json` |
| Legal case | `coordinator.py` → `legalflow.py` → `q4run legalworker.py`; cloud is refused before it starts | as for an answer |
| Cloud answer | `ask` shows the text and waits for a yes (`outgoing.py`), then `coordinator.py` → `worker4.py` → `cloud.py`; no other worker can use the cloud | `active-model.json`, and the model named in the yes |
| Test answer after a download or import | `modelcheck.py`, always in the built-in runtime | the registry row (`models/registry.json`) |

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
| `cloud` | Hugging Face Inference Providers, opt-in | the owner's token |

- `backends.fault()` says what is wrong with a record; `backends.chosen()` gives a worker its checked record or raises that text.
  There is no default ID and no fallback. `q4run` treats only `omlx` apart, and only if it is named and present.
- Repair: a damaged `active-model.json` is left as it is. `models.active()` then answers None and `models.trouble()` says why; the
  message box, Preferences, Models and Diagnostics show that text, and "Use this model" writes a good record. A registry row with
  no usable engine is listed as Failed, and "Check again" (`models.repair()`) sets the engine its files need, never oMLX.
- Migration: an installation with the owner's checkpoint and oMLX but **no** record (from before the hub) gets one written by name,
  once, when the app starts. Records written by 0.16 are valid as they are and are not rewritten.

## GGUF models (`llamacpp.py`)

Preferences, Models, "Use a model folder already on this Mac" takes a `.gguf` file, a folder with one, or any part of a split model. The
doctor checks it (docs/MODEL_COMPATIBILITY.md), it is linked where it is, and a test answer decides whether it is ready.

`qwen.load4()` starts the server and `predict()` streams from it, so chat, files, Knowledge, voice and legal cases work as with an MLX
model: worker → guard → `llama-server`, all in the process group of the answer.

- **Private.** 127.0.0.1 on a port macOS picks; a new random key for each start, given in the environment of the server; web page, slots,
  tools, metrics and downloads off. The conversation is only in the body of the request, never on a command line or in a log.
- **Sandboxed.** No connection out, no other program, no writing except its own cache of compiled Metal code
  (`com.denbox.ai.llama` in the macOS cache folder, about 32 MB; without it each start takes seconds longer), and in the home folder and on
  other disks it can read only the model.
- **Never left behind.** The guard kills the server when its pipe from the worker closes (normal end, crash, kill -9) and on Stop. The
  worker ends when what started it is gone, and ends the server if the guard is gone.
- **Context.** 32,768 tokens for conversation and answer together, or `HARBOR_CONTEXT`; never more than the model was made for, and less
  if memory is short. All of it is reserved at the start (`kv` is the bytes for one token), and counted before the model is loaded.
- **Not yet.** Pictures (a `mmproj` file is named but not used), coding agent tasks, GGUF downloads from the catalogue. Like every
  model it is loaded again for each answer; voice chat keeps it loaded.

# Architecture (changes in the 2026-12-14 upgrade)

Unchanged core: `release.py` (PyObjC + WKWebView host, run with `.venv/bin/python -I`), page `studio.html` + JS bundled by `bundle.py` into `built.html` (CSP hashes), SQLite `store.py` on the main thread, `coordinator.py` → `q4run worker4.py` holding the GPU lock, Qwen4 MLX model local.

New modules (loaded with `runpy.run_path`, because `-I` keeps the script folder off `sys.path`):
- `attachments.py` — staging (type sniffing, limits, HEIC→PNG, thumbnails) into `drafts/`, extraction (PDF + Apple Vision OCR, with a search for print that Vision left out (`ocr.py`, `reading`), Office XML, text), Whisper transcripts, and the labelled untrusted-data block given to the model. Pictures go to Qwen4's vision path (`qwen.predict_images`).
- `health.py` — startup and on-demand checks, session marker and crash-loop detection, safe-mode flag, failure breaker, bounded journal, model hash verification, app integrity (codesign + `MANIFEST.sha256`), redacted report.
- `repairs.py` — repairs of the data folder and of DENBOX's own processes: plan, do, check again, undo, and putting back at the next start what was cut off.
- `rescue.py` — loaded only when the chat history is damaged: puts every row that can be read into a new file (docs/CRASH_RECOVERY.md).
- `donate.py` — wallet loading with hash + QR decode-back verification, owner payment-link allowlist, Stripe preset amounts.
- `health.js` — Preferences → Diagnostics and Preferences → Setup pages.

Host ↔ page messages added: `stage`, `stageData`, `unstage` (attachments); `health` {op: run|status|models|integrity|plan|do|mic|export|logs|privacy}; `supportlink`; replies `preparing/prepared/prepareFailed/staged`, `healthProgress`, `safeOffer`, `safeMode`, `firstRun`, `copied`, `supportOpened`.

Data added: `turns.attached`, `turns.extract`, table `staged`; files `drafts/`, `health.jsonl`, `session.json`, `safe-mode`, `repair-holding/`, `repair-doing.json`, `repair-undo.json`; optional `donate/payment-links.json`.

Composer states: EMPTY, DRAFT, PREPARING, READY, SUBMITTING, GENERATING, STOPPING, ERROR (`composerState()` in studio.html); Send is enabled only in READY.

- `companion_perf.py` — optional link to PerfLimiter (docs/PERFLIMITER.md): `Link` in `release.py`, `health` {op: companion, do: connect|read|disconnect} and {op: reload}, `models` {op: fit, context, read}; settings `perflimiter` and `hub.context`.
- `assistantlink.py`, `assistantworker.py` — the models of DENBOX AI for the assistant of PerfLimiter (docs/ASSISTANT_LINK.md): PerfLimiter starts them, the app does not. `lending` in `release.py` is the permission, `health` {op: companion, do: lend|refuse}; file `assistant-link.json`, locks `assistant.lock` and `models/.registry-lock`.
- `presets.py` — models with instructions and settings under a name of their own (`presets.json`), for the command line and the local API. Only the command line writes them.
- `runs.py` — the record of answers (`runs.jsonl`), written by the app (`noteborn`, `noteover` in `release.py`), the command line and the local API. No words of a chat. `forms.py` — the words of OpenAI, Anthropic and Ollama around that one request; `openapi.py` describes them from the same tables. `serving.js` — its page in Preferences. `desk.py` — the one way of a request from outside the window: model, permission, memory, order, answer. `serve.py` — the local API (docs/LOCAL_API.md), off until the owner starts it. `cli.py`, `package/denbox` — the command line (docs/CLI.md). Files `serve-keys.json`, `serve.json`, `serve.lock`, `runs.live/`.
- `perf.py` `Policy` — optional adaptation (docs/PERFORMANCE.md): `policy` in `release.py`, asked by `powermode()` and every 20 seconds by `tick()`; `health` {op: adapt, do: on|off|hold|resume}; settings `adaptive` and `adaptive.hold`.
- `guard.py` — ends what the app started when the app itself is gone (docs/CRASH_RECOVERY.md). `begin()` is the first thing `release.py` calls; every later `subprocess.Popen` or `run` in the app's process reports its number to the guard, a small Python process of its own.
- `help.json`, `help.js`, `guide.py` — Preferences → Help (docs/HELP.md). `bundle.py` puts the articles into the page. `health` {op: help} returns the version and the rows of "What DENBOX sees now"; it reads and changes nothing.

## Reviewed against the code, 2026-12-15 (branch claude/sup-01)
Checked and still true: the eight composer states, the `health` operations listed, the attachment messages, the data added, the modules above.
Corrections:
- **Interpreter:** the packaged app and `q4run` use the bundled runtime (`denbox-runtime/bin/python3`). Only the old development launcher `launcher/Harbor` still starts `.venv/bin/python -I release.py`.
- **Store:** the host opens the store with `store.opened()`. If a part of the history is damaged, `rescue.py` puts everything that can be read into a new file; if nothing can be read, a new history is started. The damaged file is kept as `history.damaged-<date>-<time>.db` (`docs/CRASH_RECOVERY.md`).
- **Not described here:** `models.py` and `hub.js` (model catalogue, downloads, `registry.json`, `active-model.json`), `cloud.py` (opt-in cloud answers), `firstrun.py` and `firstrun.js` (the first start), the Setup page. They are described in `CATALOG.md`, `docs/MODEL_HUB.md` and `docs/ONBOARDING.md`; this file covers the 2026-12-14 changes only.
- **Web view:** Tab reaches buttons (`setTabFocusesLinks`), and every `https` request from the page is blocked by a content rule.

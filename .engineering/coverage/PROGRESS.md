# Where the work on one workspace stands

Short on purpose. Numbers and gaps are in COVERAGE.md, proof is in the tests named here. No tokens, paths of a person or conversations go in here.

## Baseline, 2026-12-30

| | Mac | Windows | Website |
|---|---|---|---|
| Version | 0.20.0, `b1675e882dfc`, public as a preview | 0.2.0, `4892f386dd37` | made from both |
| Its own tests | all of `check.command` | `check.ps1` on GitHub's runners only, not run here | 249 unit tests and the gate |
| Signed | ad hoc, not notarized | not signed | |

Tried on: Apple M4 Max, 16 cores, 48 GB, macOS 27. Not there: a Mac with 8 or 16 GB, macOS 14 and 15 in use, a Windows computer, a graphics card for Windows, a Developer ID, a Windows certificate,
Ollama, LM Studio, a second Mac for shared work.

## Milestones

| | State | Proof, or what is missing |
|---|---|---|
| 0 Baseline and index | done | `tests/test_coverage.py` |
| 1 First slice: one request over app, command line and local API | done on the Mac | `tests/test_serve.py`; with a real model `.engineering/tests/real/one_request.py`: 27 of 27. In 0.21.0, not on Windows |
| 2 Models and server on a par | begun | Done on the Mac: tools as proposals, JSON schemas, pictures, `/v1/responses`, `/v1/messages`, the page in Preferences, OpenAPI and examples: `tests/test_forms.py`, `test_serve.py`, `test_servepage.py`; with a real model and the clients' own libraries `.engineering/tests/real/clients.py`: 39 of 39. `top_p` and `seed`; finding, downloading, testing and deleting models in the terminal: `tests/test_pull.py`. Presets, also from a Modelfile. Claude Code for one run with a model of this Mac: `tests/test_launch.py` and, with the real program, the real clients. Plain completions, and tokens of a text and back, on both engines; embeddings with the sentence model of macOS; the command inside a built app: `.engineering/tests/built_command.zsh`. Next: tools together with pictures or a schema, settings of other programs with a preview, the menu bar, embedding models from elsewhere, reranking |
| 3 Workspace and actions | open | Flight mode: the switch is there, see below. Then: computer control stays closed for Qwen3-VL 4B on MLX: 0 of 20 |
| 4 Media | open | |
| 5 Product and release | open | publishing needs the owner's yes |

## Flight mode, the first piece of milestone 3

One switch that turns the internet off for DENBOX AI. Asked for by the owner on 2026-12-30. In 0.22.0.

1. The switch, for every row of `docs/DATA_PATHS.md`: done on the Mac, see `docs/FLIGHT.md`. `tests/test_flight.py`, `test_flightways.py`, `test_flightpage.py`, `test_pull.py`, `test_launch.py`, `test_datapaths.py`.
2. "Ready without internet?": a real check of the model, voice, engines, Knowledge and the last backup: done on the Mac, `ready.py`, `tests/test_ready.py`. The loss of a real connection was not tried.
3. A switch for each group of ways out: done on the Mac, nine groups in `flight.py`, `denbox flight stop` and `allow`.

Not looked at: a built app with it, and what the whole app sends, measured from outside.

## DENBOX CompControl, the second piece of milestone 3

Computer use as a panel beside the message box, asked for by the owner on 2026-12-30. In 0.22.0. See `docs/COMPCONTROL.md`.

1. Mac, by click and by voice, with the chosen model, a plan, one yes, checked steps, stop, result: done. Real model and real helper in Calculator, TextEdit and a made-up app.
2. Dictation: written, the recognizer answers; not tried with a real voice, because macOS has to ask the owner first.
3. A test build with it: the packaged programs did the same tasks, 6 of 6 after the last changes. The built app itself was not opened; the whole app from the source was, unseen (`.engineering/tests/compwin.zsh`).
4. Windows: the service, the panel and their tests run on a Mac with made-up windows (746 tests of that project pass). The C# part was never compiled. It needs a Windows machine to compile and try.

## What the first slice changed

- New: `runs.py`, `desk.py`, `serve.py`, `cli.py`, `package/denbox`, `docs/LOCAL_API.md`, `docs/CLI.md`, row D34 of `docs/DATA_PATHS.md`.
- `assistantworker.py` takes a temperature and texts that end an answer; without them it does what it did.
- The app writes the start and the end of each chat answer into the same record, without its words. Temporary chats and legal cases leave nothing.
- Corrected: the list of functions said that Compute sets how varied a model writes. It never could.

## Windows, tried in a throwaway copy

The import of `docs/UPSTREAM.md` was done from the local commit `b0f2d63` into a copy of the public Windows `main` (`4892f38`), which was not kept as a branch and not pushed. With `compute.js`, `lab.js`, `lab.css`, `runview.js`,
`serving.js` and `team.js` added to `NEW`, the page came out as on the Mac, byte for byte. 43 of 45 test files passed on the Mac's Python. The other two want: the version in `tests/test_package.py`, the counts of 19 phrases in
`words.json` (such as “on this Mac”, 106 instead of 71), and with them the decision which of the new pages Windows shows. `UPSTREAM.json` says `"published": false` by itself, so nothing can be packaged there until the Mac commit is public.
Nothing of this ran on Windows.

## Going back

The app needs none of it: without `denbox serve` nothing listens. To undo it, stop the service (`denbox server stop`) and delete `runs.jsonl`, `runs.lock`, `runs.live`, `serve-keys.json`, `serve.json`, `serve.lock` and `presets.json` in the data folder.

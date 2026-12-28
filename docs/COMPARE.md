# Comparing models, and pages that do something: component specification

Status: on branch `claude/sup-01`, not installed. Each claim below is marked **[observed]** (seen in a test run), **[measured]**, **[spec]** (what the code is written to do) or **[assumption]** (not tested).

## 1. Parts
| Part | File | Does | Does not |
|---|---|---|---|
| Model for one request | `studio.py` `ask` (`x.model`), `HARBOR_MODEL` read by `q4run`, `qwen.py` `active()`, `coordinator.py` | runs one answer with another installed, tested model on this Mac | change the model chosen in Preferences; use a cloud model; load two models at once |
| Which model answered | `studio.py` `finish` (`answered_by`) → `turns.stats.model` | records the model's name and key with every answer, files included | record a version number of the weights |
| Versions | `store.py` actions `versions` (list) and `version` with `target` (choose) | lists every finished answer to one message of the open chat; shows the chosen one | reach messages of other chats |
| Interface | `sidebyside.js`, `studio.html` (answer menu, version pager, side-by-side window) | offers other ready models, shows answers side by side with the time to the first word, speed, load time, highest memory use and, for an answer from Knowledge, how many of the given passages it cites. Models of one name are shown with their publisher | rank or judge the answers |
| Pages that do something | `resolve.py` `explicit`, `worker4.py`, `textfile.py` `page_only` | a request to make, build or create a game, quiz, puzzle or simulator, naming no other format, becomes an HTML page written by the model; text around the page is dropped | check that the game is good; run anything outside the app's sandboxed preview |

## 2. Contracts
- `ask {q, replace, model}`: `model` must be a key from Preferences, Models whose state is READY and whose runtime is on this Mac. Otherwise: "That model is no longer ready on this Mac, so nothing was asked." Nothing is stored. Only together with `replace` (a new version of an answer). **[spec, observed]**
- `HARBOR_MODEL` holds key, runtime, path, kind, repo and commit. If it can't be read, nothing is loaded and the answer says so; there is no other model in its place (docs/RUNTIMES.md). **[spec, observed in tests/test_compare.py]**
- `versions {id}` → `{versions: {id, answers: [[turn, text, stats], …]}}`, oldest first, finished answers only. **[spec, observed]**
- `version {id, target}`: shows `target` if it is a version of the same message as `id` in the open chat; otherwise nothing changes. **[spec, observed]**

## 3. Resources
Each answer runs in its own process, which loads its model and ends. Two models are never in memory together. Comparing therefore costs a model load per version **[spec]**: Qwen4 loaded in 4.6–5.0 s and Gemma 3 in 1.6–3.0 s in these runs **[measured]**. The shared GPU lock and memory wait of the worker apply unchanged.

## 4. Failure behaviour
| Fault | Result | Evidence |
|---|---|---|
| chosen model removed or not ready | refused, nothing asked, the message box left alone | window test |
| refused Regenerate / Try again / Answer again with | before: the next message replaced the earlier one (the box turned into an edit of it). Fixed: only a genuine edit is given back | window test run 1 found it; run 2 checks it |
| model writes text around the page | dropped | unit test |
| page too long to finish | "The page was too long to write in one go…" | **[spec]**, not forced in a test |
| page with links, network, forms or new windows | refused by the existing check | **[spec]**, unchanged |
| game routed to the chat instead of a page | before: depended on the model's guess (seen both ways). Now a rule | window test run 2 found it |

## 5. Not done
- No automatic judging of which answer is better. Side by side shows them; the owner decides.
- "Answer again" is no measurement: each version ran at another time under another load. For numbers that can be compared, see section 6.
- The quality of a game is the model's. The snake game Qwen4 wrote played (moved, turned on arrow keys) but left its title drawn over the board **[observed]**.
- Models offered are those in Preferences, Models. Gemma 3 on this Mac is used for video prompts and is not listed there until the owner adds its folder with "Use a model folder already on this Mac" in Preferences, Models. That links it (nothing is copied) and runs a short test before it is offered.

## 6. Measuring two models (`bench.py`, card M27)
Preferences → Models → **Measure two models…**, offered when two models are ready that DENBOX AI runs itself (MLX or GGUF).

- Same question, same limits, taking turns in beginning; the first answer after loading is kept apart from the following ones. The rules are in docs/PERFORMANCE_PROTOCOL.md. **[observed]**
- This is the one place where two models can be in memory together, and only if both estimates fit together in the part of the memory that macOS does not need, and in what is free now. The estimates are those of the check before an answer, for 8,192 tokens. That check (`admit()`) also runs before every single load, for the second model while the first is in memory. A model whose need is not known counts as 25 GB and is never loaded beside another one. They never answer at the same time. Otherwise one after the other, and the result says why. **[observed with stand-ins and with a small real model; the limit was set too low on purpose]**
- **One question with sources.** After its first question and before the rounds, each model answers five questions once from the same six made-up passages. The check of Knowledge (`knowledge.py`) counts how many of the five numbers stand with just the passage that holds them. The result has rows of its own with its first word, speed and memory. It is one answer of each model and no part of the middle values. **[observed with stand-ins; not yet run with a real model]** A question of your own is not measured here: for that, use “Answer again with another model…” and Side by side.
- A record that breaks the rules is not kept, and the page says why. The files are read for their checksums in pieces, so Stop ends that too. **[observed with stand-ins]**
- Runs disturbed by another program, short memory, heat or a power change keep their numbers and their mark, and do not count. With fewer than 5 good runs of a kind, on battery, or with runs more than 20% apart, no middle values are shown. **[observed with stand-ins]**
- The page names Mac, macOS, engine version, date, question and limits. It names no winner and says that speed says nothing about the quality of an answer.
- It starts only when no answer, voice chat, agent task, download or model test runs. It uses the two models chosen on its page; the model for everything and the choices for projects stay as they are.
- Quit and **Restart AI Engine** end it before anything else, and nothing is kept.
- Meanwhile the engine is taken: chat questions, added files, web pages, voice chat, agent tasks, scheduled tasks and model downloads are refused or wait. A refused question goes back to the message box with the model chosen for it. Stop ends it within about a second and keeps nothing. **[observed: chat question, removing a model, Stop]**

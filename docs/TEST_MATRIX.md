# Test matrix (2026-12-14, M4 Max, macOS 27.2.1)

Unit (`./check.command`, all PASS): store, attachments (incl. temporary-chat branch keeps drafts), health (crash/loop detection, breaker, damaged journal line, model hash mismatch, truncated model, damaged q4.json, missing runtime, locked and damaged database, tampered app, safe repair, redacted report), donate (nine QR decode-backs, swapped picture, altered address, link allowlist, presets), plus all earlier suites.

Window suites (throwaway folders, real Qwen4):
| Suite | Result | Notes |
|---|---|---|
| attach | see BUILD_REPORT | composer states, vision, PDF/text, injection-in-file, reopen |
| health | PASS 22/22 | killed workers ×3, frozen window, restart, recovery, report, crash loop → safe mode |
| support | PASS 10/10 | BTC default, 9 options, verified QR, copy read-back, card/PayPal off |
| smoke chats verify more tools voice agent code legal | PASS | rerun after host changes |
| away | PASS 19/19 | rerun with the screen unlocked (first run failed only because the screen was locked) |

Package: built 0.9.1; signature verifies; MANIFEST integrity OK on a copy and FAIL after a file was changed.
Not tested: clean Mac / second account; Developer ID signing and notarization (no credentials); real payments (forbidden).

## 0.10.0 public-release work (2026-12-14, same Mac)

Unit (`./check.command`, all PASS, now on the bundled Python 3.12 runtime): adds tests/test_models.py — safetensors
truncated/padded/garbage, corrupt shard (SHA-256), changed small file (blob id), files without checksum or size refused,
compatibility reasons (custom code, gated, pickle-only, unknown type, too big), HTTPS/host refusal, '..' and hidden file
names, active-model choice needs READY, delete refuses outside models/, imported folders forgotten never deleted,
deleting the active model leaves none chosen, interrupted download → PAUSED → discard, partial cleanup.
Health tests updated (no runtime → FAIL; no model → WARN; damaged record → FAIL).

| Run | Result | Notes |
|---|---|---|
| Fresh customer, development copy (`stage.command fresh`), real 3.1 GB download | 16/17 | The one FAIL was the test's own name pattern ("AIQwen3…"); the status line read "Qwen3-VL-4B-Instruct-4bit · On this Mac" (correct). Pattern fixed; not rerun |
| Packaged app from the image, driven by hand | PASS | docs/CUSTOMER_INSTALL_TESTS.md |
| smoke, verify, attach, health, support, tools, agent, code, more, legal, voice (owner's setup, Qwen4 via oMLX, host on the bundled runtime) | PASS | |
| chats | FAIL, then PASS on rerun | Models page was wider than Preferences (search rows did not wrap); fixed, measured 680/680 px, suite rerun PASS |
| away | 16/19 | The 3 failures happened because the screen locked during the run; the app reported it could not act. Passed 19/19 earlier when unlocked; not re-verified on 0.10.0 |

## 2026-12-15 · branch claude/sup-01
`.engineering/tests/regression.py` runs 36 offline suites on synthetic profiles with the network blocked in the window suites. Added on this branch: model removal, long chat list, settings search (with link contrast), attachments in the window, attachment formats and refusals, diagnostics window with a stand-in engine, terminate signal, text contrast. Tools outside the regression: `package/inspect_image.py`, `package/measure_image.py`, `perf.zsh`, the three screen-capture scripts. Stand-in engines are labelled in each test; no suite loads a model.
- 2026-12-15, later: 39 suites. Added PDF attachments in the window, model file verification with a synthetic model, and permission states with a stand-in helper (simulated, no real permission touched).
- 2026-12-15, GAP-2: 46 suites. Added Office, HEIC and CSV attachments in the window; opening the store with damaged data; four injected faults in the window (damaged settings, history file not a database, history file cut short, full disk); a keyboard-only pass with real key events. The full disk is injected at the save calls, the disk is never filled. The focus ring is not measured.
- 2026-12-15, real model: `.engineering/tests/real/realattach.zsh documents` (12 checks) and `media` (16 checks) with the owner's local model and synthetic files. Not part of `regression.py`; needs the model on this Mac. The keyboard test now measures the focus ring with the test window active.
- 2026-12-15, second batch: 49 suites. Added the copied Files line (unit and window) and long documents. Real model: `realattach.zsh large` (18 checks) and `more` (12 checks); `media` repeated (17 checks).
- 2026-12-15, third batch: 50 suites (added 40 turns in one chat with the stand-in engine). Outside the regression: `real/realsoak.zsh` (real model, 60 rounds, memory of own processes), `savewin.zsh panels` (29 checks, real save panel shown, Save click simulated) and `savewin.zsh nolog` (3 checks). These open system windows or need the model.
- 2026-12-15, fourth batch: 51 suites (added the check on requests that point at a file). Real model, outside the regression: `realsoak.zsh 110` (16 checks), `realcrash.zsh` (13 checks, engine killed twice), `realattach.zsh route` (21 checks).

## Computer agent (2026-12-15, branch claude/sup-01)
| Run | Result | Real or simulated |
|---|---|---|
| `tests/test_gate.py` | PASS | app, page, clock and model made up; rules real |
| `tests/test_ownomlx.py` | PASS | oMLX and its model made up; the test, its process and `q4run` real |
| `tests/test_fields.py` | PASS | the app is a stand-in, the page made up; rules, gate and browser program real. The same with real text views of a made-up app: `tests/test_control.py` |
| `tests/test_labels.py`, `tests/test_agentasks.py` | PASS | the page and the app are stand-ins; the rules, the gate and the lists of words are real: 676 names in 34 languages. The browser program and DENBOX Control read names the same way: `tests/test_fields.py`, `tests/test_control.py` |
| `tests/test_declined.py`, `tests/test_taskday.py` | PASS | model, sites and files are made up; `work.py`, `gate.py`, `workroom.py` and the state file are real. What the owner declined stays asked about, also after going on; ordinary bills, leases, tables, dates and long papers |
| Pages and forms that a person sends by hand: one arrival, slow answers, second windows, loading again | `tests/test_byhand.py` | PASS | the shop is made up and the press by hand is a script; no real bank or shop was used |
| For whom DENBOX Control works, and the apps it refuses by itself | `tests/test_caller.py` | PASS | real helper, started as the app starts it; made-up apps and the descriptions of the installed ones; nothing is read, pressed or opened |
| `tests/test_takeover.py` | PASS | model, app, helper and the times of mouse and keyboard made up; rules, gate, task loop, record and the model's process real |
| `tests/test_targets.py` | PASS | a made-up app and shop that rename, switch off, move, swap or cover a control between the yes and the press, and change for other reasons; helper and browser program real |
| `tests/test_controls.py` | PASS | app and model made up, the shop a made-up site in the real browser program; the agent, its process, the gate and the check of each step real |
| `.engineering/tests/trials.py 30` | 330 of 330 | real helper, made-up app, no model |
| `.engineering/tests/webtrials.py 20` | 160 of 160 | real browser window, made-up shop, no model |
| `.engineering/tests/gatewin.zsh` | PASS | real window and helper, scripted model, then no model; save panel replaced |
| `.engineering/tests/chatagent.zsh` | PASS, 48 checks | tasks from the chat box: real window and helper, scripted model; refusals, pause, stop, a killed app, no model |
| `./stage.command away` with the chat box added, 2026-12-15 | PASS, second run | real Qwen4. First run: one failure, the check counted a question about Finder as one about Terminal; it now names the app |
| `./stage.command away` | 19 of 19 | real Qwen4, made-up shop and app with planted instructions |
| `.engineering/tests/offlineaway.zsh` | PASS for Computer mode | real Qwen4, connections leaving this Mac blocked by macOS; Browse cannot run inside the block and is not judged |
| same suite as `away`, first run | 18 of 19 | "no helper is left running" failed while `webtrials.py` ran at the same time; passed alone |

## 0.14.0 Comparing models and playable pages (2026-12-15, branch claude/sup-01)
| Run | Result | Real or simulated |
|---|---|---|
| `tests/test_compare.py` (in check.command) | PASS: versions, choosing a version, the model for one request in q4run, keeping only the page, the game rule on 10 requests | made-up data, stand-in interpreters |
| `./stage.command compare` | 19 of 19 on run 3. Run 1 found the refusal turning the message box into an edit (the snake request replaced the earlier answer; the test then waited for an hour); run 2 found the game going to the chat by the model's guess | real Qwen4 and Gemma 3 (owner's folder, read-only), real window |
| Snake game played in a browser | moved right each tick, turned down on Arrow Down; its title stayed over the board | page written by real Qwen4 |
| Before the fix, with the owner's words | "Make me a snake game I can play" failed; "…in a browser?" made an 806-byte page of text, no script | real Qwen4, temporary profile |

| Run | Result | Real or simulated |
|---|---|---|
| `tests/test_assistants.py` (in check.command) | PASS: saving, refusals, limit of 200, linking, copies and branches, deleting, damaged record, older history, reopening, search limited to an assistant's documents | made-up data; real macOS sentence model |
| `./stage.command assistants` | 26 of 26 on the last run. Two earlier runs never started their checks: a mistake in the test page (two names already used by the app's page); a screenshot then showed the New assistant button narrowed to an icon, which was fixed and is now measured | real Qwen4 in the real window, made-up files, no network |
| Cost of instructions | 83 / 312 / 945 prompt tokens and 6.37 / 6.51 / 6.99 s median (none / 1,000 / 4,000 characters), 3 runs each, all answers correct | real Qwen4, fresh process each run |

| Run | Result | Real or simulated |
|---|---|---|
| `tests/test_knowledge.py` (in check.command) | PASS: right passage among the 6 given for 18 of 18 questions, first for 15; refusals; stopped add leaves nothing; copied notes removed | real macOS sentence model, made-up files |
| `./stage.command knowledge` | 29 of 29 on the third run. Run 1: 10 failed (the switch was not saved, so answers ignored the documents; a stopped file's copy stayed); run 2: all passed but an answer showed the check note twice and sources ran into one line; both fixed | real Qwen4 in the real window, made-up files, no network |
| `regression.py` | 55 of 55. The run before: 51 of 55 (two mine: a colour token and a missing stand-in; one an intermittent agent Stop check, passed twice since, now records the state it saw) | synthetic profiles, stand-in models |
| Adding a 200-page PDF | 133 s, 399 passages, 12.5 MB database; search 15 ms | made-up PDF, this Mac |
| The same after one model call per passage (next version) | 37 s; right passage 18 of 18, first 16; `./stage.command knowledge` 29 of 29 | the same |

| Run | Result | Real or simulated |
|---|---|---|
| `./stage.command away` | PASS, repeated on the final code | real Qwen4, made-up app and shop; spoken task with computer-made speech |
| `.engineering/tests/reach.py` | PASS, 10 rounds, on the final code | real helper and permissions of the test program, made-up app |
| `.engineering/tests/realapps.py` | PASS | real Calculator, Dictionary, Chess; Terminal and Keychain Access refused |
| `.engineering/tests/realweb.py` | PASS | real example.com and Wikipedia; nothing sent but one search word |
| `longvideo.zsh` 24 minutes, Balanced | 3 of 3 (0 of 3 with 0.10.13's method) | real Whisper and Qwen4, made-up video |
| `longvideo.zsh` 70 minutes, Thorough | 3 of 3 after two fixes (2 of 3 before) | the same; about 4 minutes per question |
| `dexter.zsh 40` | see `.engineering/DEXTER.md` | real models, drawn screens |
| `./stage.command attach`, `voice` | PASS | real Qwen4 and Whisper; computer-made speech |
| `regression.py` | 55 of 55 on the final code. The run before: 54 of 55, a test that still expected 15 pages in Preferences | synthetic profiles, stand-in models |
| Independent review of the diff | 11 findings, all fixed, 10 with an automatic check | by a second model instance with no part in writing the code, read-only |

The check that is missing is for a dialog that comes up between the question about a key and the key itself: the comparison is built in, but no test opens such a dialog.

## 2026-12-23 · Help (M37)

| Check | Result | Conditions |
|---|---|---|
| `tests/test_help.py` | passed | labels and claims compared with the source and the documents, search in JavaScriptCore, states made up |
| `.engineering/tests/helpwin.zsh` | passed | real window, no model, network connections refused, faults made up; PerfLimiter, Ollama, the disk and the microphone themselves were not touched |

Not checked: a packaged app, VoiceOver, and the real programs behind the made-up faults.

## The first start (2026-12-23, M4 Max with 48 GB, macOS 27.3)

| Run | Result | Real or simulated |
|---|---|---|
| `tests/test_firstrun.py` (in check.command) | PASS. Eight of its guards taken out one at a time in a copy: each was noticed | made-up models |
| `./stage.command firstrun` | PASS after two failed runs: Regenerate had deleted the saved text of the next message (fixed), and the page did not fit the window | the real window; Hugging Face, the model, its failed load and the full disk are stand-ins |
| `./stage.command newcomer` | PASS | no connection |
| `python tests/onboarding_facts.py` | 2 presses from Get started to the first question, 4 before | the page alone, in a test browser |
| First answer with a model file from this Mac, through “I have a model already” | about 6 s from choosing the file to ready, about 1 s from Send to the end of the answer; one run | real Qwen3 0.6B (GGUF) and llama.cpp; the window had no connection |
| `keysall.zsh` | 129 checks passed, twice. One run before failed from the middle on, when the test window had lost the keyboard | synthetic profile |

Not run: a first start with a real download, a Mac with 8 or 16 GB, a disk that is really full.

After Help, GGUF variants, a model per project and task, interrupted voice and media, and the review of the parts that meet were added (same day, same Mac):

| Run | Result | Real or simulated |
|---|---|---|
| `./check.command`, 16 suites of `.engineering/tests` | PASS | stand-ins |
| 17 window tests, one after the other: firstrun, helpwin, routewin, variants, catalog, offline, welcome, settingsfind, a11y, toolswin, perflimiter, voicewin, gatewin, chatagent, sigterm, savewin, keysall | PASS; `gatewin` failed in its first run, when its made-up app ended in the middle of a task, and passed twice after that. The reason was not found | real windows, stand-ins for models |

The automatic start and the known files of a model (same day, same Mac; the runs were made with the state before it was merged for 0.17.0):

| Run | Result | Real or simulated |
|---|---|---|
| `./check.command` | PASS, nothing left out | stand-ins |
| `./stage.command easyreal` | PASS. A typed message started the download; the connection was cut at 20 %, the app was ended at 31 %, it went on where it stopped, checked all 14 files against the sums in the app and answered “The capital of France is Paris.” | the real files of Qwen3-VL 4B and a real answer; Hugging Face was a stand-in on this Mac with 60 MB/s |
| `./stage.command firstrun` | One part of the run failed: the button after Cancel could not be pressed. macOS recorded an event from a remote control program in the test window just before. The same part passed 5 times out of 5 alone | the real window; Hugging Face, the model and the full disk are stand-ins |
| `tests/test_cancelpage.py` | Failed before the correction: the line stood empty, or went on saying “Downloading”, while an answer was late. PASS after it | the real page in WebKit without a window; the app is a stand-in |
| `layoutwin.zsh` | PASS. Before the correction a late answer hid the chat list again | the real window, answers held back by 400 ms |

Not run: a real download from the internet by the app, a Mac with 8 or 16 GB, a real phone hotspot, a disk that is really full, and Qwen3 8B at all.

A question that ends the later model tests (`tests/test_together.py`) was tried with made-up test processes only, not with a real model.

Data of 0.16.0 in this version, and back (card M54, same day, same Mac). The data was written by the code of 0.16.0 (chats, versions, branches, projects, assistants, prompts, files, archived, deleted and temporary chats, a plugin, a connection); the words in it are made up:

| Run | Result | Real or simulated |
|---|---|---|
| `.engineering/tests/package/journey.py`: new installation, update over 0.16.3, way back, removal, two restored backups | PASS with a stand-in for the new image (CUSTOMER_INSTALL_TESTS.md) | made-up home folder on the same Mac, tiny model with random weights, a folder for the Trash |
| `tests/test_upgrade.py` (in check.command) | PASS. Before the corrections nine of its checks failed. The part that goes back to 0.16.0 runs only where the version history is present | the real history code of both versions |
| the first start ended by force before each of its 190 database statements, with documents and a legal case, then started again | nothing lost; before the correction, skills of a plugin were no longer allowed after 10 of them | not a power cut |
| `.engineering/tests/upgradewin.zsh`: the window, with real key and mouse events, after its start was ended by force at 8 moments | PASS | the model and its answers are stand-ins |
| 0.16.0 in its own window with data this version had used | opens; every chat shows its messages | the Keychain was replaced by a stand-in |

Repairs (card M39, same day, same Mac). The data was made up:

| Run | Result | Real or simulated |
|---|---|---|
| `tests/test_repairs.py` (in check.command): preview and Cancel compared file by file, undo, twice in a row, old previews, two at the same time | PASS | real files in a throwaway folder; the model processes are stand-ins |
| in the same test: a call that changes the disk refused 95 times, once or from there on as on a full disk; the process ended by force at 70 points | each time the state from before, or the finished repair | the full disk is a refused call, not a full disk; not a power cut |
| `.engineering/tests/repairwin.zsh`: the window, with real key presses only, also after the app was ended by force in the middle of a repair | PASS | the worker, and what macOS says about the microphone and Accessibility, are stand-ins |

Not tried: "Check now" for the microphone with the real helper and the real answer of macOS.

The new look, Denbo, small windows and the memory control merged with all of the above (same day, same Mac):

| Run | Result | Real or simulated |
|---|---|---|
| `./check.command` | PASS in one go, twice | stand-ins |
| `.engineering/tests/regression.py` | PASS except the two suites with a damaged history file. They failed in 72cf988 too: their made-up model had another key than the one on the page, so the app stopped and asked. With the same key both pass | stand-ins |
| `.engineering/tests/layoutwin.zsh`, now with the first start, Help, models for projects, GGUF variants, the question before the cloud and removing data | PASS at 760 x 540, at 200 % and in 10 looks. Before the corrections two texts ran out at the side, and "In use" was too weak in 7 looks | the real window, made-up models |
| budgetwin, charwin, keyswin, a11y, settingsfind, welcome, helpwin, routewin, variants, upgradewin, `./stage.command firstrun` | PASS | stand-ins for models |

2026-12-23, measuring two models merged with the first start, a model per project and the review (card M27):

| What | Result | How real |
|---|---|---|
| `./check.command` | PASS on the second run. The first stopped at `test_firstrun.py`, whose stand-ins did not know the names of the measurement yet | stand-ins |
| 7 window tests, one after the other: bench, variants, catalog, routewin, sigterm, servers, firstrun | PASS | real windows, stand-ins for models |

2026-12-23, ended by force, a killed or hanging engine and a full disk, between the parts tested before (card M56, same Mac):

| What | Result | How real |
|---|---|---|
| `tests/test_guard.py` (in check.command) | PASS; without the guard four of its checks failed | real processes, one of them stopped so that it ignores the request to end |
| `.engineering/tests/stream/test_faults.py` (in check.command) | PASS; every gap failed first | engines ended with the signal macOS uses, memory never really short; a full disk image of 6 MB |
| `.engineering/tests/killwin.zsh`: the window ended by force in an answer, a dropped file, Knowledge, a backup, a removal, a model test, a comparison and a step of the agent, and opened again each time | PASS; without the guard, programs went on after six of the eight | the real window and a real SIGKILL, stand-ins for engines |
| `.engineering/tests/faultswin.zsh`, all four faults | PASS after two corrections. The stand-in model had another key than the model on show, so the app rightly sent nothing; and the notice about a damaged history really did go away when another notice came | the real window |

Not run: a real shortage of memory, a full start disk, a power cut.

The same parts after the merge with 0.16.1, the repairs and the checks for tasks in apps (same day, same Mac): `./check.command` and the window tests killwin (now also with "Test it now" for a made-up oMLX), faultswin, perflimiter, repairwin, recordwin, healthwin, olderwin, gatewin, chatagent, routewin, savewin, sigterm, bench, voicewin, upgradewin and firstrun: PASS. Four of them needed a corrected stand-in first: routewin and firstrun still had the rules of before for coding tasks, killwin had no model that passed the tool test, and upgradewin could stumble over the keychain made for tests, half made when the start was cut off.

2026-12-23, MLX in the built-in engine (card M36). What each line proves is in docs/MODEL_COMPATIBILITY.md:

| What | Result | How real |
|---|---|---|
| `tests/qualify_mlx.py`, on the processor and with `--gpu` | 22 of 22 lines on the processor; with `--gpu` 20 of 20, before the two lines for controls were added. Before the corrections 6 failed: two only because of the check itself, four because of the app (thinking, limit with a picture, narrow picture, one token counted too many) | real libraries, tiny models of random numbers |
| `tests/qualify_mlx.py --text Qwen3-0.6B-Q8_0.gguf --rounds 20` | 7 of 7 lines; text 20, long conversation 20, data 20 and tools 19 of 20 | real libraries, real small model packed for MLX from a GGUF file |
| `tests/qualify_mlx.py --pictures Qwen3-VL-4B-Instruct-4bit --rounds 20` | 13 of 14 lines, 20 of 20 rounds in each. The one that fails: controls by number, 0 of 20 | real libraries, the recommended picture model at commit 2fd8dac; pictures, notes and charts made up |

2026-12-23, review of what is said about MLX and GGUF (card P20):

| What | Result | How real |
|---|---|---|
| `tests/test_lying.py` | PASS. Before the corrections it failed at 8 places, one after the other | made-up files; real MLX for the number formats, real llama.cpp for 20 files |
| `tests/test_llama.py` (in check.command, added later the same day): an answer, the exact count of tokens, a call of a tool in pieces, a call cut off by the room, one that the engine itself cannot read | PASS, about 1 s on the processor | the real packaged llama.cpp in its sandbox; a model made in the test, whose weights are set by hand |
| 600 GGUF files damaged at random in the header | engine refuses 526; the check refuses 450 of them and none that runs | made-up tiny model, real llama.cpp |
| 60 MLX folders that say something untrue, through import and test | two broke the check off before the correction, none after it; no file is changed. One with an endless chat template was ended by the review after 60 s (the app waits 15 minutes). That none passed the test proves nothing: these models of random numbers cannot pass it, lying or not | made-up tiny models, real MLX on the processor |
| `tests/qualify_mlx.py --text Qwen3-0.6B-Q8_0.gguf --rounds 14` | 7 of 7 lines, 14 of 14 rounds each | real libraries, real small model packed for MLX |
| Text, data and tools with the GGUF file, 20 rounds each | 20, 19 and 20 of 20 | real |
| The same file in the workers for voice chat, an attached text and a legal case | voice 2 of 2, text 1 of 1, legal: 1 of 4 questions answered properly; an analysis ran to its end and found no incident | real model, made-up texts; Knowledge not run |

2026-12-23, the lists of Python packages (runtime lock):

| What | Result | How real |
|---|---|---|
| `tests/test_lock.py` (in check.command) | PASS | the real lists and the real pip; packages, finished runtime and PyPI's answers are made up |
| `package/lock.py renew`, kept versions and `--newest` | the same 87 and 3 packages as the development runtime | real descriptions from PyPI; no package downloaded |
| `package/runtime.command`, `package/build.command`, `check.yml` with the lists | not run | open |
- 2026-12-23: `tests/test_ocr.py` in `check.command` is the short form (smaller pages, each region of a picture asked once). `.engineering/tests/ocrlong.zsh` runs every case on pages of 4400 x 5400 pixels; run it after a change to `ocr.py`.

2026-12-23, Stop in other apps, places and scale factors (card M45, partial: one monitor):

| What | Result | How real |
|---|---|---|
| `tests/test_stop.py` (in check.command) | PASS | real Stop and connection, made-up helper with the same timing; 24 moments each for click and key |
| `.engineering/tests/stopstress.py`, 200 stops with the button | 0 new actions, 0 left pressed | real helper, made-up app |
| The same with real clicks: button 40, key 15, banner 15 | 16, 0 and 1 clicks after Stop, 0 left pressed: a known limit | the same |
| `.engineering/tests/places.py`, scale factors 1, 1.25, 1.5, 2, 3 | PASS, 45 pictures | SIMULATED: the helper's own picture code on made-up pictures |
| The same, window at 10 real places and sizes on the monitor | 36 of 40, then 80 of 80 and 160 of 160 reached the right button, 0 a wrong one | real helper, made-up app; why 4 reached nothing is not known |

## 2026-12-23 · privacy and action boundaries (P22)
Each boundary was taken out of a copy of the code once, to see whether a test notices. Made-up data, listeners on this Mac only.

| Test | Result | What is real |
|---|---|---|
| `tests/test_boundaries.py` (in check.command) | PASS; it fails without each of the boundaries it names | the real sandbox, Git and WebKit; no window is shown; the agent's questions, sites and apps are made up |
| `tests/test_refused.py` (in check.command) | PASS; it fails with the code of 0.16.3 | the app's own code for chats, Knowledge, cases and imports, and the start of a new process; the refusal by macOS and the recognised words are made up |

`.engineering/film/film.zsh` records one take of Help, an approved action and Stop in DENBOX's own window beside a made-up app (card M44). The recorder (`onlythese.swift`) takes only windows of the programs it is given. SIMULATED: the model and the person. It is not a test, and no clip is kept in the repository.

2026-12-23, one memory rule for the memory button and the check before loading, merged with everything above:

| What | Result | How real |
|---|---|---|
| `tests/test_onefigure.py` (in check.command): button, every step and the amount `coordinator.py` asks for, for MLX and GGUF, with pictures and long thinking | PASS, 86 combinations, equal to the last digit. Four errors put in on purpose were all found | the app's own functions and `coordinator.py`; models, free memory and the worker are made up |
| Memory taken at each step, Qwen3-0.6B in both engines (docs/BENCHMARKS.md) | below the figure of the button in all 44 runs; 10 disturbed runs are marked and not used | real model, real worker, one run at a time |
| `./check.command` | PASS, twice | stand-ins |
| budgetwin (now with attached pictures), layoutwin (now with measuring two models), routewin, bench, `./stage.command firstrun` | PASS. Before the corrections the dialog was 4 points too high at 760 x 540, and Send stood in a second line at 200 %. bench failed in one of three runs of the same page: other programs kept the Mac busy, its made-up timings lay more than 20 % apart, and the app refused to compare them, as it should | real windows, stand-ins for models |
| `.engineering/tests/faultswin.zsh garbage` and `cut`, with the correction of e86d755 | PASS | the damaged file is made up |

## The agent that works by itself (2026-12-23)
| Run | Result | Real or simulated |
|---|---|---|
| `tests/test_work.py` (in check.command) | PASS | sites made up on this Mac, model a script or a stand-in process; door, page rules, formulas, files, limits real |
| `tests/test_workpage.py` (in check.command): a task that DENBOX does alone in the chat; card, no, acting link, pause, adding, stop at six points, question, unbacked answer, legal case, temporary chat, erasing, process killed and started anew | PASS; each stop took under 0.1 s | the page in WebKit without a window; model and sites made up; the joining lines are taken out of studio.py, the app itself was not started |
| `tests/test_obedient.py` (in check.command): a stand-in for the model that does all a page wants, with every tool, 16 runs | PASS: nothing done without a yes. With one door broken on a copy, five different ones in turn, it was red each time | sites and model made up; door, sandbox and files real |
| `tests/test_searchers.py` (in check.command) | PASS | search services made up; no real one was asked |
| Real model on made-up tasks | see [AGENT.md](AGENT.md), measured | Qwen3-VL-4B-Instruct 4 bit real, sites made up. Outside the regression: needs the model and the graphics chip |

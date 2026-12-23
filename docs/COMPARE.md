# Comparing models, and pages that do something: component specification

Status: on branch `claude/sup-01`, not installed. Each claim below is marked **[observed]** (seen in a test run), **[measured]**, **[spec]** (what the code is written to do) or **[assumption]** (not tested).

## 1. Parts
| Part | File | Does | Does not |
|---|---|---|---|
| Model for one request | `studio.py` `ask` (`x.model`), `HARBOR_MODEL` read by `q4run`, `qwen.py` `active()`, `coordinator.py` | runs one answer with another installed, tested model on this Mac | change the model chosen in Preferences; use a cloud model; load two models at once |
| Which model answered | `studio.py` `finish` (`answered_by`) → `turns.stats.model` | records the model's name with every answer, files included | record a version number of the weights |
| Versions | `store.py` actions `versions` (list) and `version` with `target` (choose) | lists every finished answer to one message of the open chat; shows the chosen one | reach messages of other chats |
| Interface | `sidebyside.js`, `studio.html` (answer menu, version pager, side-by-side window) | offers other ready models, shows answers side by side with speed and load time | rank or judge the answers |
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
- The quality of a game is the model's. The snake game Qwen4 wrote played (moved, turned on arrow keys) but left its title drawn over the board **[observed]**.
- Models offered are those in Preferences, Models. Gemma 3 on this Mac is used for video prompts and is not listed there until the owner adds its folder with "Use a model folder already on this Mac" in Preferences, Models. That links it (nothing is copied) and runs a short test before it is offered.

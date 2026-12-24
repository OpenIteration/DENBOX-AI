# Threat model (new surfaces only)

Every way data can leave the app, with its question and its refusal: [DATA_PATHS.md](DATA_PATHS.md).

| Threat | Defence |
|---|---|
| Changed QR or address redirects tips | Hash + decode-back check; mismatch hides the code; tests swap a picture and edit an address |
| Edited payment-links.json points to a phishing site | Host allowlist (Stripe/PayPal https only) |
| Attachment carries instructions | Labelled untrusted data to the model; no tool execution from content |
| Disguised attachment (wrong extension) | Magic-byte sniffing; refused and blocks Send |
| Diagnostic report leaks private data | No chat/file content collected; home path and key-like strings redacted; saved locally only |
| Tampered app bundle | codesign verify + MANIFEST.sha256 check in Diagnostics |
| Crash loop locks the user out | Crash-loop detection offers safe mode; no automatic retries |
| Repair destroys data | Shown before it is made; moves copies to `repair-holding`; whole or not at all, with undo. Only the unpacked copy of a waiting restore and the diagnostic history are deleted, and that is said before |

## Model hub and bundled runtime (0.10.0)
| Threat | Control |
|---|---|
| Malicious model repository runs code | Only safetensors/json/tokenizer files are fetched; `.py` and `auto_map` repositories refused; `trust_remote_code=False`; pickle-only weights refused |
| Tampered or truncated download | For the models the app may choose by itself: revision, size and sum of every file are in the app (`PINS` in `models.py`; three small files of Qwen3 1.7B by git SHA-1). For models picked by hand: the commit is fixed when the download begins, and size + LFS SHA-256 or git blob SHA-1 per file come from the same site, so they show a broken download and not a site that lies; safetensors header/length check; atomic promotion |
| Path traversal from API file names | Names must match a strict pattern with no part starting with a dot; deletion only inside `models/` |
| Token leak | Token in Keychain; Authorization dropped on cross-host redirects (catalog) and redirects refused (cloud); given to the one worker that needs it through a pipe, never in an environment, argument or file; cut out of provider error messages; never in logs, page or diagnostics |
| Instructions inside model cards | Shown as plain text in a `<pre>`; never given to the model or acted on |
| Silent switch to cloud or another model | Only an explicit choice changes `active-model.json`. The one exception: with no model chosen, or when the chosen one is gone, the model on this Mac that the owner had downloaded on the first screen is chosen when its test answer has passed. A question sent without a model waits and is asked by itself only by a model that DENBOX runs on this Mac, never by a cloud model or another program. Deleting the active model leaves none chosen and says so |
| Text sent to the cloud without the owner knowing | Each answer shows the exact text, model and provider and needs a yes that counts once; the worker checks a fingerprint of the text again before sending |
| A key or password typed or attached is sent along | Known shapes are named and need their own yes; the worker looks again. Secrets without a known shape are not found |
| Legal case content leaving the Mac | Cloud answers, Ollama, LM Studio and web searches refused inside legal cases; the chat stays marked when it is copied, branched, moved, exported or imported; case files are recognized by their contents |
| Knowledge passages, agent reports or spoken words leaving as chat history | Such a chat is marked and never used with a cloud model, Ollama or LM Studio; the worker checks the mark again in the history |
| Another program keeps a conversation, passes it on or runs on another computer | Private chats and files are refused even at 127.0.0.1; the page always names the address; any other address needs a yes for each answer. LM Link and tunnels cannot be noticed (docs/DATA_PATHS.md) |
| Password of a connection visible to other programs | Refused in typed commands and web addresses; a plugin that puts one on a command line is not started |
| Modifying the signed app | All Python compiled at build time; verified with `codesign --verify --strict --deep` after a real session |
| Hardened-runtime entitlements too broad | Only `allow-unsigned-executable-memory` (libffi); library validation stays on. Untested until a Developer ID build exists |

## PerfLimiter companion (0.17.0)
| Threat | Control |
|---|---|
| Another program is put where `plctl` is expected | File and every folder above must belong to root or the owner, be no link and not be writable by others; signature intact and named `com.perflimiter.plctl`; checked again when anything changed. The ad hoc signature does not prove who made it (open until PerfLimiter has a developer certificate) |
| DENBOX or a model changes system limits | One fixed command, `gpu-memory now`, that only prints a number; no shell, no administrator rights, nothing from the page or a model reaches its arguments |
| A wrong or old answer leads to a wrong recommendation | One whole number in MiB within this Mac's memory; used for 60 seconds; otherwise the 80% rule applies and the page says so |
| It hangs or floods | 5 seconds and 16 KB, never on the main thread; its process group is ended |

## Computer agent, voice start and video (0.11.0)
| Threat | Control |
|---|---|
| An allowed command or connected program prepares something that DENBOX itself then runs outside the sandbox | The sandbox refuses changes to what Git runs (settings, hooks, a moved or second Git folder, the files `info/attributes` and `objects/info/alternates`, also when a folder above them is exchanged or the name is written in capitals); DENBOX's own Git ignores a repository that lies as plain files inside a folder (`safe.bareRepository=explicit`) (0.16.2) |
| A command reads a private file under another name | Files named like `.env`, keys and certificates can be neither read, renamed nor linked in the sandbox. A folder can be renamed, the names in it stay refused |
| Text leaves in an address on a site that is already allowed | Asked about, unless the address is in the task or on a page read in it. A page can still offer addresses of its own, and the agent may follow those |
| What the owner reads is not what is sent | Commands with invisible or direction-changing characters are refused; in inputs and file changes they are written out |
| Something in the window takes the place of the app's page and gets its rights | Only the page the app started with is loaded in the window; frames cannot call the app |
| A backup made by somebody else does more than bring back chats | Checked before anything is changed; what a person switches on is off after a restore; the window says to restore only one's own backups. A backup is not signed: who made it cannot be seen (0.16.4) |
| A page gives a Browse task a link that orders, confirms or deletes something | Each address or link that looks as if it did something is shown in full and asked about, every time, also on a site that was allowed and if the task names it. This goes by words and by the query. A redirect behind a harmless address, and a site that acts at any address, are not seen (0.16.4) |
| A page made in a chat sends data out | Content policy, a block rule for every address, and WebRTC switched off, because it heeds neither (0.16.2) |
| Text in a page, app or picture tells the agent what to do | Marked as data for the model; every step that does something still needs the gate's permission; tested with planted instructions and the real model |
| The agent presses the wrong place in a picture | Asked every time, with the place ringed; the helper checks the window and the surroundings again just before the press and gives up if they changed |
| The agent repeats a press whose result was not seen | At most twice per task, by whatever way, if nothing changed at all. If something else changed, each further question says that an earlier try may have worked |
| The control changes between your yes and the press | Just before the step the target is looked at again: app and process, window in front, name, content, switched on, neighbours; on a page also the address and what lies over it. If anything differs, nothing is pressed and the model gets the new list |
| A change that has nothing to do with the step is taken for its success | "Done" only for a result that was looked for and seen (text, tick, position, window closed, page opened); anything else is "sent, result not seen" |
| The agent and the owner work in the same window at once | A click, scroll or key of the real mouse or keyboard in the program in use pauses the task; asked every 0.05 seconds and again in the last moment before each step. A step that is already sent cannot be taken back. Input that another program makes does not count as real, that of a remote connection was not tried (open) |
| A yes from before a pause or a crash is used afterwards | The open question is withdrawn, every question of a session has its own number, and the gate drops what was allowed |
| DENBOX hangs while the agent works | The helper holds its own stop and refuses every later step |
| Another program of your account wants to use the permissions of DENBOX Control | DENBOX Control works for DENBOX AI only, and refuses the apps that are off limits by itself. DENBOX AI is not signed with a developer certificate, so this cannot be complete: switch Accessibility off for DENBOX Control while you do not use tasks in Mac apps |
| Someone else's voice, or a loudspeaker, starts a task | It can start one, but nothing is opened, pressed or typed without a click on the screen |
| A made-up success report | The app's own record limits the verdict; a refused or failed step can never lead to "all done" |
| A damaged or hostile video or sound file | The decoder may open local files only and has time limits; the files never run anything. The decoder itself is not sandboxed (open) |
| Pictures of a private video left behind | Kept in one folder that is deleted when the answer ends or is stopped, when the app starts, and before the next video |

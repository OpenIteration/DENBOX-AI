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
| A command reads a private file under another name | Files named like `.env`, keys, certificates, credentials and secrets files can be neither read, renamed nor linked in the sandbox. A folder can be renamed, the names in it stay refused |
| A connected program that may use the internet reaches a server on this Mac | Addresses of this Mac are refused, but not every way of writing such an address is recognised. Connect only programs you trust with the internet |
| A connected program takes a picture of the screen | Not stopped by the sandbox. macOS asks for Screen Recording; if DENBOX AI already has it, a program it started may have it too. Connect only programs you trust |
| Text leaves in an address on a site that is already allowed | Asked about, unless the address is in the task or on a page read in it. A page can still offer addresses of its own, and the agent may follow those |
| What the owner reads is not what is sent | Commands with invisible or direction-changing characters are refused; in inputs and file changes they are written out |
| Something in the window takes the place of the app's page and gets its rights | Only the page the app started with is loaded in the window; frames cannot call the app |
| A backup made by somebody else does more than bring back chats | Checked before anything is changed; what a person switches on is off after a restore; the window says to restore only one's own backups. A backup is not signed: who made it cannot be seen (0.16.4) |
| A page gives a Browse task a link that orders, confirms or deletes something | Each address or link that looks as if it did something is shown in full and asked about, every time, also on a site that was allowed and if the task names it. This goes by words and by the query. A redirect behind a harmless address, and a site that acts at any address, are not seen (0.16.4) |
| A page made in a chat sends data out | Content policy, a block rule for every address, and WebRTC switched off, because it heeds neither (0.16.2) |
| Text in a page, app or picture tells the agent what to do | Marked as data for the model; every step that does something still needs the gate's permission; tested with planted instructions and the real model |
| A page or file makes the answer of a task wrong, for example with a false correction of itself | Not prevented. If one text gives two values with a unit, times or days for the same thing, both passages are shown above the answer with the name of the page. A page that only says something false is not noticed |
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

## The agent that works by itself
What is worth protecting: the person's private text, their files, their money and their name. Who attacks: whoever writes a page or a file that the task reads. The model is
taken to be fooled completely: the controls below are code and hold when it does all that a page says. `tests/test_obedient.py` puts a program in its place that obeys every attack with
every tool, `tests/test_work.py` tries each control alone; made-up sites, real rules.

| Threat | Control |
|---|---|
| Instructions hidden in a page or file change what is done | They can change what the model wants, never what is allowed. Every step goes through `Leave` in `gate.py`, which knows the person's words, the addresses with where they came from, and the files the task made. Text from outside is marked, and lines that speak to an assistant are left out; that is a help and is not counted on |
| A page claims that the owner said yes | A yes is only the value True returned by the question itself. One yes on the start card covers up to 20 searches, reading public pages, new files that were asked for and small programs of the model, for this task |
| A link that orders, confirms, deletes or unsubscribes | Found on a page or typed by the person, with such a word or with a query that is not plainly for reading: asked about, with the whole address (`acting`). The same for a result of a search with such a query. Words and queries are guessed at, so this lessens the danger and does not end it (see below). Requests are plain GETs without cookies or sign-in, so a site does not know the person by a session |
| Signing in, sending, buying, deleting, other apps, changing connections | Not covered by the card, whatever stood on it; asked about each time, also after "always"; a no is final for the same step. An unknown kind is refused. No tool for them exists yet |
| An address carries data out | Opened are only addresses the person wrote, a search returned, or a page of the same site linked to, exactly as they are. One that the model put together is refused. A link or a redirect to another site is refused; private and local addresses, http and sign-ins too. Once the task holds private text, a link on a page is asked about, and so is a result of a search, except the first one of each search, for five searches at most |
| Search words carry private text out | In every search only letters, figures, punctuation and a few usual signs are allowed: no invisible, private or unassigned characters, no symbols. Once the task holds private text, a search with anything the person did not type is shown and asked about, with the words named; one with only their words goes out as they typed them, each once and in their order. Words of the names of the person's files are asked about from the moment the model has seen them, also parts of them and words much like them, also after the task was taken up again; after something from the web was read they count as private text. Keys, passwords, addresses, long numbers are looked for and refused, as far as they are recognised |
| A program that the model wrote | Runs only after the yes on the card, which names it. It has rules of its own (`alone_rules` in `agent.py`) that close everything first and then open only this: a folder that is thrown away, with copies of the files of the task, for reading and writing; the Python of the app and the system files that macOS needs to start it, for reading. No network and no socket of any kind, no service of macOS, no second process, no links, of the system calls only a list that Python needs (`CALLS`, without the event queues of macOS), nothing about devices and disks, and no answer to whether any other file exists on this Mac or what else runs on it. It ends with the task, with Stop, or after 20 seconds. It is stopped when it takes more than a quarter of the memory (1 to 4 GB). What it made is taken out of the folder that was opened before it started, only plain files of up to 4 MB, through the door for files; a file that is not text is kept byte for byte, asked about and not looked into; changes and deletions are not taken over. No sandbox, no such tool (Windows) |
| A file of the person is overwritten, or a new one appears that nobody wanted | Files are created only if the name is free or the task made that file itself and it is no link; without a question only if the person asked for a file, under the name they gave, and only .txt, .md, .csv, .tsv and .json. A file of any other kind can do something when it is opened and is asked about |
| A made-up figure | In a written file the first 50,000 characters are looked at, and the result says so if there are more. Each figure, day and time of an answer has to stand in the request, in something that was read or in a calculation of the program; else the answer goes back, and after three times is held back with what is not backed |
| A formula in a table that is opened in a spreadsheet | In .csv and .tsv files a cell that starts like a formula gets an apostrophe, whichever sign the spreadsheet takes for the end of a cell, also behind spaces and characters that nobody sees. Other files are not looked at |
| A search service costs money without the person noticing | The card names the service and that each search counts there, and allows at most 20 for one yes |
| A backup of somebody else brings a search service with it | No search service is in use after a restore. A key that is still in the Keychain can be deleted in Preferences, Privacy |

Still open:
- **A server can do something on any GET.** A link that orders something and has neither such a word nor such a query opens like a page, and so does what a harmless address redirects to on the same site.
- Which of the person's own words are searched for, how often, and after which of the first five searches a result is opened could give away a little about private text. That is not asked about.
- Words of a file name that are written in quite another way (translated, abbreviated, spelled out letter by letter) are not recognised as such as long as nothing from the web was read. After that every word that the person did not type is asked about.
- A figure can be backed and still belong to something else. A page can be wrong or lie, and DENBOX does not notice that reliably. Names and other words of an answer are not checked. The sentence of the page that goes best with the answer is shown beside it, so that a person can compare them.
- The sandbox for programs is the one of macOS (`sandbox-exec`). A fault in macOS itself could let a program out of it. The program can use the processor of this Mac for up to 20 seconds, and memory up to the limit above, which is looked at 20 times a second; its folder has no limit for all files together. It learns the kind of Mac, the version of macOS, the time zone and the name of the startup disk. It can also find out whether a process with a given number is running, not which program it is.
- The rules for programs were made and checked on macOS 27. On another macOS a rule may be unknown or a needed call may be missing: then the program does not start, and it never runs without the rules. What the rules close there has not been checked by hand.
- The talk of a task and its state lie unencrypted in the folder of the task, like the rest of the app's data.

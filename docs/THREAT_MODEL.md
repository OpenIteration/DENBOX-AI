# Threat model (new surfaces only)
| Threat | Defence |
|---|---|
| Changed QR or address redirects tips | Hash + decode-back check; mismatch hides the code; tests swap a picture and edit an address |
| Edited payment-links.json points to a phishing site | Host allowlist (Stripe/PayPal https only) |
| Attachment carries instructions | Labelled untrusted data to the model; no tool execution from content |
| Disguised attachment (wrong extension) | Magic-byte sniffing; refused and blocks Send |
| Diagnostic report leaks private data | No chat/file content collected; home path and key-like strings redacted; saved locally only |
| Tampered app bundle | codesign verify + MANIFEST.sha256 check in Diagnostics |
| Crash loop locks the user out | Crash-loop detection offers safe mode; no automatic retries |
| Repair destroys data | Repair only moves to `repair-holding`; never deletes |

## Model hub and bundled runtime (0.10.0)
| Threat | Control |
|---|---|
| Malicious model repository runs code | Only safetensors/json/tokenizer files are fetched; `.py` and `auto_map` repositories refused; `trust_remote_code=False`; pickle-only weights refused |
| Tampered or truncated download | Pinned commit; size + LFS SHA-256 or git blob SHA-1 per file; safetensors header/length check; atomic promotion |
| Path traversal from API file names | Names must match a strict pattern with no part starting with a dot; deletion only inside `models/` |
| Token leak | Token in Keychain; Authorization dropped on cross-host redirects (catalog) and redirects refused (cloud); removed from the worker's environment before any child program starts; never in logs, page or diagnostics |
| Instructions inside model cards | Shown as plain text in a `<pre>`; never given to the model or acted on |
| Silent switch to cloud or another model | Only an explicit choice changes `active-model.json`; deleting the active model leaves none chosen and says so |
| Legal case content leaving the Mac | Cloud answers refused inside legal cases; elsewhere a cloud model gets only earlier messages a cloud model was asked itself (`Store.outside`), and no files |
| Modifying the signed app | All Python compiled at build time; verified with `codesign --verify --strict --deep` after a real session |
| Hardened-runtime entitlements too broad | Only `allow-unsigned-executable-memory` (libffi); library validation stays on. Untested until a Developer ID build exists |

## Computer agent, voice start and video (0.11.0)
| Threat | Control |
|---|---|
| A backup made by somebody else does more than bring back chats | Checked before anything is changed; what a person switches on is off after a restore; the window says to restore only one's own backups. A backup is not signed: who made it cannot be seen (0.16.4) |
| A page gives a Browse task a link that orders, confirms or deletes something | Each address or link that looks as if it did something is shown in full and asked about, every time, also on a site that was allowed and if the task names it. This goes by words and by the query. A redirect behind a harmless address, and a site that acts at any address, are not seen (0.16.4) |
| A command prepares the project so that DENBOX's own Git starts a program outside the sandbox | Commands and connected programs cannot change, rename or replace `.git`, its settings, hooks, submodules and worktrees; Git takes only ordinary repositories (`safe.bareRepository=explicit`) (0.16.2) |
| Something takes the place of the window and calls the app | The window opens nothing but its own page; frames get only previews and pages made in a chat, and calls from frames are ignored (0.16.2) |
| A page made in a chat sends data out | Content policy, a block rule for every address, and WebRTC switched off, because it heeds neither (0.16.2) |
| Text in a page, app or picture tells the agent what to do | Marked as data for the model; every step that does something still needs the gate's permission; tested with planted instructions and the real model |
| The agent presses the wrong place in a picture | Asked every time, with the place ringed; the helper checks the window and the surroundings again just before the press and gives up if they changed |
| The agent repeats a press that cannot be confirmed | At most twice per task, by whatever way |
| DENBOX hangs while the agent works | The helper holds its own stop and refuses every later step |
| Someone else's voice, or a loudspeaker, starts a task | It can start one, but nothing is opened, pressed or typed without a click on the screen |
| A made-up success report | The app's own record limits the verdict; a refused or failed step can never lead to "all done" |
| A damaged or hostile video or sound file | The decoder may open local files only and has time limits; the files never run anything. The decoder itself is not sandboxed (open) |
| Pictures of a private video left behind | Kept in one folder that is deleted when the answer ends or is stopped, when the app starts, and before the next video |

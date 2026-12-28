# DENBOX AI feature inventory

Status on 2026-12-14, development copy. "Verified" means exercised in the running app or by a test that checks the result. "Implemented" means the code exists but that exact control was not exercised. Nothing here is installed.
Rows group related features, so counts are not a percentage: Verified 60, Implemented 25, Not started 18, Implementing 1, Blocked 4.


## 32. Conversation sidebar

| Status | Feature | Evidence or note |
|---|---|---|
| Verified | New chat; automatic titles; inline rename; titles shown as plain text | chats test |
| Verified | New temporary chat, erased on leaving, quitting or after a crash | chats test, test_chats |
| Verified | Trash, undo, restore, permanent delete, empty trash, delete all | chats test; deleted text also absent from the database file |
| Verified | Multi-select: trash | chats test |
| Implemented | Multi-select: archive, export, restore, permanent delete | same code path as trash; buttons not individually clicked |
| Verified | Archive and restore; pin; favorites; duplicate; chat instructions; move to project | chats test |
| Implemented | Unpin, remove from favorites | not individually clicked |
| Implemented | Drag a chat between projects | rewritten; not exercised with a real drag |
| Verified | Search titles and messages, jump to the message | chats test; keyword match only |
| Verified | Filter favorites; sort by title | chats test |
| Implemented | Filter by files or legal cases; sort by newest | not individually clicked |
| Verified | Filter: today | chats test |
| Implemented | Filter: last 7 days | same code path; not individually clicked |
| Not started | Filter by model | only one language model is installed |
| Verified | Grouping by date and project | screenshot |
| Implemented | Collapse groups | works per session; not remembered after restart |
| Not started | Nested folders |  |
| Implemented | Export to Markdown or JSON, import JSON | data round trip and damaged files tested; the macOS file panels were not clicked |
| Verified | Persistence across restart | chats test, second launch |

## 32. Messages and composer

| Status | Feature | Evidence or note |
|---|---|---|
| Verified | Regenerate with version history; edit and resubmit; branch when editing an earlier message | chats test with real Qwen4 |
| Verified | Stop keeps the partial answer | chats test |
| Verified | Delete message; ask about selected text | chats test |
| Implemented | Copy as Markdown or plain text, copy my message, reuse message, branch here, read aloud | not individually clicked in this test |
| Verified | Drafts saved per chat | chats test, second launch |
| Verified | Enter or Command-Enter to send | chats test |
| Verified | Attach file | verify and legal suites |
| Verified | Continue a stopped answer; try again shorter; one queued message, returned unsent on Stop; measured tokens and speed per answer | chats test |
| Implemented | Continue an answer that hit the length limit; try again with more detail or in simpler words; save an answer as a file | same code paths; not individually exercised |
| Verified | Saved prompts | chats test, test_chats |
| Verified | Attachments wait in the draft and are sent with the text on Send; previews, several at once, pictures seen by Qwen4, file text treated as data | attach test, test_attachments |
| Verified | Composer states; Send only when ready; no double send; Reduce Motion | attach test |
| Verified | Preferences → Diagnostics: full check, restart engine, verify model files, app integrity, repair, report, logs, safe mode | health test, test_health |
| Verified | Crash and crash-loop detection, safe mode offer, engine failure counter, watchdog | health test with injected faults |
| Verified | Preferences → Setup: system checks and every permission with its reason | health test |
| Verified | Buy me a beer: QR read back against the address before showing; copy checked | support test, test_donate |
| Blocked | Card, Apple Pay and PayPal tips | built; need the owner's Stripe and PayPal links |
| Blocked | Developer ID signing and notarization | need the owner's Apple Developer credentials |
| Not started | Regenerate with another model; tool and mode pickers |  |

## 33. Interface

| Status | Feature | Evidence or note |
|---|---|---|
| Verified | Sidebar, artifact panel, command palette, Markdown, code highlighting, tables | smoke, verify, chats |
| Implemented | Native menu bar with Chat menu and Settings | menu items not clicked in this build |
| Implemented | LaTeX | existing; not retested |
| Verified | Save a code block into the open project | code test |
| Not started | Multiple windows; charts; running code blocks; split editor panes |  |

## 34. Development workspace

| Status | Feature | Evidence or note |
|---|---|---|
| Verified | Open a folder; file tree; create, rename, move to Trash | code test; the macOS folder panel itself was replaced by a stand-in |
| Verified | Editor with tabs, highlighting, find and replace, undo and redo, save conflict detection | code test with real key events |
| Verified | Search in files; go to file | code test, test_devspace |
| Verified | Git: status, diff, stage, commit, discard (Trash first), branches, push to a local remote | code test; only after the owner trusts the folder |
| Implemented | Git pull, conflict list, push over the network; Reveal in Finder | not exercised |
| Verified | Terminal: colours, full-screen programs, resize, heavy output | code test, test_terminal |
| Verified | Quit warning for unsaved files and running commands; tabs restored on reopening | code test |
| Not started | Language servers, debugger, build and test panels, extensions, SSH, containers |  |

## 35. Coding agents

| Status | Feature | Evidence or note |
|---|---|---|
| Verified | Ask and Plan modes: can only read | test_agent (both); Ask also with real Qwen4 |
| Verified | Edit mode: each change shown and approved first | test_agent, agent test with real Qwen4 |
| Verified | Agent mode: edits at once with a checkpoint; every command needs approval and runs sandboxed without network | test_agent (12 escape attempts failed), agent test |
| Verified | Undo a task, keeping files changed since; stop; recovery after a crash; task history | test_agent, agent test |
| Verified | Password and key files withheld from the model; instructions planted in a file not followed | test_agent; one planted example with real Qwen4, so not proof against every attack |
| Blocked | Autonomous mode (commands without asking) | CLAUDE.md forbids giving generated content command execution; owner decision |
| Not started | Task queue, parallel agents, pause and resume |  |

## 36. Computer and browser use

| Status | Feature | Evidence or note |
|---|---|---|
| Verified | Browser window; opening, reading and following links; filling and sending forms; looking at a picture of the page | away test, test_browse |
| Verified | Approval per site, per text and per button; orders, sending, forms and similar ask every time; a button that changed is not pressed | away test, test_browse |
| Verified | Private fields, CAPTCHAs and file choices left to the owner; planted instructions not followed; private addresses refused | away test, test_browse |
| Verified | Using a Mac app: open, read, press, select, type, menus, keys, window picture; blocked apps | away test, test_control; with a made-up app and the test program's permission |
| Implemented | DENBOX Control under its own macOS permission; permission prompts | needs the owner's approval in System Settings |
| Implemented | Blue bar, Stop buttons outside the panel, stop shortcut; save dialog for downloads; choosing a file by hand | not pressed by a person; downloads tested without the dialog |
| Not started | Moving the pointer, dragging, reading embedded frames, keeping sign-ins between browser windows |  |

## 37. Memory

| Status | Feature | Evidence or note |
|---|---|---|
| Implemented | Per-chat instructions | saved; effect on answers not retested |
| Verified | Notes for every chat or one project; edit, switch off, delete; none in temporary chats | chats test with real Qwen4, test_chats. Only the owner writes notes |
| Not started | Suggested memories, summaries of long chats, semantic search |  |

## 38. Artifacts

| Status | Feature | Evidence or note |
|---|---|---|
| Verified | Create and preview PDF, Word, Excel | verify and legal suites |
| Verified | Linked documents (“Make something”): invitation, break-even budget and three slides for a gathering with a price per person; review before apply, per-document accept, sources of each value, pins, undo, checkpoints, branches | test_linked_core, test_linked_extract, test_linked_store, test_linked, test_linked_page (page without a window, made-up projects, stand-in model) |
| Implemented | Saving them as Word, web page, Excel and PowerPoint | test_linked_export reads them with libraries; not opened in Office, Keynote or a browser; save and replace panels not clicked |
| Verified | 3D workspace of a chat: open, turn, change a finish, undo, save, open again, history with checkpoints, a conflict, the pages of a linked project on the paper | test_scene_store, test_scene, test_scene_page (the built page in WebKit with WebGL 2, without a window) |
| Implemented | 3D scenes: changes suggested by the model on this Mac; export as picture, GLB, frames or whole scene; import of GLB, PLY, XYZ, PNG and JPEG | stand-in model in the tests; the file panels are not clicked; GLB files not opened in another program; ray tracing starts in the app's page, a finished picture was not waited for |
| Implemented | Reading an exported whole scene back in; a broken, incomplete or newer one is refused | test_scene, test_scene_page; the file panel is a stand-in and was not clicked |
| Not started | Other kinds of linked projects; PDF of a linked document; a time slider over history |  |
| Implemented | PowerPoint, HTML, image, video, audio, ZIP | existing; not retested |
| Verified | Library of all files: search, filter by kind, open, go to its message, move to Trash | chats test |
| Verified | Edit text, Markdown, CSV, JSON, LaTeX and HTML files, saved as a new version | more test; tried on TXT, and broken JSON refused |
| Verified | Compare two versions of a text file | more test |
| Implemented | Compare Word, Excel and PowerPoint wording | Word in test_pages only; layout is not compared |
| Verified | Text, JSON and CSV files hold exactly what was asked | more test |
| Not started | Rename; edit Word, Excel or PDF files; app bundles and DMG from chat |  |

## 39. Research

| Status | Feature | Evidence or note |
|---|---|---|
| Verified | U.S. regulation lookup with consent | legal suite |
| Verified | Read one web page the owner approves, then ask about it | more test on example.com; test_pages for refusals |
| Implementing | General web research | no search engine; only Wikipedia and Crossref lookup. Pages that need a browser or sign-in are not read |

## 40. Voice

| Status | Feature | Evidence or note |
|---|---|---|
| Implemented | Transcribe audio files, read aloud | existing; not retested |
| Verified | Hands-free conversation: turn detection, Whisper, Qwen4, spoken answer, interrupt, end | voice test with computer-made speech through a stand-in microphone. Owner confirmed it with their own voice on 2026-12-14, after a fix |
| Implemented | The real microphone and its macOS permission prompt | helper builds, starts and reports its permission state; it has never listened, because only the owner can allow it |
| Verified | Choice of macOS voice; check the words before sending | voice test |
| Implemented | Speaking speed; sample; ends after five quiet minutes or when the microphone changes | not individually exercised |
| Not started | Talking over an answer to interrupt it; choosing a microphone inside the app | it uses the Mac's current input and does not listen while speaking |

## 41. Plugins, skills, MCP

| Status | Feature | Evidence or note |
|---|---|---|
| Verified | Connect an MCP server: a sandboxed program, or a web service with an optional token | test_extend with a made-up server; tools test. One public https server answered with its tool list. No other third-party server was tried |
| Verified | Review: new tools start off; a tool that changes after review is refused | test_extend, tools test |
| Verified | Coding agent uses connected tools in Agent mode only; every call is shown in full and approved; a refusal is final for that task | test_extend, tools test with real Qwen4 |
| Verified | Passwords in the Keychain, hidden from the page, log, database and model | test_extend, tools test, with a temporary keychain, not yet the login keychain |
| Verified | Program limits: home folder, app data and network closed unless allowed | test_extend (seven attempts) |
| Verified | Log of calls; remove a connection | tools test |
| Verified | Skills: write, edit, delete, use for one chat message; project skills in trusted folders | test_extend, tools test |
| Verified | Plugins from a folder: look inside, add switched off, switch on, remove; blocked if files change | test_extend, tools test |
| Verified | Plugins: what is not taken over and why, update beside the earlier version, going back, connections and skills for chosen projects | test_import, test_versions, toolswin.zsh; made-up plugins only |
| Verified | Two sample plugins as source: private notes, one git repository on this Mac | test_samples, toolswin.zsh |
| Implemented | Web service over https with a token; permission for internet or project files in the page | the token and the permissions were tested, but not together with a real service or by clicking |
| Not started | Connected tools in normal chats; signing in through a browser (OAuth); plugin hooks and agents; workflow templates; a plugin catalogue | skills do not affect file requests or legal cases |

## 42. Automation

| Status | Feature | Evidence or note |
|---|---|---|
| Verified | Scheduled tasks: once and daily; run now; off after a one-off; a missed task runs once at the next opening | more test |
| Implemented | Weekdays and weekly; edit; switch off | times checked in test_pages; buttons not individually clicked |
| Not started | Running while the app is closed; triggers on files or events; several steps | tasks run only while the app is open, and the page says so |

## 43. Settings

| Status | Feature | Evidence or note |
|---|---|---|
| Verified | Theme, send key | chats test |
| Implemented | Accent, text size, spacing, motion | existing |
| Verified | Memory, Prompts, Privacy, Model, Shortcuts and About pages with sizes measured on disk | chats test |
| Not started | Changing the model, developer and update pages |  |

## 44-45. macOS polish and design

| Status | Feature | Evidence or note |
|---|---|---|
| Verified | Deep Forest and Dusk themes | screenshots |
| Verified | DENBOX app icon: Denbo | tests/test_icon.py, also on the finished app; the helper DENBOX Control keeps the sailboat until it has to be built again, because macOS would ask for its permissions again |
| Not started | VoiceOver audit, customizable shortcuts, multiple displays |  |

## Donation

| Status | Feature | Evidence or note |
|---|---|---|
| Verified | Nine wallets, Bitcoin first, original QR pictures | each decoded from file and from the rendered screen; fingerprint checked before display |
| Implemented | Copy address | button not clicked in the test |
| Not started | Donation animation and its settings |  |

## 49. Release

| Status | Feature | Evidence or note |
|---|---|---|
| Verified | Relocatable app and disk image (0.9.0), first-run runtime finder | package/build.command makes dist/DENBOX-AI-0.9.0-macOS-arm64.dmg; moved, run from the image and failure paths tested (context/validation/denbox-package). The program is relocatable; the 93 GB runtime is found, not bundled |
| Not started | DENBOX-AI-1.0.0 name, model download in onboarding | 1.0.0 waits for the release acceptance criteria; downloading needs the owner's approval and licence review |
| Blocked | Signing and notarization | needs a paid Apple Developer ID; none on this Mac. Without it other Macs show a security warning |
| Blocked | Redistribution rights for the model and bundled runtimes | licences must be reviewed before any public DMG |

## Sections 1-30

| Status | Feature | Evidence or note |
|---|---|---|
| Blocked | Requirements not available | the extension refers to them; they were not in the conversation or found by name on this Mac |

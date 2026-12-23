# Crash detection and recovery (health.py, repairs.py, release.py)

- **Session marker** `session.json`: written at start, marked clean at quit. A start after an unclean end records `abnormal_end` and shows "did not close normally… Your chats are saved."
- **Crash loop**: 3 abnormal ends in 30 minutes → the app offers safe mode (it does not switch by itself).
- **Safe mode** (`safe-mode` file, Preferences → Diagnostics): no schedules, no connected tools, no plugin skills, no voice warm-up. Chats, files and Qwen4 still work. Leaving it takes effect at the next start. Nothing is deleted.
- **AI engine state** (`Breaker`): HEALTHY → DEGRADED after 3 worker failures in 10 min (owner told) → RECOVERY ATTEMPT on Restart AI Engine → RECOVERED on the next good answer → HEALTHY. Failed requests are never retried by themselves; Stop by the owner is not a failure.
- **Watchdog**: records a window stall over 6 s; tells the owner when a model worker is silent for 5 minutes.
- **Journal** `health.jsonl`: 400 lines max, mode 600, event kinds and counts only, no message text.
- **Repairs** (`repairs.py`): see below.
- **Report**: Export Diagnostic Report saves checks and events with the home folder and key-like strings removed; nothing is sent.
- Crash recovery never repeats payments or any external action.

Fault-injection test (`./stage.command health`, throwaway folder): three killed workers, frozen window, restart, recovery, report, crash loop → safe mode → leave safe mode. All 22 checks passed.

## 2026-12-15 · branch claude/sup-01
- A terminate signal now ends the app the way Quit does: typed text is saved, temporary chats are removed, the engine process is stopped and the ending counts as clean (`ended_by_signal` in `release.py`; test `.engineering/tests/sigterm.zsh`).
- A forced kill cannot be handled. It is recorded as not clean and noticed at the next start (checked on the packaged app by `.engineering/tests/package/inspect_image.py --launch`). Up to the last half second of typing can be lost.
- The project's diagnostics window test now also runs offline with a stand-in engine (`.engineering/tests/healthwin.zsh`).
The rest of this document was not re-read against the code in this pass.

## 2026-12-15 · damaged data (branch claude/sup-01)
- **History file that is not a readable database** (not a database, or cut short): the file is kept unchanged as `history.damaged-<date>-<time>.db` beside the new `history.db`, with its journal files. A new empty history starts. A notice says so and stays until OK is pressed; Diagnostics names the kept file. If a model is already chosen, the first-run setup is not shown again. Nothing is deleted. The kept file is not repaired by the app.
- **Busy or locked database:** not set aside; the error is reported as before.
- **Unreadable settings numbers** (current chat, last message number): safe values are used and the setting is rewritten.
- **Unreadable stored records** (attachment list, file list, answer statistics, waiting-file card): left out of what is shown, answered from, listed and exported. The stored record is not rewritten. Clean-up that deletes files still stops on such a record.
- **Full disk:** sending, attaching and saving a setting say the disk is full. The typed message and attached files stay in the box.
- Tests: `.engineering/tests/faultswin.zsh` (four modes), `.engineering/tests/store/test_damage.py`.

## 2026-12-23 · nothing goes on without the app, and faults in the middle of the work (card M56)
- **The guard** (`guard.py`): a small process that knows the number and the start time of every program the app started. When the app is gone, however it ended, it asks what is left to end and ends it by force after two seconds: engines, reading aloud, commands of the agent, connected programs, and a `plctl` of PerfLimiter that hangs. A number that belongs to another program by now is left alone. If the guard itself is ended, the next start of a program begins a new one. Without a guard everything works as before. The one program that has to outlive the app, the shell that opens it again after a restore, is not reported to it.
- **An engine that is ended from outside** (macOS does that when memory runs out) is told apart from Stop. The chat, voice chat, a model test, a comparison, an import and an agent task say so and what helps. Text written until then is kept, and Continue is offered.
- **A full disk when an answer is ready:** the answer is shown, a notice says that it is not saved yet, and it is saved as soon as there is room. Quit asks first. Before, the answer was lost and the chat stayed busy. The report of an agent task is kept in the same way.

| Ended by force in the middle of | After the next start |
|---|---|
| an answer | the part written so far, marked as stopped, with Continue; the typed words are in the box |
| reading a dropped file | the message says "Interrupted"; no file is shown |
| adding to Knowledge | the document is not listed and nothing of it is left |
| a backup | no half backup under the chosen name; the copies of the chats in the data folder are removed; the notice names the half file |
| removing data | the removal goes on, and only what was chosen goes to the Trash |
| a model test | the model is installed, not tested and not failed |
| a comparison | no result is kept |
| "Test it now" for the model in your own oMLX | not tested, neither passed nor failed |
| a step of the agent | the task is marked as interrupted, with its changes; Undo works |

Tests: `tests/test_guard.py`, `.engineering/tests/stream/test_faults.py` (both in check.command), `.engineering/tests/killwin.zsh` (the real window, ended with SIGKILL).

## Repairs

Every repair is on Preferences → Diagnostics; "Load it again" is on Performance. Help explains and points at them, and presses nothing. Each one is shown first: what changes, where, what stays, whether it can be undone. Cancel has the focus. Looking and cancelling write nothing. If anything is different when you agree, the new state is shown and nothing is done.

| Repair | What it changes | Undo | "Solved" means |
|---|---|---|---|
| Repair Recoverable Issues | makes missing folders again; moves copies in `drafts/` and `imports/` older than a day, unless they wait in a message box, to `repair-holding/<time>/`; makes `history.db` private to you again | yes | the same look finds nothing to repair |
| Enter or leave safe mode | the mark `safe-mode`, used at the next start | yes | set: "not known" until you reopen the app; left: "still there" while this run is in safe mode |
| Restart AI Engine | ends model processes of DENBOX, also an answer being written and a measurement of two models, of which nothing is kept | no | the engine answered since; right after the restart it is "not known" |
| Load it again | ends the idle voice model and loads it with the memory limit of now; ends a measurement of two models | no | no voice model with an earlier limit is left |
| Give up the restore… | deletes the unpacked copy of a backup that waits for the next start; the backup file stays | no | no restore is waiting |
| Keep the data… | takes back a removal that waits for the next start | yes | no removal is waiting |
| Clear diagnostic history | deletes `health.jsonl` | no | the file is gone |

- **Whole or not at all.** The steps are written to `repair-doing.json` before the first one. If one fails, the others are taken back. After a crash the next start does that before anything else is open. Renaming the note to `repair-undo.json` is what makes the repair count, and needs no free space.
- **Not beside a measurement.** While two models are measured, every other repair waits and says so. While a repair is made, no measurement starts.
- **Undo** takes the last repair back that can be undone, also after a new start. It writes over nothing: if a file has gone or another is in its place, nothing is undone and the page says so.
- **Only DENBOX's own.** `repairs.py` starts no program, opens no connection and follows no link out of the data folder. A note that was changed from outside is not followed. Its texts name no file, chat or model.
- **macOS is yours.** For the microphone, Accessibility and Screen Recording, Preferences → Setup says where to go. "Check now" looks afterwards and says solved, still there or not known. It never opens a question of macOS.
- "Check again" beside a model is a test, not a repair: it loads the model once and shows what came of it.

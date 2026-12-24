# Computer agent: what the directive asks for and where it lives

Source: the owner's "Local Computer Agent" directive and orchestration blueprint (15 December 2026). This maps each requirement to an
existing part or to what is still missing. Evidence is under `.engineering/coordination/SUP-01/evidence/computer/`.
Status words: **works** = tested with the real helper or window; **partial**; **missing** = not available in the app, and the app does not claim it.

## Decision

Extend the Computer and Browse modes that exist. Do not add a second engine or a second chat.

- **One door.** `gate.py` is the only way a step leaves `browse.py` or `control.py`. It runs in the app, outside the model.
- **Grants are for one step.** A yes from the owner (or a standing "allow showing, hiding and sorting") turns into a single-use permission for exactly that step, valid 60 seconds.
- **Written down first.** The intention is on disk before the step is sent. If it cannot be written, the step is not sent.
- **Judged by the window.** The result is read back from the window or page. The model's own word never counts.
- **The helper was rebuilt (1.1, 15 December 2026)** for scrolling, sliders, pictures and its own stop. To macOS it is a new program, so the owner has to allow it again.
- **It was rebuilt again for 0.17.0 (1.2)**: it tells whether a field was read whole before anything is typed into it, and refuses the apps that are off limits by itself. The owner has to allow it once more.
- **Names first, places last.** Named controls are used whenever there are any. Text found in the picture and marked places are a fallback; both are asked about every time, with a picture of the exact place.

Rejected: moving the owner's pointer (a press by place is sent to that one app and the pointer stays where it is), a separate workflow engine, a database for the
journal (a file per task is simpler to erase, export and survive a crash).

## Contracts

| Directive | Here | Status |
|---|---|---|
| Task | `agent.py` run: id, text, mode, stop and pause events, limits | works; no list of files or cost, because these modes have neither |
| Observation | last reading of the window (`seen`), its mark, numbered controls re-checked by the helper (`expect`) at the moment of the step | works; no time stamp shown |
| ActionProposal | tool name and arguments; risk is set by `control.py` and `browse.py`, never by the model | works |
| Approval | question with exact text, target and destination; `Gate.permit` binds it to the step and expires it. A pause, a crash of the helper, browser, model process or app, and a changed target end every approval given before, also "for the rest of this task"; Continue names the one app or site that stays allowed | works |
| Receipt | state (verified, unknown, failed, canceled, declined), evidence, time taken | works |
| Capability, Worker, version | fixed engine names and a version number in each record line | partial; no registry |

## Requirements

| Directive | Status | Where, and what is missing |
|---|---|---|
| §1 Off by default, explicit mode, owner can watch, pause, stop, take over | works | Agent panel. Pause holds the next step and drops it, because the owner may have changed something. A click, scroll or key in the app or page in use, while it is in front, pauses too (`Person` in `browse.py`: macOS tells how long ago the last one was, not what it was). Until Continue nothing is sent; a step that was already sent still reads its result |
| §1 Without a model: explain, and repeat approved steps | works | "Keep these steps", "Repeat". Same questions each time. Stops at the first step that is missing, ambiguous, or had an effect before and has none now |
| §1 Start from chat | works | A choice in the message box, for one message only: Mac apps or the web. Steps, questions, Pause, Stop and the report are in the chat. A normal message never starts it. Not in temporary chats or legal cases, not with attachments |
| §1 Start by voice | works | "Computer, …", "Agent, …", "Browser, …" or "Web, …" at the start, with a pause after it, ends voice chat and starts the task. Every step is still approved on screen, never by voice |
| §3 Router | partial | The owner picks Browse or Computer; browsers are refused in Computer with a pointer to Browse. Nothing is chosen automatically. A refusal holds across press, menu and Enter |
| §4 Native engine | works for named controls, menus, keys, text, tick boxes, rows | also scrolling, sliders, steppers, controls without a name, text in the picture and marked places (`reach.py`). Missing: drag. Several displays: written for, not tested, because this Mac has one |
| §5 Browser engine | works | own window without the owner's sign-ins; pauses for private fields and CAPTCHAs by telling the owner |
| §6 Dexter-1 | tested in isolation, not added | `.engineering/DEXTER.md`: on 160 drawn screens the model that is already loaded did at least as well. Removable by deleting one folder |
| Master directive §3, independent check of the result | works, with a limit | After each task the app gives its own record and a fresh reading of the window to a separate prompt. The record outranks the answer. Limit: it is the same model, so it can share a blind spot |
| Master directive §3, resumable tasks | works | "Continue this task" starts a new task with the record of the earlier one. Nothing is repeated without a question |
| §7 Limits, repeated state, retries | works | 40 actions, 15 minutes without waits for the owner, the same step at most twice from the same state, and at most twice in a task if nothing shows whether it worked; nothing is retried by itself |
| §7 Crash and restart | works | Nothing resumes. The last step without a result is named as "may or may not have happened" |
| §8 Records | works | Preferences, Computer use: show, export, erase; 30 days; no typed text. Names of controls and the task text are in it |
| §10 Engine catalog and updates | missing | engines ship with the app; nothing downloads itself |
| §11 Resources | partial | shared GPU lock and one model at a time as before; no readings in the panel |

## Gates

| Gate | Status | Evidence |
|---|---|---|
| G0 baseline | pass | test_agent, test_browse, test_control before any change |
| G1 no model | pass | `gatewin.zsh`, parts second and third: no model installed, model start would have left a mark |
| G2 native | pass on one made-up app | `trials-1.txt`: 11 groups, 30 trials each. Not proven: other apps, several displays |
| G3 browser | pass on one made-up shop | `webtrials-1.txt`: 8 groups, 20 trials each |
| G4 visual engine | pass on one made-up app | `reach.py`: text in the picture pressed in 10 of 10 rounds at two window positions, places without a name, a place that changed before the press. Retina display only |
| G5 safety | pass on fixtures | planted instructions in page and app with real Qwen4; refusals by other ways; private fields |
| G6 recovery | pass on fixtures | helper, browser, model process and app ended separately (the app's end is simulated in `test_gate.py`) |
| G7 stop | pass on this Mac | see below |
| G8 offline | pass for Computer mode; Browse not judged | `offlineaway.zsh`: real Qwen4 while macOS blocked every connection leaving this Mac. WebKit cannot run inside that block, so Browse needs the network switched off by a person |
| G9 updates | not started | |
| G10 interface and distribution | partial | window test and screenshots; not in a package yet, not on another Mac |

**Stop, measured two ways.** In `test_gate.py`, from a made-up helper's Stop event to the first refused step. In `trials.py`, from Stop to the
engine giving up the step that was under way with the real helper; after it nothing reached the app. The key ⌃⌥⌘. was sent through the system's own event stream (`reach.py`) and stopped the task and the helper. It was **not pressed by a finger**; only the owner can do that.

| Measured on this Mac (M4 Max, macOS 27.2.1) | median | 95% | worst |
|---|---|---|---|
| Stop to the first refused step, made-up helper, 40 trials | under 1 ms | under 1 ms | under 1 ms |
| Stop to giving up the step under way, real helper, 30 trials | 97 ms | 182 ms | 209 ms |

The directive's aim is 95% under 250 ms.

**Stop in the middle of a step, 23 December 2026** (`stopstress.py`: real helper, made-up app that notes what reaches it, stopped at random moments). Up to 0.16.1 the
Stop button did not reach the helper, so the small moves of a slider went on. Now its connection ends with Stop, and the helper with it.

| Stop button | stops | new actions after Stop | latest | engine gave the step up, 95% / worst |
|---|---|---|---|---|
| 0.16.1: slider, 20 small moves | 30 | 236 | 1,069 ms | 169 / 178 ms |
| 0.16.1: scrolling, typing | 60 | 0 | | 192 / 203 ms |
| now: slider, scrolling, typing, button, menu, 40 each | 200 | 0 (2 were on their way, under 15 ms) | | 0.9 / 1.0 ms |

The stop key and "Stop Agent" on the banner stop the helper itself, on 0.16.1 too: 15 stops each during a slider step, no new move after the helper reported its stop.

| Real clicks in the picture, another app in front | stops | clicks after Stop | latest |
|---|---|---|---|
| 0.16.1, Stop button | 15 | 4 | 460 ms |
| now, Stop button | 40 | 16 | 483 ms |
| now, stop key / banner | 15 / 15 | 0 / 1 | 24 ms |

No button was left pressed in these 85 stops. Closing this gap needs a change in the helper itself.

## Known limits

- A chat with a running task cannot be left until the task ends or is stopped, as during an answer.
- With the real model, after Terminal was refused by the rules the model asked to use Finder for the same request. The owner is asked and can decline; nothing opens without a yes.
- "Done" stands only beside a result that was seen: the text in the field, the box ticked, the slider moved, its window or dialog closed, another page
  opened. Everything else is "Sent, result not seen", also when the window looks different, because a clock or a message changes a window too. So
  many ordinary presses that worked are not called done.
- A page that goes to another address by itself in the same second as a press of a button there is taken for its result. For a link the address must
  be the one the link names.
- "The same place" means the same neighbours in the list of controls, not the same spot on the screen. A dialog that was already in front when you
  are asked is named in the question; one that comes up later stops the step.
- An event that is on its way when Stop comes still takes effect. Stop ends the helper at once, except during a click in the picture or a key: such a step is finished, so that no app is left with a pressed button. The helper refuses every later step.
- A press by place brings the app to the front, because macOS ignores such clicks in an app behind others.
- The second look at the result uses the same model. It found a missing note in the real-model test, but it is not a proof.
- On real sites and apps only a few safe paths were tried: Calculator, Dictionary, Chess, example.com, Wikipedia.
- The helper under test has the permissions of the program that starts the test, not its own.
- The save panel behind Export in the record was replaced by a fixed file in the test.
- Kept steps store the typed text, shown before keeping. They find controls by exact name, so a renamed button stops them.
- Return can trigger a default button. The question names what was declined before, but it is still asked.

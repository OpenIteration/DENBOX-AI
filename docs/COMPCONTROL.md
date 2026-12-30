# DENBOX CompControl

**Computer use**, beside the message box, opens a small panel: say or write what should be done, see the app and the model, press Start. The model that answers in DENBOX AI works in that one app, step by step, and you agree first.
New in 0.22.0, a developer preview.

## Using it

1. Press **Computer use**, or say in voice chat “Computer use”, “Open CompControl” or “DENBOX Skydive”. With a task in the same sentence (“Computer use, multiply 24 by 7 in Calculator”) the panel opens with it, ready to correct. Nothing starts by itself. “Computer science is interesting” stays a message.
2. Check the task, the **app** and the **model**. An app named in the task is filled in. Another model can be taken for this one task; the model of the app stays as it is.
3. **Start.** DENBOX reads the window and shows a plan: “Do these steps?”. One yes covers the plain steps in that list, in their order and once each. Sending, deleting, saving, buying, links, controls without a name or with a name that is there twice, and fields that already hold text are asked about by themselves, always. DENBOX knows such steps by their names: a button with a name it does not know, such as “Convert”, counts as plain, so read the list. The yes ends when a step fails, when you pause, and when anything else is done in between.
4. **Pause**, **Take over** and **Stop** stay in sight. Clicking or typing in the app yourself pauses the task too. ⌃⌥⌘. stops it from anywhere.
5. At the end: what the model says, what DENBOX itself recorded, and the steps.

The first time, macOS asks for Accessibility for DENBOX Control. **Dictate** asks for the microphone and for speech recognition; it is offered only where macOS can recognize the language on this Mac without a server, and the words become a draft.

## Which model

The panel shows the model and where the choice comes from: chosen for this task, the project's, or the model of this app. A model may start if it passed one of two tests on this kind of engine (Preferences, Models):

| Ability | What it means | Way of working |
|---|---|---|
| `controls` | calls DENBOX's tools for numbered controls by itself | the agent of [COMPUTER_AGENT.md](COMPUTER_AGENT.md) |
| `commands` | answers with one strict JSON command at a time: 12 whole tasks, all right | `skydive.py`, for smaller models |

Any other model says what is missing, offers the test, and does not start. No other model is loaded in its place. Cloud models and models of other programs cannot start here: a window's content does not leave this Mac for this feature.

## How one step is done

1. `DENBOX Control` reads the app's window through macOS Accessibility; every control gets a number that is good for this reading only.
2. The model answers with one JSON object. `skydive.py` refuses broken JSON, a key twice, two commands, unknown verbs or fields, wrong types, hidden or direction-changing characters, and a number that is not there. Nothing is put right by guessing. After three such answers the task ends.
3. `gate.py` asks you, unless the step is a plain one of the plan you agreed to.
4. `control.py` reads the control again, does the step once, and reads the window again. If the control has changed, nothing is pressed and the plan is asked for anew.
5. The task is done only when the window shows it. A model's “done” is written down as the model's words, apart from what DENBOX recorded.

A model with sight can also point at something that only the picture shows. Places are whole numbers from 0 to 1000 on each side of the window's picture, in every module; they are changed into points of the screen in one place, `control.py`.

Never available: a shell, AppleScript, other programs, DENBOX AI itself, System Settings, terminals, browsers, password, finance and AI apps, private fields.

## What comes from MiniSkydive

[MiniSkydive](https://github.com/MiG-NJU/MiniSkydive), commit `534249bbfd4bccb3e56d906384c21806aca17037`, Apache License 2.0 (`vendor/miniskydive.license`). Its text is not part of the page, and none of its pictures, sounds, voices, models or programs are included. Skydive-Arena has artwork and speech of its own: not used.

| Part of MiniSkydive | Here |
|---|---|
| `actions/parser.py`: JSON command with a verb and flat or nested inputs | **Adapted** in `skydive.py`. Aliases, Python literals, repairs and several commands in one answer are left out: here they are refused. |
| `types.py`, `actions/executor.py`: the 0 to 1000 grid | **Adapted** in `skydive.py`. Pixels are never guessed from the size of a number. |
| `agent/prompts.py`, `agent/reflector.py`: ordered plan, one action, look again, strict decision | **Adapted** in `skydive.py`. The rules, the schema and the check are made from one table of verbs. |
| `context/memory.py`: bounded context with a pinned start | **Adapted**: the task, the plan, the latest window and the last steps. The cache and rollover code is not needed for tasks of this length. |
| `audio/tts.py`: cleaning text for speech | **Adapted** for the spoken result, together with DENBOX's own rules in `voice.js`. |
| `agent/runtime.py`, `api/skydive_session.py`: session, pause, stop, person's input | **DENBOX's own**: `agent.py`, `agentworker.py`, `gate.py`, `control.py`. |
| `actions/esc_monitor.py`, `actions/executor.py`, `windows_executor.py` | **DENBOX's own** helper: controls by name instead of clicks at places, and ⌃⌥⌘. as the stop shortcut, because Escape also closes windows in the app that is worked in. |
| `llm/client.py` | **DENBOX's own** engines and model choice. |
| `audio/mic.py`, `vad.py`, `asr.py`, `SpeechOutputEngine.swift` | **DENBOX's own** voice chat, Apple's recognition on this Mac for dictation, and the voices of macOS. Silero and sherpa-onnx would be further downloads. |
| `llm/realtime_bridge.py`, acting on half-heard words | **Left out.** Half-heard words can only become a draft. |
| `context/history_store.py`: archive of screens and its search | **Left out**: no screens are kept. |
| `actions/bash_tool.py`, `mcp_server.py`, local web server, watching the screen, drawing on it | **Left out.** |
| Android and Linux | **Left out**: no DENBOX AI there. |
| `tests/`, `skydive-arena/` | The parser's and reflector's cases were the model for `tests/test_skydive.py`. The arena is a browser game set, and browsers are not available to this feature. |

## Files

| File | What it does |
|---|---|
| `compcontrol.js`, `studio.html`, `workspace.css` | the button and the panel |
| `compcontrol.py` | the phrases that open it, the apps to choose from, what is read aloud |
| `skydive.py` | the command language for smaller models: rules, schema, check, plan, one step at a time |
| `agentworker.py`, `agent.py`, `control.py` | run it through the same questions, helper, record and stop as before |
| `studio.py`/`release.py` | model for one task, start, dictation, result |
| `probes.py`, `tested.py`, `tested.json` | the `commands` test and its results |
| `microphone/main.swift`, `voice.py` | dictation |

## Tests

```bash
build/runtime/bin/python3 -I tests/test_skydive.py
build/runtime/bin/python3 -I tests/test_compcontrol.py
build/runtime/bin/python3 -I tests/test_comppage.py
build/runtime/bin/python3 -I .engineering/tests/comptrials.py "/path/to/Qwen3-VL-4B-Instruct-4bit"
build/runtime/bin/python3 -I .engineering/tests/comprealapps.py "/path/to/Qwen3-VL-4B-Instruct-4bit"
.engineering/tests/compwin.zsh "/path/to/Qwen3-VL-4B-Instruct-4bit"
```

The first three need no model: made-up apps, and the real page in WebKit without a window. The others use a real model and the real helper: with a made-up app whose window cannot be seen, with Calculator and TextEdit started hidden, and with the whole of DENBOX AI, also unseen.

Measured on 30 December 2026 on one Mac (M4 Max, 48 GB, macOS 27.3) with Qwen3-VL-4B-Instruct-4bit:

| What | Result |
|---|---|
| Whole tasks in the made-up app: sums, the right one of two fields of the same name, a declined plan, a stop at the question, a pause while the plan was open, a question that needs no press | 9 of 9 right, and 6 of 6 after the last changes, by the app's own log; no wrong press and no press twice |
| The same tasks with the programs and the Python inside a built app (0.21.1 test build, signed ad hoc, not published) | 6 of 6 right after the last changes |
| Calculator of macOS, “Multiply 24 by 7 in Calculator” | 168, five presses after one yes, 7.8 s |
| TextEdit of macOS, “Type “Hello from DENBOX” into the document” | typed after one yes, read back from the window, 3.9 s; nothing was saved |
| Time to the first question, with loading the model | 3.9 s (median) |
| Whole task, with loading the model | 5.5 to 6.9 s (median of each run) |
| The whole app from the button to the result (`compwin.zsh`): real page, model and helper, made-up app, no window to be seen | plan 4.0 to 4.4 s after Start, 168 seen 5.4 to 5.5 s after the yes, stop 87 to 89 ms; the other app got exactly the five keys of the plan |
| Stop at a question, without the page | 36 to 47 ms |
| Time until a spoken answer begins, dictation errors | not measured |

The helper ran as a child of the test program, with that program's permission from macOS. In the app it has its own.

## Limits

- While a task runs the microphone is off, so “stop” cannot be said; use Stop, ⌃⌥⌘. or your own click. While DENBOX speaks a result, talking or the button ends it.
- No dragging, no drawing, one app for each task.
- A small model can give up or misread a window. It cannot press something you did not agree to, but it can propose something wrong: read the plan.
- Not verified: dictation with a real voice, more than one monitor, other Macs.

To take it back: the panel stores nothing except whether results are read aloud. Without the button everything works as before; tasks are in the record of Computer use.

# How speed is measured

The same rules for the Mac and the Windows app, so that two numbers can be compared or are plainly not comparable. One measurement is one
JSON record: one computer, one build, one model, one prompt, one set of settings, and every run that was made.
`shared/perf/schema.json` holds the fields, `shared/perf/check.py` the rules below, `shared/perf/example.json` made-up numbers that show
the form. No number from this protocol has been published yet. The tables in `docs/BENCHMARKS.md` are older and do not follow it.

## What is written down

| | Why | Mac | Windows (planned, not tried) |
|---|---|---|---|
| Computer, processor, cores, memory | Speed depends on them | `sysctl` | `Win32_ComputerSystem`, `Win32_Processor`, `GlobalMemoryStatusEx` |
| Graphics, its own memory, driver | Own and shared memory are different things. `null`: it shares the main memory | `system_profiler` | DXGI adapter, driver version |
| System, version and build | Drivers and Metal change with it | `sw_vers` | `RtlGetVersion` |
| App version, commit, packaged or development | A build with changes outside the commit does not count | build record | build record |
| Model: repository, revision, each file with size and SHA-256 | The same name can hold other weights | model registry; the hash has to be worked out for own files | the same |
| Runtime, version, backend, layers on the graphics processor | What it reported, not what was asked for. A silent move to the processor shows here | `bundled` or `llama` | llama.cpp with CUDA, Vulkan or none |
| Context, answer limit, temperature 0, reasoning | A larger context reserves more memory | settings of the worker | the same |
| Power: mains or battery, saving mode, mode of the app | A saving mode slows everything | `pmset -g batt`, `pmset -g` | `GetSystemPowerStatus`, power plan |

No serial number, computer name, user name or path. What cannot be read is `null`, never a guess.

## Three kinds of run

| Kind | The model file | The process | What it stands for |
|---|---|---|---|
| `cold` | not read since the computer started | new | the first answer of the day |
| `warm` | read before, so the system may still hold it in memory | new | the usual answer on the Mac, where every answer starts its own process |
| `kept` | loaded | still running | an app that keeps the model loaded, like live voice |

Only the same kinds are compared. `warm` on one system against `kept` on the other says nothing about the systems.

A cold run needs a restart of the computer for each run, five minutes of quiet after signing in, and no look at the model before: no
hash, no test answer. Emptying the system's file memory with special rights is not used. It is a change to the system, and works differently on each.

## Steps

1. Mains power, no saving mode, app mode Balanced, normal temperature, screen on. Close what is not needed. Nobody uses the computer.
2. Work out the hashes, then restart if cold runs are wanted.
3. Take one of the two prompts in `shared/perf/prompts.json`. `short` is for writing speed. `document` has 8,000 characters in front of the question and is for reading speed.
4. Before each run wait until the computer is quiet, at most five minutes, and take the sample `before`. Then ask in a new, empty chat without notes, documents or instructions.
5. Take the sample `after` five seconds after the end. Wait 30 seconds before the next run.
6. At least 3 cold, 5 warm and 5 kept runs, for each kind that is in the record. Write down every run, also failed and bad ones.

One measurement at a time on one computer, and no other work on the graphics processor. On the Mac `gpu.lock` keeps the app's own workers apart, not other programs.

## The numbers

All times come from one clock that never goes back, in whole milliseconds from the moment Send is pressed.

- **load** — how long loading the model took. 0 for a kept model.
- **first_token** — the first token of any kind, reasoning too.
- **first text** — the first letter of the answer that a person can see. A status line, an empty line or reasoning is not text.
- **total** — the last letter is visible.
- **write**, tokens per second — (all new tokens − 1) ÷ (total − first_token), reasoning included. Loading and reading are not in it.
  The speed that the runtime reports may be stored if it is within 10% of that. Tokens are counted by the model's own tokenizer, so
  tokens per second of two models are not the same amount of text.
- **read**, tokens per second — as the runtime reports it, only for prompts of 512 tokens or more, and only without a reused prompt. Else `null`.
- **Memory** — always with its unit and how it was measured. **GB is 1,000,000,000 bytes, GiB is 1,073,741,824 bytes.** The size of the
  computer's memory is in GiB, files are in bytes. `footprint` (Mac, does not count the mapped model file), `resident` (counts it, on both),
  `private` (Windows, committed), `gpu_own` and `gpu_shared` are different measures and are never compared with each other.

The summary gives the middle value (median), lowest and highest of the good runs. No average, and no best run alone.

## Other load

Both samples hold processor and graphics use in percent, memory pressure, swap in use, heat, and mains power. The app is not working at
those moments, so any use is that of others. A load that comes and goes between the two samples is not seen. It shows as a spread between
runs, which is the last net.

On Windows "normal" memory pressure means that more than 10% of the memory is available. There is no dependable general reading of
heat there, so it may be `null`. The record then names it under `not_measured`.

## When a run does not count

| Word | Rule |
|---|---|
| `failed` | an error, or a time or the writing speed is missing |
| `unmeasured` | processor, memory pressure, swap or power could not be read |
| `other_load` | processor or graphics over 10% before or after |
| `memory` | pressure not normal, or swap grew by more than 64 MB |
| `heat` | anything but normal, before or after |
| `power` | plugged in or out during the run |
| `short` | fewer than 128 new tokens, too few for a speed |
| `kind` | the times or the state of the file do not fit cold, warm or kept |
| `numbers` | the times are out of order, or the speed does not follow from them |

## When the whole record is invalid

| Word | Rule |
|---|---|
| `incomplete` | commit, system build, power, runtime version, revision of a published model, or a file's hash is missing |
| `changed_app` | the build had changes outside its commit |
| `saving_power` | battery or a saving mode |
| `too_few` | fewer good runs than asked for, for a kind in the record |
| `unsteady` | first text or writing speed of the good runs of one kind lie more than 20% of the median apart. For the first text the difference must also be more than 100 ms: with a small model it comes after 30 to 50 ms, and a few hundredths of a second make no difference to anybody |

An invalid record is kept and says why. Its numbers are not quoted and not compared. The limits above are chosen, not derived from
measurements. If they turn out too strict or too loose, they change here and in `check.py` for both apps at once.

## What the Mac app writes: two models measured in turn

Preferences → Models → **Measure two models…** (`bench.py`) writes one record of this form for each model and keeps the pair in
`models/measured.json` on this Mac (the last 20). Nothing is sent.

- Prompt `short`, 1,024 tokens of answer, temperature 0, no reasoning, and one context for both: 8,192 or the smaller limit of the two models.
  The engine process returns the SHA-256 of the message and the context it used. If they differ from the plan, the measurement ends without a result.
- 6 rounds. In each round every model gives one `warm` and one `kept` answer. The model that begins changes with every round. A quick look has 2 rounds and always says `too_few`.
- Warm-up: before round 1 each model is loaded and asked once, both beside each other if the rounds are like that. This is no run and not in the record. The pair keeps its times (`warmup`) and the page shows them. With llama.cpp the first load after its cache was emptied, or the first one beside another engine, took 4.8 to 5.2 s here, the next ones mostly 0.3 s. The cause was not looked into.
- After that warm-up each model answers one more question, from given passages, to see what it cites. It is no run and not in the record; the pair keeps it (`given`).
- `cold` is not offered, because it needs a restart. The files are read for their checksums before the first run, so every first answer is `warm`.
- llama.cpp gets `cache_prompt: false`, so a following answer reads the question again. If it reports a cached prompt, the measurement ends.
- `layers_on_gpu` comes from llama-server's own line "offloaded n/m layers to GPU". For MLX it is the default device MLX reports.
- Both models stay loaded if the memory both want for an answer (`backends.need`) fits the limit and the memory that is free now. Otherwise one is unloaded before the other is loaded. The result says which and why.
- The times are those of the engine process. The way through the app to the window is not in them.
- `app.commit` is null, because the app does not know its commit. Such a record is `incomplete` for anybody else; the two of one pair can still be compared with each other.
- The load of the Mac is read before and after a run. A short disturbance in the middle of a run is not seen.
- `peak_memory` is the footprint of the engine process. It holds the weights of an MLX model but not the file llama.cpp maps, so the page adds the size of that file.

## The way through the whole app

`.engineering/tests/trace.zsh` opens the real window several times with a real GGUF model and writes one record of this form (`record`): from Send in the
window to the text on the page, with the model loaded anew for every answer, as in a chat. Beside it, in the same file, are the start of the window and Stop.

- It works on a copy of the app with marks in it, so the missing times below are not needed. All times come from the one clock of macOS that every process shares.
- Stop is pressed 0.6 seconds after the first text of a long answer. Three times are written down: until the chat is free, until the engine has ended, and until everything started for the answer has ended.
- The summary of the answers always holds a middle value, because the form asks for it. If the verdict beside it is not `valid`, do not quote it; the script does not print it then.
- Start of the window and Stop follow the same rules for other load, memory, heat and power. A middle value is given only for five good runs that lie within 20 %.
- A first answer is called `cold` only if the Mac started less than 15 minutes ago and macOS says (`mincore`) that no page of the model file is in memory. The start of the window is never called cold, because the script runs with the same Python. The script restarts and empties nothing.
- The number of prompt tokens includes the app's own instructions. The window is not in front.

## Before an answer in a chat can become such a record

- `worker4.py` gives `tokens`, `speed`, `read` (tokens of the prompt, not a speed), `load` in tenths of a second and `cut`. Times of the
  first token, the first text and the end are missing.
- Its text goes to the page every 12 steps. After reasoning, the first text can be up to 11 steps late. That is part of the measurement, because the person waits for it too.
- `perf.measure()` reads processor, graphics, pressure, swap, heat and power. It does not read Low Power Mode, and its swap figure is in the unit of `sysctl`, 1,048,576 bytes.
- "GB" means 10⁹ bytes in `modelcheck.py`, `health.py` and the page, but 2³⁰ bytes in `models.py`, `doctor.py`,
  `llamacpp.py` and `resources.py`.
- For models from an own folder the registry holds no SHA-256.

# PerfLimiter as a companion

PerfLimiter is a separate app that can change how much memory macOS lets the GPU use. DENBOX AI can read that limit, so that
Preferences → Models can say which models fit. It is optional and off until you choose **Connect PerfLimiter** in Preferences →
Performance. Without it DENBOX plans with 80% of the Mac's memory, as before.

The other direction, the assistant in PerfLimiter that answers with a model of DENBOX, is described in docs/ASSISTANT_LINK.md. The two
permissions are separate: either one works without the other.

## What DENBOX does

- It runs one command with fixed words, `plctl gpu-memory now`: no shell, almost no environment, 5 seconds and 16 KB at most, never on
  the main thread. It is asked only while connected: about every 5 seconds while a page that shows the limit is open, and
  once when DENBOX starts a model.
- It never changes a setting, never runs another `plctl` command and never asks for administrator rights. To change the limit you
  open PerfLimiter yourself. Quitting DENBOX or choosing Disconnect changes nothing in PerfLimiter; a question still open is ended.
  `.engineering/tests/perflimiter.zsh` runs the real window with a made-up `plctl`, writes down every program the app starts and allows
  only ones that read. It also compares the power settings and the GPU memory limit of the Mac before and after.
- The answer is one whole number. PerfLimiter calls it MB; it is MiB (`GPUMemory.swift` divides by 1,048,576), so 38338 is 37.4 GB
  of a 48 GB Mac. Anything else (a unit, a decimal, less than 1 GB, more than this Mac's memory) is refused.
- A reading counts for 60 seconds. It is kept in memory only, never on disk.
- `tests/test_companion_review.py` follows a whole connection from outside: which programs start, that nothing is written and that no
  process of another app is ended.

## Which program is trusted

`/usr/local/bin/plctl`, then the copy inside `/Applications/PerfLimiter.app`. The file and every folder above it must belong to root or
to you, must not be a link and must not be writable by others (macOS lets administrators write to `/Applications`; that is accepted).
The signature must be intact and name `com.perflimiter.plctl`.

What this does not prove: PerfLimiter is signed ad hoc, without a developer certificate, and anybody can sign ad hoc with any name. The
signature shows that the file is complete, not who made it. The protection is that nobody else can write there.

## States

| State | Meaning | What DENBOX does |
|---|---|---|
| Connected | A good answer | Plans with it for 60 seconds, asks again while the page is open |
| Not found | No `plctl` in either place | Plans with 80% of memory; an open page looks again every 30 seconds and connects by itself |
| Too old | It answered with help text or an error: a version before `gpu-memory now` | the same |
| Not trusted | The checks above failed, or macOS refused to start it | the same; the program is not started |
| No answer | Nothing within 5 seconds; it is ended | the same; an open page tries again after 30 seconds |
| Answer not usable | Not one whole number in the possible range | the same |

## When the limit changes while DENBOX is open

Preferences → Models follows within about 5 seconds: every estimate and the best choice among the recommended models. The page is not drawn anew, so typed text, focus and opened estimates stay.

A program keeps the limit from its start. DENBOX therefore reads the limit once more when it starts a model process and compares:

- **The model kept ready for voice chat** is named if it began under another limit, with **Load it again**. The app refuses this while an answer
  is written, also if the page asks for it. Only this one process of DENBOX is ended and started; other AI apps are never touched.
- **An answer or an agent task** is never interrupted. The page says that it may keep the earlier limit, and the next one starts a new process.
  "May", because the reading belongs to the start of the task; its model can load a moment later, after waiting for another one.
- A process started while PerfLimiter was not connected is not mentioned: its limit was not read.
- A model that Ollama, LM Studio or the cloud loads is not mentioned either: the limit at the start of DENBOX's own process says nothing about it.

An engine that stays loaded between answers must call `link.born(kind, process)` where it is started, and be ended in `reheat()`.

## Proposal: a status report for programs

**Not implemented in PerfLimiter.** One number cannot say when it was read, in which unit, or whether limits are on. Reading the text of
`plctl status` is not an option: it is written for people and may change. The proposal is one read-only command:

    plctl report --json

- It prints one JSON object and ends with code 0. It changes nothing, starts no session and works without the helper; what only the
  helper knows is then `"available": false`.
- A `plctl` that does not know the word prints its help, as today, and also changes nothing.
- `version` goes up only when a key changes its meaning or goes away. New keys can come at any time; readers ignore them.
- `null` means "not known". A value is never estimated.

```json
{
  "schema": "perflimiter.report", "version": 1, "app": "2.6.0", "time": 1798009797.7,
  "units": {"memory": "MiB", "power": "W"},
  "gpu_memory": {"available": true, "new_process": 38338, "setting": 0, "default": 38338, "total": 49152, "in_use": 790},
  "limits": {"available": true, "state": "off", "verified": true, "cpu_percent": 100, "gpu_percent": 100, "gpu_cap": null}
}
```

| Key | Meaning |
|---|---|
| `time` | When the values were read, seconds since 1970 (UTC) |
| `gpu_memory.new_process` | What a program started now gets: the same number as `gpu-memory now` |
| `gpu_memory.setting` | `iogpu.wired_limit_mb`; 0: macOS decides |
| `gpu_memory.default` | What macOS allows by itself, `null` if it cannot be told while a limit is set |
| `limits.state` | `off`, `on`, or `held` (only fans or GPU memory are held) |
| `limits.verified` | The values were read back after they were applied |
| `limits.cpu_percent`, `gpu_percent` | What is applied now, not what was asked for |

The rules for a reader are in `report()` in `companion_perf.py`: it refuses another schema or version, another unit, a report older than 60
seconds or from the future, a total that is not this Mac's memory and sizes outside it. `fixtures/perflimiter/` holds examples that must be
accepted or refused, checked by `tests/test_companion.py`. **The app does not call this yet**; it will only once a released PerfLimiter has
the command, with `gpu-memory now` as the fallback for older ones.

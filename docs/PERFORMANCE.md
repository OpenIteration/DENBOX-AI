# Performance modes

**Balanced saves power by itself, always.** While this Mac is hot, or runs on battery at 20% or less, Balanced uses the settings of Battery
saver for each answer and says so, also when "Let DENBOX adapt" below is off. The released version does the same. Maximum
performance and Battery saver do not change by themselves unless you let DENBOX adapt. If you let it adapt and then keep your own mode,
Balanced stays exactly as chosen.

## Adapting to this Mac

Preferences → Performance → **Let DENBOX adapt**. Off until you choose it. The code is `Policy` in `perf.py`.

It decides two things, both inside DENBOX: whether Battery saver applies instead of the mode you chose, and whether scheduled tasks wait.
It never changes PerfLimiter, a power setting, fans, limits or another app; it never changes the model, shortens an answer, or stops one
that is being written. A question you ask is always answered.

| Reason | Begins | Ends after this long without it | Scheduled tasks |
|---|---|---|---|
| Hot | macOS says "serious" or worse | 5 minutes | wait |
| Memory short | macOS says "warning" or worse | 5 minutes | wait |
| Battery low | 20% or less, not plugged in | 1 minute of being plugged in, or 30% | wait |
| Low Power Mode | on in macOS | 1 minute | run |

- **No going back and forth.** A reason must last 30 seconds before it counts (the worst readings, and a battery at 5%, count at once). If one
  comes back within half an hour of the last return, the pause before the next return doubles, up to an hour.
- **Your choice wins.** Choosing a mode by hand, or **Keep my mode**, ends every adjustment at once and stays, also after a restart, until you
  choose **Let DENBOX adapt again**. Deep thinking that you asked for is kept in every mode.
- **You are told.** Every change appears as a notice with its reason and is listed on the page until DENBOX quits.
- **Missing readings** start nothing. An adjustment that is already on ends after 15 minutes without a reading, and the notice says why.
- **Sleep.** Time asleep was not observed, so it counts neither as hot nor as cool; after waking the 30 seconds or 5 minutes start again.
- **Scheduled tasks** that wait start when the reason has passed, or at once with Run now in Preferences → Schedule.

While it is on, DENBOX reads five values from macOS every 20 seconds. While it is off, nothing is read for it.

Tested with a made-up clock and made-up readings (`tests/test_policy.py`), not with real heat, load or a real empty battery.

# Benchmarks (M4 Max, 2026-12-14)

| Measure | Before (6d5374f) | After | Note |
|---|---|---|---|
| Page bundle built.html | 1,568,616 B | 1,589,095 B | +1.3 % for Diagnostics, Setup, Support, composer |
| Startup health check (`health.check`) | — | 8 ms median of 5 | synthetic folder without a chat database; checks run in parallel |
| QR verification per code shown | 0 (hash only) | 30 ms median of 5 | adds decode-back check |
| Diagnostics page first results | — | < 1 s in window test | |
| Verify Model Files | — | ~20 GB read, minutes | runs off the main thread with progress |

Not measured: cold start-to-window on a clean Mac (none available), and memory over long sessions. Model speed is unchanged (same Qwen4 path).

## 0.10.0 models on the bundled runtime (M4 Max 48 GB only; other Macs will be slower)
| Model | Download | Load | First token | Generation (≥ 218 tokens) | Peak memory | App estimate |
|---|---|---|---|---|---|---|
| Qwen3-VL-4B-Instruct-4bit (compact, text+pictures) | 3.1 GB, ~25 min at 1.6–2 MB/s | 1.7 s | 0.11 s | 162 tokens/s | 3.3 GB | 5.3 GB (conservative) |
| Qwen3-1.7B-4bit (small, text) | 0.98 GB, ~5 min | 1.0 s | 0.06 s | 326 tokens/s | 1.2 GB | 2.9 GB (conservative) |
The peak memory in this table is only what the model library (MLX) counts for one short answer, in units of 1,000,000,000 bytes. It is not the whole process: that took
3.8 GB of 2**30 bytes for a short question to Qwen3-VL-4B and up to 8.6 with a very long chat ("The whole process", below, 2026-12-23).

Packaged app: window and first health record 3 s after `open`. App 1.0 GB on disk; image 330 MB.

## 2026-12-15 · branch claude/sup-01 (development images, no model loaded)
Measured on an M4 Max, 48 GB, macOS 27.2.1; details and limits in `.engineering/coordination/SUP-01/PERF.md`.
- Packaged 0.10.8, window on screen after start: p50 0.55 s, p95 0.57 s (20 launches, not cold after a restart).
- Idle memory about 320 MB. Idle processor use 4.2 to 4.4% of one core on screen, above the 2% target (open).
- With 10,000 chats (staged copy): chat list loaded in 0.57 s, search at most 190 ms.
Earlier figures in this file were not rerun.

## 2026-12-15 · 0.11.0 (M4 Max, 48 GB; one Mac only)
| Measure | Result | How |
|---|---|---|
| Press a named control, step to receipt | see TEST_MATRIX `trials.py` | earlier run, not repeated |
| Press a place in the picture, whole step | median 1.27 s | `reach.py 10`, no waiting for the owner |
| Scroll, whole step | median 0.75 s | the same |
| Read the text in a window picture | median 0.14 s | the same |
| Stop key to DENBOX | 256 and 267 ms, including starting the program that sends the key | two measurements |
| Stop to the first refused step | 0.13 ms at most in 40 trials | `test_gate.py` |
| 24-minute video, Balanced, per question | 13 to 16 s | real models |
| 70-minute video, Thorough, per question | 236 to 255 s | real models |
| Agent tasks with the real model | 14 to 43 s, 1 to 9 steps | `stage.command away` |

Packaged 0.11.0, no model, 200 made-up chats: window p50 0.61 s, p95 0.62 s (20 starts); first start 2.8 s; app process 174 MB and 1.5% of one core when idle, the same as 0.10.13 (174 MB, 1.5%). WebKit helpers not measured. Data: `SUP-01/evidence/perf-package-0.11.0.json`.

## 2026-12-23 · memory of an answer, estimate and measurement (M4 Max, 48 GB)
Most memory the whole process took, through the app's own engine, each case once in a process of its own. GB are 2**30 bytes. A to V are models with made-up
weights and tokenizer in 4 bit: memory does not depend on what the weights say. A real MLX model is measured further down. The last rows are the real
Qwen3-0.6B-Q8_0 (GGUF). The same case can differ by up to 0.2 GB between two runs.

| Model | Tokens | Estimated | Measured | Reserve |
|---|---|---|---|---|
| A: 28 layers, 2048 wide, 0.90 GB | 648 | 2.79 | 1.88 | 0.92 |
| A: 28 layers, 2048 wide, 0.90 GB | 2,042 | 2.94 | 2.22 | 0.72 |
| A: 28 layers, 2048 wide, 0.90 GB | 4,082 | 3.16 | 2.40 | 0.76 |
| A: 28 layers, 2048 wide, 0.90 GB | 8,186 | 3.60 | 2.92 | 0.67 |
| A: 28 layers, 2048 wide, 0.90 GB | 16,432 | 4.48 | 3.77 | 0.71 |
| A: 28 layers, 2048 wide, 0.90 GB | 32,781 | 6.23 | 5.41 | 0.81 |
| B: 48 layers, 1024 wide, 0.36 GB | 648 | 2.26 | 1.14 | 1.12 |
| B: 48 layers, 1024 wide, 0.36 GB | 2,042 | 2.51 | 1.86 | 0.65 |
| B: 48 layers, 1024 wide, 0.36 GB | 4,082 | 2.89 | 2.27 | 0.62 |
| B: 48 layers, 1024 wide, 0.36 GB | 8,186 | 3.64 | 2.93 | 0.71 |
| B: 48 layers, 1024 wide, 0.36 GB | 16,432 | 5.15 | 4.33 | 0.81 |
| B: 48 layers, 1024 wide, 0.36 GB | 32,781 | 8.14 | 7.43 | 0.71 |
| C: 8 layers, 4096 wide, 1.13 GB | 648 | 3.00 | 1.79 | 1.21 |
| C: 8 layers, 4096 wide, 1.13 GB | 2,042 | 3.04 | 2.26 | 0.78 |
| C: 8 layers, 4096 wide, 1.13 GB | 4,082 | 3.10 | 2.30 | 0.80 |
| C: 8 layers, 4096 wide, 1.13 GB | 8,186 | 3.23 | 2.45 | 0.77 |
| C: 8 layers, 4096 wide, 1.13 GB | 16,432 | 3.48 | 2.63 | 0.85 |
| C: 8 layers, 4096 wide, 1.13 GB | 32,781 | 3.98 | 3.22 | 0.76 |
| V: 16 layers, 2560 wide, sees, 1.82 GB | 649 | 3.76 | 2.83 | 0.93 |
| V: 16 layers, 2560 wide, sees, 1.82 GB | 2,043 | 3.84 | 3.19 | 0.66 |
| V: 16 layers, 2560 wide, sees, 1.82 GB | 4,083 | 3.97 | 3.27 | 0.70 |
| V: 16 layers, 2560 wide, sees, 1.82 GB | 8,187 | 4.22 | 3.61 | 0.61 |
| V: 16 layers, 2560 wide, sees, 1.82 GB | 16,433 | 4.72 | 4.03 | 0.69 |
| V: 16 layers, 2560 wide, sees, 1.82 GB | 32,782 | 5.72 | 5.05 | 0.67 |
| V: 16 layers, 2560 wide, sees, 1.82 GB, 1 pictures | 8,155 | 5.34 | 3.71 | 1.64 |
| V: 16 layers, 2560 wide, sees, 1.82 GB, 4 pictures | 8,163 | 8.72 | 4.00 | 4.72 |
| V: 16 layers, 2560 wide, sees, 1.82 GB, 1 pictures | 32,789 | 6.85 | 5.23 | 1.62 |
| V: 16 layers, 2560 wide, sees, 1.82 GB, agent | 8,015 | 4.21 | 3.49 | 0.72 |
| V: 16 layers, 2560 wide, sees, 1.82 GB, agent | 32,591 | 5.71 | 5.09 | 0.62 |
| Qwen3-0.6B-Q8_0 (real, GGUF) | 4,096 | 2.62 | 1.33 | 1.30 |
| Qwen3-0.6B-Q8_0 (real, GGUF) | 8,192 | 3.06 | 1.77 | 1.29 |
| Qwen3-0.6B-Q8_0 (real, GGUF) | 16,384 | 3.93 | 2.66 | 1.27 |
| Qwen3-0.6B-Q8_0 (real, GGUF) | 32,768 | 5.68 | 4.45 | 1.24 |

**The steps of the memory button, with one real small model** (Qwen3-0.6B Q8_0, 0.60 GB; for MLX the same weights under the names MLX uses). Real worker, one
answer at a time, load of the Mac read before, during and after each run. "Chat": eight long exchanges, 5,445 tokens. "Full": a file that fills the step as well. Highest value
of the undisturbed runs, their number in brackets. 10 of 44 runs were disturbed by other programs; they are marked in the raw data and not used here. A first pass of 16 GGUF
runs is not used either: the tool took the app's own engine for another program.

| Engine | Step | The app says | Chat | Full | Tokens read, full |
|---|---|---|---|---|---|
| MLX | 4,096 | 3.30 | 2.95 (2) | 3.04 (1) | 2,999 |
| MLX | 8,192 | 4.17 | 3.63 (1) | 3.66 (2) | 5,866 |
| MLX | 16,384 | 5.92 | 3.63 (1) | 5.10 (2) | 12,928 |
| MLX | 32,768 | 9.43 | 3.64 (2) | 8.32 (2) | 28,382 |
| MLX | no limit | 11.18 | 3.65 (2) | 8.30 (2) | 28,382 |
| GGUF | 4,096 | 2.62 | 1.30 (2) | 1.30 (3) | 2,999 |
| GGUF | 8,192 | 3.06 | only disturbed runs | 1.74 (3) | 5,866 |
| GGUF | 16,384 | 3.94 | 2.62 (2) | 2.63 (2) | 12,928 |
| GGUF | no limit (32,768) | 5.68 | 4.37 (3) | 4.42 (2) | 28,382 |

Always below what the button says. The step matters at once for GGUF, which reserves its whole context; for MLX when the conversation really gets that long. The amount for GGUF contains the model file, which macOS does not count
to the process. "No limit" for MLX leaves room for long thinking (Deep), which these answers did not use. Raw data: `evidence/memory-merge/` of the run.

**The whole process with the recommended picture model, for real** (Qwen3-VL-4B-Instruct-4bit at commit 2fd8dac, 2.90 GB; mlx 0.32.5, mlx-vlm 0.8.1; macOS 27.3).
The app's own worker, each run a process of its own. Its memory was read every 20 ms from outside, the way macOS counts it for the process, not the way the model
library counts its own part. Two rounds. "The app says" is what the check before an answer asks for: before the model was tested on this Mac, and after. Measured: the
highest value of both rounds. Full: a file fills the step. Times and speed are from round 2, in which no other heavy program ran; all pictures are made up.

| Case | Tokens, read and written | The app says | Measured | First word | Tokens/s | Processor time, of the time of the run |
|---|---|---|---|---|---|---|
| a short question | 137 | 6.21 / 6.67 | 3.75 | 0.2 s | 186 | 1.6 of 1.4 s |
| a chat with eight long exchanges | 5,768 | 7.64 / 8.10 | 4.94 | 3.8 s | 125 | 3.3 of 7.6 s |
| a long answer | 3,212 | 6.21 / 6.67 | 4.05 | 0.1 s | 149 | 13.9 of 22.1 s |
| one picture, 448 × 448 | 420 | 7.41 / 7.87 | 4.12 | 0.3 s | 167 | 1.9 of 2.0 s |
| one picture, 3000 × 2000 | 943 | 7.41 / 7.87 | 4.54 | 0.7 s | 159 | 2.2 of 2.8 s |
| one picture, 2400 × 2400 | 1,279 | 7.41 / 7.87 | 4.43 | 1.1 s | 154 | 2.2 of 3.1 s |
| four pictures, 2400 × 2400 | 4,341 | 11.02 / 11.48 | 5.20 | 4.6 s | 136 | 3.0 of 6.5 s |
| a sheet of video stills, 1536 × 1536 | 2,585 | 9.82 / 10.28 | 4.71 | 2.7 s | 145 | 2.5 of 4.9 s |
| 4,096, full | 3,299 | 5.44 / 5.90 | 4.46 | 2.0 s | 140 | 2.9 of 5.4 s |
| 8,192, full | 6,092 | 6.00 / 6.46 | 4.99 | 4.0 s | 125 | 2.7 of 7.2 s |
| 16,384, full | 13,093 | 7.13 / 7.59 | 5.96 | 11.1 s | 93 | 3.5 of 14.2 s |
| 32,768, full | 31,450 | 9.38 / 9.84 | 8.45 | 37.1 s | 59 | 33.6 of 90.2 s |
| no limit, full | 31,450 | 10.50 / 10.96 | 8.02 | 36.9 s | 60 | 27.6 of 89.6 s |
| 4,096, full, one picture (one round) | 3,149 | 6.64 / 7.10 | 4.75 | 2.4 s | 136 | 2.7 of 7.2 s |
| 8,192, full, one picture (one round) | 8,194 | 7.21 / 7.66 | 5.15 | 4.7 s | 114 | 13.0 of 31.6 s |
| 16,384, full, one picture | 13,185 | 8.33 / 8.79 | 6.47 | 12.3 s | 93 | 4.6 of 31.5 s |
| 32,768, full, one picture | 28,512 | 10.58 / 11.04 | 8.17 | 38.7 s | 64 | 6.6 of 75.8 s |
| no limit, full, one picture | 28,512 | 11.71 / 12.16 | 8.23 | 37.2 s | 64 | 8.1 of 75.0 s |
| no limit, full, four pictures | 31,499 | 15.31 / 15.77 | 8.64 | 44.3 s | 58 | 36.3 of 99.0 s |
| the five tests after a download | | 6.64 / 7.10 | 4.47 | | | 2.6 of 4.4 s |
| a long agent task, up to 26,368 tokens, with its cache | | 9.37 / 9.83 | 7.74 | | | 6.5 of 38.8 s |

- **The figure was enough in every run.** The closest had 0.93 GB in reserve. The 7.2 GB named at the first start, for 8,192 tokens and one picture, stand against 5.2 measured.
- **Pictures are counted far too carefully for this model:** 1.2 GB for each, while all pictures together took about 0.5 GB more than text, because they are looked at
  one after the other. So the app can refuse an answer with pictures that would fit. Not changed: this is one model on one Mac.
- **Besides weights and conversation** the process took 0.7 to 1.3 GB with text and up to 1.8 GB with pictures. The estimate has 1.98 GB for this, before pictures.
- **Why the app says 0.46 GB more after its test:** the peak of the picture test then counts as the size of the model, and a picture is added once more. Too much, never too little.
- **Not explained:** 32,768 tokens took 8.45 GB in one round and 8.03 in the other, with the same text and an answer of the same length; "no limit, four pictures" 8.28 and
  8.64. All other cases differed by less than 0.1 GB.
- A long text is slow to begin: 37 seconds to the first word at 28,000 tokens, on this fast Mac.
- One Mac with 48 GB. No Mac with 8 or 16 GB was tried, so whether an answer there stays free of swapping is not known.

**Where the memory goes.** Weights: as large as the file. Conversation: as the formula says, in 16 bit. Reading the prompt in steps of 2,048 tokens: 0.2 to
0.8 GB, hardly depending on the model (taken as measured; its parts were not separated further). The program with tokenizer and picture reader: 0.3 to
0.6 GB. Before this change also up to 5.6 GB that MLX held back: a growing conversation is copied, and MLX keeps the old copy for later use. For A with
32,768 tokens the process took 8.2 GB, 4.9 of them in use. `mlxengine.KEEP` now limits that to 128 MB. Speed with that limit: 272 and 295 tokens/s against
280 and 290 without one (shape B, 2,048 tokens); with nothing held back it was 195 to 199.

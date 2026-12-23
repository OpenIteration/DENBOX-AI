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
weights and tokenizer in 4 bit: memory does not depend on what the weights say, but no real MLX model was measured here. The last rows are the real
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

**Where the memory goes.** Weights: as large as the file. Conversation: as the formula says, in 16 bit. Reading the prompt in steps of 2,048 tokens: 0.2 to
0.8 GB, hardly depending on the model (taken as measured; its parts were not separated further). The program with tokenizer and picture reader: 0.3 to
0.6 GB. Before this change also up to 5.6 GB that MLX held back: a growing conversation is copied, and MLX keeps the old copy for later use. For A with
32,768 tokens the process took 8.2 GB, 4.9 of them in use. `mlxengine.KEEP` now limits that to 128 MB. Speed with that limit: 272 and 295 tokens/s against
280 and 290 without one (shape B, 2,048 tokens); with nothing held back it was 195 to 199.

# The way to the first answer: what other local AI apps document, and three improvements for DENBOX AI

Read on 23 December 2026: eight pages that the makers publish themselves. No app was installed or tried, so this says what is documented,
not how it feels or how well it works. The pages were read through a tool that summarises them; check a detail at its source before you
build on it. Four pages show no date of their own. For them only the day of reading is known, and they can change at any time.

## Sources

| | Page | Date on the page |
|---|---|---|
| A | Ollama, quickstart: https://docs.ollama.com/quickstart | none |
| B | Ollama, releases: https://github.com/ollama/ollama/releases | 0.40.20 of 28 November to 0.40.25 of 19 December |
| C | LM Studio, getting started: https://lmstudio.ai/docs/app/basics | none |
| D | LM Studio, system requirements: https://lmstudio.ai/docs/app/system-requirements | none |
| E | LM Studio, changelog: https://lmstudio.ai/changelog | 1.2.6 of 9 December to 1.2.8 of 22 December 2026 |
| F | Jan, quickstart: https://docs.jan.ai/desktop/quickstart | none, except the year 2026 |
| G | Jan, releases: https://github.com/janhq/jan/releases | 0.8.5 of 8 October to 0.8.8 of 28 October |
| H | AnythingLLM, built-in models: https://docs.anythingllm.com/setup/llm-configuration/local/built-in | names version 1.21.0 and the year 2026, no day |

## The way to the first answer

| App | Documented steps | First model | What is said about memory |
|---|---|---|---|
| Ollama (A) | Install, follow the setup, start one named model, type | One fixed suggestion, a download of about 7.2 GB | 8 GB free for that model; a longer context needs more |
| LM Studio (C, D) | Install, choose in Discover, open the chat, load the model, type | A list chosen by the maker, and a search | 16 GB or more advised on a Mac; smaller models and a modest context with 8 GB |
| Jan (F, G) | Install, open, wait, type | The default model is fetched by itself at the first start. Since 0.8.5 a guided setup leads through engine, first model and consent | The model page shows whether a model fits this computer |
| AnythingLLM (H) | Choose a model at the first start, watch the download in the window, type | A choice in the setup | The context starts at 16,384 tokens; no figure for each model |

## Which models they support

| App | Formats named on these pages | Newest families named there |
|---|---|---|
| Ollama (B) | Its own library; an MLX engine for some models on Apple silicon | Qwen4, DeepSeek V4.1 Flash, Mistral 5, Molmo 3 |
| LM Studio (E) | GGUF and MLX | Muse Glimmer 1.5, DeepSeek V4.1, Mistral 5, Qwen4 |
| Jan (F, G) | llama.cpp models, and an MLX server on the Mac | Its own Jan models, Qwen3.8 |
| AnythingLLM (H) | GGUF, from Hugging Face, a second source or a file of one's own | none named |

Ollama and LM Studio list support for new model families several times in December alone. A list of supported models is therefore out of
date within weeks. What lasts is a statement about a certain model that was tried with a certain version.

## Three improvements for DENBOX AI

“Today” is the state on the day of reading. The first one was built the same day: two presses, measured in the same way (docs/ONBOARDING.md). The
second is open: 0 of 3, which the first screen now says. The third is open too.

`python tests/onboarding_facts.py` prints the numbers under "Today" again.

### 1. From the finished download straight to the question

- **Today:** four presses from Get started to the first question: Download and set up, Use this model, close Preferences, Send. When the
  model is ready, nothing says so outside Preferences. During the download the app says that you can keep chatting, although there is no
  model yet that could answer. Measured with the app's own page and a made-up model; the wait for the download is not part of it.
- **Seen elsewhere:** in Jan's quickstart, typing is the next step after the wait (F).
- **Goal:** two presses, Download and set up, then Send. If no model is chosen, the one that was downloaded from Get started is used once
  its test answer has passed, and the chat opens. A choice that was made is never replaced. The notice says that the chat works as soon
  as the model is ready.
- **Gap it closes:** the first start works, but its last part is left to the person, and there is no help while no model is there.

### 2. A passed test for every model that is recommended

- **Today:** 1 of the 3 recommended models has results in `tested.json`: Qwen3-VL-4B passed text, a picture, data and tools, and failed the test for tasks in Mac apps (2026-12-23). All results are from one Mac with 48 GB.
- **Seen elsewhere:** a named first model (A) and advice for each memory size (A, D).
- **Goal:** 3 of 3 with a passed `text-1` for the engine that is shipped, renewed with each engine update. The 4B model reads pictures too
  and needs a test with a picture. Next, one result on a Mac with 8 or 16 GB, because the smallest model is recommended for those.
- **Gap it closes:** the model hub recommends by rule and estimate only (docs/MODEL_COMPATIBILITY.md, "What was really tested").

### 3. A first start that can be measured

- **Today:** `shared/perf` records three kinds of run: cold, warm and kept. All begin with a model that is installed and tested. How long a
  new person waits cannot be recorded, on the Mac or on Windows.
- **Seen elsewhere:** none of the eight pages gives a time. The size of the download is named for one model (A).
- **Goal:** a fourth kind, `first`, with four times that add up: download (with its bytes, so that the line speed can be taken out), check of
  the files, test answer, first text. At least three runs on one Mac, and the same record from Windows. A target follows from the first
  numbers; there is no basis for one today.
- **Gap it closes:** the start with a real 3 GB download has a test (`stage.command fresh`), but it keeps no times.

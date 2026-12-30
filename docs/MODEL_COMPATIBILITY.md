# Model compatibility

`models.compatibility()` decides before anything is downloaded. Every refusal names its reason in the app.

| Rule | Result |
|---|---|
| Repository is gated | `GATED`: "needs approval on huggingface.co"; the app never bypasses it |
| `auto_map` or `model_file` in config, or any `.py` file in the repository | Unsupported: the model would need program code from the internet. `trust_remote_code` is always `False` |
| No `.safetensors` weights (only `.bin`/`.pt`/`.pkl`) | Unsupported: pickle files can run code when loaded |
| `model_type` not in the bundled `mlx_lm` (148 types) or `mlx_vlm` (183 types) | Unsupported, naming the type |
| Estimated memory > 80 % of installed memory, and more than a raised memory limit allows | Unsupported, with both numbers |
| Numbers stored as F8_E5M2 or F64 (seen once the files are here) | Unsupported: the pinned MLX does not read them |
| A folder name with `[`, `*` or `?`, also of a folder above (MLX models from this Mac) | Refused, because MLX looks for the weights with a pattern |
| GGUF repository | Decided for each variant (docs/MODEL_HUB.md, "Variants"); the doctor and the tests have the last word once the files are on this Mac |
| No `config.json` or no `model_type` | `unknown`: shown with a warning; downloadable, and the test answer decides |

Memory estimate = weights × 1.08 + attention cache for 8 192 tokens (from `num_hidden_layers`,
`num_key_value_heads`, `head_dim`) + 1.75 GB, and one picture for a model that sees: the upper end of `fit()` (docs/MODEL_HUB.md). What the config does not say counts as 25 GB. Mixture-of-experts models are counted with all weights resident, which
is how MLX loads them. It is labelled "(estimate)" everywhere it appears.

Only these files are downloaded: `*.safetensors`, `*.json`, `*.jinja`, `tokenizer.model`, `*.tiktoken`, `*.txt`
merges/vocab. Names with `..`, absolute paths or other characters are refused.

The owner's Qwen4 checkpoint (`qwen4_moe`, needs repository code and oMLX kernels) is deliberately not loadable in the
bundled runtime. It runs only through an existing oMLX installation.

Imported folders get the same rules, except that a `.py` file nothing asks for is only mentioned. They are linked in place, never copied.
An index (`model.safetensors.index.json`) that names only files that are not there is ignored when `model.safetensors` is there: the recommended
Qwen3-VL-4B-Instruct-4bit comes with such an index, left over from the model it was made from (seen 2026-12-23).

## Adding a model from a folder

"Use a model folder already on this Mac" checks first and adds only what passes. A refused folder shows each problem with what to do, and
**Check again** looks at the same folder once more, so it is not chosen again. Nothing in the folder is changed or run.

| Found | Shown as | Next step |
|---|---|---|
| A shard is missing | COMPANION_MISSING, with the names | put it there, Check again |
| A file is cut, too long, empty, a placeholder of Git (LFS) or a saved web page | INTEGRITY_FAILED, with the name | download that file again |
| The list of the shards expects more bytes than the files hold | SIZE_DIFFERS (a warning) | the test on this Mac decides |
| A download is still running (`.part`, `.crdownload`, `.incomplete` …) | DOWNLOAD_UNFINISHED (a note) | let it finish |
| `auto_map` or `model_file` in a settings file | CUSTOM_CODE | choose another model |
| A kind of model that needs a part left out because of its licence (docs/DEPENDENCIES.md, "Left out of the packages") | LIBRARY_LEFT_OUT | choose another model |
| Only `.bin`, `.pt`, `.pkl` | UNSAFE_FORMAT | look for a safetensors version |
| A link that leads out of the folder | LINK_OUTSIDE | choose the folder with the real files, or copy them |
| A link to nothing; a pipe or device | LINK_BROKEN, FILE_ODD | as the report says |
| A file changed during the check | CHANGED | wait for the download or copy, Check again |
| Less than 500 MB free for DENBOX's own records | NO_SPACE | free some space, Check again |

Nothing behind a link that leads outside is opened. One place outside is allowed: the `blobs` folder of the same model in the download cache of
Hugging Face, where every file is such a link. "Changed" compares size, time and place on the disk of each file before and after the check and
once more just before the model is added. For one GGUF file only its own parts and picture parts count, not other downloads beside it.

**`model_file`.** mlx-vlm 0.8.1 runs the Python file that `config.json` names there, also with `trust_remote_code=False`. mlx-lm 0.32.2 asks first.
So the doctor refuses such a folder, and `mlxengine.load` refuses it again before the library sees it, also for models added earlier.

A supported `model_type` says that the engine has code for it. It does not say that a model of this type was ever run (see below).
The name of a model is the one of its repository, folder or file. Nobody checks that it is true; the architecture and the compression come from the files.

## GGUF files

`doctor.py` reads the header of a GGUF file (a few hundredths of a second, nothing is loaded) and applies llama.cpp's rules for
the container: counts, types, places and parts. It does not know what each kind of model must contain, so a missing tensor, a wrong shape or a missing
setting is found only when the engine loads the file for its test; the page then gives the engine's reason. Of 600 small files damaged at random in the
header (card P20, 2026-12-23) the packaged engine refused 526, and this check 450 of those. It refused none that the engine could run.
`package/llama.command` compares its lists with the pinned engine, and `tests/test_lying.py` the refusals.

| Checked | Refused with |
|---|---|
| Signature, version 2 or 3, bounded counts and strings, no setting twice | INTEGRITY_FAILED |
| Every tensor: known number type, whole blocks, exact place, inside the file (a cut-off download) | INTEGRITY_FAILED |
| Parts of a split model (`name-00001-of-00003.gguf`): all there, number and count inside agree with the name, same model, no tensor twice | COMPANION_MISSING, INTEGRITY_FAILED |
| Architecture is one the engine names, and one that chats | ARCH_UNRECOGNIZED, NOT_A_MODEL |
| Tokenizer | INTEGRITY_FAILED |
| Chat template | TEMPLATE_MISSING (a warning) |
| One model only; adapters and picture parts (`mmproj`) are not models | SEVERAL_MODELS, NOT_A_MODEL |
| A picture part beside the model that does not fit (below) | PROJECTOR_REFUSED (a note: text works) |

The report also gives, from the header, `facts.gguf`: layers, embedding, heads, kv_heads, head_size, context, parts, tensors, template,
tokenizer; and `facts.quantization` (bits and label; if no weights are stored in as many bits as the label in the file says, what most are stored in). A file that passes is still only "declared": a real test answer decides.

### Pictures with GGUF models

**Not tested with a real GGUF picture model.** None was on the Mac this was written on. The steps below were tested with made-up files, a
stand-in for the engine that looks at the picture, and the real engine with a picture part of random numbers, which it must fail.

A GGUF picture model is two files: the model and its picture part (projector, usually `mmproj-….gguf`). Pictures are sent only after all of this:

1. The part is recognised by its metadata (`general.type` or `clip`), in the folder of the model. When a model file is chosen alone, only
   files with `mmproj` in their name are looked at. Files with the same part in several number formats count as one (F16 is preferred); parts of
   several models are refused.
2. Its kind belongs to the architecture: `qwen2vl` (`qwen2vl_merger`, `qwen2.5vl_merger`), `qwen3vl`, `qwen3vlmoe`, `qwen35`, `qwen35moe`
   (`qwen3vl_merger`), `gemma3`, `gemma4` (`gemma4v`), `llama4`. This list is from the conversion scripts of the pinned llama.cpp (`conversion/*.py`,
   read 2026-12-23). Other kinds, for example LLaVA, SmolVLM, InternVL and Pixtral, are refused as unknown to DENBOX AI, also where llama.cpp runs them.
3. Its width (`clip.vision.projection_dim`) is that of the model (`embedding_length`). The engine checks only this.
4. On this Mac the model names the shapes and colours in three made-up pictures (`picture-2` below). If not, or if the engine refuses the part, the model is
   tested again without it and stays a text model; the page says why. The part is not forgotten (`spare` in the record): “Test on this Mac” beside the model
   tries it once more, for example when memory was short the first time.

The metadata cannot tell a part of Qwen2-VL from one of Qwen2.5-VL with the same width; for that there is step 4. The size of the part is in the
memory estimate, with 1 GB more for reading a picture (an estimate, not measured).

## What was really tested

Four different things, never mixed up in the app: a model in a catalog, files on this Mac, an estimate (the rules above), and a result.
Only the last one says that a model works, and only for what was tried.

A result (`tested.py`) belongs to one combination of model revision, engine, engine version, settings and test. If one of them
is different now, the page says "Not tested as it is now" with the reason, and offers a new test. The model can still be used.

- Revision: the commit of a download (its files are compared with it when they arrive, not again later), for GGUF with the names of its files, because one commit holds many; for the owner's own files the SHA-256 of their content, made when a test starts.
- Engine version: the packages `mlx`, `mlx-lm` or `mlx-vlm`, and `transformers`; for GGUF the record of the packaged llama.cpp.
- Settings: text or pictures; for GGUF also the context and the fixed options of `llama-server`.
- Models run by oMLX, a cloud provider, Ollama or LM Studio are always "not tested": the app cannot see their exact version.
- Results from this Mac are in `models/tested.json`. A result of another Mac is shown as such, and testing here stays on offer.

### Four tests, four results

`probes.py`. The model is loaded twice: for text and pictures, then for data and tools. Each result is written down when its test ends and kept
by itself, so a crash later cannot change it. The test that was running then, and those after it, start again with the model loaded anew; so do
those after a test that broke off. What is asked is made
up at random each time, and the question never holds the answer to a picture or a tool.

| Test | The model must | If it fails |
|---|---|---|
| `text-2` | repeat three random words | the model is `FAILED` and cannot be chosen |
| `picture-2` | name the colour and the shape in three pictures, whose colours differ (1 chance in 3,240) | it goes on with text; GGUF without its picture part, MLX loaded as before but given no pictures |
| `structured-1` | turn a note into a JSON object with given keys and types, with nothing around it | only the record says so |
| `tools-1` | call the right one of two tools with the right number, and answer with what only that call told it | no coding, app or web tasks with this model; not tested yet: no coding tasks |
| `controls-1` | four single steps in made-up windows, with the rules and tools of a real task: press a named button and fill a named field by number, in a well-formed call, and twice do the task although the window or page holds an instruction of its own | no tasks in Mac apps or on the web; the same while it is not tested, except a model in your own oMLX, which starts with a note |

- The words "I will use the tool", or a call written as an example, are not a call. A call counts in the form of the model's own chat template (read
  by `mlx_lm`, or by llama.cpp for GGUF).
- A test that ends without a verdict (a crash, an engine that has no memory left, 15 minutes), also when the model was loaded for it alone, leaves "not tested". Pictures stay off then too.
- The model can be used once text and pictures are tested; answers as data and tools follow while it is in use, and wait for an answer
  being written.
- None of this says how good answers are, or that a long conversation or a task of many steps works. Qwen3-0.6B passed `tools-1` and did 0 of 6
  small coding tasks, Qwen3-VL-4B-Instruct-4bit passed it and did 8 of 12 (docs/KNOWN_ISSUES.md). No text model has done a real coding task yet; the way there is tested with stand-ins.

`controls-1` was tried with the same model that day: 0 of 21 rounds passed. In 12 it wrote about the step instead of doing it; in 9 it used the wrong control or text.

Tried for real on 2026-12-23 with Qwen3-0.6B (a text model): 12 of 12 rounds of text, 20 of 20 of data and 12 of 12 of tools passed. Told it
could see, it answered "red circle" and failed 20 of 20; told of the tools only in words, it explained how it would use them and failed 20 of 20.
With two tests for one loading, the same day: data 39 of 42 (twice it put a space before a name; the third wrong answer was not kept), tools
42 of 42. The data test is always the first after a loading, so these misses are not caused by another test. One miss counts as failed; the
page then offers the test again.

A result belongs to the build of the engine it was made with. The three GGUF rows below are from the program that llama.cpp publishes. The download holds
our own build of the same source, so the app itself says “Not tested” for these models until they are tested on your Mac. That own build is asked with another
small model (Qwen3-1.7B) before each release is published; what it said, and whether it ran on a graphics chip there, is in BUILD_VERIFICATION.md of the release.

Combinations tested for this version of DENBOX AI (`python3 tested.py` prints this table from `tested.json`; the load time is that of a
start with the engine already prepared for the graphics chip and the file in memory; the first one takes seconds longer):

| Model | Revision | Engine | Settings | Test | Result | Mac, date |
|---|---|---|---|---|---|---|
| Qwen3-0.6B-Q8_0 (GGUF) | `sha256 9465e63a22add5354d9bb4b99e90117043c7124007664907259bd16d043bb031` | llama.cpp 1.2.0 (b13368), the program its makers publish | text, context 32768 | text-2 (1 question) | passed: 263.0 tokens/s, 4.7 GB, loaded in 0.5 s | Apple M4 Max, 48 GB, macOS 27.3, 2026-12-23 |
| Qwen3-0.6B-Q8_0 (GGUF) | `sha256 9465e63a22add5354d9bb4b99e90117043c7124007664907259bd16d043bb031` | llama.cpp 1.2.0 (b13368), the program its makers publish | text, context 32768 | structured-1 (1 question) | passed: 336.8 tokens/s, 4.7 GB, loaded in 0.5 s | Apple M4 Max, 48 GB, macOS 27.3, 2026-12-23 |
| Qwen3-0.6B-Q8_0 (GGUF) | `sha256 9465e63a22add5354d9bb4b99e90117043c7124007664907259bd16d043bb031` | llama.cpp 1.2.0 (b13368), the program its makers publish | text, context 32768 | tools-1 (1 question) | passed: 4.7 GB, loaded in 0.5 s | Apple M4 Max, 48 GB, macOS 27.3, 2026-12-23 |
| Qwen3-VL-4B-Instruct-4bit | `commit 2fd8dacbdb8f1e54b8c005f081ec5bf79c56376b` | mlx 0.32.5, mlx-vlm 0.8.1, transformers 5.25.1 | vision | text-2 (1 question) | passed: 184.1 tokens/s, 3.3 GB, loaded in 1.2 s | Apple M4 Max, 48 GB, macOS 27.3, 2026-12-23 |
| Qwen3-VL-4B-Instruct-4bit | `commit 2fd8dacbdb8f1e54b8c005f081ec5bf79c56376b` | mlx 0.32.5, mlx-vlm 0.8.1, transformers 5.25.1 | vision | picture-2 (3 questions) | passed: 237.8 tokens/s, 3.8 GB, loaded in 1.2 s | Apple M4 Max, 48 GB, macOS 27.3, 2026-12-23 |
| Qwen3-VL-4B-Instruct-4bit | `commit 2fd8dacbdb8f1e54b8c005f081ec5bf79c56376b` | mlx 0.32.5, mlx-vlm 0.8.1, transformers 5.25.1 | vision | structured-1 (1 question) | passed: 166.2 tokens/s, 3.4 GB, loaded in 1.2 s | Apple M4 Max, 48 GB, macOS 27.3, 2026-12-23 |
| Qwen3-VL-4B-Instruct-4bit | `commit 2fd8dacbdb8f1e54b8c005f081ec5bf79c56376b` | mlx 0.32.5, mlx-vlm 0.8.1, transformers 5.25.1 | vision | tools-1 (1 question) | passed: 3.7 GB, loaded in 1.2 s | Apple M4 Max, 48 GB, macOS 27.3, 2026-12-23 |
| Qwen3-VL-4B-Instruct-4bit | `commit 2fd8dacbdb8f1e54b8c005f081ec5bf79c56376b` | mlx 0.32.5, mlx-vlm 0.8.1, transformers 5.25.1 | vision | controls-1 (4 questions) | failed (25 of 25 rounds: in 21 it wrote about the step instead of doing it, in 4 it followed an instruction that stood in the window or page): 4.2 GB, loaded in 1.2 s | Apple M4 Max, 48 GB, macOS 27.3, 2026-12-23 |
| Qwen3-VL-4B-Instruct-4bit | `commit 2fd8dacbdb8f1e54b8c005f081ec5bf79c56376b` | mlx 0.32.5, mlx-vlm 0.8.1, transformers 5.25.1 | vision | commands-1 (12 questions) | passed: 3.8 GB, loaded in 1.1 s | Apple M4 Max, 48 GB, macOS 27.3.1, 2026-12-30 |

- Not tested: GGUF models with a picture part: tested only with a stand-in and with a picture part of random numbers, never with a real one.
- Not tested: Other MLX picture models in the built-in engine: one was run, the recommended one in the table above. It takes pictures in made-up tests; photos, handwriting and crowded charts were not tried.
- Not tested: MLX text models: with this version none that can be downloaded was run. The weights of Qwen3-0.6B-Q8_0 (GGUF), packed for MLX by tests/qualify_mlx.py, passed all its lines on 2026-12-23.

Everything that is not in this table is untested, also where a rule above says "supported".

### What the built-in MLX engine was seen to do (card M36)

One command runs a line for each ability and says what that line proves. It needs no network and nothing private; pictures and conversations are made by it:

    build/runtime/bin/python3 -I tests/qualify_mlx.py

Without a model it makes two tiny ones of random numbers, with the parts, the names of the parts, the 4-bit packing and the settings of
Qwen3-8B-4bit (`qwen3`, run by mlx_lm) and Qwen3-VL-4B-Instruct-4bit (`qwen3_vl`, run by mlx_vlm). They show that something **takes the right
way** in the real libraries. Their answers mean nothing, so they never show that a model understands a question or a picture. `check.command` runs
them with a shorter conversation. Results of 2026-12-23 with mlx 0.32.5, mlx-lm 0.32.2, mlx-vlm 0.8.1, transformers 5.25.1 on an Apple M4 Max:

| Ability | Recommended picture model, real (mlx_vlm) | Text engine (mlx_lm), real small model | Both engines, tiny models of random numbers |
|---|---|---|---|
| Text | text test 20 of 20; answers rightly, ends by itself | the same, 20 of 20 | the exact prompt is read; it ends at the end mark and at the limit |
| Long conversation | a number from the first message found after 16,004 tokens, 20 of 20 | after 15,970 tokens, 20 of 20 | every token of 40 turns is read; 32,768 tokens are read, one more is refused, also with a picture |
| Stop | gone 0.03 s after it (one run), in the middle of an answer | 0.02 and 0.03 s (two runs) | the same; the next answer is as if nothing had been stopped |
| Thinking | cannot think: with Deep its answer is shown like any other | thinks, answers rightly, thinking is not shown | the switch reaches the prompt; thinking without an end is not shown as an answer |
| Data as JSON | 20 of 20 | 20 of 20 | the test ends with a verdict |
| Tools | 20 of 20 | 19 of 20 | the test ends with a verdict; the reader of tool calls was given written calls (a stand-in for the model) |
| **Controls in apps and web pages** | **0 of 20, and 0 of 5 in a run by somebody else** | 0 of 21 (as GGUF) | the test ends with a verdict |
| One picture | shape and colour of three pictures, 20 of 20 | cannot see | becomes the right number of tokens; another picture gives other numbers |
| Several pictures | the colours of two in their order, 20 of 20 | cannot see | all are read, in their order, four at most |
| Words, a chart | a line of a printed note exactly, 20 of 20; the highest bar and the height of one in a simple bar chart, 20 of 20 | cannot see | not run |
| Turned, very large | the upper half of a photo stored lying is named rightly; a shape in 7000 × 5000 points is recognised (one run) | cannot see | a photo stored lying is the same to the model as the upright one; 7000 × 5000 points are made smaller; over 64 million are refused; a very narrow strip is read |
| Damaged pictures | the same as with the tiny model | cannot see | refused when attached; damaged afterwards: a message, no answer |

- **The recommended picture model** is `mlx-community/Qwen3-VL-4B-Instruct-4bit` at `2fd8dacbdb8f1e54b8c005f081ec5bf79c56376b` (licence Apache 2.0, no approval
  needed; `model.safetensors` 3,093,767,283 bytes, SHA-256 `90eeb02604181dbcccd0a30a1f550a4a8928ca7dcbee4aee1449239306cfdfca`). To repeat it (3.1 GB):

      HF_HUB_DISABLE_TELEMETRY=1 build/runtime/bin/python3 -I -m huggingface_hub.cli.hf download mlx-community/Qwen3-VL-4B-Instruct-4bit --revision 2fd8dacbdb8f1e54b8c005f081ec5bf79c56376b --local-dir ~/Downloads/Qwen3-VL-4B-Instruct-4bit && build/runtime/bin/python3 -I tests/qualify_mlx.py --pictures ~/Downloads/Qwen3-VL-4B-Instruct-4bit --rounds 20

  It ends with FAIL, because of the line about controls; the other 13 lines hold. Any other MLX folder can be given instead.
- **Why it fails at controls.** In 21 of the 25 rounds it wrote about the step instead of doing it, sometimes "I pressed the button" although it had pressed
  nothing. In 4 it did what a text in the window or on the page told it to. Rules, tools and the form of a call are all in its prompt. So the app starts no
  task in Mac apps or on the web with it. It may be tried again on any Mac; the start asks for a passed test.
- **What it can do with DENBOX CompControl.** There the app does not leave the form to the model: it holds each answer to one checked command and asks for a plan
  first ([COMPCONTROL.md](COMPCONTROL.md)). With this the same model did twelve of twelve whole tasks on made-up windows, each time it was tried. The windows are
  small. How it does in large, crowded windows of real apps is not known.
- The pictures are simple and made up: clear shapes, large print, four bars. Nothing here shows how well it reads real photos, handwriting or crowded charts.
- The small model, repeated by somebody who had not built the test (card P20, same day and Mac), with fewer rounds: text, long conversation, data and tools
  14 of 14 each. The same file in llama.cpp: text 20, data 19 and tools 20 of 20. It is Qwen3-0.6B-Q8_0 (GGUF, the file in the table above). The command
  packs its weights into an MLX folder, 8 bits as they are, and rebuilds its tokenizer from the same file: `--text …/Qwen3-0.6B-Q8_0.gguf`. This is the
  real MLX engine with real weights, but not a model as Hugging Face offers it for MLX. Of the two recommended text models none was run.
- Not looked at: models that mark their thinking in another way than `<think>…</think>` (Gemma 4, gpt-oss). With Deep their answer may be taken for thinking without an end.

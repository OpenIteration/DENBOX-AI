# Model compatibility

`models.compatibility()` decides before anything is downloaded. Every refusal names its reason in the app.

| Rule | Result |
|---|---|
| Repository is gated | `GATED`: "needs approval on huggingface.co"; the app never bypasses it |
| `auto_map` in config, or any `.py` file in the repository | Unsupported: the model would need program code from the internet. `trust_remote_code` is always `False` |
| No `.safetensors` weights (only `.bin`/`.pt`/`.pkl`) | Unsupported: pickle files can run code when loaded |
| `model_type` not in the bundled `mlx_lm` (136 types) or `mlx_vlm` (266 types) | Unsupported, naming the type |
| Estimated memory > 80 % of installed memory | Unsupported, with both numbers |
| No `config.json` or no `model_type` | `unknown`: shown with a warning; downloadable, and the test answer decides |

Memory estimate = weights × 1.08 + attention cache for 8 192 tokens (from `num_hidden_layers`,
`num_key_value_heads`, `head_dim`) + 1 GB. Mixture-of-experts models are counted with all weights resident, which
is how MLX loads them. It is labelled "(estimate)" everywhere it appears.

Only these files are downloaded: `*.safetensors`, `*.json`, `*.jinja`, `tokenizer.model`, `*.tiktoken`, `*.txt`
merges/vocab. Names with `..`, absolute paths or other characters are refused.

The owner's Qwen4 checkpoint (`qwen4_moe`, needs repository code and oMLX kernels) is deliberately not loadable in the
bundled runtime. It runs only through an existing oMLX installation.

Imported folders get the same rules (no `.py`, safetensors only, supported type) and are linked in place, never copied.

## GGUF files

`doctor.py` reads the header of a GGUF file (a few hundredths of a second, nothing is loaded) and applies the rules llama.cpp applies
when it loads one. `package/llama.command` compares its lists with the pinned engine.

| Checked | Refused with |
|---|---|
| Signature, version 2 or 3, bounded counts and strings | INTEGRITY_FAILED |
| Every tensor: known number type, whole blocks, exact place, inside the file (a cut-off download) | INTEGRITY_FAILED |
| Parts of a split model (`name-00001-of-00003.gguf`): all there, number and count inside agree with the name, same model, no tensor twice | COMPANION_MISSING, INTEGRITY_FAILED |
| Architecture is one the engine names, and one that chats | ARCH_UNRECOGNIZED, NOT_A_MODEL |
| Tokenizer | INTEGRITY_FAILED |
| Chat template | TEMPLATE_MISSING (a warning) |
| One model only; adapters and picture parts (`mmproj`) are not models | SEVERAL_MODELS, NOT_A_MODEL |

The report also gives, from the header, `facts.gguf`: layers, embedding, heads, kv_heads, head_size, context, parts, tensors, template,
tokenizer; and `facts.quantization` (bits and label). A file that passes is still only "declared": a real test answer decides.

## What was really tested

Four different things, never mixed up in the app: a model in a catalog, files on this Mac, an estimate (the rules above), and a result.
Only the last one says that a model works, and only for what was tried.

A result (`tested.py`) belongs to one combination of model revision, engine, engine version, settings and kind of test. If one of them
is different now, the page says "Not tested as it is now" with the reason, and offers a new test. The model can still be used.

- Revision: the commit of a download; for the owner's own files the SHA-256 of their content, made when a test starts.
- Engine version: the packages `mlx`, `mlx-lm` or `mlx-vlm`, and `transformers`; for GGUF the record of the packaged llama.cpp.
- Settings: text or pictures; for GGUF also the context and the fixed options of `llama-server`.
- `text-1`: the model is loaded, asked for one word, and gives it. This proves text output and nothing else: not pictures, tools,
  long conversations or the quality of answers.
- Models run by oMLX, a cloud provider, Ollama or LM Studio are always "not tested": the app cannot see their exact version.
- Results from this Mac are in `models/tested.json`. A result of another Mac is shown as such, and testing here stays on offer.

Combinations tested for this version of DENBOX AI (`python3 tested.py` prints this table from `tested.json`; the load time is that of a
first start, which includes preparing the engine for the graphics chip):

| Model | Revision | Engine | Settings | Test | Result | Mac, date |
|---|---|---|---|---|---|---|
| Qwen3-0.6B-Q8_0 (GGUF) | `sha256 9465e63a22add5354d9bb4b99e90117043c7124007664907259bd16d043bb031` | llama.cpp 1.2.0 (b13368) | text, context 32768 | text-1 | passed: 292.1 tokens/s, 4.7 GB, loaded in 4.9 s | Apple M4 Max, 48 GB, macOS 27.3, 2026-12-22 |

Everything that is not in this table is untested, also where a rule above says "supported".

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

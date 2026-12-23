# Model compatibility

`models.compatibility()` decides before anything is downloaded. Every refusal names its reason in the app.

| Rule | Result |
|---|---|
| Repository is gated | `GATED`: "needs approval on huggingface.co"; the app never bypasses it |
| `auto_map` or `model_file` in a settings file, or any `.py` file in the repository | Unsupported: the model would need program code from the internet. `trust_remote_code` is always `False` |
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

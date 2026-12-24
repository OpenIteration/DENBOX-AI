# Market notes: local AI desktop apps on Apple Silicon

Gathered 2026-12-15 by a research helper from the products' own public pages (sites, docs, release pages, issue trackers). Nothing about this project was sent in any query.

**How far to trust this.** Pages were read through a summarising fetch tool, so version numbers and dates need a spot check before anything here is published or used in marketing. "User reports" are open issues near the top of each tracker, not a measure of how common a complaint is. Signing and notarization status was not found on any official page for any product. No competitor app was installed or run, so nothing here is a measurement.

| Product | Version seen | Licence, price | Runtimes on Mac | Model source | Telemetry as stated |
|---|---|---|---|---|---|
| LM Studio | 1.2.6, 9 Dec 2026 | proprietary; free local use, paid tiers $20 and $100 a month for hosted models | llama.cpp and MLX | built-in Hugging Face search | none; update checks and searches reach its servers |
| Ollama | 0.40.22, 5 Dec 2026 | MIT; cloud tiers $20, $100, $500 a month | llama.cpp and its own MLX engine | own registry; Hugging Face GGUF by name | "limited device and usage metadata", no opt-out described |
| Jan | 0.8.8, 28 Oct 2026 | Apache 2.0, free | llama.cpp and an MLX server | own hub, Hugging Face ID; MLX by import only | opt-in |
| Msty Studio | 3.0.2, 8 Dec 2026 | proprietary; free tier, $149 a year or $349 lifetime | Ollama, MLX, llama.cpp (unconfirmed) | Ollama registry and Hugging Face (unconfirmed) | none stated |
| GPT4All | 3.10.0, 25 Feb 2025; looks dormant | MIT | llama.cpp only | own list | opt-in data sharing |
| AnythingLLM Desktop | 1.21.0, 11 Dec | MIT; cloud $50 and $99 a month | llama.cpp based engine, or other apps' servers | through its engine | on by default, opt-out |
| Open WebUI | 0.14.0, 7 Dec; desktop wrapper 0.1.4 | own licence (not OSI); wrapper AGPL-3.0 | none of its own | through Ollama or compatible servers | not found |

Sources: lmstudio.ai (changelog, app-terms, pricing, docs/app, app-privacy), github.com/lmstudio-ai/lmstudio-bug-tracker; github.com/ollama/ollama, ollama.com (pricing, privacy, blog), docs.ollama.com; github.com/janhq/jan, docs.jan.ai; msty.ai (changelog, pricing, privacy), docs.msty.ai; github.com/nomic-ai/gpt4all, docs.gpt4all.io; github.com/Mintplex-Labs/anything-llm, anythingllm.com, docs.anythingllm.com; github.com/open-webui/open-webui and /desktop, docs.openwebui.com; developer.apple.com/apple-intelligence.

Other features seen: MCP tools in LM Studio, Jan, Msty, AnythingLLM and Open WebUI; local API servers in LM Studio, Ollama, Jan and AnythingLLM; document chat in all but Ollama's command line; Apple offers a Swift framework for its own on-device models.

## Library versions seen (compare with docs/DEPENDENCIES.md before any upgrade)
| Library | Version | Date |
|---|---|---|
| mlx | 0.32.5 | 25 Nov 2026 |
| mlx-lm | 0.32.2 | 16 Oct 2026 |
| mlx-vlm | 0.8.4 | 7 Dec 2026 |
| huggingface_hub | 2.7.0 | 10 Dec 2026 |
| Sparkle | 2.11.0 | 13 Dec 2026 |
| llama.cpp | release 1.1.1, 4 Dec 2026; build tags continue daily | |

## What this suggests for DENBOX AI
| Observation | Evidence | Where DENBOX AI stands |
|---|---|---|
| No product documents download resume or integrity checks; Jan says to retry by hand | docs.jan.ai; open-webui/desktop issue 354 | resume, checksum and refusal of damaged files are built and tested offline (test_transfer, 27 cases). Not yet shown with a real download in this pass |
| Finding MLX models is weaker than finding GGUF | Jan docs; Hugging Face's Ollama page | the catalogue lists MLX safetensors with size and memory estimates; the version in development lists GGUF as well |
| New models outrun bundled runtimes | Jan 9802, LM Studio 1741, GPT4All 3576 | runtime is bundled and pinned; no way to update it without a new app version (RELEASE-05 is open) |
| Telemetry ranges from none to on by default | privacy pages above | no telemetry; window tests fail on any unexpected connection. A plain list of the connections the app can make is not yet written for users |
| Apps that write outside their folder draw complaints | LM Studio 656, Ollama 228, AnythingLLM 3087 | one data folder; a user-chosen models folder is missing (SRC-0852) |
| Local picture generation and voice input are thin elsewhere | Ollama 786, Jan 6166 | both exist for the owner's setup; neither is in the public build (open decision) |
| The two largest sell cloud tiers | pricing pages | cloud is optional with the user's own key; untested end to end (blocked on the token) |
| MCP tools are now common | docs above | a Tools page with connections exists; not assessed in this pass |

Not done: Article 21.12 scoring against these products, which would need them installed and run side by side.

Bundled runtime check: `build/runtime/RUNTIME-VERSIONS.txt` already carries mlx 0.32.5, mlx-lm 0.32.2 and huggingface_hub 2.7.0, the versions seen above.

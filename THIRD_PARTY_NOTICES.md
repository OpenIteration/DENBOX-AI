# Third-party notices

DENBOX AI's own code is under the [MIT License](LICENSE), Copyright (c) 2026 Lochan Pokharel. That licence covers
only the project's own work. The components below keep their own licences, and their full texts are kept with them.

## Included in this source repository (`vendor/`)

| Component | Version | Licence | Licence text |
|---|---|---|---|
| highlight.js (`@highlightjs/cdn-assets`) | 11.12.0 | BSD-3-Clause | `vendor/cdn-assets.license` |
| KaTeX, including its fonts in `vendor/fonts/` | 0.19.1 | MIT | `vendor/katex.license` |
| Lucide icons | 1.91.0 | ISC | `vendor/lucide.license` |
| marked | 18.4.1 | MIT | `vendor/marked.license` |
| DOMPurify | 3.5.1 | MPL-2.0 or Apache-2.0 (used under Apache-2.0) | `vendor/LICENSE`, `vendor/LICENSE-MPL` |

These files are unmodified upstream releases. The matching `vendor/*.npm` files record each package's published metadata.

## Inside the built app (not in this repository)

The Mac app bundles a Python runtime built by `package/runtime.command` from pinned versions
(`package/runtime.lock` and `package/runtime-macos14.lock`, with the SHA-256 of each file). Each component, its source, licence and the obligations that apply are listed in
[docs/DEPENDENCIES.md](docs/DEPENDENCIES.md). The built app names each package's licence in `RUNTIME-LICENSES.txt`;
the licence texts are the ones the packages carry themselves. **Open, before a public release:** the FFmpeg libraries inside
opencv-python say of themselves "GPL version 3 or later". They are built with x264, x265, vid.stab and Rubber Band, which are inside too.
opencv-python's own notices carry only the LGPL text for FFmpeg. See "Licence obligations" in that file.

GGUF models run in `llama-server` from [llama.cpp](https://github.com/ggml-org/llama.cpp) 1.2.0, Copyright (c) 2023-2026 The ggml
authors, MIT (`vendor/llama.license`), added unmodified by `package/llama.command`. It contains cpp-httplib, nlohmann/json, BoringSSL,
Wuffs, miniaudio and other parts, and llama.cpp's web page, under their own licences. Their texts are not in the app yet (docs/DEPENDENCIES.md).

## AI models

No model weights are in this repository or in the app. Models are downloaded by the person using the app, from their
publishers, and each model keeps its publisher's licence. The model page shows the licence a model declares; read it
before use. A model that ships its own code is never run.

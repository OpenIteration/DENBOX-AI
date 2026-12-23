# Dependencies

Everything DENBOX AI needs is inside the app: `Contents/Resources/runtime`, built by `package/runtime.command`
from pinned sources. The full list with exact versions is `RUNTIME-VERSIONS.txt` and licences `RUNTIME-LICENSES.txt`,
both shipped inside the runtime folder. Nothing is installed on the customer's Mac outside the app and its data folder.

## Sources and checks

| Component | Version | Source and check | Licence | Why |
|---|---|---|---|---|
| CPython (python-build-standalone, `aarch64-apple-darwin`, install_only) | 3.12.16, release 20261211 | github.com/astral-sh/python-build-standalone; SHA-256 checked against the release's `SHA256SUMS` before extraction | PSF-2.0 (+ OpenSSL Apache-2.0, SQLite public domain, others in its licence file) | Relocatable Python that needs nothing installed; 3.12 because `authority.py`/`render.py` need 3.12 syntax |
| mlx, mlx-metal | 0.32.5 (macOS 14 wheels) | PyPI, binary wheels only | MIT | Apple's array framework for Apple silicon |
| mlx-lm | 0.32.2 | PyPI | MIT | Loads and runs text models |
| mlx-vlm | 0.8.1 | PyPI | MIT | Loads and runs text-and-picture models; brings opencv, scipy, datasets, fastapi and others |
| transformers / tokenizers / safetensors / sentencepiece / tiktoken | 5.25.1 / 0.23.3 / 0.8.0 / 0.2.3 / 0.14.0 | PyPI | Apache-2.0 / Apache-2.0 / Apache-2.0 / Apache-2.0 / MIT | Tokenizers and chat templates; `trust_remote_code` is never enabled |
| huggingface-hub | 2.7.0 | PyPI | Apache-2.0 | Used by the MLX loaders for local folders only; the catalog and downloads use DENBOX's own HTTPS code (`models.py`) |
| llama.cpp (`llama-server` and its libraries, Metal) | 1.2.0, binaries b13368 | github.com/ggml-org/llama.cpp; size and SHA-256 pinned in `package/llama.command` | MIT (+ parts below) | Runs GGUF models |
| pyobjc-core and frameworks (Cocoa, Quartz, Vision, WebKit) | 13.1 | PyPI | MIT | The native window, menus, OCR |
| pillow, pypdf, defusedxml, python-docx, openpyxl, python-pptx, reportlab, xlsxwriter | see RUNTIME-VERSIONS.txt | PyPI | permissive (HPND, BSD, PSF, MIT) | Reading attachments, making documents |
| opencv-python | 5.0.0.93 | PyPI | Apache-2.0; its bundled FFmpeg libraries are LGPL-2.1 (dynamic libraries, unmodified) | Required by mlx-vlm; 5.1 needs macOS 15 so 5.0 is pinned |
| certifi, tqdm | see list | PyPI | MPL-2.0 (unmodified files) | TLS roots / progress, pulled in by dependencies |
| dmgbuild, ds-store, mac-alias | 2.0.0 / 1.3.4 / 2.2.4 | PyPI; github.com/dmgbuild | MIT | Build machine only (disk image layout); not in the app |

All packages were installed with `--only-binary=:all:` (no source builds, no setup scripts run). The build refuses
any wheel tagged for a macOS newer than 14.

## llama.cpp (added 2026-12-22)

Added to the runtime as `runtime/llama` by `package/llama.command`, which `package/runtime.command` calls.

- **Pinned:** the stable release v1.2.0 (2026-12-16). It publishes its binaries under the tag b13368; both tags are commit
  `7b923e60af99239b876f33c192b736623ab573cf`. Asset `llama-b13368-bin-macos-arm64.tar.gz`, 17,629,551 bytes, SHA-256
  `615d610946ca893197d29d6fe4fced29db4a65aafc06c6883617902cdf8b066c`, equal to the digest GitHub publishes for it. The builds that
  llama.cpp publishes several times a day are pre-releases, so they are not used.
- **Kept:** `llama-server` and the ten libraries it links to (33 MB). The command line tools, benchmarks and converters are left out.
- **Minimum macOS:** 13.3 in every file (`vtool -show-build`), below the macOS 14 this app needs. The script refuses anything newer than 14,
  any file that is not arm64, and any library that is neither beside it nor part of macOS.
- **Licence:** MIT, `vendor/llama.license`, shipped as `runtime/llama/LICENSE`. The script stops if the licence in a release differs.
  Compiled into it: cpp-httplib (MIT), nlohmann/json (MIT), BoringSSL (Apache-2.0), Wuffs (Apache-2.0 or MIT), miniaudio (public domain or
  MIT-0). The release carries no texts for these. **Open: add them to the app before a public release.**
- **Read on 2026-12-22, at v1.2.0:** github.com/ggml-org/llama.cpp/releases/tag/v1.2.0, `tools/server/README.md` (options and HTTP API),
  `.github/workflows/release.yml` (built with `CMAKE_OSX_DEPLOYMENT_TARGET=13.3` and the Metal library embedded), `docs/build.md`,
  `SECURITY.md` ("always execute untrusted models within a sandbox", which `llamacpp.py` does), `src/llama-arch.cpp`,
  `ggml/src/gguf.cpp` and `ggml/include/ggml.h` (what `doctor.py` checks).

## Not included

- **oMLX** (the owner's runtime for the Qwen4 checkpoint): no public source or package could be found, and the app
  states "All rights reserved". It is used only when already installed on the Mac, never shipped.
- Whisper (speech), FLUX (pictures), LTX (video): optional engines from the owner's existing installation; linked
  when present, otherwise those features say they are not installed.

## Licence obligations

Licence texts ship in `RUNTIME-LICENSES.txt` and each package's `dist-info`. FFmpeg (inside OpenCV) is LGPL-2.1:
shipped as separate, unmodified dynamic libraries, which LGPL permits; the notice must stay in the distribution.

## Bill of materials (added 2026-12-15)
`build/runtime/bin/python3 -I package/sbom.py [output.json]` writes a CycloneDX 1.5 JSON list of the bundled runtime's Python packages
(name, version, declared licence, a SHA-256 of each package's own file list). Run on 2026-12-15 it listed 88 components, all with a declared
licence, and two runs gave identical files. It reads package metadata only: native libraries inside wheels (for example FFmpeg inside OpenCV,
LGPL-2.1) are not listed separately, and declared licences are not legal review. It is not yet called by `package/build.command`.

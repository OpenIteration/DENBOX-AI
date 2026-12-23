# Dependencies

Everything DENBOX AI needs is inside the app: `Contents/Resources/runtime`, built by `package/runtime.command`
from pinned sources: every Python package is listed with its version, its exact file and the SHA-256 of that file in `package/runtime.lock`
and `package/runtime-macos14.lock`. The full list with exact versions is `RUNTIME-VERSIONS.txt` and licences `RUNTIME-LICENSES.txt`,
both shipped inside the runtime folder. Nothing is installed on the customer's Mac outside the app and its data folder.

## Sources and checks

| Component | Version | Source and check | Licence | Why |
|---|---|---|---|---|
| CPython (python-build-standalone, `aarch64-apple-darwin`, install_only) | 3.12.16, release 20261211 | github.com/astral-sh/python-build-standalone; SHA-256 pinned in `package/runtime.command` and checked before extraction (on 2026-12-23 the release's `SHA256SUMS` and the digest GitHub gives for the file were the same) | PSF-2.0 (+ OpenSSL Apache-2.0, SQLite public domain, others in its licence file) | Relocatable Python that needs nothing installed; 3.12 because `authority.py`/`render.py` need 3.12 syntax |
| mlx, mlx-metal | 0.32.5 (macOS 14 wheels) | PyPI, binary wheels only | MIT | Apple's array framework for Apple silicon |
| mlx-lm | 0.32.2 | PyPI | MIT | Loads and runs text models |
| mlx-vlm | 0.8.1 | PyPI | MIT | Loads and runs text-and-picture models; brings opencv, scipy, datasets, fastapi and others |
| transformers / tokenizers / safetensors / sentencepiece / tiktoken | 5.25.1 / 0.23.3 / 0.8.0 / 0.2.3 / 0.14.0 | PyPI | Apache-2.0 / Apache-2.0 / Apache-2.0 / Apache-2.0 / MIT | Tokenizers and chat templates; `trust_remote_code` is never enabled |
| huggingface-hub | 2.7.0 | PyPI | Apache-2.0 | Used by the MLX loaders for local folders only; the catalog and downloads use DENBOX's own HTTPS code (`models.py`) |
| llama.cpp (`llama-server` and its libraries, Metal) | 1.2.0, binaries b13368 | github.com/ggml-org/llama.cpp; size and SHA-256 pinned in `package/llama.command` | MIT (+ parts below) | Runs GGUF models |
| pyobjc-core and frameworks (Cocoa, Quartz, Vision, WebKit) | 13.1 | PyPI | MIT | The native window, menus, OCR |
| pillow, pypdf, defusedxml, python-docx, openpyxl, python-pptx, reportlab, xlsxwriter | see RUNTIME-VERSIONS.txt | PyPI | permissive (HPND, BSD, PSF, MIT) | Reading attachments, making documents |
| opencv-python | 5.0.0.93 | PyPI | Apache-2.0; its bundled FFmpeg libraries are **GPL-3.0 or later** as built (see "Licence obligations") | Required by mlx-vlm; 5.1 needs macOS 15 so 5.0 is pinned |
| certifi, tqdm | see list | PyPI | MPL-2.0 (unmodified files) | TLS roots / progress, pulled in by dependencies |
| dmgbuild, ds-store, mac-alias | 2.0.0 / 1.3.4 / 2.2.4 | PyPI; github.com/dmgbuild | MIT | Build machine only (disk image layout); not in the app |

Packages are installed with `--require-hashes --no-deps --only-binary=:all:`: only the listed files, nothing brought along, no source builds, no setup
scripts run. The build refuses any wheel tagged for a macOS newer than 14, and a runtime that does not hold exactly the lists.

## The lists of packages (added 2026-12-23)

| File | Holds |
|---|---|
| `package/runtime-requirements.txt` | the 26 packages chosen by hand, with the reason |
| `package/runtime.lock` | these and everything they need, 85 packages, one file and one SHA-256 for each; without the two below |
| `package/runtime-macos14.lock` | `mlx` and `mlx-metal` in the files for macOS 14. They are offered for several macOS versions, and the app needs the oldest |
| `package/dmgbuild.lock` | `dmgbuild` and the two packages it needs. Build machine only |

- **State: checked against PyPI's descriptions, not installed yet.** Versions, dependencies, hashes and licences come from pypi.org (JSON) and the
  `.metadata` files beside the packages. None of the files was downloaded for this, and no runtime was built from the lists. Before a release:
  run `package/runtime.command`, which stops at the first file that differs, then the whole of `check.command` with that runtime.
- **Versions:** those of the runtime DENBOX AI was developed with. Letting pip choose on 2026-12-23 would have given the same 87. Two files differ:
  the development runtime has `mlx` and `mlx-metal` for macOS 27. The published 0.16.0 had 17 packages in an older version: fastapi 0.168.1, filelock 4.6.1,
  kernels 0.19.1, llguidance 1.9.1, markdown-it-py 4.3.0, mlx-audio 0.6.11, opentelemetry-api 1.46.1, protobuf 7.37.0, pyarrow 26.0.1, pygments 2.21.0,
  python-multipart 0.0.34, regex 2026.12.10, starlette 1.10.0, tqdm 4.70.1, typer 0.29.3, urllib3 2.8.0, uvicorn 0.57.0.
- **Public security notices** (pypi.org and osv.dev, 2026-12-23), for the 90 packages: one. **pillow 13.0.0**, CVE-2026-137940 (GHSA-rr9w-vmjp-9cg9, moderate): dividing in
  `ImageMath` can end the program. No corrected version was out. Nothing in DENBOX AI or in the other packages of the runtime uses `ImageMath`.
  Not covered by this search: libraries inside packages (FFmpeg in OpenCV), Python itself and llama.cpp.
- `pip` comes inside the Python archive and is covered by the SHA-256 of that archive.

### Renewing the lists

Not in passing: a new list is a commit of its own.

1. To change a package chosen by hand, change its version in `runtime-requirements.txt` (for `dmgbuild` and its parts: `TOOLS` in `package/lock.py`).
2. `build/runtime/bin/python3 -I package/lock.py renew` writes the lists. It keeps every version that still fits. `--raise urllib3 idna` takes the newest
   that fits for these; `--newest` does so for everything that is brought along. It asks only pypi.org and files.pythonhosted.org, for descriptions, never for packages.
   A new Python: change `TAG`, `PY` and `WANT` in `runtime.command`, with the SHA-256 from two places (`SHA256SUMS` of the release, and the digest GitHub shows).
3. It prints every changed version and every public security notice. Read the change notes of what changed. A notice is a reason to look, not to raise a version unread.
4. `python3 -I tests/test_lock.py`, then `package/runtime.command` (this downloads the packages) and `check.command` with the new runtime.
5. Commit `package/*.lock` alone with what changed them, and **paste the printed list into the message**, so that the history says what came in and when.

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
  MIT-0). Found on 2026-12-23 in the source at that commit and in the files: also xxHash (BSD-2-Clause), rotate-bits (MIT), SHA-1 and SHA-256
  code and sheredom/subprocess.h (public domain), matrix code from llamafile (MIT, Mozilla Foundation), and llama.cpp's web page: about 300
  files with their npm packages, two fonts (SIL OFL 1.1). DENBOX AI starts the server with `--no-ui`, but the page is in the file. This list
  comes from reading and may not be complete. The release carries no texts for any of these. **Open: add them to the app before a public release.**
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

`RUNTIME-LICENSES.txt` names the licence each package declares. The texts are in the packages' own folders; kernels, pyobjc-core,
pyobjc-framework-CoreML, pyobjc-framework-Vision, sentencepiece and tokenizers bring none.

**Open, needs a decision before a public release (found on 2026-12-23): GPL libraries inside opencv-python 5.0.0.93.** This file said
"LGPL-2.1" until then. `libavcodec`, `libavutil`, `libavfilter` and `libpostproc` in `cv2/.dylibs` say "GPL version 3 or later"; they were built
with `--enable-gpl --enable-version3` and with x264, x265, vid.stab and Rubber Band, which lie beside them. 0.16.2 holds the same files.
The GPL has conditions for passing these files on, which the app does not address yet. No file of DENBOX AI itself imports `cv2`; mlx-vlm
requires the package. Ways out, none tried: a package without these libraries, or meeting the conditions. This is not legal advice.

## Bill of materials (added 2026-12-15)
`build/runtime/bin/python3 -I package/sbom.py [output.json]` writes a CycloneDX 1.5 JSON list of the bundled runtime's Python packages
from the lists above: name, version, declared licence, the file and its SHA-256; also Python itself and llama.cpp. It refuses a runtime that differs from the lists.
`RUNTIME-LICENSES.txt` is made from the same lists. Declared licences come from the packages: native libraries inside wheels (for example FFmpeg inside OpenCV,
GPL-3.0 or later) are not listed separately, and declared licences are not legal review. `package/build.command` writes it beside the image.

# Dependencies

Everything DENBOX AI needs is inside the app: `Contents/Resources/runtime`, built by `package/runtime.command`
from pinned sources: every Python package is listed with its version, its exact file and the SHA-256 of that file in `package/runtime.lock`
and `package/runtime-macos14.lock`. `RUNTIME-VERSIONS.txt` in that folder names the exact versions. The licence of every part, with
its text, is in `Contents/Resources/licences`; start with `LICENCES.txt` there. Nothing is installed on the customer's Mac outside the app and its data folder.

## Sources and checks

| Component | Version | Source and check | Licence | Why |
|---|---|---|---|---|
| CPython (python-build-standalone, `aarch64-apple-darwin`, install_only) | 3.12.16, release 20261211 | github.com/astral-sh/python-build-standalone; SHA-256 pinned in `package/runtime.command` and checked before extraction (on 2026-12-23 the release's `SHA256SUMS` and the digest GitHub gives for the file were the same) | PSF-2.0; the libraries inside it (OpenSSL Apache-2.0, SQLite public domain, Tcl/Tk and others) are listed in `licences/index.json` | Relocatable Python that needs nothing installed; 3.12 because `authority.py`/`render.py` need 3.12 syntax |
| mlx, mlx-metal | 0.32.5 (macOS 14 wheels) | PyPI, binary wheels only | MIT | Apple's array framework for Apple silicon |
| mlx-lm | 0.32.2 | PyPI | MIT | Loads and runs text models |
| mlx-vlm | 0.8.1 | PyPI | MIT | Loads and runs text-and-picture models; brings scipy, datasets, fastapi and others |
| transformers / tokenizers / safetensors / sentencepiece / tiktoken | 5.25.1 / 0.23.3 / 0.8.0 / 0.2.3 / 0.14.0 | PyPI | Apache-2.0 / Apache-2.0 / Apache-2.0 / Apache-2.0 / MIT | Tokenizers and chat templates; `trust_remote_code` is never enabled |
| huggingface-hub | 2.7.0 | PyPI | Apache-2.0 | Used by the MLX loaders for local folders only; the catalog and downloads use DENBOX's own HTTPS code (`models.py`) |
| llama.cpp (`llama-server` and its libraries, Metal) | 1.2.0 (b13368), built here from source | github.com/ggml-org/llama.cpp; size and SHA-256 of the source pinned in `package/llama.command` | MIT; the parts inside it are listed in `licences/index.json` | Runs GGUF models |
| pyobjc-core and frameworks (Cocoa, Quartz, Vision, WebKit) | 13.1 | PyPI | MIT | The native window, menus, OCR |
| pillow, pypdf, defusedxml, python-docx, openpyxl, python-pptx, reportlab, xlsxwriter | see RUNTIME-VERSIONS.txt | PyPI | permissive (HPND, BSD, PSF, MIT) | Reading attachments, making documents |
| lxml | 6.2.1 | PyPI | BSD-3-Clause; contains GNU libiconv 1.18, LGPL-2.1 or later (see below) | Needed by python-docx and python-pptx to read and write Word and PowerPoint files |
| certifi, tqdm | see list | PyPI | MPL-2.0, tqdm partly MIT (unmodified files) | TLS roots / progress, pulled in by dependencies |
| dmgbuild, ds-store, mac-alias | 2.0.0 / 1.3.4 / 2.2.4 | PyPI; github.com/dmgbuild | MIT | Build machine only (disk image layout); not in the app |

Packages are installed with `--require-hashes --no-deps --only-binary=:all:`: only the listed files, nothing brought along, no source builds, no setup
scripts run. The build refuses any wheel tagged for a macOS newer than 14, and a runtime that does not hold exactly the lists.

## The lists of packages (added 2026-12-23)

| File | Holds |
|---|---|
| `package/runtime-requirements.txt` | the 25 packages chosen by hand, with the reason |
| `package/runtime.lock` | these and everything they need, 84 packages, one file and one SHA-256 for each; without the two below, and without OpenCV, which is left out on purpose |
| `package/runtime-macos14.lock` | `mlx` and `mlx-metal` in the files for macOS 14. They are offered for several macOS versions, and the app needs the oldest |
| `package/dmgbuild.lock` | `dmgbuild` and the two packages it needs. Build machine only |

- **State:** the runtime of 0.16.3 holds exactly these packages, from exactly these files (`package/lock.py runtime`). This version's own runtime has
  not been built from the lists yet. Before a release: run `package/runtime.command`, which stops at the first file that differs, then the whole of
  `check.command` with that runtime. Versions, dependencies, hashes and licences come from pypi.org (JSON) and the `.metadata` files beside the packages.
- **Versions:** those of the runtime DENBOX AI was developed with. Letting pip choose on 2026-12-23 would have given the same, and OpenCV with them. They are also the versions in 0.16.3. Two files differ:
  the development runtime has `mlx` and `mlx-metal` for macOS 27. The published 0.16.0 had 17 packages in an older version: fastapi 0.168.1, filelock 4.6.1,
  kernels 0.19.1, llguidance 1.9.1, markdown-it-py 4.3.0, mlx-audio 0.6.11, opentelemetry-api 1.46.1, protobuf 7.37.0, pyarrow 26.0.1, pygments 2.21.0,
  python-multipart 0.0.34, regex 2026.12.10, starlette 1.10.0, tqdm 4.70.1, typer 0.29.3, urllib3 2.8.0, uvicorn 0.57.0.
- **Public security notices** (pypi.org and osv.dev, 2026-12-23), for the 90 packages of that day (OpenCV among them): one. **pillow 13.0.0**, CVE-2026-137940 (GHSA-rr9w-vmjp-9cg9, moderate): dividing in
  `ImageMath` can end the program. No corrected version was out. Nothing in DENBOX AI or in the other packages of the runtime uses `ImageMath`.
  Not covered by this search: libraries inside packages, Python itself and llama.cpp.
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

## llama.cpp (added 2026-12-22, built from source since 2026-12-23)

Added to the runtime as `runtime/llama` by `package/llama.command`, which `package/runtime.command` calls. It empties that folder first, and `package/build.command` takes only an engine that
this script built from the pinned source, without any other file beside it (`package/engine.py own`).

- **Pinned:** the source of the stable release v1.2.0 (2026-12-16), commit `7b923e60af99239b876f33c192b736623ab573cf`. The release publishes its
  programs under the tag b13368, which is the same commit. Archive of the tag, `codeload.github.com/ggml-org/llama.cpp/tar.gz/refs/tags/v1.2.0`,
  41,286,370 bytes, SHA-256 `37b7738ab4410424bc0534720c39b9cfd0157f2ee99f971b2428f512c386f895`. GitHub makes this archive when it is asked for and gives no
  digest for it. Size and SHA-256 are those that MacPorts pins for the same archive. The script also computes the git tree of the files in it, which must be
  `a9bae5759585c4ddb18a0978dbae7bb74018ecb4`: GitHub (signed commit) and Software Heritage both name this tree. If GitHub ever packs the archive
  differently, the script stops. The builds that llama.cpp publishes several times a day are pre-releases, so they are not used.
- **Why not the published program:** it holds llama.cpp's web page (about 300 files, with npm packages, fonts and brand files under licences of their own)
  and BoringSSL. DENBOX AI started it with `--no-ui` anyway and talks to it over `http` on 127.0.0.1 only.
- **How it is built:** nothing in the source is changed; only llama.cpp's own options are used. `LLAMA_BUILD_UI=OFF` and `LLAMA_USE_PREBUILT_UI=OFF`: no
  page, neither built nor fetched. `LLAMA_OPENSSL=OFF` and `LLAMA_BUILD_BORINGSSL=OFF`: no TLS. `LLAMA_SUBPROCESS=OFF`: the server
  cannot start other programs. `GGML_NATIVE=OFF` with `GGML_CPU_ARM_ARCH`: only
  instructions that every Mac with Apple silicon has, whatever Mac builds it. `GGML_METAL_EMBED_LIBRARY=ON` as in the published program: the Metal code is
  inside as text, so Xcode's Metal compiler is not needed. The build runs with an empty environment and without network access. It needs Apple's command
  line tools and `cmake` 4.5.1, which the script takes from PyPI (56,761,098 bytes, SHA-256 `0186dbbe478778bf84be5285ae3ed7efdf16cd7956aa10b150b52d3d3846c853`);
  cmake is used on the build machine only and is not in the app.
- **Checked while building:** the compiler notes every file it opened. `package/engine.py` goes through them: each foreign file, and each line that names a
  copyright or a licence or says where code was taken from, must belong to a part in `licences/index.json` with its text, or the build stops and names all that are missing.
- **Checked by the script:** the finished files hold nothing of the page, of BoringSSL or of the build folder's name; every file is for arm64 and for macOS 14 or
  older; every library is beside it or part of macOS; the server starts and names the pinned build; `doctor.py` names the same number types and architectures.
- **Kept:** `llama-server` and the nine libraries it links to. The command line tools, benchmarks, converters and the part for computing on other machines (RPC) are left out.
- **Licence:** MIT, `vendor/llama.license`, shipped as `runtime/llama/LICENSE`. The script stops if the licence in the source differs. What is compiled into
  each file is in `licences/index.json` under `llama/`, with the texts from the same commit in `licences/texts/llama`. Some of these texts come from the projects themselves,
  because llama.cpp only names them: YaRN, Arm Optimized Routines, ggllm.cpp, string-algorithms, Pillow, OpenVINO and ZONOS3-Mini. Code from whisper.cpp stands under the same
  words as llama.cpp's own licence. The code for the "DRY" sampler comes from KoboldCpp (AGPL-3.0); its author allowed
  llama.cpp to use it under the MIT licence (github.com/ggml-org/llama.cpp/pull/9702#discussion_r1805786189).
- **Read on 2026-12-22 and 23, at v1.2.0:** github.com/ggml-org/llama.cpp/releases/tag/v1.2.0, `tools/server/README.md` (options and HTTP API), the
  `CMakeLists.txt` files, `ui/apps/chat/CMakeLists.txt` and `scripts/ui-assets.cmake` (the web page), `.github/workflows/release.yml`, `docs/build.md`,
  `SECURITY.md` ("always execute untrusted models within a sandbox", which `llamacpp.py` does), `src/llama-arch.cpp`,
  `ggml/src/gguf.cpp` and `ggml/include/ggml.h` (what `doctor.py` checks).

## Not included

- **oMLX** (the owner's runtime for the Qwen4 checkpoint): no public source or package could be found, and the app
  states "All rights reserved". It is used only when already installed on the Mac, never shipped.
- Whisper (speech), FLUX (pictures), LTX (video): optional engines from the owner's existing installation; linked
  when present, otherwise those features say they are not installed.

## Left out of the packages (since 0.16.3, much more since 0.17.0)

OpenCV is not installed: `LEFT_OUT` in `package/lock.py` names it, and the lists refuse it. `package/runtime.command` lets `package/origins.py` take the others out after installing. The build stops if one of them is in the app again.

What counts for a kind of model is its program code: it stays when the code is shown to come from a source under a permissive licence (code of the same name in transformers or mlx-lm, or the publisher's own code). The licence of the model weights is another matter; the app shows it with each model.

| Left out | Why | What no longer works |
|---|---|---|
| opencv-python 5.0.0.93 | It contains FFmpeg, x264, x265, vid.stab and Rubber Band. These libraries say of themselves that they are under the GPL (FFmpeg: "GPL version 3 or later") | Models of the type `multi_modality` (Janus, DeepSeek-VL); MiniCPM-OCR only if its settings turn on `adaptive_small_image_upsize`, which the published model does not. mlx-vlm still names it as required; on purpose we do not follow that |
| reportlab's own fonts | One is under the GPL; 16 are marked "Adobe Systems … All Rights Reserved" without a permission in the package | Nothing: the app uses the fonts of macOS |
| scipy.odr with libgfortran, libquadmath and libgcc_s | libquadmath is under the LGPL, the GCC libraries under the GPL 3 with GCC's exception; only `scipy.odr` uses them | Curve fitting with `scipy.odr`, which nothing in the app uses |
| D1 of Liquid AI in mlx-vlm (`d1`, `d1_omni`, `d1_lfm3_vl`, `d1_lfm3_omni`, `decide.py`) | `d1_lfm3_vl` is under the LFM Open License v1.0, which licenses commercial use only below a yearly revenue of 10 million US dollars; `d1` and `d1_omni` say they were taken from the publisher's code and name no licence; the others need these | D1 models. Other LFM models work: their code is under Apache-2.0 |
| Sapiens2 in transformers and mlx-vlm | Sapiens2 License: may be passed on only under the same terms, with a list of forbidden uses | Sapiens2 models, which make image maps and do not chat |
| `tipsv2_dpt` in transformers | Not because of its licence (Apache-2.0): it needs the Sapiens2 code | TIPSv2 depth models, which do not chat |
| PortAudio for Windows | Not used on a Mac | Nothing |
| Since 0.17.0: 98 kinds of models in mlx-vlm. `left_out` in `licences/index.json` names each with the reason | Some are ports of code with terms of their own: YOLO11 (AGPL-3.0), SAM 3.1 (SAM License), Falcon Perception (a part under CC BY 4.0), Jina VLM (CC BY-NC 4.0), FastVLM, Depth Pro 2 and Mage-VL (for research), LFM3 Audio and Omni (LFM Open License v1.0), and others under the publisher's own licence. For some no source or no licence is named. Most of them the app never uses: they make pictures, search texts, or are second copies of text models | Models that answer about pictures: Falcon Perception, FastVLM, IndicOCR, Jina VLM, Kimi-VL, Kimi K2.5 and K3, LFM3 Audio and Omni, LocateAnything, Mage-VL, MiMo-V2 with pictures, MolmoPoint, Moondream 2 and 3, Nemotron 3 Nano Omni, Nemotron Parse, PLaMo 2.1 VL, SoMark OXR, Youtu-VL. The app says so when such a model is added, and when one that was added earlier is used. Text models are not affected: mlx-lm loads them |
| Since 0.17.0: mlx-audio, except seven files that read and write sound files | The app uses only those. One of the others (`v2a`) is a port of HunyuanVideo-Foley, whose licence does not cover the European Union, the United Kingdom and South Korea | Nothing in the app. Inside mlx-vlm: speech from MiniCPM-o, which the app does not offer |
| Since 0.17.0: the files of transformers that need PyTorch (`modeling_*` and others), and its templates (`modular_*`) | They cannot start without PyTorch, which the app does not contain. Some are under CC BY-NC 4.0 | Nothing |
| Since 0.17.0: the word splitters of XLM, FlauBERT, FSMT and Pop2Piano in transformers | They say that they come from code under CC BY-NC 4.0 or the LGPL-2.1, or from code without a licence | These four, which the app could not run |
| Since 0.17.0: Tcl and Tk | Not used by the app | Nothing |

Three pieces inside packages say that they come from programs with other terms. Since 0.17.0 the app has its own version of them, in `package/replaced.py`: how pypdf finds the end of a picture
inside a page (before: after iText), how reportlab reads the size of a JPEG (before: after a program that comes with Ghostscript), and gradients of GIMP in Pillow, which are no longer read. Each changed file says so.

## Licences

The app contains the licence texts of its parts. How this is kept true:

- `licences/index.json` names every package, every native file, the libraries inside them and the parts of the page, each with version,
  licence and text. `licences/rust.json` does the same for the Rust libraries. The texts are in `licences/texts`, each taken from the version that is in the app where that
  version is known, with its address and SHA-256 in the list. What could not be found is listed there under `incomplete`, and in
  [THIRD_PARTY_NOTICES.md](../THIRD_PARTY_NOTICES.md).
- `package/build.command` runs `package/licences.py`, which copies all texts into the app. It needs no network. It **stops the build** when a package, a
  native file or a part of the page is new or missing, when a text is missing or changed, when something that was left out is back, or when a package with
  foreign libraries inside has another version than the list. The versions of all packages are fixed by `package/runtime.lock` and `package/runtime-macos14.lock`.
- `licences/origins.json` is the list of what may stay (since 0.17.0): every kind of model with its origin and licence, and a short hash of each place in the Python
  files that says where code comes from or names a licence. `package/origins.py` reads all Python files of the runtime and **stops the build** at a kind of model that is
  not on the list, at every such place nobody has looked at, and at a new or changed licence file inside a package.
- When that stops: read the place, find the origin and its licence at the source, then add it, or leave it out. `python3 -I package/origins.py looked build/runtime` prints the hashes for the list
  `looked_at`. Copy them only after reading each new place; that is the whole point of the list.
- **What it does not see:** code that was taken from somewhere and does not say so; JavaScript inside a package; a native file with other content under the same name.
  A kind of model counts as known by its name: when a package changes its version, look at what changed in the kinds that stay.
- When it stops, look at what is new, find out what is inside and under which licence, take the text from the publisher at that exact version, and
  add it. Do not write a text from memory, and do not guess a licence. `python3 -I package/licences.py check build/runtime` checks without building.
- `package/gpl.py` is a second, independent net: it reads the files themselves for signs of the GPL.

The list of what is inside a native library comes from the package's own notes and build files and from the names in the library.
A library that neither mentions would not be noticed. This is a careful list, not a legal review.

**LGPL.** GNU libiconv 1.18 is built into lxml. The LGPL asks for a notice, its text, the source of the library, and what is needed to put a changed
library in. The release page therefore has the source archives of libiconv 1.18 and lxml 6.2.1 beside the app.
`package/sources.py` fetches them from fixed addresses with a fixed SHA-256 before the release is built, and stops the release if one is missing or
different. When lxml changes its version, change this file too; `tests/test_sources.py` compares them. Details: THIRD_PARTY_NOTICES.md.

## Bill of materials

`build/runtime/bin/python3 -I package/sbom.py [output.json]` writes a CycloneDX 1.5 JSON list: Python itself, its packages with the file and its SHA-256,
llama.cpp, the libraries inside them and the parts of the page, with version and licence. It refuses a runtime that differs from the lists. `package/build.command`
calls it, and the release page has the file. The licences are those the publishers name, not a legal review.

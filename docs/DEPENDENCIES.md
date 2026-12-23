# Dependencies

Everything DENBOX AI needs is inside the app: `Contents/Resources/runtime`, built by `package/runtime.command`
from pinned sources. `RUNTIME-VERSIONS.txt` in that folder names the exact versions of all packages. The licence of every part, with
its text, is in `Contents/Resources/licences`; start with `LICENCES.txt` there. Nothing is installed on the customer's Mac outside the app and its data folder.

## Sources and checks

| Component | Version | Source and check | Licence | Why |
|---|---|---|---|---|
| CPython (python-build-standalone, `aarch64-apple-darwin`, install_only) | 3.12.16, release 20261211 | github.com/astral-sh/python-build-standalone; SHA-256 checked against the release's `SHA256SUMS` before extraction | PSF-2.0; the libraries inside it (OpenSSL Apache-2.0, SQLite public domain, Tcl/Tk and others) are listed in `licences/index.json` | Relocatable Python that needs nothing installed; 3.12 because `authority.py`/`render.py` need 3.12 syntax |
| mlx, mlx-metal | 0.32.5 (macOS 14 wheels) | PyPI, binary wheels only | MIT | Apple's array framework for Apple silicon |
| mlx-lm | 0.32.2 | PyPI | MIT | Loads and runs text models |
| mlx-vlm | 0.8.1 | PyPI | MIT | Loads and runs text-and-picture models; brings scipy, datasets, fastapi and others |
| transformers / tokenizers / safetensors / sentencepiece / tiktoken | 5.25.1 / 0.23.3 / 0.8.0 / 0.2.3 / 0.14.0 | PyPI | Apache-2.0 / Apache-2.0 / Apache-2.0 / Apache-2.0 / MIT | Tokenizers and chat templates; `trust_remote_code` is never enabled |
| huggingface-hub | 2.7.0 | PyPI | Apache-2.0 | Used by the MLX loaders for local folders only; the catalog and downloads use DENBOX's own HTTPS code (`models.py`) |
| pyobjc-core and frameworks (Cocoa, Quartz, Vision, WebKit) | 13.1 | PyPI | MIT | The native window, menus, OCR |
| pillow, pypdf, defusedxml, python-docx, openpyxl, python-pptx, reportlab, xlsxwriter | see RUNTIME-VERSIONS.txt | PyPI | permissive (HPND, BSD, PSF, MIT) | Reading attachments, making documents |
| lxml | 6.2.1 | PyPI | BSD-3-Clause; contains GNU libiconv 1.18, LGPL-2.1 or later (see below) | Needed by python-docx and python-pptx to read and write Word and PowerPoint files |
| certifi, tqdm | see list | PyPI | MPL-2.0, tqdm partly MIT (unmodified files) | TLS roots / progress, pulled in by dependencies |
| dmgbuild, ds-store, mac-alias | 2.0.0 / 1.3.4 / 2.2.4 | PyPI; github.com/dmgbuild | MIT | Build machine only (disk image layout); not in the app |

All packages were installed with `--only-binary=:all:` (no source builds, no setup scripts run). The build refuses
any wheel tagged for a macOS newer than 14.

## Not included

- **oMLX** (the owner's runtime for the Qwen4 checkpoint): no public source or package could be found, and the app
  states "All rights reserved". It is used only when already installed on the Mac, never shipped.
- Whisper (speech), FLUX (pictures), LTX (video): optional engines from the owner's existing installation; linked
  when present, otherwise those features say they are not installed.

## Left out of the packages (since 0.16.3)

`package/runtime.command` takes these out after installing. `package/licences.py` stops the build if one of them is in the app again.

| Left out | Why | What no longer works |
|---|---|---|
| opencv-python 5.0.0.93 | It contains FFmpeg, x264, x265, vid.stab and Rubber Band. These libraries say of themselves that they are under the GPL (FFmpeg: "GPL version 3 or later") | Models of the type `multi_modality` (Janus, DeepSeek-VL); MiniCPM-OCR only if its settings turn on `adaptive_small_image_upsize`, which the published model does not. mlx-vlm still names it as required, on purpose we do not follow that |
| reportlab's own fonts | One is under the GPL; 16 are marked "Adobe Systems … All Rights Reserved" without a permission in the package | Nothing: the app uses the fonts of macOS |
| scipy.odr with libgfortran, libquadmath and libgcc_s | libquadmath is under the LGPL, the GCC libraries under the GPL 3 with GCC's exception; only `scipy.odr` uses them | Curve fitting with `scipy.odr`, which nothing in the app uses |
| D1 of Liquid AI in mlx-vlm (`d1`, `d1_omni`, `d1_lfm3_vl`, `d1_lfm3_omni`, `decide.py`) | `d1_lfm3_vl` is under the LFM Open License v1.0, which licenses commercial use only below a yearly revenue of 10 million US dollars; `d1` and `d1_omni` say they were taken from the publisher's code and name no licence; the others need these | D1 models. Other LFM models work: their code is under Apache-2.0 |
| Sapiens2 in transformers and mlx-vlm | Sapiens2 License: may be passed on only under the same terms, with a list of forbidden uses | Sapiens2 models, which make image maps and do not chat |
| `tipsv2_dpt` in transformers | Not because of its licence (Apache-2.0): it needs the Sapiens2 code | TIPSv2 depth models, which do not chat |
| PortAudio for Windows, web page of mlx-audio | Not used on a Mac or by the app | Nothing |

## Licences

The app contains the licence texts of its parts. How this is kept true:

- `licences/index.json` names every package, every native file, the libraries inside them and the parts of the page, each with version,
  licence and text. `licences/rust.json` does the same for the Rust libraries. The texts are in `licences/texts`, each taken from the version that is in the app where that
  version is known, with its address and SHA-256 in the list. What could not be found is listed there under `incomplete`, and in
  [THIRD_PARTY_NOTICES.md](../THIRD_PARTY_NOTICES.md).
- `package/build.command` runs `package/licences.py`, which copies all texts into the app. It needs no network. It **stops the build** when a package, a
  native file or a part of the page is new or missing, when a text is missing or changed, when something that was left out is back, or when a package with
  foreign libraries inside has another version than the list. The versions of all packages are fixed by `package/runtime-constraints.txt`.
- **What it does not see:** a native file with other content under the same name; and, inside a package that is on the list, Python code or JavaScript with a
  licence of its own, a licence file in such a folder, or packed files. D1 and Sapiens2 came in that way. Whoever raises the version of mlx-vlm, mlx-audio or
  transformers must look through the new version for these.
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

`build/runtime/bin/python3 -I package/sbom.py [output.json]` writes a CycloneDX 1.5 JSON list: Python itself, its packages, the libraries inside
them and the parts of the page, with version and licence. `package/build.command` calls it, and the release page has the file. For
0.16.3 it lists 109 components with 1,033 more inside them. The licences are those the publishers name, not a legal review.

# Third-party notices

DENBOX AI's own code is under the [MIT License](LICENSE), Copyright (c) 2026 Lochan Pokharel. That licence covers
only the project's own code. Denbo's artwork (drawings, pictures, animations, 3D model) is not under it: Copyright (c) 2026
Lochan Pokharel, all rights reserved. You may pass on unchanged copies of DENBOX AI, of its source code and of its website with Denbo in them. Any other use of the artwork needs permission.
See [docs/ARTWORK-LICENSE.md](docs/ARTWORK-LICENSE.md). Everything below keeps its own licence.

**Where the texts are.** In this repository: `vendor/` and `licences/`. In the app: `Contents/Resources/licences`
(in Finder, right-click DENBOX AI, "Show Package Contents"). `LICENCES.txt` there names every part with its version,
its licence, the file with the text, and where that text comes from. What we could not find is listed under
"Known gaps" below.

## The page (`vendor/`)

| Component | Version | Licence | Licence text |
|---|---|---|---|
| highlight.js (`@highlightjs/cdn-assets`) | 11.12.0 | BSD-3-Clause | `vendor/cdn-assets.license` |
| KaTeX | 0.19.1 | MIT | `vendor/katex.license` |
| KaTeX's fonts in `vendor/fonts/` | 0.19.1 | SIL Open Font License 1.1 | `licences/texts/katex/` |
| Lucide icons | 1.91.0 | ISC, parts MIT (Feather) | `vendor/lucide.license` |
| marked | 18.4.1 | MIT, parts BSD-3-Clause (Markdown) | `vendor/marked.license` |
| DOMPurify | 3.5.1 | MPL-2.0 or Apache-2.0 (used under Apache-2.0) | `vendor/LICENSE`, `vendor/LICENSE-MPL` |

These files are unmodified upstream releases. The matching `vendor/*.npm` files record each package's published metadata.

## The Python runtime inside the app

The app contains Python 3.12.16 (python-build-standalone) with 87 packages, built by `package/runtime.command`. Python,
the packages, and the libraries built into them (for example OpenSSL, SQLite, FreeType, Apache Arrow's parts and about 600
Rust libraries) are listed one by one in `licences/index.json` and `licences/rust.json`, and in the app in `LICENCES.txt`. Most are
under the MIT, BSD, Apache-2.0, ISC, Zlib or Unicode licences. [docs/DEPENDENCIES.md](docs/DEPENDENCIES.md) says what the main ones are
for. These need more than their text:

### GNU libiconv 1.18, under the GNU Lesser General Public License 2.1 or later

- **Where it is:** built into two files of the package lxml 6.2.1 (`lxml/etree…so` and `lxml/objectify…so`), as published on
  PyPI. The app uses lxml to read and write Word and PowerPoint files. We changed neither of them.
- **Text:** `licences/texts/lgpl/libiconv-COPYING.LIB`.
- **Source:** on the page of each release, from 0.16.3 on, beside the app: `libiconv-1.18.tar.gz` (first published at
  https://ftp.gnu.org/pub/gnu/libiconv/) and `lxml-6.2.1.tar.gz` (first published at https://pypi.org/project/lxml/6.2.1/).
  Both are unchanged; their SHA-256 is in `SHA256SUMS.txt`.
- **Using a changed libiconv:** lxml's archive contains its build script, `buildlibxml.py`, which builds libiconv, zlib, libxml2 2.14.6 and
  libxslt 1.1.43 and puts them into lxml. One small file that the script asks for is missing in that archive: lxml's correction for
  libxml2, `libxml2-2.14.6-backport1.patch`. We include it from lxml's repository (tag `lxml-6.2.1`) in `licences/texts/lxml/`. The
  finished `lxml` folder can take the place of the one in the app; the app then has to be signed again on that Mac
  (`codesign --force --deep --sign - "DENBOX AI.app"`). We have not tried this build ourselves. You may change these parts for your own use and
  take them apart to find mistakes in such a change.

### Files under the Mozilla Public License 2.0

certifi, tqdm (parts of it), the Public Suffix List inside Tcl, and the Rust libraries `colored` 3.1.1 and `option-ext` 0.2.0. All are
unchanged. Text: `licences/texts/general/MPL-2.0.txt`. Source: https://github.com/certifi/python-certifi, https://github.com/tqdm/tqdm,
https://github.com/publicsuffix/list, https://crates.io/crates/colored/3.1.1, https://crates.io/crates/option-ext/0.2.0.

### Model code under OpenMDW 1.1

The code for NVIDIA's Nemotron models in mlx-vlm and mlx-audio. The text is included: `licences/texts/mlx_vlm/openmdw-1.1.txt`.

## The engine for GGUF models

GGUF models run in `llama-server` from [llama.cpp](https://github.com/ggml-org/llama.cpp) 1.2.0, Copyright (c) 2023-2026 The ggml
authors, MIT (`vendor/llama.license`). `package/llama.command` builds it from the unchanged source, without llama.cpp's web page and without
encryption for the network (TLS), which DENBOX AI does not need. It contains cpp-httplib, nlohmann/json, Wuffs, miniaudio, xxHash and other parts under their
own licences: MIT, BSD-2-Clause, Apache-2.0 or MIT, and the public domain. They are listed one by one in `licences/index.json` and in the app in
`LICENCES.txt`; the texts are in `licences/texts/llama`.

## Known gaps

- **objc2, block2, dispatch2** (ten Rust libraries by one publisher, inside hf-xet and kernels): the publisher gives a note that names the licences
  (MIT, or a choice of Zlib, Apache-2.0 and MIT), but no licence text. The note is included.
- **L-BFGS-B in SciPy:** SciPy's list names the BSD-3-Clause licence and points to a file that SciPy 1.18.1 does not contain.
- **Moshi and Mimi code in mlx-audio:** its files point to a licence file that the package lacks. We include the one from the publisher's
  repository, but do not know which version the code was copied from.
- **PortAudio in sounddevice:** the library does not say exactly which version it is. We include the text of version 19.7.0.

## Correction for 0.16.0, 0.16.1 and 0.16.2

The notices of these versions were wrong in these points:

- They said that OpenCV's FFmpeg libraries were under the LGPL-2.1. These libraries say of themselves "GPL version 3 or later". From
  0.16.3 on the app contains neither OpenCV nor FFmpeg.
- They said that the app contained every licence text. It contained the packages' own licence files and a list of names. Texts for
  the page, for some packages and for many libraries inside packages were missing.
- They gave the MIT licence for KaTeX's fonts. The fonts say that they are under the SIL Open Font License 1.1.
- They did not name the fonts inside reportlab, or the code for D1 and Sapiens2. All of these are left out from 0.16.3 on.

## Correction for 0.16.3

Four licence texts in 0.16.3 were not those of the versions it contains. They came from the publisher of the Python build, who keeps older copies:

- **libffi 3.8.3** and **Expat 2.11.0**: the text had an older year in the copyright line (2019 instead of 2026, 2022 instead of 2025).
- **mpdecimal 4.0.0**: the same (2020 instead of 2024), and two small differences in layout and quotation marks.
- **bzip2 1.0.8**: the text of version 1.0.6, with an older year (2010 instead of 2019), address and version line.

The conditions are the same in both. The next version has the text of exactly the version inside, and names the versions of libffi and mpdecimal,
which 0.16.3 called "not stated".

## AI models

No model weights are in this repository or in the app. Models are downloaded by the person using the app, from their
publishers, and each model keeps its publisher's licence. The model page shows the licence a model declares; read it
before use. A model that ships its own code is never run.

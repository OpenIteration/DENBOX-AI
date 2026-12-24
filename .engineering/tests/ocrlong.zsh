#!/bin/zsh
# tests/test_ocr.py on large pages, each question to Apple Vision asked anew. About a minute on a fast Mac, over ten on a GitHub runner; check.command runs the short form.
set -eu
cd "${0:A:h:h:h}"
exec build/runtime/bin/python3 -I tests/test_ocr.py long

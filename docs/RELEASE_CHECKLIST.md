# Release checklist

One table for each version. A point counts only when the command was run on the commit that gets the tag, and its last lines were read. How the
workflow builds and publishes: [RELEASING.md](RELEASING.md). `V` is the version, `PY` is `build/runtime/bin/python3`.

## 1. Before the tag

| # | Point | Command | What has to be seen |
|---|---|---|---|
| 1 | One clean commit | `git status --short; git rev-parse HEAD` | no line, then the commit; everything below is run on it |
| 2 | Program and page belong together | `cmp release.py studio.py; $PY -I bundle.py; git status --short` | nothing |
| 3 | All unit and integration tests | `./check.command` | exit 0, no line "NOT CHECKED" |
| 4 | The same on a small Mac's figures | the Python tests of `check.command` with 8 GB, 8 cores in place of this Mac's readings | every one passes. This is a simulation, not a small Mac |
| 5 | The real window | `./stage.command <suite>` for smoke, chats, more, verify, tools, away, voice, agent, code, legal, attach, health, support, firstrun, newcomer; `.engineering/tests/regression.py` for all | each ends with PASS |
| 6 | The recommended model, really loaded | `$PY -I tests/qualify_mlx.py --gpu` (needs the model; nobody else may use the graphics chip) | PASS, and what it cannot do stands in MODEL_COMPATIBILITY.md |
| 7 | Nothing private in the source | `git ls-files -z \| xargs -0 $PY -I package/scan_release.py` | "0 findings, 0 unreadable" |
| 8 | Licence texts are complete, nothing under the GPL | `$PY -I package/licences.py check build/runtime; $PY -I package/gpl.py build/runtime` | no line "new native file", the known gaps are those in THIRD_PARTY_NOTICES.md |
| 9 | The image | `package/build.command V` | "Built dist/DENBOX AI.app and …"; `dist/…dmg.sha256` |
| 10 | The image as a person gets it | `$PY -I .engineering/tests/package/inspect_image.py dist/DENBOX-AI-V-macOS-arm64.dmg --launch` | 0 failed; the program files equal this branch |
| 11 | New installation, update over the last public version, way back, removal, restored backup | `$PY -I .engineering/tests/package/journey.py <last public>.dmg dist/DENBOX-AI-V-macOS-arm64.dmg` | PASS. With a made-up home folder on the same Mac: a simulation, not a new user |
| 12 | Nothing private in the image | mount it, then `$PY -I package/scan_release.py <mounted folder>` | "0 findings" |
| 13 | What people read is true | read `docs/RELEASE-V.md`, the README, `package/READ ME FIRST.txt` and KNOWN_ISSUES.md beside the running app | every sentence was seen, or says that it was not tested |
| 14 | A Mac that never had the app; another user; macOS 14; 8 or 16 GB; what macOS says about the download | docs/CUSTOMER_INSTALL_TESTS.md, by a person | needs other Macs. If not done, the notes say so |
| 15 | Signature | `security find-identity -v -p codesigning` | with a Developer ID: `spctl` accepts app and image. Without: it can only be a Developer Preview |
| 16 | The owner has said yes to publishing this version | asked in words | the answer |

## 2. Publish

1. The date is in the tested commit already: the first heading of `docs/CHANGELOG.md` is `## V (developer preview) — YYYY-MM-DD` before point 1 above. What goes up has exactly the files that were tested: `git rev-parse <tested>^{tree} <public>^{tree}` shows one number twice. A later change, however small, means testing again.
2. Look before: `main` on GitHub is still the commit this one was made from, and there is no tag `vV`: `git ls-remote origin refs/heads/main refs/tags/vV`.
3. **This makes it public.** Main and tag together, or nothing:
   `git tag -a vV -m "DENBOX AI vV"`, then `git push --atomic origin 'vV^{commit}:refs/heads/main' refs/tags/vV`. Never with force.
4. The tag starts `release.yml`. Choose the run by its tag: `gh run list -w release.yml -b vV -L 1`, then `gh run watch <number> --exit-status`.

## 3. After it

| # | Point | Command | What has to be seen |
|---|---|---|---|
| 17 | All four jobs | `gh run view <number>` | validate, build, publish and verify are green |
| 18 | The files of the page | `gh release view vV --json isPrerelease,assets` | pre-release; image, SBOM, SHA256SUMS.txt, BUILD_VERIFICATION.md, RELEASE_NOTES.md, THIRD_PARTY_NOTICES.md and the two source archives |
| 19 | The public download, without signing in | `curl -fLO` of the image and `SHA256SUMS.txt`, then `shasum -a 256 <image>` | the same number as in `SHA256SUMS.txt`, in `BUILD_VERIFICATION.md` and in GitHub's own digest: `gh api repos/{owner}/{repo}/releases/tags/vV --jq '.assets[]\|[.name,.size,.digest]\|@tsv'` |
| 20 | The public image does what the tested one did | points 10, 11 and 12 with the downloaded image | the same results. Its number differs from the image built here, because GitHub builds its own |
| 21 | The website names this version and its number | open it without signing in | version, size and SHA-256 are those of point 19 |

## 4. The way back

- **Before the push of step 3:** `git tag -d vV`. Nothing was public.
- **The run stops, nothing is published:** if it was the network or a missing Mac, `gh run rerun <number> --failed`; the draft is used again. If a test, a text or the build is wrong, correct it
  as the next version. A pushed tag is never moved or deleted, and nothing is uploaded by hand.
- **`verify` finds a wrong file:** the workflow turns the release into a draft by itself. If it only got no answer, the release stays public; run that job again.
- **A fault is found later:** `gh release edit vV --draft` takes the download away at once. Then correct it as the next version. Anybody who has it already keeps it, and the
  app tells nobody, so say it on the release page and the website.
- **On a person's Mac:** quit, drag the earlier version over the app. The data stays (point 11 tries this).

## 0.17.0

The results are filled in with the version after it, because nothing is changed any more in what was tested. Until then every point counts as open here.

| # | Result | Seen on |
|---|---|---|
| 1 to 13 | open | |
| 14 | not done: there is no other Mac | the notes say so |
| 15 | no Developer ID: a Developer Preview | |
| 16 to 21 | open | |

## Older notes
- Do not publish images 0.9.0 to 0.10.0: they name the folder they were built in. The build stops now if that happens.
- Support page: nine codes verified, BTC default; a Stripe link is tested in test mode first.

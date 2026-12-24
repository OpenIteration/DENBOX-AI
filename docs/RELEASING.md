# Releasing DENBOX AI

Releases are built, checked, uploaded and verified by `.github/workflows/release.yml`. Nobody drags a
disk image into a browser.

The points to check before and after, each with its command, the push itself and the way back: [RELEASE_CHECKLIST.md](RELEASE_CHECKLIST.md).

## Steps

1. On `main`, add `docs/RELEASE-<version>.md` (the public release notes) and change the first
   `docs/CHANGELOG.md` heading from `## <version> (development) — unreleased` to its release form, for example
   `## 0.17.0 (developer preview) — 2027-01-10`.
2. Optional rehearsal: Actions → release → Run workflow, with an existing tag and "dry run" ticked. It builds,
   scans and inspects, keeps the files as a run artifact for 30 days, and publishes nothing.
3. Create and push the tag `v<version>` on that `main` commit (in GitHub Desktop: History → right-click the
   commit → Create Tag…, then Push). The workflow starts on its own.

## What the workflow does

| Job | Checks |
|---|---|
| validate | tag is `vMAJOR.MINOR.PATCH` or has a `-suffix`; tag commit is on `main`; released CHANGELOG entry and `docs/RELEASE-<version>.md` exist; no published release for the tag |
| build | clean Apple silicon runner; source archives of libiconv and lxml from fixed addresses with a fixed SHA-256 (`package/sources.py`; a missing or different one ends the run); unit tests; app and disk image; 37-point image inspection with a real launch; secret and privacy scan of source and app (`package/scan_release.py`); signature decides the channel; `SHA256SUMS.txt`, SBOM, `BUILD_VERIFICATION.md` |
| publish | draft release, reused if an earlier run stopped part-way; uploads retried 3 times; a different or unfinished asset in the draft is replaced; every asset's size and SHA-256 compared with GitHub's record before publishing |
| verify | anonymous download of the public disk image and the two source archives, checksums, `hdiutil verify`, mount, app version, signature; if something is wrong the release is turned back into a draft. If GitHub only gives no answer (after 5 minutes of tries for the files), the job ends in red and the release stays public |

## Channels

- **Stable** only when the app has a Developer ID signature, a stapled notarization ticket, and the tag
  has no suffix. It is marked as the latest release.
- **Developer Preview** for everything else. It is a GitHub pre-release, never marked latest, with
  "(Unsigned / Not Notarized)" in its title, and its notes must link https://support.apple.com/en-us/102445.

Today every release is a Developer Preview: signing needs an Apple Developer Program membership (see
`docs/SIGNING.md`). When one exists, adding signing to the build job is the next change.

## Credentials

The workflow uses only the run's own `GITHUB_TOKEN`, with write access only in the publish and verify
jobs. No personal token or signing secret is stored. The publish job runs in the `release` environment.
The owner can add required reviewers to that environment (Settings → Environments → release) so a person
approves each publication.

## Recovery

- **Upload failed or a run stopped:** re-run the failed jobs. The draft is reused, uploaded files with the
  right SHA-256 are kept, and the rest are uploaded again.
- **Post-publication check could not be finished** ("stays public" in its error): nothing wrong was found. Run the verify job again.
- **Post-publication check found something wrong:** the release is already a draft again. Fix the cause and release a
  new version. A published version is never overwritten.
- **Secret found:** the run stops before anything is uploaded. The log names the file and the kind of
  secret, never the value. Remove it, rotate it if it was real, and tag a new version.

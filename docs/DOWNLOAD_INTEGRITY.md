# Download integrity

The same steps hold for an MLX model and for one variant of a GGUF model (docs/MODEL_HUB.md, "Variants").

1. **Pinned revision.** Details come from `/api/models/{repo}/revision/{rev}?blobs=true`; the download uses the
   40-character commit it returns, never `main`, so files cannot change during or after the download. An answer for another commit is refused.
2. **HTTPS to huggingface.co only.** Redirects must stay on HTTPS; the token is dropped when the host changes
   (files are served from a CDN). Other hosts and plain HTTP are refused.
3. **Disk space.** Free space must exceed the remaining bytes plus 6 GB before starting, because with less than 5 GB of 2^30 bytes no model is started afterwards. A download stops when less than 1 GB is left, or when the
   disk is full; what arrived is kept, and it can be resumed.
4. **Staging.** Files go to `models/.partial/…`; nothing in `models/` is touched until everything is verified. A revision that is already here is not downloaded again,
   except one that failed its test; if that download is ended, the copy from before is still in the list.
5. **Resume.** A paused or interrupted file continues with an HTTP `Range` request. If the server does not answer
   `206`, that file restarts from zero. Up to 6 attempts per file with exponential backoff and jitter; `429` and `5xx`
   are retried, `401/403/404` are not.
   **Only the original revision.** The record of a download keeps its commit, its variant and the name, size and checksum of every file. Resuming
   asks for that commit again, also if the publisher has a newer one, and is refused if the list of files is no longer the same. An answer
   is refused at once if its `Content-Range` or `Content-Length` says another size, or if more bytes come than the file has.
6. **Verification of every file.** Size must match. Large files: SHA-256 must equal the LFS `sha256` published in the
   repository at that commit. Small files: git blob SHA-1 must equal the published blob id. Safetensors headers are
   parsed and the data length checked; JSON files must parse. A mismatch deletes the file and fails the download. A GGUF file without a
   published SHA-256 is not offered. Pause and Cancel also work while files are checked.
   **GGUF:** the doctor then reads the headers (docs/MODEL_COMPATIBILITY.md). A model it refuses is not installed, although its files are as
   published; a picture part that does not fit is left out, and the model is text only.
7. **Atomic promotion.** Anything in the folder that is not a checked file is removed, then one `os.replace` moves it into place. Two variants of
   one repository have a folder each (`<owner>__<name>--<variant>@<commit12>`).
8. **Test answer.** The model is loaded in a separate process under the GPU lock and asked for a one-word reply; only
   then is it `READY`.

What this proves: the files are exactly what the repository published at that commit. What it does not prove: who
published them. Hugging Face checksums are not publisher signatures, and the app does not claim otherwise.

Tested offline with crafted files (`tests/test_models.py`: corrupt shard, truncated and padded safetensors, wrong blob
id, refused hosts; `tests/test_downloads.py`: GGUF variants, pause, cancel, cut connections, changed files, corruption, full disk, all with a
stand-in for Hugging Face) and, for MLX only, with real downloads (see CUSTOMER_INSTALL_TESTS.md).

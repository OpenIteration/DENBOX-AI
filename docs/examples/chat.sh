#!/bin/sh
# One question to the local API with curl. Before: export DENBOX_KEY=…  (denbox keys new curl)
URL="${DENBOX_URL:-http://127.0.0.1:11633}"
# The key goes in through a file handle, so that no other program sees it in the list of processes.
printf 'header = "Authorization: Bearer %s"\n' "$DENBOX_KEY" | curl --silent --show-error --fail-with-body --config - "$URL/v1/chat/completions" \
  --header 'Content-Type: application/json' \
  --data '{"model": "denbox", "max_tokens": 200, "messages": [{"role": "user", "content": "Name three colours."}]}'

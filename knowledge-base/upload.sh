#!/usr/bin/env bash
#
# Uploads every note in this folder into the app's document library, preserving
# the folder layout. Uploading eighteen files by hand through the UI is tedious;
# this does it in one pass.
#
# Usage:  ./knowledge-base/upload.sh [base-url]
#         base-url defaults to http://localhost:8000
#
set -uo pipefail

BASE_URL="${1:-http://localhost:8000}"
KB_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

if ! curl -sf -o /dev/null "$BASE_URL/api/health"; then
  echo "No backend responding at $BASE_URL"
  echo "Start it with:  cd backend && source .venv/bin/activate && uvicorn app.main:app --port 8000"
  exit 1
fi

uploaded=0
failed=0

# README.md is documentation about the corpus, not study material, so it is
# skipped to keep the retrievable content clean.
while IFS= read -r file; do
  rel="${file#"$KB_DIR"/}"
  folder="$(dirname "$rel")"
  [ "$folder" = "." ] && folder=""

  response=$(curl -s -F "file=@$file" -F "folder=$folder" "$BASE_URL/api/library/upload")

  if printf '%s' "$response" | grep -q '"ok":true'; then
    # Anchored inside the "doc" object: the response also carries a cumulative
    # library total under "stats", which a looser match would pick up instead.
    chunks=$(printf '%s' "$response" | sed -n 's/.*"doc":{[^}]*"chunks":\([0-9]*\).*/\1/p')
    printf '  ok    %-58s %s chunks\n' "$rel" "${chunks:-?}"
    uploaded=$((uploaded + 1))
  else
    printf '  FAIL  %-58s %s\n' "$rel" "$response"
    failed=$((failed + 1))
  fi
done < <(find "$KB_DIR" -name '*.md' ! -name 'README.md' | sort)

echo
echo "Uploaded $uploaded file(s), $failed failure(s)."
points=$(curl -s "$BASE_URL/api/library/collection" | sed -n 's/.*"points":\([0-9]*\).*/\1/p')
echo "Collection now holds ${points:-?} vectors."
echo "Open the Vector DB panel from the header to inspect them."

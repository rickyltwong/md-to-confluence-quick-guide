#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
ROOT_DIR="$(dirname "$SCRIPT_DIR")"
ENV_FILE="${ROOT_DIR}/.env"
STAGE_DIR="${ROOT_DIR}/.confluence-stage"
MANIFEST_FILE="${STAGE_DIR}/.publish-order.txt"

if [ -f "$ENV_FILE" ]; then
  set -a
  # shellcheck source=/dev/null
  source "$ENV_FILE"
  set +a
fi

: "${CONFLUENCE_PAT:?Set CONFLUENCE_PAT in .env or environment}"
: "${CONFLUENCE_URL:?Set CONFLUENCE_URL in .env or environment}"

if ! command -v mark &>/dev/null; then
  echo "mark is not installed. Run: bash scripts/install_mark.sh ~/.local/bin" >&2
  exit 1
fi

DRY_RUN=""
if [ "${1:-}" = "--dry-run" ]; then
  DRY_RUN="--dry-run"
  echo "DRY RUN MODE -- no changes will be made to Confluence"
fi

# Stage docs/ with injected mark headers (source files untouched)
python3 "$SCRIPT_DIR/inject_headers.py" --output-dir ".confluence-stage"

cleanup() { rm -rf "$STAGE_DIR"; }
trap cleanup EXIT

echo "Publishing docs to Confluence at ${CONFLUENCE_URL}..."

cd "$ROOT_DIR"

MARK_OPTS=(
  --base-url "$CONFLUENCE_URL"
  -p "$CONFLUENCE_PAT"
  --continue-on-error
  --minor-edit
  --insecure-skip-tls-verify
)
[ -n "$DRY_RUN" ] && MARK_OPTS+=("$DRY_RUN")

# Publish from staging directory, not source docs/.
# Prefer deterministic file order to avoid orphan/sibling pages when parents don't exist yet.
if [ -f "$MANIFEST_FILE" ]; then
  while IFS= read -r rel; do
    [ -z "$rel" ] && continue
    echo "mark --files .confluence-stage/${rel}"
    mark "${MARK_OPTS[@]}" --files ".confluence-stage/${rel}"
  done < "$MANIFEST_FILE"
else
  # Back-compat fallback: publish in parent-first passes (less deterministic than manifest)
  PATTERNS=(
    '.confluence-stage/index.md'
    '.confluence-stage/**/index.md'
    '.confluence-stage/**/*.md'
  )

  for pattern in "${PATTERNS[@]}"; do
    echo "mark --files ${pattern}"
    mark "${MARK_OPTS[@]}" --files "$pattern"
  done
fi

echo "Done."

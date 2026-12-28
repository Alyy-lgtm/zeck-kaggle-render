#!/bin/bash
# Push the render kernel to Kaggle.
# Usage: ./scripts/submit.sh [kernel-slug]
#   kernel-slug is optional here — the push uses the "id" in
#   kernel/kernel-metadata.json. If you pass a slug, it is checked
#   against that id (a mismatch is a warning, the metadata id wins).
#   You can also set KAGGLE_KERNEL_SLUG instead of passing an argument.
# Requires: kaggle CLI + ~/.kaggle/kaggle.json (chmod 600).
# Run from the repo root.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
KERNEL_SLUG="${1:-${KAGGLE_KERNEL_SLUG:-}}"

if ! command -v kaggle >/dev/null 2>&1; then
  echo "ERROR: kaggle CLI not found. Install it: pip install kaggle" >&2
  exit 1
fi
if [ ! -f "$HOME/.kaggle/kaggle.json" ]; then
  echo "ERROR: ~/.kaggle/kaggle.json not found." >&2
  echo "Create a token at kaggle.com (Account > API > Create New Token)," >&2
  echo "save it as ~/.kaggle/kaggle.json, then chmod 600 ~/.kaggle/kaggle.json." >&2
  echo "The token is NEVER in this repo." >&2
  exit 1
fi

cd "$ROOT/kernel"
META_ID="$(grep -o '"id": *"[^"]*"' kernel-metadata.json | head -1 | cut -d'"' -f4)"
if [ -n "$KERNEL_SLUG" ] && [ "$KERNEL_SLUG" != "$META_ID" ]; then
  echo "WARNING: slug '$KERNEL_SLUG' does not match kernel-metadata.json id '$META_ID'." >&2
  echo "Pushing with the metadata id." >&2
fi
echo "Pushing kernel: $META_ID"
kaggle kernels push
echo "Pushed. Watch it with: ./scripts/status.sh $META_ID --watch"

#!/bin/bash
# Check the render kernel status.
# Usage: ./scripts/status.sh <kernel-slug> [--watch]
#   <kernel-slug> is the "id" in kernel/kernel-metadata.json, e.g.
#   YOUR_KAGGLE_USERNAME/zeck-video-render-seg1.
#   You can also set KAGGLE_KERNEL_SLUG instead of passing an argument.
#   Without --watch: prints the status once and exits.
#   With --watch: polls every 3 min (max 150 min, the proven monitor
#   pattern) until COMPLETE — then auto-downloads via download.sh —
#   or ERROR / CANCELLED / FAILED.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
KERNEL_SLUG="${1:-${KAGGLE_KERNEL_SLUG:-}}"
MODE="${2:-}"

if [ -z "$KERNEL_SLUG" ]; then
  echo "Usage: $0 <kernel-slug> [--watch]" >&2
  echo "  e.g. $0 YOUR_KAGGLE_USERNAME/zeck-video-render-seg1 --watch" >&2
  echo "  or set KAGGLE_KERNEL_SLUG. The slug is the \"id\" in kernel/kernel-metadata.json." >&2
  exit 1
fi

if [ "$MODE" != "--watch" ]; then
  kaggle kernels status "$KERNEL_SLUG"
  exit 0
fi

# Watch loop: 50 x 180s = 150 min max.
for i in $(seq 1 50); do
  sleep 180
  S="$(kaggle kernels status "$KERNEL_SLUG" 2>&1)"
  echo "[$(date -u +%H:%M:%S UTC)] $S"
  if echo "$S" | grep -qi "COMPLETE"; then
    echo "KERNEL COMPLETE — downloading output..."
    "$ROOT/scripts/download.sh" "$KERNEL_SLUG"
    exit 0
  fi
  if echo "$S" | grep -qiE "ERROR|CANCELLED|FAILED"; then
    echo "KERNEL FAILED: $S" >&2
    exit 1
  fi
done
echo "TIMEOUT after 150 min — kernel still not finished" >&2
exit 2

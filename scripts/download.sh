#!/bin/bash
# Download the kernel output (frames-<segment>.zip) to ./output/.
# Usage: ./scripts/download.sh <kernel-slug> [outdir]
#   <kernel-slug> is the "id" in kernel/kernel-metadata.json, e.g.
#   YOUR_KAGGLE_USERNAME/zeck-video-render-seg1.
#   You can also set KAGGLE_KERNEL_SLUG instead of passing an argument.
#   outdir defaults to ./output/ (repo root).
# Download IMMEDIATELY when a kernel finishes — Kaggle sessions die
# and wipe /kaggle/working, and the output is gone with them.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
KERNEL_SLUG="${1:-${KAGGLE_KERNEL_SLUG:-}}"
OUT="${2:-$ROOT/output}"

if [ -z "$KERNEL_SLUG" ]; then
  echo "Usage: $0 <kernel-slug> [outdir]" >&2
  echo "  e.g. $0 YOUR_KAGGLE_USERNAME/zeck-video-render-seg1" >&2
  echo "  or set KAGGLE_KERNEL_SLUG. The slug is the \"id\" in kernel/kernel-metadata.json." >&2
  exit 1
fi

mkdir -p "$OUT"
kaggle kernels output "$KERNEL_SLUG" -p "$OUT"
echo "--- downloaded files:"
ls -la "$OUT"
echo "Verify: unzip the frames zip, count the frames (must equal FRAME_END - FRAME_START),"
echo "and open 2-3 frames to check they are not pink or blank before marking the segment done."

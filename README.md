# Zeck Kaggle Render — GPU render repo for Zeck-style 3D videos

A generic, reusable Kaggle GPU setup that renders a Zeck-style 3D video
from a packed Blender `.blend`. **One kernel push = one segment.**
Claude: you edit 5 config values, push, watch, download. Nothing
video-specific is hardcoded — the same repo renders any Zeck-style Short.

Based on the setup that actually rendered a 37 s Zeck-style Short
on Kaggle GPU (~2 h 10 m), and the proven segment-kernel pattern
(render in segments, checkpoint, zip, download immediately).

## Before you start (checklist)

- [ ] Kaggle account with GPU quota (free T4 x2, 30 h/week).
- [ ] Kaggle API token (`kaggle.json`) — see **Token** below. NEVER in this repo.
- [ ] A **PACKED** `.blend` — run `bpy.ops.file.pack_all()` before it leaves
      the local machine, or the renders come back **PINK**.
- [ ] The `.blend` hosted at a direct download URL, OR uploaded as a
      Kaggle dataset.
- [ ] The frame range for this segment (start / end) and a segment name.

## The token (read this first)

- The Kaggle API token is a `kaggle.json` file (username + key). It lives
  ONLY at `~/.kaggle/kaggle.json` (`chmod 600`) on the machine that runs
  the CLI. It is **NEVER** in this repo, NEVER in a commit, NEVER in a
  chat message, NEVER in a kernel.
- Get it from kaggle.com → Account → API → **Create New Token**.
  Download the file, move it to `~/.kaggle/kaggle.json`, `chmod 600`.
- If the token is lost or expired, create a new one on kaggle.com.
  Do NOT ask the user for a new token unless the CLI proves the current
  one is dead (`kaggle kernels status` returns 401/403) — and even then,
  403s are often transient Kaggle-side, so retry first.

## Exact steps (in order)

1. **Install the Kaggle CLI:** `pip install kaggle`
   (use a venv if your system pip is blocked — never `--break-system-packages`
   on system Python).
2. **Place the token:**
   `mkdir -p ~/.kaggle && cp <downloaded>/kaggle.json ~/.kaggle/kaggle.json && chmod 600 ~/.kaggle/kaggle.json`
   Verify it works: `kaggle datasets list` returns results.
3. **Edit `kernel/render.py` — CONFIG block only:**
   `BLEND_URL` (direct download link for your PACKED `.blend`)
   **or** `DATASET_SLUG` (a Kaggle dataset containing the `.blend`),
   plus `BLEND_FILENAME`, `FRAME_START`, `FRAME_END`, `SEGMENT`.
   `FRAME_END` is exclusive: `0`–`245` renders frames 0..244 (245 frames).
4. **Edit `kernel/kernel-metadata.json`:**
   `id` → `YOUR_KAGGLE_USERNAME/zeck-video-render-<segment>`,
   `title` → a matching title.
   If you use dataset mode, add the dataset slug to `dataset_sources`
   AND set `DATASET_SLUG` in `render.py` to the same slug.
5. **Push:** `./scripts/submit.sh`
   (or `cd kernel && kaggle kernels push`). Note the kernel URL it prints.
6. **Watch:** `./scripts/status.sh <kernel-slug> --watch`
   (polls every 3 min; downloads automatically on COMPLETE).
   Or check once: `./scripts/status.sh <kernel-slug>`.
7. **Download:** `./scripts/download.sh <kernel-slug>`
   (saves the frames zip to `output/`).
8. **Verify:** unzip, count the frames (must equal
   `FRAME_END - FRAME_START`), open 2–3 frames and check they are not
   pink or blank. Only then mark the segment done.
9. **Next segment:** change ONLY `FRAME_START` / `FRAME_END` / `SEGMENT`
   in `render.py` and the `id` / `title` in `kernel-metadata.json`,
   then repeat from step 5. **Never re-render a finished segment.**

## The Kaggle queue caveat (important)

- Kaggle kernels can **QUEUE for hours** before they start. Only **2 GPU
  sessions** are allowed per account. Kaggle is NOT always fast — a kernel
  can sit QUEUED for 5+ hours with zero movement.
- Do NOT re-push blindly if it queues — that just adds another queued
  kernel and burns quota when it eventually runs. Check status, wait,
  and only cancel / re-push if the user says so.
- If the queue is dead, the fallback is local CPU or Colab — ask the user,
  don't silently switch.

## Render settings (proven — do not change)

- **Blender 4.2.23** (exact), **Cycles**, **540×960**, **8 samples**,
  **OpenImageDenoise ON**, low bounces
  (max 4 / diffuse 2 / glossy 2 / transmission 0 / volume 0 / transparent 2),
  **30 fps**, **GPU via CUDA**.
- Why 540×960 + 8spp: verified clean (zero speckle on skin / wall) and fast
  on T4 (~1–3 s/frame vs ~15 s/frame local CPU). Frames are lanczos-upscaled
  to 1080×1920 at stitch time. Do NOT raise samples "for safety" —
  segments must match the approved stills exactly.

## Rules that must never be broken

- `bpy.ops.file.pack_all()` before the `.blend` leaves the local machine —
  unpacked blends render **PINK**.
- **ONE combined kernel run per segment; download the output IMMEDIATELY
  when it finishes** — Kaggle sessions die and wipe `/kaggle/working`.
- **Quota burns even idle** — prep everything locally first, GPU only for
  the render, stop right after.
- Token NEVER in the repo. No `.blend`, no video, no large binary in the repo.
- Never send a video you know is flawed. View every frame before delivery.

## How segments work

- Split the video into 2–3 segments (e.g. frames 0–244, 245–489, 490–734).
  One kernel push per segment. Only `FRAME_START` / `FRAME_END` / `SEGMENT`
  change between pushes. The zip is named `frames-<segment>.zip`.
- The render driver skips frames that already exist in the output folder,
  so re-running the same segment resumes instead of restarting — as long as
  the frames are still on disk. Kaggle wipes `/kaggle/working` when a
  session dies, so download each segment's zip immediately; a wiped session
  restarts that segment from `FRAME_START`.

## Troubleshooting

- **Kernel stuck in QUEUE for hours:** normal. Wait. Only 2 GPU sessions
  allowed — check if another kernel occupies a slot
  (`kaggle kernels list --mine`). Don't re-push.
- **Status ERROR:** read the kernel log on the Kaggle kernel page.
  Common causes: bad `BLEND_URL` (not a direct link), `.blend` not packed
  (PINK), out of quota.
- **PINK frames:** the `.blend` was not packed. Re-pack with
  `bpy.ops.file.pack_all()`, re-upload, re-push.
- **Frame count mismatch:** the assert in `render.py` fails the kernel —
  read the log, check the frame range against the `.blend`'s actual
  animation length.
- **`download.blender.org` blocked:** the script falls back to the Berkeley
  mirror (`mirrors.ocf.berkeley.edu`) automatically.
- **GPU not detected / `nvidia-smi` fails:** the kernel did not get a GPU —
  check `enable_gpu: true` in `kernel-metadata.json` and that the
  accelerator is GPU T4.
- **401 / 403 from the CLI:** the token may be dead — but 403s are often
  transient (Kaggle-side). Retry once, then create a fresh token on kaggle.com.

## File map

- `README.md` — this file.
- `kernel/kernel-metadata.json` — kernel template (edit `id` / `title`).
- `kernel/render.py` — the self-contained render kernel (edit the CONFIG block).
- `scripts/submit.sh` — push the kernel to Kaggle.
- `scripts/status.sh` — check status once, or `--watch` until it finishes.
- `scripts/download.sh` — download the frames zip to `output/`.
- `.gitignore` — keeps credentials, `.blend`, and outputs out of git.

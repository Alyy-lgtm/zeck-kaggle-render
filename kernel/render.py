#!/usr/bin/env python3
"""Generic Kaggle GPU render kernel for a Zeck-style 3D video.

WHAT IT DOES (one Kaggle run = one segment; everything happens in this
single script, because Kaggle sessions die and wipe /kaggle/working):
  1. Checks a GPU is present (nvidia-smi) — fails loudly if not.
  2. Installs Blender 4.2.23 (exact version — matches the approved stills).
  3. Gets the scene .blend — either a direct download URL (BLEND_URL)
     or a Kaggle dataset (DATASET_SLUG).
  4. Renders frames FRAME_START .. FRAME_END-1 with Cycles on the GPU,
     skipping frames that already exist on disk (checkpointing).
  5. Asserts the frame count, zips the frames to /kaggle/working/.

HOW TO USE (Claude: edit ONLY the CONFIG block below, then push):
  - Set BLEND_URL to a DIRECT download link for your PACKED .blend
    (run bpy.ops.file.pack_all() before uploading it, or the renders
    come back PINK), OR leave BLEND_URL empty and set DATASET_SLUG to
    a Kaggle dataset that contains the .blend at its root.
  - Set FRAME_START / FRAME_END to this segment's frame range.
    FRAME_END is EXCLUSIVE: 0-245 renders frames 0..244 (245 frames).
  - Set SEGMENT to a short name for this segment (used in the zip name).
  - One kernel push = ONE segment. For the next segment, change only
    FRAME_START / FRAME_END / SEGMENT (and the kernel id in
    kernel-metadata.json) and push again. Never re-render a finished
    segment.

KERNEL TYPE: script. kernel-metadata.json must have:
  "kernel_type": "script", "code_file": "render.py",
  "enable_gpu": true, "enable_internet": true, "is_private": true.

Render settings below are the PROVEN ones (a 37 s Zeck-style Short, rendered on Kaggle
T4 in ~2h10m): Cycles, 540x960, 8 samples, OpenImageDenoise,
low bounces, 30 fps, GPU via CUDA. Frames are lanczos-upscaled to
1080x1920 at stitch time. Do NOT raise samples "for safety" — segments
must match the approved stills exactly.
"""

import glob
import os
import subprocess
import sys
import zipfile

# ================= CONFIG — EDIT THESE VALUES, NOTHING ELSE =================
# Scene input — use ONE of these two (BLEND_URL wins if both are set):
BLEND_URL = "https://example.com/YOUR_SCENE_PACKED.blend"  # DIRECT download link, not a preview page
DATASET_SLUG = ""  # e.g. "YOUR_KAGGLE_USERNAME/your-scene-dataset" (leave "" if using BLEND_URL)
BLEND_FILENAME = "scene-packed.blend"  # filename of the .blend (what the download is saved as / its name in the dataset)

# Frame range for THIS segment (FRAME_END is exclusive):
FRAME_START = 0
FRAME_END = 100
SEGMENT = "seg1"  # short name for this segment (used in the zip filename)

# Render settings (proven — do not change without a reason):
ENGINE = "CYCLES"
SAMPLES = 8
DENOISE = True
RES_X = 540
RES_Y = 960
FPS = 30
# =============================================================================

W = "/kaggle/working"
os.chdir(W)
os.makedirs("frames", exist_ok=True)


def run(*args):
    print(">", " ".join(str(a) for a in args)[:200], flush=True)
    subprocess.run(args, check=True)


# --- Blender driver (embedded: a Kaggle script kernel is ONE file, so the
# --- driver is written out at runtime, the segment-kernel pattern) ---
BLENDER_DRIVER = r'''
import bpy, os, sys
# argv after "--": blend, outdir, f_start, f_end, samples, res_x, res_y, fps, denoise
argv = sys.argv[sys.argv.index("--") + 1:]
blend, outdir = argv[0], argv[1]
f0, f1 = int(argv[2]), int(argv[3])
samples, rx, ry, fps = int(argv[4]), int(argv[5]), int(argv[6]), int(argv[7])
denoise = argv[8] == "1"
bpy.ops.wm.open_mainfile(filepath=blend)
sc = bpy.context.scene
sc.render.engine = 'CYCLES'
sc.cycles.samples = samples
sc.cycles.use_denoising = denoise
if denoise:
    sc.cycles.denoiser = 'OPENIMAGEDENOISE'
# Low bounces: simple direct-lit scene, big speedup, no visible change.
sc.cycles.max_bounces = 4
sc.cycles.diffuse_bounces = 2
sc.cycles.glossy_bounces = 2
sc.cycles.transmission_bounces = 0
sc.cycles.volume_bounces = 0
sc.cycles.transparent_max_bounces = 2
# GPU via CUDA (Kaggle T4).
prefs = bpy.context.preferences.addons['cycles'].preferences
prefs.compute_device_type = 'CUDA'
prefs.get_devices()
for d in prefs.devices:
    d.use = True
sc.cycles.device = 'GPU'
print("GPU devices:", [d.name for d in prefs.devices if d.use], flush=True)
sc.render.resolution_x = rx
sc.render.resolution_y = ry
sc.render.fps = fps
sc.render.image_settings.file_format = 'PNG'
os.makedirs(outdir, exist_ok=True)
for f in range(f0, f1):
    path = os.path.join(outdir, "f_%04d.png" % f)
    if os.path.exists(path):
        print("SKIP existing", path, flush=True)
        continue
    sc.frame_set(f)
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)
    print("rendered", path, flush=True)
print("DRIVER DONE", flush=True)
'''


def main():
    # 1. GPU check — fail loudly if there is no GPU (never silently
    #    render on CPU and burn quota).
    run("nvidia-smi", "--query-gpu=name,memory.total", "--format=csv")

    # 2. Install Blender 4.2.23 (exact version).
    blender_dir = os.path.join(W, "blender-4.2.23-linux-x64")
    blender = os.path.join(blender_dir, "blender")
    if not os.path.exists(blender):
        url = "https://download.blender.org/release/Blender4.2/blender-4.2.23-linux-x64.tar.xz"
        try:
            run("wget", "-q", url, "-O", "blender.tar.xz")
        except subprocess.CalledProcessError:
            print("download.blender.org failed — trying Berkeley mirror", flush=True)
            run("wget", "-q",
                "https://mirrors.ocf.berkeley.edu/blender/release/Blender4.2/blender-4.2.23-linux-x64.tar.xz",
                "-O", "blender.tar.xz")
        run("tar", "-xf", "blender.tar.xz")
    run(blender, "--version")

    # 3. Get the scene .blend.
    blend_path = os.path.join(W, BLEND_FILENAME)
    if BLEND_URL:
        print("downloading .blend from URL", flush=True)
        run("wget", "-q", "-O", blend_path, BLEND_URL)
    elif DATASET_SLUG:
        candidates = glob.glob(os.path.join("/kaggle/input", "*", BLEND_FILENAME))
        if not candidates:
            raise SystemExit(
                "DATASET_SLUG is set but %s was not found under /kaggle/input/. "
                "Check the slug and that the dataset is attached to the kernel "
                "(dataset_sources in kernel-metadata.json)." % BLEND_FILENAME)
        blend_path = candidates[0]
        print("using dataset .blend:", blend_path, flush=True)
    else:
        raise SystemExit("Set BLEND_URL or DATASET_SLUG in the CONFIG block.")
    print("blend:", blend_path, os.path.getsize(blend_path), "bytes", flush=True)

    # 4. Render this segment's frames.
    driver_path = os.path.join(W, "render_blend.py")
    with open(driver_path, "w") as fh:
        fh.write(BLENDER_DRIVER)
    outdir = os.path.join(W, "frames")
    run(blender, "-b", "--python-exit-code", "1", "-P", driver_path, "--",
        blend_path, outdir, str(FRAME_START), str(FRAME_END), str(SAMPLES),
        str(RES_X), str(RES_Y), str(FPS), "1" if DENOISE else "0")

    # 5. Verify the frame count, then zip for download.
    frames = sorted(glob.glob(os.path.join(outdir, "f_*.png")))
    expected = FRAME_END - FRAME_START
    print("FRAMES RENDERED:", len(frames), "expected", expected, flush=True)
    assert len(frames) == expected, \
        "frame count mismatch: %d vs %d" % (len(frames), expected)
    zip_path = os.path.join(W, "frames-%s.zip" % SEGMENT)
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_STORED) as z:
        for p in frames:
            z.write(p, os.path.basename(p))
    print("DONE:", zip_path, os.path.getsize(zip_path), "bytes", flush=True)
    print("Download it immediately — Kaggle sessions die and wipe /kaggle/working.", flush=True)


if __name__ == "__main__":
    main()

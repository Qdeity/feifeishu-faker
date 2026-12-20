"""Render views from the saved, editable Blender project.

Usage:
  blender -b furry_professor.blend --python scripts/render_views.py -- \
      --views front,side,back,beauty --resx 840 --resy 1200 --samples 48 \
      --prefix final --outdir renders

Only camera selection, output size and sampling are changed here.  Geometry,
materials, lights, the white studio and all three orthographic cameras come
from the reopened .blend file.
"""

import argparse
import os
import sys
import time
import bpy


def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--views", default="front,side,back,beauty")
    ap.add_argument("--resx", type=int, default=840)
    ap.add_argument("--resy", type=int, default=1200)
    ap.add_argument("--samples", type=int, default=48)
    ap.add_argument("--prefix", default="final")
    ap.add_argument("--outdir", default=None)
    ap.add_argument("--engine", default="CYCLES")
    ap.add_argument("--threshold", type=float, default=0.022)
    return ap.parse_args(argv)


def main():
    args = parse_args()
    here = os.path.dirname(os.path.abspath(__file__))
    project = os.path.dirname(here)
    outdir = args.outdir or os.path.join(project, "renders")
    if not os.path.isabs(outdir):
        outdir = os.path.join(project, outdir)
    os.makedirs(outdir, exist_ok=True)

    scene = bpy.context.scene
    scene.render.engine = args.engine
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.render.image_settings.compression = 20
    scene.render.use_file_extension = True
    if args.engine == "CYCLES":
        scene.cycles.samples = args.samples
        scene.cycles.use_denoising = True
        scene.cycles.use_adaptive_sampling = True
        scene.cycles.adaptive_threshold = args.threshold
        try:
            scene.cycles.denoiser = "OPENIMAGEDENOISE"
        except Exception:
            pass
        scene.cycles.device = "CPU"
    cameras = {
        "front": "CAM_Front",
        "side": "CAM_Side_LeftProfile",
        "back": "CAM_Back",
        "beauty": "CAM_Beauty_ThreeQuarter",
    }
    for view in [v.strip() for v in args.views.split(",") if v.strip()]:
        cam_name = cameras.get(view)
        if not cam_name:
            print("SKIP unknown view:", view)
            continue
        cam = bpy.data.objects.get(cam_name)
        if cam is None:
            print("MISSING camera:", cam_name)
            continue
        scene.camera = cam
        # Every orthographic panel uses exactly the same pixel canvas.  The
        # beauty view is the only intentionally different (perspective) extra.
        scene.render.resolution_x = args.resx
        scene.render.resolution_y = args.resy
        scene.render.filepath = os.path.join(outdir, f"{args.prefix}_{view}.png")
        t0 = time.time()
        bpy.ops.render.render(write_still=True)
        print(f"RENDERED {view}: {scene.render.filepath} in {time.time() - t0:.1f}s")


if __name__ == "__main__":
    main()

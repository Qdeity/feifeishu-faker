"""Create transparent silhouette overlays for iterative visual fitting (diagnostic only)."""
from pathlib import Path
import sys
from PIL import Image
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
PREFIX = sys.argv[1] if len(sys.argv) > 1 else "preview02"
ref = np.asarray(Image.open(ROOT / "reference" / "reference_threeview.jpg").convert("RGB"))
panels = {
    # tight bounding boxes of the *characters* (shadow excluded by construction)
    "front": (121, 19, 567, 803),
    "side": (669, 20, 1069, 802),
    "back": (1215, 19, 1665, 803),
}


def silhouette(rgb):
    return (rgb.min(axis=2) < 232) & ((rgb.max(axis=2).astype(int) - rgb.min(axis=2).astype(int)) < 45)


def crop_mask(mask):
    yy, xx = np.where(mask)
    return mask[yy.min(): yy.max() + 1, xx.min(): xx.max() + 1]


for name, box in panels.items():
    x0, y0, x1, y1 = box
    a = silhouette(ref[y0:y1, x0:x1])
    assert a[0].any() and a[-1].any()
    bimg = np.asarray(Image.open(ROOT / "diagnostics" / "{}_{}.png".format(PREFIX, name)).convert("RGB"))
    b = crop_mask(silhouette(bimg))
    # scale model silhouette so its height equals reference character height, centered on ref bbox center
    H = a.shape[0]
    scale = H / b.shape[0]
    bi = Image.fromarray((b * 255).astype(np.uint8)).resize((max(1, round(b.shape[1] * scale)), H), Image.Resampling.LANCZOS)
    bm = np.asarray(bi) > 100
    W = a.shape[1] + 120
    canvas = Image.new("RGB", (W, H), "white")
    # center model so bbox centers align
    ax = 60
    bx = 60 + a.shape[1] // 2 - bm.shape[1] // 2
    ov = np.zeros((H, W, 3), dtype=np.uint8) + 255
    # red = reference only, cyan/blue = model only, dark = overlap
    ar = np.zeros((H, W), bool)
    br = np.zeros((H, W), bool)
    ar[:, ax:ax + a.shape[1]] = a
    xx0 = max(0, bx); xx1 = min(W, bx + bm.shape[1])
    if bx >= 0:
        br[:, bx:xx1] = bm[:, :xx1 - bx]
    else:
        br[:, 0:bx + bm.shape[1]] = bm[:, -bx:]
    ov[ar & ~br] = (225, 70, 70)
    ov[br & ~ar] = (60, 130, 220)
    ov[ar & br] = (65, 65, 65)
    Image.fromarray(ov).save(ROOT / "diagnostics" / f"overlay_{PREFIX}_{name}.png")
    print(name, "ref bbox", a.shape[1], a.shape[0], "model bbox", b.shape[1], b.shape[0],
          "width ratio ref/model", round((a.shape[1] / a.shape[0]) / (b.shape[1] / b.shape[0]), 3))
    # normalized widths at selected heights
    for frac in (0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 0.96):
        y = min(H - 1, int(frac * (H - 1)))
        aw = int(ar[y].sum()); bw = int(br[y].sum())
        print(f"  {frac:.2f} ref_w={aw/H:.3f} model_w={bw/H:.3f}")

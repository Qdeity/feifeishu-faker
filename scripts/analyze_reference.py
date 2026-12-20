from pathlib import Path
from PIL import Image, ImageDraw
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
p = ROOT / "reference" / "reference_threeview.jpg"
im = Image.open(p).convert("RGB")
print("image", im.size, im.mode)
a = np.asarray(im)
# neutral/dark foreground; colored pink ear interiors are excluded by this first pass.
m = (a.min(axis=2) < 235) & ((a.max(axis=2).astype(int) - a.min(axis=2).astype(int)) < 35)
for name, box in [("front", (80, 15, 600, 815)), ("side", (620, 15, 1120, 815)), ("back", (1160, 15, 1720, 815))]:
    x0, y0, x1, y1 = box
    c = m[y0:y1, x0:x1]
    yy, xx = np.where(c)
    print(name, "bbox", (x0 + xx.min(), y0 + yy.min(), x0 + xx.max(), y0 + yy.max()))
    crop = im.crop(box)
    crop.resize(((x1 - x0) * 2, (y1 - y0) * 2), Image.Resampling.LANCZOS).save(ROOT / "reference" / f"{name}_2x.png")
    # grid overlay for reading off positions (every 50 source pixels, labelled)
    g = crop.resize(((x1 - x0) * 2, (y1 - y0) * 2), Image.Resampling.NEAREST).convert("RGB")
    d = ImageDraw.Draw(g)
    for sx in range(x0 - x0 % 50 + 50, x1, 50):
        gx = (sx - x0) * 2
        d.line((gx, 0, gx, g.height), fill=(255, 40, 40), width=1)
        d.text((gx + 3, 3), str(sx), fill=(255, 0, 0))
    for sy in range(y0 - y0 % 50 + 50, y1, 50):
        gy = (sy - y0) * 2
        d.line((0, gy, g.width, gy), fill=(255, 40, 40), width=1)
        d.text((3, gy + 3), str(sy), fill=(255, 0, 0))
    g.save(ROOT / "reference" / f"{name}_grid.png")
# table of foreground runs per selected y
for y in [25, 40, 60, 80, 100, 130, 160, 190, 210, 235, 260, 290, 320, 350, 380, 410, 440, 470, 500, 540, 580, 620, 660, 700, 740, 780, 795, 800]:
    row = m[y]
    runs = []
    on = False
    s = 0
    for x in range(len(row)):
        if row[x] and not on:
            s = x
            on = True
        if on and (not row[x] or x == len(row) - 1):
            if x - s > 2:
                runs.append((s, x - 1))
            on = False
    print(y, runs)

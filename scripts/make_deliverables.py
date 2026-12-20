"""Build the presentation sheets from the final Blender renders.

Requires Pillow (run with the bundled DSH Python):
    python scripts/make_deliverables.py

Outputs:
    renders/overview_threeview.png
    renders/comparison_reference_vs_model.png
"""
from pathlib import Path
import json

from PIL import Image, ImageDraw, ImageFont, PngImagePlugin

ROOT = Path(__file__).resolve().parents[1]
RENDERS = ROOT / "renders"
REFERENCE = ROOT / "reference" / "reference_threeview.jpg"

FONT_REGULAR = Path("C:/Windows/Fonts/msyh.ttc")
FONT_BOLD = Path("C:/Windows/Fonts/msyhbd.ttc")
if not FONT_REGULAR.exists():
    FONT_REGULAR = Path("C:/Windows/Fonts/simhei.ttf")
    FONT_BOLD = FONT_REGULAR

INK = "#252220"
MUTED = "#766d68"
ACCENT = "#9a6652"
LINE = "#e5dcd7"
PAPER = "#ffffff"
PILL = "#f4f0ec"

CN = ["正面", "侧面", "背面"]
EN = ["FRONT", "SIDE PROFILE", "BACK"]
VIEWS = ["front", "side", "back"]


def font(size, bold=False):
    return ImageFont.truetype(str(FONT_BOLD if bold else FONT_REGULAR), size)


def save_png(im, path, description):
    meta = PngImagePlugin.PngInfo()
    meta.add_text("Title", description)
    meta.add_text("Description", "Furry Professor reconstruction from a user-supplied single three-view sheet.")
    im.save(path, pnginfo=meta, optimize=True)
    print("WROTE", path, im.size, path.stat().st_size)


def draw_spaced_label(draw, cx, cy, cn, en, bold_size=32, en_size=22):
    """Bilingual pill label, visually centred as one group."""
    f1, f2 = font(bold_size, True), font(en_size)
    w1 = draw.textlength(cn, font=f1)
    w2 = draw.textlength(en, font=f2)
    gap = 16
    total = w1 + gap + w2
    x = cx - total / 2
    draw.text((x, cy), cn, font=f1, fill=INK, anchor="lm")
    draw.text((x + w1 + gap, cy + 1), en, font=f2, fill=MUTED, anchor="lm")


def label_pill(draw, cx, cy, cn, en):
    w, h = 365, 62
    draw.rounded_rectangle((cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2),
                           radius=31, fill=PILL)
    draw_spaced_label(draw, cx, cy - 1, cn, en)


def overview():
    """Three final orthographic renders, one editable-project presentation."""
    width_col, height_col = 840, 1200
    margin = 54
    W = width_col * 3 + margin * 4
    header = 212
    label_band = 128
    footer = 110
    H = header + height_col + label_band + footer
    sheet = Image.new("RGB", (W, H), PAPER)
    d = ImageDraw.Draw(sheet)

    # Editorial header
    d.rectangle((margin, 47, margin + 13, 136), fill=ACCENT)
    d.text((margin + 36, 34), "FURRY PROFESSOR", font=font(68, True), fill=INK)
    title_w = d.textlength("FURRY PROFESSOR", font=font(68, True))
    d.text((margin + 36 + title_w + 30, 62), "毛绒教授 · 三视图", font=font(42), fill=ACCENT)
    d.text((margin + 38, 141), "同一 Blender 工程  /  同一正交相机比例  /  同一灯光与白色影棚",
           font=font(28), fill=MUTED)
    right = "BLENDER 5.2.3 LTS   ·   CYCLES   ·   ORTHOGRAPHIC"
    tw = d.textlength(right, font=font(21, True))
    d.text((W - margin - tw, 49), right, font=font(21, True), fill=ACCENT)

    for i, view in enumerate(VIEWS):
        x = margin + i * (width_col + margin)
        img = Image.open(RENDERS / f"furry_professor_{view}.png").convert("RGB")
        assert img.size == (width_col, height_col), (view, img.size)
        sheet.paste(img, (x, header))
        label_pill(d, x + width_col // 2, header + height_col + 52, CN[i], EN[i])
        d.text((x + 18, header + height_col + 96),
               "ORTHO 9.02  ·  840 × 1200  ·  CAM_" + ("Front" if view == "front" else
                                                           "Side_LeftProfile" if view == "side" else "Back"),
               font=font(19), fill=MUTED)

    # Footer rule and notes
    fy = H - footer + 10
    d.line((margin, fy, W - margin, fy), fill=LINE, width=2)
    d.text((margin, fy + 21), "程序化三维重建  ·  单张参考图视觉拟合  ·  无图像贴图  ·  可编辑 .blend 工程",
           font=font(25), fill=INK)
    note = "模型渲染  /  2026-12"
    tw = d.textlength(note, font=font(24))
    d.text((W - margin - tw, fy + 22), note, font=font(24), fill=MUTED)

    out = RENDERS / "overview_threeview.png"
    save_png(sheet, out, "Furry Professor — three-view overview (front, side, back)")
    return out


def reference_panel(center_x, crop_width=621):
    """Crop one character from the 1774x887 sheet, normalised to 840x1200."""
    ref = Image.open(REFERENCE).convert("RGB")
    assert ref.size == (1774, 887), ref.size
    crop_h = ref.height
    left = int(round(center_x - crop_width / 2))
    left = max(0, min(ref.width - crop_width, left))
    im = ref.crop((left, 0, left + crop_width, crop_h)).resize((840, 1200), Image.Resampling.LANCZOS)
    # Remove the baked original captions at the very bottom so both rows use the
    # same bilingual label system.  No figure pixels reach this bottom band.
    dd = ImageDraw.Draw(im)
    dd.rectangle((0, 1112, 840, 1200), fill=PAPER)
    return im


def comparison():
    """Reference row on top, model row underneath, identical column order."""
    width_col, height_col = 840, 1200
    margin = 48
    W = width_col * 3 + margin * 4
    header = 222
    row_label_h = 69
    row1_y = header + row_label_h
    gap = 46
    row2_label_y = row1_y + height_col + gap
    row2_y = row2_label_y + row_label_h
    footer = 143
    H = row2_y + height_col + footer

    sheet = Image.new("RGB", (W, H), PAPER)
    d = ImageDraw.Draw(sheet)

    # Header
    d.rectangle((margin, 46, margin + 13, 130), fill=ACCENT)
    d.text((margin + 34, 30), "参考与重建对照", font=font(62, True), fill=INK)
    d.text((margin + 494, 58), "REFERENCE  /  RECONSTRUCTED MODEL", font=font(31, True), fill=ACCENT)
    d.text((margin + 36, 132), "顺序相同：正面 → 侧面 → 背面     ·     上排为用户提供的单张参考图，下排为保存的 .blend 工程的正交渲染",
           font=font(26), fill=MUTED)

    def row_heading(y, number, text, sub):
        d.ellipse((margin, y + 6, margin + 45, y + 51), fill=ACCENT)
        n = str(number)
        tw = d.textlength(n, font=font(30, True))
        d.text((margin + 22.5 - tw / 2, y + 27), n, font=font(30, True), fill="white", anchor="lm")
        d.text((margin + 64, y - 2), text, font=font(35, True), fill=INK)
        sx = margin + 64 + d.textlength(text, font=font(35, True)) + 22
        d.text((sx, y + 9), sub, font=font(23), fill=MUTED)

    row_heading(header - 7, 1, "参考三视图", "用户提供的原始参考（单张图）")
    row_heading(row2_label_y - 7, 2, "Blender 重建", "当前模型 · 同一工程、同一相机参数、同一布光")

    # Top: reference.  621 px wide at 887 high = exactly 840:1200 after scaling.
    centers = [343.5, 868.5, 1439.5]
    for i, cx in enumerate(centers):
        x = margin + i * (width_col + margin)
        sheet.paste(reference_panel(cx), (x, row1_y))

    # Bottom: final renders.
    for i, view in enumerate(VIEWS):
        x = margin + i * (width_col + margin)
        im = Image.open(RENDERS / f"furry_professor_{view}.png").convert("RGB")
        assert im.size == (width_col, height_col)
        sheet.paste(im, (x, row2_y))

    # One identical label system on both rows.
    for y in (row1_y, row2_y):
        for i in range(3):
            label_pill(d, margin + i * (width_col + margin) + width_col // 2,
                       y + height_col - 56, CN[i], EN[i])

    # Footer
    fy = H - footer + 13
    d.line((margin, fy, W - margin, fy), fill=LINE, width=2)
    d.text((margin, fy + 20),
           "说明：下排三张图来自同一个 .blend 场景；三台正交相机使用相同的 ortho_scale = 9.02、840 × 1200 画幅与同一灯光。",
           font=font(25), fill=INK)
    d.text((margin, fy + 54),
           "这是单张参考图的视觉拟合重建（轮廓、比例、配色与主要造型特征），不是数学意义上的 1:1 或逐像素复刻；未知细节与可见偏差见 README。",
           font=font(25), fill=MUTED)
    d.text((margin, fy + 91),
           "注：参考图为低分辨率线稿式拼图；模型为可编辑的程序化几何与占位绒面材质，而非扫描或照片模型。",
           font=font(22), fill=MUTED)

    out = RENDERS / "comparison_reference_vs_model.png"
    save_png(sheet, out, "Furry Professor — reference sheet vs reconstructed model, same order")
    return out


if __name__ == "__main__":
    overview()
    comparison()
    print("Presentation sheets complete.")

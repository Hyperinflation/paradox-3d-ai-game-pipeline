"""
Paradox-Accurate Character PIL Textures (v3):
  - dale_skin_v3.png   (1024x1024 pale melancholic skin with forehead creases, under-eye shadows, subtle warm cheek tones — NO painted beard/eyes since eyes, brows, mustache & beard are real 3D meshes!)
  - crow_plumage_v3.png(1024x1024 rich dense painterly matte-charcoal raven feather strokes)
"""

import math
import os
import random
from PIL import Image, ImageDraw

OUT_DIR = os.path.abspath("assets_source/pil_textures")
os.makedirs(OUT_DIR, exist_ok=True)


def gen_dale_skin_v3():
    sz = 1024
    img = Image.new("RGB", (sz, sz), (212, 184, 162))
    draw = ImageDraw.Draw(img)
    cx = sz // 2
    px = img.load()
    rng = random.Random(1966)

    for y in range(sz):
        for x in range(sz):
            dx = (x - cx) / (sz * 0.5)
            dy = (y - sz * 0.5) / (sz * 0.5)
            side_shade = min(1.0, abs(dx) ** 1.8) * 32
            warm_cheek = max(0.0, 1.0 - math.hypot((abs(dx) - 0.28) * 2.4, (dy - 0.08) * 3.0)) * 12
            grain = rng.randint(-3, 3)
            r = max(40, min(255, int(214 - side_shade + warm_cheek + grain)))
            g = max(35, min(255, int(184 - side_shade * 0.96 - warm_cheek * 0.25 + grain)))
            b = max(30, min(255, int(162 - side_shade * 0.90 - warm_cheek * 0.35 + grain)))
            px[x, y] = (r, g, b)

    # Subtle Paradox forehead worry lines (as seen in official Paradox poster!)
    for fy in (268, 294, 318):
        draw.arc((cx - 175, fy - 12, cx + 175, fy + 26), start=195, end=345, fill=(166, 136, 118), width=4)

    # Subtle tired under-eye hollows (real 3D eyes sit inside sockets above!)
    for ex in (cx - 142, cx + 142):
        draw.ellipse((ex - 76, 438, ex + 76, 512), fill=(172, 142, 128))
        draw.arc((ex - 68, 408, ex + 68, 466), start=195, end=345, fill=(138, 108, 94), width=4)

    # Subtle nasolabial & nose bridge painterly contour lines
    draw.line((cx - 22, 465, cx - 26, 590), fill=(178, 148, 130), width=6)
    draw.line((cx + 22, 465, cx + 26, 590), fill=(178, 148, 130), width=6)
    # Natural muted lip tint (real 3D lips carry the shape!)
    draw.ellipse((cx - 72, 692, cx + 72, 742), fill=(176, 126, 114))

    p = os.path.join(OUT_DIR, "dale_skin_v3.png")
    img.save(p, "PNG")
    print("[PIL] Saved:", p)


def gen_crow_plumage_v3():
    sz = 1024
    img = Image.new("RGB", (sz, sz), (20, 22, 26))
    draw = ImageDraw.Draw(img)
    rng = random.Random(2323)
    # Dense overlapping fine painterly crow feather strokes
    for row in range(44):
        y = row * 24
        off = (row % 2) * 20
        for col in range(-1, 28):
            x = col * 40 + off + rng.randint(-4, 4)
            s = rng.randint(-6, 12)
            fill = (max(8, 22 + s), max(10, 24 + s), max(12, 29 + s))
            rim = (max(14, 34 + s), max(16, 38 + s), max(20, 46 + s))
            draw.polygon([(x, y), (x + 20, y - 6), (x + 40, y), (x + 20, y + 48)], fill=fill, outline=(10, 11, 14))
            draw.line((x + 20, y, x + 20, y + 42), fill=rim, width=2)
    p = os.path.join(OUT_DIR, "crow_plumage_v3.png")
    img.save(p, "PNG")
    print("[PIL] Saved:", p)


if __name__ == "__main__":
    gen_dale_skin_v3()
    gen_crow_plumage_v3()

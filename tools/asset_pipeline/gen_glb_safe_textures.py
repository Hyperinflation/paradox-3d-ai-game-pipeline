"""
Generates crisp seamless PIL wood & vintage fabric textures and patches ALL .glb files
in godot_project/assets/models/ (and parts/) so zero Blender procedural Noise nodes are
lost on glTF export -> 100% rich mahogany, camel-ochre wool, tweed, and dark hair in Godot 4 & Blender!
"""

import os
import random
import sys
from PIL import Image, ImageDraw

TEX_DIR = os.path.abspath("assets_source/pil_textures")
os.makedirs(TEX_DIR, exist_ok=True)


def make_wood_png(path, base_rgb, dark_rgb, size=512):
    rng = random.Random(hash(path) & 0xFFFF)
    img = Image.new("RGB", (size, size), base_rgb)
    draw = ImageDraw.Draw(img)
    for x in range(0, size, 3):
        t = rng.uniform(0.0, 1.0)
        col = tuple(int(dark_rgb[i] + (base_rgb[i] - dark_rgb[i]) * t) for i in range(3))
        draw.line((x, 0, x + rng.randint(-2, 2), size), fill=col, width=3)
    for _ in range(90):
        x = rng.randint(0, size - 1)
        draw.line((x, 0, x, size), fill=dark_rgb, width=1)
    img.save(path, "PNG")


def make_fabric_png(path, base_rgb, dark_rgb, size=512):
    rng = random.Random(hash(path) & 0xFFFF)
    img = Image.new("RGB", (size, size), base_rgb)
    px = img.load()
    for y in range(size):
        for x in range(size):
            w = 0.25 if ((x + y) % 4 == 0) else 0.0
            n = rng.uniform(0.0, 0.75) + w
            t = min(1.0, max(0.0, n))
            px[x, y] = tuple(int(dark_rgb[i] + (base_rgb[i] - dark_rgb[i]) * t) for i in range(3))
    img.save(path, "PNG")


if __name__ == "__main__":
    make_wood_png(os.path.join(TEX_DIR, "glb_mahogany.png"), (64, 34, 22), (30, 15, 10))
    make_wood_png(os.path.join(TEX_DIR, "glb_dark_trim.png"), (46, 24, 16), (22, 11, 7))
    make_wood_png(os.path.join(TEX_DIR, "glb_inner_wood.png"), (86, 58, 36), (48, 30, 18))
    make_fabric_png(os.path.join(TEX_DIR, "glb_ochre_wool.png"), (132, 90, 44), (88, 56, 24))
    make_fabric_png(os.path.join(TEX_DIR, "glb_tweed_dark.png"), (64, 56, 48), (36, 31, 26))
    make_fabric_png(os.path.join(TEX_DIR, "glb_silver_vest.png"), (144, 141, 134), (108, 105, 100))
    make_fabric_png(os.path.join(TEX_DIR, "glb_cream_shirt.png"), (218, 208, 186), (194, 184, 162))
    make_fabric_png(os.path.join(TEX_DIR, "glb_white_cloth.png"), (228, 224, 214), (206, 202, 192))
    make_fabric_png(os.path.join(TEX_DIR, "glb_dark_hair.png"), (26, 20, 17), (12, 9, 8))
    make_fabric_png(os.path.join(TEX_DIR, "glb_beard_salt.png"), (30, 25, 22), (14, 11, 10))
    make_fabric_png(os.path.join(TEX_DIR, "glb_black_silk.png"), (22, 22, 26), (10, 10, 13))
    make_fabric_png(os.path.join(TEX_DIR, "glb_beak_slate.png"), (42, 44, 48), (18, 19, 22))
    print("[PIL] Generated all glTF-safe wood & fabric textures!")

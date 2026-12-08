"""
High-Detail PIL Texture Suite for Revision Pass:
  - eyeball_tex.png      (1024x512 anatomical Rusty Lake veined sclera + emerald-amber iris + pupil)
  - dale_face_tex.png    (1024x1024 hand-painted melancholic 1960s Rusty Lake detective face)
  - crow_feather_tex.png (1024x1024 matte iridescent charcoal-black layered crow feather plumage)
  - tape_label_win.png   (512x512 vintage PARADOX TAPE I label WITH real center cutout window!)
  - matchbox_striker.png (512x256 dark brown speckled phosphorus striker strip)
"""

import math
import os
import random
from PIL import Image, ImageDraw, ImageFont

OUT_DIR = os.path.abspath("assets_source/pil_textures")
os.makedirs(OUT_DIR, exist_ok=True)


def load_font(sz, bold=True):
    fps = [r"C:\Windows\Fonts\timesbd.ttf", r"C:\Windows\Fonts\arialbd.ttf"] if bold else [r"C:\Windows\Fonts\times.ttf", r"C:\Windows\Fonts\arial.ttf"]
    for fp in fps:
        if os.path.exists(fp):
            return ImageFont.truetype(fp, sz)
    return ImageFont.load_default()


def gen_eyeball_tex():
    """Equirectangular 1024x512 eyeball texture: iris centered at U=0.5, V=0.5 (-Y pole mapped cleanly)."""
    w, h = 1024, 512
    img = Image.new("RGB", (w, h), (222, 214, 198))
    draw = ImageDraw.Draw(img)
    cx, cy = w // 2, h // 2
    rng = random.Random(99)

    # Subtle reddish sclera shading toward back of eyeball
    px = img.load()
    for y in range(h):
        for x in range(w):
            dx = (x - cx) / (w * 0.5)
            dy = (y - cy) / (h * 0.5)
            dist = math.hypot(dx * 1.4, dy)
            red_tint = min(1.0, max(0.0, (dist - 0.35) * 0.9))
            r = int(226 - 32 * red_tint)
            g = int(218 - 76 * red_tint)
            b = int(202 - 82 * red_tint)
            px[x, y] = (r, g, b)

    # Fine branching blood vessels radiating from outer sclera toward iris
    for _ in range(42):
        ang = rng.uniform(0, math.tau)
        r_start = rng.uniform(115, 165)
        r_end = rng.uniform(220, 420)
        pts = []
        steps = 10
        cur_a = ang
        for s in range(steps + 1):
            t = s / steps
            rad = r_start + (r_end - r_start) * t
            cur_a += rng.uniform(-0.08, 0.08)
            pts.append((cx + math.cos(cur_a) * rad * 1.15, cy + math.sin(cur_a) * rad * 0.85))
        draw.line(pts, fill=(158, 52, 48), width=rng.choice([2, 3]))

    # Limbal ring (dark outer ring of iris)
    ir = 98
    draw.ellipse((cx - ir, cy - ir, cx + ir, cy + ir), fill=(26, 36, 32))
    # Muted Rusty Lake eerie sage-hazel iris base
    ir2 = 90
    draw.ellipse((cx - ir2, cy - ir2, cx + ir2, cy + ir2), fill=(72, 96, 82))
    # Radial iris fibers
    for i in range(120):
        ang = i * (math.tau / 120.0)
        col = (98, 128, 108) if i % 2 == 0 else (48, 66, 56)
        draw.line(
            (cx + math.cos(ang) * 34, cy + math.sin(ang) * 34, cx + math.cos(ang) * 88, cy + math.sin(ang) * 88),
            fill=col, width=2,
        )
    # Amber inner collarette ring
    draw.ellipse((cx - 52, cy - 52, cx + 52, cy + 52), outline=(146, 118, 62), width=6)
    # Deep black pupil
    draw.ellipse((cx - 34, cy - 34, cx + 34, cy + 34), fill=(10, 10, 12))

    p = os.path.join(OUT_DIR, "eyeball_tex.png")
    img.save(p, "PNG")
    print("[PIL] Saved:", p)


def gen_dale_face_tex():
    """Front-planar 1024x1024 hand-painted Rusty Lake melancholic detective face texture."""
    sz = 1024
    img = Image.new("RGB", (sz, sz), (204, 178, 156))
    draw = ImageDraw.Draw(img)
    cx = sz // 2

    # Subtle painterly cheek/jaw shading & 5-o'clock detective stubble around lower face
    px = img.load()
    rng = random.Random(23)
    for y in range(sz):
        for x in range(sz):
            dx = (x - cx) / (sz * 0.5)
            dy = (y - sz * 0.5) / (sz * 0.5)
            side_shade = min(1.0, abs(dx) ** 1.7) * 34
            # Slight cool stubble on lower chin/jaw
            stubble = 0
            if y > sz * 0.62 and abs(dx) < 0.42:
                stubble = rng.randint(6, 20)
            r = max(40, int(206 - side_shade - stubble))
            g = max(35, int(180 - side_shade * 0.95 - stubble * 0.95))
            b = max(32, int(158 - side_shade * 0.85 - stubble * 0.8))
            px[x, y] = (r, g, b)

    # Tired dark under-eye hollows (classic Dale Vandermeer melancholic look!)
    for ex in (cx - 145, cx + 145):
        draw.ellipse((ex - 78, 430, ex + 78, 520), fill=(158, 132, 120))
        # Upper eyelid crease
        draw.arc((ex - 72, 405, ex + 72, 475), start=195, end=345, fill=(92, 68, 58), width=6)
        # Sclera + dark tired iris
        draw.ellipse((ex - 58, 432, ex + 58, 482), fill=(214, 208, 198), outline=(54, 42, 36), width=5)
        draw.ellipse((ex - 26, 434, ex + 26, 480), fill=(48, 56, 54))
        draw.ellipse((ex - 13, 444, ex + 13, 470), fill=(14, 14, 16))
        draw.ellipse((ex + 5, 442, ex + 15, 452), fill=(235, 232, 224))  # Catchlight
        # Thick melancholic eyebrows (angled slightly inward)
        if ex < cx:
            draw.line((ex - 76, 392, ex + 64, 376), fill=(42, 32, 26), width=18)
        else:
            draw.line((ex - 64, 376, ex + 76, 392), fill=(42, 32, 26), width=18)

    # Subtle nose bridge shadow & nostril hint
    draw.line((cx - 18, 465, cx - 22, 610), fill=(166, 138, 118), width=10)
    draw.line((cx + 18, 465, cx + 22, 610), fill=(166, 138, 118), width=10)
    draw.ellipse((cx - 42, 612, cx - 10, 632), fill=(122, 96, 82))
    draw.ellipse((cx + 10, 612, cx + 42, 632), fill=(122, 96, 82))

    # Serious solemn straight detective mouth
    draw.line((cx - 88, 725, cx + 88, 725), fill=(112, 74, 66), width=9)
    draw.arc((cx - 65, 720, cx + 65, 756), start=15, end=165, fill=(148, 108, 96), width=5)

    p = os.path.join(OUT_DIR, "dale_face_tex.png")
    img.save(p, "PNG")
    print("[PIL] Saved:", p)


def gen_crow_feather_tex():
    """Layered dark charcoal-blue matte painterly crow feather texture."""
    sz = 1024
    img = Image.new("RGB", (sz, sz), (24, 27, 32))
    draw = ImageDraw.Draw(img)
    rng = random.Random(1966)
    for row in range(28):
        y = row * 38
        offset = (row % 2) * 32
        for col in range(-1, 18):
            x = col * 64 + offset
            shade = rng.randint(-6, 10)
            col_f = (max(10, 26 + shade), max(12, 30 + shade), max(14, 36 + shade))
            edge = (max(6, 14 + shade), max(8, 16 + shade), max(10, 22 + shade))
            draw.ellipse((x, y, x + 68, y + 84), fill=col_f, outline=edge, width=3)
            draw.line((x + 34, y + 6, x + 34, y + 78), fill=(38, 44, 54), width=2)
    p = os.path.join(OUT_DIR, "crow_feather_tex.png")
    img.save(p, "PNG")
    print("[PIL] Saved:", p)


def gen_tape_label_windowed():
    """512x512 RGBA cassette label with REAL transparent cutout in center so reels & tape shine through!"""
    sz = 512
    img = Image.new("RGBA", (sz, sz), (218, 208, 184, 255))
    draw = ImageDraw.Draw(img)
    # Vintage crimson header band
    draw.rectangle((14, 14, sz - 14, 126), fill=(138, 38, 32, 255))
    draw.text((42, 46), "PARADOX — TAPE I", fill=(238, 230, 214, 255), font=load_font(42))
    draw.text((42, 144), "SIDE A : THE ROOM", fill=(36, 30, 26, 255), font=load_font(28))
    draw.text((42, 434), "1966 RUSTY LAKE ARCHIVE", fill=(68, 56, 46, 255), font=load_font(26))

    # Cutout window in center (Y: 205 -> 365, X: 72 -> 440) with dark border frame!
    draw.rectangle((66, 198, sz - 66, 372), fill=(26, 24, 24, 255))
    draw.rectangle((76, 208, sz - 76, 362), fill=(0, 0, 0, 0))  # Transparent window!

    p = os.path.join(OUT_DIR, "tape_label_win.png")
    img.save(p, "PNG")
    print("[PIL] Saved:", p)


def gen_matchbox_striker():
    w, h = 512, 128
    rng = random.Random(11)
    img = Image.new("RGB", (w, h), (76, 38, 30))
    px = img.load()
    for y in range(h):
        for x in range(w):
            n = rng.randint(-18, 18)
            pat = 10 if ((x // 8 + y // 8) % 2 == 0) else -6
            px[x, y] = (max(20, min(255, 78 + n + pat)), max(12, min(255, 38 + n // 2)), max(10, min(255, 30 + n // 2)))
    p = os.path.join(OUT_DIR, "matchbox_striker.png")
    img.save(p, "PNG")
    print("[PIL] Saved:", p)


if __name__ == "__main__":
    gen_eyeball_tex()
    gen_dale_face_tex()
    gen_crow_feather_tex()
    gen_tape_label_windowed()
    gen_matchbox_striker()

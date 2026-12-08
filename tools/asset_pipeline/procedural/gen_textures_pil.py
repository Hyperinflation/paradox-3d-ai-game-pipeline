"""
Complete Pillow 13.0 Procedural Texture Suite for Cube Escape: Paradox 3D
Runs via C:/ComfyUI_Trellis/.venv/Scripts/python.exe (guaranteed Pillow 13.0).
Generates crisp 512px/1024px Rusty Lake stylized textures for all procedural models.
"""

import argparse
import math
import os
import random
from PIL import Image, ImageDraw, ImageFont


def load_font(size_px, bold=True):
    candidates = (
        [r"C:\Windows\Fonts\timesbd.ttf", r"C:\Windows\Fonts\georgiab.ttf", r"C:\Windows\Fonts\arialbd.ttf"]
        if bold
        else [r"C:\Windows\Fonts\times.ttf", r"C:\Windows\Fonts\georgia.ttf", r"C:\Windows\Fonts\consola.ttf"]
    )
    for fp in candidates:
        if os.path.exists(fp):
            return ImageFont.truetype(fp, size_px)
    return ImageFont.load_default()


def save_png(img, path):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    img.save(path, "PNG")
    print(f"[PIL] Saved: {path}")


def gen_clock_dial(output_png, size=1024):
    img = Image.new("RGB", (size, size), (218, 206, 178))
    draw = ImageDraw.Draw(img)
    cx, cy = size // 2, size // 2
    for r in range(size // 2, 0, -3):
        t = r / (size / 2.0)
        d = int(52 * (t ** 2.1))
        draw.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(max(0, 228 - d), max(0, 214 - d), max(0, 182 - d)))
    ink = (30, 24, 20)
    gold = (122, 96, 48)
    outer_r, tick_outer = int(size * 0.46), int(size * 0.44)
    tick_min, tick_hr, inner_ring = int(size * 0.415), int(size * 0.39), int(size * 0.275)
    draw.ellipse((cx - outer_r, cy - outer_r, cx + outer_r, cy + outer_r), outline=ink, width=9)
    draw.ellipse((cx - tick_outer, cy - tick_outer, cx + tick_outer, cy + tick_outer), outline=ink, width=4)
    draw.ellipse((cx - inner_ring, cy - inner_ring, cx + inner_ring, cy + inner_ring), outline=gold, width=5)
    for m in range(60):
        ang = math.radians(m * 6.0 - 90.0)
        is_hr = (m % 5 == 0)
        r0 = tick_hr if is_hr else tick_min
        draw.line(
            (cx + math.cos(ang) * r0, cy + math.sin(ang) * r0, cx + math.cos(ang) * tick_outer, cy + math.sin(ang) * tick_outer),
            fill=ink, width=7 if is_hr else 3,
        )
    font = load_font(int(size * 0.072))
    numerals = ["XII", "I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X", "XI"]
    for idx, label in enumerate(numerals):
        ang = math.radians(idx * 30.0 - 90.0)
        tx, ty = cx + math.cos(ang) * (size * 0.342), cy + math.sin(ang) * (size * 0.342)
        bb = draw.textbbox((0, 0), label, font=font)
        draw.text((tx - (bb[2] - bb[0]) / 2, ty - (bb[3] - bb[1]) / 2 - 4), label, fill=ink, font=font)
    em_y = cy - int(size * 0.13)
    draw.polygon([(cx, em_y - 28), (cx + 20, em_y), (cx, em_y + 28), (cx - 20, em_y)], outline=ink, width=4)
    sf = load_font(int(size * 0.028))
    mb = draw.textbbox((0, 0), "RUSTY LAKE", font=sf)
    draw.text((cx - (mb[2] - mb[0]) / 2, cy + int(size * 0.12)), "RUSTY LAKE", fill=(75, 62, 48), font=sf)
    draw.ellipse((cx - 20, cy - 20, cx + 20, cy + 20), fill=ink)
    save_png(img, output_png)


def gen_tv_screen(output_png, size=512):
    rng = random.Random(1966)
    img = Image.new("RGB", (size, size), (42, 50, 48))
    px = img.load()
    for y in range(size):
        scan = 0.80 if (y % 4 == 0) else 1.0
        for x in range(size):
            dx, dy = (x / size - 0.5) * 2.0, (y / size - 0.5) * 2.0
            vig = max(0.18, 1.0 - 0.62 * (dx * dx + dy * dy))
            val = int((84 + rng.randint(-30, 30)) * scan * vig)
            px[x, y] = (max(0, min(255, val - 8)), max(0, min(255, val + 6)), max(0, min(255, val + 3)))
    draw = ImageDraw.Draw(img)
    cx, cy = size // 2, size // 2
    draw.ellipse((cx - 72, cy - 44, cx + 72, cy + 44), outline=(185, 204, 195), width=4)
    draw.ellipse((cx - 22, cy - 22, cx + 22, cy + 22), fill=(210, 224, 214))
    draw.ellipse((cx - 10, cy - 10, cx + 10, cy + 10), fill=(18, 22, 20))
    draw.text((28, 24), "CH 04", fill=(195, 215, 204), font=load_font(28))
    draw.text((28, size - 52), "PARADOX", fill=(140, 160, 150), font=load_font(20))
    save_png(img, output_png)


def gen_room_wallpaper(output_png, size=1024):
    """Iconic Rusty Lake muted sage-green striped detective room wallpaper with aged patina."""
    rng = random.Random(23)
    img = Image.new("RGB", (size, size), (82, 95, 84))
    draw = ImageDraw.Draw(img)
    stripe_w = size // 16
    for i in range(16):
        x0 = i * stripe_w
        if i % 2 == 0:
            draw.rectangle((x0, 0, x0 + stripe_w, size), fill=(72, 84, 74))
        draw.line((x0, 0, x0, size), fill=(62, 72, 64), width=2)
        # Subtle vintage diamond motifs down alternate stripes
        if i % 2 == 1:
            cx = x0 + stripe_w // 2
            for row in range(8):
                cy = row * (size // 8) + (size // 16)
                draw.polygon([(cx, cy - 18), (cx + 12, cy), (cx, cy + 18), (cx - 12, cy)], outline=(96, 110, 96), width=2)
    # Subtle grain/aging patina
    px = img.load()
    for y in range(0, size, 2):
        for x in range(0, size, 2):
            n = rng.randint(-7, 7)
            r, g, b = px[x, y]
            c = (max(0, min(255, r + n)), max(0, min(255, g + n)), max(0, min(255, b + n)))
            px[x, y] = c
            px[min(size - 1, x + 1), y] = c
    save_png(img, output_png)


def gen_room_parquet(output_png, size=1024):
    """Aged dark mahogany detective room wooden floorboards."""
    rng = random.Random(42)
    img = Image.new("RGB", (size, size), (64, 42, 30))
    draw = ImageDraw.Draw(img)
    plank_h = size // 12
    for row in range(12):
        y0 = row * plank_h
        offset = (row % 3) * (size // 3)
        for col in range(-1, 3):
            x0 = offset + col * (size // 2)
            x1 = x0 + (size // 2)
            tone = rng.randint(-12, 12)
            col_rgb = (max(20, 68 + tone), max(15, 44 + int(tone * 0.7)), max(10, 30 + int(tone * 0.5)))
            draw.rectangle((x0, y0, x1, y0 + plank_h), fill=col_rgb, outline=(32, 20, 14), width=3)
            # Fine wood grain lines
            for g in range(4):
                gy = y0 + rng.randint(6, plank_h - 6)
                draw.line((x0 + 4, gy, x1 - 4, gy), fill=(max(10, col_rgb[0] - 14), max(8, col_rgb[1] - 10), max(6, col_rgb[2] - 8)), width=2)
    save_png(img, output_png)


def gen_photo_puzzle(output_png, size=1024):
    """Stylized Rusty Lake misty lake & crow silhouette portrait for the 4-piece frame puzzle."""
    img = Image.new("RGB", (size, size), (140, 152, 146))
    draw = ImageDraw.Draw(img)
    # Sky gradient (foggy pale sage)
    for y in range(int(size * 0.58)):
        t = y / (size * 0.58)
        c = (int(120 + 55 * t), int(134 + 48 * t), int(128 + 44 * t))
        draw.line((0, y, size, y), fill=c)
    # Pale full moon
    draw.ellipse((size * 0.62, size * 0.14, size * 0.80, size * 0.32), fill=(224, 222, 204))
    # Dark distant pine treeline
    pts = [(0, int(size * 0.58))]
    rng = random.Random(7)
    for x in range(0, size + 24, 24):
        pts.append((x, int(size * 0.58 - rng.randint(35, 115))))
    pts.append((size, int(size * 0.58)))
    draw.polygon(pts, fill=(32, 42, 38))
    # Dark misty lake water + moonlight reflection
    for y in range(int(size * 0.58), size):
        t = (y - size * 0.58) / (size * 0.42)
        c = (int(48 - 22 * t), int(62 - 26 * t), int(60 - 24 * t))
        draw.line((0, y, size, y), fill=c)
    for r in range(18):
        ry = int(size * 0.61 + r * 20)
        rw = max(16, 110 - r * 4)
        draw.line((size * 0.71 - rw, ry, size * 0.71 + rw, ry), fill=(195, 198, 182), width=3)
    # Iconic dark cabin silhouette on left shore
    draw.rectangle((size * 0.14, size * 0.44, size * 0.36, size * 0.59), fill=(26, 22, 20))
    draw.polygon([(size * 0.11, size * 0.44), (size * 0.25, size * 0.33), (size * 0.39, size * 0.44)], fill=(20, 18, 16))
    draw.rectangle((size * 0.22, size * 0.49, size * 0.28, size * 0.55), fill=(215, 178, 98))  # Warm lit window
    # Foreground silhouette of Detective / Woman by lake
    cx = int(size * 0.48)
    draw.ellipse((cx - 34, int(size * 0.52), cx + 34, int(size * 0.60)), fill=(18, 18, 20))
    draw.polygon([(cx - 65, size), (cx - 42, int(size * 0.60)), (cx + 42, int(size * 0.60)), (cx + 65, size)], fill=(18, 18, 20))
    # Subtle puzzle tear seam crosshairs
    draw.line((size // 2, 0, size // 2, size), fill=(190, 182, 164), width=4)
    draw.line((0, size // 2, size, size // 2), fill=(190, 182, 164), width=4)
    save_png(img, output_png)


def gen_photo_clue_back(output_png, size=1024):
    """Hidden cardboard backing behind the photo puzzle revealing the 04:25 Grandfather Clock clue."""
    img = Image.new("RGB", (size, size), (176, 158, 126))
    draw = ImageDraw.Draw(img)
    draw.rectangle((28, 28, size - 28, size - 28), outline=(92, 74, 52), width=8)
    f_big = load_font(150)
    f_sub = load_font(54)
    t1 = "04 : 25"
    b1 = draw.textbbox((0, 0), t1, font=f_big)
    draw.text((size / 2 - (b1[2] - b1[0]) / 2, size * 0.34), t1, fill=(138, 28, 24), font=f_big)
    t2 = "SET THE CLOCK"
    b2 = draw.textbbox((0, 0), t2, font=f_sub)
    draw.text((size / 2 - (b2[2] - b2[0]) / 2, size * 0.62), t2, fill=(42, 34, 28), font=f_sub)
    save_png(img, output_png)


def gen_lake_painting(output_png, size=1024):
    """Dark moody oil painting 'THE LAKE' covering the hidden wall safe."""
    img = Image.new("RGB", (size, size), (42, 54, 52))
    draw = ImageDraw.Draw(img)
    for y in range(int(size * 0.52)):
        t = y / (size * 0.52)
        draw.line((0, y, size, y), fill=(int(38 + 42 * t), int(50 + 46 * t), int(52 + 42 * t)))
    # Eerie pale moon & halo
    draw.ellipse((size * 0.38, size * 0.10, size * 0.62, size * 0.34), fill=(215, 212, 190))
    # Dark water
    for y in range(int(size * 0.52), size):
        t = (y - size * 0.52) / (size * 0.48)
        draw.line((0, y, size, y), fill=(int(32 - 16 * t), int(46 - 22 * t), int(48 - 22 * t)))
    # Wooden rowboat & black silhouette
    draw.polygon([(size * 0.26, size * 0.72), (size * 0.74, size * 0.72), (size * 0.66, size * 0.80), (size * 0.34, size * 0.80)], fill=(22, 18, 16))
    # Black crow perched on prow
    draw.ellipse((size * 0.28, size * 0.62, size * 0.35, size * 0.72), fill=(12, 12, 14))
    draw.polygon([(size * 0.34, size * 0.64), (size * 0.39, size * 0.66), (size * 0.34, size * 0.68)], fill=(12, 12, 14))
    draw.ellipse((size * 0.32, size * 0.64, size * 0.335, size * 0.655), fill=(235, 235, 225))
    save_png(img, output_png)


def gen_dossier_pages(output_png, size=1024):
    """Crisp readable detective case file 'CASE 23 — PARADOX'."""
    img = Image.new("RGB", (size, size), (214, 202, 174))
    draw = ImageDraw.Draw(img)
    draw.rectangle((36, 36, size - 36, size - 36), outline=(58, 48, 38), width=5)
    draw.text((80, 75), "CASE 23 : PARADOX", fill=(32, 26, 22), font=load_font(62))
    draw.line((80, 155, size - 80, 155), fill=(140, 32, 26), width=5)
    lines = [
        "DETECTIVE: DALE VANDERMEER",
        "LOCATION : RUSTY LAKE ROOM",
        "",
        "EVIDENCE LOG:",
        "- CHECK COAT POCKET & ARMCHAIR",
        "- RESTORE TORN PHOTOGRAPH",
        "- ALIGN CLOCK TO THE PAST",
        "- TUNE TELEVISION TO CH 04",
        "- DO NOT TRUST THE MIRROR",
    ]
    f = load_font(36, bold=False)
    for i, ln in enumerate(lines):
        draw.text((85, 200 + i * 64), ln, fill=(44, 38, 32), font=f)
    # Red stamp
    draw.rectangle((600, 760, 920, 880), outline=(156, 32, 26), width=7)
    draw.text((626, 795), "CONFIDENTIAL", fill=(156, 32, 26), font=load_font(36))
    save_png(img, output_png)


def gen_globe_map(output_png, size=1024):
    """Antique sepia equirectangular world map for the openable globe."""
    w, h = size, size // 2
    img = Image.new("RGB", (w, h), (188, 166, 126))
    draw = ImageDraw.Draw(img)
    # Stylized vintage landmass blobs
    land = (138, 114, 78)
    outline = (78, 58, 36)
    blobs = [
        [(140, 90), (260, 70), (310, 160), (240, 220), (170, 190)],       # N America
        [(240, 240), (320, 260), (300, 410), (250, 420), (220, 310)],     # S America
        [(460, 85), (620, 80), (650, 180), (540, 200), (470, 155)],       # Europe
        [(490, 205), (620, 215), (600, 380), (520, 390), (470, 280)],     # Africa
        [(630, 85), (890, 95), (920, 240), (760, 265), (650, 195)],       # Asia
        [(780, 310), (900, 315), (890, 405), (780, 395)],                 # Australia
    ]
    for poly in blobs:
        draw.polygon(poly, fill=land, outline=outline)
    # Latitude / longitude graticule lines
    for gx in range(0, w, w // 12):
        draw.line((gx, 0, gx, h), fill=(116, 96, 66), width=2)
    for gy in range(0, h, h // 6):
        draw.line((0, gy, w, gy), fill=(116, 96, 66), width=2)
    draw.line((0, h // 2, w, h // 2), fill=(142, 42, 34), width=4)  # Equator split seam!
    draw.text((492, 130), "RUSTY LAKE", fill=(120, 26, 22), font=load_font(22))
    save_png(img, output_png)


def gen_book_spines(output_png, size=1024):
    """5 vintage leather puzzle book spines on a single atlas."""
    w, h = size, size // 2
    img = Image.new("RGB", (w, h), (48, 32, 24))
    draw = ImageDraw.Draw(img)
    books = [
        ("PARADOX", (78, 28, 26)),
        ("THE LAKE", (30, 56, 48)),
        ("SEASONS", (44, 42, 68)),
        ("CASE 23", (68, 52, 30)),
        ("MEMORIES", (42, 40, 38)),
    ]
    sw = w // 5
    f = load_font(34)
    for i, (title, col) in enumerate(books):
        x0 = i * sw
        draw.rectangle((x0 + 4, 4, x0 + sw - 4, h - 4), fill=col, outline=(190, 156, 78), width=4)
        draw.line((x0 + 18, 64, x0 + sw - 18, 64), fill=(190, 156, 78), width=5)
        draw.line((x0 + 18, h - 64, x0 + sw - 18, h - 64), fill=(190, 156, 78), width=5)
        # Render vertical title rotated
        txt_img = Image.new("RGBA", (320, 60), (0, 0, 0, 0))
        td = ImageDraw.Draw(txt_img)
        bb = td.textbbox((0, 0), title, font=f)
        td.text((160 - (bb[2] - bb[0]) / 2, 10), title, fill=(216, 186, 106, 255), font=f)
        rot = txt_img.rotate(90, expand=True)
        img.paste(rot, (x0 + sw // 2 - 30, h // 2 - 160), rot)
    save_png(img, output_png)


def gen_matchbox_cover(output_png, size=512):
    """Classic Rusty Lake cream & crimson matchbox cover with black crow silhouette."""
    img = Image.new("RGB", (size, size), (222, 208, 178))
    draw = ImageDraw.Draw(img)
    draw.rectangle((22, 22, size - 22, size - 22), outline=(142, 36, 32), width=14)
    draw.rectangle((44, 44, size - 44, size - 44), outline=(36, 30, 26), width=4)
    # Stylized black crow diamond emblem
    cx, cy = size // 2, int(size * 0.45)
    draw.polygon([(cx, cy - 110), (cx + 95, cy), (cx, cy + 110), (cx - 95, cy)], fill=(142, 36, 32))
    draw.ellipse((cx - 42, cy - 46, cx + 42, cy + 48), fill=(22, 20, 20))
    draw.polygon([(cx + 25, cy - 22), (cx + 72, cy - 10), (cx + 25, cy + 6)], fill=(22, 20, 20))
    draw.ellipse((cx + 8, cy - 22, cx + 22, cy - 8), fill=(235, 228, 206))
    f = load_font(46)
    bb = draw.textbbox((0, 0), "RUSTY LAKE", font=f)
    draw.text((cx - (bb[2] - bb[0]) / 2, int(size * 0.76)), "RUSTY LAKE", fill=(30, 24, 22), font=f)
    save_png(img, output_png)


def gen_tape_label(output_png, size=512):
    img = Image.new("RGB", (size, size), (218, 208, 184))
    draw = ImageDraw.Draw(img)
    draw.rectangle((18, 18, size - 18, 130), fill=(138, 42, 34))
    draw.text((48, 48), "PARADOX — TAPE I", fill=(235, 228, 212), font=load_font(42))
    draw.text((48, 180), "SIDE A : THE ROOM", fill=(36, 30, 26), font=load_font(34))
    draw.line((40, 250, size - 40, 250), fill=(72, 62, 52), width=4)
    draw.text((48, 300), "1966 ARCHIVE", fill=(90, 78, 64), font=load_font(30))
    save_png(img, output_png)


def gen_clue_note(output_png, size=512):
    img = Image.new("RGB", (size, size), (222, 210, 182))
    draw = ImageDraw.Draw(img)
    for y in range(70, size - 40, 48):
        draw.line((28, y, size - 28, y), fill=(168, 174, 182), width=2)
    f = load_font(38, bold=False)
    draw.text((48, 80), "THE MIND IS A ROOM", fill=(32, 28, 26), font=f)
    draw.text((48, 176), "CLOCK : 04:25", fill=(142, 28, 24), font=load_font(44))
    draw.text((48, 272), "TV    : CH 04", fill=(32, 28, 26), font=load_font(42))
    draw.text((48, 368), "SAFE  : 23 - 07 - 66", fill=(32, 28, 26), font=load_font(38))
    save_png(img, output_png)


def gen_safe_dial(output_png, size=512):
    img = Image.new("RGB", (size, size), (26, 28, 30))
    draw = ImageDraw.Draw(img)
    cx, cy = size // 2, size // 2
    draw.ellipse((14, 14, size - 14, size - 14), outline=(205, 205, 200), width=6)
    f = load_font(28)
    for i in range(50):
        ang = math.radians(i * 7.2 - 90.0)
        major = (i % 5 == 0)
        r0 = size * (0.37 if major else 0.41)
        r1 = size * 0.46
        draw.line(
            (cx + math.cos(ang) * r0, cy + math.sin(ang) * r0, cx + math.cos(ang) * r1, cy + math.sin(ang) * r1),
            fill=(220, 220, 215), width=4 if major else 2,
        )
        if major:
            lbl = str(i * 2)
            tx, ty = cx + math.cos(ang) * (size * 0.29), cy + math.sin(ang) * (size * 0.29)
            bb = draw.textbbox((0, 0), lbl, font=f)
            draw.text((tx - (bb[2] - bb[0]) / 2, ty - (bb[3] - bb[1]) / 2), lbl, fill=(225, 225, 218), font=f)
    save_png(img, output_png)


GENERATORS = {
    "clock_dial": gen_clock_dial,
    "tv_screen": gen_tv_screen,
    "room_wallpaper": gen_room_wallpaper,
    "room_parquet": gen_room_parquet,
    "photo_puzzle": gen_photo_puzzle,
    "photo_clue_back": gen_photo_clue_back,
    "lake_painting": gen_lake_painting,
    "dossier_pages": gen_dossier_pages,
    "globe_map": gen_globe_map,
    "book_spines": gen_book_spines,
    "matchbox_cover": gen_matchbox_cover,
    "tape_label": gen_tape_label,
    "clue_note": gen_clue_note,
    "safe_dial": gen_safe_dial,
}


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--type", required=True, choices=list(GENERATORS.keys()) + ["all"])
    p.add_argument("--output", required=True, help="Output PNG path or directory when --type=all")
    p.add_argument("--size", type=int, default=1024)
    args = p.parse_args()

    if args.type == "all":
        os.makedirs(args.output, exist_ok=True)
        for name, fn in GENERATORS.items():
            sz = 512 if name in ("tv_screen", "matchbox_cover", "tape_label", "clue_note", "safe_dial") else 1024
            fn(os.path.join(args.output, f"{name}.png"), sz)
    else:
        GENERATORS[args.type](args.output, args.size)


if __name__ == "__main__":
    main()

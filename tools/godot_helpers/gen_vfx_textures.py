import math, os
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

out_dir = r"c:\Users\halit\OneDrive\Desktop\Demo\godot_project\assets\textures"
os.makedirs(out_dir, exist_ok=True)
rng = np.random.default_rng(1972)

# 1. REAL ORGANIC WISPY CIGAR SMOKE PUFF TEXTURE (256x256 RGBA - ZERO SQUARES!)
N = 256
yy, xx = np.mgrid[0:N, 0:N]
nx = (xx - N * 0.5) / (N * 0.5)
ny = (yy - N * 0.5) / (N * 0.5)
r = np.sqrt(nx * nx + ny * ny)
radial = np.clip(1.0 - r, 0.0, 1.0) ** 2.2

# Smooth multi-octave value noise via upscaled random grids
def fbm(size, octaves=(4, 8, 16, 32)):
    acc = np.zeros((size, size), dtype=np.float64)
    w_sum = 0.0
    w = 1.0
    for o in octaves:
        grid = rng.random((o, o))
        im = Image.fromarray((grid * 255).astype(np.uint8)).resize((size, size), Image.BICUBIC)
        acc += (np.asarray(im, dtype=np.float64) / 255.0) * w
        w_sum += w
        w *= 0.52
    return acc / w_sum

noise = fbm(N)
# Curl / wispy cloud density with guaranteed 0 alpha at edges!
wisp = np.clip((noise - 0.28) * 1.85, 0.0, 1.0) * radial
wisp = np.clip(wisp * 1.45, 0.0, 1.0)
smoke_rgba = np.zeros((N, N, 4), dtype=np.uint8)
smoke_rgba[:, :, 0] = np.clip(205 + noise * 35, 0, 255).astype(np.uint8)
smoke_rgba[:, :, 1] = np.clip(212 + noise * 30, 0, 255).astype(np.uint8)
smoke_rgba[:, :, 2] = np.clip(222 + noise * 28, 0, 255).astype(np.uint8)
smoke_rgba[:, :, 3] = (wisp * 230).astype(np.uint8)
Image.fromarray(smoke_rgba, "RGBA").filter(ImageFilter.GaussianBlur(1.4)).save(os.path.join(out_dir, "cigar_smoke_wisp.png"))

# 2. SOFT FLOATING DUST MOTE BOKEH SPRITE (128x128 RGBA)
M = 128
yy2, xx2 = np.mgrid[0:M, 0:M]
r2 = np.sqrt(((xx2 - M*0.5)/(M*0.5))**2 + ((yy2 - M*0.5)/(M*0.5))**2)
glow = np.clip(1.0 - r2, 0.0, 1.0) ** 2.6
dust = np.zeros((M, M, 4), dtype=np.uint8)
dust[:, :, 0] = 255
dust[:, :, 1] = 242
dust[:, :, 2] = 208
dust[:, :, 3] = (glow * 255).astype(np.uint8)
Image.fromarray(dust, "RGBA").save(os.path.join(out_dir, "dust_mote.png"))

# 3. AUTHENTIC RUSTY LAKE VINTAGE SEPIA PHOTOGRAPH FOR DRAG-AND-DROP 3x3 JIGSAW (768x768)
W, H = 768, 768
img = Image.new("RGB", (W, H), (22, 34, 34))
dr = ImageDraw.Draw(img)

# Gradient twilight sky -> misty emerald Rusty Lake water
for y in range(H):
    if y < 410:
        t = y / 410.0
        col = (int(24 + 44*t), int(38 + 52*t), int(42 + 44*t))
    else:
        t = (y - 410) / (H - 410)
        col = (int(26 - 10*t), int(44 - 16*t), int(44 - 16*t))
    dr.line([(0, y), (W, y)], fill=col)

# Large glowing vintage Moon (upper center-left) + water reflection
mx, my, mr = 384, 178, 86
for rad in range(mr + 50, mr, -2):
    a = 1.0 - (rad - mr) / 50.0
    c = (int(68 + 120*a), int(86 + 115*a), int(80 + 100*a))
    dr.ellipse([mx-rad, my-rad, mx+rad, my+rad], outline=c, width=2)
dr.ellipse([mx-mr, my-mr, mx+mr, my+mr], fill=(238, 229, 200))

# Water moon shimmer bars
for i in range(18):
    wy = 428 + i * 16
    ww = max(14, int(115 - i * 4.5 + math.sin(i * 1.7) * 18))
    dr.rectangle([mx - ww, wy, mx + ww, wy + 6], fill=(168, 174, 152))

# Distant pine tree silhouettes along lake horizon
for x in range(0, W, 22):
    if 210 < x < 560:
        continue
    th = 95 + int(45 * abs(math.sin(x * 0.07)))
    dr.polygon([(x, 412), (x + 18, 412 - th), (x + 36, 412)], fill=(14, 22, 20))

# Iconic Rusty Lake Black Wooden Boat + Mr. Crow at stern + Laura silhouette standing in mist
dr.polygon([(220, 488), (552, 488), (508, 542), (262, 542)], fill=(18, 16, 15))
dr.rectangle([226, 484, 546, 494], fill=(42, 34, 26))
# Laura silhouette (center-left of boat, classic black dress + pale face)
dr.polygon([(318, 486), (376, 486), (362, 370), (332, 370)], fill=(16, 15, 18))
dr.ellipse([331, 326, 363, 368], fill=(228, 214, 196))
dr.arc([326, 320, 368, 370], start=180, end=360, fill=(24, 18, 14), width=10)
# Mr. Crow silhouette (right of boat, black coat + raven head + white eye!)
dr.polygon([(434, 486), (496, 486), (484, 376), (446, 376)], fill=(20, 20, 22))
dr.ellipse([446, 330, 488, 376], fill=(14, 15, 18))
dr.polygon([(448, 346), (412, 355), (448, 364)], fill=(38, 42, 46))
dr.ellipse([454, 344, 468, 358], fill=(242, 244, 240))
dr.ellipse([459, 349, 463, 353], fill=(10, 10, 12))

# Subtle engraved vintage timestamp "04:25" in bottom-right water reflection + "THE LAKE" top border
try:
    font_big = ImageFont.truetype(r"C:\Windows\Fonts\georgia.ttf", 52)
    font_sm  = ImageFont.truetype(r"C:\Windows\Fonts\georgia.ttf", 28)
except Exception:
    font_big = ImageFont.load_default()
    font_sm  = font_big

dr.text((536, 650), "04:25", fill=(236, 216, 154), font=font_big)
dr.text((48, 668), "RUSTY LAKE • 1972", fill=(186, 178, 148), font=font_sm)

# Vintage sepia film grain & vignette border
arr = np.asarray(img, dtype=np.float64)
grain = rng.normal(0, 5.5, arr.shape)
yy3, xx3 = np.mgrid[0:H, 0:W]
rv = np.sqrt(((xx3 - W*0.5)/(W*0.58))**2 + ((yy3 - H*0.5)/(H*0.58))**2)
vig = np.clip(1.0 - (rv ** 2.4) * 0.45, 0.32, 1.0)[:, :, None]
arr = np.clip((arr + grain) * vig, 0, 255).astype(np.uint8)
final_img = Image.fromarray(arr, "RGB")
dr2 = ImageDraw.Draw(final_img)
dr2.rectangle([6, 6, W-7, H-7], outline=(165, 140, 92), width=6)
final_img.save(os.path.join(out_dir, "laura_lake_photo.png"))
print("TEXTURES_CREATED_OK!")

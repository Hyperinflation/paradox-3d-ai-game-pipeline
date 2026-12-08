"""
Prepares 4 ultra-clean, studio-masked 1024x1024 reference PNGs from the user's
official Cube Escape: Paradox artwork for high-craft TRELLIS.2 INT8 3D sculpting:
  1. dale_head_trellis.png   (Symmetrical official Dale head: hair, face, mustache, beard, collar)
  2. dale_bust_trellis.png   (Symmetrical official Dale upper bust: head + camel jacket + shirt + black tie)
  3. crow_head_trellis.png   (Official painterly Mr. Crow raven head + beak + eye + white bow tie, zero armchair/bg)
  4. crow_bust_trellis.png   (Official painterly Mr. Crow torso & head: raven head + white bow tie + silver vest + tweed jacket, zero armchair/bg)

Uses precise silhouette polygon masking + soft 1px anti-aliased edge feathering onto
a bright neutral studio backdrop (RGB 220,220,220) so TRELLIS.2's BiRefNet segments
dark black feathers, dark hair, and dark suit outlines cleanly with zero background bleed.
"""

from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter, ImageEnhance

DALE_SRC = Path(r"C:\Users\halit\.gemini\antigravity\brain\db12eae7-c35c-4db7-a1b8-79564928d734\.user_uploaded\media_1796498382877_beaa8361.jpg")
CROW_SRC = Path(r"C:\Users\halit\.gemini\antigravity\brain\db12eae7-c35c-4db7-a1b8-79564928d734\.user_uploaded\media_1796498393949_28d1b99b.jpg")
OUT_DIR = Path("assets_source/concepts")
OUT_DIR.mkdir(parents=True, exist_ok=True)

STUDIO_BG = (224, 224, 224)


def apply_polygon_mask_and_center(
    crop_img: Image.Image,
    norm_poly: list,
    target: int = 1024,
    fill_frac: float = 0.80,
    bg=STUDIO_BG,
    feather: float = 1.2,
    sharpen: bool = True,
) -> Image.Image:
    """
    Applies a normalized [(nx, ny), ...] polygon cutout mask on a 4x supersampled
    version of crop_img for razor-sharp anti-aliased edges, composites onto clean
    neutral studio gray, and centers at target x target.
    """
    w, h = crop_img.size
    # Upscale crop first so polygon edges are silky smooth
    scale = (target * fill_frac) / max(w, h)
    nw, nh = max(1, int(round(w * scale))), max(1, int(round(h * scale)))
    up = crop_img.resize((nw, nh), Image.Resampling.LANCZOS)
    if sharpen:
        up = up.filter(ImageFilter.UnsharpMask(radius=1.8, percent=115, threshold=2))
        up = ImageEnhance.Contrast(up).enhance(1.06)

    # Build supersampled mask (2x)
    mw, mh = nw * 2, nh * 2
    mask_2x = Image.new("L", (mw, mh), 0)
    draw = ImageDraw.Draw(mask_2x)
    pts = [(nx * mw, ny * mh) for nx, ny in norm_poly]
    draw.polygon(pts, fill=255)
    mask = mask_2x.resize((nw, nh), Image.Resampling.LANCZOS)
    if feather > 0:
        mask = mask.filter(ImageFilter.GaussianBlur(radius=feather))

    # Composite tightly cropped masked bounding box onto 1024x1024 studio canvas
    bbox = mask.getbbox()
    if bbox:
        up = up.crop(bbox)
        mask = mask.crop(bbox)
        cw, ch = up.size
        s2 = (target * fill_frac) / max(cw, ch)
        fw, fh = max(1, int(round(cw * s2))), max(1, int(round(ch * s2)))
        up = up.resize((fw, fh), Image.Resampling.LANCZOS)
        mask = mask.resize((fw, fh), Image.Resampling.LANCZOS)
    else:
        fw, fh = nw, nh

    canvas = Image.new("RGB", (target, target), bg)
    ox = (target - fw) // 2
    oy = (target - fh) // 2
    canvas.paste(up, (ox, oy), mask)
    return canvas


def mirror_right_half(img: Image.Image, center_x: int, right_x: int, top_y: int, bot_y: int) -> Image.Image:
    right_half = img.crop((center_x, top_y, right_x, bot_y))
    left_half = right_half.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
    w, h = right_half.size
    full = Image.new("RGB", (w * 2, h))
    full.paste(left_half, (0, 0))
    full.paste(right_half, (w, 0))
    return full


def mirror_poly_from_right(right_pts: list) -> list:
    """
    Given normalized points on the right half (nx in [0.5, 1.0]) going from top-center
    down around the right edge to bottom-center, automatically mirrors them to form a
    closed symmetric polygon.
    """
    left_pts = [(1.0 - nx, ny) for nx, ny in reversed(right_pts)]
    return right_pts + left_pts


def main():
    dale_im = Image.open(DALE_SRC).convert("RGB")
    crow_im = Image.open(CROW_SRC).convert("RGB")

    # =========================================================================
    # 1. DALE HEAD (Symmetrical official illustrated right half: x=156..184, y=148..208)
    # =========================================================================
    dale_head_crop = mirror_right_half(dale_im, center_x=156, right_x=184, top_y=148, bot_y=208)
    # Right half outline of Dale's head + hair + ear + beard + neck (nx: 0.5..1.0, ny: 0..1)
    dale_head_right = [
        (0.50, 0.04),
        (0.62, 0.05),
        (0.73, 0.10),
        (0.80, 0.21),
        (0.83, 0.35),
        (0.84, 0.45),  # ear outer
        (0.82, 0.55),
        (0.77, 0.65),  # jawline / beard
        (0.71, 0.77),
        (0.65, 0.86),  # chin / beard bottom
        (0.67, 0.96),  # neck base
        (0.50, 0.98),
    ]
    dale_head_poly = mirror_poly_from_right(dale_head_right)
    apply_polygon_mask_and_center(dale_head_crop, dale_head_poly, 1024, 0.76).save(
        OUT_DIR / "dale_head_trellis.png"
    )

    # =========================================================================
    # 2. DALE UPPER BUST (Head + Camel Suit Shoulders + Lapels + Cream Shirt + Black Tie)
    # Cropped cleanly at mid-torso (y=148..262) so hands/sitting legs/red sofa are excluded!
    # =========================================================================
    dale_bust_crop = mirror_right_half(dale_im, center_x=156, right_x=220, top_y=148, bot_y=262)
    dale_bust_right = [
        (0.50, 0.02),
        (0.56, 0.03),
        (0.61, 0.07),
        (0.635, 0.16),
        (0.645, 0.25),  # ear
        (0.62, 0.34),   # beard cheek
        (0.59, 0.43),   # neck/collar
        (0.75, 0.50),   # shoulder top
        (0.84, 0.57),   # outer shoulder
        (0.90, 0.72),   # upper sleeve
        (0.94, 0.88),   # elbow/outer sleeve
        (0.92, 0.98),   # bottom bust cut
        (0.50, 0.98),
    ]
    dale_bust_poly = mirror_poly_from_right(dale_bust_right)
    apply_polygon_mask_and_center(dale_bust_crop, dale_bust_poly, 1024, 0.80).save(
        OUT_DIR / "dale_bust_trellis.png"
    )

    # =========================================================================
    # 3. MR. CROW HEAD + LONG BEAK + WHITE BOW TIE (x=730..940, y=126..278)
    # Cleanly isolates ONLY the black feathered raven head, long beak & white bow tie!
    # Zero wallpaper, zero cream armchair backrest!
    # =========================================================================
    crow_head_crop = crow_im.crop((730, 126, 940, 278))
    crow_head_poly = [
        # Beak tip (far left) -> top of beak -> forehead -> crown -> back of head
        (0.085, 0.395),  # sharp beak tip
        (0.18, 0.315),   # upper beak ridge
        (0.32, 0.250),   # beak base top
        (0.41, 0.165),   # forehead feathers
        (0.51, 0.085),   # crown top
        (0.66, 0.095),   # upper back head
        (0.79, 0.185),   # back of head
        (0.87, 0.345),   # lower back head
        (0.89, 0.530),   # nape feathers
        (0.86, 0.710),   # neck back right
        (0.77, 0.785),   # collar/bowtie right
        (0.71, 0.875),   # bow tie right bottom
        (0.59, 0.925),   # shirt center below bow tie
        (0.49, 0.895),   # bow tie left bottom
        (0.46, 0.775),   # bow tie left top / neck throat
        (0.43, 0.655),   # throat fluff
        (0.41, 0.490),   # under lower beak base
        (0.28, 0.465),   # lower beak edge
        (0.14, 0.430),   # near beak tip bottom
    ]
    apply_polygon_mask_and_center(crow_head_crop, crow_head_poly, 1024, 0.80).save(
        OUT_DIR / "crow_head_trellis.png"
    )

    # =========================================================================
    # 4. MR. CROW UPPER BUST (Head + Bow Tie + Silver Vest + Brown Tweed Jacket)
    # Crop (x=710..948, y=126..420) — cleanly cuts away BOTH wallpaper AND armchair!
    # =========================================================================
    crow_bust_crop = crow_im.crop((710, 126, 948, 420))
    crow_bust_poly = [
        # Raven beak & head
        (0.165, 0.205),  # beak tip
        (0.25, 0.162),   # upper beak
        (0.38, 0.125),   # beak base
        (0.46, 0.080),   # forehead
        (0.56, 0.042),   # crown
        (0.69, 0.050),   # back crown
        (0.81, 0.105),   # back head
        (0.87, 0.215),   # nape
        (0.85, 0.345),   # back neck into collar
        # Right shoulder & tweed jacket sleeve (viewer's right — excluding chair backrest!)
        (0.92, 0.415),   # shoulder top
        (0.96, 0.515),   # outer right arm
        (0.91, 0.655),   # lower right sleeve
        (0.79, 0.785),   # cuff / wrist right
        (0.65, 0.840),   # hand on armrest right
        (0.53, 0.885),   # hand fingertips
        (0.47, 0.960),   # lower vest / jacket bottom center
        (0.30, 0.960),   # jacket bottom left
        (0.33, 0.805),   # jacket left edge near waist
        (0.38, 0.680),   # left torso under sleeve
        # Viewer's left arm extending left (excluding chair armrest below it!)
        (0.22, 0.745),   # left hand bottom
        (0.06, 0.730),   # left hand fingers
        (0.05, 0.635),   # left wrist top
        (0.18, 0.565),   # left forearm top
        (0.37, 0.485),   # left shoulder sleeve
        (0.45, 0.385),   # left lapel collar (excluding cream chair cushion!)
        (0.51, 0.355),   # throat below head
        (0.48, 0.265),   # chin fluff
        (0.44, 0.240),   # under beak
        (0.30, 0.232),   # lower beak
    ]
    apply_polygon_mask_and_center(crow_bust_crop, crow_bust_poly, 1024, 0.82).save(
        OUT_DIR / "crow_bust_trellis.png"
    )

    print("[OK] Generated 4 surgically masked studio-gray character refs in assets_source/concepts/")


if __name__ == "__main__":
    main()

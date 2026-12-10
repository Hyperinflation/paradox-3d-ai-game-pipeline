"""Compose high-res studio comparison contact sheets for the 4K Colab 3D AI pipeline."""

import json
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageOps

ROOT = Path(__file__).resolve().parent.parent
INPUT_DIR = ROOT / "input_images"
OUT_ROOT = ROOT / "outputs"
RENDERS_DIR = OUT_ROOT / "renders_local"
SHEETS_DIR = OUT_ROOT / "comparison_sheets"
SHEETS_DIR.mkdir(parents=True, exist_ok=True)

SUMMARY = json.loads((RENDERS_DIR / "render_summary.json").read_text(encoding="utf-8-sig"))
HY_METRICS = json.loads((OUT_ROOT / "hunyuan21" / "hunyuan21_metrics.json").read_text(encoding="utf-8-sig"))
T2_METRICS = json.loads((OUT_ROOT / "trellis2" / "trellis2_metrics.json").read_text(encoding="utf-8-sig"))
PC_METRICS = json.loads((OUT_ROOT / "partcrafter" / "partcrafter_metrics.json").read_text(encoding="utf-8-sig"))

CONCEPTS = [
    ("armchair_body", "armchair_body.png", "Kapitone Koltuk (Armchair)"),
    ("dale_full_apose_nano", "dale_full_apose_nano.png", "Dale Karakteri (A-Pose)"),
    ("desk_chair", "desk_chair.png", "Calisma Sandalyesi (Desk Chair)"),
    ("mr_crow_part_head_nano", "mr_crow_part_head_nano.png", "Mr. Crow Basi (Head Asset)"),
    ("typewriter_body", "typewriter_body.png", "Vintage Daktilo (Typewriter)"),
]


def load_font(size, bold=False):
    candidates = [
        r"C:\Windows\Fonts\segoeuib.ttf" if bold else r"C:\Windows\Fonts\segoeui.ttf",
        r"C:\Windows\Fonts\arialbd.ttf" if bold else r"C:\Windows\Fonts\arial.ttf",
    ]
    for c in candidates:
        if Path(c).exists():
            return ImageFont.truetype(c, size)
    return ImageFont.load_default()


FONT_TITLE = load_font(30, bold=True)
FONT_SUB = load_font(18, bold=False)
FONT_HDR = load_font(19, bold=True)
FONT_META = load_font(15, bold=False)
FONT_BADGE = load_font(16, bold=True)

BG_COLOR = (16, 18, 24)
CARD_BG = (26, 30, 39)
BORDER_COL = (56, 63, 78)
ACCENT_BLUE = (92, 168, 255)
ACCENT_GREEN = (74, 214, 142)
ACCENT_AMBER = (246, 186, 74)
ACCENT_RED = (238, 92, 92)
TEXT_MAIN = (240, 244, 250)
TEXT_MUTED = (166, 175, 192)


def get_studio_report(cid):
    p = OUT_ROOT / "studio_retopo_4kbake_rigify" / f"{cid}_hy21_report.json"
    if p.exists():
        return json.loads(p.read_text(encoding="utf-8-sig"))
    return {}


def fit_tile(img_path, size=(460, 460), bg=(22, 25, 32)):
    if not img_path or not Path(img_path).exists():
        im = Image.new("RGB", size, bg)
        d = ImageDraw.Draw(im)
        d.text((size[0] // 2 - 35, size[1] // 2 - 10), "YOK", fill=TEXT_MUTED, font=FONT_HDR)
        return im
    src = Image.open(img_path)
    if src.mode == "RGBA":
        canvas = Image.new("RGB", src.size, bg)
        canvas.paste(src, mask=src.split()[3])
        src = canvas
    else:
        src = src.convert("RGB")
    contained = ImageOps.contain(src, size, method=Image.Resampling.LANCZOS)
    out = Image.new("RGB", size, bg)
    out.paste(contained, ((size[0] - contained.width) // 2, (size[1] - contained.height) // 2))
    return out


def make_card(img_path, title, subtitle, tile_size=460, accent=ACCENT_BLUE):
    pad = 12
    hdr_h = 34
    ftr_h = 30
    w = tile_size + pad * 2
    h = hdr_h + tile_size + ftr_h + pad * 2
    card = Image.new("RGB", (w, h), CARD_BG)
    draw = ImageDraw.Draw(card)
    draw.rectangle([0, 0, w - 1, h - 1], outline=BORDER_COL, width=2)
    draw.rectangle([0, 0, w - 1, 5], fill=accent)

    draw.text((pad, 10), title, fill=TEXT_MAIN, font=FONT_HDR)
    tile = fit_tile(img_path, (tile_size, tile_size))
    card.paste(tile, (pad, hdr_h + pad // 2))
    draw.text((pad, hdr_h + tile_size + pad), subtitle, fill=TEXT_MUTED, font=FONT_META)
    return card


def get_render(cid, suffix, view):
    s = SUMMARY.get(f"{cid}__{suffix}")
    if not s:
        return None
    p = s.get("renders", {}).get(view)
    return Path(p) if p else None


def make_info_card(cid, nice_name, tile_size=460):
    pad = 14
    hdr_h = 34
    ftr_h = 30
    w = tile_size + pad * 2
    h = hdr_h + tile_size + ftr_h + pad * 2
    card = Image.new("RGB", (w, h), CARD_BG)
    draw = ImageDraw.Draw(card)
    draw.rectangle([0, 0, w - 1, h - 1], outline=BORDER_COL, width=2)
    draw.rectangle([0, 0, w - 1, 5], fill=ACCENT_GREEN)

    draw.text((pad, 10), "COLAB + STUDIO METRIK OZETI", fill=ACCENT_GREEN, font=FONT_HDR)

    hy = HY_METRICS.get(cid, {})
    pc = PC_METRICS.get(cid, {})
    t2 = T2_METRICS.get(cid, {})
    rep = get_studio_report(cid)
    s_hy = SUMMARY.get(f"{cid}__hy21", {})
    s_st = SUMMARY.get(f"{cid}__hy21_studio", {})
    s_pc = SUMMARY.get(f"{cid}__partcrafter", {})

    quads = rep.get("quads", s_st.get("restored_quads", 0))
    lines = [
        ("head", f"Varlik: {nice_name}"),
        ("gap", ""),
        ("sec_g", "[1] Hunyuan3D 2.1 (A100 Shape + L4 Paint)"),
        ("txt", f"  Shape (512^3): {hy.get('shape_time_s', 0):.0f}s | {hy.get('shape_faces', 0):,} yuz"),
        ("txt", f"  Paint (6-gorus 2K): {hy.get('paint_time_s', 0):.0f}s | {s_hy.get('triangles', 0):,} tri | {s_hy.get('file_mb', 0)} MB"),
        ("gap", ""),
        ("sec_g", "[2] BLOK B Studio (Quad + 4K Bake + Matte)"),
        ("txt", f"  QuadriFlow: {quads:,} Pure Quad ({s_st.get('triangles', 0):,} GLB tri)"),
        ("txt", f"  Doku: 4096x4096 4-Kanal (Alb/Norm/Rough/Met)"),
        ("txt", f"  Boyut: {s_st.get('file_mb', 0)} MB | Rigify: {'Evet' if rep.get('rigify_dual_quat') else 'Hayir (Prop/Basi)'}"),
        ("gap", ""),
        ("sec_a", "[3] PartCrafter (A100 6-Parca)"),
        ("txt", f"  Sure: {pc.get('time_s', 0):.0f}s | {pc.get('valid_parts', 0)}/6 parca | {s_pc.get('triangles', 0):,} tri"),
        ("txt", f"  Boyut: {s_pc.get('file_mb', 0)} MB (dokusuz alt-parca ayrimi)"),
        ("gap", ""),
        ("sec_r", "[4] TRELLIS.2 Colab Teshis (Bozuk Ag)"),
        ("txt", f"  Sure: {t2.get('time_s', 0):.0f}s | {t2.get('pipeline_type', '?')} | 4096px"),
        ("txt", "  Sorun: Colab cu130/mslk+tf5 voksel gurultusu!"),
        ("txt", "  Not: Yerel RTX 5070 / uyumlu env ile duzeltilebilir."),
    ]

    y = 50
    for kind, text in lines:
        if kind == "gap":
            y += 10
            continue
        if kind == "head":
            draw.text((pad, y), text, fill=TEXT_MAIN, font=FONT_BADGE)
            y += 24
        elif kind == "sec_g":
            draw.text((pad, y), text, fill=ACCENT_GREEN, font=FONT_BADGE)
            y += 23
        elif kind == "sec_a":
            draw.text((pad, y), text, fill=ACCENT_AMBER, font=FONT_BADGE)
            y += 23
        elif kind == "sec_r":
            draw.text((pad, y), text, fill=ACCENT_RED, font=FONT_BADGE)
            y += 23
        else:
            draw.text((pad, y), text, fill=TEXT_MUTED, font=FONT_META)
            y += 21
    return card


# 1. Per-concept 2-row x 5-column comparison boards
for cid, png_name, nice_name in CONCEPTS:
    tile = 450
    gap = 16
    margin = 24
    banner_h = 84

    rep = get_studio_report(cid)
    quads = rep.get("quads", 0)
    s_hy = SUMMARY.get(f"{cid}__hy21", {})
    s_st = SUMMARY.get(f"{cid}__hy21_studio", {})
    s_pc = SUMMARY.get(f"{cid}__partcrafter", {})
    s_t2 = SUMMARY.get(f"{cid}__trellis2", {})

    row1 = [
        make_card(INPUT_DIR / png_name, "1. 2D Konsept Girdisi", png_name, tile, ACCENT_AMBER),
        make_card(
            get_render(cid, "hy21", "front"),
            "2. Hunyuan3D 2.1 Ham (2K PBR)",
            f"{s_hy.get('triangles', 0):,} tri | 2048px | {s_hy.get('file_mb', 0)} MB",
            tile,
            ACCENT_BLUE,
        ),
        make_card(
            get_render(cid, "hy21_studio", "front"),
            "3. BLOK B Studio 4K Bake + Matte",
            f"{quads:,} Pure Quad | 4096px 4-Ch | {s_st.get('file_mb', 0)} MB",
            tile,
            ACCENT_GREEN,
        ),
        make_card(
            get_render(cid, "partcrafter", "exploded") or get_render(cid, "partcrafter", "front"),
            "4. PartCrafter 6-Parca (Patlatilmis)",
            f"6 ayri parca | {s_pc.get('triangles', 0):,} tri | {s_pc.get('file_mb', 0)} MB",
            tile,
            ACCENT_AMBER,
        ),
        make_card(
            get_render(cid, "trellis2", "front"),
            "5. TRELLIS.2 Colab (Hata Teshisi)",
            f"Voksel gurultusu | {s_t2.get('triangles', 0):,} tri | cu130/mslk bug",
            tile,
            ACCENT_RED,
        ),
    ]

    row2 = [
        make_info_card(cid, nice_name, tile),
        make_card(
            get_render(cid, "hy21", "wire"),
            "Hunyuan Ham — Ucgen Corbasi Ag",
            f"{s_hy.get('triangles', 0):,} ham ucgen (duzensiz topoloji)",
            tile,
            ACCENT_BLUE,
        ),
        make_card(
            get_render(cid, "hy21_studio", "wire"),
            "BLOK B Studio — Pure-Quad Ag",
            f"{quads:,} saf dortgen (QuadriFlow + temiz akis)",
            tile,
            ACCENT_GREEN,
        ),
        make_card(
            get_render(cid, "hy21_studio", "back"),
            "BLOK B Studio 4K — Arka 3/4",
            "4096px Normal + Matte Roughness arka yuzey",
            tile,
            ACCENT_GREEN,
        ),
        make_card(
            get_render(cid, "partcrafter", "front"),
            "PartCrafter — Birlesik Gorunum",
            "6 ayri renkli 3B alt-mesh birlesimi",
            tile,
            ACCENT_AMBER,
        ),
    ]

    cw, ch = row1[0].size
    total_w = margin * 2 + cw * 5 + gap * 4
    total_h = margin * 2 + banner_h + ch * 2 + gap
    sheet = Image.new("RGB", (total_w, total_h), BG_COLOR)
    d = ImageDraw.Draw(sheet)
    d.text((margin, margin), f"4K COLAB 3B MODEL KIYASLAMA PAFTASI  |  {nice_name}", fill=TEXT_MAIN, font=FONT_TITLE)
    d.text(
        (margin, margin + 40),
        "Blender 5.3 Cycles OPTIX (RTX 5070, 0 Birim) | AgX | Hunyuan3D 2.1 vs BLOK B Studio 4K Bake vs PartCrafter vs TRELLIS.2 Teshis",
        fill=TEXT_MUTED,
        font=FONT_SUB,
    )

    for col, card in enumerate(row1):
        sheet.paste(card, (margin + col * (cw + gap), margin + banner_h))
    for col, card in enumerate(row2):
        sheet.paste(card, (margin + col * (cw + gap), margin + banner_h + ch + gap))

    out_path = SHEETS_DIR / f"compare_{cid}.png"
    sheet.save(out_path, optimize=True)
    print(f"[OK] {out_path.name} ({sheet.width}x{sheet.height})")

# 2. Master Overview Grid (5 rows x 5 cols)
tile_o = 360
gap_o = 12
margin_o = 22
banner_o = 78
rows_o = []
for cid, png_name, nice_name in CONCEPTS:
    rep = get_studio_report(cid)
    quads = rep.get("quads", 0)
    s_st = SUMMARY.get(f"{cid}__hy21_studio", {})
    s_pc = SUMMARY.get(f"{cid}__partcrafter", {})
    rows_o.append([
        make_card(INPUT_DIR / png_name, nice_name, "2D Konsept", tile_o, ACCENT_AMBER),
        make_card(get_render(cid, "hy21", "front"), "Hunyuan3D 2.1 Ham", "40K tri | 2048px PBR", tile_o, ACCENT_BLUE),
        make_card(get_render(cid, "hy21_studio", "front"), "BLOK B Studio 4K", f"{quads:,} Quad | 4096px | {s_st.get('file_mb', 0)} MB", tile_o, ACCENT_GREEN),
        make_card(get_render(cid, "hy21_studio", "wire"), "Pure-Quad Topoloji", f"{quads:,} QuadriFlow", tile_o, ACCENT_GREEN),
        make_card(get_render(cid, "partcrafter", "exploded") or get_render(cid, "partcrafter", "front"), "PartCrafter 6-Parca", f"6 parca | {s_pc.get('file_mb', 0)} MB", tile_o, ACCENT_AMBER),
    ])

cw, ch = rows_o[0][0].size
ow = margin_o * 2 + cw * 5 + gap_o * 4
oh = margin_o * 2 + banner_o + ch * len(rows_o) + gap_o * (len(rows_o) - 1)
ov = Image.new("RGB", (ow, oh), BG_COLOR)
od = ImageDraw.Draw(ov)
od.text((margin_o, margin_o), "TUM 4K COLAB 3B MODELLERI — GENEL OZET PAFTASI (5/5 VARLIK)", fill=TEXT_MAIN, font=FONT_TITLE)
od.text((margin_o, margin_o + 40), "Hunyuan3D 2.1 (A100 512^3 + L4 PBR) -> BLOK B Studio (Pure-Quad + 4K Bake + Matte) & PartCrafter 6-Parca | RTX 5070 OPTIX Render", fill=TEXT_MUTED, font=FONT_SUB)
for r_idx, r_cards in enumerate(rows_o):
    for c_idx, card in enumerate(r_cards):
        ov.paste(card, (margin_o + c_idx * (cw + gap_o), margin_o + banner_o + r_idx * (ch + gap_o)))

ov_path = SHEETS_DIR / "overview_all_5_models.png"
ov.save(ov_path, optimize=True)
print(f"[OK] {ov_path.name} ({ov.width}x{ov.height})")

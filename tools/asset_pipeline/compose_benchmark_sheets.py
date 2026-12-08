"""
Studio Benchmark Contact Sheet Composer (PIL)
---------------------------------------------
Takes rendered view PNGs + metrics JSONs from `render_model_benchmark.py` and
produces crisp, publication-grade annotated studio comparison sheets:
  - mode=single:    Reference + Row 1 (PBR Front, 3/4, Back) + Row 2 (Clay Front, 3/4) + Metrics
  - mode=compare:   Side-by-side Model A vs Model B (Row 1 PBR + Row 2 Clay each) + Ref + Metrics Table
  - mode=exploded:  PartCrafter Assembled & Exploded pastel parts vs Single-Piece TRELLIS.2 baseline
  - mode=retopo:    Raw High-Poly vs QuadriFlow + 4K Cycles Baked (PBR + Clay + Wireframe) + Metrics
"""

import argparse
import json
import os
from PIL import Image, ImageDraw, ImageFont


BG_COLOR = (22, 24, 27)
CARD_BG = (32, 35, 40)
HEADER_BG = (16, 18, 21)
ACCENT_A = (102, 178, 255)   # TRELLIS.2 / Model A blue
ACCENT_B = (255, 168, 76)    # Hunyuan3D 2.1 / Model B amber
ACCENT_C = (126, 217, 152)   # PartCrafter / Retopo green
TEXT_MAIN = (240, 242, 246)
TEXT_MUTED = (168, 175, 186)
BORDER = (58, 63, 72)


def get_font(size: int, bold: bool = False):
    candidates = [
        r"C:\Windows\Fonts\segoeuib.ttf" if bold else r"C:\Windows\Fonts\segoeui.ttf",
        r"C:\Windows\Fonts\arialbd.ttf" if bold else r"C:\Windows\Fonts\arial.ttf",
        r"C:\Windows\Fonts\consolab.ttf" if bold else r"C:\Windows\Fonts\consola.ttf",
    ]
    for path in candidates:
        if os.path.exists(path):
            try:
                return ImageFont.truetype(path, size)
            except Exception:
                pass
    return ImageFont.load_default()


def load_fit(path: str, size: tuple[int, int], pad_color=(36, 38, 42)) -> Image.Image:
    w, h = size
    canvas = Image.new("RGB", (w, h), pad_color)
    if not path or not os.path.exists(path):
        draw = ImageDraw.Draw(canvas)
        f = get_font(18)
        draw.text((20, h // 2 - 10), f"Missing:\n{os.path.basename(path or 'N/A')}", fill=(200, 90, 90), font=f)
        return canvas
    img = Image.open(path).convert("RGB")
    img.thumbnail((w, h), Image.Resampling.LANCZOS)
    ox = (w - img.width) // 2
    oy = (h - img.height) // 2
    canvas.paste(img, (ox, oy))
    return canvas


def draw_tile(canvas: Image.Image, img_path: str, x: int, y: int, w: int, h: int, caption: str, accent=BORDER):
    draw = ImageDraw.Draw(canvas)
    tile = load_fit(img_path, (w, h))
    canvas.paste(tile, (x, y))
    draw.rectangle([x, y, x + w - 1, y + h - 1], outline=accent, width=2)
    # Caption pill top-left
    f = get_font(16, bold=True)
    bbox = draw.textbbox((0, 0), caption, font=f)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    px, py = x + 8, y + 8
    draw.rectangle([px, py, px + tw + 18, py + th + 14], fill=(16, 18, 22))
    draw.rectangle([px, py, px + tw + 18, py + th + 14], outline=accent, width=1)
    draw.text((px + 9, py + 4), caption, fill=TEXT_MAIN, font=f)


def fmt_int(v):
    if v is None:
        return "N/A"
    return f"{int(v):,}"


def fmt_tex(m: dict) -> str:
    res = m.get("texture_resolution")
    if not res or res == [0, 0]:
        return "None"
    return f"{res[0]}x{res[1]}"


def fmt_pbr(m: dict) -> str:
    has_rm = m.get("has_roughness_metallic", False)
    has_nrm = m.get("has_normal_map", False)
    parts = []
    if m.get("has_base_color_tex"):
        parts.append("Alb")
    if has_rm:
        parts.append("R/M")
    if has_nrm:
        parts.append("Nrm")
    return "+".join(parts) if parts else ("VCol" if m.get("has_vertex_colors") else "None")


def draw_metrics_box(draw: ImageDraw.ImageDraw, x: int, y: int, w: int, h: int, title: str, m: dict, accent):
    draw.rectangle([x, y, x + w, y + h], fill=CARD_BG, outline=accent, width=2)
    f_title = get_font(18, bold=True)
    f_key = get_font(15, bold=False)
    f_val = get_font(15, bold=True)
    draw.text((x + 14, y + 10), title, fill=accent, font=f_title)
    rows = [
        ("Triangles / Verts", f"{fmt_int(m.get('triangles'))} tris  |  {fmt_int(m.get('vertices'))} verts"),
        ("Non-Manifold Edges", f"{fmt_int(m.get('non_manifold_edges'))} raw  (welded: {fmt_int(m.get('welded_non_manifold_edges'))})"),
        ("Islands / Parts", f"{fmt_int(m.get('disconnected_islands'))} raw ({fmt_int(m.get('welded_disconnected_islands'))} welded)  |  {fmt_int(m.get('mesh_parts_count'))} mesh parts"),
        ("Textures / PBR", f"{fmt_tex(m)}  |  Maps: {fmt_pbr(m)}  |  R/M: {'Yes' if m.get('has_roughness_metallic') else 'No'}"),
        ("GLB Size / Quad%", f"{m.get('file_size_kb', 0):.1f} KB  |  Quads: {m.get('quad_pct', 0):.1f}%"),
    ]
    cy = y + 40
    for k, v in rows:
        draw.text((x + 14, cy), f"{k}:", fill=TEXT_MUTED, font=f_key)
        draw.text((x + 180, cy), v, fill=TEXT_MAIN, font=f_val)
        cy += 23


def compose_single(spec: dict, out_path: str):
    tw = 440
    pad = 16
    header_h = 68
    # Layout: 3 columns x 2 rows
    # Row 1: PBR Front, PBR 3/4, PBR Back
    # Row 2: Reference Photo, Clay Front, Clay 3/4
    W = pad * 4 + tw * 3
    metrics_h = 170
    H = header_h + pad * 4 + tw * 2 + metrics_h

    canvas = Image.new("RGB", (W, H), BG_COLOR)
    draw = ImageDraw.Draw(canvas)
    draw.rectangle([0, 0, W, header_h], fill=HEADER_BG)
    draw.text((pad, 14), spec.get("title", "Single Model Studio Audit"), fill=TEXT_MAIN, font=get_font(26, bold=True))
    draw.text((pad, 45), spec.get("subtitle", ""), fill=TEXT_MUTED, font=get_font(15))

    views = spec["views"]
    y1 = header_h + pad
    draw_tile(canvas, views.get("pbr_front"), pad, y1, tw, tw, "Row 1: Textured PBR — Front", ACCENT_A)
    draw_tile(canvas, views.get("pbr_34"), pad * 2 + tw, y1, tw, tw, "Row 1: Textured PBR — 3/4", ACCENT_A)
    draw_tile(canvas, views.get("pbr_back"), pad * 3 + tw * 2, y1, tw, tw, "Row 1: Textured PBR — Back", ACCENT_A)

    y2 = y1 + tw + pad
    draw_tile(canvas, spec.get("ref_image"), pad, y2, tw, tw, "Input Reference Photo", BORDER)
    draw_tile(canvas, views.get("clay_front"), pad * 2 + tw, y2, tw, tw, "Row 2: Clay Sculpt — Front", ACCENT_B)
    draw_tile(canvas, views.get("clay_34"), pad * 3 + tw * 2, y2, tw, tw, "Row 2: Clay Sculpt — 3/4", ACCENT_B)

    y3 = y2 + tw + pad
    draw_metrics_box(draw, pad, y3, W - pad * 2, metrics_h, f"Metrics — {spec.get('label', 'Model')}", spec.get("metrics", {}), ACCENT_A)

    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    canvas.save(out_path, quality=95)


def compose_compare(spec: dict, out_path: str):
    # Side-by-side comparison:
    # Left half: Model A (3 cols: Row1 PBR Front, 3/4, Back; Row2 Ref, Clay Front, Clay 3/4)
    # Right half: Model B (3 cols: Row1 PBR Front, 3/4, Back; Row2 Ref, Clay Front, Clay 3/4)
    # Even cleaner & higher density:
    # Left column (ref_w): Reference Photo (top) + Quick Verdict/Delta box (bottom)
    # Center block (3 tiles wide): Model A (Row 1: PBR Front/34/Back; Row 2: Clay Front/34 + Metrics A)
    # Right block (3 tiles wide): Model B (Row 1: PBR Front/34/Back; Row 2: Clay Front/34 + Metrics B)
    # Actually 2 stacked model bands OR side-by-side 2-column-of-3-tiles:
    # Let's check aspect ratio!
    # 2 stacked bands (Model A top, Model B bottom) vs Side-by-side:
    # With tw=380:
    #   Col 0 (Ref, 380px) | Gap | Model A (3 tiles? No, 5 views!)
    # Wait: Row 1 has 3 views (PBR Front, 3/4, Back), Row 2 has 2 views (Clay Front, 3/4)!
    # So each model fits in a neat 3x2 grid (6 slots: 3 PBR top, 2 Clay + 1 Metrics card bottom)!
    # Putting Model A (left 3x2) and Model B (right 3x2) side by side with a divider, plus Ref photo in Row 2 col 3?
    # Let's make it super readable at 2400px wide:
    # Header (76px)
    # Band A (Model A) LEFT (3 tiles of 360px = 1080px) | Ref strip in middle (320px)? Or Ref in top-left?
    # Even better:
    # Left Panel = Model A (3 cols x 2 rows, tile=360px):
    #   Row 1: [A PBR Front] [A PBR 3/4] [A PBR Back]
    #   Row 2: [A Clay Front] [A Clay 3/4] [Ref Photo]
    # Right Panel = Model B (3 cols x 2 rows, tile=360px):
    #   Row 1: [B PBR Front] [B PBR 3/4] [B PBR Back]
    #   Row 2: [B Clay Front] [B Clay 3/4] [Delta / Summary Card]
    # Bottom Row = [Metrics A (full left width)] [Metrics B (full right width)]
    # Total width: 16 + 3*360 + 2*10 + 28 + 3*360 + 2*10 + 16 = 2260px
    # Total height: 74 + 38 + 360 + 10 + 360 + 14 + 168 + 16 = 1040px (crisp ~2.17:1 widescreen!)
    tw = 360
    gap = 10
    mid_gap = 28
    pad = 16
    header_h = 72
    band_hdr = 34
    metrics_h = 166

    panel_w = tw * 3 + gap * 2
    W = pad * 2 + panel_w * 2 + mid_gap
    H = header_h + pad + band_hdr + tw * 2 + gap + pad + metrics_h + pad

    canvas = Image.new("RGB", (W, H), BG_COLOR)
    draw = ImageDraw.Draw(canvas)

    draw.rectangle([0, 0, W, header_h], fill=HEADER_BG)
    draw.text((pad, 12), spec.get("title", "Studio Benchmark Comparison"), fill=TEXT_MAIN, font=get_font(28, bold=True))
    draw.text((pad, 46), spec.get("subtitle", "Identical height, -Y front orientation, neutral 3-point Cycles OPTIX lighting"), fill=TEXT_MUTED, font=get_font(15))

    lx = pad
    rx = pad + panel_w + mid_gap
    y_bh = header_h + pad

    label_a = spec.get("label_a", "TRELLIS.2")
    label_b = spec.get("label_b", "Hunyuan3D 2.1")

    draw.rectangle([lx, y_bh, lx + panel_w, y_bh + band_hdr - 4], fill=(28, 42, 62), outline=ACCENT_A, width=2)
    draw.text((lx + 12, y_bh + 4), f"A: {label_a}", fill=ACCENT_A, font=get_font(19, bold=True))

    draw.rectangle([rx, y_bh, rx + panel_w, y_bh + band_hdr - 4], fill=(56, 38, 22), outline=ACCENT_B, width=2)
    draw.text((rx + 12, y_bh + 4), f"B: {label_b}", fill=ACCENT_B, font=get_font(19, bold=True))

    y1 = y_bh + band_hdr
    y2 = y1 + tw + gap

    va = spec["views_a"]
    vb = spec["views_b"]

    # Panel A
    draw_tile(canvas, va.get("pbr_front"), lx, y1, tw, tw, "PBR Front", ACCENT_A)
    draw_tile(canvas, va.get("pbr_34"), lx + tw + gap, y1, tw, tw, "PBR 3/4", ACCENT_A)
    draw_tile(canvas, va.get("pbr_back"), lx + (tw + gap) * 2, y1, tw, tw, "PBR Back", ACCENT_A)

    draw_tile(canvas, va.get("clay_front"), lx, y2, tw, tw, "Clay Sculpt Front", ACCENT_A)
    draw_tile(canvas, va.get("clay_34"), lx + tw + gap, y2, tw, tw, "Clay Sculpt 3/4", ACCENT_A)
    draw_tile(canvas, spec.get("ref_image"), lx + (tw + gap) * 2, y2, tw, tw, "Reference Photo", BORDER)

    # Panel B
    draw_tile(canvas, vb.get("pbr_front"), rx, y1, tw, tw, "PBR Front", ACCENT_B)
    draw_tile(canvas, vb.get("pbr_34"), rx + tw + gap, y1, tw, tw, "PBR 3/4", ACCENT_B)
    draw_tile(canvas, vb.get("pbr_back"), rx + (tw + gap) * 2, y1, tw, tw, "PBR Back", ACCENT_B)

    draw_tile(canvas, vb.get("clay_front"), rx, y2, tw, tw, "Clay Sculpt Front", ACCENT_B)
    draw_tile(canvas, vb.get("clay_34"), rx + tw + gap, y2, tw, tw, "Clay Sculpt 3/4", ACCENT_B)

    # 6th slot in Panel B: Head-to-Head Delta Card
    dx = rx + (tw + gap) * 2
    draw.rectangle([dx, y2, dx + tw - 1, y2 + tw - 1], fill=CARD_BG, outline=BORDER, width=2)
    draw.text((dx + 14, y2 + 14), "Head-to-Head Delta (B vs A)", fill=TEXT_MAIN, font=get_font(18, bold=True))
    ma = spec.get("metrics_a", {})
    mb = spec.get("metrics_b", {})
    ta, tb = ma.get("triangles", 0), mb.get("triangles", 0)
    tri_ratio = f"{tb / ta:.2f}x" if ta else "N/A"
    nma, nmb = ma.get("non_manifold_edges", 0), mb.get("non_manifold_edges", 0)
    wnma, wnmb = ma.get("welded_non_manifold_edges", 0), mb.get("welded_non_manifold_edges", 0)
    sa, sb = ma.get("file_size_kb", 0), mb.get("file_size_kb", 0)

    delta_lines = [
        ("Triangles", f"{fmt_int(ta)} vs {fmt_int(tb)} ({tri_ratio})"),
        ("Raw Non-Manifold", f"{fmt_int(nma)} vs {fmt_int(nmb)}"),
        ("Welded Non-Manifold", f"{fmt_int(wnma)} vs {fmt_int(wnmb)}"),
        ("Welded Islands", f"{fmt_int(ma.get('welded_disconnected_islands'))} vs {fmt_int(mb.get('welded_disconnected_islands'))}"),
        ("Mesh Parts", f"{fmt_int(ma.get('mesh_parts_count'))} vs {fmt_int(mb.get('mesh_parts_count'))}"),
        ("Max Texture", f"{fmt_tex(ma)} vs {fmt_tex(mb)}"),
        ("PBR Channels", f"{fmt_pbr(ma)} vs {fmt_pbr(mb)}"),
        ("GLB File Size", f"{sa:.0f} KB vs {sb:.0f} KB"),
    ]
    cy = y2 + 52
    fk = get_font(14, bold=False)
    fv = get_font(14, bold=True)
    for k, v in delta_lines:
        draw.text((dx + 14, cy), k, fill=TEXT_MUTED, font=fk)
        draw.text((dx + 14, cy + 16), v, fill=TEXT_MAIN, font=fv)
        cy += 37

    # Center vertical separator
    mx = pad + panel_w + mid_gap // 2
    draw.line([(mx, y_bh), (mx, H - pad)], fill=(75, 82, 95), width=2)

    # Bottom metrics boxes
    ym = y2 + tw + pad
    draw_metrics_box(draw, lx, ym, panel_w, metrics_h, f"{label_a} Objective Metrics", ma, ACCENT_A)
    draw_metrics_box(draw, rx, ym, panel_w, metrics_h, f"{label_b} Objective Metrics", mb, ACCENT_B)

    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    canvas.save(out_path, quality=95)


def compose_exploded(spec: dict, out_path: str):
    # Layout: 4 columns x 2 rows
    # Row 1: Reference | TRELLIS.2 Single-Piece (PBR 3/4) | TRELLIS.2 Color-by-Part (1 Part) | PartCrafter Assembled (Color-by-Part Front)
    # Row 2: PartCrafter Assembled (Color-by-Part 3/4) | PartCrafter Exploded (Front) | PartCrafter Exploded (3/4) | Part Breakdown Card
    tw = 420
    gap = 12
    pad = 16
    header_h = 72
    metrics_h = 166
    W = pad * 2 + tw * 4 + gap * 3
    H = header_h + pad + tw * 2 + gap + pad + metrics_h + pad

    canvas = Image.new("RGB", (W, H), BG_COLOR)
    draw = ImageDraw.Draw(canvas)
    draw.rectangle([0, 0, W, header_h], fill=HEADER_BG)
    draw.text((pad, 12), spec.get("title", "Multi-Part Exploded Comparison"), fill=TEXT_MAIN, font=get_font(28, bold=True))
    draw.text((pad, 46), spec.get("subtitle", "Native multi-part generation vs fused single-piece TRELLIS.2"), fill=TEXT_MUTED, font=get_font(15))

    y1 = header_h + pad
    y2 = y1 + tw + gap
    v = spec["views"]

    draw_tile(canvas, spec.get("ref_image"), pad, y1, tw, tw, "Input Reference Photo", BORDER)
    draw_tile(canvas, v.get("base_pbr_34"), pad + (tw + gap), y1, tw, tw, "TRELLIS.2 Baseline (PBR 3/4)", ACCENT_A)
    draw_tile(canvas, v.get("base_parts_34"), pad + (tw + gap) * 2, y1, tw, tw, "TRELLIS.2 Parts (1 Fused Piece)", ACCENT_A)
    draw_tile(canvas, v.get("pc_assembled_front"), pad + (tw + gap) * 3, y1, tw, tw, "PartCrafter Assembled (Front)", ACCENT_C)

    draw_tile(canvas, v.get("pc_assembled_34"), pad, y2, tw, tw, "PartCrafter Assembled (3/4)", ACCENT_C)
    draw_tile(canvas, v.get("pc_exploded_front"), pad + (tw + gap), y2, tw, tw, "PartCrafter Exploded (Front)", ACCENT_C)
    draw_tile(canvas, v.get("pc_exploded_34"), pad + (tw + gap) * 2, y2, tw, tw, "PartCrafter Exploded (3/4)", ACCENT_C)

    # 8th slot: Part Legend
    px = pad + (tw + gap) * 3
    draw.rectangle([px, y2, px + tw - 1, y2 + tw - 1], fill=CARD_BG, outline=ACCENT_C, width=2)
    draw.text((px + 14, y2 + 12), f"PartCrafter Parts ({len(spec.get('parts_legend', []))} parts)", fill=ACCENT_C, font=get_font(18, bold=True))
    cy = y2 + 44
    fp = get_font(14, bold=False)
    for item in spec.get("parts_legend", [])[:13]:
        rgb = tuple(int(max(0, min(255, c * 255))) for c in item["color"])
        draw.rectangle([px + 14, cy + 2, px + 32, cy + 18], fill=rgb, outline=(220, 220, 220), width=1)
        draw.text((px + 40, cy), f"{item['name'][:22]} — {item['tris']:,} tris", fill=TEXT_MAIN, font=fp)
        cy += 26

    # Bottom metrics
    ym = y2 + tw + pad
    half_w = (W - pad * 3) // 2
    draw_metrics_box(draw, pad, ym, half_w, metrics_h, "TRELLIS.2 Single-Piece Baseline", spec.get("metrics_base", {}), ACCENT_A)
    draw_metrics_box(draw, pad * 2 + half_w, ym, half_w, metrics_h, "PartCrafter Multi-Part Output", spec.get("metrics_pc", {}), ACCENT_C)

    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    canvas.save(out_path, quality=95)


def compose_retopo(spec: dict, out_path: str):
    # Layout: 3 columns x 2 rows
    # Row 1: Raw High-Poly PBR 3/4 | QuadriFlow+4K Baked PBR Front | QuadriFlow+4K Baked PBR 3/4
    # Row 2: Raw High-Poly Clay 3/4 | QuadriFlow+4K Baked Clay 3/4 | QuadriFlow Wireframe Overlay 3/4
    tw = 440
    gap = 12
    pad = 16
    header_h = 72
    metrics_h = 168
    W = pad * 2 + tw * 3 + gap * 2
    H = header_h + pad + tw * 2 + gap + pad + metrics_h + pad

    canvas = Image.new("RGB", (W, H), BG_COLOR)
    draw = ImageDraw.Draw(canvas)
    draw.rectangle([0, 0, W, header_h], fill=HEADER_BG)
    draw.text((pad, 12), spec.get("title", "Studio QuadriFlow + 4K Cycles Bake Test"), fill=TEXT_MAIN, font=get_font(26, bold=True))
    draw.text((pad, 45), spec.get("subtitle", ""), fill=TEXT_MUTED, font=get_font(15))

    y1 = header_h + pad
    y2 = y1 + tw + gap
    v = spec["views"]

    draw_tile(canvas, v.get("raw_pbr_34"), pad, y1, tw, tw, "Raw High-Poly — PBR 3/4", ACCENT_B)
    draw_tile(canvas, v.get("baked_pbr_front"), pad + (tw + gap), y1, tw, tw, "QuadriFlow + 4K Bake — PBR Front", ACCENT_C)
    draw_tile(canvas, v.get("baked_pbr_34"), pad + (tw + gap) * 2, y1, tw, tw, "QuadriFlow + 4K Bake — PBR 3/4", ACCENT_C)

    draw_tile(canvas, v.get("raw_clay_34"), pad, y2, tw, tw, "Raw High-Poly — Clay 3/4", ACCENT_B)
    draw_tile(canvas, v.get("baked_clay_34"), pad + (tw + gap), y2, tw, tw, "QuadriFlow + 4K Bake — Clay 3/4", ACCENT_C)
    draw_tile(canvas, v.get("baked_wire_34"), pad + (tw + gap) * 2, y2, tw, tw, "Pure-Quad Topology Wireframe", ACCENT_C)

    ym = y2 + tw + pad
    half_w = (W - pad * 3) // 2
    draw_metrics_box(draw, pad, ym, half_w, metrics_h, "Raw Source GLB", spec.get("metrics_raw", {}), ACCENT_B)
    draw_metrics_box(draw, pad * 2 + half_w, ym, half_w, metrics_h, "QuadriFlow + 4K Baked Game GLB", spec.get("metrics_baked", {}), ACCENT_C)

    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    canvas.save(out_path, quality=95)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--spec", required=True)
    p.add_argument("--out", required=True)
    args = p.parse_args()
    with open(args.spec, "r", encoding="utf-8") as f:
        spec = json.load(f)
    mode = spec["mode"]
    if mode == "single":
        compose_single(spec, args.out)
    elif mode == "compare":
        compose_compare(spec, args.out)
    elif mode == "exploded":
        compose_exploded(spec, args.out)
    elif mode == "retopo":
        compose_retopo(spec, args.out)
    else:
        raise ValueError(f"Unknown compose mode: {mode}")
    print(f"[COMPOSE] Wrote {args.out}")


if __name__ == "__main__":
    main()

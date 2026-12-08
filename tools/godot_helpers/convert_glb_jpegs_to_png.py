import glob, json, os, struct
from io import BytesIO
from PIL import Image

root = r"c:\Users\halit\OneDrive\Desktop\Demo\godot_project\assets\models"
converted = 0
for p in sorted(glob.glob(os.path.join(root, "**", "*.glb"), recursive=True)):
    with open(p, "rb") as f: data = f.read()
    jlen = struct.unpack_from("<I", data, 12)[0]
    gltf = json.loads(data[20:20+jlen].decode("utf-8"))
    imgs = gltf.get("images", [])
    if not any(im.get("mimeType") == "image/jpeg" for im in imgs):
        continue
    bin_off = 20 + jlen
    blen = struct.unpack_from("<I", data, bin_off)[0]
    orig_bin = data[bin_off+8:bin_off+8+blen]
    bvs = gltf.get("bufferViews", [])
    img_bv_set = {im["bufferView"] for im in imgs if im.get("mimeType") == "image/jpeg" and "bufferView" in im}

    # Rebuild compact BIN buffer (replaces old JPEG bytes cleanly so file doesn't bloat!)
    new_bin = bytearray()
    for bvi, bv in enumerate(bvs):
        while len(new_bin) % 4 != 0:
            new_bin.append(0)
        off = bv.get("byteOffset", 0)
        ln = bv["byteLength"]
        raw = orig_bin[off:off+ln]
        if bvi in img_bv_set:
            pil = Image.open(BytesIO(raw)).convert("RGB")
            buf = BytesIO()
            # Re-encode as rock-solid baseline 4:2:0 JFIF JPEG? Even safer: standard PNG (0% Godot jpgd error!)
            pil.save(buf, format="PNG", compress_level=6)
            raw = buf.getvalue()
        bv["byteOffset"] = len(new_bin)
        bv["byteLength"] = len(raw)
        new_bin.extend(raw)
    while len(new_bin) % 4 != 0:
        new_bin.append(0)
    for im in imgs:
        if im.get("mimeType") == "image/jpeg":
            im["mimeType"] = "image/png"
    gltf["buffers"][0]["byteLength"] = len(new_bin)
    new_json = json.dumps(gltf, separators=(",", ":")).encode("utf-8")
    while len(new_json) % 4 != 0:
        new_json += b" "
    new_total = 12 + 8 + len(new_json) + 8 + len(new_bin)
    out = struct.pack("<III", 0x46546C67, 2, new_total)
    out += struct.pack("<II", len(new_json), 0x4E4F534A) + new_json
    out += struct.pack("<II", len(new_bin), 0x004E4942) + bytes(new_bin)
    with open(p, "wb") as f:
        f.write(out)
    converted += 1
print(f"CONVERTED_JPEG_GLBS_TO_PNG: {converted}")

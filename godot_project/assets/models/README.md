# 3D Models Directory (`godot_project/assets/models/`)

Generated `.glb` 3D assets and Godot's auto-extracted GLB textures are excluded from Git to keep the repository lightweight and fast to clone.

To populate this folder locally:
1. Run the asset generation pipelines in `tools/asset_pipeline/` (TRELLIS.2 / Blender procedural props / QuadriFlow + Rigify characters) or `tools/hunyuan21_8gb/`.
2. Convert any Blender-exported GLB JPEG textures to Godot-safe PNG:
   ```powershell
   python tools/godot_helpers/convert_glb_jpegs_to_png.py
   ```
3. Open `godot_project/` in **Godot 4.6.2** to auto-import all `.glb` files with zero errors.

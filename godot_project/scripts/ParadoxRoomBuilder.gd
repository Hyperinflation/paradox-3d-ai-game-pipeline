extends Node3D
class_name ParadoxRoomBuilder

## Paradox 3D Room v2 — Complete 3D Model Showcase + Real Mirror Optics + 60 FPS Cinema VFX:
##  - True physical proximity & parallax Mirror (pure dark glass from afar; Dale emerges as you approach!)
##  - Bookcase Specimen Jars flush ON TOP of open shelf board Y=1.355m (zero wood/book clipping!)
##  - Properly scaled & animated 3D Rotary Telephone Handset lifting off cradle
##  - Unobstructed Desk Drawers (chair moved aside!) + real animated 3D sliding Desk & Filing drawers
##    holding real 3D .glb props inside!
##  - Hinged Lake Painting swings OUTWARD (+102 deg into room, zero wall clipping!)
##  - Organic wispy cigar smoke texture (zero ugly grey squares!) + 60 FPS god-rays & floating dust bokeh!

const MODELS_DIR := "res://assets/models/"

var hotspots: Dictionary = {}

# Lighting & Cinema VFX
var ceiling_light: OmniLight3D
var desk_lamp_light: OmniLight3D
var moonlight_spot: SpotLight3D
var moonlight_beam_mesh: MeshInstance3D
var world_env: WorldEnvironment
var dust_motes: GPUParticles3D

# Animated 3D Mechanisms
var painting_pivot: Node3D
var door_pivot: Node3D
var desk_drawer_node: Node3D
var filing_drawer_node: Node3D
var tv_door_pivot: Node3D
var phone_handset_node: Node3D
var _handset_rest_pos: Vector3
var _handset_rest_rot: Vector3

# Visible 3D World Pickups & Placed Models
var coat_key_model: Node3D
var coat_matchbox_model: Node3D
var drawer_screwdriver_model: Node3D
var drawer_ribbon_model: Node3D
var installed_ribbon_model: Node3D
var filing_tape_model: Node3D
var tv_brain_model: Node3D
var placed_jar_models: Dictionary = {}
var mirror_cube_meshes: Dictionary = {}
var crow_held_key_model: Node3D

# Interactive Prop Visuals
var cigar_ember: MeshInstance3D
var cigar_smoke: GPUParticles3D
var tv_screen_mesh: MeshInstance3D
var tv_screen_mat: StandardMaterial3D
var projector_light: SpotLight3D
var projector_slide_quad: MeshInstance3D
var uv_clue_label: Label3D
var globe_node: Node3D

# Real Physical SubViewport Mirror
var mirror_viewport: SubViewport
var mirror_cam: Camera3D
var mirror_glass_mat: ShaderMaterial
var mirror_pos_world: Vector3 = Vector3(0.68, 1.56, -2.395)
var mirror_dale: Node3D
var mirror_soul: Node3D
var mirror_crow: Node3D
var room_crow: Node3D
var room_soul: Node3D


func build_room() -> void:
	_setup_environment_and_lights()
	_spawn_glb("paradox_room_shell.glb", Vector3.ZERO, 0.0, 1.0, "RoomShell")
	_spawn_glb("ceiling_lamp.glb", Vector3(0.0, 2.55, 0.0), 0.0, 1.0, "CeilingLamp")

	_build_north_wall()
	_build_east_wall()
	_build_south_wall()
	_build_west_wall()
	_build_mirror_subviewport()
	_build_character_actors()
	_build_cinema_vfx_atmosphere()

	GameState.room_visual_refresh.connect(refresh_visual_state)
	refresh_visual_state()


func _setup_environment_and_lights() -> void:
	world_env = WorldEnvironment.new()
	var env := Environment.new()
	env.background_mode = Environment.BG_COLOR
	env.background_color = Color(0.02, 0.03, 0.035)
	env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	env.ambient_light_color = Color(0.24, 0.30, 0.32)
	env.ambient_light_energy = 0.44
	env.tonemap_mode = Environment.TONE_MAPPER_ACES
	env.tonemap_exposure = 1.16
	env.glow_enabled = true
	env.glow_intensity = 0.55
	env.glow_bloom = 0.24
	env.glow_hdr_threshold = 0.88
	env.adjustment_enabled = true
	env.adjustment_contrast = 1.08
	env.adjustment_saturation = 1.06
	env.fog_enabled = true
	env.fog_light_color = Color(0.09, 0.13, 0.15)
	env.fog_density = 0.018
	world_env.environment = env
	add_child(world_env)

	# Warm overhead ceiling lamp
	ceiling_light = OmniLight3D.new()
	ceiling_light.name = "CeilingOmni"
	ceiling_light.position = Vector3(0.0, 2.48, 0.0)
	ceiling_light.light_color = Color(1.0, 0.89, 0.72)
	ceiling_light.light_energy = 2.55
	ceiling_light.omni_range = 8.8
	ceiling_light.omni_attenuation = 1.15
	ceiling_light.shadow_enabled = true
	add_child(ceiling_light)

	# Practical emerald desk lamp warm pool
	desk_lamp_light = OmniLight3D.new()
	desk_lamp_light.name = "DeskLampOmni"
	desk_lamp_light.position = Vector3(1.94, 1.08, 0.28)
	desk_lamp_light.light_color = Color(0.76, 1.0, 0.70)
	desk_lamp_light.light_energy = 1.65
	desk_lamp_light.omni_range = 3.4
	desk_lamp_light.shadow_enabled = false
	add_child(desk_lamp_light)

	# Cool moonlight spotlight from West window
	moonlight_spot = SpotLight3D.new()
	moonlight_spot.name = "WindowMoonlight"
	moonlight_spot.position = Vector3(-2.32, 1.98, 1.48)
	moonlight_spot.look_at_from_position(Vector3(-2.32, 1.98, 1.48), Vector3(0.55, 0.65, 0.35), Vector3.UP)
	moonlight_spot.light_color = Color(0.54, 0.78, 1.0)
	moonlight_spot.light_energy = 1.35
	moonlight_spot.spot_range = 8.0
	moonlight_spot.spot_angle = 42.0
	add_child(moonlight_spot)


func _build_cinema_vfx_atmosphere() -> void:
	# 1. Soft 60-FPS Additive Volumetric-Style Moonlight God-Ray Shaft from West Window!
	moonlight_beam_mesh = MeshInstance3D.new()
	moonlight_beam_mesh.name = "VFX_MoonlightGodRay"
	var cyl := CylinderMesh.new()
	cyl.top_radius = 0.42
	cyl.bottom_radius = 1.35
	cyl.height = 3.6
	cyl.radial_segments = 24
	cyl.cap_top = false
	cyl.cap_bottom = false
	moonlight_beam_mesh.mesh = cyl
	var sh := Shader.new()
	sh.code = """
shader_type spatial;
render_mode blend_add, depth_draw_never, cull_disabled, unshaded;
uniform vec4 beam_color : source_color = vec4(0.45, 0.72, 0.96, 1.0);
uniform float intensity = 0.085;
void fragment() {
	float fres = pow(abs(dot(normalize(NORMAL), normalize(VIEW))), 1.8);
	float vfade = smoothstep(0.0, 0.25, UV.y) * smoothstep(1.0, 0.15, UV.y);
	ALBEDO = beam_color.rgb;
	ALPHA = fres * vfade * intensity;
}
"""
	var bmat := ShaderMaterial.new()
	bmat.shader = sh
	moonlight_beam_mesh.material_override = bmat
	moonlight_beam_mesh.position = Vector3(-1.15, 1.42, 1.05)
	moonlight_beam_mesh.rotation_degrees = Vector3(14.0, 0.0, 56.0)
	moonlight_beam_mesh.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(moonlight_beam_mesh)

	# 2. Floating Backlit 3D Dust Motes (using soft circular bokeh dust_mote.png -> 60 FPS mobile safe!)
	dust_motes = GPUParticles3D.new()
	dust_motes.name = "VFX_FloatingDust"
	dust_motes.position = Vector3(0.0, 1.45, 0.0)
	dust_motes.amount = 64
	dust_motes.lifetime = 9.0
	dust_motes.preprocess = 4.0
	dust_motes.visibility_aabb = AABB(Vector3(-3, -2, -3), Vector3(6, 4, 6))
	var pm := ParticleProcessMaterial.new()
	pm.emission_shape = ParticleProcessMaterial.EMISSION_SHAPE_BOX
	pm.emission_box_extents = Vector3(2.1, 1.15, 2.1)
	pm.direction = Vector3(0.25, 0.45, 0.1)
	pm.spread = 55.0
	pm.initial_velocity_min = 0.015
	pm.initial_velocity_max = 0.055
	pm.gravity = Vector3(0.0, 0.004, 0.0)
	pm.scale_min = 0.55
	pm.scale_max = 1.35
	pm.color = Color(1.0, 0.94, 0.78, 0.48)
	dust_motes.process_material = pm

	var qm := QuadMesh.new()
	qm.size = Vector2(0.028, 0.028)
	var dmat := StandardMaterial3D.new()
	dmat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	dmat.blend_mode = BaseMaterial3D.BLEND_MODE_ADD
	dmat.billboard_mode = BaseMaterial3D.BILLBOARD_ENABLED
	dmat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	dmat.depth_draw_mode = BaseMaterial3D.DEPTH_DRAW_DISABLED
	if ResourceLoader.exists("res://assets/textures/dust_mote.png"):
		dmat.albedo_texture = load("res://assets/textures/dust_mote.png")
	dmat.albedo_color = Color(1.0, 0.94, 0.80, 0.55)
	qm.material = dmat
	dust_motes.draw_pass_1 = qm
	add_child(dust_motes)


func _spawn_glb(filename: String, pos: Vector3, rot_y_deg: float = 0.0, uniform_scale: float = 1.0, node_name: String = "", parent_node: Node = null) -> Node3D:
	var full_path := MODELS_DIR + filename
	var target_parent: Node = parent_node if parent_node != null else self
	if not ResourceLoader.exists(full_path):
		push_warning("Missing GLB: " + full_path)
		var fallback := Node3D.new()
		fallback.name = node_name if node_name != "" else filename
		fallback.position = pos
		target_parent.add_child(fallback)
		return fallback

	var packed: PackedScene = load(full_path)
	var inst := packed.instantiate() as Node3D
	inst.name = node_name if node_name != "" else filename.get_basename()
	inst.position = pos
	inst.rotation_degrees.y = rot_y_deg
	inst.scale = Vector3.ONE * uniform_scale
	target_parent.add_child(inst)
	return inst


func _add_hotspot(id: String, label: String, wall_idx: int, pos: Vector3, box_size: Vector3, zoom_pos: Vector3, zoom_target: Vector3, parent_node: Node = null) -> Area3D:
	var area := Area3D.new()
	area.name = "Hotspot_" + id
	area.collision_layer = 2
	area.collision_mask = 0
	area.input_ray_pickable = true
	area.position = pos
	area.set_meta("hotspot_id", id)

	var shape := CollisionShape3D.new()
	var box := BoxShape3D.new()
	box.size = box_size
	shape.shape = box
	area.add_child(shape)

	var tgt: Node = parent_node if parent_node != null else self
	tgt.add_child(area)

	hotspots[id] = {
		"area": area,
		"label": label,
		"wall_idx": wall_idx,
		"zoom_pos": zoom_pos,
		"zoom_target": zoom_target,
	}
	return area


func _make_box_mesh(sz: Vector3, col: Color, rough: float = 0.65) -> MeshInstance3D:
	var mi := MeshInstance3D.new()
	var bm := BoxMesh.new()
	bm.size = sz
	mi.mesh = bm
	var mat := StandardMaterial3D.new()
	mat.albedo_color = col
	mat.roughness = rough
	mi.material_override = mat
	return mi


# ==============================================================================
# WALL 0 — NORTH (-Z): Exit Door, Light Switch, Coat Rack + Items, REAL Mirror
# ==============================================================================
func _build_north_wall() -> void:
	door_pivot = Node3D.new()
	door_pivot.name = "ExitDoorPivot"
	door_pivot.position = Vector3(-1.35, 0.0, -2.42)
	add_child(door_pivot)
	_spawn_glb("exit_door.glb", Vector3(0.52, 0.0, 0.0), 0.0, 1.0, "ExitDoor", door_pivot)
	_add_hotspot("exit_door", "Çıkış Kapısı", 0, Vector3(-0.83, 1.06, -2.36), Vector3(1.10, 2.14, 0.30),
		Vector3(-0.83, 1.25, -0.95), Vector3(-0.83, 1.12, -2.42))

	_spawn_glb("light_switch.glb", Vector3(-0.15, 1.32, -2.46), 0.0, 1.3, "LightSwitch")
	_add_hotspot("light_switch", "Işık Anahtarı", 0, Vector3(-0.15, 1.32, -2.40), Vector3(0.26, 0.30, 0.24),
		Vector3(-0.15, 1.32, -1.65), Vector3(-0.15, 1.32, -2.46))

	_spawn_glb("wall_mirror_frame.glb", Vector3(0.68, 1.56, -2.44), 0.0, 1.05, "WallMirrorFrame")
	_add_hotspot("wall_mirror", "Ayna (Zihin Yansıması)", 0, Vector3(0.68, 1.56, -2.35), Vector3(0.84, 1.06, 0.26),
		Vector3(0.68, 1.54, -1.24), Vector3(0.68, 1.56, -2.44))

	# 3 Real 3D Memory Cubes (`memory_cubes.glb` slots under mirror!)
	var cube_specs := {
		"white": [Color(0.96, 0.95, 0.90), -0.22],
		"black": [Color(0.08, 0.08, 0.11),  0.00],
		"blue":  [Color(0.24, 0.56, 0.96),  0.22],
	}
	for cname in cube_specs.keys():
		var col: Color = cube_specs[cname][0]
		var xoff: float = cube_specs[cname][1]
		var cm := _make_box_mesh(Vector3(0.11, 0.11, 0.11), col, 0.18)
		var mat: StandardMaterial3D = cm.material_override as StandardMaterial3D
		mat.emission_enabled = true
		mat.emission = col
		mat.emission_energy_multiplier = 1.6 if cname != "black" else 0.35
		cm.position = Vector3(0.68 + xoff, 0.96, -2.36)
		cm.visible = false
		add_child(cm)
		mirror_cube_meshes[cname] = cm

	# Coat Rack + Real visible 3D Key & Matchbox peeking out before pickup!
	_spawn_glb("coat_rack.glb", Vector3(1.88, 0.0, -2.02), -25.0, 1.0, "CoatRack")
	coat_key_model = _spawn_glb("key_small_brass.glb", Vector3(1.78, 1.05, -1.86), 20.0, 1.4, "CoatKey3D")
	coat_matchbox_model = _spawn_glb("matchbox_rusty_lake.glb", Vector3(1.94, 1.02, -1.84), -30.0, 1.3, "CoatMatchbox3D")
	_add_hotspot("coat_rack", "Askılık & Palto", 0, Vector3(1.88, 1.15, -2.02), Vector3(0.78, 1.85, 0.78),
		Vector3(1.12, 1.18, -1.10), Vector3(1.86, 1.06, -1.94))

	# Secret UV Clue (visible only when ceiling lamp is OFF)
	uv_clue_label = Label3D.new()
	uv_clue_label.text = "THE WOMAN\n04:25  •  3492"
	uv_clue_label.font_size = 42
	uv_clue_label.modulate = Color(0.45, 0.95, 0.78, 0.95)
	uv_clue_label.outline_size = 6
	uv_clue_label.position = Vector3(0.68, 2.34, -2.44)
	uv_clue_label.visible = false
	add_child(uv_clue_label)


# ==============================================================================
# WALL 1 — EAST (+X): Unobstructed Desk + Sliding Drawers, Typewriter, Cigar,
#                     Photo Frame, Filing Cabinet + Sliding Drawer, Globe
# ==============================================================================
func _build_east_wall() -> void:
	# Detective Desk (facing -X into room)
	_spawn_glb("detective_desk.glb", Vector3(2.02, 0.0, -0.15), -90.0, 1.0, "DetectiveDesk")
	# Chair moved cleanly aside & angled so Desk Drawers are 100% UNOBSTRUCTED!
	_spawn_glb("desk_chair.glb", Vector3(1.18, 0.0, 0.62), 132.0, 1.0, "DeskChair")

	# REAL 3D ANIMATED SLIDING DESK DRAWER (slides OUT toward -X revealing 3D Screwdriver & Ribbon!)
	desk_drawer_node = Node3D.new()
	desk_drawer_node.name = "DeskDrawerSliding"
	desk_drawer_node.position = Vector3(1.74, 0.60, -0.15)
	add_child(desk_drawer_node)
	var dbox := _make_box_mesh(Vector3(0.36, 0.12, 0.56), Color(0.26, 0.16, 0.10), 0.72)
	desk_drawer_node.add_child(dbox)
	var dknob := _make_box_mesh(Vector3(0.04, 0.03, 0.10), Color(0.76, 0.60, 0.28), 0.30)
	dknob.position = Vector3(-0.19, 0.0, 0.0)
	desk_drawer_node.add_child(dknob)
	drawer_screwdriver_model = _spawn_glb("vintage_screwdriver.glb", Vector3(-0.04, 0.075, -0.10), 25.0, 1.1, "DrawerScrewdriver3D", desk_drawer_node)
	drawer_ribbon_model = _spawn_glb("typewriter_ribbon.glb", Vector3(-0.04, 0.075, 0.12), -15.0, 1.2, "DrawerRibbon3D", desk_drawer_node)

	# Unobstructed Desk Drawer Hotspot & Zoom Camera!
	_add_hotspot("desk_drawer", "Masa Çekmecesi", 1, Vector3(1.66, 0.58, -0.15), Vector3(0.46, 0.42, 1.18),
		Vector3(0.84, 0.94, -0.15), Vector3(1.68, 0.60, -0.15))

	# Typewriter + installed 3D ribbon + Pencil & Clue Note + Dossier!
	_spawn_glb("typewriter_body.glb", Vector3(1.96, 0.79, -0.22), -90.0, 1.0, "Typewriter")
	installed_ribbon_model = _spawn_glb("typewriter_ribbon.glb", Vector3(1.94, 0.96, -0.22), -90.0, 0.95, "InstalledRibbon3D")
	installed_ribbon_model.visible = false
	_add_hotspot("typewriter", "Daktilo", 1, Vector3(1.96, 0.92, -0.22), Vector3(0.50, 0.34, 0.52),
		Vector3(1.12, 1.22, -0.22), Vector3(1.96, 0.90, -0.22))

	_spawn_glb("desk_dossier_notes.glb", Vector3(1.95, 0.79, 0.12), -85.0, 1.0, "DeskDossier")
	_spawn_glb("pencil_and_clue_note.glb", Vector3(1.82, 0.79, -0.46), -70.0, 1.15, "PencilClueNote")

	# Practical Emerald Desk Lamp (with glowing shade highlight)
	_spawn_glb("desk_lamp.glb", Vector3(2.08, 0.79, 0.36), -110.0, 1.0, "DeskLamp")
	_add_hotspot("desk_lamp", "Yeşil Masa Lambası", 1, Vector3(2.08, 0.98, 0.36), Vector3(0.36, 0.42, 0.36),
		Vector3(1.15, 1.18, 0.28), Vector3(2.05, 0.96, 0.36))

	# Cigar & Ashtray + REAL Wispy Smoke Texture (zero grey squares!)
	_spawn_glb("cigar_and_ashtray.glb", Vector3(1.86, 0.79, -0.68), -65.0, 1.15, "CigarAshtray")
	_add_hotspot("cigar_ashtray", "Puro ve Küllük", 1, Vector3(1.86, 0.86, -0.68), Vector3(0.32, 0.24, 0.32),
		Vector3(1.18, 1.16, -0.68), Vector3(1.86, 0.84, -0.68))
	_build_cigar_vfx(Vector3(1.88, 0.86, -0.66))

	# Torn Photo Frame Puzzle on East Wall
	_spawn_glb("photo_frame_puzzle.glb", Vector3(2.46, 1.62, -0.15), -90.0, 1.15, "PhotoFramePuzzle")
	_add_hotspot("photo_puzzle", "Parçalanmış Fotoğraf", 1, Vector3(2.38, 1.62, -0.15), Vector3(0.24, 0.68, 0.62),
		Vector3(1.36, 1.62, -0.15), Vector3(2.46, 1.62, -0.15))

	# Filing Cabinet + REAL ANIMATED 3D SLIDING DRAWER holding `audio_tape_paradox.glb`!
	_spawn_glb("filing_cabinet.glb", Vector3(2.12, 0.0, 1.48), -90.0, 1.0, "FilingCabinet")
	filing_drawer_node = Node3D.new()
	filing_drawer_node.name = "FilingDrawerSliding"
	filing_drawer_node.position = Vector3(1.94, 0.92, 1.48)
	add_child(filing_drawer_node)
	var fbox := _make_box_mesh(Vector3(0.38, 0.20, 0.40), Color(0.20, 0.23, 0.22), 0.55)
	filing_drawer_node.add_child(fbox)
	var fhandle := _make_box_mesh(Vector3(0.04, 0.04, 0.12), Color(0.72, 0.64, 0.42), 0.30)
	fhandle.position = Vector3(-0.20, 0.0, 0.0)
	filing_drawer_node.add_child(fhandle)
	filing_tape_model = _spawn_glb("audio_tape_paradox.glb", Vector3(-0.04, 0.11, 0.0), 15.0, 1.4, "FilingAudioTape3D", filing_drawer_node)

	_add_hotspot("filing_cabinet", "Dosya Dolabı", 1, Vector3(2.02, 0.72, 1.48), Vector3(0.68, 1.25, 0.58),
		Vector3(0.98, 1.08, 1.48), Vector3(1.92, 0.92, 1.48))

	globe_node = _spawn_glb("antique_globe.glb", Vector3(2.12, 1.25, 1.48), -45.0, 1.0, "AntiqueGlobe")
	_add_hotspot("antique_globe", "Antika Küre", 1, Vector3(2.12, 1.48, 1.48), Vector3(0.42, 0.48, 0.42),
		Vector3(1.26, 1.52, 1.48), Vector3(2.12, 1.46, 1.48))


func _build_cigar_vfx(tip_pos: Vector3) -> void:
	cigar_ember = MeshInstance3D.new()
	var sm := SphereMesh.new()
	sm.radius = 0.011
	sm.height = 0.022
	cigar_ember.mesh = sm
	var emat := StandardMaterial3D.new()
	emat.albedo_color = Color(1.0, 0.30, 0.05)
	emat.emission_enabled = true
	emat.emission = Color(1.0, 0.28, 0.04)
	emat.emission_energy_multiplier = 7.5
	cigar_ember.material_override = emat
	cigar_ember.position = tip_pos
	cigar_ember.visible = false
	add_child(cigar_ember)

	# REAL ORGANIC WISPY CIGAR SMOKE (cigar_smoke_wisp.png + rotation + scale + alpha fade curve!)
	cigar_smoke = GPUParticles3D.new()
	cigar_smoke.name = "VFX_CigarSmokeReal"
	cigar_smoke.position = tip_pos + Vector3(0.0, 0.015, 0.0)
	cigar_smoke.amount = 36
	cigar_smoke.lifetime = 3.8
	cigar_smoke.emitting = false
	var pm := ParticleProcessMaterial.new()
	pm.direction = Vector3(0.0, 1.0, 0.0)
	pm.spread = 11.0
	pm.initial_velocity_min = 0.09
	pm.initial_velocity_max = 0.17
	pm.gravity = Vector3(-0.025, 0.035, 0.01) # Gentle curling room air drift!
	pm.angle_min = -180.0
	pm.angle_max = 180.0
	pm.angular_velocity_min = -28.0
	pm.angular_velocity_max = 28.0
	pm.scale_min = 0.75
	pm.scale_max = 2.8

	# Smooth fade-in -> billow -> fade-out alpha gradient
	var grad := Gradient.new()
	grad.offsets = PackedFloat32Array([0.0, 0.16, 0.65, 1.0])
	grad.colors = PackedColorArray([
		Color(0.84, 0.87, 0.92, 0.0),
		Color(0.84, 0.87, 0.92, 0.42),
		Color(0.76, 0.80, 0.86, 0.22),
		Color(0.72, 0.76, 0.82, 0.0),
	])
	var gtex := GradientTexture1D.new()
	gtex.gradient = grad
	pm.color_ramp = gtex
	cigar_smoke.process_material = pm

	var quad := QuadMesh.new()
	quad.size = Vector2(0.095, 0.095)
	var qmat := StandardMaterial3D.new()
	qmat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	qmat.billboard_mode = BaseMaterial3D.BILLBOARD_PARTICLES
	qmat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	qmat.depth_draw_mode = BaseMaterial3D.DEPTH_DRAW_DISABLED
	qmat.vertex_color_use_as_albedo = true
	if ResourceLoader.exists("res://assets/textures/cigar_smoke_wisp.png"):
		qmat.albedo_texture = load("res://assets/textures/cigar_smoke_wisp.png")
	quad.material = qmat
	cigar_smoke.draw_pass_1 = quad
	add_child(cigar_smoke)


# ==============================================================================
# WALL 2 — SOUTH (+Z): Vintage TV + Hinged TV Cabinet, Full Rotary Telephone
#                      (with scaled animated Handset!), Bookcase + Flush Jars!
# ==============================================================================
func _build_south_wall() -> void:
	# TV Stand Cabinet + Hinged Door + Real 3D Brain Specimen inside!
	_spawn_glb("tv_stand_cabinet.glb", Vector3(0.98, 0.0, 2.15), 180.0, 1.0, "TVStand")
	tv_door_pivot = Node3D.new()
	tv_door_pivot.name = "TVCabinetDoorPivot"
	tv_door_pivot.position = Vector3(1.36, 0.30, 1.91)
	add_child(tv_door_pivot)
	var tv_door := _make_box_mesh(Vector3(0.74, 0.44, 0.04), Color(0.24, 0.15, 0.10), 0.70)
	tv_door.position = Vector3(-0.37, 0.0, 0.0)
	tv_door_pivot.add_child(tv_door)
	tv_brain_model = _spawn_glb("specimen_brain.glb", Vector3(0.98, 0.22, 2.02), 180.0, 1.25, "TVBrain3D")

	_add_hotspot("tv_cabinet", "TV Sehpası Kapağı (Vidalı)", 2, Vector3(0.98, 0.32, 1.92), Vector3(0.92, 0.62, 0.45),
		Vector3(0.98, 0.56, 0.86), Vector3(0.98, 0.34, 2.15))

	_spawn_glb("vintage_tv.glb", Vector3(0.98, 0.62, 2.16), 180.0, 1.0, "VintageTV")
	_add_hotspot("vintage_tv", "Eski Televizyon", 2, Vector3(0.98, 0.96, 2.02), Vector3(0.68, 0.72, 0.55),
		Vector3(0.98, 1.02, 0.92), Vector3(0.98, 0.96, 2.16))

	tv_screen_mesh = MeshInstance3D.new()
	var tqm := QuadMesh.new()
	tqm.size = Vector2(0.36, 0.28)
	tv_screen_mesh.mesh = tqm
	tv_screen_mat = StandardMaterial3D.new()
	tv_screen_mat.albedo_color = Color(0.24, 0.34, 0.36)
	tv_screen_mat.emission_enabled = true
	tv_screen_mat.emission = Color(0.32, 0.52, 0.54)
	tv_screen_mat.emission_energy_multiplier = 1.25
	tv_screen_mesh.material_override = tv_screen_mat
	tv_screen_mesh.position = Vector3(1.03, 0.99, 1.90)
	tv_screen_mesh.rotation_degrees.y = 180.0
	add_child(tv_screen_mesh)

	# Rotary Telephone Body + PROPERLY SCALED 3D HANDSET (`rotary_telephone_handset.glb`!)
	_spawn_glb("side_table_north.glb", Vector3(0.14, 0.0, 2.18), 180.0, 0.95, "PhoneTable")
	_spawn_glb("rotary_telephone_body.glb", Vector3(0.14, 0.65, 2.16), 180.0, 1.15, "RotaryPhoneBody")
	phone_handset_node = _spawn_glb("rotary_telephone_handset.glb", Vector3(0.14, 0.84, 2.17), 180.0, 4.4, "RotaryPhoneHandset")
	phone_handset_node.rotation_degrees = Vector3(0.0, 180.0, 90.0)
	_handset_rest_pos = phone_handset_node.position
	_handset_rest_rot = phone_handset_node.rotation_degrees
	_add_hotspot("rotary_phone", "Çevirmeli Telefon", 2, Vector3(0.14, 0.80, 2.12), Vector3(0.44, 0.40, 0.42),
		Vector3(0.14, 1.04, 1.24), Vector3(0.14, 0.78, 2.16))

	# Wooden Bookcase + 3 Specimen Jars FLUSH ON TOP OF OPEN SHELF BOARD (Y = 1.355m, ZERO CLIPPING!)
	_spawn_glb("wooden_bookcase.glb", Vector3(-1.26, 0.0, 2.20), 180.0, 1.0, "WoodenBookcase")
	# Detective Dale Bust + extra decorative specimen jars on very top of bookcase (Y = 2.05m!)
	_spawn_glb("dale_vandermeer_bust.glb", Vector3(-1.62, 2.05, 2.14), 165.0, 0.72, "DaleBustBookcase")
	_spawn_glb("specimen_jars.glb", Vector3(-0.92, 2.05, 2.14), 180.0, 0.85, "ExtraSpecimenJars")

	var shelf_y: float = 1.355
	var jar_z: float = 2.09
	_spawn_glb("jar_tall.glb",   Vector3(-1.43, shelf_y, jar_z), 180.0, 1.0, "JarBrain")
	_spawn_glb("jar_medium.glb", Vector3(-1.26, shelf_y, jar_z), 180.0, 1.0, "JarEyeball")
	_spawn_glb("jar_small.glb",  Vector3(-1.09, shelf_y, jar_z), 180.0, 1.0, "JarCube")

	placed_jar_models["brain"]   = _spawn_glb("specimen_brain.glb",     Vector3(-1.43, shelf_y + 0.05, jar_z), 180.0, 0.82, "PlacedBrain")
	placed_jar_models["eyeball"] = _spawn_glb("specimen_eyeball.glb",   Vector3(-1.26, shelf_y + 0.045, jar_z), 180.0, 0.82, "PlacedEyeball")
	placed_jar_models["cube"]    = _spawn_glb("specimen_mini_cube.glb", Vector3(-1.09, shelf_y + 0.04, jar_z), 180.0, 0.82, "PlacedMiniCube")
	for k in placed_jar_models.keys():
		placed_jar_models[k].visible = false

	_add_hotspot("specimen_jars", "Örnek Kavanozları (Beyin • Göz • Küp)", 2, Vector3(-1.26, shelf_y + 0.14, 2.02), Vector3(0.75, 0.38, 0.40),
		Vector3(-1.26, shelf_y + 0.16, 1.06), Vector3(-1.26, shelf_y + 0.12, jar_z))


# ==============================================================================
# WALL 3 — WEST (-X): Clock, OUTWARD-SWINGING Lake Painting (+102 deg!),
#                     Wall Safe, Armchair, Projector, Curtained Window
# ==============================================================================
func _build_west_wall() -> void:
	_spawn_glb("grandfather_clock.glb", Vector3(-2.22, 0.0, -1.52), 90.0, 1.0, "GrandfatherClock")
	_add_hotspot("grandfather_clock", "Büyük Duvar Saati", 3, Vector3(-2.14, 1.20, -1.52), Vector3(0.56, 2.18, 0.64),
		Vector3(-1.05, 1.56, -1.52), Vector3(-2.22, 1.62, -1.52))

	# Recessed Wall Safe behind Lake Painting
	_spawn_glb("wall_safe.glb", Vector3(-2.46, 1.58, -0.25), 90.0, 1.0, "WallSafe")
	_add_hotspot("wall_safe", "Gizli Duvar Kasası", 3, Vector3(-2.36, 1.58, -0.25), Vector3(0.32, 0.48, 0.50),
		Vector3(-1.35, 1.58, -0.25), Vector3(-2.46, 1.58, -0.25))

	# Hinged Lake Painting: Hinge mounted cleanly on room-side edge (X=-2.39, Z=-0.68)
	# Rotating +102 deg swings the painting OUTWARD INTO THE ROOM (toward +X -> ZERO wall clipping!)
	painting_pivot = Node3D.new()
	painting_pivot.name = "LakePaintingPivot"
	painting_pivot.position = Vector3(-2.39, 1.58, -0.68)
	add_child(painting_pivot)
	_spawn_glb("lake_painting_hinged.glb", Vector3(0.0, 0.0, 0.43), 90.0, 1.05, "LakePainting", painting_pivot)
	_add_hotspot("lake_painting", "Göl Tablosu (Menteşeli)", 3, Vector3(0.04, 0.0, 0.43), Vector3(0.20, 0.80, 0.92),
		Vector3(-1.18, 1.58, -0.25), Vector3(-2.39, 1.58, -0.25), painting_pivot)

	_spawn_glb("armchair_body.glb", Vector3(-1.82, 0.0, -0.18), 85.0, 1.0, "Armchair")
	_spawn_glb("side_table_north.glb", Vector3(-1.95, 0.0, 0.62), 90.0, 0.92, "ProjectorTable")
	_spawn_glb("slide_projector.glb", Vector3(-1.95, 0.63, 0.62), 90.0, 1.0, "SlideProjector")
	_add_hotspot("slide_projector", "Slayt Projektörü / Kaset", 3, Vector3(-1.95, 0.78, 0.62), Vector3(0.45, 0.40, 0.45),
		Vector3(-1.05, 1.02, 0.62), Vector3(-1.95, 0.78, 0.62))

	projector_light = SpotLight3D.new()
	projector_light.position = Vector3(-1.80, 0.82, 0.62)
	projector_light.look_at_from_position(Vector3(-1.80, 0.82, 0.62), Vector3(-2.45, 1.72, 0.62), Vector3.UP)
	projector_light.light_color = Color(0.95, 0.88, 0.68)
	projector_light.light_energy = 3.2
	projector_light.spot_angle = 36.0
	projector_light.visible = false
	add_child(projector_light)

	projector_slide_quad = MeshInstance3D.new()
	var pq := QuadMesh.new()
	pq.size = Vector2(0.76, 0.52)
	projector_slide_quad.mesh = pq
	var pmat := StandardMaterial3D.new()
	if ResourceLoader.exists("res://assets/textures/laura_lake_photo.png"):
		pmat.albedo_texture = load("res://assets/textures/laura_lake_photo.png")
		pmat.emission_texture = pmat.albedo_texture
	pmat.emission_enabled = true
	pmat.emission = Color(0.86, 0.90, 0.84)
	pmat.emission_energy_multiplier = 1.25
	projector_slide_quad.material_override = pmat
	projector_slide_quad.position = Vector3(-2.44, 1.66, 0.62)
	projector_slide_quad.rotation_degrees.y = 90.0
	projector_slide_quad.visible = false
	add_child(projector_slide_quad)

	_spawn_glb("curtained_window.glb", Vector3(-2.45, 1.62, 1.48), 90.0, 1.0, "CurtainedWindow")
	_add_hotspot("curtained_window", "Perdeli Pencere", 3, Vector3(-2.36, 1.62, 1.48), Vector3(0.28, 1.78, 1.68),
		Vector3(-1.05, 1.55, 1.48), Vector3(-2.45, 1.60, 1.48))


# ==============================================================================
# TRUE PHYSICAL OPTICS MIRROR (Glass when far -> Dale emerges with 3D parallax
# ONLY when you step close in front of the mirror!)
# ==============================================================================
func _build_mirror_subviewport() -> void:
	mirror_viewport = SubViewport.new()
	mirror_viewport.name = "MirrorSubViewport"
	mirror_viewport.size = Vector2i(512, 640)
	mirror_viewport.render_target_update_mode = SubViewport.UPDATE_ALWAYS
	mirror_viewport.own_world_3d = true
	add_child(mirror_viewport)

	var m_env := WorldEnvironment.new()
	var env := Environment.new()
	env.background_mode = Environment.BG_COLOR
	env.background_color = Color(0.04, 0.06, 0.06)
	env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	env.ambient_light_color = Color(0.28, 0.38, 0.36)
	env.ambient_light_energy = 0.80
	env.tonemap_mode = Environment.TONE_MAPPER_ACES
	m_env.environment = env
	mirror_viewport.add_child(m_env)

	var m_key := OmniLight3D.new()
	m_key.position = Vector3(-0.6, 1.9, 1.3)
	m_key.light_color = Color(1.0, 0.92, 0.80)
	m_key.light_energy = 2.4
	m_key.omni_range = 6.0
	mirror_viewport.add_child(m_key)

	var m_rim := OmniLight3D.new()
	m_rim.position = Vector3(0.7, 1.9, -0.8)
	m_rim.light_color = Color(0.55, 0.80, 1.0)
	m_rim.light_energy = 1.6
	mirror_viewport.add_child(m_rim)

	mirror_cam = Camera3D.new()
	mirror_cam.fov = 38.0
	mirror_cam.position = Vector3(0.0, 1.56, 1.02)
	mirror_cam.look_at_from_position(Vector3(0.0, 1.56, 1.02), Vector3(0.0, 1.50, 0.0), Vector3.UP)
	mirror_viewport.add_child(mirror_cam)

	mirror_dale = _spawn_glb("dale_vandermeer_full.glb", Vector3(0.0, 0.0, 0.0), 0.0, 1.0, "MirrorDale", mirror_viewport)
	_play_idle_anim_if_present(mirror_dale)

	mirror_soul = _spawn_glb("corrupted_soul.glb", Vector3(0.34, 0.0, -0.85), -15.0, 0.92, "MirrorSoul", mirror_viewport)
	mirror_soul.visible = false

	mirror_crow = _spawn_glb("mr_crow_figure.glb", Vector3(-0.42, 0.0, -0.68), 18.0, 1.0, "MirrorCrow", mirror_viewport)
	mirror_crow.visible = false

	# Physical Mirror Glass Surface Shader:
	# - Far away: dark antique silvered glass with subtle Fresnel reflection sheen (NO Dale pasted!)
	# - Close in front: Dale Vandermeer's live 3D reflection organically emerges with true optical parallax!
	var glass := MeshInstance3D.new()
	glass.name = "LiveMirrorGlass"
	var qm := QuadMesh.new()
	qm.size = Vector2(0.58, 0.78)
	glass.mesh = qm

	var msh := Shader.new()
	msh.code = """
shader_type spatial;
render_mode specular_schlick_ggx;
uniform sampler2D reflection_tex : source_color;
uniform float reflection_strength : hint_range(0.0, 1.0) = 0.0;
void fragment() {
	vec2 uv = vec2(1.0 - UV.x, UV.y); // True horizontal mirror flip!
	vec3 refl = texture(reflection_tex, uv).rgb;
	float fresnel = pow(1.0 - clamp(dot(normalize(NORMAL), normalize(VIEW)), 0.0, 1.0), 3.0);
	// Antique dark silvered mirror glass base when standing far away
	vec3 glass_base = vec3(0.045, 0.062, 0.060) + vec3(0.10, 0.14, 0.13) * fresnel;
	// Subtle bevel dust/vignette inside mirror frame
	float edge = smoothstep(0.0, 0.09, UV.x) * smoothstep(1.0, 0.91, UV.x)
	           * smoothstep(0.0, 0.08, UV.y) * smoothstep(1.0, 0.92, UV.y);
	vec3 final_col = mix(glass_base, refl * 0.92 + vec3(0.05, 0.07, 0.07) * fresnel, reflection_strength * edge);
	ALBEDO = final_col;
	EMISSION = refl * (reflection_strength * 0.42 * edge);
	ROUGHNESS = 0.06;
	METALLIC = 0.65 * (1.0 - reflection_strength * 0.55);
}
"""
	mirror_glass_mat = ShaderMaterial.new()
	mirror_glass_mat.shader = msh
	mirror_glass_mat.set_shader_parameter("reflection_tex", mirror_viewport.get_texture())
	mirror_glass_mat.set_shader_parameter("reflection_strength", 0.0)
	glass.material_override = mirror_glass_mat
	glass.position = mirror_pos_world
	add_child(glass)


func update_mirror_physics(main_cam: Camera3D) -> void:
	if main_cam == null or mirror_glass_mat == null or mirror_cam == null:
		return
	var to_cam: Vector3 = main_cam.global_position - mirror_pos_world
	var dist: float = to_cam.length()
	var mirror_normal := Vector3(0.0, 0.0, 1.0)
	# Must be in front of mirror & looking into the mirror!
	var in_front: float = clampf(to_cam.normalized().dot(mirror_normal), 0.0, 1.0)
	var cam_fwd: Vector3 = -main_cam.global_transform.basis.z
	var looking_at_mirror: float = clampf(cam_fwd.dot(-mirror_normal), 0.0, 1.0)

	# Physical proximity optics:
	#  dist >= 1.85m -> 0.0 (pure reflective glass, NO character visible!)
	#  dist <= 1.32m -> 1.0 (full crisp 3D reflection of Dale Vandermeer!)
	var prox: float = clampf((1.85 - dist) / 0.53, 0.0, 1.0)
	prox = prox * prox * (3.0 - 2.0 * prox) # Smoothstep
	var strength: float = prox * smoothstep(0.65, 0.92, in_front) * smoothstep(0.60, 0.90, looking_at_mirror)
	mirror_glass_mat.set_shader_parameter("reflection_strength", strength)

	# Only render SubViewport when actually close enough to reflect (saves S24 FE GPU when away!)
	mirror_viewport.render_target_update_mode = SubViewport.UPDATE_ALWAYS if strength > 0.02 else SubViewport.UPDATE_DISABLED
	if strength > 0.02:
		# True virtual reflected camera parallax!
		var dx: float = clampf(to_cam.x * 0.45, -0.35, 0.35)
		var dy: float = clampf((main_cam.global_position.y - 1.54) * 0.40, -0.18, 0.18)
		var dz: float = clampf(dist * 0.82, 0.78, 1.35)
		var vpos := Vector3(-dx, 1.55 + dy, dz)
		mirror_cam.position = vpos
		mirror_cam.look_at(Vector3(0.0, 1.50, 0.0), Vector3.UP)


# ==============================================================================
# ROOM CHARACTER ACTORS (Mr. Crow Finale & Corrupted Soul Scare!)
# ==============================================================================
func _build_character_actors() -> void:
	room_crow = _spawn_glb("mr_crow_figure.glb", Vector3(0.0, 0.0, -1.05), 0.0, 1.0, "MrCrowActor")
	room_crow.visible = false
	crow_held_key_model = _spawn_glb("key_exit_ornate.glb", Vector3(0.28, 1.15, -0.78), 35.0, 1.4, "CrowExitKey3D")
	crow_held_key_model.visible = false
	_add_hotspot("mr_crow_actor", "Bay Karga (Mr. Crow)", 0, Vector3(0.0, 1.15, -1.05), Vector3(0.75, 1.90, 0.65),
		Vector3(0.0, 1.50, 0.25), Vector3(0.0, 1.48, -1.05))

	room_soul = _spawn_glb("corrupted_soul.glb", Vector3(-1.35, 0.0, -1.35), 45.0, 0.95, "CorruptedSoulActor")
	room_soul.visible = false


func _play_idle_anim_if_present(root: Node) -> void:
	if root == null:
		return
	for c in root.get_children():
		if c is AnimationPlayer:
			var ap := c as AnimationPlayer
			var anims := ap.get_animation_list()
			if anims.size() > 0:
				var anim := ap.get_animation(anims[0])
				if anim:
					anim.loop_mode = Animation.LOOP_LINEAR
				ap.play(anims[0])
				ap.speed_scale = 0.45
				return
		_play_idle_anim_if_present(c)


func set_phone_handset_lifted(lifted: bool) -> void:
	if phone_handset_node == null:
		return
	var tw := create_tween().set_parallel(true).set_trans(Tween.TRANS_CUBIC).set_ease(Tween.EASE_OUT)
	if lifted:
		tw.tween_property(phone_handset_node, "position", _handset_rest_pos + Vector3(0.0, 0.20, -0.14), 0.40)
		tw.tween_property(phone_handset_node, "rotation_degrees", Vector3(18.0, 165.0, 62.0), 0.40)
	else:
		tw.tween_property(phone_handset_node, "position", _handset_rest_pos, 0.35)
		tw.tween_property(phone_handset_node, "rotation_degrees", _handset_rest_rot, 0.35)


func trigger_corrupted_soul_scare() -> void:
	if room_soul == null:
		return
	SoundManager.play_sfx("corrupted_stinger", 0.02)
	room_soul.visible = true
	if mirror_soul:
		mirror_soul.visible = true
	var orig_e: float = ceiling_light.light_energy
	var tw := create_tween()
	tw.tween_property(ceiling_light, "light_energy", 0.12, 0.10)
	tw.tween_property(ceiling_light, "light_energy", orig_e, 0.09)
	tw.tween_property(ceiling_light, "light_energy", 0.08, 0.14)
	tw.tween_property(ceiling_light, "light_energy", orig_e, 0.22)
	tw.tween_interval(1.4)
	tw.tween_callback(func():
		room_soul.visible = false
	)


func spin_antique_globe() -> void:
	if globe_node == null:
		return
	var tw := create_tween()
	tw.tween_property(globe_node, "rotation_degrees:y", globe_node.rotation_degrees.y + 360.0, 1.1).set_trans(Tween.TRANS_CUBIC).set_ease(Tween.EASE_OUT)


func refresh_visual_state() -> void:
	var light_on: bool = bool(GameState.get_flag("ceiling_light_on", true))
	if ceiling_light:
		ceiling_light.visible = light_on
	if world_env and world_env.environment:
		world_env.environment.ambient_light_energy = 0.44 if light_on else 0.14
	if uv_clue_label:
		uv_clue_label.visible = not light_on

	if desk_lamp_light:
		desk_lamp_light.visible = bool(GameState.get_flag("desk_lamp_on", true))

	var curtains_open: bool = bool(GameState.get_flag("curtains_open", false))
	if moonlight_spot:
		moonlight_spot.light_energy = 2.8 if curtains_open else 1.2
	if moonlight_beam_mesh and moonlight_beam_mesh.material_override is ShaderMaterial:
		(moonlight_beam_mesh.material_override as ShaderMaterial).set_shader_parameter("intensity", 0.14 if curtains_open else 0.07)

	# Visible 3D pickups on Coat Rack
	var coat_done: bool = bool(GameState.get_flag("coat_searched", false))
	if coat_key_model:
		coat_key_model.visible = not coat_done
	if coat_matchbox_model:
		coat_matchbox_model.visible = not coat_done

	# REAL ANIMATED SLIDING DESK DRAWER!
	var desk_open: bool = bool(GameState.get_flag("desk_drawer_unlocked", false))
	if desk_drawer_node:
		var dest_x: float = 1.40 if desk_open else 1.74
		var tw_d := create_tween().set_trans(Tween.TRANS_CUBIC).set_ease(Tween.EASE_OUT)
		tw_d.tween_property(desk_drawer_node, "position:x", dest_x, 0.55)
	var desk_taken: bool = bool(GameState.get_flag("desk_items_taken", false))
	if drawer_screwdriver_model:
		drawer_screwdriver_model.visible = desk_open and not desk_taken
	if drawer_ribbon_model:
		drawer_ribbon_model.visible = desk_open and not desk_taken
	if installed_ribbon_model:
		installed_ribbon_model.visible = bool(GameState.get_flag("ribbon_installed", false))

	# REAL ANIMATED SLIDING FILING CABINET DRAWER!
	var fil_open: bool = bool(GameState.get_flag("filing_opened", false))
	if filing_drawer_node:
		var f_x: float = 1.60 if fil_open else 1.94
		var tw_f := create_tween().set_trans(Tween.TRANS_CUBIC).set_ease(Tween.EASE_OUT)
		tw_f.tween_property(filing_drawer_node, "position:x", f_x, 0.55)
	if filing_tape_model:
		filing_tape_model.visible = fil_open and not bool(GameState.get_flag("filing_tape_taken", false))

	# REAL ANIMATED HINGED TV STAND DOOR!
	var tv_open: bool = bool(GameState.get_flag("tv_cabinet_open", false))
	if tv_door_pivot:
		var tw_tv := create_tween().set_trans(Tween.TRANS_CUBIC).set_ease(Tween.EASE_OUT)
		tw_tv.tween_property(tv_door_pivot, "rotation_degrees:y", -108.0 if tv_open else 0.0, 0.60)
	if tv_brain_model:
		tv_brain_model.visible = tv_open and not bool(GameState.get_flag("tv_brain_taken", false))

	# Cigar ember & wispy real smoke
	var lit: bool = bool(GameState.get_flag("cigar_lit", false))
	if cigar_ember:
		cigar_ember.visible = lit
	if cigar_smoke:
		cigar_smoke.emitting = lit

	# Hinged Lake Painting swings OUTWARD (+102 deg into room -> ZERO wall clipping!)
	if painting_pivot:
		var target_y: float = 102.0 if bool(GameState.get_flag("painting_open", false)) else 0.0
		var tw := create_tween().set_trans(Tween.TRANS_CUBIC).set_ease(Tween.EASE_OUT)
		tw.tween_property(painting_pivot, "rotation_degrees:y", target_y, 0.65)

	# Exit Door swing open
	if door_pivot:
		var door_y: float = 85.0 if bool(GameState.get_flag("door_unlocked", false)) else 0.0
		var tw2 := create_tween().set_trans(Tween.TRANS_CUBIC).set_ease(Tween.EASE_OUT)
		tw2.tween_property(door_pivot, "rotation_degrees:y", door_y, 1.1)

	# TV Screen glow
	if tv_screen_mat:
		var ch: int = int(GameState.get_flag("tv_channel", 1))
		var cols := [
			Color(0.32, 0.44, 0.46),
			Color(0.18, 0.42, 0.58),
			Color(0.18, 0.22, 0.28),
			Color(0.35, 0.68, 0.54),
			Color(0.66, 0.54, 0.30),
			Color(0.68, 0.16, 0.18),
		]
		var c: Color = cols[clampi(ch - 1, 0, cols.size() - 1)]
		tv_screen_mat.albedo_color = c
		tv_screen_mat.emission = c

	var tp: bool = bool(GameState.get_flag("tape_played", false))
	if projector_light:
		projector_light.visible = tp
	if projector_slide_quad:
		projector_slide_quad.visible = tp

	if placed_jar_models.has("brain"):
		placed_jar_models["brain"].visible = bool(GameState.get_flag("jar_brain_placed", false))
	if placed_jar_models.has("eyeball"):
		placed_jar_models["eyeball"].visible = bool(GameState.get_flag("jar_eyeball_placed", false))
	if placed_jar_models.has("cube"):
		placed_jar_models["cube"].visible = bool(GameState.get_flag("jar_cube_placed", false))

	if mirror_cube_meshes.has("white"):
		mirror_cube_meshes["white"].visible = bool(GameState.get_flag("mirror_white_placed", false))
	if mirror_cube_meshes.has("black"):
		mirror_cube_meshes["black"].visible = bool(GameState.get_flag("mirror_black_placed", false))
	if mirror_cube_meshes.has("blue"):
		mirror_cube_meshes["blue"].visible = bool(GameState.get_flag("mirror_blue_placed", false))

	var crow_here: bool = bool(GameState.get_flag("crow_appeared", false))
	if room_crow:
		room_crow.visible = crow_here
		if crow_here:
			_play_idle_anim_if_present(room_crow)
	if crow_held_key_model:
		crow_held_key_model.visible = crow_here and not bool(GameState.get_flag("crow_key_taken", false))
	if mirror_crow:
		mirror_crow.visible = crow_here
	if hotspots.has("mr_crow_actor"):
		hotspots["mr_crow_actor"]["area"].monitorable = crow_here
		hotspots["mr_crow_actor"]["area"].input_ray_pickable = crow_here

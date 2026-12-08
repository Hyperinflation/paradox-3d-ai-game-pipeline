extends CanvasLayer
class_name GameHUD

## Authentic Cube Escape: Paradox HUD tailored for Samsung Galaxy S24 FE (19.5:9 landscape)
## Right-side vertical inventory strip, swipe/arrow navigation, noir subtitles, safe-area margins,
## title screen, and Chapter 1 completion finale screen.

signal turn_left_pressed
signal turn_right_pressed
signal back_pressed
signal hint_pressed
signal start_game_pressed
signal replay_game_pressed

var wall_label: Label
var back_btn: Button
var mute_btn: Button
var left_arrow: Button
var right_arrow: Button
var inv_vbox: VBoxContainer
var subtitle_panel: PanelContainer
var subtitle_label: Label
var title_overlay: Control
var ending_overlay: Control
var puzzle_overlays: PuzzleOverlays

var _sub_timer: Timer


func _ready() -> void:
	layer = 10
	_build_hud()
	_build_title_screen()
	_build_ending_screen()

	puzzle_overlays = PuzzleOverlays.new()
	puzzle_overlays.name = "PuzzleOverlays"
	add_child(puzzle_overlays)

	_sub_timer = Timer.new()
	_sub_timer.one_shot = true
	_sub_timer.timeout.connect(_hide_subtitle)
	add_child(_sub_timer)

	GameState.inventory_changed.connect(_rebuild_inventory)
	GameState.selected_item_changed.connect(func(_id): _rebuild_inventory())
	GameState.subtitle_requested.connect(show_subtitle)
	_rebuild_inventory()


func _make_hud_btn(txt: String, bg: Color, min_sz: Vector2, font_sz: int = 22) -> Button:
	var b := Button.new()
	b.text = txt
	b.custom_minimum_size = min_sz
	b.add_theme_font_size_override("font_size", font_sz)
	b.add_theme_color_override("font_color", Color(0.95, 0.92, 0.84))
	var st := StyleBoxFlat.new()
	st.bg_color = bg
	st.border_color = Color(0.72, 0.60, 0.36, 0.80)
	st.set_border_width_all(2)
	st.set_corner_radius_all(10)
	b.add_theme_stylebox_override("normal", st)
	var sth := st.duplicate()
	sth.bg_color = bg.lightened(0.16)
	b.add_theme_stylebox_override("hover", sth)
	b.add_theme_stylebox_override("pressed", sth)
	return b


func _build_hud() -> void:
	# Subtle 60-FPS Screen-Space Optical Cinema Vignette Overlay (non-blocking!)
	var vig := ColorRect.new()
	vig.name = "CinemaVignette"
	vig.set_anchors_preset(Control.PRESET_FULL_RECT)
	vig.mouse_filter = Control.MOUSE_FILTER_IGNORE
	var vsh := Shader.new()
	vsh.code = """
shader_type canvas_item;
void fragment() {
	vec2 d = (UV - vec2(0.5)) * vec2(1.15, 1.0);
	float v = smoothstep(0.38, 0.88, length(d));
	COLOR = vec4(0.01, 0.02, 0.025, v * 0.42);
}
"""
	var vmat := ShaderMaterial.new()
	vmat.shader = vsh
	vig.material = vmat
	add_child(vig)

	var root := Control.new()
	root.set_anchors_preset(Control.PRESET_FULL_RECT)
	root.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(root)

	# --- TOP BAR (with Galaxy S24 FE punch-hole / edge safe margin) ---
	var top_bar := HBoxContainer.new()
	top_bar.anchor_left = 0.0
	top_bar.anchor_right = 1.0
	top_bar.anchor_top = 0.0
	top_bar.anchor_bottom = 0.0
	top_bar.offset_left = 36
	top_bar.offset_top = 18
	top_bar.offset_right = -156
	top_bar.offset_bottom = 78
	top_bar.add_theme_constant_override("separation", 12)
	top_bar.mouse_filter = Control.MOUSE_FILTER_IGNORE
	root.add_child(top_bar)

	back_btn = _make_hud_btn("↩ GERİ", Color(0.32, 0.22, 0.16, 0.90), Vector2(138, 56), 21)
	back_btn.visible = false
	back_btn.pressed.connect(func(): back_pressed.emit())
	top_bar.add_child(back_btn)

	var wall_panel := PanelContainer.new()
	var wst := StyleBoxFlat.new()
	wst.bg_color = Color(0.06, 0.08, 0.075, 0.78)
	wst.border_color = Color(0.65, 0.54, 0.34, 0.75)
	wst.set_border_width_all(2)
	wst.set_corner_radius_all(8)
	wst.set_content_margin_all(10)
	wall_panel.add_theme_stylebox_override("panel", wst)
	top_bar.add_child(wall_panel)

	wall_label = Label.new()
	wall_label.text = "KUZEY — Kapı & Ayna"
	wall_label.add_theme_font_size_override("font_size", 21)
	wall_label.add_theme_color_override("font_color", Color(0.92, 0.87, 0.74))
	wall_panel.add_child(wall_label)

	var spacer := Control.new()
	spacer.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	spacer.mouse_filter = Control.MOUSE_FILTER_IGNORE
	top_bar.add_child(spacer)

	var hint_btn := _make_hud_btn("? İPUCU", Color(0.18, 0.28, 0.24, 0.88), Vector2(128, 56), 20)
	hint_btn.pressed.connect(func(): hint_pressed.emit())
	top_bar.add_child(hint_btn)

	mute_btn = _make_hud_btn("🔊", Color(0.16, 0.19, 0.18, 0.88), Vector2(64, 56), 24)
	mute_btn.pressed.connect(func():
		SoundManager.set_muted(not SoundManager.is_muted())
		mute_btn.text = "🔇" if SoundManager.is_muted() else "🔊"
	)
	top_bar.add_child(mute_btn)

	# --- LEFT / RIGHT RUSTY LAKE WALL NAVIGATION ARROWS ---
	left_arrow = _make_hud_btn("◄", Color(0.08, 0.10, 0.10, 0.62), Vector2(68, 108), 34)
	left_arrow.anchor_left = 0.0
	left_arrow.anchor_top = 0.5
	left_arrow.anchor_bottom = 0.5
	left_arrow.offset_left = 28
	left_arrow.offset_top = -54
	left_arrow.offset_right = 96
	left_arrow.offset_bottom = 54
	left_arrow.pressed.connect(func(): turn_left_pressed.emit())
	root.add_child(left_arrow)

	right_arrow = _make_hud_btn("►", Color(0.08, 0.10, 0.10, 0.62), Vector2(68, 108), 34)
	right_arrow.anchor_left = 1.0
	right_arrow.anchor_right = 1.0
	right_arrow.anchor_top = 0.5
	right_arrow.anchor_bottom = 0.5
	right_arrow.offset_left = -212
	right_arrow.offset_top = -54
	right_arrow.offset_right = -144
	right_arrow.offset_bottom = 54
	right_arrow.pressed.connect(func(): turn_right_pressed.emit())
	root.add_child(right_arrow)

	# --- RIGHT-SIDE RUSTY LAKE VERTICAL INVENTORY BAR ---
	var inv_bg := PanelContainer.new()
	inv_bg.anchor_left = 1.0
	inv_bg.anchor_right = 1.0
	inv_bg.anchor_top = 0.0
	inv_bg.anchor_bottom = 1.0
	inv_bg.offset_left = -132
	inv_bg.offset_top = 12
	inv_bg.offset_right = -16
	inv_bg.offset_bottom = -12
	var ist := StyleBoxFlat.new()
	ist.bg_color = Color(0.07, 0.09, 0.085, 0.90)
	ist.border_color = Color(0.62, 0.52, 0.34, 0.85)
	ist.set_border_width_all(3)
	ist.set_corner_radius_all(10)
	ist.set_content_margin_all(8)
	inv_bg.add_theme_stylebox_override("panel", ist)
	root.add_child(inv_bg)

	var inv_col := VBoxContainer.new()
	inv_col.add_theme_constant_override("separation", 6)
	inv_bg.add_child(inv_col)

	var inv_hdr := Label.new()
	inv_hdr.text = "ÇANTA"
	inv_hdr.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	inv_hdr.add_theme_font_size_override("font_size", 16)
	inv_hdr.add_theme_color_override("font_color", Color(0.84, 0.76, 0.54))
	inv_col.add_child(inv_hdr)

	var scroll := ScrollContainer.new()
	scroll.size_flags_vertical = Control.SIZE_EXPAND_FILL
	scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	inv_col.add_child(scroll)

	inv_vbox = VBoxContainer.new()
	inv_vbox.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	inv_vbox.add_theme_constant_override("separation", 8)
	scroll.add_child(inv_vbox)

	# --- BOTTOM NOIR SUBTITLE BAR ---
	subtitle_panel = PanelContainer.new()
	subtitle_panel.anchor_left = 0.12
	subtitle_panel.anchor_right = 0.82
	subtitle_panel.anchor_top = 1.0
	subtitle_panel.anchor_bottom = 1.0
	subtitle_panel.offset_top = -104
	subtitle_panel.offset_bottom = -22
	var sst := StyleBoxFlat.new()
	sst.bg_color = Color(0.04, 0.05, 0.05, 0.86)
	sst.border_color = Color(0.68, 0.58, 0.38, 0.75)
	sst.set_border_width_all(2)
	sst.set_corner_radius_all(10)
	sst.set_content_margin_all(14)
	subtitle_panel.add_theme_stylebox_override("panel", sst)
	subtitle_panel.visible = false
	subtitle_panel.mouse_filter = Control.MOUSE_FILTER_IGNORE
	root.add_child(subtitle_panel)

	subtitle_label = Label.new()
	subtitle_label.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	subtitle_label.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	subtitle_label.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	subtitle_label.add_theme_font_size_override("font_size", 22)
	subtitle_label.add_theme_color_override("font_color", Color(0.95, 0.92, 0.84))
	subtitle_panel.add_child(subtitle_label)


func _rebuild_inventory() -> void:
	if inv_vbox == null:
		return
	for c in inv_vbox.get_children():
		c.queue_free()

	var slot_count: int = maxi(7, GameState.inventory.size())
	for i in range(slot_count):
		if i < GameState.inventory.size():
			var iid: String = GameState.inventory[i]
			var meta: Dictionary = GameState.ITEM_DEFS.get(iid, {"short": iid, "icon_path": ""})
			var is_sel: bool = (GameState.selected_item == iid)
			var b := Button.new()
			b.custom_minimum_size = Vector2(96, 92)
			var st := StyleBoxFlat.new()
			st.bg_color = Color(0.28, 0.24, 0.14, 0.98) if is_sel else Color(0.11, 0.14, 0.135, 0.95)
			st.border_color = Color(0.98, 0.82, 0.36, 1.0) if is_sel else Color(0.45, 0.40, 0.30, 0.72)
			st.set_border_width_all(4 if is_sel else 2)
			st.set_corner_radius_all(8)
			b.add_theme_stylebox_override("normal", st)
			b.add_theme_stylebox_override("hover", st)
			b.add_theme_stylebox_override("pressed", st)

			# Real 3D Model Render Thumbnail + crisp small caption (ZERO EMOJIS!)
			var vb := VBoxContainer.new()
			vb.set_anchors_preset(Control.PRESET_FULL_RECT)
			vb.alignment = BoxContainer.ALIGNMENT_CENTER
			vb.mouse_filter = Control.MOUSE_FILTER_IGNORE
			vb.add_theme_constant_override("separation", 2)
			b.add_child(vb)

			var tr := TextureRect.new()
			tr.custom_minimum_size = Vector2(68, 58)
			tr.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
			tr.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
			tr.mouse_filter = Control.MOUSE_FILTER_IGNORE
			var ipath: String = str(meta.get("icon_path", ""))
			if ipath != "" and ResourceLoader.exists(ipath):
				tr.texture = load(ipath)
			vb.add_child(tr)

			var cap := Label.new()
			cap.text = str(meta.get("short", iid))
			cap.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
			cap.mouse_filter = Control.MOUSE_FILTER_IGNORE
			cap.add_theme_font_size_override("font_size", 11)
			cap.add_theme_color_override("font_color", Color(0.96, 0.92, 0.80))
			vb.add_child(cap)

			b.pressed.connect(func():
				SoundManager.play_sfx("switch_click")
				GameState.select_item(iid)
				if GameState.selected_item == iid:
					GameState.say("%s: %s" % [meta["name"], meta["desc"]], 3.0)
			)
			inv_vbox.add_child(b)
		else:
			var empty_slot := Panel.new()
			empty_slot.custom_minimum_size = Vector2(94, 78)
			var est := StyleBoxFlat.new()
			est.bg_color = Color(0.08, 0.10, 0.095, 0.60)
			est.border_color = Color(0.28, 0.26, 0.22, 0.45)
			est.set_border_width_all(1)
			est.set_corner_radius_all(6)
			empty_slot.add_theme_stylebox_override("panel", est)
			inv_vbox.add_child(empty_slot)


func set_wall_title(txt: String) -> void:
	if wall_label:
		wall_label.text = txt


func set_zoom_ui(is_zoomed: bool, focus_label: String) -> void:
	if back_btn:
		back_btn.visible = is_zoomed
	if left_arrow:
		left_arrow.visible = not is_zoomed
	if right_arrow:
		right_arrow.visible = not is_zoomed
	if is_zoomed and focus_label != "" and wall_label:
		wall_label.text = "YAKIN PLAN — " + focus_label


func show_subtitle(text: String, duration: float = 4.2) -> void:
	if subtitle_panel == null:
		return
	subtitle_label.text = text
	subtitle_panel.visible = true
	_sub_timer.start(duration)


func _hide_subtitle() -> void:
	if subtitle_panel:
		subtitle_panel.visible = false


func _build_title_screen() -> void:
	title_overlay = ColorRect.new()
	title_overlay.set_anchors_preset(Control.PRESET_FULL_RECT)
	title_overlay.color = Color(0.03, 0.045, 0.045, 0.92)
	title_overlay.mouse_filter = Control.MOUSE_FILTER_STOP
	add_child(title_overlay)

	var center := CenterContainer.new()
	center.set_anchors_preset(Control.PRESET_FULL_RECT)
	title_overlay.add_child(center)

	var vb := VBoxContainer.new()
	vb.alignment = BoxContainer.ALIGNMENT_CENTER
	vb.add_theme_constant_override("separation", 20)
	center.add_child(vb)

	var sub := Label.new()
	sub.text = "RUSTY LAKE ESİNTİLİ 3B KAÇIŞ ODASI • GALAXY S24 FE"
	sub.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	sub.add_theme_font_size_override("font_size", 18)
	sub.add_theme_color_override("font_color", Color(0.68, 0.76, 0.72))
	vb.add_child(sub)

	var title := Label.new()
	title.text = "PARADOX 3D\nBÖLÜM 1 — ODA"
	title.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	title.add_theme_font_size_override("font_size", 62)
	title.add_theme_color_override("font_color", Color(0.95, 0.89, 0.72))
	vb.add_child(title)

	var quote := Label.new()
	quote.text = "\"Dedektif Dale Vandermeer kendini kilitli bir odada bulur.\nAynadaki yansımaya bak, 3 Anı Küpünü topla ve Bay Karga ile yüzleş.\""
	quote.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	quote.add_theme_font_size_override("font_size", 22)
	quote.add_theme_color_override("font_color", Color(0.80, 0.84, 0.80))
	vb.add_child(quote)

	var play_btn := _make_hud_btn("▶  ODAYA GİR", Color(0.20, 0.36, 0.28, 0.98), Vector2(300, 74), 28)
	play_btn.size_flags_horizontal = Control.SIZE_SHRINK_CENTER
	play_btn.pressed.connect(func():
		title_overlay.visible = false
		start_game_pressed.emit()
	)
	vb.add_child(play_btn)


func _build_ending_screen() -> void:
	ending_overlay = ColorRect.new()
	ending_overlay.set_anchors_preset(Control.PRESET_FULL_RECT)
	ending_overlay.color = Color(0.95, 0.94, 0.90, 0.95)
	ending_overlay.visible = false
	ending_overlay.mouse_filter = Control.MOUSE_FILTER_STOP
	add_child(ending_overlay)

	var center := CenterContainer.new()
	center.set_anchors_preset(Control.PRESET_FULL_RECT)
	ending_overlay.add_child(center)

	var vb := VBoxContainer.new()
	vb.alignment = BoxContainer.ALIGNMENT_CENTER
	vb.add_theme_constant_override("separation", 22)
	center.add_child(vb)

	var t := Label.new()
	t.text = "BÖLÜM 1 TAMAMLANDI"
	t.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	t.add_theme_font_size_override("font_size", 58)
	t.add_theme_color_override("font_color", Color(0.08, 0.10, 0.10))
	vb.add_child(t)

	var q := Label.new()
	q.text = "\"Geçmiş asla ölmez. Hatta geçmiş bile değildir.\"\n— Bay Karga & Dedektif Dale Vandermeer"
	q.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	q.add_theme_font_size_override("font_size", 24)
	q.add_theme_color_override("font_color", Color(0.18, 0.22, 0.22))
	vb.add_child(q)

	var replay := _make_hud_btn("↻  TEKRAR OYNA", Color(0.14, 0.24, 0.20, 0.96), Vector2(280, 68), 24)
	replay.size_flags_horizontal = Control.SIZE_SHRINK_CENTER
	replay.pressed.connect(func():
		ending_overlay.visible = false
		replay_game_pressed.emit()
	)
	vb.add_child(replay)


func show_ending() -> void:
	ending_overlay.visible = true

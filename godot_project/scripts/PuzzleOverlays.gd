extends Control
class_name PuzzleOverlays

## Paradox 3D Tactile Puzzle Suite (v2):
##  1. Photo Jigsaw: REAL torn Rusty Lake photograph with true touch DRAG-AND-DROP!
##  2. Grandfather Clock: REAL rotatable Hour (Akrep) & Minute (Yelkovan) drag hands (NO buttons!)
##  3. Rotary Telephone: REAL circular clockwise finger-spin wheel + spring-back return animation!
##  4. Wall Safe: Digital LED screen + tactile keypad + crimson shake/flash wrong-code animation!
##  5. Vintage Typewriter, 6-Channel CRT TV, and Mirror Mind Cube Altar with real 3D model icons!

signal puzzle_closed(puzzle_id: String)
signal clock_solved_scare_trigger

var _backdrop: ColorRect
var _panel: PanelContainer
var _title_lbl: Label
var _body_box: VBoxContainer
var _active_id: String = ""

# Persistent puzzle states
var _photo_order: Array[int] = [4, 1, 7, 0, 5, 2, 8, 3, 6]
var _typed_text: String = ""
var _safe_input: String = ""
var _safe_led_lbl: Label
var _safe_led_panel: PanelContainer
var _safe_locked_anim: bool = false


# ==============================================================================
# CUSTOM CONTROL 1: REAL TOUCH DRAG-AND-DROP PHOTOGRAPH JIGSAW (3x3)
# ==============================================================================
class PhotoJigsawControl extends Control:
	signal order_changed(new_order: Array[int])
	signal solved_now

	var tex: Texture2D
	var order: Array[int] = [4, 1, 7, 0, 5, 2, 8, 3, 6]
	var is_solved: bool = false
	var _drag_idx: int = -1
	var _drag_pos: Vector2 = Vector2.ZERO
	var _drag_offset: Vector2 = Vector2.ZERO

	func _ready() -> void:
		custom_minimum_size = Vector2(450, 450)
		mouse_filter = Control.MOUSE_FILTER_STOP
		if ResourceLoader.exists("res://assets/textures/laura_lake_photo.png"):
			tex = load("res://assets/textures/laura_lake_photo.png")

	func _cell_size() -> float:
		return minf(size.x, size.y) / 3.0

	func _cell_rect(slot_idx: int) -> Rect2:
		var cs: float = _cell_size()
		var ox: float = (size.x - cs * 3.0) * 0.5
		var oy: float = (size.y - cs * 3.0) * 0.5
		var gx: int = slot_idx % 3
		var gy: int = int(slot_idx / 3)
		return Rect2(Vector2(ox + gx * cs, oy + gy * cs), Vector2(cs, cs))

	func _slot_at(pos: Vector2) -> int:
		for i in range(9):
			if _cell_rect(i).has_point(pos):
				return i
		return -1

	func _gui_input(event: InputEvent) -> void:
		if is_solved:
			return
		if event is InputEventMouseButton and event.button_index == MOUSE_BUTTON_LEFT:
			if event.pressed:
				var s: int = _slot_at(event.position)
				if s != -1:
					_drag_idx = s
					_drag_pos = event.position
					_drag_offset = event.position - _cell_rect(s).position
					SoundManager.play_sfx("switch_click")
					queue_redraw()
			elif _drag_idx != -1:
				var target: int = _slot_at(event.position)
				if target != -1 and target != _drag_idx:
					var tmp: int = order[_drag_idx]
					order[_drag_idx] = order[target]
					order[target] = tmp
					SoundManager.play_sfx("drawer_open")
					order_changed.emit(order)
					var ok: bool = true
					for i in range(9):
						if order[i] != i:
							ok = false
							break
					if ok:
						is_solved = true
						solved_now.emit()
				_drag_idx = -1
				queue_redraw()
		elif event is InputEventMouseMotion and _drag_idx != -1:
			_drag_pos = event.position
			queue_redraw()

	func _draw() -> void:
		var cs: float = _cell_size()
		var ox: float = (size.x - cs * 3.0) * 0.5
		var oy: float = (size.y - cs * 3.0) * 0.5
		# Wooden frame backing
		draw_rect(Rect2(ox - 8, oy - 8, cs * 3.0 + 16, cs * 3.0 + 16), Color(0.24, 0.16, 0.10), true)
		draw_rect(Rect2(ox - 8, oy - 8, cs * 3.0 + 16, cs * 3.0 + 16), Color(0.74, 0.60, 0.34), false, 3.0)

		var tex_w: float = float(tex.get_width()) / 3.0 if tex else 256.0
		var tex_h: float = float(tex.get_height()) / 3.0 if tex else 256.0

		for i in range(9):
			var r: Rect2 = _cell_rect(i)
			if i == _drag_idx:
				draw_rect(r.grow(-3.0), Color(0.08, 0.09, 0.08, 0.85), true)
				draw_rect(r.grow(-3.0), Color(0.88, 0.72, 0.34, 0.8), false, 2.0)
				continue
			var pid: int = order[i]
			var src := Rect2((pid % 3) * tex_w, int(pid / 3) * tex_h, tex_w, tex_h)
			if tex:
				draw_texture_rect_region(tex, r.grow(-2.0), src)
			var border_c := Color(0.32, 0.78, 0.50, 0.75) if (pid == i and not is_solved) else Color(0.14, 0.12, 0.10, 0.85)
			if not is_solved:
				draw_rect(r.grow(-2.0), border_c, false, 2.0)

		# Floating dragged piece under finger!
		if _drag_idx != -1 and tex:
			var pid: int = order[_drag_idx]
			var src := Rect2((pid % 3) * tex_w, int(pid / 3) * tex_h, tex_w, tex_h)
			var draw_r := Rect2(_drag_pos - _drag_offset - Vector2(6, 6), Vector2(cs + 12, cs + 12))
			draw_rect(Rect2(draw_r.position + Vector2(8, 10), draw_r.size), Color(0, 0, 0, 0.55), true)
			draw_texture_rect_region(tex, draw_r, src)
			draw_rect(draw_r, Color(0.98, 0.84, 0.42), false, 3.0)


# ==============================================================================
# CUSTOM CONTROL 2: ROTATABLE ANALOG GRANDFATHER CLOCK HANDS (DRAG AKREP/YELKOVAN!)
# ==============================================================================
class AnalogClockControl extends Control:
	signal clock_target_reached

	var total_minutes: float = 720.0 # 12:00 start (0..720)
	var solved: bool = false
	var _dragging: String = "" # "min" or "hour"
	var _last_angle: float = 0.0
	var _last_tick_step: int = -1

	func _ready() -> void:
		custom_minimum_size = Vector2(430, 430)
		mouse_filter = Control.MOUSE_FILTER_STOP

	func _clock_center() -> Vector2:
		return size * 0.5

	func _clock_radius() -> float:
		return minf(size.x, size.y) * 0.44

	func _hand_angles() -> Vector2:
		# Returns (hour_rad, min_rad) where 0 rad = 12 o'clock (-PI/2 in screen coords)
		var m_mod: float = fposmod(total_minutes, 60.0)
		var h_mod: float = fposmod(total_minutes / 60.0, 12.0)
		return Vector2((h_mod / 12.0) * TAU - PI * 0.5, (m_mod / 60.0) * TAU - PI * 0.5)

	func _gui_input(event: InputEvent) -> void:
		if solved:
			return
		var ctr: Vector2 = _clock_center()
		var rad: float = _clock_radius()
		if event is InputEventMouseButton and event.button_index == MOUSE_BUTTON_LEFT:
			if event.pressed:
				var d: Vector2 = event.position - ctr
				if d.length() > rad * 1.15:
					return
				var ang: float = atan2(d.y, d.x)
				var hands: Vector2 = _hand_angles()
				var dh: float = absf(wrapf(ang - hands.x, -PI, PI))
				var dm: float = absf(wrapf(ang - hands.y, -PI, PI))
				# Grab whichever hand is closer (inner drag favors Hour hand, outer favors Minute hand!)
				if dh < 0.42 and (d.length() < rad * 0.58 or dh < dm):
					_dragging = "hour"
				else:
					_dragging = "min"
				_last_angle = ang
				queue_redraw()
			elif _dragging != "":
				_dragging = ""
				_snap_and_check()
				queue_redraw()
		elif event is InputEventMouseMotion and _dragging != "":
			var d: Vector2 = event.position - ctr
			if d.length() < 12.0:
				return
			var ang: float = atan2(d.y, d.x)
			var delta_ang: float = wrapf(ang - _last_angle, -PI, PI)
			_last_angle = ang
			if _dragging == "min":
				total_minutes = fposmod(total_minutes + (delta_ang / TAU) * 60.0, 720.0)
			else:
				total_minutes = fposmod(total_minutes + (delta_ang / TAU) * 720.0, 720.0)
			var tick_step: int = int(floor(total_minutes / 5.0))
			if tick_step != _last_tick_step:
				_last_tick_step = tick_step
				SoundManager.play_sfx("safe_click", 0.06)
			queue_redraw()

	func _snap_and_check() -> void:
		# Snap cleanly to nearest 5-minute mark for crisp touch precision
		var snapped_m: int = int(round(total_minutes / 5.0)) * 5 % 720
		total_minutes = float(snapped_m)
		var h: int = int(snapped_m / 60)
		var m: int = snapped_m % 60
		if h == 0:
			h = 12
		# Target = 04:25 (265 minutes!)
		if h == 4 and m == 25:
			solved = true
			clock_target_reached.emit()

	func _draw() -> void:
		var ctr: Vector2 = _clock_center()
		var rad: float = _clock_radius()
		# Outer mahogany & brass bezel
		draw_circle(ctr, rad + 18.0, Color(0.24, 0.15, 0.09))
		draw_arc(ctr, rad + 16.0, 0.0, TAU, 64, Color(0.78, 0.62, 0.30), 5.0, true)
		# Vintage parchment dial face
		draw_circle(ctr, rad, Color(0.92, 0.87, 0.74))
		draw_arc(ctr, rad - 8.0, 0.0, TAU, 64, Color(0.25, 0.20, 0.14), 2.0, true)

		# Minute ticks + Roman numerals
		var romans := ["XII", "I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X", "XI"]
		var font: Font = ThemeDB.fallback_font
		for i in range(60):
			var a: float = (float(i) / 60.0) * TAU - PI * 0.5
			var is_hr: bool = (i % 5 == 0)
			var r0: float = rad - (20.0 if is_hr else 11.0)
			var r1: float = rad - 4.0
			draw_line(ctr + Vector2(cos(a), sin(a)) * r0, ctr + Vector2(cos(a), sin(a)) * r1, Color(0.14, 0.12, 0.10), 3.0 if is_hr else 1.2, true)
			if is_hr:
				var idx: int = int(i / 5)
				var tp: Vector2 = ctr + Vector2(cos(a), sin(a)) * (rad - 38.0) + Vector2(-14, 7)
				draw_string(font, tp, romans[idx], HORIZONTAL_ALIGNMENT_CENTER, 30, 19, Color(0.14, 0.12, 0.10))

		# Current digital helper readout subtly engraved at 6 o'clock
		var cur_tot: int = int(round(total_minutes)) % 720
		var disp_h: int = int(cur_tot / 60)
		var disp_m: int = cur_tot % 60
		if disp_h == 0:
			disp_h = 12
		draw_string(font, ctr + Vector2(-36, rad * 0.42), "%02d:%02d" % [disp_h, disp_m], HORIZONTAL_ALIGNMENT_CENTER, 72, 22, Color(0.32, 0.24, 0.14))

		# Draw Hour Hand (Akrep) & Minute Hand (Yelkovan)
		var hands: Vector2 = _hand_angles()
		var h_col := Color(0.86, 0.62, 0.18) if _dragging == "hour" else Color(0.10, 0.09, 0.08)
		var m_col := Color(0.86, 0.62, 0.18) if _dragging == "min" else Color(0.14, 0.12, 0.10)
		if solved:
			h_col = Color(0.18, 0.54, 0.30)
			m_col = Color(0.18, 0.54, 0.30)

		var h_tip: Vector2 = ctr + Vector2(cos(hands.x), sin(hands.x)) * (rad * 0.54)
		var m_tip: Vector2 = ctr + Vector2(cos(hands.y), sin(hands.y)) * (rad * 0.78)
		draw_line(ctr, h_tip, h_col, 9.0, true)
		draw_circle(h_tip, 7.0, h_col)
		draw_line(ctr, m_tip, m_col, 5.5, true)
		draw_circle(m_tip, 6.0, m_col)
		draw_circle(ctr, 12.0, Color(0.76, 0.60, 0.28))
		draw_circle(ctr, 5.0, Color(0.12, 0.10, 0.08))


# ==============================================================================
# CUSTOM CONTROL 3: REAL CIRCULAR FINGER-SPIN ROTARY PHONE DIAL (NO BUTTONS!)
# ==============================================================================
class RotaryDialControl extends Control:
	signal digit_dialed(digit_str: String)

	# Authentic rotary digits order (1 at upper-right -> 0 at lower-bottom)
	const DIGITS: Array[String] = ["1", "2", "3", "4", "5", "6", "7", "8", "9", "0"]
	# Rest angles in radians (counter-clockwise from ~-40 deg to ~175 deg)
	var _rest_angles: Array[float] = []
	var _stop_angle: float = deg_to_rad(32.0) # Brass finger-stop at ~4 o'clock!

	var wheel_rot: float = 0.0
	var _active_digit_idx: int = -1
	var _drag_prev_ang: float = 0.0
	var _target_rot: float = 0.0
	var _returning: bool = false
	var _return_tick_acc: float = 0.0
	var _pending_digit: String = ""

	func _ready() -> void:
		custom_minimum_size = Vector2(410, 410)
		mouse_filter = Control.MOUSE_FILTER_STOP
		for i in range(10):
			# 1 starts at -35 deg, each step moves -25 deg counter-clockwise!
			_rest_angles.append(deg_to_rad(-35.0 - i * 25.0))

	func _process(delta: float) -> void:
		if _returning:
			var step: float = 4.6 * delta
			wheel_rot = maxf(0.0, wheel_rot - step)
			_return_tick_acc += step
			if _return_tick_acc >= 0.42:
				_return_tick_acc = 0.0
				SoundManager.play_sfx("phone_dial", 0.08)
			if wheel_rot <= 0.01:
				wheel_rot = 0.0
				_returning = false
				if _pending_digit != "":
					var d: String = _pending_digit
					_pending_digit = ""
					digit_dialed.emit(d)
			queue_redraw()

	func _gui_input(event: InputEvent) -> void:
		if _returning:
			return
		var ctr: Vector2 = size * 0.5
		var rad: float = minf(size.x, size.y) * 0.44
		var hole_ring: float = rad * 0.72
		var hole_r: float = rad * 0.145

		if event is InputEventMouseButton and event.button_index == MOUSE_BUTTON_LEFT:
			if event.pressed:
				for i in range(10):
					var a: float = _rest_angles[i]
					var hp: Vector2 = ctr + Vector2(cos(a), sin(a)) * hole_ring
					if event.position.distance_to(hp) <= hole_r * 1.25:
						_active_digit_idx = i
						_drag_prev_ang = atan2(event.position.y - ctr.y, event.position.x - ctr.x)
						# Clockwise distance from hole rest angle to brass stop!
						_target_rot = wrapf(_stop_angle - a, 0.0, TAU)
						SoundManager.play_sfx("safe_click")
						queue_redraw()
						return
			elif _active_digit_idx != -1:
				# Register digit if user spun at least 72% of the way to the brass finger-stop!
				if wheel_rot >= _target_rot * 0.72:
					_pending_digit = DIGITS[_active_digit_idx]
				else:
					_pending_digit = ""
				_active_digit_idx = -1
				_returning = true
				_return_tick_acc = 0.0
				queue_redraw()
		elif event is InputEventMouseMotion and _active_digit_idx != -1:
			var cur_a: float = atan2(event.position.y - ctr.y, event.position.x - ctr.x)
			var da: float = wrapf(cur_a - _drag_prev_ang, -PI, PI)
			_drag_prev_ang = cur_a
			wheel_rot = clampf(wheel_rot + da, 0.0, _target_rot)
			queue_redraw()

	func _draw() -> void:
		var ctr: Vector2 = size * 0.5
		var rad: float = minf(size.x, size.y) * 0.44
		var hole_ring: float = rad * 0.72
		var hole_r: float = rad * 0.14
		var font: Font = ThemeDB.fallback_font

		# Outer bakelite body + brass rim
		draw_circle(ctr, rad + 12.0, Color(0.08, 0.08, 0.09))
		draw_arc(ctr, rad + 10.0, 0.0, TAU, 64, Color(0.72, 0.58, 0.30), 4.0, true)
		# Fixed cream number plate underneath the spinning wheel!
		draw_circle(ctr, rad, Color(0.88, 0.83, 0.70))
		for i in range(10):
			var a: float = _rest_angles[i]
			var hp: Vector2 = ctr + Vector2(cos(a), sin(a)) * hole_ring
			draw_string(font, hp + Vector2(-9, 9), DIGITS[i], HORIZONTAL_ALIGNMENT_CENTER, 22, 26, Color(0.10, 0.09, 0.08))

		# Rotating translucent dark brass finger-wheel overlay
		draw_circle(ctr, rad * 0.94, Color(0.14, 0.14, 0.16, 0.78))
		for i in range(10):
			var a: float = _rest_angles[i] + wheel_rot
			var hp: Vector2 = ctr + Vector2(cos(a), sin(a)) * hole_ring
			var is_act: bool = (i == _active_digit_idx)
			draw_circle(hp, hole_r, Color(0.95, 0.86, 0.58, 0.40) if is_act else Color(0.92, 0.88, 0.78, 0.18))
			draw_arc(hp, hole_r, 0.0, TAU, 28, Color(0.88, 0.72, 0.36) if is_act else Color(0.76, 0.66, 0.44), 3.0, true)

		# Center vintage label medallion
		draw_circle(ctr, rad * 0.36, Color(0.90, 0.85, 0.72))
		draw_arc(ctr, rad * 0.36, 0.0, TAU, 40, Color(0.65, 0.52, 0.28), 3.0, true)
		draw_string(font, ctr + Vector2(-46, 7), "PARADOX", HORIZONTAL_ALIGNMENT_CENTER, 92, 18, Color(0.14, 0.12, 0.10))

		# Gleaming Brass Finger-Stop at 4 o'clock!
		var sp0: Vector2 = ctr + Vector2(cos(_stop_angle), sin(_stop_angle)) * (rad * 0.46)
		var sp1: Vector2 = ctr + Vector2(cos(_stop_angle), sin(_stop_angle)) * (rad + 10.0)
		draw_line(sp0, sp1, Color(0.92, 0.76, 0.34), 10.0, true)
		draw_circle(sp0, 7.0, Color(0.96, 0.84, 0.46))


# ==============================================================================
# OVERLAY SHELL & PUZZLE BUILDERS
# ==============================================================================
func _ready() -> void:
	set_anchors_preset(Control.PRESET_FULL_RECT)
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	visible = false

	_backdrop = ColorRect.new()
	_backdrop.set_anchors_preset(Control.PRESET_FULL_RECT)
	_backdrop.color = Color(0.02, 0.03, 0.035, 0.80)
	_backdrop.mouse_filter = Control.MOUSE_FILTER_STOP
	add_child(_backdrop)

	var center := CenterContainer.new()
	center.set_anchors_preset(Control.PRESET_FULL_RECT)
	add_child(center)

	_panel = PanelContainer.new()
	_panel.custom_minimum_size = Vector2(820, 600)
	var style := StyleBoxFlat.new()
	style.bg_color = Color(0.10, 0.12, 0.115, 0.98)
	style.border_color = Color(0.70, 0.58, 0.34, 1.0)
	style.set_border_width_all(4)
	style.set_corner_radius_all(12)
	style.set_content_margin_all(22)
	_panel.add_theme_stylebox_override("panel", style)
	center.add_child(_panel)

	var root_v := VBoxContainer.new()
	root_v.add_theme_constant_override("separation", 12)
	_panel.add_child(root_v)

	var hdr := HBoxContainer.new()
	root_v.add_child(hdr)

	_title_lbl = Label.new()
	_title_lbl.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_title_lbl.add_theme_font_size_override("font_size", 26)
	_title_lbl.add_theme_color_override("font_color", Color(0.94, 0.86, 0.68))
	hdr.add_child(_title_lbl)

	var close_btn := _make_btn("✕ KAPAT", Color(0.46, 0.18, 0.18), Vector2(130, 48))
	close_btn.pressed.connect(close_puzzle)
	hdr.add_child(close_btn)

	_body_box = VBoxContainer.new()
	_body_box.size_flags_vertical = Control.SIZE_EXPAND_FILL
	_body_box.add_theme_constant_override("separation", 10)
	root_v.add_child(_body_box)


func open_puzzle(puzzle_id: String) -> void:
	_active_id = puzzle_id
	visible = true
	mouse_filter = Control.MOUSE_FILTER_STOP
	_panel.position = Vector2.ZERO
	_clear_body()

	match puzzle_id:
		"photo_puzzle":
			_build_photo_jigsaw()
		"typewriter":
			_build_typewriter()
		"vintage_tv":
			_build_vintage_tv()
		"rotary_phone":
			_build_rotary_phone()
		"wall_safe":
			_build_wall_safe_digital()
		"grandfather_clock":
			_build_grandfather_clock_analog()
		"mirror_altar":
			_build_mirror_altar()
		_:
			close_puzzle()


func close_puzzle() -> void:
	var closed_id: String = _active_id
	visible = false
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	_active_id = ""
	puzzle_closed.emit(closed_id)


func _clear_body() -> void:
	for c in _body_box.get_children():
		c.queue_free()


func _make_btn(txt: String, bg: Color, min_sz: Vector2 = Vector2(96, 54)) -> Button:
	var b := Button.new()
	b.text = txt
	b.custom_minimum_size = min_sz
	b.add_theme_font_size_override("font_size", 21)
	b.add_theme_color_override("font_color", Color(0.96, 0.94, 0.88))
	var st := StyleBoxFlat.new()
	st.bg_color = bg
	st.border_color = Color(0.72, 0.62, 0.42, 0.85)
	st.set_border_width_all(2)
	st.set_corner_radius_all(8)
	b.add_theme_stylebox_override("normal", st)
	var sth := st.duplicate()
	sth.bg_color = bg.lightened(0.16)
	b.add_theme_stylebox_override("hover", sth)
	b.add_theme_stylebox_override("pressed", sth)
	return b


# ------------------------------------------------------------------------------
# 1. REAL DRAG-AND-DROP PHOTO JIGSAW
# ------------------------------------------------------------------------------
func _build_photo_jigsaw() -> void:
	_title_lbl.text = "PARÇALANMIŞ FOTOĞRAF — SÜRÜKLE & BIRAK"
	var info := Label.new()
	info.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	info.add_theme_font_size_override("font_size", 19)
	info.add_theme_color_override("font_color", Color(0.84, 0.86, 0.80))
	if GameState.get_flag("photo_solved"):
		info.text = "✔ Fotoğraf tamamlandı! Sağ alt köşede '04:25' yazıyor."
	else:
		info.text = "Fotoğraf parçalarını parmağınla sürükleyip doğru yere bırakarak resmi tamamla."
	_body_box.add_child(info)

	var ctr := CenterContainer.new()
	_body_box.add_child(ctr)
	var jig := PhotoJigsawControl.new()
	jig.order = _photo_order.duplicate()
	jig.is_solved = bool(GameState.get_flag("photo_solved"))
	if jig.is_solved:
		jig.order = [0, 1, 2, 3, 4, 5, 6, 7, 8]
	jig.order_changed.connect(func(new_ord: Array[int]): _photo_order = new_ord.duplicate())
	jig.solved_now.connect(func():
		GameState.set_flag("photo_solved", true)
		SoundManager.play_sfx("puzzle_solved")
		GameState.say("Fotoğraf tamamlandı! Gölün köşesinde '04:25' saati görünüyor!", 5.2)
		open_puzzle("photo_puzzle")
	)
	ctr.add_child(jig)


# ------------------------------------------------------------------------------
# 2. VINTAGE TYPEWRITER
# ------------------------------------------------------------------------------
func _build_typewriter() -> void:
	_title_lbl.text = "ESKİ DAKTİLO — VAKA 23"
	var paper := PanelContainer.new()
	var pst := StyleBoxFlat.new()
	pst.bg_color = Color(0.90, 0.86, 0.76)
	pst.set_corner_radius_all(6)
	pst.set_content_margin_all(16)
	paper.add_theme_stylebox_override("panel", pst)
	_body_box.add_child(paper)

	var plbl := Label.new()
	plbl.add_theme_font_size_override("font_size", 24)
	plbl.add_theme_color_override("font_color", Color(0.12, 0.11, 0.10))
	if GameState.get_flag("typewriter_solved"):
		plbl.text = "VAKA 23: THE WOMAN\n\n>> KASA ŞİFRESİ ÇÖZÜLDÜ:  6 - 2 - 4  <<\n(Batı duvarındaki Göl Tablosunun arkasında)"
	else:
		plbl.text = "DOSYA İPUCU: 'THE WOMAN' yaz ve ENTER'a bas.\n> %s_" % _typed_text
	paper.add_child(plbl)
	if GameState.get_flag("typewriter_solved"):
		return

	for row_s in ["QWERTYUIOP", "ASDFGHJKL", "ZXCVBNM"]:
		var hb := HBoxContainer.new()
		hb.alignment = BoxContainer.ALIGNMENT_CENTER
		hb.add_theme_constant_override("separation", 6)
		_body_box.add_child(hb)
		for ch in row_s:
			var b := _make_btn(ch, Color(0.20, 0.20, 0.22), Vector2(62, 54))
			b.pressed.connect(func():
				SoundManager.play_sfx("typewriter_key")
				if _typed_text.length() < 14:
					_typed_text += ch
				open_puzzle("typewriter")
			)
			hb.add_child(b)

	var ctrl := HBoxContainer.new()
	ctrl.alignment = BoxContainer.ALIGNMENT_CENTER
	ctrl.add_theme_constant_override("separation", 12)
	_body_box.add_child(ctrl)
	var sp := _make_btn("BOŞLUK", Color(0.24, 0.24, 0.26), Vector2(180, 54))
	sp.pressed.connect(func():
		SoundManager.play_sfx("typewriter_key")
		if _typed_text.length() < 14:
			_typed_text += " "
		open_puzzle("typewriter")
	)
	var bs := _make_btn("⌫ SİL", Color(0.38, 0.22, 0.20), Vector2(130, 54))
	bs.pressed.connect(func():
		SoundManager.play_sfx("typewriter_key")
		if _typed_text.length() > 0:
			_typed_text = _typed_text.substr(0, _typed_text.length() - 1)
		open_puzzle("typewriter")
	)
	var ent := _make_btn("↵ ENTER", Color(0.20, 0.44, 0.30), Vector2(170, 54))
	ent.pressed.connect(func():
		var clean := _typed_text.strip_edges().to_upper().replace(" ", "")
		if clean == "THEWOMAN" or clean == "PARADOX" or clean == "WOMAN":
			GameState.set_flag("typewriter_solved", true)
			SoundManager.play_sfx("puzzle_solved")
			GameState.say("Kağıtta gizli bir kod belirdi: Kasa Şifresi 6 - 2 - 4!", 5.0)
		else:
			SoundManager.play_sfx("switch_click")
			GameState.say("Yanlış kelime... Dosyada 'THE WOMAN' yazıyordu.", 3.5)
			_typed_text = ""
		open_puzzle("typewriter")
	)
	ctrl.add_child(sp); ctrl.add_child(bs); ctrl.add_child(ent)


# ------------------------------------------------------------------------------
# 3. 6-CHANNEL CRT TELEVISION
# ------------------------------------------------------------------------------
func _build_vintage_tv() -> void:
	var ch: int = int(GameState.get_flag("tv_channel", 1))
	_title_lbl.text = "ESKİ TELEVİZYON — KANAL %d" % ch
	var screens := {
		1: ["KARINCALANMA\n\nFrekans aranıyor...\nDiğer kanalları dene.", Color(0.16, 0.22, 0.24)],
		2: ["RUSTY LAKE — 1972\n\n'Geçmiş asla ölmez...\nHatta geçmiş bile değildir.'", Color(0.10, 0.24, 0.32)],
		3: ["BAY KARGA (MR. CROW)\n\n'Dedektif Vandermeer...\nAynaya yaklaş. 3 Anı Küpünü bul.'", Color(0.12, 0.14, 0.16)],
		4: ["ZİHİN KAVANOZLARI\n\n[1] BEYİN  •  [2] GÖZ  •  [3] MİNİ KÜP\nKitaplıktaki 3 cam kavanozu doldur.", Color(0.14, 0.30, 0.24)],
		5: ["PARADOX HATTI\n\nÇevirmeli telefonu çevir:  3 - 4 - 9 - 2", Color(0.30, 0.24, 0.12)],
		6: ["BOZULMUŞ RUH\n\n'SAAT 04:25'TE GELİYORUM...'", Color(0.34, 0.08, 0.10)],
	}
	var sc: Array = screens[clampi(ch, 1, 6)]
	var crt := PanelContainer.new()
	crt.custom_minimum_size = Vector2(680, 290)
	var st := StyleBoxFlat.new()
	st.bg_color = sc[1]
	st.border_color = Color(0.42, 0.46, 0.44)
	st.set_border_width_all(6)
	st.set_corner_radius_all(22)
	st.set_content_margin_all(24)
	crt.add_theme_stylebox_override("panel", st)
	_body_box.add_child(crt)

	var lbl := Label.new()
	lbl.text = sc[0]
	lbl.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	lbl.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	lbl.add_theme_font_size_override("font_size", 26)
	lbl.add_theme_color_override("font_color", Color(0.92, 0.96, 0.92))
	crt.add_child(lbl)

	var knob_row := HBoxContainer.new()
	knob_row.alignment = BoxContainer.ALIGNMENT_CENTER
	knob_row.add_theme_constant_override("separation", 12)
	_body_box.add_child(knob_row)
	for i in range(1, 7):
		var b := _make_btn("CH %d" % i, Color(0.50, 0.40, 0.20) if i == ch else Color(0.22, 0.24, 0.24), Vector2(102, 60))
		b.pressed.connect(func():
			SoundManager.play_sfx("switch_click")
			if i == 6:
				SoundManager.play_sfx("corrupted_stinger")
			GameState.set_flag("tv_channel", i)
			open_puzzle("vintage_tv")
		)
		knob_row.add_child(b)


# ------------------------------------------------------------------------------
# 4. REAL CIRCULAR SPINNING ROTARY PHONE DIAL (NO NUMBER BUTTONS!)
# ------------------------------------------------------------------------------
var _phone_dialed: String = ""
func _build_rotary_phone() -> void:
	_title_lbl.text = "ÇEVİRMELİ TELEFON — PARMAĞINLA ÇEVİR"
	var disp := Label.new()
	disp.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	disp.add_theme_font_size_override("font_size", 23)
	disp.add_theme_color_override("font_color", Color(0.95, 0.86, 0.58))
	if GameState.get_flag("phone_called"):
		disp.text = "HAT AÇIK — BAY KARGA:\n'Saat 04:25'te açılacak. Üç Anı Küpünü Aynaya getir.'"
		_body_box.add_child(disp)
		return
	disp.text = "Bir rakam deliğinden tutup SAAT YÖNÜNDE pirinç durdurucuya kadar çevir!   [ %s ]" % (_phone_dialed if _phone_dialed != "" else "_ _ _ _")
	_body_box.add_child(disp)

	var ctr := CenterContainer.new()
	_body_box.add_child(ctr)
	var dial := RotaryDialControl.new()
	dial.digit_dialed.connect(func(d: String):
		_phone_dialed += d
		if _phone_dialed.length() >= 4:
			if _phone_dialed == "3492":
				GameState.set_flag("phone_called", true)
				SoundManager.play_sfx("puzzle_solved")
				GameState.say("Bay Karga: 'Merhaba Dedektif... Duvar saatini 04:25'e çevir!'", 5.4)
			else:
				SoundManager.play_sfx("corrupted_stinger", 0.05)
				GameState.say("Hat meşgul (%s)... Küllükteki 3-4-9-2 numarasını çevir!" % _phone_dialed, 3.6)
				_phone_dialed = ""
		open_puzzle("rotary_phone")
	)
	ctr.add_child(dial)


# ------------------------------------------------------------------------------
# 5. DIGITAL KEYPAD WALL SAFE + WRONG-CODE RED FLASH & SHAKE ANIMATION!
# ------------------------------------------------------------------------------
func _build_wall_safe_digital() -> void:
	_title_lbl.text = "DİJİTAL DUVAR KASASI"
	if GameState.get_flag("safe_solved"):
		var ok := Label.new()
		ok.text = "✔ KASA AÇILDI (6-2-4)!\nGöz Küresi ve Beyaz Anı Küpü çantana eklendi."
		ok.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		ok.add_theme_font_size_override("font_size", 26)
		ok.add_theme_color_override("font_color", Color(0.54, 0.94, 0.64))
		_body_box.add_child(ok)
		return

	# Glowing Digital LCD/LED Screen!
	_safe_led_panel = PanelContainer.new()
	_safe_led_panel.custom_minimum_size = Vector2(440, 82)
	_safe_led_panel.size_flags_horizontal = Control.SIZE_SHRINK_CENTER
	var lst := StyleBoxFlat.new()
	lst.bg_color = Color(0.05, 0.12, 0.08)
	lst.border_color = Color(0.32, 0.62, 0.44)
	lst.set_border_width_all(4)
	lst.set_corner_radius_all(8)
	_safe_led_panel.add_theme_stylebox_override("panel", lst)
	_body_box.add_child(_safe_led_panel)

	_safe_led_lbl = Label.new()
	var padded := _safe_input
	while padded.length() < 3:
		padded += "_"
	_safe_led_lbl.text = "  %s   %s   %s  " % [padded[0], padded[1], padded[2]]
	_safe_led_lbl.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_safe_led_lbl.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	_safe_led_lbl.add_theme_font_size_override("font_size", 46)
	_safe_led_lbl.add_theme_color_override("font_color", Color(0.45, 0.98, 0.62))
	_safe_led_panel.add_child(_safe_led_lbl)

	var ctr := CenterContainer.new()
	_body_box.add_child(ctr)
	var grid := GridContainer.new()
	grid.columns = 3
	grid.add_theme_constant_override("h_separation", 12)
	grid.add_theme_constant_override("v_separation", 12)
	ctr.add_child(grid)

	var keys := ["1", "2", "3", "4", "5", "6", "7", "8", "9", "SİL", "0", "GİR"]
	for k in keys:
		var col := Color(0.22, 0.24, 0.25)
		if k == "SİL":
			col = Color(0.42, 0.18, 0.18)
		elif k == "GİR":
			col = Color(0.18, 0.42, 0.28)
		var b := _make_btn(k, col, Vector2(132, 68))
		b.pressed.connect(_on_safe_key.bind(k))
		grid.add_child(b)


func _on_safe_key(k: String) -> void:
	if _safe_locked_anim:
		return
	if k == "SİL":
		SoundManager.play_sfx("switch_click")
		_safe_input = ""
		open_puzzle("wall_safe")
		return
	if k == "GİR":
		if _safe_input == "624":
			_safe_locked_anim = true
			SoundManager.play_sfx("door_unlock")
			if _safe_led_lbl:
				_safe_led_lbl.text = "  A Ç I K  "
				_safe_led_lbl.add_theme_color_override("font_color", Color(0.35, 1.0, 0.55))
			var tw := create_tween()
			tw.tween_interval(0.55)
			tw.tween_callback(func():
				_safe_locked_anim = false
				GameState.set_flag("safe_solved", true)
				GameState.add_item("specimen_eyeball")
				GameState.add_item("cube_white")
				GameState.say("Kasa açıldı! Göz Küresi ve Beyaz Anı Küpü envantere eklendi!", 5.0)
				open_puzzle("wall_safe")
			)
		else:
			# WRONG CODE ANIMATION: Crimson LED flash + violent damped horizontal panel shake!
			_safe_locked_anim = true
			SoundManager.play_sfx("corrupted_stinger", 0.08)
			if _safe_led_lbl:
				_safe_led_lbl.text = "  H A T A  "
				_safe_led_lbl.add_theme_color_override("font_color", Color(1.0, 0.22, 0.22))
			if _safe_led_panel:
				var st_err := StyleBoxFlat.new()
				st_err.bg_color = Color(0.24, 0.04, 0.04)
				st_err.border_color = Color(1.0, 0.20, 0.20)
				st_err.set_border_width_all(4)
				st_err.set_corner_radius_all(8)
				_safe_led_panel.add_theme_stylebox_override("panel", st_err)
			var orig_x: float = _panel.position.x
			var tw := create_tween()
			for dx in [22.0, -22.0, 16.0, -16.0, 9.0, -9.0, 0.0]:
				tw.tween_property(_panel, "position:x", orig_x + dx, 0.055)
			tw.tween_interval(0.22)
			tw.tween_callback(func():
				_safe_locked_anim = false
				_safe_input = ""
				GameState.say("Hatalı şifre! Daktilodan çıkan 3 haneli kodu dene.", 3.2)
				open_puzzle("wall_safe")
			)
		return

	SoundManager.play_sfx("safe_click")
	if _safe_input.length() < 3:
		_safe_input += k
	open_puzzle("wall_safe")


# ------------------------------------------------------------------------------
# 6. ANALOG DRAG-THE-HANDS GRANDFATHER CLOCK (ZERO BUTTONS!)
# ------------------------------------------------------------------------------
func _build_grandfather_clock_analog() -> void:
	_title_lbl.text = "BÜYÜK DUVAR SAATİ — AKREP VE YELKOVANI ÇEVİR"
	var info := Label.new()
	info.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	info.add_theme_font_size_override("font_size", 20)
	info.add_theme_color_override("font_color", Color(0.86, 0.88, 0.80))
	if GameState.get_flag("clock_solved"):
		info.text = "✔ SAAT 04:25'TE ÇALDI! Mini Kara Küp ve Kara Anı Küpü alındı."
		_body_box.add_child(info)
		return
	info.text = "Akrep veya yelkovanı parmağınla tutup döndürerek saati 04:25'e getir."
	_body_box.add_child(info)

	var ctr := CenterContainer.new()
	_body_box.add_child(ctr)
	var clk := AnalogClockControl.new()
	clk.clock_target_reached.connect(func():
		GameState.set_flag("clock_solved", true)
		SoundManager.play_sfx("clock_chime")
		GameState.add_item("specimen_mini_cube")
		GameState.add_item("cube_black")
		GameState.say("Saat 04:25! Bozulmuş Ruh belirdi! Mini Kara Küp ve Kara Anı Küpü düştü!", 5.5)
		close_puzzle()
		clock_solved_scare_trigger.emit()
	)
	ctr.add_child(clk)


# ------------------------------------------------------------------------------
# 7. MIRROR MIND CUBE ALTAR (REAL 3D MODEL ICONS — ZERO EMOJIS!)
# ------------------------------------------------------------------------------
func _build_mirror_altar() -> void:
	_title_lbl.text = "AYNA — ZİHİN KÜPLERİ RİTÜELİ"
	var desc := Label.new()
	desc.text = "Aynada Dale Vandermeer'in yansımasına bakıyorsun.\nÜç Anı Küpünü (Beyaz, Kara, Mavi) yuvalarına yerleştir."
	desc.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	desc.add_theme_font_size_override("font_size", 21)
	_body_box.add_child(desc)

	var row := HBoxContainer.new()
	row.alignment = BoxContainer.ALIGNMENT_CENTER
	row.add_theme_constant_override("separation", 24)
	_body_box.add_child(row)

	var specs := [
		["cube_white", "mirror_white_placed", "BEYAZ KÜP", "res://assets/icons/cube_white.png"],
		["cube_black", "mirror_black_placed", "KARA KÜP",  "res://assets/icons/cube_black.png"],
		["cube_blue",  "mirror_blue_placed",  "MAVİ KÜP",  "res://assets/icons/cube_blue.png"],
	]
	for s in specs:
		var iid: String = s[0]
		var flg: String = s[1]
		var title: String = s[2]
		var ipath: String = s[3]
		var placed: bool = bool(GameState.get_flag(flg))
		var has_it: bool = GameState.has_item(iid)

		var card := VBoxContainer.new()
		card.alignment = BoxContainer.ALIGNMENT_CENTER
		card.add_theme_constant_override("separation", 8)
		row.add_child(card)

		var tex_rect := TextureRect.new()
		tex_rect.custom_minimum_size = Vector2(128, 128)
		tex_rect.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
		tex_rect.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
		if ResourceLoader.exists(ipath):
			tex_rect.texture = load(ipath)
		tex_rect.modulate = Color(1, 1, 1, 1.0) if (placed or has_it) else Color(0.35, 0.35, 0.35, 0.5)
		card.add_child(tex_rect)

		var btn_txt := "✔ YERLEŞTİ" if placed else ("YERLEŞTİR" if has_it else "BULUNMADI")
		var b := _make_btn(title + "\n" + btn_txt, Color(0.20, 0.42, 0.30) if has_it else Color(0.16, 0.17, 0.17), Vector2(205, 76))
		b.disabled = placed or (not has_it)
		b.pressed.connect(func():
			GameState.consume_item(iid)
			GameState.set_flag(flg, true)
			SoundManager.play_sfx("puzzle_solved")
			if GameState.get_cubes_placed_count() >= 3:
				GameState.set_flag("crow_appeared", true)
				SoundManager.play_sfx("corrupted_stinger")
				GameState.say("Aynanın arkasından Bay Karga odaya geldi! Ona dokun ve Çıkış Anahtarını al!", 6.0)
				close_puzzle()
			else:
				GameState.say("%s zihin yuvasına yerleşti (%d/3)." % [title, GameState.get_cubes_placed_count()], 3.5)
				open_puzzle("mirror_altar")
		)
		card.add_child(b)

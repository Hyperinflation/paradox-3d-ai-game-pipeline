extends Node3D
class_name CameraRig

## Authentic Cube Escape 4-Wall Camera + Touch Swipe/Tap + Smooth Tap-to-Zoom
## Tuned specifically for Samsung Galaxy S24 FE (19.5:9 landscape touch screen).

signal wall_changed(wall_idx: int, wall_name: String)
signal zoom_state_changed(is_zoomed: bool, focus_label: String)
signal hotspot_tapped(hotspot_id: String)

const WALL_NAMES: Array[String] = [
	"KUZEY — Kapı & Ayna",
	"DOĞU — Dedektif Masası",
	"GÜNEY — TV & Kitaplık",
	"BATI — Saat & Göl Tablosu",
]

# Camera standing position + yaw (deg) for each of the 4 walls inside the 5x5m room
const WALL_VIEWS: Array[Dictionary] = [
	{"pos": Vector3(0.0, 1.46,  0.85), "target": Vector3(0.0, 1.30, -2.40)}, # 0: North (-Z)
	{"pos": Vector3(-0.85, 1.46, 0.0), "target": Vector3(2.40, 1.24,  0.0)}, # 1: East (+X)
	{"pos": Vector3(0.0, 1.46, -0.85), "target": Vector3(0.0, 1.22,  2.40)}, # 2: South (+Z)
	{"pos": Vector3(0.85, 1.46,  0.0), "target": Vector3(-2.40, 1.32, 0.0)}, # 3: West (-X)
]

var camera: Camera3D
var current_wall: int = 0
var is_zoomed: bool = false
var active_hotspot_id: String = ""
var input_locked: bool = false

var _tween: Tween
var _touch_start: Vector2 = Vector2.ZERO
var _touch_active: bool = false
var _idle_time: float = 0.0
var _base_cam_pos: Vector3 = Vector3.ZERO


func _ready() -> void:
	camera = Camera3D.new()
	camera.name = "MainCamera3D"
	camera.fov = 56.0
	camera.near = 0.06
	camera.far = 40.0
	add_child(camera)
	camera.current = true
	snap_to_wall(0)


func _process(delta: float) -> void:
	_idle_time += delta
	# Subtle atmospheric noir handheld breathing when not tweening
	if _tween == null or not _tween.is_running():
		var sway := Vector3(
			sin(_idle_time * 0.75) * 0.008,
			cos(_idle_time * 1.10) * 0.006,
			0.0
		)
		camera.position = _base_cam_pos + sway


func snap_to_wall(wall_idx: int) -> void:
	current_wall = posmod(wall_idx, 4)
	is_zoomed = false
	active_hotspot_id = ""
	var v: Dictionary = WALL_VIEWS[current_wall]
	_base_cam_pos = v["pos"]
	camera.position = _base_cam_pos
	camera.look_at(v["target"], Vector3.UP)
	wall_changed.emit(current_wall, WALL_NAMES[current_wall])
	zoom_state_changed.emit(false, "")


func turn_wall(delta_wall: int) -> void:
	if input_locked:
		return
	if is_zoomed:
		zoom_out()
		return
	current_wall = posmod(current_wall + delta_wall, 4)
	var v: Dictionary = WALL_VIEWS[current_wall]
	_glide_to(v["pos"], v["target"], 0.42)
	wall_changed.emit(current_wall, WALL_NAMES[current_wall])


func zoom_to(hotspot_id: String, cam_pos: Vector3, target: Vector3, label: String) -> void:
	if input_locked:
		return
	is_zoomed = true
	active_hotspot_id = hotspot_id
	_glide_to(cam_pos, target, 0.45)
	zoom_state_changed.emit(true, label)


func zoom_out() -> void:
	if not is_zoomed:
		return
	is_zoomed = false
	active_hotspot_id = ""
	var v: Dictionary = WALL_VIEWS[current_wall]
	_glide_to(v["pos"], v["target"], 0.40)
	zoom_state_changed.emit(false, "")


func _glide_to(dest_pos: Vector3, dest_target: Vector3, duration: float) -> void:
	if _tween and _tween.is_running():
		_tween.kill()
	_base_cam_pos = dest_pos
	var target_xform := Transform3D().looking_at(dest_target - dest_pos, Vector3.UP)
	var dest_quat := target_xform.basis.get_rotation_quaternion()

	_tween = create_tween().set_parallel(true).set_trans(Tween.TRANS_CUBIC).set_ease(Tween.EASE_OUT)
	_tween.tween_property(camera, "position", dest_pos, duration)
	_tween.tween_method(_slerp_cam_rot.bind(camera.quaternion, dest_quat), 0.0, 1.0, duration)


func _slerp_cam_rot(t: float, q_from: Quaternion, q_to: Quaternion) -> void:
	camera.quaternion = q_from.slerp(q_to, t)


func _unhandled_input(event: InputEvent) -> void:
	if input_locked:
		return

	# Keyboard shortcuts for fast PC preview too
	if event is InputEventKey and event.pressed:
		if event.keycode == KEY_LEFT or event.keycode == KEY_A:
			turn_wall(-1)
		elif event.keycode == KEY_RIGHT or event.keycode == KEY_D:
			turn_wall(1)
		elif event.keycode == KEY_ESCAPE or event.keycode == KEY_DOWN or event.keycode == KEY_S:
			zoom_out()
		return

	# Unified Touch & Mouse Swipe + Tap Detection (emulate_touch_from_mouse = true)
	if event is InputEventScreenTouch:
		if event.pressed:
			_touch_start = event.position
			_touch_active = true
		elif _touch_active:
			_touch_active = false
			var diff: Vector2 = event.position - _touch_start
			if diff.length() < 28.0:
				_pick_hotspot_at(event.position)
			elif abs(diff.x) > abs(diff.y) and abs(diff.x) > 70.0:
				# Swipe left -> look right (next wall); swipe right -> look left (prev wall)
				turn_wall(1 if diff.x < 0.0 else -1)
			elif diff.y > 85.0 and is_zoomed:
				# Swipe down -> zoom back out!
				zoom_out()


func _pick_hotspot_at(screen_pos: Vector2) -> void:
	var space := get_world_3d().direct_space_state
	var origin := camera.project_ray_origin(screen_pos)
	var end := origin + camera.project_ray_normal(screen_pos) * 12.0
	var query := PhysicsRayQueryParameters3D.create(origin, end, 2)
	query.collide_with_areas = true
	query.collide_with_bodies = false
	var hit := space.intersect_ray(query)
	if hit.is_empty():
		return
	var col = hit["collider"]
	if col and col.has_meta("hotspot_id"):
		var hid: String = str(col.get_meta("hotspot_id"))
		hotspot_tapped.emit(hid)

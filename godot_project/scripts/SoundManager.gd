extends Node

## Lightweight mobile-safe Audio Manager for Paradox 3D (S24 FE)
## Handles seamless dark room ambient loop + tactile puzzle & horror SFX.

var _ambient_player: AudioStreamPlayer
var _sfx_pool: Array[AudioStreamPlayer] = []
var _streams: Dictionary = {}
var _muted: bool = false

const SFX_NAMES: Array[String] = [
	"key_pickup",
	"switch_click",
	"drawer_open",
	"typewriter_key",
	"safe_click",
	"phone_dial",
	"match_strike",
	"clock_chime",
	"door_unlock",
	"puzzle_solved",
	"corrupted_stinger",
]


func _ready() -> void:
	_ambient_player = AudioStreamPlayer.new()
	_ambient_player.volume_db = -10.0
	add_child(_ambient_player)

	for i in range(6):
		var p := AudioStreamPlayer.new()
		p.volume_db = -4.0
		add_child(p)
		_sfx_pool.append(p)

	var amb_path := "res://assets/audio/ambient_room.wav"
	if ResourceLoader.exists(amb_path):
		var amb := load(amb_path)
		if amb is AudioStreamWAV:
			amb.loop_mode = AudioStreamWAV.LOOP_FORWARD
			amb.loop_begin = 0
			amb.loop_end = int(amb.data.size() / 2)
		_ambient_player.stream = amb

	for sname in SFX_NAMES:
		var sp := "res://assets/audio/%s.wav" % sname
		if ResourceLoader.exists(sp):
			_streams[sname] = load(sp)


func start_ambient() -> void:
	if _muted:
		return
	if _ambient_player.stream and not _ambient_player.playing:
		_ambient_player.play()


func set_muted(m: bool) -> void:
	_muted = m
	if _muted:
		_ambient_player.stop()
	else:
		start_ambient()


func is_muted() -> bool:
	return _muted


func play_sfx(sname: String, pitch_jitter: float = 0.04) -> void:
	if _muted or not _streams.has(sname):
		return
	for p in _sfx_pool:
		if not p.playing:
			p.stream = _streams[sname]
			p.pitch_scale = randf_range(1.0 - pitch_jitter, 1.0 + pitch_jitter)
			p.play()
			return
	# Fallback reuse first player
	var first := _sfx_pool[0]
	first.stream = _streams[sname]
	first.pitch_scale = 1.0
	first.play()

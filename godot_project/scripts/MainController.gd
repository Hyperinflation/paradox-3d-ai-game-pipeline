extends Node3D
class_name MainController

## Master gameplay controller for Cube Escape: Paradox 3D (Chapter 1 - The Room)
## Connects ParadoxRoomBuilder, CameraRig, GameHUD, and PuzzleOverlays into
## the full authentic Rusty Lake escape-room puzzle chain.

var room: ParadoxRoomBuilder
var cam_rig: CameraRig
var hud: GameHUD


func _ready() -> void:
	room = ParadoxRoomBuilder.new()
	room.name = "ParadoxRoom"
	add_child(room)
	room.build_room()

	cam_rig = CameraRig.new()
	cam_rig.name = "CameraRig"
	add_child(cam_rig)
	cam_rig.input_locked = true

	hud = GameHUD.new()
	hud.name = "GameHUD"
	add_child(hud)

	# Wire Camera <-> HUD signals
	cam_rig.wall_changed.connect(func(_idx, wname): hud.set_wall_title(wname))
	cam_rig.zoom_state_changed.connect(func(zoomed, lbl):
		if zoomed:
			hud.set_zoom_ui(true, lbl)
		else:
			hud.set_zoom_ui(false, "")
			hud.set_wall_title(CameraRig.WALL_NAMES[cam_rig.current_wall])
	)
	cam_rig.hotspot_tapped.connect(_on_hotspot_tapped)

	hud.turn_left_pressed.connect(func(): cam_rig.turn_wall(-1))
	hud.turn_right_pressed.connect(func(): cam_rig.turn_wall(1))
	hud.back_pressed.connect(func(): cam_rig.zoom_out())
	hud.hint_pressed.connect(func(): GameState.say(GameState.get_next_hint(), 5.5))

	hud.start_game_pressed.connect(_on_start_game)
	hud.replay_game_pressed.connect(_on_replay_game)

	hud.puzzle_overlays.puzzle_closed.connect(func(closed_id: String):
		cam_rig.input_locked = false
		if closed_id == "rotary_phone":
			room.set_phone_handset_lifted(false)
	)
	hud.puzzle_overlays.clock_solved_scare_trigger.connect(func():
		cam_rig.zoom_out()
		room.trigger_corrupted_soul_scare()
	)
	GameState.puzzle_requested.connect(func(pid: String):
		cam_rig.input_locked = true
		if pid == "rotary_phone":
			room.set_phone_handset_lifted(true)
		hud.puzzle_overlays.open_puzzle(pid)
	)
	GameState.chapter_completed.connect(func():
		cam_rig.input_locked = true
		await get_tree().create_timer(1.6).timeout
		hud.show_ending()
	)


func _process(_delta: float) -> void:
	if room and cam_rig and cam_rig.camera:
		room.update_mirror_physics(cam_rig.camera)


func _on_start_game() -> void:
	cam_rig.input_locked = false
	SoundManager.start_ambient()
	GameState.say("Dedektif Dale: 'Neredeyim ben? Kapı kilitli... Önce etrafı incelemeliyim.'", 5.0)


func _on_replay_game() -> void:
	GameState.reset_game()
	cam_rig.snap_to_wall(0)
	cam_rig.input_locked = false
	SoundManager.start_ambient()
	GameState.say("Oda sıfırlandı. Paradox yeniden başlıyor...", 4.0)


func _on_hotspot_tapped(hid: String) -> void:
	if not room.hotspots.has(hid):
		return
	var hs: Dictionary = room.hotspots[hid]
	var sel: String = GameState.selected_item

	# Instant-toggle items don't force zoom-in first
	if hid == "light_switch":
		SoundManager.play_sfx("switch_click")
		var now_on: bool = not bool(GameState.get_flag("ceiling_light_on", true))
		GameState.set_flag("ceiling_light_on", now_on)
		if now_on:
			GameState.say("Tavan lambası açıldı.", 2.4)
		else:
			GameState.say("Oda karardı... Aynanın üstündeki duvarda parlayan bir yazı belirdi!", 4.8)
		return

	if hid == "desk_lamp":
		SoundManager.play_sfx("switch_click")
		GameState.set_flag("desk_lamp_on", not GameState.get_flag("desk_lamp_on", true))
		return

	if hid == "curtained_window":
		SoundManager.play_sfx("drawer_open")
		var opened: bool = not bool(GameState.get_flag("curtains_open", false))
		GameState.set_flag("curtains_open", opened)
		GameState.say("Perdeler açıldı. Rusty Lake'in soğuk ay ışığı odaya doluyor..." if opened else "Perdeler kapandı.", 3.6)
		return

	# First tap zooms into the object cleanly (authentic Cube Escape feel!), unless already zoomed on it!
	if not cam_rig.is_zoomed or cam_rig.active_hotspot_id != hid:
		cam_rig.zoom_to(hid, hs["zoom_pos"], hs["zoom_target"], hs["label"])
		# For simple pickup/toggle props, also perform immediate feedback on tap!
		if hid in ["coat_rack", "filing_cabinet", "antique_globe", "lake_painting", "mr_crow_actor", "exit_door"]:
			_interact_hotspot(hid, sel)
		else:
			_hint_on_zoom(hid)
		return

	# Already zoomed in -> interact / open puzzle!
	_interact_hotspot(hid, sel)


func _hint_on_zoom(hid: String) -> void:
	match hid:
		"wall_mirror":
			if not GameState.get_flag("mirror_intro_seen"):
				GameState.set_flag("mirror_intro_seen", true)
				GameState.say("Aynada Dale Vandermeer sana bakıyor... Zihin Küplerini yerleştirmek için tekrar dokun.", 4.5)
			else:
				GameState.say("Zihin Küpleri ritüelini açmak için aynaya tekrar dokun.", 3.0)
		"desk_drawer":
			if not GameState.get_flag("desk_drawer_unlocked"):
				GameState.say("Çekmece kilitli. Pirinç Anahtar ile açılabilir.", 3.2)
		"cigar_ashtray":
			if not GameState.get_flag("cigar_lit"):
				GameState.say("Küllükte yanmamış bir puro duruyor. Rusty Lake Kibritiyle yakabilirsin.", 3.6)
			else:
				GameState.say("Küllüğün dibinde yanmış bir numara görünüyor: 3 - 4 - 9 - 2", 4.5)
		"typewriter":
			if not GameState.get_flag("ribbon_installed"):
				GameState.say("Daktilonun mürekkep şeridi eksik. Şeridi seçip tekrar dokun.", 3.6)
			else:
				GameState.open_puzzle("typewriter")
		"photo_puzzle":
			GameState.open_puzzle("photo_puzzle")
		"vintage_tv":
			GameState.open_puzzle("vintage_tv")
		"rotary_phone":
			GameState.open_puzzle("rotary_phone")
		"wall_safe":
			if GameState.get_flag("painting_open"):
				GameState.open_puzzle("wall_safe")
			else:
				GameState.say("Önce Göl Tablosunu kenara açmalısın.", 2.8)
		"grandfather_clock":
			GameState.open_puzzle("grandfather_clock")
		"tv_cabinet":
			if not GameState.get_flag("tv_cabinet_open"):
				GameState.say("TV sehpası 4 vida ile kapalı. Tornavida seçip tekrar dokun.", 3.6)
		"specimen_jars":
			GameState.say("Üç cam kavanoz: Beyin, Göz ve Mini Küp. Örnek seçip kavanozlara dokun.", 4.0)
		"slide_projector":
			if not GameState.get_flag("tape_played"):
				GameState.say("Slayt projektörü boş. Paradox Kasetini seçip tekrar dokun.", 3.6)


func _interact_hotspot(hid: String, sel: String) -> void:
	match hid:
		"coat_rack":
			if not GameState.get_flag("coat_searched"):
				GameState.set_flag("coat_searched", true)
				GameState.add_item("key_small_brass")
				GameState.add_item("matchbox")
				GameState.say("Paltonun cebinden Pirinç Anahtar ve Rusty Lake Kibriti çıktı!", 4.5)
			else:
				GameState.say("Paltonun ceplerinde başka bir şey yok.", 2.5)

		"desk_drawer":
			if not GameState.get_flag("desk_drawer_unlocked"):
				if sel == "key_small_brass":
					GameState.consume_item("key_small_brass")
					GameState.set_flag("desk_drawer_unlocked", true)
					SoundManager.play_sfx("drawer_open")
					GameState.say("Çekmece açıldı! İçinde Tornavida ve Daktilo Şeridi görünüyor — almak için tekrar dokun!", 4.5)
				else:
					SoundManager.play_sfx("switch_click")
					GameState.say("Çekmece kilitli. Çantadan Pirinç Anahtarı seçip dokun.", 3.2)
			elif not GameState.get_flag("desk_items_taken"):
				GameState.set_flag("desk_items_taken", true)
				GameState.add_item("screwdriver")
				GameState.add_item("typewriter_ribbon")
				GameState.say("Tornavida ve Daktilo Şeridi çantana eklendi! Dosyada 'THE WOMAN' yazıyor.", 5.0)
			else:
				GameState.say("Çekmece boş. Dosyada sadece 'THE WOMAN' yazıyordu.", 3.2)

		"cigar_ashtray":
			if GameState.get_flag("cigar_lit"):
				GameState.say("Puro tütüyor... Küllüğün dibindeki numara: 3 - 4 - 9 - 2", 4.5)
			elif sel == "matchbox":
				GameState.consume_item("matchbox")
				GameState.set_flag("cigar_lit", true)
				SoundManager.play_sfx("match_strike")
				GameState.say("Puro yandı! Duman yükselirken küllükte bir numara belirdi: 3 - 4 - 9 - 2!", 5.2)
			else:
				GameState.say("Puroyu yakmak için Rusty Lake Kibritini seçip dokun.", 3.2)

		"typewriter":
			if not GameState.get_flag("ribbon_installed"):
				if sel == "typewriter_ribbon":
					GameState.consume_item("typewriter_ribbon")
					GameState.set_flag("ribbon_installed", true)
					SoundManager.play_sfx("drawer_open")
					GameState.say("Daktilo şeridi takıldı! Şimdi yazabilirsin.", 3.2)
					GameState.open_puzzle("typewriter")
				else:
					GameState.say("Önce çantadan Daktilo Şeridini seçip takmalısın.", 3.2)
			else:
				GameState.open_puzzle("typewriter")

		"photo_puzzle":
			GameState.open_puzzle("photo_puzzle")

		"filing_cabinet":
			if not GameState.get_flag("filing_opened"):
				GameState.set_flag("filing_opened", true)
				SoundManager.play_sfx("drawer_open")
				GameState.say("Dosya çekmecesi açıldı! İçinde Paradox Kaseti duruyor — almak için tekrar dokun!", 4.0)
			elif not GameState.get_flag("filing_tape_taken"):
				GameState.set_flag("filing_tape_taken", true)
				GameState.add_item("audio_tape")
				GameState.say("'THE MIND - 1972' Paradox Kaseti çantana eklendi!", 4.2)
			else:
				GameState.say("Dosya dolabında eski Vaka 23 belgeleri var.", 2.8)

		"antique_globe":
			SoundManager.play_sfx("drawer_open")
			room.spin_antique_globe()
			GameState.set_flag("globe_spun", true)
			GameState.say("Küre döndü... Rusty Lake koordinatları işaretli: 'Aynaya bak, 3 küpü bul.'", 4.2)

		"vintage_tv":
			GameState.open_puzzle("vintage_tv")

		"tv_cabinet":
			if not GameState.get_flag("tv_cabinet_open"):
				if sel == "screwdriver":
					GameState.consume_item("screwdriver")
					GameState.set_flag("tv_cabinet_open", true)
					SoundManager.play_sfx("door_unlock")
					GameState.say("Vidalar söküldü ve kapak açıldı! İçeride Beyin Örneği duruyor — almak için tekrar dokun!", 4.5)
				else:
					GameState.say("Kapak vidalı. Çantadan Tornavidayı seçip dokun.", 3.2)
			elif not GameState.get_flag("tv_brain_taken"):
				GameState.set_flag("tv_brain_taken", true)
				GameState.add_item("specimen_brain")
				GameState.say("Beyin Örneği çantana eklendi!", 3.8)
			else:
				GameState.say("TV sehpasının içi boş.", 2.4)

		"rotary_phone":
			GameState.open_puzzle("rotary_phone")

		"specimen_jars":
			if GameState.get_flag("jars_all_solved"):
				GameState.say("Üç kavanoz da tamamlandı. Mavi Anı Küpünü aldın.", 3.2)
				return
			var placed_now := false
			if (sel == "specimen_brain" or (sel == "" and GameState.has_item("specimen_brain"))) and not GameState.get_flag("jar_brain_placed"):
				GameState.consume_item("specimen_brain")
				GameState.set_flag("jar_brain_placed", true)
				SoundManager.play_sfx("key_pickup")
				GameState.say("Beyin Örneği büyük kavanoza yerleştirildi!", 3.2)
				placed_now = true
			elif (sel == "specimen_eyeball" or (sel == "" and GameState.has_item("specimen_eyeball"))) and not GameState.get_flag("jar_eyeball_placed"):
				GameState.consume_item("specimen_eyeball")
				GameState.set_flag("jar_eyeball_placed", true)
				SoundManager.play_sfx("key_pickup")
				GameState.say("Göz Küresi orta kavanoza yerleştirildi!", 3.2)
				placed_now = true
			elif (sel == "specimen_mini_cube" or (sel == "" and GameState.has_item("specimen_mini_cube"))) and not GameState.get_flag("jar_cube_placed"):
				GameState.consume_item("specimen_mini_cube")
				GameState.set_flag("jar_cube_placed", true)
				SoundManager.play_sfx("key_pickup")
				GameState.say("Mini Kara Küp küçük kavanoza yerleştirildi!", 3.2)
				placed_now = true

			if placed_now:
				if GameState.get_flag("jar_brain_placed") and GameState.get_flag("jar_eyeball_placed") and GameState.get_flag("jar_cube_placed"):
					GameState.set_flag("jars_all_solved", true)
					SoundManager.play_sfx("puzzle_solved")
					GameState.add_item("cube_blue")
					GameState.say("Kitaplıktan gizli bir bölme açıldı! Mavi Anı Küpü alındı!", 5.2)
			else:
				GameState.say("Kavanozlara yerleştirmek için Beyin, Göz Küresi ve Mini Kara Küp bulmalısın.", 3.8)

		"lake_painting":
			SoundManager.play_sfx("drawer_open")
			var now_open: bool = not bool(GameState.get_flag("painting_open", false))
			GameState.set_flag("painting_open", now_open)
			if now_open:
				GameState.say("Göl Tablosu menteşesinden açıldı! Arkasında gizli bir duvar kasası var!", 4.2)
			else:
				GameState.say("Göl Tablosu kapandı.", 2.2)

		"wall_safe":
			if GameState.get_flag("painting_open"):
				GameState.open_puzzle("wall_safe")
			else:
				GameState.set_flag("painting_open", true)
				SoundManager.play_sfx("drawer_open")
				GameState.open_puzzle("wall_safe")

		"grandfather_clock":
			GameState.open_puzzle("grandfather_clock")

		"slide_projector":
			if GameState.get_flag("tape_played"):
				GameState.say("Projektör duvara Rusty Lake anısını yansıtıyor: 'Üç küpü Aynaya götür.'", 4.2)
			elif sel == "audio_tape":
				GameState.consume_item("audio_tape")
				GameState.set_flag("tape_played", true)
				SoundManager.play_sfx("puzzle_solved")
				GameState.say("Kaset çalıyor... Duvarda bir Göl yansıması belirdi: 'Üç küpü Aynada birleştir.'", 5.0)
			else:
				GameState.say("Projektörü çalıştırmak için Paradox Kasetini seçip dokun.", 3.2)

		"wall_mirror":
			GameState.open_puzzle("mirror_altar")

		"mr_crow_actor":
			if not GameState.get_flag("crow_appeared"):
				return
			if not GameState.get_flag("crow_key_taken"):
				GameState.set_flag("crow_key_taken", true)
				GameState.add_item("key_exit_ornate")
				SoundManager.play_sfx("puzzle_solved")
				GameState.say("Bay Karga: 'Zihnini açtın Dedektif Vandermeer. Al bu anahtarı ve kapıdan geç.'", 5.8)
			else:
				GameState.say("Bay Karga sessizce seni izliyor... Çıkış Anahtarıyla Kuzey kapısını aç.", 3.6)

		"exit_door":
			if GameState.get_flag("door_unlocked"):
				return
			if sel == "key_exit_ornate":
				GameState.consume_item("key_exit_ornate")
				GameState.set_flag("door_unlocked", true)
				SoundManager.play_sfx("door_unlock")
				GameState.say("Kapı açıldı! Parlak beyaz Rusty Lake ışığı seni çağırıyor...", 4.5)
				GameState.chapter_completed.emit()
			else:
				SoundManager.play_sfx("switch_click")
				GameState.say("Kapı ağır bir kilitle kapalı. Bay Karga'nın Çıkış Anahtarına ihtiyacın var.", 3.8)

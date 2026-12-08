extends Node

## Central state machine for Cube Escape: Paradox 3D (Chapter 1 - The Room)
## Every inventory item now uses its REAL rendered 3D model icon (zero emojis!).

signal inventory_changed
signal selected_item_changed(item_id: String)
signal flag_changed(flag_name: String, value: Variant)
signal subtitle_requested(text: String, duration: float)
signal puzzle_requested(puzzle_id: String)
signal room_visual_refresh
signal chapter_completed

const ITEM_DEFS: Dictionary = {
	"key_small_brass": {
		"name": "Pirinç Anahtar",
		"short": "ANAHTAR",
		"icon_path": "res://assets/icons/key_small_brass.png",
		"desc": "Küçük eski bir çekmece anahtarı."
	},
	"matchbox": {
		"name": "Rusty Lake Kibriti",
		"short": "KİBRİT",
		"icon_path": "res://assets/icons/matchbox.png",
		"desc": "Üzerinde 'Rusty Lake' yazan kibrit kutusu."
	},
	"screwdriver": {
		"name": "Tornavida",
		"short": "TORNAVİDA",
		"icon_path": "res://assets/icons/screwdriver.png",
		"desc": "Ahşap saplı eski bir düz tornavida."
	},
	"typewriter_ribbon": {
		"name": "Daktilo Şeridi",
		"short": "ŞERİT",
		"icon_path": "res://assets/icons/typewriter_ribbon.png",
		"desc": "Siyah mürekkepli eski daktilo şeridi."
	},
	"audio_tape": {
		"name": "Paradox Kaseti",
		"short": "KASET",
		"icon_path": "res://assets/icons/audio_tape.png",
		"desc": "Etiketinde 'THE MIND - 1972' yazıyor."
	},
	"specimen_brain": {
		"name": "Beyin Örneği",
		"short": "BEYİN",
		"icon_path": "res://assets/icons/specimen_brain.png",
		"desc": "Kavanoz için korunmuş bir beyin örneği."
	},
	"specimen_eyeball": {
		"name": "Göz Küresi",
		"short": "GÖZ",
		"icon_path": "res://assets/icons/specimen_eyeball.png",
		"desc": "Cam kavanoz için garip bir göz küresi."
	},
	"specimen_mini_cube": {
		"name": "Mini Kara Küp",
		"short": "MİNİ KÜP",
		"icon_path": "res://assets/icons/specimen_mini_cube.png",
		"desc": "Saatin içinden çıkan küçük karanlık küp."
	},
	"cube_white": {
		"name": "Beyaz Anı Küpü",
		"short": "BEYAZ KÜP",
		"icon_path": "res://assets/icons/cube_white.png",
		"desc": "Aydınlık bir anıyı saklayan beyaz küp."
	},
	"cube_black": {
		"name": "Kara Anı Küpü",
		"short": "KARA KÜP",
		"icon_path": "res://assets/icons/cube_black.png",
		"desc": "Karanlık bir anıyı saklayan kara küp."
	},
	"cube_blue": {
		"name": "Mavi Anı Küpü",
		"short": "MAVİ KÜP",
		"icon_path": "res://assets/icons/cube_blue.png",
		"desc": "Gölün derinliklerinden gelen mavi küp."
	},
	"key_exit_ornate": {
		"name": "Çıkış Anahtarı",
		"short": "ÇIKIŞ",
		"icon_path": "res://assets/icons/key_exit_ornate.png",
		"desc": "Bay Karga'nın verdiği süslü oda çıkış anahtarı."
	},
}

var inventory: Array[String] = []
var selected_item: String = ""

var flags: Dictionary = {
	"ceiling_light_on": true,
	"desk_lamp_on": true,
	"curtains_open": false,
	"coat_searched": false,
	"desk_drawer_unlocked": false,
	"desk_items_taken": false,
	"cigar_lit": false,
	"ribbon_installed": false,
	"typewriter_solved": false,
	"filing_opened": false,
	"filing_tape_taken": false,
	"globe_spun": false,
	"photo_solved": false,
	"tv_channel": 1,
	"tv_cabinet_open": false,
	"tv_brain_taken": false,
	"phone_called": false,
	"painting_open": false,
	"safe_solved": false,
	"clock_solved": false,
	"tape_played": false,
	"jar_brain_placed": false,
	"jar_eyeball_placed": false,
	"jar_cube_placed": false,
	"jars_all_solved": false,
	"mirror_white_placed": false,
	"mirror_black_placed": false,
	"mirror_blue_placed": false,
	"crow_appeared": false,
	"crow_key_taken": false,
	"door_unlocked": false,
	"mirror_intro_seen": false,
}


func reset_game() -> void:
	inventory.clear()
	selected_item = ""
	for k in flags.keys():
		if k == "ceiling_light_on" or k == "desk_lamp_on":
			flags[k] = true
		elif k == "tv_channel":
			flags[k] = 1
		else:
			flags[k] = false
	inventory_changed.emit()
	selected_item_changed.emit("")
	room_visual_refresh.emit()


func get_flag(key: String, default_val: Variant = false) -> Variant:
	return flags.get(key, default_val)


func set_flag(key: String, val: Variant) -> void:
	flags[key] = val
	flag_changed.emit(key, val)
	room_visual_refresh.emit()


func has_item(item_id: String) -> bool:
	return item_id in inventory


func add_item(item_id: String) -> void:
	if item_id in inventory:
		return
	inventory.append(item_id)
	SoundManager.play_sfx("key_pickup")
	inventory_changed.emit()


func consume_item(item_id: String) -> void:
	if item_id in inventory:
		inventory.erase(item_id)
	if selected_item == item_id:
		selected_item = ""
		selected_item_changed.emit("")
	inventory_changed.emit()


func select_item(item_id: String) -> void:
	if selected_item == item_id:
		selected_item = ""
	else:
		selected_item = item_id
	selected_item_changed.emit(selected_item)


func say(text: String, duration: float = 4.2) -> void:
	subtitle_requested.emit(text, duration)


func open_puzzle(puzzle_id: String) -> void:
	puzzle_requested.emit(puzzle_id)


func get_cubes_placed_count() -> int:
	var c: int = 0
	if get_flag("mirror_white_placed"):
		c += 1
	if get_flag("mirror_black_placed"):
		c += 1
	if get_flag("mirror_blue_placed"):
		c += 1
	return c


func get_next_hint() -> String:
	if not get_flag("coat_searched"):
		return "İpucu: Kuzey duvarındaki askılıkta duran paltonun ceplerini kontrol et."
	if not get_flag("desk_drawer_unlocked"):
		return "İpucu: Pirinç anahtarı seçip Doğu duvarındaki dedektif masasının çekmecesini aç."
	if not get_flag("cigar_lit"):
		return "İpucu: Rusty Lake kibritini seçip masadaki puroyu yak; küllükte bir numara gizli."
	if not get_flag("ribbon_installed"):
		return "İpucu: Daktilo şeridini seçip Doğu duvarındaki daktiloya tak."
	if not get_flag("typewriter_solved"):
		return "İpucu: Daktiloya dokun ve 'THE WOMAN' yazarak kasa şifresini çıkar."
	if not get_flag("tv_cabinet_open"):
		return "İpucu: Tornavidayı seçip Güney duvarındaki televizyon sehpasının kapağını sök."
	if not get_flag("photo_solved"):
		return "İpucu: Doğu duvarındaki parçalanmış fotoğrafı sürükle-bırak ile birleştir (04:25)."
	if not get_flag("phone_called"):
		return "İpucu: Güney duvarındaki çevirmeli telefonda parmağınla 3-4-9-2 numarasını çevir."
	if not get_flag("safe_solved"):
		return "İpucu: Batı duvarındaki Göl tablosunu aç; arkasındaki dijital kasaya 6-2-4 gir."
	if not get_flag("clock_solved"):
		return "İpucu: Batı duvarındaki büyük duvar saatinde akrep ve yelkovanı 04:25'e çevir."
	if not get_flag("jars_all_solved"):
		return "İpucu: Beyin, Göz Küresi ve Mini Kara Küp'ü kitaplık rafındaki 3 cam kavanoza koy."
	if get_cubes_placed_count() < 3:
		return "İpucu: Beyaz, Kara ve Mavi Anı Küplerini Kuzey duvarındaki Aynaya yaklaşıp yerleştir."
	if not get_flag("crow_key_taken"):
		return "İpucu: Odada beliren Bay Karga'ya (Mr. Crow) dokun ve çıkış anahtarını al."
	return "İpucu: Süslü Çıkış Anahtarını seçip Kuzey duvarındaki kapıya dokun ve odadan çık!"

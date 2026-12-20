extends Node

# 全局配置 / 设置 / 进度（离线，全部存 user://）

const BASE_DIR := "res://new-my_type/"
const MANIFEST_FILE := "manifest.json"
const AUDIO_FILE := "audio.ogg"
const SETTINGS_PATH := "user://settings.cfg"
const PROGRESS_PATH := "user://progress.cfg"

var scroll_speed_multiplier := 6.0
var track_width_ratio := 0.60
var audio_offset := 0.0
var hit_volume := 0.75
var music_volume := 0.9
var vibrate_enabled := true
var pet_id := "cat"

var last_song_folder := ""
var last_difficulty := ""

var _manifest_cache: Array = []
var _manifest_loaded := false
var _song_index: Dictionary = {}

# 最佳成绩: "folder|diff" -> {score, acc, combo, grade, full_combo}
var best_scores: Dictionary = {}
# 闯关进度: "folder|diff" -> true
var stage_cleared: Dictionary = {}


func _ready() -> void:
	# 统一 60 物理帧，保证触控采样与下落稳定
	Engine.max_fps = 60
	Engine.physics_ticks_per_second = 60
	load_settings()
	load_progress()


func load_settings() -> void:
	var cfg := ConfigFile.new()
	if cfg.load(SETTINGS_PATH) != OK:
		save_settings()
		return
	scroll_speed_multiplier = clampf(float(cfg.get_value("game", "scroll_speed", 6.0)), 0.0, 28.0)
	track_width_ratio = clampf(float(cfg.get_value("game", "track_width", 0.60)), 0.4, 1.0)
	audio_offset = clampf(float(cfg.get_value("game", "audio_offset", 0.0)), -0.2, 0.2)
	hit_volume = clampf(float(cfg.get_value("game", "hit_volume", 0.75)), 0.0, 1.0)
	music_volume = clampf(float(cfg.get_value("game", "music_volume", 0.9)), 0.0, 1.0)
	vibrate_enabled = bool(cfg.get_value("game", "vibrate", true))
	pet_id = str(cfg.get_value("game", "pet_id", "cat"))
	last_song_folder = str(cfg.get_value("game", "last_song", ""))
	last_difficulty = str(cfg.get_value("game", "last_diff", ""))


func save_settings() -> void:
	var cfg := ConfigFile.new()
	cfg.set_value("game", "scroll_speed", scroll_speed_multiplier)
	cfg.set_value("game", "track_width", track_width_ratio)
	cfg.set_value("game", "audio_offset", audio_offset)
	cfg.set_value("game", "hit_volume", hit_volume)
	cfg.set_value("game", "music_volume", music_volume)
	cfg.set_value("game", "vibrate", vibrate_enabled)
	cfg.set_value("game", "pet_id", pet_id)
	cfg.set_value("game", "last_song", last_song_folder)
	cfg.set_value("game", "last_diff", last_difficulty)
	cfg.save(SETTINGS_PATH)


func load_progress() -> void:
	var cfg := ConfigFile.new()
	if cfg.load(PROGRESS_PATH) != OK:
		return
	var b = cfg.get_value("best", "scores", {})
	if b is Dictionary:
		best_scores = b
	var c = cfg.get_value("stage", "cleared", {})
	if c is Dictionary:
		stage_cleared = c


func save_progress() -> void:
	var cfg := ConfigFile.new()
	cfg.set_value("best", "scores", best_scores)
	cfg.set_value("stage", "cleared", stage_cleared)
	cfg.save(PROGRESS_PATH)


func score_key(folder: String, diff: String) -> String:
	return folder + "|" + diff


func get_best(folder: String, diff: String) -> Dictionary:
	var v = best_scores.get(score_key(folder, diff), {})
	return v if v is Dictionary else {}


func record_result(folder: String, diff: String, score: int, acc: float, combo: int, grade: String, full_combo: bool) -> bool:
	"""保存成绩，返回是否刷新纪录。"""
	var key := score_key(folder, diff)
	var old: Dictionary = best_scores.get(key, {})
	var is_new := old.is_empty() or score > int(old.get("score", 0))
	if is_new:
		best_scores[key] = {"score": score, "acc": acc, "combo": combo, "grade": grade, "full_combo": full_combo}
	if grade != "C" and grade != "D":
		stage_cleared[key] = true
	save_progress()
	return is_new


func manifest_path() -> String:
	return BASE_DIR + MANIFEST_FILE


func song_dir(folder: String) -> String:
	return BASE_DIR + folder + "/"


func chart_path(folder: String, diff: String) -> String:
	return song_dir(folder) + diff + ".json"


func audio_path(folder: String) -> String:
	return song_dir(folder) + AUDIO_FILE


func bg_path(folder: String, fever: bool = false) -> String:
	var song := get_song(folder)
	if not song.is_empty():
		var key := "bg_fever" if fever else "bg"
		var name := str(song.get(key, ""))
		if name != "" and FileAccess.file_exists(song_dir(folder) + name):
			return song_dir(folder) + name
		# 回退到另一张或默认
		var other := str(song.get("bg" if fever else "bg_fever", ""))
		if other != "" and FileAccess.file_exists(song_dir(folder) + other):
			return song_dir(folder) + other
	var guess := "bg_fever.jpg" if fever else "bg.jpg"
	if FileAccess.file_exists(song_dir(folder) + guess):
		return song_dir(folder) + guess
	return "res://assets/ui/home_bg.jpg"


func load_manifest(force: bool = false) -> Array:
	if _manifest_loaded and not force:
		return _manifest_cache
	_manifest_cache = []
	_song_index = {}
	_manifest_loaded = true
	var path := manifest_path()
	if not FileAccess.file_exists(path):
		push_error("Manifest not found: " + path)
		return _manifest_cache
	var text := FileAccess.get_file_as_string(path)
	if text.is_empty():
		push_error("Manifest is empty: " + path)
		return _manifest_cache
	var data = JSON.parse_string(text)
	if data is Array:
		_manifest_cache = data
		for s in data:
			if s is Dictionary:
				_song_index[str(s.get("folder", ""))] = s
	else:
		push_error("Manifest is not a JSON array: " + path)
	return _manifest_cache


func get_song(folder: String) -> Dictionary:
	if not _manifest_loaded:
		load_manifest()
	var v = _song_index.get(folder, {})
	return v if v is Dictionary else {}


func format_time(sec: float) -> String:
	var s := int(maxf(0.0, sec))
	return "%d:%02d" % [s / 60, s % 60]
extends Control

signal exit_requested(target: String)

# ============================================================================
#  乐动时代 4K —— 游戏内核心 (Godot 4)
#  · 多指触控：按 pointer id 管理的指针表，支持 3/4 指同时按下、同轨多指
#  · 滑轨：手指跨过轨道分界线(带滞回) => 旧轨释放 + 新轨一次完整点击
#  · Hold：按住到尾 / 上滑秒收；提前松手或滑出 = 断连 + MISS
#  · 连击倍率 X1~X4 (10/25/40)，40 连击进入 FEVER：切爆气背景 + 音符变金
# ============================================================================

const LANES := 4
const KEY_CODES := [KEY_D, KEY_F, KEY_J, KEY_K]
const BASE_H := 720.0
const HIT_OFFSET := 112.0
const LEAD_IN := 3.0
const PPS_PER_SV := 100.0
const FLICK_DISTANCE := 64.0
const TOP_TAPER := 0.24
const NOTE_SCENE := "res://Note.tscn"

const HIT_WINDOW := 0.20
const W_PERFECT := 0.06
const W_GREAT := 0.12
const W_GOOD := 0.20

const FEVER_COMBO := 40
const MULT_X2 := 10
const MULT_X3 := 25
const MULT_X4 := 40
const FINISH_TAIL := 2.5
const LANE_HYST := 0.14          # 滑轨换轨滞回（占轨道宽度的比例）
const PAD_SIZE_RATIO := 0.86
const LANE_TOP_ALPHA := 0.16
# 乐动时代原版轨道条：每轨 3 条并列竖带「黑-白-黑」
# 参考实机截图比例：条带占轨距约 46%，黑:白:黑 ≈ 2.15:1:2.15，轨与轨之间露出背景
const LANE_STRIPES := 3
const LANE_STRIPE_SPAN := 0.46
const LANE_STRIPE_WEIGHTS := [0.405, 0.190, 0.405]
const LANE_STRIPE_COLORS := [
	Color(0.0, 0.0, 0.0, 0.92),
	Color(1.0, 1.0, 1.0, 0.95),
	Color(0.0, 0.0, 0.0, 0.92),
]

const MOUSE_POINTER := 1000
const KEY_POINTER_BASE := 2000
const AUTO_POINTER := -2

# 原始工程里的黑胶+火焰音符贴图（5 色随机 + 爆气金色）
const NOTE_TEX_FILES := [
	"res://assets/orig/notes/note_blue.png",
	"res://assets/orig/notes/note_green.png",
	"res://assets/orig/notes/note_orange.png",
	"res://assets/orig/notes/note_purple.png",
	"res://assets/orig/notes/note_red.png",
]
const NOTE_TEX_FEVER := "res://assets/orig/notes/note_yellow.png"
const PAD_TEX_IDLE := "res://assets/orig/pads/pad_idle.png"
const PAD_TEX_PRESS := "res://assets/orig/pads/pad_press.png"
const FLAME_TEX := "res://assets/fx/flame_%d.png"
const GLOW_TEX := "res://assets/fx/glow.png"
const SPARK_TEX := "res://assets/fx/spark.png"
const FONT_BOLD := "res://assets/fonts/NotoSansSC-Bold.otf"
const DEFAULT_BG := "res://assets/orig/backgrounds/game_bg.jpg"

const LANE_COLORS := [
	Color("#ff4d6d"),
	Color("#ffc24b"),
	Color("#3fe0d0"),
	Color("#6f9bff"),
]
const GRADE_COLORS := {
	"PERFECT": Color("#8ef7c6"),
	"GREAT": Color("#7ac8ff"),
	"GOOD": Color("#ffd166"),
	"MISS": Color("#ff5d7a"),
}

@onready var _tint: ColorRect = $Tint
@onready var _bg: TextureRect = $Background
@onready var _fever_bg: TextureRect = $FeverBackground
@onready var _lane_layer: Node2D = $LaneLayer
@onready var _note_layer: Node2D = $NoteLayer
@onready var _effect_layer: Node2D = $EffectLayer
@onready var _hud: Control = $HUD

var _font: Font
var _bold: Font

# ---------------- 曲目 / 计分状态 ----------------
var _folder := ""
var _difficulty := ""
var _song_title := ""
var _notes: Array = []
var _last_note_end := 0.0
var _song_time := -LEAD_IN
var _lead_start_usec := 0
var _started := false
var _paused := false
var _finished := false
var _audio_ready := false

var _score := 0
var _combo := 0
var _max_combo := 0
var _counts := {"PERFECT": 0, "GREAT": 0, "GOOD": 0, "MISS": 0}
var _accuracy := 100.0
var _fever_active := false
var _fever_mix := 0.0

var scroll_speed_multiplier := 6.0
var track_width_ratio := 0.60
var audio_offset := 0.0
var _current_speed := 6.0
var _auto := false
var _shot_path := ""
var _shot_at := -1.0
var _shot_taken := false
var _dbg_pause_at := -1.0
var _dbg_finish_at := -1.0
var _input_test := false
var _test_actions: Array = []
var _test_idx := 0
var _test_fails: Array = []

# ---------------- 输入：指针表 ----------------
# pid -> {"lane": int, "drag": float}
var _pointers: Dictionary = {}
var _keys_down: Dictionary = {}
var _ui_touches: Dictionary = {}

# ---------------- 音频 ----------------
var _player: AudioStreamPlayer
var _hit_players: Array = []
var _hit_stream: AudioStreamWAV
var _hit_index := 0

# ---------------- 视觉池 ----------------
var _flash := [0.0, 0.0, 0.0, 0.0]
var _note_tex: Array = []
var _note_fever_tex: Texture2D
var _pad_idle: Texture2D
var _pad_press: Texture2D
var _flame_tex: Array = []
var _glow_tex: Texture2D
var _spark_tex: Texture2D
var _sparks: Array = []
var _spark_pos: Array = []
var _spark_vel: Array = []
var _spark_age: Array = []
var _spark_life: Array = []
var _spark_scale: Array = []
var _spark_alpha: Array = []
var _spark_phase: Array = []
var _note_scene: PackedScene
var _note_pool: Array = []
var _pads: Array = []
var _lane_stripes: Array = []
var _hit_line: ColorRect
var _hit_line_glow: ColorRect
var _all_tails: Array = []
var _tail_pool: Array = []
var _flames: Array = []
var _flame_age: Array = []
var _flame_lane: Array = []
var _flame_scale: Array = []
var _flame_dur := 0.48
var _glows: Array = []
var _glow_age: Array = []
var _glow_lane: Array = []
var _glow_life := 0.26
var _center_pop: Label
var _center_pop_life := 0.0
var _center_pop_max := 0.58
var _miss_flash := 0.0
var _hit_flash := 0.0
var _hit_flash_lane := 0
var _combo_pop := 0.0
var _mult_pop := 0.0

# ---------------- HUD ----------------
var _score_cap: Label
var _score_label: Label
var _time_label: Label
var _combo_cap: Label
var _combo_num: Label
var _mult_label: Label
var _acc_cap: Label
var _acc_label: Label
var _title_label: Label
var _hint_label: Label
var _countdown_label: Label
var _pause_btn: Button
var _fever_banner: Label
var _miss_edges: Array = []

# ---------------- 面板 ----------------
var _pause_panel: Control
var _btn_resume: Button
var _btn_restart_p: Button
var _btn_exit_p: Button
var _speed_label: Label
var _speed_slider: HSlider
var _offset_label: Label
var _offset_slider: HSlider
var _vib_toggle: CheckButton

var _result_panel: Control
var _res_grade: Label
var _res_new: Label
var _res_title: Label
var _res_score: Label
var _res_stats: Label
var _res_counts: Label
var _btn_again: Button
var _btn_diff: Button
var _btn_songs: Button


# ============================================================================
#  初始化
# ============================================================================
func _ready() -> void:
	_font = load(FONT_BOLD)
	_bold = _font
	scroll_speed_multiplier = GameConfig.scroll_speed_multiplier
	track_width_ratio = GameConfig.track_width_ratio
	audio_offset = GameConfig.audio_offset
	_current_speed = scroll_speed_multiplier
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	focus_mode = Control.FOCUS_ALL
	_note_scene = load(NOTE_SCENE)
	_load_textures()
	_prewarm_notes(64)
	# 显式 z 分层：轨道 0 / 音符 2 / 特效 4 / HUD 10 / 面板 20
	# 背景 0..3（BgFill/Background/FeverBackground/Tint），轨道 4 / 音符 6 / 特效 8 / HUD 10 / 面板 20
	_lane_layer.z_index = 4
	_note_layer.z_index = 6
	_effect_layer.z_index = 8
	_hud.z_index = 10
	_build_lanes()
	_build_effects()
	_build_hud()
	_build_pause_panel()
	_build_result_panel()
	_build_audio()
	resized.connect(_apply_layout)
	call_deferred("_apply_layout")

	var args := OS.get_cmdline_user_args()
	if "--auto" in args:
		_auto = true
	if "--input-test" in args:
		_input_test = true
	for a in args:
		if a.begins_with("--shot="):
			_shot_path = a.substr(7)
		elif a.begins_with("--shot-at="):
			_shot_at = float(a.substr(10))
		elif a.begins_with("--dbg-pause-at="):
			_dbg_pause_at = float(a.substr(15))
		elif a.begins_with("--dbg-finish-at="):
			_dbg_finish_at = float(a.substr(16))


func _load_textures() -> void:
	_note_tex.clear()
	for p in NOTE_TEX_FILES:
		var t: Texture2D = load(p)
		if t != null:
			_note_tex.append(t)
	_note_fever_tex = load(NOTE_TEX_FEVER)
	_pad_idle = load(PAD_TEX_IDLE)
	_pad_press = load(PAD_TEX_PRESS)
	_glow_tex = load(GLOW_TEX)
	_spark_tex = load(SPARK_TEX)
	_flame_tex.clear()
	for i in 5:
		var ft: Texture2D = load(FLAME_TEX % i)
		if ft != null:
			_flame_tex.append(ft)


func start_chart(folder: String, diff: String) -> void:
	_folder = folder
	_difficulty = diff
	var chart_path := GameConfig.chart_path(folder, diff)
	_load_chart(chart_path)
	_load_audio(GameConfig.audio_path(folder))
	if _input_test:
		_setup_input_test()
	# 背景：每首歌两张（基础 / 爆气）
	var bg_tex: Texture2D = load(GameConfig.bg_path(folder, false))
	var fever_tex: Texture2D = load(GameConfig.bg_path(folder, true))
	if bg_tex == null:
		bg_tex = load(DEFAULT_BG)
	if fever_tex == null:
		fever_tex = bg_tex
	_bg.texture = bg_tex
	_fever_bg.texture = fever_tex
	_fever_bg.modulate = Color(1, 1, 1, 0)
	if _notes.is_empty() or _last_note_end <= 0.0:
		push_error("谱面为空: " + chart_path)
		exit_requested.emit("diff")
		return
	if not _audio_ready:
		push_error("音频加载失败: " + GameConfig.audio_path(folder))
		exit_requested.emit("diff")
		return
	_restart_state()
	_title_label.text = "%s  ·  %s" % [_song_title, _difficulty]


func _load_chart(path: String) -> void:
	_notes.clear()
	_last_note_end = 0.0
	if not FileAccess.file_exists(path):
		push_error("找不到谱面: " + path)
		return
	var data = JSON.parse_string(FileAccess.get_file_as_string(path))
	if not data is Dictionary:
		push_error("谱面格式错误: " + path)
		return
	var meta: Dictionary = data.get("metadata", {})
	_song_title = str(meta.get("title_unicode", meta.get("title", "")))
	var arr: Array = data.get("notes", [])
	for item in arr:
		if not item is Dictionary:
			continue
		var t := float(item.get("time", 0.0))
		var lane := clampi(int(item.get("lane", 0)), 0, LANES - 1)
		var typ := str(item.get("type", "tap"))
		var end_t := float(item.get("end_time", t))
		var hold := 0.0
		if typ == "hold" and end_t > t:
			hold = end_t - t
		_notes.append({
			"t": t, "lane": lane, "hold": hold, "end_t": t + hold,
			"state": 0, "dt": 0.0, "node": null, "tail": null, "hold_owner": -1,
			"tex": randi() % 5,
		})
		_last_note_end = maxf(_last_note_end, t + hold)
	_notes.sort_custom(func(a, b): return a["t"] < b["t"])


func _load_audio(path: String) -> void:
	if _player != null:
		_player.queue_free()
		_player = null
	_audio_ready = false
	var stream: AudioStream = null
	if path.begins_with("res://"):
		stream = load(path) as AudioStream
	if stream == null:
		push_error("无法加载音频: " + path)
		return
	_player = AudioStreamPlayer.new()
	_player.name = "Music"
	_player.bus = "Master"
	add_child(_player)
	_player.stream = stream
	_player.volume_db = linear_to_db(maxf(0.0001, GameConfig.music_volume))
	_audio_ready = true


func _build_audio() -> void:
	_hit_stream = _make_click()
	for i in 8:
		var p := AudioStreamPlayer.new()
		p.name = "Hit%d" % i
		p.bus = "Master"
		p.stream = _hit_stream
		p.volume_db = linear_to_db(maxf(0.0001, GameConfig.hit_volume))
		add_child(p)
		_hit_players.append(p)


func _make_click() -> AudioStreamWAV:
	# 干净利落的短促木鱼/玻璃点击音：基频 1050Hz + 二次/三次谐波 + 噪声瞬态
	var rate := 44100
	var frames := int(rate * 0.055)
	var data := PackedByteArray()
	data.resize(frames * 2)
	var rng := RandomNumberGenerator.new()
	rng.seed = 12345
	for i in frames:
		var t := float(i) / float(rate)
		var env := exp(-t * 110.0)
		var s := sin(TAU * 1050.0 * t) * 0.55 + sin(TAU * 2100.0 * t) * 0.22 + sin(TAU * 3150.0 * t) * 0.10
		s += rng.randf_range(-1.0, 1.0) * exp(-t * 700.0) * 0.35
		var v := int(clampf(s * env, -1.0, 1.0) * 32767.0)
		data.encode_s16(i * 2, v)
	var wav := AudioStreamWAV.new()
	wav.format = AudioStreamWAV.FORMAT_16_BITS
	wav.mix_rate = rate
	wav.stereo = false
	wav.data = data
	return wav


func _play_hit() -> void:
	if _hit_players.is_empty():
		return
	var p: AudioStreamPlayer = _hit_players[_hit_index % _hit_players.size()]
	_hit_index += 1
	p.volume_db = linear_to_db(maxf(0.0001, GameConfig.hit_volume))
	p.play()


func _vibrate(ms: int) -> void:
	if not GameConfig.vibrate_enabled:
		return
	if OS.has_feature("mobile") or OS.get_name() == "Android":
		Input.vibrate_handheld(ms)


# ============================================================================
#  轨道 / 特效 / HUD 构建
# ============================================================================
func _build_lanes() -> void:
	# 原版轨道算法：4 轨 × 3 条竖向色带（黑 / 白 / 黑），居中于各自轨道
	for i in range(LANES):
		for si in range(LANE_STRIPES):
			var stripe := Polygon2D.new()
			stripe.name = "Lane%dStripe%d" % [i, si]
			stripe.color = Color(1, 1, 1, 1)
			stripe.antialiased = true
			stripe.z_index = 0
			_lane_layer.add_child(stripe)
			_lane_stripes.append(stripe)

	# 原版判定盘：黑白云盘，z 高于火焰，盖住火焰底部截断处
	for i in range(LANES):
		var pad := Sprite2D.new()
		pad.name = "Pad%d" % i
		pad.texture = _pad_idle
		pad.texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS
		pad.modulate = Color(1, 1, 1, 1)
		pad.z_index = 1
		_lane_layer.add_child(pad)
		_pads.append(pad)

	_hit_line_glow = ColorRect.new()
	_hit_line_glow.name = "HitGlow"
	_hit_line_glow.color = Color(1, 1, 1, 0.0)
	_hit_line_glow.visible = false
	_hit_line_glow.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_hit_line_glow.z_index = 1
	_lane_layer.add_child(_hit_line_glow)

	_hit_line = ColorRect.new()
	_hit_line.name = "HitLine"
	_hit_line.color = Color(1, 1, 1, 0.0)
	_hit_line.visible = false
	_hit_line.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_hit_line.z_index = 1
	_lane_layer.add_child(_hit_line)


func _build_effects() -> void:
	var fx_mat := CanvasItemMaterial.new()
	fx_mat.blend_mode = CanvasItemMaterial.BLEND_MODE_ADD
	for i in 14:
		var s := Sprite2D.new()
		s.texture = _flame_tex[i % _flame_tex.size()] if not _flame_tex.is_empty() else null
		s.visible = false
		s.texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS
		# 与判定盘同层但后加入 => 半透明光焰覆盖在判定盘之上，仍在音符层之下
		s.z_index = 1
		_lane_layer.add_child(s)
		_flames.append(s)
		_flame_age.append(-1.0)
		_flame_lane.append(0)
		_flame_scale.append(1.0)
	for i in 16:
		var g := Sprite2D.new()
		g.texture = _glow_tex
		g.visible = false
		g.z_index = 8
		_effect_layer.add_child(g)
		_glows.append(g)
		_glow_age.append(-1.0)
		_glow_lane.append(0)
	# 上升光粒粒子池（加色混合，半透明）
	for i in 224:
		var sp := Sprite2D.new()
		sp.texture = _spark_tex
		sp.visible = false
		sp.texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS
		sp.z_index = 0
		_effect_layer.add_child(sp)
		_sparks.append(sp)
		_spark_pos.append(Vector2.ZERO)
		_spark_vel.append(Vector2.ZERO)
		_spark_age.append(-1.0)
		_spark_life.append(0.5)
		_spark_scale.append(1.0)
		_spark_alpha.append(1.0)
		_spark_phase.append(0.0)


func _mk_label(text_value: String, size: int, color: Color, outline: int = 0, outline_color: Color = Color(0.01, 0.02, 0.06, 0.92)) -> Label:
	var l := Label.new()
	l.text = text_value
	l.add_theme_font_override("font", _bold)
	l.add_theme_font_size_override("font_size", size)
	l.add_theme_color_override("font_color", color)
	if outline > 0:
		l.add_theme_constant_override("outline_size", outline)
		l.add_theme_color_override("font_outline_color", outline_color)
	l.mouse_filter = Control.MOUSE_FILTER_IGNORE
	l.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	return l


func _build_hud() -> void:
	# 漏键红边
	_miss_edges.clear()
	for i in 4:
		var r := ColorRect.new()
		r.color = Color(1, 0.12, 0.25, 0.0)
		r.mouse_filter = Control.MOUSE_FILTER_IGNORE
		_hud.add_child(r)
		_miss_edges.append(r)

	_score_cap = _mk_label("SCORE", 12, Color("#7fd6ff"), 3)
	_score_cap.horizontal_alignment = HORIZONTAL_ALIGNMENT_LEFT
	_hud.add_child(_score_cap)
	_score_label = _mk_label("0000000", 38, Color("#ffffff"), 7)
	_score_label.horizontal_alignment = HORIZONTAL_ALIGNMENT_LEFT
	_hud.add_child(_score_label)
	_time_label = _mk_label("0:00", 12, Color("#a9c1e0"), 3)
	_time_label.horizontal_alignment = HORIZONTAL_ALIGNMENT_LEFT
	_hud.add_child(_time_label)

	# 顶部中央：COMBO! + 数字
	_combo_cap = _mk_label("COMBO!", 20, Color("#58d8ff"), 6)
	_hud.add_child(_combo_cap)
	_combo_num = _mk_label("", 56, Color("#ffffff"), 10, Color(0.02, 0.12, 0.35, 0.85))
	_hud.add_child(_combo_num)

	# 倍率
	_mult_label = _mk_label("", 28, Color("#ff5fb0"), 6)
	_hud.add_child(_mult_label)

	# MAX 准确率
	_acc_cap = _mk_label("MAX", 12, Color("#ffe08a"), 4)
	_hud.add_child(_acc_cap)
	_acc_label = _mk_label("100%", 28, Color("#c8efff"), 6)
	_hud.add_child(_acc_label)

	# FEVER 提示
	_fever_banner = _mk_label("FEVER!!", 16, Color("#ffd75e"), 4, Color(0.25, 0.08, 0.0, 0.9))
	_fever_banner.visible = false
	_hud.add_child(_fever_banner)

	# 倒计时
	_countdown_label = _mk_label("", 84, Color("#ffffff"), 14)
	_hud.add_child(_countdown_label)

	# 判定字：全屏只有一个，居中显示，每次打击原地刷新（PERFECT / GREAT / GOOD / MISS）
	_center_pop = _mk_label("", 44, Color.WHITE, 9, Color(0.0, 0.05, 0.16, 0.9))
	_center_pop.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_center_pop.visible = false
	_hud.add_child(_center_pop)

	_title_label = _mk_label("", 11, Color("#9fb3d1"), 3)
	_title_label.horizontal_alignment = HORIZONTAL_ALIGNMENT_LEFT
	_hud.add_child(_title_label)
	_hint_label = _mk_label("D F J K  ·  按住/上滑长条  ·  ESC 暂停", 10, Color("#6d7f99"), 2)
	_hint_label.horizontal_alignment = HORIZONTAL_ALIGNMENT_LEFT
	_hud.add_child(_hint_label)

	# 暂停按钮
	_pause_btn = Button.new()
	_pause_btn.text = "II"
	_pause_btn.focus_mode = Control.FOCUS_NONE
	_pause_btn.add_theme_font_override("font", _bold)
	_pause_btn.add_theme_font_size_override("font_size", 16)
	_pause_btn.add_theme_color_override("font_color", Color("#dff4ff"))
	_pause_btn.add_theme_color_override("font_hover_color", Color("#ffffff"))
	_pause_btn.add_theme_color_override("font_pressed_color", Color("#8fe3ff"))
	var sb := StyleBoxFlat.new()
	sb.bg_color = Color(0.04, 0.09, 0.20, 0.72)
	sb.set_corner_radius_all(34)
	sb.set_border_width_all(2)
	sb.border_color = Color(0.35, 0.80, 1.0, 0.85)
	var sbh := sb.duplicate()
	sbh.bg_color = Color(0.10, 0.20, 0.36, 0.88)
	var sbp := sb.duplicate()
	sbp.bg_color = Color(0.03, 0.06, 0.14, 0.9)
	_pause_btn.add_theme_stylebox_override("normal", sb)
	_pause_btn.add_theme_stylebox_override("hover", sbh)
	_pause_btn.add_theme_stylebox_override("pressed", sbp)
	_pause_btn.add_theme_stylebox_override("focus", StyleBoxEmpty.new())
	_pause_btn.pressed.connect(_pause)
	_hud.add_child(_pause_btn)


func _ui_sbox(tex_name: String, m: int = 28, tint: Color = Color(1, 1, 1, 1)) -> StyleBoxTexture:
	var sb := StyleBoxTexture.new()
	sb.texture = load("res://assets/ui/" + tex_name)
	sb.texture_margin_left = float(m)
	sb.texture_margin_right = float(m)
	sb.texture_margin_top = float(m)
	sb.texture_margin_bottom = float(m)
	sb.content_margin_left = float(m)
	sb.content_margin_right = float(m)
	sb.content_margin_top = float(m)
	sb.content_margin_bottom = float(m)
	sb.modulate_color = tint
	return sb


func _neon_button(text_value: String, primary: bool = false) -> Button:
	var b := Button.new()
	b.text = text_value
	b.focus_mode = Control.FOCUS_NONE
	b.custom_minimum_size = Vector2(380, 64)
	b.add_theme_font_override("font", _bold)
	b.add_theme_font_size_override("font_size", 25)
	b.add_theme_color_override("font_color", Color("#07161c"))
	b.add_theme_color_override("font_hover_color", Color("#031014"))
	b.add_theme_color_override("font_pressed_color", Color("#0b2630"))
	var key := "cyan" if primary else "steel"
	b.add_theme_stylebox_override("normal", _ui_sbox("btn_%s_normal.png" % key, 26))
	b.add_theme_stylebox_override("hover", _ui_sbox("btn_%s_hover.png" % key, 26))
	b.add_theme_stylebox_override("pressed", _ui_sbox("btn_%s_pressed.png" % key, 26))
	b.add_theme_stylebox_override("focus", StyleBoxEmpty.new())
	return b


func _build_pause_panel() -> void:
	_pause_panel = Control.new()
	_pause_panel.z_index = 20
	_pause_panel.visible = false
	_pause_panel.mouse_filter = Control.MOUSE_FILTER_STOP
	add_child(_pause_panel)
	_pause_panel.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)

	var bg := ColorRect.new()
	bg.color = Color(0.015, 0.03, 0.10, 0.93)
	bg.mouse_filter = Control.MOUSE_FILTER_STOP
	_pause_panel.add_child(bg)
	bg.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)

	var center := CenterContainer.new()
	_pause_panel.add_child(center)
	center.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)

	var pcard := PanelContainer.new()
	pcard.add_theme_stylebox_override("panel", _ui_sbox("panel.png", 38))
	center.add_child(pcard)
	var col := VBoxContainer.new()
	col.alignment = BoxContainer.ALIGNMENT_CENTER
	col.add_theme_constant_override("separation", 10)
	pcard.add_child(col)

	var title := _mk_label("暂停", 52, Color("#e8f7ff"), 12)
	col.add_child(title)
	var sub := _mk_label("音乐已暂停，休息一下～", 20, Color("#8fb4d8"), 4)
	sub.name = "PauseSub"
	col.add_child(sub)

	_btn_resume = _neon_button("继续歌曲", true)
	_btn_resume.pressed.connect(_resume)
	col.add_child(_btn_resume)
	_btn_restart_p = _neon_button("重新开始")
	_btn_restart_p.pressed.connect(_restart)
	col.add_child(_btn_restart_p)
	_btn_exit_p = _neon_button("退出歌曲")
	_btn_exit_p.pressed.connect(_exit_to.bind("songs"))
	col.add_child(_btn_exit_p)

	var sp := VBoxContainer.new()
	sp.add_theme_constant_override("separation", 2)
	col.add_child(sp)
	_speed_label = _mk_label("下落速度  6.0", 20, Color("#9fd8ff"), 4)
	sp.add_child(_speed_label)
	_speed_slider = HSlider.new()
	_speed_slider.min_value = 1.0
	_speed_slider.max_value = 20.0
	_speed_slider.step = 0.1
	_speed_slider.custom_minimum_size = Vector2(460, 40)
	_speed_slider.focus_mode = Control.FOCUS_NONE
	_speed_slider.value_changed.connect(_on_speed_changed)
	sp.add_child(_speed_slider)

	_offset_label = _mk_label("判定延迟  +0.00s", 18, Color("#8fb4d8"), 4)
	sp.add_child(_offset_label)
	_offset_slider = HSlider.new()
	_offset_slider.min_value = -0.2
	_offset_slider.max_value = 0.2
	_offset_slider.step = 0.01
	_offset_slider.custom_minimum_size = Vector2(460, 36)
	_offset_slider.focus_mode = Control.FOCUS_NONE
	_offset_slider.value_changed.connect(_on_offset_changed)
	sp.add_child(_offset_slider)

	_vib_toggle = CheckButton.new()
	_vib_toggle.text = "命中震动"
	_vib_toggle.focus_mode = Control.FOCUS_NONE
	_vib_toggle.add_theme_font_override("font", _bold)
	_vib_toggle.add_theme_font_size_override("font_size", 20)
	_vib_toggle.add_theme_color_override("font_color", Color("#9fd8ff"))
	_vib_toggle.toggled.connect(_on_vib_toggled)
	sp.add_child(_vib_toggle)


func _build_result_panel() -> void:
	_result_panel = Control.new()
	_result_panel.z_index = 20
	_result_panel.visible = false
	_result_panel.mouse_filter = Control.MOUSE_FILTER_STOP
	add_child(_result_panel)
	_result_panel.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)

	var bg := ColorRect.new()
	bg.color = Color(0.015, 0.025, 0.085, 0.94)
	bg.mouse_filter = Control.MOUSE_FILTER_STOP
	_result_panel.add_child(bg)
	bg.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)

	var center := CenterContainer.new()
	_result_panel.add_child(center)
	center.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)

	var rcard := PanelContainer.new()
	rcard.add_theme_stylebox_override("panel", _ui_sbox("panel.png", 34))
	center.add_child(rcard)
	var col := VBoxContainer.new()
	col.alignment = BoxContainer.ALIGNMENT_CENTER
	col.add_theme_constant_override("separation", 4)
	rcard.add_child(col)

	_res_title = _mk_label("演奏结算", 24, Color("#8fd8ff"), 6)
	col.add_child(_res_title)
	_res_grade = _mk_label("S", 112, Color("#ffd75e"), 18)
	col.add_child(_res_grade)
	_res_new = _mk_label("", 22, Color("#ff7fb5"), 6)
	col.add_child(_res_new)
	_res_score = _mk_label("0000000", 46, Color("#ffffff"), 12)
	col.add_child(_res_score)
	_res_stats = _mk_label("", 22, Color("#b9d8f5"), 6)
	col.add_child(_res_stats)
	_res_counts = _mk_label("", 20, Color("#d7e9ff"), 5)
	col.add_child(_res_counts)

	var row := HBoxContainer.new()
	row.alignment = BoxContainer.ALIGNMENT_CENTER
	row.add_theme_constant_override("separation", 16)
	col.add_child(row)
	_btn_again = _neon_button("再来一次", true)
	_btn_again.custom_minimum_size = Vector2(250, 64)
	_btn_again.pressed.connect(_restart)
	row.add_child(_btn_again)
	_btn_diff = _neon_button("更换难度")
	_btn_diff.custom_minimum_size = Vector2(250, 64)
	_btn_diff.pressed.connect(_exit_to.bind("diff"))
	row.add_child(_btn_diff)
	_btn_songs = _neon_button("返回曲库")
	_btn_songs.custom_minimum_size = Vector2(250, 64)
	_btn_songs.pressed.connect(_exit_to.bind("songs"))
	row.add_child(_btn_songs)


# ============================================================================
#  布局与几何
# ============================================================================
func _px(value: float) -> float:
	return value * clampf(size.y / BASE_H, 0.72, 1.60)


func _hit_y() -> float:
	return size.y - _px(HIT_OFFSET)


func _note_speed() -> float:
	return PPS_PER_SV * _current_speed


func _track_width_at(y: float) -> float:
	var t := clampf(y / maxf(size.y, 1.0), 0.0, 1.0)
	var bottom := size.x * track_width_ratio
	var top := bottom * TOP_TAPER
	return lerpf(top, bottom, t)


func _track_left_at(y: float) -> float:
	return size.x * 0.5 - _track_width_at(y) * 0.5


func _lane_point(y: float, lane: int) -> Vector2:
	var w := _track_width_at(y)
	var left := size.x * 0.5 - w * 0.5
	var frac := (float(lane) + 0.5) / float(LANES)
	return Vector2(left + w * frac, y)


func _lane_width_at(y: float) -> float:
	return _track_width_at(y) / float(LANES)


func _apply_layout() -> void:
	if not is_inside_tree() or _score_label == null:
		return
	_update_track_geometry()
	var pad_d := _lane_width_at(_hit_y()) * PAD_SIZE_RATIO
	for i in _pads.size():
		var t: Texture2D = _pads[i].texture
		if t != null:
			_pads[i].scale = Vector2.ONE * (pad_d / float(t.get_width()))

	# --- HUD 位置（左上大号分数 / 顶部醒目 COMBO，参考乐动时代原版） ---
	_score_cap.position = Vector2(_px(26), _px(4))
	_score_cap.add_theme_font_size_override("font_size", int(_px(12)))
	_score_label.position = Vector2(_px(26), _px(16))
	_score_label.add_theme_font_size_override("font_size", int(_px(38)))
	_time_label.position = Vector2(_px(26), _px(64))
	_time_label.add_theme_font_size_override("font_size", int(_px(12)))

	_combo_cap.offset_left = 0
	_combo_cap.offset_right = size.x
	_combo_cap.offset_top = _px(0)
	_combo_cap.offset_bottom = _px(32)
	_combo_cap.add_theme_font_size_override("font_size", int(_px(20)))
	_combo_num.offset_left = 0
	_combo_num.offset_right = size.x
	_combo_num.offset_top = _px(22)
	_combo_num.offset_bottom = _px(94)
	_combo_num.add_theme_font_size_override("font_size", int(_px(56)))
	_combo_num.pivot_offset = Vector2(size.x * 0.5, _px(36))

	_mult_label.offset_left = 0
	_mult_label.offset_right = size.x
	_mult_label.offset_top = _px(88)
	_mult_label.offset_bottom = _px(122)
	_mult_label.add_theme_font_size_override("font_size", int(_px(28)))
	_mult_label.pivot_offset = Vector2(size.x * 0.5, _px(18))

	_acc_cap.offset_left = 0
	_acc_cap.offset_right = size.x
	_acc_cap.offset_top = _px(124)
	_acc_cap.offset_bottom = _px(146)
	_acc_cap.add_theme_font_size_override("font_size", int(_px(12)))
	_acc_label.offset_left = 0
	_acc_label.offset_right = size.x
	_acc_label.offset_top = _px(148)
	_acc_label.offset_bottom = _px(188)
	_acc_label.add_theme_font_size_override("font_size", int(_px(28)))

	_fever_banner.offset_left = 0
	_fever_banner.offset_right = size.x
	_fever_banner.offset_top = _px(190)
	_fever_banner.offset_bottom = _px(218)
	_fever_banner.add_theme_font_size_override("font_size", int(_px(16)))

	_countdown_label.offset_left = 0
	_countdown_label.offset_right = size.x
	_countdown_label.offset_top = size.y * 0.32
	_countdown_label.offset_bottom = size.y * 0.32 + _px(110)
	_countdown_label.add_theme_font_size_override("font_size", int(_px(84)))

	_pause_btn.anchor_left = 1.0
	_pause_btn.anchor_right = 1.0
	_pause_btn.offset_left = -_px(86)
	_pause_btn.offset_right = -_px(18)
	_pause_btn.offset_top = _px(14)
	_pause_btn.offset_bottom = _px(82)

	_title_label.offset_left = _px(26)
	_title_label.offset_right = size.x * 0.6
	_title_label.offset_top = size.y - _px(42)
	_title_label.offset_bottom = size.y - _px(24)
	_hint_label.offset_left = _px(26)
	_hint_label.offset_right = size.x * 0.6
	_hint_label.offset_top = size.y - _px(24)
	_hint_label.offset_bottom = size.y - _px(8)

	# 判定字：屏幕水平正中、略靠上于按压区，居中显示
	_center_pop.offset_left = 0
	_center_pop.offset_right = size.x
	_center_pop.offset_top = size.y * 0.5 - _px(30.0)
	_center_pop.offset_bottom = size.y * 0.5 - _px(30.0) + _px(70.0)
	_center_pop.add_theme_font_size_override("font_size", int(_px(44.0)))
	_center_pop.pivot_offset = Vector2(size.x * 0.5, _px(30.0))

	var e := _px(26.0)
	_miss_edges[0].position = Vector2(0, 0)
	_miss_edges[0].size = Vector2(size.x, e)
	_miss_edges[1].position = Vector2(0, size.y - e)
	_miss_edges[1].size = Vector2(size.x, e)
	_miss_edges[2].position = Vector2(0, 0)
	_miss_edges[2].size = Vector2(e, size.y)
	_miss_edges[3].position = Vector2(size.x - e, 0)
	_miss_edges[3].size = Vector2(e, size.y)


func _update_track_geometry() -> void:
	if _lane_stripes.is_empty():
		return
	var h := _hit_y()
	var bottom := _track_width_at(h)
	var top := _track_width_at(0.0)
	var bleft := size.x * 0.5 - bottom * 0.5
	var tleft := size.x * 0.5 - top * 0.5
	for i in range(LANES):
		var lane_t0 := float(i) / float(LANES)
		var lane_t1 := float(i + 1) / float(LANES)
		var lane_w := lane_t1 - lane_t0
		var center_t := (lane_t0 + lane_t1) * 0.5
		var cursor := center_t - lane_w * LANE_STRIPE_SPAN * 0.5
		for si in range(LANE_STRIPES):
			var a := cursor
			var b := cursor + lane_w * LANE_STRIPE_SPAN * float(LANE_STRIPE_WEIGHTS[si])
			cursor = b
			var poly: Polygon2D = _lane_stripes[i * LANE_STRIPES + si]
			poly.polygon = PackedVector2Array([
				Vector2(tleft + top * a, 0.0),
				Vector2(tleft + top * b, 0.0),
				Vector2(bleft + bottom * b, h),
				Vector2(bleft + bottom * a, h),
			])
			var bc: Color = LANE_STRIPE_COLORS[si]
			var top_c := Color(bc.r, bc.g, bc.b, bc.a * LANE_TOP_ALPHA)
			var bot_c := Color(bc.r, bc.g, bc.b, bc.a)
			poly.vertex_colors = PackedColorArray([top_c, top_c, bot_c, bot_c])
	var hy := _hit_y()
	var w_hy := _track_width_at(hy)
	_hit_line.position = Vector2(size.x * 0.5 - w_hy * 0.5, hy - _px(1.5))
	_hit_line.size = Vector2(w_hy, _px(3.0))
	_hit_line_glow.position = Vector2(size.x * 0.5 - w_hy * 0.5, hy - _px(8.0))
	_hit_line_glow.size = Vector2(w_hy, _px(16.0))
	for i in _pads.size():
		_pads[i].position = _lane_point(hy, i)


func _lane_at_x(x: float) -> int:
	var bottom := _track_width_at(_hit_y())
	var left := size.x * 0.5 - bottom * 0.5
	var lw := bottom / float(LANES)
	return clampi(int(floor((x - left) / lw)), 0, LANES - 1)


# ============================================================================
#  输入：统一指针表
# ============================================================================
func _input(event: InputEvent) -> void:
	# 暂停 / 结算面板显示时，触摸完全交给 GUI（按钮需要完整的 down+up）
	if _paused or _finished:
		if event is InputEventScreenTouch and not event.pressed:
			if _ui_touches.has(event.index):
				_ui_touches.erase(event.index)
			else:
				_pointer_up(event.index)
		return
	if event is InputEventScreenTouch:
		var pos: Vector2 = event.position
		if event.pressed:
			if _should_ignore_press(pos):
				_ui_touches[event.index] = true
				return
			_pointer_down(event.index, pos)
			get_viewport().set_input_as_handled()
		else:
			if _ui_touches.has(event.index):
				_ui_touches.erase(event.index)
				return
			if _pointers.has(event.index):
				_pointer_up(event.index)
			get_viewport().set_input_as_handled()
	elif event is InputEventScreenDrag:
		if _ui_touches.has(event.index) or not _pointers.has(event.index):
			return
		_pointer_move(event.index, event.position, event.relative)
		get_viewport().set_input_as_handled()
	elif event is InputEventMouseButton and event.button_index == MOUSE_BUTTON_LEFT:
		if event.device == InputEvent.DEVICE_ID_EMULATION:
			return
		if event.pressed:
			if _should_ignore_press(event.position):
				return
			_pointer_down(MOUSE_POINTER, event.position)
			get_viewport().set_input_as_handled()
		else:
			if _pointers.has(MOUSE_POINTER):
				_pointer_up(MOUSE_POINTER)
				get_viewport().set_input_as_handled()
	elif event is InputEventMouseMotion:
		if event.device == InputEvent.DEVICE_ID_EMULATION:
			return
		if _pointers.has(MOUSE_POINTER):
			_pointer_move(MOUSE_POINTER, event.position, event.relative)


func _should_ignore_press(pos: Vector2) -> bool:
	if _finished:
		return true
	if _paused:
		return true
	if not _started and _song_time < -0.30:
		return true
	if _pause_btn.visible and _pause_btn.get_global_rect().has_point(pos):
		return true
	return false


func _pointer_down(pid: int, pos: Vector2, forced_lane: int = -1) -> void:
	if _finished:
		return
	if _paused or (_not_started_window()):
		return
	if _auto:
		return
	var lane := forced_lane if forced_lane >= 0 else _lane_at_x(pos.x)
	if _pointers.has(pid):
		# 同一个指针重复 down：先按抬起处理
		_pointer_up(pid)
	_pointers[pid] = {"lane": lane, "drag": 0.0}
	_press_lane(lane, pid)


func _not_started_window() -> bool:
	return (not _started) and _song_time < -0.30


func _pointer_up(pid: int) -> void:
	if not _pointers.has(pid):
		return
	var info: Dictionary = _pointers[pid]
	var lane: int = int(info.get("lane", 0))
	_pointers.erase(pid)
	# 只断开这个手指拥有的长条；同轨其他手指不受影响
	for n in _notes:
		if n["state"] == 1 and int(n["hold_owner"]) == pid:
			_break_hold(n)
	_flash[lane] = maxf(_flash[lane], 0.25)


func _pointer_move(pid: int, pos: Vector2, rel: Vector2) -> void:
	if not _pointers.has(pid):
		return
	var info: Dictionary = _pointers[pid]
	var cur_lane: int = int(info["lane"])
	# 上滑 = flick
	if rel.y < 0.0:
		info["drag"] = float(info.get("drag", 0.0)) + rel.y
		if float(info["drag"]) <= -_px(FLICK_DISTANCE):
			info["drag"] = 0.0
			_try_flick(cur_lane, pid)
	# 滑轨换轨（带滞回）
	var bottom := _track_width_at(_hit_y())
	var left := size.x * 0.5 - bottom * 0.5
	var lw := bottom / float(LANES)
	var raw_lane := clampi(int(floor((pos.x - left) / lw)), 0, LANES - 1)
	if raw_lane != cur_lane:
		var boundary_x := left + lw * float(maxi(cur_lane, raw_lane))
		var crossed := false
		if raw_lane > cur_lane:
			crossed = pos.x > boundary_x + lw * LANE_HYST
		else:
			crossed = pos.x < boundary_x - lw * LANE_HYST
		if crossed:
			# 旧轨：若正按住该轨长条则断开
			for n in _notes:
				if n["state"] == 1 and int(n["hold_owner"]) == pid and int(n["lane"]) == cur_lane:
					_break_hold(n)
			info["lane"] = raw_lane
			info["drag"] = 0.0
			_press_lane(raw_lane, pid)


func _press_lane(lane: int, pid: int) -> void:
	_flash[lane] = 1.0
	_hit_flash = 1.0
	_hit_flash_lane = lane
	if _paused or _finished or _not_started_window():
		return
	var best = null
	var best_dt := HIT_WINDOW + 1.0
	for n in _notes:
		if int(n["lane"]) != lane or int(n["state"]) != 0:
			continue
		var dt: float = absf(_song_time - float(n["t"]))
		if dt <= HIT_WINDOW and dt < best_dt:
			best_dt = dt
			best = n
	if best == null:
		# 空拍：只亮判定盘，不扣分
		_play_hit()
		return
	best["dt"] = _song_time - float(best["t"])
	if float(best["hold"]) > 0.0:
		best["state"] = 1
		best["hold_owner"] = pid
		_judge(best, best_dt)
	else:
		best["state"] = 2
		_judge(best, best_dt)


func _try_flick(lane: int, pid: int) -> void:
	# 上滑瞬间收掉自己正按住的长条（不加连击、不重复计分）
	for n in _notes:
		if n["state"] == 1 and int(n["hold_owner"]) == pid and int(n["lane"]) == lane:
			_finish_hold_success(n, true)
			_flash[lane] = 1.0
			return


func _unhandled_key_input(event: InputEvent) -> void:
	var key := event as InputEventKey
	if key == null or key.echo:
		return
	if key.pressed and key.keycode == KEY_ESCAPE:
		if _finished:
			return
		if _paused:
			_resume()
		else:
			_pause()
		return
	if key.pressed and key.keycode == KEY_R:
		if not _finished:
			_restart()
		return
	if _paused or _finished:
		return
	for i in range(LANES):
		if key.keycode == KEY_CODES[i]:
			var pid := KEY_POINTER_BASE + i
			if key.pressed:
				if not _keys_down.has(pid):
					_keys_down[pid] = true
					_pointer_down(pid, Vector2.ZERO, i)
			else:
				if _keys_down.has(pid):
					_keys_down.erase(pid)
					_pointer_up(pid)


func _notification(what: int) -> void:
	if what == NOTIFICATION_APPLICATION_FOCUS_OUT or what == NOTIFICATION_APPLICATION_PAUSED:
		if is_inside_tree() and _started and not _paused and not _finished:
			_pause()
	elif what == NOTIFICATION_WM_GO_BACK_REQUEST:
		if _finished:
			_exit_to("songs")
		elif _paused:
			_resume()
		elif _started:
			_pause()


# ============================================================================
#  主循环
# ============================================================================
func _physics_process(delta: float) -> void:
	if _paused:
		return
	if _finished:
		_update_effects(delta)
		return

	if not _started:
		_song_time = -LEAD_IN + float(Time.get_ticks_usec() - _lead_start_usec) / 1000000.0
		if _song_time >= 0.0:
			_song_time = 0.0
			_started = true
			if _player != null and _audio_ready:
				_player.play()
	else:
		if _player != null and _audio_ready and _player.playing:
			_song_time += delta
			var raw := _audio_time()
			var drift := raw - _song_time
			if absf(drift) > 0.35:
				_song_time = raw
			else:
				_song_time += drift * 0.1
		else:
			_song_time += delta

	_current_speed = lerpf(_current_speed, scroll_speed_multiplier, clampf(delta * 8.0, 0.0, 1.0))
	for i in range(LANES):
		_flash[i] = maxf(0.0, _flash[i] - delta * 5.0)
	_miss_flash = maxf(0.0, _miss_flash - delta * 2.2)
	_hit_flash = maxf(0.0, _hit_flash - delta * 4.5)
	_combo_pop = maxf(0.0, _combo_pop - delta * 5.0)
	_mult_pop = maxf(0.0, _mult_pop - delta * 4.0)

	if _started and _auto:
		_auto_play()
	if _input_test and _started:
		_run_input_test()

	_update_notes()
	_update_note_nodes()
	_update_pads()
	_update_effects(delta)
	_update_hud()

	if _dbg_pause_at > 0.0 and _started and _song_time >= _dbg_pause_at and not _paused:
		_dbg_pause_at = -1.0
		_pause()
	if _dbg_finish_at > 0.0 and _started and _song_time >= _dbg_finish_at and not _finished:
		_dbg_finish_at = -1.0
		_finish()
	if _started and _should_finish():
		_finish()
	elif _shot_path != "" and not _shot_taken and _song_time >= _shot_at:
		_shot_taken = true
		_take_screenshot()


func _audio_time() -> float:
	var t := _player.get_playback_position()
	t += AudioServer.get_time_since_last_mix()
	t -= AudioServer.get_output_latency()
	t += audio_offset
	return maxf(-1.0, t)


var _panel_shot_t := 0.0

func _process(delta: float) -> void:
	# 暂停/结算面板显示后自动截图（调试用）
	if _shot_path != "" and not _shot_taken and (_paused or _finished):
		_panel_shot_t += delta
		if _panel_shot_t >= 0.45:
			_shot_taken = true
			_take_screenshot()


func _take_screenshot() -> void:
	await RenderingServer.frame_post_draw
	var img := get_viewport().get_texture().get_image()
	img.save_png(_shot_path)
	get_tree().quit()


func _should_finish() -> bool:
	if not _started or _notes.is_empty() or _last_note_end <= 0.0:
		return false
	if _song_time > _last_note_end + FINISH_TAIL:
		return true
	if _player != null and _player.playing:
		return false
	if _song_time < _last_note_end + 0.2:
		return false
	for n in _notes:
		if int(n["state"]) != 2:
			return false
	return true


func _auto_play() -> void:
	for n in _notes:
		if int(n["state"]) == 0 and _song_time >= float(n["t"]):
			n["dt"] = 0.0
			if float(n["hold"]) > 0.0:
				n["state"] = 1
				n["hold_owner"] = AUTO_POINTER
			else:
				n["state"] = 2
			_flash[int(n["lane"])] = 1.0
			_judge(n, 0.0)


# ============================================================================
#  判定
# ============================================================================
func _multiplier() -> int:
	if _combo >= MULT_X4:
		return 4
	if _combo >= MULT_X3:
		return 3
	if _combo >= MULT_X2:
		return 2
	return 1


func _grade_of(adt: float) -> String:
	if adt <= W_PERFECT:
		return "PERFECT"
	if adt <= W_GREAT:
		return "GREAT"
	return "GOOD"


func _points_of(grade: String) -> int:
	if grade == "PERFECT":
		return 100
	if grade == "GREAT":
		return 70
	return 40


func _judge(n, adt: float) -> void:
	var g := _grade_of(adt)
	_counts[g] = int(_counts[g]) + 1
	_combo += 1
	_max_combo = maxi(_max_combo, _combo)
	var mult := _multiplier()
	_score += _points_of(g) * mult
	_update_accuracy()
	_combo_pop = 1.0
	_mult_pop = 1.0
	var lane: int = int(n["lane"])
	var col: Color = GRADE_COLORS[g]
	_flash[lane] = 1.0
	_hit_flash = 1.0
	_hit_flash_lane = lane
	_play_hit()
	_vibrate(12)
	_spawn_glow(lane, col)
	_spawn_flame(lane)
	_show_popup(g, col)
	_refresh_fever()


func _miss(n) -> void:
	n["state"] = 2
	n["hold_owner"] = -1
	_counts["MISS"] = int(_counts["MISS"]) + 1
	_combo = 0
	_miss_flash = 1.0
	_show_popup("MISS", GRADE_COLORS["MISS"])
	_update_accuracy()
	_refresh_fever()


func _break_hold(n) -> void:
	if int(n["state"]) != 1:
		return
	n["state"] = 2
	n["hold_owner"] = -1
	_counts["MISS"] = int(_counts["MISS"]) + 1
	_combo = 0
	_miss_flash = 1.0
	_show_popup("MISS", GRADE_COLORS["MISS"])
	_update_accuracy()
	_refresh_fever()


func _finish_hold_success(n, flicked: bool = false) -> void:
	if int(n["state"]) != 1:
		return
	n["state"] = 2
	n["hold_owner"] = -1
	# 尾段奖励分（不重复加连击/判定数）
	_score += (60 if flicked else 40) * _multiplier()
	var lane: int = int(n["lane"])
	_spawn_glow(lane, Color("#8ef7c6"))
	_spawn_flame(lane)
	if flicked:
		_show_popup("PERFECT", GRADE_COLORS["PERFECT"])


func _update_accuracy() -> void:
	var total := 0
	for k in _counts:
		total += int(_counts[k])
	if total <= 0:
		_accuracy = 100.0
		return
	var weighted := float(_counts["PERFECT"]) * 1.0 + float(_counts["GREAT"]) * 0.7 + float(_counts["GOOD"]) * 0.4
	_accuracy = weighted / float(total) * 100.0


func _refresh_fever() -> void:
	var want := _combo >= FEVER_COMBO
	if want == _fever_active:
		return
	_fever_active = want
	for n in _notes:
		if n["node"] != null and n["node"].has_method("set_note_texture"):
			n["node"].set_note_texture(_texture_for(n))


func _texture_for(n) -> Texture2D:
	if _fever_active and _note_fever_tex != null:
		return _note_fever_tex
	if _note_tex.is_empty():
		return null
	return _note_tex[int(n.get("tex", 0)) % _note_tex.size()]


# ============================================================================
#  音符状态机 / 节点
# ============================================================================
func _update_notes() -> void:
	for n in _notes:
		var st: int = int(n["state"])
		if st == 0:
			if _song_time > float(n["t"]) + HIT_WINDOW:
				_miss(n)
		elif st == 1:
			if _song_time >= float(n["end_t"]):
				_finish_hold_success(n, false)
			else:
				var owner: int = int(n["hold_owner"])
				if owner >= 0 and not _pointers.has(owner):
					_break_hold(n)


func _prewarm_notes(count: int) -> void:
	if _note_scene == null:
		return
	for i in count:
		var node: Node2D = _note_scene.instantiate()
		node.visible = false
		_note_layer.add_child(node)
		_note_pool.append(node)


func _spawn_note(n) -> Node2D:
	var node: Node2D = null
	if not _note_pool.is_empty():
		node = _note_pool.pop_back()
	else:
		node = _note_scene.instantiate()
		_note_layer.add_child(node)
	if node.has_method("set_note_texture"):
		node.set_note_texture(_texture_for(n))
	if node.has_method("set_mirror"):
		node.set_mirror(int(n["lane"]) >= LANES / 2)
	node.visible = true
	return node


func _release_note(node: Node2D) -> void:
	if node == null:
		return
	node.visible = false
	if not _note_pool.has(node):
		_note_pool.append(node)


func _get_tail(n) -> Line2D:
	if n["tail"] != null:
		return n["tail"]
	var t: Line2D = null
	if not _tail_pool.is_empty():
		t = _tail_pool.pop_back()
	else:
		t = Line2D.new()
		t.begin_cap_mode = Line2D.LINE_CAP_ROUND
		t.end_cap_mode = Line2D.LINE_CAP_ROUND
		t.antialiased = true
		t.z_index = -1
		_note_layer.add_child(t)
		_all_tails.append(t)
	t.visible = true
	n["tail"] = t
	return t


func _free_tail(n) -> void:
	var t = n["tail"]
	if t != null:
		t.visible = false
		_tail_pool.append(t)
		n["tail"] = null


func _update_note_nodes() -> void:
	var speed := _note_speed()
	var hy := _hit_y()
	for t in _all_tails:
		t.visible = false
	for n in _notes:
		var st: int = int(n["state"])
		var lane: int = int(n["lane"])
		if st == 2:
			if n["node"] != null:
				_release_note(n["node"])
				n["node"] = null
			_free_tail(n)
			continue
		var col: Color = Color("#ffd75e") if _fever_active else LANE_COLORS[lane]
		if st == 1:
			if n["node"] != null:
				n["node"].visible = false
			var remain: float = maxf(0.0, float(n["end_t"]) - _song_time)
			var top_y := hy - remain * speed
			var tail := _get_tail(n)
			tail.points = PackedVector2Array([_lane_point(top_y, lane), _lane_point(hy, lane)])
			tail.width = _lane_width_at(hy) * 0.46
			tail.default_color = Color(col.r, col.g, col.b, 0.78)
			continue
		# 等待状态
		var y: float = hy - (float(n["t"]) - _song_time) * speed
		if y < -90.0:
			if n["node"] != null:
				n["node"].visible = false
			continue
		if y > size.y + 140.0:
			if n["node"] != null:
				n["node"].visible = false
			continue
		if n["node"] == null:
			n["node"] = _spawn_note(n)
		var nd: Node2D = n["node"]
		nd.position = _lane_point(y, lane)
		nd.set_note_diameter(_lane_width_at(y) * 0.90)
		if nd.has_method("set_note_texture"):
			nd.set_note_texture(_texture_for(n))
		if nd.has_method("set_mirror"):
			nd.set_mirror(lane >= LANES / 2)
		nd.visible = (y >= -20.0)
		if float(n["hold"]) > 0.0:
			var tail_len: float = float(n["hold"]) * speed
			var t_top := y - tail_len
			var tail2 := _get_tail(n)
			tail2.points = PackedVector2Array([_lane_point(maxf(t_top, -120.0), lane), _lane_point(y, lane)])
			tail2.width = _lane_width_at(y) * 0.44
			tail2.default_color = Color(col.r, col.g, col.b, 0.55)


func _lane_is_active(lane: int) -> bool:
	if _flash[lane] > 0.05:
		return true
	for pid in _pointers:
		if int(_pointers[pid]["lane"]) == lane:
			return true
	for n in _notes:
		if int(n["state"]) == 1 and int(n["lane"]) == lane:
			return true
	return false


func _update_pads() -> void:
	var pad_d := _lane_width_at(_hit_y()) * PAD_SIZE_RATIO
	for i in range(LANES):
		var active := _lane_is_active(i)
		var want: Texture2D = _pad_press if active else _pad_idle
		if want != null and _pads[i].texture != want:
			_pads[i].texture = want
		var fl: float = _flash[i]
		var base := pad_d / maxf(1.0, float(_pads[i].texture.get_width())) if _pads[i].texture != null else 0.1
		_pads[i].scale = Vector2.ONE * base * (1.0 + 0.07 * fl)
		# 原版判定盘保持黑白原色，不随轨道换色
		_pads[i].modulate = Color(1, 1, 1, 1)
	# 不绘制横向判定线，按压反馈由判定盘与像素火焰承担


# ============================================================================
#  特效：火焰(4帧) / 光晕 / 飘字
# ============================================================================
func _spawn_flame(lane: int) -> void:
	if _flame_tex.is_empty():
		return
	var idx := -1
	for i in _flames.size():
		if _flame_age[i] < 0.0:
			idx = i
			break
	if idx < 0:
		idx = 0
	_flame_age[idx] = 0.0
	_flame_lane[idx] = lane
	var pad_d := _lane_width_at(_hit_y()) * PAD_SIZE_RATIO
	# 360x520 原版风能量特效：底部完整圆形光座（直径 260px）与判定盘重合，光柱/光带向上喷发
	_flame_scale[idx] = pad_d * (1.12 if _fever_active else 1.04) / 390.0
	var s: Sprite2D = _flames[idx]
	s.texture = _flame_tex[0]
	s.flip_h = false
	s.scale = Vector2(_flame_scale[idx], _flame_scale[idx])
	s.position = _lane_point(_hit_y(), lane) + Vector2(0.0, -168.0 * _flame_scale[idx])
	s.visible = true
	_spawn_sparks(lane, 42 if _fever_active else 30)


func _spawn_sparks(lane: int, count: int) -> void:
	if _spark_tex == null or _sparks.is_empty():
		return
	var pad_d := _lane_width_at(_hit_y()) * PAD_SIZE_RATIO
	var center := _lane_point(_hit_y(), lane)
	var palette := [Color("#ffffff"), Color("#fff3a8"), Color("#ffd21a"), Color("#ffe666"), Color("#fffbe0")]
	for k in count:
		var idx := -1
		for i in _sparks.size():
			if _spark_age[i] < 0.0:
				idx = i
				break
		if idx < 0:
			break
		_spark_age[idx] = 0.0
		_spark_life[idx] = randf_range(0.46, 0.95)
		var soff: Vector2
		var mode := randf()
		if mode < 0.42:
			# 整个圆盘面内（含下半部分）随机升起的光粒
			var ang := randf() * TAU
			var rr := sqrt(randf()) * 0.44 * pad_d
			soff = Vector2(cos(ang) * rr, sin(ang) * rr)
		elif mode < 0.70:
			# 贴合判定盘整圈圆周的粒子（上下左右都覆盖）
			var ang2 := randf() * TAU
			var rr2 := randf_range(0.39, 0.49) * pad_d
			soff = Vector2(cos(ang2) * rr2, sin(ang2) * rr2)
		else:
			# 光柱中段已有悬停光粒
			var hh := randf()
			soff = Vector2(randf_range(-0.34, 0.34) * pad_d * (1.0 - 0.42 * hh), -hh * 1.25 * pad_d)
		_spark_pos[idx] = center + soff
		_spark_vel[idx] = Vector2(
			randf_range(-0.50, 0.50) * pad_d,
			randf_range(-2.45, -0.95) * pad_d)
		_spark_scale[idx] = randf_range(0.07, 0.24) * pad_d / 128.0
		_spark_alpha[idx] = randf_range(0.55, 1.0)
		_spark_phase[idx] = randf() * TAU
		var c: Color = palette[randi() % palette.size()]
		var sp: Sprite2D = _sparks[idx]
		sp.modulate = Color(c.r, c.g, c.b, _spark_alpha[idx])
		sp.position = _spark_pos[idx]
		sp.scale = Vector2.ONE * _spark_scale[idx]
		sp.visible = true


func _spawn_glow(lane: int, color: Color) -> void:
	var idx := -1
	for i in _glows.size():
		if _glow_age[i] < 0.0:
			idx = i
			break
	if idx < 0:
		idx = randi() % _glows.size()
	_glow_age[idx] = 0.0
	_glow_lane[idx] = lane
	var s: Sprite2D = _glows[idx]
	s.position = _lane_point(_hit_y(), lane)
	s.modulate = Color(color.r, color.g, color.b, 0.9)
	s.visible = true


func _show_popup(text_value: String, color: Color) -> void:
	# 居中的单个判定字：每次命中直接刷新文字/颜色/生命，不按轨道分裂
	if _center_pop == null:
		return
	_center_pop.text = text_value
	_center_pop.add_theme_color_override("font_color", color)
	_center_pop.visible = true
	_center_pop.modulate.a = 1.0
	_center_pop_life = _center_pop_max
	_center_pop.pivot_offset = Vector2(size.x * 0.5, _px(30.0))


func _update_effects(delta: float) -> void:
	var pad_d := _lane_width_at(_hit_y()) * PAD_SIZE_RATIO
	# 光粒粒子
	for i in _sparks.size():
		if _spark_age[i] < 0.0:
			continue
		var sage: float = float(_spark_age[i]) + delta
		_spark_age[i] = sage
		var slife: float = float(_spark_life[i])
		if sage >= slife:
			_spark_age[i] = -1.0
			_sparks[i].visible = false
			continue
		var st: float = sage / slife
		var pv: Vector2 = _spark_vel[i]
		pv.y -= pad_d * 0.55 * delta
		pv.x *= pow(0.25, delta)
		_spark_vel[i] = pv
		var pp: Vector2 = _spark_pos[i] + pv * delta
		_spark_pos[i] = pp
		var sp: Sprite2D = _sparks[i]
		sp.position = pp
		# 粒子先胀后缩，带一点闪烁
		var pulse: float = 0.78 + 0.28 * sin(sage * 22.0 + float(_spark_phase[i]))
		var ss: float = float(_spark_scale[i]) * (1.15 - 0.45 * st) * pulse
		sp.scale = Vector2(ss, ss)
		var sa: float = float(_spark_alpha[i]) * pow(1.0 - st, 1.15)
		sp.modulate.a = clampf(sa, 0.0, 1.0)
	# 火焰
	for i in _flames.size():
		if _flame_age[i] < 0.0:
			continue
		_flame_age[i] = float(_flame_age[i]) + delta
		var age: float = _flame_age[i]
		if age >= _flame_dur:
			_flame_age[i] = -1.0
			_flames[i].visible = false
			continue
		var nframes := maxi(1, _flame_tex.size())
		var fr := clampi(int(age / (_flame_dur / float(nframes))), 0, nframes - 1)
		var s: Sprite2D = _flames[i]
		s.texture = _flame_tex[fr]
		var lane: int = _flame_lane[i]
		var hy := _hit_y()
		var sc: float = _flame_scale[i] * (1.0 + 0.035 * float(fr))
		s.scale = Vector2(sc, sc)
		# 以圆形光座圆心为锚点缩放/上浮，光座始终与判定盘重合
		s.position = _lane_point(hy, lane) + Vector2(0.0, -168.0 * sc - pad_d * 0.012 * float(fr))
		var a := 1.0 if age < _flame_dur * 0.60 else clampf(1.0 - (age - _flame_dur * 0.60) / (_flame_dur * 0.40), 0.0, 1.0)
		s.modulate = Color(1, 1, 1, a)
	# 光晕
	for i in _glows.size():
		if _glow_age[i] < 0.0:
			continue
		_glow_age[i] = float(_glow_age[i]) + delta
		var a2: float = float(_glow_age[i])
		if a2 >= _glow_life:
			_glow_age[i] = -1.0
			_glows[i].visible = false
			continue
		var t: float = a2 / _glow_life
		var g: Sprite2D = _glows[i]
		var base := pad_d * lerpf(1.0, 2.5, t) / 256.0
		g.scale = Vector2(base, base)
		g.modulate.a = 0.85 * (1.0 - t)
	# 居中判定字：弹出放大 -> 回落 -> 末尾淡出
	if _center_pop != null and _center_pop_life > 0.0:
		_center_pop_life -= delta
		if _center_pop_life <= 0.0:
			_center_pop.visible = false
		else:
			var lt: float = 1.0 - _center_pop_life / _center_pop_max
			var sc: float = 1.0 + 0.30 * maxf(0.0, 1.0 - lt * 5.0)
			_center_pop.scale = Vector2(sc, sc)
			_center_pop.modulate.a = clampf(1.0 - (lt - 0.62) / 0.38, 0.0, 1.0)
			_center_pop.position.y = size.y * 0.5 - _px(30.0) - _px(10.0) * lt


func _update_hud() -> void:
	_score_label.text = "%07d" % _score
	var total_sec := maxf(0.0, _last_note_end)
	var cur := clampf(maxf(0.0, _song_time), 0.0, total_sec)
	_time_label.text = "%s / %s" % [GameConfig.format_time(cur), GameConfig.format_time(total_sec)]
	_combo_cap.modulate = Color(1, 1, 1, 1.0 if _combo >= 10 else 0.55)
	_combo_num.text = str(_combo) if _combo >= 2 else ""
	var mult := _multiplier()
	if mult >= 2:
		_mult_label.text = "X%d" % mult
		_mult_label.add_theme_color_override("font_color", Color("#ffd75e") if mult >= 4 else Color("#ff5fb0"))
	else:
		_mult_label.text = ""
	_acc_label.text = "%d%%" % int(round(_accuracy))
	if _accuracy >= 99.5:
		_acc_label.add_theme_color_override("font_color", Color("#c8efff"))
	elif _accuracy >= 90.0:
		_acc_label.add_theme_color_override("font_color", Color("#9ef0c8"))
	elif _accuracy >= 75.0:
		_acc_label.add_theme_color_override("font_color", Color("#ffe08a"))
	else:
		_acc_label.add_theme_color_override("font_color", Color("#ff8fa3"))
	# 爆气背景淡入淡出
	_fever_mix = move_toward(_fever_mix, 1.0 if _fever_active else 0.0, get_physics_process_delta_time() * 3.0)
	_fever_bg.modulate = Color(1, 1, 1, _fever_mix)
	_tint.color = Color(0.012, 0.018, 0.04, lerpf(0.56, 0.24, _fever_mix))
	_fever_banner.visible = _fever_active
	if _fever_active:
		_fever_banner.modulate.a = 0.75 + 0.25 * sin(float(Time.get_ticks_msec()) * 0.012)
	# 连击 / 倍率弹跳
	_combo_num.scale = Vector2.ONE * (1.0 + 0.20 * _combo_pop)
	_mult_label.scale = Vector2.ONE * (1.0 + 0.20 * _mult_pop)
	# 漏键红边
	var ma: float = _miss_flash * 0.38
	for r in _miss_edges:
		r.color = Color(1, 0.12, 0.25, ma)
	# 倒计时
	if not _started and _song_time < -0.02:
		_countdown_label.visible = true
		var num := int(ceil(-_song_time))
		_countdown_label.text = str(clampi(num, 1, 3))
		var frac: float = (-_song_time) - floor(-_song_time + 0.0001) + 0.0001
		_countdown_label.modulate.a = clampf(frac * 1.6, 0.25, 1.0)
		var base_sz := int(_px(84.0)) * (1.0 + 0.18 * (1.0 - frac))
		_countdown_label.add_theme_font_size_override("font_size", base_sz)
	elif _started and _song_time < 0.55:
		_countdown_label.visible = true
		_countdown_label.text = "GO!"
		_countdown_label.add_theme_font_size_override("font_size", int(_px(76.0)))
		_countdown_label.modulate.a = clampf(1.0 - (_song_time - 0.05) / 0.5, 0.0, 1.0)
		_countdown_label.add_theme_color_override("font_color", Color("#7ff0ff"))
	else:
		_countdown_label.visible = false
		_countdown_label.modulate.a = 1.0
		_countdown_label.add_theme_color_override("font_color", Color("#ffffff"))
	_countdown_label.pivot_offset = Vector2(size.x * 0.5, _px(95.0))


# ============================================================================
#  暂停 / 重开 / 结算 / 退出
# ============================================================================
func _pause() -> void:
	if _paused or _finished:
		return
	_paused = true
	if _player != null:
		_player.stream_paused = true
	_speed_slider.set_value_no_signal(scroll_speed_multiplier)
	_speed_label.text = "下落速度  %.1f" % scroll_speed_multiplier
	_offset_slider.set_value_no_signal(audio_offset)
	_offset_label.text = "判定延迟  %+.2fs" % audio_offset
	_vib_toggle.set_pressed_no_signal(GameConfig.vibrate_enabled)
	_pause_panel.visible = true


func _resume() -> void:
	if not _paused:
		return
	_paused = false
	if _player != null:
		_player.stream_paused = false
	# 暂停期间抬起的手指已经从 _pointers 移除：其按住的长条按断连处理
	for n in _notes:
		if int(n["state"]) == 1 and int(n["hold_owner"]) >= 0 and not _pointers.has(int(n["hold_owner"])):
			_break_hold(n)
	_pause_panel.visible = false


func _restart() -> void:
	_pause_panel.visible = false
	_result_panel.visible = false
	_restart_state()


func _exit_to(target: String) -> void:
	if _player != null:
		_player.stop()
	exit_requested.emit(target)


func _finish() -> void:
	if _finished:
		return
	_finished = true
	if _player != null:
		_player.stop()
	_pause_panel.visible = false
	_pause_btn.visible = false
	_pause_btn.release_focus()
	var grade := "C"
	var gcol := Color("#c0c8d8")
	if _accuracy >= 99.5 and int(_counts["MISS"]) == 0:
		grade = "SS"
		gcol = Color("#ffe27a")
	elif _accuracy >= 95.0:
		grade = "S"
		gcol = Color("#ffd75e")
	elif _accuracy >= 90.0:
		grade = "A"
		gcol = Color("#7fe6ff")
	elif _accuracy >= 80.0:
		grade = "B"
		gcol = Color("#8ef7c6")
	var full_combo: bool = int(_counts["MISS"]) == 0 and _notes.size() > 0
	var is_new: bool = GameConfig.record_result(_folder, _difficulty, _score, _accuracy, _max_combo, grade, full_combo)
	_res_title.text = "%s  ·  %s" % [_song_title, _difficulty]
	_res_grade.text = grade
	_res_grade.add_theme_color_override("font_color", gcol)
	_res_new.text = ("★ 刷新最高分！" if is_new else "") + ("    FULL COMBO!" if full_combo else "")
	_res_score.text = "%07d" % _score
	var extra := "" if audio_offset == 0.0 else ""
	_res_stats.text = "最大连击  %d      准确率  %.1f%%%s" % [_max_combo, _accuracy, extra]
	_res_counts.text = "PERFECT %d    GREAT %d    GOOD %d    MISS %d" % [
		int(_counts["PERFECT"]), int(_counts["GREAT"]), int(_counts["GOOD"]), int(_counts["MISS"])]
	_result_panel.visible = true


func _restart_state() -> void:
	for n in _notes:
		if n["node"] != null:
			_release_note(n["node"])
			n["node"] = null
		_free_tail(n)
		n["state"] = 0
		n["dt"] = 0.0
		n["hold_owner"] = -1
	for i in _flames.size():
		_flame_age[i] = -1.0
		_flames[i].visible = false
	for i in _glows.size():
		_glow_age[i] = -1.0
		_glows[i].visible = false
	for i in _sparks.size():
		_spark_age[i] = -1.0
		_sparks[i].visible = false
	_center_pop_life = 0.0
	if _center_pop != null:
		_center_pop.visible = false
	_pointers.clear()
	_keys_down.clear()
	_ui_touches.clear()
	_song_time = -LEAD_IN
	_lead_start_usec = Time.get_ticks_usec()
	_started = false
	_paused = false
	_finished = false
	_score = 0
	_combo = 0
	_max_combo = 0
	_counts = {"PERFECT": 0, "GREAT": 0, "GOOD": 0, "MISS": 0}
	_accuracy = 100.0
	_fever_active = false
	_fever_mix = 0.0
	_miss_flash = 0.0
	_hit_flash = 0.0
	_combo_pop = 0.0
	_mult_pop = 0.0
	_current_speed = scroll_speed_multiplier
	for i in range(LANES):
		_flash[i] = 0.0
	if _fever_bg != null:
		_fever_bg.modulate = Color(1, 1, 1, 0)
	if _player != null:
		_player.stop()
		_player.stream_paused = false
		_player.volume_db = linear_to_db(maxf(0.0001, GameConfig.music_volume))
	if _pause_panel != null:
		_pause_panel.visible = false
	if _result_panel != null:
		_result_panel.visible = false
	if _pause_btn != null:
		_pause_btn.visible = true
	if _countdown_label != null:
		_countdown_label.visible = true
	_countdown_label.add_theme_color_override("font_color", Color("#ffffff"))
	_update_hud()


func _on_speed_changed(value: float) -> void:
	if not _paused:
		return
	scroll_speed_multiplier = value
	GameConfig.scroll_speed_multiplier = value
	GameConfig.save_settings()
	_speed_label.text = "下落速度  %.1f" % value


func _on_offset_changed(value: float) -> void:
	if not _paused:
		return
	audio_offset = clampf(value, -0.2, 0.2)
	GameConfig.audio_offset = audio_offset
	GameConfig.save_settings()
	_offset_label.text = "判定延迟  %+.2fs" % audio_offset


func _on_vib_toggled(on: bool) -> void:
	GameConfig.vibrate_enabled = on
	GameConfig.save_settings()
	if on:
		_vibrate(20)

# ============================================================================
#  输入逻辑自测（仅 --input-test 调试参数启用）
# ============================================================================
func _setup_input_test() -> void:
	_notes.clear()
	var defs := [
		[1.0, 0, 0.0], [1.0, 1, 0.0], [1.0, 2, 0.0],
		[1.5, 3, 0.0],
		[2.0, 0, 1.0],
		[4.0, 1, 0.0],
		[4.45, 3, 0.0],
		[5.0, 2, 1.5],
		[6.0, 0, 0.0], [6.0, 1, 0.0], [6.0, 2, 0.0], [6.0, 3, 0.0],
	]
	for d in defs:
		_notes.append({"t": d[0], "lane": d[1], "hold": d[2], "end_t": d[0] + d[2], "state": 0, "dt": 0.0, "node": null, "tail": null, "hold_owner": -1})
	_last_note_end = 7.5
	_test_actions.clear()
	_test_idx = 0
	_test_fails.clear()
	var lx := func(lane: int) -> float: return _lane_point(_hit_y(), lane).x
	# 1) 三指同时点 0/1/2 轨
	_test_actions.append({"at": 1.0, "fn": func(): _pointer_down(0, Vector2(lx.call(0), 600)); _pointer_down(1, Vector2(lx.call(1), 600)); _pointer_down(2, Vector2(lx.call(2), 600))})
	_test_actions.append({"at": 1.02, "fn": func(): _test_expect("3指同时按下后 combo==3", _combo == 3); _pointer_up(0); _pointer_up(1); _pointer_up(2)})
	# 2) 第四指 3 轨
	_test_actions.append({"at": 1.5, "fn": func(): _pointer_down(3, Vector2(lx.call(3), 600))})
	_test_actions.append({"at": 1.52, "fn": func(): _test_expect("3轨单击 combo==4", _combo == 4); _pointer_up(3)})
	# 3) 长条：A 按住，B 同轨按下再抬起不应断开
	_test_actions.append({"at": 2.0, "fn": func(): _pointer_down(10, Vector2(lx.call(0), 600))})
	_test_actions.append({"at": 2.3, "fn": func(): _pointer_down(11, Vector2(lx.call(0), 600))})
	_test_actions.append({"at": 2.4, "fn": func(): _pointer_up(11)})
	_test_actions.append({"at": 2.42, "fn": func(): _test_expect("同轨另一指点按抬起不影响 Hold", _combo == 5 and _find_hold_state(2.0) == 1)})
	_test_actions.append({"at": 3.05, "fn": func(): _test_expect("Hold 按住到尾完成 无MISS", int(_counts["MISS"]) == 0); _pointer_up(10)})
	# 4) 先点掉 4.0 的 1 轨 tap；随后空按 1 轨并滑到 3 轨，命中 3 轨 t=4.45 的 tap
	_test_actions.append({"at": 4.0, "fn": func(): _pointer_down(19, Vector2(lx.call(1), 600))})
	_test_actions.append({"at": 4.02, "fn": func(): _pointer_up(19)})
	_test_actions.append({"at": 4.30, "fn": func(): _pointer_down(20, Vector2(lx.call(1), 600))})
	_test_actions.append({"at": 4.42, "fn": func(): _pointer_move(20, Vector2(lx.call(3), 600), Vector2(lx.call(3) - lx.call(1), 0.0))})
	_test_actions.append({"at": 4.50, "fn": func(): _test_expect("1轨滑到3轨触发新轨点击 combo==7 (combo=%d counts=%s)" % [_combo, str(_counts)], _combo == 7); _pointer_up(20)})
	# 5) 按住 Hold 时滑出轨道 => 断连 MISS
	_test_actions.append({"at": 5.0, "fn": func(): _pointer_down(30, Vector2(lx.call(2), 600))})
	_test_actions.append({"at": 5.25, "fn": func(): _pointer_move(30, Vector2(lx.call(3), 600), Vector2(lx.call(3) - lx.call(2), 0.0))})
	_test_actions.append({"at": 5.3, "fn": func(): _test_expect("按住Hold滑出轨道 => 断连并记MISS (combo=%d counts=%s states=%s)" % [_combo, str(_counts), str(_notes.map(func(n): return int(n["state"])))], _combo == 0 and int(_counts["MISS"]) == 1); _pointer_up(30)})
	# 6) 四指同时点 4 轨
	_test_actions.append({"at": 6.0, "fn": func(): for i in 4: _pointer_down(40 + i, Vector2(lx.call(i), 600))})
	_test_actions.append({"at": 6.03, "fn": func(): _test_expect("四指同时按下 4 轨全中 combo==4", _combo == 4); for i in 4: _pointer_up(40 + i)})
	_test_actions.append({"at": 6.5, "fn": func(): _finish_input_test()})


func _find_hold_state(t: float) -> int:
	for n in _notes:
		if absf(float(n["t"]) - t) < 0.01 and float(n["hold"]) > 0.0:
			return int(n["state"])
	return -1


func _test_expect(msg: String, ok: bool) -> void:
	print(("PASS  " if ok else "FAIL  ") + msg)
	if not ok:
		_test_fails.append(msg)


func _run_input_test() -> void:
	while _test_idx < _test_actions.size() and _song_time >= float(_test_actions[_test_idx]["at"]):
		var fn: Callable = _test_actions[_test_idx]["fn"]
		_test_idx += 1
		fn.call()


func _finish_input_test() -> void:
	print("INPUT_TEST_RESULT: ", "ALL PASS" if _test_fails.is_empty() else ("FAILS=" + str(_test_fails)))
	get_tree().quit(0 if _test_fails.is_empty() else 1)

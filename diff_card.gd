extends Button

signal card_pressed(diff_name: String)

# 自创风格的难度卡：黑底霓虹描边 + 星级 / 音符数 / 最佳成绩

var stars: int = 1
var _diff_name := ""
var _notes_count := 0
var _od := 0.0
var _duration := 0.0
var _best: Dictionary = {}
var _font_bold: Font
var _font_reg: Font

const STAR_COLORS := {
	1: Color("#7ef0c8"),
	2: Color("#66d8ff"),
	3: Color("#7fa8ff"),
	4: Color("#ff6fb5"),
	5: Color("#ffd75e"),
}


func _ready() -> void:
	focus_mode = Control.FOCUS_NONE
	custom_minimum_size = Vector2(360, 172)
	size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_font_bold = load("res://assets/fonts/NotoSansSC-Bold.otf")
	_font_reg = load("res://assets/fonts/NotoSansSC-Regular.otf")
	_apply_style()
	pressed.connect(func(): card_pressed.emit(_diff_name))
	_apply()


func setup(entry: Dictionary, best: Dictionary = {}) -> void:
	_diff_name = str(entry.get("name", "Unknown"))
	stars = clampi(int(entry.get("stars", 1)), 1, 5)
	_notes_count = int(entry.get("notes_count", 0))
	_od = float(entry.get("od", 0.0))
	_duration = float(entry.get("duration", 0.0))
	_best = best
	if is_node_ready():
		_apply()


func _apply_style() -> void:
	var c: Color = STAR_COLORS.get(stars, STAR_COLORS[1])
	var normal := StyleBoxFlat.new()
	normal.bg_color = Color(0.04, 0.075, 0.16, 0.94)
	normal.set_corner_radius_all(20)
	normal.set_border_width_all(2)
	normal.border_color = Color(c.r, c.g, c.b, 0.42)
	normal.shadow_color = Color(c.r, c.g, c.b, 0.12)
	normal.shadow_size = 8
	var hover := normal.duplicate()
	hover.bg_color = Color(0.08, 0.15, 0.30, 0.94)
	hover.border_color = Color(c.r, c.g, c.b, 0.95)
	hover.shadow_color = Color(c.r, c.g, c.b, 0.35)
	hover.shadow_size = 14
	var pressed_box := normal.duplicate()
	pressed_box.bg_color = Color(0.03, 0.05, 0.11, 0.95)
	add_theme_stylebox_override("normal", normal)
	add_theme_stylebox_override("hover", hover)
	add_theme_stylebox_override("pressed", pressed_box)
	add_theme_stylebox_override("focus", StyleBoxEmpty.new())


func _mk(text_value: String, size: int, color: Color, bold: bool = false, align: int = HORIZONTAL_ALIGNMENT_LEFT) -> Label:
	var l := Label.new()
	l.text = text_value
	l.add_theme_font_override("font", _font_bold if bold else _font_reg)
	l.add_theme_font_size_override("font_size", size)
	l.add_theme_color_override("font_color", color)
	l.horizontal_alignment = align
	l.mouse_filter = Control.MOUSE_FILTER_IGNORE
	return l


func _apply() -> void:
	if not is_node_ready():
		return
	for c in get_children():
		c.queue_free()
	var c: Color = STAR_COLORS.get(stars, STAR_COLORS[1])
	var m := MarginContainer.new()
	m.mouse_filter = Control.MOUSE_FILTER_IGNORE
	m.add_theme_constant_override("margin_left", 22)
	m.add_theme_constant_override("margin_right", 22)
	m.add_theme_constant_override("margin_top", 14)
	m.add_theme_constant_override("margin_bottom", 14)
	add_child(m)
	m.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)

	var v := VBoxContainer.new()
	v.mouse_filter = Control.MOUSE_FILTER_IGNORE
	v.add_theme_constant_override("separation", 4)
	m.add_child(v)

	var top := HBoxContainer.new()
	top.mouse_filter = Control.MOUSE_FILTER_IGNORE
	v.add_child(top)
	var name_l := _mk(_diff_name, 24, Color("#f2f8ff"), true)
	name_l.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	name_l.clip_text = true
	name_l.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
	top.add_child(name_l)
	var lv := _mk("Lv.%d" % stars, 20, c, true)
	top.add_child(lv)

	var star_text := ""
	for i in 5:
		star_text += "★" if i < stars else "☆"
	var stars_l := _mk(star_text, 24, Color("#ffd75e"), false)
	v.add_child(stars_l)

	var info := _mk("%d 音符  ·  OD %.1f" % [_notes_count, _od], 16, Color("#9db8d9"), false)
	v.add_child(info)

	var best_text := "尚未挑战"
	var best_col := Color("#6d86a6")
	if not _best.is_empty():
		best_text = "最佳 %07d   %s" % [int(_best.get("score", 0)), str(_best.get("grade", ""))]
		best_col = Color("#8ef7c6")
	var best_l := _mk(best_text, 17, best_col, true)
	v.add_child(best_l)

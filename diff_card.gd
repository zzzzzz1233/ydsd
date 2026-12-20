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
	custom_minimum_size = Vector2(360, 150)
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


func _style_tex(name: String, tint: Color = Color(1, 1, 1, 1)) -> StyleBoxTexture:
	var sb := StyleBoxTexture.new()
	sb.texture = load("res://assets/ui/" + name)
	sb.texture_margin_left = 26.0
	sb.texture_margin_right = 26.0
	sb.texture_margin_top = 26.0
	sb.texture_margin_bottom = 26.0
	sb.content_margin_left = 38.0
	sb.content_margin_right = 28.0
	sb.content_margin_top = 24.0
	sb.content_margin_bottom = 18.0
	sb.modulate_color = tint
	sb.axis_stretch_horizontal = StyleBoxTexture.AXIS_STRETCH_MODE_STRETCH
	sb.axis_stretch_vertical = StyleBoxTexture.AXIS_STRETCH_MODE_STRETCH
	return sb


func _apply_style() -> void:
	var normal := _style_tex("card.png")
	var hover := _style_tex("card.png", Color(1.28, 1.38, 1.55, 1))
	var pressed_box := _style_tex("card.png", Color(0.78, 0.84, 0.92, 1))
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
	# 左侧粗能量条（按星级配色）
	var bar := ColorRect.new()
	bar.color = c
	bar.mouse_filter = Control.MOUSE_FILTER_IGNORE
	bar.anchor_top = 0.0
	bar.anchor_bottom = 1.0
	bar.offset_left = 13
	bar.offset_right = 20
	bar.offset_top = 18
	bar.offset_bottom = -18
	add_child(bar)
	var m := MarginContainer.new()
	m.mouse_filter = Control.MOUSE_FILTER_IGNORE
	m.add_theme_constant_override("margin_left", 42)
	m.add_theme_constant_override("margin_right", 28)
	m.add_theme_constant_override("margin_top", 20)
	m.add_theme_constant_override("margin_bottom", 14)
	add_child(m)
	m.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)

	var v := VBoxContainer.new()
	v.mouse_filter = Control.MOUSE_FILTER_IGNORE
	v.alignment = BoxContainer.ALIGNMENT_CENTER
	v.add_theme_constant_override("separation", 4)
	m.add_child(v)

	var top := HBoxContainer.new()
	top.mouse_filter = Control.MOUSE_FILTER_IGNORE
	v.add_child(top)
	var name_l := _mk(_diff_name, 25, Color("#f4fff6"), true)
	name_l.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	name_l.clip_text = true
	name_l.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
	top.add_child(name_l)
	var lv := _mk("Lv.%d" % stars, 21, c, true)
	top.add_child(lv)

	var star_text := ""
	for i in 5:
		star_text += "★" if i < stars else "☆"
	var stars_l := _mk(star_text, 24, Color("#ffd75e"), false)
	v.add_child(stars_l)

	if not _best.is_empty():
		var best_text := "最佳 %07d  %s" % [int(_best.get("score", 0)), str(_best.get("grade", ""))]
		var best_l := _mk(best_text, 18, Color("#8dff5c"), true)
		v.add_child(best_l)

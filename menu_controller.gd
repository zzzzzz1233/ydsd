extends Control

# ============================================================================
#  主界面 / 曲库 / 难度选择 / 闯关 / 宠物 / 设置 / 游戏承载
#  免登录：启动直接进主界面
# ============================================================================

const GAME_SCENE := "res://Game.tscn"
const DIFF_CARD := "res://DiffCard.tscn"
const HOME_BG := "res://assets/ui/home_bg.jpg"
const LOGO_TEX := "res://assets/ui/logo.png"
const FONT_BOLD := "res://assets/fonts/NotoSansSC-Bold.otf"
const FONT_REG := "res://assets/fonts/NotoSansSC-Regular.otf"
const PET_DIR := "res://assets/pets/"

const C_TEXT := Color("#eaf4ff")
const C_MUTED := Color("#8ea7c9")
const C_DIM := Color("#5f7696")
const C_CYAN := Color("#4fd2ff")
const C_GOLD := Color("#ffd75e")
const C_PINK := Color("#ff5fa8")
const C_GREEN := Color("#8ef7c6")
const C_PURPLE := Color("#a98bff")

const TECH_DIR := "res://assets/ui/"

const STAR_COLORS := [
	Color("#7ef0c8"), Color("#66d8ff"), Color("#7fa8ff"), Color("#ff6fb5"), Color("#ffd75e"),
]

var _bold: Font
var _reg: Font
var _manifest: Array = []
var _current_song: Dictionary = {}
var _page := "home"
var _pages: Dictionary = {}
var _tex_cache: Dictionary = {}

var _backdrop: TextureRect
var _backdrop_dim: ColorRect

# 首页
var _home_songs_sub: Label
# 曲库
var _song_list: VBoxContainer
var _song_count_label: Label
var _sort_buttons: Dictionary = {}
var _sort_mode := "latest"
# 难度页
var _diff_cover: TextureRect
var _diff_title: Label
var _diff_artist: Label
var _diff_info: Label
var _diff_grid: GridContainer
var _diff_scroll: ScrollContainer
# 闯关
var _stage_list: VBoxContainer
var _stage_defs: Array = []
var _stage_built := false
# 宠物
var _pet_cards: Dictionary = {}
var _pet_sprite: TextureRect
var _pet_btn: Button
var _pet_bubble: Label
var _pet_overlay: Control
var _pet_blink_timer := 0.0
var _pet_blink_left := 0.0
var _pet_bubble_t := 0.0
var _pet_base_pos := Vector2.ZERO
# 设置
var _set_rows: Dictionary = {}
# 其他
var _toast: Label
var _toast_t := 0.0
var _game = null
var _debug_shot_path := ""
var _debug_shot_at := 0.8
var _debug_page := ""
var _debug_song := 0
var _debug_play := ""


func _ready() -> void:
	set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	mouse_filter = Control.MOUSE_FILTER_STOP
	_bold = load(FONT_BOLD)
	_reg = load(FONT_REG)
	_manifest = GameConfig.load_manifest()
	_build_backdrop()
	_build_pages()
	_build_pet_overlay()
	_build_toast()
	_parse_debug_args()
	if _debug_play != "":
		var parts := _debug_play.split(":")
		var si := int(parts[0])
		var di := int(parts[1]) if parts.size() > 1 else 0
		if si >= 0 and si < _manifest.size():
			var song: Dictionary = _manifest[si]
			var diffs: Array = song.get("difficulties", [])
			if di >= 0 and di < diffs.size():
				call_deferred("_start_game", str(song.get("folder", "")), str(diffs[di].get("name", "")))
		return
	if _debug_page != "":
		if _debug_page == "diff" and _debug_song < _manifest.size():
			_current_song = _manifest[_debug_song]
			_show_page("diff")
		else:
			_show_page(_debug_page)
		_debug_screenshot()
	else:
		_show_page("home")


func _parse_debug_args() -> void:
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--page="):
			_debug_page = a.substr(7)
		elif a.begins_with("--song="):
			_debug_song = int(a.substr(7))
		elif a.begins_with("--shot="):
			_debug_shot_path = a.substr(7)
		elif a.begins_with("--shot-at="):
			_debug_shot_at = float(a.substr(10))
		elif a.begins_with("--play="):
			_debug_play = a.substr(7)


func _debug_screenshot() -> void:
	if _debug_shot_path == "":
		return
	await get_tree().create_timer(_debug_shot_at).timeout
	await RenderingServer.frame_post_draw
	var img := get_viewport().get_texture().get_image()
	img.save_png(_debug_shot_path)
	get_tree().quit()


# ============================================================================
#  通用样式工具
# ============================================================================
func _accent_key(c: Color) -> String:
	# 按颜色归到预生成的金属按钮强调色
	var palette := {
		"cyan": C_CYAN, "gold": C_GOLD, "pink": C_PINK, "purple": C_PURPLE,
		"red": Color("#ff5566"),
	}
	var best := "cyan"
	var best_d := 99.0
	for k in palette:
		var pc: Color = palette[k]
		var d := Vector3(c.r - pc.r, c.g - pc.g, c.b - pc.b).length()
		if d < best_d:
			best_d = d
			best = k
	return best


func _sbox(tex_name: String, ml: int = 28, mr: int = 28, mt: int = 24, mb: int = 24, tint: Color = Color(1, 1, 1, 1)) -> StyleBoxTexture:
	# 厚重金属九宫格贴图（面板 / 按钮 / 卡片 / 列表行）
	var sb := StyleBoxTexture.new()
	sb.texture = _texture(TECH_DIR + tex_name)
	sb.texture_margin_left = float(ml)
	sb.texture_margin_right = float(mr)
	sb.texture_margin_top = float(mt)
	sb.texture_margin_bottom = float(mb)
	sb.content_margin_left = float(ml)
	sb.content_margin_right = float(mr)
	sb.content_margin_top = float(mt)
	sb.content_margin_bottom = float(mb)
	sb.modulate_color = tint
	sb.axis_stretch_horizontal = StyleBoxTexture.AXIS_STRETCH_MODE_STRETCH
	sb.axis_stretch_vertical = StyleBoxTexture.AXIS_STRETCH_MODE_STRETCH
	return sb


func _box(bg: Color, radius: int, border: Color = Color(0, 0, 0, 0), bw: int = 0) -> StyleBoxFlat:
	var s := StyleBoxFlat.new()
	s.bg_color = bg
	s.set_corner_radius_all(radius)
	if bw > 0:
		s.set_border_width_all(bw)
		s.border_color = border
	return s


func _label(text_value: String, size: int, color: Color, bold: bool = false) -> Label:
	var l := Label.new()
	l.text = text_value
	l.add_theme_font_override("font", _bold if bold else _reg)
	l.add_theme_font_size_override("font_size", size)
	l.add_theme_color_override("font_color", color)
	l.mouse_filter = Control.MOUSE_FILTER_IGNORE
	return l


func _btn(text_value: String, size: int, w: float = 0.0, h: float = 56.0, accent: Color = C_CYAN, primary: bool = false) -> Button:
	var b := Button.new()
	b.text = text_value
	b.focus_mode = Control.FOCUS_NONE
	b.custom_minimum_size = Vector2(w, h)
	b.add_theme_font_override("font", _bold)
	b.add_theme_font_size_override("font_size", size)
	b.add_theme_color_override("font_color", Color("#f2f9ff"))
	b.add_theme_color_override("font_hover_color", Color("#ffffff"))
	b.add_theme_color_override("font_pressed_color", Color("#bfeaff"))
	b.add_theme_color_override("font_disabled_color", Color("#7d90a8"))
	var key := _accent_key(accent)
	var sb := _sbox("btn_%s_normal.png" % key, 26, 26, 22, 22)
	var sbh := _sbox("btn_%s_hover.png" % key, 26, 26, 22, 22)
	var sbp := _sbox("btn_%s_pressed.png" % key, 26, 26, 22, 22)
	var sbd := _sbox("btn_steel_pressed.png", 26, 26, 22, 22, Color(0.82, 0.86, 0.92, 0.7))
	if primary:
		b.add_theme_font_size_override("font_size", size + 2)
	for n in ["normal", "hover", "pressed", "disabled"]:
		b.add_theme_stylebox_override(n, sb if n == "normal" else (sbh if n == "hover" else (sbp if n == "pressed" else sbd)))
	b.add_theme_stylebox_override("focus", StyleBoxEmpty.new())
	b.mouse_entered.connect(func(): _sfx_hover())
	return b


func _texture(path: String) -> Texture2D:
	if _tex_cache.has(path):
		return _tex_cache[path]
	var t: Texture2D = null
	if ResourceLoader.exists(path):
		t = load(path)
	_tex_cache[path] = t
	return t


func _song_bg_tex(folder: String, fever: bool = false) -> Texture2D:
	var p := GameConfig.bg_path(folder, fever)
	return _texture(p)


func _page_root(pname: String) -> Control:
	var root := Control.new()
	root.name = pname
	root.mouse_filter = Control.MOUSE_FILTER_IGNORE
	root.visible = false
	add_child(root)
	root.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_pages[pname] = root
	return root


func _header(root: Control, title_text: String, back_target: String = "home") -> HBoxContainer:
	var margin := MarginContainer.new()
	margin.add_theme_constant_override("margin_left", 36)
	margin.add_theme_constant_override("margin_right", 36)
	margin.add_theme_constant_override("margin_top", 20)
	margin.add_theme_constant_override("margin_bottom", 20)
	root.add_child(margin)
	margin.set_anchors_and_offsets_preset(Control.PRESET_TOP_WIDE)
	margin.custom_minimum_size = Vector2(0, 92)
	var bar := HBoxContainer.new()
	bar.add_theme_constant_override("separation", 18)
	margin.add_child(bar)
	var back := _btn("‹ 返回", 22, 136, 54, C_CYAN, false)
	back.pressed.connect(_go_back)
	bar.add_child(back)
	var mark := ColorRect.new()
	mark.color = C_GOLD
	mark.custom_minimum_size = Vector2(8, 44)
	mark.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	mark.mouse_filter = Control.MOUSE_FILTER_IGNORE
	bar.add_child(mark)
	var title := _label(title_text, 42, C_TEXT, true)
	title.add_theme_constant_override("outline_size", 8)
	title.add_theme_color_override("font_outline_color", Color(4, 8, 14, 0.9))
	bar.add_child(title)
	var spacer := Control.new()
	spacer.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	spacer.mouse_filter = Control.MOUSE_FILTER_IGNORE
	bar.add_child(spacer)
	# 底部粗分隔轨：钢色底线 + 琥珀色起始段
	var rule := Control.new()
	rule.mouse_filter = Control.MOUSE_FILTER_IGNORE
	root.add_child(rule)
	rule.set_anchors_and_offsets_preset(Control.PRESET_TOP_WIDE)
	rule.offset_left = 36
	rule.offset_right = -36
	rule.offset_top = 84
	rule.offset_bottom = 92
	var r_base := ColorRect.new()
	r_base.color = Color(0.24, 0.36, 0.52, 0.9)
	r_base.mouse_filter = Control.MOUSE_FILTER_IGNORE
	r_base.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	r_base.offset_top = 5
	rule.add_child(r_base)
	var r_acc := ColorRect.new()
	r_acc.color = C_GOLD
	r_acc.mouse_filter = Control.MOUSE_FILTER_IGNORE
	r_acc.size = Vector2(150, 6)
	r_acc.position = Vector2(0, 1)
	rule.add_child(r_acc)
	return bar


func _build_backdrop() -> void:
	_backdrop = TextureRect.new()
	_backdrop.texture = load(HOME_BG)
	_backdrop.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	_backdrop.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_COVERED
	_backdrop.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(_backdrop)
	_backdrop.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_backdrop_dim = ColorRect.new()
	_backdrop_dim.color = Color(0.02, 0.03, 0.06, 0.30)
	_backdrop_dim.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(_backdrop_dim)
	_backdrop_dim.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)


# ============================================================================
#  首页
# ============================================================================
func _build_home() -> void:
	var root := _page_root("home")
	var margin := MarginContainer.new()
	margin.add_theme_constant_override("margin_left", 64)
	margin.add_theme_constant_override("margin_right", 64)
	margin.add_theme_constant_override("margin_top", 22)
	margin.add_theme_constant_override("margin_bottom", 16)
	root.add_child(margin)
	margin.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)

	var col := VBoxContainer.new()
	col.add_theme_constant_override("separation", 8)
	margin.add_child(col)

	var logo := TextureRect.new()
	logo.texture = load(LOGO_TEX)
	logo.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	logo.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
	logo.custom_minimum_size = Vector2(500, 148)
	logo.size_flags_horizontal = Control.SIZE_SHRINK_BEGIN
	logo.mouse_filter = Control.MOUSE_FILTER_IGNORE
	col.add_child(logo)

	# 状态标签条（粗填充块，不用细描边）
	var tag_row := HBoxContainer.new()
	tag_row.add_theme_constant_override("separation", 10)
	col.add_child(tag_row)
	for item in [["SYSTEM ONLINE", C_CYAN], ["4K MANIA", C_GOLD], ["OFFLINE LIBRARY", C_GREEN]]:
		var chip := PanelContainer.new()
		chip.add_theme_stylebox_override("panel", _sbox("chip.png", 18, 18, 14, 14))
		chip.mouse_filter = Control.MOUSE_FILTER_IGNORE
		var cl := _label(item[0], 14, item[1], true)
		chip.add_child(cl)
		tag_row.add_child(chip)

	var gap := Control.new()
	gap.custom_minimum_size = Vector2(0, 6)
	col.add_child(gap)

	var song_total := _manifest.size()
	var chart_total := 0
	for sg in _manifest:
		chart_total += (sg.get("difficulties", []) as Array).size()

	var b_songs := _home_button("01", "曲库", "%d 首歌曲 · %d 张谱面 · 全部离线可玩" % [song_total, chart_total], C_CYAN, true)
	b_songs.pressed.connect(func(): _show_page("songs"))
	col.add_child(b_songs)
	var b_stage := _home_button("02", "闯关", "逐关挑战，通关解锁下一关", C_GOLD, false)
	b_stage.pressed.connect(func(): _show_page("stage"))
	col.add_child(b_stage)
	var b_pet := _home_button("03", "宠物", "萌宠陪伴，给节奏加点温度", C_PINK, false)
	b_pet.pressed.connect(func(): _show_page("pet"))
	col.add_child(b_pet)
	var b_set := _home_button("04", "设置", "下落速度 · 轨道宽度 · 判定延迟 · 震动", C_PURPLE, false)
	b_set.pressed.connect(func(): _show_page("settings"))
	col.add_child(b_set)

	var fill := Control.new()
	fill.size_flags_vertical = Control.SIZE_EXPAND_FILL
	fill.mouse_filter = Control.MOUSE_FILTER_IGNORE
	col.add_child(fill)
	var foot := _label("VER 1.0.0   //   NO LOGIN   //   OFFLINE READY", 14, Color(0.55, 0.68, 0.84, 0.85), true)
	col.add_child(foot)


func _home_button(idx: String, title_text: String, sub_text: String, accent: Color, primary: bool) -> Button:
	var h := 104.0 if primary else 82.0
	var w := 540.0 if primary else 504.0
	var b := Button.new()
	b.focus_mode = Control.FOCUS_NONE
	b.custom_minimum_size = Vector2(w, h)
	b.size_flags_horizontal = Control.SIZE_SHRINK_BEGIN
	var key := _accent_key(accent)
	var sb := _sbox("btn_%s_normal.png" % key, 30, 30, 26, 26, Color(1.08, 1.10, 1.12, 1) if primary else Color(0.96, 0.97, 0.99, 1))
	var sbh := _sbox("btn_%s_hover.png" % key, 30, 30, 26, 26)
	var sbp := _sbox("btn_%s_pressed.png" % key, 30, 30, 26, 26)
	b.add_theme_stylebox_override("normal", sb)
	b.add_theme_stylebox_override("hover", sbh)
	b.add_theme_stylebox_override("pressed", sbp)
	b.add_theme_stylebox_override("focus", StyleBoxEmpty.new())
	# 左侧粗能量条
	var bar := ColorRect.new()
	bar.color = accent
	bar.mouse_filter = Control.MOUSE_FILTER_IGNORE
	bar.anchor_top = 0.0
	bar.anchor_bottom = 1.0
	bar.offset_left = 16
	bar.offset_right = 24
	bar.offset_top = 16
	bar.offset_bottom = -16
	b.add_child(bar)
	# 右侧大编号
	var num := _label(idx, 56 if primary else 46, Color(accent.r, accent.g, accent.b, 0.30), true)
	num.mouse_filter = Control.MOUSE_FILTER_IGNORE
	num.anchor_left = 1.0
	num.anchor_right = 1.0
	num.anchor_top = 0.0
	num.anchor_bottom = 1.0
	num.offset_left = -128
	num.offset_right = -34
	num.offset_top = 0
	num.offset_bottom = 0
	num.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	num.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	b.add_child(num)
	var mc := MarginContainer.new()
	mc.mouse_filter = Control.MOUSE_FILTER_IGNORE
	mc.add_theme_constant_override("margin_left", 50)
	mc.add_theme_constant_override("margin_right", 132)
	b.add_child(mc)
	mc.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	var vb := VBoxContainer.new()
	vb.mouse_filter = Control.MOUSE_FILTER_IGNORE
	vb.alignment = BoxContainer.ALIGNMENT_CENTER
	vb.add_theme_constant_override("separation", 0)
	mc.add_child(vb)
	var t := _label(title_text, 38 if primary else 30, C_TEXT, true)
	t.add_theme_constant_override("outline_size", 6)
	t.add_theme_color_override("font_outline_color", Color(4, 8, 14, 0.85))
	vb.add_child(t)
	var s := _label(sub_text, 16, Color(0.74, 0.85, 0.96, 0.95) if primary else Color(0.62, 0.74, 0.88, 0.9))
	vb.add_child(s)
	b.mouse_entered.connect(func(): _sfx_hover())
	return b


func _sfx_hover() -> void:
	pass


# ============================================================================
#  曲库
# ============================================================================
func _build_songs() -> void:
	var root := _page_root("songs")
	var bar := _header(root, "曲库", "home")
	_song_count_label = _label("", 18, C_MUTED)
	bar.add_child(_song_count_label)
	var sep := Control.new()
	sep.custom_minimum_size = Vector2(16, 0)
	bar.add_child(sep)
	var modes := [["latest", "最新"], ["level", "级别"], ["name", "名称"]]
	for m in modes:
		var sb := _btn(m[1], 20, 104, 48, C_CYAN, false)
		sb.pressed.connect(_on_sort_pressed.bind(m[0]))
		bar.add_child(sb)
		_sort_buttons[m[0]] = sb

	var margin := MarginContainer.new()
	margin.add_theme_constant_override("margin_left", 36)
	margin.add_theme_constant_override("margin_right", 24)
	margin.add_theme_constant_override("margin_top", 96)
	margin.add_theme_constant_override("margin_bottom", 16)
	root.add_child(margin)
	margin.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)

	var scroll := ScrollContainer.new()
	scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	scroll.size_flags_vertical = Control.SIZE_EXPAND_FILL
	scroll.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	margin.add_child(scroll)
	_song_list = VBoxContainer.new()
	_song_list.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_song_list.add_theme_constant_override("separation", 10)
	scroll.add_child(_song_list)


func _on_sort_pressed(mode: String) -> void:
	_sort_mode = mode
	_refresh_song_list()


func _sorted_manifest() -> Array:
	var arr := _manifest.duplicate()
	if _sort_mode == "name":
		arr.sort_custom(func(a, b): return str(a.get("title", "")).to_lower() < str(b.get("title", "")).to_lower())
	elif _sort_mode == "level":
		arr.sort_custom(func(a, b):
			var sa := _song_max_star(a)
			var sb := _song_max_star(b)
			if sa != sb: return sa > sb
			return str(a.get("title", "")).to_lower() < str(b.get("title", "")).to_lower())
	else:  # latest：按曲目编号倒序
		arr.sort_custom(func(a, b): return _song_set_id(a) > _song_set_id(b))
	return arr


func _song_set_id(song: Dictionary) -> int:
	var f := str(song.get("folder", ""))
	var digits := ""
	for ch in f:
		if ch >= "0" and ch <= "9":
			digits += ch
		else:
			break
	return int(digits) if digits != "" else 0


func _song_max_star(song: Dictionary) -> int:
	var mx := 1
	for d in song.get("difficulties", []):
		mx = maxi(mx, int(d.get("stars", 1)))
	return mx


func _song_best_overall(song: Dictionary) -> Dictionary:
	var folder := str(song.get("folder", ""))
	var best: Dictionary = {}
	for d in song.get("difficulties", []):
		var b: Dictionary = GameConfig.get_best(folder, str(d.get("name", "")))
		if not b.is_empty() and (best.is_empty() or int(b.get("score", 0)) > int(best.get("score", 0))):
			best = b
	return best


func _refresh_song_list() -> void:
	if _song_list == null:
		return
	for c in _song_list.get_children():
		_song_list.remove_child(c)
		c.queue_free()
	for k in _sort_buttons:
		var b: Button = _sort_buttons[k]
		b.modulate = Color(1, 1, 1, 1.0) if k == _sort_mode else Color(1, 1, 1, 0.55)
	if _manifest.is_empty():
		_song_list.add_child(_label("曲库为空：请检查 new-my_type/manifest.json", 22, Color("#ff7f9a")))
		return
	var arr := _sorted_manifest()
	_song_count_label.text = "共 %d 首" % arr.size()
	for song in arr:
		_song_list.add_child(_make_song_row(song))


func _make_song_row(song: Dictionary) -> Button:
	var folder := str(song.get("folder", ""))
	var diffs: Array = song.get("difficulties", [])
	var max_star := _song_max_star(song)
	var accent: Color = STAR_COLORS[clampi(max_star - 1, 0, 4)]

	var row := Button.new()
	row.focus_mode = Control.FOCUS_NONE
	row.custom_minimum_size = Vector2(0, 112)
	row.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	row.custom_minimum_size = Vector2(0, 108)
	var sb := _sbox("row.png", 26, 26, 26, 26)
	var sbh := _sbox("row_hover.png", 26, 26, 26, 26, Color(1.06, 1.08, 1.10, 1))
	var sbp := _sbox("btn_steel_pressed.png", 26, 26, 24, 24, Color(0.9, 0.94, 1.0, 1))
	row.add_theme_stylebox_override("normal", sb)
	row.add_theme_stylebox_override("hover", sbh)
	row.add_theme_stylebox_override("pressed", sbp)
	row.add_theme_stylebox_override("focus", StyleBoxEmpty.new())
	row.pressed.connect(_on_song_pressed.bind(song))

	var row_bar := ColorRect.new()
	row_bar.color = accent
	row_bar.mouse_filter = Control.MOUSE_FILTER_IGNORE
	row_bar.anchor_top = 0.0
	row_bar.anchor_bottom = 1.0
	row_bar.offset_left = 10
	row_bar.offset_right = 16
	row_bar.offset_top = 18
	row_bar.offset_bottom = -18
	row.add_child(row_bar)

	var hb := HBoxContainer.new()
	hb.mouse_filter = Control.MOUSE_FILTER_IGNORE
	hb.add_theme_constant_override("separation", 18)
	row.add_child(hb)
	hb.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	hb.offset_left = 24
	hb.offset_right = -22
	hb.offset_top = 10
	hb.offset_bottom = -10

	var cover_frame := PanelContainer.new()
	cover_frame.mouse_filter = Control.MOUSE_FILTER_IGNORE
	var cfs := StyleBoxFlat.new()
	cfs.bg_color = Color(0.02, 0.035, 0.06, 1)
	cfs.set_border_width_all(2)
	cfs.border_color = Color(accent.r, accent.g, accent.b, 0.85)
	cover_frame.add_theme_stylebox_override("panel", cfs)
	hb.add_child(cover_frame)
	var cover := TextureRect.new()
	cover.texture = _song_bg_tex(folder, false)
	cover.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	cover.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_COVERED
	cover.custom_minimum_size = Vector2(164, 88)
	cover.mouse_filter = Control.MOUSE_FILTER_IGNORE
	cover_frame.add_child(cover)

	var info := VBoxContainer.new()
	info.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	info.alignment = BoxContainer.ALIGNMENT_CENTER
	info.add_theme_constant_override("separation", 2)
	info.mouse_filter = Control.MOUSE_FILTER_IGNORE
	hb.add_child(info)
	var title_l := _label(str(song.get("title", "?")), 25, C_TEXT, true)
	title_l.clip_text = true
	title_l.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
	info.add_child(title_l)
	var artist_l := _label(str(song.get("artist", "?")), 17, C_MUTED)
	artist_l.clip_text = true
	info.add_child(artist_l)
	var best := _song_best_overall(song)
	var sub_text := "%d 个难度   ·   %s" % [diffs.size(), GameConfig.format_time(float(song.get("duration", 0.0)))]
	if not best.is_empty():
		sub_text += "   ·   最佳 %07d %s" % [int(best.get("score", 0)), str(best.get("grade", ""))]
	var sub_l := _label(sub_text, 15, C_GREEN if not best.is_empty() else C_DIM)
	info.add_child(sub_l)

	var right := VBoxContainer.new()
	right.alignment = BoxContainer.ALIGNMENT_CENTER
	right.mouse_filter = Control.MOUSE_FILTER_IGNORE
	right.add_theme_constant_override("separation", 2)
	hb.add_child(right)
	var lv := _label("Lv.%d" % max_star, 24, accent, true)
	lv.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	right.add_child(lv)
	var st := _label("★".repeat(max_star), 17, C_GOLD)
	st.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	right.add_child(st)
	return row


func _on_song_pressed(song: Dictionary) -> void:
	_current_song = song
	_show_page("diff")


# ============================================================================
#  难度选择（自创风格）
# ============================================================================
func _build_diff() -> void:
	var root := _page_root("diff")
	var bar := _header(root, "选择难度", "songs")
	var hint := _label("选一张谱面开始演奏", 18, C_MUTED)
	bar.add_child(hint)

	var margin := MarginContainer.new()
	margin.add_theme_constant_override("margin_left", 44)
	margin.add_theme_constant_override("margin_right", 44)
	margin.add_theme_constant_override("margin_top", 100)
	margin.add_theme_constant_override("margin_bottom", 22)
	root.add_child(margin)
	margin.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)

	var col := VBoxContainer.new()
	col.add_theme_constant_override("separation", 16)
	margin.add_child(col)

	var head := HBoxContainer.new()
	head.add_theme_constant_override("separation", 24)
	head.mouse_filter = Control.MOUSE_FILTER_IGNORE
	col.add_child(head)
	_diff_cover = TextureRect.new()
	_diff_cover.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	_diff_cover.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_COVERED
	_diff_cover.custom_minimum_size = Vector2(268, 151)
	_diff_cover.mouse_filter = Control.MOUSE_FILTER_IGNORE
	head.add_child(_diff_cover)
	var hv := VBoxContainer.new()
	hv.alignment = BoxContainer.ALIGNMENT_CENTER
	hv.add_theme_constant_override("separation", 6)
	hv.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	hv.mouse_filter = Control.MOUSE_FILTER_IGNORE
	head.add_child(hv)
	_diff_title = _label("", 36, C_TEXT, true)
	_diff_title.clip_text = true
	hv.add_child(_diff_title)
	_diff_artist = _label("", 22, C_CYAN)
	hv.add_child(_diff_artist)
	_diff_info = _label("", 17, C_MUTED)
	hv.add_child(_diff_info)

	_diff_scroll = ScrollContainer.new()
	_diff_scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	_diff_scroll.size_flags_vertical = Control.SIZE_EXPAND_FILL
	_diff_scroll.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	col.add_child(_diff_scroll)
	_diff_grid = GridContainer.new()
	_diff_grid.columns = 3
	_diff_grid.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_diff_grid.add_theme_constant_override("h_separation", 16)
	_diff_grid.add_theme_constant_override("v_separation", 16)
	_diff_scroll.add_child(_diff_grid)


func _refresh_diff_page() -> void:
	if _diff_grid == null:
		return
	var folder := str(_current_song.get("folder", ""))
	_diff_cover.texture = _song_bg_tex(folder, true)
	_diff_title.text = str(_current_song.get("title", ""))
	_diff_artist.text = str(_current_song.get("artist", ""))
	var diffs: Array = _current_song.get("difficulties", [])
	_diff_info.text = "时长 %s   ·   %d 个难度   ·   最高 Lv.%d" % [GameConfig.format_time(float(_current_song.get("duration", 0.0))), diffs.size(), _song_max_star(_current_song)]
	for c in _diff_grid.get_children():
		_diff_grid.remove_child(c)
		c.queue_free()
	var packed: PackedScene = load(DIFF_CARD)
	for d in diffs:
		var card = packed.instantiate()
		card.setup(d, GameConfig.get_best(folder, str(d.get("name", ""))))
		card.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		card.card_pressed.connect(_on_diff_pressed.bind(folder))
		_diff_grid.add_child(card)
	_apply_diff_columns()


func _apply_diff_columns() -> void:
	if _diff_grid == null:
		return
	var w := size.x
	_diff_grid.columns = 3 if w >= 1000 else 2


func _on_diff_pressed(diff_name: String, folder: String) -> void:
	_start_game(folder, diff_name)


# ============================================================================
#  闯关（保留一个入口）
# ============================================================================
func _build_stage_defs() -> void:
	if _stage_built:
		return
	_stage_built = true
	_stage_defs.clear()
	var songs := _manifest.duplicate()
	songs.sort_custom(func(a, b):
		var sa := _song_max_star(a)
		var sb := _song_max_star(b)
		if sa != sb: return sa < sb
		return str(a.get("title", "")).to_lower() < str(b.get("title", "")).to_lower())
	var limit := mini(songs.size(), 36)
	for i in limit:
		var song: Dictionary = songs[i]
		var diffs: Array = song.get("difficulties", [])
		if diffs.is_empty():
			continue
		var di := mini(diffs.size() - 1, i / 6)
		_stage_defs.append({"song": song, "diff": diffs[di]})


func _build_stage() -> void:
	var root := _page_root("stage")
	_header(root, "闯关模式", "home")
	var margin := MarginContainer.new()
	margin.add_theme_constant_override("margin_left", 40)
	margin.add_theme_constant_override("margin_right", 28)
	margin.add_theme_constant_override("margin_top", 96)
	margin.add_theme_constant_override("margin_bottom", 16)
	root.add_child(margin)
	margin.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	var col := VBoxContainer.new()
	col.add_theme_constant_override("separation", 10)
	margin.add_child(col)
	var tip := _label("通关一首歌的指定难度即可解锁下一关（A 级及以上算通关）", 17, C_MUTED)
	tip.mouse_filter = Control.MOUSE_FILTER_IGNORE
	col.add_child(tip)
	var scroll := ScrollContainer.new()
	scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	scroll.size_flags_vertical = Control.SIZE_EXPAND_FILL
	scroll.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	col.add_child(scroll)
	_stage_list = VBoxContainer.new()
	_stage_list.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_stage_list.add_theme_constant_override("separation", 10)
	scroll.add_child(_stage_list)


func _refresh_stage_list() -> void:
	if _stage_list == null:
		return
	_build_stage_defs()
	for c in _stage_list.get_children():
		_stage_list.remove_child(c)
		c.queue_free()
	for i in _stage_defs.size():
		var def: Dictionary = _stage_defs[i]
		var song: Dictionary = def["song"]
		var diff: Dictionary = def["diff"]
		var folder := str(song.get("folder", ""))
		var key := GameConfig.score_key(folder, str(diff.get("name", "")))
		var cleared: bool = GameConfig.stage_cleared.has(key)
		var prev_key := ""
		var unlocked := true
		if i > 0:
			var prev: Dictionary = _stage_defs[i - 1]
			prev_key = GameConfig.score_key(str(prev["song"].get("folder", "")), str(prev["diff"].get("name", "")))
			unlocked = GameConfig.stage_cleared.has(prev_key)
		var accent: Color = C_GREEN if cleared else (C_GOLD if unlocked else C_DIM)
		var row := Button.new()
		row.focus_mode = Control.FOCUS_NONE
		row.custom_minimum_size = Vector2(0, 92)
		row.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		row.disabled = not unlocked
		var sb := _sbox("row.png", 26, 26, 26, 26, Color(1, 1, 1, 1) if unlocked else Color(0.72, 0.76, 0.82, 1))
		var sbh := _sbox("row_hover.png", 26, 26, 26, 26)
		var sbd := _sbox("row_off.png", 26, 26, 26, 26)
		row.add_theme_stylebox_override("normal", sb)
		row.add_theme_stylebox_override("hover", sbh)
		row.add_theme_stylebox_override("pressed", sbh)
		row.add_theme_stylebox_override("disabled", sbd)
		row.add_theme_stylebox_override("focus", StyleBoxEmpty.new())
		if unlocked:
			row.pressed.connect(_on_stage_pressed.bind(folder, str(diff.get("name", ""))))

		var sbar := ColorRect.new()
		sbar.color = accent
		sbar.mouse_filter = Control.MOUSE_FILTER_IGNORE
		sbar.anchor_top = 0.0
		sbar.anchor_bottom = 1.0
		sbar.offset_left = 10
		sbar.offset_right = 16
		sbar.offset_top = 14
		sbar.offset_bottom = -14
		row.add_child(sbar)

		var hb := HBoxContainer.new()
		hb.mouse_filter = Control.MOUSE_FILTER_IGNORE
		hb.add_theme_constant_override("separation", 20)
		row.add_child(hb)
		hb.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
		hb.offset_left = 26
		hb.offset_right = -26
		var num := _label("%02d" % (i + 1), 34, accent, true)
		num.custom_minimum_size = Vector2(60, 0)
		num.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
		hb.add_child(num)
		var vb := VBoxContainer.new()
		vb.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		vb.alignment = BoxContainer.ALIGNMENT_CENTER
		vb.mouse_filter = Control.MOUSE_FILTER_IGNORE
		vb.add_theme_constant_override("separation", 2)
		hb.add_child(vb)
		var title_l := _label("%s" % str(song.get("title", "")), 23, C_TEXT if unlocked else C_DIM, true)
		title_l.clip_text = true
		vb.add_child(title_l)
		var sub := _label("%s  ·  %s  ·  %s" % [str(song.get("artist", "")), str(diff.get("name", "")), "★".repeat(int(diff.get("stars", 1)))], 15, C_MUTED if unlocked else C_DIM)
		sub.clip_text = true
		vb.add_child(sub)
		var st_text := "未解锁"
		var st_col := C_DIM
		if cleared:
			var b: Dictionary = GameConfig.get_best(folder, str(diff.get("name", "")))
			st_text = "已通关  %07d  %s" % [int(b.get("score", 0)), str(b.get("grade", ""))]
			st_col = C_GREEN
		elif unlocked:
			st_text = "可挑战"
			st_col = C_GOLD
		var st := _label(st_text, 20, st_col, true)
		st.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
		st.custom_minimum_size = Vector2(300, 0)
		st.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
		hb.add_child(st)
		_stage_list.add_child(row)


func _on_stage_pressed(folder: String, diff: String) -> void:
	_start_game(folder, diff)


# ============================================================================
#  宠物（自绘装饰）
# ============================================================================
func _build_pet() -> void:
	var root := _page_root("pet")
	_header(root, "萌宠乐园", "home")
	var center := CenterContainer.new()
	root.add_child(center)
	center.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	center.offset_top = 100

	var col := VBoxContainer.new()
	col.add_theme_constant_override("separation", 16)
	center.add_child(col)
	var tip := _label("选择一只萌宠陪伴在你的主界面上～ 它会眨眼、呼吸、回应你的点击", 18, C_MUTED)
	tip.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	col.add_child(tip)

	var row := HBoxContainer.new()
	row.add_theme_constant_override("separation", 28)
	row.alignment = BoxContainer.ALIGNMENT_CENTER
	col.add_child(row)
	row.add_child(_make_pet_card("cat", "团子", "小白猫", "安静又粘人，最喜欢跟着节拍摇尾巴。", Color("#7fd6ff")))
	row.add_child(_make_pet_card("rabbit", "月牙", "月亮兔", "坐在弯月上的小兔子，夜深了也会陪你打歌。", Color("#ffd75e")))


func _make_pet_card(pid: String, pname: String, kind: String, desc: String, accent: Color) -> PanelContainer:
	var card := PanelContainer.new()
	card.custom_minimum_size = Vector2(430, 470)
	card.add_theme_stylebox_override("panel", _sbox("card.png", 34, 34, 34, 34))
	var mc := MarginContainer.new()
	mc.add_theme_constant_override("margin_left", 24)
	mc.add_theme_constant_override("margin_right", 24)
	mc.add_theme_constant_override("margin_top", 18)
	mc.add_theme_constant_override("margin_bottom", 20)
	card.add_child(mc)
	var vb := VBoxContainer.new()
	vb.add_theme_constant_override("separation", 6)
	vb.alignment = BoxContainer.ALIGNMENT_CENTER
	mc.add_child(vb)
	var img := TextureRect.new()
	img.texture = load(PET_DIR + pid + ".png")
	img.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	img.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
	img.custom_minimum_size = Vector2(300, 310)
	img.mouse_filter = Control.MOUSE_FILTER_IGNORE
	vb.add_child(img)
	var name_l := _label("%s  ·  %s" % [pname, kind], 30, accent, true)
	name_l.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	vb.add_child(name_l)
	var desc_l := _label(desc, 16, C_MUTED)
	desc_l.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	desc_l.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	desc_l.custom_minimum_size = Vector2(350, 44)
	vb.add_child(desc_l)
	var b := _btn("设为陪伴", 22, 260, 54, accent, false)
	b.name = "PickBtn"
	b.pressed.connect(_on_pet_pick.bind(pid))
	vb.add_child(b)
	_pet_cards[pid] = b
	return card


func _on_pet_pick(pid: String) -> void:
	GameConfig.pet_id = pid
	GameConfig.save_settings()
	_refresh_pet_page()
	_update_pet_texture()
	var pname := "团子" if pid == "cat" else "月牙"
	show_toast("「%s」现在会陪伴你了" % pname)


func _refresh_pet_page() -> void:
	for pid in _pet_cards:
		var b: Button = _pet_cards[pid]
		if pid == GameConfig.pet_id:
			b.text = "✓ 当前陪伴中"
			b.disabled = true
			b.modulate = Color(1, 1, 1, 1.0)
		else:
			b.text = "设为陪伴"
			b.disabled = false
			b.modulate = Color(1, 1, 1, 0.9)


func _build_pet_overlay() -> void:
	_pet_overlay = Control.new()
	_pet_overlay.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(_pet_overlay)
	_pet_overlay.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)

	_pet_bubble = _label("", 18, C_TEXT, true)
	_pet_bubble.add_theme_stylebox_override("normal", _sbox("panel.png", 26, 26, 22, 26))
	_pet_bubble.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_pet_bubble.visible = false
	_pet_bubble.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_pet_overlay.add_child(_pet_bubble)

	_pet_btn = Button.new()
	_pet_btn.flat = true
	_pet_btn.focus_mode = Control.FOCUS_NONE
	_pet_btn.mouse_default_cursor_shape = Control.CURSOR_POINTING_HAND
	_pet_btn.add_theme_stylebox_override("normal", StyleBoxEmpty.new())
	_pet_btn.add_theme_stylebox_override("hover", StyleBoxEmpty.new())
	_pet_btn.add_theme_stylebox_override("pressed", StyleBoxEmpty.new())
	_pet_btn.add_theme_stylebox_override("focus", StyleBoxEmpty.new())
	_pet_btn.pressed.connect(_on_pet_clicked)
	_pet_overlay.add_child(_pet_btn)
	_pet_btn.anchor_left = 1.0
	_pet_btn.anchor_right = 1.0
	_pet_btn.anchor_top = 1.0
	_pet_btn.anchor_bottom = 1.0
	_pet_btn.offset_left = -330
	_pet_btn.offset_right = -40
	_pet_btn.offset_top = -380
	_pet_btn.offset_bottom = -16

	_pet_sprite = TextureRect.new()
	_pet_sprite.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	_pet_sprite.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
	_pet_sprite.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_pet_btn.add_child(_pet_sprite)
	_pet_sprite.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_update_pet_texture()


func _update_pet_texture() -> void:
	if _pet_sprite == null:
		return
	var pid := GameConfig.pet_id
	var path := PET_DIR + pid + ".png"
	if not ResourceLoader.exists(path):
		path = PET_DIR + "cat.png"
	_pet_sprite.texture = load(path)


func _on_pet_clicked() -> void:
	_update_pet_texture()
	var lines := []
	if GameConfig.pet_id == "rabbit":
		lines = ["月亮说，今天的节奏很棒～", "蹦蹦！再来一首吧！", "你的手指好快呀！"]
	else:
		lines = ["喵～今天也要加油！", "团子陪你打歌～", "PERFECT 的味道，是猫粮味的！"]
	_pet_bubble.text = lines[randi() % lines.size()]
	_pet_bubble.visible = true
	_pet_bubble_t = 2.0
	_pet_blink_left = 0.25


func _build_toast() -> void:
	_toast = Label.new()
	_toast.add_theme_font_override("font", _bold)
	_toast.add_theme_font_size_override("font_size", 22)
	_toast.add_theme_color_override("font_color", C_TEXT)
	_toast.add_theme_stylebox_override("normal", _sbox("panel.png", 30, 30, 24, 28))
	_toast.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_toast.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	_toast.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_toast.visible = false
	add_child(_toast)
	_toast.anchor_left = 0.5
	_toast.anchor_right = 0.5
	_toast.anchor_top = 1.0
	_toast.anchor_bottom = 1.0
	_toast.offset_left = -260
	_toast.offset_right = 260
	_toast.offset_top = -110
	_toast.offset_bottom = -52


func show_toast(msg: String) -> void:
	if _toast == null:
		return
	_toast.text = msg
	_toast.visible = true
	_toast.modulate.a = 1.0
	_toast_t = 1.8


# ============================================================================
#  设置
# ============================================================================
func _build_settings() -> void:
	var root := _page_root("settings")
	_header(root, "设置", "home")
	var center := CenterContainer.new()
	root.add_child(center)
	center.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	center.offset_top = 40
	var panel := PanelContainer.new()
	panel.custom_minimum_size = Vector2(900, 0)
	panel.add_theme_stylebox_override("panel", _sbox("panel.png", 38, 38, 36, 36))
	center.add_child(panel)
	var mc := MarginContainer.new()
	mc.add_theme_constant_override("margin_left", 40)
	mc.add_theme_constant_override("margin_right", 40)
	mc.add_theme_constant_override("margin_top", 26)
	mc.add_theme_constant_override("margin_bottom", 26)
	panel.add_child(mc)
	var col := VBoxContainer.new()
	col.add_theme_constant_override("separation", 10)
	mc.add_child(col)

	_add_slider_row(col, "下落速度", "speed", 1.0, 20.0, 0.1, GameConfig.scroll_speed_multiplier, "%.1f")
	_add_slider_row(col, "轨道宽度", "width", 0.4, 1.0, 0.02, GameConfig.track_width_ratio, "%.2f")
	_add_slider_row(col, "判定延迟 (秒)", "offset", -0.2, 0.2, 0.01, GameConfig.audio_offset, "%+.2f")
	_add_slider_row(col, "打击音量", "hit", 0.0, 1.0, 0.05, GameConfig.hit_volume, "%.0f%%")
	_add_slider_row(col, "音乐音量", "music", 0.0, 1.0, 0.05, GameConfig.music_volume, "%.0f%%")

	var vib_row := HBoxContainer.new()
	vib_row.add_theme_constant_override("separation", 16)
	col.add_child(vib_row)
	var vl := _label("命中震动", 24, C_TEXT, true)
	vl.custom_minimum_size = Vector2(240, 0)
	vib_row.add_child(vl)
	var cb := CheckButton.new()
	cb.focus_mode = Control.FOCUS_NONE
	cb.text = "开启" if GameConfig.vibrate_enabled else "关闭"
	cb.button_pressed = GameConfig.vibrate_enabled
	cb.add_theme_font_override("font", _bold)
	cb.add_theme_font_size_override("font_size", 22)
	cb.add_theme_color_override("font_color", C_CYAN)
	cb.toggled.connect(func(on: bool):
		GameConfig.vibrate_enabled = on
		GameConfig.save_settings()
		cb.text = "开启" if on else "关闭")
	vib_row.add_child(cb)
	_set_rows["vibrate"] = cb

	var sep := Control.new()
	sep.custom_minimum_size = Vector2(0, 8)
	col.add_child(sep)
	var reset := _btn("重置全部成绩与闯关进度", 20, 380, 54, Color("#ff6b81"), false)
	reset.pressed.connect(func():
		GameConfig.best_scores.clear()
		GameConfig.stage_cleared.clear()
		GameConfig.save_progress()
		show_toast("已重置全部成绩与闯关进度"))
	col.add_child(reset)


func _add_slider_row(parent: VBoxContainer, title_text: String, key: String, mn: float, mx: float, step: float, value: float, fmt: String) -> void:
	var row := HBoxContainer.new()
	row.add_theme_constant_override("separation", 16)
	parent.add_child(row)
	var l := _label(title_text, 24, C_TEXT, true)
	l.custom_minimum_size = Vector2(240, 0)
	row.add_child(l)
	var sl := HSlider.new()
	sl.min_value = mn
	sl.max_value = mx
	sl.step = step
	sl.focus_mode = Control.FOCUS_NONE
	sl.custom_minimum_size = Vector2(420, 44)
	sl.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	var track := StyleBoxFlat.new()
	track.bg_color = Color(0.03, 0.055, 0.09, 1)
	track.set_border_width_all(2)
	track.border_color = Color(0.22, 0.34, 0.50, 1)
	track.content_margin_top = 9
	track.content_margin_bottom = 9
	track.set_corner_radius_all(3)
	var fill := StyleBoxFlat.new()
	fill.bg_color = C_CYAN
	fill.set_corner_radius_all(3)
	fill.content_margin_top = 9
	fill.content_margin_bottom = 9
	sl.add_theme_stylebox_override("slider", track)
	sl.add_theme_stylebox_override("grabber_area", fill)
	sl.add_theme_stylebox_override("grabber_area_highlight", fill)
	for ic in ["grabber", "grabber_highlight", "grabber_disabled"]:
		if ResourceLoader.exists(TECH_DIR + "slider_grabber.png"):
			sl.add_theme_icon_override(ic, _texture(TECH_DIR + "slider_grabber.png"))
	sl.set_value_no_signal(value)
	row.add_child(sl)
	var vl := _label("", 22, C_CYAN, true)
	vl.custom_minimum_size = Vector2(110, 0)
	vl.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	row.add_child(vl)
	var apply_val := func(v: float):
		if key == "hit" or key == "music":
			vl.text = fmt % (v * 100.0)
		else:
			vl.text = fmt % v
	apply_val.call(value)
	sl.value_changed.connect(func(v: float):
		apply_val.call(v)
		match key:
			"speed": GameConfig.scroll_speed_multiplier = v
			"width": GameConfig.track_width_ratio = v
			"offset": GameConfig.audio_offset = v
			"hit": GameConfig.hit_volume = v
			"music": GameConfig.music_volume = v
		GameConfig.save_settings())
	_set_rows[key] = {"slider": sl, "value": vl, "apply": apply_val}


func _refresh_settings_page() -> void:
	if _set_rows.is_empty():
		return
	var vals := {
		"speed": GameConfig.scroll_speed_multiplier,
		"width": GameConfig.track_width_ratio,
		"offset": GameConfig.audio_offset,
		"hit": GameConfig.hit_volume,
		"music": GameConfig.music_volume,
	}
	for k in vals:
		if _set_rows.has(k) and _set_rows[k] is Dictionary:
			var sl: HSlider = _set_rows[k]["slider"]
			sl.set_value_no_signal(vals[k])
			var ap: Callable = _set_rows[k]["apply"]
			ap.call(vals[k])
	if _set_rows.has("vibrate"):
		var cb: CheckButton = _set_rows["vibrate"]
		cb.set_pressed_no_signal(GameConfig.vibrate_enabled)
		cb.text = "开启" if GameConfig.vibrate_enabled else "关闭"


# ============================================================================
#  页面切换
# ============================================================================
func _build_pages() -> void:
	_build_home()
	_build_songs()
	_build_diff()
	_build_stage()
	_build_pet()
	_build_settings()


func _show_page(pname: String) -> void:
	_page = pname
	for k in _pages:
		_pages[k].visible = (k == pname)
	if pname == "songs":
		_refresh_song_list()
		_set_backdrop(HOME_BG, 0.42)
	elif pname == "diff":
		_refresh_diff_page()
		var folder := str(_current_song.get("folder", ""))
		var tex := _song_bg_tex(folder, true)
		_set_backdrop_tex(tex if tex != null else load(HOME_BG), 0.50)
	elif pname == "stage":
		_refresh_stage_list()
		_set_backdrop(HOME_BG, 0.46)
	elif pname == "pet":
		_refresh_pet_page()
		_set_backdrop(HOME_BG, 0.46)
	elif pname == "settings":
		_refresh_settings_page()
		_set_backdrop(HOME_BG, 0.46)
	else:
		_set_backdrop(HOME_BG, 0.0)
	_update_pet_overlay_visibility()
	_apply_responsive()


func _set_backdrop(path: String, dim: float) -> void:
	_set_backdrop_tex(_texture(path), dim)


func _set_backdrop_tex(tex: Texture2D, dim: float) -> void:
	if tex != null:
		_backdrop.texture = tex
	_backdrop_dim.color = Color(0.02, 0.03, 0.08, dim)


func _update_pet_overlay_visibility() -> void:
	if _pet_overlay == null:
		return
	_pet_overlay.visible = _page == "home" and _game == null


func _apply_responsive() -> void:
	if _diff_grid != null:
		_apply_diff_columns()


func _go_back() -> void:
	match _page:
		"diff": _show_page("songs")
		"stage", "pet", "settings": _show_page("home")
		_: _show_page("home")


# ============================================================================
#  游戏承载
# ============================================================================
func _start_game(folder: String, diff: String) -> void:
	var packed: PackedScene = load(GAME_SCENE)
	if packed == null:
		push_error("无法加载 " + GAME_SCENE)
		return
	for k in _pages:
		_pages[k].visible = false
	if _pet_overlay != null:
		_pet_overlay.visible = false
	GameConfig.last_song_folder = folder
	GameConfig.last_difficulty = diff
	GameConfig.save_settings()
	_game = packed.instantiate()
	_game.name = "Game"
	add_child(_game)
	_game.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_game.exit_requested.connect(_on_game_exit)
	_game.start_chart(folder, diff)


func _on_game_exit(target: String) -> void:
	if _game != null:
		_game.queue_free()
		_game = null
	if target == "diff":
		_show_page("diff")
	elif target == "stage":
		_show_page("stage")
	else:
		_show_page("songs")


func _process(delta: float) -> void:
	if _toast_t > 0.0:
		_toast_t -= delta
		_toast.modulate.a = clampf(_toast_t / 0.4, 0.0, 1.0)
		if _toast_t <= 0.0:
			_toast.visible = false
	if _pet_overlay == null or not _pet_overlay.visible:
		return
	# 眨眼 + 呼吸浮动 + 点击气泡
	_pet_blink_timer -= delta
	if _pet_blink_timer <= 0.0:
		_pet_blink_timer = randf_range(2.6, 4.6)
		_pet_blink_left = 0.16
		var pid := GameConfig.pet_id
		var blink_path := PET_DIR + pid + "_blink.png"
		if ResourceLoader.exists(blink_path):
			_pet_sprite.texture = load(blink_path)
	if _pet_blink_left > 0.0:
		_pet_blink_left -= delta
		if _pet_blink_left <= 0.0:
			_update_pet_texture()
	_pet_sprite.position.y = sin(float(Time.get_ticks_msec()) * 0.0022) * 5.0
	if _pet_bubble_t > 0.0:
		_pet_bubble_t -= delta
		_pet_bubble.modulate.a = clampf(_pet_bubble_t / 0.3, 0.0, 1.0)
		if _pet_bubble_t <= 0.0:
			_pet_bubble.visible = false
	if _pet_bubble.visible:
		_pet_bubble.size = Vector2(340, 46)
		_pet_bubble.position = Vector2(size.x - 330, size.y - 430)


func _notification(what: int) -> void:
	if what == NOTIFICATION_WM_GO_BACK_REQUEST:
		if _game != null:
			return
		if _page != "home":
			_go_back()
		else:
			get_tree().quit()
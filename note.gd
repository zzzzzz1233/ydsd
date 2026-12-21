extends Node2D

# Falling note: the body texture is assigned from the pre-generated assets.
# No per-note tail nodes and no runtime-generated textures.

@export var note_texture: Texture2D

var mirror := false

var _body: Sprite2D
var _diameter := 80.0


func _ready() -> void:
	_body = $Body
	_body.texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS
	_body.texture = note_texture
	_body.flip_h = mirror
	_apply_size()


func set_note_texture(tex: Texture2D) -> void:
	note_texture = tex
	if _body == null:
		return
	_body.texture = tex
	_apply_size()


func set_mirror(on: bool) -> void:
	mirror = on
	if _body != null:
		_body.flip_h = on


func set_note_diameter(px: float) -> void:
	_diameter = maxf(8.0, px)
	if is_node_ready():
		_apply_size()


func _apply_size() -> void:
	if _body == null or _body.texture == null:
		return
	var tex_size: float = float(_body.texture.get_width())
	if tex_size <= 0.0:
		return
	var s := _diameter / tex_size
	_body.scale = Vector2(s, s)

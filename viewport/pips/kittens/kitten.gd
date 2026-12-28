extends Node3D
## William's kitten in any coat, short or long haired: fur layers and clips (made outside Napkin, in his Chibi Kitten
## folder; Credits.txt goes with it). Pips moves it and picks its clips: act() plays one, look_at_point() turns its head
## toward something as far as a neck goes, open_mouth() follows a meow. Clips named moves/... are in moves.res: Kitten walk,
## Trot and Gallop (from video of a real kitten), Climb, Sit, Eat, Fall, Bat, High five.

enum Coat { ORANGE_TABBY, GREY_TABBY, TORTOISESHELL, SIAMESE, BLACK, WHITE }

## texture, nose, lids, eyes, collar, rim light
const LOOKS := {
	Coat.ORANGE_TABBY: ["orange_tabby", "d98a78", "f2d3ae", "b9a23f", "3f8f8a", 0.10],
	Coat.GREY_TABBY: ["grey_tabby", "b9786c", "c9c4bc", "8fb04a", "c9503f", 0.12],
	Coat.TORTOISESHELL: ["tortoiseshell", "6b4742", "6e5a50", "d99a32", "5f9e6e", 0.22],
	Coat.SIAMESE: ["siamese", "5a3d35", "7a6053", "4f9be0", "b0648f", 0.12],
	Coat.BLACK: ["black", "3a2e2e", "4a4444", "d8b23a", "d8443c", 0.38],
	Coat.WHITE: ["white", "eda79b", "ffffff", "5fa9de", "e59aa8", 0.08],
}

@export var coat := Coat.ORANGE_TABBY: set = _set_coat
@export var long_hair := false: set = _set_long
## Layers up close. More is smoother and slower: 10 suits short hair, 14 long; 5-7 on phones still looks good.
@export_range(0, 40) var layers := 10: set = _set_layers
## Fewest layers used far away.
@export_range(0, 16) var min_layers := 5
## Distance at which layers start to drop, in metres.
@export var full_fur_distance := 5.0
@export_range(0.0, 2.0) var fur_length := 1.0: set = _set_len
## How much fur trails behind when the kitten moves.
@export_range(0.0, 1.0) var fur_drag := 0.25
@export var autoplay := "Idle"

const MOVES := preload("res://pips/kittens/moves.res")
const LOOK_YAW := 1.15        # rad: how far it turns its head
const LOOK_UP := 0.75
const LOOK_DOWN := 0.5

var _mats: Array[ShaderMaterial] = []
var _mesh: MeshInstance3D
var _fur: MeshInstance3D
var _skins: Array[ShaderMaterial] = []
static var _shell: ArrayMesh          # one copy shared by every kitten
static var _far_shell: ArrayMesh      # the same with a quarter of the triangles
static var _coats := {}               # the painted coats, kept once read: each level's kittens wear the same ones
var _surface := -1
var _anim: AnimationPlayer
var _skel: Skeleton3D
var _clip := ""
var _look_at := Vector3.ZERO
var _look_want := 0.0         # 0 looks where the clip looks, 1 at _look_at
var _look := Vector2.ZERO     # yaw, pitch it has turned its head by
var nod := Vector2.ZERO       # yaw, pitch the game adds (a shake of the head, a look over an edge)
var _mouth_t := -1.0
var _mouth_len := 0.0
var _mouth_peak := 0.0
var _shown := -1
var _prev := Vector3.ZERO
var _push := Vector3.ZERO

func _ready() -> void:
	_mesh = find_children("*", "MeshInstance3D", true, false)[0]
	_anim = find_children("*", "AnimationPlayer", true, false)[0]
	for i in _mesh.mesh.get_surface_count():
		var m := _mesh.mesh.surface_get_material(i)
		var part := ["Fur", "Coat", "Eyes", "Glint"].find(m.resource_name if m else "")
		var s := ShaderMaterial.new()
		s.shader = preload("res://pips/kittens/skin.gdshader")
		s.set_shader_parameter("part", part)
		_mesh.set_surface_override_material(i, s)
		_skins.append(s)
		if part == 0:
			_surface = i
	_mesh.lod_bias = 128.0      # automatic mesh LODs would scramble the painted coat
	# the layers live on their own mesh so they never enter the shadow pass
	if _shell == null:
		_shell = ArrayMesh.new()
		var fmt: int = _mesh.mesh.surface_get_format(_surface) & (Mesh.ARRAY_FORMAT_CUSTOM_MASK << Mesh.ARRAY_FORMAT_CUSTOM0_SHIFT)
		_shell.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, _mesh.mesh.surface_get_arrays(_surface), [], {}, fmt)
		_far_shell = preload("res://pips/kittens/far_fur.res")
	_fur = MeshInstance3D.new()
	_fur.name = "FurLayers"
	_fur.mesh = _shell
	_fur.skin = _mesh.skin
	_fur.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	_fur.extra_cull_margin = 0.2
	_mesh.add_sibling(_fur)
	_fur.transform = _mesh.transform
	_fur.skeleton = _mesh.skeleton
	for clip in ["Walk", "Idle", "Portrait"]:
		_anim.get_animation(clip).loop_mode = Animation.LOOP_LINEAR
	_skel = _mesh.get_parent() if _mesh.get_parent() is Skeleton3D else find_children("*", "Skeleton3D", true, false)[0]
	_anim.add_animation_library("moves", MOVES)
	_anim.mixer_applied.connect(_turn_head)
	_prev = global_position
	_build()
	act(autoplay)

func act(clip: String, speed := 1.0, blend := 0.18) -> void:
	"""Plays a clip (keeps going if it's already playing), at a speed."""
	if clip != _clip:
		_clip = clip
		_anim.play(clip, blend)
	_anim.speed_scale = speed

func at(clip: String, seconds: float, blend := 0.1) -> void:
	"""Holds a clip at a moment: for moves the game times itself."""
	act(clip, 1.0, blend)          # not 0: at a standstill the blend into the clip stands still too
	_anim.seek(seconds)

func look_at_point(p: Vector3, want: float) -> void:
	_look_at = p
	_look_want = want

func open_mouth(length: float, peak: float) -> void:
	_mouth_t = 0.0; _mouth_len = length; _mouth_peak = peak

func _turn_head() -> void:
	var neck := _skel.find_bone("Neck")
	var head := _skel.find_bone("Head")
	var dt := get_process_delta_time()
	var want := Vector2.ZERO
	if _look_want > 0.0:
		var body := _skel.global_transform
		var d: Vector3 = body.affine_inverse() * _look_at - _skel.get_bone_global_pose(head).origin
		var facing: Vector3 = _skel.get_bone_global_pose(head).basis.z
		var yaw := angle_difference(atan2(facing.x, facing.z), atan2(d.x, d.z))
		var pitch := asin(clampf(facing.normalized().y, -1, 1)) - atan2(d.y, Vector2(d.x, d.z).length())
		want = Vector2(clampf(yaw, -LOOK_YAW, LOOK_YAW), clampf(pitch, -LOOK_UP, LOOK_DOWN)) * _look_want
	_look = _look.lerp(want, 1.0 - exp(-7.0 * dt))
	var turn := _look + nod
	for b in [[neck, 0.4], [head, 0.6]]:
		var q := Quaternion(Vector3.UP, turn.x * b[1]) * Quaternion(Vector3.RIGHT, turn.y * b[1])
		_skel.set_bone_pose_rotation(b[0], _skel.get_bone_pose_rotation(b[0]) * q)
	if _mouth_t >= 0.0:
		_mouth_t += dt
		var open := smoothstep(0.0, _mouth_peak, _mouth_t) * (1.0 - smoothstep(_mouth_peak + 0.05, _mouth_len, _mouth_t))
		var jaw := _skel.find_bone("Jaw")
		_skel.set_bone_pose_rotation(jaw, _skel.get_bone_pose_rotation(jaw) * Quaternion(Vector3.RIGHT, open * 0.36))
		if _mouth_t > _mouth_len: _mouth_t = -1.0

func _set_layers(v: int) -> void:
	layers = v
	if is_node_ready():
		_build()

func _set_len(v: float) -> void:
	fur_length = v
	for m in _mats:
		m.set_shader_parameter("length_scale", v)

func _set_coat(v: Coat) -> void:
	coat = v
	if is_node_ready():
		_dress()

func _set_long(v: bool) -> void:
	long_hair = v
	if is_node_ready():
		_dress()

func _dress() -> void:
	var look: Array = LOOKS[coat]
	if not _coats.has(look[0]): _coats[look[0]] = load("res://pips/kittens/coats/%s.png" % look[0])
	var tex: Texture2D = _coats[look[0]]
	for m in _skins:
		m.set_shader_parameter("coat", tex)
		m.set_shader_parameter("nose_colour", Color(look[1]))
		m.set_shader_parameter("lid_colour", Color(look[2]))
		m.set_shader_parameter("eye_colour", Color(look[3]))
		m.set_shader_parameter("collar_colour", Color(look[4]))
	for m in _mats:
		m.set_shader_parameter("coat", tex)
		m.set_shader_parameter("rim_light", look[5])
		m.set_shader_parameter("long_hair", 1.0 if long_hair else 0.0)

func _build() -> void:
	_mats.clear()
	_shown = -1
	var shader: Shader = preload("res://pips/kittens/fur.gdshader")
	for i in layers:
		var m := ShaderMaterial.new()
		m.shader = shader
		m.set_shader_parameter("strand_map", preload("res://pips/kittens/strands.png"))
		_mats.append(m)
	_set_len(fur_length)
	_dress()
	_show(layers)

func _show(count: int) -> void:
	count = clampi(count, 0, layers)
	if count == _shown or _surface < 0:
		return
	_shown = count
	_fur.visible = count > 0
	for i in count:
		var top := 1.0 - 0.4 / count
		var h := top * pow(float(i + 1) / count, 0.7)     # closer together near the tips, where gaps show
		_mats[i].set_shader_parameter("layer", h)
		_mats[i].set_shader_parameter("layer_gap", h - top * pow(float(i) / count, 0.7))
		_mats[i].render_priority = -1 - i      # tips first, so hidden fur underneath is skipped
		_mats[i].next_pass = _mats[i + 1] if i + 1 < count else null
	if count > 0:
		_fur.set_surface_override_material(0, _mats[0])

func _process(delta: float) -> void:
	_anim.active = is_visible_in_tree()        # hidden kittens cost nothing
	if not _anim.active:
		return
	var cam := get_viewport().get_camera_3d()
	if cam:
		var d := cam.global_position.distance_to(global_position + Vector3.UP * scale.y)
		var want := layers if d <= full_fur_distance else maxi(mini(min_layers, layers), roundi(layers * full_fur_distance / d))
		var shape := _far_shell if d > full_fur_distance * (0.95 if _fur.mesh == _far_shell else 1.05) else _shell
		if _fur.mesh != shape:
			_fur.mesh = shape
			_fur.set_surface_override_material(0, _mats[0] if _shown > 0 else null)
		if absi(want - _shown) > 1 or want == layers:
			_show(want)
	var v := (global_position - _prev) / maxf(delta, 0.001)
	_prev = global_position
	var target := (-v * fur_drag).limit_length(0.6) + Vector3(0, -0.12, 0)
	target.x += sin(Time.get_ticks_msec() * 0.0017) * 0.04
	var old := _push
	_push = _push.lerp(target, 1.0 - exp(-8.0 * delta))
	if _push.is_equal_approx(old):
		return
	for i in _shown:
		_mats[i].set_shader_parameter("push", _push)

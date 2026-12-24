extends RefCounted
## The light on highlights (T578), `pres.light`: a hover spreads from the pointer, a selection deepens from the click, a
## pull's colour rises from its footprint. Only colour moves: a mesh is always whole from its first frame (G01).
##
## Steps shader parameters while something is moving and nothing at all once it has settled, so an idle window stays
## idle. What `overlay` shows is the tools' (ToolContext.view); a hover that has left is copied to a node of its own to fade.
## Entry points: hover, hovering, leave, pull, select, selecting, step.

const HOVER_S := 0.14  # tunable: Seconds the hover light takes to spread across what's under the pointer. (T578)
const SELECT_S := 0.10  # tunable: Seconds a selection takes to deepen from the click. (T578)
const PULL_S := 0.18  # tunable: Seconds amber takes to rise from the footprint to the pulled face. (T578)
const KINDLE_S := 0.05  # tunable: Seconds a hover takes to reach its strength; a pointer passing over leaves hardly a trace. (T578)
const FADE_S := 0.08  # tunable: Seconds a hover takes to fade once the pointer has left. (T578)
const FADING := 3           # hovers fading at once; one more takes the oldest's place
const STEP_MAX := 0.034     # after a slow frame the light goes on from where it was, not past it

const Geo := preload("res://tool_geometry.gd")

static var animated := true          # Preferences: view.highlights

var overlay: MeshInstance3D          # main.gd's preview node
var hover_material: ShaderMaterial
var selected_material: ShaderMaterial
var pull_materials := {}             # style -> ShaderMaterial
var pointer: Callable                # -> what's under the pointer, as inference.pick answers

var _hover := {}                     # {tris, mesh, origin, reach, t, lit}
var _fading: Array[Dictionary] = []  # the same, with the node and material that show it, newest last
var _spare: Array[MeshInstance3D] = []
var _pull := {}                      # {mesh, style, reach, t}
var _select_t := 1.0


static func _moves() -> bool:
	return animated and DisplayServer.accessibility_should_reduce_animation() != 1      # the Mac's Reduce motion


static func _ease(t: float) -> float:
	return 1.0 - pow(1.0 - clampf(t, 0.0, 1.0), 2.0)


static func _reach(box: AABB, from: Vector3) -> float:
	"""Metres from a point to the farthest corner of a box: a mesh's own box is known, its corners would be a walk."""
	var far := 0.0
	for i in 8: far = maxf(far, box.get_endpoint(i).distance_to(from))
	return maxf(far, 0.001)


static func _put(mat: ShaderMaterial, h: Dictionary) -> void:
	mat.set_shader_parameter("origin", h.origin)
	mat.set_shader_parameter("reach", h.reach)
	mat.set_shader_parameter("progress", _ease(h.t))
	mat.set_shader_parameter("strength", h.lit)


# ---------------- hover ----------------
func hovering(tris: PackedVector3Array) -> bool:
	return not _hover.is_empty() and _hover.mesh == overlay.mesh and _hover.tris == tris


func hover(tris: PackedVector3Array) -> void:
	"""`overlay` now shows these triangles as the hover. One still fading comes back as it was, so a pointer going to
	and fro over an edge doesn't restart it."""
	var h := {}
	for f in _fading:
		if f.tris == tris:
			h = f
			_put_out(f)
			break
	if h.is_empty():
		var box: AABB = overlay.mesh.get_aabb()
		var hit: Dictionary = pointer.call() if pointer.is_valid() else {}
		var from: Vector3 = Geo.m2g(hit.point) if hit.get("hit", false) else box.get_center()
		var still := not _moves()
		h = {"origin": from, "reach": _reach(box, from), "t": 1.0 if still else 0.0, "lit": 1.0 if still else 0.0}
	_hover = {"tris": tris, "mesh": overlay.mesh, "origin": h.origin, "reach": h.reach, "t": h.t, "lit": h.lit}
	_put(hover_material, _hover)


func leave() -> void:
	"""What `overlay` shows is about to go: a hover fades from a node of its own. One cleared behind the tools' back
	(its board changed) just goes."""
	var h := _hover
	_hover = {}
	if h.is_empty() or h.mesh != overlay.mesh or h.lit <= 0.0 or not _moves(): return
	if _fading.size() >= FADING: _put_out(_fading[0])
	var node: MeshInstance3D = _spare.pop_back() if not _spare.is_empty() else _fade_node()
	node.mesh = h.mesh
	node.material_override.set_shader_parameter("color", hover_material.get_shader_parameter("color"))
	node.visible = true
	h.node = node
	_put(node.material_override, h)
	_fading.append(h)


func _fade_node() -> MeshInstance3D:
	var node := MeshInstance3D.new()
	node.material_override = hover_material.duplicate()
	node.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	overlay.get_parent().add_child(node)
	return node


func _put_out(f: Dictionary) -> void:
	_fading.erase(f)
	f.node.visible = false
	f.node.mesh = null
	_spare.append(f.node)


# ---------------- a pull ----------------
func pull(style: String, length_m: float, before: Mesh) -> void:
	"""`overlay` now shows a pull this long. It is the same pull when the mesh it replaced was: the light goes on."""
	var on: bool = not _pull.is_empty() and _pull.mesh == before and _pull.style == style
	var t: float = _pull.t if on else (0.0 if _moves() else 1.0)
	_pull = {"mesh": overlay.mesh, "style": style, "reach": maxf(length_m, 0.001), "t": t}
	_put_pull()


func _put_pull() -> void:
	var mat: ShaderMaterial = pull_materials[_pull.style]
	mat.set_shader_parameter("reach", _pull.reach)
	mat.set_shader_parameter("progress", _ease(_pull.t))


# ---------------- selection ----------------
func select(ids: Array, box: AABB) -> void:
	"""These were just picked, filling this box: deepen from the click when the pointer is on one, else at once (a box
	selection, Select all, a board the program picked)."""
	var hit: Dictionary = pointer.call() if pointer.is_valid() and _moves() else {}
	_select_t = 1.0
	if hit.get("hit", false) and (ids.has(hit.body) or ids.has(hit.rect)):
		_select_t = 0.0
		var from := Geo.m2g(hit.point)
		selected_material.set_shader_parameter("origin", from)
		selected_material.set_shader_parameter("reach", _reach(box, from))
	selected_material.set_shader_parameter("progress", _ease(_select_t))


func selecting() -> bool:
	return _select_t < 1.0


# ---------------- time ----------------
func step(delta: float) -> void:
	if delta <= 0.0: return
	var dt := minf(delta, STEP_MAX)
	if not _hover.is_empty() and (_hover.t < 1.0 or _hover.lit < 1.0):
		_hover.t = minf(_hover.t + dt / HOVER_S, 1.0)
		_hover.lit = minf(_hover.lit + dt / KINDLE_S, 1.0)
		_put(hover_material, _hover)
	for f in _fading.duplicate():
		f.lit -= dt / FADE_S
		if f.lit <= 0.0: _put_out(f)
		else: _put(f.node.material_override, f)
	if not _pull.is_empty() and _pull.t < 1.0:
		_pull.t = minf(_pull.t + dt / PULL_S, 1.0)
		_put_pull()
	if _select_t < 1.0:
		_select_t = minf(_select_t + dt / SELECT_S, 1.0)
		selected_material.set_shader_parameter("progress", _ease(_select_t))

extends Node3D
## Guides (H486, P2 of docs/proposals/presenter-split.md), `m.pres.guide_layer`: the drag guide through a grab point, the
## dashed preview, and the saved construction guides (`saved_guides`, newest first, up to the last Delete Guides).
## Moved unchanged from presenter.gd (group c); the presenter holds this node and forwards the public names.

const Geo := preload("res://tool_geometry.gd")
const Palette := preload("res://palette.gd")
const GUIDE_EXTENT := 10000.0  # each side of the saved point, in model mm
const GUIDE_POINT_PX := 6.0    # tunable: A guide point's cross reaches this many screen pixels each way at any zoom. (H655)
const GUIDE_POINT_MM := 3.0    # the cross's reach with no camera to measure the screen by
const LOOK_NAMES := ["default", "pencil", "blueprint", "chalk", "scribe", "ink"]
const LOOKS := {
	"default": {},
	"pencil": {
		"color": Color(0.32, 0.30, 0.27, 0.72), "width_pt": 1.1, "taper": Vector3(0.6, 2.0, 10.0),
		"dash_px": 7.0, "gap_px": 5.0, "fade_start": 6.0, "fade_end": 18.0, "bias": 0.0005,
		"point_color": Color(0.28, 0.25, 0.22, 0.88), "point_width_pt": 1.4, "point_px": 8.0, "point_gap": 0.35,
	},
	"blueprint": {
		"color": Color(0.18, 0.38, 0.58, 0.78), "width_pt": 1.0, "taper": Vector3(0.65, 2.0, 12.0),
		"dash_px": 14.0, "gap_px": 6.0, "fade_start": 8.0, "fade_end": 24.0, "bias": -1.0,
		"point_color": Color(0.14, 0.34, 0.56, 0.92), "point_width_pt": 1.3, "point_px": 8.0, "point_gap": 0.35, "point_diamond": true,
	},
	"chalk": {
		"color": Color(0.42, 0.40, 0.38, 0.80), "width_pt": 1.35, "taper": Vector3(0.55, 1.5, 10.0),
		"dash_px": 3.0, "gap_px": 4.0, "fade_start": 6.0, "fade_end": 18.0, "bias": 0.0004,
		"point_color": Color(0.36, 0.34, 0.32, 0.92), "point_width_pt": 1.9, "point_px": 7.0, "point_gap": 0.0,
	},
	"scribe": {
		"color": Color(0.36, 0.32, 0.28, 0.44), "width_pt": 0.9, "taper": Vector3(0.5, 1.5, 9.0),
		"dash_px": 0.0, "gap_px": 0.0, "fade_start": 5.0, "fade_end": 16.0, "bias": 0.0004,
		"point_color": Color(0.30, 0.26, 0.22, 0.85), "point_width_pt": 1.6, "point_px": 9.0, "point_gap": 0.35,
	},
	"ink": {
		"color": Color(0.22, 0.24, 0.28, 0.85), "width_pt": 1.35, "taper": Vector3(0.45, 1.5, 8.0),
		"model_dashed": true, "gap_frac": 0.25, "fade_start": 7.0, "fade_end": 20.0, "bias": 0.0012,
		"point_color": Color(0.15, 0.42, 0.45, 0.92), "point_width_pt": 2.0, "point_px": 7.0, "point_gap": 0.0,
	},
}

var pres   # the presenter: line_mesh and the line constants
var look := "default"

var guides: MeshInstance3D
var dashed_lines: MeshInstance3D
var saved_guide_lines: MeshInstance3D
var saved_guides: Array[Dictionary] = []   # newest first, up to the last Delete Guides action
var _drawn_view := Transform3D()           # the camera the guide points' crosses were sized for
var _drawn_vp_h := 0.0
var cross_reach := {}                      # guide point id -> the cross's reach in model mm, as drawn (tests read it)


func draw_guides(ref: Vector3, axis: int, plane_axis: int) -> void:
	if guides == null:
		guides = MeshInstance3D.new(); add_child(guides)
	guides.mesh = null
	# T621: a locked plane is the drawing's grid with a hint of its axis's colour; without that grid, strong lines.
	var on_grid: bool = plane_axis >= 0 and pres.grid.shows_planes()
	pres.grid.locked = {"ref": ref, "axis": plane_axis} if on_grid else {}
	var segs := PackedVector3Array()
	var col := Palette.GUIDE
	if axis >= 0:
		var v := Geo.axis_vector(axis)
		var k := -3000.0
		while k < 3000.0:                                # dotted line along the axis through the grab point
			segs.append_array([ref + v * k, ref + v * (k + 14.0)])
			k += 30.0
		col = [Palette.AXIS_X, Palette.AXIS_Y, Palette.AXIS_Z][axis]
	if plane_axis >= 0 and not on_grid:
		var u := Geo.axis_vector((plane_axis + 1) % 3) * 600.0
		var w := Geo.axis_vector((plane_axis + 2) % 3) * 600.0
		for k in range(-6, 7):
			segs.append_array([ref + u * (k / 6.0) - w, ref + u * (k / 6.0) + w, ref + w * (k / 6.0) - u, ref + w * (k / 6.0) + u])
		col = [Color(Palette.AXIS_X, 0.5), Color(Palette.AXIS_Y, 0.5), Color(Palette.AXIS_Z, 0.5)][plane_axis]
	if not segs.is_empty():
		guides.mesh = pres.line_mesh(segs, col)


func clear_guides() -> void:
	pres.grid.locked = {}
	if guides: guides.mesh = null


func draw_dashed(segments: PackedVector3Array, color: Color) -> void:
	_set_dashed_preview(segments, color)


func _set_dashed_preview(segments: PackedVector3Array, color: Color, model_dashed := false) -> void:
	if dashed_lines == null:
		dashed_lines = MeshInstance3D.new()
		dashed_lines.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		add_child(dashed_lines)
	dashed_lines.mesh = null if segments.is_empty() else pres.line_mesh(segments, color, pres.LINE_PX, -1.0, not model_dashed, model_dashed)


static func _guide_dashes(point: Vector3, direction: Vector3) -> PackedVector3Array:
	# Two halves from the guide point outward, so the dash pattern starts at the point both ways.
	var extent := direction * GUIDE_EXTENT
	return PackedVector3Array([point, point + extent, point, point - extent])


func preview_guide(start: Vector3, point: Vector3, direction: Vector3) -> void:
	var segments := PackedVector3Array([start, point])
	if direction != Vector3.ZERO:
		segments.append_array(_guide_dashes(point, direction))
	_set_dashed_preview(segments, Palette.GUIDE, true)


func clear_dashed() -> void:
	if dashed_lines: dashed_lines.mesh = null


static func _journal_guide(op: Dictionary) -> Dictionary:
	var point: Array = op.point
	var direction: Array = op.get("direction", [0, 0, 0])
	return {"id": op.id, "point": Vector3(point[0], point[1], point[2]),
		"direction": Vector3(direction[0], direction[1], direction[2]).normalized()}


func rebuild_guides(ops: Array, from_journal := false) -> void:
	var drawn := {}
	if not from_journal:
		for guide in saved_guides: drawn[guide.id] = guide
	var next: Array[Dictionary] = []
	for i in range(ops.size() - 1, -1, -1):
		var op: Dictionary = ops[i]
		if op.type == "delete_guides": break
		if op.type != "guide": continue
		if drawn.has(op.id):
			next.append(drawn[op.id])
		else:
			next.append(_journal_guide(op))
	if next == saved_guides: return
	saved_guides = next
	_draw_guides()


func _process(_delta: float) -> void:
	# H655: a guide point's cross keeps its size on screen, so it's redrawn when the view changes (only with points).
	if saved_guides.is_empty() or not _has_points(): return
	var cam := _camera()
	if cam == null: return
	if cam.global_transform != _drawn_view or _viewport_h() != _drawn_vp_h:
		_draw_guides()


func _has_points() -> bool:
	for guide in saved_guides:
		if guide.direction == Vector3.ZERO: return true
	return false


func _camera() -> Camera3D:
	var vp := get_viewport() if is_inside_tree() else null
	var cam: Camera3D = vp.get_camera_3d() if vp != null else null
	return cam if cam != null and is_instance_valid(cam) else null


func _viewport_h() -> float:
	var vp := get_viewport() if is_inside_tree() else null
	return maxf(1.0, vp.get_visible_rect().size.y) if vp != null else 0.0


func set_look(name: String) -> bool:
	if not LOOKS.has(name): return false
	if look == name: return true
	look = name
	_draw_guides()
	return true


func _reach_mm(point: Vector3, cam: Camera3D, px := GUIDE_POINT_PX) -> float:
	"""px of screen in model mm at this point (was a fixed 3 mm: under a pixel from a few metres, H655)."""
	if cam == null: return GUIDE_POINT_MM
	var world_h := cam.size
	if cam.projection != Camera3D.PROJECTION_ORTHOGONAL:
		var depth := (Geo.m2g(point) - cam.global_position).dot(-cam.global_transform.basis.z)
		if depth <= 0.0: return GUIDE_POINT_MM
		world_h = 2.0 * depth * tan(deg_to_rad(cam.fov * 0.5))
	return px * world_h / _viewport_h() * 1000.0


func _point_segments(point: Vector3, reach: float, spec: Dictionary) -> PackedVector3Array:
	var out := PackedVector3Array()
	var gap := float(spec.get("point_gap", 0.0)) * reach
	for axis in [Vector3.RIGHT, Vector3.UP, Vector3.BACK]:
		if gap > 0.0:
			out.append_array([point - axis * reach, point - axis * gap, point + axis * gap, point + axis * reach])
		else:
			out.append_array([point - axis * reach, point + axis * reach])
	if spec.get("point_diamond", false):
		var d := reach * 0.45
		var pts := [point + Vector3.RIGHT * d, point + Vector3.UP * d, point - Vector3.RIGHT * d, point - Vector3.UP * d]
		for i in 4:
			out.append_array([pts[i], pts[(i + 1) % 4]])
	return out


func _guide_part_mesh(part_segs: PackedVector3Array, is_line: bool) -> ArrayMesh:
	var spec: Dictionary = LOOKS.get(look, {})
	if spec.is_empty():
		return pres.line_mesh(part_segs, Palette.GUIDE, pres.LINE_PX, -1.0, false, is_line)
	var col: Color = spec.color if is_line else spec.get("point_color", spec.color)
	var width_pt: float = spec.width_pt if is_line else spec.get("point_width_pt", spec.width_pt)
	var bias: float = spec.get("bias", -1.0)
	var model_dashed: bool = is_line and spec.get("model_dashed", false)
	var screen_dashed: bool = is_line and float(spec.get("dash_px", 0.0)) > 0.0
	var part: ArrayMesh = pres.line_mesh(part_segs, col, width_pt, bias, screen_dashed, model_dashed)
	var mat := (part.surface_get_material(0) as ShaderMaterial).duplicate() as ShaderMaterial
	var scale := float(mat.get_shader_parameter("width_px")) / maxf(width_pt, 0.01)
	if is_line:
		if spec.has("taper"):
			mat.set_shader_parameter("taper", spec.taper)
		if spec.get("fade_end", 0.0) > spec.get("fade_start", 0.0):
			mat.set_shader_parameter("fade_start", spec.fade_start)
			mat.set_shader_parameter("fade_end", spec.fade_end)
		if screen_dashed:
			mat.set_shader_parameter("dash_px", float(spec.dash_px) * scale)
			mat.set_shader_parameter("gap_px", float(spec.gap_px) * scale)
		if model_dashed and spec.has("gap_frac"):
			mat.set_shader_parameter("gap_frac", float(spec.gap_frac))
	part.surface_set_material(0, mat)
	return part


func apply_palette() -> void:
	"""Redraw already-placed construction guides when Palette.GUIDE changes (H728).
	Named looks (pencil, blueprint, chalk, scribe, ink) keep their own styled colours."""
	if not saved_guides.is_empty():
		_draw_guides()


func _draw_guides() -> void:
	var segments := PackedVector3Array()      # guide lines, dashed
	var crosses := PackedVector3Array()       # guide points, solid
	var cam := _camera()
	_drawn_view = cam.global_transform if cam != null else Transform3D()
	_drawn_vp_h = _viewport_h()
	cross_reach = {}
	var spec: Dictionary = LOOKS.get(look, {})
	var point_px := float(spec.get("point_px", GUIDE_POINT_PX))
	for guide in saved_guides:
		var point: Vector3 = guide.point
		if guide.direction == Vector3.ZERO:
			var reach := _reach_mm(point, cam, point_px)
			cross_reach[guide.id] = reach
			crosses.append_array(_point_segments(point, reach, spec))
		else:
			segments.append_array(_guide_dashes(point, guide.direction))
	if saved_guide_lines == null:
		saved_guide_lines = MeshInstance3D.new()
		saved_guide_lines.name = "ConstructionGuides"
		saved_guide_lines.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		add_child(saved_guide_lines)
	var mesh: ArrayMesh = null
	for part_segs in [segments, crosses]:
		if part_segs.is_empty(): continue
		var part: ArrayMesh = _guide_part_mesh(part_segs, part_segs == segments)
		if mesh == null:
			mesh = part
			continue
		mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, part.surface_get_arrays(0), [], {},
			Mesh.ARRAY_CUSTOM_RGBA_FLOAT << Mesh.ARRAY_FORMAT_CUSTOM0_SHIFT)
		mesh.surface_set_material(mesh.get_surface_count() - 1, part.surface_get_material(0))
	saved_guide_lines.mesh = mesh


func add_saved(guide: Dictionary) -> void:
	"""A predicted guide: newest first, drawn at once."""
	saved_guides.push_front(guide)
	_draw_guides()


func forget_saved(id) -> void:
	for i in saved_guides.size():
		if saved_guides[i].id != id: continue
		saved_guides.remove_at(i)
		_draw_guides()
		break


## Reference provider: guides and guide points currently drawn and visible (empty when hidden).
func visible_guides() -> Array[Dictionary]:
	if is_inside_tree() and not is_visible_in_tree(): return []
	if saved_guide_lines != null and (not is_instance_valid(saved_guide_lines) or not saved_guide_lines.visible):
		return []
	return saved_guides

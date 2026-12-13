extends Node3D
## Guides (H486, P2 of docs/proposals/presenter-split.md), `m.pres.guide_layer`: the drag guide through a grab point, the
## dashed preview, and the saved construction guides (`saved_guides`, newest first, up to the last Delete Guides).
## Moved unchanged from presenter.gd (group c); the presenter holds this node and forwards the public names.

const Geo := preload("res://tool_geometry.gd")
const GUIDE_EXTENT := 10000.0  # each side of the saved point, in model mm

var pres   # the presenter: line_mesh and the line constants

var guides: MeshInstance3D
var dashed_lines: MeshInstance3D
var saved_guide_lines: MeshInstance3D
var saved_guides: Array[Dictionary] = []   # newest first, up to the last Delete Guides action


func draw_guides(ref: Vector3, axis: int, plane_axis: int) -> void:
	if guides == null:
		guides = MeshInstance3D.new(); add_child(guides)
	guides.mesh = null
	var segs := PackedVector3Array()
	var col := Color(0.4, 0.4, 0.4)
	if axis >= 0:
		var v := Geo.axis_vector(axis)
		var k := -3000.0
		while k < 3000.0:                                # dotted line along the axis through the grab point
			segs.append_array([ref + v * k, ref + v * (k + 14.0)])
			k += 30.0
		col = [Color(0.85, 0.1, 0.1), Color(0.1, 0.6, 0.1), Color(0.1, 0.25, 0.9)][axis]
	if plane_axis >= 0:
		var u := Geo.axis_vector((plane_axis + 1) % 3) * 600.0
		var w := Geo.axis_vector((plane_axis + 2) % 3) * 600.0
		for k in range(-6, 7):
			segs.append_array([ref + u * (k / 6.0) - w, ref + u * (k / 6.0) + w, ref + w * (k / 6.0) - u, ref + w * (k / 6.0) + u])
		col = [Color(0.85, 0.1, 0.1, 0.5), Color(0.1, 0.6, 0.1, 0.5), Color(0.1, 0.25, 0.9, 0.5)][plane_axis]
	if not segs.is_empty():
		guides.mesh = pres.line_mesh(segs, col)


func clear_guides() -> void:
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
	_set_dashed_preview(segments, pres.GUIDE_COLOR, true)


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


func _draw_guides() -> void:
	var segments := PackedVector3Array()      # guide lines, dashed
	var crosses := PackedVector3Array()       # guide points, solid
	for guide in saved_guides:
		var point: Vector3 = guide.point
		if guide.direction == Vector3.ZERO:
			for axis in [Vector3.RIGHT, Vector3.UP, Vector3.BACK]:
				crosses.append(point - axis * 3.0)
				crosses.append(point + axis * 3.0)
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
		var part: ArrayMesh = pres.line_mesh(part_segs, pres.GUIDE_COLOR, pres.LINE_PX, -1.0, false, part_segs == segments)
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

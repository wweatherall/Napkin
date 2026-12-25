extends MeshInstance3D
## A spun board's centre line (H864), `pres.centre_lines`: dotted, seen through the board, while the board is selected or
## under the pointer, and never otherwise. It is the way back to the outline: Select opens it with a double-click.
## The lines come from bodies.json (`cuts.body_centre_lines`). Entry points: show_for, clear, at.

const Palette := preload("res://palette.gd")
const Geo := preload("res://tool_geometry.gd")
const NEAR_PX := 6.0           # how close to the line the pointer is on it
const DOT_PX := 2.5
const GAP_PX := 4.5

var pres                       # presenter.gd
var _shown: Array = []         # the boards whose line shows
var _near := ""                # the one under the pointer, drawn stronger
var _drawn := []


func show_for(bodies: Array, screen: Vector2) -> void:
	"""Show the lines of these boards. One already showing stays while the pointer is on it, past the board's ends too."""
	var known: Dictionary = pres.cuts.body_centre_lines
	var kept: Dictionary = at(screen)
	_shown = bodies.filter(func(b): return known.has(b) and pres.body_tris.has(b) and not pres.sel.is_hidden(b))
	if not kept.is_empty() and not _shown.has(kept.body) and not pres.sel.is_hidden(kept.body): _shown.append(kept.body)
	_near = at(screen).get("body", "")
	var now := [_shown, _near, _shown.map(func(b): return known[b])]
	if now == _drawn: return
	_drawn = now.duplicate(true)
	mesh = null
	for layer in [[_shown.filter(func(b): return b != _near), 1.6], [_shown.filter(func(b): return b == _near), 3.0]]:
		if layer[0].is_empty(): continue
		var ends := PackedVector3Array()
		for b in layer[0]: ends.append_array([known[b].a, known[b].b])
		var made: ArrayMesh = pres.through(pres.line_mesh(ends, Palette.SELECTED_LINE, layer[1]))
		var look: ShaderMaterial = made.surface_get_material(0)
		look.set_shader_parameter("dash_px", DOT_PX * layer[1] / 1.6)
		look.set_shader_parameter("gap_px", GAP_PX)
		if mesh == null: mesh = made
		else:
			mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, made.surface_get_arrays(0), [], {}, made.surface_get_format(0))
			mesh.surface_set_material(1, look)


func clear() -> void:
	_shown = []
	_near = ""
	_drawn = []
	mesh = null


func at(screen: Vector2) -> Dictionary:
	"""The shown line under the pointer: {body, object}, or {}."""
	var cam: Camera3D = pres._camera()
	if cam == null: return {}
	for b in _shown:
		var line: Dictionary = pres.cuts.body_centre_lines.get(b, {})
		if line.is_empty(): continue
		var a := Geo.m2g(line.a)
		var z := Geo.m2g(line.b)
		if cam.is_position_behind(a) or cam.is_position_behind(z): continue
		var on := Geometry2D.get_closest_point_to_segment(screen, cam.unproject_position(a), cam.unproject_position(z))
		if on.distance_to(screen) <= NEAR_PX: return {"body": b, "object": line.object}
	return {}

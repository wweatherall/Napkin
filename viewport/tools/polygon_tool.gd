extends "res://tools/drawing.gd"
const Profiles := preload("res://profiles.gd")
## Polygon (T84, I64): centre, then circumradius; Circle's click/drag gesture (I43). A corner follows the cursor.
## Before a gesture the box is the side count: type 8 (Return optional; the centre click takes it) or 8s. During one,
## `8s` + Return sets the sides and a plain number is the radius (I73). No key yet (Q33).
##
## `Ns` sets the sides (kept while the window is open); draft through `ctx.model.polygon_geometry`.
## Entry points: TOOL, commit_polygon, set_sides, accepts_idle.

const NEEDS := "A polygon needs a radius"
const TOOL := {"id": "polygon", "label": "Polygon", "key": KEY_NONE, "order": 37, "show_links": true}
const DEFAULT_SIDES := 6
static var MIN_SIDES: int:
	get: return Units.shared_facts().get("polygon_sides", {}).get("min", 0)
static var MAX_SIDES: int:
	get: return Units.shared_facts().get("polygon_sides", {}).get("max", 0)

var _pending_sides := ""
var sides := DEFAULT_SIDES      # kept when the gesture or the tool is left
var state := {}


func reset_shape() -> void:
	state = {}


func shape_hint() -> String:
	return "Polygon (%d sides): type the sides, then click a face or the ground for the centre, then click or type a radius + Enter; %s" % [sides, DrawPlane.LOCK_HINT]


func started() -> bool:
	return state.get("active", false)


func shape_takes() -> Array:
	"""Before a gesture a plain whole number is the side count (I73); during one, or just after, it's the radius."""
	if not busy() and not retypable(): return [{"kind": "sides", "bare": true}]
	return [{"kind": "sides"}, {"kind": "length"}]


func accepts_idle(ch: String, typed_so_far: String) -> bool:
	"""Characters taken before a gesture (keys.gd): a side count, `8s`. Letters stay tool keys until a digit."""
	return ch in "0123456789" or (ch.to_lower() == "s" and typed_so_far.is_valid_int()) \
		or super.accepts_idle(ch, typed_so_far)


func shape_plane() -> Dictionary:
	return {"points": [state["origin"]], "normal": state["n"], "on": state["on"], "round": true}


func shape_move(screen: Vector2) -> void:
	_radius_drag(screen)


func shape_click(screen: Vector2) -> void:
	if started():
		follow(screen)
		_finish()
		return
	var tilted: bool = draw_plane.has_plane()
	var p := start_pick(screen)
	if not p.get("hit", false): return
	if ctx.selection.edit_blocked(p["body"]): return
	var on: String = p["body"]
	if p["rect"] != "": on = ctx.model.profile(p["rect"]).get("on", "")
	_take_typed_sides()
	var xdir: Vector3 = draw_plane.xdir if tilted else Vector3.ZERO
	if tilted: ctx.view.clear_preview()
	forget_last()
	state = {"active": true, "origin": p["point"], "n": p["normal"], "on": on, "touch": p.get("touch", {}), "radius": 0.0, "x": Vector3.ZERO,
		"tilted": tilted, "xdir": xdir, "clicked": p.get("clicked", on)}
	state["start"] = plane_of(state)
	ctx.ui.clear_typed()   # the radius starts from an empty box (I72's purpose, kept by I73)
	press_started(screen)


func shape_key(e: InputEventKey) -> bool:
	if not started() or not turn_by_arrow(state, e, state["origin"]): return false
	if state["radius"] > 0.0: _preview()      # the size drawn so far, on its new plane
	ctx.view.hide_marker()
	refresh_turn()
	return true


func axes_now() -> bool:
	return started()


func release(screen: Vector2) -> void:
	if not press_released().get("drag", false) or not state.get("active", false): return
	follow(screen)
	_finish()


func shape_typed(txt: String) -> void:
	var t := txt.strip_edges().to_lower()
	if t.ends_with("s"):
		set_sides(t.left(-1).strip_edges())
	elif state.get("active", false):
		if size_ok(absf(float(t)), NEEDS): commit_polygon(absf(float(t)))
	elif retypable():
		amend_last(t)
	else:
		set_sides(t)   # before a gesture the box is the side count (I73)


func retype_op(txt: String, op: Dictionary) -> Dictionary:
	var radius := absf(float(txt))
	if not size_ok(radius, NEEDS): return {}
	op.radius = radius
	return {"profile": Profiles.polygon_profile(op)}


## A side count typed before the centre click and not entered yet still counts: the box said Sides (I73).
## Right after a finished polygon the box says Radius, so a plain number there was for that last shape, not sides.
func _take_typed_sides() -> void:
	var raw := ctx.ui.typed_text().strip_edges().to_lower()
	if retypable() and not raw.ends_with("s"): return
	var pending := raw.trim_suffix("s").strip_edges()
	if pending.is_valid_int(): set_sides(pending)


func shape_keep_typed() -> void:
	_take_typed_sides()


func set_sides(txt: String) -> void:
	if not txt.is_valid_int(): return
	if not Units.has_facts():
		_pending_sides = txt
		return
	var n := int(txt)
	if n < MIN_SIDES or n > MAX_SIDES: return
	sides = n
	if state.get("active", false) and state["radius"] > 0.0: _preview()
	ctx.ui.refresh_hint()
	ctx.ui.refresh_measurements()


func apply_waiting_for_sides() -> void:
	if _pending_sides == "": return
	set_sides(_pending_sides)
	_pending_sides = ""


func shape_label() -> String:
	return "Radius" if state.get("active", false) or retypable() else "Sides"


func shape_value() -> String:
	return ctx.ui.format_length(state["radius"]) if state.get("active", false) else str(sides)


func _radius_drag(screen: Vector2) -> void:
	var res := Geo.radius_drag(ctx.pick.ray(screen), state["origin"], state["n"], state["on"], GEOMETRY_TOLERANCE_MM,
		func(hit: Dictionary) -> Dictionary: return ctx.pick.snap(hit, screen), ctx.pick.on_grid)
	if res.is_empty(): return
	ctx.view.marker(res["pick"])
	state["point_snap"] = res["point_snap"]
	state["radius"] = res["radius"]
	if res["radius"] >= GEOMETRY_TOLERANCE_MM: state["x"] = res["v"].normalized()
	_preview()
	ctx.ui.refresh_measurements()


func _preview() -> void:
	var shape := ctx.model.polygon_geometry(state["origin"], state["n"], state["radius"], sides, state["x"])
	ctx.view.preview(shape.tris, "profile", shape.lines, Palette.DRAWING_LINE)
	note_lands(_board())


func _finish() -> void:
	if not pointer_distance_ok(state["radius"], state.get("point_snap", false)): return
	commit_polygon(state["radius"])


func commit_polygon(radius: float) -> void:
	if not is_finite(radius) or radius < GEOMETRY_TOLERANCE_MM: return
	var xdir: Vector3 = state["xdir"] if state.get("tilted", false) else Vector3.ZERO
	stand_on(state, _board(radius))
	var plane := Geo.plane_ref(state["origin"], state["n"], state["on"], xdir)
	var op := {"type": "polygon", "plane": plane, "radius": radius, "sides": sides}
	# Toward the first corner, unrounded: three decimals would move a snapped corner of a large polygon.
	var x: Vector3 = Vector3(state["x"]).slide(Vector3(state["n"]).normalized())   # an arrow may have turned the plane since
	if x.length() > 1e-6: op["x"] = [x.x, x.y, x.z]
	var made := ctx.document.append(op, {"profile": Profiles.polygon_profile(op)})
	reset()
	remember_last(made.get("id", ""))
	ctx.view.clear_preview()


func _board(radius := -1.0) -> Dictionary:
	"""The board a locked plane puts this polygon on (H788)."""
	var r: float = state["radius"] if radius < 0.0 else radius
	return board_for(state, state["origin"], disc_samples(state["origin"], state["n"], r))

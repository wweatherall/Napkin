extends "res://tools/drawing.gd"
const Profiles := preload("res://profiles.gd")
## Circle (C): centre, then radius; the same click/drag gesture as Rectangle (I43).
##
## Context-only: faceted preview through `ctx.model` and exact `circle` op through `ctx.document`.
## Entry points: TOOL, commit_circle.

const NEEDS := "A circle needs a radius"
const TOOL := {"id": "circle", "label": "Circle", "key": KEY_C, "order": 35, "show_links": true}

var state := {}


func reset_shape() -> void:
	state = {}


func shape_hint() -> String:
	return "Circle: click a face or the ground for the centre, then click or type a radius + Enter; %s" % DrawPlane.LOCK_HINT


func started() -> bool:
	return state.get("active", false)


func shape_takes() -> Array:
	return [{"kind": "length"}]


func shape_plane() -> Dictionary:
	return {"points": [state["origin"]], "normal": state["n"], "on": state["on"], "round": true}


func shape_move(screen: Vector2) -> void:
	_radius_drag(screen)


func shape_click(screen: Vector2) -> void:
	if started():
		follow(screen)
		_finish_circle()
		return
	var tilted: bool = draw_plane.has_plane()
	var p := start_pick(screen)
	if not p.get("hit", false): return
	if ctx.selection.edit_blocked(p["body"]): return
	var on: String = p["body"]
	if p["rect"] != "": on = ctx.model.profile(p["rect"]).get("on", "")
	var xdir: Vector3 = draw_plane.xdir if tilted else Vector3.ZERO
	if tilted: ctx.view.clear_preview()
	forget_last()
	state = {"active": true, "origin": p["point"], "n": p["normal"], "on": on, "touch": p.get("touch", {}), "radius": 0.0,
		"tilted": tilted, "xdir": xdir, "clicked": p.get("clicked", on)}
	state["start"] = plane_of(state)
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
	_finish_circle()


func shape_typed(txt: String) -> void:
	var radius := absf(float(txt))
	if not state.get("active", false): amend_last(txt)
	elif size_ok(radius, NEEDS): commit_circle(radius)


func retype_op(txt: String, op: Dictionary) -> Dictionary:
	var radius := absf(float(txt))
	if not size_ok(radius, NEEDS): return {}
	op.radius = radius
	return {"profile": Profiles.circle_profile(op)}


func shape_label() -> String:
	return "Radius"


func shape_value() -> String:
	return ctx.ui.format_length(state["radius"]) if state.get("active", false) else ""


func _radius_drag(screen: Vector2) -> void:
	var res := Geo.radius_drag(ctx.pick.ray(screen), state["origin"], state["n"], state["on"], GEOMETRY_TOLERANCE_MM,
		func(hit: Dictionary) -> Dictionary: return ctx.pick.snap(hit, screen), ctx.pick.on_grid)
	if res.is_empty(): return
	ctx.view.marker(res["pick"])
	state["point_snap"] = res["point_snap"]
	state["radius"] = res["radius"]
	_preview()
	ctx.ui.refresh_measurements()


func _preview() -> void:
	var shape := ctx.model.circle_geometry(state["origin"], state["n"], state["radius"])
	ctx.view.preview(shape.tris, "profile", shape.lines, Palette.DRAWING_LINE)
	note_lands(_board())


func _finish_circle() -> void:
	if not pointer_distance_ok(state["radius"], state.get("point_snap", false)): return
	commit_circle(state["radius"])


func commit_circle(radius: float) -> void:
	if not is_finite(radius) or radius < GEOMETRY_TOLERANCE_MM: return
	var xdir: Vector3 = state["xdir"] if state.get("tilted", false) else Vector3.ZERO
	stand_on(state, _board(radius))
	var plane := Geo.plane_ref(state["origin"], state["n"], state["on"], xdir)
	var op := {"type": "circle", "plane": plane, "radius": radius}
	var made := ctx.document.append(op, {"profile": Profiles.circle_profile(op)})
	reset()
	remember_last(made.get("id", ""))
	ctx.view.clear_preview()


func _board(radius := -1.0) -> Dictionary:
	"""The board a locked plane puts this circle on (H788)."""
	var r: float = state["radius"] if radius < 0.0 else radius
	return board_for(state, state["origin"], disc_samples(state["origin"], state["n"], r))

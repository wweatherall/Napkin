extends "res://tools/tool.gd"
const Profiles := preload("res://profiles.gd")
const TiltPlane := preload("res://tilt_plane.gd")
## Circle (C): centre, then radius; the same click/drag gesture as Rectangle (I43).
##
## Context-only: faceted preview through `ctx.model` and exact `circle` op through `ctx.document`.
## Entry points: TOOL, commit_circle.

const NEEDS := "A circle needs a radius"
const TOOL := {"id": "circle", "label": "Circle", "key": KEY_C, "order": 35, "show_links": true}

var state := {}
var tilt := TiltPlane.new()


func setup_context(context: ToolContext) -> void:
	super.setup_context(context)
	tilt.setup(context)


func reset() -> void:
	state = {}
	forget_last()
	press_reset()
	tilt.reset()


func hint() -> String:
	return tilt.hint("Circle: click a face or the ground for the centre, then click or type a radius + Enter")


func tip() -> String:
	return tilt.tip("")


func toolbar_hint() -> String:
	return tilt.toolbar_hint("")


func busy() -> bool:
	return state.get("active", false) or tilt.is_tilting()


func in_gesture() -> bool:
	return state.get("active", false) or tilt.is_active()


func holding() -> bool:
	return busy()


func keys_now() -> Dictionary:
	return {"tab": tilt.tab_word(not state.get("active", false))}


func takes() -> Array:
	return tilt.takes([{"kind": "length"}])


func accepts(ch: String) -> bool:
	return (super.accepts(ch) or ch == "°") if tilt.is_tilting() else super.accepts(ch)


func key(e: InputEventKey) -> bool:
	if not tilt.key(e, not state.get("active", false)): return false
	forget_last()      # tilting is the next gesture
	return true


func enter_pressed() -> void:
	tilt.enter_pressed()


func drawing_plane() -> Dictionary:
	if not state.get("active", false): return {}
	return {"points": [state["origin"]], "normal": state["n"], "on": state["on"], "round": true}


func mouse_moved(screen: Vector2) -> void:
	press_moved(screen)
	if state.get("active", false):
		_radius_drag(screen)
	elif not tilt.mouse_moved(screen):
		ctx.view.marker(draw_start(screen))


func click(screen: Vector2) -> void:
	if state.get("active", false):
		follow(screen)
		_finish_circle()
		return
	if tilt.click(screen): return
	var tilted := tilt.has_plane()
	var p := tilt.pick_point(screen) if tilted else draw_start(screen)
	if not p.get("hit", false): return
	if ctx.selection.edit_blocked(p["body"]): return
	var on: String = p["body"]
	if p["rect"] != "": on = ctx.model.profile(p["rect"]).get("on", "")
	var xdir := tilt.xdir if tilted else Vector3.ZERO
	if tilted: ctx.view.clear_preview()
	forget_last()
	state = {"active": true, "origin": p["point"], "n": p["normal"], "on": on, "touch": p.get("touch", {}), "radius": 0.0, "tilted": tilted, "xdir": xdir}
	press_started(screen)


func release(screen: Vector2) -> void:
	if not press_released().get("drag", false) or not state.get("active", false): return
	follow(screen)
	_finish_circle()


func typed(txt: String) -> void:
	if tilt.typed(txt): return
	var radius := absf(float(txt))
	if not state.get("active", false): amend_last(txt)
	elif size_ok(radius, NEEDS): commit_circle(radius)


func retype_op(txt: String, op: Dictionary) -> Dictionary:
	var radius := absf(float(txt))
	if not size_ok(radius, NEEDS): return {}
	op.radius = radius
	return {"profile": Profiles.circle_profile(op)}


func vcb_label() -> String:
	return tilt.vcb_label("Radius")


func vcb_value() -> String:
	if tilt.is_tilting(): return tilt.vcb_value("")
	return ctx.ui.format_length(state["radius"]) if state.get("active", false) else ""


func _radius_drag(screen: Vector2) -> void:
	var res := Geo.radius_drag(ctx.pick.ray(screen), state["origin"], state["n"], state["on"], GEOMETRY_TOLERANCE_MM,
		func(hit: Dictionary) -> Dictionary: return ctx.pick.snap(hit, screen), ctx.pick.on_grid)
	if res.is_empty(): return
	ctx.view.marker(res["pick"])
	state["point_snap"] = res["point_snap"]
	state["radius"] = res["radius"]
	var shape := ctx.model.circle_geometry(state["origin"], state["n"], state["radius"])
	ctx.view.preview(shape.tris, "profile", shape.lines, Palette.DRAWING_LINE)
	ctx.ui.refresh_measurements()


func _finish_circle() -> void:
	if not pointer_distance_ok(state["radius"], state.get("point_snap", false)): return
	commit_circle(state["radius"])


func commit_circle(radius: float) -> void:
	if not is_finite(radius) or radius < GEOMETRY_TOLERANCE_MM: return
	var xdir: Vector3 = state["xdir"] if state.get("tilted", false) else Vector3.ZERO
	var plane := Geo.plane_ref(state["origin"], state["n"], state["on"], xdir)
	var op := {"type": "circle", "plane": plane, "radius": radius}
	var made := ctx.document.append(op, {"profile": Profiles.circle_profile(op)})
	reset()
	remember_last(made.get("id", ""))
	ctx.view.clear_preview()

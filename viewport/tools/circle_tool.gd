extends "res://tools/tool.gd"
const Palette := preload("res://palette.gd")
const Profiles := preload("res://profiles.gd")
const TiltPlane := preload("res://tilt_plane.gd")
## Circle (C): centre, then radius; the same click/drag gesture as Rectangle (I43).
##
## Context-only: faceted preview through `ctx.model` and exact `circle` op through `ctx.document`.
## Entry points: TOOL, commit_circle.

const TOOL := {"id": "circle", "label": "Circle", "tip": "Circle (C)", "key": KEY_C, "order": 35, "show_links": true}

var state := {}
var tilt := TiltPlane.new()


func setup_context(context: ToolContext) -> void:
	super.setup_context(context)
	tilt.setup(context)


func reset() -> void:
	state = {}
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


func typed_raw() -> bool:
	return tilt.is_tilting()


func accepts(ch: String) -> bool:
	return (super.accepts(ch) or ch == "°") if tilt.is_tilting() else super.accepts(ch)


func key(e: InputEventKey) -> bool:
	return tilt.key(e, not state.get("active", false))


func enter_pressed() -> void:
	tilt.enter_pressed()


func mouse_moved(screen: Vector2) -> void:
	press_moved(screen)
	if state.get("active", false):
		_radius_drag(screen)
	elif not tilt.mouse_moved(screen):
		ctx.view.marker(ctx.pick.snap(ctx.pick.hit(screen), screen))


func click(screen: Vector2) -> void:
	if state.get("active", false):
		_finish_circle()
		return
	if tilt.click(screen): return
	var tilted := tilt.has_plane()
	var p := tilt.pick_point(screen) if tilted else ctx.pick.snap(ctx.pick.hit(screen), screen)
	if not p.get("hit", false): return
	if ctx.selection.edit_blocked(p["body"]): return
	var on: String = p["body"]
	if p["rect"] != "": on = ctx.model.profile(p["rect"]).get("on", "")
	var xdir := tilt.xdir if tilted else Vector3.ZERO
	if tilted: ctx.view.clear_preview()
	state = {"active": true, "origin": p["point"], "n": p["normal"], "on": on, "radius": 0.0, "tilted": tilted, "xdir": xdir}
	press_started(screen)


func release(screen: Vector2) -> void:
	if not press_released().get("drag", false) or not state.get("active", false): return
	_radius_drag(screen)
	_finish_circle()


func typed(txt: String) -> void:
	if tilt.typed(txt): return
	if state.get("active", false): commit_circle(absf(float(txt)))


func vcb_label() -> String:
	return tilt.vcb_label("Radius")


func vcb_value() -> String:
	if tilt.is_tilting(): return tilt.vcb_value("")
	return ctx.ui.format_length(state["radius"]) if state.get("active", false) else ""


func _radius_drag(screen: Vector2) -> void:
	var ray := ctx.pick.ray(screen)
	var o: Vector3 = ray["origin"]
	var d: Vector3 = ray["direction"]
	var n: Vector3 = state["n"]
	var den := d.dot(n)
	if absf(den) < 1e-6: return
	var t: float = (state["origin"] - o).dot(n) / den
	var q := o + d * t
	var p := ctx.pick.snap({"hit": true, "point": q, "normal": n, "body": state["on"], "rect": ""}, screen)
	var v: Vector3 = p["point"] - state["origin"]
	v -= n * v.dot(n)
	# A snap to the centre cannot make a circle; follow the grid/cursor, as Rectangle does for zero sides.
	if p.get("snap", "grid") != "grid" and v.length() < GEOMETRY_TOLERANCE_MM:
		p = ctx.pick.on_grid({"hit": true, "point": q, "normal": n, "body": state["on"], "rect": ""})
		v = p["point"] - state["origin"]
		v -= n * v.dot(n)     # the grid rounds in world axes: keep the radius in the plane, as Polygon does
	ctx.view.marker(p)
	state["point_snap"] = p.get("snap", "") in ["endpoint", "midpoint", "on edge"]
	state["radius"] = v.length()
	var shape := ctx.model.circle_geometry(state["origin"], n, state["radius"])
	ctx.view.preview(shape.tris, "profile", shape.lines, Palette.DRAWING_LINE)
	ctx.ui.refresh_measurements()


func _finish_circle() -> void:
	if not pointer_distance_ok(state["radius"], state.get("point_snap", false)): return
	commit_circle(state["radius"])


func commit_circle(radius: float) -> void:
	if not is_finite(radius) or radius < GEOMETRY_TOLERANCE_MM: return
	var plane := {}
	if state["on"] != "":
		plane = {"on": {"body": state["on"], "normal": Geo.arr3(state["n"]), "point": Geo.arr3(state["origin"])}}
	elif state.get("tilted", false):
		var tx: Vector3 = state["xdir"]
		plane = {"origin": Geo.arr3(state["origin"]), "normal": [state["n"].x, state["n"].y, state["n"].z], "xdir": [tx.x, tx.y, tx.z]}
	else:
		plane = {"origin": Geo.arr3(state["origin"]), "normal": Geo.arr3(state["n"])}
	var op := {"type": "circle", "plane": plane, "radius": radius}
	ctx.document.append(op, {"profile": Profiles.circle_profile(op)})
	reset()
	ctx.view.clear_preview()
	ctx.document.sync()

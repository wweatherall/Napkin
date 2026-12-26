extends "res://tools/tool.gd"
const Profiles := preload("res://profiles.gd")
const TiltPlane := preload("res://tilt_plane.gd")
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
	return tilt.hint("Polygon (%d sides): type the sides, then click a face or the ground for the centre, then click or type a radius + Enter" % sides)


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
	"""Before a gesture a plain whole number is the side count (I73); during one, or just after, it's the radius."""
	if not busy() and not retypable(): return [{"kind": "sides", "bare": true}]
	return tilt.takes([{"kind": "sides"}, {"kind": "length"}])


func accepts(ch: String) -> bool:
	return (super.accepts(ch) or ch == "°") if tilt.is_tilting() else super.accepts(ch)


func key(e: InputEventKey) -> bool:
	if not tilt.key(e, not state.get("active", false)): return false
	forget_last()      # tilting is the next gesture
	return true


func enter_pressed() -> void:
	tilt.enter_pressed()


func accepts_idle(ch: String, typed_so_far: String) -> bool:
	"""Characters taken before a gesture (keys.gd): a side count, `8s`. Letters stay tool keys until a digit."""
	return ch in "0123456789" or (ch.to_lower() == "s" and typed_so_far.is_valid_int()) \
		or super.accepts_idle(ch, typed_so_far)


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
		_finish()
		return
	if tilt.click(screen): return
	var tilted := tilt.has_plane()
	var p := tilt.pick_point(screen) if tilted else draw_start(screen)
	if not p.get("hit", false): return
	if ctx.selection.edit_blocked(p["body"]): return
	var on: String = p["body"]
	if p["rect"] != "": on = ctx.model.profile(p["rect"]).get("on", "")
	# A side count typed before the centre click and not entered yet still counts: the box said Sides (I73).
	var pending := ctx.ui.typed_text().strip_edges().to_lower().trim_suffix("s").strip_edges()
	if pending.is_valid_int(): set_sides(pending)
	var xdir := tilt.xdir if tilted else Vector3.ZERO
	if tilted: ctx.view.clear_preview()
	forget_last()
	state = {"active": true, "origin": p["point"], "n": p["normal"], "on": on, "touch": p.get("touch", {}), "radius": 0.0, "x": Vector3.ZERO,
		"tilted": tilted, "xdir": xdir}
	ctx.ui.clear_typed()   # the radius starts from an empty box (I72's purpose, kept by I73)
	press_started(screen)


func release(screen: Vector2) -> void:
	if not press_released().get("drag", false) or not state.get("active", false): return
	follow(screen)
	_finish()


func typed(txt: String) -> void:
	if tilt.typed(txt): return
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


func vcb_label() -> String:
	return tilt.vcb_label("Radius" if state.get("active", false) or retypable() else "Sides")


func vcb_value() -> String:
	if tilt.is_tilting(): return tilt.vcb_value("")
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


func _finish() -> void:
	if not pointer_distance_ok(state["radius"], state.get("point_snap", false)): return
	commit_polygon(state["radius"])


func commit_polygon(radius: float) -> void:
	if not is_finite(radius) or radius < GEOMETRY_TOLERANCE_MM: return
	var xdir: Vector3 = state["xdir"] if state.get("tilted", false) else Vector3.ZERO
	var plane := Geo.plane_ref(state["origin"], state["n"], state["on"], xdir)
	var op := {"type": "polygon", "plane": plane, "radius": radius, "sides": sides}
	# Toward the first corner, unrounded: three decimals would move a snapped corner of a large polygon.
	var x: Vector3 = state["x"]
	if x != Vector3.ZERO: op["x"] = [x.x, x.y, x.z]
	var made := ctx.document.append(op, {"profile": Profiles.polygon_profile(op)})
	reset()
	remember_last(made.get("id", ""))
	ctx.view.clear_preview()

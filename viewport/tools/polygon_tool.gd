extends "res://tools/tool.gd"
const Palette := preload("res://palette.gd")
const Profiles := preload("res://profiles.gd")
const TiltPlane := preload("res://tilt_plane.gd")
## Polygon (T84, I64): centre, then circumradius; Circle's click/drag gesture (I43). A corner follows the cursor.
## Before a gesture the box is the side count: type 8 (Return optional; the centre click takes it) or 8s. During one,
## `8s` + Return sets the sides and a plain number is the radius (I73). No key yet (Q33).
##
## `Ns` sets the sides (kept while the window is open); draft through `ctx.model.polygon_geometry`.
## Entry points: TOOL, commit_polygon, set_sides, accepts_idle.

const TOOL := {"id": "polygon", "label": "Polygon", "tip": "Polygon", "key": KEY_NONE, "order": 36, "show_links": true}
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


func typed_raw() -> bool:
	return tilt.is_tilting()


func accepts(ch: String) -> bool:
	return (super.accepts(ch) or ch == "°") if tilt.is_tilting() else super.accepts(ch)


func key(e: InputEventKey) -> bool:
	return tilt.key(e, not state.get("active", false))


func enter_pressed() -> void:
	tilt.enter_pressed()


func accepts_idle(ch: String, typed_so_far: String) -> bool:
	"""Characters taken before a gesture (keys.gd): a side count, `8s`. Letters stay tool keys until a digit."""
	return ch in "0123456789" or (ch.to_lower() == "s" and typed_so_far.is_valid_int())


func mouse_moved(screen: Vector2) -> void:
	press_moved(screen)
	if state.get("active", false):
		_radius_drag(screen)
	elif not tilt.mouse_moved(screen):
		ctx.view.marker(ctx.pick.snap(ctx.pick.hit(screen), screen))


func click(screen: Vector2) -> void:
	if state.get("active", false):
		_finish()
		return
	if tilt.click(screen): return
	var tilted := tilt.has_plane()
	var p := tilt.pick_point(screen) if tilted else ctx.pick.snap(ctx.pick.hit(screen), screen)
	if not p.get("hit", false): return
	if ctx.selection.edit_blocked(p["body"]): return
	var on: String = p["body"]
	if p["rect"] != "": on = ctx.model.profile(p["rect"]).get("on", "")
	# A side count typed before the centre click and not entered yet still counts: the box said Sides (I73).
	var pending := ctx.ui.typed_text().strip_edges().to_lower().trim_suffix("s").strip_edges()
	if pending.is_valid_int(): set_sides(pending)
	var xdir := tilt.xdir if tilted else Vector3.ZERO
	if tilted: ctx.view.clear_preview()
	state = {"active": true, "origin": p["point"], "n": p["normal"], "on": on, "radius": 0.0, "x": Vector3.ZERO,
		"tilted": tilted, "xdir": xdir}
	ctx.ui.clear_typed()   # the radius starts from an empty box (I72's purpose, kept by I73)
	press_started(screen)


func release(screen: Vector2) -> void:
	if not press_released().get("drag", false) or not state.get("active", false): return
	_radius_drag(screen)
	_finish()


func typed(txt: String) -> void:
	if tilt.typed(txt): return
	var t := txt.strip_edges().to_lower()
	if t.ends_with("s"):
		set_sides(t.left(-1).strip_edges())
	elif state.get("active", false):
		commit_polygon(absf(float(t)))
	else:
		set_sides(t)   # before a gesture the box is the side count (I73)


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
	return tilt.vcb_label("Radius" if state.get("active", false) else "Sides")


func vcb_value() -> String:
	if tilt.is_tilting(): return tilt.vcb_value("")
	return ctx.ui.format_length(state["radius"]) if state.get("active", false) else str(sides)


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
	# A snap to the centre cannot make a polygon; follow the grid/cursor, as Circle does.
	if p.get("snap", "grid") != "grid" and v.length() < GEOMETRY_TOLERANCE_MM:
		p = ctx.pick.on_grid({"hit": true, "point": q, "normal": n, "body": state["on"], "rect": ""})
		v = p["point"] - state["origin"]
		v -= n * v.dot(n)
	ctx.view.marker(p)
	state["point_snap"] = p.get("snap", "") in ["endpoint", "midpoint", "on edge"]
	state["radius"] = v.length()
	if v.length() >= GEOMETRY_TOLERANCE_MM: state["x"] = v.normalized()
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
	var plane := {}
	if state["on"] != "":
		plane = {"on": {"body": state["on"], "normal": Geo.arr3(state["n"]), "point": Geo.arr3(state["origin"])}}
	elif state.get("tilted", false):
		var tx: Vector3 = state["xdir"]
		plane = {"origin": Geo.arr3(state["origin"]), "normal": [state["n"].x, state["n"].y, state["n"].z], "xdir": [tx.x, tx.y, tx.z]}
	else:
		plane = {"origin": Geo.arr3(state["origin"]), "normal": Geo.arr3(state["n"])}
	var op := {"type": "polygon", "plane": plane, "radius": radius, "sides": sides}
	# Toward the first corner, unrounded: three decimals would move a snapped corner of a large polygon.
	var x: Vector3 = state["x"]
	if x != Vector3.ZERO: op["x"] = [x.x, x.y, x.z]
	ctx.document.append(op, {"profile": Profiles.polygon_profile(op)})
	reset()
	ctx.view.clear_preview()
	ctx.document.sync()

extends "res://tools/tool.gd"
## I58: click-click chain or a single press-drag-release segment. Model mm throughout.
##
## Context-only: one saved `line` op per segment; the closing segment carries the loop's `outline`.
## Entry points: TOOL, commit.
const Profiles := preload("res://profiles.gd")
const TiltPlane := preload("res://tilt_plane.gd")
const NEEDS := "A line needs a length"
const TOOL := {"id": "line", "label": "Line", "key": KEY_L, "order": 38, "show_links": true}
const VARIANTS := [
	{"id": "line", "label": "Line", "keys": "{key}", "icon": "line"},
	{"id": "curve", "label": "Curve", "keys": "{key}, {key}", "icon": "curve"},
]   # H363: Curve is FreeCAD Sketcher's cubic B-spline by control points

const POINT_SNAPS := ["endpoint", "midpoint", "on edge"]
var state := {}
var curve := false
var tilt := TiltPlane.new()


func setup_context(context: ToolContext) -> void:
	super.setup_context(context)
	tilt.setup(context)

func variant() -> String: return "curve" if curve else "line"

func set_variant(id: String) -> void:
	reset()
	curve = id == "curve"
	ctx.view.hide_marker()
	ctx.ui.refresh_hint()
	ctx.ui.refresh_measurements()
	ctx.ui.refresh_tip(ctx.pick.cursor())

func drawing_plane() -> Dictionary:
	if state.is_empty(): return {}
	return {"points": state.poles if state.get("curve", false) else state.chain, "normal": state.n, "on": state.on}

func toolbar_hint() -> String: return tilt.toolbar_hint("%s = %s" % [LeftHand.key_of(TOOL), "Line" if curve else "Curve"])

func tip() -> String:
	if curve and state.get("closing", false): return "Click to close"
	return tilt.tip("Curve" if curve else "")

func key(event: InputEventKey) -> bool:
	if tilt.key(event, state.is_empty()):
		forget_last()      # tilting is the next gesture
		return true
	if not state.is_empty() and not curve and axis_lock_key(event, state):
		_apply_lock()
		return true
	if not state.is_empty() and not curve and event.keycode == KEY_DOWN:
		var cursor := ctx.pick.cursor()
		if perp_lock_key(event, state, _perp_direction(cursor)):
			_drag(cursor)
			ctx.ui.refresh_tip(cursor)
			return true
		return false
	if event.keycode != KEY_L or event.ctrl_pressed or event.meta_pressed or event.alt_pressed: return false
	if not ctx.ui.typed_text().is_empty(): return false
	set_variant("line" if curve else "curve")
	return true

func reset() -> void:
	state = {}
	forget_last()
	press_reset()
	tilt.reset()
	if ctx != null:
		ctx.view.clear_preview()
		ctx.view.clear_dashed()
		ctx.view.clear_guides()

func busy() -> bool: return not state.is_empty() or tilt.is_tilting()
func in_gesture() -> bool: return not state.is_empty() or tilt.is_active()
func holding() -> bool: return busy()
func keys_now() -> Dictionary: return {"axes": not state.is_empty() and not curve, "tab": tilt.tab_word(state.is_empty())}
func takes() -> Array: return tilt.takes([{"kind": "length"}])
func accepts(ch: String) -> bool:
	return (super.accepts(ch) or ch == "°") if tilt.is_tilting() else super.accepts(ch)
func hint() -> String:
	var base := "Curve: click control points; Esc, Return or double-click finishes, click the start to close; %s for Line" % LeftHand.key_of(TOOL) if curve \
		else "Line: click points to chain lines, click the start to close; Esc ends; drag for one line; %s" % AXIS_LOCK_HINT
	return tilt.hint(base)
func vcb_label() -> String: return tilt.vcb_label("Length")
func vcb_value() -> String:
	if tilt.is_tilting(): return tilt.vcb_value("")
	if state.is_empty() or curve: return ""
	return ctx.ui.format_length(state.a.distance_to(state.b))

func mouse_moved(screen: Vector2) -> void:
	press_moved(screen)
	if curve and not state.is_empty(): _curve_follow(screen)
	elif not state.is_empty(): _drag(screen)
	elif not tilt.mouse_moved(screen): ctx.view.marker(draw_start(screen))

func click(screen: Vector2) -> void:
	if curve and not state.is_empty():
		_curve_click(screen)
		return
	if not state.is_empty():
		follow(screen)
		_finish(false)
		return
	if tilt.click(screen): return
	var tilted := tilt.has_plane()
	var p: Dictionary = tilt.pick_point(screen) if tilted else draw_start(screen)
	if not p.get("hit", false): return
	forget_last()
	var on: String = p.body
	if p.rect != "": on = ctx.model.profile(p.rect).on
	if ctx.selection.edit_blocked(on): return
	var touch: Dictionary = p.get("touch", {})
	if not tilted and touch.is_empty():
		var source: PackedVector3Array = ctx.model.profile(p.rect).tris if p.rect != "" else ctx.model.triangles(on)
		p.point = snap_to_face_plane(source, p.normal, p.point)
	var xdir := tilt.xdir if tilted else Vector3.ZERO
	if tilted: ctx.view.clear_preview()
	if curve:
		state = {"curve": true, "touch": touch, "poles": [p.point], "cursor": p.point, "n": p.normal, "on": on, "plane_point": p.point,
			"start_snap": p.get("snap", "") in POINT_SNAPS, "end_snap": false, "tilted": tilted, "xdir": xdir}
		return
	state = {"a": p.point, "touch": touch, "b": p.point, "n": p.normal, "on": on, "n0": p.normal, "on0": on, "chain": [p.point], "plane_point": p.point,
		"edge_direction": p.get("edge_direction", Vector3.ZERO),
		"start_snap": p.get("snap", "") in ["endpoint", "midpoint", "on edge"], "tilted": tilted, "xdir": xdir}
	press_started(screen)

func release(screen: Vector2) -> void:
	if not curve and not state.is_empty() and press_released().get("drag", false):
		follow(screen)
		_finish(true)

func _perp_direction(screen: Vector2) -> Vector3:
	var n: Vector3 = state.n
	var chain: Array = state.get("chain", [])
	if chain.size() >= 2:
		var prev: Vector3 = (chain[chain.size() - 1] - chain[chain.size() - 2]).slide(n)
		if prev.length_squared() > 1e-6:
			return n.cross(prev.normalized()).normalized()
	var edge_dir: Vector3 = state.get("edge_direction", Vector3.ZERO).slide(n)
	if edge_dir.length_squared() > 1e-6:
		return n.cross(edge_dir.normalized()).normalized()
	var p := ctx.pick.snap(ctx.pick.hit(screen), screen)
	edge_dir = p.get("edge_direction", Vector3.ZERO).slide(n)
	if edge_dir.length_squared() > 1e-6:
		return n.cross(edge_dir.normalized()).normalized()
	return Vector3.ZERO


## After an arrow key: an axis lock runs the segment along that axis; a plane lock stands the line in that plane
## (through its start). A chain keeps the plane its first segment set, so a plane lock there is refused.
func _apply_lock() -> void:
	var chained: bool = state.chain.size() > 1
	var normal: Vector3 = state.n if chained else state.n0
	var on: String = state.on if chained else state.on0
	if state.get("lock_mode", "free") == "plane":
		if chained:
			state["lock_mode"] = "free"
			state.erase("lock")
			ctx.ui.show_status("A chain stays in its first plane")
		else:
			var locked := Geo.axis_vector(state.lock)
			if absf(locked.dot(state.n0)) < 0.999:
				normal = locked if locked.dot(ctx.pick.ray(ctx.pick.cursor()).direction) < 0.0 else -locked
				on = ""
	state.n = normal
	state.on = on
	if lock_dir(state, state.n) == Vector3.ZERO and state.get("lock_mode", "free") == "axis" and state.get("lock", -1) >= 0:
		ctx.ui.show_status("That axis points straight out of the line's plane")
	_drag(ctx.pick.cursor())
	ctx.ui.refresh_tip(ctx.pick.cursor())


func _drag(screen: Vector2) -> void:
	var axis := lock_dir(state, state.n)
	if state.get("lock_mode", "free") == "axis" and axis != Vector3.ZERO:
		var dest = dir_dest(screen, state.a, axis, "")
		if dest == null: return
		state.b = dest
		state.snapped = false
		ctx.view.clear_dashed()
		axis_lock_guides(state.a, state)
		ctx.view.marker({"hit": true, "point": dest, "snap": axis_lock_label(state)})
		ctx.view.preview(PackedVector3Array(), "profile", PackedVector3Array([state.a, state.b]), Palette.DRAWING_LINE)
		ctx.ui.refresh_measurements()
		return
	if state.get("lock_mode", "free") == "perp":
		var pd: Vector3 = state.get("perp_dir", Vector3.ZERO)
		var pt := ctx.pick.point(screen, "", {"n": state.n, "p": state.plane_point}, true)
		var dest = null
		var snap := ""
		var snapped := false
		if not pt.is_empty() and pt.get("kind", "") in Geo.POINT_SNAPS:
			dest = state.a + pd * (pt["point"] - state.a).dot(pd)
			snap = pt["kind"]
			snapped = true
		else:
			dest = dir_dest(screen, state.a, pd, "")
			snap = axis_lock_label(state)
		if dest == null: return
		dest -= state.n * (dest - state.plane_point).dot(state.n)
		state.b = dest
		state.snapped = snapped
		perp_lock_guides(state.a, state)
		ctx.view.marker({"hit": true, "point": dest, "snap": snap})
		ctx.view.preview(PackedVector3Array(), "profile", PackedVector3Array([state.a, state.b]), Palette.DRAWING_LINE)
		ctx.ui.refresh_measurements()
		return
	ctx.view.clear_dashed()
	ctx.view.clear_guides()
	var ray: Dictionary = ctx.pick.ray(screen)
	var den: float = ray.direction.dot(state.n)
	if absf(den) < 1e-8: return
	var q: Vector3 = ray.origin + ray.direction * ((state.a - ray.origin).dot(state.n) / den)
	var p: Dictionary = ctx.pick.snap({"hit": true, "point": q, "normal": state.n, "body": state.on, "rect": ""}, screen)
	p.point -= state.n * (p.point - state.plane_point).dot(state.n)
	state.b = p.point
	state.snapped = p.get("snap", "") in ["endpoint", "midpoint", "on edge"]
	axis_lock_guides(state.a, state)
	ctx.view.marker(p)
	ctx.view.preview(PackedVector3Array(), "profile", PackedVector3Array([state.a, state.b]), Palette.DRAWING_LINE)
	ctx.ui.refresh_measurements()

func typed(txt: String) -> void:
	if tilt.typed(txt): return
	if curve: return
	if state.is_empty():
		amend_last(txt)
		return
	var delta: Vector3 = state.b - state.a
	var length := float(txt)
	if not size_ok(length, NEEDS): return
	var axis := lock_dir(state, state.n)
	var dir: Vector3
	if axis != Vector3.ZERO:
		dir = axis if axis.dot(delta) >= 0.0 else -axis
	else:
		if delta.length() < GEOMETRY_TOLERANCE_MM: return
		dir = delta.normalized()
	state.b = state.a + dir * length
	state.snapped = false
	_commit(false)

func _finish(single: bool) -> void:
	if state.a.distance_to(state.b) < GEOMETRY_TOLERANCE_MM: return
	if pointer_distance_ok(state.a.distance_to(state.b), state.get("snapped", false)): _commit(single)

func _commit(single: bool) -> void:
	var a: Vector3 = state.a; var b: Vector3 = state.b
	var xdir: Vector3 = state["xdir"] if state.get("tilted", false) else Vector3.ZERO
	var plane := Geo.on_touch(Geo.plane_ref(a, state.n, state.on, xdir, false), state.get("touch", {}))
	var op := {"type": "line", "plane": plane, "end": [b.x, b.y, b.z], "snap_start": state.get("start_snap", false), "snap_end": state.get("snapped", false)}
	var chain: Array = state.chain
	var closed := chain.size() >= 3 and b.distance_to(chain[0]) < GEOMETRY_TOLERANCE_MM
	if closed: op["outline"] = chain.map(func(v): return [v.x, v.y, v.z])
	ctx.ui.clear_rejection()
	var made := ctx.document.append(op, Profiles.line_prediction(op))
	if single or closed:
		reset()
		if not closed: remember_last(made.get("id", ""))     # a closed outline's last side can't change alone
	else:
		chain.append(b)
		state.a = b
		state.start_snap = state.get("snapped", false)
		state["lock_mode"] = "free"
		state.erase("lock")
		state.erase("perp_dir")
		ctx.view.clear_preview()
		ctx.view.clear_dashed()
		ctx.view.clear_guides()


func retype_op(txt: String, op: Dictionary) -> Dictionary:
	var src: Dictionary = op.plane.get("on", op.plane)
	var from: Array = src["point" if op.plane.has("on") else "origin"]
	var a := Vector3(from[0], from[1], from[2])
	var length := float(txt)
	if not size_ok(length, NEEDS): return {}
	var b := a + (Vector3(op.end[0], op.end[1], op.end[2]) - a).normalized() * length
	op.end = [b.x, b.y, b.z]
	op.snap_end = false
	return Profiles.line_prediction(op)


# ---------------- Curve (H363) ----------------
func _curve_point(screen: Vector2) -> Dictionary:
	var ray: Dictionary = ctx.pick.ray(screen)
	var den: float = ray.direction.dot(state.n)
	if absf(den) < 1e-8: return {}
	var q: Vector3 = ray.origin + ray.direction * ((state.plane_point - ray.origin).dot(state.n) / den)
	var p: Dictionary = ctx.pick.snap({"hit": true, "point": q, "normal": state.n, "body": state.on, "rect": ""}, screen)
	p.point -= state.n * (p.point - state.plane_point).dot(state.n)
	return p

## Whether the pointer is on the curve's start (H807): from the third control point on, the start catches it within the usual
## snap radius in pixels at any zoom, ahead of the grid and any point near it; the no-snap key lets a click through.
func _curve_catches_start(screen: Vector2) -> bool:
	var poles: Array = state.poles
	if poles.size() < 3 or ctx.pick.snapping_off(): return false
	var at: Dictionary = ctx.pick.project(poles[0])
	return not at.get("behind", false) and (at.screen as Vector2).distance_to(screen) < ctx.pick.snap_radius()

func _curve_follow(screen: Vector2) -> void:
	var p := _curve_point(screen)
	if p.is_empty(): return
	var closing := _curve_catches_start(screen)
	state.closing = closing
	if closing:
		p = {"hit": true, "point": state.poles[0], "snap": "endpoint"}
	state.cursor = p.point
	state.end_snap = closing or p.get("snap", "") in POINT_SNAPS
	ctx.view.marker(p)
	_curve_preview()
	ctx.ui.refresh_tip(screen)
	ctx.ui.refresh_measurements()

## What a click on the start makes of `poles` (without the closing point): {poles, closed}. Smooth is one periodic spline
## pulled by every pole; Corner is the clamped curve through them with the start repeated at its end (curves from before).
func _closed_form(poles: Array) -> Dictionary:
	if closed_curves_smooth: return {"poles": poles, "closed": true}
	return {"poles": poles + [poles[0]], "closed": false}

## The curve as it will be made, as points: the closed form while the start holds the pointer.
func _curve_path(poles: PackedVector3Array) -> PackedVector3Array:
	if state.get("closing", false):
		var form := _closed_form(Array(poles))
		return Profiles.curve_points(PackedVector3Array(form.poles), form.closed)
	return poles if poles.size() == 2 else Profiles.bspline_points(poles)      # two points: a straight line

## A ring round the start, there to aim at for the whole gesture (a bigger one while it holds the pointer): drawn with the
## control polygon, the size of the snap radius on screen.
func _start_ring() -> PackedVector3Array:
	var start: Vector3 = state.poles[0]
	var at: Dictionary = ctx.pick.project(start)
	if at.get("behind", false): return PackedVector3Array()
	var ray: Dictionary = ctx.pick.ray((at.screen as Vector2) + Vector2(ctx.pick.snap_radius() * 0.5, 0))
	var den: float = ray.direction.dot(state.n)
	if absf(den) < 1e-8: return PackedVector3Array()
	var q: Vector3 = ray.origin + ray.direction * ((start - ray.origin).dot(state.n) / den)
	var radius := q.distance_to(start) * (1.6 if state.get("closing", false) else 1.0)
	var u: Vector3 = state.n.cross(Vector3.BACK if absf(state.n.dot(Vector3.BACK)) < 0.9 else Vector3.RIGHT).normalized()
	var v: Vector3 = state.n.cross(u)
	var ring := PackedVector3Array()
	var steps := 24
	for i in steps:
		var a0 := TAU * i / steps
		var a1 := TAU * (i + 1) / steps
		ring.append(start + (u * cos(a0) + v * sin(a0)) * radius)
		ring.append(start + (u * cos(a1) + v * sin(a1)) * radius)
	return ring

func _curve_preview() -> void:
	var poles := PackedVector3Array(state.poles)
	var closing: bool = state.get("closing", false)
	if not closing and state.cursor.distance_to(poles[poles.size() - 1]) >= GEOMETRY_TOLERANCE_MM: poles.append(state.cursor)
	var dashed := _start_ring()
	for i in range(1, poles.size()):
		dashed.append(poles[i - 1])
		dashed.append(poles[i])
	if dashed.is_empty(): ctx.view.clear_dashed()
	else: ctx.view.dashed(dashed, Palette.ARC_GUIDE)
	ctx.view.preview(PackedVector3Array(), "profile", Profiles.polyline_segments(_curve_path(poles)), Palette.DRAWING_LINE)

func _curve_click(screen: Vector2) -> void:
	_curve_follow(screen)
	var poles: Array = state.poles
	var p: Vector3 = state.cursor
	if state.get("closing", false):
		_curve_commit(true)
		return
	if p.distance_to(poles[poles.size() - 1]) < GEOMETRY_TOLERANCE_MM: return     # the second press of a double click
	if poles.size() >= 3 and p.distance_to(poles[0]) < GEOMETRY_TOLERANCE_MM:      # the no-snap key held, yet exactly on it
		_curve_commit(true)
		return
	if not pointer_distance_ok(p.distance_to(poles[poles.size() - 1]), state.end_snap): return
	poles.append(p)
	state.last_snap = state.end_snap
	_curve_preview()

func double_click(_screen: Vector2) -> void:
	if curve and not state.is_empty(): _curve_commit()

## Return with nothing typed: finish the curve.
func enter_pressed() -> void:
	if tilt.enter_pressed(): return
	if curve and not state.is_empty(): _curve_commit()

## Esc keeps the curve as far as it was clicked (William, 2026-12-25). One point is nothing yet.
func esc_finishes() -> bool:
	if not curve or state.get("poles", []).size() < 2: return false
	_curve_commit()
	return true

## Two points make a straight line, saved as Line saves one; three a curve of one bend; more a cubic.
func _curve_commit(close := false) -> void:
	var poles: Array = state.poles.duplicate()
	if poles.size() >= 3 and poles[-1].distance_to(poles[0]) < GEOMETRY_TOLERANCE_MM:
		poles.pop_back()      # the last point already lies on the start: finishing closes it
		close = true
	if poles.size() < 2:
		ctx.ui.show_status("A curve needs at least two points")
		return
	var closed := false
	if close and poles.size() > 2:
		var form := _closed_form(poles)
		poles = form.poles
		closed = form.closed
	var a: Vector3 = state.poles[0]
	var xdir: Vector3 = state["xdir"] if state.get("tilted", false) else Vector3.ZERO
	var plane := Geo.on_touch(Geo.plane_ref(a, state.n, state.on, xdir, false), state.get("touch", {}))
	var points := poles.map(func(v): return [v.x, v.y, v.z])
	var op := {"type": "curve", "plane": plane, "poles": points}
	if poles.size() == 2: op = {"type": "line", "plane": plane, "end": points[1]}
	op["snap_start"] = state.get("start_snap", false)
	op["snap_end"] = close or state.get("last_snap", false)
	if closed: op["closed"] = true
	ctx.ui.clear_rejection()
	ctx.document.append(op, Profiles.line_prediction(op) if op.type == "line" else Profiles.curve_prediction(op))
	reset()
	ctx.ui.refresh_tip(ctx.pick.cursor())

extends "res://tools/drawing.gd"
## I58: click-click chain or a single press-drag-release segment. Model mm throughout.
##
## Context-only: one saved `line` op per segment; the closing segment carries the loop's `outline`.
## Entry points: TOOL, commit.
const Profiles := preload("res://profiles.gd")
const NEEDS := "A line needs a length"
const TOOL := {"id": "line", "label": "Line", "key": KEY_L, "order": 38, "show_links": true}
const VARIANTS := [
	{"id": "line", "label": "Line", "keys": "{key}", "icon": "line"},
	{"id": "curve", "label": "Curve", "keys": "{key}, {key}", "icon": "curve"},
]   # H363: Curve is FreeCAD Sketcher's cubic B-spline by control points

const NEAR_AXIS_DEG := 3.0      # a line this close to an axis, but not on it, says how far off it is (H884)
const POINT_SNAPS := ["endpoint", "midpoint", "on edge"]
var state := {}
var curve := false


func variant() -> String: return "curve" if curve else "line"

func set_variant(id: String) -> void:
	reset()
	curve = id == "curve"
	ctx.view.hide_marker()
	ctx.ui.refresh_hint()
	ctx.ui.refresh_measurements()
	ctx.ui.refresh_tip(ctx.pick.cursor())

func shape_plane() -> Dictionary:
	return {"points": state.poles if state.get("curve", false) else state.chain, "normal": state.n, "on": state.on}

func shape_toolbar_hint() -> String: return "%s = %s" % [LeftHand.key_of(TOOL), "Line" if curve else "Curve"]

func shape_tip() -> String:
	if curve: return "Curve"
	return "" if state.is_empty() else off_axis(state.b - state.a, state.n)

## "2.0° off the red axis" for a line that nearly runs along an axis of its plane (H884); "" on the axis, or well off it.
static func off_axis(delta: Vector3, n: Vector3) -> String:
	for k in 3:
		var axis := Geo.axis_vector(k)
		if absf(axis.dot(n)) > 0.001: continue
		var off := delta.slide(axis).length()
		var angle := rad_to_deg(atan2(off, absf(delta.dot(axis))))
		if angle > NEAR_AXIS_DEG or off < 0.01: continue
		return "%s off the %s axis" % ["%.1f°" % angle if angle >= 0.1 else "less than 0.1°", AXIS_LOCK_AXES[k]]
	return ""

func tip() -> String:
	if curve and state.get("closing", false): return "Click to close" + ("\n" + draw_plane.label() if draw_plane.label() != "" else "") + lands_tip()
	return super.tip()

func shape_key(event: InputEventKey) -> bool:
	if not state.is_empty() and not curve and axis_lock_key(event, state):
		turn_to_lock(state, PackedVector3Array(state.chain))
		_drag(ctx.pick.cursor())
		ctx.ui.refresh_tip(ctx.pick.cursor())
		return true
	if not state.is_empty() and not curve and event.keycode == KEY_DOWN:
		var cursor := ctx.pick.cursor()
		if perp_lock_key(event, state, _perp_direction(cursor)):
			state["refused"] = ""
			_drag(cursor)
			ctx.ui.refresh_tip(cursor)
			return true
		return false
	if event.keycode != KEY_L or event.ctrl_pressed or event.meta_pressed or event.alt_pressed: return false
	if not ctx.ui.typed_text().is_empty(): return false
	set_variant("line" if curve else "curve")
	return true

func reset_shape() -> void:
	state = {}
	if ctx != null:
		ctx.view.clear_preview()
		ctx.view.clear_dashed()
		ctx.view.clear_guides()

func started() -> bool: return not state.is_empty()
func axes_now() -> bool: return started() and not curve
func shape_takes() -> Array: return [{"kind": "length"}] if curve else [{"kind": "length", "pair": "may"}]
func shape_hint() -> String:
	if curve: return "Curve: click control points; Esc, Return or double-click finishes, click the start to close; %s for Line; %s" % [LeftHand.key_of(TOOL), DrawPlane.LOCK_HINT]
	return "Line: click points to chain lines, click the start to close; Esc ends; drag for one line; type a length, or along,up; %s; after the first click, %s" % [DrawPlane.LOCK_HINT, AXIS_LOCK_HINT]
func shape_label() -> String: return "Length"
func shape_value() -> String:
	if state.is_empty() or curve: return ""
	return ctx.ui.format_length(state.a.distance_to(state.b))

func shape_move(screen: Vector2) -> void:
	if curve: _curve_follow(screen)
	else: _drag(screen)
	if state.on == "":
		var points := PackedVector3Array(state.poles + [state.cursor] if curve else [state.a, state.b])
		note_lands(board_for(state, points[0], stroke_samples(points)))

func shape_click(screen: Vector2) -> void:
	if curve and not state.is_empty():
		_curve_click(screen)
		return
	if not state.is_empty():
		follow(screen)
		_finish(false)
		return
	var tilted: bool = draw_plane.has_plane()
	var p := start_pick(screen)
	if not p.get("hit", false): return
	forget_last()
	var on: String = p.body
	if p.rect != "": on = ctx.model.profile(p.rect).on
	if ctx.selection.edit_blocked(on): return
	var touch: Dictionary = p.get("touch", {})
	if not tilted and touch.is_empty():
		var source: PackedVector3Array = ctx.model.profile(p.rect).tris if p.rect != "" else ctx.model.triangles(on)
		p.point = snap_to_face_plane(source, p.normal, p.point)
	var xdir: Vector3 = draw_plane.xdir if tilted else Vector3.ZERO
	if tilted: ctx.view.clear_preview()
	if curve:
		state = {"curve": true, "touch": touch, "poles": [p.point], "cursor": p.point, "n": p.normal, "on": on, "plane_point": p.point,
			"start_snap": p.get("snap", "") in POINT_SNAPS, "end_snap": false, "tilted": tilted, "xdir": xdir, "clicked": p.get("clicked", on)}
		return
	state = {"a": p.point, "touch": touch, "b": p.point, "n": p.normal, "on": on, "chain": [p.point], "plane_point": p.point,
		"edge_direction": p.get("edge_direction", Vector3.ZERO), "clicked": p.get("clicked", on),
		"start_snap": p.get("snap", "") in ["endpoint", "midpoint", "on edge"], "tilted": tilted, "xdir": xdir, "refused": ""}
	state["start"] = plane_of(state)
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


func _drag(screen: Vector2) -> void:
	if state.refused != "":            # an axis no plane of this chain holds: nothing to show, nothing to draw (H884)
		state.b = state.a
		ctx.view.clear_preview()
		ctx.view.clear_dashed()
		ctx.view.clear_guides()
		ctx.view.hide_marker()
		ctx.ui.refresh_measurements()
		return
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

func shape_typed(txt: String) -> void:
	if curve: return
	if state.is_empty():
		amend_last(txt)
		return
	if state.refused != "":
		ctx.ui.show_rejection(state.refused)
		return
	var delta: Vector3 = state.b - state.a
	if txt.contains(","):
		var axes := pair_axes(state.n, state.xdir if state.tilted else Vector3.ZERO)
		var sizes := typed_pair(txt, Vector2(delta.dot(axes[0]), delta.dot(axes[1])))
		if sizes.is_empty(): return
		var across: Vector3 = axes[0] * sizes[0] + axes[1] * sizes[1]
		if not size_ok(across.length(), NEEDS): return
		state.b = state.a + across
		state.snapped = false
		_commit(false)
		return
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
	stand_on(state, board_for(state, a, stroke_samples(PackedVector3Array([a, b]))))
	var plane := Geo.on_touch(Geo.plane_ref(a, state.n, state.on, xdir), state.get("touch", {}))
	var op := {"type": "line", "plane": plane, "end": Geo.point3(b), "snap_start": state.get("start_snap", false), "snap_end": state.get("snapped", false)}
	var chain: Array = state.chain
	# Later segments can start beyond the board. Keep the pick that defines the plane.
	if chain.size() > 1 and state.on != "" and state.touch.is_empty():
		op["face_point"] = Geo.point3(state.plane_point)
	var closed := chain.size() >= 3 and b.distance_to(chain[0]) < GEOMETRY_TOLERANCE_MM
	if closed: op["outline"] = chain.map(Geo.point3)
	ctx.ui.clear_rejection()
	var made := ctx.document.append(op, Profiles.line_prediction(op))
	if single or closed:
		reset()
		if not closed: remember_last(made.get("id", ""))     # a closed outline's last side can't change alone
	else:
		chain.append(b)
		state.a = b
		state.start_snap = state.get("snapped", false)
		state["start"] = plane_of(state)      # the chain goes on in this segment's plane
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
	var delta := Vector3(op.end[0], op.end[1], op.end[2]) - a
	if txt.contains(","):
		var xdir: Array = op.plane.get("xdir", [0, 0, 0])
		var axes := pair_axes(Vector3(src.normal[0], src.normal[1], src.normal[2]), Vector3(xdir[0], xdir[1], xdir[2]))
		var sizes := typed_pair(txt, Vector2(delta.dot(axes[0]), delta.dot(axes[1])))
		if sizes.is_empty(): return {}
		delta = axes[0] * sizes[0] + axes[1] * sizes[1]
		if not size_ok(delta.length(), NEEDS): return {}
	else:
		var length := float(txt)
		if not size_ok(length, NEEDS): return {}
		delta = delta.normalized() * length
	var b := a + delta
	op.end = Geo.point3(b)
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
func shape_enter() -> void:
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
	stand_on(state, board_for(state, a, stroke_samples(PackedVector3Array(state.poles))))
	var plane := Geo.on_touch(Geo.plane_ref(a, state.n, state.on, xdir), state.get("touch", {}))
	var points := poles.map(Geo.point3)
	var op := {"type": "curve", "plane": plane, "poles": points}
	if poles.size() == 2: op = {"type": "line", "plane": plane, "end": points[1]}
	op["snap_start"] = state.get("start_snap", false)
	op["snap_end"] = close or state.get("last_snap", false)
	if closed: op["closed"] = true
	ctx.ui.clear_rejection()
	ctx.document.append(op, Profiles.line_prediction(op) if op.type == "line" else Profiles.curve_prediction(op))
	reset()
	ctx.ui.refresh_tip(ctx.pick.cursor())

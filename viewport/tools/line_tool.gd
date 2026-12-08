extends "res://tools/tool.gd"
const Palette := preload("res://palette.gd")
## I58: click-click chain or a single press-drag-release segment. Model mm throughout.
##
## Context-only: one saved `line` op per segment; the closing segment carries the loop's `outline`.
## Entry points: TOOL, commit.
const Profiles := preload("res://profiles.gd")
const TOOL := {"id": "line", "label": "Line", "tip": "Line (L)", "key": KEY_L, "order": 37, "show_links": true}
const VARIANTS := [
	{"id": "line", "label": "Line", "keys": "L", "icon": "line"},
	{"id": "curve", "label": "Curve", "keys": "L, L", "icon": "curve"},
]   # H363: Curve is FreeCAD Sketcher's cubic B-spline by control points
const GUIDE_COLOR := Color(0.95, 0.72, 0.30)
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

func toolbar_hint() -> String: return "L = %s" % ("Line" if curve else "Curve")

func tip() -> String: return "Curve" if curve else ""

func key(event: InputEventKey) -> bool:
	if event.keycode != KEY_L or event.ctrl_pressed or event.meta_pressed or event.alt_pressed: return false
	if not ctx.ui.typed_text().is_empty(): return false
	set_variant("line" if curve else "curve")
	return true

func reset() -> void:
	state = {}
	press_reset()
	if ctx != null:
		ctx.view.clear_preview()
		ctx.view.clear_dashed()

func busy() -> bool: return not state.is_empty()
func hint() -> String:
	if curve: return "Curve: click control points; Return or double-click finishes, click the start to close, Esc cancels; L for Line"
	return "Line: click points to chain lines, click the start to close; Esc ends; drag for one line"
func vcb_label() -> String: return "Length"
func vcb_value() -> String:
	if not busy() or curve: return ""
	return ctx.ui.format_length(state.a.distance_to(state.b))

func mouse_moved(screen: Vector2) -> void:
	press_moved(screen)
	if curve and busy(): _curve_follow(screen)
	elif busy(): _drag(screen)
	else: ctx.view.marker(ctx.pick.snap(ctx.pick.hit(screen), screen))

func click(screen: Vector2) -> void:
	if curve and busy():
		_curve_click(screen)
		return
	if busy():
		_drag(screen)
		_finish(false)
		return
	var p: Dictionary = ctx.pick.snap(ctx.pick.hit(screen), screen)
	if not p.get("hit", false): return
	var on: String = p.body
	if p.rect != "": on = ctx.model.profile(p.rect).on
	if ctx.selection.edit_blocked(on): return
	var source: PackedVector3Array = ctx.model.profile(p.rect).tris if p.rect != "" else ctx.model.triangles(on)
	for i in range(0, source.size(), 3):
		var n: Vector3 = (source[i + 1] - source[i]).cross(source[i + 2] - source[i]).normalized()
		if absf(n.dot(p.normal)) > 0.999 and absf((p.point - source[i]).dot(p.normal)) < GEOMETRY_TOLERANCE_MM:
			p.point -= p.normal * (p.point - source[i]).dot(p.normal)
			break
	if curve:
		state = {"curve": true, "poles": [p.point], "cursor": p.point, "n": p.normal, "on": on, "plane_point": p.point,
			"start_snap": p.get("snap", "") in POINT_SNAPS, "end_snap": false}
		return
	state = {"a": p.point, "b": p.point, "n": p.normal, "on": on, "chain": [p.point], "plane_point": p.point, "start_snap": p.get("snap", "") in ["endpoint", "midpoint", "on edge"]}
	press_started(screen)

func release(screen: Vector2) -> void:
	if not curve and busy() and press_released().get("drag", false):
		_drag(screen)
		_finish(true)

func _drag(screen: Vector2) -> void:
	var ray: Dictionary = ctx.pick.ray(screen)
	var den: float = ray.direction.dot(state.n)
	if absf(den) < 1e-8: return
	var q: Vector3 = ray.origin + ray.direction * ((state.a - ray.origin).dot(state.n) / den)
	var p: Dictionary = ctx.pick.snap({"hit": true, "point": q, "normal": state.n, "body": state.on, "rect": ""}, screen)
	p.point -= state.n * (p.point - state.plane_point).dot(state.n)
	state.b = p.point
	state.snapped = p.get("snap", "") in ["endpoint", "midpoint", "on edge"]
	ctx.view.marker(p)
	ctx.view.preview(PackedVector3Array(), "profile", PackedVector3Array([state.a, state.b]), Palette.DRAWING_LINE)
	ctx.ui.refresh_measurements()

func typed(txt: String) -> void:
	if not busy() or curve: return
	var delta: Vector3 = state.b - state.a
	var length := float(txt)
	if not is_finite(length) or length < GEOMETRY_TOLERANCE_MM or delta.length() < GEOMETRY_TOLERANCE_MM: return
	state.b = state.a + delta.normalized() * length
	state.snapped = false
	_commit(false)

func _finish(single: bool) -> void:
	if state.a.distance_to(state.b) < GEOMETRY_TOLERANCE_MM: return
	if pointer_distance_ok(state.a.distance_to(state.b), state.get("snapped", false)): _commit(single)

func _commit(single: bool) -> void:
	var a: Vector3 = state.a; var b: Vector3 = state.b
	var plane := {"origin": [a.x, a.y, a.z], "normal": [state.n.x, state.n.y, state.n.z]}
	if state.on != "": plane = {"on": {"body": state.on, "normal": plane.normal, "point": plane.origin}}
	var op := {"type": "line", "plane": plane, "end": [b.x, b.y, b.z], "snap_start": state.get("start_snap", false), "snap_end": state.get("snapped", false)}
	var chain: Array = state.chain
	var closed := chain.size() >= 3 and b.distance_to(chain[0]) < GEOMETRY_TOLERANCE_MM
	if closed: op["outline"] = chain.map(func(v): return [v.x, v.y, v.z])
	ctx.ui.clear_rejection()
	op = ctx.document.append(op)
	ctx.view.register_line(op)
	if single or closed: reset()
	else:
		chain.append(b)
		state.a = b
		state.start_snap = state.get("snapped", false)
		ctx.view.clear_preview()
	ctx.document.sync()


# ---------------- Curve (H363) ----------------
func _curve_point(screen: Vector2) -> Dictionary:
	var ray: Dictionary = ctx.pick.ray(screen)
	var den: float = ray.direction.dot(state.n)
	if absf(den) < 1e-8: return {}
	var q: Vector3 = ray.origin + ray.direction * ((state.plane_point - ray.origin).dot(state.n) / den)
	var p: Dictionary = ctx.pick.snap({"hit": true, "point": q, "normal": state.n, "body": state.on, "rect": ""}, screen)
	p.point -= state.n * (p.point - state.plane_point).dot(state.n)
	return p

func _curve_follow(screen: Vector2) -> void:
	var p := _curve_point(screen)
	if p.is_empty(): return
	state.cursor = p.point
	state.end_snap = p.get("snap", "") in POINT_SNAPS
	ctx.view.marker(p)
	_curve_preview()
	ctx.ui.refresh_measurements()

func _curve_preview() -> void:
	var poles := PackedVector3Array(state.poles)
	if state.cursor.distance_to(poles[poles.size() - 1]) >= GEOMETRY_TOLERANCE_MM: poles.append(state.cursor)
	var dashed := PackedVector3Array()
	for i in range(1, poles.size()):
		dashed.append(poles[i - 1])
		dashed.append(poles[i])
	if dashed.is_empty(): ctx.view.clear_dashed()
	else: ctx.view.dashed(dashed, GUIDE_COLOR)
	var path := Profiles.bspline_points(poles) if poles.size() >= 4 else PackedVector3Array()
	ctx.view.preview(PackedVector3Array(), "profile", Profiles.polyline_segments(path), Palette.DRAWING_LINE)

func _curve_click(screen: Vector2) -> void:
	_curve_follow(screen)
	var poles: Array = state.poles
	var p: Vector3 = state.cursor
	if p.distance_to(poles[poles.size() - 1]) < GEOMETRY_TOLERANCE_MM: return     # the second press of a double click
	if poles.size() >= 3 and p.distance_to(poles[0]) < GEOMETRY_TOLERANCE_MM:
		poles.append(p)
		_curve_commit()
		return
	if not pointer_distance_ok(p.distance_to(poles[poles.size() - 1]), state.end_snap): return
	poles.append(p)
	_curve_preview()

func double_click(_screen: Vector2) -> void:
	if curve and busy(): _curve_commit()

## Return with nothing typed: finish the curve.
func enter_pressed() -> void:
	if curve and busy(): _curve_commit()

func _curve_commit() -> void:
	var poles: Array = state.poles
	if poles.size() < 4:
		ctx.ui.show_status("A curve needs at least four control points")
		return
	var a: Vector3 = poles[0]
	var plane := {"origin": [a.x, a.y, a.z], "normal": [state.n.x, state.n.y, state.n.z]}
	if state.on != "": plane = {"on": {"body": state.on, "normal": plane.normal, "point": plane.origin}}
	var op := {"type": "curve", "plane": plane, "poles": poles.map(func(v): return [v.x, v.y, v.z]),
		"snap_start": state.get("start_snap", false), "snap_end": state.get("end_snap", false)}
	ctx.ui.clear_rejection()
	op = ctx.document.append(op)
	ctx.view.register_line(op)
	reset()
	ctx.document.sync()

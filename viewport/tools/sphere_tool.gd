extends "res://tools/tool.gd"
## Sphere (T605, H845, H848): click where it goes, move out, click again; or type the diameter (30r: a radius).
##
## Context-only: instant UV-sphere draft through `ctx.view.present_draft` and native `revolve` op
## (`kind: "sphere"`) through `ctx.document`. The preference `view.sphere_on_surface` (on by default)
## sits the sphere on the clicked surface (the op's `normal`: FreeCAD keeps it touching there when its diameter
## changes) instead of centring it on the click. On a curved face, another ball above all, it stands straight up (H861)
## unless an arrow picks another axis, and it is tied to what it sits on (the op's `support`). Circle's gesture (I43) and distance policies.
## Entry points: TOOL, sphere_tris, sphere_center, commit_sphere.

const Ties := preload("res://ties.gd")

const NEEDS := "A sphere needs a diameter"
const TOOL := {"id": "sphere", "label": "Sphere", "key": KEY_NONE, "order": 36, "show_links": true}
const LON_SEGMENTS := 28
const LAT_SEGMENTS := 16

var state := {}
const UPRIGHT := 0.1           # on a curved face it stands up (or hangs) unless the face is this near to upright
const SEAT_FACING := 0.05      # an axis that runs more along the face than this isn't a way to stand (sitting.py FACING)
var _lock := -1                # the axis an arrow picked for the next ball (G05): the same arrow again lets go
var _tip := ""


func reset() -> void:
	state = {}
	_lock = -1
	_tip = ""
	forget_last()
	press_reset()


func _end_gesture() -> void:
	"""Back to waiting for a click, the preview and the tip gone and the hint saying so."""
	state = {}
	_lock = -1
	_tip = ""
	ctx.view.clear_preview()
	ctx.ui.refresh_hint()
	ctx.ui.refresh_tip(ctx.pick.cursor())


func tip() -> String:
	return _tip


func hint() -> String:
	if state.get("active", false):
		return "Sphere: move out and click, or type the diameter (30r for a radius) + Enter" \
			+ (" · arrows: stand along red, green or blue" if sphere_on_surface else "") + " · Esc cancels"
	if sphere_on_surface:
		return "Sphere: click a face, another ball or the ground where it sits, then click or type a diameter + Enter"
	return "Sphere: click a face or the ground for the centre, then click or type a diameter + Enter"


func busy() -> bool:
	return state.get("active", false)


func in_gesture() -> bool:
	return state.get("active", false)


func holding() -> bool:
	return busy()


func takes() -> Array:
	return [{"kind": "length", "r": true}]


func vcb_label() -> String:
	return "Diameter"


func vcb_value() -> String:
	if state.get("active", false) and float(state.get("radius", 0.0)) > 0.0:
		return ctx.ui.format_length(2.0 * float(state["radius"]))
	return ""


func mouse_moved(screen: Vector2) -> void:
	press_moved(screen)
	if state.get("active", false):
		_radius_drag(screen)
	else:
		var p := _start(screen)
		ctx.view.marker(p)
		_tip = _stand_tip(p.get("normal", Vector3.BACK)) if p.get("hit", false) else ""


func click(screen: Vector2) -> void:
	if state.get("active", false):
		_radius_drag(screen)
		_finish_sphere()
		return
	var p := _start(screen)
	if not p.get("hit", false): return
	if ctx.selection.edit_blocked(p["body"]): return
	forget_last()
	state = {
		"active": true,
		"click_pt": p["point"],
		"n": _stands(p["normal"], p.get("curved", false)),
		"face_n": p["normal"],
		"curved": p.get("curved", false),
		"on": p["body"],
		"radius": 0.0,
		"snapped": false,
	}
	press_started(screen)
	ctx.ui.refresh_hint()


func _start(screen: Vector2) -> Dictionary:
	return ctx.pick.seat_start(screen) if sphere_on_surface else ctx.pick.snap_point(screen)


func _stands(face_n: Vector3, curved: bool) -> Vector3:
	"""Which way the ball stands: the arrow's axis, straight up on a curved face (hanging under one), else square to the face."""
	if not sphere_on_surface: return face_n
	if _lock >= 0:
		var ax := Geo.axis_vector(_lock)
		if absf(ax.dot(face_n)) > SEAT_FACING: return ax * signf(ax.dot(face_n))
	if curved and absf(face_n.z) > UPRIGHT: return Vector3(0, 0, signf(face_n.z))
	return face_n


func _stand_tip(face_n: Vector3) -> String:
	if _lock < 0 or not sphere_on_surface: return ""
	var word: String = AXIS_LOCK_AXES[_lock]
	return "stands along " + word if absf(Geo.axis_vector(_lock).dot(face_n)) > SEAT_FACING else "can't stand along %s here" % word


func key(e: InputEventKey) -> bool:
	if not sphere_on_surface or not ARROW_AXES.has(e.keycode): return false
	forget_last()
	_lock = -1 if _lock == ARROW_AXES[e.keycode] else int(ARROW_AXES[e.keycode])
	if state.get("active", false): state["n"] = _stands(state["face_n"], state["curved"])
	mouse_moved(ctx.pick.cursor())
	ctx.ui.refresh_tip(ctx.pick.cursor())
	return true


func keys_now() -> Dictionary:
	return {"axes": sphere_on_surface}


func release(screen: Vector2) -> void:
	if not press_released().get("drag", false) or not state.get("active", false): return
	_radius_drag(screen)
	_finish_sphere()


static func typed_diameter(txt: String) -> float:
	"""A typed size as a diameter: `30r` is a radius."""
	return absf(float(txt.trim_suffix("r"))) * (2.0 if txt.ends_with("r") else 1.0)


func typed(txt: String) -> void:
	var diam := typed_diameter(txt)
	if not state.get("active", false):
		amend_last(txt)
	elif size_ok(diam, NEEDS):
		commit_sphere(diam)


func retype_op(txt: String, op: Dictionary) -> Dictionary:
	var diam := typed_diameter(txt)
	if not size_ok(diam, NEEDS): return {}
	var old_diam := float(op.get("diameter", diam))
	var c: Array = op.get("center", [0.0, 0.0, 0.0])
	var center := Vector3(float(c[0]), float(c[1]), float(c[2]))
	if op.has("normal"):         # sitting on a surface: it stays touching it, as FreeCAD keeps it
		var n: Array = op["normal"]
		center += Vector3(float(n[0]), float(n[1]), float(n[2])) * ((diam - old_diam) * 0.5)
	op["diameter"] = diam
	op["center"] = [center.x, center.y, center.z]
	return _prediction(String(op.get("body", "")), center, diam / 2.0)


func _radius_drag(screen: Vector2) -> void:
	var res := Geo.radius_drag(ctx.pick.ray(screen), state["click_pt"], state["n"], state["on"], GEOMETRY_TOLERANCE_MM,
		func(hit: Dictionary) -> Dictionary: return ctx.pick.snap(hit, screen), ctx.pick.on_grid)
	if res.is_empty(): return
	ctx.view.marker(res["pick"])
	var r := float(res["radius"])
	state["radius"] = r
	state["snapped"] = bool(res["point_snap"])
	if r >= GEOMETRY_TOLERANCE_MM:
		var c := sphere_center(state["click_pt"], state["n"], r, sphere_on_surface)
		var tris := sphere_tris(c, r, 20, 12)
		ctx.view.preview(tris, "draft", sphere_preview_edges(c, r), Palette.DRAWING_LINE)
		_tip = "⌀ " + ctx.ui.format_length(2.0 * r)
		if _lock >= 0: _tip += "\n" + _stand_tip(state["face_n"])
	else:
		ctx.view.clear_preview()
		_tip = ""
	ctx.ui.refresh_measurements()


func _finish_sphere() -> void:
	# A click on the spot it started from, as Circle's: the gesture goes on (I43).
	if pointer_distance_ok(float(state.get("radius", 0.0)), bool(state.get("snapped", false))):
		commit_sphere(2.0 * float(state["radius"]))


func commit_sphere(diameter: float) -> void:
	if not state.get("active", false) or not is_finite(diameter) or diameter < GEOMETRY_TOLERANCE_MM: return
	var r := diameter * 0.5
	var click_pt: Vector3 = state["click_pt"]
	var n: Vector3 = state["n"]
	var c := sphere_center(click_pt, n, r, sphere_on_surface)
	var before := state.duplicate(true)
	var bid := ctx.document.next_id("b")
	var pred := _prediction(bid, c, r)
	var fields := {"type": "revolve", "kind": "sphere", "center": [c.x, c.y, c.z], "diameter": diameter, "body": bid}
	if sphere_on_surface:
		var up := n.normalized() if n.length() > 1e-9 else Vector3(0, 0, 1)
		fields["normal"] = [up.x, up.y, up.z]
		if ctx.model.has_body(state["on"]):          # tied to the board it sits on (worker/sitting.py)
			fields["support"] = state["on"]
			fields["ties"] = Ties.op_switches()
	in_entered_group(fields)
	var op := ctx.document.append(fields, pred)
	ctx.view.present_draft(op, pred["pieces"], pred["wave"])
	_end_gesture()
	remember_last(String(op.get("id", "")), before)


static func sphere_center(click_pt: Vector3, normal: Vector3, radius: float, on_surface: bool) -> Vector3:
	if on_surface:
		var n := normal.normalized() if normal.length() > 1e-9 else Vector3(0, 0, 1)
		return click_pt + n * radius
	return click_pt


static func sphere_tris(center: Vector3, radius: float, lon := LON_SEGMENTS, lat := LAT_SEGMENTS) -> PackedVector3Array:
	"""Outward-facing UV sphere triangles in model mm (matching FreeCAD's sphere and pres.tri_mesh)."""
	var tris := PackedVector3Array()
	for i in range(lat):
		var v0 := -PI * 0.5 + PI * float(i) / float(lat)
		var v1 := -PI * 0.5 + PI * float(i + 1) / float(lat)
		var z0 := sin(v0) * radius
		var r0 := cos(v0) * radius
		var z1 := sin(v1) * radius
		var r1 := cos(v1) * radius
		for j in range(lon):
			var u0 := TAU * float(j) / float(lon)
			var u1 := TAU * float(j + 1) / float(lon)
			var p00 := center + Vector3(cos(u0) * r0, sin(u0) * r0, z0)
			var p10 := center + Vector3(cos(u1) * r0, sin(u1) * r0, z0)
			var p01 := center + Vector3(cos(u0) * r1, sin(u0) * r1, z1)
			var p11 := center + Vector3(cos(u1) * r1, sin(u1) * r1, z1)
			if i > 0:
				tris.append(p00); tris.append(p10); tris.append(p11)
			if i < lat - 1:
				tris.append(p00); tris.append(p11); tris.append(p01)
	return tris


static func sphere_preview_edges(center: Vector3, radius: float, segs := 32) -> PackedVector3Array:
	"""Three great circles (XY equator, XZ and YZ meridians) in model mm."""
	var out := PackedVector3Array()
	for i in range(segs):
		var a0 := TAU * float(i) / float(segs)
		var a1 := TAU * float(i + 1) / float(segs)
		var c0 := cos(a0) * radius; var s0 := sin(a0) * radius
		var c1 := cos(a1) * radius; var s1 := sin(a1) * radius
		# Equator (XY)
		out.append(center + Vector3(c0, s0, 0))
		out.append(center + Vector3(c1, s1, 0))
		# Meridian (XZ)
		out.append(center + Vector3(c0, 0, s0))
		out.append(center + Vector3(c1, 0, s1))
		# Meridian (YZ)
		out.append(center + Vector3(0, c0, s0))
		out.append(center + Vector3(0, c1, s1))
	return out


func _prediction(bid: String, center: Vector3, radius: float) -> Dictionary:
	var tris := sphere_tris(center, radius)
	var vol := (4.0 / 3.0) * PI * radius * radius * radius
	var piece := {
		"body_id": bid,
		"tris": tris,
		"edges": PackedVector3Array(),     # a ball has no edges: FreeCAD's seam isn't drawn (export.py)
		"style": "draft",
		"line_color": Palette.DRAFT_EDGE,
		"replace": false,
		"volume_mm3": vol,
	}
	var wave := {
		"bodies": [bid],
		"origin": center,
		"tris": tris,
		"is_new": true,
		"attach": "drafts",
		"oriented": true,
	}
	return {"pieces": [piece], "wave": wave}

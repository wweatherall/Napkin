extends RefCounted
## Shared Tab "Tilt plane" step for Rectangle, Circle, Polygon and Line (T296, H372).
##
## Before the first click of a drawing, Tab enters HINGE (pick a board edge, drawn line/profile edge, or
## red/green/blue axis on the ground), then ANGLE (drag or type degrees, 15° snap unless Shift), then SET
## (the tool's next click starts the shape in that tilted plane and sends `{origin, normal, xdir}`).
## Tab again or Esc drops the tilt.

const ToolContext := preload("res://tool_context.gd")
const Geo := preload("res://tool_geometry.gd")
const RotateTool := preload("res://tools/rotate_tool.gd")
const Palette := preload("res://palette.gd")

const SNAP_DEG := RotateTool.SNAP_DEG
const AXIS_SNAP_PX := 12.0
const DEFAULT_PLANE_MM := 220.0

enum Stage { OFF, HINGE, ANGLE, SET }

var ctx: ToolContext
var stage := Stage.OFF
var hinge := {}
var angle := 0.0
var free := false
var click_screen := Vector2.ZERO
var normal := Vector3(0, 0, 1)
var xdir := Vector3.ZERO
var origin := Vector3.ZERO


func setup(context: ToolContext) -> void:
	ctx = context


func reset() -> void:
	var was_active := stage != Stage.OFF
	stage = Stage.OFF
	hinge = {}
	angle = 0.0
	free = false
	click_screen = Vector2.ZERO
	normal = Vector3(0, 0, 1)
	xdir = Vector3.ZERO
	origin = Vector3.ZERO
	if ctx != null and was_active:
		ctx.view.clear_see_through()
		ctx.view.clear_preview()
		ctx.view.hide_marker()


func is_active() -> bool:
	return stage != Stage.OFF


func is_tilting() -> bool:
	return stage == Stage.HINGE or stage == Stage.ANGLE


func has_plane() -> bool:
	return stage == Stage.SET


func key(e: InputEventKey, idle: bool) -> bool:
	if not e.pressed or e.echo or e.keycode != KEY_TAB or e.ctrl_pressed or e.meta_pressed or e.alt_pressed:
		return false
	if stage == Stage.OFF:
		if not idle: return false
		stage = Stage.HINGE
		_hover_hinge(ctx.pick.cursor())
		_refresh_ui(ctx.pick.cursor())
		return true
	reset()
	_refresh_ui(ctx.pick.cursor())
	return true


func mouse_moved(screen: Vector2) -> bool:
	match stage:
		Stage.HINGE:
			_hover_hinge(screen)
			return true
		Stage.ANGLE:
			_drag_angle(screen)
			return true
		Stage.SET:
			var p := pick_point(screen)
			if not p.is_empty(): ctx.view.marker(p)
			else: ctx.view.hide_marker()
			return true
	return false


func click(screen: Vector2) -> bool:
	if stage == Stage.HINGE:
		var h := _pick_hinge(screen)
		if h.is_empty(): return true
		hinge = h
		click_screen = screen
		angle = 0.0
		_apply_angle(0.0)
		stage = Stage.ANGLE
		_preview_plane()
		_refresh_ui(screen)
		return true
	if stage == Stage.ANGLE:
		_drag_angle(screen)
		_confirm_tilt(screen)
		return true
	return false


func typed(txt: String) -> bool:
	if stage != Stage.ANGLE: return false
	var deg = RotateTool.parse_angle(txt)
	if deg == null:
		ctx.ui.show_status("Type an angle in degrees (30, 30deg, -15)")
		return true
	angle = float(deg)
	_apply_angle(angle)
	_confirm_tilt(ctx.pick.cursor())
	return true


func enter_pressed() -> bool:
	if stage != Stage.ANGLE: return false
	_confirm_tilt(ctx.pick.cursor())
	return true


func pick_point(screen: Vector2) -> Dictionary:
	var ray := ctx.pick.ray(screen)
	var den: float = ray.direction.dot(normal)
	if absf(den) < 1e-6: return {}
	var t: float = (origin - ray.origin).dot(normal) / den
	if t <= 0.0: return {}
	var q: Vector3 = ray.origin + ray.direction * t
	var p := ctx.pick.snap({"hit": true, "point": q, "normal": normal, "body": "", "rect": ""}, screen)
	p["point"] = p["point"] - normal * (p["point"] - origin).dot(normal)
	p["normal"] = normal
	p["body"] = ""
	p["rect"] = ""
	return p


func plane_spec(pt: Vector3, round_origin := true) -> Dictionary:
	var o := Geo.arr3(pt) if round_origin else [pt.x, pt.y, pt.z]
	return {"origin": o, "normal": [normal.x, normal.y, normal.z], "xdir": [xdir.x, xdir.y, xdir.z]}


func hint(base_hint: String) -> String:
	match stage:
		Stage.HINGE:
			return "Tilt plane: click an edge, drawn line, or axis on the ground as the hinge; Tab or Esc cancels"
		Stage.ANGLE:
			return "Tilt plane: drag or type an angle (30, 30deg) + Enter; Shift = no 15° snap, Tab or Esc cancels"
		Stage.SET:
			return "%s (tilted %s°; Tab or Esc drops tilt)" % [base_hint, str(snappedf(angle, 0.1))]
	return base_hint


func tip(base_tip: String) -> String:
	match stage:
		Stage.HINGE:
			return "pick hinge edge"
		Stage.ANGLE:
			return "%s°%s" % [str(snappedf(angle, 0.1)), "" if free else "  (15° steps; Shift frees)"]
		Stage.SET:
			var label := "tilted %s°" % str(snappedf(angle, 0.1))
			return "%s\n%s" % [label, base_tip] if base_tip != "" else label
	return base_tip


func tab_word(idle: bool) -> String:
	"""What Tab does now, for the key overlay ("" = nothing)."""
	return "Drop tilt" if is_active() else ("Tilt plane" if idle else "")


func toolbar_hint(base_hint: String) -> String:
	if is_active(): return "Tab = drop tilt"
	return "Tab = tilt plane" if base_hint == "" else "%s    Tab = tilt plane" % base_hint


func takes(forms: Array) -> Array:
	"""While tilting, the box takes the angle (tool.gd `takes`); else the tool's own forms."""
	return [{"kind": "degrees"}] if is_tilting() else forms


func vcb_label(base_label: String) -> String:
	return "Angle" if stage == Stage.ANGLE else base_label


func vcb_value(base_value: String) -> String:
	return "%s°" % str(snappedf(angle, 0.1)) if stage == Stage.ANGLE else base_value


func _confirm_tilt(screen: Vector2) -> void:
	stage = Stage.SET
	ctx.view.clear_see_through()
	_preview_plane(false)
	var p := pick_point(screen)
	if not p.is_empty(): ctx.view.marker(p)
	else: ctx.view.hide_marker()
	_refresh_ui(screen)


func _refresh_ui(screen: Vector2) -> void:
	ctx.ui.refresh_hint()
	ctx.ui.refresh_measurements()
	ctx.ui.refresh_tip(screen)


func _hover_hinge(screen: Vector2) -> void:
	var h := _pick_hinge(screen)
	if h.is_empty():
		ctx.view.clear_see_through()
		ctx.view.hide_marker()
		ctx.ui.refresh_tip(screen)
		return
	ctx.view.see_through(PackedVector3Array([h.a, h.b]), Palette.TILT_HINGE)
	ctx.view.marker({"hit": true, "point": h.hover_point, "snap": "on edge"})
	ctx.ui.refresh_tip(screen)


func _drag_angle(screen: Vector2) -> void:
	var ray := ctx.pick.ray(screen)
	var d: Vector3 = ray.direction
	var hdir: Vector3 = hinge.dir
	var n0: Vector3 = hinge.n0
	var u0: Vector3 = hinge.u0
	var den := d.dot(hdir)
	var deg := 0.0
	var used_ray := false
	if absf(den) >= 0.15:
		var t: float = (Vector3(hinge.origin) - Vector3(ray.origin)).dot(hdir) / den
		if t > 0.0:
			used_ray = true
			var q: Vector3 = Vector3(ray.origin) + d * t
			var v: Vector3 = q - Vector3(hinge.origin)
			v -= hdir * v.dot(hdir)
			if v.length() >= 1.0:
				var vu: float = v.dot(u0)
				var vn: float = v.dot(n0)
				deg = rad_to_deg(atan2(vn, vu if vu >= 0.0 else -vu))
				if vu < 0.0: deg = -deg
	if not used_ray:
		deg = (click_screen.y - screen.y) * 0.5
	free = Input.is_key_pressed(KEY_SHIFT)
	if not free: deg = snappedf(deg, SNAP_DEG)
	angle = deg
	_apply_angle(angle)
	_preview_plane()
	ctx.ui.refresh_measurements()
	ctx.ui.refresh_tip(screen)


func _apply_angle(deg: float) -> void:
	var hdir: Vector3 = hinge.dir
	var n0: Vector3 = hinge.n0
	var rot := Quaternion(hdir, deg_to_rad(deg))
	normal = (rot * n0).normalized()
	xdir = hdir
	origin = hinge.origin


func _preview_plane(show_hinge := true) -> void:
	var a: Vector3 = hinge.a
	var b: Vector3 = hinge.b
	var span := a.distance_to(b)
	if span < 20.0:
		var mid := (a + b) * 0.5
		a = mid - hinge.dir * (DEFAULT_PLANE_MM * 0.5)
		b = mid + hinge.dir * (DEFAULT_PLANE_MM * 0.5)
		span = DEFAULT_PLANE_MM
	var depth := clampf(span, 120.0, 300.0)
	var u := normal.cross(hinge.dir).normalized()
	var side_u := u if angle >= 0.0 else -u
	var q0 := a
	var q1 := b
	var q2 := b + side_u * depth
	var q3 := a + side_u * depth
	var tris := PackedVector3Array([q0, q1, q2, q0, q2, q3])
	var lines := PackedVector3Array([q0, q1, q1, q2, q2, q3, q3, q0])
	ctx.view.preview(tris, "draft", lines, Palette.DRAFT_EDGE)
	if show_hinge:
		ctx.view.see_through(PackedVector3Array([a, b]), Palette.TILT_HINGE)


func _pick_hinge(screen: Vector2) -> Dictionary:
	var best_gap := maxf(ctx.pick.snap_radius(), AXIS_SNAP_PX)
	var best := {}
	var ray := ctx.pick.ray(screen)
	# 1. Board edges
	for bid in ctx.model.body_ids():
		if ctx.selection.is_hidden(bid): continue
		var edge := ctx.pick.board_edge(screen, bid)
		if edge.is_empty(): continue
		var gap := _segment_screen_gap(screen, edge.a, edge.b)
		if gap < best_gap:
			best_gap = gap
			best = {"a": edge.a, "b": edge.b}
	# 2. Drawn lines and profiles
	for did in ctx.model.drawing_ids():
		if ctx.selection.is_hidden(did): continue
		var segs := _drawing_segments(did)
		for i in range(0, segs.size(), 2):
			var a := segs[i]
			var b := segs[i + 1]
			if a.distance_to(b) < 1e-4: continue
			var gap := _segment_screen_gap(screen, a, b)
			if gap < best_gap:
				best_gap = gap
				best = {"a": a, "b": b}
	# 3. Red / green / blue axes on the ground
	if best.is_empty():
		for ax in 3:
			var dir := Geo.axis_vector(ax)
			var q := _closest_on_segment_to_ray(-dir * 10000.0, dir * 10000.0, ray.origin, ray.direction)
			var proj := ctx.pick.project(q)
			if proj.behind: continue
			var gap := screen.distance_to(proj.screen)
			if gap < best_gap:
				best_gap = gap
				best = {
					"a": q - dir * (DEFAULT_PLANE_MM * 0.5),
					"b": q + dir * (DEFAULT_PLANE_MM * 0.5),
					"hover_point": q,
				}
	if best.is_empty(): return {}
	var a: Vector3 = best.a
	var b: Vector3 = best.b
	if b < a:
		var tmp := a
		a = b
		b = tmp
	var dir := (b - a).normalized()
	var hover_pt: Vector3 = best.get("hover_point", _closest_on_segment_to_ray(a, b, ray.origin, ray.direction))
	var n0: Vector3
	if absf(dir.z) < 0.99:
		n0 = (Vector3(0, 0, 1) - dir * dir.z).normalized()
	else:
		var hit := ctx.pick.hit(screen)
		if hit.get("hit", false) and absf(hit.normal.dot(dir)) < 0.1:
			n0 = (hit.normal - dir * hit.normal.dot(dir)).normalized()
		else:
			n0 = Vector3(0, -1, 0)
	var u0 := n0.cross(dir).normalized()
	return {"a": a, "b": b, "dir": dir, "origin": a, "n0": n0, "u0": u0, "hover_point": hover_pt}


func _drawing_segments(did: String) -> PackedVector3Array:
	var dr := ctx.model.drawing(did)
	if not dr.is_empty():
		var segs: PackedVector3Array = dr.get("segments", PackedVector3Array())
		if not segs.is_empty(): return segs
	var prof := ctx.model.profile(did)
	var out := PackedVector3Array()
	if prof.get("kind", "") in ["rect", "polygon"]:
		var pts: PackedVector3Array = PackedVector3Array(prof.get("pts", []))
		for i in pts.size():
			out.append(pts[i])
			out.append(pts[(i + 1) % pts.size()])
	return out


func _segment_screen_gap(screen: Vector2, a: Vector3, b: Vector3) -> float:
	var sa := ctx.pick.project(a)
	var sb := ctx.pick.project(b)
	if sa.behind or sb.behind: return INF
	var closest := Geometry2D.get_closest_point_to_segment(screen, sa.screen, sb.screen)
	return screen.distance_to(closest)


static func _closest_on_segment_to_ray(p0: Vector3, p1: Vector3, o: Vector3, d: Vector3) -> Vector3:
	var u := p1 - p0
	var w0 := p0 - o
	var a := u.dot(u); var b := u.dot(d); var c := d.dot(d)
	var dd := u.dot(w0); var e := d.dot(w0)
	var denom := a * c - b * b
	var s := clampf((b * e - c * dd) / denom, 0.0, 1.0) if absf(denom) > 1e-8 else 0.0
	return p0 + u * s

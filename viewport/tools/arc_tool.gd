extends "res://tools/drawing.gd"
## I60: both gestures save the start, halfway point and end of one circular arc.
##
## A toggles 2-Point and Centre modes; `takes` hands the sweep over in degrees; corner tangency (`<n>r` fillet) leaves
## points unrounded in the `arc` op because rounding to 0.001 mm would bend it off tangent.
## Entry points: TOOL, commit.

const Profiles := preload("res://profiles.gd")
const TOOL := {"id": "arc", "label": "Arc", "key": KEY_A, "order": 39, "show_links": true}
const VARIANTS := [
	{"id": "two_point", "label": "2-Point Arc", "keys": "{key}", "icon": "arc"},
	{"id": "centre", "label": "Centre Arc", "keys": "{key}, {key}", "icon": "arc_centre"},
]   # T290: the toolbar arrow and the Tools submenu

const POINT_SNAPS := ["endpoint", "midpoint", "on edge"]

enum Stage { FIRST_POINT, SECOND_POINT, SHAPE }

var state := {}
var centre := false
var stage := Stage.FIRST_POINT
var last_corner_radius := 0.0
var _idle_same_as_last := false


func reset_shape() -> void:
	state = {}
	stage = Stage.FIRST_POINT
	_idle_same_as_last = false
	if ctx != null:
		ctx.view.clear_preview()
		ctx.view.clear_dashed()
		ctx.view.clear_guides()


func started() -> bool:
	return stage != Stage.FIRST_POINT


func shape_plane() -> Dictionary:
	var points: Array = [state.first] if centre or stage == Stage.SECOND_POINT else [state.first, state.second]
	return {"points": points, "normal": state.n, "on": state.on, "round": centre}


func axes_now() -> bool:
	return stage == Stage.SECOND_POINT and not centre


func variant() -> String:
	return "centre" if centre else "two_point"


func set_variant(id: String) -> void:
	reset()
	centre = id == "centre"
	ctx.view.hide_marker()
	ctx.ui.refresh_hint()
	ctx.ui.refresh_measurements()
	ctx.ui.refresh_tip(ctx.pick.cursor())


func _key_for(form: String) -> String:
	"""Arc's key and the arc it changes to, or nothing where no key does (left-hand keys: A flies)."""
	var key := LeftHand.key_of(TOOL)
	return "" if key == "" else form % [key, "2-Point Arc" if centre else "Centre Arc"]


func shape_toolbar_hint() -> String:
	return _key_for("%s = %s")


func shape_tip() -> String:
	if not busy() and not centre and _idle_same_as_last:
		return "Same as last arc (%s)" % ctx.ui.format_length(last_corner_radius)
	return "Centre Arc" if centre else "2-Point Arc"


func tip() -> String:
	if state.get("tangent", false): return "Tangent at corner"
	return super.tip()


func shape_hint() -> String:
	if centre: return "Centre Arc: click the centre, then the start, then sweep to the end; %s" % DrawPlane.LOCK_HINT + _key_for("; %s for %s")
	return "2-Point Arc: click the start, then the end, then the bulge; %s; after the first click, %s" % [DrawPlane.LOCK_HINT, AXIS_LOCK_HINT] + _key_for("; %s for %s")


func shape_key(event: InputEventKey) -> bool:
	if stage == Stage.SECOND_POINT and not centre and axis_lock_key(event, state):
		turn_to_lock(state, PackedVector3Array([state.first]))
		_follow(ctx.pick.cursor())
		ctx.ui.refresh_tip(ctx.pick.cursor())
		return true
	if event.keycode != KEY_A or event.ctrl_pressed or event.meta_pressed or event.alt_pressed:
		return false
	# Once typing a length, letters can belong to its unit.
	if not ctx.ui.typed_text().is_empty(): return false
	set_variant("two_point" if centre else "centre")
	return true


func shape_label() -> String:
	if centre: return "Angle" if _sweeping() else "Radius"
	return "Bulge" if _bulging() else "Length"


func shape_value() -> String:
	if not busy(): return ""
	if stage == Stage.SECOND_POINT: return ctx.ui.format_length(state.first.distance_to(state.second))
	if centre: return "%s°" % str(snappedf(rad_to_deg(state.sweep), 0.1))
	return ctx.ui.format_length(absf(state.height))


func shape_takes() -> Array:
	"""A chord, a bulge (or its radius, 50r), or a Centre Arc's sweep in degrees."""
	return [{"kind": "degrees"}] if _sweeping() else [{"kind": "length", "r": _bulging()}]


func _sweeping() -> bool:
	return centre and stage == Stage.SHAPE


func _bulging() -> bool:
	return not centre and stage == Stage.SHAPE


func shape_move(screen: Vector2) -> void:
	_follow(screen)
	_update_corner_guides_at(screen)
	if state.on == "":
		note_lands(board_for(state, state.first, stroke_samples(PackedVector3Array([state.first, state.second]))))


func hover(screen: Vector2) -> Dictionary:
	var snapped := _idle_snap(screen)
	ctx.view.marker(snapped.p)
	_update_corner_guides(snapped)
	return snapped.p


func shape_click(screen: Vector2) -> void:
	if not busy():
		_start(screen)
		return
	follow(screen)
	if stage == Stage.SECOND_POINT:
		_place_second()
	elif centre:
		_commit_sweep(state.sweep, state.get("end_snap", false))
	elif state.tangent:
		_commit_fillet(state.fillet)
	elif pointer_distance_ok(state.height, false):
		_commit_bulge(state.height)


func release(screen: Vector2) -> void:
	if stage == Stage.SECOND_POINT and not centre and press_released().get("drag", false):
		follow(screen)
		_place_second()


func _idle_snap(screen: Vector2) -> Dictionary:
	_idle_same_as_last = false
	var p := _start_pick(screen)
	if not p.get("hit", false): return {"p": p}
	var profile := ctx.model.profile(p.rect) if p.rect != "" else {}
	var on: String = profile.get("on", p.body)
	if ctx.selection.edit_blocked(on): return {"p": p, "blocked": true}
	var source: PackedVector3Array = profile.tris if not profile.is_empty() else ctx.model.triangles(on)
	var normal: Vector3 = p.normal
	if not p.has("touch") and not draw_plane.has_plane(): p.point = snap_to_face_plane(source, normal, p.point)
	if not centre and last_corner_radius > 0.0 and _point_snapped(p) and profile.get("kind", "") != "circle":
		var corners := _corners_at(source, p.point, normal, on, not profile.is_empty())
		var target := _same_as_last_point(p, corners, screen)
		if target.is_finite():
			p.point = target
			p.snap = "on edge"
			_idle_same_as_last = true
	return {"p": p, "source": source, "profile": profile, "on": on}


## `start_pick`, and with no plane held in place the end of a drawn line on any plane, which the arc starts from in that
## line's plane, or in the locked axis' plane through it (H884).
func _start_pick(screen: Vector2) -> Dictionary:
	var p := start_pick(screen)
	if draw_plane.fixes_the_plane(): return p
	var end := _line_end(p, screen)
	if end.is_empty(): return p
	var line := ctx.model.drawing(end.id)
	return draw_plane.square({"hit": true, "point": end.point, "normal": line.normal, "body": line.on, "rect": "", "snap": "endpoint"})


## The end of a drawn line under the pointer, unless `p` caught a corner or middle at least as near it.
func _line_end(p: Dictionary, screen: Vector2) -> Dictionary:
	var end := ctx.pick.drawn_end(screen)
	if end.is_empty() or not p.get("hit", false) or p.get("snap", "") not in ["endpoint", "midpoint"]: return end
	return {} if _screen_distance(p.point, screen) <= _screen_distance(end.point, screen) + 0.01 else end


## The arc's end on a drawn line's end that its plane doesn't reach: the plane turns to go through both its ends, and
## through the lines there when one plane holds them all. False: `p`, what the plane itself offers, stands.
func _join_end(p: Dictionary, screen: Vector2) -> bool:
	var end := _line_end(p, screen)
	if end.is_empty() or Vector3(end.point).distance_to(state.first) < GEOMETRY_TOLERANCE_MM: return false
	var ends := PackedVector3Array([state.first, end.point])
	if absf((end.point - state.first).dot(state.n)) >= GEOMETRY_TOLERANCE_MM:
		var n := Vector3.ZERO
		var here := _strokes_at(state.first)
		if not here.is_empty(): n = draw_plane.through(ends + here + _strokes_at(end.point))
		if n == Vector3.ZERO: n = draw_plane.through(ends)
		if n == Vector3.ZERO: return false
		turn_shape(state, n, "to hold both ends")
	state.corner = {}
	state.fillet = PackedVector3Array()
	p.merge({"hit": true, "point": end.point, "snap": "endpoint", "normal": state.n}, true)
	return true


## Every point of the drawn lines that end at `at`.
func _strokes_at(at: Vector3) -> PackedVector3Array:
	var out := PackedVector3Array()
	for id in ctx.model.drawing_ids():
		if ctx.selection.is_hidden(id) or not ctx.selection.in_context(id): continue
		var line: PackedVector3Array = ctx.model.drawing(id).get("segments", PackedVector3Array())
		if line.size() >= 2 and minf(line[0].distance_to(at), line[-1].distance_to(at)) < GEOMETRY_TOLERANCE_MM: out.append_array(line)
	return out


func _start(screen: Vector2) -> void:
	var snapped := _idle_snap(screen)
	if snapped.get("blocked", false): return
	var p: Dictionary = snapped.p
	if not p.get("hit", false): return
	var profile: Dictionary = snapped.profile
	var on: String = snapped.on
	var source: PackedVector3Array = snapped.source
	var normal: Vector3 = p.normal
	_idle_same_as_last = false
	var tilted: bool = draw_plane.has_plane()
	if tilted: ctx.view.clear_preview()
	state = {"first": p.point, "second": p.point, "n": normal, "on": on, "first_snap": _point_snapped(p),
		"xdir": draw_plane.xdir if tilted else Vector3.ZERO, "clicked": p.get("clicked", on), "tilted": tilted, "touch": p.get("touch", {})}
	state["start"] = plane_of(state)
	if not centre and state.first_snap and profile.get("kind", "") != "circle":
		state.corners = _corners_at(source, p.point, normal, on, not profile.is_empty())
	stage = Stage.SECOND_POINT
	if not centre: press_started(screen)
	ctx.ui.refresh_measurements()


func _follow(screen: Vector2) -> void:
	var ray := ctx.pick.ray(screen)
	if stage == Stage.SECOND_POINT and not centre and _follow_axis(screen): return
	if stage == Stage.SECOND_POINT and state.get("lock_mode", "free") == "free": go_back(state)     # off the end that turned it
	var normal: Vector3 = state.n
	var den: float = ray.direction.dot(normal)
	if absf(den) < 1e-8: return
	var q: Vector3 = ray.origin + ray.direction * ((state.first - ray.origin).dot(normal) / den)
	if stage == Stage.SECOND_POINT:
		var p := _snap(q, screen)
		var joined: bool = state.get("lock_mode", "free") == "free" and _join_end(p, screen)
		if not centre:
			if not joined: p = _snap_corner(p, screen)
			axis_lock_guides(state.first, state)
		state.second = p.point
		state.second_snap = _point_snapped(p)
		ctx.view.marker(p)
		_preview_segment()
	elif centre:
		_follow_sweep(q, screen)
	else:
		state.height = (q - _chord_mid()).dot(_bulge_axis())
		var fillet: PackedVector3Array = state.fillet
		state.tangent = not fillet.is_empty() and _screen_distance(fillet[1], screen) < arc_tangent_px
		if state.tangent:
			state.height = (fillet[1] - _chord_mid()).dot(_bulge_axis())
			_preview(fillet[0], fillet[1], fillet[2], Palette.SNAP_TANGENT)
		else:
			_preview(state.first, _chord_mid() + _bulge_axis() * state.height, state.second)
	ctx.ui.refresh_measurements()


func _follow_axis(screen: Vector2) -> bool:
	"""Chord end along the locked axis; false when the chord is not axis-locked."""
	var dir := lock_dir(state, state.n)
	if dir == Vector3.ZERO: return false
	var dest = dir_dest(screen, state.first, dir, "")
	if dest == null: return true
	state.second = dest
	state.second_snap = false
	state.corner = {}
	state.fillet = PackedVector3Array()
	axis_lock_guides(state.first, state)
	ctx.view.marker({"hit": true, "point": dest, "snap": axis_lock_label(state)})
	_preview_segment()
	ctx.ui.refresh_measurements()
	return true


func _snap(q: Vector3, screen: Vector2) -> Dictionary:
	var n: Vector3 = state.n
	var p := ctx.pick.snap({"hit": true, "point": q, "normal": n, "body": state.on, "rect": ""}, screen)
	p.point -= n * (p.point - state.first).dot(n)
	return p


func _point_snapped(p: Dictionary) -> bool:
	return p.get("snap", "") in POINT_SNAPS


func _corners_at(source: PackedVector3Array, first: Vector3, normal: Vector3, on: String, is_profile: bool) -> Array:
	first = snap_to_face_plane(source, normal, first)
	var outline := _plane_outline(source, first, normal)
	var corners := []
	for edge in outline:
		if not _on_segment(first, edge[0], edge[1]): continue
		for i in 2:
			var vertex: Vector3 = edge[i]
			if first.distance_to(vertex) < GEOMETRY_TOLERANCE_MM: continue
			if not is_profile and not _is_board_vertex(vertex, normal, on): continue
			var from: Vector3 = edge[1 - i] - vertex
			for adjacent in outline:
				if adjacent == edge: continue
				var to: Vector3
				if vertex.distance_to(adjacent[0]) < GEOMETRY_TOLERANCE_MM:
					to = adjacent[1] - vertex
				elif vertex.distance_to(adjacent[1]) < GEOMETRY_TOLERANCE_MM:
					to = adjacent[0] - vertex
				else:
					continue
				var cosine := from.normalized().dot(to.normalized())
				if absf(cosine) >= 1.0 - 1e-6: continue
				corners.append({"vertex": vertex, "from": from, "to": to,
					"half_angle": acos(cosine) * 0.5})
	return corners


func _same_as_last_point(p: Dictionary, corners: Array, screen: Vector2) -> Vector3:
	var nearest := arc_tangent_px
	if p.get("snap", "") == "endpoint":
		nearest = minf(nearest, _screen_distance(p.point, screen))
	var best := Vector3(INF, INF, INF)
	for corner in corners:
		var setback: float = last_corner_radius / tan(corner.half_angle)
		var longest: float = minf(corner.from.length(), corner.to.length())
		if not is_finite(setback) or setback < GEOMETRY_TOLERANCE_MM or setback > longest + GEOMETRY_TOLERANCE_MM:
			continue
		var candidate: Vector3 = corner.vertex + corner.from.normalized() * minf(setback, longest)
		var distance := _screen_distance(candidate, screen)
		if distance >= nearest: continue
		nearest = distance
		best = candidate
	return best


static func _plane_outline(source: PackedVector3Array, point: Vector3, normal: Vector3) -> Array:
	# Keep the boundary of the coplanar triangles, omitting internal triangulation edges.
	point = snap_to_face_plane(source, normal, point)
	var boundary := {}
	for i in range(0, source.size(), 3):
		var a := source[i]
		var b := source[i + 1]
		var c := source[i + 2]
		if maxf(absf((a - point).dot(normal)), maxf(absf((b - point).dot(normal)),
			absf((c - point).dot(normal)))) >= GEOMETRY_TOLERANCE_MM: continue
		for edge in [[a, b], [b, c], [c, a]]:
			var key: Array = edge if edge[0] < edge[1] else [edge[1], edge[0]]
			if boundary.has(key): boundary.erase(key)
			else: boundary[key] = edge
	return boundary.values()


func _is_board_vertex(vertex: Vector3, normal: Vector3, on: String) -> bool:
	# A curved boundary also has display facets. Only native endpoints can be corners.
	var projection := ctx.pick.project(vertex)
	if projection.behind: return false
	var hit := ctx.pick.point(projection.screen, "", {"n": normal, "p": vertex})
	return hit.get("kind", "") == "endpoint" and hit.body == on \
		and vertex.distance_to(hit.point) < GEOMETRY_TOLERANCE_MM


static func _on_segment(point: Vector3, a: Vector3, b: Vector3) -> bool:
	return point.distance_to(Geometry3D.get_closest_point_to_segment(point, a, b)) < GEOMETRY_TOLERANCE_MM


func _screen_distance(point: Vector3, screen: Vector2) -> float:
	var projection := ctx.pick.project(point)
	return INF if projection.behind else screen.distance_to(projection.screen)


func _snap_corner(p: Dictionary, screen: Vector2) -> Dictionary:
	state.corner = {}
	state.fillet = PackedVector3Array()
	var nearest := arc_tangent_px
	if p.get("snap", "") == "endpoint":
		nearest = minf(nearest, _screen_distance(p.point, screen))
	var fallback_corner := {}
	for corner in state.get("corners", []):
		var vertex: Vector3 = corner.vertex
		if fallback_corner.is_empty() and vertex.distance_to(p.point) >= GEOMETRY_TOLERANCE_MM \
				and _on_segment(p.point, vertex, vertex + corner.to):
			fallback_corner = corner
		var fillet := _fillet(corner, vertex.distance_to(state.first))
		if fillet.is_empty(): continue
		var distance := _screen_distance(fillet[2], screen)
		if distance >= nearest: continue
		nearest = distance
		state.corner = corner
		state.fillet = fillet
	if not state.fillet.is_empty():
		p.point = state.fillet[2]
		p.snap = "on edge"
	else:
		state.corner = fallback_corner
	return p


static func _fillet(corner: Dictionary, setback: float) -> PackedVector3Array:
	var vertex: Vector3 = corner.vertex
	var from: Vector3 = corner.from
	var to: Vector3 = corner.to
	if not is_finite(setback) or setback < GEOMETRY_TOLERANCE_MM or setback > minf(from.length(), to.length()):
		return PackedVector3Array()
	var a := from.normalized()
	var b := to.normalized()
	var angle: float = corner.half_angle
	# Along the bisector, the arc midpoint is the circle centre minus its radius.
	var middle := setback * cos(angle) / (1.0 + sin(angle))
	return PackedVector3Array([vertex + a * setback, vertex + (a + b).normalized() * middle, vertex + b * setback])


func _place_second(typed_length := false) -> void:
	var delta: Vector3 = state.second - state.first
	if not delta.is_finite() or delta.length() < GEOMETRY_TOLERANCE_MM: return
	if not typed_length and not pointer_distance_ok(delta.length(), state.get("second_snap", false)): return
	press_reset()
	stage = Stage.SHAPE
	state.height = 0.0
	state.tangent = false
	state.sweep = 0.0
	state.last_direction = delta.normalized()
	_preview_segment()
	ctx.view.hide_marker()
	ctx.view.clear_guides()
	ctx.ui.refresh_measurements()


func _follow_sweep(q: Vector3, screen: Vector2) -> void:
	var radial: Vector3 = state.second - state.first
	var cursor: Vector3 = q - state.first
	if cursor.length() < GEOMETRY_TOLERANCE_MM: return
	var p := _snap(q, screen)
	var snapped: Vector3 = p.point - state.first
	state.end_snap = _point_snapped(p) and absf(snapped.length() - radial.length()) < GEOMETRY_TOLERANCE_MM
	var direction := (snapped if state.end_snap else cursor).normalized()
	if state.end_snap: ctx.view.marker(p)
	else: ctx.view.hide_marker()
	var n: Vector3 = state.n
	var last: Vector3 = state.last_direction
	state.sweep += atan2(n.dot(last.cross(direction)), last.dot(direction))
	state.last_direction = direction
	if absf(state.sweep) < TAU:
		_preview(state.second, state.first + radial.rotated(n, state.sweep * 0.5), state.first + radial.rotated(n, state.sweep))
	else:
		ctx.view.clear_preview()


func shape_typed(txt: String) -> void:
	if not busy(): return
	if _sweeping():
		if txt.is_valid_float(): _commit_sweep(deg_to_rad(float(txt)))
		return
	if stage == Stage.SECOND_POINT:
		var delta: Vector3 = state.second - state.first
		var length := float(txt)
		if not size_ok(length, "An arc needs a width") or delta.length() < GEOMETRY_TOLERANCE_MM: return
		state.second = state.first + delta.normalized() * length
		state.second_snap = false
		state.corner = {}
		state.fillet = PackedVector3Array()
		_place_second(true)
		return
	var magnitude := absf(float(txt.trim_suffix("r")))
	if txt.ends_with("r"):
		var corner: Dictionary = state.get("corner", {})
		if not corner.is_empty():
			var setback: float = magnitude / tan(corner.half_angle)
			var longest: float = minf(corner.from.length(), corner.to.length())
			if is_finite(setback) and setback > longest + GEOMETRY_TOLERANCE_MM:
				ctx.ui.show_status("Radius must be at most %s for this corner"
					% ctx.ui.format_length(longest * tan(corner.half_angle), true))
				return
			# Float noise can put the largest radius itself a hair past the edge's end.
			_commit_fillet(_fillet(corner, minf(setback, longest)))
			return
		var half: float = state.first.distance_to(state.second) * 0.5
		if magnitude < half:
			ctx.ui.show_status("Radius must be at least half the chord")
			return
		# The rationalized sagitta avoids subtracting two nearly equal distances.
		magnitude = half * (half / magnitude) / (1.0 + sqrt(1.0 - (half / magnitude) ** 2))
	_commit_bulge(-magnitude if state.height < 0.0 else magnitude)


func _chord_mid() -> Vector3:
	return state.first + (state.second - state.first) * 0.5


func _bulge_axis() -> Vector3:
	return state.n.cross(state.second - state.first).normalized()


func _preview_segment() -> void:
	ctx.view.preview(PackedVector3Array(), "profile", PackedVector3Array([state.first, state.second]), Palette.DRAWING_LINE)


func _preview(a: Vector3, mid: Vector3, b: Vector3, color := Color(-1, 0, 0)) -> void:
	if color.r < 0.0: color = Palette.DRAWING_LINE
	var points := Profiles.arc_points(a, mid, b)
	ctx.view.preview(PackedVector3Array(), "profile", Profiles.polyline_segments(points), color)


func _commit_fillet(points: PackedVector3Array) -> void:
	if points.is_empty(): return
	var corner: Dictionary = state.get("corner", {})
	var radius := points[0].distance_to(corner.vertex) * tan(corner.half_angle) if not corner.is_empty() else 0.0
	if _commit(points[0], points[1], points[2], true, true, true) and radius > 0.0:
		last_corner_radius = radius


func _commit_bulge(height: float) -> void:
	if not is_finite(height) or absf(height) < GEOMETRY_TOLERANCE_MM: return
	_commit(state.first, _chord_mid() + _bulge_axis() * height, state.second, state.first_snap, state.get("second_snap", false))


func _commit_sweep(sweep: float, end_snap := false) -> void:
	if not is_finite(sweep) or absf(sweep) >= TAU: return
	var radial: Vector3 = state.second - state.first
	var centre_point: Vector3 = state.first
	var n: Vector3 = state.n
	_commit(state.second, centre_point + radial.rotated(n, sweep * 0.5),
		centre_point + radial.rotated(n, sweep), state.get("second_snap", false), end_snap)


func _commit(a: Vector3, mid: Vector3, b: Vector3, snap_start: bool, snap_end: bool, tangent := false) -> bool:
	var chord := b - a
	if not (a.is_finite() and mid.is_finite() and b.is_finite()): return false
	var minimum := minf(chord.length(), minf(a.distance_to(mid), b.distance_to(mid)))
	if minimum < GEOMETRY_TOLERANCE_MM: return false
	if absf((mid - a).cross(chord.normalized()).dot(state.n)) < GEOMETRY_TOLERANCE_MM: return false
	# Rounding the midpoint to 0.001 mm changes the radius and the tangent directions.
	var exact := tangent or Geo.dir3(state.n) != Geo.arr3(state.n)
	stand_on(state, board_for(state, a, stroke_samples(Profiles.arc_points(a, mid, b))))
	var coordinates := func(p: Vector3) -> Array: return [p.x, p.y, p.z] if exact else Geo.arr3(p)
	var plane := Geo.on_touch(Geo.plane_ref(a, state.n, state.on, state.xdir, not exact), state.get("touch", {}))
	var op := {"type": "arc", "plane": plane, "mid": coordinates.call(mid),
		"end": coordinates.call(b), "snap_start": snap_start, "snap_end": snap_end}
	ctx.ui.clear_rejection()
	ctx.document.append(op, Profiles.arc_prediction(op))
	reset()
	ctx.view.hide_marker()
	ctx.ui.refresh_tip(ctx.pick.cursor())
	ctx.ui.refresh_measurements()
	if not centre: _update_corner_guides_at(ctx.pick.cursor())
	return true


func _update_corner_guides_at(screen: Vector2) -> void:
	if centre:
		ctx.view.clear_dashed()
		return
	var p := ctx.pick.hit(screen)
	if not p.get("hit", false):
		ctx.view.clear_dashed()
		return
	var profile := ctx.model.profile(p.rect) if p.rect != "" else {}
	var on: String = profile.get("on", p.body)
	if ctx.selection.edit_blocked(on):
		ctx.view.clear_dashed()
		return
	var source: PackedVector3Array = profile.tris if not profile.is_empty() else ctx.model.triangles(on)
	_update_corner_guides({"p": p, "source": source, "profile": profile, "on": on})


func _update_corner_guides(snapped: Dictionary) -> void:
	if centre or snapped.get("blocked", false):
		ctx.view.clear_dashed()
		return
	var p: Dictionary = snapped.get("p", {})
	var profile: Dictionary = snapped.get("profile", {})
	var source: PackedVector3Array = snapped.get("source", PackedVector3Array())
	if not p.get("hit", false) or profile.get("kind", "") == "circle" or source.is_empty():
		ctx.view.clear_dashed()
		return
	var segs := _corner_arc_guides(source, p.point, p.normal, snapped.get("on", ""))
	if segs.is_empty(): ctx.view.clear_dashed()
	else: ctx.view.dashed(segs, Palette.ARC_GUIDE)


func _corner_arc_guides(source: PackedVector3Array, point: Vector3, normal: Vector3, on: String) -> PackedVector3Array:
	point = snap_to_face_plane(source, normal, point)
	var arcs := []
	for line in ctx.model.lines_on(on, normal, point):
		if line.has("mid"): arcs.append(line)
	if arcs.is_empty(): return PackedVector3Array()
	var outline := _plane_outline(source, point, normal)
	if outline.size() < 2: return PackedVector3Array()
	var segs := PackedVector3Array()
	for arc in arcs:
		var corner := _matched_corner(arc, outline)
		if corner.is_empty(): continue
		for pair in [[arc.a, corner.u, corner.w], [arc.b, corner.w, corner.u]]:
			var pt: Vector3 = pair[0]
			var edge_dir: Vector3 = pair[1]
			var other_dir: Vector3 = pair[2]
			var dir := normal.cross(edge_dir).normalized()
			if dir.dot(other_dir) < 0.0: dir = -dir
			var hit := _ray_outline_hit(pt, dir, normal, outline)
			if not hit.is_finite(): continue
			var sample := pt.lerp(hit, minf(0.5, 1.0 / maxf(pt.distance_to(hit), 1.0)))
			if _point_in_face(sample, source, point, normal):
				segs.append(pt)
				segs.append(hit)
	return segs


static func _matched_corner(arc: Dictionary, outline: Array) -> Dictionary:
	var a: Vector3 = arc.a
	var b: Vector3 = arc.b
	var mid: Vector3 = arc.mid
	for ea in outline:
		if not _on_segment(a, ea[0], ea[1]): continue
		for eb in outline:
			if eb == ea or not _on_segment(b, eb[0], eb[1]): continue
			var shared := _shared_corner(ea, eb)
			if shared.is_empty(): continue
			var vertex: Vector3 = shared.vertex
			var da := a.distance_to(vertex)
			var db := b.distance_to(vertex)
			if da < GEOMETRY_TOLERANCE_MM or db < GEOMETRY_TOLERANCE_MM: continue
			if absf(da - db) >= GEOMETRY_TOLERANCE_MM: continue
			var u: Vector3 = shared.u
			var w: Vector3 = shared.w
			var cosine := clampf(u.dot(w), -1.0, 1.0)
			if absf(cosine) >= 1.0 - 1e-6: continue
			var half_angle := acos(cosine) * 0.5
			var setback := (da + db) * 0.5
			var expected_mid := vertex + (u + w).normalized() * (setback * cos(half_angle) / (1.0 + sin(half_angle)))
			if mid.distance_to(expected_mid) < GEOMETRY_TOLERANCE_MM:
				return {"u": u, "w": w}
	return {}


static func _shared_corner(ea: Array, eb: Array) -> Dictionary:
	for ia in 2:
		for ib in 2:
			if ea[ia].distance_to(eb[ib]) < GEOMETRY_TOLERANCE_MM:
				return {"vertex": ea[ia], "u": (ea[1 - ia] - ea[ia]).normalized(),
					"w": (eb[1 - ib] - eb[ib]).normalized()}
	return {}


static func _ray_outline_hit(origin: Vector3, dir: Vector3, normal: Vector3, outline: Array) -> Vector3:
	var side := normal.cross(dir).normalized()
	var best_t := INF
	var best_hit := Vector3(INF, INF, INF)
	for edge in outline:
		var p0: Vector3 = edge[0]
		var p1: Vector3 = edge[1]
		var y0 := (p0 - origin).dot(side)
		var y1 := (p1 - origin).dot(side)
		if y0 * y1 > 1e-12: continue
		var dy := y1 - y0
		if absf(dy) < 1e-9: continue
		var s := -y0 / dy
		if s < -1e-6 or s > 1.0 + 1e-6: continue
		var t := (p0 - origin).dot(dir) + s * (p1 - p0).dot(dir)
		if t > GEOMETRY_TOLERANCE_MM and t < best_t:
			best_t = t
			best_hit = p0.lerp(p1, clampf(s, 0.0, 1.0))
	return best_hit


static func _point_in_face(pt: Vector3, source: PackedVector3Array, point: Vector3, normal: Vector3) -> bool:
	point = snap_to_face_plane(source, normal, point)
	for i in range(0, source.size(), 3):
		var a := source[i]
		var b := source[i + 1]
		var c := source[i + 2]
		if maxf(absf((a - point).dot(normal)), maxf(absf((b - point).dot(normal)),
			absf((c - point).dot(normal)))) >= GEOMETRY_TOLERANCE_MM: continue
		var n := (b - a).cross(c - a).normalized()
		if ((b - a).cross(pt - a)).dot(n) >= -1e-6 and ((c - b).cross(pt - b)).dot(n) >= -1e-6 \
				and ((a - c).cross(pt - c)).dot(n) >= -1e-6:
			return true
	return false

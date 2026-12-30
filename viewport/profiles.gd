extends RefCounted
## Drawn profiles (rectangles, circles, polygons, lines and arcs), `pres.profiles`: owns `rects` and `loose_lines`, their drafts, loop fills, and op cleanup.
##
## Entry points: register_line, lines_on, drawn_region, register_rect, circle_geometry, polygon_geometry,
## rebuild_rect_drafts, apply_drawing_edits, reset_drawing_edits, forget_op, drop_confirmed_drafts.

const Palette := preload("res://palette.gd")
const Regions := preload("res://regions.gd")
const Geo := preload("res://tool_geometry.gd")
const RevolveShape := preload("res://revolve_shape.gd")
# A viewport approximation only. The op contains the radius; FreeCAD keeps an exact sketch circle.
const CIRCLE_SEGMENTS := 64
const ARC_SAG_MM := 0.02
const MAX_ARC_SEGMENTS := 512

var pres                            # presenter.gd
var rects := {}                     # profile id (rectangle, circle or polygon) -> {"tris","n","on","pts"}
var _drawing_edits := {}
var _move_owners := {}              # drawing move history key -> predicted or confirmed owner
var _has_pending_divided := false   # a divided profile was just pulled and waits for a non-area-pull action (H897)
var outward_loops := []             # pickable fills beyond the face used to start a drawing
var loose_lines := {}               # line id -> {a, b, n, on}; rebuilt from journal
var _profile_from_op := {"rect": rect_profile, "circle": circle_profile, "polygon": polygon_profile}
var _stroke_from_op := {"line": line_prediction, "arc": arc_prediction, "curve": curve_prediction}


func _init(p) -> void:
	pres = p


static func arc_points(a: Vector3, mid: Vector3, b: Vector3) -> PackedVector3Array:
	"""Tessellate an exact arc whose mid point is halfway along the sweep."""
	var half := a.distance_to(b) * 0.5
	if half <= 0.0: return PackedVector3Array()
	var along := (b - a).normalized()
	var chord_mid := a + (b - a) * 0.5
	var sag := mid - chord_mid
	sag -= along * sag.dot(along)
	var height := sag.length()
	if height <= 0.0: return PackedVector3Array()
	var side := sag / height
	var half_sweep := 2.0 * atan2(height, half)
	var radius := (half * half + height * height) / (2.0 * height)
	# A long shallow arc can look like a corner even with small angles. For half-angle t per chord,
	# the gap at its middle is radius * (1 - cos(t)) <= radius * t² / 2.
	var by_gap := half_sweep * sqrt(radius / (2.0 * ARC_SAG_MM))
	var by_angle := CIRCLE_SEGMENTS * half_sweep / PI
	var count := ceili(clampf(maxf(by_angle, by_gap), 2.0, MAX_ARC_SEGMENTS))
	var points := PackedVector3Array([a])
	for i in range(1, count):
		var angle := (2.0 * float(i) / count - 1.0) * half_sweep
		# cos(angle) - cos(half_sweep), factored to retain precision on shallow arcs.
		var rise := 2.0 * radius * sin((half_sweep + angle) * 0.5) * sin((half_sweep - angle) * 0.5)
		points.append(chord_mid + along * (radius * sin(angle)) + side * rise)
	points.append(b)
	return points


static func polyline_segments(points: PackedVector3Array) -> PackedVector3Array:
	var segments := PackedVector3Array()
	for i in range(1, points.size()):
		segments.append(points[i - 1])
		segments.append(points[i])
	return segments


static func bspline_points(poles: PackedVector3Array, per_span := 16) -> PackedVector3Array:
	"""The clamped B-spline through the first and last of `poles` (uniform knots), tessellated: cubic, or quadratic from
	three. The same curve as worker/curve.py (H363, P21 test)."""
	var n := poles.size()
	if n < 3: return PackedVector3Array()
	var degree := mini(3, n - 1)
	var spans := n - degree
	var knots := PackedFloat64Array()
	for _i in degree + 1: knots.append(0.0)
	for i in range(1, spans): knots.append(float(i) / spans)
	for _i in degree + 1: knots.append(1.0)
	var points := PackedVector3Array()
	var count := spans * per_span
	for step in count + 1:
		var u := float(step) / count
		var k := degree
		while k < n - 1 and u >= knots[k + 1]: k += 1
		var d: Array[Vector3] = []
		for j in degree + 1: d.append(poles[j + k - degree])
		for r in range(1, degree + 1):
			for j in range(degree, r - 1, -1):
				var lo := knots[j + k - degree]
				var alpha := (u - lo) / (knots[j + 1 + k - r] - lo)
				d[j] = d[j - 1].lerp(d[j], alpha)
		points.append(d[degree])
	return points


static func periodic_bspline_points(poles: PackedVector3Array, per_span := 16) -> PackedVector3Array:
	"""The closed cubic B-spline pulled by `poles` (uniform knots, periodic), tessellated and ending where it began: the
	same curve as worker/curve.py `periodic_bspline` (H807, P21 test)."""
	var n := poles.size()
	if n < 3: return PackedVector3Array()
	var points := PackedVector3Array()
	for i in n:
		var a := poles[i]
		var b := poles[(i + 1) % n]
		var c := poles[(i + 2) % n]
		var d := poles[(i + 3) % n]
		for step in per_span:
			var t := float(step) / per_span
			var t2 := t * t
			var t3 := t2 * t
			points.append((a * ((1.0 - t) * (1.0 - t) * (1.0 - t)) + b * (3.0 * t3 - 6.0 * t2 + 4.0)
				+ c * (-3.0 * t3 + 3.0 * t2 + 3.0 * t + 1.0) + d * t3) / 6.0)
	points.append(points[0])
	return points


## The tessellated curve of a curve op or draft: closed ones are periodic and smooth, open ones clamped.
static func curve_points(poles: PackedVector3Array, closed: bool, per_span := 16) -> PackedVector3Array:
	return periodic_bspline_points(poles, per_span) if closed else bspline_points(poles, per_span)


static func _point(coords: Array) -> Vector3:
	return Vector3(coords[0], coords[1], coords[2])


static func _stroke_start(plane: Dictionary) -> Vector3:
	var src: Dictionary = plane.get("on", plane)
	return _point(src["point" if plane.has("on") else "origin"])


static func _stroke(op: Dictionary, end: Vector3) -> Dictionary:
	var plane: Dictionary = op.plane.get("on", op.plane)
	return {"a": _stroke_start(op.plane),
		"b": end, "n": _point(plane.normal), "on": plane.get("body", ""),
		"snap_start": op.get("snap_start", false), "snap_end": op.get("snap_end", false)}


static func line_prediction(op: Dictionary) -> Dictionary:
	var prediction := {"stroke": _stroke(op, _point(op.end))}
	if op.has("outline"): prediction["profile"] = _outline_profile(op)
	return prediction


static func arc_prediction(op: Dictionary) -> Dictionary:
	var stroke := _stroke(op, _point(op.end))
	stroke["mid"] = _point(op.mid)
	stroke["pts"] = arc_points(stroke.a, stroke.mid, stroke.b)
	return {"stroke": stroke}


static func curve_prediction(op: Dictionary) -> Dictionary:
	var poles := PackedVector3Array()
	for p in op.poles: poles.append(_point(p))
	var closed: bool = op.get("closed", false)
	var pts := curve_points(poles, closed)
	var stroke := _stroke(op, pts[-1] if closed else poles[-1])
	if closed: stroke["a"] = pts[0]
	stroke["poles"] = poles
	stroke["pts"] = pts
	return {"stroke": stroke}


static func _stroke_segments(stroke: Dictionary) -> PackedVector3Array:
	if stroke.has("pts"): return polyline_segments(stroke.pts)
	return PackedVector3Array([stroke.a, stroke.b])


func register_line(op: Dictionary, refresh := true) -> void:
	# Drawings read from the journal and drawings whose geometry has changed.
	var make_prediction: Callable = _stroke_from_op[op.type]
	draw_stroke(op, make_prediction.call(op), refresh)


func draw_stroke(op: Dictionary, prediction: Dictionary, refresh := true) -> void:
	var id: String = op.id
	var stroke: Dictionary = prediction.stroke
	loose_lines[id] = stroke
	var key := "line:" + id
	var node: MeshInstance3D = pres.lines(_stroke_segments(stroke), Palette.DRAWING_LINE)
	pres.draft_layer.set_draft(key, node)
	if refresh:
		var profile: Dictionary = prediction.get("profile", {})
		if not profile.is_empty(): draw_profile(op, profile)
		_refresh_loop_drafts()


func drawing_ids() -> Array:
	return rects.keys() + loose_lines.keys().filter(func(id): return not rects.has(id))


func drawing_owner(id: String) -> Variant:
	if loose_lines.has(id): return loose_lines[id].on
	if rects.has(id) and pres.draft_layer.drafts.has(id): return rects[id].on
	return null


func drawing(id: String) -> Dictionary:
	if loose_lines.has(id):
		var line: Dictionary = loose_lines[id]
		var segments := _stroke_segments(line)
		return {"on": line.on, "normal": line.n, "segments": segments, "tris": PackedVector3Array()}
	if rects.has(id) and pres.draft_layer.drafts.has(id):
		var profile: Dictionary = rects[id]
		return {"on": profile.on, "normal": profile.n, "segments": PackedVector3Array(), "tris": profile.tris}
	return {}


func outline(id: String) -> PackedVector3Array:
	"""A shown drawing's lines, as pairs of ends; empty when it isn't shown."""
	if loose_lines.has(id): return _stroke_segments(loose_lines[id])
	if not rects.has(id) or not pres.draft_layer.drafts.has(id): return PackedVector3Array()
	return pres.rect_perimeter(rects[id].pts)


func sides_of(id: String) -> PackedVector3Array:
	"""The straight sides of a drawn rectangle or polygon, as pairs of ends; empty for anything else."""
	return outline(id) if not loose_lines.has(id) and rects.get(id, {}).get("kind", "") in ["rect", "polygon"] else PackedVector3Array()


func sides_without(id: String, gone: Array) -> Array:
	"""The sides of a rectangle or polygon but for those in `gone` ({a, b}), each as a line action {op, prediction} (H884)."""
	var out := []
	var sides := sides_of(id)
	var keys := gone.map(func(e): return Geo.edge_key(e.a, e.b))
	for i in range(0, sides.size(), 2):
		if keys.has(Geo.edge_key(sides[i], sides[i + 1])): continue
		var b := sides[i + 1]
		var op := {"type": "line", "plane": Geo.plane_ref(sides[i], rects[id].n, rects[id].on),
			"end": Geo.point3(b), "snap_start": true, "snap_end": true}
		out.append({"op": op, "prediction": line_prediction(op)})
	return out


func touching(id: String) -> Array:
	"""The drawing `id` is part of: every line, arc and outline that touches it or one another, in one plane, on one
	board (revolve_shape.gd `drawings`, as Revolve takes them)."""
	var strokes := []
	for other in loose_lines.keys() + rects.keys().filter(func(r): return not loose_lines.has(r)):
		if pres.sel.is_hidden(other): continue
		var s := RevolveShape.stroke(other, drawing(other), rects.get(other, {}))
		if not s.is_empty(): strokes.append(s)
	for d in RevolveShape.drawings(strokes):
		if d.ids.has(id): return d.ids
	return [id]


func _canonical_normal(n: Vector3) -> Vector3:
	var u := n.normalized()
	if absf(u.x) > 1e-5: return -u if u.x < 0.0 else u
	if absf(u.y) > 1e-5: return -u if u.y < 0.0 else u
	return -u if u.z < 0.0 else u


func _point_in_line_draft(pt: Vector3, normal: Vector3, owner: String) -> bool:
	var basis := Geo.plane_basis(normal)
	for rid in rects:
		if not pres.draft_layer.drafts.has(rid): continue
		var r: Dictionary = rects[rid]
		if r.get("kind", "") != "line" or r.get("on", "") != owner: continue
		if absf(r.n.normalized().dot(normal)) < 0.9999: continue
		var tris: PackedVector3Array = r.tris
		if tris.size() < 3 or absf((pt - tris[0]).dot(normal)) > Regions.EPS: continue
		var origin := tris[0]
		var p2 := Vector2((pt - origin).dot(basis[0]), (pt - origin).dot(basis[1]))
		for i in range(0, tris.size(), 3):
			var a2 := Vector2((tris[i] - origin).dot(basis[0]), (tris[i] - origin).dot(basis[1]))
			var b2 := Vector2((tris[i + 1] - origin).dot(basis[0]), (tris[i + 1] - origin).dot(basis[1]))
			var c2 := Vector2((tris[i + 2] - origin).dot(basis[0]), (tris[i + 2] - origin).dot(basis[1]))
			if Regions._in_tri(p2, a2, b2, c2): return true
	return false


func region_pushed(op: Dictionary) -> void:
	"""A push/pull took a shape (or a later action closed a divided shape's pull run): retire lines and refresh fills (H510, T573, H897)."""
	var t: String = op.get("type", "")
	if t in ["push_pull", "new_board", "loft", "sweep", "revolve"] or (_has_pending_divided and t not in ["guide", "delete_guides"]):
		apply_drawing_edits(pres.document.ops, pres.document.consumed_rects())
		if op.get("target", {}).has("region"): _refresh_loop_drafts()


func _refresh_loop_drafts() -> void:
	"""Fill closed loops without a face or a line profile beneath them."""
	outward_loops.clear()
	drop_draft("line:loops")
	var groups := []
	for id in loose_lines:
		var line: Dictionary = loose_lines[id]
		var n: Vector3 = _canonical_normal(line.n) if line.on == "" else line.n
		var d: float = line.a.dot(n)
		var placed := false
		for g in groups:
			if g.on == line.on and g.n.dot(n) > 0.9999 and absf(g.d - d) <= Regions.EPS:
				g.lines.append(line)
				placed = true
				break
		if not placed:
			groups.append({"on": line.on, "n": n, "d": d, "lines": [line]})
	var all_tris := PackedVector3Array()
	for g in groups:
		if g.lines.size() < 2: continue
		for face in Regions.all_faces(g.lines, g.n):
			var tris: PackedVector3Array = face.tris
			if tris.size() < 3: continue
			var sample: Vector3 = (tris[0] + tris[1] + tris[2]) / 3.0
			if _point_in_line_draft(sample, g.n, g.on): continue
			if _in_pulled_region(sample): continue
			if g.on != "":
				var body: PackedVector3Array = pres.body_tris.get(g.on, PackedVector3Array())
				if not outside_face(body, g.n, face): continue
				outward_loops.append({"body": g.on, "normal": g.n, "tris": tris})
			all_tris.append_array(tris)
	if all_tris.is_empty(): return
	var mi := MeshInstance3D.new()
	mi.mesh = pres.tri_mesh(all_tris, pres.profile_material)
	pres.draft_layer.set_draft("line:loops", mi)


static func _ring_points(raw) -> PackedVector3Array:
	if raw is PackedVector3Array: return raw
	var out := PackedVector3Array()
	for q in raw: out.append(Vector3(q[0], q[1], q[2]))
	return out


static func _point_in_shape(p: Vector3, normal: Vector3, outline: PackedVector3Array, holes: Array) -> bool:
	if outline.size() < 3: return false
	var first := outline[0]
	if absf((p - first).dot(normal)) > 0.5: return false
	var basis := Geo.plane_basis(normal)
	var flat := func(q: Vector3) -> Vector2: return Vector2((q - first).dot(basis[0]), (q - first).dot(basis[1]))
	var ring := PackedVector2Array()
	for q in outline: ring.append(flat.call(q))
	var at: Vector2 = flat.call(p)
	if not Geometry2D.is_point_in_polygon(at, ring): return false
	for hole in holes:
		var hole_ring := PackedVector2Array()
		for q in hole: hole_ring.append(flat.call(q))
		if Geometry2D.is_point_in_polygon(at, hole_ring): return false
	return true


func _in_pulled_region(sample: Vector3) -> bool:
	"""A cell a push/pull took (region or line-profile outline) is used up, as a pulled rectangle is (H510, T573):
	its fill isn't drawn again. `sample` is a point of the cell, in model mm like the op's outline."""
	var sources := {}
	for op in pres.document.ops:
		if op.get("type", "") == "line" and op.has("outline"):
			sources[op.id] = op
		if op.get("type", "") not in ["push_pull", "new_board"]: continue
		var target: Dictionary = op.get("target", {})
		if target.has("region"):
			var region: Dictionary = target.region
			var outline := _ring_points(region.get("outline", []))
			if outline.size() < 3 or not region.has("normal"): continue
			var normal := _point(region.normal).normalized()
			var holes: Array = region.get("holes", []).map(_ring_points)
			if _point_in_shape(sample, normal, outline, holes): return true
		elif target.has("rect") and sources.has(target.rect):
			var src: Dictionary = sources[target.rect]
			var outline := _ring_points(src.outline)
			if _point_in_shape(sample, _op_normal(src), outline, []): return true
	return false


func lines_on(body: String, normal: Vector3, point: Vector3) -> Array:
	"""Snapshot of drawings belonging to this body and plane; no cache escapes."""
	var result := []
	for id in loose_lines:
		var line: Dictionary = loose_lines[id]
		# Free lines (on == "") coplanar with a board face still split that face when their ends meet its edges (H930).
		if line.on != body and not (body != "" and line.on == ""): continue
		var points: PackedVector3Array = line.get("pts", PackedVector3Array([line.a, line.b]))
		var coplanar := not points.is_empty()
		for p in points:
			if absf((p - point).dot(normal)) > Regions.EPS:
				coplanar = false
				break
		if not coplanar: continue
		var copy := line.duplicate(true); copy["id"] = id
		result.append(copy)
	if body != "":
		for id in rects:
			if not pres.draft_layer.drafts.has(id): continue
			var r: Dictionary = rects[id]
			if r.on != body or r.get("kind", "") not in ["rect", "circle", "polygon"]: continue
			var pts: PackedVector3Array = r.get("pts", PackedVector3Array())
			if pts.size() < 3: continue
			var coplanar := true
			for p in pts:
				if absf((p - point).dot(normal)) > Regions.EPS:
					coplanar = false
					break
			if not coplanar: continue
			var closed := PackedVector3Array(pts)
			closed.append(pts[0])
			result.append({"a": pts[0], "b": pts[0], "n": r.n, "on": r.on, "pts": closed, "id": id, "kind": r.kind})
	return result


func drawn_region(source: PackedVector3Array, body: String, normal: Vector3, point: Vector3) -> Dictionary:
	var lines := lines_on(body, normal, point)
	if lines.is_empty(): return {}
	var result := Regions.find(source, lines, normal, point)
	if not result.is_empty() and not source.is_empty():
		var area := 0.0
		for i in range(0, source.size(), 3): area += (source[i + 1] - source[i]).cross(source[i + 2] - source[i]).length() * 0.5
		# An unrelated/dangling line does not replace an exact circle or a stock resize with mesh facets.
		if absf(result.area - area) <= maxf(0.001, area * 1e-6): return {}
	if not result.is_empty(): result["lines"] = lines.map(func(line): return line.id)
	return result


func apply_palette() -> void:
	"""Recolour already-drawn profile outlines and loose lines in place without rebuilding meshes (H728)."""
	for id in loose_lines:
		var node: Variant = pres.draft_layer.drafts.get("line:" + id)
		if node is MeshInstance3D and is_instance_valid(node) and node.mesh != null:
			var mat := (node as MeshInstance3D).mesh.surface_get_material(0)
			if mat is ShaderMaterial:
				mat.set_shader_parameter("color", Palette.DRAWING_LINE)
	for id in rects:
		var node: Variant = pres.draft_layer.drafts.get(id)
		if node == null or not is_instance_valid(node): continue
		for child in node.get_children():
			if child is MeshInstance3D and (child as MeshInstance3D).mesh != null:
				var mat: Material = (child as MeshInstance3D).mesh.surface_get_material(0)
				if mat is ShaderMaterial:
					mat.set_shader_parameter("color", Palette.DRAWING_LINE)


func register_rect(op: Dictionary) -> void:
	# Journal drawings still need geometry after reopen, reload, and drawing edits.
	var make_profile: Callable = _profile_from_op[op.type]
	var profile: Dictionary = make_profile.call(op)
	if not profile.is_empty(): draw_profile(op, profile)


func draw_profile(op: Dictionary, profile: Dictionary) -> void:
	var id: String = op.id
	rects[id] = {"tris": profile.tris, "n": profile.n, "on": profile.on, "pts": profile.pts, "kind": op.type}
	var mi := MeshInstance3D.new()
	mi.mesh = pres.tri_mesh(profile.tris, pres.profile_material)
	mi.add_child(pres.lines(profile.lines, Palette.DRAWING_LINE))
	pres.draft_layer.set_draft(id, mi)
	pres.add_collision(mi, "rect_id", id)


static func _profile_plane(op: Dictionary) -> Dictionary:
	var plane: Dictionary = op.plane
	var src: Dictionary = plane.get("on", plane)
	var origin: Array = src["point" if plane.has("on") else "origin"]
	var n := Vector3(src.normal[0], src.normal[1], src.normal[2])
	var basis := Geo.plane_basis(n)
	if plane.has("xdir"): basis = _with_plane_x(n, basis, plane.xdir)
	return {"origin": Vector3(origin[0], origin[1], origin[2]), "n": n,
		"basis": basis, "on": src.get("body", "") if plane.has("on") else ""}


static func _with_plane_x(n: Vector3, basis: Array, direction: Array) -> Array:
	var x := Vector3(direction[0], direction[1], direction[2])
	x = (x - n * x.dot(n)).normalized()
	return [x, n.cross(x).normalized()] if x.length() > 0.5 else basis


static func _profile_point(plane: Dictionary, uv: Array) -> Vector3:
	return plane.origin + plane.basis[0] * float(uv[0]) + plane.basis[1] * float(uv[1])


static func rect_profile(op: Dictionary) -> Dictionary:
	var plane := _profile_plane(op)
	if op.get("x") != null: plane.basis = _with_plane_x(plane.n, plane.basis, op.x)
	var origin := _profile_point(plane, op.get("corner", [0, 0]))
	var pts := Geo.rect_points(origin, plane.basis[0], plane.basis[1], op.size[0], op.size[1])
	var tris := PackedVector3Array([pts[0], pts[1], pts[2], pts[0], pts[2], pts[3]])
	var lines := PackedVector3Array([pts[0], pts[1], pts[1], pts[2], pts[2], pts[3], pts[3], pts[0]])
	return {"pts": pts, "tris": tris, "lines": lines, "n": plane.n, "on": plane.on}


static func circle_profile(op: Dictionary) -> Dictionary:
	var plane := _profile_plane(op)
	var center := _profile_point(plane, op.get("center", [0, 0]))
	return circle_geometry(center, plane.n, op.radius).merged({"n": plane.n, "on": plane.on})


static func polygon_profile(op: Dictionary) -> Dictionary:
	var plane := _profile_plane(op)
	var center := _profile_point(plane, op.get("center", [0, 0]))
	var x: Array = op.get("x", [0, 0, 0])
	var shape := polygon_geometry(center, plane.n, op.radius, int(op.sides), Vector3(x[0], x[1], x[2]))
	return shape.merged({"n": plane.n, "on": plane.on})


static func _outline_profile(op: Dictionary) -> Dictionary:
	var plane := _profile_plane(op)
	var pts := PackedVector3Array()
	var poly := PackedVector2Array()
	for p in op.outline:
		var point := Vector3(p[0], p[1], p[2])
		pts.append(point)
		poly.append(Vector2(point.dot(plane.basis[0]), point.dot(plane.basis[1])))
	var indices := Geometry2D.triangulate_polygon(poly)
	if indices.is_empty(): return {}
	var tris := PackedVector3Array()
	var lines := PackedVector3Array()
	for i in indices: tris.append(pts[i])
	for i in pts.size(): lines.append_array([pts[i], pts[(i + 1) % pts.size()]])
	return {"pts": pts, "tris": tris, "lines": lines, "n": plane.n, "on": plane.on}


static func circle_geometry(center: Vector3, normal: Vector3, radius: float) -> Dictionary:
	return polygon_geometry(center, normal, radius, CIRCLE_SEGMENTS)


# A regular polygon, its first corner `radius` toward `toward` (zero: the plane's own x), as worker/polygon.py.
static func polygon_geometry(center: Vector3, normal: Vector3, radius: float, sides: int, toward := Vector3.ZERO) -> Dictionary:
	var basis: Array = Geo.plane_basis(normal)   # pure: works with no Main (T88 step 3)
	var x: Vector3 = toward - normal * (toward.dot(normal) / normal.length_squared())
	if x.length() > 1e-6: basis = [x.normalized(), normal.cross(x).normalized()]
	var pts := PackedVector3Array()
	var tris := PackedVector3Array()
	var lines := PackedVector3Array()
	for i in sides:
		var angle := 2.0 * PI * i / sides
		pts.append(center + radius * (basis[0] * cos(angle) + basis[1] * sin(angle)))
	for i in sides:
		var a := pts[i]; var b := pts[(i + 1) % sides]
		lines.append_array(PackedVector3Array([a, b]))
	for i in range(1, sides - 1):
		tris.append_array(PackedVector3Array([pts[0], pts[i], pts[i + 1]]))
	return {"pts": pts, "tris": tris, "lines": lines}


func drop_draft(oid: String) -> void:
	pres.draft_layer.drop_draft(oid)


func rebuild_rect_drafts(ops: Array, used: Dictionary) -> void:
	"""After an open: every rectangle's data, and a draft for those not yet pushed out."""
	for op in ops:
		if op.type in ["line", "arc", "curve"]:
			if not loose_lines.has(op.id): register_line(op, false)
			continue
		if op["type"] in ["rect", "circle", "polygon"]:
			if used.has(op["id"]):
				if not rects.has(op.id): register_rect(op)
				drop_draft(op.id)
			elif not pres.draft_layer.drafts.has(op["id"]):
				register_rect(op)
	apply_drawing_edits(ops, used, true)


func reset_drawing_edits() -> void:
	outward_loops.clear()
	_drawing_edits.clear()
	_move_owners.clear()
	_has_pending_divided = false


static func _segment_on_rings(a: Vector3, b: Vector3, rings: Array, wholly := true) -> bool:
	"""Whether straight segment a..b lies wholly on (or, with wholly=false, overlaps by > EPS) the edges of `rings`."""
	var delta := b - a
	var length := delta.length()
	if length <= Regions.EPS: return false
	var dir := delta / length
	var intervals: Array[Vector2] = []
	for ring in rings:
		var count: int = ring.size()
		if count < 2: continue
		for i in count:
			var p: Vector3 = ring[i]
			var q: Vector3 = ring[(i + 1) % count]
			var tp := (p - a).dot(dir)
			var tq := (q - a).dot(dir)
			if (p - a - dir * tp).length() > Regions.EPS or (q - a - dir * tq).length() > Regions.EPS:
				continue
			var lo := clampf(minf(tp, tq), 0.0, length)
			var hi := clampf(maxf(tp, tq), 0.0, length)
			if hi - lo <= Regions.EPS: continue
			if not wholly: return true
			intervals.append(Vector2(lo, hi))
	if not wholly or intervals.is_empty(): return false
	intervals.sort_custom(func(x: Vector2, y: Vector2): return x.x < y.x)
	var reached := 0.0
	for span in intervals:
		if span.x > reached + Regions.EPS: break
		reached = maxf(reached, span.y)
	return reached >= length - Regions.EPS


static func _snap_point_to_rings(p: Vector3, rings: Array, limit: float) -> Vector3:
	var best := limit
	var out := p
	for ring in rings:
		var count: int = ring.size()
		if count < 2: continue
		for i in count:
			var q := Geometry3D.get_closest_point_to_segment(p, ring[i], ring[(i + 1) % count])
			var d := q.distance_to(p)
			if d < best:
				best = d
				out = q
	return out


static func _snapped_ends(points: PackedVector3Array, rings: Array, snap_start: bool, snap_end: bool) -> PackedVector3Array:
	if points.size() < 2 or (not snap_start and not snap_end): return points
	var out := points.duplicate()
	var gap := Regions.snap_gap()
	if snap_start: out[0] = _snap_point_to_rings(out[0], rings, gap)
	if snap_end: out[out.size() - 1] = _snap_point_to_rings(out[out.size() - 1], rings, gap)
	return out


static func _stroke_on_rings(points: PackedVector3Array, rings: Array, wholly := true,
		snap_start := false, snap_end := false) -> bool:
	"""Whether a stroke's polyline lies wholly on (wholly=true) or overlaps (wholly=false) the edges of `rings`."""
	if points.size() < 2: return false
	var pts := points
	if wholly and (snap_start or snap_end):
		# Regions.find bridges snapped ends by up to snap_gap onto a curved profile's facets; match the same ends.
		if _stroke_on_rings(pts, rings, true): return true
		pts = _snapped_ends(pts, rings, snap_start, snap_end)
	for i in range(1, pts.size()):
		var hit := _segment_on_rings(pts[i - 1], pts[i], rings, wholly)
		if wholly and not hit: return false
		if not wholly and hit: return true
	return wholly


static func _shape_area(normal: Vector3, outline: PackedVector3Array, holes: Array) -> float:
	if outline.size() < 3: return 0.0
	var basis := Geo.plane_basis(normal)
	var first := outline[0]
	var ring_area := func(pts: PackedVector3Array) -> float:
		var poly := PackedVector2Array()
		for q in pts: poly.append(Vector2((q - first).dot(basis[0]), (q - first).dot(basis[1])))
		return absf(Regions._area(poly))
	var area: float = ring_area.call(outline)
	for hole in holes: area -= ring_area.call(hole)
	return area


func _live_plane_strokes(sources: Dictionary, edits: Dictionary, owner: String, origin: Vector3, normal: Vector3) -> Array:
	"""All currently-live line/arc/curve strokes on `owner` coplanar with (origin, normal), transformed by `edits`."""
	var out := []
	for id in sources:
		var src: Dictionary = sources[id]
		if src.type not in ["line", "arc", "curve"]: continue
		var edit = edits.get(id, {})
		if edit == null or edit.has("rim"): continue
		var make_pred: Callable = _stroke_from_op[src.type]
		var stroke: Dictionary = make_pred.call(src).stroke
		var on: String = edit.get("on", stroke.on)
		if on != owner and not (owner != "" and on == ""): continue
		var xf := _edit_transform(edit)
		var pts: PackedVector3Array = xf * stroke.get("pts", PackedVector3Array([stroke.a, stroke.b]))
		if pts.size() < 2: continue
		var coplanar := true
		for p in pts:
			if absf((p - origin).dot(normal)) > Regions.EPS:
				coplanar = false
				break
		if not coplanar: continue
		var entry := {"id": id, "type": src.type, "a": pts[0], "b": pts[pts.size() - 1], "n": (xf.basis * stroke.n).normalized(), "on": on,
			"snap_start": stroke.get("snap_start", false), "snap_end": stroke.get("snap_end", false)}
		if src.type != "line": entry["pts"] = pts
		out.append({"id": id, "type": src.type, "pts": pts, "stroke": entry})
	return out


static func _divided_pull_rect(op: Dictionary) -> String:
	"""The profile id when `op` pulls one area of a divided shape (rect/circle/polygon + region), else ''."""
	if op.get("type", "") not in ["push_pull", "new_board"]: return ""
	var tgt: Dictionary = op.get("target", {})
	if tgt.has("rect") and tgt.has("region"): return String(tgt.rect)
	return ""


static func _unpulled_cells_keeping_lines(unpulled_cells: Array, divided_shape: bool) -> Array:
	"""Which unpulled areas keep the lines bounding them (H897, William 2026-12-28).
	Divided shape (circle/rect/polygon + region): when at most one area is still unpulled, every dividing
	line inside it goes; while two or more areas are still unpulled, the lines bounding any of them stay.
	Loose shape (H804, no outer profile): every remaining closed loose area keeps its lines."""
	if divided_shape and unpulled_cells.size() <= 1:
		return []
	return unpulled_cells


static func _cell_is_pulled(cell: Dictionary, owner: String, pulled_shapes: Array) -> bool:
	var tris: PackedVector3Array = cell.get("tris", PackedVector3Array())
	if tris.size() < 3: return false
	var pulled_area := 0.0
	for i in range(0, tris.size(), 3):
		var a := tris[i]; var b := tris[i + 1]; var c := tris[i + 2]
		var sample := (a + b + c) / 3.0
		var hit := false
		for ps in pulled_shapes:
			if ps.owner == owner and _point_in_shape(sample, ps.normal, ps.outline, ps.holes):
				hit = true
				break
		if hit: pulled_area += (b - a).cross(c - a).length() * 0.5
	return pulled_area > float(cell.get("area", 0.0)) * 0.5


static func _transformed_source_op(source: Dictionary, edit: Dictionary) -> Dictionary:
	var op: Dictionary = source.duplicate(true)
	var line: bool = op.type in ["line", "arc", "curve"]
	if edit.has("xf"): op = turned_op(op, edit.xf)
	var translation: Vector3 = Vector3.ZERO if edit.has("xf") else edit.get("offset", Vector3.ZERO)
	var plane: Dictionary = op.plane.get("on", op.plane)
	var key := "point" if op.plane.has("on") else "origin"
	for axis in 3:
		plane[key][axis] += translation[axis]
		if line and op.has("end"): op.end[axis] += translation[axis]
		if op.has("mid"): op.mid[axis] += translation[axis]
		for q in op.get("poles", []): q[axis] += translation[axis]
	if edit.has("on") and op.plane.has("on"):
		if edit.on == "":
			op.plane = {"origin": plane.point, "normal": plane.normal}
		else:
			plane.body = edit.on
	return op


func _flush_divided_pulls(rid: String, sources: Dictionary, edits: Dictionary, pulled_by_rect: Dictionary,
		last_draw_index: int, last_named: Dictionary, op_index: int) -> void:
	"""Retire a divided shape's lines on the next action that isn't a pull of another area of the same shape (H897)."""
	var src: Dictionary = sources.get(rid, {})
	if src.is_empty(): return
	var edit = edits.get(rid, {})
	if edit == null: return
	var moved := _transformed_source_op(src, edit)
	var profile: Dictionary = {}
	if src.type == "line" and src.has("outline"):
		profile = _outline_profile(moved)
	elif _profile_from_op.has(src.type):
		profile = _profile_from_op[src.type].call(moved)
	if profile.is_empty() or profile.tris.size() < 3: return
	var n: Vector3 = profile.n.normalized()
	var owner: String = profile.on
	var plane_items := _live_plane_strokes(sources, edits, owner, profile.tris[0], n)
	if plane_items.is_empty(): return
	var live_ids := {}
	for item in plane_items: live_ids[item.id] = true
	var pulled_entries := []
	for entry in pulled_by_rect.get(rid, []):
		var any_live := false
		for lid in entry.lines:
			if live_ids.has(lid):
				any_live = true
				break
		if entry.op_index > last_draw_index or any_live:
			pulled_entries.append(entry)
	if pulled_entries.is_empty(): return
	var plane_strokes := plane_items.map(func(item): return item.stroke)
	var cells := Regions.split_faces(profile.tris, plane_strokes, n)
	var pulled_cells := []
	var unpulled_cells := []
	for cell in cells:
		if _cell_is_pulled(cell, owner, pulled_entries):
			pulled_cells.append(cell)
		else:
			unpulled_cells.append(cell)
	if pulled_cells.is_empty(): return
	var pulled_rings := []
	for cell in pulled_cells:
		pulled_rings.append(cell.outline)
		for h in cell.holes: pulled_rings.append(h)
	var profile_rings := [profile.pts]
	var is_line_profile: bool = src.type == "line"
	var candidates := []
	for item in plane_items:
		var snapped := _snapped_ends(item.pts, profile_rings, item.stroke.snap_start, item.stroke.snap_end)
		if not _stroke_on_rings(snapped, pulled_rings, true): continue
		if is_line_profile and _stroke_on_rings(snapped, profile_rings, true): continue
		candidates.append({"id": item.id, "pts": snapped})
	if candidates.is_empty(): return
	var kept_unpulled := _unpulled_cells_keeping_lines(unpulled_cells, true)
	var keep_rings := []
	for cell in kept_unpulled:
		keep_rings.append(cell.outline)
		for h in cell.holes: keep_rings.append(h)
	if candidates.size() < plane_items.size():
		for f in Regions.all_faces(plane_strokes, n):
			if f.tris.size() < 3: continue
			var sample: Vector3 = (f.tris[0] + f.tris[1] + f.tris[2]) / 3.0
			if not _point_in_shape(sample, n, profile.pts, []):
				keep_rings.append(f.outline)
				for h in f.holes: keep_rings.append(h)
	for c in candidates:
		if int(last_named.get(c.id, -1)) >= op_index: continue
		if keep_rings.is_empty() or not _stroke_on_rings(c.pts, keep_rings, false):
			edits[c.id] = edits.get(c.id, {}).merged({"rim": true})


func _retire_pulled_strokes(sources: Dictionary, edits: Dictionary, pulled_shapes: Array,
		owner: String, normal: Vector3, rings: Array, face_region: bool, is_cut: bool,
		last_named := {}, op_index := -1) -> void:
	"""Retire lines/arcs/curves that bound a pulled loose shape and are not used by any remaining unpulled shape (T573)."""
	if rings.is_empty() or rings[0].size() < 3: return
	var n := normal.normalized()
	var outer: PackedVector3Array = rings[0]
	var holes: Array = rings.slice(1)
	var shape := {"owner": owner, "normal": n, "outline": outer, "holes": holes, "cut": is_cut}
	pulled_shapes.append(shape)
	var plane_items := _live_plane_strokes(sources, edits, owner, outer[0], n)
	if plane_items.is_empty(): return
	var cut_rings := rings.duplicate()
	if face_region and is_cut:
		for ps in pulled_shapes:
			if ps == shape or not ps.get("cut", false) or ps.owner != owner: continue
			if absf(ps.normal.dot(n)) > 0.9999 and absf((ps.outline[0] - outer[0]).dot(n)) <= Regions.EPS:
				cut_rings.append(ps.outline)
				for h in ps.holes: cut_rings.append(h)
	var candidates := plane_items.filter(func(item):
		if cut_rings.size() > rings.size():
			return _stroke_on_rings(item.pts, rings, false, item.stroke.snap_start, item.stroke.snap_end) \
				and _stroke_on_rings(item.pts, cut_rings, true, item.stroke.snap_start, item.stroke.snap_end)
		return _stroke_on_rings(item.pts, rings, true, item.stroke.snap_start, item.stroke.snap_end))
	if candidates.is_empty(): return
	var plane_strokes := plane_items.map(func(item): return item.stroke)
	var all_faces := Regions.all_faces(plane_strokes, n)
	if face_region:
		var wanted := _shape_area(n, outer, holes)
		var closed_by_drawings := false
		for f in all_faces:
			if f.tris.size() < 3: continue
			var sample: Vector3 = (f.tris[0] + f.tris[1] + f.tris[2]) / 3.0
			if _point_in_shape(sample, n, outer, holes) and absf(f.area - wanted) <= maxf(0.1, wanted * 0.01):
				closed_by_drawings = true
				break
		if not closed_by_drawings and not is_cut:
			return
	var unpulled_faces := []
	for f in all_faces:
		if f.tris.size() < 3: continue
		var sample: Vector3 = (f.tris[0] + f.tris[1] + f.tris[2]) / 3.0
		var already_pulled := false
		for ps in pulled_shapes:
			if ps.owner == owner and _point_in_shape(sample, ps.normal, ps.outline, ps.holes):
				already_pulled = true
				break
		if not already_pulled: unpulled_faces.append(f)
	var remaining_rings := []
	for f in _unpulled_cells_keeping_lines(unpulled_faces, false):
		remaining_rings.append(f.outline)
		for h in f.holes: remaining_rings.append(h)
	for c in candidates:
		if op_index >= 0 and int(last_named.get(c.id, -1)) > op_index: continue
		if remaining_rings.is_empty() or not _stroke_on_rings(c.pts, remaining_rings, false):
			edits[c.id] = edits.get(c.id, {}).merged({"rim": true})


func _retire_line_profile(sources: Dictionary, edits: Dictionary, pulled_shapes: Array, rid: String,
		last_named := {}, op_index := -1) -> void:
	var src: Dictionary = sources.get(rid, {})
	if src.get("type", "") != "line" or not src.has("outline") or edits.get(rid, {}) == null: return
	var prior: Dictionary = edits.get(rid, {})
	var xf := _edit_transform(prior)
	var ring := PackedVector3Array()
	for q in src.outline: ring.append(xf * _point(q))
	var owner: String = prior.get("on", src.plane.get("on", {}).get("body", ""))
	var normal := (xf.basis * _op_normal(src)).normalized()
	_retire_pulled_strokes(sources, edits, pulled_shapes, owner, normal, [ring], false, false, last_named, op_index)


func apply_drawing_edits(ops: Array, used: Dictionary, rebuilding := false, native_owners := {},
		drawing_transforms := {}) -> void:
	"""Project drawing edits from their original ops. Use action transforms when available, or read the journal."""
	var sources := {}
	var edits := {}
	var pulled_shapes := []
	var pulled_by_rect := {}
	var pending_rect := ""
	var last_draw_index := -1
	var changed_lines := false
	var needs_lookahead := false
	for op in ops:
		var t: String = op.type
		if (t == "push_pull" or t == "new_board") and op.get("target", {}).has("region"):
			needs_lookahead = true
			break
		if t == "line" and op.has("outline"):
			needs_lookahead = true
			break
	var last_named := {}
	if needs_lookahead:
		for i in ops.size():
			for ref in pres.document._op_refs(ops[i]):
				last_named[String(ref)] = i
	for i in ops.size():
		var op: Dictionary = ops[i]
		if op.type not in ["guide", "delete_guides"]:
			var cur_div := _divided_pull_rect(op)
			if pending_rect != "" and cur_div != pending_rect:
				_flush_divided_pulls(pending_rect, sources, edits, pulled_by_rect, last_draw_index, last_named, i)
				pending_rect = ""
		match op.type:
			"rect", "circle", "polygon": sources[op.id] = op
			"line", "arc", "curve":
				sources[op.id] = op
				last_draw_index = i
			"push_pull", "new_board":
				var target: Dictionary = op.get("target", {})
				if target.has("region"):
					var region: Dictionary = target.region
					if region.get("outline", []).size() < 3 or not region.has("normal"): continue
					var rings := [_ring_points(region.get("outline", []))]
					for hole in region.get("holes", []): rings.append(_ring_points(hole))
					var owner := ""
					if target.has("face"):
						owner = target.face.body
					else:
						# A free loop can still have been drawn from a board's edge.
						var ids: Array = region.get("lines", [])
						var source: String = target.get("rect", "" if ids.is_empty() else ids[0])
						if sources.has(source):
							var prior = edits.get(source, {})
							owner = prior.get("on", sources[source].plane.get("on", {}).get("body", "")) if prior != null else ""
					var normal := _point(region.normal).normalized()
					if target.has("rect"):
						var rid: String = String(target.rect)
						if not pulled_by_rect.has(rid): pulled_by_rect[rid] = []
						pulled_by_rect[rid].append({
							"owner": owner, "normal": normal, "outline": rings[0], "holes": rings.slice(1),
							"lines": region.get("lines", []), "op_index": i,
						})
						pending_rect = rid
					else:
						_retire_pulled_strokes(sources, edits, pulled_shapes, owner, normal, rings,
							target.has("face"), op.type == "push_pull" and float(op.get("distance", 0.0)) < 0.0, last_named, i)
				elif target.has("rect"):
					_retire_line_profile(sources, edits, pulled_shapes, target.rect, last_named, i)
			"loft":
				for sec in op.get("sections", []):
					if sec is Dictionary and sec.has("rect"):
						_retire_line_profile(sources, edits, pulled_shapes, sec.rect, last_named, i)
			"sweep":
				var prof = op.get("profile", {})
				if prof is Dictionary and prof.has("rect"):
					_retire_line_profile(sources, edits, pulled_shapes, prof.rect, last_named, i)
			"revolve":
				for id in pres.document.spun_drawings(op):      # the whole drawing is used up, its loose ends too
					if sources.get(id, {}).get("type", "") in ["line", "arc", "curve"] and edits.get(id, {}) != null:
						edits[id] = edits.get(id, {}).merged({"rim": true})
			"rotate":
				if op.get("copy", false): continue
				for id in op.targets:
					if not sources.has(id) or edits.get(id, {}) == null: continue
					var prior: Dictionary = edits.get(id, {})
					var source_owner: String = sources[id].plane.get("on", {}).get("body", "")
					var on: String = prior.get("on", source_owner)
					var key := JSON.stringify([prior.get("key", ""), id, op]).sha256_text()
					if _move_owners.has(key):
						on = _move_owners[key]
					elif on != "" and not op.targets.has(on):
						# A drawing keeps its board when the board turns too, or when it turns in the face's own plane
						# (FreeCAD's answer, native_owners, settles whether it still lies on the face).
						var n: Vector3 = _op_normal(sources[id])
						var axis := Vector3(op.axis[0], op.axis[1], op.axis[2]).normalized()
						if absf(absf(axis.dot(n)) - 1.0) > 1e-6: on = ""
					var transform := _drawing_turn(op, drawing_transforms)
					edits[id] = {"xf": transform * _edit_transform(prior), "on": on, "key": key}
			"move", "delete":
				for id in op.targets:
					if not sources.has(id): continue
					if op.type == "delete": edits[id] = null
					elif edits.get(id, {}) != null and not op.get("copy", false):
						var delta := Vector3(op.vector[0], op.vector[1], op.vector[2])
						if delta == Vector3.ZERO: continue
						var prior: Dictionary = edits.get(id, {})
						if prior.has("xf"):          # already turned: the move adds to its transform
							var turned_key := JSON.stringify([prior.get("key", ""), id, op]).sha256_text()
							edits[id] = {"xf": Transform3D(Basis(), delta) * prior.xf,
									"on": _move_owners.get(turned_key, prior.get("on", "")), "key": turned_key}
							continue
						var source_owner: String = sources[id].plane.get("on", {}).get("body", "")
						var on: String = prior.get("on", source_owner)
						var offset: Vector3 = prior.get("offset", Vector3.ZERO)
						var key := JSON.stringify([prior.get("key", ""), id, op]).sha256_text()
						if _move_owners.has(key):
							on = _move_owners[key]
						elif on != "" and native_owners.is_empty():
							var stays = _predict_face_attachment(id, on, offset, delta, op)
							if stays != null:
								if not stays: on = ""
								_move_owners[key] = on
						edits[id] = {"offset": offset + delta, "on": on, "key": key}
	_has_pending_divided = pending_rect != ""
	for id in native_owners:
		var edit = edits.get(id)
		if edit == null or not edit.has("key"): continue
		edit.on = native_owners[id]
		_move_owners[edit.key] = edit.on
	var previous := _drawing_edits
	if edits == previous and not rebuilding: return
	var affected := previous.duplicate()
	affected.merge(edits, true)
	_drawing_edits = edits
	for id in affected:
		if not sources.has(id): continue
		if not rebuilding and previous.has(id) == edits.has(id) and previous.get(id) == edits.get(id): continue
		drop_draft(id)
		drop_draft("line:" + id)
		rects.erase(id)
		loose_lines.erase(id)
		var edit = edits.get(id, {})
		var line: bool = sources[id].type in ["line", "arc", "curve"]
		changed_lines = changed_lines or line
		if edit == null or edit.has("rim"): continue
		var op := _transformed_source_op(sources[id], edit)
		if line:
			register_line(op, false)
		else:
			register_rect(op)
		if used.has(id): drop_draft(id)
	if changed_lines or rebuilding:
		_refresh_saved_outlines(ops, used, drawing_transforms)
		_refresh_loop_drafts()
	pres.apply_context()
	pres.show_selection()


static func turn_transform(op: Dictionary) -> Transform3D:
	"""A rotate op's turn in model mm: about the axis through centre, counter-clockwise when the axis points at you."""
	var c := Vector3(op.centre[0], op.centre[1], op.centre[2])
	var axis := Vector3(op.axis[0], op.axis[1], op.axis[2]).normalized()
	var turn := Basis(axis, deg_to_rad(float(op.angle)))
	return Transform3D(Basis(), c) * Transform3D(turn, Vector3.ZERO) * Transform3D(Basis(), -c)


static func _drawing_turn(op: Dictionary, transforms: Dictionary) -> Transform3D:
	if transforms.has(op.id): return transforms[op.id]
	return turn_transform(op)


static func _edit_transform(edit: Dictionary) -> Transform3D:
	if edit.has("xf"): return edit.xf
	return Transform3D(Basis(), edit.get("offset", Vector3.ZERO))


static func _op_normal(op: Dictionary) -> Vector3:
	var src: Dictionary = op.plane.get("on", op.plane)
	return Vector3(src.normal[0], src.normal[1], src.normal[2]).normalized()


static func turned_op(source: Dictionary, xf: Transform3D) -> Dictionary:
	"""A drawing op as it stands after a rigid transform (Rotate, then any Moves): world points through xf, the
	plane's normal and in-plane direction through its basis; a corner or centre offset becomes the new origin."""
	var op := source.duplicate(true)
	var on: bool = op.plane.has("on")
	var plane: Dictionary = op.plane.on if on else op.plane
	var key := "point" if on else "origin"
	var origin := Vector3(plane[key][0], plane[key][1], plane[key][2])
	var n := _op_normal(op)
	var b: Array = Geo.plane_basis(n)
	if op.type == "rect" and op.get("x") != null:
		var bx := Vector3(op.x[0], op.x[1], op.x[2])
		bx = (bx - n * bx.dot(n)).normalized()
		if bx.length() > 0.5: b = [bx, n.cross(bx).normalized()]
	var arr := func(v: Vector3) -> Array: return [v.x, v.y, v.z]
	var pt := func(a: Array) -> Vector3: return xf * Vector3(a[0], a[1], a[2])
	if op.type in ["rect", "circle", "polygon"]:
		var at: Array = op.get("corner" if op.type == "rect" else "center", [0, 0])
		origin = origin + b[0] * float(at[0]) + b[1] * float(at[1])
		op[("corner" if op.type == "rect" else "center")] = [0, 0]
		if op.type == "rect": op["x"] = arr.call(xf.basis * b[0])
		elif op.get("x") != null: op["x"] = arr.call(xf.basis * Vector3(op.x[0], op.x[1], op.x[2]))
	plane[key] = arr.call(xf * origin)
	plane["normal"] = arr.call((xf.basis * n).normalized())
	for field in ["end", "mid"]:
		if op.has(field): op[field] = arr.call(pt.call(op[field]))
	for field in ["poles", "outline"]:
		if op.has(field): op[field] = op[field].map(func(q): return arr.call(pt.call(q)))
	return op


func _predict_face_attachment(id: String, owner: String, offset: Vector3, delta: Vector3, op: Dictionary) -> Variant:
	# Earlier moves are replayed from their cached answers. The visible mesh can predict a new move.
	var profile: Dictionary = rects.get(id, {})
	var line: Dictionary = loose_lines.get(id, {})
	var body: PackedVector3Array = pres.body_tris.get(owner, PackedVector3Array())
	if body.is_empty() or (profile.is_empty() and line.is_empty()): return null
	var points: PackedVector3Array = profile.pts if line.is_empty() else line.get("pts", PackedVector3Array([line.a, line.b]))
	if points.size() < 2: return null
	var normal: Vector3 = (profile.n if line.is_empty() else line.n).normalized()
	var shown = _drawing_edits.get(id)
	var board_shift := delta if op.targets.has(owner) and pres.draft_layer.drafts.has(op.id) else Vector3.ZERO
	if absf((delta - board_shift).dot(normal)) > Regions.EPS: return false
	var relative: Vector3 = offset - (shown.offset if shown != null else Vector3.ZERO)
	var origin := points[0] + relative + board_shift
	var basis := Geo.plane_basis(normal)
	var flat := func(p: Vector3) -> Vector2: return Vector2(p.dot(basis[0]), p.dot(basis[1]))
	var original := PackedVector2Array()
	var moved := PackedVector2Array()
	for p in points:
		original.append(flat.call(p - points[0]))
		moved.append(flat.call(p - points[0] + delta - board_shift))
	var area := absf(Regions._area(moved)) if line.is_empty() else 0.0
	for face in _face_patches(body, origin, normal, flat):
		if line.is_empty():
			var covered := _covered_area(moved, face)
			if covered <= 0.0 or area - covered > maxf(Regions.EPS, area * 2e-6): continue
			if _covered_area(original, face) > 0.0 or _polyline_on_face(original + PackedVector2Array([original[0]]), face, false):
				return true
		elif _polyline_on_face(moved, face) and _polyline_on_face(original, face, false):
			return true
	return false


static func outside_face(body: PackedVector3Array, normal: Vector3, region: Dictionary, profile := {}) -> bool:
	"""H914: the drawing plane can start on a board even when the chosen shape lies entirely beyond its edge."""
	var outline: PackedVector3Array = region.outline if not region.is_empty() else profile.pts
	var origin := outline[0]
	var basis := Geo.plane_basis(normal)
	var flat := func(p: Vector3) -> Vector2: return Vector2(p.dot(basis[0]), p.dot(basis[1]))
	var faces := _face_patches(body, origin, normal, flat)
	if faces.is_empty(): return false    # no matching plane: leave a lost support for FreeCAD to report
	if region.is_empty() and profile.get("kind") == "circle":
		# Even the small cap between two vertices of the preview counts.
		var center: Vector2 = flat.call((outline[CIRCLE_SEGMENTS / 2] - origin) * 0.5)
		for face in faces:
			for triangle in face:
				if Geometry2D.is_point_in_polygon(center, triangle): return false
				for i in 3:
					var closest := Geometry2D.get_closest_point_to_segment(center, triangle[i - 1], triangle[i])
					if center.distance_squared_to(closest) < center.length_squared(): return false
		return true
	var rings := []
	for ring in [outline] + region.get("holes", []):
		var polygon := PackedVector2Array()
		for p in ring: polygon.append(flat.call(p - origin))
		rings.append(polygon)
	for face in faces:
		var area := _covered_area(rings[0], face)
		for i in range(1, rings.size()): area -= _covered_area(rings[i], face)
		if area > 0.0: return false
	return true


static func _face_patches(body: PackedVector3Array, origin: Vector3, normal: Vector3, flat: Callable) -> Array:
	"""Connected coplanar triangles keep disconnected patches from counting as one face."""
	var triangles := {}
	var neighbors := {}
	var edges := {}
	for i in range(0, body.size(), 3):
		var a := body[i]; var b := body[i + 1]; var c := body[i + 2]
		var facing := (b - a).cross(c - a).normalized().dot(normal)
		if absf(facing) < 0.999: continue
		var distances := Vector3((a - origin).dot(normal), (b - origin).dot(normal), (c - origin).dot(normal)).abs()
		if distances[distances.max_axis_index()] > Regions.EPS: continue
		# Confirmed meshes are clockwise. Clip against counter-clockwise triangles in the drawing plane.
		if facing < 0.0:
			var swap := b
			b = c
			c = swap
		triangles[i] = PackedVector2Array([flat.call(a - origin), flat.call(b - origin), flat.call(c - origin)])
		neighbors[i] = []
		for pair in [[a, b], [b, c], [c, a]]:
			var edge: Array = pair if pair[0] < pair[1] else [pair[1], pair[0]]
			if edges.has(edge):
				neighbors[i].append(edges[edge])
				neighbors[edges[edge]].append(i)
			else:
				edges[edge] = i
	var faces := []
	while not triangles.is_empty():
		var patch := []
		var pending := [triangles.keys()[0]]
		while not pending.is_empty():
			var i: int = pending.pop_back()
			if not triangles.has(i): continue
			patch.append(triangles[i])
			triangles.erase(i)
			pending.append_array(neighbors[i])
		faces.append(patch)
	return faces


static func _covered_area(polygon: PackedVector2Array, face: Array) -> float:
	var area := 0.0
	for triangle in face:
		for overlap in Geometry2D.intersect_polygons(polygon, triangle):
			area += absf(Regions._area(overlap))
	return area


static func _polyline_on_face(points: PackedVector2Array, face: Array, entirely := true) -> bool:
	for i in range(1, points.size()):
		var a := points[i - 1]; var b := points[i]
		var intervals := []
		for triangle in face:
			var span := _segment_in_triangle(a, b, triangle)
			if span.x > span.y: continue
			if not entirely: return true
			intervals.append(span)
		if not entirely: continue
		intervals.sort()
		var reached := 0.0
		for span in intervals:
			if span.x > reached: break
			reached = maxf(reached, span.y)
		if reached < 1.0: return false
	return entirely


static func _segment_in_triangle(a: Vector2, b: Vector2, triangle: PackedVector2Array) -> Vector2:
	var lo := 0.0
	var hi := 1.0
	for i in 3:
		var start := triangle[i]
		var edge := triangle[(i + 1) % 3] - start
		var limit := Regions.EPS * edge.length()
		var da := edge.cross(a - start) + limit
		var db := edge.cross(b - start) + limit
		if da < 0.0 and db < 0.0: return Vector2(1.0, 0.0)
		if da < 0.0: lo = maxf(lo, da / (da - db))
		elif db < 0.0: hi = minf(hi, da / (da - db))
	return Vector2(lo, hi)


static func _matches_edge(p: Vector3, q: Vector3, a: Vector3, b: Vector3) -> bool:
	return (p.distance_to(a) <= Regions.EPS and q.distance_to(b) <= Regions.EPS) or (
		p.distance_to(b) <= Regions.EPS and q.distance_to(a) <= Regions.EPS)


func _refresh_saved_outlines(ops: Array, used: Dictionary, drawing_transforms := {}) -> void:
	# Track the geometry at each edit. FreeCAD clears matching native outlines that already existed.
	var segments := {}
	var outlines := []
	var edited_edges := []
	for op in ops:
		if op.type == "line":
			segments[op.id] = [_stroke_start(op.plane), _point(op.end)]
			if op.has("outline"): outlines.append({"op": op, "first_edit": edited_edges.size()})
		elif op.type == "rotate" and not op.get("copy", false):
			var xf := _drawing_turn(op, drawing_transforms)
			for id in op.targets:
				if not segments.has(id): continue
				var turned: Array = segments[id]
				edited_edges.append(turned)
				segments[id] = [xf * turned[0], xf * turned[1]]
		elif op.type == "delete" or (op.type == "move" and not op.get("copy", false)):
			var delta := Vector3.ZERO
			if op.type == "move":
				delta = Vector3(op.vector[0], op.vector[1], op.vector[2])
				if delta == Vector3.ZERO: continue
			for id in op.targets:
				if not segments.has(id): continue
				var edge: Array = segments[id]
				edited_edges.append(edge)
				if op.type == "delete": segments.erase(id)
				else: segments[id] = [edge[0] + delta, edge[1] + delta]
	var live_edges := loose_lines.values()
	for saved in outlines:
		var op: Dictionary = saved.op
		if not loose_lines.has(op.id): continue
		var edges: Array = op.outline
		var owner: String = op.plane.get("on", {}).get("body", "")
		var edits := edited_edges.slice(saved.first_edit)
		var complete := true
		for i in edges.size():
			var a := Vector3(edges[i][0], edges[i][1], edges[i][2])
			var j := (i + 1) % edges.size()
			var b := Vector3(edges[j][0], edges[j][1], edges[j][2])
			# Replacement or returned edges can close a live region without restoring its native outline.
			if edits.any(func(edge): return _matches_edge(edge[0], edge[1], a, b)) or not live_edges.any(func(line):
				return not line.has("pts") and line.on == owner and _matches_edge(line.a, line.b, a, b)):
				complete = false
				break
		if complete and not rects.has(op.id):
			var profile := _outline_profile(op)
			if not profile.is_empty(): draw_profile(op, profile)
		if not complete: rects.erase(op.id)
		if not complete or used.has(op.id): drop_draft(op.id)


func forget_op(op: Dictionary, ops: Array, used: Dictionary) -> void:
	"""The document dropped an op (undo, rejection): take away what it drew. `used`: rectangles still pushed out."""
	var oid: String = op["id"]
	pres.waves.end_wave(oid)
	drop_draft(oid)
	if op.type in ["line", "arc", "curve"]:
		loose_lines.erase(oid); rects.erase(oid); drop_draft("line:" + oid)
		_refresh_saved_outlines(ops, used)
		_refresh_loop_drafts()
	elif op["type"] in ["rect", "circle", "polygon"]:
		rects.erase(oid)
	elif op["type"] in ["mirror", "move"]:
		for nid in op.get("new_ids", []):
			pres.body_tris.erase(nid); pres.body_verts.erase(nid); pres.body_edges.erase(nid)
	elif op["type"] in ["push_pull", "new_board", "loft", "sweep", "revolve"]:
		if op["type"] in ["new_board", "loft", "sweep", "revolve"] and op.has("body"):
			for bid in [op["body"]] + op.get("new_ids", []):
				pres.body_tris.erase(bid); pres.body_verts.erase(bid); pres.body_edges.erase(bid)
		var tg: Dictionary = op.get("target", {})
		if tg.has("region"): _refresh_loop_drafts()
		var rids := []
		var rid: String = tg.get("rect", "")
		if rid != "" and not tg.has("region"): rids.append(rid)
		if op["type"] == "loft":
			for sec in op.get("sections", []):
				if sec is Dictionary and sec.has("rect"): rids.append(String(sec.rect))
		elif op["type"] == "sweep":
			var prof = op.get("profile", {})
			if prof is Dictionary and prof.has("rect"): rids.append(String(prof.rect))
		elif op["type"] == "revolve":
			rids = pres.document.spun_drawings(op).filter(func(id): return rects.get(id, {}).get("kind", "") in ["rect", "circle", "polygon"])
		for id in rids:
			for r in ops:
				if r["id"] == id and not used.has(id):
					rects.erase(id)
					_drawing_edits.erase(id)
					if r.type == "line": _refresh_saved_outlines(ops, used)
					else: register_rect(r)
					break
		apply_drawing_edits(ops, used)
		if tg.has("region") or not rids.is_empty(): _refresh_loop_drafts()
	elif not _drawing_edits.is_empty():
		apply_drawing_edits(ops, used)


func drop_confirmed_drafts(used: Dictionary) -> void:
	"""FreeCAD answered: drafts give way to its boards (a rejected one stays until its red wave is done)."""
	for k in pres.draft_layer.drafts.keys():
		var w = pres.waves.op_waves.get(k)
		if w != null and w["state"] == "rejected": continue
		if k.begins_with("line:"): continue
		if not rects.has(k) or used.has(k):
			pres.draft_layer.drop_draft(k)

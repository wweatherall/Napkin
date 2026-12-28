extends RefCounted
## What Revolve works out from drawings (H847): which strokes make one drawing, the closed areas a centre line splits it
## into, the lines that would close an open one, and the spun solid. Pure functions in model mm; no scene, no state.
##
## A stroke is {id, on, n, pts}: a line, arc or curve as a polyline, or a rectangle, circle or polygon as a closed one
## (its first point again at the end). A drawing is {ids, on, n, p, strokes}: strokes of one plane and owner that touch.
## An area is regions.gd's {outline, holes, tris, area} with `side` (+1 toward n x axis, -1 the other way) and `inside`.
## worker/revolve.py splits the same way with FreeCAD's own edges.
## Entry points: stroke, drawings, coplanar, split, closing_lines, bodies, solid, volume.
const Regions := preload("res://regions.gd")
const Geo := preload("res://tool_geometry.gd")
const EPS := Regions.EPS
const STEPS := 72                 # facets in a whole turn
const CORNER := 0.966             # an outline turning more than about 15 degrees makes an edge round the solid


# ---------------- drawings ----------------
static func drawings(strokes: Array) -> Array:
	"""The strokes sorted into drawings: those that touch or cross in one plane, not split across two different boards."""
	var boxes := strokes.map(func(s): return box(s.pts).grow(EPS * 2.0))
	var root := range(strokes.size())
	var groups := {}
	var owners := {}
	for i in strokes.size():
		groups[i] = [strokes[i]]
		owners[i] = strokes[i].on
	var find := func(i: int) -> int:
		while root[i] != i: i = root[i]
		return i
	for i in strokes.size():
		for j in range(i + 1, strokes.size()):
			var ri: int = find.call(i)
			var rj: int = find.call(j)
			if ri == rj or not boxes[i].intersects(boxes[j]): continue
			var oa: String = owners[ri]
			var ob: String = owners[rj]
			if oa != "" and ob != "" and oa != ob: continue
			if not _touch(strokes[i].pts, strokes[j].pts): continue
			var both: Array = groups[ri] + groups[rj]
			if _plane_of(both) == Vector3.ZERO: continue
			root[rj] = ri
			groups[ri] = both
			owners[ri] = oa if oa != "" else ob
			groups.erase(rj)
			owners.erase(rj)
	var out := []
	for i in strokes.size():
		if not groups.has(i): continue
		var gs: Array = groups[i]
		var n := _plane_of(gs)
		var owner: String = owners[i]
		var on := owner if owner != "" and gs.all(func(s): return s.on == owner and absf(s.n.dot(n)) > 0.999) else ""
		out.append({"ids": gs.map(func(s): return s.id), "on": on, "n": n, "p": gs[0].pts[0], "strokes": gs})
	return out


static func stroke(id: String, drawing: Dictionary, profile: Dictionary) -> Dictionary:
	"""One drawn thing as a stroke, from profiles.gd's `drawing` and its outline; {} for one with no line of its own (a
	filled chain's lines are there themselves)."""
	if drawing.is_empty(): return {}
	var pts := PackedVector3Array()
	if not drawing.segments.is_empty():
		pts.append(drawing.segments[0])
		for i in range(1, drawing.segments.size(), 2): pts.append(drawing.segments[i])
	else:
		if profile.get("kind", "rect") == "line" or profile.get("pts", []).is_empty(): return {}
		pts = PackedVector3Array(profile.pts)
		pts.append(pts[0])
	return {"id": id, "on": drawing.on, "n": drawing.normal, "pts": pts} if pts.size() > 1 else {}


static func merged(parts: Array) -> Dictionary:
	"""Several drawings of one plane as one (a selection of them)."""
	var out: Dictionary = parts[0].duplicate(true)
	var owner := _owner_of(out.strokes)
	for part in parts.slice(1):
		var other := _owner_of(part.strokes)
		if owner != "" and other != "" and owner != other: continue
		var both: Array = out.strokes + part.strokes
		var n := _plane_of(both)
		if n == Vector3.ZERO: continue
		out.ids.append_array(part.ids)
		out.strokes = both
		out.n = n
		if owner == "": owner = other
		out.on = owner if owner != "" and both.all(func(s): return s.on == owner and absf(s.n.dot(n)) > 0.999) else ""
	return out


static func _owner_of(group: Array) -> String:
	for s in group:
		if s.on != "": return s.on
	return ""


static func _plane_of(group: Array) -> Vector3:
	"""The canonical normal of the one plane holding every stroke in `group`, or Vector3.ZERO when no one plane does.
	Collinear strokes alone keep their first stroke's normal."""
	var anchor: Vector3 = group[0].pts[0]
	var far := anchor
	for s in group:
		for q: Vector3 in s.pts:
			if q.distance_squared_to(anchor) > far.distance_squared_to(anchor): far = q
	var along := (far - anchor).normalized()
	var off := Vector3.ZERO
	for s in group:
		for q: Vector3 in s.pts:
			var o: Vector3 = (q - anchor).slide(along) if along != Vector3.ZERO else Vector3.ZERO
			if o.length_squared() > off.length_squared(): off = o
	var n: Vector3 = _canonical(along.cross(off)) if off.length() > 0.01 else _canonical(group[0].n)
	for s in group:
		if not coplanar(s.pts, n, anchor): return Vector3.ZERO
	return n


static func box(points: PackedVector3Array) -> AABB:
	var out := AABB(points[0], Vector3.ZERO)
	for p in points: out = out.expand(p)
	return out


static func box_of(drawing: Dictionary) -> AABB:
	var out := box(drawing.strokes[0].pts)
	for s in drawing.strokes: out = out.merge(box(s.pts))
	return out


static func coplanar(points: PackedVector3Array, n: Vector3, p: Vector3) -> bool:
	for q in points:
		if absf((q - p).dot(n)) > 0.01: return false
	return true


static func in_plane(drawing: Dictionary, n: Vector3, p: Vector3) -> bool:
	return drawing.strokes.all(func(s): return coplanar(s.pts, n, p))


static func middle(drawing: Dictionary) -> Vector3:
	"""The middle of the drawing: of its box along the plane's own two directions."""
	var basis := Geo.plane_basis(drawing.n)
	var lo := Vector2(INF, INF)
	var hi := -lo
	for s in drawing.strokes:
		for q in s.pts:
			var uv := Vector2((q - drawing.p).dot(basis[0]), (q - drawing.p).dot(basis[1]))
			lo = lo.min(uv); hi = hi.max(uv)
	var uv := (lo + hi) * 0.5
	return drawing.p + basis[0] * uv.x + basis[1] * uv.y


static func segments(drawing: Dictionary) -> PackedVector3Array:
	var out := PackedVector3Array()
	for s in drawing.strokes:
		for i in range(1, s.pts.size()): out.append_array([s.pts[i - 1], s.pts[i]])
	return out


static func distance_to(drawing: Dictionary, q: Vector3) -> float:
	var best := INF
	for s in drawing.strokes:
		for i in range(1, s.pts.size()):
			best = minf(best, q.distance_to(Geometry3D.get_closest_point_to_segment(q, s.pts[i - 1], s.pts[i])))
	return best


static func first_crossing(drawing: Dictionary, a: Vector3, b: Vector3) -> float:
	"""How far along a..b the drawing is first met, in mm; INF when it isn't."""
	var best := INF
	var along := (b - a).normalized()
	for s in drawing.strokes:
		for i in range(1, s.pts.size()):
			var near := Geometry3D.get_closest_points_between_segments(a, b, s.pts[i - 1], s.pts[i])
			if near[0].distance_to(near[1]) <= 0.01: best = minf(best, (near[0] - a).dot(along))
	return best


static func _canonical(n: Vector3) -> Vector3:
	var u := n.normalized()
	for k in 3:
		var v: float = u[2 - k]
		if absf(v) > 1e-5: return -u if v < 0.0 else u
	return u


static func _touch(a: PackedVector3Array, b: PackedVector3Array) -> bool:
	for i in range(1, a.size()):
		var reach := AABB(a[i - 1], Vector3.ZERO).expand(a[i]).grow(EPS * 2.0)
		for j in range(1, b.size()):
			if not reach.intersects(AABB(b[j - 1], Vector3.ZERO).expand(b[j]).grow(EPS * 2.0)): continue
			var near := Geometry3D.get_closest_points_between_segments(a[i - 1], a[i], b[j - 1], b[j])
			if near[0].distance_to(near[1]) <= EPS * 2.0: return true
	return false


# ---------------- the split ----------------
static func across(drawing: Dictionary, axis: Dictionary, margin := 5.0) -> PackedVector3Array:
	"""The centre line right across the drawing, whatever length it was drawn: its two ends."""
	var lo := INF
	var hi := -INF
	for s in drawing.strokes:
		for q in s.pts:
			var t: float = (q - axis.point).dot(axis.dir)
			lo = minf(lo, t); hi = maxf(hi, t)
	return PackedVector3Array([axis.point + axis.dir * (lo - margin), axis.point + axis.dir * (hi + margin)])


static func split(drawing: Dictionary, axis: Dictionary, close := []) -> Array:
	"""The closed areas on both sides of the centre line, which counts as an edge; the largest first."""
	var line := across(drawing, axis)
	var lines := [{"a": line[0], "b": line[1]}]
	for s in drawing.strokes: lines.append({"a": s.pts[0], "b": s.pts[-1], "pts": s.pts})
	for c in close: lines.append({"a": c[0], "b": c[1]})
	var out := []
	for face in Regions.all_faces(lines, drawing.n):
		if face.tris.size() < 3: continue
		face["inside"] = _inside(face.tris)
		face["side"] = side_of(face.inside, drawing.n, axis)
		out.append(face)
	out.sort_custom(func(x, y): return x.area > y.area)
	return out


static func side_of(q: Vector3, n: Vector3, axis: Dictionary) -> int:
	return 1 if (q - axis.point).dot(n.cross(axis.dir)) > 0.0 else -1


static func holds(area: Dictionary, q: Vector3) -> bool:
	for i in range(0, area.tris.size(), 3):
		if _in_tri(q, area.tris[i], area.tris[i + 1], area.tris[i + 2]): return true
	return false


static func _in_tri(p: Vector3, a: Vector3, b: Vector3, c: Vector3) -> bool:
	var n := (b - a).cross(c - a)
	return (b - a).cross(p - a).dot(n) >= 0.0 and (c - b).cross(p - b).dot(n) >= 0.0 and (a - c).cross(p - c).dot(n) >= 0.0


static func _inside(tris: PackedVector3Array) -> Vector3:
	var best := -1.0
	var out := Vector3.ZERO
	for i in range(0, tris.size(), 3):
		var size := (tris[i + 1] - tris[i]).cross(tris[i + 2] - tris[i]).length()
		if size > best:
			best = size
			out = (tris[i] + tris[i + 1] + tris[i + 2]) / 3.0
	return out


# ---------------- closing an open drawing ----------------
static func off_axis(q: Vector3, axis: Dictionary) -> float:
	return (q - axis.point).slide(axis.dir).length()


static func foot(q: Vector3, axis: Dictionary) -> Vector3:
	return axis.point + axis.dir * (q - axis.point).dot(axis.dir)


static func open_ends(drawing: Dictionary, axis: Dictionary) -> PackedVector3Array:
	"""The ends of strokes that meet no other stroke and don't lie on the centre line."""
	var out := PackedVector3Array()
	for s in drawing.strokes:
		if s.pts[0].distance_to(s.pts[-1]) <= EPS: continue
		for q in [s.pts[0], s.pts[-1]]:
			if off_axis(q, axis) <= EPS: continue
			var met := false
			for other in drawing.strokes:
				if is_same(other, s): continue
				if distance_to({"strokes": [other]}, q) <= EPS * 2.0: met = true; break
			if not met: out.append(q)
	return out


static func closing_lines(drawing: Dictionary, axis: Dictionary) -> Array:
	"""The straight lines that would close an area next to the centre line: from each open end square to it, or end to
	end where two ends are nearer each other than either is to the line. [[a, b], ...]; [] when none would."""
	var ends := {1: [], -1: []}
	for q in open_ends(drawing, axis): ends[side_of(q, drawing.n, axis)].append(q)
	var out := []
	for side in ends:
		if ends[side].is_empty(): continue
		for apart in [false, true]:
			var lines := _close_side(ends[side], axis, apart)
			if split(drawing, axis, lines).any(func(area): return area.side == side):
				out.append_array(lines)
				break
	return out


static func _close_side(ends: Array, axis: Dictionary, other_way: bool) -> Array:
	var left := ends.duplicate()
	var lines := []
	while left.size() > 1:
		var pair := []
		var gap := INF
		for i in left.size():
			for j in range(i + 1, left.size()):
				var d: float = left[i].distance_to(left[j])
				if d < gap: gap = d; pair = [i, j]
		var a: Vector3 = left[pair[0]]
		var b: Vector3 = left[pair[1]]
		var level := foot(a, axis).distance_to(foot(b, axis)) <= EPS     # square to the line, both would run along each other
		var joined := level or gap < minf(off_axis(a, axis), off_axis(b, axis))
		if other_way and not level: joined = not joined
		if not joined: break
		lines.append([a, b])
		left.remove_at(pair[1])
		left.remove_at(pair[0])
	for q in left: lines.append([q, foot(q, axis)])
	return lines


# ---------------- the solid ----------------
static func bodies(areas: Array) -> Array:
	"""The areas that become one solid together: those sharing an edge, in the order of each one's first area."""
	var out := []
	var edges := []
	for area in areas:
		var own := {}
		for loop in [area.outline] + area.holes:
			for i in loop.size(): own[_key(loop[i], loop[(i + 1) % loop.size()])] = true
		var home := -1
		for i in out.size():
			if not own.keys().any(func(k): return edges[i].has(k)): continue
			if home < 0:
				home = i
				out[i].append(area)
				edges[i].merge(own)
			else:
				out[home].append_array(out[i])
				edges[home].merge(edges[i])
				out[i] = []
				edges[i] = {}
		if home < 0:
			out.append([area])
			edges.append(own)
	return out.filter(func(group): return not group.is_empty())


static func _key(a: Vector3, b: Vector3) -> Array:
	var p := Vector3i((a * 200.0).round())
	var q := Vector3i((b * 200.0).round())
	return [p, q] if p < q else [q, p]


static func volume(areas: Array, axis: Dictionary, angle: float) -> float:
	"""By Pappus: each triangle's size times the way its middle travels."""
	var out := 0.0
	for area in areas:
		for i in range(0, area.tris.size(), 3):
			var a: Vector3 = area.tris[i]
			var size: float = (area.tris[i + 1] - a).cross(area.tris[i + 2] - a).length() * 0.5
			out += size * off_axis((a + area.tris[i + 1] + area.tris[i + 2]) / 3.0, axis)
	return out * deg_to_rad(absf(angle))


static func solid(areas: Array, n: Vector3, axis: Dictionary, angle := 360.0, facets := STEPS) -> Dictionary:
	"""One body's areas spun round the centre line: {tris (facing out), edges}. A positive angle turns
	counter-clockwise looking against axis.dir, as FreeCAD's."""
	var whole := absf(angle) >= 360.0 - 1e-6
	var turn := deg_to_rad(clampf(angle, -360.0, 360.0))
	var steps := maxi(2, ceili(facets * absf(turn) / TAU))
	var flip: bool = (areas[0].side < 0) != (turn < 0.0)
	var walls := {}                # each boundary edge once, in its loop's direction; one shared by two areas is gone
	for area in areas:
		var loops := [area.outline]
		for hole in area.holes:
			var back: PackedVector3Array = hole.duplicate()
			back.reverse()
			loops.append(back)
		for loop in loops:
			for i in loop.size():
				var key := _key(loop[i], loop[(i + 1) % loop.size()])
				if walls.has(key): walls.erase(key)
				else: walls[key] = [loop[i], loop[(i + 1) % loop.size()]]
	var at := func(q: Vector3, k: int) -> Vector3:
		if whole and k == steps: return q
		return _spun(q, axis, turn * k / steps)
	var tris := PackedVector3Array()
	var edges := PackedVector3Array()
	var put := func(a: Vector3, b: Vector3, c: Vector3) -> void:
		if (b - a).cross(c - a).length_squared() < 1e-12: return
		tris.append_array([a, c, b] if flip else [a, b, c])
	for wall in walls.values():
		var on_line := [off_axis(wall[0], axis) <= EPS, off_axis(wall[1], axis) <= EPS]
		if on_line[0] and on_line[1]: continue
		for k in steps:
			var a: Vector3 = at.call(wall[0], k); var b: Vector3 = at.call(wall[1], k)
			var a2: Vector3 = at.call(wall[0], k + 1); var b2: Vector3 = at.call(wall[1], k + 1)
			if not on_line[1]: put.call(a, b, b2)
			if not on_line[0]: put.call(a, b2 if not on_line[1] else b, a2)
	for q in _corners(walls.values()):
		if off_axis(q, axis) <= EPS: continue
		for k in steps: edges.append_array([at.call(q, k), at.call(q, k + 1)])
	if not whole:
		for area in areas:
			for i in range(0, area.tris.size(), 3):
				var t := [area.tris[i], area.tris[i + 1], area.tris[i + 2]]
				if (t[1] - t[0]).cross(t[2] - t[0]).dot(n) < 0.0: t = [t[0], t[2], t[1]]
				put.call(t[0], t[2], t[1])
				put.call(at.call(t[0], steps), at.call(t[1], steps), at.call(t[2], steps))
		for wall in walls.values():
			edges.append_array([wall[0], wall[1], at.call(wall[0], steps), at.call(wall[1], steps)])
	return {"tris": tris, "edges": edges}


static func _spun(q: Vector3, axis: Dictionary, by: float) -> Vector3:
	var base := foot(q, axis)
	var out := q - base
	return base + out * cos(by) + axis.dir.cross(out) * sin(by)


static func _corners(walls: Array) -> Array:
	"""Where the outline turns sharply."""
	var from := {}
	var out := []
	for wall in walls: from[Vector3i((wall[0] * 200.0).round())] = (wall[1] - wall[0]).normalized()
	for wall in walls:
		var next: Vector3 = from.get(Vector3i((wall[1] * 200.0).round()), Vector3.ZERO)
		if next != Vector3.ZERO and next.dot((wall[1] - wall[0]).normalized()) < CORNER: out.append(wall[1])
	return out


static func samples(areas: Array, axis: Dictionary, angle: float) -> PackedVector3Array:
	"""Points inside the solid, to see which boards it reaches into."""
	var flat := PackedVector3Array()
	for area in areas:
		var tris := []
		for i in range(0, area.tris.size(), 3): tris.append([area.tris[i], area.tris[i + 1], area.tris[i + 2]])
		tris.sort_custom(func(s, t): return (s[1] - s[0]).cross(s[2] - s[0]).length_squared() > (t[1] - t[0]).cross(t[2] - t[0]).length_squared())
		for t in tris.slice(0, 6):
			var mid: Vector3 = (t[0] + t[1] + t[2]) / 3.0
			flat.append(mid)
			for q in t: flat.append(mid.lerp(q, 0.9))
	var out := PackedVector3Array()
	var turns := maxi(1, ceili(24.0 * absf(angle) / 360.0))
	for k in turns:
		for q in flat: out.append(_spun(q, axis, deg_to_rad(angle) * (k + 0.5) / turns))
	return out


static func circle_axis(points: PackedVector3Array) -> Dictionary:
	"""The centre and direction of the circle or arc these points lie on: {point, dir, radius}, or {}."""
	if points.size() < 6: return {}
	var a := points[0]
	var b := points[points.size() / 3]
	var c := points[points.size() * 2 / 3]
	var u := b - a
	var v := c - a
	var cross := u.cross(v)
	if cross.length_squared() < 1e-6: return {}
	var centre := a + (cross.cross(u) * v.length_squared() + v.cross(cross) * u.length_squared()) * 0.5 / cross.length_squared()
	var radius := centre.distance_to(a)
	for q in points:
		if absf(q.distance_to(centre) - radius) > 0.01 or absf((q - a).dot(cross.normalized())) > 0.01: return {}
	return {"point": centre, "dir": cross.normalized(), "radius": radius}

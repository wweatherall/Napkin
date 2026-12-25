extends RefCounted
## An outline while it is edited (H864), pure functions: no scene, no state. tools/edit_drawing_tool.gd draws it.
##
## An outline is the worker's `drawing_at` geometry (docs/protocol.md): [{kind: line, a, b} | {kind: arc, a, mid, b} |
## {kind: circle, centre, radius} | {kind: curve, poles, ...} | {kind: kept, points}], each with `was`, its number in
## FreeCAD's sketch. A point is [u, v], two 64-bit numbers: a Vector2 would round it. Ends that meet are one joint.
## `axis` is the v of a spun outline's centre line, or null for a pulled one. Every change answers a new outline.
## worker/edit_drawing.py makes the same checks with FreeCAD's own lines.
## Entry points: joints, spots, moved, slide_side, bulge, with_length, split, without_point, without_side, open_ends,
## closers, problem, renumbered, areas, solid.
const Shape := preload("res://revolve_shape.gd")
const Regions := preload("res://regions.gd")
const Profiles := preload("res://profiles.gd")
const Geo := preload("res://tool_geometry.gd")
const EPS := 1e-4
const CROSSES := "The outline would cross itself"
const OVER_AXIS := "The centre line would run through the outline: keep the outline on one side of it"
const TOO_SHORT := "A side of the outline would be too short to make"


# ---------------- points ----------------
static func ends(g: Dictionary) -> Array:
	"""The names of a line's two ends (`value`): [] for one that closes on itself."""
	match String(g.kind):
		"line", "arc": return ["a", "b"]
		"curve": return [] if g.get("closed", false) else [0, g.poles.size() - 1]
		"kept": return [] if near(g.points[0], g.points[-1]) else ["first", "last"]
	return []


static func value(g: Dictionary, key) -> Array:
	if key is int: return g.poles[key]
	return g.points[0] if key is String and key == "first" else g.points[-1] if key is String and key == "last" else g[key]


static func near(p: Array, q: Array) -> bool:
	return absf(p[0] - q[0]) <= EPS and absf(p[1] - q[1]) <= EPS


static func _sub(p: Array, q: Array) -> Array: return [p[0] - q[0], p[1] - q[1]]
static func _size(p: Array) -> float: return sqrt(p[0] * p[0] + p[1] * p[1])


static func joints(outline: Array) -> Array:
	"""Where lines end: [{at, uses: [[line, end], ...], fixed}]. fixed: a line only FreeCAD can change ends there."""
	var out := []
	for i in outline.size():
		for key in ends(outline[i]):
			var p := value(outline[i], key)
			var home := out.find_custom(func(j): return near(j.at, p))
			if home < 0:
				home = out.size()
				out.append({"at": p, "uses": [], "fixed": false})
			out[home].uses.append([i, key])
			if outline[i].kind == "kept": out[home].fixed = true
	return out


static func spots(outline: Array) -> Array:
	"""Every point you can take hold of: [{kind: point | middle | centre | pole, at, uses, fixed}]."""
	var out := joints(outline).map(func(j): return j.merged({"kind": "point"}))
	for i in outline.size():
		var g: Dictionary = outline[i]
		if g.kind == "arc": out.append({"kind": "middle", "at": arc_middle(g), "uses": [[i, "mid"]], "fixed": false})
		elif g.kind == "circle": out.append({"kind": "centre", "at": g.centre, "uses": [[i, "centre"]], "fixed": false})
		elif g.kind == "curve":
			var own := ends(g)
			for k in g.poles.size():
				if not own.has(k): out.append({"kind": "pole", "at": g.poles[k], "uses": [[i, k]], "fixed": false})
	return out


static func moved(outline: Array, changes: Array) -> Array:
	"""The outline with points put elsewhere: changes [[line, point name, [u, v]], ...]. An arc whose ends move keeps
	how far round it goes."""
	var out := outline.duplicate(true)
	for c in changes:
		if c[1] is int: out[c[0]].poles[c[1]] = c[2].duplicate()
		else: out[c[0]][c[1]] = c[2].duplicate()
	for i in outline.size():
		if outline[i].kind != "arc" or changes.any(func(c): return c[0] == i and c[1] is String and c[1] == "mid"): continue
		var was: Dictionary = outline[i]
		if was.a != out[i].a or was.b != out[i].b: out[i].mid = _carried(was.mid, was.a, was.b, out[i].a, out[i].b)
	return out


static func _carried(p: Array, a: Array, b: Array, a2: Array, b2: Array) -> Array:
	"""p, as the chord a-b is turned and stretched into a2-b2."""
	var d := _sub(b, a)
	var e := _sub(b2, a2)
	var q := _sub(p, a)
	var size: float = d[0] * d[0] + d[1] * d[1]
	if size < EPS * EPS: return p.duplicate()
	var turn := [(e[0] * d[0] + e[1] * d[1]) / size, (e[1] * d[0] - e[0] * d[1]) / size]
	return [a2[0] + turn[0] * q[0] - turn[1] * q[1], a2[1] + turn[0] * q[1] + turn[1] * q[0]]


static func on_axis(p: Array, axis) -> bool:
	return axis != null and absf(p[1] - axis) <= EPS


static func along_axis(g: Dictionary, axis) -> bool:
	return g.kind == "line" and on_axis(g.a, axis) and on_axis(g.b, axis)


static func _put(outline: Array, places: Array) -> Array:
	"""places: [[joint, [u, v]], ...]."""
	var changes := []
	for place in places:
		for use in place[0].uses: changes.append([use[0], use[1], place[1]])
	return moved(outline, changes)


static func _joint_of(all: Array, i: int, key) -> Dictionary:
	return all[all.find_custom(func(j): return j.uses.any(func(use): return use[0] == i and typeof(use[1]) == typeof(key) and use[1] == key))]


static func offset_of(g: Dictionary, p: Array) -> float:
	"""How far p stands off a straight side, to its left."""
	var d := _sub(g.b, g.a)
	return (d[0] * (p[1] - g.a[1]) - d[1] * (p[0] - g.a[0])) / _size(d)


static func slide_side(outline: Array, i: int, by: float, axis) -> Array:
	"""A straight side moved square to itself. An end on the centre line stays on it."""
	var g: Dictionary = outline[i]
	var d := _sub(g.b, g.a)
	var size := _size(d)
	d = [d[0] / size, d[1] / size]
	var all := joints(outline)
	var places := []
	for key in ["a", "b"]:
		var p := [g[key][0] - d[1] * by, g[key][1] + d[0] * by]
		if on_axis(g[key], axis) and absf(d[1]) > 1e-9: p = [p[0] + d[0] * (axis - p[1]) / d[1], g[key][1]]
		if absf(d[0]) < 1e-12: p[1] = g[key][1]        # a side along one direction moves only in the other, to the last digit
		if absf(d[1]) < 1e-12: p[0] = g[key][0]
		places.append([_joint_of(all, i, key), p])
	return _put(outline, places)


static func bulge(outline: Array, i: int, through: Array) -> Array:
	"""An arc bent to pass through a point, its ends where they are; as it was when the point is in line with them."""
	var g: Dictionary = outline[i]
	var round_ := circle_of(g.a, through, g.b)
	if round_.is_empty(): return outline.duplicate(true)
	var side := signf(offset_of(g, through))
	var d := _sub(g.b, g.a)
	var size := _size(d)
	var half := [(g.a[0] + g.b[0]) * 0.5, (g.a[1] + g.b[1]) * 0.5]
	var rise: float = offset_of(g, round_.centre) + side * round_.radius       # the arc's top, off its chord
	return moved(outline, [[i, "mid", [half[0] - d[1] / size * rise, half[1] + d[0] / size * rise]]])


static func circle_of(a: Array, b: Array, c: Array) -> Dictionary:
	var u := _sub(b, a)
	var v := _sub(c, a)
	var twice: float = 2.0 * (u[0] * v[1] - u[1] * v[0])
	if absf(twice) < 1e-9: return {}
	var uu: float = u[0] * u[0] + u[1] * u[1]
	var vv: float = v[0] * v[0] + v[1] * v[1]
	var x: float = (v[1] * uu - u[1] * vv) / twice
	var y: float = (u[0] * vv - v[0] * uu) / twice
	return {"centre": [a[0] + x, a[1] + y], "radius": sqrt(x * x + y * y)}


static func arc_middle(g: Dictionary) -> Array:
	return bulge([g], 0, g.mid)[0].mid


# ---------------- sizes ----------------
static func size_of(g: Dictionary) -> float:
	"""A side's length, an arc's or a circle's radius; 0 for a curve."""
	match String(g.kind):
		"line": return _size(_sub(g.b, g.a))
		"arc": return circle_of(g.a, g.mid, g.b).get("radius", 0.0)
		"circle": return g.radius
	return 0.0


static func with_length(outline: Array, i: int, size: float, axis) -> Dictionary:
	"""{outline, why}: a side at a typed size. A straight side grows away from the centre line, or from its lower end;
	all that stands beyond its far end goes with it, so the other sides keep their sizes."""
	var g: Dictionary = outline[i]
	if g.kind == "circle":
		var out := outline.duplicate(true)
		out[i].radius = size
		return {"outline": out, "why": ""}
	if g.kind == "arc":
		var half := size_of({"kind": "line", "a": g.a, "b": g.b}) * 0.5
		if size < half: return {"outline": outline, "why": "An arc between those ends needs a radius of at least {0}", "mm": half}
		var side := signf(offset_of(g, g.mid))
		var was := circle_of(g.a, g.mid, g.b)
		var big: bool = absf(offset_of(g, g.mid)) > was.radius + EPS        # more than half a turn stays more than half
		var rise := size + sqrt(maxf(size * size - half * half, 0.0)) * (1.0 if big else -1.0)
		var d := _sub(g.b, g.a)
		var mid := [(g.a[0] + g.b[0]) * 0.5 - d[1] / (2.0 * half) * rise * side, (g.a[1] + g.b[1]) * 0.5 + d[0] / (2.0 * half) * rise * side]
		return {"outline": moved(outline, [[i, "mid", mid]]), "why": ""}
	var from: Array = g.a
	var to: Array = g.b
	var swap: bool = to[0] < from[0] - EPS or (absf(to[0] - from[0]) <= EPS and to[1] < from[1])
	if axis != null and absf(absf(from[1] - axis) - absf(to[1] - axis)) > EPS and absf(to[0] - from[0]) <= EPS:
		swap = absf(to[1] - axis) < absf(from[1] - axis)
	if swap: from = g.b; to = g.a
	var d := _sub(to, from)
	var was := _size(d)
	d = [d[0] / was, d[1] / was]
	var step := [d[0] * (size - was), d[1] * (size - was)]
	var far: float = to[0] * d[0] + to[1] * d[1]
	var changes := []
	for spot in spots(outline):
		if spot.kind == "middle" or spot.at[0] * d[0] + spot.at[1] * d[1] < far - EPS: continue
		if spot.fixed: return {"outline": outline, "why": "That would move a line only FreeCAD can change"}
		var p := [spot.at[0] + step[0], spot.at[1] if on_axis(spot.at, axis) else spot.at[1] + step[1]]
		for use in spot.uses: changes.append([use[0], use[1], p])
	return {"outline": moved(outline, changes), "why": ""}


# ---------------- points and sides added and taken out ----------------
static func split(outline: Array, i: int, at: Array) -> Array:
	"""A point put on a side: it becomes two, the second at the end of the list, `of` the first."""
	var out := outline.duplicate(true)
	var g: Dictionary = outline[i]
	var rest := {"kind": g.kind, "a": at.duplicate(), "b": g.b.duplicate()}
	if g.has("was"): rest["of"] = g.was
	if g.kind == "arc":
		var c: Array = circle_of(g.a, g.mid, g.b).centre
		var turn := _sweep(g, c)
		var t := wrapf(_angle(at, c) - _angle(g.a, c), 0.0, TAU) if turn > 0.0 else wrapf(_angle(at, c) - _angle(g.a, c), -TAU, 0.0)
		out[i].mid = _round(g.a, c, t * 0.5)
		rest["mid"] = _round(g.a, c, (t + turn) * 0.5)
	out[i].b = at.duplicate()
	out.append(rest)
	return out


static func _angle(p: Array, c: Array) -> float: return atan2(p[1] - c[1], p[0] - c[0])


static func _sweep(g: Dictionary, c: Array) -> float:
	"""How far round an arc goes from a to b, positive counter-clockwise."""
	var left: bool = offset_of({"a": g.a, "b": g.mid}, g.b) > 0.0
	return wrapf(_angle(g.b, c) - _angle(g.a, c), 0.0, TAU) if left else wrapf(_angle(g.b, c) - _angle(g.a, c), -TAU, 0.0)


static func _round(p: Array, c: Array, by: float) -> Array:
	var d := _sub(p, c)
	return [c[0] + d[0] * cos(by) - d[1] * sin(by), c[1] + d[0] * sin(by) + d[1] * cos(by)]


static func nearest_on(g: Dictionary, p: Array) -> Array:
	"""The point of a straight side or an arc nearest to p."""
	if g.kind == "arc":
		var c := circle_of(g.a, g.mid, g.b)
		var d := _sub(p, c.centre)
		var far := maxf(_size(d), 1e-12)
		return [c.centre[0] + d[0] / far * c.radius, c.centre[1] + d[1] / far * c.radius]
	var along := _sub(g.b, g.a)
	var t: float = clampf(((p[0] - g.a[0]) * along[0] + (p[1] - g.a[1]) * along[1]) / (along[0] * along[0] + along[1] * along[1]), 0.0, 1.0)
	return [g.a[0] + along[0] * t, g.a[1] + along[1] * t]


static func without_point(outline: Array, spot: Dictionary) -> Dictionary:
	"""{outline, why}: a joint taken out, one straight side in place of the two that met there."""
	if spot.kind == "pole": return {"outline": outline, "why": "A curve keeps its points: drag one instead"}
	if spot.kind != "point": return {"outline": outline, "why": "Delete takes out a corner or a side"}
	if spot.uses.size() != 2: return {"outline": outline, "why": "That is an open end: drag it onto the other one, or Return closes the outline"}
	var first: int = mini(spot.uses[0][0], spot.uses[1][0])
	var second: int = maxi(spot.uses[0][0], spot.uses[1][0])
	if outline[first].kind in ["kept", "curve"] or outline[second].kind in ["kept", "curve"]:
		return {"outline": outline, "why": "A curve ends there: drag the point instead"}
	var far := []
	for use in spot.uses: far.append(outline[use[0]]["b" if use[1] == "a" else "a"])
	if first == second or near(far[0], far[1]) or _loop_size(outline, first) <= 3 and outline.all(func(g): return g.kind == "line"):
		return {"outline": outline, "why": "An outline needs at least three sides"}
	var out := outline.duplicate(true)
	var line := {"kind": "line", "a": far[0].duplicate(), "b": far[1].duplicate()}
	var keeps := first if outline[first].kind == "line" else second
	if outline[keeps].has("was") and outline[keeps].kind == "line": line["was"] = outline[keeps].was
	out[first] = line
	out.remove_at(second)
	return {"outline": out, "why": ""}


static func _loop_size(outline: Array, i: int) -> int:
	return loops(outline).filter(func(l): return l.has(i)).map(func(l): return l.size()).max()


static func without_side(outline: Array, i: int) -> Array:
	var out := outline.duplicate(true)
	out.remove_at(i)
	return out


static func open_ends(outline: Array) -> Array:
	return joints(outline).filter(func(j): return j.uses.size() == 1)


static func loops(outline: Array) -> Array:
	"""The lines that hang together, as lists of their numbers."""
	var home := range(outline.size())
	for joint in joints(outline):
		for use in joint.uses.slice(1):
			var was: int = home[use[0]]
			for i in home.size():
				if home[i] == was: home[i] = home[joint.uses[0][0]]
	var out := {}
	for i in home.size(): out.get_or_add(home[i], []).append(i)
	return out.values()


static func closers(outline: Array, axis) -> Array:
	"""The straight lines that would close an open outline: each end to the nearest other, or, when those would cross it,
	as Revolve closes a drawing, down to the centre line."""
	var left := open_ends(outline).map(func(j): return j.at)
	var made := []
	while left.size() > 1:
		var best := 1
		for k in range(1, left.size()):
			if _size(_sub(left[k], left[0])) < _size(_sub(left[best], left[0])): best = k
		made.append({"kind": "line", "a": left[0].duplicate(), "b": left[best].duplicate()})
		left.remove_at(best)
		left.remove_at(0)
	if axis == null or problem(outline + made, axis) == "": return made
	var down := []
	for c in Shape.closing_lines(_drawing(outline), _axis(axis)):
		var pair := []
		for q in c:                    # closing_lines works in Vector3: take the exact end back
			var own := open_ends(outline).filter(func(j): return Vector2(j.at[0], j.at[1]).distance_to(Vector2(q.x, q.y)) < 0.01)
			pair.append(own[0].at.duplicate() if not own.is_empty() else [q.x, axis])
		down.append({"kind": "line", "a": pair[0], "b": pair[1]})
	return down


# ---------------- can it be made ----------------
static func path(g: Dictionary) -> PackedVector2Array:
	"""A line as points close enough to draw and to check."""
	var out := PackedVector2Array()
	match String(g.kind):
		"line": out.append_array([Vector2(g.a[0], g.a[1]), Vector2(g.b[0], g.b[1])])
		"arc":
			var c := circle_of(g.a, g.mid, g.b)
			if c.is_empty(): return PackedVector2Array([Vector2(g.a[0], g.a[1]), Vector2(g.b[0], g.b[1])])
			var turn := _sweep(g, c.centre)
			var steps := maxi(4, ceili(absf(turn) / TAU * 64.0))
			for k in steps + 1:
				var p: Array = g.a if k == 0 else g.b if k == steps else _round(g.a, c.centre, turn * k / steps)
				out.append(Vector2(p[0], p[1]))
		"circle":
			for k in 65: out.append(Vector2(g.centre[0], g.centre[1]) + Vector2.from_angle(TAU * (k % 64) / 64.0) * g.radius)
		"curve": out = _curve(g)
		"kept":
			for p in g.points: out.append(Vector2(p[0], p[1]))
	return out


static func _curve(g: Dictionary) -> PackedVector2Array:
	"""A B-spline by its control points and FreeCAD's knots."""
	var degree: int = g.get("degree", 3)
	var out := PackedVector2Array()
	if g.get("closed", false):
		var ring := PackedVector3Array()
		for p in g.poles: ring.append(Vector3(p[0], p[1], 0))
		for q in Profiles.periodic_bspline_points(ring): out.append(Vector2(q.x, q.y))
		return out
	var knots := PackedFloat64Array()
	for k in g.knots.size():
		for _m in g.mults[k]: knots.append(g.knots[k])
	var n: int = g.poles.size()
	for s in range(degree, n):
		if knots[s + 1] - knots[s] < 1e-12: continue
		for step in 17:
			if step == 16 and s < n - 1: continue
			var u := lerpf(knots[s], knots[s + 1], step / 16.0)
			var d := []
			for j in degree + 1: d.append(Vector2(g.poles[j + s - degree][0], g.poles[j + s - degree][1]))
			for r in range(1, degree + 1):
				for j in range(degree, r - 1, -1):
					var lo := knots[j + s - degree]
					d[j] = d[j - 1].lerp(d[j], (u - lo) / (knots[j + 1 + s - r] - lo))
			out.append(d[degree])
	return out


static func problem(outline: Array, axis) -> String:
	"""Why a closed outline can't be made, in words; "" when it can."""
	var paths := outline.map(func(g): return path(g))
	for g in outline:
		if (g.kind in ["line", "arc"] and near(g.a, g.b)) or (g.kind == "circle" and g.radius <= EPS): return TOO_SHORT
		if g.kind == "arc" and absf(offset_of(g, g.mid)) <= EPS: return "An arc's middle can't be in line with its ends"
	if axis != null:
		var lo := INF
		var hi := -INF
		for p in paths:
			for q in p: lo = minf(lo, q.y); hi = maxf(hi, q.y)
		if lo < axis - 0.001 and hi > axis + 0.001: return OVER_AXIS
		if hi - lo <= EPS: return "The outline would lie along its centre line"
	for i in outline.size():
		if outline[i].kind == "curve" and _meet(paths[i], paths[i], [], true): return CROSSES
		for j in range(i + 1, outline.size()):
			var shared := []
			for p in ends(outline[i]):
				for q in ends(outline[j]):
					if near(value(outline[i], p), value(outline[j], q)): shared.append(value(outline[i], p))
			if _meet(paths[i], paths[j], shared, false): return CROSSES
	return ""


static func _meet(p: PackedVector2Array, q: PackedVector2Array, shared: Array, own: bool) -> bool:
	"""Whether two lines meet anywhere but at the ends they share."""
	var ends_ := shared.map(func(s): return Vector2(s[0], s[1]))
	var closed := p[0].distance_to(p[-1]) <= 0.001
	for i in range(1, p.size()):
		var reach := Rect2(p[i - 1], Vector2.ZERO).expand(p[i]).grow(0.001)
		for j in range(i + 2 if own else 1, q.size()):
			if own and closed and i == 1 and j == q.size() - 1: continue
			if not reach.intersects(Rect2(q[j - 1], Vector2.ZERO).expand(q[j]).grow(0.001)): continue
			var hits := Geometry2D.get_closest_points_between_segments(p[i - 1], p[i], q[j - 1], q[j])
			var gap := hits[0].distance_to(hits[1])
			if gap <= 0.001 and not ends_.any(func(s): return s.distance_to(hits[0]) <= 0.01): return true
			if gap <= 0.001 and _run_together(p[i - 1], p[i], q[j - 1], q[j]): return true
	return false


static func _run_together(a: Vector2, b: Vector2, c: Vector2, d: Vector2) -> bool:
	"""Two straight pieces lying on each other for more than a point."""
	var way := (b - a).normalized()
	if absf(way.cross((d - c).normalized())) > 1e-4 or absf(way.cross(c - a)) > 0.001: return false
	var lo := maxf(0.0, minf((c - a).dot(way), (d - a).dot(way)))
	return minf((b - a).length(), maxf((c - a).dot(way), (d - a).dot(way))) - lo > 0.01


# ---------------- numbers after a change ----------------
static func renumbered(before: Array, after: Array, count: int) -> Dictionary:
	"""{outline, count}: `after` as FreeCAD's sketch will number it once the change is made: lines that stay keep their
	order, a line taken out (and a curve's control points with it) closes the gap, new ones go at the end."""
	var stays := after.filter(func(g): return g.has("was")).map(func(g): return int(g.was))
	var gone := []
	for g in before:
		if g.has("was") and not stays.has(int(g.was)): gone.append_array([int(g.was)] + g.get("parts", []).map(func(p): return int(p)))
	var out := after.duplicate(true)
	var next := count - gone.size()
	for g in out:
		g.erase("of")
		if g.has("was"):
			var was := int(g.was)
			g.was = was - gone.filter(func(k): return k < was).size()
			if g.has("parts"): g.parts = g.parts.map(func(p): return int(p) - gone.filter(func(k): return k < int(p)).size())
		else:
			g["was"] = next
			next += 1
	return {"outline": out, "count": next}


static func sent(outline: Array) -> Array:
	"""What the action says of each line (worker/edit_drawing.py reads these fields)."""
	var says := {"line": ["a", "b"], "arc": ["a", "mid", "b"], "circle": ["centre", "radius"], "curve": ["poles"], "kept": []}
	return outline.map(func(g):
		var one := {"kind": g.kind}
		for k in says[g.kind] + ["was", "of"]:
			if g.has(k): one[k] = g[k].duplicate(true) if g[k] is Array else int(g[k]) if k in ["was", "of"] else g[k]
		return one)


# ---------------- the solid, in the outline's own frame (u, v, height) ----------------
static func _drawing(outline: Array) -> Dictionary:
	var strokes := []
	for g in outline:
		var pts := PackedVector3Array()
		for q in path(g): pts.append(Vector3(q.x, q.y, 0))
		strokes.append({"id": "", "on": "", "n": Vector3(0, 0, 1), "pts": pts})
	return {"ids": [], "on": "", "n": Vector3(0, 0, 1), "p": Vector3.ZERO, "strokes": strokes}


static func _axis(v: float) -> Dictionary:
	return {"point": Vector3(0, v, 0), "dir": Vector3(1, 0, 0)}


static func areas(outline: Array, axis) -> Array:
	"""What the outline closes in: a loop inside another is a hole in it."""
	var lines := []
	for s in _drawing(outline).strokes: lines.append({"a": s.pts[0], "b": s.pts[-1], "pts": s.pts})
	var out := []
	for face in Regions.all_faces(lines, Vector3(0, 0, 1)):
		if face.tris.size() < 3: continue
		var q: Vector3 = Shape._inside(face.tris)
		var round_ := 0
		for loop in loops(outline):
			var crossed := 0
			for i in loop:
				var p := path(outline[i])
				for k in range(1, p.size()):
					if (p[k - 1].y > q.y) != (p[k].y > q.y) \
							and q.x < p[k - 1].x + (q.y - p[k - 1].y) / (p[k].y - p[k - 1].y) * (p[k].x - p[k - 1].x): crossed += 1
			round_ += crossed % 2
		if round_ % 2 == 0: continue
		face["inside"] = q
		face["side"] = 1 if axis == null else Shape.side_of(q, Vector3(0, 0, 1), _axis(axis))
		out.append(face)
	return out


static func solid(outline: Array, drawing: Dictionary, axis, facets := Shape.STEPS) -> Dictionary:
	"""The outline spun or pulled as `drawing` says ({spin: {angle, way}} or {pull: [from, to]}): {tris, edges, volume}
	in the outline's own frame; {} when nothing is closed in. z: whether its frame's height is the sketch's (1) or its opposite (-1)."""
	var parts := areas(outline, axis)
	if parts.is_empty(): return {}
	if drawing.has("spin"):
		var degrees: float = float(drawing.spin.angle) * float(drawing.spin.way)
		var made := Shape.solid(parts, Vector3(0, 0, 1), _axis(axis), degrees, facets)
		return {"tris": made.tris, "edges": made.edges, "volume": Shape.volume(parts, _axis(axis), degrees)}
	var z := float(drawing.get("z", 1.0))
	var span := [float(drawing.pull[0]) * z, float(drawing.pull[1]) * z]
	var low := Vector3(0, 0, minf(span[0], span[1]))
	var deep := absf(span[1] - span[0])
	var tris := PackedVector3Array()
	var volume := 0.0
	for area in parts:
		var foot := PackedVector3Array()
		for p in area.tris: foot.append(p + low)
		tris.append_array(Geo.prism(foot, Vector3(0, 0, 1), deep))
		volume += area.area * deep
	return {"tris": tris, "edges": Geo.feature_edges(tris), "volume": volume}

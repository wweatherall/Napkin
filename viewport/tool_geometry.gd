extends RefCounted
## Pure geometry shared by tools, inference and main.gd (T88 step 0): units, rounding for ops, plane bases,
## prisms, feature edges, reflections. No state and no scene: every function is static. main.gd keeps wrappers
## under the old names (`Main.m2g`, `Main._rect_pts`, ...) while its other consumers move here.
##
## Never references Main. Rounds op coordinates (`arr3`) to 0.001 mm.
## Entry points: m2g, g2m, arr3, plane_basis, prism, feature_edges, reflect_tris.
## Model space is Z-up millimetres; Godot is Y-up metres.
## The window's triangles wind clockwise seen from outside, the other way from FreeCAD's: outward is (c - a) x (b - a).

const PLANE_MM := 0.01          # a face whose corners leave its plane by more than this is curved (`flat`, T282)
const AXIS_TANGENT_TOL := 1e-3  # |normal · axis| <= tol treats a world axis as tangent to a planar face (I174)


static func m2g(p: Vector3) -> Vector3:
	return Vector3(p.x, p.z, -p.y) * 0.001


static func g2m(p: Vector3) -> Vector3:
	return Vector3(p.x, -p.z, p.y) * 1000.0


static func n_g2m(n: Vector3) -> Vector3:
	return Vector3(n.x, -n.z, n.y)


static func r3(x: float) -> float:
	return snappedf(x, 0.001)


static func arr3(v: Vector3) -> Array:
	return [r3(v.x), r3(v.y), r3(v.z)]


static func point3(v: Vector3) -> Array:
	"""A drawing point for an op: exact, never rounded to 0.001 mm (H900).
	Rounding moves an arc's midpoint off its radius and tangent, tilts points off a sloped plane,
	and breaks a shape that caught another drawing's end."""
	return [v.x, v.y, v.z]


static func dir3(n: Vector3) -> Array:
	"""A unit direction for an op: clean_normal's, unrounded to 0.001 (H473; arr3 tilts a face's normal by up to 0.018 mm)."""
	var c := clean_normal(n)
	return [c.x, c.y, c.z]


static func project_on_plane(point: Vector3, origin: Vector3, normal: Vector3) -> Vector3:
	return point - normal * (point - origin).dot(normal)


static func face_ref(body: String, normal: Vector3, point: Vector3, round_point := true) -> Dictionary:
	var p := arr3(point) if round_point else point3(point)
	var out := {"normal": dir3(normal), "point": p}
	if body != "": out["body"] = body
	return out


static func on_touch(plane: Dictionary, touch: Dictionary) -> Dictionary:
	"""A run of drawings on a curved face's tangent plane names where the plane touches: `plane` with that, or as it was."""
	if plane.has("on") and not touch.is_empty(): plane["on"]["touch"] = arr3(touch["point"])
	return plane


static func plane_ref(origin: Vector3, normal: Vector3, on := "", xdir := Vector3.ZERO) -> Dictionary:
	if on != "":
		return {"on": face_ref(on, normal, origin, false)}
	var out := {"origin": point3(origin), "normal": dir3(normal)}
	if xdir != Vector3.ZERO:
		var x := project_on_plane(xdir, Vector3.ZERO, clean_normal(normal))
		if x.length_squared() > 1e-12:
			x = x.normalized()
			out["xdir"] = [x.x, x.y, x.z]
	return out


static func clean_normal(n: Vector3) -> Vector3:
	var c := [n.x, n.y, n.z]
	for i in 3:
		if absf(c[i]) < 1e-3:
			c[i] = 0.0
		elif absf(absf(c[i]) - 1.0) < 1e-3:
			c[i] = signf(c[i])
	var v := Vector3(c[0], c[1], c[2]).normalized()
	return Vector3(snappedf(v.x, 1e-6), snappedf(v.y, 1e-6), snappedf(v.z, 1e-6))


static func plane_basis(n: Vector3) -> Array:
	# must match worker/replay.py plane_from()
	var x: Vector3
	if absf(n.z) > 0.9:
		x = Vector3(1, 0, 0)
	else:
		x = Vector3(0, 0, 1).cross(n).normalized()
	x = (x - n * x.dot(n)).normalized()
	return [x, n.cross(x)]


## The two model axes a plane's grid runs along: the ones other than the axis the plane faces most (z when two tie, so a
## 45° slope keeps its red and green lines). The snap and the grid drawn both take them from here, so a crossing you see
## is a point you can hit, on a tilted plane too.
static func grid_axes(n: Vector3) -> Array[int]:
	var a := n.abs()
	var most := 2 if a.z >= maxf(a.x, a.y) - 1e-4 else (1 if a.y >= a.x - 1e-4 else 0)
	var out: Array[int] = []
	for i in 3:
		if i != most: out.append(i)
	return out


static func rect_points(origin: Vector3, x: Vector3, y: Vector3, du: float, dv: float) -> PackedVector3Array:
	return PackedVector3Array([origin, origin + x * du, origin + x * du + y * dv, origin + y * dv])


static func edge_key(p: Vector3, q: Vector3) -> String:
	var a := "%.2f,%.2f,%.2f" % [p.x, p.y, p.z]
	var b := "%.2f,%.2f,%.2f" % [q.x, q.y, q.z]
	return a + "|" + b if a < b else b + "|" + a


static func flat(tris: PackedVector3Array, normal: Vector3, point: Vector3) -> bool:
	"""Whether every corner lies on the plane through `point` square to `normal`, within PLANE_MM: a FreeCAD face is
	curved otherwise (T282). Angles between thin triangles far from the origin are float noise; distances aren't."""
	var n := normal.normalized()
	var d := n.dot(point)
	for p in tris:
		if absf(n.dot(p) - d) > PLANE_MM: return false
	return true


static func box_of(points: PackedVector3Array) -> AABB:
	if points.is_empty(): return AABB()
	var box := AABB(points[0], Vector3.ZERO)
	for p in points: box = box.expand(p)
	return box


static func inside(tris: PackedVector3Array, p: Vector3) -> bool:
	"""Whether `p` is in the solid these triangles close round, not on its surface: a line both ways from it goes out
	through an odd number of them."""
	const CLEAR_MM := 0.05
	const WAY := Vector3(0.5377, 0.2691, 0.7990)     # square to nothing drawn, so it doesn't run along a face or an edge
	for way in [WAY, -WAY]:
		var through := 0
		for i in range(0, tris.size(), 3):
			var hit: Variant = Geometry3D.ray_intersects_triangle(p, way, tris[i], tris[i + 1], tris[i + 2])
			if hit == null: continue
			if (hit as Vector3).distance_to(p) < CLEAR_MM: return false
			through += 1
		if through % 2 == 0: return false
	return true


static func feature_edges(tris: PackedVector3Array) -> PackedVector3Array:
	var edges := {}
	for i in range(0, tris.size(), 3):
		var a := tris[i]; var b := tris[i + 1]; var c := tris[i + 2]
		var n := (b - a).cross(c - a).normalized()
		for e in [[a, b], [b, c], [c, a]]:
			var k := edge_key(e[0], e[1])
			if not edges.has(k):
				edges[k] = [e[0], e[1], []]
			edges[k][2].append(n)
	var out := PackedVector3Array()
	for k in edges:
		var ns: Array = edges[k][2]
		var feat := ns.size() == 1
		if not feat:
			for j in range(1, ns.size()):
				if absf(ns[0].dot(ns[j])) < 0.9998:
					feat = true
		if feat:
			out.append_array([edges[k][0], edges[k][1]])
	return out


static func unique_verts(tris: PackedVector3Array) -> PackedVector3Array:
	var seen := {}
	var out := PackedVector3Array()
	for p in tris:
		var k := "%.1f,%.1f,%.1f" % [p.x, p.y, p.z]
		if not seen.has(k):
			seen[k] = true
			out.append(p)
	return out


static func prism(tris: PackedVector3Array, n: Vector3, d: float) -> PackedVector3Array:
	var o := n * d
	return prism_by(tris, func(_p: Vector3) -> Vector3: return o)


static func prism_by(tris: PackedVector3Array, offset: Callable) -> PackedVector3Array:
	"""A face swept out: each corner moves by offset(corner) (the same for a square end, its own for a sloped one)."""
	var out := PackedVector3Array()
	var edges := {}
	for i in range(0, tris.size(), 3):
		var a := tris[i]; var b := tris[i + 1]; var c := tris[i + 2]
		out.append_array([a, b, c, a + offset.call(a), b + offset.call(b), c + offset.call(c)])
		for e in [[a, b], [b, c], [c, a]]:
			var k := edge_key(e[0], e[1])
			edges[k] = [e[0], e[1], edges.get(k, [0, 0, 0])[2] + 1]
	for k in edges:
		if edges[k][2] == 1:
			var p: Vector3 = edges[k][0]; var q: Vector3 = edges[k][1]
			var po: Vector3 = p + offset.call(p); var qo: Vector3 = q + offset.call(q)
			out.append_array([p, q, qo, p, qo, po])
	return out


static func prism_marks(size: int, face: int, foot: float) -> PackedVector2Array:
	"""For each corner of a `prism` of `size` corners over a face of `face` corners: how far up it is (0 the footprint, 1
	the moving face) and its strength in walls: `foot` for the footprint, 1 the walls, 2 the moving face (T578)."""
	var out := PackedVector2Array()
	for i in range(0, face, 3):
		for k in 3: out.append(Vector2(0, foot))
		for k in 3: out.append(Vector2(1, 2))
	for i in range(face * 2, size, 6):                    # a wall: foot, foot, top, foot, top, top
		for up in [0, 0, 1, 0, 1, 1]: out.append(Vector2(up, 1))
	return out


static func prism_rim(prism_tris: PackedVector3Array, face: int) -> PackedVector3Array:
	"""The moving face's outline, as segments: the top edge of each wall."""
	var out := PackedVector3Array()
	for i in range(face * 2, prism_tris.size(), 6): out.append_array([prism_tris[i + 2], prism_tris[i + 5]])
	return out


static func axis_vector(ax: int) -> Vector3:
	return [Vector3(1, 0, 0), Vector3(0, 1, 0), Vector3(0, 0, 1)][ax]


static func push_usable_axes(normal: Vector3, tol := AXIS_TANGENT_TOL) -> Array[int]:
	"""World axes (0=red, 1=green, 2=blue) that cross a planar face of `normal`, or [] when the face is already
	axis-aligned (its only through axis already matches ordinary perpendicular Push/Pull; I174)."""
	var empty: Array[int] = []
	if normal.length_squared() < 1e-12:
		return empty
	var n := normal.normalized()
	var through: Array[int] = []
	for i in 3:
		if absf(n[i]) > tol:
			through.append(i)
	return through if through.size() > 1 else empty


static func reflect_point(q: Vector3, p: Vector3, n: Vector3) -> Vector3:
	return q - n * (2.0 * (q - p).dot(n))


static func reflect_tris(tris: PackedVector3Array, p: Vector3, n: Vector3) -> PackedVector3Array:
	"""Mirror across any plane (T27). Each triangle's winding flips, so normals stay pointing out."""
	var out := PackedVector3Array()
	for i in range(0, tris.size(), 3):
		out.append(reflect_point(tris[i], p, n)); out.append(reflect_point(tris[i + 2], p, n)); out.append(reflect_point(tris[i + 1], p, n))
	return out


static func mirror_triangles(tris: PackedVector3Array, ax: int, c: float) -> PackedVector3Array:
	var out := PackedVector3Array()
	for q in tris:
		var m := q
		m[ax] = 2.0 * c - q[ax]
		out.append(m)
	return out


## The snaps that are one exact point: a move, a line or the tape ends right on them.
const POINT_SNAPS := ["endpoint", "midpoint", "centre", "guide crossing", "intersection", "top", "bottom"]


static func radius_drag(ray: Dictionary, origin: Vector3, normal: Vector3, on: String, tol: float, snap: Callable, on_grid: Callable) -> Dictionary:
	"""Project a screen ray onto the drawing plane, snap, and fall back to the grid if it snapped onto the centre."""
	var d: Vector3 = ray["direction"]
	var den := d.dot(normal)
	if absf(den) < 1e-6: return {}
	var o: Vector3 = ray["origin"]
	var hit := {"hit": true, "point": o + d * ((origin - o).dot(normal) / den), "normal": normal, "body": on, "rect": ""}
	var p: Dictionary = snap.call(hit)
	var v: Vector3 = p["point"] - origin
	v -= normal * v.dot(normal)
	# A snap to the centre cannot make a shape; follow the grid/cursor, as Rectangle does for zero sides.
	if p.get("snap", "grid") != "grid" and v.length() < tol:
		p = on_grid.call(hit)
		v = p["point"] - origin
		v -= normal * v.dot(normal)     # the grid rounds in world axes: keep the radius in the plane
	return {"pick": p, "v": v, "radius": v.length(), "point_snap": p.get("snap", "") in ["endpoint", "midpoint", "on edge"]}

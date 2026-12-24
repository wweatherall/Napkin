extends RefCounted
## A curved face as the window's mesh shows it: is the face under a pick curved, and where on the true surface a
## cylinder's pick belongs (H414, H806).
##
## Asked on every pointer move, so it reads only the FreeCAD face under the point, by the mesh's face runs (T282,
## `pres.mesh_runs`): grouping a whole board's triangles took 450 ms on William's curved board (22,818 of them).
## Entry points: curved, pick.
const Geo := preload("res://tool_geometry.gd")
const SelectionView := preload("res://selection_view.gd")

const UNDER_MM := 0.101      # physics picks can lie slightly outside the display mesh, within FreeCAD's 0.1 mm of it
const FACING := 0.866        # a pick's normal and its facet's: within 30 degrees
const GROUP_MAX := 2000      # triangles grouped into facets at most: ~40 ms, once a mesh; no cylinder's side has more

var _tris := PackedVector3Array()
var _edges := PackedVector3Array()
var _runs := PackedInt32Array()
var _starts := PackedInt32Array()      # each run's first triangle
var _run_curved := {}                  # run -> bool
var _under := {}                       # the last question [points, n] and its triangles
var _facets: SelectionView.FaceRegions # the flat facets of run `_facets_of` (-1: of the whole mesh, a draft's)
var _facets_of := -2
var _features := {}


func curved(tris: PackedVector3Array, edges: PackedVector3Array, runs: PackedInt32Array, points: PackedVector3Array,
		n: Vector3, tri := -1) -> bool:
	"""Whether any of `points` lies on a curved face looking along `n`. `tri`: the triangle a ray hit there, if known."""
	_read(tris, edges, runs)
	for i in _triangles_under(points, n, tri):
		if _starts.is_empty():
			var index := _facet_at(points, n, -1)
			if index >= 0 and not _smooth_neighbours(index).is_empty(): return true
			return false
		if _is_curved(_run_of(i)): return true
	return false


func pick(tris: PackedVector3Array, edges: PackedVector3Array, runs: PackedInt32Array, point: Vector3, n: Vector3,
		tri := -1) -> Dictionary:
	"""The point and normal on a cylinder's true surface under a pick, or {} on any other face."""
	_read(tris, edges, runs)
	var under := _triangles_under([point], n, tri)
	if under.is_empty(): return {}
	var run := -1 if _starts.is_empty() else _run_of(under[0])
	if run >= 0 and not _is_curved(run): return {}
	var index := _facet_at([point], n, run)
	if index < 0: return {}
	var face := _facets.faces[index]
	for found in _smooth_neighbours(index):
		var neighbor := _facets.faces[found[0]]
		# Adjacent cylinder facets share a generator. In the section
		# perpendicular to it their two chords determine the circle.
		var edge: Array = _facets.segments[found[1]]
		var a: Vector3 = edge[0]
		var axis: Vector3 = (edge[1] - a).normalized()
		var u := _chord(face.tris, a, axis)
		var v := _chord(neighbor.tris, a, axis)
		var cross := u.cross(v)
		if cross.length_squared() < 1e-10: continue
		var center := (v.cross(cross) * u.length_squared() + cross.cross(u) * v.length_squared()) / (2.0 * cross.length_squared())
		var radial := (point - a).slide(axis) - center
		var normal := radial.normalized()
		if normal.dot(n) < 0: normal = -normal
		var correction := center.length() - radial.length()
		if absf(correction) <= UNDER_MM and normal.dot(n) > FACING:
			return {"point": point + correction * radial.normalized(), "normal": normal}
	return {}


func _read(tris: PackedVector3Array, edges: PackedVector3Array, runs: PackedInt32Array) -> void:
	"""Forget what the last mesh said, when this is another."""
	if tris == _tris and edges == _edges and runs == _runs: return
	_tris = tris
	_edges = edges
	_runs = runs
	_starts = PackedInt32Array()
	var sum := 0
	for count in runs:
		_starts.append(sum)
		sum += count
	if sum != tris.size() / 3: _starts.clear()      # no FreeCAD faces for this mesh: a draft's, or an older worker's
	_run_curved = {}
	_under = {}
	_facets = null
	_facets_of = -2


func _run_of(tri: int) -> int:
	return _starts.bsearch(tri, false) - 1


func _is_curved(run: int) -> bool:
	if not _run_curved.has(run):
		var i := _starts[run] * 3
		var corners := _tris.slice(i, i + _runs[run] * 3)
		# its plane is its largest triangle's of the first few: a sliver's normal is noise
		var normal := Vector3.ZERO
		for j in range(0, mini(corners.size(), 60), 3):
			var cross := (corners[j + 2] - corners[j]).cross(corners[j + 1] - corners[j])
			if cross.length_squared() > normal.length_squared(): normal = cross
		_run_curved[run] = not Geo.flat(corners, normal, corners[0])
	return _run_curved[run]


func _triangles_under(points: PackedVector3Array, n: Vector3, tri: int) -> PackedInt32Array:
	"""The triangles that `points` lie on, facing along `n`; just the ray's own when it is one of them."""
	if tri >= 0 and tri * 3 + 2 < _tris.size() and _is_under(tri * 3, points, n): return PackedInt32Array([tri])
	if _under.get("points") == points and _under.get("n") == n: return _under.tris
	var found := PackedInt32Array()
	var box := AABB(points[0], Vector3.ZERO) if not points.is_empty() else AABB()
	for p in points: box = box.expand(p)
	var low := box.position - Vector3.ONE * UNDER_MM
	var high := box.end + Vector3.ONE * UNDER_MM
	for i in range(0, _tris.size() if not points.is_empty() else 0, 3):
		var a := _tris[i]; var b := _tris[i + 1]; var c := _tris[i + 2]
		if a.x > high.x and b.x > high.x and c.x > high.x or a.x < low.x and b.x < low.x and c.x < low.x \
			or a.y > high.y and b.y > high.y and c.y > high.y or a.y < low.y and b.y < low.y and c.y < low.y \
			or a.z > high.z and b.z > high.z and c.z > high.z or a.z < low.z and b.z < low.z and c.z < low.z: continue
		if _is_under(i, points, n): found.append(i / 3)
	_under = {"points": points, "n": n, "tris": found}
	return found


func _is_under(i: int, points: PackedVector3Array, n: Vector3) -> bool:
	var a := _tris[i]
	var out := (_tris[i + 2] - a).cross(_tris[i + 1] - a).normalized()       # clockwise from outside
	if n.dot(out) < FACING: return false
	for p in points:
		if absf((p - a).dot(out)) < UNDER_MM \
			and Geometry3D.ray_intersects_triangle(p + n, -n, a, _tris[i + 1], _tris[i + 2]) != null: return true
	return false


func _facet_at(points: PackedVector3Array, n: Vector3, run: int) -> int:
	"""The index of the flat facet of `run` that the first of `points` lying on one is on, or -1."""
	if _facets_of != run:
		_facets_of = run
		var corners := _tris if run < 0 else _tris.slice(_starts[run] * 3, (_starts[run] + _runs[run]) * 3)
		_facets = SelectionView.FaceRegions.new(corners, _edges) if corners.size() <= GROUP_MAX * 3 else null
		_features = {}
		if _facets != null:
			for i in range(0, _edges.size(), 2): _features[Geo.edge_key(_edges[i], _edges[i + 1])] = true
	if _facets == null: return -1
	for p in points:
		var index := -1
		var best := UNDER_MM
		for i in _facets.faces.size():
			var facet := _facets.faces[i]
			if n.dot(facet.normal) < FACING: continue
			var dist := absf((p - facet.point).dot(facet.normal))
			if dist >= best: continue
			var corners: PackedVector3Array = facet.tris
			for j in range(0, corners.size(), 3):
				if Geometry3D.ray_intersects_triangle(p + n, -n, corners[j], corners[j + 1], corners[j + 2]) != null:
					index = i
					best = dist
					break
		if index >= 0: return index
	return -1


func _smooth_neighbours(index: int) -> Array:
	"""[neighbour index, shared edge key] across each smooth (not drawn) edge where the face turns a little."""
	var found := []
	var face := _facets.faces[index]
	for key in face.edges:
		if _features.has(key): continue
		for other in _facets.by_edge[key]:
			if other == index: continue
			var dot: float = face.normal.dot(_facets.faces[other].normal)
			if dot >= 0.85 and dot <= 0.999999: found.append([other, key])
	return found


static func _chord(tris: PackedVector3Array, a: Vector3, axis: Vector3) -> Vector3:
	var longest := Vector3.ZERO
	for vertex in tris:
		var chord := (vertex - a).slide(axis)
		if chord.length_squared() > longest.length_squared(): longest = chord
	return longest

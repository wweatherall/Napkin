extends RefCounted
## The outline of a round board (H855, T609): a ball or a dowel has no edge at its side, so the line there is drawn
## where its surface turns away from you, which changes as you look round it.
##
## `rims` lists a mesh's edges inside its curved faces, each with the directions of the two facets beside it.
## Presenter.board_lines puts them in the same mesh as the board's own edges, and line.gdshaderinc's `line_rim_position` shows,
## each frame, only those with one facet facing the camera and the other not: same colour, width, wave and hiding.
## Entry points: rims, count.
const Geo := preload("res://tool_geometry.gd")

const FLAT_DOT := 0.99999        # facets this alike (0.26 degrees) are one flat piece split in two
const SMOOTH_DOT := 0.8          # a draft has no FreeCAD faces to go by: past 37 degrees it's a corner, not a curve
const SMALL_M := 0.03            # a face under 30 mm (a rounded corner's 1,000 triangles) leaves out its rim edges ...
const SMALL_PX := 4.0            # ... while it's under this many pixels across, where they are a dot at most
const WELD_M := Vector3(1e-5, 1e-5, 1e-5)     # corners this close are one (0.01 mm, as Geo.edge_key)


static func count(rim: Dictionary) -> int:
	return (rim.a as PackedVector3Array).size() if not rim.is_empty() else 0


static func rims(verts: PackedVector3Array, normals: PackedVector3Array, face_runs: PackedInt32Array,
		edges_mm: PackedVector3Array) -> Dictionary:
	"""{a, b, na, nb, far, small}: each rim edge's ends and its facets' outward normals, in the mesh's own space; the
	first `far` of them stay from afar, and the rest go once the board is so far that `small` metres are a pixel. {} when
	it has none. `face_runs`: triangles per FreeCAD face (T282), so flat faces cost nothing; without them (a draft) every
	triangle is looked at, and `edges_mm`, the edges already drawn, are left out."""
	var found := _none()
	var small := _none()
	var widest := 0.0
	var total := 0
	for n in face_runs: total += n
	if total == verts.size() / 3 and total > 0:
		var start := 0
		for n in face_runs:
			if n > 1 and _curved(normals, start, start + n):
				var size := _size(verts, start, start + n)
				widest = maxf(widest, size if size < SMALL_M else 0.0)
				_add(small if size < SMALL_M else found, verts, normals, start, start + n, PackedVector3Array())
			start += n
	elif _curved(normals, 0, verts.size() / 3):
		_add(found, verts, normals, 0, verts.size() / 3, edges_mm)
	var far: int = found.a.size()
	for part in small: found[part].append_array(small[part])
	if found.a.is_empty(): return {}
	found.far = far
	found.small = widest / SMALL_PX
	return found


static func _none() -> Dictionary:
	return {"a": PackedVector3Array(), "b": PackedVector3Array(), "na": PackedVector3Array(), "nb": PackedVector3Array()}


static func _size(verts: PackedVector3Array, from: int, to: int) -> float:
	var box := AABB(verts[from * 3], Vector3.ZERO)
	for i in range(from * 3, to * 3):
		box = box.expand(verts[i])
		if box.get_longest_axis_size() >= SMALL_M: break
	return box.get_longest_axis_size()


static func _curved(normals: PackedVector3Array, from: int, to: int) -> bool:
	if from >= to: return false
	var first := normals[from * 3]
	for t in range(from + 1, to):
		if first.dot(normals[t * 3]) < FLAT_DOT: return true
	return false


static func _add(found: Dictionary, verts: PackedVector3Array, normals: PackedVector3Array, from: int, to: int,
		edges_mm: PackedVector3Array) -> void:
	var ids := {}                # corner -> its number
	var open := {}               # an edge's two corner numbers in one -> the corner of the triangle seen first beside it
	for i in edges_mm.size() / 2:
		var p := Geo.m2g(edges_mm[2 * i]).snapped(WELD_M); var q := Geo.m2g(edges_mm[2 * i + 1]).snapped(WELD_M)
		if not ids.has(p): ids[p] = ids.size()
		if not ids.has(q): ids[q] = ids.size()
		open[_key(ids[p], ids[q])] = -1                  # drawn already
	var a := PackedVector3Array(); var b := PackedVector3Array()
	var na := PackedVector3Array(); var nb := PackedVector3Array()
	var c := PackedInt32Array([0, 0, 0])
	for t in range(from * 3, to * 3, 3):
		for k in 3:
			var p := verts[t + k].snapped(WELD_M)
			var id: int = ids.get(p, -1)
			if id < 0: id = ids.size(); ids[p] = id
			c[k] = id
		if c[0] == c[1] or c[1] == c[2] or c[2] == c[0]: continue
		for k in 3:
			var key := _key(c[k], c[(k + 1) % 3])
			var other: int = open.get(key, -2)
			if other == -2:
				open[key] = t + k
				continue
			if other < 0: continue
			open[key] = -1
			var here := normals[t]; var there := normals[other]
			var alike := here.dot(there)
			if alike > FLAT_DOT or alike < SMOOTH_DOT: continue
			# Only where the surface bulges: in a hollow (a hole's wall) what turns away is always behind something nearer.
			var p := verts[t + k]
			if (verts[t + (k + 2) % 3] - p).dot(there) >= 0.0: continue
			a.append(p); b.append(verts[t + (k + 1) % 3]); na.append(here); nb.append(there)
	found.a.append_array(a); found.b.append_array(b); found.na.append_array(na); found.nb.append_array(nb)


static func _key(i: int, j: int) -> int:
	return (i << 32) | j if i < j else (j << 32) | i

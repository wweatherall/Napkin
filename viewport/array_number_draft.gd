extends RefCounted
## T280 (G01): the draft of a row's Number typed in Properties (`array_number`, H292), drawn the moment it is typed.
## FreeCAD adds copies at the end of the row or deletes the last ones; a row made with ×N keeps its step, one made
## with /N keeps its span and spaces its boards again. The step is read from the boards on screen: the rigid move
## from the row's first board to its neighbour, checked against every board of the row. A row it can't read (one
## board, a gap, a moved copy, a polar /N) gets no draft and waits for FreeCAD as before.

const MATCH_MM := 0.5        # a board sits where the step puts it when its box is within this of the predicted box
const RIGID_MM := 0.05       # the same mesh turned: every vertex within this of where the step puts it
const Palette := preload("res://palette.gd")


## `members`: the row's boards, its first (`source`) among them; `was`: the Number shown; `triangles`: id -> mm tris.
static func predict(source: String, members: Array, was: int, number: int, new_ids: Array, distributed: bool,
		triangles: Callable) -> Dictionary:
	if number < 1 or number == was or not members.has(source) or members.size() != was or members.size() < 2:
		return {}
	var tris := {}
	for id in members:
		var t: PackedVector3Array = triangles.call(id)
		if t.is_empty(): return {}
		tris[id] = t
	var order := _row_order(source, members, tris)
	if order.is_empty(): return {}
	var step: Transform3D = order.step
	var boards: Array = order.boards
	var turning := not step.basis.is_equal_approx(Basis.IDENTITY)
	if distributed and turning: return {}        # a polar /N spaces its copies by its own rule (360° or not)
	if turning and step.basis.get_rotation_quaternion().get_angle() * (maxi(number, boards.size()) - 1) >= TAU - 1e-4:
		return {}                               # a turn of 360° or more: FreeCAD spreads the copies round the ring
	var src: PackedVector3Array = tris[source]
	var pieces := []
	var wave_bodies := []
	var all := PackedVector3Array()
	var kept := mini(number, boards.size())
	if distributed and number > 1:              # /N: the span stays, every copy moves to its new place
		var span: Vector3 = step.origin * float(boards.size() - 1)
		for i in range(1, kept):
			var by: Vector3 = span * (float(i) / (number - 1)) - step.origin * float(i)
			var moved := _shifted(tris[boards[i]], by)   # each copy's own mesh: a made-unique one keeps its cuts
			pieces.append(_piece(moved, boards[i], true, boards[i], by))
			wave_bodies.append(boards[i]); all.append_array(moved)
	if number > boards.size():
		if new_ids.size() != number - boards.size(): return {}
		var place := Transform3D.IDENTITY
		if not distributed:
			for i in boards.size(): place = step * place
		for k in new_ids.size():
			var copy: PackedVector3Array
			var by := Vector3.ZERO
			if distributed:
				by = step.origin * float(boards.size() - 1) * (float(boards.size() + k) / (number - 1))
				copy = _shifted(src, by)
			else:
				copy = place * src
				by = place.origin
				place = step * place
			pieces.append(_piece(copy, new_ids[k], false, "" if turning else source, by))
			wave_bodies.append(new_ids[k]); all.append_array(copy)
	for i in range(kept, boards.size()):
		pieces.append({"body_id": boards[i], "remove": true})
	var origin: Vector3
	if all.is_empty():                          # only deletions: the wave runs over the boards going away
		for i in range(kept, boards.size()):
			all.append_array(tris[boards[i]])
			wave_bodies.append(boards[i])
		origin = all[0]
	else:
		origin = _box(all).get_center()
	return {"pieces": pieces, "wave": {"origin": origin, "tris": all, "is_new": number > boards.size(),
		"bodies": wave_bodies, "attach": "drafts"}}


static func _row_order(source: String, members: Array, tris: Dictionary) -> Dictionary:
	"""The row's boards in order and its step, or {} when no one reading fits every board: the source's nearest
	neighbours (both, when a closed ring makes them tie) each tried as the second board."""
	var centre: Vector3 = _box(tris[source]).get_center()
	var nearest := INF
	for id in members:
		if id != source: nearest = minf(nearest, _box(tris[id]).get_center().distance_to(centre))
	var found := {}
	for id in members:
		if id == source or _box(tris[id]).get_center().distance_to(centre) > nearest + MATCH_MM: continue
		var step := _rigid_step(tris[source], tris[id])
		if step.is_empty(): continue
		var boards := _walk(source, members, tris, step.t)
		if boards.is_empty(): continue
		if not found.is_empty(): return {}      # two readings fit: which end grows is a guess
		found = {"boards": boards, "step": step.t}
	return found


static func _walk(source: String, members: Array, tris: Dictionary, step: Transform3D) -> Array:
	var boards := [source]
	var place := step
	for k in range(1, members.size()):
		var want := _box(place * tris[source])
		var hit := ""
		for id in members:
			if not boards.has(id) and _same_box(_box(tris[id]), want): hit = id
		if hit == "": return []
		boards.append(hit)
		place = step * place
	return boards


static func _rigid_step(a: PackedVector3Array, b: PackedVector3Array) -> Dictionary:
	"""The rigid move taking mesh `a` to mesh `b`: from three of their matching vertices when the meshes match vertex
	for vertex, else the move between their boxes when the boxes are the same size."""
	if a.size() == b.size() and a.size() >= 3:
		var ia := _spread(a)
		if not ia.is_empty():
			var fa := _frame(a[ia[0]], a[ia[1]], a[ia[2]])
			var fb := _frame(b[ia[0]], b[ia[1]], b[ia[2]])
			var t := fb * fa.affine_inverse()
			var fits := true
			for i in a.size():
				if (t * a[i]).distance_to(b[i]) > RIGID_MM:
					fits = false
					break
			if fits:
				if t.basis.is_equal_approx(Basis.IDENTITY): t.basis = Basis.IDENTITY
				return {"t": t}
	var box_a := _box(a)
	var box_b := _box(b)
	var diff := (box_a.size - box_b.size).abs()
	if maxf(diff.x, maxf(diff.y, diff.z)) > RIGID_MM: return {}
	return {"t": Transform3D(Basis.IDENTITY, box_b.get_center() - box_a.get_center())}


static func _spread(p: PackedVector3Array) -> Array:
	"""Three vertex indices far apart and off one line, for a well-conditioned frame."""
	var i1 := 0
	var far := 0.0
	for i in p.size():
		var d := p[i].distance_to(p[0])
		if d > far: far = d; i1 = i
	if far < 1e-6: return []
	var axis := (p[i1] - p[0]).normalized()
	var i2 := 0
	var off := 0.0
	for i in p.size():
		var v := p[i] - p[0]
		var d := (v - axis * v.dot(axis)).length()
		if d > off: off = d; i2 = i
	if off < 1e-3: return []
	return [0, i1, i2]


static func _frame(p0: Vector3, p1: Vector3, p2: Vector3) -> Transform3D:
	var x := (p1 - p0).normalized()
	var y := ((p2 - p0) - x * (p2 - p0).dot(x)).normalized()
	return Transform3D(Basis(x, y, x.cross(y)), p0)


static func _box(p: PackedVector3Array) -> AABB:
	var box := AABB(p[0], Vector3.ZERO)
	for q in p: box = box.expand(q)
	return box


static func _same_box(a: AABB, b: AABB) -> bool:
	return a.position.distance_to(b.position) <= MATCH_MM and a.end.distance_to(b.end) <= MATCH_MM


static func _shifted(p: PackedVector3Array, by: Vector3) -> PackedVector3Array:
	var out := PackedVector3Array(p)
	for i in out.size(): out[i] += by
	return out


static func _piece(t: PackedVector3Array, id: String, replace: bool, from := "", by := Vector3.ZERO) -> Dictionary:
	"""`moved`: a board's mesh moved by `by`, so the draft keeps that board's exact box (H638, drafts.gd)."""
	var piece := {"tris": t, "style": "draft", "line_color": Palette.DRAFT_EDGE, "body_id": id, "replace": replace}
	if from != "": piece["moved"] = {"from": from, "by": [by.x, by.y, by.z]}
	return piece

extends "res://tools/tool.gd"
## A way of Push/Pull that isn't one face and one distance (H892): Connect, Sweep along a path, To a point, one file
## each. Push/Pull makes one of each and hands it every event while its VARIANTS id is picked. From the pull they take
## only the hover before the first click (`pull.hover_face`, `pull.hover`), `pull.depths_behind` and `pull.reset`,
## which clears them all. Not a tool: no TOOL.

var state := {}          # empty until the first click
var _pull: WeakRef       # weak: Push/Pull holds these
var pull:
	get: return _pull.get_ref()


func setup_way(context: ToolContext, push_tool) -> void:
	setup_context(context)
	_pull = weakref(push_tool)


func busy() -> bool:
	return not state.is_empty()


func enter_pressed() -> void:
	pass


func double_click(_screen: Vector2) -> void:
	pass


func typed(_txt: String) -> void:
	pass


func key(_e: InputEventKey) -> bool:
	return false


func keys_now() -> Dictionary:
	return {"axes": false, "tab": "", "again": false, "tape": false, "option": ""}


func vcb_value() -> String:
	return ""


func _finished() -> void:
	"""The action is in the document: nothing of it stays on screen."""
	pull.reset()
	ctx.view.clear_preview()
	ctx.view.hide_marker()
	ctx.ui.refresh_tip(ctx.pick.cursor())


func section(h: Dictionary) -> Dictionary:
	"""A hovered drawing or face as a cross-section: its loop, triangles, normal, centre and how an op names it; {}
	for what has no loop."""
	var tris: PackedVector3Array = h.get("tris", PackedVector3Array())
	if tris.is_empty(): return {}
	var n: Vector3 = h.n.normalized()
	var rect_id: String = h.get("rect", "")
	if rect_id != "":
		var profile := ctx.model.profile(rect_id)
		var loop: PackedVector3Array = profile.get("pts", PackedVector3Array())
		if loop.size() < 3: loop = _boundary_loop(tris)
		if loop.size() < 3: return {}
		return {"key": "rect:" + rect_id, "op": {"rect": rect_id}, "pts": loop, "tris": tris,
			"n": n, "center": _loop_center(loop), "body": ""}
	var body_id: String = h.get("body", "")
	if body_id == "": return {}
	var loop := _boundary_loop(tris)
	if loop.size() < 3: return {}
	var face_ref := Geo.face_ref(body_id, n, h.anchor)
	var pkey := "face:%s:%d:%d:%d:%d" % [body_id, roundi(n.x * 1000.0), roundi(n.y * 1000.0),
		roundi(n.z * 1000.0), roundi(h.anchor.dot(n) * 100.0)]
	return {"key": pkey, "op": {"face": face_ref}, "pts": loop, "tris": tris,
		"n": n, "center": _loop_center(loop), "body": body_id}


static func _loop_center(pts: PackedVector3Array) -> Vector3:
	var sum := Vector3.ZERO
	for p in pts: sum += p
	return sum / float(maxi(pts.size(), 1))


static func _loop_normal(pts: PackedVector3Array) -> Vector3:
	var n := Vector3.ZERO
	var count := pts.size()
	for i in count:
		var a := pts[i]
		var b := pts[(i + 1) % count]
		n += a.cross(b)
	return n.normalized() if n.length() > 1e-9 else Vector3.UP


static func _boundary_loop(tris: PackedVector3Array) -> PackedVector3Array:
	var edge_counts := {}
	var directed := {}
	var verts := {}
	for i in range(0, tris.size(), 3):
		var t := [tris[i], tris[i + 1], tris[i + 2]]
		for e in [[0, 1], [1, 2], [2, 0]]:
			var a: Vector3 = t[e[0]]; var b: Vector3 = t[e[1]]
			var ek := Geo.edge_key(a, b)
			edge_counts[ek] = int(edge_counts.get(ek, 0)) + 1
			var ak := "%.2f,%.2f,%.2f" % [a.x, a.y, a.z]
			var bk := "%.2f,%.2f,%.2f" % [b.x, b.y, b.z]
			verts[ak] = a; verts[bk] = b
			directed[ek] = [ak, bk]
	var next_of := {}
	for ek in edge_counts:
		if int(edge_counts[ek]) == 1:
			var pair: Array = directed[ek]
			next_of[pair[0]] = pair[1]
	var visited := {}
	var best := PackedVector3Array()
	var best_area := -1.0
	for start in next_of:
		if visited.has(start): continue
		var loop := PackedVector3Array()
		var cur: String = start
		var guard := 0
		while not visited.has(cur) and next_of.has(cur) and guard <= next_of.size():
			visited[cur] = true
			loop.append(verts[cur])
			cur = next_of[cur]
			guard += 1
		if loop.size() >= 3:
			var area := _loop_area(loop)
			if area > best_area:
				best_area = area
				best = loop
	return best


static func _loop_area(pts: PackedVector3Array) -> float:
	var n := Vector3.ZERO
	var count := pts.size()
	for i in count:
		n += pts[i].cross(pts[(i + 1) % count])
	return 0.5 * n.length()


static func _orient_loop(pts: PackedVector3Array, dir: Vector3) -> PackedVector3Array:
	if _loop_normal(pts).dot(dir) >= 0.0: return pts
	var rev := PackedVector3Array()
	for i in range(pts.size() - 1, -1, -1):
		rev.append(pts[i])
	return rev

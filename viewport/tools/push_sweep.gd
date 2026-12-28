extends "res://tools/push_way.gd"
## Push/Pull's Sweep along a path variant (H374, T295): a profile swept along lines, arcs and curves, clicked in
## order; Return or a double-click commits a `sweep` op.


func hint() -> String:
	return "Sweep along a path: click a profile, then click a line, arc or curve path; Return or double-click to finish"


func toolbar_hint() -> String:
	return "Sweep along a path: click a profile, then path segments · Return / double-click finishes"


func tip() -> String:
	if not busy(): return ""
	var n: int = state.path.size()
	if n == 0:
		return "Sweep: click first line, arc or curve of the path"
	return "Sweep (%d segment%s): click next segment or Return / double-click to finish" % [n, "" if n == 1 else "s"]


func enter_pressed() -> void:
	commit_sweep()           # with no path it does nothing


func double_click(_screen: Vector2) -> void:
	commit_sweep()


func mouse_moved(screen: Vector2) -> void:
	if not busy():
		pull.hover_face(screen)
		return
	var hit := ctx.pick.hit(screen)
	var dh := ctx.pick.drawing_hit(screen, hit)
	pull.hover = dh if dh.get("hit", false) and dh.get("rect", "") == "" else {}
	_preview_sweep()


func click(screen: Vector2) -> void:
	if not busy():
		pull.hover_face(screen)
		if pull.hover.is_empty(): return
		if pull.hover.get("rect", "") == "":
			ctx.ui.show_rejection("Sweep: click a profile first")
			return
		var sec := section(pull.hover)
		if sec.is_empty(): return
		var profile := ctx.model.profile(pull.hover["rect"])
		var on_bid: String = profile.get("on", "")
		if on_bid != "" and ctx.selection.edit_blocked(on_bid): return
		ctx.ui.clear_rejection()
		state = {"profile": sec, "on": on_bid, "path": [], "path_pts": []}
		_preview_sweep()
		ctx.ui.refresh_tip(screen)
		return
	var hit := ctx.pick.hit(screen)
	var dh := ctx.pick.drawing_hit(screen, hit)
	if not dh.get("hit", false) or dh.get("rect", "") != "": return
	var lid: String = dh.body
	var path: Array = state.path
	if lid in path: return
	var pts := _drawing_polyline(lid)
	if pts.size() < 2: return
	var err := _try_append_sweep_segment(state.path_pts, state.profile, pts)
	if err != "":
		ctx.ui.show_rejection(err)
		return
	ctx.ui.clear_rejection()
	path.append(lid)
	_preview_sweep()
	ctx.ui.refresh_tip(screen)


func _drawing_polyline(id: String) -> PackedVector3Array:
	var d := ctx.model.drawing(id)
	var segs: PackedVector3Array = d.get("segments", PackedVector3Array())
	if segs.size() < 2: return PackedVector3Array()
	var out := PackedVector3Array([segs[0]])
	for i in range(0, segs.size(), 2):
		if out[out.size() - 1].distance_to(segs[i]) > 1e-5:
			out.append(segs[i])
		out.append(segs[i + 1])
	return out


static func _reversed_pts(pts: PackedVector3Array) -> PackedVector3Array:
	var rev := PackedVector3Array()
	for i in range(pts.size() - 1, -1, -1):
		rev.append(pts[i])
	return rev


static func _try_append_sweep_segment(path_pts: Array, prof: Dictionary, pts: PackedVector3Array) -> String:
	var n: Vector3 = prof.n
	var center: Vector3 = prof.center
	if path_pts.is_empty():
		var d0 := absf((pts[0] - center).dot(n))
		var d1 := absf((pts[pts.size() - 1] - center).dot(n))
		if minf(d0, d1) > 0.002:
			return "Sweep path does not start on the profile's plane"
		path_pts.append(_reversed_pts(pts) if d1 < d0 else pts)
		return ""
	var prev: PackedVector3Array = path_pts.back()
	var end0 := prev[prev.size() - 1]
	var d_start := end0.distance_to(pts[0])
	var d_end := end0.distance_to(pts[pts.size() - 1])
	var gap := minf(d_start, d_end)
	var flip_new := d_end < d_start
	if path_pts.size() == 1 and absf((prev[prev.size() - 1] - center).dot(n)) <= 0.002:
		var alt0 := prev[0]
		var alt_d0 := alt0.distance_to(pts[0])
		var alt_d1 := alt0.distance_to(pts[pts.size() - 1])
		var alt_gap := minf(alt_d0, alt_d1)
		if alt_gap < gap:
			gap = alt_gap
			flip_new = alt_d1 < alt_d0
			path_pts[0] = _reversed_pts(prev)
	if gap > 0.002:
		return "Sweep path pieces do not join (gap %.3f mm)" % gap
	path_pts.append(_reversed_pts(pts) if flip_new else pts)
	return ""


static func _joined_sweep_polyline(path_pts: Array) -> PackedVector3Array:
	var out := PackedVector3Array()
	for seg in path_pts:
		for i in seg.size():
			if out.is_empty() or out[out.size() - 1].distance_to(seg[i]) > 1e-4:
				out.append(seg[i])
	return out


func _preview_sweep() -> void:
	if not busy():
		ctx.view.clear_preview()
		return
	var preview_pts: Array = state.path_pts.duplicate()
	if not pull.hover.is_empty():
		var lid: String = pull.hover.get("body", "")
		if lid != "" and not (lid in state.path):
			var cand := _drawing_polyline(lid)
			if cand.size() >= 2:
				_try_append_sweep_segment(preview_pts, state.profile, cand)
	if preview_pts.is_empty():
		ctx.view.preview(state.profile.tris, "hover")
		return
	var spine := _joined_sweep_polyline(preview_pts)
	var mesh := _sweep_mesh(state.profile.pts, state.profile.n, state.profile.tris, spine)
	ctx.view.preview(mesh, "draft", Geo.feature_edges(mesh))


func commit_sweep() -> void:
	var path: Array = state.get("path", [])
	if path.is_empty(): return
	ctx.ui.clear_rejection()
	var on_bid: String = state.get("on", "")
	var new_id := "" if on_bid != "" else ctx.document.next_id("b")
	var op := {"type": "sweep", "profile": state.profile.op, "path": path.duplicate()}
	if new_id != "":
		op["body"] = new_id
		in_entered_group(op)
	var spine := _joined_sweep_polyline(state.path_pts)
	var mesh := _sweep_mesh(state.profile.pts, state.profile.n, state.profile.tris, spine)
	var piece := {"tris": mesh, "style": "draft", "line_color": Palette.DRAFT_EDGE,
		"body_id": new_id, "replace": false}
	var target_bid: String = new_id if new_id != "" else on_bid
	var is_new := new_id != ""
	var wave := {"origin": spine[spine.size() - 1],
		"tris": mesh if is_new or not ctx.model.has_body(target_bid) else ctx.model.triangles(target_bid),
		"is_new": is_new, "bodies": [target_bid], "attach": "drafts" if is_new else "confirmed"}
	if ctx.document.append(op, {"pieces": [piece], "wave": wave}).is_empty(): return
	_finished()


static func _sweep_mesh(prof_pts: PackedVector3Array, prof_n: Vector3, prof_tris: PackedVector3Array,
		spine: PackedVector3Array) -> PackedVector3Array:
	if spine.size() < 2 or prof_pts.size() < 3: return prof_tris
	var out := PackedVector3Array()
	var s0 := spine[0]
	var offsets: Array[Vector3] = []
	for p in prof_pts:
		offsets.append(p - s0)
	var rings: Array = [prof_pts]
	var t_prev := (spine[1] - s0).normalized()
	if t_prev.length() < 1e-9: t_prev = prof_n
	for k in range(1, spine.size()):
		var t_cur := (spine[k] - spine[k - 1]).normalized()
		if t_cur.length() < 1e-9: t_cur = t_prev
		if k > 1 and t_prev.dot(t_cur) < 0.99999:
			var q := Quaternion(t_prev, t_cur)
			for i in offsets.size():
				offsets[i] = q * offsets[i]
		var ring := PackedVector3Array()
		for off in offsets:
			ring.append(spine[k] + off)
		rings.append(ring)
		t_prev = t_cur
	var count := prof_pts.size()
	for k in range(rings.size() - 1):
		var a: PackedVector3Array = rings[k]
		var b: PackedVector3Array = rings[k + 1]
		for i in count:
			var j := (i + 1) % count
			out.append_array(PackedVector3Array([a[i], a[j], b[j], a[i], b[j], b[i]]))
	out.append_array(prof_tris)
	var q_end := Quaternion(prof_n, t_prev) if prof_n.dot(t_prev) < 0.99999 else Quaternion.IDENTITY
	for i in range(0, prof_tris.size(), 3):
		for m in 3:
			out.append(spine[spine.size() - 1] + q_end * (prof_tris[i + m] - s0))
	return out

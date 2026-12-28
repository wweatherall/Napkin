extends "res://tools/push_way.gd"
## Push/Pull's Connect variant (H373, T295): a multi-section loft between drawings or faces. Tab toggles Smooth /
## Ruled; Return or a double-click commits a `loft` op.

var ruled := false       # stays between lofts


func hint() -> String:
	return "Connect: click a drawing or face, then another; click more to add sections; Tab Smooth/Ruled; Return or double-click to finish"


func toolbar_hint() -> String:
	var mode := "Ruled" if ruled else "Smooth"
	var other := "smooth" if ruled else "ruled"
	return "Connect (%s): click drawings or faces · Tab = %s · Return / double-click finishes" % [mode, other]


func tip() -> String:
	if not busy(): return ""
	var n: int = state.sections.size()
	var mode := "Ruled" if ruled else "Smooth"
	var other := "smooth" if ruled else "ruled"
	if n == 1:
		return "Connect (%s): click second drawing or face · Tab %s" % [mode, other]
	return "Connect (%d sections, %s): click next or Return / double-click to finish · Tab %s" % [n, mode, other]


func keys_now() -> Dictionary:
	return super().merged({"tab": "Smooth" if ruled else "Ruled"}, true)


func key(e: InputEventKey) -> bool:
	if e.keycode != KEY_TAB: return false
	ruled = not ruled
	if busy(): _preview_connect()
	ctx.ui.refresh_tip(ctx.pick.cursor())
	return true


func enter_pressed() -> void:
	commit_connect()         # with fewer than two sections it does nothing


func double_click(_screen: Vector2) -> void:
	commit_connect()


func mouse_moved(screen: Vector2) -> void:
	pull.hover_face(screen)
	if busy():
		_preview_connect()


func click(screen: Vector2) -> void:
	pull.hover_face(screen)
	if pull.hover.is_empty(): return
	if pull.hover.has("region"): return
	var sec := section(pull.hover)
	if sec.is_empty(): return
	var sections: Array = state.get("sections", [])
	if sections.is_empty():
		if sec.op.has("face") and ctx.selection.edit_blocked(sec.body): return
		ctx.ui.clear_rejection()
		state = {"sections": [sec]}
	else:
		for existing in sections:
			if existing.key == sec.key:
				return
		var err := _connect_pair_error(sections.back(), sec)
		if err != "":
			ctx.ui.show_rejection(err)
			return
		ctx.ui.clear_rejection()
		sections.append(sec)
	_preview_connect()
	ctx.ui.refresh_tip(screen)


static func _connect_pair_error(a: Dictionary, b: Dictionary) -> String:
	if a.key == b.key: return "Loft sections must be distinct"
	if absf(a.n.dot(b.n)) > 0.999 and absf((b.center - a.center).dot(a.n)) < 0.01:
		return "Loft section lies on the same plane as the previous section"
	if _loops_straddle(a.pts, a.center, a.n, b.pts, b.center, b.n):
		return "Loft sections cross each other"
	return ""


static func _loops_straddle(pts_a: PackedVector3Array, ca: Vector3, na: Vector3,
		pts_b: PackedVector3Array, cb: Vector3, nb: Vector3) -> bool:
	var min_b := INF; var max_b := -INF
	for p in pts_b:
		var d := (p - ca).dot(na)
		min_b = minf(min_b, d); max_b = maxf(max_b, d)
	if not (min_b < -0.01 and max_b > 0.01): return false
	var min_a := INF; var max_a := -INF
	for p in pts_a:
		var d := (p - cb).dot(nb)
		min_a = minf(min_a, d); max_a = maxf(max_a, d)
	return min_a < -0.01 and max_a > 0.01


func _preview_connect() -> void:
	var sections: Array = state.get("sections", [])
	if sections.is_empty():
		ctx.view.clear_preview()
		return
	var preview_secs: Array = sections.duplicate()
	if not pull.hover.is_empty() and not pull.hover.has("region"):
		var cand := section(pull.hover)
		if not cand.is_empty():
			var dup := false
			for s in preview_secs:
				if s.key == cand.key: dup = true; break
			if not dup and _connect_pair_error(preview_secs.back(), cand) == "":
				preview_secs.append(cand)
	if preview_secs.size() < 2:
		ctx.view.preview(sections[0].tris, "hover")
		return
	var mesh := _loft_mesh(preview_secs)
	ctx.view.preview(mesh, "draft", Geo.feature_edges(mesh))


func commit_connect() -> void:
	var sections: Array = state.get("sections", [])
	if sections.size() < 2: return
	ctx.ui.clear_rejection()
	var sections_op: Array = []
	for s in sections:
		sections_op.append(s.op)
	var first_is_face: bool = sections_op[0].has("face")
	var new_id := "" if first_is_face else ctx.document.next_id("b")
	var op := {"type": "loft", "sections": sections_op}
	if ruled: op["ruled"] = true
	if new_id != "":
		op["body"] = new_id
		in_entered_group(op)
	var mesh := _loft_mesh(sections)
	var piece := {"tris": mesh, "style": "draft", "line_color": Palette.DRAFT_EDGE,
		"body_id": new_id, "replace": false}
	var target_bid: String = new_id if new_id != "" else sections_op[0]["face"]["body"]
	var is_new := new_id != ""
	var wave := {"origin": sections.back().center,
		"tris": mesh if is_new or not ctx.model.has_body(target_bid) else ctx.model.triangles(target_bid),
		"is_new": is_new, "bodies": [target_bid], "attach": "drafts" if is_new else "confirmed"}
	if ctx.document.append(op, {"pieces": [piece], "wave": wave}).is_empty(): return
	_finished()


static func _resample_loop(pts: PackedVector3Array, count: int) -> PackedVector3Array:
	if pts.size() == count: return pts
	var n := pts.size()
	var cum: Array[float] = [0.0]
	for i in n:
		cum.append(cum[i] + pts[i].distance_to(pts[(i + 1) % n]))
	var total: float = cum[n]
	if total <= 1e-9: return pts
	var out := PackedVector3Array()
	var seg := 0
	for k in count:
		var target := total * float(k) / float(count)
		while seg < n - 1 and cum[seg + 1] < target:
			seg += 1
		var seg_len := cum[seg + 1] - cum[seg]
		var frac := (target - cum[seg]) / seg_len if seg_len > 1e-9 else 0.0
		out.append(pts[seg].lerp(pts[(seg + 1) % n], clampf(frac, 0.0, 1.0)))
	return out


static func _loft_mesh(sections: Array) -> PackedVector3Array:
	var out := PackedVector3Array()
	for k in range(sections.size() - 1):
		var sa: Dictionary = sections[k]
		var sb: Dictionary = sections[k + 1]
		var dir: Vector3 = (sb.center - sa.center).normalized()
		if dir.length() < 1e-9: dir = sa.n
		var count: int = sa.pts.size() if sa.pts.size() == sb.pts.size() else maxi(sa.pts.size(), sb.pts.size())
		var a := _orient_loop(_resample_loop(sa.pts, count), dir)
		var b := _orient_loop(_resample_loop(sb.pts, count), dir)
		var best_shift := 0
		var best_cost := INF
		for shift in count:
			var cost := 0.0
			for i in count:
				cost += a[i].distance_squared_to(b[(i + shift) % count])
			if cost < best_cost:
				best_cost = cost
				best_shift = shift
		for i in count:
			var j := (i + 1) % count
			var bi := (i + best_shift) % count
			var bj := (j + best_shift) % count
			out.append_array(PackedVector3Array([a[i], a[j], b[bj], a[i], b[bj], b[bi]]))
	out.append_array(sections[0].tris)
	out.append_array(sections.back().tris)
	return out

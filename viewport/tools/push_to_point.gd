extends "res://tools/push_way.gd"
## Push/Pull's To a point variant (H375, T294): a drawing tapered to an apex, placed by the pointer (snaps and arrow
## locks) or a typed height; a `loft` op with an `apex`, a cut when it goes into the board.


func hint() -> String:
	return "To a point: click a drawing, move the apex (%s) or type height + Return" % AXIS_LOCK_HINT


func toolbar_hint() -> String:
	return "To a point: click a drawing, then move apex · %s · type height + Return" % AXIS_LOCK_HINT


func tip() -> String:
	if not busy(): return ""
	var prefix := "To a point (cut)" if state.get("cut", false) else "To a point"
	var snap_txt: String = state.get("kind", "move apex")
	return "%s: %s · %s · type height + Return" % [prefix, snap_txt, AXIS_LOCK_HINT]


func keys_now() -> Dictionary:
	return super().merged({"axes": busy(), "locked": [state.get("lock_mode", "free"), state.get("lock", -1)]}, true)


func key(e: InputEventKey) -> bool:
	if not (busy() and (perp_lock_key(e, state, state.n) or axis_lock_key(e, state))): return false
	mouse_moved(ctx.pick.cursor())
	ctx.ui.refresh_tip(ctx.pick.cursor())
	return true


func enter_pressed() -> void:
	commit_to_point()        # before the first click it does nothing


func typed(txt: String) -> void:
	if not busy(): return
	var h := float(txt)
	state["apex"] = state.center + state.n * h
	state["height"] = h
	state["kind"] = "normal"
	commit_to_point()


func vcb_value() -> String:
	return ctx.ui.format_length(state.get("height", 0.0)) if busy() else ""


func mouse_moved(screen: Vector2) -> void:
	if not busy():
		pull.hover_face(screen)
		return
	var center: Vector3 = state.center
	var n: Vector3 = state.n
	var mode: String = state.get("lock_mode", "free")
	var lax: int = state.get("lock", -1)
	var dest = null
	var kind := ""
	var guide_axis := -1
	if mode == "axis":
		dest = ctx.pick.axis_dest(screen, center, lax, "")
		kind = axis_lock_label(state)
	elif mode == "perp":
		var pd: Vector3 = state.get("perp_dir", n)
		var pt := ctx.pick.point(screen, "", {}, true)
		if not pt.is_empty() and pt.get("kind", "") in Geo.POINT_SNAPS:
			dest = center + pd * (pt["point"] - center).dot(pd)
			kind = pt["kind"]
		else:
			dest = dir_dest(screen, center, pd, "")
			kind = axis_lock_label(state)
	else:
		var plane_n := axis_lock_plane_normal(state)
		var pt := ctx.pick.point(screen, "", {}, true)
		if not pt.is_empty():
			dest = pt["point"]
			if mode == "plane":
				dest = dest - plane_n * (dest - center).dot(plane_n)
			kind = pt["kind"]
		else:
			var cp := ctx.pick.project(center)
			if cp.get("front", true) and cp.screen.distance_to(screen) <= ctx.pick.snap_radius():
				dest = center
				kind = "centre"
			elif mode == "free":
				var r := ctx.pick.ray(screen)
				var u := n
				var v: Vector3 = r.direction
				var w0: Vector3 = center - r.origin
				var b := u.dot(v)
				var denom := 1.0 - b * b
				if denom > 1e-6:
					var t_line := (b * v.dot(w0) - u.dot(w0)) / denom
					var p_line := center + n * t_line
					var proj := ctx.pick.project(p_line)
					if proj.get("front", true) and proj.screen.distance_to(screen) <= ctx.pick.snap_radius():
						if ctx.pick.grid_enabled():
							t_line = snappedf(t_line, ctx.pick.grid_step())
						dest = center + n * t_line
						kind = "normal"
			if dest == null:
				var axes := axis_lock_axes(state)
				var inf := ctx.pick.axis(screen, center, axes, state.get("inferred", -1))
				state["inferred"] = inf
				if inf >= 0:
					dest = ctx.pick.axis_dest(screen, center, inf, "")
					kind = "on " + AXIS_LOCK_AXES[inf] + " axis"
					guide_axis = inf
				else:
					var hit := ctx.pick.hit(screen)
					if hit.get("hit", false) and hit["body"] != "" and mode == "free":
						dest = hit["point"]
						kind = "on face"
					else:
						dest = ctx.pick.plane_dest(screen, center, plane_n)
						kind = axis_lock_label(state)
	if dest == null: return
	state["apex"] = dest
	state["height"] = (dest - center).dot(n)
	state["cut"] = state.on != "" and state["height"] < -GEOMETRY_TOLERANCE_MM
	state["kind"] = kind
	perp_lock_guides(center, state, guide_axis)
	ctx.view.marker({"hit": true, "point": dest, "snap": kind})
	_preview_to_point()
	ctx.ui.refresh_measurements()
	ctx.ui.refresh_tip(screen)


func click(screen: Vector2) -> void:
	if not busy():
		pull.hover_face(screen)
		if pull.hover.is_empty(): return
		var rect_id: String = pull.hover.get("rect", "")
		if rect_id == "":
			ctx.ui.show_rejection("To a point: click a drawing first")
			return
		var profile := ctx.model.profile(rect_id)
		var on_bid: String = profile.get("on", "")
		if on_bid != "" and ctx.selection.edit_blocked(on_bid): return
		var sec := section(pull.hover)
		if sec.is_empty(): return
		ctx.ui.clear_rejection()
		state = {
			"rect": rect_id, "on": on_bid,
			"pts": sec.pts, "tris": sec.tris, "n": sec.n, "center": sec.center, "anchor": pull.hover.anchor,
			"apex": sec.center, "height": 0.0, "cut": false,
			"lock": -1, "lock_mode": "free", "inferred": -1, "kind": "centre",
		}
		if on_bid != "": state["depths"] = pull.depths_behind(state)
		_preview_to_point()
		ctx.ui.refresh_tip(screen)
		return
	mouse_moved(screen)
	commit_to_point()


func _preview_to_point() -> void:
	if not busy(): return
	var h: float = state.get("height", 0.0)
	if absf(h) < GEOMETRY_TOLERANCE_MM:
		ctx.view.preview(state.tris, "hover")
		return
	var mesh := _to_point_mesh(state.pts, state.tris, state.center, state.apex)
	var style := "cut" if state.get("cut", false) else "draft"
	ctx.view.preview(mesh, style, Geo.feature_edges(mesh))


func _cut_goes_through_board(bid: String, center: Vector3, n: Vector3, apex: Vector3, depths: Array) -> bool:
	var h := (apex - center).dot(n)
	if not depths.is_empty() and h < float(depths.back()) - GEOMETRY_TOLERANCE_MM:
		return true
	var tris: PackedVector3Array = ctx.model.triangles(bid)
	var from := center - n * 0.01
	var seg := apex - from
	var seg_len := seg.length()
	if seg_len < GEOMETRY_TOLERANCE_MM: return false
	for i in range(0, tris.size(), 3):
		var hit = Geometry3D.segment_intersects_triangle(from, apex, tris[i], tris[i + 1], tris[i + 2])
		if hit == null: continue
		if hit.distance_to(from) < seg_len - 0.01:
			return true
	return false


func commit_to_point() -> void:
	if not busy(): return
	var h: float = state.get("height", 0.0)
	if absf(h) < GEOMETRY_TOLERANCE_MM:
		ctx.ui.show_rejection("Apex cannot lie on the drawing's plane")
		return
	var on_bid: String = state.get("on", "")
	var is_cut := on_bid != "" and h < -GEOMETRY_TOLERANCE_MM
	var apex: Vector3 = state.apex
	if is_cut and _cut_goes_through_board(on_bid, state.center, state.n, apex, state.get("depths", [])):
		ctx.ui.show_rejection("Cut goes through the board")
		return
	ctx.ui.clear_rejection()
	var new_id := "" if on_bid != "" else ctx.document.next_id("b")
	var op := {"type": "loft", "sections": [{"rect": state.rect}], "apex": Geo.arr3(apex)}
	if is_cut: op["cut"] = true
	if new_id != "":
		op["body"] = new_id
		in_entered_group(op)
	var mesh := _to_point_mesh(state.pts, state.tris, state.center, apex)
	var piece := {"tris": mesh, "style": "cut" if is_cut else "draft", "line_color": Palette.DRAFT_EDGE,
		"body_id": new_id, "replace": false}
	var target_bid: String = new_id if new_id != "" else on_bid
	var is_new := new_id != ""
	var wave := {"origin": apex,
		"tris": mesh if is_new or not ctx.model.has_body(target_bid) else ctx.model.triangles(target_bid),
		"is_new": is_new, "bodies": [target_bid], "attach": "drafts" if is_new else "confirmed"}
	if ctx.document.append(op, {"pieces": [piece], "wave": wave}).is_empty(): return
	_finished()


static func _to_point_mesh(pts: PackedVector3Array, tris: PackedVector3Array,
		center: Vector3, apex: Vector3) -> PackedVector3Array:
	var dir := (apex - center).normalized()
	var loop := _orient_loop(pts, dir)
	var out := PackedVector3Array()
	var count := loop.size()
	for i in count:
		var a := loop[i]
		var b := loop[(i + 1) % count]
		out.append_array(PackedVector3Array([a, b, apex]))
	out.append_array(tris)
	return out

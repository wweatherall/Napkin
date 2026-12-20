extends RefCounted
## One followers evaluator (T444, H669): given the boards being changed and the change
## (a move vector or a face pushed by a distance), returns each affected board and what
## happens to it (rigid move, end refit to a plane, mirrored copy mirrors), from
## ties.gd's fits and attachment and mirror links. Predicts only; the worker decides.


static func fit_end_info(tris: PackedVector3Array, fit_pt: Vector3, fit_n: Vector3, is_draft := false) -> Dictionary:
	var dir := fit_n.normalized()
	if dir.length_squared() < 1e-12 or tris.is_empty():
		return {}
	var p_fit := fit_pt.dot(dir)
	var min_p := INF
	var max_p := -INF
	var min_fit_p := INF
	var max_fit_p := -INF
	var min_other_p := INF
	var max_other_p := -INF
	for q in tris:
		var p := q.dot(dir)
		min_p = minf(min_p, p)
		max_p = maxf(max_p, p)
		if absf(p - p_fit) < 0.01:
			min_fit_p = minf(min_fit_p, p)
			max_fit_p = maxf(max_fit_p, p)
		else:
			min_other_p = minf(min_other_p, p)
			max_other_p = maxf(max_other_p, p)
	if min_fit_p == INF:
		if not is_draft:
			return {}
		var mid_p := (min_p + max_p) * 0.5
		if p_fit >= mid_p:
			return {"outward": dir, "min_depth": p_fit - min_p, "end_point": fit_pt + dir * (max_p - p_fit), "snap_shift": dir * (p_fit - max_p)}
		return {"outward": -dir, "min_depth": max_p - p_fit, "end_point": fit_pt + dir * (min_p - p_fit), "snap_shift": dir * (p_fit - min_p)}
	if min_other_p < p_fit - 0.01:
		return {"outward": dir, "min_depth": min_fit_p - min_p, "end_point": fit_pt, "snap_shift": Vector3.ZERO}
	if max_other_p > p_fit + 0.01:
		return {"outward": -dir, "min_depth": max_p - max_fit_p, "end_point": fit_pt, "snap_shift": Vector3.ZERO}
	return {}


static func evaluate_move(boards: Array, vec: Vector3, env: Dictionary) -> Dictionary:
	return evaluate({"kind": "move", "boards": boards, "vector": vec}, env)


static func evaluate_push(board: String, point: Vector3, normal: Vector3, distance: float, env: Dictionary) -> Dictionary:
	return evaluate({"kind": "push", "board": board, "point": point, "normal": normal, "distance": distance}, env)


static func _reflect(v: Vector3, n: Vector3) -> Vector3:
	return v - n * (2.0 * v.dot(n))


static func _sits_on_face(tris: PackedVector3Array, pt: Vector3, n: Vector3) -> bool:
	if tris.is_empty(): return false
	var p0 := pt.dot(n)
	var min_p := INF
	var max_p := -INF
	for q in tris:
		var p := q.dot(n)
		min_p = minf(min_p, p)
		max_p = maxf(max_p, p)
	return absf(min_p - p0) < 0.01 and max_p > p0 + 0.01


static func evaluate(change: Dictionary, env: Dictionary) -> Dictionary:
	var actions := {}
	var order := []
	var moved_vecs := {}
	var add_action := func(bid: String, kind: String, v: Vector3, is_follower: bool) -> void:
		if actions.has(bid): return
		actions[bid] = {"kind": kind, "vector": v, "fits": [], "is_follower": is_follower}
		order.append(bid)
		if kind != "fit": moved_vecs[bid] = v

	var has_body: Callable = env.get("has_body", Callable())
	var triangles: Callable = env.get("triangles", Callable())
	var push_mode: bool = change.get("kind", "") == "push"
	var push_board := String(change.get("board", ""))
	var push_pt: Vector3 = change.get("point", Vector3.ZERO)
	var push_n: Vector3 = change.get("normal", Vector3.ZERO).normalized() if push_mode else Vector3.ZERO
	var push_vec := push_n * float(change.get("distance", 0.0))
	var end_shifts := {}

	if not push_mode:
		var boards: Array = change.get("boards", [])
		var vec: Vector3 = change.get("vector", Vector3.ZERO)
		for bid in boards:
			add_action.call(bid, "move", vec, false)
		if env.has("attached"):
			for aid in env.attached.call(boards):
				add_action.call(aid, "move", vec, true)
	else:
		if env.has("attached") and has_body.is_valid() and triangles.is_valid():
			for aid in env.attached.call([push_board]):
				if not actions.has(aid) and has_body.call(aid) and _sits_on_face(triangles.call(aid), push_pt, push_n):
					add_action.call(aid, "move", push_vec, true)
					for desc in env.attached.call([aid]):
						add_action.call(desc, "move", push_vec, true)
		if env.has("mirror_links"):
			for ml in env.mirror_links.call([push_board]):
				var peer: String = ml.board
				if actions.has(peer): continue
				var mn: Vector3 = ml.normal.normalized()
				var m_pt: Vector3 = ml.point + _reflect(push_pt - ml.point, mn)
				var m_n := _reflect(push_n, mn)
				var m_vec := _reflect(push_vec, mn)
				add_action.call(peer, "fit", Vector3.ZERO, true)
				actions[peer].fits.append({"point": m_pt, "normal": m_n, "adjust": m_vec})
				if not end_shifts.has(peer): end_shifts[peer] = []
				end_shifts[peer].append({"point": m_pt, "normal": m_n, "shift": m_vec})

	if env.has("mirror_links") and not moved_vecs.is_empty():
		for ml in env.mirror_links.call(moved_vecs.keys()):
			var peer: String = ml.board
			if actions.has(peer): continue
			var mv := _reflect(moved_vecs[ml.source], ml.normal.normalized())
			add_action.call(peer, "mirror", mv, true)
			if env.has("attached"):
				for aid in env.attached.call([peer]):
					add_action.call(aid, "mirror", mv, true)

	var fits: Array = env.get("fits", [])
	if fits.is_empty():
		return {"actions": actions, "order": order, "rejection": ""}

	var rejection := ""
	var remaining := fits.duplicate()
	for _pass in fits.size():
		if remaining.is_empty(): break
		var next_remaining := []
		var progressed := false
		for f in remaining:
			var bid: String = f.board
			var tid: String = f.target_board
			if remaining.any(func(other): return other.board == tid and other != f) and _pass < fits.size() - 1:
				next_remaining.append(f)
				continue
			progressed = true
			if not has_body.call(bid): continue
			var info := fit_end_info(triangles.call(bid), f.point, f.normal, f.get("is_draft", false))
			if info.is_empty(): continue
			var outward: Vector3 = info.outward
			var min_depth: float = info.min_depth
			var board_vec: Vector3 = moved_vecs.get(bid, Vector3.ZERO)
			var target_vec: Vector3 = moved_vecs.get(tid, Vector3.ZERO)
			if push_mode and tid == push_board and absf((f.target_face.point - push_pt).dot(push_n)) < 0.01 and absf(f.target_face.normal.dot(push_n)) > 0.999:
				target_vec = push_vec
			elif not moved_vecs.has(tid) and end_shifts.has(tid):
				for es in end_shifts[tid]:
					if absf((f.target_face.point - es.point).dot(es.normal)) < 0.01:
						target_vec = es.shift
						break
			var t_n: Vector3 = f.target_face.normal
			var denom := outward.dot(t_n)
			if absf(denom) < 1e-6: continue
			var d := (target_vec - board_vec).dot(t_n) / denom
			if min_depth + d <= 1e-6:
				rejection = "The entire target plane must be ahead of the starting end"
				d = -(min_depth - 0.001)
			var snap_shift: Vector3 = info.snap_shift
			var total_end_shift: Vector3 = board_vec + outward * d
			if not end_shifts.has(bid): end_shifts[bid] = []
			end_shifts[bid].append({"point": f.point, "normal": f.normal, "shift": total_end_shift})
			if not actions.has(bid) and (total_end_shift + snap_shift).length_squared() <= 1e-12:
				continue
			add_action.call(bid, "fit", Vector3.ZERO, true)
			actions[bid].fits.append({"point": info.end_point, "normal": f.normal, "adjust": outward * d + snap_shift})
		remaining = next_remaining
		if not progressed: break
	return {"actions": actions, "order": order, "rejection": rejection}


static func deform_tris(src: PackedVector3Array, board_vec: Vector3, board_fits: Array) -> PackedVector3Array:
	var out := PackedVector3Array()
	out.resize(src.size())
	for i in src.size():
		var q := src[i]
		var dv := board_vec
		for bf in board_fits:
			if absf((q - bf.point).dot(bf.normal)) < 0.01:
				dv += bf.adjust
		out[i] = q + dv
	return out

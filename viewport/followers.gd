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
			var does: String = String(f.get("does", "carry" if f.get("follow", false) else "end"))
			if does in ["paused", "cut"]: continue
			if does == "carry":
				if f.get("follow", false):
					# H699: a corner tie moves the whole board with the face, by how far the face moved along its normal
					var fv: Vector3 = moved_vecs.get(tid, Vector3.ZERO) - moved_vecs.get(bid, Vector3.ZERO)
					var shift: Vector3 = f.target_face.normal * fv.dot(f.target_face.normal)
					if shift.length_squared() > 1e-12 and not actions.has(bid):
						add_action.call(bid, "move", shift, true)
						actions[bid]["tied"] = true
					continue
				elif moved_vecs.has(tid):
					# H827 (H817 row 23): a copy in a row whose source rides the target carries whole when the target moves
					var rv: Vector3 = moved_vecs[tid] - moved_vecs.get(bid, Vector3.ZERO)
					if rv.length_squared() > 1e-12 and not actions.has(bid):
						add_action.call(bid, "move", rv, true)
						actions[bid]["tied"] = true
					continue
			var info := fit_end_info(triangles.call(bid), f.point, f.normal, f.get("is_draft", false))
			if info.is_empty():
				# H709: a tie whose end the board no longer shows (FreeCAD moves such a board with its target, as a row's
				# copy does) rides along, so the preview matches what FreeCAD then does (P21).
				var rv: Vector3 = moved_vecs.get(tid, Vector3.ZERO)
				if rv.length_squared() > 1e-12 and not actions.has(bid) and not moved_vecs.has(bid):
					add_action.call(bid, "move", rv, true)
					actions[bid]["tied"] = true
				continue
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
				d = 0.0    # H714: a tie that can't hold lets go (I77): the end keeps its length, nothing is refused
			var snap_shift: Vector3 = info.snap_shift
			var total_end_shift: Vector3 = board_vec + outward * d
			if not end_shifts.has(bid): end_shifts[bid] = []
			end_shifts[bid].append({"point": f.point, "normal": f.normal, "shift": total_end_shift})
			if not actions.has(bid) and (total_end_shift + snap_shift).length_squared() <= 1e-12:
				continue
			add_action.call(bid, "fit", Vector3.ZERO, true)
			actions[bid]["tied"] = true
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


## H699 (I125): the ties a board drawn against others makes, predicted at once from boxes for the draft's chains (G01);
## the worker decides (plane_fit.find_board_ties) and a quick check compares the two (P21). Boards are taken as their
## boxes, so this is exact for square-on boards, the woodworking case. Between two facing faces across the drawing
## (`between_faces`) both ends stretch; a corner on another box's corner (`corner`) follows it. `pull` is the
## drawing's normal: only the drawing's two directions tie. `others`: [{id, box: [x0, y0, z0, x1, y1, z1]}].
const TIE_TOUCH := 0.05


static func predict_board_ties(board: String, tris: PackedVector3Array, pull: Vector3, others: Array, switches: Dictionary, moved := false) -> Array:
	var faces_tie: bool = moved or switches.get("between_faces", false)   # a Move's face snap ties by itself (H743)
	if tris.is_empty() or not (faces_tie or switches.get("corner", false)): return []
	var lo := Vector3(INF, INF, INF)
	var hi := -lo
	for q in tris:
		lo = lo.min(q)
		hi = hi.max(q)
	var k := 0
	for i in 3:
		if absf(pull[i]) > absf(pull[k]): k = i
	var found := {}
	for o in others:
		var b: Array = o.get("box", [])
		if b.size() != 6 or String(o.get("id", "")) == board: continue
		var olo := Vector3(b[0], b[1], b[2])
		var ohi := Vector3(b[3], b[4], b[5])
		var apart := false
		for i in 3:
			if olo[i] > hi[i] + TIE_TOUCH or ohi[i] < lo[i] - TIE_TOUCH: apart = true
		if apart: continue
		for a in 3:
			if a == k and not moved: continue
			for s in [-1, 1]:
				var key := "%d:%d" % [a, s]
				if found.has(key) and found[key].how in ["between_faces", "move"]: continue
				var end: float = lo[a] if s < 0 else hi[a]
				var n := Vector3.ZERO
				n[a] = float(s)
				var facing: float = ohi[a] if s < 0 else olo[a]
				if faces_tie and absf(end - facing) <= TIE_TOUCH:
					var area := 1.0
					for i in 3:
						if i != a: area *= minf(hi[i], ohi[i]) - maxf(lo[i], olo[i])
					if area > 1e-6:
						found[key] = {"how": "move" if moved else "between_faces", "kind": "follow" if moved else "fit",
							"target": String(o.id), "n": n, "end": end}
						continue
				if a == k or found.has(key) or not switches.get("corner", false): continue
				for c in _box_corners(lo, hi):
					if absf(c[a] - end) > 1e-6: continue
					var meets := false
					for oc in _box_corners(olo, ohi):
						if oc.distance_to(c) <= TIE_TOUCH: meets = true
					if meets:
						found[key] = {"how": "corner", "kind": "follow", "target": String(o.id), "n": n, "end": end}
						break
	var out: Array = []
	for a in 3:
		var both := found.has("%d:-1" % a) and found.has("%d:1" % a)
		if both and a == k:        # between two faces through its thickness: it rides one, never stretches
			found.erase("%d:1" % a)
			both = false
		for s in [-1, 1]:
			var key := "%d:%d" % [a, s]
			if not found.has(key): continue
			var t: Dictionary = found[key]
			var center := (lo + hi) * 0.5
			center[a] = t.end
			var kind: String = "fit" if both else t.kind
			out.append({"id": "tie:%s:%s" % [board, key], "kind": kind, "does": "end" if kind == "fit" else "carry",
				"how": t.how, "board": board, "target_board": t.target, "point": [center.x, center.y, center.z],
				"normal": [t.n.x, t.n.y, t.n.z],
				"target_face": {"point": [center.x, center.y, center.z], "normal": [-t.n.x, -t.n.y, -t.n.z]}})
	return out


static func _box_corners(lo: Vector3, hi: Vector3) -> Array:
	var out: Array = []
	for i in 8:
		out.append(Vector3(hi.x if i & 1 else lo.x, hi.y if i & 2 else lo.y, hi.z if i & 4 else lo.z))
	return out

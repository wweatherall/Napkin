extends RefCounted
## Drafts (H489, P5 of docs/proposals/presenter-split.md), `m.pres.draft_layer`: what a gesture draws before FreeCAD
## answers, its wave and its tie, and the replay of remembered predictions. BoardView reconciles against `bodies`.

const Followers := preload("res://followers.gd")
const Geo := preload("res://tool_geometry.gd")
const Inference := preload("res://inference.gd")
const MismatchLog := preload("res://mismatch_log.gd")
const Palette := preload("res://palette.gd")

var pres   # the presenter: bodies_root, drafts_root, profiles, waves, ties, guide_layer, tri_mesh, lines, reconcile ...
var materials := {}                # same style names and materials as the live preview
var drafts := {}                    # op id -> Node3D
var bodies := {}                    # op id -> {body id -> {tris, verts, edges, replace}}, oldest draft first (reconcile)


func _init(p) -> void:
	pres = p


func set_draft(key: String, node: Node3D) -> void:
	"""Attach `node` under `drafts_root` as `drafts[key]`, freeing any draft already stored there."""
	drop_draft(key)
	pres.drafts_root.add_child(node)
	drafts[key] = node


func drop_draft(key: String) -> void:
	"""Remove and free `drafts[key]`, if any."""
	if not drafts.has(key): return
	var node: Node3D = drafts[key]
	drafts.erase(key)
	if is_instance_valid(node):
		if node.get_parent() != null:
			node.get_parent().remove_child(node)
		node.queue_free()


func clear_drafts() -> void:
	for key in drafts.keys(): drop_draft(key)


static func _line_palette_key(piece: Dictionary) -> String:
	var c: Color = piece.get("line_color", Palette.DRAFT_EDGE)
	if piece.has("outline") and c.is_equal_approx(Palette.UNION_OUTLINE): return "union_outline"
	if c.is_equal_approx(Palette.CUT_CARVED_LINE): return "cut_carved_line"
	if c.is_equal_approx(Palette.CUT_OUTLINE): return "cut_outline"
	return "draft_edge"


func apply_palette() -> void:
	"""Recolour already-drawn draft edges and active wave draft_color uniforms (H728)."""
	for node in drafts.values():
		if node == null or not is_instance_valid(node): continue
		_refresh_draft_node(node)


func stands_in(bid: String) -> bool:
	"""A live draft replaces this confirmed board (a Move, a Flip, a removal), so the board isn't shown (H264)."""
	for oid in bodies:
		if drafts.has(oid) and bodies[oid].has(bid) and bodies[oid][bid]["replace"]: return true
	return false


func _refresh_draft_node(node: Node) -> void:
	if node is MeshInstance3D:
		var mi := node as MeshInstance3D
		if mi.has_meta("palette_key") and mi.mesh != null:
			var mat := mi.mesh.surface_get_material(0)
			if mat is ShaderMaterial:
				mat.set_shader_parameter("color", Palette.get_color(String(mi.get_meta("palette_key"))))
		if mi.has_meta("draft_style") and mi.material_override is ShaderMaterial:
			var src := Palette.CUT if String(mi.get_meta("draft_style")) == "cut" else Palette.DRAFT_FILL
			(mi.material_override as ShaderMaterial).set_shader_parameter("draft_color", Color(src.r, src.g, src.b))
	for child in node.get_children():
		_refresh_draft_node(child)


class DraftTestRecorder:
	var reject_next := false
	var bounds := {}

	func filter(op: Dictionary) -> void:
		if reject_next and op.target.has("rect"):
			op.target = {"rect": "r_missing"}
			reject_next = false

	func record(id: String, tris: PackedVector3Array) -> void:
		var lo := Vector3(INF, INF, INF)
		var hi := -lo
		for point in tris:
			lo = lo.min(point)
			hi = hi.max(point)
		bounds[id] = [Geo.arr3(lo), Geo.arr3(hi)]


var draft_tests := DraftTestRecorder.new()


func draw_prediction(op: Dictionary, prediction: Dictionary) -> void:
	if op.has("history_apply"):
		prediction = _branch_prediction(op, prediction)
	var drawing_transforms := {}
	_draw_prediction(op, prediction, drawing_transforms)
	_draw_predicted_transforms(drawing_transforms)


func _followers_env() -> Dictionary:
	return {
		"fits": pres.ties.active_fits(),
		"has_body": func(id: String) -> bool: return pres.body_tris.has(id),
		"triangles": func(id: String) -> PackedVector3Array: return pres.body_tris.get(id, PackedVector3Array()),
		"attached": Callable(pres.sel, "attached_descendants"),
		"mirror_links": Callable(pres.sel, "mirror_links"),
	}


func _branch_prediction(op: Dictionary, remembered: Dictionary) -> Dictionary:
	# A move or rotation works on today's mesh, including the cut that made the fork.
	var rigid: bool = op.type in ["move", "rotate"] and not op.get("copy", false) and not op.has("cut")
	if op.type in ["push_pull", "new_board", "resize_stock"] and not op.has("fit"):
		var push := _branch_push_prediction(op)
		if not push.is_empty(): return push
	if op.type == "guide": return {"guide": pres.guide_layer._journal_guide(op)}
	if not rigid and not remembered.has("branch_replay"): return remembered
	var pieces := []
	var boards := []
	var all := PackedVector3Array()
	var targets: Array = []
	if rigid:
		for target in op.targets:
			var members: Array = pres.sel.members_of(target)
			targets.append_array([target] if members.is_empty() else members)
	else: targets = pres.document._board_references(op)
	if rigid and op.type == "move":
		var vec := Vector3(op.vector[0], op.vector[1], op.vector[2])
		var plan := Followers.evaluate_move(targets.filter(func(id): return pres.body_tris.has(id)), vec, _followers_env())
		for bid in plan.order:
			var act: Dictionary = plan.actions[bid]
			var tris := Followers.deform_tris(pres.body_tris.get(bid, PackedVector3Array()), act.vector, act.fits)
			if tris.is_empty(): continue
			boards.append(bid)
			pieces.append({"body_id": bid, "tris": tris, "style": "draft", "replace": true, "line_color": Palette.DRAFT_EDGE, "moved": {"from": bid, "by": [act.vector.x, act.vector.y, act.vector.z]}})
			all.append_array(tris)
	else:
		var transform: Transform3D = pres.profiles.turn_transform(op) if rigid else Transform3D.IDENTITY
		for board in targets:
			var tris: PackedVector3Array = pres.body_tris.get(board, PackedVector3Array())
			if tris.is_empty(): continue
			boards.append(board)
			if rigid:
				tris = transform * tris
				var piece := {"body_id": board, "tris": tris, "style": "draft", "replace": true, "line_color": Palette.DRAFT_EDGE}
				var be: PackedVector3Array = pres.body_edges.get(board, PackedVector3Array())
				if not be.is_empty(): piece["edges"] = transform * be
				pieces.append(piece)
			all.append_array(tris)
	if all.is_empty(): return remembered
	return remembered.merged({"pieces": pieces, "wave": {"origin": all[0], "tris": all,
		"is_new": false, "bodies": boards, "attach": "drafts" if rigid else "boards"}}, true)


func _branch_push_prediction(op: Dictionary) -> Dictionary:
	var target: Dictionary = op.target
	if target.has("region"): return {}
	var tris := PackedVector3Array()
	var normal := Vector3.ZERO
	var point := Vector3.ZERO
	var board := ""
	if target.has("rect"):
		var profile: Dictionary = pres.profiles.rects.get(target.rect, {})
		if profile.is_empty(): return {}
		normal = profile.n
		tris = profile.tris
		board = profile.on
	elif target.has("face"):
		var face: Dictionary = target.face
		board = face.body
		if not pres.body_tris.has(board): return {}
		normal = Vector3(face.normal[0], face.normal[1], face.normal[2])
		point = Vector3(face.point[0], face.point[1], face.point[2])
		tris = pres.m.tools["push"].coplanar_region(board, normal, point)
	if tris.is_empty(): return {}
	var distance: float = op.distance
	var prism := Geo.prism(tris, normal, distance)
	var made: String = op.get("body", "")
	var pieces := [{"body_id": made, "replace": false, "tris": prism, "line_color": Palette.DRAFT_EDGE,
		"style": "cut" if distance < 0 else "draft"}]
	if target.has("face") and made == "":
		var plan := Followers.evaluate_push(board, point, normal, distance, _followers_env())
		for bid in plan.order:
			var act: Dictionary = plan.actions[bid]
			var ft := Followers.deform_tris(pres.body_tris.get(bid, PackedVector3Array()), act.vector, act.fits)
			if not ft.is_empty():
				pieces.append({"body_id": bid, "replace": true, "tris": ft, "line_color": Palette.DRAFT_EDGE,
					"style": "draft", "moved": {"from": bid, "by": [act.vector.x, act.vector.y, act.vector.z]}})
	return {"pieces": pieces, "wave": {"origin": tris[0] + normal * distance,
		"tris": prism if made != "" else pres.body_tris.get(board, prism), "is_new": made != "",
		"bodies": [made if made != "" else board], "attach": "drafts" if made != "" else "confirmed"}}


func _draw_prediction(op: Dictionary, prediction: Dictionary, drawing_transforms: Dictionary, skip_pieces := false) -> void:
	if prediction.has("stroke"):
		pres.profiles.draw_stroke(op, prediction)
		return
	if prediction.has("guide"):
		pres.guide_layer.add_saved(prediction.guide.merged({"id": op.id}, true))
		return
	if prediction.has("profile"):
		pres.profiles.draw_profile(op, prediction.profile)
	if prediction.has("pieces") and not skip_pieces:
		var visual_op: Dictionary = prediction.get("visual_op", op)
		if visual_op != op: visual_op = visual_op.merged({"id": op.id}, true)
		present_draft(visual_op, prediction.pieces, prediction.wave)
	if prediction.has("drawing_transform"):
		drawing_transforms[op.id] = prediction.drawing_transform


func restore_predictions(steps: Array, state_key: String, prefix_key: String) -> void:
	var remembered: bool = pres.board_view.show_state(state_key)
	if not remembered: pres.board_view.show_state(prefix_key)
	var drawing_transforms := {}
	for step in steps:
		# A remembered FreeCAD export contains boards. Drawing and guide drafts still need their predictions.
		_draw_prediction(step.op, step.prediction, drawing_transforms, remembered)
	_draw_predicted_transforms(drawing_transforms)


func _draw_predicted_transforms(transforms: Dictionary) -> void:
	if transforms.is_empty(): return
	pres.profiles.apply_drawing_edits(pres.document.ops, pres.document.consumed_rects(), false, {}, transforms)


func present_draft(op: Dictionary, pieces: Array, wave: Dictionary) -> void:
	var root := Node3D.new()
	set_draft(op.id, root)
	for piece in pieces:
		if piece.has("outline"):
			var outline_node: MeshInstance3D = pres.lines(piece.outline, piece.line_color)
			outline_node.set_meta("palette_key", _line_palette_key(piece))
			root.add_child(outline_node)
			continue
		if piece.get("remove", false):
			if not bodies.has(op.id): bodies[op.id] = {}
			bodies[op.id][piece.body_id] = {"remove": true, "replace": true}
			for old in pres.bodies_root.find_children(piece.body_id, "MeshInstance3D", true, false):
				pres.selection_view.show_board(old)      # gone at once, as a replaced board is (T280: a row's last copies)
			continue
		var tris: PackedVector3Array = piece.tris
		var surface := MeshInstance3D.new()
		surface.mesh = pres.tri_mesh(tris, materials[piece.style], wave.get("oriented", false))
		surface.set_meta("draft_style", String(piece.style))
		# A ball's edges are none, so none are drawn (its facets were, H855); a piece that doesn't say has them found.
		var segments: PackedVector3Array = piece.edges if piece.has("edges") else Geo.feature_edges(tris)
		var edge_node: MeshInstance3D = pres.board_lines(segments, piece.line_color, false,
			surface.mesh.surface_get_arrays(0) if surface.mesh.get_surface_count() > 0 else [])
		edge_node.set_meta("palette_key", _line_palette_key(piece))
		surface.add_child(edge_node)
		surface.set_meta("edges", edge_node)
		root.add_child(surface)
		var id: String = piece.body_id
		if id.is_empty(): continue
		pres.add_collision(surface, "body_id", id)
		var draft := {"tris": tris, "replace": piece.replace}
		# before body_tris[id] takes the new mesh: a board moved onto itself is compared with its old one
		if not tris.is_empty() and pres.mismatch_log != null and pres.mismatch_log.enabled(pres.m.test_mode):
			var prediction := {"bounds_mm": _moved_bounds(piece, MismatchLog.model_bounds(surface.mesh.get_aabb()))}
			if piece.has("volume_mm3"): prediction["volume_mm3"] = piece.volume_mm3
			draft["prediction"] = prediction
		pres.body_tris[id] = tris
		pres.body_verts[id] = Geo.unique_verts(tris)
		pres.body_edges[id] = segments
		if not bodies.has(op.id): bodies[op.id] = {}
		draft.merge({"verts": pres.body_verts[id], "edges": segments})
		bodies[op.id][id] = draft
		if pres.m.test_mode: draft_tests.record(id, tris)
		if piece.replace:
			for old in pres.bodies_root.find_children(id, "MeshInstance3D", true, false):
				pres.selection_view.show_board(old)

	if op.type == "solid": pres.board_view.reconcile()
	else: pres.selection_view.show_selection()       # the highlight goes with the draft at once (G01, H793)
	if op.type in ["push_pull", "new_board"] and not op.target.has("region"): pres.profiles.drop_draft(op.target.get("rect", ""))
	if op.type == "revolve":
		for id in pres.document.spun_drawings(op): pres.profiles.drop_draft(id)
	var wave_bodies: Array = wave.bodies
	pres.waves.begin_wave(op.id, wave.origin, wave.tris, wave.is_new, wave_bodies[0] if op.type in ["push_pull", "new_board", "resize_stock"] or op.has("cut") else wave_bodies)
	if wave.attach == "shaft":
		for i in pieces.size():
			pres.waves.attach_shaft(op.id, root.get_child(i), pieces[i].tris)
	elif wave.attach == "drafts":
		for surface in root.get_children():
			pres.waves.attach_wave(op.id, surface, surface.get_child(0), pres.DEFAULT_BASE)
	else:
		for id in wave.bodies:
			for surface in pres.m.bodies_root.find_children(id, "MeshInstance3D", true, false):
				pres.waves.attach_wave(op.id, surface, surface.get_meta("edges"), pres.base_of(surface))
	_present_draft_tie(op, wave)


func _moved_bounds(piece: Dictionary, mesh_bounds: Array) -> Array:
	"""A moved board's predicted box (H638). A mesh lies inside a curved face, short of its exact extent (an arched
	top 0.05 mm low), so the mesh's box isn't FreeCAD's. A piece that is a board's mesh moved (`moved`: {from, by})
	keeps that board's exact box on each side whose mesh extreme went by exactly `by`; a side that went any other way
	(a fitted end stretched) is a flat end, where the mesh is exact."""
	var moved: Dictionary = piece.get("moved", {})
	if moved.is_empty(): return mesh_bounds
	var source: String = moved.get("from", "")
	var exact := _exact_bounds(source)
	var old_tris: PackedVector3Array = pres.body_tris.get(source, PackedVector3Array())
	if exact.size() != 6 or old_tris.is_empty(): return mesh_bounds
	var lo := Vector3(INF, INF, INF)
	var hi := -lo
	for q in old_tris:
		lo = lo.min(q)
		hi = hi.max(q)
	var old_mesh := [lo.x, lo.y, lo.z, hi.x, hi.y, hi.z]
	var by: Array = moved.get("by", [0.0, 0.0, 0.0])
	var out := mesh_bounds.duplicate()
	for i in 6:
		var d: float = by[i % 3]
		if absf(mesh_bounds[i] - (old_mesh[i] + d)) < 1e-3:
			out[i] = exact[i] + d
	return out


func _exact_bounds(bid: String) -> Array:
	"""The box FreeCAD gave the board as it stands on screen: its newest live draft's prediction, else the shown export's."""
	for i in range(pres.document.ops.size() - 1, -1, -1):
		var draft: Dictionary = bodies.get(pres.document.ops[i].id, {}).get(bid, {})
		if draft.is_empty(): continue
		return draft.get("prediction", {}).get("bounds_mm", [])
	for board in pres.sel.shown_boards:
		if board.get("id") == bid: return board.get("world_bbox", [])
	return []


func _present_draft_tie(op: Dictionary, wave: Dictionary) -> void:
	var oid := String(op.get("id", ""))
	if oid.is_empty():
		return
	var otype := String(op.get("type", ""))
	if otype == "new_board" and typeof(op.get("ties")) == TYPE_DICTIONARY:
		_present_board_ties(op, oid)
	elif otype == "move" and typeof(op.get("ties")) == TYPE_DICTIONARY:
		_present_move_ties(op, oid)
	elif otype == "revolve" and op.has("support") and op.get("ties", {}).get("drawn_on_face", true):
		var up := Vector3(op["normal"][0], op["normal"][1], op["normal"][2])
		var c := Vector3(op["center"][0], op["center"][1], op["center"][2])
		_present_seat(oid, String(op["body"]), String(op["support"]), c - up * (float(op["diameter"]) * 0.5), up)
	if otype == "fit":
		var board := String(op.get("body", ""))
		var target_board := String(op.get("target_body", ""))
		var axis := int(op.get("axis", -1))
		var rev := 1 if op.get("reverse", false) else 0
		var face: Dictionary = op.get("face", {}) if typeof(op.get("face")) == TYPE_DICTIONARY else {}
		var normal = face.get("normal", [0.0, 0.0, 1.0])
		var sf: Dictionary = pres.stock_frames.get(board, {})
		if sf.has("axes") and axis >= 0 and axis < sf.axes.size():
			var ax = sf.axes[axis]
			var s := -1.0 if rev == 1 else 1.0
			normal = [float(ax[0]) * s, float(ax[1]) * s, float(ax[2]) * s]
		pres.ties.add_draft_tie(oid, {
			"id": "fit:%s:%d:%d" % [board, axis, rev],
			"kind": "fit", "does": "end",
			"board": board,
			"target_board": target_board,
			"point": Geo.arr3(wave.get("origin", Vector3.ZERO)),
			"normal": normal,
			"target_face": face,
		})
	elif otype == "new_board" and typeof(op.get("fit")) == TYPE_DICTIONARY and not (op["fit"] as Dictionary).is_empty():
		var board := String(op.get("body", ""))
		var fit_dict: Dictionary = op["fit"]
		var target_board := String(fit_dict.get("target_body", ""))
		var face: Dictionary = fit_dict.get("face", {}) if typeof(fit_dict.get("face")) == TYPE_DICTIONARY else {}
		pres.ties.add_draft_tie(oid, {
			"id": "draft:" + oid,
			"kind": "fit", "does": "end",
			"board": board,
			"target_board": target_board,
			"point": Geo.arr3(wave.get("origin", Vector3.ZERO)),
			"normal": face.get("normal", [0.0, 0.0, 1.0]),
			"target_face": face,
		})
	elif otype in ["push_pull", "new_board"] and typeof(op.get("to_face")) == TYPE_DICTIONARY:      # new_board: T345 share
		var wb: Array = wave.get("bodies", [])
		var board := String(wb[0]) if not wb.is_empty() else ""
		var to_face: Dictionary = op["to_face"]
		var other := String(to_face.get("body", ""))
		var linked := other != "" and other != board      # a pull or cut ended on another board's face (T334, H600)
		var draft := {
			"id": "pocket:%s:%s" % [board, oid],
			"kind": ("pad_face" if float(op.get("distance", 0.0)) > 0.0 else "pocket_face") if linked else "pocket_floor",
			"does": "end",
			"board": board,
			"target_board": other if linked else board,
			"point": to_face.get("point", Geo.arr3(wave.get("origin", Vector3.ZERO))),
		}
		if linked: draft["target_face"] = {"point": to_face.get("point"), "normal": to_face.get("normal")}
		pres.ties.add_draft_tie(oid, draft)


func _present_seat(key: String, ball: String, under: String, at: Vector3, up: Vector3) -> void:
	"""A ball's tie to what it sits on (H861), as worker/sitting.py will send it."""
	pres.ties.add_draft_tie(key, {"id": "sit:" + ball, "kind": "attach", "does": "carry", "how": "sits", "part": "seat",
		"board": ball, "target_board": under, "point": Geo.arr3(at), "normal": Geo.arr3(-up)})


func _present_board_ties(op: Dictionary, oid: String) -> void:
	"""H699 (I125): a new board's ties show at once: between faces and at a corner (followers.gd predicts from boxes),
	and a piece drawn on a face as a link to it. FreeCAD's answer replaces them (ties.gd adopts a matching draft)."""
	var board := String(op.get("body", ""))
	var switches: Dictionary = op["ties"]
	var tris: PackedVector3Array = pres.body_tris.get(board, PackedVector3Array())
	var found: Array = []
	if not op.has("group") and not op.has("copies") and not op.get("outside", false):
		var others: Array = []
		for b in pres.sel.shown_boards:
			if b.get("id", "") != board and not pres.sel.is_hidden(String(b.get("id", ""))):
				others.append({"id": b.get("id", ""), "box": b.get("world_bbox", [])})
		var lo := Vector3(INF, INF, INF)
		var hi := -lo
		for q in tris:
			lo = lo.min(q)
			hi = hi.max(q)
		var thin := 0
		for i in 3:      # the drawing's normal when its rectangle isn't known: the board's thinnest side
			if (hi - lo)[i] < (hi - lo)[thin]: thin = i
		var pull := Vector3.ZERO
		pull[thin] = 1.0
		var rect: Dictionary = pres.profiles.rects.get(String(op.get("target", {}).get("rect", "")), {})
		if rect.get("n") is Vector3: pull = rect.n
		found = Followers.predict_board_ties(board, tris, pull, others, switches)
	var support := String(op.get("support", ""))
	if support != "" and switches.get("drawn_on_face", true) and not tris.is_empty():
		var c := Vector3.ZERO
		for q in tris: c += q
		c /= float(tris.size())
		found.append({"id": "attach:" + board, "kind": "attach", "does": "carry", "how": "drawn_on_face", "board": board,
			"target_board": support, "point": [c.x, c.y, c.z], "normal": [0.0, 0.0, 1.0]})
	for i in found.size():
		pres.ties.add_draft_tie("%s#%d" % [oid, i], found[i])


func _present_move_ties(op: Dictionary, oid: String) -> void:
	"""H699 (I125): a board Move leaves face to face with another shows the ties it will make in the draft (G01),
	matching FreeCAD's plane_fit.snap_ties_after_move (P21)."""
	var switches: Dictionary = op["ties"]
	if not switches.get("move_snap_ties", false) or op.get("copy", false):
		return
	var moving: Array = op.get("targets", [])
	var draft_bodies: Dictionary = bodies.get(oid, {})
	var others: Array = []
	for b in pres.sel.shown_boards:
		var bid := String(b.get("id", ""))
		if bid.is_empty() or moving.has(bid) or pres.sel.is_hidden(bid):
			continue
		var box: Array = b.get("world_bbox", [])
		if draft_bodies.has(bid):
			var dt: PackedVector3Array = draft_bodies[bid].get("tris", PackedVector3Array())
			if not dt.is_empty():
				var dlo := Vector3(INF, INF, INF)
				var dhi := -dlo
				for q in dt:
					dlo = dlo.min(q)
					dhi = dhi.max(q)
				box = [dlo.x, dlo.y, dlo.z, dhi.x, dhi.y, dhi.z]
		others.append({"id": bid, "box": box})
	for bid in moving:
		var tris: PackedVector3Array = pres.body_tris.get(bid, PackedVector3Array())
		if tris.is_empty(): continue
		var ball := Inference.ball_in(tris)
		if not ball.is_empty():                 # put on another ball, it sits there (H861)
			var foot: Vector3 = ball["centre"] - Vector3(0, 0, ball["radius"])
			for o in others:
				var under := Inference.ball_in(pres.body_tris.get(o["id"], PackedVector3Array()))
				if not under.is_empty() and foot.z > under["centre"].z and absf(foot.distance_to(under["centre"]) - under["radius"]) <= 0.05:
					_present_seat("%s#sit:%s" % [oid, bid], bid, o["id"], foot, Vector3(0, 0, 1))
					break
		var lo := Vector3(INF, INF, INF)
		var hi := -lo
		for q in tris:
			lo = lo.min(q)
			hi = hi.max(q)
		var pull := Vector3.ZERO
		var sf: Dictionary = pres.stock_frames.get(bid, {})
		if sf.has("axes") and sf.axes.size() >= 3:
			var az: Array = sf.axes[2]
			pull = Vector3(float(az[0]), float(az[1]), float(az[2]))
		else:
			var thin := 0
			for i in 3:
				if (hi - lo)[i] < (hi - lo)[thin]: thin = i
			pull[thin] = 1.0
		var never: Dictionary = pres.ties.no_move_tie(String(bid))
		var found := Followers.predict_board_ties(String(bid), tris, pull,
			others.filter(func(o): return not never.has(o.id)), switches, true)
		for i in found.size():
			pres.ties.add_draft_tie("%s#%s#%d" % [oid, bid, i], found[i])

extends RefCounted
## Drafts (H489, P5 of docs/proposals/presenter-split.md), `m.pres.draft_layer`: what a gesture draws before FreeCAD
## answers, its wave and its tie, and the replay of remembered predictions (restore_predictions). Moved unchanged from
## presenter.gd (group d); the presenter forwards the public names (`drafts`, `draft_tests`, `present_draft`,
## `draw_prediction`, `restore_predictions`). `reconcile()` reads `bodies`.

const Geo := preload("res://tool_geometry.gd")
const MismatchLog := preload("res://mismatch_log.gd")

var pres   # the presenter: bodies_root, drafts_root, profiles, waves, ties, guide_layer, tri_mesh, lines, reconcile ...
var drafts := {}                    # op id -> Node3D
var bodies := {}                    # op id -> {body id -> {tris, verts, edges, replace}}, oldest draft first (reconcile)


func _init(p) -> void:
	pres = p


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
	var drawing_transforms := {}
	_draw_prediction(op, prediction, drawing_transforms)
	_draw_predicted_transforms(drawing_transforms)


func _draw_prediction(op: Dictionary, prediction: Dictionary, drawing_transforms: Dictionary, skip_pieces := false) -> void:
	if prediction.has("stroke"):
		pres.profiles.draw_stroke(op, prediction)
		return
	if prediction.has("guide"):
		pres.guide_layer.add_saved(prediction.guide.merged({"id": op.id}))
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
	var remembered: bool = pres.show_state(state_key)
	if not remembered: pres.show_state(prefix_key)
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
	pres.drafts_root.add_child(root)
	drafts[op.id] = root
	for piece in pieces:
		if piece.has("outline"):
			root.add_child(pres.lines(piece.outline, piece.line_color))
			continue
		if piece.get("remove", false):
			if not bodies.has(op.id): bodies[op.id] = {}
			bodies[op.id][piece.body_id] = {"remove": true, "replace": true}
			continue
		var tris: PackedVector3Array = piece.tris
		var surface := MeshInstance3D.new()
		surface.mesh = pres.tri_mesh(tris, pres.m.mat_cut if piece.style == "cut" else pres.m.mat_draft, wave.get("oriented", false))
		var segments := Geo.feature_edges(tris)
		surface.add_child(pres.lines(segments, piece.line_color))
		root.add_child(surface)
		var id: String = piece.body_id
		if id.is_empty(): continue
		pres.add_collision(surface, "body_id", id)
		pres.body_tris[id] = tris
		pres.body_verts[id] = Geo.unique_verts(tris)
		pres.body_edges[id] = segments
		if not bodies.has(op.id): bodies[op.id] = {}
		var draft := {"tris": tris, "verts": pres.body_verts[id], "edges": segments, "replace": piece.replace}
		if not tris.is_empty() and pres.mismatch_log != null and pres.mismatch_log.enabled(pres.m.test_mode):
			var prediction := {"bounds_mm": MismatchLog.model_bounds(surface.mesh.get_aabb())}
			if piece.has("volume_mm3"): prediction["volume_mm3"] = piece.volume_mm3
			draft["prediction"] = prediction
		bodies[op.id][id] = draft
		if pres.m.test_mode: draft_tests.record(id, tris)
		if piece.replace:
			for old in pres.m.bodies_root.find_children(id, "MeshInstance3D", true, false):
				old.visible = false

	if op.type == "solid": pres.reconcile()
	if op.type in ["push_pull", "new_board"] and not op.target.has("region"): pres.profiles.drop_draft(op.target.get("rect", ""))
	var wave_bodies: Array = wave.bodies
	pres.waves.begin_wave(op.id, wave.origin, wave.tris, wave.is_new, wave_bodies[0] if op.type in ["push_pull", "new_board", "resize_stock"] or op.has("cut") else wave_bodies)
	if wave.attach == "drafts":
		for surface in root.get_children():
			pres.waves.attach_wave(op.id, surface, surface.get_child(0), pres.DEFAULT_BASE)
	else:
		for id in wave.bodies:
			for surface in pres.m.bodies_root.find_children(id, "MeshInstance3D", true, false):
				pres.waves.attach_wave(op.id, surface, surface.get_meta("edges"), pres.base_of(surface))
	_present_draft_tie(op, wave)


func _present_draft_tie(op: Dictionary, wave: Dictionary) -> void:
	var oid := String(op.get("id", ""))
	if oid.is_empty():
		return
	var otype := String(op.get("type", ""))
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
			"kind": "fit",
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
			"kind": "fit",
			"board": board,
			"target_board": target_board,
			"point": Geo.arr3(wave.get("origin", Vector3.ZERO)),
			"normal": face.get("normal", [0.0, 0.0, 1.0]),
			"target_face": face,
		})
	elif otype == "push_pull" and typeof(op.get("to_face")) == TYPE_DICTIONARY:
		var wb: Array = wave.get("bodies", [])
		var board := String(wb[0]) if not wb.is_empty() else ""
		var to_face: Dictionary = op["to_face"]
		pres.ties.add_draft_tie(oid, {
			"id": "pocket:%s:%s" % [board, oid],
			"kind": "pocket_floor",
			"board": board,
			"target_board": board,
			"point": to_face.get("point", Geo.arr3(wave.get("origin", Vector3.ZERO))),
		})

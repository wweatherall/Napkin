extends RefCounted
## Confirmed boards and remembered states (H490, P6 of docs/proposals/presenter-split.md), `m.pres.board_view`: shows
## FreeCAD's answer, a reload and undo's remembered states, and squares the screen with the live drafts (`reconcile`).
## The order inside `apply_sync` and `show_answer` is the contract (H264, 1a): keep each in its one function body.
## test_reconcile.gd `_answer_order` pins it. Board nodes are reused by mesh filename + material/grain
## key; up to 40 confirmed states are remembered, and dropping one never deletes history.

const Document := preload("res://document.gd")
const Rejections := preload("res://rejections.gd")
const Status := preload("res://status.gd")
const Palette := preload("res://palette.gd")

var pres   # the presenter: document, sel, appearance, bodies_root, waves, ties, cuts, draft_layer, ghost_layer, body_tris ...
var _shown_files := {}              # board id -> mesh key of the confirmed boards on screen


func _init(p) -> void:
	pres = p


func reset() -> void:
	_edge_base.clear()
	for f in _boards: _boards[f]["node"].queue_free()
	_boards.clear(); clear_states(); shown_key = ""
	pres.free_regions({}); pres.free_draft_regions({})
	_shown_files.clear()


# ---------------- confirmed boards (T3) ----------------
# Each board FreeCAD confirmed is a node built from its own file (worker: meshes/<board>-<key>.bin: triangles,
# normals, and FreeCAD's exact edges and corners). A reply builds only the files it hasn't seen; every other
# board stays on screen untouched. Nodes are shared by the remembered states below.
const M2G_BASIS := Basis(Vector3(1, 0, 0), Vector3(0, 0, -1), Vector3(0, 1, 0))     # model Z-up -> Godot Y-up
var _boards := {}             # mesh file -> {"node", "bid", "tris", "verts", "edges"}


func check_confirmed_drafts(statuses: Array, data: Array) -> void:
	for st in statuses:
		if typeof(st) == TYPE_DICTIONARY and String(st.get("status", "")) != "ok":
			pres.ties.forget_draft(String(st.get("id", "")))
	if pres.mismatch_log != null and pres.mismatch_log.enabled(pres.m.test_mode):
		pres.mismatch_log.compare_boards(pres.document.model_path, pres.draft_layer.bodies, statuses, data)


func apply_sync(result: Dictionary, rejections: Rejections, status: Status) -> String:
	"""Set up waves, show the accepted export, then settle the remaining drafts."""
	var answer: Dictionary = pres.document.last_answer
	var ok_note := ""
	rejections.on_answer_ops(result.ops, pres.document.answer_seq)   # H702: a refusal stays only until the next action lands
	for op_status in result.ops:
		if op_status.status == "ok":
			pres.waves.accept(op_status.id)
			var message := status.new_action_note(op_status.id, str(op_status.get("message", "")))
			if not message.is_empty(): ok_note = message
		else:
			rejections.on_rejected(op_status, [])
	check_confirmed_drafts(result.ops, answer.boards)
	show_answer(answer)
	pres.ties.drop_answered(result.ops)
	pres.settle_sync_drafts(pres.document.ops, pres.document.consumed_rects(), result)
	pres.document.flush_rejections()                         # H264: one resync for every rejection without a wave
	reconcile()                                                # restore boards hidden by the dropped drafts
	return ok_note


func apply_reload(resp: Dictionary) -> void:
	"""Show the outside save and keep the drafts drawn while it was loading."""
	var answer: Dictionary = pres.document.last_answer
	_prepare_reload(answer.boards, resp.get("changed", []))
	check_confirmed_drafts(resp.ops, answer.boards)
	show_answer(answer)
	pres.ties.drop_answered(resp.ops)
	pres.guide_layer.rebuild_guides(pres.document.ops, true)
	rebuild_history_drawings()
	pres.apply_context()


func clear_states() -> void:
	_states.clear()
	_state_lru.clear()


func _prepare_reload(data: Array, changed: Array) -> void:
	"""A FreeCAD save invalidates remembered states. Stage the waves before attaching the changed nodes."""
	clear_states()
	for b in data:
		var bid: String = b.id
		if not changed.has(bid): continue
		var bb: Array = b.world_bbox
		var lo := Vector3(bb[0], bb[1], bb[2])
		var hi := Vector3(bb[3], bb[4], bb[5])
		var oid := "reload:" + bid
		pres.waves.begin_wave(oid, (lo + hi) * 0.5, PackedVector3Array([lo, hi]), false, bid)
		pres.waves.accept(oid)


func show_answer(answer: Dictionary) -> void:
	"""Show FreeCAD's accepted export, unless a remembered state already shows it."""
	var key: String = answer.ops_key
	if key == shown_key and _states.has(key): return
	var dir: String = answer.outdir
	var data: Array = answer.boards
	_prepare_boards(data, dir)
	var files := {}
	pres.stock_frames = {}
	pres.scale_facts = {}
	for b in data:
		if b.get("scale") is Dictionary: pres.scale_facts[b["id"]] = b["scale"]
		if b.get("stock_frame") is Dictionary: pres.stock_frames[b["id"]] = b["stock_frame"]
		var vkey := "%s|%s|%s|%s" % [b["mesh"], b.get("material", ""), b.get("grain", []), b.get("across", [])]
		files[b["id"]] = vkey                        # a repaint or a turned grain is a new look for the same mesh
		if not _boards.has(vkey):
			_boards[vkey] = _build_board(dir, b)
	pres.cuts.load_cuts(data)
	_show_boards(files)
	pres.ghost_layer.show_ghosts(dir, data)
	pres.ties.apply_confirmed(data, true)
	_remember_state(key, files, data, dir)


static func read_mesh(dir: String, file: String) -> Array:
	"""meshes/<board>-<key>.bin: [tris, normals, edges, corners, face runs, edge runs]. Change together with
	worker/export.py:board_mesh_file."""
	var bytes := FileAccess.get_file_as_bytes(dir.path_join("meshes").path_join(file))
	var parts := []
	var off := 0
	for i in 4:                                      # tris, normals, edges, corners: Godot's own array format
		var size := 8 + int(bytes.decode_u32(off + 4)) * 12
		parts.append(bytes_to_var(bytes.slice(off, off + size)))
		off += size
	var runs := []                                   # FreeCAD's faces and edges (T282); an older worker's file has none
	for i in 2:
		if off + 8 > bytes.size() or bytes.decode_u32(off) != TYPE_PACKED_INT32_ARRAY: break
		var size := 8 + int(bytes.decode_u32(off + 4)) * 4
		runs.append(bytes_to_var(bytes.slice(off, off + size)))
		off += size
	if runs.size() < 2: runs = [PackedInt32Array(), PackedInt32Array()]
	return parts + runs


func _build_board(dir: String, b: Dictionary) -> Dictionary:
	var bid: String = b["id"]
	var parts := read_mesh(dir, b["mesh"])
	var tris: PackedVector3Array = parts[0]
	var mi := MeshInstance3D.new()
	mi.name = bid
	var arr := []
	if not tris.is_empty():
		arr.resize(Mesh.ARRAY_MAX)
		arr[Mesh.ARRAY_VERTEX] = Transform3D(M2G_BASIS * 0.001, Vector3.ZERO) * tris
		arr[Mesh.ARRAY_NORMAL] = Transform3D(M2G_BASIS, Vector3.ZERO) * (parts[1] as PackedVector3Array)
		var mesh := ArrayMesh.new()
		mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arr)
		var base := Color(b["color"][0], b["color"][1], b["color"][2]).linear_to_srgb()   # as glTF import did
		var wood: ShaderMaterial = pres.appearance.wood_material(bid, b, base)
		if wood != null:
			mesh.surface_set_material(0, wood)
		else:
			var mat := ShaderMaterial.new()
			mat.shader = pres.BOARD
			mat.set_shader_parameter("base_color", base)
			mesh.surface_set_material(0, mat)
		mi.mesh = mesh
		pres.add_collision(mi, "body_id", bid)
	var edges: MeshInstance3D = pres.board_lines(parts[2], Palette.BOARD_EDGE, true, arr, parts[4])
	mi.add_child(edges)
	mi.set_meta("body_mesh", true); mi.set_meta("edges", edges)
	return {"node": mi, "bid": bid, "mesh": b["mesh"], "tris": tris, "verts": parts[3], "edges": parts[2], "face_runs": parts[4], "edge_runs": parts[5]}


func apply_palette() -> void:
	for rec in _boards.values():
		var node: MeshInstance3D = rec.get("node")
		if node == null or not is_instance_valid(node): continue
		var edges: MeshInstance3D = node.get_meta("edges")
		if edges == null or edges.mesh == null: continue
		var mat := edges.mesh.surface_get_material(0)
		if mat is ShaderMaterial:
			mat.set_shader_parameter("color", Palette.BOARD_EDGE)


var _edge_base := {}     # the board and confirmed mesh to restore when leaving Change edges


func show_edge_base(bid: String, mesh: String) -> bool:
	"""Swap the board's drawing and picking mesh together, without recording a history state."""
	if not _shown_files.has(bid) or not _edge_base.is_empty(): return false
	for board in pres.sel.shown_boards:
		if board.id != bid: continue
		_edge_base = {"body": bid, "mesh": mesh, "confirmed": _shown_files[bid]}
		_boards[mesh] = _build_board(pres.document.out_dir, board.merged({"mesh": mesh}, true))
		_show_boards(_shown_files.merged({bid: mesh}, true))
		return true
	return false


func restore_edge_base() -> void:
	if _edge_base.is_empty(): return
	var saved := _edge_base
	_edge_base = {}
	if _shown_files.get(saved.body) == saved.mesh:
		_show_boards(_shown_files.merged({saved.body: saved.confirmed}, true))
	if _boards.has(saved.mesh):
		_boards[saved.mesh].node.queue_free()
		_boards.erase(saved.mesh)


func _show_boards(files: Dictionary) -> void:
	"""Put exactly these boards (board id -> mesh file) on screen, keeping the ones already there."""
	var want := {}
	for bid in files: want[_boards[files[bid]]["node"]] = files[bid]
	for c in pres.bodies_root.get_children():
		if not want.has(c): pres.bodies_root.remove_child(c)
	_shown_files = files.duplicate()
	for node in want:
		var bid: String = _boards[want[node]]["bid"]
		if node.get_parent() == pres.bodies_root: continue
		pres.bodies_root.add_child(node)
		for oid in pres.waves.op_waves:                    # a wave running for this board carries onto it
			if bid in pres.waves.op_waves[oid]["bodies"]:
				pres.waves.attach_wave(oid, node, node.get_meta("edges"), pres.base_of(node))
	reconcile()
	var t = pres.m.tools.get(pres.m.tool)
	if t != null and not t.busy():                   # an idle tool's hover highlight is of the old shape
		pres.m.overlay.mesh = null; pres.m.overlay_lines.mesh = null


func reconcile() -> void:
	"""Square the screen with the confirmed boards plus the live drafts (H264, T215). A board a live draft replaces
	(a Move, a Flip) is hidden, every other one shown; picking data comes from the newest live draft of a board, else
	from the board itself. Then Hide and Delete win (apply_context). Called after ops are removed (undo, rejection),
	when confirmed boards are shown, and at the end of applying FreeCAD's answer."""
	for oid in pres.draft_layer.bodies.keys():
		if not pres.draft_layer.drafts.has(oid): pres.draft_layer.bodies.erase(oid)
	pres.body_tris = {}; pres.body_verts = {}; pres.body_edges = {}; pres.body_runs = {}
	for bid in _shown_files:
		var e: Dictionary = _boards.get(_shown_files[bid], {})
		if e.is_empty(): continue
		pres.body_tris[bid] = e["tris"]; pres.body_verts[bid] = e["verts"]; pres.body_edges[bid] = e["edges"]
		pres.body_runs[bid] = {"mesh": e.get("mesh", ""), "tris": e["tris"], "edges": e["edges"], "faces": e.get("face_runs", PackedInt32Array()),
			"edge_runs": e.get("edge_runs", PackedInt32Array())}
	var drafted := {}
	for oid in pres.draft_layer.bodies:                        # oldest first: the newest draft of a board wins
		for bid in pres.draft_layer.bodies[oid]:
			var piece: Dictionary = pres.draft_layer.bodies[oid][bid]
			if piece.get("remove", false):
				pres.body_tris.erase(bid); pres.body_verts.erase(bid); pres.body_edges.erase(bid)
			else:
				drafted[bid] = true
				pres.body_tris[bid] = piece["tris"]; pres.body_verts[bid] = piece["verts"]; pres.body_edges[bid] = piece["edges"]
	pres.free_draft_regions(drafted)
	pres.apply_context()                             # each board's look, a board a live draft replaces not shown
	pres.selection_view.show_selection()             # the highlight is drawn from the picking data set above (H793)


# ---------------- confirmed states (T10) ----------------
# The last few model states FreeCAD confirmed (which board files they had). Undo shows the previous one at once,
# so you can keep undoing while FreeCAD catches up, even when it has to rebuild the whole model (its
# command-line program keeps only 20 undo steps). FreeCAD's answer then matches what's on screen: no reload.
const STATE_CACHE_MAX := 40  # tunable: Confirmed model states the viewport remembers for instant undo. (A28)
var _states := {}             # ops key -> mesh keys, cuts, stock frames, board list and output folder
var _state_lru: Array = []    # keys, oldest first
var shown_key := ""           # the confirmed state on screen
var predicted_undo := false   # the model on screen is a remembered state; FreeCAD is still catching up


func on_op_removed(op: Dictionary) -> void:
	pres.forget_op(op, pres.document.ops, pres.document.consumed_rects())


func on_removed() -> void:
	var key := Document.ops_key(pres.document.ops)
	if key != shown_key and show_state(key):
		predicted_undo = true
	reconcile()  # a board an undone or rejected Move hid comes back


func on_history_selected(redone: bool) -> void:
	rebuild_history_drawings()
	if redone:
		show_state(Document.ops_key(pres.document.ops))
		pres.apply_context()


func rebuild_history_drawings() -> void:
	pres.profiles.rebuild_rect_drafts(pres.document.ops, pres.document.consumed_rects())


func _remember_state(key: String, files: Dictionary, data: Array, dir: String) -> void:
	_states[key] = {"files": files, "cuts": pres.cuts.body_cuts.duplicate(), "fillets": pres.cuts.body_fillets.duplicate(), "centre_lines": pres.cuts.body_centre_lines.duplicate(), "stock_frames": pres.stock_frames.duplicate(), "scale_facts": pres.scale_facts.duplicate(), "boards": data.duplicate(true), "dir": dir}
	_state_lru.erase(key); _state_lru.append(key)
	shown_key = key
	var evicted := false
	while _state_lru.size() > STATE_CACHE_MAX:
		var old: String = _state_lru.pop_front()
		if old != shown_key: _states.erase(old); evicted = true
	if evicted: _free_unused_boards()


func _free_unused_boards() -> void:
	var used := {}
	for k in _states:
		for bid in _states[k]["files"]: used[_states[k]["files"][bid]] = true
	for f in _boards.keys():
		if not used.has(f) and _boards[f]["node"].get_parent() != pres.bodies_root:
			_boards[f]["node"].queue_free()
			_boards.erase(f)
	var meshes := {}
	for f in _boards: meshes[_boards[f].get("mesh", "")] = true
	pres.free_regions(meshes)


func show_state(key: String) -> bool:
	"""Put a remembered confirmed state back on screen (undo). False if it isn't remembered."""
	if not _states.has(key): return false
	if key == shown_key: return true
	var st: Dictionary = _states[key]
	_prepare_boards(st["boards"], st["dir"])
	pres.cuts.body_cuts = st["cuts"].duplicate()
	pres.cuts.body_fillets = st.get("fillets", {}).duplicate()
	pres.cuts.body_centre_lines = st.get("centre_lines", {}).duplicate()
	pres.stock_frames = st["stock_frames"].duplicate()
	pres.scale_facts = st["scale_facts"].duplicate()
	_show_boards(st["files"])
	pres.ghost_layer.show_ghosts(st["dir"], st["boards"])
	pres.ties.apply_confirmed(st["boards"], false)
	shown_key = key
	_state_lru.erase(key); _state_lru.append(key)
	return true


func _prepare_boards(data: Array, dir: String) -> void:
	# Both an accepted export and a remembered state need these before the meshes and context are shown.
	pres.sel.set_boards(data)
	pres.appearance.prepare_boards(data, dir)
	pres.selection_view.forget_siblings()

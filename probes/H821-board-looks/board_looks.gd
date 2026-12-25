extends RefCounted
## H821: every reason in theme-board.md's table, and the pairs that can happen together, as a line per board
## (shown?, look, edges, clicks) and a picture, so two checkouts can be compared. Run by board_looks.sh.

const Main := preload("res://main.gd")
const Harness := preload("res://tests/harness.gd")
var harness: Harness
var m: Main:
	get: return harness.m


func run() -> void:
	await harness._wait_model()
	if m.live_prefs._prefs_timer != null: m.live_prefs._prefs_timer.stop()
	var ops := []
	for i in range(1, 11): ops.append_array(harness._plank(i, Vector3((i - 1) * 150, 0, 0), Vector3(100, 80, 18)))
	ops.append({"id": "hide", "type": "hide", "targets": ["b2", "b5"], "hidden": true})
	ops.append({"id": "del", "type": "delete", "targets": ["b9"]})
	await harness._fresh("looks", ops, true)
	await harness._wait_wave()
	m.set_tool("select")
	m.sel.show_hidden = true
	m.pres.apply_context()
	await harness._view(Vector3(700, 40, 0), 0, -55, 2.2)
	await _shot_and_list("A0-rows")                 # b1 wood, b2/b5 pale, b9 deleted
	Engine.time_scale = 0.0                         # waves stand still where they are put
	_wave("w3", ["b3"])                             # wave
	_fade("b4")                                     # fade
	_wave("w5", ["b5"]); m.pres.apply_context()     # pale + wave, the wave first
	m.pres.apply_context(); _wave("w2", ["b2"])     # pale + wave, the context first
	_fade("b6"); _wave("w6", ["b6"])                # fade, then a wave
	_wave("w7", ["b7"]); _fade("b7")                # a wave, then a fade
	await _shot_and_list("A1-pairs")
	m.pres.apply_context()
	await _shot_and_list("A2-pairs-after-context")
	m.sel.show_hidden = false
	m.pres.apply_context()
	await _shot_and_list("A3-hidden-not-shown")
	m.sel.show_hidden = true
	m.pres.apply_context()
	_end("w5"); _end("w6")                          # a wave ends on a pale board, and on a faded one
	await _shot_and_list("A4-waves-end")
	# FreeCAD's answer arrives while the edit's wave runs (board_view puts the wave on the new board)
	m.set_tool("push")
	await harness._push(Vector3(1400, 40, 18), Vector3(1400, 40, 28), "10")
	await harness._wait_until(func(): return not m.doc.busy(), 30000, "the push answered")
	await harness._frames(3)
	await _shot_and_list("A5-answer-under-wave")
	m.pres.apply_context()
	await _shot_and_list("A6-answer-then-context")
	m.set_tool("select")
	for oid in m.pres.waves.op_waves.keys(): m.pres.waves.end_wave(oid)
	_unfade_all()
	Engine.time_scale = 1.0
	# Scene B: a row of linked copies, one entered: siblings teal, the rest grey
	var row := []
	for i in [1, 5, 6]: row.append_array(harness._plank(i, Vector3((i - 1) * 150, 0, 0), Vector3(100, 80, 18)))
	row.append({"id": "row", "type": "move", "targets": ["b1"], "vector": [0, 150, 0], "copy": true, "count": 2, "new_ids": ["b2", "b3"]})
	row.append({"id": "hide", "type": "hide", "targets": ["b6"], "hidden": true})
	await harness._fresh("looks-row", row, true)
	await harness._wait_wave()
	m.set_tool("select")
	m.sel.show_hidden = true
	print("LOOK families ", m.sel.body_family)
	m.sel.context = "component:b2"
	m.sel.context_changed.emit()
	m.pres.apply_context()
	await harness._view(Vector3(400, 150, 0), 0, -55, 2.0)
	await _shot_and_list("B0-entered")              # b2 wood, b1/b3 teal, b5 grey, b6 hidden+outside grey
	Engine.time_scale = 0.0
	_wave("w1", ["b1"]); _wave("w5", ["b5"]); _wave("w2", ["b2"])
	_fade("b3"); _fade("b2")
	await _shot_and_list("B1-pairs")
	m.pres.apply_context()
	await _shot_and_list("B2-pairs-after-context")
	for oid in m.pres.waves.op_waves.keys(): m.pres.waves.end_wave(oid)
	await _shot_and_list("B3-waves-end")
	_unfade_all()
	Engine.time_scale = 1.0
	m.get_tree().quit()


func _node(bid: String) -> MeshInstance3D:
	return m.pres.bodies_root.get_node_or_null(bid)


func _wave(oid: String, bids: Array) -> void:
	var tris := PackedVector3Array()
	for b in bids: tris.append_array(m.pres.body_tris[b])
	var c: Vector3 = m.pres.body_tris[bids[0]][0]
	m.pres.waves.begin_wave(oid, c, tris, false, bids)
	for b in bids:
		var mi := _node(b)
		m.pres.waves.attach_wave(oid, mi, mi.get_meta("edges"), m.pres.base_of(mi))
	var w: Dictionary = m.pres.waves.op_waves[oid]
	w.p = 0.45; w.tn = 1.0; m.pres.waves._push_params(w)


func _end(oid: String) -> void:
	m.pres.waves.end_wave(oid)


func _fade(bid: String) -> void:
	var mi := _node(bid)
	if m.pres.has_method("fade_board"): m.pres.fade_board(mi)
	else: m.pres._revealed[mi.get_instance_id()] = m.pres._fade(mi)


func _unfade_all() -> void:
	m.pres.clear_reveal()


func _look(mat) -> String:
	var sv = m.pres.selection_view
	if mat == null: return "wood"
	for pair in [["mat_ghost", "grey"], ["mat_outside", "grey"], ["mat_hidden_ghost", "pale"], ["mat_hidden_shown", "pale"]]:
		if pair[0] in sv and sv.get(pair[0]) == mat: return pair[1]
	if mat == m.mat_sibling: return "teal"
	if mat is ShaderMaterial: return "wave"
	if mat is StandardMaterial3D and is_equal_approx(mat.albedo_color.a, m.pres.REVEAL_ALPHA): return "faded"
	return "other:" + str(mat)


func _shot_and_list(name: String) -> void:
	await harness._frames(3)
	await harness._shot(name)
	var ids := []
	for n in m.pres.bodies_root.get_children():
		if n.has_meta("body_mesh"): ids.append(String(n.name))
	ids.sort()
	for bid in ids:
		var n := _node(bid)
		var e: MeshInstance3D = n.get_meta("edges")
		var layers := []
		for c in n.get_children():
			if c is StaticBody3D: layers.append(c.collision_layer)
		print("LOOK %s %s shown=%s look=%s edges=%s/%s clicks=%s" % [name, bid, n.visible, _look(n.material_override),
			e.visible, "wave" if e.material_override != null else "-", layers])

extends RefCounted
## UI scenario; shared input, timing and assertions live in harness.gd.

const Main := preload("res://main.gd")
const Harness := preload("res://tests/harness.gd")
var harness: Harness
var m: Main:
	get: return harness.m


func run() -> void:
	# 5b. Linked copies (T12): a row of linked copies, the tint while editing, outside and shared holes, U, Detach
	await harness._fresh("linked", harness._plank(1, Vector3.ZERO, Vector3(100, 50, 18)))
	await harness._view(Vector3(250, 25, 0), -25, -50, 1.6)
	await harness._grab(Vector3(0, 25, 18))
	await harness._key(KEY_ALT)
	await harness._key(KEY_RIGHT)                         # lock red
	await harness._drag_to(Vector3(80, 25, 18), 6)
	await harness._type("150\n")
	await harness._frames(4)
	await harness._type("3x\n")
	await harness._wait_wave()
	var row: Array = harness._shown_ids()
	var fams := {}
	for b in row: fams[m.sel.body_family.get(b, "")] = true
	harness._ok("a 3x copy makes 4 linked boards", row.size() == 4 and fams.size() == 1 and not fams.has(""), [row, m.sel.body_family])
	var copy_b: String = row[2]
	m.set_tool("push")
	await harness._drag_to(Vector3(325, 25, 18), 4)
	harness._ok("hovering a copy from outside omits the shared-edit hint",
		m.sel.siblings_of(copy_b).size() == 3 and not m.ui_tip.text.contains("changes 4 linked boards"),
		[m.sel.hover_body, m.sel.siblings_of(copy_b), m.ui_tip.text])
	harness._ok("from outside the row Push/Pull's tip says it adds to this board only and how to reach every copy",
		m.ui_tip.text.contains("adds to this board only") and m.ui_tip.text.contains("double-click into the row")
			and not m.ui_tip.text.contains("linked boards"), m.ui_tip.text)
	await harness._view(Vector3(350, 25, 18), -25, -50, 0.8)          # close enough that the start isn't within snapping range
	await harness._rect(Vector3(338, 18, 18), Vector3(358, 38, 18), "20,20")
	await harness._push(Vector3(348, 28, 18), Vector3(348, 28, 8), "-18")
	await harness._view(Vector3(250, 25, 0), -25, -50, 1.6)
	await harness._wait_wave()
	var outside_cut := harness._bodies()
	harness._ok("the outside hole cuts only the picked third station",
		m.doc.ops.back().get("outside", false) and row.all(func(b):
			return is_equal_approx(outside_cut[b].volume_mm3, (100.0 * 50 - (400 if b == copy_b else 0)) * 18)), outside_cut)
	m.set_tool("push")
	await harness._drag_to(Vector3(475, 25, 18), 4)
	await harness._key(KEY_U)
	await harness._wait_wave()
	var uniq: String = m.sel.hover_body
	harness._ok("U makes the board under the cursor its own", uniq != "" and m.sel.body_family.get(uniq, "x") == "", [uniq, m.sel.body_family])
	await harness._drag_to(Vector3(175, 25, 18), 4)
	var det: String = m.sel.hover_body
	await harness._menu("detach")
	await harness._wait_wave()
	harness._ok("Edit > Detach from array takes it out of the row", m.sel.body_array.get(det, "x") == "" and m.sel.body_family.get(det, "") != "", [det, m.sel.body_array, m.sel.body_family])

	await _component_row()

	await _outside_stack()

	await _inside_member()

	await _right_click_unique()


func _inside_member() -> void:
	"""H665 (A73), as William did in bundle 203707: double-click into one board of a row, draw a rectangle on its end
	and pull it out. By default a separate piece on every copy; Option pressed before the pull starts joins it."""
	var plank := harness._plank(1, Vector3.ZERO, Vector3(100, 50, 18))
	await harness._fresh("inside_member", plank + [{"id": "mv1", "type": "move", "targets": ["b1"],
		"vector": [150, 0, 0], "copy": true, "count": 3, "new_ids": ["b2", "b3", "b4"]}])
	var row := [harness.id("b1"), harness.id("b2"), harness.id("b3"), harness.id("b4")]
	await harness._view(Vector3(210, 25, 18), -25, -55, 0.7)
	m.set_tool("select")
	await harness._double_click_at(Vector3(235, 30, 18))           # into the second board, as William entered b5
	harness._ok("H665 double-click enters the row's second board", m.sel.context == "component:" + row[1], m.sel.context)
	await harness._rect(Vector3(215, 12, 18), Vector3(235, 32, 18), "20,20")
	await harness._key(KEY_P)
	await harness._drag_to(Vector3(225, 22, 18), 10); await harness._press()
	await harness._drag_to(Vector3(225, 22, 30), 10)
	var mesh: Mesh = m.overlay.mesh
	harness._ok("H665 the pull's preview is on every board of the row",
		mesh != null and mesh.get_aabb().size.x > 0.4, mesh.get_aabb() if mesh != null else null)
	m.doc.test_delay_ms = 600
	await harness._type("12\n")
	var pull: Dictionary = m.doc.ops.back()
	var draft: Node3D = m.pres.draft_layer.drafts.get(pull.id)
	harness._ok("H665 the drafts show a piece on each of the four boards before FreeCAD answers",
		draft != null and draft.get_child_count() == 4, draft.get_child_count() if draft != null else 0)
	await harness._wait_wave()
	m.doc.test_delay_ms = 0
	var b := harness._bodies()
	var pieces: Array = [pull.get("body", "")] + pull.get("copies", {}).values()
	harness._ok("H665 the default pull inside makes a separate piece on every board, each at its own board's place",
		pull.type == "new_board" and pull.get("copies", {}).size() == 3 and pieces.all(func(p):
			return b.has(p) and is_equal_approx(b[p].volume_mm3, 4800.0))
		and harness.offsets_of(pieces, row).size() == 1, [pull, harness.offsets_of(pieces, row)])
	await harness._rect(Vector3(195, 12, 18), Vector3(210, 32, 18), "15,20")
	await harness._key(KEY_P)
	await harness._key(KEY_ALT)                                     # before the pull, as at -39.6 s in 203451
	await harness._drag_to(Vector3(202, 22, 18), 10); await harness._press()
	await harness._drag_to(Vector3(202, 22, 30), 10)
	await harness._type("12\n")
	await harness._wait_wave()
	var joined: Dictionary = m.doc.ops.back()
	var after := harness._bodies()
	harness._ok("H665 Option pressed before the pull joins it, on every board",
		joined.type == "push_pull" and row.all(func(r): return is_equal_approx(after[r].volume_mm3, b[r].volume_mm3 + 3600.0)),
		[joined, row.map(func(r): return after[r].volume_mm3)])
	# H675: Move's copy and Rotate's copy of the piece, still inside the row, are on every board too
	m.set_tool("select")
	await harness._key(KEY_ESCAPE)                                   # out of the board, as William would,
	await harness._double_click_at(Vector3(228, 25, 30))            # then into its piece
	harness._ok("H675 a double-click on the piece enters it, still inside the row",
		m.sel.context.begins_with("component:"), [m.sel.context, pull.get("body", "")])
	await harness._grab(Vector3(228, 25, 30))
	await harness._key(KEY_ALT)
	await harness._key(KEY_LEFT)                                     # lock green
	await harness._drag_to(Vector3(235, 45, 30), 6)
	await harness._type("20\n")
	await harness._wait_wave()
	var copied: Dictionary = m.doc.ops.back()
	harness._ok("H675 Move's copy inside the row goes on every board", copied.type == "move" and copied.get("copy", false)
		and copied.get("detach", false) and _pieces_of(4800.0) == 8, [copied, _pieces_of(4800.0)])
	m.set_tool("select")
	m.sel.set_selection([pull.get("body", "")])
	m.set_tool("rotate")
	await harness._frames(1)
	await harness._key(KEY_ALT)
	await harness._click_at(Vector3(215, 12, 30))
	await harness._click_at(Vector3(235, 12, 30))
	await harness._type("90\n")
	await harness._wait_wave()
	var turned: Dictionary = m.doc.ops.back()
	harness._ok("H675 Rotate's copy inside the row goes on every board", turned.type == "rotate" and turned.get("copy", false)
		and turned.get("detach", false) and _pieces_of(4800.0) == 12, [turned, _pieces_of(4800.0)])
	# H762: Move's mirror inside the row carries a group id the worker makes nothing of there; the window copes
	m.set_tool("select")
	m.sel.set_selection([pull.get("body", "")])
	await harness._grab(Vector3(228, 25, 30))
	await harness._key(KEY_M)
	await harness._key(KEY_ALT)
	await harness._key(KEY_RIGHT)                                   # lock red
	await harness._drag_to(Vector3(245, 25, 30), 6)
	await harness._press()
	await harness._wait_wave()
	var mirrored: Dictionary = m.doc.ops.back()
	harness._ok("H762 Move's mirror inside the row goes on every board, with no rejection",
		mirrored.type == "mirror" and _pieces_of(4800.0) == 16 and m.doc.ops.back().id == mirrored.id,
		[mirrored, _pieces_of(4800.0), m.sel.context])
	await harness._key(KEY_ESCAPE)
	await _member_copy()
	await _member_copy_with_pieces()
	await _loose_piece()


func _pieces_of(volume: float) -> int:
	return harness._bodies().values().filter(func(b): return is_equal_approx(b.volume_mm3, volume)).size()


func _member_copy() -> void:
	"""H762 (I136): Move's copy of one board inside a row is one more board, and the preview shows just that one."""
	var plank := harness._plank(1, Vector3.ZERO, Vector3(100, 50, 18))
	await harness._fresh("member_copy", plank + [{"id": "mv1", "type": "move", "targets": ["b1"],
		"vector": [150, 0, 0], "copy": true, "count": 3, "new_ids": ["b2", "b3", "b4"]}])
	await harness._view(Vector3(210, 60, 18), -25, -55, 0.7)
	m.set_tool("select")
	await harness._double_click_at(Vector3(200, 25, 18))
	await harness._grab(Vector3(200, 25, 18))
	await harness._key(KEY_ALT)
	await harness._key(KEY_LEFT)                                     # lock green
	await harness._drag_to(Vector3(200, 115, 18), 6)
	var mesh: Mesh = m.overlay.mesh
	harness._ok("H762 the preview of a copy inside a row is one board",
		mesh != null and mesh.get_aabb().size.x < 0.15,
		[m.sel.context, mesh.get_aabb() if mesh != null else null])
	var before := harness._bodies().size()
	await harness._type("90\n")
	await harness._wait_wave()
	var copied: Dictionary = m.doc.ops.back()
	harness._ok("H762 and FreeCAD makes exactly that one board (I136)", copied.type == "move"
		and copied.get("copy", false) and copied.get("detach", false) and harness._bodies().size() == before + 1,
		[copied, before, harness._bodies().size()])
	await harness._key(KEY_ESCAPE)


func _member_copy_with_pieces() -> void:
	"""H770 (T544): after double-clicking into one board of a row that has pieces, Move's copy preview
	shows the board and its pieces, matching what FreeCAD confirms."""
	var plank := harness._plank(1, Vector3.ZERO, Vector3(100, 50, 18))
	await harness._fresh("member_copy_pieces", plank + [{"id": "mv1", "type": "move", "targets": ["b1"],
		"vector": [150, 0, 0], "copy": true, "count": 3, "new_ids": ["b2", "b3", "b4"]}])
	var row := [harness.id("b1"), harness.id("b2"), harness.id("b3"), harness.id("b4")]
	await harness._view(Vector3(210, 60, 18), -25, -55, 0.7)
	m.set_tool("select")
	await harness._double_click_at(Vector3(235, 30, 18))
	await harness._rect(Vector3(215, 12, 18), Vector3(235, 32, 18), "20,20")
	await harness._push(Vector3(225, 22, 18), Vector3(225, 22, 30), "12")
	await harness._wait_wave()
	var before := harness._bodies()
	var aid: String = m.sel.body_assembly.get(row[1], "")
	var attached: Array = m.sel.attached_descendants([row[1]])
	var members: Array = m.sel.members_of(aid) if aid != "" else []
	await harness._grab(Vector3(175, 25, 18))
	await harness._key(KEY_ALT)
	await harness._key(KEY_LEFT)                                     # lock green
	await harness._drag_to(Vector3(175, 115, 18), 6)
	var mesh: Mesh = m.overlay.mesh
	var preview_aabb: AABB = mesh.get_aabb() if mesh != null else AABB()
	var preview_mm := [
		preview_aabb.position.x * 1000.0, -preview_aabb.end.z * 1000.0, preview_aabb.position.y * 1000.0,
		preview_aabb.end.x * 1000.0, -preview_aabb.position.z * 1000.0, preview_aabb.end.y * 1000.0,
	]
	await harness._type("90\n")
	await harness._wait_wave()
	var after := harness._bodies()
	var added := after.keys().filter(func(id): return not before.has(id))
	var lo := Vector3(INF, INF, INF)
	var hi := -lo
	for id in added:
		var bb: Array = after[id].world_bbox
		lo = lo.min(Vector3(bb[0], bb[1], bb[2]))
		hi = hi.max(Vector3(bb[3], bb[4], bb[5]))
	var confirmed_mm := [lo.x, lo.y, lo.z, hi.x, hi.y, hi.z]
	var match_bbox: bool = mesh != null and added.size() == 2
	if match_bbox:
		for i in 6:
			if absf(preview_mm[i] - confirmed_mm[i]) > 0.1:
				match_bbox = false
				break
	harness._ok("H770 the copy preview of a row board matches the confirmed board and its piece",
		match_bbox,
		{"context": m.sel.context, "aid": aid, "members": members, "attached": attached,
			"added": added, "preview_mm": preview_mm, "confirmed_mm": confirmed_mm,
			"row_b2": m.sel.body_row.get(row[1], "")})
	await harness._key(KEY_ESCAPE)


func _loose_piece() -> void:
	"""H675 (I103 (3), A73): a loose linked copy has no outside, so a piece pulled off one is on every copy, and Make
	Unique takes the piece along with its board."""
	var plank := harness._plank(1, Vector3.ZERO, Vector3(100, 50, 18))
	await harness._fresh("loose_piece", plank + [
		{"id": "mv1", "type": "move", "targets": ["b1"], "vector": [200, 0, 0], "copy": true, "new_ids": ["b2"]},
		{"id": "mv2", "type": "move", "targets": ["b1"], "vector": [0, 150, 0], "copy": true, "new_ids": ["b3"]}])
	await harness._view(Vector3(150, 100, 18), -25, -55, 1.0)
	await harness._rect(Vector3(215, 12, 18), Vector3(235, 32, 18), "20,20")
	await harness._push(Vector3(225, 22, 18), Vector3(225, 22, 30), "12")
	await harness._wait_wave()
	var pull: Dictionary = m.doc.ops.back()
	harness._ok("H675 a piece pulled off a loose linked copy is on every copy, each at its own board's place",
		pull.type == "new_board" and _pieces_of(4800.0) == 3 and _each_on(pull).size() == 1,
		[pull, _pieces_of(4800.0), _each_on(pull)])
	m.set_tool("push")
	await harness._drag_to(Vector3(275, 25, 18), 4)
	await harness._key(KEY_U)
	await harness._wait_wave()
	var unique_op: Dictionary = m.doc.ops.back()
	harness._ok("H675 U on that copy keeps its piece on it, and the others' pieces stay",
		unique_op.type == "make_unique" and _pieces_of(4800.0) == 3 and _each_on(pull).size() == 1,
		[unique_op, _each_on(pull)])


func _each_on(pull: Dictionary) -> Dictionary:
	"""Each piece's place on its own board (the pull's board, and each copy's), as a set."""
	var on := {pull.get("support", ""): pull.get("body", "")}
	on.merge(pull.get("copies", {}))
	var out := {}
	for board in on:
		var pb: Array = harness._bbox(on[board])
		var rb: Array = harness._bbox(board)
		if pb.is_empty() or rb.is_empty():
			out["missing " + str(on[board])] = true
			continue
		out[str([snappedf(pb[0] - rb[0], 0.01), snappedf(pb[1] - rb[1], 0.01), snappedf(pb[2] - rb[2], 0.01)])] = true
	return out


func _outside_stack() -> void:
	var plank := harness._plank(1, Vector3.ZERO, Vector3(100, 50, 18))
	await harness._fresh("outside_stack", plank + [{"id": "mv1", "type": "move", "targets": ["b1"],
		"vector": [150, 0, 0], "copy": true, "count": 3, "new_ids": ["b2", "b3", "b4"]}])
	var first := harness.id("b1")
	var third := harness.id("b3")
	await harness._view(Vector3(200, 25, 18), -25, -55, 0.7)
	await harness._rect(Vector3(172, 12, 18), Vector3(192, 32, 18), "20,20")
	await harness._push(Vector3(182, 22, 18), Vector3(182, 22, 30), "12")
	await harness._wait_wave()
	var piece: String = m.doc.ops.back().get("body", "")
	harness._ok("A52 adds one separate piece at the picked second station",
		harness._shown_ids().size() == 5 and harness._bodies().get(piece, {}).get("volume_mm3", 0.0) == 4800.0
		and m.sel.body_row.get(piece, "") == first and m.doc.ops.back().get("outside", false), m.doc.ops.back())
	await harness._view(Vector3(350, 25, 18), -25, -55, 0.7)
	await harness._rect(Vector3(322, 12, 18), Vector3(342, 32, 18), "20,20")
	await harness._push(Vector3(332, 22, 18), Vector3(332, 22, 0), "-18")
	await harness._wait_wave()
	var before := harness._bodies()
	harness._ok("A52 only the third station has the outside hole",
		before[third].volume_mm3 == 82800.0 and before[first].volume_mm3 == 90000.0, before)
	await _move_on_axis(Vector3(370, 32, 18), Vector3.RIGHT, KEY_RIGHT, "10mm")
	await harness._wait_wave()
	var moved := harness._bodies()
	harness._ok("A52 moving the row carries its piece and cut",
		moved[piece].world_bbox[0] == before[piece].world_bbox[0] + 10
		and moved[third].world_bbox[0] == before[third].world_bbox[0] + 10
		and moved[third].volume_mm3 == 82800.0, moved)
	await harness._view(Vector3(60, 25, 18), -25, -55, 0.25)
	m.set_tool("select")
	await harness._double_click_at(Vector3(85, 30, 18))
	await harness._rect(Vector3(55, 12, 18), Vector3(75, 32, 18), "20,20")
	var points: PackedVector3Array = m.pres.profiles.rects[m.doc.ops.back().id].pts
	var centre := (points[0] + points[2]) * 0.5
	await harness._push(centre, centre - Vector3(0, 0, 18), "-18")
	await harness._wait_wave()
	var after := harness._bodies()
	harness._ok("A52 the inside cut reaches all four boards and the outside hole stays",
		not m.doc.ops.back().get("outside", false) and [first, harness.id("b2"), third, harness.id("b4")].all(func(b):
			return after[b].volume_mm3 == moved[b].volume_mm3 - 7200.0)
		and after[piece].world_bbox == moved[piece].world_bbox, after)


func _component_row() -> void:
	var plank := harness._plank(1, Vector3.ZERO, Vector3(100, 50, 18))
	await harness._fresh("component_row", plank + [{"id": "mv1", "type": "move", "targets": ["b1"],
		"vector": [150, 0, 0], "copy": true, "count": 5, "new_ids": ["b2", "b3", "b4", "b5", "b6"]}])
	var row := harness._shown_ids()
	var original := harness.id("b1")
	var member := harness.id("b2")
	var third := harness.id("b3")
	var top := Vector3(200, 25, 18)
	var end := Vector3(250, 25, 9)
	await harness._view(Vector3(410, 25, 18), 0, -80, 2.0)
	m.set_tool("select")
	await harness._click_at(top)
	harness._ok("I82(a) one click selects the original and five array copies",
		row.size() == 6 and m.sel.selection.size() == 6 and row.all(func(b): return m.sel.selection.has(b)), m.sel.selection)
	var before := harness._bodies()
	await _move_on_axis(top, Vector3.RIGHT, KEY_RIGHT, "25mm")
	await harness._wait_wave()
	var after := harness._bodies()
	harness._ok("I82(a) outside Move translates all six once",
		row.all(func(b): return is_equal_approx(after[b].world_bbox[0], before[b].world_bbox[0] + 25)), m.doc.ops.back())
	await harness._key_cmd(KEY_Z)
	await harness._wait_wave()
	m.set_tool("select")
	await harness._double_click_at(top)
	harness._ok("I82(b) double-click enters the picked copy and tints all five siblings",
		m.sel.context == "component:" + member and m.sel.in_context(member) and row.all(func(b):
			return b == member or m.bodies_root.get_node(b).material_override == m.mat_sibling), m.sel.context)
	harness._ok("I82 original outline is on the first board", _outline_on(original))

	await harness._view(end, 65, -22, 0.7)
	await _edit_end(end, true)
	after = harness._bodies()
	harness._ok("I82(c) the end edit lengthens all six boards",
		row.all(func(b): return is_equal_approx(after[b].volume_mm3, 120.0 * 50 * 18)), m.ui_sync.text)
	await harness._view(top, -25, -60, 0.7)
	await harness._rect(Vector3(182, 12, 18), Vector3(202, 32, 18), "20mm,20mm")
	m.doc.test_delay_ms = 600
	await harness._push(Vector3(192, 22, 18), Vector3(192, 22, 0), "-18mm")
	_check_sibling_drafts("I82(c) all five siblings show the cut while FreeCAD is still answering", -18.0)
	await harness._wait_wave()
	after = harness._bodies()
	harness._ok("I82(c) the same through-hole is cut in all six",
		row.all(func(b): return is_equal_approx(after[b].volume_mm3, (120.0 * 50 - 20 * 20) * 18)), m.ui_sync.text)

	await harness._view(top, 0, -80, 0.7)
	await _move_on_axis(Vector3(228, 32, 18), Vector3(0, 1, 0), KEY_LEFT, "80mm")
	await harness._wait_wave()
	var moved := harness._bodies()
	harness._ok("A55 inside off-axis Move converts to Point link array and leaves the shape linked",
		moved[member].row == original and moved[member].array != "" and moved[member].family == moved[original].family
		and is_equal_approx(moved[member].world_bbox[1] - after[member].world_bbox[1], 80)
		and row.all(func(b): return b == member or moved[b].world_bbox == after[b].world_bbox), m.doc.ops.back())
	await harness._key_cmd(KEY_Z)
	await harness._wait_wave()
	harness._ok("I82(d) one Undo restores array membership and position",
		m.sel.body_row[member] == original and harness._bbox(member)[1] == 0.0 and m.sel.context == "component:" + member)

	m.set_tool("select")
	await harness._drag_to(Vector3(228, 32, 18), 4)
	await harness._key(KEY_U)
	await harness._wait_wave()
	harness._ok("I82(e) U preserves a unique copy's position as an array member",
		m.sel.body_family[member] == "" and m.sel.body_row[member] == original and harness._bbox(member)[0] == 150.0)
	var unique_end := end + Vector3(20, 0, 0)
	await harness._view(unique_end, 65, -22, 0.7)
	await _edit_end(unique_end)
	var unique := harness._bodies()
	harness._ok("I82(e) the unique copy edits alone",
		unique[member].volume_mm3 > after[member].volume_mm3 and row.all(func(b):
			return b == member or unique[b].volume_mm3 == after[b].volume_mm3), m.ui_sync.text)
	await harness._key_cmd(KEY_Z)
	await harness._wait_wave()
	await harness._key_cmd(KEY_Z)
	await harness._wait_wave()
	await harness._key(KEY_ESCAPE)

	await harness._view(Vector3(180, 25, 18), 0, -80, 1.3)
	m.set_tool("select")
	await harness._drag_to(Vector3(75, 32, 18), 4)
	await harness._key(KEY_U)
	await harness._wait_wave()
	harness._ok("I82(f) making the original unique promotes a remaining link",
		m.sel.body_row[original] == "" and m.sel.body_row[third] == member
		and m.sel.body_family[original] == "" and m.sel.body_family[member] == m.sel.body_family[third], m.sel.body_row)
	await harness._double_click_at(Vector3(375, 32, 18))
	harness._ok("I82(f) entering a survivor marks the new original",
		m.sel.context == "component:" + third and _outline_on(member), m.sel.context_source())
	await harness._key_cmd(KEY_Z)
	await harness._wait_wave()
	harness._ok("I82(f) Undo restores the original outline inside the component", _outline_on(original))
	await harness._key(KEY_ESCAPE)
	harness._ok("Esc from the survivor's component returns to its array", m.sel.context == "row:" + original)
	await harness._key(KEY_ESCAPE)
	harness._ok("I82 original outline clears on leaving the array", m.pres.selection_view._source_outline.mesh == null)


	# Leave the vacated slot in the model via a real off-axis move (A55), then enter and leave its row.
	m.sel.enter_context_of(member)
	m.doc.add_op("move", {"targets": [member], "vector": [0, 100, 0], "detach": true})
	await harness._wait_wave()
	m.sel.go_to_level(0)
	var outline: MeshInstance3D = m.pres.selection_view.empty_slots_node
	var outside := outline == null or outline.mesh == null
	await harness._view(Vector3(175, 25, 18), 0, -80, 1.4)
	await harness._double_click_at(Vector3(75, 32, 18))
	outline = m.pres.selection_view.empty_slots_node
	var shown = m.sel.context == "row:" + original and outline != null and outline.mesh != null
	await harness._key(KEY_ESCAPE)
	harness._ok("A47 a vacant slot has a dashed outline only inside its array",
		outside and shown and outline.mesh == null, m.sel.context)


func _right_click_at(p_model: Vector3) -> void:
	var s: Vector2 = await harness._mouse_to(p_model)
	var events := []
	for pressed in [true, false]:
		var ev := InputEventMouseButton.new()
		ev.button_index = MOUSE_BUTTON_RIGHT; ev.pressed = pressed
		ev.position = s; ev.global_position = s
		events.append(ev)
	await harness._deliver(events, null, 1)


func _view_menu_index(tag: String) -> int:
	var menu: PopupMenu = m.menus.view_menu
	if menu == null or not menu.visible: return -1
	for i in menu.item_count:
		var id := menu.get_item_id(i)
		if id >= 0 and id < m.menus.VIEW_MENU.size() and m.menus.VIEW_MENU[id].size() > 1 and m.menus.VIEW_MENU[id][1] == tag:
			return i
	return -1


func _right_click_unique() -> void:
	"""H697 (T469): right-clicking a row member from outside says it selected the whole row and offers Make unique (U)."""
	var plank := harness._plank(1, Vector3.ZERO, Vector3(100, 50, 18))
	await harness._fresh("right_click_unique", plank + [{"id": "mv1", "type": "move", "targets": ["b1"],
		"vector": [150, 0, 0], "copy": true, "count": 3, "new_ids": ["b2", "b3", "b4"]}])
	var row := [harness.id("b1"), harness.id("b2"), harness.id("b3"), harness.id("b4")]
	await harness._view(Vector3(275, 25, 0), 0, -80, 1.5)
	m.set_tool("select")
	m.sel.set_selection([])

	await _right_click_at(Vector3(350, 25, 18))
	var menu: PopupMenu = m.menus.view_menu
	var first_text := menu.get_item_text(0) if menu != null and menu.item_count > 0 else ""
	var first_disabled := menu.is_item_disabled(0) if menu != null and menu.item_count > 0 else false
	var delete_idx := _view_menu_index("delete")
	var unique_idx := _view_menu_index("unique")
	harness._ok("H697 right-clicking a row member from outside shows a greyed row header and Make unique after Delete",
		menu != null and menu.visible
		and first_disabled and first_text.begins_with("Row of 4 linked ") and first_text.contains("double-click to pick one")
		and delete_idx >= 0 and unique_idx == delete_idx + 1 and not menu.is_item_disabled(unique_idx),
		[first_text, first_disabled, delete_idx, unique_idx])

	var unique_id := menu.get_item_id(unique_idx)
	menu.hide()
	await harness._menu_settle()
	menu.id_pressed.emit(unique_id)
	await harness._wait_wave()
	var others := [row[0], row[1], row[3]]
	var other_fams := {}
	for b in others: other_fams[m.sel.body_family.get(b, "")] = true
	harness._ok("H697 Make unique from the right-click menu makes only that board unique",
		m.sel.body_family.get(row[2], "x") == "" and other_fams.size() == 1 and not other_fams.has(""),
		[row[2], m.sel.body_family])

	# Unique board that is still inside the row: row header drops "linked", Make unique greyed with its reason
	m.sel.set_selection([])
	await _right_click_at(Vector3(350, 25, 18))
	first_text = menu.get_item_text(0)
	unique_idx = _view_menu_index("unique")
	harness._ok("H697 right-clicking a unique board still in a row omits 'linked' and greys Make unique with its reason",
		not first_text.contains("linked") and unique_idx >= 0 and menu.is_item_disabled(unique_idx)
		and menu.get_item_text(unique_idx).contains("has no copies"),
		[first_text, menu.get_item_text(unique_idx) if unique_idx >= 0 else ""])
	menu.hide()

	# Empty space: no row header, Make unique greyed with its reason
	m.sel.set_selection([])
	await _right_click_at(Vector3(275, 250, 0))
	first_text = menu.get_item_text(0)
	unique_idx = _view_menu_index("unique")
	harness._ok("H697 right-clicking empty space has no row header and greys Make unique",
		not first_text.begins_with("Row of ") and unique_idx >= 0 and menu.is_item_disabled(unique_idx),
		[first_text, menu.get_item_text(unique_idx) if unique_idx >= 0 else ""])
	menu.hide()

	# Inside an entered row: no row header, Make unique enabled on a member
	await harness._double_click_at(Vector3(50, 25, 18))
	await _right_click_at(Vector3(200, 25, 18))
	first_text = menu.get_item_text(0)
	unique_idx = _view_menu_index("unique")
	harness._ok("H697 inside an entered row there is no row header and Make unique is enabled on a member",
		m.sel.context.begins_with("row:") and not first_text.begins_with("Row of ")
		and unique_idx >= 0 and not menu.is_item_disabled(unique_idx),
		[m.sel.context, first_text, unique_idx])
	menu.hide()
	await harness._key(KEY_ESCAPE)

	# Plain standalone board: no row header, Make unique greyed with its reason
	await harness._fresh("right_click_plain", plank)
	await harness._view(Vector3(50, 25, 0), 0, -80, 1.0)
	m.set_tool("select")
	m.sel.set_selection([])
	await _right_click_at(Vector3(50, 25, 18))
	menu = m.menus.view_menu
	first_text = menu.get_item_text(0)
	unique_idx = _view_menu_index("unique")
	harness._ok("H697 right-clicking a plain board has no row header and greys Make unique with its reason",
		not first_text.begins_with("Row of ") and unique_idx >= 0 and menu.is_item_disabled(unique_idx)
		and menu.get_item_text(unique_idx).contains("has no copies"),
		[first_text, menu.get_item_text(unique_idx) if unique_idx >= 0 else ""])
	menu.hide()


func _move_on_axis(point: Vector3, direction: Vector3, axis: Key, value: String) -> void:
	await harness._grab(point)
	await harness._key(axis)
	await harness._drag_to(point + direction * 120, 6)
	await harness._type(value + "\n")


func _edit_end(end: Vector3, check_preview := false) -> void:
	m.set_tool("push")
	await harness._click_at(end)
	await harness._drag_to(end + Vector3(55, 0, 0), 6)
	if check_preview:
		var mesh: Mesh = m.overlay.mesh
		harness._ok("I82(c) the end drag draws along the whole row before committing",
			mesh != null and mesh.get_aabb().size.x > 0.75)
		m.doc.test_delay_ms = 600
	await harness._type("20mm\n")
	if check_preview:
		_check_sibling_drafts("I82(c) all five sibling end drafts persist until FreeCAD answers", 20.0)
	await harness._wait_wave()


func _check_sibling_drafts(label: String, distance: float) -> void:
	var op: Dictionary = m.doc.ops.back()
	var draft: Node3D = m.pres.draft_layer.drafts.get(op.id)
	var placed := []
	if draft != null:
		for piece in draft.get_children():
			var bounds: AABB = piece.mesh.get_aabb()
			placed.append(snappedf(bounds.position.x * 1000.0, 0.01))
	placed.sort()
	harness._ok(label, m.doc.requests.in_flight and op.get("distance") == distance and placed.size() == 6
		and range(1, 6).all(func(i): return is_equal_approx(placed[i] - placed[i - 1], 150.0)), [op, placed])


func _outline_on(board: String) -> bool:
	var outline: MeshInstance3D = m.pres.selection_view._source_outline
	if outline == null or outline.mesh == null or m.sel.context_source() != board: return false
	return is_equal_approx(outline.mesh.get_aabb().position.x * 1000.0, harness._bbox(board)[0])

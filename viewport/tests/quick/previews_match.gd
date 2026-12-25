extends RefCounted
## H752 (T533): Previews that match what FreeCAD will do (P21).
## Covers:
## 1. H658: Move's draft includes mirrored followers (bundle 201422: b2, b3, b4) and matches FreeCAD's final boxes.
## 2. H699: Move's draft shows the face-to-face ties it will make when move_snap_ties is on.
## 3. H717: Stopped cuts on oblique planar corners draw their predicted removal at once.
## 4. H675: Inside an entered board, a piece just pulled there is pickable at once and after FreeCAD confirms.

const Main := preload("res://main.gd")
const Harness := preload("res://tests/harness.gd")
const Ties := preload("res://ties.gd")
var harness: Harness
var m: Main:
	get: return harness.m


func _tris_box(tris: PackedVector3Array) -> Array:
	var lo := Vector3(INF, INF, INF)
	var hi := -lo
	for q in tris:
		lo = lo.min(q)
		hi = hi.max(q)
	return [lo.x, lo.y, lo.z, hi.x, hi.y, hi.z]


func _box_close(a: Array, b: Array, tol := 0.05) -> bool:
	if a.size() != 6 or b.size() != 6: return false
	for i in 6:
		if absf(float(a[i]) - float(b[i])) > tol: return false
	return true


func run() -> void:
	await _test_bundle_201422_followers()
	await _test_move_snap_draft_ties()
	await _test_oblique_stopped_cut()
	await _test_entered_board_piece_pickable()


func _test_bundle_201422_followers() -> void:
	var ops := [
		{"id": "r1", "type": "rect", "plane": {"origin": [0.0, 0.0, 0.0], "normal": [0.0, 0.0, 1.0]}, "corner": [0.0, 0.0], "size": [914.4, 50.8]},
		{"id": "nb1", "type": "new_board", "target": {"rect": "r1"}, "distance": 203.2, "body": "b1"},
		{"id": "r2", "type": "rect", "plane": {"origin": [0.0, 0.0, 2032.0], "normal": [0.0, 0.0, 1.0]}, "corner": [0.0, 0.0], "size": [914.4, 50.8]},
		{"id": "nb2", "type": "new_board", "target": {"rect": "r2"}, "distance": 152.4, "body": "b2"},
		{"id": "mv1", "type": "move", "targets": ["b2"], "selection": false, "vector": [0.0, 0.0, -152.4], "copy": false},
		{"id": "rs1", "type": "resize_stock", "target": {"face": {"body": "b2", "normal": [-1.0, 0.0, 0.0], "point": [0.0, 18.0, 1940.0]}}, "distance": 127.0},
		{"id": "rs2", "type": "resize_stock", "target": {"face": {"body": "b2", "normal": [-1.0, 0.0, 0.0], "point": [-127.0, 18.0, 1956.0]}}, "distance": -254.0},
		{"id": "rs3", "type": "resize_stock", "target": {"face": {"body": "b2", "normal": [1.0, 0.0, 0.0], "point": [914.4, 5.0, 1942.0]}}, "distance": -127.0},
		{"id": "ft1", "type": "fit", "body": "b1", "target_body": "b2", "axis": 0, "reverse": false, "fit_mode": 0,
			"face": {"normal": [1.0, 0.0, 0.0], "point": [787.4, 0.0, 1879.6]}},
		{"id": "pp1", "type": "push_pull", "target": {"face": {"body": "b1", "normal": [-1.0, 0.0, 0.0], "point": [0.0, 26.0, 96.0]}}, "distance": -127.0},
		{"id": "r3", "type": "rect", "plane": {"on": {"body": "b2", "normal": [1.0, 0.0, 0.0], "point": [787.4, 0.0, 2032.0]}}, "corner": [0.0, -2032.0], "size": [50.8, 2032.0]},
		{"id": "nb3", "type": "new_board", "target": {"rect": "r3"}, "distance": 127.0, "body": "b3", "support": "b2"},
		{"id": "m1", "type": "mirror", "targets": ["b3"], "new_ids": ["b4"], "group": "a1",
			"plane": {"normal": [1.0, 0.0, 0.0], "point": [457.2, 0.0, 1927.677]}},
	]
	var cases := [
		["X+100", Vector3(100, 0, 0)],
		["Z-100", Vector3(0, 0, -100)],
		["Y+50", Vector3(0, 50, 0)],
	]
	for c in cases:
		var label: String = c[0]
		var vec: Vector3 = c[1]
		await harness._fresh("previews_match_201422_" + label, ops)
		var b2 := harness.id("b2")
		var b3 := harness.id("b3")
		var b4 := harness.id("b4")
		m.set_tool("move")
		var tool = m.tools["move"]
		tool.reset()
		tool.state = {"body": b2, "unit": {"id": b2, "kind": "board", "bodies": [b2]}, "tris": m.pres.body_tris[b2], "ref": Vector3(457, 25, 1950)}
		m.doc.test_delay_ms = 250
		tool.commit_move(vec)
		var oid: String = tool.last_action.get("id", "")
		var draft: Dictionary = m.pres.draft_layer.bodies.get(oid, {})
		var has_all: bool = draft.has(b2) and draft.has(b3) and draft.has(b4)
		var draft_boxes := {}
		if has_all:
			for bid in [b2, b3, b4]:
				draft_boxes[bid] = _tris_box(draft[bid].tris)
		m.doc.test_delay_ms = 0
		await harness._wait_wave()
		var ok := has_all
		var details := {}
		for bid in [b2, b3, b4]:
			var real_box: Array = []
			for sb in m.sel.shown_boards:
				if sb.get("id") == bid: real_box = sb.get("world_bbox", [])
			var db: Array = draft_boxes.get(bid, [])
			details[bid] = {"draft": db, "real": real_box}
			if not _box_close(db, real_box, 0.1): ok = false
		harness._ok("H658 %s draft carries b2, b3 and mirrored b4 matching FreeCAD" % label, ok, details)


func _test_move_snap_draft_ties() -> void:
	var prev_snap: bool = Ties.switches.get("move_snap_ties", false)
	Ties.switches["move_snap_ties"] = true
	var ops := harness._plank(1, Vector3(0, 0, 0), Vector3(100, 50, 500)) \
		+ harness._plank(2, Vector3(400, 0, 0), Vector3(100, 50, 500)) \
		+ harness._plank(3, Vector3(2100, 0, 200), Vector3(300, 50, 60))
	ops[ops.size() - 1]["ties"] = Ties.op_switches()   # nb3 gets SSTies so FreeCAD ties it on move
	await harness._fresh("previews_match_move_ties", ops)
	await harness._view(Vector3(250, 25, 250), -25, -20, 2.5)
	var b3 := harness.id("b3")
	var b1 := harness.id("b1")
	var b2 := harness.id("b2")
	m.set_tool("move")
	var tool = m.tools["move"]
	tool.reset()
	tool.state = {"body": b3, "unit": {"id": b3, "kind": "board", "bodies": [b3]}, "tris": m.pres.body_tris[b3], "ref": Vector3(2250, 25, 230)}
	m.doc.test_delay_ms = 250
	tool.commit_move(Vector3(-2000, 0, 0))
	var draft_targets := []
	for k in m.pres.ties._drafts:
		var t: Dictionary = m.pres.ties._drafts[k]
		if String(t.get("board", "")) == b3:
			draft_targets.append(String(t.get("target_board", "")))
	draft_targets.sort()
	var want_targets := [b1, b2]
	want_targets.sort()
	m.doc.test_delay_ms = 0
	await harness._wait_wave()
	var real_targets := []
	for sb in m.sel.shown_boards:
		if sb.get("id") == b3:
			for t in sb.get("ties", []):
				real_targets.append(String(t.get("target_board", "")))
	real_targets.sort()
	Ties.switches["move_snap_ties"] = prev_snap
	harness._ok("H699 Move draft shows the face-to-face ties FreeCAD makes",
		draft_targets == want_targets and real_targets == want_targets,
		{"draft": draft_targets, "real": real_targets})


func _test_oblique_stopped_cut() -> void:
	await harness._fresh("previews_match_oblique", harness._plank(1, Vector3.ZERO, Vector3(120, 60, 40)))
	var b1 := harness.id("b1")
	# Chamfer the top-front edge (y=0, z=40) by 15mm to create two oblique 135° corners along X.
	m.doc.add_action("chamfer", {"targets": [{"body": b1, "a": [0.0, 0.0, 40.0], "b": [120.0, 0.0, 40.0]}],
		"kind": "equal", "size": 15.0})
	m.doc.flush_sync()
	await harness._wait_wave()
	m.set_tool("fillet")
	var ft = m.tools["fillet"]
	ft.set_variant("chamfer")
	var edge := {"body": b1, "a": Vector3(0.0, 15.0, 40.0), "b": Vector3(120.0, 15.0, 40.0)}
	var info: Dictionary = ft._edge_info(edge)
	var before_count: int = m.pres.body_tris[b1].size()
	var pred: Dictionary = ft._stopped_prediction(edge, info, {"kind": "equal", "size": 5.0}, Vector3(20.0, 15.0, 40.0), Vector3(100.0, 15.0, 40.0)) if not info.is_empty() else {}
	var has_pred: bool = not pred.is_empty() and pred.has("pieces") and pred.pieces.size() > 0
	var pred_tris: int = pred.pieces[0].tris.size() if has_pred else 0
	var dot_n: float = absf(info.faces[0].normal.dot(info.faces[1].normal)) if not info.is_empty() else 0.0
	harness._ok("H717 stopped cut on oblique planar corner predicts removal at once",
		dot_n > 0.1 and has_pred and pred_tris > 0 and pred_tris != before_count,
		{"dot_n": dot_n, "has_pred": has_pred, "pred_tris": pred_tris, "before_tris": before_count})


func _test_entered_board_piece_pickable() -> void:
	await harness._fresh("previews_match_entered", harness._plank(1, Vector3.ZERO, Vector3(80, 40, 18)))
	await harness._view(Vector3(160, 20, 9), -20, -35, 1.4)
	# Copy b1 into a row of 2
	await harness._grab(Vector3(0, 20, 18))
	await harness._key(KEY_ALT)
	await harness._key(KEY_RIGHT)
	await harness._drag_to(Vector3(80, 20, 18), 6)
	await harness._type("160\n")
	await harness._wait_wave()
	var row := harness._shown_ids()
	var b1: String = row[0]
	var b2: String = row[1]
	# Enter the second board (isolated component)
	m.sel.enter_context_of(b2)
	harness._ok("H675 entered board context", m.sel.context == "component:" + b2, m.sel.context)
	# Pull a new separate piece on b2's top face with delayed FreeCAD answer
	var rect_id := m.doc.next_id("r")
	var piece_id := m.doc.next_id("b")
	m.doc.add_action("rect", {"id": rect_id, "plane": {"on": {"body": b2, "normal": [0.0, 0.0, 1.0], "point": [180.0, 10.0, 18.0]}},
		"corner": [20.0, 10.0], "size": [20.0, 20.0]})
	m.doc.test_delay_ms = 250
	m.doc.add_action("new_board", {"target": {"rect": rect_id}, "distance": 12.0, "body": piece_id, "support": b2})
	var draft_pickable: bool = m.sel.in_context(piece_id) and not m.sel.in_context(b1)
	m.doc.test_delay_ms = 0
	await harness._wait_wave()
	var confirmed_pickable: bool = m.sel.in_context(piece_id) and not m.sel.in_context(b1)
	harness._ok("H675 piece pulled inside entered board is pickable immediately and after FreeCAD confirms",
		draft_pickable and confirmed_pickable,
		{"context": m.sel.context, "piece": piece_id, "draft": draft_pickable, "confirmed": confirmed_pickable})

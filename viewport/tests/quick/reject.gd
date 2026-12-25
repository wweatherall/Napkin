extends RefCounted
## UI scenario; shared input, timing and assertions live in harness.gd.

const Main := preload("res://main.gd")
const Document := preload("res://document.gd")
const Harness := preload("res://tests/harness.gd")
var harness: Harness
var m: Main:
	get: return harness.m


class FakeClient extends RefCounted:
	var sent: Array = []
	func send(d: Dictionary) -> void: sent.append(d.duplicate(true))


func run() -> void:
	_check_headless()

	# Without animation (no wave): removed at once with history reason, unrelated edit kept
	await harness._fresh("reject_nowave", harness._plank(1, Vector3.ZERO, Vector3(100, 100, 18)))
	var bad_rn := m.doc.add_op("rename", {"kind": "board", "object_id": "b_missing", "label": "Missing"}, false)
	var keep_r := m.doc.add_op("rect", {"plane": {"normal": [0, 0, 1], "origin": [600, 0, 0]}, "size": [40, 40]})
	await harness._wait_confirm()
	var rn_step: Dictionary = m.doc.model_history_tree.display_step(bad_rn.id)
	harness._ok("unanimated rejection removes itself with reason and keeps unrelated edit",
		m.doc.op_of(bad_rn.id).is_empty() and not m.doc.op_of(keep_r.id).is_empty()
		and rn_step.get("failed", false) and not str(rn_step.get("reason", "")).is_empty(),
		[m.doc.ops.map(func(o): return o["id"]), rn_step])

	# 7. A rejection takes what built on it (Q7) — also checks late wave completion after model switch
	await harness._fresh("reject", harness._plank(1, Vector3.ZERO, Vector3(300, 200, 18)))
	var new_ids := m.doc.ops.map(func(o): return o["id"])
	m.rejections.on_wave_finished(bad_rn.id)
	m.rejections.on_wave_finished(harness.id("r1"))
	harness._ok("late wave completion after changing models leaves new model intact",
		m.doc.ops.map(func(o): return o["id"]) == new_ids, [m.doc.ops.map(func(o): return o["id"]), new_ids])

	await harness._view(Vector3(300, 150, 30), -30, -40, 1.6)
	var doc: Document = m.doc
	doc.test_delay_ms = 2500       # the answer comes after the last push below, on a busy machine too (H806)
	m.rejections.last_reject_note = ""
	var removals := [0]
	var on_removed := func(): removals[0] += 1
	doc.removed.connect(on_removed)
	m.pres.draft_layer.draft_tests.reject_next = true
	await harness._rect(Vector3(400, 0, 0), Vector3(500, 100, 0), "100,100")
	await harness._push(Vector3(450, 50, 0), Vector3(450, 50, 50), "50")
	await harness._rect(Vector3(420, 20, 50), Vector3(480, 80, 50), "60,60")
	await harness._push(Vector3(450, 50, 50), Vector3(450, 50, 70), "20")
	await harness._rect(Vector3(0, 300, 0), Vector3(100, 400, 0), "100,100")
	await harness._push(Vector3(50, 350, 0), Vector3(50, 350, 30), "30")
	await harness.until(func(): return m.rejections.last_reject_note != "", 5000)   # until the red wave's message (T48)
	await harness._wait_wave()
	doc.removed.disconnect(on_removed)
	var note: String = m.rejections.last_reject_note
	var ids: Array = doc.ops.map(func(o): return o["id"])
	# the pull off the rejected board makes an attached piece (A61): b3 went with it, so the last board is b4
	harness._ok("the rejected board and the 2 actions built on it go; the rest stays",
		ids == [harness.id("r1"), harness.id("pp1"), harness.id("r2"), harness.id("r4"), harness.id("nb3")] and harness._shown_ids() == [harness.id("b1"), harness.id("b4")], [ids, harness._shown_ids()])
	harness._ok("one message for all three", note.contains("2 actions that built on it"), note)
	harness._ok("animated rejection triggers one removal resync", removals[0] == 1, removals[0])
	var rejected_root := harness.id("nb2")
	var step: Dictionary = doc.model_history_tree.display_step(rejected_root)
	harness._ok("rejected action records failure and readable reason in history",
		step.get("failed", false) and not str(step.get("reason", "")).is_empty(), step)
	doc.undo()
	await harness._wait_confirm()
	harness._ok("undo after rejection undoes the surviving edit",
		doc.ops.map(func(o): return o["id"]) == [harness.id("r1"), harness.id("pp1"), harness.id("r2"), harness.id("r4")],
		doc.ops.map(func(o): return o["id"]))
	doc.redo()
	await harness._wait_confirm()

	# A drawing refused while its pull's distance is being typed: the pull ends, nothing is added.
	m.set_tool("push")
	await harness._click(Vector3(50, 350, 30))
	var push = m.tools["push"]
	push.state["rect"] = "r_refused"
	var before: int = doc.ops.size()
	push.commit_push(20.0)
	harness._ok("a pull whose drawing was refused meanwhile just ends", doc.ops.size() == before and not push.in_gesture(),
		[doc.ops.size(), before, push.state])

	await _check_moved_drawings()


func _draft_min_x(node: Node3D) -> float:
	if node == null or not (node is MeshInstance3D): return NAN
	var mesh: Mesh = (node as MeshInstance3D).mesh
	if mesh == null: return NAN
	var box := mesh.get_aabb()
	return box.position.x * 1000.0


func _check_moved_drawings() -> void:
	"""H833: a moved or turned drawing keeps its place after a refused or undone pull (ground, face, twice, board moved too)."""
	var doc: Document = m.doc
	var pres = m.pres
	var profiles = pres.profiles
	var draft_layer = pres.draft_layer

	# 1. Ground rect moved once, ground circle moved twice, ground polygon turned — each pulled and refused (and undone).
	await harness._fresh("reject_moved_ground", [
		{"id": "r1", "type": "rect", "plane": {"normal": [0, 0, 1], "origin": [0, 0, 0]}, "size": [40, 30]},
		{"id": "mv1", "type": "move", "targets": ["r1"], "vector": [100, 0, 0]},
		{"id": "c1", "type": "circle", "plane": {"normal": [0, 0, 1], "origin": [0, 100, 0]}, "radius": 20},
		{"id": "mv2", "type": "move", "targets": ["c1"], "vector": [60, 0, 0]},
		{"id": "mv3", "type": "move", "targets": ["c1"], "vector": [50, 0, 0]},
		{"id": "p1", "type": "polygon", "plane": {"normal": [0, 0, 1], "origin": [0, 200, 0]}, "radius": 25, "sides": 6, "x": [1, 0, 0]},
		{"id": "rt1", "type": "rotate", "targets": ["p1"], "centre": [50, 200, 0], "axis": [0, 0, 1], "angle": 90},
	])
	pres.board_view.rebuild_history_drawings()
	await harness._view(Vector3(100, 100, 0), 0, -80, 1.2)
	var r1 := harness.id("r1")
	var c1 := harness.id("c1")
	var p1 := harness.id("p1")
	var p1_pts_before: PackedVector3Array = profiles.rects[p1].pts.duplicate()

	# Refused pull (waveless and animated wave) on moved ground rect
	var bad_r := doc.add_op("new_board", {"target": {"rect": r1}, "distance": 0, "body": doc.next_id("b")})
	await harness._wait_confirm()
	harness._ok("refused pull on moved ground rect keeps its moved draft and pts",
		doc.op_of(bad_r.id).is_empty() and draft_layer.drafts.has(r1)
		and profiles.rects[r1].pts[0].is_equal_approx(Vector3(100, 0, 0))
		and absf(_draft_min_x(draft_layer.drafts[r1]) - 100.0) < 0.1,
		[profiles.rects.get(r1), _draft_min_x(draft_layer.drafts.get(r1))])

	var wave_bid := doc.next_id("b")
	var wave_tris: PackedVector3Array = profiles.rects[r1].tris
	var bad_rw := doc.add_op("new_board", {"target": {"rect": r1}, "distance": 0, "body": wave_bid}, true, {
		"pieces": [{"tris": wave_tris, "style": "draft", "line_color": Color(0.6, 0.35, 0), "body_id": wave_bid, "replace": false}],
		"wave": {"origin": Vector3(120, 15, 0), "tris": wave_tris, "is_new": true, "bodies": [wave_bid], "attach": "drafts"}})
	await harness._wait_wave()
	harness._ok("animated refused pull on moved ground rect keeps its moved draft and pts",
		doc.op_of(bad_rw.id).is_empty() and draft_layer.drafts.has(r1)
		and profiles.rects[r1].pts[0].is_equal_approx(Vector3(100, 0, 0))
		and absf(_draft_min_x(draft_layer.drafts[r1]) - 100.0) < 0.1,
		[profiles.rects.get(r1), _draft_min_x(draft_layer.drafts.get(r1))])

	# Refused pull on circle moved twice (60 + 50 = 110, radius 20 -> min x = 90)
	var bad_c := doc.add_op("new_board", {"target": {"rect": c1}, "distance": 0, "body": doc.next_id("b")})
	await harness._wait_confirm()
	harness._ok("refused pull on twice-moved circle keeps both moves",
		doc.op_of(bad_c.id).is_empty() and draft_layer.drafts.has(c1)
		and absf(_draft_min_x(draft_layer.drafts[c1]) - 90.0) < 0.1,
		[_draft_min_x(draft_layer.drafts.get(c1)), profiles.rects.get(c1, {}).get("pts", PackedVector3Array()).slice(0, 2)])

	# Refused pull on turned polygon (rotated 90 deg about (50, 200, 0): centre moves to (50, 150, 0), first corner to (50, 175, 0))
	var bad_p := doc.add_op("new_board", {"target": {"rect": p1}, "distance": 0, "body": doc.next_id("b")})
	await harness._wait_confirm()
	harness._ok("refused pull on turned polygon keeps its rotation",
		doc.op_of(bad_p.id).is_empty() and draft_layer.drafts.has(p1)
		and profiles.rects[p1].pts[0].is_equal_approx(p1_pts_before[0])
		and profiles.rects[p1].pts[0].is_equal_approx(Vector3(50, 175, 0)),
		[profiles.rects.get(p1, {}).get("pts", PackedVector3Array()).slice(0, 2), p1_pts_before.slice(0, 2)])

	# Undone pull on moved ground rect
	var ok_r := doc.add_op("new_board", {"target": {"rect": r1}, "distance": 18, "body": doc.next_id("b")})
	await harness._wait_wave()
	m.undo()
	harness._ok("undone pull on moved ground rect restores it at its moved place",
		doc.op_of(ok_r.id).is_empty() and draft_layer.drafts.has(r1)
		and profiles.rects[r1].pts[0].is_equal_approx(Vector3(100, 0, 0))
		and absf(_draft_min_x(draft_layer.drafts[r1]) - 100.0) < 0.1,
		[profiles.rects.get(r1), _draft_min_x(draft_layer.drafts.get(r1))])
	await harness._wait_wave()

	# 2. Drawing on a board's face: moved along the face, and moved together with its board.
	var face_ops := harness._plank(1, Vector3.ZERO, Vector3(200, 120, 18))
	face_ops.append({"id": "r2", "type": "rect", "plane": {"on": {"body": "b1", "point": [20, 20, 18], "normal": [0, 0, 1]}}, "size": [30, 20]})
	face_ops.append({"id": "mv_face", "type": "move", "targets": ["r2"], "vector": [40, 15, 0]})
	face_ops.append({"id": "mv_both", "type": "move", "targets": ["b1", "r2"], "vector": [150, 0, 0]})
	await harness._fresh("reject_moved_face", face_ops)
	pres.board_view.rebuild_history_drawings()
	var b1 := harness.id("b1")
	var r2 := harness.id("r2")
	var expected_pos := Vector3(210, 35, 18)   # 20 + 40 + 150, 20 + 15, 18
	var bad_f := doc.add_op("push_pull", {"target": {"rect": r2}, "distance": 0})
	await harness._wait_confirm()
	harness._ok("refused pull on face drawing whose board also moved keeps its place and owner",
		doc.op_of(bad_f.id).is_empty() and draft_layer.drafts.has(r2)
		and profiles.rects[r2].on == b1 and profiles.rects[r2].pts[0].is_equal_approx(expected_pos)
		and absf(_draft_min_x(draft_layer.drafts[r2]) - 210.0) < 0.1,
		[profiles.rects.get(r2), _draft_min_x(draft_layer.drafts.get(r2))])

	var ok_f := doc.add_op("push_pull", {"target": {"rect": r2}, "distance": -6})
	await harness._wait_wave()
	m.undo()
	harness._ok("undone pull on face drawing whose board also moved keeps its place and owner",
		doc.op_of(ok_f.id).is_empty() and draft_layer.drafts.has(r2)
		and profiles.rects[r2].on == b1 and profiles.rects[r2].pts[0].is_equal_approx(expected_pos)
		and absf(_draft_min_x(draft_layer.drafts[r2]) - 210.0) < 0.1,
		[profiles.rects.get(r2), _draft_min_x(draft_layer.drafts.get(r2))])
	await harness._wait_wave()


func _check_headless() -> void:
	var hdoc := Document.new()
	var fake := FakeClient.new()
	hdoc.client = fake
	hdoc.op_contracts = {"push_pull": {"refers_to": ["target.rect"]}}
	var r1 := hdoc.add_op("rect", {"plane": {"normal": [0, 0, 1], "origin": [0, 0, 0]}, "size": [10, 10]}, false)
	var pp1 := hdoc.add_op("push_pull", {"target": {"rect": r1.id}, "distance": 18, "body": "b1"}, false)
	var r2 := hdoc.add_op("rect", {"plane": {"normal": [0, 0, 1], "origin": [200, 0, 0]}, "size": [10, 10]})
	hdoc.on_sync_reply({"cmd": "sync", "ok": true, "seq": hdoc.requests.awaiting.get("sync", -1), "outdir": "", "result": {
		"how": "applied", "rev": 1, "boards": [],
		"ops": [{"id": r1.id, "status": "error", "message": "bad"}, {"id": pp1.id, "status": "error", "message": "gone"}, {"id": r2.id, "status": "ok"}]}})
	var r1_node: Dictionary = hdoc.model_history_tree.display_step(r1.id)
	var pp1_node: Dictionary = hdoc.model_history_tree.display_step(pp1.id)
	harness._ok("headless document removes parent and dependent in one resync, keeps unrelated edit and records reasons",
		hdoc.ops.map(func(o): return o["id"]) == [r2.id]
		and fake.sent.size() == 2 and fake.sent[1]["oplog"]["ops"].map(func(o): return o["id"]) == [r2.id]
		and r1_node.get("failed", false) and r1_node.get("reason", "") == "bad"
		and pp1_node.get("failed", false) and pp1_node.get("reason", "") == "gone",
		[hdoc.ops, fake.sent.size(), r1_node, pp1_node])
	hdoc.finish_rejection(r1.id)
	hdoc.finish_rejection(r2.id)
	harness._ok("headless late finish_rejection does not touch surviving op", hdoc.ops.map(func(o): return o["id"]) == [r2.id])
	hdoc.reset()
	var after := hdoc.add_op("rect", {"plane": {"normal": [0, 0, 1], "origin": [0, 0, 0]}, "size": [10, 10]}, false)
	hdoc.finish_rejection(after.id)
	harness._ok("headless finish_rejection after reset leaves new model intact", hdoc.ops.map(func(o): return o["id"]) == [after.id])
	hdoc.free()

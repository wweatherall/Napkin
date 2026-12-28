extends RefCounted
## H788 (T561): what a rail needs. A pick lands exactly on a board's face wherever the board stands, a tenon joins at both
## ends, a rectangle locked to an axis plane belongs to the board whose face it lies on, a shoulder pull leaves the tenons,
## and an arrow after a finished move sends it along that axis.

const Main := preload("res://main.gd")
const Harness := preload("res://tests/harness.gd")
var harness: Harness
var m: Main:
	get: return harness.m


func run() -> void:
	await picks_on_the_face()
	await corner_names_a_seen_face()
	await tenon_at_both_ends()
	await locked_rectangle()
	await shoulder_pull()
	await arrow_after_a_move()


func _volume(alias: String) -> float:
	return harness._bodies().get(harness.id(alias), {}).get("volume_mm3", 0.0)


func _refused() -> String:
	return m.rejections.reject_note


func picks_on_the_face() -> void:
	"""Boards off the 0.1 mm Godot rounds a trimesh to: along X, Y and Z, one turned, and its copy in a row."""
	var ops: Array = harness._plank(1, Vector3(0.056, 0.044, 0), Vector3(200.037, 19.063, 40.052))
	ops += harness._plank(2, Vector3(0.056, 100.044, 0), Vector3(19.063, 200.037, 40.052))
	ops += harness._plank(3, Vector3(100.056, 100.044, 0), Vector3(19.063, 40.052, 200.037))
	ops += harness._plank(4, Vector3(300.056, 0.044, 0), Vector3(19.063, 200.037, 40.052))
	ops.append({"id": "q1", "type": "rotate", "targets": ["b4"], "centre": [300.056, 0.044, 0], "axis": [0, 0, 1], "angle": 23.0})
	ops.append({"id": "mv1", "type": "move", "targets": ["b2"], "vector": [0, 300.023, 0], "copy": true, "count": 2, "new_ids": ["b5", "b6"]})
	await harness._fresh("joinery_picks", ops)
	await m.get_tree().physics_frame
	var worst := 0.0
	var where := []
	var tried := {}
	for b in m.pres.body_tris:
		var tris: PackedVector3Array = m.pres.body_tris[b]
		for i in range(0, tris.size(), 3):
			var n := (tris[i + 2] - tris[i]).cross(tris[i + 1] - tris[i]).normalized()      # clockwise from outside
			var at := (tris[i] + tris[i + 1] + tris[i + 2]) / 3.0
			if absf(n.z) > 0.5: continue
			m.cam.global_position = Main.m2g(at + n * 60.0 + Vector3(0, 0, 30))
			m.cam.look_at(Main.m2g(at))
			var hit: Dictionary = m.infer.pick(m.cam.unproject_position(Main.m2g(at)))
			if not hit.get("hit", false) or hit.body != b or hit.normal.dot(n) < 0.999: continue
			tried[b] = tried.get(b, 0) + 1
			var off := absf((Vector3(hit.point) - tris[i]).dot(n))
			if off > worst:
				worst = off; where = [b, hit.point, n]
	m.camera_rig.update_camera()
	harness._ok("every side of all six boards was picked", tried.size() == 6 and tried.values().all(func(k): return k == 8), tried)
	harness._ok("a pick lies on the board's own face, within FreeCAD's 0.01 mm", worst < 0.005, [worst, where])


func corner_names_a_seen_face() -> void:
	"""Exactly on a corner of the outline the back of a hidden face is as near as the faces you see: never that one."""
	var size := Vector3(200, 100, 18)
	await harness._fresh("joinery_corner", harness._plank(1, Vector3.ZERO, size))
	var wrong := []
	var hits := 0
	for yaw in [-30, 30, 150, -150]:
		await harness._view(Vector3(200, 50, 30), yaw, -40, 0.6)
		await m.get_tree().physics_frame
		for k in 12:
			var at := Vector3(size.x * (k % 2), size.y * (k / 2 % 3) / 2.0, size.z * (k / 6))
			var hit: Dictionary = m.infer.pick(m.cam.unproject_position(Main.m2g(at)))
			if hit.get("body", "") != harness.id("b1") or at.distance_to(hit.point) > 0.1: continue
			hits += 1
			if (at - size / 2.0).dot(hit.normal) < 0.0: wrong.append([yaw, at, hit.normal])
	harness._ok("a pick on a corner or an edge names a face the board has there", hits > 8 and wrong.is_empty(), [hits, wrong])


func tenon_at_both_ends() -> void:
	"""The coffee table's short apron (H781, row 9)."""
	var at := Vector3(378.079, -763.456, 0)
	var size := Vector3(19.05, 381, 76.2)
	await harness._fresh("joinery_tenons", harness._plank(1, at, size))
	var whole := size.x * size.y * size.z
	for far in [false, true]:
		var y := at.y + (size.y if far else 0.0)
		var out := Vector3(0, 1 if far else -1, 0)
		await harness._view(Vector3(387, y, 40), 145.0 if far else 25.0, -20, 0.35)
		await m.get_tree().physics_frame
		m.grid_snap = false
		await harness._rect(Vector3(384.03, y, 20.03), Vector3(390, y, 60), "6,50")
		await harness._wait_confirm()
		m.grid_snap = true
		harness._ok("a rectangle on the %s end is taken" % ("far" if far else "near"), _refused() == "" and m.doc.ops.back().type == "rect"
			and m.doc.ops.back().plane.has("on"), [_refused(), m.doc.ops.back()])
		var plane: Dictionary = m.doc.ops.back().plane
		var inside := Vector3(387, y, 45)
		await harness._push(inside, inside + out * 15, "16", m.tools["push"].how == "separate")
		await harness._wait_wave()
		harness._ok("its pull joins the board", m.doc.ops.back().type == "push_pull" and harness._shown_ids() == [harness.id("b1")]
			and absf(_volume("b1") - whole - (2 if far else 1) * 6 * 50 * 16) < 1.0, [m.doc.ops.back(), _volume("b1") - whole, plane])


func locked_rectangle() -> void:
	"""The door, row 20: the plane locked square to red, the first click on the corner the end shares with the front."""
	var sizes := Vector3(300, 200, 40)
	for rotated in [false, true]:
		await harness._fresh("joinery_lock", harness._plank(1, Vector3(100, 0, 0), sizes))
		await harness._view(Vector3(100, 50, 20), -60, -25, 0.8)
		m.set_tool("rect")
		if rotated: m.tools["rect"].set_variant("rotated")
		await harness._drag_to(Vector3(140, 0, 20), 4)
		await harness._key(KEY_RIGHT)
		await harness._drag_to(Vector3(100, 0, 0), 6); await harness._press()
		if rotated:
			await harness._drag_to(Vector3(100, 80, 0), 6)
			await harness._type("80\n")
		await harness._drag_to(Vector3(100, 80, 20), 6)
		var tip: String = m.tools["rect"].tip()
		await harness._type("20\n" if rotated else "80,20\n")
		await harness._wait_confirm()
		var op: Dictionary = m.doc.ops.back()
		var pts: PackedVector3Array = m.pres.profiles.rects.get(op.id, {}).get("pts", PackedVector3Array())
		var lo := Vector3(INF, INF, INF)
		var hi := -lo
		for p in pts:
			lo = lo.min(p); hi = hi.max(p)
		var name := "Rotated Rectangle" if rotated else "Rectangle"
		harness._ok("%s locked to the plane of a board's end is on that end, and says so first" % name,
			op.type == "rect" and op.plane.get("on", {}).get("body", "") == harness.id("b1") and tip.contains("on left face of")
			and lo.is_equal_approx(Vector3(100, 0, 0)) and hi.is_equal_approx(Vector3(100, 80, 20)), [op, tip, lo, hi])
		await harness._push(Vector3(100, 40, 10), Vector3(70, 40, 10), "30", m.tools["push"].how == "separate")
		await harness._wait_wave()
		harness._ok("%s: Join into one solid joins it" % name, harness._shown_ids() == [harness.id("b1")]
			and absf(_volume("b1") - 300 * 200 * 40 - 30 * 80 * 20) < 1.0, [m.doc.ops.back(), _volume("b1")])
	# Off every board, a locked rectangle is still a free one.
	m.set_tool("rect")
	m.tools["rect"].set_variant("rect")
	await harness._drag_to(Vector3(20, -60, 0), 4)
	await harness._key(KEY_RIGHT)
	await harness._press()
	await harness._drag_to(Vector3(20, -20, 40), 6)
	await harness._type("30,30\n")
	await harness._wait_confirm()
	harness._ok("a locked rectangle off every board stays free", m.doc.ops.back().type == "rect" and not m.doc.ops.back().plane.has("on"), m.doc.ops.back())


func shoulder_pull() -> void:
	"""The door, row 18: the bare part of a tenoned end pulled: the tenon stays. Pulled once FreeCAD has the tenon, and
	right after drawing it, while the window still takes the board for plain stock and asks for a whole-end resize."""
	for quick in [false, true]:
		await harness._fresh("joinery_shoulder", harness._plank(1, Vector3(100, 0, 0), Vector3(300, 200, 40)))
		await harness._view(Vector3(100, 100, 20), -60, -25, 0.8)
		await m.get_tree().physics_frame
		await harness._rect(Vector3(100, 50, 10), Vector3(100, 100, 30), "50,20")
		await harness._wait_confirm()
		if quick: m.doc.test_delay_ms = 1500
		await harness._push(Vector3(100, 75, 20), Vector3(70, 75, 20), "60", m.tools["push"].how == "separate")
		if not quick: await harness._wait_wave()
		await m.get_tree().physics_frame
		await harness._push(Vector3(100, 180, 20), Vector3(85, 180, 20), "12")
		m.doc.test_delay_ms = 0
		await harness._wait_wave()
		await harness._wait_confirm()
		harness._ok("a shoulder pulled 12 %s comes out 12 and the tenon keeps its end" % ("before FreeCAD answers" if quick else "later"),
			_refused() == "" and m.doc.ops.back().type == ("resize_stock" if quick else "push_pull")
			and absf(_volume("b1") - 300 * 200 * 40 - 60 * 50 * 20 - 12.0 * (200 * 40 - 50 * 20)) < 1.0
			and absf(harness._bbox(harness.id("b1"))[0] - 40.0) < 0.01,
			[_refused(), _volume("b1") - 300 * 200 * 40, harness._bbox(harness.id("b1")), m.doc.ops.back()])


func arrow_after_a_move() -> void:
	"""The table, row 4: M takes the selection at once (I84), so the click ends the move; ← then a distance is about it."""
	await harness._fresh("joinery_arrow", harness._plank(1, Vector3.ZERO, Vector3(100, 60, 40)))
	await harness._view(Vector3(100, 60, 20), -30, -50, 1.4)
	m.sel.set_selection([harness.id("b1")])
	m.set_tool("select")
	await harness._drag_to(Vector3(20, 20, 40), 4)
	await harness._key(KEY_M)
	harness._ok("with a selection, Move says you're holding it", m.tools["move"].state.get("active", false)
		and m.ui_hint.text.contains("holding the selection"), m.ui_hint.text)
	await harness._drag_to(Vector3(180, 20, 40), 8); await harness._press()
	await harness._wait_confirm()
	var n: int = m.doc.ops.size()
	var first: Dictionary = m.doc.ops.back().duplicate(true)
	harness._ok("the click ends that move", first.type == "move" and not m.tools["move"].state.get("active", false)
		and m.ui_hint.text.contains("grab a point"), [first, m.ui_hint.text])
	await harness._key(KEY_LEFT)
	harness._ok("an arrow says what a typed distance will do", m.tools["move"].tip().contains("green axis"), m.tools["move"].tip())
	await harness._drag_to(Vector3(180, 220, 40), 8)
	await harness._type("150\n")
	await harness._wait_wave()
	var op: Dictionary = m.doc.ops.back()
	harness._ok("← then 150 sends it 150 along green, the way the pointer went, in the same step", m.doc.ops.size() == n
		and op.id == first.id and Vector3(op.vector[0], op.vector[1], op.vector[2]).is_equal_approx(Vector3(0, 150, 0)), op)
	await harness._type("80\n")
	await harness._wait_wave()
	op = m.doc.ops.back()
	harness._ok("a number alone then changes its length", Vector3(op.vector[0], op.vector[1], op.vector[2]).is_equal_approx(Vector3(0, 80, 0)), op)

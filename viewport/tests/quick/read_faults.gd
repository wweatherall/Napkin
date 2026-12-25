extends RefCounted
## H817: faults the efficiency review found by reading, each shown failing on main with real events first.
const Main := preload("res://main.gd")
const Harness := preload("res://tests/harness.gd")
const Followers := preload("res://followers.gd")
var harness: Harness
var m: Main:
	get: return harness.m


func run() -> void:
	await _wave_carries_onto_the_answer()
	await _paused_fit_stays_still()
	await _fitted_row_copy_carries_whole()


## 5. When FreeCAD's answer arrives mid-wave, the running wave carries onto the new board: its faces as well as its
## edges (board_view `_show_boards` attaches it; the context pass that follows must not take it off the faces).
func _wave_carries_onto_the_answer() -> void:
	await harness._fresh("read_faults_wave", harness._plank(1, Vector3.ZERO, Vector3(200, 100, 18)))
	await harness._view(Vector3(100, 50, 20), -30, -40, 0.9)
	await harness.get_tree().physics_frame
	var b1 := harness.id("b1")
	await harness._key(KEY_P)
	await harness._drag_to(Vector3(100, 50, 18), 6)
	await harness._press()
	await harness._drag_to(Vector3(100, 50, 60), 6)
	harness.held.hold()
	await harness._type("40\n")
	await harness._frames(3)
	var oid: String = m.doc.ops.back().get("id", "")
	var running: bool = m.pres.waves.op_waves.has(oid)
	var speed := Engine.time_scale
	Engine.time_scale = 0.0                 # the wave holds where it is while the answer lands
	await harness._frames(1)
	harness.held.let_go()
	await harness._frames(2)
	var node: MeshInstance3D = null
	for c in m.pres.bodies_root.get_children():
		if String(c.name) == b1 and c.visible: node = c
	var face_mat = node.material_override if node != null else null
	var edge_mat = node.get_meta("edges").material_override if node != null else null
	var still: bool = m.pres.waves.op_waves.has(oid)
	await harness._shot("h817_wave_on_answer")
	Engine.time_scale = speed
	harness._ok("H817: FreeCAD's answer mid-wave keeps the wave on the board's faces, as on its edges",
		running and still and edge_mat is ShaderMaterial and face_mat is ShaderMaterial,
		[running, still, face_mat, edge_mat])
	await harness._wait_wave()


static func _bbox(tris: PackedVector3Array) -> Array:
	var lo := Vector3(INF, INF, INF)
	var hi := -lo
	for q in tris:
		lo = lo.min(q)
		hi = hi.max(q)
	return [lo.x, lo.y, lo.z, hi.x, hi.y, hi.z]


static func _box_err(a: Array, b: Array) -> float:
	var err := 0.0
	for i in mini(a.size(), b.size()):
		err = maxf(err, absf(float(a[i]) - float(b[i])))
	return err


## H817 row 14 (H827): a paused fit tells the window `does: "paused"`, so moving its target does not stretch the
## paused board in the draft — matching FreeCAD.
func _paused_fit_stays_still() -> void:
	await harness._fresh("read_faults_paused_fit",
		harness._plank(1, Vector3(0, 0, 0), Vector3(100, 50, 20))
		+ harness._plank(2, Vector3(200, 0, 0), Vector3(20, 100, 100)))
	var b1 := harness.id("b1")
	var b2 := harness.id("b2")
	var paused_tie := {
		"id": "fit:%s:0:0" % b1, "kind": "fit", "does": "paused", "held_by": "napkin",
		"board": b1, "target_board": b2, "label": "Board 2", "part": "right end",
		"point": [100.0, 25.0, 10.0], "normal": [1.0, 0.0, 0.0],
		"target_face": {"point": [200.0, 25.0, 10.0], "normal": [-1.0, 0.0, 0.0]},
	}
	m.pres.ties.apply_confirmed([{"id": b1, "ties": [paused_tie]}, {"id": b2, "ties": []}], false)
	var follows: Array = m.pres.ties.follows(b1)
	harness._ok("H817 row 14: paused fit stays in follows() with does=paused",
		follows.size() == 1 and follows[0].get("does", "") == "paused", follows)
	harness._ok("H817 row 14: paused fit is excluded from active_fits()",
		m.pres.ties.active_fits().is_empty(), m.pres.ties.active_fits())
	var env := {"fits": [paused_tie.merged({"point": Vector3(100, 25, 10), "normal": Vector3(1, 0, 0),
		"target_face": {"point": Vector3(200, 25, 10), "normal": Vector3(-1, 0, 0)}})],
		"has_body": func(id): return m.pres.body_tris.has(id),
		"triangles": func(id): return m.pres.body_tris.get(id, PackedVector3Array())}
	var plan := Followers.evaluate_move([b2], Vector3(40, 0, 0), env)
	harness._ok("H817 row 14: Move draft leaves the paused board still", not plan.actions.has(b1), plan.actions.keys())


## H817 row 23 (H827): a copy in a row whose source rides the target carries whole when the target moves, even
## though the copy's source is fitted to that target. Draft and FreeCAD agree.
func _fitted_row_copy_carries_whole() -> void:
	await harness._fresh("read_faults_row_carry", harness._plank(1, Vector3(0, 0, 0), Vector3(300, 120, 20)))
	var b1 := harness.id("b1")
	var r2: String = m.doc.add_op("rect", {"plane": {"on": {"body": b1, "normal": [0.0, 0.0, 1.0], "point": [20.0, 20.0, 20.0]}},
		"corner": [0.0, 0.0], "size": [80.0, 40.0]}).id
	var b2 := m.doc.next_id("b")
	var b3 := m.doc.next_id("b")
	var b4 := m.doc.next_id("b")
	m.doc.add_op("new_board", {"body": b2, "target": {"rect": r2}, "distance": 20.0, "support": b1,
		"ties": {"drawn_on_face": true, "between_faces": false, "corner": false}})
	m.doc.add_op("fit", {"body": b2, "target_body": b1, "axis": 0, "reverse": false, "fit_mode": 0,
		"face": {"point": [300.0, 60.0, 10.0], "normal": [1.0, 0.0, 0.0]}})
	m.doc.add_op("move", {"targets": [b2], "vector": [0.0, 50.0, 0.0], "copy": true, "count": 2, "new_ids": [b3, b4]})
	m.doc.add_op("delete", {"targets": [b2]})
	await harness._wait_confirm()
	var copy_ties: Array = m.pres.ties.follows(b3).filter(func(t): return t.get("kind", "") in ["fit", "pad"])
	harness._ok("H817 row 23: row copy riding its fit target arrives with does=carry",
		copy_ties.size() == 1 and copy_ties[0].get("does", "") == "carry", copy_ties)
	var before_copy := _bbox(m.pres.body_tris[b3])
	var env := {"fits": m.pres.ties.active_fits(), "attached": Callable(m.sel, "attached_descendants"),
		"has_body": func(id): return m.pres.body_tris.has(id),
		"triangles": func(id): return m.pres.body_tris.get(id, PackedVector3Array())}
	var plan := Followers.evaluate_move([b1], Vector3(80, 0, 0), env)
	harness._ok("H817 row 23: Move draft carries the copy whole by +80 mm (not stretching)",
		plan.actions.has(b3) and plan.actions[b3].kind == "move"
		and plan.actions[b3].vector.is_equal_approx(Vector3(80, 0, 0)), plan.actions.get(b3, {}))
	var draft_box := [before_copy[0] + 80.0, before_copy[1], before_copy[2], before_copy[3] + 80.0, before_copy[4], before_copy[5]]
	m.doc.add_op("move", {"targets": [b1], "vector": [80.0, 0.0, 0.0]})
	await harness._wait_confirm()
	var after_copy := _bbox(m.pres.body_tris[b3])
	harness._ok("H817 row 23: FreeCAD moves the copy to the exact same box as the draft (0 mm diff)",
		_box_err(draft_box, after_copy) < 0.05, [draft_box, after_copy])

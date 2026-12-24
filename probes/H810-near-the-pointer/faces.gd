extends RefCounted
## H810 changes 2 and 3: every face, edge and neighbour as the whole-board build gave it, to the digit; how often a
## board's faces are built; what they cost. `Old` is selection_view.gd before the change (run.sh puts it there).
const Harness := preload("res://tests/harness.gd")
const Old := preload("res://tests/h810_old_selection_view.gd")
const New := preload("res://selection_view.gd")
var harness: Harness
var m


func _same(a, b) -> bool: return var_to_bytes(a) == var_to_bytes(b)


func _compare(name: String) -> void:
	var bad := []; var tris_checked := 0; var edges_checked := 0
	var t_old := 0; var t_hover := 0; var t_find := 0; var t_edges := 0
	for bid in m.pres.body_tris:
		var tris: PackedVector3Array = m.pres.body_tris[bid]; var edges: PackedVector3Array = m.pres.body_edges[bid]
		var runs: Array = m.pres.mesh_runs(bid)
		var t := Time.get_ticks_usec()
		var old := Old.FaceRegions.new(tris, edges, runs[0], runs[1]); t_old += Time.get_ticks_usec() - t
		var step := maxi(1, tris.size() / 3 / 150)
		t = Time.get_ticks_usec()
		var hover := New.FaceRegions.new(tris, edges, runs[0], runs[1])
		hover.face(maxi(0, hover.face_of_triangle(0))); t_hover += Time.get_ticks_usec() - t
		t = Time.get_ticks_usec()
		New.FaceRegions.new(tris, edges, runs[0], runs[1]).find(Vector3.UP, Vector3.ZERO); t_find += Time.get_ticks_usec() - t
		t = Time.get_ticks_usec()
		New.FaceRegions.new(tris, edges, runs[0], runs[1])._need_edges(); t_edges += Time.get_ticks_usec() - t
		for i in range(0, tris.size() / 3, step):
			var a := tris[i * 3]; var b := tris[i * 3 + 1]; var c := tris[i * 3 + 2]
			var n := (c - a).cross(b - a).normalized(); var p := (a + b + c) / 3.0
			if n == Vector3.ZERO: continue
			tris_checked += 1
			var was := old.find(n, p)
			if was < 0: bad.append(["old found none", bid, i]); continue
			var fresh := New.FaceRegions.new(tris, edges, runs[0], runs[1])
			var hit := fresh.face_of_triangle(i)
			var ref := old.face_ref(bid, was, n)
			if not _same(ref, fresh.face_ref(bid, hit, n)): bad.append(["ref by triangle", bid, i, ref, fresh.face_ref(bid, hit, n)])
			if i % (step * 5) == 0 and not _same(ref, m.pres.selection_view.face_at(bid, n, p)): bad.append(["ref by search", bid, i])
			if not _same(old.faces[was].tris, m.pres.face_regions(bid).face(m.pres.face_regions(bid).find(ref.normal, ref.point)).tris): bad.append(["tris", bid, i])
		var now := New.FaceRegions.new(tris, edges, runs[0], runs[1])
		if not _same([old.by_edge, old.segments, old.faces.size()], [now.by_edge, now.segments, now.faces.size()]): bad.append(["edges", bid])
		for f in old.faces.size():
			if not _same(old.faces[f].edges, now.edges_round(f)): bad.append(["bounds", bid, f])
		for e in range(0, old.runs.size(), maxi(1, old.runs.size() / 20)):
			edges_checked += 1
			if not _same(old.faces_along(e), now.faces_along(e)): bad.append(["along", bid, e])
	print("H810 %s: %d triangles, %d edges, differ %d; all boards once: whole build %.1f ms, one hit %.1f, a search %.1f, with edges %.1f" % [name,
		tris_checked, edges_checked, bad.size(), t_old / 1000.0, t_hover / 1000.0, t_find / 1000.0, t_edges / 1000.0])
	harness._ok("H810 %s: every face the same, to the digit" % name, bad.is_empty(), bad.slice(0, 3))


func _look(bid: String) -> int:
	"""Ask for a board's face, its triangles and edges as the tools do; how many builds that took."""
	var was: int = m.pres.region_builds
	var tris: PackedVector3Array = m.pres.body_tris[bid]
	var n := (tris[2] - tris[0]).cross(tris[1] - tris[0]).normalized()
	var ref: Dictionary = m.tools["fillet"].ctx.model.face_at(bid, n, (tris[0] + tris[1] + tris[2]) / 3.0, 0)
	m.tools["fillet"].ctx.model.face_triangles(ref); m.tools["fillet"].ctx.model.face_edges(ref)
	return m.pres.region_builds - was


func run() -> void:
	m = harness.m
	await harness._fresh("h810f", JSON.parse_string(FileAccess.get_file_as_string("res://../probes/H789-trim-panel/door.json")))
	await harness._wait_wave()
	_compare("door")
	var ids: Array = m.pres.body_tris.keys()
	var a: String = ids[0]; var b: String = ids[1]
	m.pres.free_regions({})
	var counts := [_look(a), _look(b), _look(a), _look(b)]
	harness._ok("H810: one build a board on a first visit, none on a return", counts == [1, 1, 0, 0], counts)
	var look: String = m.pres.board_view._shown_files[a]
	m.appearance.apply([a])
	await harness._wait_wave()
	harness._ok("H810: a repaint is a new look and builds nothing", m.pres.board_view._shown_files[a] != look and _look(a) == 0)
	var before := var_to_bytes(m.pres.selection_view.face_at(a, Vector3.BACK, Vector3.ZERO))
	m.doc.add_op("move", {"targets": [a], "vector": [0.0, 0.0, 500.0], "detach": false}); m.doc.sync()
	await harness._wait_wave()
	harness._ok("H810: a moved board's faces are its new ones", _look(a) == 1)
	m.menus.run("undo"); await harness._frames(2)
	harness._ok("H810: an undo to a remembered state builds nothing", _look(a) == 0)
	harness._ok("H810: and gives that state's faces", before == var_to_bytes(m.pres.selection_view.face_at(a, Vector3.BACK, Vector3.ZERO)))
	await harness._wait_wave()
	await harness._fresh("h810g", JSON.parse_string(FileAccess.get_file_as_string("res://tests/curved_board_ops.json")))
	await harness._wait_wave()
	_compare("curved boards")

extends RefCounted
const Main := preload("res://main.gd")
const Harness := preload("res://tests/harness.gd")
const Geo := preload("res://tool_geometry.gd")
var harness: Harness
var m: Main:
	get: return harness.m

static func box(t: PackedVector3Array) -> Array:
	var lo := Vector3(INF, INF, INF); var hi := -lo
	for q in t: lo = lo.min(q); hi = hi.max(q)
	return [lo.snapped(Vector3.ONE * 0.1), hi.snapped(Vector3.ONE * 0.1)]

func run() -> void:
	var root := OS.get_environment("H793_BUNDLES")
	var raw = JSON.parse_string(FileAccess.get_file_as_string(root.path_join("2026-12-22 220745/ops.json")))
	var ops: Array = raw.ops
	var at := 0
	while ops[at].type != "new_board" or not String(ops[at].body).begins_with("b30_"): at += 1
	await harness._fresh("h793_probe", ops.slice(0, at))
	var b30 := String(ops[at].body)
	for i in range(at, ops.size()):
		var f: Dictionary = ops[i].duplicate(true)
		var type: String = f.type
		var old: String = f.id
		f.erase("id"); f.erase("type")
		f["history_apply"] = {"from": old, "batch": old}
		if type == "move" and f.get("copy", false): m.sel.set_selection([])
		elif type == "move": m.sel.set_selection(f.targets)
		m.doc.add_op(type, f, true, {"branch_replay": true})
		await harness._wait_wave()
		await harness._frames(25)
		var ov: Mesh = m.pres.selection_view._sel_overlay.mesh
		var one: Array = []
		var tris := PackedVector3Array()
		for b in m.sel.selection: tris.append_array(m.pres.body_tris.get(b, PackedVector3Array()))
		print("H793 ", old.get_slice("_", 0), " ", type, " drafts=", m.pres.ties.draft_count(), " live=", m.pres.ties.live_count(), " visible=", m.pres.ties.visible_count(),
			" b30=", box(m.pres.body_tris.get(b30, PackedVector3Array())),
			" overlay=", "-" if ov == null else str(ov.get_aabb()), " boards=", "-" if tris.is_empty() else str(m.pres.tri_mesh(tris, m.mat_selected).get_aabb()), " | ", m.ui_sync.text)
		if old.begins_with("mv19") or i == ops.size() - 1:
			if i == ops.size() - 1: m.sel.set_selection([]); await harness._frames(5)
			var st = JSON.parse_string(FileAccess.get_file_as_string(root.path_join("2026-12-22 220412/state.json" if old.begins_with("mv19") else "2026-12-22 220745/state.json")))
			var t: Array = st.camera.target
			await harness._view(Geo.g2m(Vector3(t[0], t[1], t[2])), st.camera.yaw_deg, st.camera.pitch_deg, st.camera.dist)
			await harness._shot("probe_" + old.get_slice("_", 0))
	for t in m.pres.ties.live_ties(): print("LIVE ", JSON.stringify(t))
	for t in m.pres.ties.draft_ties(): print("DRAFT ", JSON.stringify(t))
	harness._ok("probe ran", true)

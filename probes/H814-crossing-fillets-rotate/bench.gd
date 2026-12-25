extends RefCounted
## H814 side-by-side real-window benchmark: compares main (adbd09b0) vs this branch for:
##   1. regions.gd: 10 and 20 circles (64 & 72 sides, separate, overlapping, touching)
##   2. fillet_tool.gd: 165-edge door board (Fillet & Chamfer, volume/area/bbox) + curved board + live draft
##   3. rotate_tool.gd + drafts.gd: 22-board door, curved one board, curved all 3 boards (same/diff preview + commit)
const Harness := preload("res://tests/harness.gd")
const OldRegions := preload("res://tests/h814_old_regions.gd")
const NewRegions := preload("res://regions.gd")
const OldFillet := preload("res://tests/h814_old_fillet_tool.gd")
const NewFillet := preload("res://tools/fillet_tool.gd")
const OldRotate := preload("res://tests/h814_old_rotate_tool.gd")
const NewRotate := preload("res://tools/rotate_tool.gd")
var harness: Harness
var m


static func _circle_lines(cx: float, cy: float, r: float, n_seg: int) -> Array:
	var pts := PackedVector3Array()
	for i in n_seg + 1:
		var a := TAU * float(i % n_seg) / float(n_seg)
		pts.append(Vector3(cx + cos(a) * r, cy + sin(a) * r, 0.0))
	return [{"a": pts[0], "b": pts[pts.size() - 1], "pts": pts}]


static func _rect_tris(w: float, h: float) -> PackedVector3Array:
	return PackedVector3Array([
		Vector3(0, 0, 0), Vector3(w, 0, 0), Vector3(w, h, 0),
		Vector3(0, 0, 0), Vector3(w, h, 0), Vector3(0, h, 0),
	])


static func _mesh_stats(tris: PackedVector3Array) -> Dictionary:
	var area := 0.0
	var vol6 := 0.0
	var lo := Vector3(INF, INF, INF)
	var hi := -lo
	for i in range(0, tris.size(), 3):
		var a := tris[i]; var b := tris[i + 1]; var c := tris[i + 2]
		area += (b - a).cross(c - a).length() * 0.5
		vol6 += a.dot(b.cross(c))
		lo = lo.min(a).min(b).min(c)
		hi = hi.max(a).max(b).max(c)
	return {"tris": tris.size() / 3, "area": area, "signed_vol": vol6 / 6.0, "abs_vol": absf(vol6 / 6.0), "lo": lo, "hi": hi}


static func _median(vals: Array) -> float:
	if vals.is_empty(): return 0.0
	var s := vals.duplicate()
	s.sort()
	return float(s[s.size() / 2])


static func _sorted_areas(faces: Array) -> Array:
	var out := []
	for f in faces: out.append(float(f.area))
	out.sort()
	return out


func _bench_regions() -> void:
	var face := _rect_tris(600.0, 400.0)
	var n := Vector3(0, 0, 1)
	var diffs := 0
	for sides: int in [64, 72]:
		for cfg in [
			{"name": "10_sep", "count": 10, "step": 55.0, "r": 22.0, "rows": 2, "at": Vector3(5, 5, 0)},
			{"name": "10_ovl", "count": 10, "step": 35.0, "r": 25.0, "rows": 2, "at": Vector3(60, 60, 0)},
			{"name": "10_touch", "count": 10, "step": 44.0, "r": 22.0, "rows": 2, "at": Vector3(60, 60, 0)},
			{"name": "20_sep", "count": 20, "step": 55.0, "r": 22.0, "rows": 4, "at": Vector3(5, 5, 0)},
			{"name": "20_ovl", "count": 20, "step": 35.0, "r": 25.0, "rows": 4, "at": Vector3(60, 60, 0)},
		]:
			var lines := []
			var cols: int = int(cfg.count) / int(cfg.rows)
			for row in int(cfg.rows):
				for col in cols:
					lines.append_array(_circle_lines(60.0 + col * cfg.step, 60.0 + row * cfg.step, cfg.r, sides))
			var t0 := Time.get_ticks_usec()
			var f_old := OldRegions.find(face, lines, n, cfg.at)
			var dt_fo := (Time.get_ticks_usec() - t0) / 1000.0
			var t1 := Time.get_ticks_usec()
			var f_new := NewRegions.find(face, lines, n, cfg.at)
			var dt_fn := (Time.get_ticks_usec() - t1) / 1000.0
			var t2 := Time.get_ticks_usec()
			var a_old := OldRegions.all_faces(lines, n)
			var dt_ao := (Time.get_ticks_usec() - t2) / 1000.0
			var t3 := Time.get_ticks_usec()
			var a_new := NewRegions.all_faces(lines, n)
			var dt_an := (Time.get_ticks_usec() - t3) / 1000.0
			var sa_old := _sorted_areas(a_old)
			var sa_new := _sorted_areas(a_new)
			var max_diff := 0.0
			if sa_old.size() != sa_new.size():
				diffs += 1
			else:
				for i in sa_old.size(): max_diff = maxf(max_diff, absf(sa_old[i] - sa_new[i]))
			var f_diff := absf(float(f_old.get("area", -1.0)) - float(f_new.get("area", -1.0)))
			if max_diff > 1e-6 or f_diff > 1e-6: diffs += 1
			print("H814 REGIONS sides=%d %-8s | find: %7.2f -> %6.2f ms (%.1fx, diff=%.6f) | all_faces: %7.2f -> %6.2f ms (%.1fx, n=%d, max_diff=%.6f)" % [
				sides, cfg.name, dt_fo, dt_fn, dt_fo / maxf(dt_fn, 0.01), f_diff,
				dt_ao, dt_an, dt_ao / maxf(dt_an, 0.01), a_new.size(), max_diff])
	harness._ok("H814 regions: 0 differences across all 10 & 20 circle cases", diffs == 0, diffs)


func _bench_fillet_cmp(label: String, old_t, new_t, bid: String, radius: float, do_chamfer := false) -> void:
	old_t.chamfer = do_chamfer; new_t.chamfer = do_chamfer
	var row: Dictionary = new_t._board_row(bid)
	var edges: Array = row.edges
	var spec := {"size": radius}
	old_t._infos = {}; new_t._infos = {}; new_t._confirmed = {}
	var t0 := Time.get_ticks_usec()
	var old_fits := []
	for e in edges:
		if not old_t._smooth(e) and old_t._too_big(e, spec, edges) < 0.0: old_fits.append(e)
	var t1 := Time.get_ticks_usec()
	var old_pred: Dictionary = old_t._edge_prediction(old_fits, spec)
	var t2 := Time.get_ticks_usec()

	var t3 := Time.get_ticks_usec()
	var new_fits := []
	for e in edges:
		if not new_t._smooth(e) and new_t._too_big(e, spec, edges) < 0.0: new_fits.append(e)
	var t4 := Time.get_ticks_usec()
	var new_pred: Dictionary = new_t._edge_prediction(new_fits, spec)
	var t5 := Time.get_ticks_usec()
	old_t._infos = null; new_t._infos = null; new_t._confirmed = null

	var os := _mesh_stats(old_pred.pieces[0].tris)
	var ns := _mesh_stats(new_pred.pieces[0].tris)
	var area_rel := absf(os.area - ns.area) / maxf(os.area, 1.0)
	var vol_rel := absf(os.abs_vol - ns.abs_vol) / maxf(os.abs_vol, 1.0)
	var box_diff := maxf(os.lo.distance_to(ns.lo), os.hi.distance_to(ns.hi))
	print("H814 FILLET %-16s (r=%.1f, ch=%s): check %.1f->%.1fms | draft %.1f->%.1fms (%.1fx) | tris %d->%d | area_rel=%.8f vol_rel=%.8f box=%.6f" % [
		label, radius, str(do_chamfer),
		(t1 - t0) / 1000.0, (t4 - t3) / 1000.0,
		(t2 - t1) / 1000.0, (t5 - t4) / 1000.0, float(t2 - t1) / maxf(float(t5 - t4), 1.0),
		os.tris, ns.tris, area_rel, vol_rel, box_diff])
	harness._ok("H814 %s: area, volume and bbox match main" % label,
		old_fits.size() == new_fits.size() and area_rel < 1e-6 and vol_rel < 1e-6 and box_diff < 1e-4,
		[old_fits.size(), new_fits.size(), area_rel, vol_rel, box_diff])


func _bench_rotate_cmp(label: String, old_r, new_r, bids: Array) -> void:
	m.sel.set_selection(bids)
	var tris := PackedVector3Array()
	var edges := PackedVector3Array()
	for id in bids:
		tris.append_array(m.pres.body_tris[id])
		edges.append_array(m.pres.body_edges[id])
	var base_state := {
		"centre": Vector3.ZERO,
		"axis": Vector3(0, 0, 1),
		"unit": {"targets": bids.duplicate(), "shown": bids.duplicate(), "drawings": [], "boards": bids.duplicate()},
		"tris": tris,
		"edges": edges,
		"segments": PackedVector3Array(),
		"start": Vector3(1, 0, 0),
		"angle": 0.0,
	}
	old_r.reset(); new_r.reset()
	old_r.state = base_state.duplicate(true); old_r.stage = old_r.Stage.TURN
	new_r.state = base_state.duplicate(true); new_r.stage = new_r.Stage.TURN
	# First call warms preview_key; then 10 same-angle moves and 10 changing-angle moves
	old_r._preview(45.0); new_r._preview(45.0)
	var old_same := []; var new_same := []
	for i in 10:
		var t0 := Time.get_ticks_usec(); old_r._preview(45.0); old_same.append((Time.get_ticks_usec() - t0) / 1000.0)
		var t1 := Time.get_ticks_usec(); new_r._preview(45.0); new_same.append((Time.get_ticks_usec() - t1) / 1000.0)
	var old_diff := []; var new_diff := []
	for i in 10:
		var ang := 15.0 * float(i + 1)
		var t0 := Time.get_ticks_usec(); old_r._preview(ang); old_diff.append((Time.get_ticks_usec() - t0) / 1000.0)
		var t1 := Time.get_ticks_usec(); new_r._preview(ang); new_diff.append((Time.get_ticks_usec() - t1) / 1000.0)
	# Also time commit_turn (including present_draft!)
	var t_oc := Time.get_ticks_usec(); old_r.commit_turn(30.0); var dt_oc := (Time.get_ticks_usec() - t_oc) / 1000.0
	m.menus.run("undo"); await harness._wait_wave()
	new_r.state = base_state.duplicate(true); new_r.stage = new_r.Stage.TURN
	var t_nc := Time.get_ticks_usec(); new_r.commit_turn(30.0); var dt_nc := (Time.get_ticks_usec() - t_nc) / 1000.0
	m.menus.run("undo"); await harness._wait_wave()
	print("H814 ROTATE %-12s (%2d boards, %4d tris): same %.2f->%.3fms | diff %.2f->%.2fms (%.1fx) | commit %.2f->%.2fms (%.1fx)" % [
		label, bids.size(), tris.size() / 3,
		_median(old_same), _median(new_same),
		_median(old_diff), _median(new_diff), _median(old_diff) / maxf(_median(new_diff), 0.01),
		dt_oc, dt_nc, dt_oc / maxf(dt_nc, 0.01)])


func run() -> void:
	m = harness.m
	var f_ctx = m.tools["fillet"].ctx
	var r_ctx = m.tools["rotate"].ctx
	var old_f = OldFillet.new(); old_f.setup_context(f_ctx)
	var new_f = NewFillet.new(); new_f.setup_context(f_ctx)
	var old_r = OldRotate.new(); old_r.setup_context(r_ctx)
	var new_r = NewRotate.new(); new_r.setup_context(r_ctx)

	_bench_regions()

	await harness._fresh("h814_door", JSON.parse_string(FileAccess.get_file_as_string("res://../probes/H814-crossing-fillets-rotate/door_fresh_trial_ops.json")))
	await harness._wait_wave()
	var door_ids: Array = m.pres.body_tris.keys()
	var biggest_id := ""
	var biggest_edges := -1
	for bid in door_ids:
		var ne: int = m.pres.body_edges[bid].size() / 2
		if ne > biggest_edges: biggest_edges = ne; biggest_id = bid
	_bench_fillet_cmp("door_165_fillet", old_f, new_f, biggest_id, 2.0, false)
	_bench_fillet_cmp("door_165_chamfer", old_f, new_f, biggest_id, 2.0, true)
	await _bench_rotate_cmp("door_all", old_r, new_r, door_ids)

	await harness._fresh("h814_curved", JSON.parse_string(FileAccess.get_file_as_string("res://tests/curved_board_ops.json")))
	await harness._wait_wave()
	var curved_ids: Array = m.pres.body_tris.keys()
	curved_ids.sort_custom(func(a, b): return m.pres.body_tris[a].size() > m.pres.body_tris[b].size())
	_bench_fillet_cmp("curved_biggest", old_f, new_f, curved_ids[0], 1.0, false)
	await _bench_rotate_cmp("curved_one", old_r, new_r, [curved_ids[0]])
	await _bench_rotate_cmp("curved_all3", old_r, new_r, curved_ids)
	harness._ok("H814 full side-by-side comparison passed", true)

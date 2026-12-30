extends RefCounted
## H925: Real-window checks for Pips level builder with real pips.gd, real Document, real Inference, and real FreeCAD:
## record_keeps_unsaved_level_edits, a_new_level_starts_empty, play_and_back_restores_the_build,
## raised_ground_is_what_tools_snap_to, a_click_on_a_terrace_picks_its_tile, delete/undo-delete model sync,
## uncaptured boards notice on Save, and 1280x800 panel layout non-overlap.

const Main := preload("res://main.gd")
const Harness := preload("res://tests/harness.gd")
const Geo := preload("res://tool_geometry.gd")
const LevelFiles := preload("res://pips/level_files.gd")
const Levels := preload("res://pips/levels.gd")
const PipsScript := preload("res://pips/pips.gd")

var harness: Harness
var m: Main:
	get: return harness.m
var _shot_dir := ""


func _copy_levels_to(dst: String) -> void:
	DirAccess.make_dir_recursive_absolute(dst)
	var src_dir := ProjectSettings.globalize_path(LevelFiles.LEVELS_DIR)
	var da := DirAccess.open(src_dir)
	if da == null: return
	da.list_dir_begin()
	var f := da.get_next()
	while not f.is_empty():
		if not da.current_is_dir() and f.ends_with(".json"):
			DirAccess.copy_absolute(src_dir.path_join(f), dst.path_join(f))
		f = da.get_next()
	da.list_dir_end()


func _rm_rf(path: String) -> void:
	if path.is_empty() or not DirAccess.dir_exists_absolute(path): return
	var da := DirAccess.open(path)
	if da != null:
		da.list_dir_begin()
		var f := da.get_next()
		while not f.is_empty():
			if f != "." and f != "..":
				var full := path.path_join(f)
				if da.current_is_dir(): _rm_rf(full)
				else: DirAccess.remove_absolute(full)
			f = da.get_next()
		da.list_dir_end()
	DirAccess.remove_absolute(path)


func _wait_pips_ready(p) -> void:
	await harness._wait_until(func(): return p.ready_to_play and p._opening == "" and m.doc.opened and not m.doc.busy(), 20000, "pips level open and synced")
	await harness._frames(2)
	await harness.get_tree().physics_frame


func _wood_ops(p) -> Array:
	return LevelFiles.strip_ground_ops(m.doc.ops, p.ground_ids, p.ground_op_count())


func _add_plank_op(x0: float, y0: float, sx: float, sy: float, z0: float, h: float) -> String:
	var r: Dictionary = m.doc.add_op("rect", {"plane": {"normal": [0, 0, 1], "origin": [x0, y0, z0]}, "size": [sx, sy]}, false)
	var bid: String = m.doc.next_id("b")
	m.doc.add_op("new_board", {"target": {"rect": r.id}, "distance": h, "body": bid}, false)
	m.doc.sync()
	return bid


func _save_tour_shot(name: String) -> void:
	if _shot_dir.is_empty(): return
	await harness._frames(3)
	await RenderingServer.frame_post_draw
	var vp: Viewport = m.get_viewport()
	if vp != null and vp.get_texture() != null:
		var img := vp.get_texture().get_image()
		if img != null and img.get_width() > 0:
			DirAccess.make_dir_recursive_absolute(_shot_dir)
			img.save_png(_shot_dir.path_join(name + ".png"))


func run() -> void:
	await harness._fresh("pips_level_builder", [], true)
	_shot_dir = OS.get_environment("PIPS_BUILDER_SHOTS")
	var tmp_root := m.doc.out_dir.path_join("pips_builder_test_%d" % Time.get_ticks_msec())
	var levels_copy := tmp_root.path_join("levels")
	var debug_auto := tmp_root.path_join("debug_auto")
	var builder_auto := tmp_root.path_join("builder_auto")
	_copy_levels_to(levels_copy)

	var orig_fit: bool = m.camera_rig.fit_on_open
	var p = PipsScript.new(m, m.doc, m.status, m.ui, m.sel, m.measure, m.worker, m.camera_rig)
	p.hold = true
	m.add_child(p)
	await _wait_pips_ready(p)

	var dbg = p.open_debug()
	dbg.autosave_dir = debug_auto
	dbg.output_dir = tmp_root.path_join("feedback")
	dbg.wait_for_frame = false
	var b = dbg.open_builder()
	b.levels_dir = levels_copy
	b.autosave_dir = builder_auto
	b._check_autosave_on_start()
	b.reload_entries()
	b.enter_build()
	await harness._frames(3)

	# Layout check at 1280x800: builder panel must not cover toolbar, debug bar, status bar, or yard's middle.
	var vp_size := m.get_viewport().get_visible_rect().size
	var b_rect: Rect2 = b._panel.get_global_rect()
	var bar_rect: Rect2 = m.ui._bar.get_global_rect()
	var d_rect: Rect2 = dbg._panel.get_global_rect()
	var s_rect: Rect2 = m.ui._status.get_global_rect()
	var yard_mid := vp_size * 0.5
	harness._ok("builder panel does not cover toolbar, debug bar, status bar, or yard middle",
		not b_rect.intersects(bar_rect) and not b_rect.intersects(d_rect) and not b_rect.intersects(s_rect)
		and not d_rect.intersects(s_rect)
		and not b_rect.has_point(yard_mid) and not d_rect.has_point(yard_mid),
		[vp_size, bar_rect, b_rect, d_rect, s_rect, yard_mid])

	# 1. record_keeps_unsaved_level_edits
	p.load_level(2)
	await _wait_pips_ready(p)
	var tile_before = LevelFiles.ground_at(b.draft["ground"], 2, 2)
	b.apply_tile(2, 2, "raise")
	b.set_hint("Unsaved hint before debug bar actions")
	await harness._wait_until(func(): return not m.doc.busy(), 15000, "raised tile synced")
	dbg.toggle_hold()
	dbg.toggle_hold()
	dbg.capture_view()
	dbg._refresh_controls()
	await harness._frames(2)
	var tile_after = LevelFiles.ground_at(b.draft["ground"], 2, 2)
	harness._ok("record_keeps_unsaved_level_edits",
		tile_after != null and tile_before != null and is_equal_approx(float(tile_after), float(tile_before) + 50.0)
		and str(b.draft.get("hint", "")) == "Unsaved hint before debug bar actions"
		and b.is_index_unsaved(2),
		[tile_before, tile_after, b.draft.get("hint", ""), b.is_index_unsaved(2)])

	# Switching away and back preserves the unsaved draft.
	b.switch_to_level(0)
	await _wait_pips_ready(p)
	b.switch_to_level(2)
	await _wait_pips_ready(p)
	var tile_returned = LevelFiles.ground_at(b.draft["ground"], 2, 2)
	harness._ok("record_keeps_unsaved_level_edits: switching levels keeps unsaved draft",
		tile_returned != null and is_equal_approx(float(tile_returned), float(tile_before) + 50.0)
		and str(b.draft.get("hint", "")) == "Unsaved hint before debug bar actions",
		[tile_returned, b.draft.get("hint", "")])

	# 2. a_new_level_starts_empty (Step 1 of real-window tour: New)
	var new_res: Dictionary = b.new_level("Fresh yard")
	await _wait_pips_ready(p)
	await _save_tour_shot("01-new")
	var wood_in_new := _wood_ops(p)
	var snap_empty: Dictionary = b.capture_start_from_here()
	harness._ok("a_new_level_starts_empty",
		new_res.get("ok", false) and str(p.L.get("name", "")) == "Fresh yard"
		and wood_in_new.is_empty() and int(snap_empty.get("wood_count", -1)) == 0,
		[p.L.get("name", ""), wood_in_new.size(), snap_empty])

	# 4 & 5. Raise a terrace -> raised_ground_is_what_tools_snap_to & a_click_on_a_terrace_picks_its_tile
	# (Step 2 of real-window tour: raise a terrace)
	b.set_brush("raise")
	for _step in 6:
		for c in range(9, 14):
			for r in range(0, 7):
				b.apply_tile(c, r, "raise", false)
	b._rebuild_ground_in_model()
	await harness._wait_until(func(): return not m.doc.busy(), 20000, "raised terrace synced")
	await harness._frames(3)
	await harness.get_tree().physics_frame
	await _save_tour_shot("02-raise-terrace")

	var terrace_top := Vector3(2100, 700, 300)    # center of tile (10, 3) at z = 300 mm
	var screen_terrace := m.cam.unproject_position(Geo.m2g(terrace_top))
	var hit: Dictionary = m.infer.pick(screen_terrace)
	var hit_z := float(hit.point.z) if not hit.is_empty() and hit.has("point") else -999.0
	harness._ok("raised_ground_is_what_tools_snap_to",
		absf(hit_z - 300.0) < 5.0,
		[hit_z, hit])

	var picked_tile: Vector2i = b.screen_to_tile(screen_terrace)
	harness._ok("a_click_on_a_terrace_picks_its_tile",
		picked_tile == Vector2i(10, 3),
		[picked_tile, screen_terrace])

	# Step 3 of real-window tour: build a plank (NOT yet kept with Start from here!)
	b.set_brush("napkin")
	var build_bid := _add_plank_op(600, 500, 800, 400, 0, 50)
	await harness._wait_until(func(): return not m.doc.busy(), 15000, "build plank confirmed")
	await harness._frames(3)
	await _save_tour_shot("03-build-plank")

	# Save without Start from here must explicitly warn about uncaptured boards (Bug 6).
	harness._ok("has_uncaptured_boards detects plank built since Start from here", b.has_uncaptured_boards())
	var warn_save: Dictionary = b.save_current_level()
	harness._ok("save without Start from here warns about uncaptured boards",
		warn_save.get("ok", false) and warn_save.get("uncaptured_boards", false) and not str(warn_save.get("notice", "")).is_empty(),
		warn_save)

	# 3. play_and_back_restores_the_build (with uncaptured plank still NOT in draft.wood!)
	b.play_it()
	await _wait_pips_ready(p)
	var play_bid := _add_plank_op(1600, 400, 500, 300, 300, 80)
	await harness._wait_until(func(): return not m.doc.busy(), 15000, "play plank confirmed")
	await harness._frames(2)
	dbg.open_builder()
	await _wait_pips_ready(p)
	var restored_wood := _wood_ops(p)
	var has_build_bid := restored_wood.any(func(op): return str(op.get("body", "")) == build_bid)
	var has_play_bid := restored_wood.any(func(op): return str(op.get("body", "")) == play_bid)
	harness._ok("play_and_back_restores_the_build",
		has_build_bid and not has_play_bid,
		[build_bid, play_bid, restored_wood])

	# Step 4: Start from here -> Step 5: Save -> Step 6: Play it -> Step 7: Back to Build
	b.capture_start_from_here()
	await _save_tour_shot("04-start-from-here")
	var saved_res: Dictionary = b.save_current_level()
	harness._ok("save after Start from here succeeds with no uncaptured warning",
		saved_res.get("ok", false) and not saved_res.get("uncaptured_boards", true), saved_res)
	await _save_tour_shot("05-save")
	b.play_it()
	await _wait_pips_ready(p)
	await _save_tour_shot("06-play-it")
	dbg.open_builder()
	await _wait_pips_ready(p)
	await _save_tour_shot("07-back-to-build")

	# Verify Delete and Undo delete also update the real model (Bug 2).
	var del_idx: int = b.current_index
	var del_res: Dictionary = b.confirm_delete(del_idx)
	await _wait_pips_ready(p)
	harness._ok("delete loads the next level into the real model",
		del_res.get("ok", false) and str(p.L.get("name", "")) != "Fresh yard", [p.L.get("name", "")])
	var undo_res: Dictionary = b.undo_delete()
	await _wait_pips_ready(p)
	harness._ok("undo delete restores the deleted level into the real model",
		undo_res.get("ok", false) and str(p.L.get("name", "")) == "Fresh yard", [p.L.get("name", "")])

	# Clean up pips so subsequent quick sections in the same window are completely untouched.
	dbg.close()
	if m.doc.op_added.is_connected(p._on_op_added):
		m.doc.op_added.disconnect(p._on_op_added)
	p.queue_free()
	m.camera_rig.fit_on_open = orig_fit
	await harness._frames(3)
	await harness._fresh("pips_level_builder_done", [], true)
	_rm_rf(tmp_root)

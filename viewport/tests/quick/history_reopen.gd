extends RefCounted
## H733 (T511): Model history panel reopens each model as you left it (branches, size, dock, scroll).

const Main := preload("res://main.gd")
const Harness := preload("res://tests/harness.gd")
const ModelHistoryPanel := preload("res://model_history_panel.gd")

var harness: Harness
var m: Main:
	get: return harness.m


func run() -> void:
	var model_a := m.doc.out_dir.path_join("quick_history_reopen_a.FCStd")
	var model_b := m.doc.out_dir.path_join("quick_history_reopen_b.FCStd")
	var tmp_cfg := m.doc.out_dir.path_join("quick_history_reopen_settings.cfg")
	if FileAccess.file_exists(tmp_cfg):
		DirAccess.remove_absolute(ProjectSettings.globalize_path(tmp_cfg))

	var panel: ModelHistoryPanel = m.ui.model_history_panel
	var rail: Control = m.ui.model_history_rail
	var old_settings := panel.settings_path
	panel.settings_path = tmp_cfg

	# Open Model A with enough steps and two left branches to scroll and expand.
	var base := harness._plank(1, Vector3.ZERO, Vector3(200, 80, 20))
	await harness._fresh("history_reopen_a", base, true)
	model_a = m.doc.model_path

	# First fork / branch
	_move(12)
	await harness._wait_confirm()
	_move(7)
	await harness._wait_confirm()
	await harness._key_cmd(KEY_Z)
	await harness._wait_confirm()
	await harness._key_cmd(KEY_Z)
	await harness._wait_confirm()
	_move(-10)
	await harness._wait_confirm()

	# Second fork / branch
	_move(18)
	await harness._wait_confirm()
	_move(9)
	await harness._wait_confirm()
	await harness._key_cmd(KEY_Z)
	await harness._wait_confirm()
	await harness._key_cmd(KEY_Z)
	await harness._wait_confirm()
	# Add extra steps so the LARGE panel stays taller than the viewport even without pictures after reopening.
	for i in 24:
		_rename("Step %d" % (i + 1), false)
	m.doc.sync()
	await harness._wait_confirm()

	# Make sure panel knows Model A is the active state model (first test open ran with adopt=false).
	panel._on_model_opened({}, true)
	await harness._frames(3)

	# Switch panel to LARGE, dock right, expand both branches, and scroll down.
	while panel.view_size != ModelHistoryPanel.ViewSize.LARGE:
		panel.cycle_size()
	panel.set_dock(true)
	await harness._frames(3)

	var branch_rows := []
	for row in panel.rows:
		if row.branch: branch_rows.append(row)
	harness._ok("model A has two left branches to expand", branch_rows.size() >= 2, branch_rows.size())
	for _i in mini(2, branch_rows.size()):
		var target := {}
		for row in panel.rows:
			if row.branch and not panel._expanded.has(row.id):
				target = row
				break
		if target.is_empty(): break
		panel._scroll.value = clampf(panel._scroll.value, target.y + target.h - panel._canvas.size.y + 4, target.y)
		var click := InputEventMouseButton.new()
		click.button_index = MOUSE_BUTTON_LEFT
		click.pressed = true
		click.position = Vector2(panel._canvas.size.x * 0.48, target.y - panel._scroll.value + target.h * 0.5)
		panel._canvas_input(click)
		await harness._frames(3)

	var want_expanded := panel._expanded.keys()
	want_expanded.sort()
	harness._ok("two branches are expanded in model A", want_expanded.size() == 2, want_expanded)

	var max_scroll := maxf(0.0, panel._rows_height - panel._canvas.size.y)
	var target_scroll := minf(max_scroll, 120.0)
	harness._ok("model A panel has scrollable height", max_scroll > 20.0, max_scroll)
	panel._scroll.value = target_scroll
	await harness._frames(2)

	var want_scroll := panel._scroll.value
	harness._ok("model A panel scrolled to expected offset", absf(want_scroll - target_scroll) < 1.5, [want_scroll, target_scroll])

	# Verify switching to Model B uses defaults (ticks, left, collapsed, scroll 0).
	await harness._fresh("history_reopen_b", harness._plank(1, Vector3.ZERO, Vector3(100, 50, 18)), true)
	model_b = m.doc.model_path
	await harness._frames(3)
	harness._ok("switching to a new model starts in ticks on the left with no expanded branches",
		panel.view_size == ModelHistoryPanel.ViewSize.TICKS
		and not panel.dock_right
		and rail.visible
		and panel._expanded.is_empty(),
		[panel.view_size, panel.dock_right, panel._expanded.keys()])

	# Switch back to Model A and verify all four properties come back.
	await _open_model(model_a, false)
	await harness._frames(5)
	var got_expanded := panel._expanded.keys()
	got_expanded.sort()
	harness._ok("reopening model A restores both expanded branches", got_expanded == want_expanded, [got_expanded, want_expanded])
	harness._ok("reopening model A restores LARGE view size", panel.view_size == ModelHistoryPanel.ViewSize.LARGE and panel.visible, panel.view_size)
	harness._ok("reopening model A restores right dock", panel.dock_right and is_equal_approx(panel.position.x + panel.size.x, m.get_viewport().get_visible_rect().end.x), panel.dock_right)
	harness._ok("reopening model A restores scroll offset", absf(panel._scroll.value - want_scroll) < 1.5, [panel._scroll.value, want_scroll])

	# Inject a pruned/nonexistent branch id into settings.cfg and verify it is ignored without error.
	var cfg := ConfigFile.new()
	cfg.load(tmp_cfg)
	var key := ModelHistoryPanel._model_key(model_a)
	var saved: Dictionary = cfg.get_value(ModelHistoryPanel.SETTINGS_SECTION, key, {})
	var with_missing: Array = saved.get("expanded", []).duplicate()
	with_missing.append("pruned_branch_that_no_longer_exists")
	saved["expanded"] = with_missing
	cfg.set_value(ModelHistoryPanel.SETTINGS_SECTION, key, saved)
	cfg.save(tmp_cfg)

	# Simulate a full app restart with a fresh ModelHistoryPanel instance reading the same settings file.
	var fresh_panel := ModelHistoryPanel.new()
	m.ui.root.add_child(fresh_panel)
	fresh_panel.configure(
		m.doc,
		m.restore_history,
		m.measure.format_length,
		m.ui.icon_for,
		m._history_affected,
		m.pres.history_pictures.history_picture,
		Color(0.14, 0.16, 0.19),
		Color(0.96, 0.96, 0.97),
		Color(0.95, 0.72, 0.25),
		StyleBoxFlat.new(),
	)
	fresh_panel.settings_path = tmp_cfg
	fresh_panel.set_anchors_and_offsets_preset(Control.PRESET_RIGHT_WIDE)
	fresh_panel.size = panel.size
	fresh_panel._on_model_opened({}, true)
	await harness._frames(4)
	var fresh_expanded := fresh_panel._expanded.keys()
	fresh_expanded.sort()
	harness._ok("fresh panel (restart) restores valid branches and drops missing branch silently",
		fresh_expanded == want_expanded and not fresh_panel._expanded.has("pruned_branch_that_no_longer_exists"),
		[fresh_expanded, want_expanded])
	harness._ok("fresh panel (restart) restores size, dock, and scroll",
		fresh_panel.view_size == ModelHistoryPanel.ViewSize.LARGE
		and fresh_panel.dock_right
		and absf(fresh_panel._scroll.value - want_scroll) < 1.5,
		[fresh_panel.view_size, fresh_panel.dock_right, fresh_panel._scroll.value, want_scroll])

	# Clean up
	fresh_panel.apply_menu.queue_free()
	fresh_panel._chooser.queue_free()
	fresh_panel.queue_free()
	panel.settings_path = old_settings
	panel.set_dock(false)
	while panel.view_size != ModelHistoryPanel.ViewSize.TICKS:
		panel.cycle_size()
	if FileAccess.file_exists(tmp_cfg):
		DirAccess.remove_absolute(ProjectSettings.globalize_path(tmp_cfg))


func _open_model(path: String, fresh: bool) -> void:
	m.files.switch_model(path, fresh)
	await harness._wait_until(func(): return m.doc.opened and m.doc.model_path == path, 8000, "model opened: " + path.get_file())
	await harness._wait_confirm()


func _move(x: float) -> Dictionary:
	return m.doc.add_op("move", {"targets": ["b1"], "vector": [x, 0, 0]})


func _rename(label: String, sync_now := true) -> Dictionary:
	return m.doc.add_op("rename", {"kind": "board", "object_id": "b1", "label": label}, sync_now)

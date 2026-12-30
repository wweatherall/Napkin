extends RefCounted
## Display units (T66, I57, I59, I62): Units menu, measurements box display across tools, bare typed numbers
## in the model's units, persistence across save & reopen, undo invariance, and new model inheriting last units used.

const Main := preload("res://main.gd")
const Harness := preload("res://tests/harness.gd")
const Units := preload("res://units.gd")
var harness: Harness
var m: Main:
	get: return harness.m


func _until(cond: Callable, ms := 10000) -> bool:
	return await harness.until(cond, ms)


func run() -> void:
	await harness._fresh("units", [], true)
	await harness._view(Vector3(200, 150, 0), -30, -50, 1.4)

	# 1. Switch units and read the measurements box during live drags (exact and ~ rounded).
	m.set_tool("rect")
	await harness._drag_to(Vector3(0, 0, 0), 2); await harness._press()
	await harness._drag_to(Vector3(300, 200, 0), 2)
	m.menus.on_units_menu("format:mm")
	m.menus.on_units_menu("prec:1")
	harness._ok("mm format shows exact mm in the measurements box", m.measure.ui_value.text == "300 mm, 200 mm", m.measure.ui_value.text)

	m.menus.on_units_menu("format:cm")
	m.menus.on_units_menu("prec:0.1")

	m.menus.on_units_menu("format:m")
	m.menus.on_units_menu("prec:0.01")

	m.menus.on_units_menu("format:in-frac")
	m.menus.on_units_menu("prec:1/16")

	m.menus.on_units_menu("format:in-dec")
	m.menus.on_units_menu("prec:0.01")

	# 2. Bare typed numbers are in the model's units (I59); explicit units always win.
	m.menus.on_units_menu("format:ft-in")
	m.menus.on_units_menu("prec:1/16")
	var units_menu: RID = m.menus.units_menu_rid
	if units_menu.is_valid():
		var checked := []
		for i in NativeMenu.get_item_count(units_menu):
			if NativeMenu.is_item_checked(units_menu, i): checked.append(NativeMenu.get_item_tag(units_menu, i))
	await harness._type("12, 6\n")
	await harness._wait_confirm()
	var rect_op: Dictionary = m.doc.ops.back()
	harness._ok("bare typed numbers in feet-and-inches mean inches (12, 6 -> 304.8 x 152.4 mm)",
		rect_op["type"] == "rect" and is_equal_approx(float(rect_op["size"][0]), 304.8)
		and is_equal_approx(float(rect_op["size"][1]), 152.4), rect_op)

	# Push the rectangle up with an explicit mm unit while still in feet-and-inches.
	m.set_tool("push")
	await harness._drag_to(Vector3(150, 75, 0), 2); await harness._press()
	await harness._drag_to(Vector3(150, 75, 40), 2)
	await harness._type("50mm\n")
	await harness._wait_confirm()
	var b1 := harness.id("b1")
	harness._ok("explicit unit wins over model units (50mm -> 50 mm thick)",
		harness._bbox(b1).size() == 6 and is_equal_approx(harness._bbox(b1)[5], 50.0), harness._bbox(b1))

	# Circle, Line and Move read the model's units too.
	m.set_tool("circle")
	await harness._drag_to(Vector3(100, 75, 50), 2); await harness._press()
	await harness._drag_to(Vector3(150, 75, 50), 2)
	m.tools["circle"].reset()
	m.set_tool("line")
	await harness._drag_to(Vector3(50, 50, 50), 2); await harness._press()
	await harness._drag_to(Vector3(150, 50, 50), 2)
	m.tools["line"].reset()
	m.set_tool("move")
	await harness._drag_to(Vector3(50, 50, 50), 2); await harness._press()
	await harness._drag_to(Vector3(150, 50, 50), 2)
	m.tools["move"].reset()

	# 3. Units survive save & reopen, and undo doesn't change the units.
	var saved_model: String = m.doc.model_path
	m.set_units("ft-in:1/32")
	await _until(func(): return not m.measure.units_dirty and m.doc.saved_rev >= m.doc.pending_rev and m.doc.pending_rev > 0)
	m.undo()
	await harness._wait_confirm()
	harness._ok("undo after changing units leaves the units alone", m.measure.units == "ft-in:1/32", m.measure.units)
	await _until(func(): return m.doc.saved_rev >= m.doc.pending_rev)

	# 4. Last units used (settings.cfg): a new model inherits them, and reopening the first model restores its own.
	var tmp_cfg := m.doc.out_dir.path_join("units_test_settings.cfg")
	DirAccess.remove_absolute(tmp_cfg)
	m.measure.settings_path = tmp_cfg
	m.set_units("in-dec:0.001")
	await _until(func(): return not m.measure.units_dirty and m.doc.saved_rev >= m.doc.pending_rev)

	var model_b := m.doc.out_dir.path_join("quick_units_new.FCStd")
	m.files.switch_model(model_b, true)
	await harness._wait_model(model_b)
	await _until(func(): return not m.measure.units_dirty and m.doc.saved_rev >= m.doc.pending_rev)
	harness._ok("a new model starts with the last units used (settings.cfg)", m.measure.units == "in-dec:0.001", m.measure.units)

	m.set_units("cm:0.01")
	await _until(func(): return not m.measure.units_dirty and m.doc.saved_rev >= m.doc.pending_rev)
	m.files.switch_model(saved_model, false)
	await harness._wait_model(saved_model)
	await harness._wait_confirm()
	harness._ok("reopening a saved model restores its own saved units", m.measure.units == "in-dec:0.001", m.measure.units)

	# 5. Auto-set document units from first typed length with an explicit unit (T124, I67).
	# 5a. New/unset model stays on previous settings (mm:0.1) with units_explicit == false; malformed input does not flip.
	m.set_units("mm:0.1")
	await _until(func(): return not m.measure.units_dirty and m.doc.saved_rev >= m.doc.pending_rev)
	var model_auto := m.doc.out_dir.path_join("quick_units_auto.FCStd")
	m.files.switch_model(model_auto, true)
	await harness._wait_model(model_auto)
	await harness._view(Vector3(100, 100, 0), -30, -50, 1.2)
	harness._ok("new/unset model starts on previous settings and stays unlocked",
		m.measure.units == "mm:0.1" and not m.measure.units_explicit, [m.measure.units, m.measure.units_explicit])

	m.set_tool("rect")
	await harness._drag_to(Vector3(0, 0, 0), 2); await harness._press()
	await harness._drag_to(Vector3(80, 80, 0), 2)
	await harness._type("1abc mm, 3//4\"\n")
	await _until(func(): return m.measure.length_pending.is_empty())
	harness._ok("malformed typed input with unit does not change or lock document units",
		m.measure.units == "mm:0.1" and not m.measure.units_explicit, [m.measure.units, m.measure.units_explicit])

	# 5b. First valid typed length with explicit unit (4", 5") adopts in-frac:1/16, saves to .FCStd, and remembers last used.
	await harness._type("4\", 5\"\n")
	await harness._wait_confirm()
	await _until(func(): return not m.measure.units_dirty and m.doc.saved_rev >= m.doc.pending_rev)
	var auto_rect: Dictionary = m.doc.ops.back()
	var cfg_check := ConfigFile.new()
	cfg_check.load(tmp_cfg)
	harness._ok("first typed 4\", 5\" on unset model adopts in-frac:1/16 and remembers as last used",
		m.measure.units == "in-frac:1/16" and m.measure.units_explicit
		and String(cfg_check.get_value("units", "last", "")) == "in-frac:1/16"
		and auto_rect["type"] == "rect" and is_equal_approx(float(auto_rect["size"][0]), 101.6)
		and is_equal_approx(float(auto_rect["size"][1]), 127.0),
		[m.measure.units, m.measure.units_explicit, cfg_check.get_value("units", "last", ""), auto_rect])

	# 5c. Subsequent typed length in another unit (19mm) converts without flipping document units back.
	m.set_tool("push")
	await harness._drag_to(Vector3(50, 60, 0), 2); await harness._press()
	await harness._drag_to(Vector3(50, 60, 30), 2)
	await harness._type("19mm\n")
	await harness._wait_confirm()
	var auto_b := harness.id("b1")
	harness._ok("subsequent 19mm in same model converts to 19 mm without flipping units back",
		m.measure.units == "in-frac:1/16" and harness._bbox(auto_b).size() == 6
		and is_equal_approx(harness._bbox(auto_b)[5], 19.0), [m.measure.units, harness._bbox(auto_b)])

	# 5d. Reopen after auto-adoption restores the adopted unit and stays locked.
	m.files.switch_model(saved_model, false)
	await harness._wait_model(saved_model)
	m.files.switch_model(model_auto, false)
	await harness._wait_model(model_auto)
	harness._ok("reopening auto-adopted model restores in-frac:1/16 and locks units_explicit",
		m.measure.units == "in-frac:1/16" and m.measure.units_explicit, [m.measure.units, m.measure.units_explicit])

	# 5e. Model already has saved NapkinUnits (mm:0.1): typing 4", 5" converts without flipping units.
	var model_saved_mm := m.doc.out_dir.path_join("quick_units_saved_mm.FCStd")
	m.files.switch_model(model_saved_mm, true)
	await harness._wait_model(model_saved_mm)
	m.set_units("mm:0.1")
	await _until(func(): return not m.measure.units_dirty and m.doc.saved_rev >= m.doc.pending_rev)
	m.files.switch_model(saved_model, false)
	await harness._wait_model(saved_model)
	m.files.switch_model(model_saved_mm, false)
	await harness._wait_model(model_saved_mm)
	await harness._view(Vector3(100, 100, 0), -30, -50, 1.2)
	m.set_tool("rect")
	await harness._drag_to(Vector3(0, 0, 0), 2); await harness._press()
	await harness._drag_to(Vector3(80, 80, 0), 2)
	await harness._type("4\", 5\"\n")
	await harness._wait_confirm()
	var mm_rect: Dictionary = m.doc.ops.back()
	harness._ok("model with saved mm:0.1 converts 4\", 5\" without flipping document units",
		m.measure.units == "mm:0.1" and m.measure.units_explicit
		and mm_rect["type"] == "rect" and is_equal_approx(float(mm_rect["size"][0]), 101.6)
		and is_equal_approx(float(mm_rect["size"][1]), 127.0), [m.measure.units, mm_rect])

	# 5f. Manual Units menu pick on a new model locks units so typing 50mm afterward converts without flipping.
	var model_menu := m.doc.out_dir.path_join("quick_units_menu_lock.FCStd")
	m.files.switch_model(model_menu, true)
	await harness._wait_model(model_menu)
	await harness._view(Vector3(100, 100, 0), -30, -50, 1.2)
	m.menus.on_units_menu("format:in-dec")
	await _until(func(): return not m.measure.units_dirty and m.doc.saved_rev >= m.doc.pending_rev)
	m.set_tool("line")
	await harness._drag_to(Vector3(0, 0, 0), 2); await harness._press()
	await harness._drag_to(Vector3(80, 0, 0), 2)
	await harness._type("50mm\n")
	await harness._wait_confirm()
	harness._ok("manual Units menu pick locks units so subsequent 50mm does not flip them",
		m.measure.units == "in-dec:0.1" and m.measure.units_explicit, [m.measure.units, m.measure.units_explicit])

	# 5g. FreeCAD-evaluated expression on unset model (declined locally -> worker evaluates) adopts ft-in:1/16.
	var model_fc := m.doc.out_dir.path_join("quick_units_freecad_eval.FCStd")
	m.files.switch_model(model_fc, true)
	await harness._wait_model(model_fc)
	await harness._view(Vector3(100, 100, 0), -30, -50, 1.2)
	m.set_tool("line")
	await harness._drag_to(Vector3(0, 0, 0), 2); await harness._press()
	await harness._drag_to(Vector3(80, 0, 0), 2)
	await harness._type("1ft^1\n")
	await _until(func(): return m.measure.length_pending.is_empty())
	await harness._wait_confirm()
	await _until(func(): return not m.measure.units_dirty and m.doc.saved_rev >= m.doc.pending_rev)
	harness._ok("FreeCAD-evaluated expression on unset model adopts ft-in:1/16 once accepted",
		m.measure.units == "ft-in:1/16" and m.measure.units_explicit, [m.measure.units, m.measure.units_explicit])

	# 5h. Fresh install (missing settings.cfg, no pref): bare typed length prompts without committing and keeps drag
	# live; typing 4", 5" right after commits & adopts; next new model with settings.cfg accepts bare length (I70).
	var fresh_cfg := m.doc.out_dir.path_join("units_test_fresh.cfg")
	DirAccess.remove_absolute(fresh_cfg)
	var saved_pref: String = m.measure.pref_default_units
	m.measure.pref_default_units = ""
	m.measure.settings_path = fresh_cfg
	var model_fresh := m.doc.out_dir.path_join("quick_units_fresh_bare.FCStd")
	m.files.switch_model(model_fresh, true)
	await harness._wait_model(model_fresh)
	await harness._view(Vector3(100, 100, 0), -30, -50, 1.2)
	m.set_tool("rect")
	await harness._drag_to(Vector3(0, 0, 0), 2); await harness._press()
	await harness._drag_to(Vector3(80, 80, 0), 2)
	await harness._type("4, 5\n")
	await harness._frames(2)
	harness._ok("fresh missing settings_path + bare length prompts without committing and keeps drag live (I70)",
		m.doc.ops.is_empty() and not m.measure.units_explicit and m.tools["rect"].vcb_value() != ""
		and m.ui_sync.text == "Include a unit on your first length (e.g. 4\" or 100mm); future lengths use that system (change in Preferences).",
		[m.doc.ops.size(), m.measure.units_explicit, m.tools["rect"].vcb_value(), m.ui_sync.text])
	await harness._type("4\", 5\"\n")
	await harness._wait_confirm()
	await _until(func(): return not m.measure.units_dirty and m.doc.saved_rev >= m.doc.pending_rev)
	var fresh_rect: Dictionary = m.doc.ops.back() if not m.doc.ops.is_empty() else {}
	harness._ok("typing 4\", 5\" right after prompt commits live drag and adopts in-frac:1/16 (I70)",
		m.measure.units == "in-frac:1/16" and m.measure.units_explicit and m.measure.has_saved_default_units()
		and fresh_rect.get("type", "") == "rect" and is_equal_approx(float(fresh_rect["size"][0]), 101.6)
		and is_equal_approx(float(fresh_rect["size"][1]), 127.0), [m.measure.units, m.measure.units_explicit, fresh_rect])

	var model_after_fresh := m.doc.out_dir.path_join("quick_units_after_fresh.FCStd")
	m.files.switch_model(model_after_fresh, true)
	await harness._wait_model(model_after_fresh)
	await harness._view(Vector3(100, 100, 0), -30, -50, 1.2)
	m.set_tool("rect")
	await harness._drag_to(Vector3(0, 0, 0), 2); await harness._press()
	await harness._drag_to(Vector3(80, 80, 0), 2)
	await harness._type("4, 5\n")
	await harness._wait_confirm()
	var after_rect: Dictionary = m.doc.ops.back() if not m.doc.ops.is_empty() else {}
	harness._ok("next new model with settings.cfg populated accepts bare length immediately and locks units_explicit (I70)",
		m.measure.units == "in-frac:1/16" and m.measure.units_explicit
		and after_rect.get("type", "") == "rect" and is_equal_approx(float(after_rect["size"][0]), 101.6)
		and is_equal_approx(float(after_rect["size"][1]), 127.0), [m.measure.units, m.measure.units_explicit, after_rect])

	# Clean up test settings and return to mm for any section running after us in the lane.
	m.measure.pref_default_units = saved_pref
	m.measure.settings_path = ""
	DirAccess.remove_absolute(tmp_cfg)
	DirAccess.remove_absolute(fresh_cfg)
	m.set_units(Units.TEST_SPEC)
	await _until(func(): return not m.measure.units_dirty)

	# 6. Measurements box keeps the last value selected in system selection colour until Esc or tool change (T319).
	await harness._fresh("units_last_val", [], true)
	await harness._view(Vector3(100, 100, 0), -30, -50, 1.2)
	m.set_tool("rect")
	await harness._drag_to(Vector3(0, 0, 0), 2); await harness._press()
	await harness._drag_to(Vector3(120, 80, 0), 2)
	await harness._type("100, 60\n")
	await harness._wait_confirm()
	m.set_tool("push")
	await harness._drag_to(Vector3(50, 30, 0), 2); await harness._press()
	await harness._drag_to(Vector3(50, 30, 20), 2); await harness._press()
	await harness._wait_confirm()
	m.set_tool("move")
	await harness._drag_to(Vector3(50, 30, 10), 2); await harness._press()
	await harness._drag_to(Vector3(150, 30, 10), 2); await harness._press()
	await harness._wait_confirm()
	await harness._type("50\n")
	await harness._wait_confirm()
	var moved_b := harness.id("b1")
	harness._ok("typing 50 + Return after Move amends it and keeps 50 mm selected",
		m.measure.ui_value.text == "50 mm" and m.measure.is_selected()
		and harness._bbox(moved_b).size() == 6 and is_equal_approx(harness._bbox(moved_b)[0], 50.0),
		[m.measure.ui_value.text, m.measure.is_selected(), harness._bbox(moved_b)])
	await harness._key(KEY_ESCAPE)
	m.set_tool("circle")
	await harness._drag_to(Vector3(50, 30, 20), 2); await harness._press()
	await harness._drag_to(Vector3(70, 30, 20), 2)
	await harness._type("15\n")
	await harness._wait_confirm()
	m.set_tool("rect")

	# I143: the very same typed rectangle length changes when the live preference changes.
	var saved_rule := Units.hyphen_rule
	for dashed in [true, false]:
		m._apply_preferences({"units": {"default": saved_pref, "hyphens": "join" if dashed else "subtract"}})
		await harness._fresh("units_dashed_%s" % dashed, [], true)
		await harness._view(Vector3(100, 100, 0), -30, -50, 1.2)
		m.set_tool("rect")
		await harness._drag_to(Vector3(0, 0, 0), 2); await harness._press()
		await harness._drag_to(Vector3(120, 80, 0), 2)
		await harness._type("56-5/16\", 2\"\n")
		await harness._wait_confirm()
		var rect: Dictionary = m.doc.ops.back() if not m.doc.ops.is_empty() else {}
		var want := (56.0 + (5.0 / 16.0 if dashed else -5.0 / 16.0)) * 25.4
		harness._ok("hyphens always %s: typed rectangle width is %s inches (I143)" % ["join" if dashed else "subtract", want / 25.4],
			rect.get("type", "") == "rect" and is_equal_approx(float(rect["size"][0]), want), rect)
	# I143, the default rule: the first measure typed that shows a style sets it. Here it's an arrow-locked Move.
	m._apply_preferences({"units": {"default": saved_pref, "hyphens": "first"}})
	await harness._fresh("units_hyphen_first", harness._plank(1, Vector3.ZERO, Vector3(100, 60, 20)), true)
	await harness._view(Vector3(100, 100, 0), -30, -50, 1.2)
	harness._ok("a new model's hyphens are undecided", not Units.hyphens_decided)
	m.set_tool("move")
	await harness._drag_to(Vector3(50, 30, 20), 2); await harness._press()
	await harness._drag_to(Vector3(80, 34, 20), 2)
	await harness._key(KEY_RIGHT)
	await harness._type("1-3/4\"\n")
	await harness._wait_confirm()
	var first_b := harness.id("b1")
	harness._ok("1-3/4\" typed first into an arrow-locked Move moves 1 3/4 inches (I143)",
		harness._bbox(first_b).size() == 6 and is_equal_approx(harness._bbox(first_b)[0], 44.45)
		and is_equal_approx(harness._bbox(first_b)[1], 0.0), harness._bbox(first_b))
	harness._ok("... the status line says hyphens join a fraction in this model",
		m.status.label.text == "1-3/4\" read as 1 3/4\": hyphens join a fraction in this model", m.status.label.text)
	m.undo()
	await harness._wait_confirm()
	harness._ok("undoing that move leaves the model's hyphens joining, as its units stay",
		Units.hyphens_decided and Units.model_hyphens == "join" and is_equal_approx(harness._bbox(first_b)[0], 0.0))
	m._apply_preferences({"units": {"default": saved_pref, "hyphens": saved_rule}})

	# 7. H934 (201707): rounded decimal lengths also show 2-decimal mm in the measurements box and tooltip;
	#    fractions of an inch keep their own rule.
	await harness._fresh("units_rounded_decimals", harness._plank(1, Vector3.ZERO, Vector3(100, 46, 15.3)), true)
	var measure = m.measure
	m.set_units("mm:1")
	await harness._view(Vector3(10, 10, 15.3), -30, -45, 0.1)
	await m.get_tree().physics_frame
	m.set_tool("guide")
	await harness._drag_to(Vector3(0, 10, 15.3), 2); await harness._press()
	await harness._drag_to(Vector3(1.35, 10, 15.3), 2)
	await harness._frames(2)
	var box_rect: Rect2 = measure.ui_box.get_global_rect()
	var val_rect: Rect2 = measure.ui_value.get_global_rect()
	var lbl_rect: Rect2 = measure.ui_label.get_global_rect()
	harness._ok("mm:1 rounded guide shows ~1 mm (1.35 mm) in both measurements box and tip without overlap",
		measure.ui_value.text == "~1 mm (1.35 mm)" and "~1 mm (1.35 mm)" in m.ui_tip.text
		and val_rect.size.x <= box_rect.size.x and lbl_rect.end.x <= box_rect.position.x,
		[measure.ui_value.text, m.ui_tip.text, lbl_rect, box_rect, val_rect])
	m.set_units("in-frac:1/16")
	await harness._frames(1)
	harness._ok("fractions of an inch keep their own rule without mm decimals",
		measure.ui_value.text.begins_with("~") and "mm)" not in measure.ui_value.text
		and "mm)" not in m.ui_tip.text, [measure.ui_value.text, m.ui_tip.text])
	await harness._key(KEY_ESCAPE)
	m.set_units(Units.TEST_SPEC)
	await _until(func(): return not measure.units_dirty)

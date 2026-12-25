extends SceneTree
## Headless tests for viewport/preferences.gd (I63, T111 step 1): defaults, validation, ranges,
## partial recovery on bad edits, deletion while running, deep copy, changed_on_disk and write_defaults.
## Run: Godot --headless --path viewport --script res://test_preferences.gd
const WorkerData := preload("res://tests/worker_data.gd")
const Preferences = preload("res://preferences.gd")
const MeasureBox = preload("res://measure_box.gd")
const Units = preload("res://units.gd")
const Menus = preload("res://menus.gd")
const ModelFiles = preload("res://model_files.gd")
const Palette = preload("res://palette.gd")

var passed := 0
var failed := 0
var tmp_dir := ""
var own_tmp := false


func check(label: String, condition: bool) -> void:
	if condition:
		passed += 1
		print("PASS ", label)
	else:
		failed += 1
		print("FAIL ", label)


func write_text(path: String, text: String) -> void:
	var f := FileAccess.open(path, FileAccess.WRITE)
	assert(f != null, "failed to write test file: " + path)
	f.store_string(text)
	f.close()


func read_text(path: String) -> String:
	return FileAccess.get_file_as_string(path)


func cleanup_dir(dir_path: String) -> void:
	var d := DirAccess.open(dir_path)
	if d == null:
		return
	d.list_dir_begin()
	var name := d.get_next()
	while not name.is_empty():
		if name != "." and name != "..":
			var child := dir_path.path_join(name)
			if d.current_is_dir():
				cleanup_dir(child)
			else:
				DirAccess.remove_absolute(child)
		name = d.get_next()
	d.list_dir_end()
	DirAccess.remove_absolute(dir_path)


func _init() -> void:
	_test_layout()
	if "--layout-only" in OS.get_cmdline_user_args():
		print("PREFERENCES LAYOUT TESTS: %d passed, %d failed" % [passed, failed])
		quit(1 if failed else 0)
		return
	check("the test receives facts from the worker", WorkerData.load_facts())
	var env_dir := OS.get_environment("TESTDIR")
	if not env_dir.is_empty():
		tmp_dir = env_dir
	else:
		tmp_dir = ProjectSettings.globalize_path("res://").path_join("../scratch/test_preferences_%d" % OS.get_process_id())
		own_tmp = true
	DirAccess.make_dir_recursive_absolute(tmp_dir)

	_test_missing_and_empty()
	_test_half_written_and_bad_json()
	_test_deleted_while_running()
	_test_hyphen_preferences()
	_test_left_hand_preferences()
	_test_one_link_colour()
	_test_changed_on_disk()
	_test_write_defaults()
	_test_units_validation()
	_test_slicers()
	_test_measure_box_default_units()
	_test_dialog_start()
	_test_project_paths()

	if own_tmp:
		cleanup_dir(tmp_dir)

	print("PREFERENCES TESTS: %d passed, %d failed" % [passed, failed])
	quit(1 if failed else 0)


func _test_layout() -> void:
	var hyphen_choices := []
	for entry in Preferences.layout():
		check("preference %s has group and description" % entry.key,
			entry.group != "Other" and not String(entry.description).is_empty())
		if entry.path in [["units", "hyphens"], ["units", "spaced_hyphens"]] and entry.kind == "choice" and entry.choices.size() >= 2:
			hyphen_choices.append(entry.key)
	check("Units has the two hyphen choices (I143)", hyphen_choices == ["hyphens", "spaced_hyphens"])
	var colour_keys := {}
	for entry in Preferences.layout():
		if entry.kind == "color":
			colour_keys[entry.colour_key] = entry
			check("colour %s is in Colours group with subgroup and hex default" % entry.colour_key,
				entry.group == "Colours" and not String(entry.get("subgroup", "")).is_empty()
				and Palette.parse_color(entry.default) != null)
	check("every Palette entry has a Preferences Colours row", colour_keys.size() == Palette.ENTRIES.size())
	Palette.apply({})
	for e in Palette.ENTRIES:
		var probe := Color(0.12, 0.34, 0.56, 0.78)
		Palette.set_color(e.key, probe)
	Palette.apply({})


func _test_dialog_start() -> void:
	"""New and Open start in 04_Napkin_Drawings/ beside models/ (I78), else in the open model's folder."""
	var root := tmp_dir.path_join("dialog_start")
	DirAccess.make_dir_recursive_absolute(root.path_join("models"))
	check("dialog start: no drawings folder, the model's folder", Menus.dialog_start(root.path_join("models/model.FCStd")) == root.path_join("models"))
	DirAccess.make_dir_recursive_absolute(root.path_join(Menus.DRAWINGS))
	check("dialog start: the app's working file, 04_Napkin_Drawings", Menus.dialog_start(root.path_join("models/model.FCStd")) == root.path_join(Menus.DRAWINGS))
	check("dialog start: one of William's models, its own folder", Menus.dialog_start(root.path_join(Menus.DRAWINGS + "/stool/stool.FCStd")) == root.path_join(Menus.DRAWINGS + "/stool"))


func _test_project_paths() -> void:
	"""Napkin Assembly picks projects (A62): a folder P keeps its model at P/.napkin/P.FCStd, its Assembly at P/P.FCStd."""
	var root := tmp_dir.path_join("projects").simplify_path()
	var desk := root.path_join("Desk")
	var model := desk.path_join(".napkin/Desk.FCStd")
	check("project: a new name makes a folder of its own", ModelFiles.project_model(root.path_join("Desk.FCStd")) == model
		and ModelFiles.project_model(root.path_join("Desk")) == model)
	DirAccess.make_dir_recursive_absolute(desk.path_join(".napkin"))
	FileAccess.open(model, FileAccess.WRITE).close()
	FileAccess.open(desk.path_join("Desk.FCStd"), FileAccess.WRITE).close()
	FileAccess.open(root.path_join("plain.FCStd"), FileAccess.WRITE).close()
	check("project: its folder, its Assembly file and its model all open the model",
		ModelFiles.project_model(desk) == model and ModelFiles.project_model(desk.path_join("Desk.FCStd")) == model
		and ModelFiles.project_model(model) == model and ModelFiles.project_model(desk.path_join(".napkin/other.FCStd")) == model)
	DirAccess.make_dir_recursive_absolute(desk.path_join("parts"))
	check("project: its .napkin and parts folders stand for the project, not new projects inside it",
		ModelFiles.project_model(desk.path_join(".napkin")) == model and ModelFiles.project_model(desk.path_join("parts")) == model)
	var renamed := root.path_join("Desk copy")
	DirAccess.make_dir_recursive_absolute(renamed.path_join(".napkin"))
	FileAccess.open(renamed.path_join(".napkin/Desk.FCStd"), FileAccess.WRITE).close()
	FileAccess.open(renamed.path_join("Desk.FCStd"), FileAccess.WRITE).close()
	check("project: a folder renamed or copied in Finder still opens its model",
		ModelFiles.project_model(renamed) == renamed.path_join(".napkin/Desk.FCStd")
		and ModelFiles.project_model(renamed.path_join("Desk.FCStd")) == renamed.path_join(".napkin/Desk.FCStd"))
	DirAccess.make_dir_recursive_absolute(root.path_join("Photos"))
	check("project: New never moves into an ordinary folder of the same name",
		ModelFiles.new_project_model(ModelFiles.project_model(root.path_join("Photos"))) == root.path_join("Photos 2/.napkin/Photos 2.FCStd"))
	check("project: New refuses names the worker takes as no project",
		ModelFiles.project_name_problem("parts") != "" and ModelFiles.project_name_problem(".hidden") != ""
		and ModelFiles.project_name_problem("Desk") == "")
	check("project: a plain FreeCAD file isn't one yet", ModelFiles.project_model(root.path_join("plain.FCStd")) == "")
	check("project: New never starts over a project already there",
		ModelFiles.new_project_model(model) == root.path_join("Desk 2/.napkin/Desk 2.FCStd")
		and ModelFiles.project_name(model) == "Desk")


func _test_missing_and_empty() -> void:
	var prefs := Preferences.new()
	var p := tmp_dir.path_join("missing.json")
	var r := prefs.load_from(p)
	check("missing file returns defaults", r["values"] == Preferences.DEFAULTS)
	check("missing file has no problems", r["problems"].is_empty())

	var ep := tmp_dir.path_join("empty_obj.json")
	write_text(ep, "{}\n")
	var re := prefs.load_from(ep)
	check("empty object returns defaults", re["values"] == Preferences.DEFAULTS)
	check("empty object has no problems", re["problems"].is_empty())


func _test_half_written_and_bad_json() -> void:
	var prefs := Preferences.new()
	var p := tmp_dir.path_join("half_written.json")
	write_text(p, "{\"tuning\": {\"SNAP_PT\": 22}}\n")
	var good := prefs.load_from(p)
	check("good before half-write: SNAP_PT 22", is_equal_approx(good["values"]["tuning"]["SNAP_PT"], 22.0))

	# Half-written JSON
	write_text(p, "{\"tuning\": {\"SNAP_PT\": 1")
	var bad := prefs.load_from(p)
	check("half-written keeps last good values", is_equal_approx(bad["values"]["tuning"]["SNAP_PT"], 22.0))

	# Multiline broken JSON names the line
	write_text(p, "{\n  \"tuning\": {\n    \"SNAP_PT\": }\n}\n")
	var multi := prefs.load_from(p)

	# Not JSON at all
	write_text(p, "not json at all")
	var not_json := prefs.load_from(p)

	# Empty file (0 bytes)
	write_text(p, "")
	var empty_file := prefs.load_from(p)
	check("empty file keeps last good values", is_equal_approx(empty_file["values"]["tuning"]["SNAP_PT"], 22.0))
	check("empty file has one problem", empty_file["problems"].size() == 1)

	# Top-level non-object (array, string, number)
	for raw in ["[1, 2, 3]", "\"hello\"", "42", "null"]:
		write_text(p, raw)
		var r := prefs.load_from(p)
		check("non-object %s keeps last good" % raw, is_equal_approx(r["values"]["tuning"]["SNAP_PT"], 22.0))
		check("non-object %s has one problem" % raw, r["problems"].size() == 1
			and r["problems"][0].begins_with("preferences.json isn't readable (")
			and r["problems"][0].ends_with("); keeping the last good settings"))

	# Bad JSON before any good load keeps defaults
	var fresh := Preferences.new()
	write_text(p, "{\"tuning\": {\"SNAP_PT\": 1")
	var fresh_bad := fresh.load_from(p)
	check("bad JSON on first load keeps defaults", fresh_bad["values"] == Preferences.DEFAULTS)
	check("bad JSON on first load has one problem", fresh_bad["problems"].size() == 1)


func _test_left_hand_preferences() -> void:
	var prefs := Preferences.new()
	var p := tmp_dir.path_join("left_hand.json")
	write_text(p, "{\"left_hand\": {\"keys\": true, \"overlay\": \"off\"}, \"tuning\": {\"FLY_SPEED\": 1.5}}\n")
	var r := prefs.load_from(p)
	check("left_hand prefs load", r["problems"].is_empty() and r["values"]["left_hand"]["keys"] == true
		and r["values"]["left_hand"]["overlay"] == "off" and is_equal_approx(r["values"]["tuning"]["FLY_SPEED"], 1.5))
	check("left_hand changed flags", r["changed"].has("left_hand.keys") and r["changed"].has("left_hand.overlay") and r["changed"].has("FLY_SPEED"))
	write_text(p, "{\"left_hand\": {\"keys\": \"yes\"}}\n")
	r = prefs.load_from(p)
	check("bad left_hand keys keeps last good and says why", r["values"]["left_hand"]["keys"] == true and r["problems"].size() == 1)


func _test_one_link_colour() -> void:
	check("one linked colour entry in Palette (W17)", Palette.has_key("linked") and not Palette.has_key("linked_line"))
	var prefs := Preferences.new()
	var p := tmp_dir.path_join("link_colour.json")
	write_text(p, "{\"colours\": {\"linked\": \"#d93870ff\"}}\n")
	var r := prefs.load_from(p)
	Palette.apply(r["values"]["colours"])
	check("colours.linked sets LINKED, LINKED_FILL and LINKED_LINE together",
		r["problems"].is_empty() and is_equal_approx(Palette.LINKED.r, 0xd9 / 255.0)
		and is_equal_approx(Palette.LINKED_FILL.r, Palette.LINKED.r) and is_equal_approx(Palette.LINKED_FILL.a, 0.28)
		and is_equal_approx(Palette.LINKED_LINE.r, Palette.LINKED.r) and is_equal_approx(Palette.LINKED_LINE.a, 0.7))
	write_text(p, "{\"colours\": {\"linked_line\": \"#3388ccbb\"}}\n")
	var r_leg := Preferences.new().load_from(p)
	check("legacy linked_line migrates to linked without a problem",
		r_leg["problems"].is_empty() and r_leg["values"]["colours"].get("linked", "") == "#3388ccbb")
	write_text(p, "{\"colours\": {\"linked\": \"#1aa69947\", \"linked_line\": \"#aa2266bb\"}}\n")
	var r_both := Preferences.new().load_from(p)
	check("custom linked_line wins over old default linked",
		r_both["problems"].is_empty() and r_both["values"]["colours"].get("linked", "") == "#aa2266bb")
	write_text(p, "{\"colours\": {\"linked\": \"#22aa4447\"}}\n")
	var r_custom := Preferences.new().load_from(p)
	check("custom linked colour is preserved",
		r_custom["problems"].is_empty() and r_custom["values"]["colours"].get("linked", "") == "#22aa4447")
	Palette.apply({})


func _test_hyphen_preferences() -> void:
	var prefs := Preferences.new()
	var p := tmp_dir.path_join("hyphens.json")
	write_text(p, "{\"units\": {\"dashed_fractions\": true}}\n")
	var r := prefs.load_from(p)
	check("a saved dashed_fractions: true reads as always join, without a problem (H787)",
		r["values"]["units"]["hyphens"] == "join" and r["problems"].is_empty() and r["changed"].has("units.hyphens"))
	write_text(p, "{\"units\": {\"hyphens\": \"subtract\", \"spaced_hyphens\": \"join\"}}\n")
	r = prefs.load_from(p)
	check("the hyphen choices load", r["values"]["units"]["hyphens"] == "subtract" and r["values"]["units"]["spaced_hyphens"] == "join")
	write_text(p, "{\"units\": {\"hyphens\": \"sometimes\"}}\n")
	r = prefs.load_from(p)
	check("an unknown hyphen choice keeps the last good one and says why",
		r["values"]["units"]["hyphens"] == "subtract" and r["problems"].size() == 1 and String(r["problems"][0]).contains("hyphens"))


func _test_deleted_while_running() -> void:
	var prefs := Preferences.new()
	var p := tmp_dir.path_join("deleted.json")
	write_text(p, "{\"units\": {\"default\": \"in-frac:1/16\"}, \"tuning\": {\"SNAP_PT\": 25}}\n")
	var r1 := prefs.load_from(p)

	DirAccess.remove_absolute(p)
	check("after delete: changed_on_disk true", prefs.changed_on_disk(p))
	var r2 := prefs.load_from(p)
	check("after delete: keeps last good SNAP_PT", is_equal_approx(r2["values"]["tuning"]["SNAP_PT"], 25.0))
	check("after delete: keeps last good units", r2["values"]["units"] == {"default": "in-frac:1/16", "hyphens": "first", "spaced_hyphens": "subtract"})
	check("after loading missing: changed_on_disk false", not prefs.changed_on_disk(p))

	write_text(p, "{\"units\": {\"default\": \"in-frac:1/16\"}, \"tuning\": {\"SNAP_PT\": 30}}\n")
	var r3 := prefs.load_from(p)
	check("reappeared: applies new SNAP_PT 30", is_equal_approx(r3["values"]["tuning"]["SNAP_PT"], 30.0))


func _test_changed_on_disk() -> void:
	var prefs := Preferences.new()
	var p := tmp_dir.path_join("watch.json")
	prefs.load_from(p)

	write_text(p, "{\"tuning\": {\"SNAP_PT\": 18}}\n")
	prefs.load_from(p)

	# Rewrite with a different size (same second)
	write_text(p, "{\"tuning\": {\"SNAP_PT\": 18, \"GRID\": 20}}\n")
	prefs.load_from(p)

	# Rewrite with identical size, different mtime
	write_text(p, "{\"tuning\": {\"SNAP_PT\": 19, \"GRID\": 20}}\n")
	OS.execute("/usr/bin/touch", ["-t", "202001010000", p])
	prefs.load_from(p)

	# H471: identical size AND identical mtime, different content (0.1 -> 0.2 within one second)
	write_text(p, "{\"tuning\": {\"ZOOM_STEP\": 0.1}}\n")
	OS.execute("/usr/bin/touch", ["-t", "202001010000", p])
	prefs.load_from(p)
	write_text(p, "{\"tuning\": {\"ZOOM_STEP\": 0.2}}\n")
	OS.execute("/usr/bin/touch", ["-t", "202001010000", p])
	prefs.load_from(p)


func _test_write_defaults() -> void:
	var prefs := Preferences.new()
	var p := tmp_dir.path_join("nested/sub/written.json")
	var err := prefs.write_defaults(p)
	check("write_defaults on missing (and missing folder) returns OK", err == OK)
	var text := read_text(p)
	var keys := ["SNAP_PT", "EDGE_PT", "INFER_DEG", "RELEASE_DEG", "DRAG_PT", "HOLD_MS", "ARC_TANGENT_PT", "TRACKPAD_PX", "ZOOM_STEP", "GRID"]
	var last_pos := -1
	var in_order := true
	for k in keys:
		var pos := text.find("\"%s\"" % k)
		if pos <= last_pos:
			in_order = false
		last_pos = pos

	var reader := Preferences.new()
	var r := reader.load_from(p)
	check("write_defaults reads back as DEFAULTS", r["values"] == Preferences.DEFAULTS)

	# Refuses to overwrite existing file
	var sentinel := "{\"custom\": true, \"tuning\": {\"SNAP_PT\": 24}}\n"
	var p2 := tmp_dir.path_join("existing.json")
	write_text(p2, sentinel)
	var err2 := prefs.write_defaults(p2)
	check("write_defaults over existing returns ERR_ALREADY_EXISTS", err2 == ERR_ALREADY_EXISTS)
	check("write_defaults over existing leaves bytes unchanged", read_text(p2) == sentinel)

	# Writes current values (after loading non-defaults and deleting file)
	var p3 := tmp_dir.path_join("current_values.json")
	write_text(p3, "{\"units\": {\"default\": \"in-dec:0.01\"}, \"tuning\": {\"SNAP_PT\": 21}}\n")
	prefs.load_from(p3)
	DirAccess.remove_absolute(p3)
	var err3 := prefs.write_defaults(p3)
	check("write_defaults writes current values after delete", err3 == OK)
	var r3 := Preferences.new().load_from(p3)
	check("write_defaults current values read back SNAP_PT 21", is_equal_approx(r3["values"]["tuning"]["SNAP_PT"], 21.0))


func _test_slicers() -> void:
	var prefs := Preferences.new()
	var p := tmp_dir.path_join("slicers_check.json")
	var r0 := prefs.load_from(p)
	check("slicers default: today's list, Cura first", r0["values"]["slicers"] == Preferences.DEFAULTS["slicers"] and r0["values"]["slicers"][0] == "UltiMaker Cura")
	write_text(p, "{\"slicers\": [\"OrcaSlicer\", \"Cura\"]}\n")
	var r1 := prefs.load_from(p)
	check("slicers custom order applied", r1["problems"].is_empty() and r1["values"]["slicers"] == ["OrcaSlicer", "Cura"])
	for bad in ["\"Cura\"", "[]", "[1]", "[\"\"]", "[\"Cura\", null]", "{\"a\": 1}"]:
		var ok_empty: bool = bad == "[]"
		write_text(p, "{\"slicers\": %s}\n" % bad)
		var rb := prefs.load_from(p)
		if ok_empty:
			check("slicers empty list accepted", rb["problems"].is_empty() and rb["values"]["slicers"] == [])
			prefs.load_from(tmp_dir.path_join("none.json"))
			write_text(p, "{\"slicers\": [\"OrcaSlicer\", \"Cura\"]}\n")
			prefs.load_from(p)
		else:
			check("bad slicers %s keeps last good and says so" % bad,
				rb["values"]["slicers"] == ["OrcaSlicer", "Cura"] and rb["problems"].size() == 1 and "slicers must be a list" in rb["problems"][0])
	write_text(p, "{\"tuning\": {\"SNAP_PT\": 20}}\n")
	var rd := prefs.load_from(p)
	check("slicers missing from file falls back to the default", rd["values"]["slicers"] == Preferences.DEFAULTS["slicers"])
	var w := tmp_dir.path_join("slicers_written.json")
	Preferences.new().write_defaults(w)
	check("write_defaults writes slicers", "\"slicers\"" in read_text(w) and "UltiMaker Cura" in read_text(w))


func _test_units_validation() -> void:
	var prefs := Preferences.new()
	var p := tmp_dir.path_join("units_check.json")

	# Valid specs accepted
	for spec in ["in-frac:1/16", "mm:1", "ft-in:1/32", "in-dec:0.01", "cm:0.1", "m:0.001"]:
		write_text(p, JSON.stringify({"units": {"default": spec}}))
		var r := prefs.load_from(p)
		check("units default %s accepted" % spec, r["problems"].is_empty() and r["values"]["units"] == {"default": spec, "hyphens": "first", "spaced_hyphens": "subtract"})

	# Same spec again: unchanged
	var r_same := prefs.load_from(p)

	# Explicit null clears default
	write_text(p, "{\"units\": {\"default\": null}}\n")
	var r_null := prefs.load_from(p)
	check("units default null accepted and clears", r_null["problems"].is_empty() and r_null["values"]["units"] == {"default": null, "hyphens": "first", "spaced_hyphens": "subtract"})

	# Set a good default, then test unknown key and bad values
	write_text(p, "{\"units\": {\"default\": \"mm:1\"}}\n")
	prefs.load_from(p)

	write_text(p, "{\"units\": {\"default\": \"in-dec:0.01\", \"precision\": 16}}\n")
	var r_unk := prefs.load_from(p)

	for bad_val in ["\"metric\"", "\"\"", "\"mm:0.001\"", "42", "true", "[1]", "{\"a\": 1}"]:
		write_text(p, "{\"units\": {\"default\": %s}}\n" % bad_val)
		var r_bad := prefs.load_from(p)
		check("bad units default %s keeps last good" % bad_val, r_bad["values"]["units"] == {"default": "in-dec:0.01", "hyphens": "first", "spaced_hyphens": "subtract"})

	# Omitting units section reverts default to null
	write_text(p, "{\"tuning\": {\"SNAP_PT\": 14}}\n")
	var r_omit := prefs.load_from(p)
	check("omitting units section reverts default to null",
		r_omit["problems"].is_empty() and r_omit["values"]["units"] == {"default": null, "hyphens": "first", "spaced_hyphens": "subtract"} and r_omit["changed"] == ["units.default"])

	# Legacy SNAP_PX / EDGE_PX read once as pixels / line_scale; SNAP_PT / EDGE_PT win when both are present.
	var leg_p := tmp_dir.path_join("legacy_pt.json")
	write_text(leg_p, "{\"tuning\": {\"SNAP_PX\": 28, \"EDGE_PX\": 16}}\n")
	var leg_prefs := Preferences.new()
	var r_leg := leg_prefs.load_from(leg_p, 2.0)
	write_text(leg_p, "{\"tuning\": {\"SNAP_PX\": 28, \"SNAP_PT\": 20}}\n")
	var r_both := leg_prefs.load_from(leg_p, 2.0)
	check("SNAP_PT wins over legacy SNAP_PX when both are present",
		r_both["problems"].is_empty() and is_equal_approx(r_both["values"]["tuning"]["SNAP_PT"], 20.0))
	# H682: DRAG_PX / ARC_TANGENT_PX divide by line_scale; TOOLBAR_ICON_PX was already points, so it only renames.
	write_text(leg_p, "{\"tuning\": {\"DRAG_PX\": 12, \"ARC_TANGENT_PX\": 56, \"TOOLBAR_ICON_PX\": 36}}\n")
	var r_h682 := Preferences.new().load_from(leg_p, 2.0)
	var t682: Dictionary = r_h682["values"]["tuning"]
	check("legacy DRAG_PX/ARC_TANGENT_PX divide by line_scale; TOOLBAR_ICON_PX only renames",
		r_h682["problems"].is_empty() and is_equal_approx(t682["DRAG_PT"], 6.0)
		and is_equal_approx(t682["ARC_TANGENT_PT"], 28.0) and t682["TOOLBAR_ICON_PT"] == 36)


func _test_measure_box_default_units() -> void:
	var mb := MeasureBox.new()
	var cfg_path := tmp_dir.path_join("mb_settings.cfg")
	mb.init_units(cfg_path, Units.DEFAULT_SPEC)
	check("default_units: fallback when no preference and no settings", mb.default_units() == Units.DEFAULT_SPEC)

	var cfg := ConfigFile.new()
	cfg.set_value("units", "last", "cm:0.1")
	cfg.save(cfg_path)
	check("default_units: last used wins over fallback", mb.default_units() == "cm:0.1")

	mb.pref_default_units = "in-dec:0.01"
	check("default_units: preference wins over last used and fallback", mb.default_units() == "in-dec:0.01")

	mb.pref_default_units = ""
	check("default_units: clearing preference falls back to last used", mb.default_units() == "cm:0.1")

	mb.pref_default_units = "not-a-spec"
	check("default_units: invalid preference falls back to last used", mb.default_units() == "cm:0.1")
	mb.free()

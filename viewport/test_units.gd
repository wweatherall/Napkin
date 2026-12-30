extends SceneTree
## Unit parsing, display formatting (I57, I59, I62), FreeCAD evaluator agreement (P21), and MeasureBox units sync /
## link-drop / open-race / settings persistence checks (H052).
## Run: Godot --headless --path viewport --script res://test_units.gd
const Units = preload("res://units.gd")
const FakeClient := preload("res://tests/fake_client.gd")
const WorkerData := preload("res://tests/worker_data.gd")
const Regions = preload("res://regions.gd")
const Tool = preload("res://tools/tool.gd")
const Polygon = preload("res://tools/polygon_tool.gd")
const MeasureBox = preload("res://measure_box.gd")
const Status = preload("res://status.gd")
const Document = preload("res://document.gd")
var passed := 0
var failed := 0
var made: Array = []


class FakeTool:
	var state := {"active": true}
	var last_typed := ""
	func vcb_label() -> String: return "Distance"
	var forms := [{"kind": "share"}, {"kind": "length"}]      # what Push/Pull takes (tool.gd `takes`)
	func vcb_value() -> String: return ""
	func typed(txt: String) -> void: last_typed = txt
	func takes() -> Array: return forms


class FakeMenus:
	var updates := 0
	func update_units_menu() -> void: updates += 1


class FakeMain:
	var tool_ctx
	var doc
	var client
	var model_path := "/tmp/units-test.FCStd"
	var seq := 0
	var tool := "push"
	var tools := {}
	var menus := FakeMenus.new()


func check(label: String, condition: bool, detail = "") -> void:
	if condition:
		passed += 1
		print("PASS ", label)
	else:
		failed += 1
		print("FAIL ", label, "  ", detail)


func _rounded_step_mm(spec: String) -> float:
	var p := Units.parse_spec(spec)
	var fmt: String = p["format"]
	var prec: String = p["precision"]
	if fmt in ["ft-in", "in-frac"]: return 25.4 / float(int(prec.substr(2)))
	var factor := 25.4 if fmt == "in-dec" else (1000.0 if fmt == "m" else (10.0 if fmt == "cm" else 1.0))
	return float(prec) * factor


func _init() -> void:
	var doc := Document.new(); made.append(doc)
	var client := FakeClient.new()
	var fm := FakeMain.new()
	var ft := FakeTool.new()
	fm.doc = doc
	fm.client = client; doc.client = client
	fm.tools = {"push": ft}
	var mb := MeasureBox.new(); made.append(mb)
	mb.m = fm
	mb.init_units("", Units.TEST_SPEC)
	mb.waiting_for_startup_units = true
	mb.vcb = "2"
	mb.apply()
	check("Return before hello keeps the typed length and sends nothing",
		not Units.has_facts() and mb.vcb == "2" and ft.last_typed == "" and client.sent.is_empty())

	var reply := WorkerData.hello()
	if not Units.set_facts(reply.get("facts")):
		check("the viewport receives facts from the worker's hello", false, reply)
		quit(1)
		return
	mb.on_opened({"units": "cm:0.1"})
	mb.apply_waiting_for_facts()
	check("the typed length entered before hello reaches the active tool in the opened model's units",
		mb.vcb == "" and absf(float(ft.last_typed) - 20.0) < 1e-6 and mb.length_pending.is_empty())

	_grid_snap_checks()

	var facts: Dictionary = reply["facts"]
	var expected_formats: Array = facts.display_formats.map(func(info): return info.id)
	var formats_match := Units.FORMAT_ORDER == expected_formats
	for info in facts.display_formats:
		var format: Dictionary = Units.FORMATS.get(info.id, {})
		formats_match = formats_match and format == info
		for precision in info.precisions:
			var spec := Units.parse_spec("%s:%s" % [info.id, precision])
			formats_match = formats_match and spec.ok and spec.unit == info.unit
	var lengths_match := true
	for unit in facts.length_units_mm:
		var converted := Units.evaluate_length("1", unit)
		lengths_match = lengths_match and converted.ok and is_equal_approx(converted.mm, facts.length_units_mm[unit])
	for symbol in facts.length_unit_symbols:
		var converted := Units.evaluate_length("1" + symbol)
		lengths_match = lengths_match and converted.ok and is_equal_approx(
			converted.mm, facts.length_units_mm[facts.length_unit_symbols[symbol]])
	check("viewport uses the shared facts for formats, length vocabulary, polygon bounds and geometry tolerance",
		formats_match and lengths_match
		and Units._FUNCS == facts.length_functions
		and Units._WORDS == facts.length_units_mm.keys() + facts.length_functions + facts.length_constants
		and Polygon.MIN_SIDES == int(facts.polygon_sides.min) and Polygon.MAX_SIDES == int(facts.polygon_sides.max)
		and Tool.GEOMETRY_TOLERANCE_MM == facts.geometry_tolerance_mm
		and Regions.snap_gap() == facts.region_snap_gap_mm)
	var pair := Units.evaluate_pair("1' 6\", 3/4\"")
	check("pair", pair.ok and is_equal_approx(pair.a_mm, 457.2) and is_equal_approx(pair.b_mm, 19.05))
	for input in ["1", "1,2,3", ",2", "1,", "bad,2"]:
		check("reject pair " + input, not Units.evaluate_pair(input).ok)


	# --- detect_typed_spec (T124, I67) ---
	var detect_cases := {
		"": "",
		"   ": "",
		"100": "",
		"12, 6": "",
		"3/4": "",
		"3x": "",
		"/3": "",
		"x5": "",
		"*4": "",
		"sin(30)": "",
		"4\"": "in-frac:1/16",
		"4.25\"": "in-dec:0.01",
		"0.75in": "in-dec:0.01",
		"3/4 in": "in-frac:1/16",
		"1 1/2 in": "in-frac:1/16",
		"1' 6\"": "ft-in:1/16",
		"1'6\"": "ft-in:1/16",
		"1' 6\" - 2\"": "ft-in:1/16",
		"2ft": "ft-in:1/16",
		"1ft^1": "ft-in:1/16",
		"120mm": "mm:0.1",
		"15cm": "cm:0.1",
		"1.5m": "m:0.01",
		"4\", 5\"": "in-frac:1/16",
		"4, 5\"": "in-frac:1/16",
		"4.5\", 5\"": "in-dec:0.01",
		"5in + 23mm": "in-frac:1/16",
		"23mm + 5in": "mm:0.1",
		"6\" + 1'": "ft-in:1/16",
	}
	for input in detect_cases:
		var got := Units.detect_typed_spec(input)
		check("detect_typed_spec(%s) == %s" % [JSON.stringify(input), JSON.stringify(detect_cases[input])],
			got == detect_cases[input], got)

	# --- formatting: every format, every rounding, exact vs ~ (I57) ---
	# H715: whatever Napkin shows as a length can be typed back (mixed fractions with a space, feet and inches, a leading ~)
	var round_trip_bad := 0
	for spec in ["ft-in:1/16", "in-frac:1/16", "in-frac:1/64"]:
		for i in range(1, 400):
			var mm := i * 25.4 / 16.0 + (i % 7) * 25.4 * 12.0
			var shown := Units.format_length(mm, spec)
			var typed := Units.evaluate_length(shown, "mm")
			if not typed.ok or absf(typed.mm - mm) > 0.5 * 25.4 / 16.0:
				round_trip_bad += 1
				print("round trip: ", shown, " ", typed)
	check("every length Napkin shows can be typed back (H715)", round_trip_bad == 0, round_trip_bad)
	check("rounding down: 0.125\" at 0.01 shows ~0.12\" (a limit you can type)", Units.format_length(25.4 / 8.0, "in-dec:0.01", 0, true) == "~0.12\"", Units.format_length(25.4 / 8.0, "in-dec:0.01", 0, true))
	check("rounding down: 3/16\" at 1/8 shows ~1/8\"", Units.format_length(25.4 * 3.0 / 16.0, "ft-in:1/8", 0, true) == "~1/8\"", Units.format_length(25.4 * 3.0 / 16.0, "ft-in:1/8", 0, true))
	check("rounding down: 89.96 mm at 0.1 shows ~89.9 mm, an exact length (or one a float hair under) unchanged", Units.format_length(89.96, "mm:0.1", 0, true) == "~89.9 mm" and Units.format_length(90.0, "mm:0.1", 0, true) == "90 mm" and Units.format_length(89.9999966, "mm:0.1", 0, true) == "90 mm", Units.format_length(89.96, "mm:0.1", 0, true))
	check("float32 noise does not trigger false ~", Units.format_length(19.05 + 0.0001, "in-frac:1/16") == "3/4\""
		and Units.format_length(100.0 - 0.0001, "mm:1") == "100 mm")
	check("invalid spec or non-finite returns empty",
		Units.format_length(10.0, "furlongs") == "" and Units.format_length(NAN, "mm:0.1") == "" and Units.format_length(INF, "in-frac:1/16") == "")

	# --- round trip: every format and rounding reads back through evaluate_length ---
	var all_specs := []
	for fmt in Units.FORMAT_ORDER:
		for prec in Units.FORMATS[fmt]["precisions"]:
			all_specs.append(fmt + ":" + prec)
	var rt_bad := []
	for spec in all_specs:
		var step := _rounded_step_mm(spec)
		var du := Units.default_unit_of(spec)
		for mm in [-2520.95, -1234.567, -304.8, -25.4, -0.01, 0.0, 0.4, 19.0, 19.05, 304.8, 317.5, 2520.95, 2000.123]:
			var shown := Units.format_length(mm, spec)
			var approx := shown.begins_with("~")
			var clean := shown.substr(1) if approx else shown
			var typed := Units.evaluate_length(clean, du)
			if not typed.ok:
				rt_bad.append([spec, mm, shown, typed])
				continue
			if absf(typed.mm - mm) > step * 0.5 + 0.00001:
				rt_bad.append(["range", spec, mm, shown, typed.mm, step])
			if (not approx) and absf(typed.mm - mm) > Units.ROUND_TOL_MM + 1e-6:
				rt_bad.append(["missing ~", spec, mm, shown, typed.mm])
			if approx and absf(typed.mm - mm) <= Units.ROUND_TOL_MM - 1e-6:
				rt_bad.append(["spurious ~", spec, mm, shown, typed.mm])
	check("all %d format/rounding specs round-trip cleanly through evaluate_length" % all_specs.size(), rt_bad.is_empty(), rt_bad.slice(0, 5))

	# --- H934 (201707): rounded measurements show 2-decimal mm (trailing zeros dropped); inch fractions keep their rule ---
	check("format_measurement mm:1 rounded shows 2-decimal mm with trailing zeros dropped",
		Units.format_measurement(1.35, "mm:1") == "~1 mm (1.35 mm)"
		and Units.format_measurement(1.30, "mm:1") == "~1 mm (1.3 mm)"
		and Units.format_measurement(-1.35, "mm:1") == "~-1 mm (-1.35 mm)"
		and Units.format_measurement(1.0, "mm:1") == "1 mm"
		and Units.format_measurement(1.004, "mm:1") == "~1 mm"
		and Units.format_measurement(0.004, "mm:1") == "~0 mm"
		and Units.format_measurement(1.35, "mm:1", 0, true) == "~1 mm",
		[Units.format_measurement(1.35, "mm:1"), Units.format_measurement(1.30, "mm:1"),
		Units.format_measurement(-1.35, "mm:1"), Units.format_measurement(1.004, "mm:1")])
	check("format_measurement mm:0.1, mm:0.01, cm, m, in-dec",
		Units.format_measurement(1.35, "mm:0.1") == "~1.4 mm (1.35 mm)"
		and Units.format_measurement(1.3, "mm:0.1") == "1.3 mm"
		and Units.format_measurement(1.354, "mm:0.01") == "~1.35 mm"
		and Units.format_measurement(13.5, "cm:0.1") == "~1.4 cm (13.5 mm)"
		and Units.format_measurement(135.0, "m:0.01") == "~0.14 m (135 mm)"
		and Units.format_measurement(10.0, "in-dec:0.1") == "~0.4\" (10 mm)"
		and Units.format_measurement(25.4, "in-dec:0.1") == "1\"",
		[Units.format_measurement(1.35, "mm:0.1"), Units.format_measurement(1.354, "mm:0.01"),
		Units.format_measurement(13.5, "cm:0.1"), Units.format_measurement(10.0, "in-dec:0.1")])
	check("format_measurement keeps fractions of an inch on their own rule",
		Units.format_measurement(10.0, "in-frac:1/16") == "~3/8\""
		and Units.format_measurement(317.51, "ft-in:1/16") == "~1' 1/2\"",
		[Units.format_measurement(10.0, "in-frac:1/16"), Units.format_measurement(317.51, "ft-in:1/16")])

	_freecad_agreement()
	_measure_box_units_lifecycle()
	_hyphen_style_checks()
	_vector_input_checks()
	for n in made: if is_instance_valid(n): n.free()
	print("UNITS TESTS: %d passed, %d failed" % [passed, failed])
	quit(1 if failed else 0)


func _vector_input_checks() -> void:
	var MoveTool = load("res://tools/move_tool.gd")
	check("split_vector reads bracketed and bare 3-vectors with whitespace",
		Array(Units.split_vector("[10, 20, -30]")) == ["10", "20", "-30"]
		and Array(Units.split_vector(" 4\" , 2\", 0 ")) == ["4\"", "2\"", "0"])
	check("split_vector rejects pairs, 4-tuples, and empty entries",
		Units.split_vector("10, 20").is_empty() and Units.split_vector("[1, 2, 3, 4]").is_empty()
		and Units.split_vector("[1, , 3]").is_empty())
	var r := MeasureBox.read("[100, 50, 0]", [{"kind": "length", "vector": true}])
	check("MeasureBox.read uses split_vector for vector forms",
		r.as == "lengths" and r.vector and Array(r.texts) == ["100", "50", "0"], r)
	check("MoveTool._parse_vector_mm parses numeric vectors and rejects non-numeric ones",
		MoveTool._parse_vector_mm("[10.5, -20, 0]") == Vector3(10.5, -20, 0)
		and MoveTool._parse_vector_mm("1, 2, 3") == Vector3(1, 2, 3)
		and MoveTool._parse_vector_mm("[1, two, 3]") == null
		and MoveTool._parse_vector_mm("1, 2") == null)


## evaluate_length must give FreeCAD's answer whenever it answers (tests/length_cases.json, made by FreeCAD with
## tools/length_cases.py), and answer what people type, so typed values don't wait for the worker.
func _freecad_agreement() -> void:
	var path := ProjectSettings.globalize_path("res://").path_join("../tests/length_cases.json")
	var table = JSON.parse_string(FileAccess.get_file_as_string(path))
	check("FreeCAD's length table loads", typeof(table) == TYPE_DICTIONARY and table.cases.size() > 1000)
	if typeof(table) != TYPE_DICTIONARY: return
	var answered := 0
	var inch_cases := 0
	var wrong: Array = []
	for c in table.cases:
		var du: String = String(c.get("default_unit", "mm"))
		if du == "in": inch_cases += 1
		Units.hyphen_rule = "join" if c.get("dashed_fractions", false) else "subtract"
		Units.spaced_rule = "join" if c.get("spaced_dashes", false) else "subtract"
		var here := Units.evaluate_length(c.text, du)
		if not here.ok:
			if c.has("dashed_fractions") and c.mm != null:
				wrong.append([c.text, du, Units.hyphen_rule, Units.spaced_rule, "declined", c.mm])
			continue
		answered += 1
		var want = c.mm
		if want == null or absf(here.mm - float(want)) > 1e-9 * maxf(1.0, absf(float(want))):
			wrong.append([c.text, du, Units.hyphen_rule, Units.spaced_rule, here.mm, want])
	Units.hyphen_rule = "first"
	Units.spaced_rule = "subtract"
	check("length table includes bare-number-in-inches cases (P21)", inch_cases >= 5, inch_cases)
	check("local answers agree with FreeCAD on all %d it gave (of %d cases)" % [answered, table.cases.size()], wrong.is_empty(), wrong.slice(0, 5))
	for w in wrong.slice(0, 10): print("  DISAGREES ", w)
	var lengths := 0
	for c in table.cases: if c.mm != null: lengths += 1
	print("  local evaluator answered %d of FreeCAD's %d lengths at once" % [answered, lengths])
	check("it answers at least 95% of FreeCAD's lengths at once", answered >= 0.95 * lengths)
	check("bare number in inches evaluates at once (I59)", is_equal_approx(Units.evaluate_length("12", "in").mm, 304.8)
		and is_equal_approx(Units.evaluate_length("3/4", "in").mm, 19.05)
		and is_equal_approx(Units.evaluate_length("19mm", "in").mm, 19.0))
	check("pair in inches evaluates bare numbers as inches (I59)",
		Units.evaluate_pair("12, 6", "in").ok and is_equal_approx(Units.evaluate_pair("12, 6", "in").a_mm, 304.8)
		and is_equal_approx(Units.evaluate_pair("12, 6", "in").b_mm, 152.4))
	check("a bare number after inches is left to the worker, which refuses it", not Units.evaluate_length("1in 6", "ft").ok
		and not Units.evaluate_length("1' 6\" 2", "ft").ok and not Units.evaluate_length("(3 * 1 in) 2").ok)
	check("brackets deeper than FreeCAD reads are left to the worker", not Units.evaluate_length("(".repeat(200) + "1" + ")".repeat(200)).ok
		and not Units.evaluate_length("-".repeat(199) + "1 mm").ok)
	check("what FreeCAD reads wrongly or refuses is left to the worker", not Units.evaluate_length("1e10 mm").ok
		and not Units.evaluate_length("2^abs(-2) mm").ok and not Units.evaluate_length("2^(1+abs(1)) mm").ok
		and not Units.evaluate_length("+".repeat(198) + "1").ok and not Units.evaluate_length("1' 6\" (2)").ok)
	check("pair: 5in + 23mm, 3/4\"", Units.evaluate_pair("5in + 23mm, 3/4\"").ok and is_equal_approx(Units.evaluate_pair("5in + 23mm, 3/4\"").b_mm, 19.05))


## MeasureBox units sync: last-used settings, open races, link drop & reconnect, reload, and default_unit (H052 P42).
func _measure_box_units_lifecycle() -> void:
	var cfg := OS.get_temp_dir().path_join("napkin-units-test-%d.cfg" % OS.get_process_id())
	DirAccess.remove_absolute(cfg)
	var doc := Document.new(); made.append(doc)
	var client := FakeClient.new()
	doc.client = client; doc.model_path = "/tmp/u1.FCStd"
	var fm := FakeMain.new()
	fm.doc = doc; fm.client = client; fm.model_path = doc.model_path
	var ft := FakeTool.new()
	fm.tools = {"push": ft}
	var mb := MeasureBox.new(); made.append(mb)
	mb.m = fm
	mb.init_units(cfg, Units.DEFAULT_SPEC)
	mb.status = Status.new()
	var status_label := mb.status.create_label()
	made.append(status_label)
	check("fresh MeasureBox starts in fractional inches at 1/16\"", mb.units == "in-frac:1/16")

	# New model: open reply has no units -> keeps last-used/default without locking or sending set_units (I67).
	doc.on_opened({"ok": true, "rev": 0, "ops": []}, true)
	mb.on_opened({"ok": true, "rev": 0, "ops": []}, true)
	check("new model with no saved units stays unset and does not send set_units yet",
		client.by_cmd("set_units").is_empty() and not mb.units_dirty and not mb.units_explicit)
	check("fresh missing settings_path reports has_saved_default_units() == false (I70)",
		not mb.has_saved_default_units())

	# I70: bare length on fresh install (missing settings_path, no pref) prompts without committing or locking.
	mb.vcb = "10"
	mb.apply()
	check("fresh install bare length prompts without committing and leaves units unlocked (I70)",
		ft.last_typed == "" and not mb.units_explicit and client.by_cmd("set_units").is_empty()
		and status_label.text == MeasureBox.FIRST_UNIT_PROMPT, [ft.last_typed, mb.units_explicit, status_label.text])
	# Also for a FreeCAD-evaluated bare expression on a fresh install.
	mb.status.quiet("")
	mb.vcb = "sqrt(4) * foo"
	mb.apply()
	var fresh_bare_id: int = client.by_cmd("length").back()["request_id"]
	doc.requests.on_reply({"cmd": "length", "request_id": fresh_bare_id, "ok": true, "values": [254.0]})
	check("fresh install FreeCAD-evaluated bare length prompts without committing (I70)",
		ft.last_typed == "" and not mb.units_explicit and client.by_cmd("set_units").is_empty()
		and status_label.text == MeasureBox.FIRST_UNIT_PROMPT, [ft.last_typed, mb.units_explicit, status_label.text])

	# First valid typed length with an explicit unit right after commits, adopts, and populates settings.cfg (I67, I70).
	mb.vcb = "120mm"
	mb.apply()
	var su := client.by_cmd("set_units")
	check("first typed explicit unit adopts mm:0.1, locks units, and sends set_units",
		mb.units == "mm:0.1" and mb.units_explicit and mb.units_dirty and su.size() == 1
		and su.back()["units"] == "mm:0.1" and absf(float(ft.last_typed) - 120.0) < 1e-6 and mb.has_saved_default_units())
	doc.requests.on_reply({"ok": true, "cmd": "set_units", "model": fm.model_path, "units": "mm:0.1", "rev": 1, "seq": null, "request_id": su.back()["request_id"]})
	check("set_units reply clears dirty and advances pending_rev for save indicator / close",
		not mb.units_dirty and doc.pending_rev == 1 and doc.unsaved())
	doc.on_saved({"cmd": "saved", "model": fm.model_path, "rev": 1})
	# Subsequent explicit unit in another system converts without flipping units.
	mb.vcb = "4\""
	mb.apply()
	check("subsequent explicit unit converts without flipping locked units",
		mb.units == "mm:0.1" and absf(float(ft.last_typed) - 101.6) < 1e-6, [mb.units, ft.last_typed])

	# Link drops between menu choice and reply: UI updates at once, and reconnect resends set_units.
	var before_n := client.by_cmd("set_units").size()
	mb.set_units("ft-in:1/32", true)
	check("menu choice updates display immediately and sends set_units", mb.units == "ft-in:1/32" and mb.units_dirty
		and client.by_cmd("set_units").size() == before_n + 1 and fm.menus.updates > 0)
	# Simulate link drop before reply arrives: reconnect resends set_units.
	doc.on_link_up()
	mb.on_link_up()
	check("reconnect after lost set_units reply resends set_units", client.by_cmd("set_units").size() == before_n + 2
		and client.by_cmd("set_units").back()["units"] == "ft-in:1/32")
	var resent_id: int = client.by_cmd("set_units").back()["request_id"]
	doc.requests.on_reply({"ok": true, "cmd": "set_units", "model": fm.model_path, "units": "ft-in:1/32", "rev": 2, "seq": null, "request_id": resent_id})
	check("worker crash after set_units reply but before autosave lands still resends on reconnect",
		not mb.units_dirty and mb.units_pending_rev == 2 and doc.saved_rev == 1)
	var before_crash := client.by_cmd("set_units").size()
	doc.on_link_up(); mb.on_link_up()
	check("unsaved units resent after crash", client.by_cmd("set_units").size() == before_crash + 1)

	# New model starts in last units used (settings.cfg), and a user choice made before open reply isn't overwritten.
	doc.reset(); doc.opened = false; fm.model_path = "/tmp/u2.FCStd"; doc.model_path = fm.model_path
	mb.reset_for_model()
	check("new model loads last units used from settings.cfg", mb.units == "ft-in:1/32")
	mb.set_units("cm:0.1", true)      # user changes units while open is still in flight
	var sent_before_open := client.by_cmd("set_units").size()
	doc.on_opened({"ok": true, "rev": 3, "ops": [], "units": "mm:1"}, true)
	mb.on_opened({"ok": true, "rev": 3, "ops": [], "units": "mm:1"}, true)
	check("open reply does not overwrite a choice the user made meanwhile, and sends it once open",
		mb.units == "cm:0.1" and client.by_cmd("set_units").size() == sent_before_open + 1
		and client.by_cmd("set_units").back()["units"] == "cm:0.1")

	# Opening a model with saved units adopts them and locks units_explicit; unreadable/missing units stay unlocked (I62/I67).
	doc.reset(); doc.opened = false; fm.model_path = "/tmp/u3.FCStd"; doc.model_path = fm.model_path
	mb.reset_for_model()
	doc.on_opened({"ok": true, "rev": 1, "ops": [], "units": "in-dec:0.001"}, true)
	mb.on_opened({"ok": true, "rev": 1, "ops": [], "units": "in-dec:0.001"}, true)
	check("opening a model with saved units adopts them and locks units_explicit",
		mb.units == "in-dec:0.001" and mb.units_explicit and not mb.units_dirty)

	# Outside save reload adopts FreeCAD file's units.
	mb.on_reloaded({"ok": true, "cmd": "reload", "units": "mm:0.01"})
	check("reload adopts the units from FreeCAD's file", mb.units == "mm:0.01" and mb.units_explicit and not mb.units_dirty)

	# FreeCAD-evaluated (declined) length on unset model: rejected does NOT adopt; ok adopts (I67).
	doc.reset(); doc.opened = false; fm.model_path = "/tmp/u4.FCStd"; doc.model_path = fm.model_path
	mb.reset_for_model()
	doc.on_opened({"ok": true, "rev": 0, "ops": []}, true)
	mb.on_opened({"ok": true, "rev": 0, "ops": []}, true)
	var before_bad_units: String = mb.units
	mb.vcb = "abc mm"
	mb.apply()
	var bad_id: int = client.by_cmd("length").back()["request_id"]
	doc.requests.on_reply({"cmd": "length", "request_id": bad_id, "ok": false, "error": "bad"})
	check("rejected FreeCAD length with unit does not change or lock units",
		mb.units == before_bad_units and not mb.units_explicit)
	mb.vcb = "1ft^1"
	mb.apply()
	var ok_id: int = client.by_cmd("length").back()["request_id"]
	doc.requests.on_reply({"cmd": "length", "request_id": ok_id, "ok": true, "values": [304.8]})
	check("accepted FreeCAD length adopts ft-in:1/16 and locks units",
		mb.units == "ft-in:1/16" and mb.units_explicit and absf(float(ft.last_typed) - 304.8) < 1e-6)

	# First typed length is bare when settings.cfg is populated: commits immediately, keeps default units and locks (I70).
	doc.reset(); doc.opened = false; fm.model_path = "/tmp/u5.FCStd"; doc.model_path = fm.model_path
	mb.reset_for_model()
	doc.on_opened({"ok": true, "rev": 0, "ops": []}, true)
	mb.on_opened({"ok": true, "rev": 0, "ops": []}, true)
	var before_bare_units: String = mb.units
	ft.last_typed = ""
	mb.vcb = "10"
	mb.apply()
	check("bare first typed length with saved settings.cfg commits immediately and locks default units (I70)",
		mb.has_saved_default_units() and mb.units == before_bare_units and mb.units_explicit and ft.last_typed != "")
	mb.vcb = "120mm"
	mb.apply()
	check("explicit unit after bare first typed length converts without flipping units",
		mb.units == before_bare_units and absf(float(ft.last_typed) - 120.0) < 1e-6, [mb.units, ft.last_typed])

	# has_saved_default_units() is true for test isolation (settings_path == "") and for valid pref_default_units.
	var mb_iso := MeasureBox.new(); made.append(mb_iso)
	mb_iso.init_units("", Units.TEST_SPEC)
	check("test-isolation empty settings_path reports has_saved_default_units() == true", mb_iso.has_saved_default_units())
	mb_iso.settings_path = cfg + ".missing"
	check("missing settings_path with no pref reports has_saved_default_units() == false", not mb_iso.has_saved_default_units())
	mb_iso.pref_default_units = "mm:0.1"
	check("valid pref_default_units reports has_saved_default_units() == true", mb_iso.has_saved_default_units())

	# Typed bare number uses model's default_unit, both locally and when sent to worker (I59).
	mb.set_units("in-frac:1/16", true)
	mb.vcb = "12"
	mb.apply()
	check("typed bare number in inches converts to 304.8 mm at once", absf(float(ft.last_typed) - 304.8) < 1e-6, ft.last_typed)
	mb.vcb = "50mm"
	mb.apply()
	check("explicit unit wins over model units (I59)", absf(float(ft.last_typed) - 50.0) < 1e-6, ft.last_typed)
	var lens_before := client.by_cmd("length").size()
	mb.vcb = "sqrt(4) * foo"     # declined locally -> goes to worker with default_unit = "in"
	mb.apply()
	var lens := client.by_cmd("length")
	check("declined length request carries the model's default_unit and its hyphens subtracting",
		lens.size() == lens_before + 1 and lens.back()["default_unit"] == "in" and lens.back()["dashed_fractions"] == false, lens)
	# Stale length reply with an older request_id is dropped; only the matching request_id applies (H170).
	var stale_id: int = lens.back()["request_id"]
	Units.hyphen_rule = "join"
	Units.spaced_rule = "join"
	mb.vcb = "sqrt(9) * foo"
	mb.apply()
	var current_request: Dictionary = client.by_cmd("length").back()
	var current_id: int = current_request["request_id"]
	check("declined length request carries the live hyphen preferences (I143)",
		current_request["dashed_fractions"] == true and current_request["spaced_dashes"] == true, current_request)
	Units.hyphen_rule = "first"
	Units.spaced_rule = "subtract"
	ft.last_typed = ""
	doc.requests.on_reply({"cmd": "length", "request_id": stale_id, "ok": true, "values": [999.0]})
	check("stale length reply with older request_id is dropped",
		ft.last_typed == "" and not mb.length_pending.is_empty() and mb.m.doc.requests.asked.length.request_id == current_id,
		[ft.last_typed, mb.length_pending])
	doc.requests.on_reply({"cmd": "length", "request_id": current_id, "ok": true, "values": [76.2]})
	check("matching length request_id reply is applied",
		absf(float(ft.last_typed) - 76.2) < 1e-6 and mb.length_pending.is_empty(),
		[ft.last_typed, mb.length_pending])
	DirAccess.remove_absolute(cfg)


## I143: the first measure typed that shows a style sets what a hyphen before a fraction means in that model.
func _hyphen_style_checks() -> void:
	var cfg := OS.get_temp_dir().path_join("napkin-hyphens-test-%d.cfg" % OS.get_process_id())
	DirAccess.remove_absolute(cfg)
	var doc := Document.new(); made.append(doc)
	var client := FakeClient.new()
	doc.client = client; doc.model_path = "/tmp/h1.FCStd"
	var fm := FakeMain.new()
	fm.doc = doc; fm.client = client
	var ft := FakeTool.new()
	fm.tools = {"push": ft}
	var mb := MeasureBox.new(); made.append(mb)
	mb.m = fm
	mb.init_units(cfg, "in-frac:1/16")
	mb.status = Status.new()
	var line := mb.status.create_label()
	made.append(line)
	var open := func(resp := {}):        # a model opened: its file's units and hyphens, if it has them
		mb.reset_for_model()
		var r := {"ok": true, "rev": 0, "ops": [], "units": "in-frac:1/16"}
		r.merge(resp, true)
		doc.on_opened(r, true)
		mb.on_opened(r, true)
	var typed := func(text: String) -> float:   # inches the tool gets
		ft.last_typed = ""
		mb.vcb = text
		mb.apply()
		return float(ft.last_typed) / 25.4 if ft.last_typed != "" else NAN

	open.call()
	check("a new model's hyphens are undecided", not Units.hyphens_decided)
	var sent := client.by_cmd("set_units").size()
	check("24-1/2 typed first is 24 1/2 (I143)", is_equal_approx(typed.call("24-1/2"), 24.5))
	check("... and sets the model's hyphens to join, saved with its units",
		Units.hyphens_decided and Units.model_hyphens == "join" and client.by_cmd("set_units").size() > sent
		and client.by_cmd("set_units").back().get("hyphens") == "join", client.by_cmd("set_units").back())
	check("... and the status line says so", line.text == "24-1/2 read as 24 1/2: hyphens join a fraction in this model", line.text)
	check("then 5-3/4 is 5 3/4", is_equal_approx(typed.call("5-3/4\""), 5.75))
	check("and 24 - 1/2, spaced, still subtracts", is_equal_approx(typed.call("24 - 1/2"), 23.5))
	line.text = ""
	check("a later hyphen doesn't say it again", is_equal_approx(typed.call("2-1/4"), 2.25) and line.text == "", line.text)

	open.call()
	check("24 - 1/2 typed first subtracts and sets nothing", is_equal_approx(typed.call("24 - 1/2"), 23.5) and not Units.hyphens_decided)
	check("1 3/4 typed first sets the hyphens to subtract", is_equal_approx(typed.call("1 3/4"), 1.75)
		and Units.hyphens_decided and Units.model_hyphens == "subtract")
	check("... so 5-3/4 is 5 - 3/4", is_equal_approx(typed.call("5-3/4"), 4.25))

	open.call()
	check("a new model holds the last style used until a measure sets it", Units.model_hyphens == "subtract" and not Units.hyphens_decided)
	check("36 typed first sets nothing", is_equal_approx(typed.call("36"), 36.0) and not Units.hyphens_decided)
	check("then 1-3/4 joins and sets it", is_equal_approx(typed.call("1-3/4"), 1.75) and Units.model_hyphens == "join" and Units.hyphens_decided)

	open.call()
	check("a typed -1-3/4 is -(1 3/4)", is_equal_approx(typed.call("-1-3/4"), -1.75))
	open.call()
	fm.tool = "rect"; fm.tools["rect"] = ft
	ft.forms = [{"kind": "length", "pair": "must"}]          # Rectangle's width, height
	ft.last_typed = ""
	mb.vcb = "1 1/2, 2-3/4"
	mb.apply()
	var pair := Array(ft.last_typed.split(",")).map(func(t): return float(t) / 25.4)
	check("a pair is read one way, by the first style it shows: 1 1/2, 2-3/4 is 1 1/2 by 1 1/4",
		pair.size() == 2 and is_equal_approx(pair[0], 1.5) and is_equal_approx(pair[1], 1.25) and Units.model_hyphens == "subtract", pair)
	fm.tool = "push"
	ft.forms = [{"kind": "share"}, {"kind": "length"}]

	open.call({"hyphens": "join"})
	check("reopening a model whose hyphens join reads 5-3/4 as 5 3/4", Units.hyphens_decided and is_equal_approx(typed.call("5-3/4"), 5.75))
	open.call({"hyphens": "subtract"})
	check("reopening a model whose hyphens subtract: 1-3/4 typed is 1/4, and stays so",
		is_equal_approx(typed.call("1-3/4"), 0.25) and Units.model_hyphens == "subtract")
	open.call()
	typed.call("3-1/8")
	open.call()
	check("a new model after one that joined holds join, undecided", Units.model_hyphens == "join" and not Units.hyphens_decided)
	check("... so 1 1/2 typed first still sets subtract", is_equal_approx(typed.call("1 1/2"), 1.5) and Units.model_hyphens == "subtract")

	open.call({"hyphens": "join"})
	Units.spaced_rule = "join"
	check("spaced hyphens joining too: 24 - 1/2 is 24 1/2", is_equal_approx(typed.call("24 - 1/2"), 24.5))
	Units.spaced_rule = "subtract"
	open.call({"hyphens": "join"})
	Units.hyphen_rule = "subtract"
	check("always subtracts: 1-3/4 is 1/4 in a model whose hyphens join", is_equal_approx(typed.call("1-3/4"), 0.25)
		and Units.model_hyphens == "join")
	open.call()
	Units.hyphen_rule = "join"
	check("always joins: 1-3/4 is 1 3/4 and sets nothing", is_equal_approx(typed.call("1-3/4"), 1.75) and not Units.hyphens_decided)
	Units.hyphen_rule = "first"

	open.call()
	var asked := client.by_cmd("length").size()
	typed.call("1-3/4 * foo")
	var req: Dictionary = client.by_cmd("length").back() if client.by_cmd("length").size() > asked else {}
	check("a length FreeCAD works out carries the style the text shows", req.get("dashed_fractions") == true and not Units.hyphens_decided, req)
	doc.requests.on_reply({"cmd": "length", "request_id": req.get("request_id"), "ok": true, "values": [44.45]})
	check("... and its answer sets the model's hyphens", Units.hyphens_decided and Units.model_hyphens == "join")

	open.call()
	sent = client.by_cmd("set_units").size()
	mb.set_hyphens("join")
	check("the Units menu's switch sets the model's hyphens and saves them", Units.hyphens_decided and Units.model_hyphens == "join"
		and client.by_cmd("set_units").size() == sent + 1 and client.by_cmd("set_units").back().get("hyphens") == "join")
	check("... and the Properties panel's lengths read the same way", is_equal_approx(Units.evaluate_length("1-1/2\"").mm, 38.1))
	mb.reset_for_model()
	Units.model_hyphens = "subtract"
	DirAccess.remove_absolute(cfg)


func _grid_snap_checks() -> void:
	"""H439: grid snap uses the minor step the grid draws (once at least half faded in), else the major one."""
	var eighth := Units.grid_levels("in-frac:1/16", 0.1)          # 1/8" is 32 px apart: fully shown
	check("imperial close in: snap to eighths", is_equal_approx(eighth.snap_mm, 3.175) and eighth.minor_fade == 1.0, eighth)
	var inch := Units.grid_levels("in-frac:1/16", 1.0)             # 1" is 25 px apart
	check("imperial further out: snap to inches", is_equal_approx(inch.snap_mm, 25.4), inch)
	var metric := Units.grid_levels("mm:0.1", 0.5)                 # 10 mm is 20 px apart
	check("metric: snap to the minor step drawn", is_equal_approx(metric.snap_mm, metric.minor_mm) and metric.minor_mm == 10.0, metric)
	# Fading in: at 9 px apart the minor lines are barely there, so snap keeps the major step; at 18 px, the minor.
	var faint := Units.grid_levels("mm:0.1", 10.0 / 9.0)
	check("minor lines barely faded in: snap to the major step",
		faint.minor_mm == 10.0 and faint.minor_fade < Units.SNAP_FADE and faint.snap_mm == faint.major_mm, faint)
	var most := Units.grid_levels("mm:0.1", 10.0 / 18.0)
	check("minor lines mostly faded in: snap to the minor step",
		most.minor_mm == 10.0 and most.minor_fade >= Units.SNAP_FADE and most.snap_mm == 10.0, most)

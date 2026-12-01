extends SceneTree
## Every --<name>test flag tools/quicktest.sh and tools/fulltest.sh pass starts the suite of that name: main.gd's
## argument reader picks it, and tests.gd has a script for it. No window.
const Tests = preload("res://tests.gd")
var passed := 0
var failed := 0


func check(label: String, condition: bool, detail = "") -> void:
	if condition:
		passed += 1
		print("PASS ", label)
	else:
		failed += 1
		print("FAIL ", label, "  ", detail)


# the names written out as --<name>test, and fulltest.sh's RECORDED / TARGETED lists (passed as --$suite)
func script_flags() -> Array:
	var found := {}
	var literal := RegEx.create_from_string("--([a-z]+)test\\b")
	var listed := RegEx.create_from_string("(?m)^(?:RECORDED|TARGETED)=\"([^\"]*)\"")
	for file in ["quicktest.sh", "fulltest.sh"]:
		var text := FileAccess.get_file_as_string(ProjectSettings.globalize_path("res://").path_join("../tools").path_join(file))
		for hit in literal.search_all(text): found["--%stest" % hit.get_string(1)] = true
		for hit in listed.search_all(text):
			for word in hit.get_string(1).split(" ", false): found["--" + word] = true
	return found.keys()


func _init() -> void:
	var flags := script_flags()
	check("the scripts' flags were found (the quick suite, recorded and targeted ones)",
		["--quicktest", "--facetest", "--rejecttest"].all(func(f): return f in flags), flags)
	var main_script = load("res://main.gd")
	var wrong: Array = []
	for flag in flags:
		var m = main_script.new()
		m._read_args(PackedStringArray([flag]))
		var name: String = flag.trim_prefix("--").trim_suffix("test")
		if not (m.suite == name and m.test_mode and m.fx_test and ResourceLoader.exists(Tests.suite_path(name))):
			wrong.append([flag, m.suite, m.test_mode, m.fx_test])
		m.free()
	check("every --<name>test flag the scripts pass starts the suite of that name", wrong.is_empty(), wrong)
	print("SUITE FLAGS TESTS: %d passed, %d failed" % [passed, failed])
	quit(1 if failed else 0)

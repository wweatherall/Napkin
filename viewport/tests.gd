extends Node
## Test-mode entry point. Suites share one harness; `--<name>test` runs suite <name> (main.gd `suite`).
##
## Runtime-loads `viewport/tests/suites/` and `viewport/tests/quick/` (`QUICK_LANES` in `tests/quick_runner.gd`)
## using one shared `tests/harness.gd` Node per window.

const Main := preload("res://main.gd")
const Harness := preload("res://tests/harness.gd")
# the suites that run with 'New board' off, as the app starts
const NEW_BOARD_OFF := ["quick", "perf", "line", "gesture", "lifecycle"]
var m: Main
var harness: Harness


func run() -> void:
	harness = load("res://tests/harness.gd").new()
	harness.m = m
	harness.held = Harness.HeldAnswer.new(m.doc, m.client.dispatch_reply)
	m.files.model_resetting.connect(harness.held.let_go)
	add_child(harness)
	if not m.fx_test:
		await _suite("model")
		return
	harness._make_fake_cursor()
	if m.fast_test:                               # --fast (T48): the quick test's pacing for any suite
		harness.quick = true
		Engine.time_scale = 5.0
	if m.suite not in NEW_BOARD_OFF:
		m.new_board = true; m.ui.update_toggles()     # the scripted suites were recorded with 'New board' on (I04 then)
	if not ResourceLoader.exists(suite_path(m.suite)):
		push_error("no test suite called '%s' (%s)" % [m.suite, suite_path(m.suite)])
		get_tree().quit(1)
		return
	await _suite(m.suite)



static func suite_path(name: String) -> String:
	return "res://tests/quick_runner.gd" if name == "quick" else "res://tests/suites/%s.gd" % name


func _suite(name: String) -> void:
	var suite = load(suite_path(name)).new()
	suite.harness = harness
	await suite.run()

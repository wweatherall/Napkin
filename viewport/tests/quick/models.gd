extends RefCounted
## UI scenario; shared input, timing and assertions live in harness.gd.

const Main := preload("res://main.gd")
const Harness := preload("res://tests/harness.gd")
var harness: Harness
var m: Main:
	get: return harness.m


func run() -> void:
	# 9. Switching models (T8)
	await harness._fresh("models", harness._plank(1, Vector3.ZERO, Vector3(100, 100, 18))
		+ harness._plank(4, Vector3(300, 0, 0), Vector3(100, 100, 18)), true)
	var a: String = m.doc.model_path
	await harness._fresh("models_b", harness._plank(1, Vector3.ZERO, Vector3(150, 200, 40)), true)
	m.files.switch_model(a)
	while not m.doc.opened or m.prompts.leaving(): await harness._frames(1)
	await harness._wait_confirm()
	harness._ok("switching back reopens the other model's boards", harness._shown_ids() == [harness.id("b1"), harness.id("b4")] and m.doc.ops.size() == 4, [harness._shown_ids(), m.doc.ops.size()])
	harness._ok("the menus exist", m.menus.menus.keys() == ["File", "Edit", "Tools", "View", "Help"] or not NativeMenu.has_feature(NativeMenu.FEATURE_GLOBAL_MENU), m.menus.menus.keys())

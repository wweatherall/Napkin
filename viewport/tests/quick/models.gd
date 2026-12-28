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
	var camera := harness._save_camera()
	await harness._view(Vector3(-3000, -3000, 0), -38, -26, 0.3)       # looking away from where the boards are
	m.camera_rig.fit_on_open = true
	m.files.switch_model(a)
	await harness._wait_model(a)
	await harness._wait_confirm()
	m.camera_rig.fit_on_open = false
	harness._ok("switching back reopens the other model's boards", harness._shown_ids() == [harness.id("b1"), harness.id("b4")] and m.doc.ops.size() == 4, [harness._shown_ids(), m.doc.ops.size()])
	var view: Rect2 = m.ui.view_area()      # between the toolbar and the status bar (H880)
	var ends := [harness._screen_of(Vector3(0, 0, 0), Vector2.ZERO), harness._screen_of(Vector3(400, 100, 18), Vector2.ZERO)]
	harness._ok("a model opens fitted: both boards between the bars and spanning them (H787)",
		view.has_point(ends[0]) and view.has_point(ends[1]) and ends[0].distance_to(ends[1]) > view.size.y * 0.5, [ends, view])
	harness._restore_camera(camera)
	harness._ok("the menus exist", m.menus.menus.keys() == ["File", "Edit", "Tools", "View", "Help"] or not NativeMenu.has_feature(NativeMenu.FEATURE_GLOBAL_MENU), m.menus.menus.keys())

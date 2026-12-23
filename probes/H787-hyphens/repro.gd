extends SceneTree
## H787 repro (P115): in a fresh model with default preferences, type 1-3/4" first and see what the tool gets.
## Run: Godot --headless --path viewport --script res://../probes/H787-hyphens/repro.gd
const Units = preload("res://units.gd")
const FakeClient := preload("res://tests/fake_client.gd")
const WorkerData := preload("res://tests/worker_data.gd")
const MeasureBox = preload("res://measure_box.gd")
const Document = preload("res://document.gd")

class FakeTool:
	var state := {"active": true}
	var last_typed := ""
	func vcb_label() -> String: return "Distance"
	func vcb_value() -> String: return ""
	func typed(txt: String) -> void: last_typed = txt

class FakeMenus:
	func update_units_menu() -> void: pass

class FakeMain:
	var tool_ctx = null
	var doc
	var client
	var tool := "push"
	var tools := {}
	var menus := FakeMenus.new()

func _init() -> void:
	Units.set_facts(WorkerData.hello().get("facts"))
	var doc := Document.new()
	var client := FakeClient.new()
	doc.client = client; doc.model_path = "/tmp/h787.FCStd"
	var fm := FakeMain.new(); fm.doc = doc; fm.client = client
	var ft := FakeTool.new(); fm.tools = {"push": ft}
	var mb := MeasureBox.new(); mb.m = fm
	mb.init_units("", "in-frac:1/16")
	doc.on_opened({"ok": true, "rev": 0, "ops": []}, true)
	mb.on_opened({"ok": true, "rev": 0, "ops": []}, true)
	for t in ["1-3/4\"", "24-1/2"]:
		mb.vcb = t
		mb.apply()
		print("typed %s -> %s mm (%s in)" % [t, ft.last_typed, float(ft.last_typed) / 25.4])
	doc.free(); mb.free()
	quit()

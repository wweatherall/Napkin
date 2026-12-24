extends SceneTree
## H811: how long Properties takes to show a board, with the native section closed and open.
## Copy into viewport/, then: H811_SNAPSHOT=<snapshot.json> Godot --headless --path viewport --script res://panel_time.gd

const PropertyPanel := preload("res://property_panel.gd")


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	var snapshot: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(OS.get_environment("H811_SNAPSHOT")))
	var panel := PropertyPanel.new()
	root.add_child(panel)
	for open in [false, true, false, true]:
		panel.native_toggle.button_pressed = open
		var spent := 0
		for i in 20:
			panel.message("Reading properties…")
			await process_frame
			var from := Time.get_ticks_usec()
			panel.display(snapshot.duplicate(true))
			spent += Time.get_ticks_usec() - from
		print("H811 display, native section %s: %.1f ms, %d controls" % ["open" if open else "closed",
			spent / 20000.0, panel.find_children("*", "Control", true, false).size()])
	quit()

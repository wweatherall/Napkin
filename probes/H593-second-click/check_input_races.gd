extends SceneTree
## H593 deterministic Godot 4.6 input-race probe:
## 1. physics_frame -> parse_input_event (no flush) -> await process_frame drops/defers delivery.
## 2. use_accumulated_input=true merges stray OS motion into buffered synthetic motion, overwriting position.
## 3. Rapid injected left-clicks at the same pixel do NOT synthesize double_click=true.
## 4. use_accumulated_input=false + flush_buffered_events delivers every event synchronously without merging.


class Recv extends Node:
	var events := []
	func _input(e: InputEvent) -> void:
		if e is InputEventMouseMotion:
			events.append("M f=%d pos=%s" % [Engine.get_process_frames(), e.position])
		elif e is InputEventMouseButton:
			events.append("B f=%d p=%s dbl=%s pos=%s" % [Engine.get_process_frames(), e.pressed, e.double_click, e.position])


func _initialize() -> void:
	if DisplayServer.get_name() != "headless":
		DisplayServer.window_set_flag(DisplayServer.WINDOW_FLAG_NO_FOCUS, true)
	var r := Recv.new()
	root.add_child(r)
	_run(r)


func _run(r: Recv) -> void:
	await process_frame
	Engine.time_scale = 5.0

	# 1. physics_frame -> parse_input_event (no flush) -> await process_frame
	Input.use_accumulated_input = true
	await physics_frame
	r.events.clear()
	var b1 := InputEventMouseButton.new()
	b1.button_index = MOUSE_BUTTON_LEFT; b1.pressed = true; b1.position = Vector2(50, 50); b1.global_position = Vector2(50, 50)
	Input.parse_input_event(b1)
	await process_frame
	print("RACE1_PHYSICS_NO_FLUSH delivered=%d log=%s" % [r.events.size(), r.events])
	await process_frame
	print("RACE1_NEXT_FRAME delivered=%d log=%s" % [r.events.size(), r.events])

	# 2. Same from physics_frame WITH flush_buffered_events()
	await physics_frame
	r.events.clear()
	var b2 := InputEventMouseButton.new()
	b2.button_index = MOUSE_BUTTON_LEFT; b2.pressed = true; b2.position = Vector2(50, 50); b2.global_position = Vector2(50, 50)
	Input.parse_input_event(b2)
	Input.flush_buffered_events()
	await process_frame
	print("FIX1_PHYSICS_WITH_FLUSH delivered=%d log=%s" % [r.events.size(), r.events])

	# 3. Accumulated input merges synthetic motion with stray OS motion, overwriting position!
	await process_frame
	r.events.clear()
	var m_synth := InputEventMouseMotion.new(); m_synth.position = Vector2(300, 300); m_synth.global_position = Vector2(300, 300)
	var m_stray := InputEventMouseMotion.new(); m_stray.position = Vector2(10, 10); m_stray.global_position = Vector2(10, 10)
	Input.parse_input_event(m_synth)
	Input.parse_input_event(m_stray)
	Input.flush_buffered_events()
	print("RACE2_ACCUM_TRUE_STRAY delivered=%d log=%s" % [r.events.size(), r.events])

	# 4. Pre-flush + parse + post-flush keeps synthetic motion intact even with use_accumulated_input = true
	await process_frame
	r.events.clear()
	var m_stray_pre := InputEventMouseMotion.new(); m_stray_pre.position = Vector2(10, 10); m_stray_pre.global_position = Vector2(10, 10)
	var m_synth2 := InputEventMouseMotion.new(); m_synth2.position = Vector2(300, 300); m_synth2.global_position = Vector2(300, 300)
	var m_stray_post := InputEventMouseMotion.new(); m_stray_post.position = Vector2(20, 20); m_stray_post.global_position = Vector2(20, 20)
	Input.parse_input_event(m_stray_pre)
	Input.flush_buffered_events()
	Input.parse_input_event(m_synth2)
	Input.flush_buffered_events()
	Input.parse_input_event(m_stray_post)
	Input.flush_buffered_events()
	print("FIX2_PRE_POST_FLUSH delivered=%d log=%s" % [r.events.size(), r.events])

	# 5. Rapid two clicks at same pixel: no synthetic double_click=true
	r.events.clear()
	for _i in 2:
		for pr in [true, false]:
			var ev := InputEventMouseButton.new()
			ev.button_index = MOUSE_BUTTON_LEFT; ev.pressed = pr
			ev.position = Vector2(200, 200); ev.global_position = Vector2(200, 200)
			Input.parse_input_event(ev)
		Input.flush_buffered_events()
	print("CHECK3_RAPID_CLICKS_NO_DBL log=%s" % [r.events])

	Input.use_accumulated_input = true
	quit(0)

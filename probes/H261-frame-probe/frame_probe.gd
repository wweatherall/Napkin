extends Node

var stage := ""
var start_us := 0
var visual_ready := false
var drawn_us := 0
var drawn_epoch := 0.0
var prev := 0
var frames: Array[Dictionary] = []
var current := {}
var how := ""
var changed: Array = []

func _ready() -> void:
	get_tree().process_frame.connect(_frame)
	RenderingServer.frame_post_draw.connect(_draw)
	RenderingServer.frame_pre_draw.connect(func(): _pre = Time.get_ticks_usec())
	RenderingServer.frame_post_draw.connect(func(): add("draw", Time.get_ticks_usec() - _pre))
	get_tree().physics_frame.connect(func(): add("physics_ticks", 1))

var _pre := 0

func begin(label: String) -> void:
	stage = label
	start_us = Time.get_ticks_usec()
	visual_ready = false
	drawn_us = 0
	drawn_epoch = 0.0
	frames = []
	how = ""
	changed = []

func mark_input() -> void:
	start_us = Time.get_ticks_usec()

func add(key: String, value: int) -> void:
	if not stage.is_empty():
		current[key] = int(current.get(key, 0)) + value

func reply(resp: Dictionary, bytes: int) -> void:
	if stage.is_empty(): return
	if not current.has("cmds"): current.cmds = []
	var cmd: String = resp.get("cmd", "")
	current.cmds.append(cmd)
	add("bytes", bytes)
	if cmd == "sync": how = resp.get("result", {}).get("how", "")
	if cmd == "reload": changed = resp.get("changed", [])

func _frame() -> void:
	var now := Time.get_ticks_usec()
	if not stage.is_empty() and prev > 0:
		current["from"] = prev
		current["to"] = now
		current["frame"] = now - prev
		frames.append(current)
	prev = now
	current = {}

func _draw() -> void:
	if visual_ready and drawn_us == 0:
		drawn_us = Time.get_ticks_usec()
		drawn_epoch = Time.get_unix_time_from_system()

func finish(epoch := 0.0) -> void:
	var begin_us := start_us
	if epoch > 0.0: begin_us = drawn_us - int((drawn_epoch - epoch) * 1000000)
	var worst := {}
	var reply_worst := {}
	var stage_frames := []
	var input_frame := {}
	for frame in frames:
		if frame.to <= begin_us: continue
		stage_frames.append(frame.frame)
		if frame.has("undo_dispatch"): input_frame = frame
		if frame.frame > worst.get("frame", 0): worst = frame
		if frame.get("cmds", []).has("sync") or frame.get("cmds", []).has("reload"):
			if frame.frame > reply_worst.get("frame", 0): reply_worst = frame
	stage_frames.sort()
	print("FRAME RESULT " + JSON.stringify({
		"stage": stage, "input": input_frame, "visual_us": drawn_us - begin_us, "worst": worst, "reply": reply_worst,
		"median_frame": stage_frames[stage_frames.size() / 2], "frames": stage_frames.size(),
		"how": how, "changed": changed,
	}))
	stage = ""

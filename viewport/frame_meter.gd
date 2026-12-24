extends RefCounted
## How long the window's drawn frames take, and what made a slow one slow (H803).
##
## A frame runs from the first work of a main-loop iteration (an input event or `process_frame`) to `frame_post_draw`,
## which fires only when something was drawn, so an idle window records nothing and the low-processor sleep between
## iterations isn't counted. The last BUFFER frames are kept in fixed arrays; frames over SLOW_MS also keep the tool
## and the time each timed step took (`start` / `stop`). `attach` adds the status bar's figure ("60 fps · slowest
## 18 ms", or "idle"), off until `show_figure(true)`; it changes only when the text does, and the frame that change
## itself draws in a quiet window isn't counted, so the figure never keeps the window awake.
## Entry points: connect_tree, attach, show_figure, begin, start, stop, skip, snapshot.

const BUFFER := 8192          # 60 s at 120 frames a second, with room
const SLOW_KEPT := 128
const SLOW_MS := 100.0
const WINDOW_MS := 60000      # what a snapshot keeps
const FIGURE_MS := 1000       # the figure counts the last second
const FIGURE_EVERY := 0.5

var label: Label

var _tool_of: Callable
var _at := PackedInt64Array()        # usec at each frame's end
var _len := PackedInt32Array()       # usec each frame took
var _head := 0
var _count := 0
var _slow: Array = []
var _frame := -1                     # the main-loop iteration being timed
var _from := 0                       # its first work, usec; 0 = not timing
var _steps := {}                     # step -> usec this frame
var _open_steps := {}                # step -> usec it started
var _timer: Timer
var _own := false                    # the next frame may be the one the figure's own change draws
var _last_end := 0


func _init(tool_of := Callable()) -> void:
	_tool_of = tool_of
	_at.resize(BUFFER)
	_len.resize(BUFFER)


func connect_tree(tree: SceneTree) -> void:
	tree.process_frame.connect(begin)
	RenderingServer.frame_pre_draw.connect(start.bind("draw"))
	RenderingServer.frame_post_draw.connect(_drawn)


func begin() -> void:
	var f := Engine.get_process_frames()
	if f == _frame: return
	_frame = f
	_from = Time.get_ticks_usec()
	_steps.clear()
	_open_steps.clear()


func start(step: String) -> void:
	begin()
	if not _open_steps.has(step): _open_steps[step] = Time.get_ticks_usec()


func stop(step: String) -> void:
	if not _open_steps.has(step): return
	_steps[step] = _steps.get(step, 0) + Time.get_ticks_usec() - _open_steps[step]
	_open_steps.erase(step)


func skip() -> void:
	"""Leave this frame out: its time is the feedback box's own (the screenshot, writing the bundle)."""
	_from = 0


func _drawn() -> void:
	stop("draw")
	if _from == 0 or _frame != Engine.get_process_frames(): return
	var now := Time.get_ticks_usec()
	var took := now - _from
	_from = 0
	var own := _own
	_own = false
	if own and took < SLOW_MS * 1000.0 and now - _last_end > SLOW_MS * 1000.0: return
	_last_end = now
	record(now, took)


func record(end_usec: int, took_usec: int) -> void:
	_at[_head] = end_usec
	_len[_head] = took_usec
	_head = (_head + 1) % BUFFER
	_count = mini(_count + 1, BUFFER)
	if took_usec < SLOW_MS * 1000.0: return
	var doing := {}
	for step in _steps:
		if _steps[step] >= 1000: doing[step] = snappedf(_steps[step] / 1000.0, 0.1)
	_slow.append({"end_usec": end_usec, "ms": snappedf(took_usec / 1000.0, 0.1),
		"tool": str(_tool_of.call()) if _tool_of.is_valid() else "", "doing": doing})
	if _slow.size() > SLOW_KEPT: _slow.pop_front()


func snapshot(now_usec := Time.get_ticks_usec()) -> Dictionary:
	"""The last minute: `frames` as [ms before now (negative), length in ms], `slow` with each slow frame's tool and
	steps. A frame's time is when it began."""
	var frames: Array = []
	for i in _count:
		var k := (_head - _count + i + BUFFER) % BUFFER
		var t := (_at[k] - _len[k] - now_usec) / 1000
		if t >= -WINDOW_MS: frames.append([t, snappedf(_len[k] / 1000.0, 0.1)])
	var slow: Array = []
	for s in _slow:
		var t := int((int(s.end_usec) - float(s.ms) * 1000.0 - now_usec) / 1000)
		if t >= -WINDOW_MS:
			slow.append({"t_ms": t, "ms": s.ms, "tool": s.tool, "doing": s.doing})
	return {"frames": frames, "slow": slow}


# ---------------- the figure in the status bar ----------------
func attach(row: Control) -> void:
	label = Label.new()
	label.name = "FrameRate"
	label.theme_type_variation = "Quiet"
	label.visible = false
	row.add_child(label)
	_timer = Timer.new()
	_timer.wait_time = FIGURE_EVERY
	_timer.ignore_time_scale = true
	_timer.timeout.connect(update_figure)
	label.add_child(_timer)


func show_figure(on: bool) -> void:
	if label == null or label.visible == on: return
	label.visible = on
	if on:
		label.text = "idle"
		_timer.start()
	else:
		_timer.stop()


func update_figure() -> void:
	var text := figure(Time.get_ticks_usec())
	if text == label.text: return
	_own = true
	label.text = text


func figure(now_usec: int) -> String:
	var n := 0
	var slowest := 0
	for i in _count:
		var k := (_head - 1 - i + BUFFER) % BUFFER
		if now_usec - _at[k] > FIGURE_MS * 1000: break
		n += 1
		slowest = maxi(slowest, _len[k])
	if n == 0: return "idle"
	return "%d fps · slowest %d ms" % [n, roundi(slowest / 1000.0)]

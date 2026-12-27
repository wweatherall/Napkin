extends Node
## One harness per test window: shared viewport, pacing, assertions and quick-section timing.

const ModelFiles := preload("res://model_files.gd")
const Main := preload("res://main.gd")
const Inference := preload("res://inference.gd")
const HeldAnswer := preload("res://tests/held_answer.gd")

## Godot Key constants commonly sent through _key / _key_state / _key_shift / _key_cmd (H617).
## Note: Godot uses KEY_ENTER (there is no KEY_RETURN).
const KEYS := {
	"enter": KEY_ENTER,
	"kp_enter": KEY_KP_ENTER,
	"escape": KEY_ESCAPE,
	"tab": KEY_TAB,
	"space": KEY_SPACE,
	"backspace": KEY_BACKSPACE,
	"delete": KEY_DELETE,
	"left": KEY_LEFT,
	"right": KEY_RIGHT,
	"up": KEY_UP,
	"down": KEY_DOWN,
	"shift": KEY_SHIFT,
	"ctrl": KEY_CTRL,
	"alt": KEY_ALT,
	"meta": KEY_META,
	"a": KEY_A, "b": KEY_B, "c": KEY_C, "d": KEY_D, "f": KEY_F,
	"g": KEY_G, "h": KEY_H, "j": KEY_J, "l": KEY_L, "m": KEY_M,
	"n": KEY_N, "o": KEY_O, "p": KEY_P, "q": KEY_Q, "r": KEY_R,
	"s": KEY_S, "t": KEY_T, "u": KEY_U, "y": KEY_Y, "z": KEY_Z,
}

var m: Main
var quick := false
var _q := [0, 0]
var _q_sec_start := [0, 0]
var _q_section := ""
var _q_times := []
var _q_mark := 0
var _q_fresh_ms := 0
var _q_shot := ""                    # this section's latest screenshot, named by its failures (H769)
var _test_slack := 1.0
var _held_keys := {}
var _frame_delay_ms := 0
var _frame_delay_every := 1
var _frame_delay_tick := 0
var _pending_input := []
var _cursor_node: Node2D
var held: HeldAnswer                 # FreeCAD's answer, kept until a check has looked at the draft (H812)


func _process(_delta: float) -> void:
	if held != null: held.tick()
	if _frame_delay_ms > 0:
		_frame_delay_tick += 1
		if _frame_delay_tick % _frame_delay_every == 0:
			OS.delay_msec(_frame_delay_ms)


func _input(e: InputEvent) -> void:
	if _pending_input.is_empty(): return
	for i in _pending_input.size():
		if _event_matches(e, _pending_input[i]):
			_pending_input.remove_at(i)
			return


static func _event_matches(e: InputEvent, want: InputEvent) -> bool:
	if e.get_class() != want.get_class(): return false
	if e is InputEventGesture: return e.device == want.device
	if e is InputEventMouseMotion:
		return e.position.distance_to(want.position) <= 0.5
	if e is InputEventMouseButton:
		return e.button_index == want.button_index and e.pressed == want.pressed \
			and e.double_click == want.double_click and e.position.distance_to(want.position) <= 0.5
	if e is InputEventKey:
		return e.keycode == want.keycode and e.unicode == want.unicode and e.pressed == want.pressed \
			and e.shift_pressed == want.shift_pressed and e.meta_pressed == want.meta_pressed \
			and e.ctrl_pressed == want.ctrl_pressed and e.alt_pressed == want.alt_pressed
	return true


func _cursor() -> Node2D:
	return _cursor_node if _cursor_node != null else m.cursor2d


func _deliver(events: Array, cursor_pos = null, frames := 1) -> void:
	# Flush any pre-existing stray OS events before moving the test cursor, then dispatch synchronously
	# so stray pointer motion cannot accumulate with synthetic coordinates (H593).
	Input.flush_buffered_events()
	var cursor := _cursor()
	if cursor_pos is Vector2 and cursor != null:
		cursor.position = cursor_pos
	_pending_input.clear()
	for ev in events:
		if ev is InputEventGesture: ev.device = Main.TEST_GESTURE_DEVICE
		_pending_input.append(ev)
	for ev in events:
		Input.parse_input_event(ev)
	Input.flush_buffered_events()
	if not _pending_input.is_empty():
		await until(func(): return _pending_input.is_empty(), 2000)
		_pending_input.clear()
	if frames > 0:
		await _frames(frames)


class FakeStatus extends RefCounted:
	var said := []                      # working lines show as "… text", and a new one replaces the one before (H521)
	var fractions := []                 # each working call's bar: 0..1, or -1 for the sliding bar
	var _last_working := false
	func export_working(text: String, fraction := -1.0) -> void:
		if _last_working: said.pop_back()
		said.append("… " + text); fractions.append(fraction); _last_working = true
	func export_done(text: String, _again := false) -> void: _last_working = false; said.append(text)
	func export_failed(text: String, _again := false) -> void: _last_working = false; said.append(text)
	func export_over() -> void: _last_working = false


func _ready() -> void:
	var inherited := OS.get_environment("TEST_SLACK").to_float()
	_test_slack = inherited if inherited >= 1.0 and inherited <= 4.0 else _load_sample().y
	_frame_delay_ms = maxi(0, OS.get_environment("TEST_FRAME_DELAY_MS").to_int())
	_frame_delay_every = maxi(1, OS.get_environment("TEST_FRAME_DELAY_EVERY").to_int())
	if DisplayServer.get_name() != "headless":
		DisplayServer.window_set_flag(DisplayServer.WINDOW_FLAG_NO_FOCUS, true)


func _make_fake_cursor() -> void:
	var layer := CanvasLayer.new(); layer.layer = 10; add_child(layer)
	_cursor_node = Node2D.new(); layer.add_child(_cursor_node)
	m.cursor2d = _cursor_node
	var pts := PackedVector2Array([Vector2(0, 0), Vector2(0, 22), Vector2(6, 17), Vector2(10, 26), Vector2(14, 24), Vector2(10, 15), Vector2(17, 15)])
	var poly := Polygon2D.new(); poly.polygon = pts; poly.color = Color.WHITE; _cursor_node.add_child(poly)
	var line := Line2D.new(); line.points = pts; line.add_point(Vector2(0, 0)); line.width = 1.5
	line.default_color = Color.BLACK; _cursor_node.add_child(line)

func _drag_to(p_model: Vector3, frames: int) -> void:
	if quick: frames = 2                         # quick test: start and end are what the tools act on (T48)
	var cursor := _cursor()
	var cam: Camera3D = m.cam
	var a: Vector2 = cursor.position
	var b := cam.unproject_position(Main.m2g(p_model))
	for i in range(1, frames + 1):
		var s := a.lerp(b, ease(float(i) / frames, -2.0))
		var ev := InputEventMouseMotion.new(); ev.position = s; ev.global_position = s
		await _deliver([ev], s, 1)

func _press() -> void:
	var s: Vector2 = _cursor().position
	var events := []
	for pressed in [true, false]:
		var ev := InputEventMouseButton.new()
		ev.button_index = MOUSE_BUTTON_LEFT; ev.pressed = pressed
		ev.position = s; ev.global_position = s
		_hold_modifiers(ev)
		events.append(ev)
	# Both edges are one test click, delivered together with no frame gap between them (H593).
	await _deliver(events, null, 1)

## The modifiers a test is holding (_key_state) ride on its mouse events, as a real click's do.
func _hold_modifiers(ev: InputEventMouseButton) -> void:
	ev.shift_pressed = _held_keys.get(KEY_SHIFT, false)
	ev.alt_pressed = _held_keys.get(KEY_ALT, false)

## A click at a model point; `held` is [KEY_ALT] (Option) and/or [KEY_SHIFT], down for the click only.
func _click_at(p_model: Vector3, held: Array = []) -> void:
	await _drag_to(p_model, 6)
	for k in held: await _key_state(k, true)
	await _press()
	for k in held: await _key_state(k, false)

## Pick a tool by ID in its plain (first) variant: a tool keeps its last variant, and R can open the rotated one.
func _tool(tool_id: String) -> void:
	_plain_variant(tool_id)
	m.set_tool(tool_id)
	await _frames(1)

func _plain_variant(tool_id: String) -> void:
	var t = m.tools.get(tool_id)
	if t == null: return
	var variants: Array = t.get_script().get_script_constant_map().get("VARIANTS", [])
	if not variants.is_empty() and t.variant() != variants[0]["id"]:
		t.set_variant(variants[0]["id"])

func _double_click_at(p_model: Vector3) -> void:
	await _drag_to(p_model, 6)
	var s: Vector2 = _cursor().position
	var ev := InputEventMouseButton.new()
	ev.button_index = MOUSE_BUTTON_LEFT; ev.pressed = true; ev.double_click = true
	ev.position = s; ev.global_position = s
	var up := ev.duplicate(); up.pressed = false; up.double_click = false
	await _deliver([ev, up], null, 1)

func enter_level(path: Array) -> void:
	"""H707: enter nested levels (row > station > piece) by a double-click at each point in turn, as a user does.
	Select must be the tool. The caller checks where it ended up."""
	for p in path:
		await _double_click_at(p)

func offsets_of(pieces: Array, row: Array) -> Dictionary:
	"""H707: each piece's place on the board nearest it (by all three axes of its box corner), as a set: one entry
	means every piece sits alike."""
	var out := {}
	for p in pieces:
		var pb: Array = _bbox(p)
		var near := ""
		var best := INF
		for r in row:
			var rb: Array = _bbox(r)
			var d := Vector3(pb[0] - rb[0], pb[1] - rb[1], pb[2] - rb[2]).length()
			if d < best:
				best = d
				near = r
		var nb: Array = _bbox(near)
		out[str([snappedf(pb[0] - nb[0], 0.01), snappedf(pb[1] - nb[1], 0.01), snappedf(pb[2] - nb[2], 0.01)])] = true
	return out

## menus.gd's run drops a repeat of the same command within 150 ms (the menu and its key both fired). A person's
## two presses are never that close, but a --fast run's can be (T85): wait the filter out before each press.
func _menu_settle() -> void:
	while m.menus.menu_last.values().any(func(t): return Time.get_ticks_msec() - int(t) < 160):
		await get_tree().process_frame

func _menu(tag: String) -> void:
	await _menu_settle()
	m.menus.run(tag)

func _key_state(k: Key, down: bool) -> void:
	_held_keys[k] = down
	var ev := InputEventKey.new(); ev.keycode = k; ev.pressed = down
	await _frames(1)
	await _deliver([ev], null, 0)

func _key_cmd(k: Key) -> void:
	await _menu_settle()
	var ev := InputEventKey.new(); ev.keycode = k; ev.pressed = true; ev.meta_pressed = true
	var up := ev.duplicate(); up.pressed = false
	await _frames(1)
	await _deliver([ev, up], null, 0)

func _hold(frames: int) -> void:
	await _frames(frames)

func _wait_wave() -> void:
	if not await _wait_confirm(): return
	if not await _wait_until(func(): return m.pres.waves.op_waves.is_empty() and not m.doc.busy(),
			90000, "confirmation wave finishes"): return
	await _frames(2 if quick else 12)            # quick test: the checks read state, not pixels (T48)

func _view(target_m: Vector3, yaw_deg: float, pitch_deg: float, d: float) -> void:
	m.camera_rig.target = Main.m2g(target_m)
	m.camera_rig.yaw = deg_to_rad(yaw_deg)
	m.camera_rig.pitch = deg_to_rad(pitch_deg)
	m.camera_rig.dist = d
	m.camera_rig.update_camera()
	await _frames(3)

func _rect(start_m: Vector3, toward_m: Vector3, dims: String) -> void:
	if m.tool != "rect": await _key(KEY_R)
	else: m.set_tool("rect"); await _frames(1)
	await _drag_to(start_m, 10); await _press()
	await _drag_to(toward_m, 10)
	await _type(dims + "\n")

func _push(at_m: Vector3, toward_m: Vector3, dist_txt: String, flip_mode := false) -> void:
	"""Press Option once to flip the current pull mode (A61)."""
	await _key(KEY_P)
	await _drag_to(at_m, 10); await _press()
	await _drag_to(toward_m, 10)
	if flip_mode: await _key(KEY_ALT)
	await _type(dist_txt + "\n")

func _legacy_pulled_component(distance: float) -> void:
	# Replay the grouped pull stored by A53 models. The mirror tests exercise that component.
	m.doc.add_op("new_board", {"target": {"rect": m.doc.ops.back().id}, "distance": distance,
		"body": m.doc.next_id("b"), "group": m.doc.next_id("a"), "share_piece": true})
	await _wait_wave()

func _checkpoint(tag: String) -> void:
	await _wait_wave()
	_save_boards(tag)
	await _shot(tag)


func _save_boards(tag: String) -> void:
	var file := FileAccess.open(m.shots_dir.path_join(tag + "_bodies.json"), FileAccess.WRITE)
	if file != null: file.store_string(JSON.stringify(m.doc.confirmed_boards, " ", false, true))

func _orbit_by(dyaw_deg: float, steps: int) -> void:
	# real orbit input: right-button drag, so the tool sees exactly what a person's hand would send
	var s: Vector2 = _cursor().position
	var press := InputEventMouseButton.new(); press.button_index = MOUSE_BUTTON_RIGHT; press.pressed = true
	press.position = s; press.global_position = s
	await _deliver([press], null, 0)
	for i in steps:
		var ev := InputEventMouseMotion.new()
		ev.relative = Vector2(-dyaw_deg / steps / rad_to_deg(0.008), 0)
		ev.position = s; ev.global_position = s
		await _deliver([ev], null, 1)
	var rel := InputEventMouseButton.new(); rel.button_index = MOUSE_BUTTON_RIGHT; rel.pressed = false
	rel.position = s; rel.global_position = s
	await _deliver([rel], null, 2)

func _grab(p_model: Vector3) -> void:
	# Exercise the manual grab path, including when the fixture has a selection.
	m.set_tool("move")
	await _frames(1)
	await _drag_to(p_model, 10); await _press()

func _log_move(tag: String) -> void:
	print("INFER ", tag, " kind=", m.move_state.get("kind", ""), " vec=", m.move_state.get("vec", Vector3.ZERO), " mode=", m.move_state.get("lock_mode", ""))

func _say(txt: String) -> void:
	if m.caption == null:
		var layer := CanvasLayer.new(); layer.layer = 9; add_child(layer)
		m.caption = Label.new(); layer.add_child(m.caption)
		m.caption.position = Vector2(24, 92)
		m.caption.add_theme_font_size_override("font_size", 26)
		m.caption.add_theme_color_override("font_color", Color(0.12, 0.12, 0.12))
	m.caption.text = txt

func _shown_ids() -> Array:
	var ids := []
	for mi in m.bodies_root.find_children("*", "MeshInstance3D", true, false):
		if mi.has_meta("body_mesh"): ids.append(String(mi.name))
	ids.sort()
	var keys = m.pres.body_tris.keys()
	keys.sort()
	return ids if ids == keys else ["MISMATCH meshes %s vs picking data %s" % [ids, keys]]

func _gesture(ev: InputEvent) -> void:
	ev.position = Vector2(640, 420)
	await _deliver([ev], null, 2)

func _screen_of(p_model: Vector3, nudge := Vector2(3, 2)) -> Vector2:
	return m.cam.unproject_position(Main.m2g(p_model)) + nudge


func _screen_distance(a_m: Vector3, b_m: Vector3, cam: Camera3D = null) -> float:
	var c := cam if cam != null else m.cam
	return c.unproject_position(Main.m2g(a_m)).distance_to(c.unproject_position(Main.m2g(b_m)))


func _save_camera(rig = null) -> Dictionary:
	var r = rig if rig != null else m.camera_rig
	return {"target": r.target, "yaw": r.yaw, "pitch": r.pitch, "dist": r.dist}


func _restore_camera(saved: Dictionary, rig = null) -> void:
	var r = rig if rig != null else m.camera_rig
	r.target = saved["target"]
	r.yaw = saved["yaw"]
	r.pitch = saved["pitch"]
	r.dist = saved["dist"]
	r.update_camera()

func _button(pressed: bool) -> void:
	var s: Vector2 = _cursor().position
	var ev := InputEventMouseButton.new()
	ev.button_index = MOUSE_BUTTON_LEFT; ev.pressed = pressed
	ev.position = s; ev.global_position = s
	await _deliver([ev], null, 1)

func _last_rect() -> Array:
	var rs := m.doc.ops.filter(func(o): return o["type"] == "rect")
	return [rs.size(), rs.back()["size"] if not rs.is_empty() else null]

func _ok(name: String, cond: bool, detail = "", slack := 0.0) -> void:
	_q[0 if cond else 1] += 1
	if not cond:
		var load_now := _load_sample().x
		# The screenshot goes last: gate.sh reads the check's name up to the first [, < or {.
		print("QUICK FAIL [%s] %s  %s  [load_1m=%.2f test_slack=%.3f]%s" % [
			_q_section, name, str(detail), load_now, slack if slack > 0.0 else _test_slack,
			"  shot=" + _q_shot if _q_shot != "" else ""])
		var again := _run_again(get_stack())
		if again != "": print("run only this again: tools/quicktest.sh --section " + again)

func _run_again(stack: Array) -> String:
	"""The --section argument that runs only the failed check again: its function when that takes no arguments and
	starts its own model, else its whole section (H866)."""
	var section := ""
	for frame in stack:
		var path := str(frame["source"])
		if not path.begins_with("res://tests/quick/"): continue
		section = path.get_file().get_basename()
		var script: GDScript = load(path)
		var code := script.source_code.get_slice("\nfunc %s() " % frame["function"], 1).get_slice("\nfunc ", 0)
		if frame["function"] != "run" and "\nfunc %s() " % frame["function"] in script.source_code \
				and ("_fresh(" in code or "_start(" in code):
			return "%s:%s" % [section, frame["function"]]
	return section

func _load_sample() -> Vector2:
	var output := []
	var helper := ModelFiles._beside_project("tools/load_slack.py")
	if OS.execute("python3", PackedStringArray([helper]), output) == 0:
		var values := str(output[0]).strip_edges().split(" ")
		return Vector2(values[0].to_float(), values[1].to_float())
	return Vector2(0.0, 1.0)

## Wait for cond up to base_ms times the load slack; at expiry re-sample the load once and stretch if it rose.
## Quick checks wait through this so a busy machine gets the same allowance as _wait_until (2026-12-06).
func until(cond: Callable, base_ms := 10000) -> bool:
	var slack := _test_slack
	var checked := false
	var started := Time.get_ticks_msec()
	while not cond.call():
		if Time.get_ticks_msec() >= started + ceili(base_ms * slack):
			if checked: return false
			checked = true
			slack = maxf(slack, _load_sample().y)
			continue
		await get_tree().process_frame
	return true

func _wait_until(ready: Callable, base_ms: int, name: String, detail = "") -> bool:
	var slack := _test_slack
	var checked := false
	var started := Time.get_ticks_msec()
	var deadline := started + ceili(base_ms * slack)
	while not ready.call():
		if Time.get_ticks_msec() >= deadline:
			if checked:
				_ok(name, false, detail, slack)
				return false
			checked = true
			slack = maxf(slack, _load_sample().y)
			deadline = started + ceili(base_ms * slack)
			continue
		await get_tree().process_frame
	return true

func _wait_model(path := "") -> bool:
	return await _wait_until(
		func(): return m.doc.opened and not m.prompts.leaving() and (path == "" or m.doc.model_path == path),
		20000, "model opens", path if path != "" else m.doc.model_path)

func _bodies() -> Dictionary:
	var out := {}
	for b in m.doc.confirmed_boards:
		out[b["id"]] = b
	return out

func _bbox(bid: String) -> Array:
	var b: Dictionary = _bodies().get(bid, {})
	var out := []
	for v in b.get("world_bbox", []): out.append(snappedf(v, 0.01))
	return out

func _fresh(name: String, ops := [], own_file := false) -> void:
	"""A clean start for a section, optionally with some ops already in it. Sections share one model (T48): the
	window forgets the last section's state and syncs the new ops, and the worker takes the rest back with FreeCAD
	undo (or rebuilds). own_file = a model of its own (File > New), for checks about switching models."""
	_q_lap(name)
	var shared := m.doc.out_dir.path_join("quick_shared.FCStd")
	if own_file or m.doc.model_path != shared:
		m.files.switch_model(shared if not own_file else m.doc.out_dir.path_join("quick_%s.FCStd" % name), true)
		if not await _wait_model(): return
	else:
		m.files.reset_model_state()
	m.new_board = false; m.ui.update_toggles(); m.grid_snap = true
	m.rejections.reset()                 # op ids start over: a refusal or a confirmed id from an earlier section must not carry over
	m.doc.ops.append_array(ops)
	m.doc.restore_counters()
	m.doc.sync()
	await _wait_confirm()
	for tool_id in m.tools:     # H380: every tool's kept variant goes back to its first (default) entry
		_plain_variant(tool_id)
	m.menus.solid_last = "Union"; m.ui.sync_solid_face()     # the Solid button repeats the last cut: back to its default too (H767)
	m.set_tool("rect")
	_q_fresh_ms += Time.get_ticks_msec() - _q_mark

func _q_lap(name: String) -> void:
	"""Start timing a new section (the quick test prints where its time goes)."""
	var now := Time.get_ticks_msec()
	if _q_section != "":
		_q_times.append([_q_section, now - _q_mark])
		print("QUICK section %s: %d passed, %d failed (%.1f s)" % [
			_q_section, _q[0] - _q_sec_start[0], _q[1] - _q_sec_start[1], (now - _q_mark) / 1000.0])
	_q_sec_start = [_q[0], _q[1]]
	_q_section = name
	_q_shot = ""
	_q_mark = now

func _tilted_top(name: String) -> Dictionary:
	"""H473: a board turned 20 deg about a tilted axis (an axis that is no X, Y or Z), seen from above; returns its
	top face's centre, normal and in-face direction u (model axes), for a tool's tilted-face check."""
	var tilt := Vector3(0.3, 0.5, 0.81).normalized()
	var ops := _plank(1, Vector3.ZERO, Vector3(400, 100, 18))
	ops.append({"id": "tilt", "type": "rotate", "targets": ["b1"], "centre": [0, 0, 0],
		"axis": [tilt.x, tilt.y, tilt.z], "angle": 20.0})
	await _fresh(name, ops)
	await _view(Vector3(100, 50, 100), -30, -50, 1.0)
	var turn := Basis(tilt, deg_to_rad(20.0))
	var top_n: Vector3 = turn * Vector3(0, 0, 1)
	var tris: PackedVector3Array = m.tools["rotate"].ctx.model.triangles(id("b1"))
	var face := Vector3.ZERO
	var best := 0.0
	for i in range(0, tris.size(), 3):
		var nn := (tris[i + 1] - tris[i]).cross(tris[i + 2] - tris[i])
		if nn.normalized().dot(top_n) > 0.99 and nn.length() > best:
			best = nn.length()
			face = (tris[i] + tris[i + 1] + tris[i + 2]) / 3.0
	await _wait_wave()
	await _frames(2)
	await get_tree().physics_frame                  # picking by physics ray needs one (H344)
	return {"centre": face, "n": top_n, "u": turn * Vector3(1, 0, 0), "v": turn * Vector3(0, 1, 0)}

func _plank(i: int, origin: Vector3, size: Vector3) -> Array:
	return [{"id": "r%d" % i, "type": "rect", "plane": {"normal": [0, 0, 1], "origin": [origin.x, origin.y, origin.z]}, "size": [size.x, size.y]},
		{"id": "pp%d" % i, "type": "new_board", "target": {"rect": "r%d" % i}, "distance": size.z, "body": "b%d" % i}]


# The quick test's sections, in the order one session runs them; --quick-lane=N runs lane N only, in a window
# with its own worker, so tools/quicktest.sh runs the lanes side by side (T49). A section starts from _fresh, so
# any lane order works, except reject -> trackpad -> models -> worker, which carry on from each other.

func _wait_properties() -> void:
	var name := "properties reply arrives for the current state"
	if await _wait_until(m.properties.has_current_snapshot, 10000, name):
		_ok(name, true)

func _frames(n := 2) -> void:
	for i in n:
		if not (quick and m.suite == "quick"): await get_tree().physics_frame   # --fast keeps it: picking a fresh draft needs one
		await get_tree().process_frame

func _shot(name: String) -> void:
	await RenderingServer.frame_post_draw
	if m.shots_dir != "":
		_q_shot = m.shots_dir.path_join(name + ".png")
		get_viewport().get_texture().get_image().save_png(_q_shot)
		print("SHOT ", name, "  | ", m.ui_sync.text)

func _mouse_to(p_model: Vector3) -> Vector2:
	var cam: Camera3D = m.cam
	var s := cam.unproject_position(Main.m2g(p_model))
	var ev := InputEventMouseMotion.new()
	ev.position = s; ev.global_position = s
	await _deliver([ev], s, 1)
	return s

func _click(p_model: Vector3) -> void:
	var s: Vector2 = await _mouse_to(p_model)
	var events := []
	for pressed in [true, false]:
		var ev := InputEventMouseButton.new()
		ev.button_index = MOUSE_BUTTON_LEFT; ev.pressed = pressed
		ev.position = s; ev.global_position = s
		_hold_modifiers(ev)
		events.append(ev)
	await _deliver(events, null, 1)

## Measure between two model points with the active Guide tape and wait for the confirmation wave (H620).
## The Guide tape must already be active (for example after pressing T or clicking the Guide button).
func _tape(a_model: Vector3, b_model: Vector3) -> void:
	await _click_at(a_model)
	await _click_at(b_model)
	await _wait_wave()

func _type(txt: String) -> void:
	var events := []
	for ch in txt:
		var ev := InputEventKey.new()
		ev.pressed = true
		if ch == "\n": ev.keycode = KEY_ENTER
		else: ev.unicode = ch.unicode_at(0); ev.keycode = OS.find_keycode_from_string(ch.to_upper())
		var up := ev.duplicate(); up.pressed = false
		events.append(ev)
		events.append(up)
	await _frames(1)
	await _deliver(events, null, 0)

	var measure = m.measure
	await _wait_until(func(): return measure.length_pending.is_empty(), 10000, "typed length reply arrives from FreeCAD", txt)

## Types into a panel field as William does (H448): focus it, select what's there, real key events, then finish:
## "enter" applies, "esc" puts the last applied value back, "click" clicks the view at `away` (leaving the field
## applies a changed value, H442), "" leaves the field focused. Empty text types nothing (in and out unchanged).
func _type_in_field(field: LineEdit, text: String, finish := "enter", away := Vector3(400, 400, 0)) -> void:
	field.grab_focus()
	field.select_all()
	await _frames(1)
	if text != "": await _type(text)
	match finish:
		"enter": await _key(KEY_ENTER)
		"esc": await _key(KEY_ESCAPE)
		"click": await _click_at(away)
		"": pass
		_: push_error("_type_in_field: finish must be enter, esc, click or empty (got %s)" % finish)

## Types into a Properties cell using unicode-only key events so letter shortcuts (such as T for the Guide tape)
## cannot fire while entering a formula or reference name (H626).
func _type_in_cell(cell: LineEdit, text: String, finish := "enter", away := Vector3(400, 400, 0)) -> void:
	cell.grab_focus()
	cell.select_all()
	await _frames(1)
	if text != "":
		var events := []
		for ch in text:
			var ev := InputEventKey.new()
			ev.pressed = true
			if ch == "\n":
				ev.keycode = KEY_ENTER
			else:
				ev.unicode = ch.unicode_at(0)
				ev.keycode = KEY_NONE
			var up := ev.duplicate(); up.pressed = false
			events.append(ev)
			events.append(up)
		await _frames(1)
		await _deliver(events, null, 0)
	match finish:
		"enter": await _key(KEY_ENTER)
		"esc": await _key(KEY_ESCAPE)
		"click": await _click_at(away)
		"": pass
		_: push_error("_type_in_cell: finish must be enter, esc, click or empty (got %s)" % finish)

## Exact grid point nearest p_model using `step` (or the active Inference.grid when step <= 0) (H621).
func grid_point(p_model: Vector3, step := 0.0) -> Vector3:
	var s := step if step > 0.0 else Inference.grid
	if s <= 0.0: return p_model
	return Vector3(snappedf(p_model.x, s), snappedf(p_model.y, s), snappedf(p_model.z, s))

## A point shifted off the nearest exact grid point by `offset` mm (H621).
func near_grid_point(p_model: Vector3, offset := Vector3(4, 3, 0), step := 0.0) -> Vector3:
	return grid_point(p_model, step) + offset

func _key_shift(k: Key) -> void:
	await _menu_settle()
	var ev := InputEventKey.new(); ev.keycode = k; ev.pressed = true; ev.shift_pressed = true
	var up := ev.duplicate(); up.pressed = false
	await _frames(1)
	await _deliver([ev, up], null, 0)

func _key_cmd_shift(k: Key) -> void:
	await _menu_settle()
	var ev := InputEventKey.new(); ev.keycode = k; ev.pressed = true; ev.meta_pressed = true; ev.shift_pressed = true
	var up := ev.duplicate(); up.pressed = false
	await _frames(1)
	await _deliver([ev, up], null, 0)

func _key(k: Key) -> void:
	await _menu_settle()
	var ev := InputEventKey.new(); ev.keycode = k; ev.pressed = true
	ev.shift_pressed = _held_keys.get(KEY_SHIFT, false) or Input.is_key_pressed(KEY_SHIFT)
	ev.meta_pressed = _held_keys.get(KEY_META, false) or Input.is_key_pressed(KEY_META)
	ev.ctrl_pressed = _held_keys.get(KEY_CTRL, false) or Input.is_key_pressed(KEY_CTRL)
	ev.alt_pressed = _held_keys.get(KEY_ALT, false) or Input.is_key_pressed(KEY_ALT)
	var up := ev.duplicate(); up.pressed = false
	await _frames(1)
	await _deliver([ev, up], null, 0)


func snapped_hit(screen: Vector2) -> Dictionary:
	return m.tool_ctx.pick.snap(m.tool_ctx.pick.hit(screen), screen)

## Run `commit` (a Callable that commits an op), wait for FreeCAD's answer, and return the op as it was sent (H499):
## a quick check that commits and leaves would let the answer arrive in the next section's model (H475, H473).
## Reading the sent op before the answer is the point, so this hands it back instead of making you read doc.ops.
func commit_and_wait(commit: Callable) -> Dictionary:
	var before: int = m.doc.ops.size()
	commit.call()
	var sent: Dictionary = m.doc.ops.back() if m.doc.ops.size() > before else {}
	await _frames(1)
	await _wait_confirm()
	return sent

func _wait_confirm() -> bool:
	if not await _wait_until(func(): return not m.doc.busy(), 90000, "worker confirms changes"):
		return false
	await _frames(3)
	return true


func id(alias: String) -> String:
	# Resolve current-path identities first: reopened reservations also include abandoned futures.
	var current := {}
	_collect_ids(m.doc.ops, current)
	if current.has(alias): return alias
	for identity in current:
		if String(identity).begins_with(alias + "_"): return identity
	for identity in m.doc.reserved_ids:
		if String(identity).begins_with(alias + "_"): return identity
	return alias


func _collect_ids(value, into: Dictionary) -> void:
	if value is String:
		into[value] = true
	elif value is Array:
		for item in value: _collect_ids(item, into)
	elif value is Dictionary:
		for key in value:
			_collect_ids(key, into)
			_collect_ids(value[key], into)

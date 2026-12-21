extends RefCounted
## H655: replay a feedback bundle's pointer, wheel and keys through the real window, and log what the snap did.
## Copy to viewport/tests/quick/h655_replay.gd, then (env vars, see README.md):
##   H655_OPS=<bundle> H655_CAM=<bundle> H655_EVENTS=<bundle> H655_FROM=-59829 H655_TO=-25004 H655_TOOL=guide \
##   python3 "$COMITATUS"/09_Tools/engine/job.py run -- tools/quicktest.sh --section h655_replay --shots=<dir>
## Prints `H655 ...` lines into vp1.log: one per pointer event (snap kind, marker distance from the pointer in px,
## grid step, tip), one per wheel event (the camera distance against the one recorded).
const Main := preload("res://main.gd")
const Harness := preload("res://tests/harness.gd")
const Geo := preload("res://tool_geometry.gd")
const Inference := preload("res://inference.gd")
var harness: Harness
var m: Main:
	get: return harness.m

const KEYS := {"Kp 0": "0", "Kp 1": "1", "Kp 2": "2", "Kp 3": "3", "Kp 4": "4", "Kp 5": "5", "Kp 6": "6", "Kp 7": "7",
	"Kp 8": "8", "Kp 9": "9", "Kp Period": ".", "Period": ".", "Comma": ",", "Apostrophe": "'"}


func _json(bundle: String, file: String) -> Variant:
	return JSON.parse_string(FileAccess.get_file_as_string(bundle.path_join(file)))


func run() -> void:
	var ops_b := OS.get_environment("H655_OPS")
	var cam_b := OS.get_environment("H655_CAM")
	var ev_b := OS.get_environment("H655_EVENTS")
	var from_ms := OS.get_environment("H655_FROM").to_int()
	var to_ms := OS.get_environment("H655_TO").to_int()
	var tool := OS.get_environment("H655_TOOL")
	var shots := OS.get_environment("H655_SHOTS") != ""
	var pan := OS.get_environment("H655_PAN") != ""
	var old_zoom := OS.get_environment("H655_OLD_ZOOM") != ""   # zoom as before H655, to test new snapping in his views      # middle drags were pans (Shift held): bundles before H655 don't say
	DisplayServer.window_set_size(Vector2i(1280, 800))
	await harness._frames(6)
	var d = _json(ops_b, "ops.json")
	await harness._fresh("h655", d["ops"])
	var st: Dictionary = _json(cam_b, "state.json")
	m.set_units(st.units)
	var ctx: String = str(st.get("context", ""))
	if ctx != "":
		if m.sel._paths_by_context.has(ctx):
			m.sel.context = ctx
			m.sel.set_selection([])
			m.sel.context_changed.emit()
			await harness._frames(2)
			print("H655 context restored: ", m.sel.context)
		else:
			print("H655 context not found in level paths: ", ctx)
	Inference.pin_grid(0.0)            # follow the grid shown, as the app does
	var c: Dictionary = st.camera
	await harness._view(Geo.g2m(Vector3(c.target[0], c.target[1], c.target[2])), c.yaw_deg, c.pitch_deg, c.dist)
	await harness._frames(4)
	print("H655 window ", m.get_viewport().get_visible_rect().size, " grid ", Inference.grid)
	if tool != "": m.set_tool(tool)
	var inp: Dictionary = _json(ev_b, "input.json")
	var evs := []
	for e in inp.mouse: evs.append(["m", e])
	for e in inp["keys"]: evs.append(["k", e])
	evs.sort_custom(func(a, b): return a[1].t_ms < b[1].t_ms)
	var middle := false
	var last_pos := Vector2.ZERO
	for pair in evs:
		var e: Dictionary = pair[1]
		var t: int = int(e.t_ms)
		if t < from_ms or t > to_ms: continue
		if pair[0] == "k":
			await _key(e)
			continue
		var pos := Vector2(e.pos[0], e.pos[1])
		match e.kind:
			"move":
				var ev := InputEventMouseMotion.new(); ev.position = pos; ev.global_position = pos
				ev.relative = pos - last_pos
				if middle: ev.button_mask = MOUSE_BUTTON_MASK_MIDDLE; ev.shift_pressed = pan
				last_pos = pos
				await harness._deliver([ev], pos, 1)
				_log(t, "move", pos)
			"wheel":
				var ev := InputEventMouseButton.new(); ev.position = pos; ev.global_position = pos; ev.pressed = true
				ev.button_index = {"wheel_up": MOUSE_BUTTON_WHEEL_UP, "wheel_down": MOUSE_BUTTON_WHEEL_DOWN,
					"wheel_left": MOUSE_BUTTON_WHEEL_LEFT, "wheel_right": MOUSE_BUTTON_WHEEL_RIGHT}[e.button]
				ev.factor = e.factor
				var up := ev.duplicate(); up.pressed = false
				if old_zoom and e.button in ["wheel_up", "wheel_down"]:
					_old_zoom(e.button == "wheel_up", float(e.factor), pos)    # the camera William's build had
					await harness._frames(1)
				else:
					await harness._deliver([ev, up], pos, 1)
				print("H655 %d wheel %s f=%.2f at %s dist %.4f (recorded %s)" % [t, e.button, e.factor, pos,
					m.camera_rig.dist, str(e.get("distance_after_m", "-"))])
			"press", "release":
				if pos.y < 48: continue        # the toolbar: the tool is set from H655_TOOL
				var ev := InputEventMouseButton.new(); ev.position = pos; ev.global_position = pos
				ev.pressed = e.kind == "press"
				ev.button_index = {"left": MOUSE_BUTTON_LEFT, "middle": MOUSE_BUTTON_MIDDLE, "right": MOUSE_BUTTON_RIGHT}.get(e.button, MOUSE_BUTTON_LEFT)
				if ev.button_index == MOUSE_BUTTON_MIDDLE: middle = ev.pressed; ev.shift_pressed = pan
				last_pos = pos
				await harness._deliver([ev], pos, 2)
				_log(t, e.kind + " " + e.button, pos)
				if shots and e.kind == "release": await harness._shot("h655_%d" % -t)
	await harness._frames(4)
	var cr = m.camera_rig
	print("H655 end camera target ", cr.target, " yaw ", rad_to_deg(cr.yaw), " pitch ", rad_to_deg(cr.pitch), " dist ", cr.dist)
	var fin: Dictionary = _json(ev_b, "state.json").camera
	print("H655 recorded final  target ", fin.target, " yaw ", fin.yaw_deg, " pitch ", fin.pitch_deg, " dist ", fin.dist)
	for op in m.doc.ops.slice(d["ops"].size()):
		print("H655 new op ", JSON.stringify(op))
	await harness._shot("h655_end")


func _old_zoom(up: bool, factor: float, at: Vector2) -> void:
	"""camera_rig.gd's _zoom before H655 (the zoom William's build 048788ff had)."""
	var rig = m.camera_rig
	var step := pow(rig.zoom_step, clampf(factor if factor > 0.0 else 1.0, 0.0, 3.0))
	var f: float = step if up else 1.0 / step
	var p: Dictionary = m.pick(at)
	if p.get("hit", false) and f < 1.0:
		rig.target = rig.target.lerp(Geo.m2g(p["point"]), 1.0 - pow(0.88, log(f) / log(rig.zoom_step)))
	rig.dist = clampf(rig.dist * f, 0.05, 50.0)
	rig.update_camera()


func _key(e: Dictionary) -> void:
	var name: String = e.key
	var ev := InputEventKey.new(); ev.pressed = true
	if KEYS.has(name):
		ev.unicode = KEYS[name].unicode_at(0); ev.keycode = OS.find_keycode_from_string(KEYS[name])
	elif name in ["Kp Enter", "Enter"]: ev.keycode = KEY_ENTER
	elif name in ["Up", "Down", "Left", "Right", "Escape", "H"]: ev.keycode = OS.find_keycode_from_string(name)
	else: return                          # Shift, Command, the feedback key
	var up := ev.duplicate(); up.pressed = false
	await harness._deliver([ev, up], null, 3)
	print("H655 %d key %s -> vcb '%s' ops %d" % [int(e.t_ms), name, m.measure.vcb, m.doc.ops.size()])


func _log(t: int, kind: String, pos: Vector2) -> void:
	var line := "H655 %d %s %s tool=%s" % [t, kind, pos, m.tool]
	if m.marker.visible:
		var sp := m.cam.unproject_position(m.marker.position)
		line += " snap='%s' at %s (%.0f px) model %s" % [m.pres.marker_snap, sp.round(), sp.distance_to(pos), Geo.g2m(m.marker.position).snappedf(0.1)]
	else:
		line += " no marker"
	var hit: Dictionary = m.pick(pos)
	var depth_str := "no hit"
	if hit.get("hit", false) and hit.has("point") and m.cam != null:
		var depth_mm := (Geo.m2g(hit["point"]) - m.cam.global_position).dot(-m.cam.global_transform.basis.z) * 1000.0
		depth_str = "depth %.1f mm" % depth_mm
	var face_step := "none"
	var g = m.pres.grid
	if g != null and g.surface_shown() and g._surface_mat != null:
		face_step = "%.3f" % float(g._surface_mat.get_shader_parameter("step_mm"))
	line += " grid %.1f face_grid %s %s" % [Inference.grid, face_step, depth_str]
	if m.ui_tip != null and m.ui_tip.visible: line += " tip '%s'" % m.ui_tip.text.replace("\n", " / ")
	print(line)

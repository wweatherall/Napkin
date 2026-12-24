extends RefCounted
## T578: the light on highlights. A hover spreads from the pointer, a selection from the click, a pull's colour rises;
## the meshes and outlines are whole at once, nothing restarts under a moving pointer, and settled means idle.
const Main := preload("res://main.gd")
const Harness := preload("res://tests/harness.gd")
const Light := preload("res://light.gd")
var harness: Harness
var m: Main:
	get: return harness.m
var light: Light:
	get: return m.pres.light


func run() -> void:
	var ops := []
	for i in 4: ops.append_array(harness._plank(i + 1, Vector3(i * 120.0, 0, 0), Vector3(100, 300, 20)))
	await harness._fresh("light", ops)
	await harness._wait_wave()
	await harness._view(Vector3(230, 150, 0), 0, -80, 0.9)
	await harness.get_tree().physics_frame
	var speed := Engine.time_scale
	Engine.time_scale = 0.0                 # the checks step the light themselves, once this frame's time is spent
	await harness._frames(2)
	await _hover()
	await _select()
	await _pull()
	await _instant()
	await _idle()
	Engine.time_scale = speed


func _top(i: int, y := 60.0) -> Vector3:
	return Vector3((i - 1) * 120.0 + 50.0, y, 20)


func _progress(mat: ShaderMaterial) -> float:
	return mat.get_shader_parameter("progress")


func _settle() -> void:
	for i in 12: light.step(0.03)


func _pixel(p: Vector3) -> Color:
	await harness._frames(2)
	await RenderingServer.frame_post_draw
	var img := m.get_viewport().get_texture().get_image()
	return img.get_pixelv(Vector2i(harness._screen_of(p, Vector2.ZERO) * m.get_viewport().get_final_transform().get_scale()))


func _hover() -> void:
	m.set_tool("select")
	await harness._mouse_to(_top(1))
	var origin: Vector3 = m.mat_hover.get_shader_parameter("origin")
	harness._ok("a hovered board's highlight is whole at once and its light starts at the pointer", m.overlay.mesh != null
		and is_equal_approx(m.overlay.mesh.get_aabb().size.z, 0.3) and _progress(m.mat_hover) < 0.1
		and origin.distance_to(Main.m2g(_top(1))) < 0.001, [origin, _progress(m.mat_hover)])
	light.step(0.03); light.step(0.03)
	var part := _progress(m.mat_hover)
	await harness._mouse_to(_top(1, 200))
	harness._ok("moving over the same board doesn't start its light again", part > 0.3 and part < 1.0
		and _progress(m.mat_hover) == part and light._fading.is_empty(), [part, _progress(m.mat_hover)])
	await harness._mouse_to(_top(2))
	var started := _progress(m.mat_hover)
	light.step(0.02)
	await harness._mouse_to(_top(1, 200))
	harness._ok("going back to a board still fading takes its light up where it was", started < 0.1
		and _progress(m.mat_hover) == part and light._fading.size() == 1, [started, part, light._fading.size()])
	for i in [2, 3, 4, 3, 2, 1]:
		await harness._mouse_to(_top(i))
		light.step(0.01)
	harness._ok("a pointer sweeping over boards leaves at most three fading", light._fading.size() <= Light.FADING, light._fading.size())
	_settle()
	harness._ok("the light settles: all lit, nothing left fading", _progress(m.mat_hover) == 1.0
		and m.mat_hover.get_shader_parameter("strength") == 1.0 and light._fading.is_empty(), light._fading.size())


func _select() -> void:
	var bare := await _pixel(_top(4, 250))
	await harness._mouse_to(_top(1))
	_settle()
	var hovered := await _pixel(_top(1, 250))
	await harness._press()
	harness._ok("a click deepens its board from where it was clicked, and the hover gives way", _progress(m.mat_selected) < 0.1
		and m.mat_selected.get_shader_parameter("origin").distance_to(Main.m2g(_top(1))) < 0.001 and m.overlay.mesh == null
		and m.pres.selection_view._sel_overlay.mesh != null, _progress(m.mat_selected))
	light.step(0.03)
	var part := _progress(m.mat_selected)
	m.pres.show_selection()
	harness._ok("drawing the selection again doesn't start its light again", part > 0.1 and _progress(m.mat_selected) == part, part)
	_settle()
	var selected := await _pixel(_top(1, 250))
	var step1: float = bare.r - hovered.r
	var step2: float = hovered.r - selected.r
	harness._ok("hovered and selected can be told apart in a still picture", step1 > 0.04 and step2 > 0.06, [bare, hovered, selected])
	await harness._key_state(KEY_SHIFT, true)
	await harness._mouse_to(_top(2))
	await harness._press()
	await harness._key_state(KEY_SHIFT, false)
	var cols: PackedColorArray = m.pres.selection_view._sel_overlay.mesh.surface_get_arrays(0)[Mesh.ARRAY_COLOR]
	harness._ok("adding a board spreads over it alone: the first stays lit", m.sel.selection.size() == 2
		and _progress(m.mat_selected) < 0.1 and cols.count(Color.BLACK) * 2 == cols.size(), [m.sel.selection, cols.size()])
	m.sel.set_selection([harness.id("b4")], false)
	harness._ok("a selection made away from the pointer is lit at once", _progress(m.mat_selected) == 1.0, _progress(m.mat_selected))
	m.sel.set_selection([], false)


func _pull() -> void:
	m.set_tool("push")
	await harness._view(Vector3(230, 250, 0), 0, -40, 1.1)      # beyond the boards' far ends lies only ground: no corner to snap to
	await harness.get_tree().physics_frame
	var at := _top(2, 280)
	for way in [["a pull", 1.0, m.mat_pull], ["a cut", -1.0, m.mat_pull_cut]]:
		await harness._mouse_to(at)
		_settle()
		await harness._press()
		var tool = m.tools["push"]
		var mat: ShaderMaterial = way[2]
		await harness._mouse_to(at + Vector3(0, 0, 60.0 * way[1]))
		var d: float = tool.state.get("dist", 0.0)
		var drawn: AABB = m.overlay_lines.mesh.get_aabb() if m.overlay_lines.mesh != null else AABB()
		harness._ok("%s's outline is at the pointer in its first frame; only its colour is still to rise" % way[0], d * way[1] > 1.0
			and absf(drawn.size.y * 1000.0 - absf(d)) < 0.1 and m.overlay.mesh.surface_get_material(0) == mat
			and _progress(mat) < 0.1, [d, drawn, _progress(mat)])
		light.step(0.03); light.step(0.03)
		var part := _progress(mat)
		await harness._mouse_to(at + Vector3(0, 0, 90.0 * way[1]))
		harness._ok("the colour of %s goes on rising as it is dragged" % way[0], part > 0.3 and _progress(mat) == part, [part, _progress(mat)])
		await harness._key(KEY_ESCAPE)
	harness._ok("Esc leaves no pull behind", m.overlay.mesh == null and m.overlay_lines.mesh == null, m.tools["push"].state)


func _instant() -> void:
	m.live_prefs._apply_preferences({"view": {"highlights": "instant"}})
	m.set_tool("select")
	_settle()
	await harness._mouse_to(_top(3))
	var hover_done: bool = _progress(m.mat_hover) == 1.0 and m.mat_hover.get_shader_parameter("strength") == 1.0
	await harness._press()
	harness._ok("Highlights: Instant shows the same colours at once", hover_done and _progress(m.mat_selected) == 1.0
		and light._fading.is_empty(), [hover_done, _progress(m.mat_selected)])
	m.live_prefs._apply_preferences({"view": {}})
	m.sel.set_selection([], false)


func _idle() -> void:
	"""The app draws only when something changes: a settled highlight must change nothing."""
	await harness._mouse_to(_top(1))
	var drawn := [0]
	var count := func(): drawn[0] += 1
	OS.low_processor_usage_mode = true
	RenderingServer.frame_post_draw.connect(count)
	light.step(0.03)
	await harness._frames(3)
	var moving: int = drawn[0]
	_settle()
	await harness._frames(5)
	var quietest := 20                       # a light still stepping draws in all 20; something else may draw now and then
	for stretch in 3:
		drawn[0] = 0
		for i in 20:
			light.step(0.03)
			await harness._frames(1)
		quietest = mini(quietest, drawn[0])
	RenderingServer.frame_post_draw.disconnect(count)
	OS.low_processor_usage_mode = false
	harness._ok("once the light has settled the window draws nothing", moving > 0 and quietest == 0, [moving, quietest])

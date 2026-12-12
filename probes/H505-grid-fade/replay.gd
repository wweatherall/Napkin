extends SceneTree
## Measure per-spacing opacity in the actual grid material, on both sides of H505.

const Presenter := preload("res://presenter.gd")
const CameraRig := preload("res://camera_rig.gd")


class ProbeWindow extends Node3D:
	var line_scale := 1.0
	var overlay_bias := 0.001
	var units := ""
	var marker: Node3D

	func current_units() -> String:
		return units

	func pick(_screen: Vector2) -> Dictionary:
		return {}   # a cursor hit changes the zoom target, while this measurement uses distance only


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	var args := OS.get_cmdline_user_args()
	if args.size() != 1:
		printerr("Pass the feedback bundle directory.")
		quit(1)
		return
	var state: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(args[0].path_join("state.json")))
	var input: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(args[0].path_join("input.json")))
	var view := SubViewport.new()
	view.size = Vector2i(int(state.window_size[0]), int(state.window_size[1]))
	root.add_child(view)
	var window := ProbeWindow.new()
	window.units = state.units
	view.add_child(window)
	var presenter := Presenter.new()
	presenter.m = window
	window.add_child(presenter)
	if "current_units" in presenter.grid:
		presenter.grid.current_units = window.current_units
	var rig := CameraRig.new(window)
	rig.grid_mat = presenter.grid.build_grid_and_axes(window)
	rig.grid = presenter.grid
	rig.camera = Camera3D.new()
	rig.camera.fov = 45.0
	window.add_child(rig.camera)
	rig.update_camera()

	var cutoff: int = input.opened_ms - 20000
	var event_count := 0
	var before := _alphas(rig.grid_mat)
	var peak := 0.0
	var min_dist := rig.dist
	for e in input.mouse:
		if e.kind != "wheel":
			continue
		var wheel := InputEventMouseButton.new()
		wheel.button_index = MOUSE_BUTTON_WHEEL_UP if e.button == "wheel_up" else MOUSE_BUTTON_WHEEL_DOWN
		wheel.factor = e.factor
		wheel.pressed = true
		wheel.position = Vector2(e.pos[0], e.pos[1])
		rig.handle_input(wheel)
		var after := _alphas(rig.grid_mat)
		if e.t_ms >= cutoff:
			peak = maxf(peak, _max_change(before, after))
			event_count += 1
			min_dist = minf(min_dist, rig.dist) if event_count > 1 else rig.dist
		before = after
	print("Replay: %d wheel events, minimum distance %.4f m, final distance %.4f m, max opacity change %.6f"
		% [event_count, min_dist, rig.dist, peak])

	for spec in ["mm:0.1", "in-frac:1/16"]:
		window.units = spec
		peak = 0.0
		for i in 1601:
			rig.dist = 0.08 * pow(50.0 / 0.08, i / 1600.0)
			rig.update_camera()
			var after := _alphas(rig.grid_mat)
			if i > 0:
				peak = maxf(peak, _max_change(before, after))
			before = after
		print("%s sweep: max opacity change %.6f" % [spec, peak])
	quit()


func _alphas(mat: ShaderMaterial) -> Dictionary:
	var spacing: Variant = mat.get_shader_parameter("grid_spacings_mm")
	var result := {}
	if spacing is PackedFloat32Array:
		var styles: PackedVector2Array = mat.get_shader_parameter("grid_styles")
		for i in spacing.size():
			result[spacing[i]] = styles[i].x
	else:
		var minor := float(mat.get_shader_parameter("minor_mm"))
		var major := float(mat.get_shader_parameter("major_mm"))
		var fade := float(mat.get_shader_parameter("minor_fade"))
		result[minor] = 0.45 * fade
		result[major] = lerpf(0.45, 0.95, fade)
	return result


func _max_change(before: Dictionary, after: Dictionary) -> float:
	var peak := 0.0
	for spacing in before:
		peak = maxf(peak, absf(before[spacing] - after.get(spacing, 0.0)))
	for spacing in after:
		peak = maxf(peak, absf(after[spacing] - before.get(spacing, 0.0)))
	return peak

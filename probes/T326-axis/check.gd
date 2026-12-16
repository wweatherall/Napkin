extends SceneTree
## Render the reported axis at three camera distances. Pass an output directory after --.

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
	var state = {"window_size":[1280,800], "units":"mm"}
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

	view.render_target_update_mode = SubViewport.UPDATE_ALWAYS
	rig.target = Vector3(0.1,0,-0.95)
	for d in [0.35,1.0,2.0]:
		rig.dist = d
		rig.pitch = deg_to_rad(-26 if d == 0.35 else -30)
		rig.update_camera()
		for frame in 5: await process_frame
		RenderingServer.force_draw(false)
		var img := view.get_texture().get_image()
		print("AXIS ",d, " behind ",rig.camera.is_position_behind(Vector3.ZERO)," center ",rig.camera.unproject_position(Vector3(0,0,-0.95)))
		img.save_png(OS.get_cmdline_user_args()[0]+"/axis-"+str(d)+".png")
	quit()

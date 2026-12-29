extends SceneTree
## Reuse a camera through the views up to runs_between in quick/fillet.gd.

func _initialize() -> void:
	compare.call_deferred()


func compare() -> void:
	root.size = Vector2i(1280, 800)
	var a := Camera3D.new()
	var b := Camera3D.new()
	var c := Camera3D.new()
	for cam in [a, b, c]:
		root.add_child(cam)
		cam.fov = 45
		cam.near = 0.005
	var point := Vector3(80, 380, 0) * 0.001
	for view in [
		[Vector3(0.25, 0.2, -0.15), -38, -26, 2.0],
		[Vector3(300, 0, -200) * 0.001, -20, -45, 1.65],
		[Vector3(300, 0, -200) * 0.001, -20, -45, 1.65],
		[Vector3(300, 150, -150) * 0.001, -30, -30, 1.65],
		[Vector3(50, 3, -50) * 0.001, -20, -45, 2.2],
		[Vector3(100, 0, -100) * 0.001, -20, -45, 0.6],
		[Vector3(40, 200, -10) * 0.001, -20, -45, 1.5],
		[Vector3(100, 0, -50) * 0.001, -20, -45, 0.9],
		[Vector3(40, 200, -10) * 0.001, -20, -45, 1.5],
	]:
		for cam in [a, b, c]:
			cam.position = view[0] + Vector3(0, 0, view[3]).rotated(Vector3.RIGHT, deg_to_rad(view[2])).rotated(Vector3.UP, deg_to_rad(view[1]))
			cam.look_at(view[0], Vector3.UP)
			if cam == b: cam.translate_object_local(Vector3.ZERO)
			if cam == c: cam.position += cam.basis.x * 0.1
		await process_frame
		var screen := a.unproject_position(point)
		var other := b.unproject_position(point)
		print(view, " same basis after translate_object_local(0)? ", a.basis == b.basis,
			" screen delta (px) ", other - screen, " ray delta ", (b.project_ray_normal(other) - a.project_ray_normal(screen)).length(),
			" same basis after position shift? ", a.basis == c.basis)
	quit()

extends SceneTree
## Which CSG methods return a synchronous pickable mesh?
func _initialize():
	call_deferred("check")

func check():
	for which in ["bake_collision_shape","get_aabb","bake_static_mesh","get_meshes"]:
		var a := CSGMesh3D.new()
		a.mesh = BoxMesh.new()
		var b := CSGMesh3D.new()
		b.mesh = BoxMesh.new()
		b.position.x = 0.4
		b.operation = CSGShape3D.OPERATION_INTERSECTION
		a.add_child(b)
		root.add_child(a)
		if a.has_method(which):
			var result = a.call(which)
			print(which," immediate ",result," ",result.get_faces().size() if result is ConcavePolygonShape3D else "")
		print("bake ",a.bake_static_mesh())
		await process_frame
		await process_frame
		print("next ", a.bake_static_mesh())
		a.free()
	quit()

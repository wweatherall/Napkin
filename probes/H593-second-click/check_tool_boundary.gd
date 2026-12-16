extends SceneTree
## H593 deterministic app-boundary probe: compares click-click with and without prior mouse_moved(p2)
## on real RectTool and CircleTool instances, plus first-click-creates-nothing, press-drag-release,
## hold_ms, and double_click behaviour.

const ToolContext := preload("res://tool_context.gd")
const RectTool := preload("res://tools/rect_tool.gd")
const CircleTool := preload("res://tools/circle_tool.gd")
const Geo := preload("res://tool_geometry.gd")
const Units := preload("res://units.gd")
const Inference := preload("res://inference.gd")


class FakeInfer extends RefCounted:
	var grid_enabled: Callable = func() -> bool: return true
	var cam: Camera3D

	func ray(screen: Vector2) -> Dictionary:
		var o := Geo.g2m(cam.project_ray_origin(screen))
		var d := Geo.n_g2m(cam.project_ray_normal(screen)).normalized()
		return {"origin": o, "direction": d}

	func pick(screen: Vector2, _with_profiles := true) -> Dictionary:
		var r := ray(screen)
		var o: Vector3 = r.origin
		var d: Vector3 = r.direction
		if absf(d.z) < 1e-6: return {"hit": false}
		var t: float = -o.z / d.z
		if t <= 0.0: return {"hit": false}
		return {"hit": true, "point": o + d * t, "normal": Vector3(0, 0, 1), "body": "", "rect": "", "ground": true}

	func on_grid(p: Dictionary) -> Dictionary:
		var q: Vector3 = p["point"]
		p["point"] = Vector3(snappedf(q.x, 10.0), snappedf(q.y, 10.0), snappedf(q.z, 10.0))
		p["snap"] = "grid"
		return p

	func snap(p: Dictionary, _screen: Vector2) -> Dictionary:
		return on_grid(p)

	func project(p: Vector3) -> Dictionary:
		return {"screen": cam.unproject_position(Geo.m2g(p)), "behind": false}


class FakeDoc extends RefCounted:
	var ops := []
	var seq := 0
	func next_id(prefix: String) -> String: return "%s%d" % [prefix, ops.size() + 1]
	func add_op(kind: String, fields: Dictionary, _s := false, _pred := {}) -> Dictionary:
		var op := fields.duplicate(true)
		op["type"] = kind
		if not op.has("id"): op["id"] = next_id("r")
		ops.append(op)
		return op
	func op_of(id: String) -> Dictionary:
		for o in ops:
			if o.get("id", "") == id: return o
		return {}
	func sync() -> void: seq += 1


class FakeSel extends RefCounted:
	func edit_blocked(_b: String) -> bool: return false


class FakeMeasure extends RefCounted:
	var vcb := ""
	func update() -> void: pass
	func format_length(mm: float, _down := false) -> String: return "%d" % roundi(mm)


func _init() -> void:
	_run.call_deferred()


func _run() -> void:
	Units.set_facts({"geometry_tolerance_mm": 0.01, "polygon_min_sides": 3, "polygon_max_sides": 999, "units": {}, "formats": []})
	Inference.pin_grid(10.0)
	var cam := Camera3D.new()
	cam.fov = 45.0
	get_root().size = Vector2i(1280, 800)
	get_root().add_child(cam)
	var target := Geo.m2g(Vector3(300, 200, 0))
	var off := Vector3(0, 0, 1.4).rotated(Vector3.RIGHT, deg_to_rad(-50.0)).rotated(Vector3.UP, deg_to_rad(-30.0))
	cam.position = target + off
	cam.look_at(target, Vector3.UP)
	await process_frame

	var infer := FakeInfer.new()
	infer.cam = cam
	var doc := FakeDoc.new()
	var ctx := ToolContext.new({
		"infer": infer,
		"doc": doc,
		"sel": FakeSel.new(),
		"measure": FakeMeasure.new(),
	})

	var s_rect1 := cam.unproject_position(Geo.m2g(Vector3(300, 0, 0)))
	var s_rect_mid := cam.unproject_position(Geo.m2g(Vector3(350, 70, 0)))
	var s_rect2 := cam.unproject_position(Geo.m2g(Vector3(400, 150, 0)))

	# 1. RectTool click-move-click (normal: mouse_moved reaches s_rect2 before click)
	var rt := RectTool.new()
	rt.setup_context(ctx)
	rt.click(s_rect1); rt.release(s_rect1)
	var after_first_rect := doc.ops.size()
	rt.mouse_moved(s_rect_mid)
	rt.mouse_moved(s_rect2)
	rt.click(s_rect2); rt.release(s_rect2)
	print("RECT_WITH_FINAL_MOTION after_first=%d count=%d size=%s" % [after_first_rect, doc.ops.size(), doc.ops.back()["size"] if not doc.ops.is_empty() else null])

	# 2. RectTool click-move(mid)-click(end) WITHOUT mouse_moved(s_rect2): app boundary!
	doc.ops.clear()
	rt.reset()
	rt.click(s_rect1); rt.release(s_rect1)
	rt.mouse_moved(s_rect_mid)
	rt.click(s_rect2); rt.release(s_rect2)
	print("RECT_WITHOUT_FINAL_MOTION count=%d size=%s (expected [100, 150] if click used screen, got stale midpoint)" % [doc.ops.size(), doc.ops.back()["size"] if not doc.ops.is_empty() else null])

	# 3. RectTool press-drag-release without final motion before release (release DOES call _rect_drag(screen))
	doc.ops.clear()
	rt.reset()
	rt.click(s_rect1)
	rt.mouse_moved(s_rect_mid)
	rt.release(s_rect2)
	print("RECT_RELEASE_WITHOUT_FINAL_MOTION count=%d size=%s" % [doc.ops.size(), doc.ops.back()["size"] if not doc.ops.is_empty() else null])

	# 4. CircleTool click-move-click (normal)
	var s_c1 := cam.unproject_position(Geo.m2g(Vector3(320, 0, 0)))
	var s_c2 := cam.unproject_position(Geo.m2g(Vector3(350, 0, 0)))
	doc.ops.clear()
	var ct := CircleTool.new()
	ct.setup_context(ctx)
	ct.click(s_c1); ct.release(s_c1)
	var after_first_circle := doc.ops.size()
	ct.mouse_moved(s_c2)
	ct.click(s_c2); ct.release(s_c2)
	print("CIRCLE_WITH_FINAL_MOTION after_first=%d count=%d radius=%s" % [after_first_circle, doc.ops.size(), doc.ops.back().get("radius") if not doc.ops.is_empty() else null])

	# 5. CircleTool click(s_c1)-click(s_c2) WITHOUT mouse_moved(s_c2): app boundary!
	doc.ops.clear()
	ct.reset()
	ct.click(s_c1); ct.release(s_c1)
	ct.click(s_c2); ct.release(s_c2)
	print("CIRCLE_WITHOUT_FINAL_MOTION count=%d active=%s radius=%s (second click silently ignored!)" % [doc.ops.size(), ct.busy(), ct.state.get("radius")])

	# 6. CircleTool release(s_c2) with press-drag (release DOES call _radius_drag(screen))
	doc.ops.clear()
	ct.reset()
	ct.click(s_c1)
	ct.mouse_moved(s_c1 + Vector2(12, 0))  # cross drag_px
	ct.release(s_c2)
	print("CIRCLE_RELEASE_WITHOUT_FINAL_MOTION count=%d radius=%s" % [doc.ops.size(), doc.ops.back().get("radius") if not doc.ops.is_empty() else null])

	# 7. Real double_click on active rect/circle (inherited no-op)
	doc.ops.clear()
	rt.reset()
	rt.click(s_rect1); rt.release(s_rect1)
	rt.mouse_moved(s_rect2)
	rt.double_click(s_rect2)
	print("RECT_DOUBLE_CLICK_NOOP count=%d active=%s" % [doc.ops.size(), rt.in_gesture()])

	cam.free()
	quit(0)

extends Node
## Model history pictures (H485, P1 of docs/proposals/presenter-split.md), `m.pres.history_pictures`: the small and
## large pictures the Model history panel shows. They use their own small transparent viewport; only a camera pose and a
## deferred request cross the tool's commit path.

const Geo := preload("res://tool_geometry.gd")

# Model history pictures use their own small transparent viewport. Only a camera pose and a deferred request
# cross the tool's commit path. The renderer copies existing meshes, omitting the bench UI and live tools.
signal history_picture_changed(id: String, large: bool)
const HISTORY_PICTURE_LIMIT := 48
const HISTORY_PICTURE_QUEUE := 8
const HISTORY_MESH_LIMIT := 160
const HISTORY_SMALL := Vector2i(96, 56)
const HISTORY_LARGE := Vector2i(256, 144)

var history_source_camera: Camera3D
var history_document
var pres   # the presenter: its drafts, boards, profiles and guide lines are what pictures copy
var history_affected: Callable
var history_capture_enabled := true
var history_picture_times := {"enqueue_usec": 0, "requests": 0, "frames": 0, "frame_usec": 0, "max_frame_usec": 0}
var _history_pictures := {}
var _uncaptured_confirmations := {}
var _history_order: Array[String] = []
var _picture_queue := []
var _picture_epoch := -1
var _picture_view: SubViewport
var _picture_camera: Camera3D
var _picture_meshes: Node3D
var _picture_running := false


func reset() -> void:
	"""Another model: no pictures, order, queue or pending confirmations of the old one."""
	_history_pictures.clear()
	_history_order.clear()
	_picture_queue.clear()
	_uncaptured_confirmations.clear()


func capture_history_action(op: Dictionary) -> void:
	if not history_capture_enabled: return
	var tree = history_document.model_history_tree
	_uncaptured_confirmations[tree.current] = tree.nodes[tree.current].op
	if _uncaptured_confirmations.size() > HISTORY_PICTURE_LIMIT:
		_uncaptured_confirmations.erase(_uncaptured_confirmations.keys()[0])
	_request_history_picture(tree.current, op, false)


func capture_history_confirmation(_resp: Dictionary) -> void:
	var tree = history_document.model_history_tree
	var id: String = tree.current
	var first = _uncaptured_confirmations.get(id)
	for step in tree.path_to(id): _uncaptured_confirmations.erase(step)
	if id == "" or history_document.history_confirmed != id: return
	# A step with no drawn action behind it (restored by undo or a click, or from a model just opened) still gets its
	# picture of what is on screen now: nothing else would ever make one (H510).
	if first != null and not is_same(first, tree.nodes[id].op): return
	_request_history_picture(id, tree.nodes[id].op, true)


func history_picture(id: String, large: bool) -> Texture2D:
	if _picture_epoch != history_document.model_history_tree.epoch: return null
	return _history_pictures.get(id, {}).get(large)


func _request_history_picture(id: String, op: Dictionary, large: bool) -> void:
	if not history_capture_enabled: return
	var before := Time.get_ticks_usec()
	var epoch: int = history_document.model_history_tree.epoch
	var action: Dictionary = history_document.model_history_tree.nodes[id].op
	if large and history_picture(id, true) != null: return
	_stage_history_picture.call_deferred({
		"id": id, "op": op, "action": action, "epoch": epoch, "large": large,
		"transform": history_source_camera.global_transform, "fov": history_source_camera.fov,
		"near": history_source_camera.near, "far": history_source_camera.far,
		"view": history_source_camera.get_viewport().get_visible_rect().size,
	})
	history_picture_times.enqueue_usec += Time.get_ticks_usec() - before
	history_picture_times.requests += 1


func _stage_history_picture(job: Dictionary) -> void:
	var tree = history_document.model_history_tree
	if job.epoch != tree.epoch: return
	if _picture_epoch != job.epoch:
		_history_pictures.clear()
		_history_order.clear()
		_picture_queue.clear()
		_picture_epoch = job.epoch
	if not _matches_picture(job): return
	if not job.large and _history_pictures.has(job.id):
		# A typed amendment of this action needs new pictures of the amended geometry.
		_history_pictures.erase(job.id)
		_history_order.erase(job.id)
		history_picture_changed.emit(job.id, true)
	if job.id != tree.current or job.large and job.id != history_document.history_confirmed: return
	if job.large and history_picture(job.id, true) != null: return
	var draft: Node3D = pres.draft_layer.drafts.get(job.op.id, pres.draft_layer.drafts.get("line:" + job.op.id))
	var affected: Array = [] if job.large else history_affected.call(job.op)
	var guide := str(job.op.type) == "guide"
	if not job.large and affected.is_empty() and not is_instance_valid(draft) and not guide: return
	var pieces := []
	for board in pres.bodies_root.get_children():
		if pieces.size() >= HISTORY_MESH_LIMIT: break
		if board is MeshInstance3D and board.visible:
			_history_mesh_parts(board, String(board.name) in affected, pieces, not job.large)
	if job.large:
		for draw_id in pres.draft_layer.drafts:
			if pieces.size() >= HISTORY_MESH_LIMIT: break
			var drawing_id := String(draw_id).trim_prefix("line:")
			if history_document.confirmed_ids.has(drawing_id) and pres.profiles.drawing_owner(drawing_id) != null:
				_history_mesh_parts(pres.draft_layer.drafts[draw_id], false, pieces, true)
	elif is_instance_valid(draft) and pieces.size() < HISTORY_MESH_LIMIT:
		_history_mesh_parts(draft, true, pieces)
	if is_instance_valid(pres.guide_layer.saved_guide_lines) and (guide or job.large):
		_history_mesh_parts(pres.guide_layer.saved_guide_lines, false, pieces)
	if guide and job.op.get("point", []).size() == 3:
		var point: Array = job.op.point
		job["focus"] = Geo.m2g(Vector3(point[0], point[1], point[2]))
	if pieces.is_empty() or pieces.size() >= HISTORY_MESH_LIMIT: return
	job.pieces = pieces
	if _picture_queue.size() >= HISTORY_PICTURE_QUEUE: _picture_queue.pop_front()
	_picture_queue.append(job)
	if not _picture_running: _render_history_pictures()


func _matches_picture(job: Dictionary) -> bool:
	var tree = history_document.model_history_tree
	return job.epoch == tree.epoch and tree.nodes.has(job.id) \
		and is_same(tree.nodes[job.id].op, job.action) and not tree.nodes[job.id].get("failed", false)


func _history_mesh_parts(node: Node3D, focus: bool, pieces: Array, use_override := false) -> void:
	if node is MeshInstance3D and node.mesh != null:
		pieces.append({"mesh": node.mesh, "transform": node.global_transform,
			"material": node.material_override if use_override else null, "focus": focus})
	for child in node.get_children():
		if pieces.size() >= HISTORY_MESH_LIMIT: break
		if (child is MeshInstance3D or child is Node3D and child.get_class() == "Node3D") and child.visible:
			_history_mesh_parts(child, focus, pieces, use_override)


func _make_picture_view() -> void:
	_picture_view = SubViewport.new()
	_picture_view.name = "ModelHistoryPictureViewport"
	_picture_view.own_world_3d = true
	_picture_view.transparent_bg = true
	_picture_view.gui_disable_input = true
	_picture_view.render_target_update_mode = SubViewport.UPDATE_DISABLED
	add_child(_picture_view)
	_picture_camera = Camera3D.new()
	var environment := Environment.new()
	environment.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	environment.ambient_light_color = Color.WHITE
	environment.ambient_light_energy = 0.55
	_picture_camera.environment = environment
	_picture_view.add_child(_picture_camera)
	var light := DirectionalLight3D.new()
	light.rotation_degrees = Vector3(-55, -35, 0)
	light.light_energy = 0.7
	_picture_view.add_child(light)
	_picture_meshes = Node3D.new()
	_picture_view.add_child(_picture_meshes)


func _render_history_pictures() -> void:
	_picture_running = true
	if _picture_view == null: _make_picture_view()
	while not _picture_queue.is_empty():
		var job: Dictionary = _picture_queue.pop_front()
		if not _matches_picture(job): continue
		var before := Time.get_ticks_usec()
		var scale_to_fit := minf(HISTORY_LARGE.x / job.view.x, HISTORY_LARGE.y / job.view.y)
		var dimensions := Vector2i(Vector2(job.view * scale_to_fit).round()).max(Vector2i(2, 2))
		_picture_view.size = dimensions
		_picture_camera.global_transform = job.transform
		_picture_camera.set_perspective(job.fov, job.near, job.far)
		var crop := Rect2i(Vector2i.ZERO, dimensions)
		if not job.large:
			crop = _history_crop(job, dimensions)
			if crop.size.x < 2 or crop.size.y < 2: continue
		for part in job.pieces:
			var copy := MeshInstance3D.new()
			copy.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
			copy.mesh = part.mesh
			copy.material_override = part.material
			_picture_meshes.add_child(copy)
			copy.global_transform = part.transform
		_picture_view.render_target_update_mode = SubViewport.UPDATE_ONCE
		var setup := Time.get_ticks_usec() - before
		await RenderingServer.frame_post_draw
		before = Time.get_ticks_usec()
		if _matches_picture(job):
			var raw := _picture_view.get_texture().get_image()
			if raw != null and not raw.is_empty():
				var region := raw.get_used_rect() if job.large else crop
				if job.large and region.has_area():
					region = region.grow(6).intersection(crop)
				if region.has_area():
					var image := raw.get_region(region)
					if not job.large: _fit_history_image(image)
					_store_history_picture(job.id, job.large, ImageTexture.create_from_image(image))
		for child in _picture_meshes.get_children(): child.free()
		var elapsed := setup + Time.get_ticks_usec() - before
		history_picture_times.frames += 1
		history_picture_times.frame_usec += elapsed
		history_picture_times.max_frame_usec = maxi(history_picture_times.max_frame_usec, elapsed)
		if not _picture_queue.is_empty(): await get_tree().process_frame
	_picture_running = false


func _history_crop(job: Dictionary, dimensions: Vector2i) -> Rect2i:
	var lo := Vector2(INF, INF)
	var hi := Vector2(-INF, -INF)
	if job.has("focus") and not _picture_camera.is_position_behind(job.focus):
		lo = _picture_camera.unproject_position(job.focus)
		hi = lo
	for part in job.pieces:
		if not part.focus: continue
		var bounds: AABB = part.mesh.get_aabb()
		for i in 8:
			var point: Vector3 = part.transform * bounds.get_endpoint(i)
			if _picture_camera.is_position_behind(point): continue
			var screen := _picture_camera.unproject_position(point)
			lo = lo.min(screen)
			hi = hi.max(screen)
	if not lo.is_finite(): return Rect2i()
	var view := Rect2(Vector2.ZERO, Vector2(dimensions))
	var focus := Rect2(lo, hi - lo)
	if not view.grow(1.0).intersects(focus.grow(1.0)): return Rect2i()
	var span := (focus.size * 1.34).max(Vector2(dimensions) * 0.25)
	var aspect := float(HISTORY_SMALL.x) / HISTORY_SMALL.y
	span = Vector2(maxf(span.x, span.y * aspect), maxf(span.y, span.x / aspect)).min(Vector2(dimensions))
	var origin := (focus.get_center() - span * 0.5).clamp(Vector2.ZERO, Vector2(dimensions) - span)
	return Rect2i(Vector2i(origin), Vector2i(span))


func _fit_history_image(image: Image) -> void:
	var scale_to_fit := minf(float(HISTORY_SMALL.x) / image.get_width(), float(HISTORY_SMALL.y) / image.get_height())
	var size := Vector2i((Vector2(image.get_size()) * scale_to_fit).round()).max(Vector2i.ONE)
	image.resize(size.x, size.y, Image.INTERPOLATE_BILINEAR)


func _store_history_picture(id: String, large: bool, texture: Texture2D) -> void:
	if not _history_pictures.has(id):
		_history_pictures[id] = {}
		_history_order.append(id)
	_history_pictures[id][large] = texture
	while _history_order.size() > HISTORY_PICTURE_LIMIT:
		var evicted: String = _history_order.pop_front()
		_history_pictures.erase(evicted)
		history_picture_changed.emit(evicted, true)
	history_picture_changed.emit(id, large)

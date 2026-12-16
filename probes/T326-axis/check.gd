extends SceneTree
## Render axis and shared-line-shader controls, measuring continuous coverage and stroke width.
## Pass an existing output directory after --. Exits non-zero if any regression check fails.

const Presenter := preload("res://presenter.gd")
const CameraRig := preload("res://camera_rig.gd")
const Geo := preload("res://tool_geometry.gd")
const LINE_NEAR := 0.006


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


func _clip_segment_to_near(cam: Camera3D, a_w: Vector3, b_w: Vector3) -> Array:
	var inv := cam.global_transform.affine_inverse()
	var va := inv * a_w
	var vb := inv * b_w
	if va.z > -LINE_NEAR and vb.z > -LINE_NEAR:
		return []
	if va.z > -LINE_NEAR:
		va = va.lerp(vb, (va.z + LINE_NEAR) / (va.z - vb.z))
	elif vb.z > -LINE_NEAR:
		vb = vb.lerp(va, (vb.z + LINE_NEAR) / (vb.z - va.z))
	return [cam.global_transform * va, cam.global_transform * vb]


func _clip_2d(p0: Vector2, p1: Vector2, rect: Rect2) -> Array:
	var t0 := 0.0
	var t1 := 1.0
	var d := p1 - p0
	var p := [-d.x, d.x, -d.y, d.y]
	var q := [p0.x - rect.position.x, rect.end.x - p0.x, p0.y - rect.position.y, rect.end.y - p0.y]
	for i in 4:
		if absf(p[i]) < 1e-6:
			if q[i] < 0.0:
				return []
		else:
			var r: float = q[i] / p[i]
			if p[i] < 0.0:
				if r > t1: return []
				t0 = maxf(t0, r)
			else:
				if r < t0: return []
				t1 = minf(t1, r)
	if t1 <= t0:
		return []
	return [p0 + d * t0, p0 + d * t1]


func _channel_dom(c: Color, ch: String) -> float:
	if ch == "g":
		return c.g - maxf(c.r, c.b)
	if ch == "r":
		return c.r - maxf(c.g, c.b)
	if ch == "b":
		return c.b - maxf(c.r, c.g)
	# dark line against ~0.30 grey background
	var lum := 0.299 * c.r + 0.587 * c.g + 0.114 * c.b
	return maxf(0.0, 0.25 - lum)


func _measure_segment(img: Image, cam: Camera3D, a_w: Vector3, b_w: Vector3, ch: String,
		hit_thresh: float = 0.10, edge_thresh: float = 0.03, step_px: float = 4.0) -> Dictionary:
	var clipped := _clip_segment_to_near(cam, a_w, b_w)
	if clipped.is_empty():
		return {"samples": 0, "hits": 0, "coverage": 0.0, "max_gap": 999, "min_w": 0.0, "max_w": 0.0, "avg_w": 0.0, "gap_lum_med": 0.0}
	var s0 := cam.unproject_position(clipped[0])
	var s1 := cam.unproject_position(clipped[1])
	var margin := 20.0
	var bounds := Rect2(margin, margin, img.get_width() - 2.0 * margin, img.get_height() - 2.0 * margin)
	var vis := _clip_2d(s0, s1, bounds)
	if vis.is_empty():
		return {"samples": 0, "hits": 0, "coverage": 0.0, "max_gap": 999, "min_w": 0.0, "max_w": 0.0, "avg_w": 0.0, "gap_lum_med": 0.0}
	var p0: Vector2 = vis[0]
	var p1: Vector2 = vis[1]
	var seg_len := p0.distance_to(p1)
	if seg_len < 16.0:
		return {"samples": 0, "hits": 0, "coverage": 0.0, "max_gap": 999, "min_w": 0.0, "max_w": 0.0, "avg_w": 0.0, "gap_lum_med": 0.0}
	var dir := (p1 - p0).normalized()
	var perp := Vector2(-dir.y, dir.x)
	var steps := int(seg_len / step_px)
	var hits := 0
	var cur_gap := 0
	var max_gap := 0
	var widths: Array[float] = []
	var gap_lums: Array[float] = []
	var w_img := img.get_width()
	var h_img := img.get_height()
	for i in range(steps + 1):
		var pt := p0 + dir * (float(i) * step_px)
		var peak := 0.0
		var w_px := 0.0
		var center_c := img.get_pixel(clampi(int(round(pt.x)), 0, w_img - 1), clampi(int(round(pt.y)), 0, h_img - 1))
		for k in range(-3, 4):
			var sp := pt + perp * float(k)
			var ix := clampi(int(round(sp.x)), 0, w_img - 1)
			var iy := clampi(int(round(sp.y)), 0, h_img - 1)
			var d := _channel_dom(img.get_pixel(ix, iy), ch)
			if d > peak:
				peak = d
			if d > edge_thresh:
				w_px += 1.0
		if peak >= hit_thresh:
			hits += 1
			cur_gap = 0
			widths.append(w_px)
		else:
			cur_gap += 1
			if cur_gap > max_gap:
				max_gap = cur_gap
			gap_lums.append(0.299 * center_c.r + 0.587 * center_c.g + 0.114 * center_c.b)
	var total := steps + 1
	var min_w := 999.0
	var max_w := 0.0
	var sum_w := 0.0
	for w in widths:
		min_w = minf(min_w, w)
		max_w = maxf(max_w, w)
		sum_w += w
	if widths.is_empty():
		min_w = 0.0
	gap_lums.sort()
	var gap_lum_med := gap_lums[gap_lums.size() / 2] if not gap_lums.is_empty() else 0.0
	return {
		"samples": total,
		"hits": hits,
		"coverage": float(hits) / float(total),
		"max_gap": max_gap,
		"min_w": min_w,
		"max_w": max_w,
		"avg_w": sum_w / float(max(widths.size(), 1)),
		"gap_lum_med": gap_lum_med,
	}


func _capture(view: SubViewport, rig: CameraRig, target: Vector3, dist: float, yaw_deg: float, pitch_deg: float) -> Image:
	rig.target = target
	rig.dist = dist
	rig.yaw = deg_to_rad(yaw_deg)
	rig.pitch = deg_to_rad(pitch_deg)
	rig.update_camera()
	for _frame in 5:
		await process_frame
	RenderingServer.force_draw(false)
	return view.get_texture().get_image()


func _run() -> void:
	var out_dir: String = OS.get_cmdline_user_args()[0]
	var view := SubViewport.new()
	view.size = Vector2i(1280, 800)
	root.add_child(view)
	var window := ProbeWindow.new()
	window.units = "mm"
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

	var failures: Array[String] = []
	var y_end := Geo.m2g(Vector3(0, 10000, 0))
	var x_end := Geo.m2g(Vector3(10000, 0, 0))
	var neg_y_end := Geo.m2g(Vector3(0, -10000, 0))

	# 1. Recorded +Y axis at 0.35, 0.7 (crossing origin), 1.0 (pitch -30), and 2.0 m.
	for cfg in [
		{"name": "axis-0.35", "dist": 0.35, "yaw": -38.0, "pitch": -26.0, "target": Vector3(0.1, 0, -0.95)},
		{"name": "axis-0.7", "dist": 0.70, "yaw": -38.0, "pitch": -28.0, "target": Vector3(0.1, 0, -0.95)},
		{"name": "axis-1.0", "dist": 1.0, "yaw": -38.0, "pitch": -30.0, "target": Vector3(0.1, 0, -0.95)},
		{"name": "axis-2.0", "dist": 2.0, "yaw": -38.0, "pitch": -30.0, "target": Vector3(0.1, 0, -0.95)},
	]:
		var img := await _capture(view, rig, cfg.target, cfg.dist, cfg.yaw, cfg.pitch)
		img.save_png(out_dir + "/" + cfg.name + ".png")
		var m := _measure_segment(img, rig.camera, Vector3.ZERO, y_end, "g")
		print("AXIS %s behind=%s center=%s cov=%.3f (%d/%d) max_gap=%d w=[%.1f..%.1f avg=%.2f]" % [
			cfg.name, rig.camera.is_position_behind(Vector3.ZERO),
			rig.camera.unproject_position(Vector3(0, 0, -0.95)),
			m.coverage, m.hits, m.samples, m.max_gap, m.min_w, m.max_w, m.avg_w])
		if m.samples < 40 or m.coverage < 0.98 or m.max_gap > 1 or m.avg_w < 1.5 or m.max_w > 6.0:
			failures.append("%s: cov=%.3f max_gap=%d avg_w=%.2f max_w=%.1f" % [cfg.name, m.coverage, m.max_gap, m.avg_w, m.max_w])

	# 2. Another axis (+X, red) with origin behind the camera.
	var img_x := await _capture(view, rig, Vector3(0.95, 0, 0.1), 0.35, -128.0, -26.0)
	img_x.save_png(out_dir + "/axis-x-0.35.png")
	var mx := _measure_segment(img_x, rig.camera, Vector3.ZERO, x_end, "r")
	print("AXIS axis-x-0.35 behind=%s cov=%.3f (%d/%d) max_gap=%d w=[%.1f..%.1f avg=%.2f]" % [
		rig.camera.is_position_behind(Vector3.ZERO), mx.coverage, mx.hits, mx.samples, mx.max_gap, mx.min_w, mx.max_w, mx.avg_w])
	if not rig.camera.is_position_behind(Vector3.ZERO) or mx.samples < 40 or mx.coverage < 0.98 or mx.max_gap > 1:
		failures.append("axis-x-0.35: behind=%s cov=%.3f max_gap=%d" % [rig.camera.is_position_behind(Vector3.ZERO), mx.coverage, mx.max_gap])

	# 3. Unrecorded oblique camera pose on +Y with origin behind camera.
	var img_ob := await _capture(view, rig, Vector3(-0.08, 0, -1.2), 0.45, 24.0, -18.0)
	img_ob.save_png(out_dir + "/axis-oblique.png")
	var mob := _measure_segment(img_ob, rig.camera, Vector3.ZERO, y_end, "g")
	print("AXIS axis-oblique behind=%s cov=%.3f (%d/%d) max_gap=%d w=[%.1f..%.1f avg=%.2f]" % [
		rig.camera.is_position_behind(Vector3.ZERO), mob.coverage, mob.hits, mob.samples, mob.max_gap, mob.min_w, mob.max_w, mob.avg_w])
	if not rig.camera.is_position_behind(Vector3.ZERO) or mob.samples < 40 or mob.coverage < 0.98 or mob.max_gap > 1:
		failures.append("axis-oblique: behind=%s cov=%.3f max_gap=%d" % [rig.camera.is_position_behind(Vector3.ZERO), mob.coverage, mob.max_gap])

	# 4. Negative-axis model-space dashes with origin behind camera: dashes stay crisp, gaps stay open without grid fill.
	var img_neg := await _capture(view, rig, Vector3(0.1, 0, 0.95), 0.35, 142.0, -26.0)
	img_neg.save_png(out_dir + "/neg-axis-0.35.png")
	var mneg := _measure_segment(img_neg, rig.camera, Vector3.ZERO, neg_y_end, "g")
	print("NEG_AXIS neg-axis-0.35 behind=%s cov=%.3f (%d/%d) max_gap=%d w=[%.1f..%.1f avg=%.2f] gap_lum_med=%.3f" % [
		rig.camera.is_position_behind(Vector3.ZERO), mneg.coverage, mneg.hits, mneg.samples, mneg.max_gap,
		mneg.min_w, mneg.max_w, mneg.avg_w, mneg.gap_lum_med])
	if not rig.camera.is_position_behind(Vector3.ZERO) or mneg.samples < 40 or mneg.coverage < 0.55 or mneg.coverage > 0.96 or mneg.max_gap < 1 or mneg.avg_w < 1.5 or mneg.gap_lum_med > 0.38:
		failures.append("neg-axis-0.35: cov=%.3f max_gap=%d avg_w=%.2f gap_lum_med=%.3f" % [mneg.coverage, mneg.max_gap, mneg.avg_w, mneg.gap_lum_med])

	# 5. Shared consumers: oblique near-clipped board edges, model-dashed guide, and screen-space dashed line.
	var controls := Node3D.new()
	window.add_child(controls)
	var edge_segs := PackedVector3Array([
		Vector3(120, 0, 40), Vector3(120, 4000, 40),
		Vector3(240, 0, 40), Vector3(240, 4000, 40),
		Vector3(120, 0, 100), Vector3(120, 4000, 100),
		Vector3(240, 0, 100), Vector3(240, 4000, 100),
	])
	controls.add_child(presenter.lines(edge_segs, Color(0.06, 0.06, 0.06, 1.0), 1.75))
	var guide := MeshInstance3D.new()
	guide.mesh = presenter.line_mesh(PackedVector3Array([Vector3(320, 0, 40), Vector3(320, 10000, 40)]),
		Color(0.06, 0.06, 0.06, 1.0), 1.5, -1.0, false, true)
	controls.add_child(guide)
	var dashed := presenter.lines(PackedVector3Array([Vector3(420, 0, 40), Vector3(420, 10000, 40)]),
		Color(0.1, 0.25, 0.9, 1.0), 1.75, -1.0, true)
	controls.add_child(dashed)

	var img_ctrl := await _capture(view, rig, Vector3(0.26, 0.05, -0.95), 0.35, -38.0, -24.0)
	img_ctrl.save_png(out_dir + "/controls-oblique.png")
	var m_edge := _measure_segment(img_ctrl, rig.camera, Geo.m2g(Vector3(120, 0, 40)), Geo.m2g(Vector3(120, 4000, 40)), "dark", 0.06, 0.02)
	var m_guide := _measure_segment(img_ctrl, rig.camera, Geo.m2g(Vector3(320, 0, 40)), Geo.m2g(Vector3(320, 10000, 40)), "dark", 0.06, 0.02, 1.0)
	var m_dash := _measure_segment(img_ctrl, rig.camera, Geo.m2g(Vector3(420, 0, 40)), Geo.m2g(Vector3(420, 10000, 40)), "b", 0.10, 0.03)
	print("CTRL edge cov=%.3f (%d/%d) max_gap=%d avg_w=%.2f" % [m_edge.coverage, m_edge.hits, m_edge.samples, m_edge.max_gap, m_edge.avg_w])
	print("CTRL guide cov=%.3f (%d/%d) max_gap=%d avg_w=%.2f max_w=%.1f" % [m_guide.coverage, m_guide.hits, m_guide.samples, m_guide.max_gap, m_guide.avg_w, m_guide.max_w])
	print("CTRL screen_dash cov=%.3f (%d/%d) max_gap=%d avg_w=%.2f" % [m_dash.coverage, m_dash.hits, m_dash.samples, m_dash.max_gap, m_dash.avg_w])
	if m_edge.samples < 40 or m_edge.coverage < 0.98 or m_edge.max_gap > 1:
		failures.append("ctrl-edge: cov=%.3f max_gap=%d" % [m_edge.coverage, m_edge.max_gap])
	if m_guide.samples < 100 or m_guide.hits < 10 or m_guide.max_gap < 2 or m_guide.max_w > 6.0:
		failures.append("ctrl-guide: hits=%d cov=%.3f max_gap=%d max_w=%.1f" % [m_guide.hits, m_guide.coverage, m_guide.max_gap, m_guide.max_w])
	if m_dash.samples < 40 or m_dash.coverage < 0.20 or m_dash.coverage > 0.90 or m_dash.max_gap < 1:
		failures.append("ctrl-screen-dash: cov=%.3f max_gap=%d" % [m_dash.coverage, m_dash.max_gap])

	if failures.is_empty():
		print("T326 PROBE: PASS")
		quit(0)
	else:
		for f in failures:
			printerr("FAIL: ", f)
		print("T326 PROBE: FAIL (%d)" % failures.size())
		quit(1)

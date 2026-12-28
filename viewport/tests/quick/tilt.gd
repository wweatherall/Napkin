extends RefCounted
## T296 (H372): Tab "Tilt plane" step in Rectangle, Circle, Polygon and Line.
const Main := preload("res://main.gd")
const Harness := preload("res://tests/harness.gd")
var harness: Harness
var m: Main:
	get: return harness.m


func _check_tilt_30(n: Vector3) -> bool:
	var expected := Vector3(0.0, -0.5, sqrt(3.0) * 0.5)
	return n.distance_to(expected) < 1e-5


func _pick_hinge_and_tilt(tool_key: int, hinge_pt: Vector3, angle_txt: String) -> void:
	if tool_key != KEY_NONE:
		await harness._key(tool_key)
	m.tool_ctx.draw_plane.drop()      # the last step's plane stays (I166), and Tab would only drop it
	await harness._key(KEY_TAB)
	await harness._drag_to(hinge_pt, 3)
	await harness._click_at(hinge_pt)
	await harness._type(angle_txt + "\n")
	await harness.get_tree().physics_frame


func run() -> void:
	harness._q_lap("tilt")
	await harness._fresh("tilt", harness._plank(1, Vector3.ZERO, Vector3(200, 100, 40)), true)
	await harness._view(Vector3(100, 50, 40), -30, -45, 1.0)

	# 1. Tab starts "Tilt plane", Esc and Tab drop it
	await harness._key(KEY_R)
	await harness._key(KEY_TAB)
	harness._ok("Tab in Rectangle starts Tilt plane", "Tilt plane" in m.tools.rect.hint() and m.tool_ctx.draw_plane.is_tilting(), m.tools.rect.hint())
	await harness._key(KEY_ESCAPE)
	harness._ok("Esc drops Tilt plane and leaves no plane", not m.tool_ctx.draw_plane.is_active() and m.overlay.mesh == null, m.tool_ctx.draw_plane.stage)

	await harness._key(KEY_TAB)
	harness._ok("Tab again enters Tilt plane", m.tool_ctx.draw_plane.is_tilting(), m.tool_ctx.draw_plane.stage)
	await harness._key(KEY_TAB)
	harness._ok("second Tab drops Tilt plane", not m.tool_ctx.draw_plane.is_active(), m.tool_ctx.draw_plane.stage)

	# 2. 15° snap during drag + Shift frees
	await harness._key(KEY_TAB)
	await harness._drag_to(Vector3(100, 0, 40), 3)
	await harness._click_at(Vector3(100, 0, 40))
	await harness._drag_to(Vector3(100, 60, 75), 4)
	var snapped_deg: float = m.tool_ctx.draw_plane.angle
	harness._ok("drag angle snaps to 15 degree steps", is_equal_approx(snapped_deg, snappedf(snapped_deg, 15.0)), snapped_deg)
	await harness._key(KEY_ESCAPE)
	harness._ok("Esc from angle stage drops Tilt plane", not m.tool_ctx.draw_plane.is_active(), m.tool_ctx.draw_plane.stage)

	# 3. 30° plane hinged on board's top-front edge, rectangle drawn & pulled into a board
	await _pick_hinge_and_tilt(KEY_R, Vector3(100, 0, 40), "30")
	harness._ok("30 degree tilt sets plane and shows amber preview", m.tool_ctx.draw_plane.has_plane() and m.overlay.mesh != null, m.tool_ctx.draw_plane.normal)
	await harness._shot("tilt_plane_amber")
	var start_pt := Vector3(20, 0, 40)
	await harness._click_at(start_pt)
	await harness._drag_to(Vector3(100, 30, 57), 4)
	await harness._type("80, 40\n")
	await harness._wait_confirm()
	var rect_op: Dictionary = m.doc.ops.back()
	var plane_spec: Dictionary = rect_op.get("plane", {})
	var sent_n := Vector3(plane_spec.get("normal", [0, 0, 0])[0], plane_spec.get("normal", [0, 0, 0])[1], plane_spec.get("normal", [0, 0, 0])[2])
	harness._ok("rect op sends tilted {origin, normal, xdir} with no on",
		rect_op.get("type") == "rect" and not plane_spec.has("on") and plane_spec.has("origin") and plane_spec.has("xdir") and _check_tilt_30(sent_n),
		rect_op)
	print("TILT_30_PLANE: ", JSON.stringify(plane_spec))

	var rect_id: String = rect_op["id"]
	var rect_center := Vector3(60, 20.0 * sqrt(3.0) * 0.5, 40.0 + 10.0)
	var push_end := rect_center + sent_n * 20.0
	await harness._push(rect_center, push_end, "20")
	await harness._wait_wave()
	var bodies := harness._bodies()
	var b2_id := harness.id("b2")
	var vol: float = bodies.get(b2_id, {}).get("volume_mm3", 0.0)
	harness._ok("pulling tilted rect makes a new board with exact volume (80*40*20)",
		bodies.has(b2_id) and absf(vol - 64000.0) < 0.5,
		[b2_id, vol, bodies.keys()])
	var face_match := false
	var b2_tris: PackedVector3Array = m.pres.body_tris.get(b2_id, PackedVector3Array())
	for i in range(0, b2_tris.size(), 3):
		var fn := (b2_tris[i + 1] - b2_tris[i]).cross(b2_tris[i + 2] - b2_tris[i]).normalized()
		if fn.distance_to(sent_n) < 1e-4:
			face_match = true
			break
	harness._ok("pulled board has a face matching the 30 degree tilted normal", face_match, sent_n)
	await harness._shot("tilt_plane_pulled")

	# 4. Circle on a tilted plane (30deg on ground X axis)
	await _pick_hinge_and_tilt(KEY_C, Vector3(120, 0, 0), "30deg")
	await harness._click_at(Vector3(120, 0, 0))
	await harness._drag_to(Vector3(150, 0, 0), 3)
	await harness._type("25\n")
	await harness._wait_confirm()
	var circ_op: Dictionary = m.doc.ops.back()
	var circ_n := Vector3(circ_op.plane.normal[0], circ_op.plane.normal[1], circ_op.plane.normal[2])
	harness._ok("circle on tilted plane sends {origin, normal, xdir}",
		circ_op.get("type") == "circle" and circ_op.plane.has("xdir") and _check_tilt_30(circ_n),
		circ_op)

	# 5. Polygon on a tilted plane
	m.set_tool("polygon")
	await _pick_hinge_and_tilt(KEY_NONE, Vector3(120, 0, 0), "30")
	await harness._click_at(Vector3(180, 0, 0))
	await harness._drag_to(Vector3(200, 0, 0), 3)
	await harness._type("15\n")
	await harness._wait_confirm()
	var poly_op: Dictionary = m.doc.ops.back()
	var poly_n := Vector3(poly_op.plane.normal[0], poly_op.plane.normal[1], poly_op.plane.normal[2])
	harness._ok("polygon on tilted plane sends {origin, normal, xdir}",
		poly_op.get("type") == "polygon" and poly_op.plane.has("xdir") and _check_tilt_30(poly_n),
		poly_op)

	# 6. Line loop closing on a tilted plane
	await _pick_hinge_and_tilt(KEY_L, Vector3(120, 0, 0), "30")
	var p0 := Vector3(240, 0, 0)
	var p1 := Vector3(280, 0, 0)
	var p2 := Vector3(260, 30.0 * sqrt(3.0) * 0.5, 15.0)
	await harness._click_at(p0)
	await harness._drag_to(p1, 3)
	await harness._click_at(p1)
	await harness._drag_to(p2, 3)
	await harness._click_at(p2)
	await harness._drag_to(p0, 3)
	await harness._click_at(p0)
	await harness._wait_confirm()
	var line_op: Dictionary = m.doc.ops.back()
	harness._ok("line loop on tilted plane closes and fills",
		line_op.get("type") == "line" and line_op.has("outline") and m.pres.profiles.rects.has(line_op["id"]),
		line_op)

	# 7. Reopen preserves the tilted plane normal
	var saved_path: String = m.doc.model_path
	await harness._fresh("tilt_other", [], true)
	m.files.switch_model(saved_path)
	if not await harness._wait_model():
		harness._ok("reopening model succeeds", false, saved_path)
		return
	await harness._wait_confirm()
	var reopened_n: Vector3 = m.pres.profiles.rects.get(line_op["id"], {}).get("n", Vector3.ZERO)
	harness._ok("reopening model preserves the 30 degree tilt normal", _check_tilt_30(reopened_n), reopened_n)

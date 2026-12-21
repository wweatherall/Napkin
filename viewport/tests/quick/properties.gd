extends RefCounted
## UI scenario; shared input, timing and assertions live in harness.gd.

const Main := preload("res://main.gd")
const Harness := preload("res://tests/harness.gd")
var harness: Harness
var m: Main:
	get: return harness.m


const Palette := preload("res://palette.gd")
const Waves := preload("res://waves.gd")
const Units := preload("res://units.gd")


func run() -> void:
	# Native property panel: inspect -> expression edit -> updated geometry -> undo.
	await harness._fresh("properties", harness._plank(1, Vector3.ZERO, Vector3(100, 50, 20)))
	m.properties_panel.show()
	m.sel.set_selection([harness.id("b1")])
	await harness._wait_properties()
	await harness._shot("properties_board")
	var snapshot: Dictionary = m.properties_panel.data
	harness._ok("native features appear in the Properties panel", snapshot.get("objects", []).size() >= 3, snapshot.keys())
	var plane: Dictionary = {}
	var width: Dictionary = {}
	for feature in snapshot.get("objects", []):
		if feature.type == "Sketcher::SketchObject":
			for entry in feature.fields:
				if entry.path == "Constraints.Length":
					plane = feature
					width = entry
					break
			if not width.is_empty():
				break
		elif feature.type == "Part::Plane":
			plane = feature
			for entry in feature.fields:
				if entry.path == "Length": width = entry
	harness._ok("the native rectangle length is editable", width.get("editable", false))
	if not width.is_empty():
		m.properties_panel.native_toggle.button_pressed = true
		m.properties_panel.object_picker.select(snapshot.objects.find(plane))
		m.properties_panel._show_feature()
		await harness._shot("properties_dimensions")
		for field_box in m.properties_panel.fields.get_children():
			if field_box is VBoxContainer and field_box.get_child_count() >= 3 and field_box.get_child(0) is Label and field_box.get_child(0).text == "Length":
				field_box.get_child(1).text = "150 mm"
				field_box.get_child(2).get_child(0).select(1)
				field_box.get_child(2).get_child(2).pressed.emit()
				break
		await harness._wait_confirm()
		await harness._wait_properties()
		harness._ok("property edit changes confirmed geometry", is_equal_approx(float(harness._bodies().b1.volume_mm3), 150000.0))
		harness._ok("property edits are journal actions", m.doc.ops.back().type == "property_edit")
		m.undo()
		await harness._wait_confirm()
		await harness._wait_properties()
		harness._ok("undo restores native property geometry", is_equal_approx(float(harness._bodies().b1.volume_mm3), 100000.0))
		var saved_dashed := Units.dashed_fractions
		var saved_default: String = m.measure.pref_default_units
		for dashed in [true, false]:
			m._apply_preferences({"units": {"default": saved_default, "dashed_fractions": dashed}})
			for field_box in m.properties_panel.fields.get_children():
				if field_box is VBoxContainer and field_box.get_child_count() >= 3 and field_box.get_child(0) is Label and field_box.get_child(0).text == "Length":
					field_box.get_child(1).text = "1-1/2\""
					field_box.get_child(2).get_child(0).select(0)
					field_box.get_child(2).get_child(2).pressed.emit()
					break
			await harness._wait_confirm()
			await harness._wait_properties()
			var want := (1.5 if dashed else 0.5) * 25.4 * 50.0 * 20.0
			harness._ok("native length value obeys dashed fractions %s (I127)" % dashed,
				is_equal_approx(float(harness._bodies().b1.volume_mm3), want), harness._bodies().b1.volume_mm3)
			m.undo()
			await harness._wait_confirm()
			await harness._wait_properties()
		m._apply_preferences({"units": {"default": saved_default, "dashed_fractions": saved_dashed}})

	# the X / Y / Z boxes at the top: Return sets that size (William, 2026-12-07: it did nothing on PartDesign boards)
	var sized := {0: 150000.0, 1: 160000.0, 2: 125000.0}    # 150 x 50 x 20, 100 x 80 x 20, 100 x 50 x 25
	for axis in [0, 1, 2]:
		var size_box: LineEdit = null
		for row in m.properties_panel.summary.get_children():
			if row is HBoxContainer and row.get_child_count() >= 2 and row.get_child(0) is Label and row.get_child(0).text == "XYZ"[axis]:
				size_box = row.get_child(1)
		harness._ok("the %s size box is there" % "XYZ"[axis], size_box != null)
		if size_box == null: continue
		await harness._type_in_field(size_box, ["150", "80", "25"][axis])
		await harness._wait_confirm()
		await harness._wait_properties()
		harness._ok("Return in the %s size box sets that size" % "XYZ"[axis], is_equal_approx(float(harness._bodies().b1.volume_mm3), sized[axis]), harness._bodies().b1.volume_mm3)
		m.undo()
		await harness._wait_confirm()
		await harness._wait_properties()
	await _leave_applies()
	await _inline_grid()
	await _board_angles()
	var fit_scene :=harness._plank(1, Vector3.ZERO, Vector3(100,50,20))
	var target_board := harness._plank(2, Vector3(-20,-10,100), Vector3(150,80,10))
	var tilt := Vector3(0.32,0,0.9474).normalized()
	target_board[0].plane.normal = [tilt.x,tilt.y,tilt.z]
	target_board[0].plane.xdir = [tilt.z,0,-tilt.x]
	fit_scene.append_array(target_board)
	await harness._fresh("plane_fit",fit_scene)
	m.set_tool("select")
	m.sel.set_selection([harness.id("b1")])
	await harness._wait_properties()
	await harness._view(Vector3(55,30,65), -32,-25,0.45)
	var panel = m.properties_panel
	panel.summary.get_child(3).get_child(-1).pressed.emit()
	await harness._click_at(Vector3(-20,-10,100)+Vector3(tilt.z,0,-tilt.x)*65+Vector3.UP*40+tilt*10)
	harness._ok("viewport face click fills the dimension",not panel.pending.is_empty(),panel.result.text)
	if not panel.pending.is_empty():
		for option in [0,2,1]:
			panel.mode_picker.select(option)
			panel.mode_picker.item_selected.emit(option)
			await harness._shot(["fit_butt","fit_slice","fit_fully_reach"][option])
		await harness._shot("plane_fit_preview")
		panel.apply_fit.pressed.emit()
		await harness._wait_confirm()
		await harness._wait_properties()
		harness._ok("slice applied to the selected board",panel.data.boards.b1.fitted,panel.result.text)
		await harness._shot("plane_fit_applied")
		m.undo()
		await harness._wait_confirm()
		await harness._wait_properties()
		var dimension_field: LineEdit = panel.summary.get_child(3).get_child(1)
		m.cursor2d.position = dimension_field.get_global_rect().get_center()
		await harness._press()
		harness._ok("clicking the Z dimension arms face linking",panel.direct_link and panel.picking_axis == 2)
		var mid_edge := Vector3(-20,30,100) + tilt*10
		await harness._click_at(mid_edge)
		await harness._wait_confirm()
		await harness._wait_properties()
		harness._ok("dimension click links an edge midpoint without Apply",m.doc.ops.back().get("type","") == "fit" and m.doc.ops.back().get("id","").begins_with("ft") and m.doc.ops.back().get("face") is Dictionary and panel.data.boards.b1.fitted,m.doc.ops.back())
		var visible_box: AABB = m.pres.selection_view._sel_overlay.mesh.get_aabb()
		var actual := AABB(Main.m2g(m.pres.body_tris.b1[0]),Vector3.ZERO)
		for vertex in m.pres.body_tris.b1: actual = actual.expand(Main.m2g(vertex))
		harness._ok("selection tint follows resized stock",visible_box.is_equal_approx(actual),[visible_box,actual])
		m.undo()
		await harness._wait_confirm()
		await harness._wait_properties()
		dimension_field = panel.summary.get_child(3).get_child(1)
		m.cursor2d.position = dimension_field.get_global_rect().get_center()
		await harness._press()
		await harness._click_at(Vector3(-20,-10,100) + tilt*10)
		await harness._wait_confirm()
		await harness._wait_properties()
		harness._ok("dimension corner click commits the inferred face",m.doc.ops.back().get("type","") == "fit" and m.doc.ops.back().get("id","").begins_with("ft") and m.doc.ops.back().get("face") is Dictionary and panel.data.boards.b1.fitted,m.doc.ops.back())
	m.properties_panel.hide()
	await harness._fresh("edge_fit",fit_scene)
	await harness._view(Vector3(55,30,65), -32,-25,0.45)
	m.set_tool("push")
	await harness._click_at(Vector3(45,18,20))
	var face_interior := Vector3(-20,-10,100) + Vector3(tilt.z,0,-tilt.x)*60 + Vector3.UP*32 + tilt*10
	await harness._drag_to(face_interior,12)
	harness._ok("drag onto target face offers live fit",m.tools.push.state.get("edge_face_idx",-1)==5,[m.tools.push.tip(),m.pick(m.cursor2d.position),m.tools.push.state.get("body")])
	if m.tools.push.state.has("edge_fit"):        # I117: Tab toggles Conform/Keep shape; Option never changes end condition
		var before_mode: int = m.tools.push.state.edge_fit.fit_mode
		await harness._key(KEY_ALT)
		var alt_unchanged: bool = m.tools.push.state.edge_fit.fit_mode == before_mode
		await harness._key(KEY_TAB)
		var conformed: bool = m.tools.push.state.edge_fit.fit_mode == 1 and "Conform to" in m.tools.push.tip()
		await harness._key(KEY_TAB)
		harness._ok("Tab toggles Conform and Option leaves end condition alone", alt_unchanged and conformed
				and m.tools.push.state.edge_fit.fit_mode == before_mode, [before_mode, m.tools.push.tip()])
	var rail_midpoint := Vector3(-20,30,100) + tilt*10
	await harness._drag_to(rail_midpoint,12)
	harness._ok("push midpoint infers adjacent rail face",m.tools.push.state.get("snap","") == "midpoint" and m.tools.push.state.get("edge_face_idx",-1) == 5,m.tools.push.tip())
	var edge := Vector3(-20,10,100) + tilt*10
	await harness._drag_to(edge,12)
	var edge_tool = m.tools.push
	harness._ok("edge infers the rail top",edge_tool.state.get("edge_face_idx",-1)==5,[edge_tool.tip(),edge_tool.state.get("body"),edge_tool.state.get("n"),m.pres.stock_frames.keys(),m.infer.point(m.cursor2d.position,"")])
	if edge_tool.state.has("edge_fit"):
		var initial_face: Dictionary = edge_tool.state.edge_fit.face.duplicate(true)
		await harness._key(KEY_TAB)                       # Conform: the draft's end lies on the tilted rail
		harness._ok("Tab toggles Conform on the inferred face", edge_tool.state.edge_fit.fit_mode == 1 and "Conform to" in edge_tool.tip(), edge_tool.tip())
		await harness._shot("push_edge_inferred_face")
		await harness._press()
		var fit_id: String = m.doc.ops.back().get("id", "")
		harness._ok("face fit creates one draft and one wave",
				m.drafts_root.get_child_count() == 1 and m.pres.waves.op_waves.has(fit_id),
				[m.drafts_root.get_child_count(), m.pres.waves.op_waves.keys()])
		await harness._wait_confirm()
		harness._ok("edge fit saved in a single push",m.doc.ops.back().get("type","")=="fit"
				and m.doc.ops.back().get("face")==initial_face and m.pres.stock_frames.b1.fitted
				and m.doc.ops.back().get("fit_mode",-1) == 1 and "Slice at plane" in str(m.pres.stock_frames.b1.result),m.doc.ops.back())
		m.undo()
		await harness._wait_confirm()
		harness._ok("one Undo undoes face fit", not m.pres.stock_frames.b1.fitted, m.pres.stock_frames.b1)
	# All three incident planes are reachable for this small piece under a doubly tilted rail.
	var corner_scene := harness._plank(1,Vector3(-18,-18,0),Vector3(8,8,15))
	var corner_target := harness._plank(2,Vector3(0,0,150),Vector3(70,60,12))
	var corner_normal := Vector3(0.3,0.4,0.866).normalized()
	corner_target[0].plane.normal = Main.arr3(corner_normal)
	corner_target[0].plane.xdir = [1,0,0]
	corner_scene.append_array(corner_target)
	await harness._fresh("corner_fit",corner_scene)
	await harness._view(Vector3(5,5,75),-32,-25,0.42)
	m.set_tool("push")
	await harness._click_at(Vector3(-14,-14,15))
	await harness._drag_to(Vector3(0,0,150) + corner_normal*12,12)
	harness._ok("corner infers one face without Tab face cycling",edge_tool.state.get("snap","") == "endpoint" and edge_tool.state.has("edge_fit") and not edge_tool.state.has("options"),[edge_tool.state.get("body"),edge_tool.state.get("n"),edge_tool.state.get("snap"),edge_tool.tip()])
	if edge_tool.state.has("edge_fit"):
		var chosen_face: Dictionary = edge_tool.state.edge_fit.face.duplicate(true)
		await harness._press()
		await harness._wait_confirm()
		harness._ok("corner click commits its inferred face",m.pres.stock_frames.b1.fitted and m.doc.ops.back().get("type","") == "fit" and m.doc.ops.back().get("face") == chosen_face)
	# T60: Push/Pull edge-inference onto a fitted board B's fitted end creates A <- B <- C, and moving A updates both.
	var chain_scene := harness._plank(1, Vector3(-100, 0, 200), Vector3(120, 60, 20))
	chain_scene.append_array(harness._plank(2, Vector3(0, 0, 80), Vector3(80, 40, 20)))
	chain_scene.append_array(harness._plank(3, Vector3(100, 0, 0), Vector3(40, 40, 20)))
	chain_scene.append({"id": "fit_b2", "type": "fit", "body": "b2",
			"target_body": "b1", "axis": 2, "face": {"normal": [0, 0, -1], "point": [-100, 0, 200]}, "fit_mode": 0})
	await harness._fresh("chain_fit", chain_scene)
	await harness._view(Vector3(60, 20, 120), -35, -28, 0.65)
	m.set_tool("push")
	await harness._click_at(Vector3(120, 20, 20))
	await harness._drag_to(Vector3(55, 20, 200), 12)
	harness._ok("push onto fitted board end infers its fitted face",
			m.tools.push.state.get("edge_fit", {}).get("target_body", "") == "b2"
			and m.tools.push.state.get("edge_face_idx", -1) == 5,
			[m.tools.push.tip(), m.tools.push.state.get("edge_fit", {}), m.pres.stock_frames.get("b2", {})])
	if m.tools.push.state.has("edge_fit"):
		await harness._press()
		await harness._wait_confirm()
		harness._ok("chain push commits C tied to B",
				m.pres.stock_frames.b2.fitted and m.pres.stock_frames.b3.fitted
				and is_equal_approx(float(harness._bodies().b3.volume_mm3), 320000.0),
				[m.doc.ops.back(), harness._bodies().b3.volume_mm3])
		m.doc.ops.append({"id": "mv_chain_a", "type": "move", "targets": ["b1"], "vector": [0, 0, 40]})
		m.doc.sync()
		await harness._wait_confirm()
		harness._ok("moving A updates both B and C on screen",
				is_equal_approx(float(harness._bodies().b2.volume_mm3), 512000.0)
				and is_equal_approx(float(harness._bodies().b3.volume_mm3), 384000.0),
				[harness._bodies().b2.volume_mm3, harness._bodies().b3.volume_mm3])
	# T61: Option-copy a board to make a linked pair, link one copy to a target face via Push/Pull, move target -> both update.
	var linked_scene := harness._plank(1, Vector3.ZERO, Vector3(40, 40, 40))
	linked_scene.append_array(harness._plank(2, Vector3(-20, -20, 140), Vector3(220, 80, 20)))
	linked_scene.append({"id": "cp_linked", "type": "move", "targets": ["b1"], "vector": [100, 0, 0], "copy": true, "new_ids": ["b3"]})
	await harness._fresh("linked_fit", linked_scene)
	await harness._view(Vector3(70, 20, 80), -35, -25, 0.55)
	m.set_tool("push")
	await harness._click_at(Vector3(20, 20, 40))
	await harness._drag_to(Vector3(20, 20, 160), 12)
	harness._ok("push from linked copy infers target face",
			m.tools.push.state.get("edge_fit", {}).get("target_body", "") == "b2"
			and m.tools.push.state.get("edge_face_idx", -1) == 5,
			[m.tools.push.tip(), m.tools.push.state.get("edge_fit", {}), m.pres.stock_frames.get("b1", {})])
	if m.tools.push.state.has("edge_fit"):
		await harness._press()
		await harness._wait_confirm()
		harness._ok("linked copy fit updates both siblings on screen",
				m.pres.stock_frames.b1.fitted and m.pres.stock_frames.b3.fitted
				and is_equal_approx(float(harness._bodies().b1.volume_mm3), 256000.0)
				and is_equal_approx(float(harness._bodies().b3.volume_mm3), 256000.0),
				[harness._bodies().b1.volume_mm3, harness._bodies().b3.volume_mm3])
		m.doc.ops.append({"id": "mv_linked_target", "type": "move", "targets": ["b2"], "vector": [0, 0, 30]})
		m.doc.sync()
		await harness._wait_confirm()
		harness._ok("moving target updates both linked copies on screen",
				is_equal_approx(float(harness._bodies().b1.volume_mm3), 304000.0)
				and is_equal_approx(float(harness._bodies().b3.volume_mm3), 304000.0),
				[harness._bodies().b1.volume_mm3, harness._bodies().b3.volume_mm3])

		# T127: Upgraded Component Properties window + component context isolation.
		m.properties_panel.show()
		m.properties_panel.native_toggle.button_pressed = false
		m.sel.set_selection([harness.id("b1")])
		await harness._wait_properties()
		var p = m.properties_panel
		harness._ok("properties header shows label, linked subtitle, and Parametric badge",
				p.piece_title.text != "" and "Linked component (2 instances)" in p.piece_subtitle.text
				and p.parametric_badge.visible and not p.native_section.visible,
				[p.piece_title.text, p.piece_subtitle.text, p.parametric_badge.visible, p.native_section.visible])

		p.display({
			"body": "b_cut", "boards": {},
			"summary": {"label": "Cut board", "context": "Board", "parametric": false,
				"dimensions": [{"axis": 0, "label": "Length", "value_mm": 120.0, "editable": false, "linked": false, "target_label": "", "target_face": "", "offset_mm": 0.0}]},
			"objects": [{"name": "Cut", "label": "Cut board", "type": "Part::Cut", "fields": []}],
			"references": [],
		})
		harness._ok("cut board summary stays visible with read-only dimensions", p.summary.visible and p.summary.get_child_count() >= 2)

		m.sel.enter_context_of("b1")
		m._apply_context()
		var n_b1 = m.bodies_root.get_node_or_null("b1")
		var n_b3 = m.bodies_root.get_node_or_null("b3")
		var n_b2 = m.bodies_root.get_node_or_null("b2")
		harness._ok("component context isolates entered board, tints siblings, ghosts others",
				m.sel.context == "component:b1"
				and n_b1 != null and n_b1.material_override == null
				and n_b3 != null and n_b3.material_override == m.mat_sibling
				and n_b2 != null and n_b2.material_override == m.pres.selection_view.mat_ghost,
				[m.sel.context])
		m.sel.leave_context()
		m._apply_context()
	m.properties_panel.hide()

	await _compound_properties()
	await _polygon_properties()
	await _panel_values()
	await _mirrored_properties()
	await _assembly_position_properties()
	await _board_history()
	await _h599_shape_and_loose_drawings()
	await _h711_no_reentrant_property_edit()

	# T62: Properties "Pick face…" can tie a board to a circular board's planar face and updates when target moves.
	var cyl_scene := harness._plank(1, Vector3.ZERO, Vector3(40, 40, 20))
	cyl_scene.append({"id": "c1", "type": "circle", "plane": {"origin": [20, 20, 120], "normal": [0, 0, 1]}, "radius": 30.0})
	cyl_scene.append({"id": "cp1", "type": "new_board", "target": {"rect": "c1"}, "distance": 20.0, "body": "b2"})
	await harness._fresh("t62_cyl_fit", cyl_scene)
	m.set_tool("select")
	m.properties_panel.show()
	m.sel.set_selection([harness.id("b1")])
	await harness._wait_properties()
	await harness._view(Vector3(20, 20, 70), -32, -25, 0.5)
	var p62 = m.properties_panel
	p62.summary.get_child(3).get_child(-1).pressed.emit()
	await harness._click_at(Vector3(20, 20, 140))
	harness._ok("T62 Properties Pick face targets circular board planar face", not p62.pending.is_empty(), p62.result.text)
	if not p62.pending.is_empty():
		p62.apply_fit.pressed.emit()
		await harness._wait_confirm()
		await harness._wait_properties()
		harness._ok("T62 circular target fit applied", p62.data.boards.b1.fitted and is_equal_approx(float(harness._bodies().b1.volume_mm3), 224000.0), harness._bodies().b1.volume_mm3)
		m.doc.ops.append({"id": "mv_t62_cyl", "type": "move", "targets": ["b2"], "vector": [0, 0, 30]})
		m.doc.sync()
		await harness._wait_confirm()
		harness._ok("T62 moving circular target updates tied board on screen", is_equal_approx(float(harness._bodies().b1.volume_mm3), 272000.0), harness._bodies().b1.volume_mm3)
	m.properties_panel.hide()

	# T147: Picking a non-rectangular target's fitted end in Properties names the same face FreeCAD reports.
	var nonrect_fit_scene := harness._plank(1, Vector3.ZERO, Vector3(40, 40, 20))
	nonrect_fit_scene.append({"id": "c2", "type": "circle", "plane": {"origin": [20, 20, 120], "normal": [0, 0, 1]}, "radius": 30.0})
	nonrect_fit_scene.append({"id": "cp2", "type": "new_board", "target": {"rect": "c2"}, "distance": 20.0, "body": "b2"})
	nonrect_fit_scene.append_array(harness._plank(3, Vector3(120, 0, 200), Vector3(40, 40, 20)))
	nonrect_fit_scene.append({"id": "fit_b2", "type": "fit", "body": "b2",
			"target_body": "b3", "axis": 2, "face": {"normal": [0, 0, -1], "point": [120, 0, 200]}, "fit_mode": 0})
	await harness._fresh("t147_nonrect_fitted_end", nonrect_fit_scene)
	m.set_tool("select")
	m.properties_panel.show()
	m.sel.set_selection([harness.id("b1")])
	await harness._wait_properties()
	await harness._view(Vector3(20, 20, 100), -32, -25, 0.5)
	var p147 = m.properties_panel
	p147.summary.get_child(3).get_child(-1).pressed.emit()
	await harness._click_at(Vector3(20, 20, 200))
	var preview_text: String = p147.result.text
	harness._ok("T147 preview names non-rectangular target's fitted end as Face 2",
			not p147.pending.is_empty() and "Face 2 face" in preview_text, preview_text)
	if not p147.pending.is_empty():
		p147.apply_fit.pressed.emit()
		await harness._wait_confirm()
		await harness._wait_properties()
		harness._ok("T147 applied fit result names the same face FreeCAD reports",
				p147.data.boards.b1.fitted and "Face 2 face" in p147.data.boards.b1.result,
				[preview_text, p147.data.boards.b1.result])
	m.properties_panel.hide()

	# H199: commit_push shows normal rejections for missing stock frame and unmatched axis
	m.set_tool("push")
	var pt = m.tools.push
	var ops_before: int = m.doc.ops.size()
	pt.state = {"rect": "", "body": "no_such_board", "n": Vector3(0, 0, 1), "anchor": Vector3.ZERO}
	pt.commit_push(10.0, {"target_body": harness.id("b3"), "face": 4})
	harness._ok("H199 commit_push rejects missing stock frame with reason",
			m.doc.ops.size() == ops_before and m.rejections.reject_note == "Source has no extrudable stock"
			and m.ui_sync.text == "✗ rejected Source has no extrudable stock" and not pt.busy(),
			[m.rejections.reject_note, m.ui_sync.text])
	pt.state = {"rect": "", "body": harness.id("b1"), "n": Vector3(1, 1, 0).normalized(), "anchor": Vector3.ZERO}
	pt.commit_push(10.0, {"target_body": harness.id("b3"), "face": 4})
	harness._ok("H199 commit_push rejects unmatched axis with reason",
			m.doc.ops.size() == ops_before and m.rejections.reject_note == "Source face no longer matches the chosen dimension"
			and m.ui_sync.text == "✗ rejected Source face no longer matches the chosen dimension" and not pt.busy(),
			[m.rejections.reject_note, m.ui_sync.text])


func _compound_properties() -> void:
	var scene := harness._plank(1, Vector3.ZERO, Vector3(100, 50, 18))
	scene.append_array(harness._plank(2, Vector3(300, 0, 0), Vector3(100, 50, 18)))
	scene.append_array(harness._plank(3, Vector3(450, 0, 0), Vector3(100, 50, 18)))
	scene.append_array(harness._plank(4, Vector3(650, 0, 0), Vector3(100, 50, 18)))
	scene.append_array([
		{"id": "mv1", "type": "move", "targets": ["b1"], "vector": [0, 100, 0], "copy": true,
			"count": 5, "new_ids": ["b5", "b6", "b7", "b8", "b9"]},
		{"id": "a1op", "type": "make_assembly", "targets": ["b2", "b3"], "new_id": "a1", "name": "Frame"},
		{"id": "mv2", "type": "move", "targets": ["b4"], "vector": [0, 100, 0], "copy": true, "new_ids": ["b10"]},
	])
	await harness._fresh("compound_properties", scene)
	await harness._view(Vector3(375, 275, 18), 0, -80, 1.8)
	m.set_tool("select")
	var panel = m.properties_panel
	panel.show()
	for example in [
		[Vector3(50, 125, 18), "Array of 6", "Array of 6 Rectangular board", 550.0],
		[Vector3(340, 25, 18), "Assembly of 2", "Frame", 50.0],
		[Vector3(695, 25, 18), "Linked component (2 instances)", "Rectangular board", 150.0],
	]:
		await harness._click_at(example[0])
		await harness._wait_properties()
		var dims: Array = panel.data.get("summary", {}).get("dimensions", [])
		harness._ok("%s shows name and overall size with member fields hidden" % example[1],
			panel.piece_title.text == example[2] and panel.piece_subtitle.text == example[1]
			and panel.summary.visible and not panel.native_toggle.visible and not panel.ready_to_edit
			and dims.size() == 3 and is_equal_approx(float(dims[1].value_mm), example[3]), panel.data)
	await harness._double_click_at(Vector3(340, 25, 18))
	await harness._click_at(Vector3(340, 25, 18))
	await harness._wait_properties()
	await harness._frames(2)
	var overflow := _panel_overflow(panel)
	harness._ok("H290 board in an assembly fits the Properties panel width", overflow.is_empty(), overflow)
	await harness._shot("properties_assembly_board")
	await harness._key(KEY_ESCAPE)
	var member := Vector3(695, 25, 18)
	await harness._double_click_at(member)
	await harness._click_at(member)
	await harness._double_click_at(member)
	await harness._press()
	await harness._wait_properties()
	harness._ok("entering a component shows its member fields", panel.native_toggle.visible and panel.ready_to_edit)
	panel.hide()


func _panel_overflow(panel: Control) -> Array:
	var panel_rect := panel.get_global_rect()
	var view_rect := panel.get_viewport_rect()
	var overflow := []
	if panel_rect.end.x > view_rect.end.x + 0.5:
		overflow.append(["panel", panel_rect.end.x, view_rect.end.x])
	var stack: Array[Node] = [panel]
	while not stack.is_empty():
		var node: Node = stack.pop_back()
		if node is ScrollContainer and node.horizontal_scroll_mode != ScrollContainer.SCROLL_MODE_DISABLED:
			continue
		for child in node.get_children():
			if child is Control and child.is_visible_in_tree():
				var r: Rect2 = child.get_global_rect()
				if r.end.x > panel_rect.end.x + 0.5:
					overflow.append([child.name, r.end.x, panel_rect.end.x])
			stack.append(child)
	return overflow


func _polygon_properties() -> void:
	var scene := [
		{"id": "r1", "type": "polygon", "plane": {"origin": [0, 0, 0], "normal": [0, 0, 1]}, "radius": 40, "sides": 6},
		{"id": "pp1", "type": "new_board", "target": {"rect": "r1"}, "distance": 20, "body": "b1"},
	]
	await harness._fresh("polygon_properties", scene)
	await harness._view(Vector3(0, 0, 20), 0, -80, 0.3)
	m.set_tool("select")
	var panel = m.properties_panel
	panel.native_toggle.button_pressed = false
	panel.show()
	await harness._click_at(Vector3(0, 0, 20))
	await harness._wait_properties()
	var sketch_index := -1
	for i in panel.data.get("objects", []).size():
		if panel.data.objects[i].type == "Sketcher::SketchObject":
			sketch_index = i
			break
	var found_sketch: bool = panel.ready_to_edit and sketch_index >= 0
	harness._ok("H230 selecting a polygon board exposes its native sketch", found_sketch, panel.status.text)
	if not found_sketch:
		panel.hide()
		return
	# The long sketch label affects the native picker, while the board keeps its original name.
	var long_label := "Hexagonal outline at the end of the upper rail, with clearance for the two mounting blocks"
	panel.edit_requested.emit({"body": harness.id("b1"), "object": panel.data.objects[sketch_index].name,
		"property": "Label", "mode": "value", "value": long_label})
	await harness._wait_confirm()
	await harness._wait_properties()
	await harness._frames(2)
	harness._ok("H230 the native picker includes the long sketch label",
		panel.object_picker.get_item_text(sketch_index).begins_with(long_label))
	var closed_width: float = panel.size.x
	m.cursor2d.position = panel.native_toggle.get_global_rect().get_center()
	await harness._press()
	await harness._frames(2)
	var opened_width: float = panel.size.x
	var scroll: ScrollContainer = panel.native_scroll
	var toggle := panel.fields.get_child(-2) as Button
	var details := panel.fields.get_child(-1) as VBoxContainer
	scroll.ensure_control_visible(toggle)
	await harness._frames(2)
	await harness._shot("polygon_properties_closed")
	m.cursor2d.position = toggle.get_global_rect().get_center()
	await harness._press()
	await harness._frames(2)
	var first_row := details.get_child(0) as Control
	harness._ok("H230 clicking Other native properties brings the first row into view",
		toggle.button_pressed and first_row.is_visible_in_tree()
		and scroll.get_global_rect().encloses(first_row.get_global_rect()),
		[toggle.get_global_rect(), first_row.get_global_rect(), scroll.get_global_rect(), scroll.scroll_vertical])
	var details_width: float = panel.size.x
	harness._ok("H230 the visible Properties panel keeps its width with native rows open",
		panel.is_visible_in_tree() and details.is_visible_in_tree() and closed_width > 0.0
		and is_equal_approx(closed_width, opened_width) and is_equal_approx(closed_width, details_width),
		[closed_width, opened_width, details_width])
	await harness._shot("polygon_properties_open")
	panel.object_picker.select(sketch_index)
	panel.object_picker.item_selected.emit(sketch_index)
	await harness._frames(2)
	harness._ok("H230 selecting a long feature name keeps the panel width",
		panel.native_section.is_visible_in_tree() and is_equal_approx(closed_width, panel.size.x),
		[closed_width, panel.size.x])
	panel.hide()


func _value(panel, key: String) -> Dictionary:
	for section in panel.data.get("summary", {}).get("values", []):
		for entry in section.fields:
			if "%s/%s" % [section.key, entry.key] == key: return entry
	return {}


func _input_of(panel, key: String) -> LineEdit:
	var row = panel.values_box.find_child("value_" + key.replace(".", "_"), true, false)
	return row.get_node("input") if row != null else null


func _width(bid: String) -> float:
	var box: Array = harness._bbox(harness.id(bid))
	return box[3] - box[0] if box.size() == 6 else -1.0


func _panel_values() -> void:
	# H285 (T181): the whole array's values, a copy's and its prism's, each written back as one undoable op.
	var scene := [
		{"id": "r1", "type": "polygon", "plane": {"origin": [0, 0, 0], "normal": [0, 0, 1]}, "radius": 40, "sides": 6},
		{"id": "pp1", "type": "new_board", "target": {"rect": "r1"}, "distance": 20, "body": "b1"},
		{"id": "r2", "type": "rect", "plane": {"on": {"body": "b1", "normal": [0, 0, 1], "point": [-5, -5, 20]}}, "size": [10, 10]},
		{"id": "pp2", "type": "push_pull", "target": {"rect": "r2"}, "distance": -20, "through": true},
		{"id": "mv1", "type": "move", "targets": ["b1"], "vector": [100, 0, 0], "copy": true, "count": 3,
			"new_ids": ["b2", "b3", "b4"]},
	]
	await harness._fresh("panel_values", scene)
	await harness._view(Vector3(150, 0, 20), 0, -80, 1.2)
	m.set_tool("select")
	var panel = m.properties_panel
	panel.native_toggle.button_pressed = false
	panel.show()
	await harness._click_at(Vector3(100, 25, 20))
	await harness._wait_properties()
	var span := _input_of(panel, "span.x")
	var feature = panel.values_box.find_child("section_feature1", true, false)
	harness._ok("H285 the whole array shows Number, Offset and a greyed Span from the offset",
		_input_of(panel, "number") != null and _input_of(panel, "number").text == "4"
		and _input_of(panel, "offset.x").text == panel._format_mm(100.0)
		and span != null and span.text == panel._format_mm(300.0) and span.get_node_or_null("dashed") != null
		and "3 ×" in str(panel.values_box.find_child("source_span_x", true, false).text),
		panel.data.get("summary", {}).get("values", []))
	harness._ok("H285 the array lists the member's hexagon and pull, its hole folded behind its label",
		_input_of(panel, "shape.radius").text == panel._format_mm(40.0)
		and _input_of(panel, "pull.length").text == panel._format_mm(20.0)
		and feature != null and not feature.get_node("fold").button_pressed and "Rectangle and cut" in feature.get_node("fold").text
		and panel.shared_note.text == "Changes here change all 4", panel.shared_note.text)
	await harness._shot("panel_values_array")
	panel.submit_value(_value(panel, "shape/shape.radius"), "50")
	await harness._wait_confirm()
	await harness._wait_properties()
	harness._ok("H285 the member's radius, typed with the whole array selected, changes all four in one op",
		m.doc.ops.back().type == "property_edit" and ["b1", "b2", "b3", "b4"].all(func(b): return is_equal_approx(_width(b), 100.0)),
		[_width("b1"), _width("b4"), m.doc.ops.back()])
	m.undo()
	await harness._wait_confirm()
	await harness._wait_properties()
	harness._ok("H285 undo puts the radius back on all four", ["b1", "b4"].all(func(b): return is_equal_approx(_width(b), 80.0)))
	panel.submit_value(_value(panel, "array/span.x"), "600")
	await harness._wait_confirm()
	await harness._wait_properties()
	harness._ok("H285 typing the calculated span works out the offset",
		_input_of(panel, "offset.x").text == panel._format_mm(200.0)
		and is_equal_approx(harness._bbox(harness.id("b4"))[0] - harness._bbox(harness.id("b1"))[0], 600.0),
		[_input_of(panel, "offset.x").text, harness._bbox(harness.id("b4"))])
	m.undo()
	await harness._wait_confirm()
	await harness._wait_properties()
	var first: Node = panel.values_box.find_child("section_position", true, false)
	var select_first: Button = null
	for child in first.get_child(-1).get_children():
		if child is Button: select_first = child
	harness._ok("H285 the row's panel offers Select Board 1", select_first != null and select_first.text.begins_with("Select "))
	if select_first != null: select_first.pressed.emit()
	await harness._wait_properties()
	feature = panel.values_box.find_child("section_feature1", true, false)
	harness._ok("H285 Select Board 1 enters the row and shows the prism's values in full",
		m.sel.selection == [harness.id("b1")] and m.sel.context != "" and not panel.data.get("objects", []).is_empty()
		and feature != null and feature.get_node("fold").button_pressed
		and _input_of(panel, "feature1.x") != null and _input_of(panel, "feature1.depth").get_node_or_null("dashed") != null,
		[m.sel.selection, m.sel.context])
	await harness._shot("panel_values_prism")
	m.sel.set_selection([harness.id("b2")])
	await harness._wait_properties()
	var radius := _input_of(panel, "shape.radius")
	radius.mouse_entered.emit()
	harness._ok("A station previews all four boards before a shared edit", panel.affected_boards.size() == 4
		and m.pres.selection_view._sibling_overlay.mesh != null and "all 4 copies" in panel.shared_note.text)
	radius.mouse_exited.emit()
	harness._ok("Leaving the field clears the preview", panel.affected_boards.is_empty())
	_step_button(1).pressed.emit()
	await _settle()
	harness._ok("Clicking a station's first step removes the cut from all four copies", _green_at() == [1]
		and ["b1", "b2", "b3", "b4"].all(func(b): return is_equal_approx(float(harness._bodies()[b].volume_mm3), 48000.0 * sqrt(3.0))))
	m.undo()
	await _settle()
	harness._ok("Undo restores the station's cut step", _green_at() == [2])
	var y := _input_of(panel, "position.y")
	harness._ok("H285 a copy's position is greyed: it comes from the row",
		y != null and y.editable and y.get_node_or_null("dashed") != null
		and str(panel.values_box.find_child("source_position_y", true, false).text) == "from the row")
	await harness._shot("panel_values_copy")
	panel.submit_value(_value(panel, "position/position.y"), "250")
	await harness._wait_confirm()
	await harness._wait_properties()
	harness._ok("H285 typing a copy's position moves its station in one move",
		m.doc.ops.back().type == "move" and m.doc.ops.back().get("detach", false)
		and is_equal_approx(harness._bbox(harness.id("b2"))[1], harness._bbox(harness.id("b1"))[1] + 250.0),
		[m.doc.ops.back(), harness._bbox(harness.id("b2"))])
	m.undo()
	await harness._wait_confirm()
	await harness._wait_properties()
	var buttons := []
	for child in panel.values_box.find_child("section_position", true, false).get_child(-1).get_children():
		if child is Button: buttons.append(child)
	harness._ok("H285 a copy offers Take out of the row and Select the row",
		buttons.map(func(b): return b.text) == ["Take out of the row", "Select the row"], buttons.map(func(b): return b.text))
	if buttons.size() == 2: buttons[1].pressed.emit()
	await harness._wait_properties()
	harness._ok("H285 Select the row selects the whole row again",
		m.sel.selection.size() == 4 and _input_of(panel, "number") != null, m.sel.selection)
	# H292 (T237): Number typed in the panel adds copies at the end of the row in one op, and undo takes them back.
	var ops_before: int = m.doc.ops.size()
	panel.submit_value(_value(panel, "array/number"), "6")
	var drafted: Dictionary = m.pres.draft_layer.bodies.get(m.doc.ops.back().id, {})
	var new_ids: Array = m.doc.ops.back().get("new_ids", [])
	harness._ok("T280 typing Number 6 drafts the two new copies before FreeCAD answers",
		m.doc.ops.back().type == "array_number" and new_ids.size() == 2
		and new_ids.all(func(b): return drafted.has(b)), [drafted.keys(), new_ids])
	var draft_boxes := {}
	for b in drafted:
		var box := AABB(drafted[b].tris[0], Vector3.ZERO)
		for p in drafted[b].tris: box = box.expand(p)
		draft_boxes[b] = [snappedf(box.position.x, 0.01), snappedf(box.position.y, 0.01), snappedf(box.position.z, 0.01),
			snappedf(box.end.x, 0.01), snappedf(box.end.y, 0.01), snappedf(box.end.z, 0.01)]
	await harness._wait_confirm()
	await harness._wait_properties()
	var made: Array = m.doc.ops.back().get("new_ids", [])
	harness._ok("T280 the drafted copies stand where FreeCAD puts them",
		made.all(func(b): return draft_boxes.get(b, []) == harness._bbox(b)),
		[draft_boxes, made.map(func(b): return harness._bbox(b))])
	harness._ok("H292 typing Number 6 adds two copies at the end of the row in one op",
		m.doc.ops.size() == ops_before + 1 and m.doc.ops.back().type == "array_number" and made.size() == 2
		and harness._bodies().size() == 6
		and is_equal_approx(harness._bbox(made[1])[0] - harness._bbox(harness.id("b1"))[0], 500.0)
		and _input_of(panel, "number") != null and _input_of(panel, "number").text == "6",
		[m.doc.ops.back(), harness._bodies().keys()])
	m.undo()
	await harness._wait_confirm()
	await harness._wait_properties()
	harness._ok("H292 undo takes the added copies back", harness._bodies().size() == 4, harness._bodies().keys())
	panel.hide()


func _mirrored_properties() -> void:
	var scene: Array = JSON.parse_string(FileAccess.get_file_as_string("res://tests/quick/mirrored_table_legs.json"))
	await harness._fresh("mirrored_table_properties", scene)
	m.set_tool("select")
	var panel = m.properties_panel
	panel.show()
	m.sel.set_selection(["b2", "b3"])
	await harness._wait_properties()
	var width := _input_of(panel, "shape.width")
	harness._ok("The table's selected leg pair shows width, position and shared history",
		width != null and width.editable and _input_of(panel, "position.y") != null and _green_at() == [1]
		and "both boards" in panel.shared_note.text, panel.data.get("summary", {}))
	if width != null:
		await harness._type_in_field(width, "90 mm")
		await _settle()
		harness._ok("Return in the pair's Width box widens both legs to 90 mm",
			is_equal_approx(_width("b2"), 90.0) and is_equal_approx(_width("b3"), 90.0))
		m.undo()
		await _settle()
		harness._ok("Undo restores the table leg widths", is_equal_approx(_width("b2"), 76.2)
			and is_equal_approx(_width("b3"), 76.2))
	panel.hide()


func _assembly_position_properties() -> void:
	"""H567: Assembly and mixed-definition Mirrored selections expose editable Position X/Y/Z."""
	var scene := harness._plank(1, Vector3(0, 0, 0), Vector3(100, 40, 20))
	scene.append_array(harness._plank(2, Vector3(120, 0, 0), Vector3(60, 30, 10)))
	scene.append({"id": "a1op", "type": "make_assembly", "targets": ["b1", "b2"], "new_id": "a1", "name": "Mixed Frame"})
	await harness._fresh("h567_assembly_position", scene)
	m.set_tool("select")
	var panel = m.properties_panel
	panel.show()
	m.sel.set_selection([harness.id("b1"), harness.id("b2")])
	await harness._wait_properties()
	var pos_x := _input_of(panel, "position.x")
	harness._ok("H567 assembly selection exposes editable Position X", pos_x != null and pos_x.editable, panel.data.get("summary", {}))
	if pos_x != null:
		var b1_x: float = harness._bbox(harness.id("b1"))[0]
		var b2_x: float = harness._bbox(harness.id("b2"))[0]
		var cur_x: float = panel.data.summary.values[0].fields[0].value
		await harness._type_in_field(pos_x, "%.2f mm" % (cur_x + 25.0))
		await _settle()
		harness._ok("H567 editing assembly Position X moves all members together",
			is_equal_approx(float(harness._bbox(harness.id("b1"))[0]), b1_x + 25.0)
			and is_equal_approx(float(harness._bbox(harness.id("b2"))[0]), b2_x + 25.0),
			[harness._bbox(harness.id("b1"))[0], harness._bbox(harness.id("b2"))[0], b1_x, b2_x])
		m.undo()
		await _settle()
		harness._ok("H567 undo restores assembly members",
			is_equal_approx(float(harness._bbox(harness.id("b1"))[0]), b1_x)
			and is_equal_approx(float(harness._bbox(harness.id("b2"))[0]), b2_x))
	var mir_scene := harness._plank(1, Vector3(0, 0, 0), Vector3(100, 40, 20))
	mir_scene.append_array(harness._plank(2, Vector3(120, 0, 0), Vector3(60, 30, 10)))
	mir_scene.append_array([   # T347: a cut in Board 1 after Board 2 was made, for the Group history
		{"id": "t347_r", "type": "rect", "plane": {"on": {"body": "b1", "normal": [0, 0, 1], "point": [50, 20, 20]}},
			"corner": [-10, -10], "size": [20, 20]},
		{"id": "t347_cut", "type": "push_pull", "target": {"rect": "t347_r"}, "distance": -5}])
	mir_scene.append({
		"id": "m1op", "type": "mirror", "targets": ["b1", "b2"],
		"plane": {"point": [0, 100, 0], "normal": [0, 1, 0]}, "new_ids": ["b3", "b4"], "group": "am",
	})
	await harness._fresh("h567_mixed_mirror_position", mir_scene)
	m.set_tool("select")
	panel.show()
	m.sel.set_selection([harness.id("b1"), harness.id("b2"), harness.id("b3"), harness.id("b4")])
	await harness._wait_properties()
	var pos_z := _input_of(panel, "position.z")
	harness._ok("H567 mixed-definition Mirrored group exposes editable Position Z", pos_z != null and pos_z.editable, panel.data.get("summary", {}))
	if pos_z != null:
		var z_before := [harness._bbox(harness.id("b1"))[2], harness._bbox(harness.id("b2"))[2], harness._bbox(harness.id("b3"))[2], harness._bbox(harness.id("b4"))[2]]
		var cur_z: float = panel.data.summary.values[0].fields[2].value
		await harness._type_in_field(pos_z, "%.2f mm" % (cur_z + 15.0))
		await _settle()
		var z_after := [harness._bbox(harness.id("b1"))[2], harness._bbox(harness.id("b2"))[2], harness._bbox(harness.id("b3"))[2], harness._bbox(harness.id("b4"))[2]]
		harness._ok("H567 editing mixed Mirrored Position Z moves all 4 members",
			range(4).all(func(i): return is_equal_approx(float(z_after[i]), float(z_before[i]) + 15.0)),
			[z_before, z_after])
		m.undo()
		await _settle()
	# T347: the group's history is the board's clickable list, over both boards' steps in the order they were made.
	harness._ok("T347 the mirrored group shows a clickable Group history of both boards' steps",
		panel.history_box.visible and not panel.history_scroll.visible and panel.history_steps.get_child_count() == 3
		and _history_title() == "Group history (Step 3 of 3)" and _green_at() == [3]
		and _step_button(1).tooltip_text != _step_button(2).tooltip_text, [_history_title(), _green_at()])
	harness._ok("T347 the group's title names its boards, not their IDs",
		panel.piece_title.text.begins_with("Mirrored ") and not panel.piece_title.text.contains("b1"), panel.piece_title.text)
	var cut_len := harness._bbox(harness.id("b1"))
	var tips_before := _tips().size()
	_step_button(1).pressed.emit()
	harness._ok("T347 a click on Board 1's first step shows the step before the cut at once: the last one that leaves the group so",
		_green_at() == [2], _green_at())
	var click: Dictionary = _tips().back() if _tips().size() > tips_before else {}
	harness._ok("T347 the click is one set_board_tip naming where each board goes",
		not click.is_empty() and int(click.get("members", {}).get(harness.id("b1"), 0)) == 1
		and int(click.get("members", {}).get(harness.id("b2"), 0)) == 1, click)
	var said: Dictionary = m.ui.model_history_panel.action_label(click, {}) if not click.is_empty() else {}
	harness._ok("T347 the Model history names a group click as the group's step, over both boards",
		said.get("text", "").contains("2 objects") and said.get("value", "") == "Group step 2", said)
	await _settle()
	await _wave_done()
	harness._ok("T347 FreeCAD agrees: the group is at step 2 with the cut gone", _history_title() == "Group history (Step 2 of 3)"
		and _solid_green_at() == [2], [_history_title(), _solid_green_at(), cut_len])
	m.undo()
	await _settle()
	harness._ok("T347 undo puts the group back at its last step", _history_title() == "Group history (Step 3 of 3)",
		_history_title())
	panel.hide()
func _tips() -> Array:
	return m.doc.ops.filter(func(op): return op.get("type", "") == "set_board_tip")


func _history_title() -> String:
	return m.properties_panel.history_title.text


func _settle() -> void:
	await harness._wait_confirm()
	await harness._wait_properties()


func _contrast(a: Color, b: Color) -> float:
	"""WCAG contrast ratio, as tools/check_icon_contrast.py works it out (3:1 is its bar)."""
	var la := a.srgb_to_linear().get_luminance()
	var lb := b.srgb_to_linear().get_luminance()
	return (maxf(la, lb) + 0.05) / (minf(la, lb) + 0.05)


func _step_button(i: int) -> Button:
	return m.properties_panel.history_steps.get_child(i - 1) as Button


func _green_at() -> Array:
	"""Which step buttons are green (the step on show)."""
	var out := []
	for b in m.properties_panel.history_steps.get_children():
		if b.get_meta("shown", false) and ((b.get_theme_stylebox("normal") as StyleBoxFlat).bg_color == Palette.SHOWN_STEP
				or b.get_meta("wave", "") in ["pending", "ok"]):   # H425: or its wave is running toward green
			out.append(b.get_index() + 1)
	return out


func _solid_green_at() -> Array:
	"""Which step buttons are filled green with no wave left on them."""
	var out := []
	for b in m.properties_panel.history_steps.get_children():
		if (b.get_theme_stylebox("normal") as StyleBoxFlat).bg_color == Palette.SHOWN_STEP and b.get_node_or_null("wave") == null:
			out.append(b.get_index() + 1)
	return out


func _wave_done() -> void:
	await harness._wait_until(func(): return m.properties_panel.step_wave.is_empty(), 5000, "the step button's wave finishes")
	await harness._frames(2)


func _at_step() -> int:
	return int(m.properties_panel.data.get("summary", {}).get("step", 0))


func _select(alias: String) -> void:
	m.sel.set_selection([harness.id(alias)])
	await harness._wait_properties()


func _board_history() -> void:
	"""A plank with a circle cut and two square cuts: four shape steps, as a row of step buttons (H424). A click moves
	the green at once; while the board stays selected each click is its own Undo step, and leaving the board makes
	them one (U06); a cut made while back is its own step, and the clicks before it stay separate."""
	var scene := harness._plank(1, Vector3.ZERO, Vector3(100, 60, 20))
	scene.append({"id": "c1", "type": "circle", "plane": {"on": {"body": "b1", "normal": [0, 0, 1], "point": [50, 30, 20]}}, "radius": 12.0})
	scene.append({"id": "pc1", "type": "push_pull", "target": {"rect": "c1"}, "distance": -10.0})
	scene.append({"id": "q2", "type": "rect", "plane": {"on": {"body": "b1", "normal": [0, 0, 1], "point": [5, 5, 20]}}, "size": [10, 10]})
	scene.append({"id": "pc2", "type": "push_pull", "target": {"rect": "q2"}, "distance": -5.0})
	scene.append({"id": "q3", "type": "rect", "plane": {"on": {"body": "b1", "normal": [0, 0, 1], "point": [80, 40, 20]}}, "size": [10, 10]})
	scene.append({"id": "pc3", "type": "push_pull", "target": {"rect": "q3"}, "distance": -3.0})
	scene.append_array(harness._plank(2, Vector3(0, 100, 0), Vector3(50, 30, 20)))
	await harness._fresh("board_history", scene)
	var panel = m.properties_panel
	panel.show()
	await _select("b1")
	var plain := 100.0 * 60.0 * 20.0
	var hole := PI * 12.0 * 12.0 * 10.0
	var finished := plain - hole - 800.0
	var steps: Array = panel.data.get("summary", {}).get("steps", [])
	harness._ok("Board history lists the board's four shape steps as a row of buttons", panel.history_box.visible and steps.size() == 4
		and steps.map(func(s): return s.label) == ["Rectangle & Pull", "Circle cut", "Rectangle cut", "Rectangle cut"]
		and panel.history_steps.get_child_count() == 4 and _step_button(2).text == "Circle cut", steps)
	harness._ok("at the last step: Step 4 of 4, it is green, no notice", _history_title() == "Board history (Step 4 of 4)"
		and _green_at() == [4] and not panel.history_notice.visible, [_history_title(), _green_at()])
	var sum: Dictionary = panel.data.summary
	var names := {}
	var own_rename = sum.get("rename")
	for kind in ["row", "component", "assembly", "mirror"]:
		sum.rename = {"kind": kind, "object_id": "b1"}
		names[kind] = panel.history_name()
	sum.rename = own_rename
	harness._ok("the block is named by what's selected: Array, Component, Group history, else the kind's own (H438)",
		names == {"row": "Array history", "component": "Component history", "assembly": "Group history",
			"mirror": "Mirror history"} and panel.history_name() == "Board history", names)
	harness._ok("a step's detail is in its tooltip", _step_button(2).tooltip_text.begins_with("2. Circle cut"), _step_button(2).tooltip_text)
	harness._ok("the breadcrumb gives way to the Board history block", not panel.history_scroll.visible)
	harness._ok("white text on the green passes 3:1, and the green stands out on light and dark panels (H424)",
		_contrast(Color.WHITE, Palette.SHOWN_STEP) >= 3.0 and _contrast(Palette.SHOWN_STEP, Color(0.93, 0.93, 0.94)) >= 3.0
		and _contrast(Palette.SHOWN_STEP, Color(0.17, 0.17, 0.18)) >= 3.0,
		[_contrast(Color.WHITE, Palette.SHOWN_STEP), _contrast(Palette.SHOWN_STEP, Color(0.93, 0.93, 0.94)),
		_contrast(Palette.SHOWN_STEP, Color(0.17, 0.17, 0.18))])
	await harness._shot("history_latest")
	# H425: the click's wave. Click 3: amber at once, then green when FreeCAD answers; back to 4, leave, come back.
	_step_button(3).pressed.emit()
	var look: Dictionary = panel.wave_look()
	harness._ok("the click starts the wave on that button at once: amber front, green behind, FreeCAD not yet answered (H425)",
		look.get("state") == "pending" and look.get("front") == panel.amber and look.get("fill") == Palette.SHOWN_STEP
		and _step_button(3).get_node_or_null("wave") != null and _step_button(3).get_meta("wave") == "pending" and m.doc.requests.in_flight
		and (_step_button(3).get_theme_stylebox("normal") as StyleBoxFlat).bg_color.a == 0.0, [look, m.doc.requests.in_flight])
	await harness._frames(6)
	await harness._shot("history_wave_mid")
	var face := _step_button(3).get_node_or_null("wave")
	var r := float((_step_button(3).get_theme_stylebox("normal") as StyleBoxFlat).corner_radius_top_left)
	harness._ok("the wave is cut to the button's rounded corners: its radius is the button's StyleBox radius, and the corner pulls in by that much",
		face != null and r > 0.0 and is_equal_approx(panel._button_radius(face), r) and is_equal_approx(panel._round_inset(0.0, r), r)
		and is_zero_approx(panel._round_inset(r, r)) and is_zero_approx(panel._round_inset(r * 3.0, r)), [r])
	var held: float = panel.wave_look().get("at", 0.0)
	harness._ok("…and its front runs onto the button and holds short of the end while FreeCAD works",
		panel.wave_look().get("state") != "pending" or (held > 0.0 and held <= Waves.HOLD + 0.05), held)
	await _settle()
	await _wave_done()
	harness._ok("FreeCAD's answer finishes the wave: the button is plain green", _solid_green_at() == [3] and _at_step() == 3,
		[_solid_green_at(), _at_step()])
	_step_button(4).pressed.emit()
	await _settle()
	await _wave_done()
	await _select("b2")
	await _select("b1")
	harness._ok("there and back again leaves nothing to undo", _tips().is_empty(), _tips())
	var base := m.doc.ops.size()

	# Click 3, 2, 1 without waiting: the green moves at once each time, and each click is its own op.
	_step_button(3).pressed.emit()
	harness._ok("a click moves the green at once (before FreeCAD answers); later steps grey", _history_title() == "Board history (Step 3 of 4)"
		and _green_at() == [3] and _step_button(4).get_meta("later") and _step_button(4).get_theme_color("font_color") == Color(0.55, 0.55, 0.6)
		and panel.history_notice.visible and "new cuts will insert before Rectangle cut" in panel.history_notice.text,
		[_history_title(), _green_at(), panel.history_notice.text])
	_step_button(2).pressed.emit()
	_step_button(1).pressed.emit()
	harness._ok("three clicks are three set_board_tips, each from where the last left off (U06)", _tips().size() == 3
		and m.doc.ops.size() == base + 3 and _tips().map(func(t): return [int(t.prev_step), int(t.step)]) == [[4, 3], [3, 2], [2, 1]], _tips())
	await _settle()
	var b1: Dictionary = harness._bodies().get("b1", {})
	harness._ok("the board shows step 1, with a ghost of the finished board", absf(float(b1.get("volume_mm3", 0)) - plain) < 1.0
		and str(b1.get("ghost", "")) != "" and m.pres.ghost_layer.ghosts.size() == 1 and _green_at() == [1], [b1.get("volume_mm3"), _green_at()])
	await harness._view(Vector3(50, 30, 10), -32, -35, 0.25)
	await harness._shot("history_step1")

	# ⌘Z inside the board walks back the clicks: 2, then 3, then 4.
	var walked := []
	for want in [2, 3, 4]:
		m.undo()
		var at_once := _green_at()
		await _settle()
		walked.append([at_once, _at_step()])
	harness._ok("⌘Z in the board walks back each click, the green first: 2, 3, 4", walked == [[[2], 2], [[3], 3], [[4], 4]]
		and _tips().is_empty() and absf(float(harness._bodies().b1.volume_mm3) - finished) < 1.0, walked)

	# Click 3, 2, 1, then select another board: one Undo step puts the first board back at 4.
	for i in [3, 2, 1]: _step_button(i).pressed.emit()
	await _settle()
	var before_clicks: Dictionary = m.doc.ops[base - 1]
	await _select("b2")
	harness._ok("leaving the board makes its clicks one action, 4 -> 1 (U06)", _tips().size() == 1 and m.doc.ops.size() == base + 1
		and int(_tips()[0].prev_step) == 4 and int(_tips()[0].step) == 1, _tips())
	await _settle()
	harness._ok("the board stays at the last step clicked", absf(float(harness._bodies().b1.volume_mm3) - plain) < 1.0,
		harness._bodies().b1.volume_mm3)
	m.undo()
	await _settle()
	harness._ok("one ⌘Z after leaving puts the board back at 4", _tips().is_empty()
		and absf(float(harness._bodies().b1.volume_mm3) - finished) < 1.0, harness._bodies().b1.volume_mm3)
	m.undo()
	harness._ok("the next ⌘Z takes back what came before, not a click", m.doc.ops.size() == base - 1
		and not m.doc.ops.has(before_clicks) and before_clicks.type != "set_board_tip", [m.doc.ops.size() - base, before_clicks.type])
	m.redo()
	m.redo()
	await _settle()
	harness._ok("redo after the merged undo puts the board back at the last clicked step", _tips().size() == 1
		and absf(float(harness._bodies().b1.volume_mm3) - plain) < 1.0, harness._bodies().b1.volume_mm3)

	# A new visit's clicks don't join the last visit's action.
	await _select("b1")
	_step_button(4).pressed.emit()
	await _select("b2")
	harness._ok("a second visit's clicks are their own action", _tips().map(func(t): return [int(t.prev_step), int(t.step)]) == [[4, 1], [1, 4]],
		_tips())
	m.undo()
	m.undo()
	await _settle()
	harness._ok("…and two ⌘Z leave the board as it was", _tips().is_empty() and m.doc.ops.size() == base
		and absf(float(harness._bodies().b1.volume_mm3) - finished) < 1.0, m.doc.ops.size() - base)

	# Click 2 then 4, leave: back where it began, nothing to undo.
	await _select("b1")
	_step_button(2).pressed.emit()
	_step_button(4).pressed.emit()
	await _select("b2")
	harness._ok("clicks that end where they began leave nothing to undo", _tips().is_empty() and m.doc.ops.size() == base, _tips())
	await _settle()

	# Click 2, make a cut, click 1, leave: Undo takes the click, the cut, then the click before it.
	await _select("b1")
	_step_button(2).pressed.emit()
	await _settle()
	var drawn: Dictionary = m.doc.add_op("rect", {"plane": {"on": {"body": "b1", "normal": [0, 0, 1], "point": [60, 45, 20]}}, "size": [10, 10]}, false)
	m.doc.add_op("push_pull", {"target": {"rect": drawn.id}, "distance": -5.0})
	await _settle()
	steps = panel.data.summary.get("steps", [])
	harness._ok("a cut made at step 2 goes in as step 3 of 5", steps.size() == 5 and _at_step() == 3
		and _history_title() == "Board history (Step 3 of 5)", [_at_step(), steps.size()])
	_step_button(1).pressed.emit()
	await _select("b2")
	var kinds: Array = m.doc.ops.slice(base).map(func(o): return o.type)
	harness._ok("a cut splits the clicks: nothing merges across it", kinds == ["set_board_tip", "rect", "push_pull", "set_board_tip"], kinds)
	await _select("b1")
	m.undo()
	await _settle()
	harness._ok("⌘Z: the click after the cut (back at 3 of 5)", _at_step() == 3 and m.doc.ops.size() == base + 3, _at_step())
	m.undo()
	m.undo()
	await _settle()
	harness._ok("⌘Z: the cut (2 of 4)", _at_step() == 2 and m.doc.ops.size() == base + 1, _at_step())
	m.undo()
	await _settle()
	harness._ok("⌘Z: the click before the cut (4 of 4)", _at_step() == 4 and m.doc.ops.size() == base, _at_step())

	# H425: click 3, click 2, cut, click 1, leave: the clicks before the cut become one action when the cut goes in.
	_step_button(3).pressed.emit()
	_step_button(2).pressed.emit()
	await _settle()
	drawn = m.doc.add_op("rect", {"plane": {"on": {"body": "b1", "normal": [0, 0, 1], "point": [60, 45, 20]}}, "size": [10, 10]}, false)
	harness._ok("the cut's first op merges the clicks before it into one, 4 -> 2 (H425)",
		_tips().map(func(t): return [int(t.prev_step), int(t.step)]) == [[4, 2]] and m.doc.ops.size() == base + 2, _tips())
	m.doc.add_op("push_pull", {"target": {"rect": drawn.id}, "distance": -5.0})
	await _settle()
	await _wave_done()
	_step_button(1).pressed.emit()
	await _select("b2")
	kinds = m.doc.ops.slice(base).map(func(o): return o.type)
	harness._ok("click 3, click 2, cut, click 1, leave: one click action, the cut, one click action", kinds
		== ["set_board_tip", "rect", "push_pull", "set_board_tip"] and _tips().map(func(t): return [int(t.prev_step), int(t.step)])
		== [[4, 2], [3, 1]], [kinds, _tips()])
	await _select("b1")
	m.undo()
	await _settle()
	harness._ok("⌘Z: click 1 (back at 3 of 5)", _at_step() == 3 and m.doc.ops.size() == base + 3, _at_step())
	m.undo()
	m.undo()
	await _settle()
	harness._ok("⌘Z: the cut (2 of 4)", _at_step() == 2 and m.doc.ops.size() == base + 1, _at_step())
	m.undo()
	await _settle()
	harness._ok("⌘Z: the clicks 4 -> 2 in one (4 of 4)", _at_step() == 4 and m.doc.ops.size() == base, _at_step())
	await _board_history_refused()
	await _board_history_apply()
	await _step_line()
	await _board_history_bake()
	panel.hide()


const STEP_LABELS := ["Rectangle & Pull", "Circle cut", "Rectangle cut", "Fillet", "Hole", "Chamfer", "Rectangle cut"]


func _show_steps(panel, n: int, at: int) -> void:
	"""The step buttons for `n` made-up steps, shown at `at` (only the buttons and their line are looked at)."""
	var steps := []
	for i in n: steps.append({"label": STEP_LABELS[i % STEP_LABELS.size()], "feature": "none%d" % i})
	panel.data.summary.steps = steps
	panel.data.summary.step = at
	panel._fill_history()
	await harness._frames(2)


func _rows(panel) -> Array:
	"""The step buttons' row tops, top to bottom."""
	var tops := []
	for b in panel.history_steps.get_children():
		if not int(b.position.y) in tops: tops.append(int(b.position.y))
	return tops


func _line_through_buttons(panel) -> String:
	"""'' if the step line passes through every button's left then right middle, in step order; else what's wrong."""
	var pts: PackedVector2Array = panel.step_line_points()
	var at := -1
	for b in panel.history_steps.get_children():
		var r: Rect2 = b.get_rect()
		for p in [Vector2(r.position.x, r.get_center().y), Vector2(r.end.x, r.get_center().y)]:
			var k := -1
			for j in range(at + 1, pts.size()):
				if pts[j].distance_to(p) < 0.5: k = j; break
			if k < 0: return "%s: %s not on the line after point %d" % [b.name, p, at]
			at = k
	# and between two buttons the line never crosses one (it runs behind them, so it may only touch their sides)
	for link in panel._step_links():
		for j in link.points.size() - 1:
			for t in range(1, 20):
				var p: Vector2 = link.points[j].lerp(link.points[j + 1], t / 20.0)
				for b in panel.history_steps.get_children():
					if b.get_rect().grow(-1.0).has_point(p): return "the link into step %d crosses %s" % [link.to, b.name]
	return ""


func _step_line() -> void:
	"""H451: a thin line joins the step buttons in step order, reading like text when they wrap: grey-green up to the shown
	step, grey after; it follows a resize, and a running wave doesn't cover it (it's drawn outside the buttons)."""
	var panel = m.properties_panel
	var keep: Dictionary = panel.data.summary.duplicate(true)
	var keep_refusal: String = panel.refusal
	panel.refusal = ""
	await _show_steps(panel, 11, 5)
	var rows := _rows(panel)
	harness._ok("11 steps wrap onto three rows", rows.size() == 3, [rows, panel.history_steps.size])
	var wrong := _line_through_buttons(panel)
	harness._ok("11 steps on three rows: the line passes through every button in order", wrong == "", wrong)
	var links: Array = panel._step_links()
	harness._ok("the line is grey-green into the shown step and grey after it", links.size() == 10
		and panel.step_line_colour(5) == Palette.STEP_LINE_SHOWN and Palette.STEP_LINE_SHOWN != Palette.SHOWN_STEP
		and panel.step_line_colour(6) == Palette.STEP_LINE
		and links[3].to == 5, links.map(func(l): return l.to))
	await harness._shot("step_line_11")
	await _show_steps(panel, 3, 2)
	harness._ok("3 steps: one row, two links", _rows(panel).size() == 1 and panel._step_links().size() == 2
		and _line_through_buttons(panel) == "", _rows(panel))
	await harness._shot("step_line_3")
	await _show_steps(panel, 20, 20)
	wrong = _line_through_buttons(panel)
	harness._ok("20 steps: the line passes through every button in order", wrong == "" and _rows(panel).size() >= 4, [wrong, _rows(panel)])
	await harness._shot("step_line_20")
	# a wider panel rewraps the buttons: the line follows (narrower is held up by the fields' own widths)
	var before := _rows(panel).size()
	var keep_left: float = panel.offset_left
	panel.offset_left = keep_left - 160
	await harness._frames(3)
	wrong = _line_through_buttons(panel)
	harness._ok("widened, the buttons take fewer rows and the line follows", _rows(panel).size() < before and wrong == "",
		[before, _rows(panel).size(), wrong])
	panel.offset_left = keep_left
	panel.data.summary = keep
	panel.refusal = keep_refusal
	panel._fill_history()
	await harness._frames(2)


func _board_history_refused() -> void:
	"""H425: going forward over a step that no longer fits is refused: the clicked button goes red, the board stays,
	the notice says why, the red fades back to grey and no later step stays red; fixed, the same click goes green."""
	var panel = m.properties_panel
	var top := [[[0, 200, 20], [100, 200, 20]], [[100, 200, 20], [100, 260, 20]], [[0, 260, 20], [100, 260, 20]], [[0, 200, 20], [0, 260, 20]]]
	var ops := harness._plank(3, Vector3(0, 200, 0), Vector3(100, 60, 20))
	ops.append({"id": "f3", "type": "fillet", "radius": 2.0, "targets": top.map(func(e): return {"body": "b3", "a": e[0], "b": e[1]})})
	m.doc.ops.append_array(ops)              # as _fresh puts a section's ops in
	m.doc.restore_counters()
	m.doc.sync()
	await harness._wait_confirm()
	await _select("b3")
	harness._ok("a board with rounded edges has two steps", panel.history_steps.get_child_count() == 2
		and _step_button(2).text == "Round edges", panel.data.get("summary", {}).get("steps", []))
	_step_button(1).pressed.emit()
	await _settle()
	await _wave_done()
	var pads: Array = panel.data.get("objects", []).filter(func(o): return o.get("type", "") == "PartDesign::Pad")
	var thin := {"body": harness.id("b3"), "object": pads[0].name if not pads.is_empty() else "", "property": "Length",
		"value": "1", "mode": "value"}
	m.doc.add_op("property_edit", thin)
	await _settle()
	harness._ok("at step 1 the board is made 1 thick: the rounding is not marked red ahead of a try, nor named in the notice",
		_at_step() == 1 and _step_button(2).get_theme_color("font_color") == Color(0.55, 0.55, 0.6)
		and not "no longer fits" in panel.history_notice.text and not "No longer fits" in _step_button(2).tooltip_text,
		[_at_step(), _step_button(2).get_theme_color("font_color"), panel.history_notice.text])
	var before := m.doc.ops.size()
	_step_button(2).pressed.emit()
	var red := false
	var waved := false
	if await harness._wait_until(func(): return panel.wave_look().get("state", "") == "rejected", 20000, "FreeCAD refuses the click"):
		red = true
		waved = _step_button(2).get_node_or_null("wave") != null   # read now: on a slow machine the pulse ends during the frames
		await harness._frames(4)
		await harness._shot("history_refused")
	harness._ok("going forward over the rounding is refused: the button goes red, the green goes back to 1 at once, the notice says why",
		red and _green_at() == [1] and waved
		and "✗ Step 2" in panel.history_notice.text and "Round edges, no longer fits" in panel.history_notice.text,
		[red, _green_at(), panel.history_notice.text])
	await _wave_done()
	await _settle()
	harness._ok("…the red fades back to a later step's grey, the board stays at 1 and the click leaves nothing behind",
		_at_step() == 1 and _step_button(2).get_node_or_null("wave") == null and m.doc.ops.size() == before
		and _step_button(2).get_theme_color("font_color") == Color(0.55, 0.55, 0.6) and _solid_green_at() == [1]
		and "✗ Step 2" in panel.history_notice.text,
		[_at_step(), m.doc.ops.size() - before, _step_button(2).get_theme_color("font_color"), panel.history_notice.text])
	thin["value"] = "20"
	m.doc.add_op("property_edit", thin)
	harness._ok("a change takes the refusal's reason from the notice", panel.refusal == ""
		and not "no longer fits" in panel.history_notice.text, panel.history_notice.text)
	await _settle()
	_step_button(2).pressed.emit()
	await _settle()
	await _wave_done()
	harness._ok("fixed, the same click is tried afresh and goes green: the board at 2 of 2", _at_step() == 2
		and _solid_green_at() == [2] and panel.refusal == "", [_at_step(), _solid_green_at(), panel.refusal])


func _right_click_apply(panel, i: int) -> bool:
	"""Right-click step button `i` and choose Apply just this step (H446); false when no menu opened."""
	var click := InputEventMouseButton.new()
	click.button_index = MOUSE_BUTTON_RIGHT
	click.pressed = true
	_step_button(i).gui_input.emit(click)
	var menu: PopupMenu = panel.step_menu
	if menu == null or not menu.visible or menu.get_item_text(0) != "Apply just this step": return false
	menu.id_pressed.emit(menu.get_item_id(0))
	menu.hide()
	return true


func _board_history_bake() -> void:
	"""T415: a board's screw holes go last, its fillets before them. Right-click the hole's step > Bake in: one "bake"
	action; FreeCAD moves the hole under the fillet and marks it baked, so its menu then says it's already baked in.
	One ⌘Z puts the hole back last."""
	var panel = m.properties_panel
	var ops := harness._plank(6, Vector3(0, 600, 0), Vector3(100, 60, 20))
	ops.append_array(harness._plank(7, Vector3(0, 700, 0), Vector3(50, 30, 20)))
	ops.append({"id": "h6", "type": "hole", "face": {"body": "b6", "normal": [0, 0, 1], "point": [50, 630, 20]},
		"center": [50, 630, 20], "diameter": 6.0, "depth_type": "blind", "depth": 10.0, "cut_type": "plain", "preset": ""})
	ops.append({"id": "f6", "type": "fillet", "radius": 2.0, "targets": [{"body": "b6", "a": [0, 600, 20], "b": [100, 600, 20]}]})
	await harness._fresh("board_bake", ops)
	panel.show()
	await _select("b6")
	var kinds := func(): return panel.data.get("summary", {}).get("steps", []).map(func(s): return s.label)
	harness._ok("bake: a fillet made after a hole goes in under it: pull, fillet, hole", kinds.call() == ["Rectangle & Pull", "Round edges", "Screw hole"],
		kinds.call())
	var base := m.doc.ops.size()
	var click := InputEventMouseButton.new()
	click.button_index = MOUSE_BUTTON_RIGHT
	click.pressed = true
	_step_button(3).gui_input.emit(click)
	var menu: PopupMenu = panel.step_menu
	var item := menu.get_item_index(2) if menu != null else -1
	harness._ok("bake: the hole's right-click menu has Bake in", item >= 0 and menu.get_item_text(item).begins_with("Bake in")
		and not menu.is_item_disabled(item), [menu.get_item_text(0) if menu != null else ""])
	if item < 0: return
	menu.id_pressed.emit(2)
	menu.hide()
	var baked: Dictionary = m.doc.ops.back()
	harness._ok("bake: one action, a bake of the hole", m.doc.ops.size() == base + 1 and baked.type == "bake"
		and baked.of == harness.id("h6") and baked.body == harness.id("b6"), baked)
	await harness._wait_confirm()
	await _settle()
	var steps: Array = panel.data.get("summary", {}).get("steps", [])
	harness._ok("bake: FreeCAD moves the hole under the fillet and reads it baked", kinds.call() == ["Rectangle & Pull", "Screw hole", "Round edges"]
		and steps.size() == 3 and steps[1].get("baked", false) and steps[2].has("bake"), steps)
	_step_button(2).gui_input.emit(click)
	item = menu.get_item_index(3)
	harness._ok("bake: its menu then says it's already baked in, greyed", item >= 0 and menu.is_item_disabled(item)
		and menu.get_item_index(2) < 0, item)
	menu.hide()
	m.undo()
	await _settle()
	harness._ok("bake: one ⌘Z puts the hole back last", m.doc.ops.size() == base and kinds.call() == ["Rectangle & Pull", "Round edges", "Screw hole"],
		[m.doc.ops.size() - base, kinds.call()])


func _labels(panel) -> Array:
	return panel.data.get("summary", {}).get("steps", []).map(func(s): return "%s %s" % [s.label, s.detail_mm])


func _board_history_apply() -> void:
	"""H446 (T323 stage 2): right-click a grey step > Apply just this step. It moves at once to just after the shown
	step, its wave runs there, and FreeCAD makes it again on the board as it is; leaving the board folds the click
	before it in (one action, U06), and one ⌘Z takes it back. A step whose edge is gone is refused: red, the reason,
	back in its place, nothing to undo."""
	var panel = m.properties_panel
	var doc = m.doc
	var ops := harness._plank(4, Vector3(0, 400, 0), Vector3(100, 60, 20))
	for cut in [["qa", [20, 430, 20], -5.0], ["qb", [80, 430, 20], -3.0]]:
		ops.append({"id": cut[0], "type": "rect", "size": [10, 10], "corner": [-5, -5],
			"plane": {"on": {"body": "b4", "normal": [0, 0, 1], "point": cut[1]}}})
		ops.append({"id": cut[0] + "p", "type": "push_pull", "target": {"rect": cut[0]}, "distance": cut[2]})
	ops.append_array(harness._plank(5, Vector3(0, 500, 0), Vector3(100, 60, 20)))
	ops.append({"id": "f5", "type": "fillet", "radius": 2.0, "targets": [{"body": "b5", "a": [0, 500, 20], "b": [100, 500, 20]}]})
	m.doc.ops.append_array(ops)
	doc.restore_counters()
	m.doc.sync()
	await harness._wait_confirm()
	await _select("b4")
	var plain := 100.0 * 60.0 * 20.0
	var base := m.doc.ops.size()
	_step_button(1).pressed.emit()
	await _settle()
	await _wave_done()
	harness._ok("apply: a grey step that the op list made has a right-click menu, Apply just this step", _right_click_apply(panel, 3))
	harness._ok("apply: at once, step 3 moves to just after the shown step and is shown, with its wave; step 2 stays grey",
		_history_title() == "Board history (Step 2 of 3)" and _labels(panel) == ["Rectangle & Pull [20.0]", "Rectangle cut [3.0]",
		"Rectangle cut [5.0]"] and _step_button(2).get_meta("wave") == "pending" and _step_button(3).get_meta("later"),
		[_history_title(), _labels(panel)])
	var applied: Dictionary = m.doc.ops.back()
	harness._ok("apply: one op, at step 1, step 3, carrying the step's two ops", m.doc.ops.size() == base + 2
		and applied.type == "board_apply_step" and int(applied.at) == 1 and int(applied.step) == 3
		and applied.ops.map(func(o): return o.id) == ["qb", "qbp"], applied)
	await _settle()
	await _wave_done()
	harness._ok("apply: FreeCAD makes it: the board has its pull and the 3 deep cut only, at step 2 of 3, plain green",
		absf(float(harness._bodies().b4.volume_mm3) - (plain - 300.0)) < 1.0 and _at_step() == 2 and _solid_green_at() == [2]
		and _labels(panel) == ["Rectangle & Pull [20.0]", "Rectangle cut [3.0]", "Rectangle cut [5.0]"],
		[harness._bodies().b4.volume_mm3, _at_step(), _labels(panel)])
	await harness._shot("history_applied")
	await _select("b2")
	var kinds: Array = m.doc.ops.slice(base).map(func(o): return o.type)
	harness._ok("apply: leaving the board folds the click before it in: one action, from step 3", kinds == ["board_apply_step"]
		and int(m.doc.ops.back().prev_step) == 3, [kinds, m.doc.ops.back()])
	await _settle()
	m.undo()
	await _settle()
	harness._ok("apply: one ⌘Z after leaving puts the board back as it was, at 3 of 3",
		m.doc.ops.size() == base and absf(float(harness._bodies().b4.volume_mm3) - (plain - 800.0)) < 1.0,
		[m.doc.ops.size() - base, harness._bodies().b4.volume_mm3])

	# The notch case: the edge step 3 rounds is gone (a through cut made at step 1 took it).
	await _select("b5")
	_step_button(1).pressed.emit()
	await _settle()
	await _wave_done()
	var notch: Dictionary = doc.add_op("rect", {"size": [100, 8], "corner": [-50, -4],
		"plane": {"on": {"body": harness.id("b5"), "normal": [0, 0, 1], "point": [50, 504, 20]}}}, false)
	doc.add_op("push_pull", {"target": {"rect": notch.id}, "distance": -20.0, "through": true})
	await _settle()
	await _wave_done()
	var steps_before := _labels(panel)
	var count := m.doc.ops.size()
	var volume := float(harness._bodies().b5.volume_mm3)
	harness._ok("apply: the notch is step 2 and shown; the rounding grey", steps_before.size() == 3 and _at_step() == 2, steps_before)
	_right_click_apply(panel, 3)
	var red := await harness._wait_until(func(): return panel.wave_look().get("state", "") == "rejected", 20000, "FreeCAD refuses the Apply")
	harness._ok("apply: refused, the rounding goes back to its place and turns red there; the notice says why",
		red and _step_button(3).get_node_or_null("wave") != null and _green_at() == [2] and _labels(panel) == steps_before
		and "✗ Step 3" in panel.history_notice.text and "can't go on the board as it is now" in panel.history_notice.text,
		[red, _green_at(), _labels(panel), panel.history_notice.text])
	await harness._shot("history_apply_refused")
	await _wave_done()
	await _settle()
	harness._ok("apply: …the red fades to grey and nothing changed: the board, its steps, nothing to undo",
		m.doc.ops.size() == count and _at_step() == 2 and _labels(panel) == steps_before
		and absf(float(harness._bodies().b5.volume_mm3) - volume) < 0.01
		and _step_button(3).get_theme_color("font_color") == Color(0.55, 0.55, 0.6),
		[m.doc.ops.size() - count, _at_step(), _labels(panel)])


func _x_box() -> LineEdit:
	for row in m.properties_panel.summary.get_children():
		if row is HBoxContainer and row.get_child_count() >= 2 and row.get_child(0) is Label and row.get_child(0).text == "X":
			return row.get_child(1)
	return null


func _grid_row(axis: int) -> HBoxContainer:
	var panel = m.properties_panel
	for row in panel.summary.get_children():
		if row is HBoxContainer and row.get_child_count() >= 2 and row.get_child(0) is Label and row.get_child(0).text == "XYZ"[axis]:
			return row
	return null


func _inline_grid() -> void:
	"""H448: a plain board's inline grid, typed into for real: a size, then a position beside it, each one undo step."""
	var panel = m.properties_panel
	m.sel.set_selection([harness.id("b1")])
	await harness._wait_properties()
	var row := _grid_row(1)
	var size_box: LineEdit = row.get_child(1) if row != null else null
	var position_box: LineEdit = row.get_child(2) if row != null and row.get_child(2) is LineEdit else null
	harness._ok("grid: the plain board shows its Y size and position side by side", size_box != null and position_box != null,
		row.get_children().map(func(c): return c.get_class()) if row != null else null)
	if position_box == null: return
	var ops_before: int = m.doc.ops.size()
	await harness._type_in_field(size_box, "80 mm")
	await harness._wait_confirm()
	await harness._wait_properties()
	var volume := float(harness._bodies().get("b1", {}).get("volume_mm3", 0.0))
	harness._ok("grid: typing 80 mm and Return in the Y size sets it", is_equal_approx(volume, 160000.0)
		and m.doc.ops.size() == ops_before + 1, [volume, m.doc.ops.size() - ops_before])
	if m.doc.ops.size() != ops_before + 1: return       # nothing to undo: undo would take back the board itself
	m.undo()
	await harness._wait_confirm()
	await harness._wait_properties()
	row = _grid_row(1)
	position_box = row.get_child(2)
	var before: Array = harness._bbox(harness.id("b1"))
	var was: float = panel._parse_mm(position_box.text)
	await harness._type_in_field(position_box, "%d" % int(was + 30.0))
	await harness._wait_confirm()
	await harness._wait_properties()
	var after: Array = harness._bbox(harness.id("b1"))
	harness._ok("grid: typing a Y position and Return moves the board along Y only",
		after.size() == 6 and is_equal_approx(after[1] - before[1], 30.0) and is_equal_approx(after[0], before[0])
		and m.doc.ops.back().get("type", "") == "property_edit", [before, after, m.doc.ops.back()])
	m.undo()
	await harness._wait_confirm()
	await harness._wait_properties()
	var back: Array = harness._bbox(harness.id("b1"))
	harness._ok("grid: undo puts the board back", back.size() == 6 and range(6).all(func(i): return is_equal_approx(back[i], before[i])), back)


func _board_angles() -> void:
	var panel = m.properties_panel
	var yaw := panel.summary.get_node_or_null("value_position_yaw/input") as LineEdit
	var pitch := panel.summary.get_node_or_null("value_position_pitch/input") as LineEdit
	var roll := panel.summary.get_node_or_null("value_position_roll/input") as LineEdit
	harness._ok("Position shows editable Yaw, Pitch and Roll", [yaw, pitch, roll].all(
		func(input): return input != null and input.editable and input.text.ends_with("°") and is_zero_approx(float(input.text.trim_suffix("°")))))
	if yaw == null or pitch == null or roll == null: return
	var bid: String = harness.id("b1")
	var before: Array = harness._bbox(bid)
	var count: int = m.doc.ops.size()
	var presenter = m.pres
	m.doc.test_delay_ms = 700
	await harness._type_in_field(yaw, "90")
	var oid: String = m.doc.ops.back().id
	var turned := [25.0, -25.0, 0.0, 75.0, 75.0, 20.0]
	var pending: Dictionary = presenter.waves.op_waves.get(oid, {})
	var drawn := _displayed_bounds(presenter.body_tris.get(bid, PackedVector3Array()))
	harness._ok("Yaw draws its turned board and starts the amber wave before FreeCAD answers",
		m.doc.requests.in_flight and m.doc.ops.size() == count + 1 and pending.get("state") == "pending"
		and presenter.draft_layer.drafts.has(oid) and _same_bounds(drawn, turned) and _same_bounds(harness._bbox(bid), before),
		[drawn, pending.get("state"), m.doc.requests.in_flight, m.doc.ops.size() - count])
	await harness._wait_confirm()
	await harness._wait_properties()
	harness._ok("FreeCAD confirms the same turned bounds and Yaw reads 90°",
		_same_bounds(harness._bbox(bid), turned) and is_equal_approx(float(_value(panel, "position/position.yaw").get("value", 0.0)), 90.0),
		[harness._bbox(bid), _value(panel, "position/position.yaw")])
	if m.doc.ops.size() != count + 1: return
	pitch = panel.summary.get_node("value_position_pitch/input")
	roll = panel.summary.get_node("value_position_roll/input")
	await harness._type_in_field(pitch, "0.5 rad", "")
	roll.grab_focus()
	oid = m.doc.ops.back().id
	var pitched: Array = _displayed_bounds(presenter.body_tris.get(bid, PackedVector3Array()))
	harness._ok("Leaving Pitch applies a second turned draft without undoing Yaw",
		m.doc.requests.in_flight and m.doc.ops.size() == count + 2 and presenter.draft_layer.drafts.has(oid) and not _same_bounds(pitched, turned))
	await harness._wait_confirm()
	await harness._wait_properties()
	var placement: Dictionary = panel.rotation_snapshot()
	var angles: Array = placement.get("angles", [0.0, 0.0, 0.0])
	harness._ok("FreeCAD confirms the compound draft and keeps the other two angle values",
		_same_bounds(harness._bbox(bid), pitched, 0.011) and is_equal_approx(angles[0], 90.0)
		and is_equal_approx(angles[1], rad_to_deg(0.5)) and is_zero_approx(angles[2]),
		[harness._bbox(bid), pitched, angles])
	if m.doc.ops.size() != count + 2: return
	m.undo()
	await harness._wait_confirm()
	m.undo()
	await harness._wait_confirm()
	await harness._wait_properties()
	harness._ok("Undo restores the board's original bounds after editing both angles", _same_bounds(harness._bbox(bid), before))
	await _angle_refusal(presenter)


func _angle_refusal(presenter) -> void:
	var fitted_scene := harness._plank(1, Vector3(-100, 0, 200), Vector3(120, 60, 20))
	fitted_scene.append_array(harness._plank(2, Vector3(0, 0, 80), Vector3(80, 40, 20)))
	fitted_scene.append({"id": "fit_b2", "type": "fit", "body": "b2", "target_body": "b1", "axis": 2,
		"face": {"normal": [0, 0, -1], "point": [0, 20, 200]}, "fit_mode": 0})
	await harness._fresh("properties_angle_refused", fitted_scene)
	var bid: String = harness.id("b2")
	m.sel.set_selection([bid])
	await harness._wait_properties()
	var panel = m.properties_panel
	var pitch := panel.find_child("value_position_pitch", true, false) as HBoxContainer
	harness._ok("The fitted board has a live fit and an editable Pitch",
		panel.data.boards.get(bid, {}).get("fitted", false) and pitch != null)
	if pitch == null: return
	var before: Array = harness._bbox(bid)
	var count: int = m.doc.ops.size()
	m.doc.test_delay_ms = 400
	await harness._type_in_field(pitch.get_node("input"), "90")
	var oid: String = m.doc.ops.back().id
	var red: bool = await harness.until(func(): return presenter.waves.op_waves.get(oid, {}).get("state") == "rejected", 2000)
	var reason: String = m.rejections.reject_note
	harness._ok("A Properties turn that breaks a live fit runs the red wave and says why",
		red and reason.contains("can't reach that face"), reason)
	await harness._wait_wave()
	await harness._wait_properties()
	harness._ok("The refused turn leaves the fit and the original board in place",
		m.doc.ops.size() == count and not presenter.draft_layer.drafts.has(oid) and _same_bounds(harness._bbox(bid), before)
		and panel.data.boards.get(bid, {}).get("fitted", false), [harness._bbox(bid), m.doc.ops.size() - count])


func _displayed_bounds(tris: PackedVector3Array) -> Array:
	if tris.is_empty(): return []
	var box := AABB(tris[0], Vector3.ZERO)
	for point in tris: box = box.expand(point)
	return [box.position.x, box.position.y, box.position.z, box.end.x, box.end.y, box.end.z]


func _same_bounds(actual: Array, expected: Array, tolerance := 0.001) -> bool:
	return actual.size() == expected.size() and range(actual.size()).all(
		func(i): return absf(float(actual[i]) - float(expected[i])) < tolerance)


func _leave_applies() -> void:
	"""H442: clicking out of a field applies a changed value as Enter does; unchanged does nothing; Esc puts it back."""
	var box := _x_box()
	harness._ok("leave: the X size box is there", box != null)
	if box == null: return
	var empty_spot := Vector3(400, 400, 0)          # well clear of the 100 x 50 board
	var ops_before: int = m.doc.ops.size()
	await harness._type_in_field(box, "150", "click", empty_spot)
	harness._ok("leave: clicking the view takes focus from the field", not box.has_focus())
	await harness._wait_confirm()
	await harness._wait_properties()
	harness._ok("leave: a changed size applies on clicking out", is_equal_approx(float(harness._bodies().b1.volume_mm3), 150000.0), harness._bodies().b1.volume_mm3)
	harness._ok("leave: it is one undo step", m.doc.ops.size() == ops_before + 1, [ops_before, m.doc.ops.size()])
	m.undo()
	await harness._wait_confirm()
	harness._ok("leave: undo puts the size back", is_equal_approx(float(harness._bodies().b1.volume_mm3), 100000.0))
	m.sel.set_selection([harness.id("b1")])
	await harness._wait_properties()
	box = _x_box()
	ops_before = m.doc.ops.size()
	await harness._type_in_field(box, "", "click", empty_spot)
	await harness._frames(2)
	harness._ok("leave: in and out without a change is no op", m.doc.ops.size() == ops_before and not box.has_focus(), m.doc.ops.size())
	m.sel.set_selection([harness.id("b1")])
	await harness._wait_properties()
	box = _x_box()
	var shown := box.text
	await harness._type_in_field(box, "170", "esc")
	await harness._frames(2)
	harness._ok("leave: Esc puts the old value back", box.text == shown, [box.text, shown])
	harness._ok("leave: Esc applies nothing", m.doc.ops.size() == ops_before, m.doc.ops.size())
	harness._ok("leave: Esc keeps the selection", m.sel.selection == [harness.id("b1")], m.sel.selection)
	var panel = m.properties_panel
	if panel.data.get("summary", {}).has("rename"):
		var dbl := InputEventMouseButton.new()
		dbl.button_index = MOUSE_BUTTON_LEFT; dbl.pressed = true; dbl.double_click = true
		panel._name_input(dbl)
		harness._ok("leave: double-click opens the rename box", panel.rename_input.visible and panel.rename_input.has_focus())
		ops_before = m.doc.ops.size()
		await harness._type_in_field(panel.rename_input, "Shelf", "click", empty_spot)
		await harness._wait_confirm()
		harness._ok("leave: clicking out of rename renames", m.doc.ops.size() == ops_before + 1 and str(m.doc.ops.back().get("type", "")) == "rename" \
			and str(m.doc.ops.back().get("label", "")) == "Shelf", m.doc.ops.back())
		m.undo()
		await harness._wait_confirm()
	else: harness._ok("leave: the board can be renamed here", false, panel.data.get("summary", {}).keys())


func _h599_shape_and_loose_drawings() -> void:
	"""H599: main shape local position stays read-only across board move/rotate; loose drawings edit, undo, redo and reopen."""
	var scene := harness._plank(1, Vector3.ZERO, Vector3(100, 50, 20))
	scene.append({"id": "mv_b1", "type": "move", "targets": ["b1"], "vector": [75, 30, 10]})
	scene.append({"id": "rot_b1", "type": "rotate", "targets": ["b1"], "centre": [75, 30, 10], "axis": [0, 0, 1], "angle": 35})
	scene.append({"id": "loose_rect", "type": "rect", "plane": {"origin": [150, 0, 0], "normal": [0, 0, 1]}, "size": [60, 40]})
	scene.append({"id": "loose_circle", "type": "circle", "plane": {"origin": [260, 0, 0], "normal": [0, 0, 1]}, "radius": 15.0})
	await harness._fresh("h599_shape_and_loose", scene)
	m.pres.profiles.rebuild_rect_drafts(m.doc.ops, m.doc.consumed_rects())
	var panel = m.properties_panel
	panel.native_toggle.button_pressed = false
	panel.show()

	m.sel.set_selection([harness.id("b1")])
	await harness._wait_properties()
	var pos_x := _input_of(panel, "shape.position.x")
	var pos_y := _input_of(panel, "shape.position.y")
	var pos_z := _input_of(panel, "shape.position.z")
	harness._ok("H599 moved/rotated board shows read-only local shape position",
		pos_x != null and not pos_x.editable and pos_x.get_node_or_null("dashed") != null
		and pos_x.text == panel._format_mm(0.0) and pos_y.text == panel._format_mm(0.0) and pos_z.text == panel._format_mm(0.0),
		[pos_x.text if pos_x else "", pos_y.text if pos_y else "", pos_z.text if pos_z else ""])

	m.sel.set_selection(["loose_rect"])
	await harness._wait_properties()
	var rect_len := _input_of(panel, "shape.length")
	harness._ok("H599 loose rectangle shows editable length",
		rect_len != null and rect_len.editable and rect_len.text == panel._format_mm(60.0),
		rect_len.text if rect_len else "")
	panel.submit_value(_value(panel, "shape/shape.length"), "90")
	await harness._wait_confirm()
	await harness._wait_properties()
	harness._ok("H599 editing loose rectangle updates its value",
		_input_of(panel, "shape.length") != null and _input_of(panel, "shape.length").text == panel._format_mm(90.0),
		_input_of(panel, "shape.length").text if _input_of(panel, "shape.length") else "")

	m.undo()
	await harness._wait_confirm()
	await harness._wait_properties()
	harness._ok("H599 undo restores loose rectangle length",
		_input_of(panel, "shape.length") != null and _input_of(panel, "shape.length").text == panel._format_mm(60.0))

	m.redo()
	await harness._wait_confirm()
	await harness._wait_properties()
	harness._ok("H599 redo reapplies loose rectangle length",
		_input_of(panel, "shape.length") != null and _input_of(panel, "shape.length").text == panel._format_mm(90.0))

	m.sel.set_selection(["loose_circle"])
	await harness._wait_properties()
	var circle_r := _input_of(panel, "shape.radius")
	harness._ok("H599 loose circle shows editable radius",
		circle_r != null and circle_r.editable and circle_r.text == panel._format_mm(15.0))
	panel.submit_value(_value(panel, "shape/shape.radius"), "25")
	await harness._wait_confirm()
	await harness._wait_properties()
	harness._ok("H599 editing loose circle updates its radius",
		_input_of(panel, "shape.radius") != null and _input_of(panel, "shape.radius").text == panel._format_mm(25.0))

	m.files.switch_model(m.doc.model_path)
	await harness._wait_confirm()
	m.sel.set_selection(["loose_rect"])
	await harness._wait_properties()
	harness._ok("H599 loose rectangle edit survives reopen",
		_input_of(panel, "shape.length") != null and _input_of(panel, "shape.length").text == panel._format_mm(90.0))
	m.sel.set_selection(["loose_circle"])
	await harness._wait_properties()
	harness._ok("H599 loose circle edit survives reopen",
		_input_of(panel, "shape.radius") != null and _input_of(panel, "shape.radius").text == panel._format_mm(25.0))
	panel.hide()


func _h711_no_reentrant_property_edit() -> void:
	"""H711: hiding the focused field inside _panel.message() can fire focus_exited before sync() starts;
	the controller must not queue a duplicate property_edit with the same expected snapshot."""
	var scene := harness._plank(1, Vector3.ZERO, Vector3(120, 80, 20))
	await harness._fresh("h711_reentrant_property_edit", scene)
	var panel := m.properties_panel
	panel.show()
	m.sel.set_selection(["b1"])
	await harness._wait_properties()
	var width_entry := _value(panel, "shape/shape.width")
	var change := {
		"body": "b1",
		"object": width_entry.edit.object,
		"property": width_entry.edit.property,
		"mode": "value",
		"value": "95 mm",
		"expected": width_entry.edit.expected,
	}
	var before := m.doc.ops.size()
	var reentered := [false]
	var dup_on_hide := func():
		if not reentered[0] and not panel.values_scroll.visible:
			reentered[0] = true
			panel.edit_requested.emit(change.duplicate(true))
	panel.values_scroll.visibility_changed.connect(dup_on_hide)
	panel.edit_requested.emit(change.duplicate(true))
	panel.values_scroll.visibility_changed.disconnect(dup_on_hide)
	await harness._wait_confirm()
	harness._ok("H711 re-entrant edit_requested while hiding panel triggers guard", reentered[0])
	harness._ok("H711 duplicate property_edit is not queued and edit succeeds without stale error",
		m.doc.ops.size() == before + 1
		and m.doc.ops.back().get("type", "") == "property_edit"
		and m.doc.op_statuses.get(m.doc.ops.back().id, {}).get("status", "") == "ok",
		{"added": m.doc.ops.size() - before, "last": m.doc.ops.back(), "status": m.doc.op_statuses.get(m.doc.ops.back().id, {})})
	panel.hide()

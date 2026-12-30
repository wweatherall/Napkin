extends SceneTree
## The tools' interface (tool_context.gd, T88 step 0) on its own, with no window and no worker: real document,
## selection, presenter and inference objects with stand-in contents. Checks that each capability offers exactly
## its allowlisted public members (no owner, node or map escapes), that answers are snapshots a tool may change,
## the id sequences, appending without syncing, remove's signals, the camera ray and projection against the
## camera's own answers on a tilted view, and that tools and their capability scripts never reach main.gd.
## Run: Godot --headless --path viewport --script res://test_tool_context.gd
const FakeClient := preload("res://tests/fake_client.gd")
const WorkerData := preload("res://tests/worker_data.gd")
const ToolContext = preload("res://tool_context.gd")
const Geo = preload("res://tool_geometry.gd")
const Inference = preload("res://inference.gd")
const Document = preload("res://document.gd")
const Selection = preload("res://selection.gd")
const Presenter = preload("res://presenter.gd")
var passed := 0
var failed := 0
var made: Array = []


class DraftScene:
	var drafts_root := Node3D.new()
	var bodies_root := Node3D.new()
	var mat_hover := StandardMaterial3D.new()
	var mat_draft := StandardMaterial3D.new()
	var mat_cut := StandardMaterial3D.new()
	var mat_cut_hl := ShaderMaterial.new()
	var mat_rect := StandardMaterial3D.new()
	var mat_plane := StandardMaterial3D.new()
	var overlay: MeshInstance3D
	var overlay_lines: MeshInstance3D
	var overlay_bias := 0.0
	var line_scale := 1.0
	var test_mode := true

	func bind(pres: Presenter) -> void:
		pres.m = self
		pres.draft_layer.materials = {"draft": mat_draft, "cut": mat_cut, "cut_highlight": mat_cut_hl}
		pres.drafts_root = drafts_root
		pres.profile_material = mat_rect
		pres.face_material = mat_hover


class FakeAppearance:
	var calls: Array
	func _init(log: Array) -> void: calls = log
	func current_name() -> String: return "White oak"
	func apply(targets: Array) -> void:
		calls.append(["paint", targets.duplicate()])
		targets.append("x")


class PaintInference:
	var hit := {}
	var projection
	func project(p: Vector3) -> Dictionary: return projection.project(p)
	func pick(_screen: Vector2) -> Dictionary: return hit.duplicate(true)


class FakeMeasure:
	var updates := 0
	var vcb := ""
	var unit_spec := "mm:1"
	func update() -> void: updates += 1
	func format_length(mm: float, down := false) -> String: return load("res://units.gd").format_length(mm, unit_spec, 0, down)
	func format_measurement(mm: float, down := false) -> String: return load("res://units.gd").format_measurement(mm, unit_spec, 0, down)


func check(label: String, condition: bool, detail = "") -> void:
	if condition:
		passed += 1
		print("PASS ", label)
	else:
		failed += 1
		print("FAIL ", label, "  ", detail)


func make() -> Dictionary:
	var doc := Document.new(); made.append(doc)
	var client := FakeClient.new()
	doc.client = client
	var sel := Selection.new(); made.append(sel)
	sel.doc = doc
	var pres := Presenter.new(); made.append(pres)
	pres.document = doc
	doc.prediction_ready.connect(pres.draft_layer.draw_prediction)
	pres.sel = sel
	var infer := Inference.new()
	var parts := {"doc": doc, "sel": sel, "pres": pres, "infer": infer,
		"profiles": pres.profiles, "cuts": pres.cuts, "guides": pres.guide_layer, "drafts": pres.draft_layer}
	return {"doc": doc, "client": client, "sel": sel, "pres": pres, "infer": infer, "parts": parts,
			"ctx": ToolContext.new(parts)}


# H688: same camera target throughout, but a board between the camera and target can show finer lines.
func _face_grid() -> void:
	var vp := SubViewport.new()
	vp.size = Vector2i(1280, 800)
	root.add_child(vp)
	var cam := Camera3D.new()
	vp.add_child(cam)
	cam.position = Vector3(0, 0, 1)
	cam.fov = 45
	var t := make()
	var infer: Inference = t.infer
	infer.cam = cam
	infer.pres = t.pres
	var before := Inference.grid_shown
	t.pres.grid.update_zoom(1.0, vp.size.y, cam.fov, "in-frac:1/16")
	var face := {"hit": true, "body": "b1", "point": Vector3(25.9, 0, 12.7), "normal": Vector3.DOWN}
	var hit: Dictionary = infer.on_grid(face.duplicate())
	check("at 1 m the face catches half a mm from the visible inch line and leaves the half-step free",
		is_equal_approx(Inference.grid_shown, 25.4) and is_equal_approx(hit.get("grid_step", 0.0), Inference.grid_shown)
		and hit.point.is_equal_approx(Vector3(25.4, 0, 12.7)), hit)
	face.point = Vector3(3.675, -785, 6.85)
	hit = infer.on_grid(face.duplicate())
	check("215 mm away, the face shows and catches eighths without changing the ground grid",
		hit.point.is_equal_approx(Vector3(3.175, -785, 6.35)) and is_equal_approx(hit.get("grid_step", 0.0), 3.175)
		and is_equal_approx(Inference.grid, 25.4), hit)
	Inference.set_grid_pref(5.0)
	face.point = Vector3(5.5, -785, 10.5)
	hit = infer.on_grid(face.duplicate())
	check("fixed GRID still wins on the close face", hit.point.is_equal_approx(Vector3(5, -785, 10)), hit)
	Inference.set_grid_pref(Inference.GRID)
	Inference.show_grid_step(before)
	vp.free()


func _initialize() -> void:
	check("the test receives facts from the worker", WorkerData.load_facts())
	var t := make()
	var ctx = t["ctx"]

	var pres = t["pres"]; var sel = t["sel"]; var doc = t["doc"]
	var tri := PackedVector3Array([Vector3(0, 0, 0), Vector3(10, 0, 0), Vector3(0, 10, 0)])
	pres.body_tris["b1"] = tri
	sel.set_boards([{"id": "b1", "assembly": "a1"}, {"id": "b2", "assembly": "a1"}, {"id": "b3"}])
	doc.ops = [{"id": "pull", "type": "new_board", "assembly": "a1", "body": "piece", "support": "b1"}]
	check("a pending pull in an ordinary group follows its source during Move",
		ctx.selection.attached_descendants(["b1"]) == ["piece"])
	sel.assembly_kind["a1"] = "component"
	sel.body_row["b1"] = "row1"
	check("a pending pull inside a row station uses the row placement",
		ctx.selection.attached_descendants(["b1"]).is_empty())
	sel.assembly_kind.erase("a1")
	sel.body_row["b1"] = ""
	doc.ops = []
	sel.selection = ["b3"]
	var unit: Dictionary = ctx.selection.unit_of("b1")
	check("selection.unit_of from outside: the assembly", unit.get("kind") == "assembly" and unit["bodies"].size() == 2, unit)
	# The same face can be tessellated with the other diagonal after FreeCAD recomputes.
	var a := Vector3(0, 0, 18)
	var b := Vector3(0, 400, 18)
	var c := Vector3(600, 400, 18)
	var d := Vector3(600, 0, 18)
	pres.body_tris["patch"] = PackedVector3Array([a, b, c, a, c, d])
	var old_face: Dictionary = ctx.model.face_at("patch", Vector3.BACK, Vector3(480, 220, 18))
	pres.body_tris["patch"] = PackedVector3Array([a, b, d, d, b, c])
	var new_face: Dictionary = ctx.model.face_at("patch", Vector3.BACK, Vector3(480, 220, 18))
	check("a face reference resolves after its triangulation changes",
		not old_face.is_empty() and not new_face.is_empty() and old_face != new_face
		and ctx.model.face_at("patch", old_face.normal, old_face.point) == new_face, [old_face, new_face])
	pres.body_tris.erase("patch")
	# H810: one owner of a board's faces: a build on the first visit to a mesh file, none on a return to it.
	var top := PackedVector3Array([a, b, c, a, c, d])
	var show := func(bid: String, mesh: String, tris: PackedVector3Array):
		pres.body_tris[bid] = tris; pres.body_edges[bid] = PackedVector3Array()
		pres.body_runs[bid] = {"mesh": mesh, "tris": tris, "edges": PackedVector3Array(), "faces": PackedInt32Array([2]), "edge_runs": PackedInt32Array()}
	var builds := func(bid: String) -> int:
		var was: int = pres.region_builds
		var found: Dictionary = ctx.model.face_at(bid, Vector3.BACK, Vector3(480, 220, 18))
		return pres.region_builds - was if not found.is_empty() and not ctx.model.face_triangles(found).is_empty() else -1
	var moved := Transform3D(Basis(), Vector3(5, 0, 0)) * top
	show.call("p1", "p1-a.bin", top); show.call("p2", "p2-a.bin", moved)
	var visits := [builds.call("p1"), builds.call("p2"), builds.call("p1"), builds.call("p2")]
	pres.body_tris["p1"] = moved                      # a draft: other triangles, no file
	visits.append_array([builds.call("p1"), builds.call("p1")])
	var drafted: Dictionary = ctx.model.face_at("p1", Vector3.BACK, Vector3(480, 220, 18))
	show.call("p1", "p1-a.bin", top)                  # undone: the board is back
	visits.append(builds.call("p1"))
	check("H810: faces are built once a mesh, and once a draft", visits == [1, 1, 0, 0, 1, 0, 0], visits)
	var by_search: Dictionary = ctx.model.face_at("p1", Vector3.BACK, Vector3(480, 220, 18))
	check("H810: a draft replaced by its board gives the board's face", drafted.point != by_search.point, [drafted, by_search])
	check("H810: the triangle a hit names gives the same face", by_search == ctx.model.face_at("p1", Vector3.BACK, Vector3(480, 220, 18), 1))
	pres.free_regions({})
	check("H810: a freed mesh is built again", builds.call("p1") == 1)
	for bid in ["p1", "p2"]: pres.body_tris.erase(bid); pres.body_edges.erase(bid); pres.body_runs.erase(bid)

	var client = t["client"]
	doc.ops = []
	var seq0: int = doc.seq
	var o := {"type": "rect", "plane": {"origin": [0, 0, 0], "normal": [0, 0, 1]}, "corner": [0, 0], "size": [10, 20]}
	var added: Dictionary = ctx.document.append(o)
	var id: String = added.id
	check("document.append doesn't sync while the tool is still handling its input", doc.seq == seq0 and client.sent.is_empty())
	ctx.document.append({"type": "rect"})              # a second op in the same action: still one request
	await process_frame
	check("the action's ops go in one sync once the input is handled", doc.seq == seq0 + 1 and client.syncs().size() == 1
		and client.syncs()[0].oplog.ops.size() == 2, client.syncs().size())
	await process_frame
	check("and only one", client.syncs().size() == 1)
	var seen := {"ops": [], "removed": 0}
	doc.op_removed.connect(func(op): seen["ops"].append(op["id"]))
	doc.removed.connect(func(): seen["removed"] += 1)
	var id4: String = ctx.document.append({"type": "rect"}).id
	var id5: String = ctx.document.append({"type": "rect"}).id
	var seq1: int = doc.seq
	ctx.document.remove([id4, id5])
	check("document.remove: op_removed for each, removed, then one sync", seen["ops"] == [id4, id5] and seen["removed"] == 1
		and doc.seq == seq1 + 1)
	await process_frame
	check("the remove's sync already carried the appends: the queued sync is dropped", doc.seq == seq1 + 1)
	ctx.document.remove(["r9"])
	check("document.remove of a missing op only resyncs", seen["ops"].size() == 2 and seen["removed"] == 2)

	# --- picking: the grid, and snap / on_grid leave the tool's dictionary alone ---
	var infer = t["infer"]
	_face_grid()

	# --- ray and project on a tilted camera: the camera's own answers, in model units ---
	var cam := Camera3D.new()
	root.add_child.call_deferred(cam)
	await process_frame                 # the camera projects only once it's in the scene
	cam.fov = 45; cam.near = 0.005
	cam.look_at_from_position(Vector3(0.7, 0.55, 0.9), Vector3(0.1, 0.0, -0.05), Vector3.UP)
	cam.current = true
	infer.cam = cam
	var worst := 0.0
	var worst_dir := 0.0
	var round_trip := 0.0
	for s in [Vector2(100, 80), Vector2(576, 324), Vector2(1000, 600), Vector2(3, 640)]:
		var r: Dictionary = ctx.pick.ray(s)
		worst = maxf(worst, r["origin"].distance_to(Geo.g2m(cam.project_ray_origin(s))))
		worst_dir = maxf(worst_dir, r["direction"].distance_to(Geo.n_g2m(cam.project_ray_normal(s))))
		var q: Vector3 = r["origin"] + r["direction"] * 750.0           # 750 mm along the ray
		var back: Dictionary = ctx.pick.project(q)
		round_trip = maxf(round_trip, back["screen"].distance_to(s))
	check("pick.ray = the camera's ray converted to model mm", worst < 1e-6 and worst_dir < 1e-6, [worst, worst_dir])
	check("pick.project brings a point on the ray back to its pixel", round_trip < 0.01, round_trip)
	var front: Dictionary = ctx.pick.project(Vector3(100, 50, 0))
	var g_front := Geo.m2g(Vector3(100, 50, 0))
	check("pick.project = the camera's unproject_position", front["screen"].distance_to(cam.unproject_position(g_front)) < 1e-4 and not front["behind"])
	var behind_pt: Vector3 = Geo.g2m(cam.global_position + cam.global_transform.basis.z * 0.5)   # half a metre behind the eye
	check("pick.project says behind for a point behind the camera", ctx.pick.project(behind_pt)["behind"])

	# --- view, ui and paint with bound stand-ins ---
	var calls := []
	var overlay := MeshInstance3D.new(); var overlay_lines := MeshInstance3D.new(); made.append(overlay); made.append(overlay_lines)
	var scene := DraftScene.new()
	made.append(scene.drafts_root); made.append(scene.bodies_root)
	scene.bind(pres)
	var mats := {"hover": StandardMaterial3D.new(), "profile": StandardMaterial3D.new()}
	var vparts: Dictionary = t["parts"].duplicate()
	vparts.merge({"overlay": overlay, "overlay_lines": overlay_lines, "materials": mats,
		"tri_mesh": func(tris, mat): calls.append(["tri", tris.size(), mat]); return ArrayMesh.new(),
		"line_mesh": func(segs, col): calls.append(["lines", segs.size(), col]); return ArrayMesh.new(),
		"show_marker": func(h): calls.append(["marker", h]); h["point"] = Vector3.ONE,
		"refresh_tip": func(s): calls.append(["tip", s]),
		"new_board": func() -> bool: return true,
		"appearance": FakeAppearance.new(calls)})
	var paint_infer := PaintInference.new()
	var paint_parts := vparts.duplicate()
	paint_parts["infer"] = paint_infer

	# Select also runs without Main: real selection/presenter and real camera projection.
	paint_infer.projection = infer
	var select = load("res://tools/select_tool.gd").new()
	select.setup_context(ToolContext.new(paint_parts))
	paint_infer.hit = {"hit": true, "body": "b1"}
	select.mouse_moved(Vector2.ZERO)
	var hovered: bool = overlay.mesh != null
	select.click(Vector2.ZERO)
	select.release(Vector2.ZERO)
	check("context-only Select previews and selects the assembly, and the hover gives way (T578)",
		hovered and overlay.mesh == null and sel.selection == ["b1", "b2"])
	select.double_click(Vector2.ZERO)
	check("Select double-click enters the assembly through the context", sel.context == "assembly:a1")
	sel.context = ""
	paint_infer.hit = {"hit": false}
	select.mouse_moved(Vector2.ZERO)
	select.click(Vector2.ZERO); select.release(Vector2.ZERO)
	check("Select clears hover and selection off the model", overlay.mesh == null and sel.selection.is_empty())
	var screen_tri := PackedVector3Array()
	for pixel in [Vector2(100, 100), Vector2(200, 100), Vector2(150, 200)]:
		var ray: Dictionary = ctx.pick.ray(pixel)
		screen_tri.append(ray.origin + ray.direction * 500.0)
	pres.body_tris = {"b1": screen_tri, "b2": screen_tri, "b3": screen_tri}
	var start := Vector2(90, 90); var finish := Vector2(210, 210)
	check("Select window contains the whole assembly and independent board", select.box_ids(start, finish) == ["b1", "b2", "b3"])
	check("Select small window excludes partial triangles", select.box_ids(Vector2(145, 135), Vector2(155, 145)).is_empty())
	check("Select crossing includes triangle interiors without vertices", select.box_ids(Vector2(155, 135), Vector2(145, 145)) == ["b1", "b2", "b3"])
	sel.context = "assembly:a1"
	sel.set_selection(["b3"])
	select.click(start); select.mouse_moved(finish)
	check("Select drag shows the box through the presenter", select.in_gesture()
		and pres.get_children().any(func(n): return n is Panel and not n.is_queued_for_deletion()))
	select.reset()
	check("Select reset restores the pre-drag selection", sel.selection == ["b3"] and not select.in_gesture())
	select.click(start); select.additive = true; select.mouse_moved(finish); select.release(finish)
	check("Select additive box retains an earlier board outside the box units", sel.selection == ["b1", "b2", "b3"])
	sel.context = "assembly:a1"
	check("Select box excludes boards outside the entered context", select.box_ids(start, finish) == ["b1", "b2"])
	sel.body_hidden = {"b2": true}
	check("Select box excludes hidden assembly members", select.box_ids(start, finish) == ["b1"])
	sel.show_hidden = true; sel.body_deleted = {"b2": true}
	check("Select box excludes deleted members even with hidden geometry on", select.box_ids(start, finish) == ["b1"])
	sel.context = ""; sel.body_hidden = {}; sel.body_deleted = {}; sel.show_hidden = false
	pres.body_tris = {"b3": screen_tri.duplicate()}
	pres.body_tris.b3[0] = behind_pt
	check("Select skips triangles with a vertex behind the camera in either box direction",
		select.box_ids(start, finish).is_empty() and select.box_ids(finish, start).is_empty())
	pres.body_tris.b3.append_array(screen_tri)
	check("behind-camera vertices reject enclosure but allow a separate visible crossing triangle",
		select.box_ids(start, finish).is_empty() and select.box_ids(finish, start) == ["b3"])

	# T433: a click on empty space leaves every entered level it falls outside of, the current one first (SketchUp)
	var on_screen := func(pixels: Array) -> PackedVector3Array:
		var out := PackedVector3Array()
		for pixel in pixels:
			var r: Dictionary = ctx.pick.ray(pixel)
			out.append(r.origin + r.direction * 500.0)
		return out
	pres.body_tris = {"b1": on_screen.call([Vector2(100, 100), Vector2(200, 100), Vector2(150, 200)]),
					  "b2": on_screen.call([Vector2(300, 100), Vector2(400, 100), Vector2(350, 200)])}
	var model_level := {"kind": "model", "id": "", "label": "Model"}
	var row_level := {"kind": "row", "id": "b1", "label": "Array of 2"}
	sel.update_level_paths({"b1": [model_level, row_level, {"kind": "component", "id": "b1", "label": "Board"}],
							"b2": [model_level, row_level, {"kind": "component", "id": "b2", "label": "Board"}]})
	sel.context = "component:b1"
	check("T433 two levels entered: the row and the board", ctx.selection.depth() == 2 and ctx.selection.level_bodies(1).size() == 2
		and ctx.selection.level_bodies(2) == ["b1"], [sel.context, ctx.selection.depth(), ctx.selection.level_bodies(1)])
	paint_infer.hit = {"hit": false}
	check("T433 inside the board's rectangle is no level outside", select.levels_outside(Vector2(150, 150)) == 0)
	check("T433 between the boards: outside the board, inside the row", select.levels_outside(Vector2(250, 120)) == 1)
	select.click(Vector2(250, 120)); select.release(Vector2(250, 120))
	check("T433 so a click there leaves just the board", sel.context == "row:b1", sel.context)
	sel.context = "component:b1"
	select.click(Vector2(600, 400)); select.release(Vector2(600, 400))
	check("T433 a click outside them all goes straight back to Model, as SketchUp closes every group", sel.context == "", sel.context)
	sel.context = "component:b1"
	check("T433 another tool's unused click leaves the same way", select.leave_outside(Vector2(600, 400)) == 2 and sel.context == "")
	sel.update_level_paths({})
	sel.context = ""

	cam.queue_free()
	for n in made: if is_instance_valid(n): n.free()
	print("TOOL CONTEXT TESTS: %d passed, %d failed" % [passed, failed])
	quit(1 if failed > 0 else 0)

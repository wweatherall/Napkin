extends RefCounted
## H895: every kind of lit surface the window draws, photographed from one still camera as the app draws it, then with
## nothing changed but the diffuse shading (Godot's default, Burley, and Lambert). Run by speckle.sh.

const Main := preload("res://main.gd")
const Harness := preload("res://tests/harness.gd")
const FACES := {"b1": [Vector3(150, 100, 40), Vector3(150, 0, 20)], "b2": [Vector3(150, 330, 30), Vector3(150, 300, 15)],
	"circle": [Vector3(450, 100, 0)]}
const BOX := 24                      # pixels each way: a square this size round each point is counted
var harness: Harness
var m: Main:
	get: return harness.m


func run() -> void:
	await harness._wait_model()
	if m.live_prefs._prefs_timer != null: m.live_prefs._prefs_timer.stop()
	var ops: Array = harness._plank(1, Vector3(0, 0, 0), Vector3(300, 200, 40))
	ops.append_array(harness._plank(2, Vector3(0, 300, 0), Vector3(300, 60, 30)))
	ops.append({"id": "r3", "type": "circle", "plane": {"normal": [0, 0, 1], "origin": [450, 100, 0]}, "radius": 80.0})
	await harness._fresh("speckle", ops, true)
	await harness._wait_wave()
	m.pres.profiles.rebuild_rect_drafts(m.doc.ops, m.doc.consumed_rects())      # seeded ops have no drafts of their own
	m.set_tool("select")
	await harness._view(Vector3(220, 180, 0), 30, -38, 1.0)
	m.pres.grid._grid_node.visible = false         # its lines show through, and would be counted
	var circle: MeshInstance3D = m.pres.draft_layer.drafts["r3"]
	var b1 := _board("b1"); var b2 := _board("b2")

	await _kind("board", [], ["b1", "b2"])
	m.sel.enter_context_of("b1"); m.pres.apply_context()
	await _kind("outside", [circle.material_override, b2.material_override], ["circle", "b2"])
	m.sel.context = ""; m.pres.apply_context()

	m.sel.show_hidden = true
	m.sel.selection = ["b2"]; m.sel.hide_selected()
	await harness._wait_wave()
	m.sel.selection = []; m.pres.show_selection(); m.pres.apply_context()
	await _kind("hidden-shown", [_board("b2").material_override], ["b2"])
	m.doc.undo(); await harness._wait_confirm(); await harness._frames(6); m.pres.apply_context()

	var tris: PackedVector3Array = m.pres.body_tris["b1"]
	for look in [["draft", m.mat_draft], ["cut", m.mat_cut]]:
		_board("b1").visible = false
		m.pres.m.overlay.mesh = m.pres.tri_mesh(tris, look[1])
		await _kind(look[0], [look[1]], ["b1"])
		m.pres.m.overlay.mesh = null
		_board("b1").visible = true

	b1 = _board("b1"); b2 = _board("b2")
	m.pres.fade_board(b1)
	await _kind("faded", [b1.material_override], ["b1"])
	m.pres.clear_reveal(); m.pres.selection_view.show_board(b1)
	m.pres.set_faint("b1")
	await _kind("faint", [b1.material_override], ["b1"])
	m.pres.set_faint("")

	for is_new in [true, false]:
		var all := PackedVector3Array()
		for id in m.pres.body_tris: all.append_array(m.pres.body_tris[id])
		m.pres.waves.begin_wave("look", Vector3(60, 60, 40), all, is_new, ["b1", "b2"])
		for mi in [b1, b2]: m.pres.waves.attach_wave("look", mi, mi.get_meta("edges"), m.pres.base_of(mi))
		var w: Dictionary = m.pres.waves.op_waves["look"]
		m.pres.waves.op_waves.erase("look")          # nobody steps it: the front stays where it is put
		w.p = 0.45; w.tn = 1.0; w.rt = -1.0; m.pres.waves._push_params(w)
		await _kind("wave-new" if is_new else "wave-edit", [b1.material_override, b2.material_override], ["b1", "b2"])
	m.get_tree().quit()


func _board(id: String) -> MeshInstance3D:
	return m.pres.bodies_root.get_node(id)


func _kind(name: String, mats: Array, on: Array) -> void:
	"""The picture as the app draws it, then with only the diffuse model of these materials swapped."""
	await _look(name, "app", on)
	if mats.is_empty(): return
	var was := mats.map(func(mat): return mat.shader if mat is ShaderMaterial else mat.diffuse_mode)
	for model in ["burley", "lambert"]:
		for i in mats.size(): _shade(mats[i], was[i], model)
		await _look(name, model, on)
	for i in mats.size():
		if mats[i] is ShaderMaterial: mats[i].shader = was[i]
		else: mats[i].diffuse_mode = was[i]


func _shade(mat: Material, was, model: String) -> void:
	if mat is StandardMaterial3D:
		mat.diffuse_mode = BaseMaterial3D.DIFFUSE_LAMBERT if model == "lambert" else BaseMaterial3D.DIFFUSE_BURLEY
		return
	var shader := Shader.new()
	shader.code = was.code.replace("diffuse_lambert, ", "").replace("render_mode ", "render_mode diffuse_%s, " % model)
	mat.shader = shader


func _look(name: String, how: String, on: Array) -> void:
	await harness._frames(4)
	await harness._shot("%s-%s" % [name, how])
	var image := m.get_viewport().get_texture().get_image()
	var pairs := 0; var uneven := 0
	var sum := Vector3.ZERO; var count := 0
	for thing in on:
		for p in FACES[thing]:
			var at := Vector2i(harness._screen_of(p, Vector2.ZERO))
			for y in range(at.y - BOX / 2, at.y + BOX / 2):
				for x in range(at.x - BOX / 2, at.x + BOX / 2):
					var c := image.get_pixel(x, y); var d := image.get_pixel(x + 1, y)
					pairs += 1; count += 1
					sum += Vector3(c.r, c.g, c.b)
					if maxf(absf(c.r - d.r), maxf(absf(c.g - d.g), absf(c.b - d.b))) > 6.0 / 255.0: uneven += 1
	sum *= 255.0 / count
	print("SPECKLE %-13s %-8s %5.1f%% of neighbours differ, mean colour %3.0f %3.0f %3.0f" % [name, how, 100.0 * uneven / pairs, sum.x, sum.y, sum.z])

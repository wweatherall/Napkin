extends RefCounted
## Ghosts of later steps (H488, P4 of docs/proposals/presenter-split.md), `m.pres.ghost_layer`: the faint shell of a
## stepped-back board's finished shape. Moved unchanged from presenter.gd (group g); the presenter forwards the public
## names (`ghosts`, `show_ghosts`).

var pres   # the presenter: add_child, sel, lines, M2G_BASIS, LINE_PX


func _init(p) -> void:
	pres = p


# ---------------- ghosts of later steps (T312) ----------------
# A board stepped back in its history (Properties' Board history) still has its later steps in FreeCAD; the worker sends
# their finished shape as `ghost`. It shows as a faint neutral grey-white shell with dashed edges (G20: not amber,
# violet or red, which mean other things), and nothing picks or snaps to it.
const GHOST_FILL := Color(0.93, 0.93, 0.95, 0.16)
const GHOST_LINE := Color(0.6, 0.6, 0.64, 0.7)
var ghosts := {}                  # ghost file -> MeshInstance3D on screen
var _ghost_root: Node3D
var _mat_later: StandardMaterial3D


func show_ghosts(dir: String, data: Array) -> void:
	"""Show exactly the ghosts these boards carry; a file the worker has since replaced is simply left out."""
	if _ghost_root == null:
		_ghost_root = Node3D.new(); _ghost_root.name = "Ghosts"; pres.add_child(_ghost_root)
		_mat_later = StandardMaterial3D.new()
		_mat_later.albedo_color = GHOST_FILL
		_mat_later.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
		_mat_later.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
		_mat_later.cull_mode = BaseMaterial3D.CULL_DISABLED
		_mat_later.no_depth_test = false
	var want := {}
	for b in data:
		var name: String = b.get("ghost", "")
		if name == "" or pres.sel.body_deleted.has(b["id"]) or (pres.sel.body_hidden.has(b["id"]) and not pres.sel.show_hidden): continue
		want[name] = b["id"]
	for name in ghosts.keys():
		if not want.has(name):
			ghosts[name].queue_free(); ghosts.erase(name)
	for name in want:
		if ghosts.has(name): continue
		var node := build_ghost(dir.path_join("meshes").path_join(name))
		if node == null: continue
		node.name = "%s_ghost" % want[name]
		_ghost_root.add_child(node)
		ghosts[name] = node


func build_ghost(path: String) -> MeshInstance3D:
	var bytes := FileAccess.get_file_as_bytes(path)
	if bytes.size() < 8: return null
	var parts := []
	var off := 0
	for i in 3:                                      # tris, normals, edges (a ghost has no corners: nothing snaps)
		var size := 8 + int(bytes.decode_u32(off + 4)) * 12
		parts.append(bytes_to_var(bytes.slice(off, off + size)))
		off += size
	var mi := MeshInstance3D.new()
	var tris: PackedVector3Array = parts[0]
	if not tris.is_empty():
		var arr := []
		arr.resize(Mesh.ARRAY_MAX)
		arr[Mesh.ARRAY_VERTEX] = Transform3D(pres.M2G_BASIS * 0.001, Vector3.ZERO) * tris
		arr[Mesh.ARRAY_NORMAL] = Transform3D(pres.M2G_BASIS, Vector3.ZERO) * (parts[1] as PackedVector3Array)
		var mesh := ArrayMesh.new()
		mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arr)
		mesh.surface_set_material(0, _mat_later)
		mi.mesh = mesh
		mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	mi.add_child(pres.lines(parts[2], GHOST_LINE, pres.LINE_PX, -1.0, true))
	return mi

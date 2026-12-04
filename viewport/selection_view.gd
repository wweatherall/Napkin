extends RefCounted
## Selection, context and sibling highlights (A33b), `pres.selection_view`: draws selection, ghosting, hidden boards, mirror plane and siblings from selection.gd.
##
## Owned and instantiated by presenter.gd, which keeps forwarders for main.gd, save_prompts.gd and tests
## (`plane_node`, `mat_ghost`, `mat_hidden_ghost`, `_sel_overlay`, `apply_context`, `show_selection`, `show_siblings`, `forget_siblings`).
## Entry points: apply_context, show_selection, show_siblings, forget_siblings.

const Geo := preload("res://tool_geometry.gd")

var pres                            # presenter.gd
var plane_node: MeshInstance3D      # the mirror plane, shown inside an entered mirror group (A11b)
var _sel_overlay: MeshInstance3D
var _sel_edges: MeshInstance3D
var _source_outline: MeshInstance3D
var empty_slots_node: MeshInstance3D
var _sibling_overlay: MeshInstance3D
var _sibling_key := ""              # the siblings now tinted ("-": out of date, draw again)
var mat_ghost: StandardMaterial3D
var mat_hidden_ghost: StandardMaterial3D


func _init(p) -> void:
	pres = p


func _overlay_node() -> MeshInstance3D:
	var mi := MeshInstance3D.new(); pres.m.add_child(mi)
	return mi


func apply_context() -> void:
	"""Grey out, and make unpickable, every board outside the one you're in. Hidden boards (T28) are left out
	altogether, or shown ghosted (and pickable, to unhide them) with View > Hidden geometry."""
	if mat_ghost == null:
		mat_ghost = StandardMaterial3D.new()
		mat_ghost.albedo_color = Color(0.75, 0.75, 0.78, 0.35)
		mat_ghost.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	if mat_hidden_ghost == null:
		mat_hidden_ghost = StandardMaterial3D.new()
		mat_hidden_ghost.albedo_color = Color(0.55, 0.6, 0.7, 0.25)
		mat_hidden_ghost.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	pres.sel.refresh_hidden()
	for node in pres.m.bodies_root.get_children():
		if not node.has_meta("body_mesh"): continue
		var bid := String(node.name)
		var hidden: bool = pres.sel.body_hidden.has(bid)
		if pres.sel.body_deleted.has(bid) or (hidden and not pres.sel.show_hidden):
			node.visible = false; node.set_meta("ss_hidden", true)
		elif node.get_meta("ss_hidden", false):
			node.visible = true; node.set_meta("ss_hidden", false)
		var inside: bool = not pres.sel.body_deleted.has(bid) and pres.sel.in_context(bid) and (not hidden or pres.sel.show_hidden)
		var comp_sib: bool = not pres.sel.body_deleted.has(bid) and pres.sel.is_context_sibling(bid) and (not hidden or pres.sel.show_hidden)
		if inside:
			node.material_override = mat_hidden_ghost if hidden else null
		elif comp_sib:
			node.material_override = pres.m.mat_sibling
		else:
			node.material_override = mat_ghost
		var edges: MeshInstance3D = node.get_meta("edges")
		edges.visible = inside or comp_sib
		for c in node.get_children():
			if c is StaticBody3D: c.collision_layer = 1 if inside else 0
	for collider in pres.m.drafts_root.find_children("*", "StaticBody3D", true, false):
		var bid := String(collider.get_meta("body_id", ""))
		if pres.sel.body_deleted.has(bid):
			collider.set_meta("ss_deleted", true)
			collider.collision_layer = 0
			collider.get_parent().visible = false
		elif collider.get_meta("ss_deleted", false):
			collider.remove_meta("ss_deleted")
			collider.collision_layer = 1
			collider.get_parent().visible = true
	for id in pres.rects:
		var shape: MeshInstance3D = pres.drafts.get(id)
		if shape == null: continue
		var visible: bool = not pres.sel.is_hidden(id)
		var inside: bool = visible and pres.sel.in_context(id)
		shape.visible = visible
		shape.material_override = null if inside else mat_ghost
		for child in shape.get_children():
			if child is StaticBody3D: child.collision_layer = 2 if inside else 0
	for id in pres.loose_lines:
		var line: Node3D = pres.drafts.get("line:" + id)
		if line != null: line.visible = not pres.sel.is_hidden(id) and pres.sel.in_context(id)
	show_source()
	show_empty_slots()
	show_mirror_plane()


func show_source() -> void:
	var source: String = pres.sel.context_source()
	var segments: PackedVector3Array = pres.body_edges.get(source, PackedVector3Array())
	if segments.is_empty() or pres.sel.is_hidden(source) or pres.sel.body_hidden.has(source):
		if _source_outline != null: _source_outline.mesh = null
		return
	if _source_outline == null:
		_source_outline = _overlay_node()
		_source_outline.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		_source_outline.extra_cull_margin = 0.05
	var color: Color = pres.m.mat_selected.get_shader_parameter("color")
	color.a = 0.55
	_source_outline.mesh = pres.line_mesh(segments, color, 2.0)


func show_empty_slots() -> void:
	if empty_slots_node != null: empty_slots_node.mesh = null
	if not pres.sel.context.begins_with("row:") or pres.m.doc.confirmed_boards == null: return
	var segments := PackedVector3Array()
	for board: Dictionary in pres.m.doc.confirmed_boards:
		var bid: String = board.id
		var offsets: Array = board.get("empty_slots", [])
		if offsets.is_empty() or not pres.sel.in_context(bid): continue
		var edges: PackedVector3Array = pres.body_edges.get(bid, PackedVector3Array())
		for offset: Array in offsets:
			var delta := Vector3(offset[0], offset[1], offset[2])
			for i in range(0, edges.size(), 2):
				var start := edges[i] + delta
				var edge := edges[i + 1] - edges[i]
				var dashes := clampi(ceili(edge.length() / 20.0), 2, 30)
				for dash in dashes:
					segments.append(start + edge * (float(dash) / dashes))
					segments.append(start + edge * ((dash + 0.6) / dashes))
	if segments.is_empty(): return
	if empty_slots_node == null:
		empty_slots_node = _overlay_node()
		empty_slots_node.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	empty_slots_node.mesh = pres.line_mesh(segments, Color(0.42, 0.44, 0.48), 1.5)


func linked_push_geometry(body: String, tris: PackedVector3Array) -> Array[PackedVector3Array]:
	"""Place the shared Push/Pull prism in each visible sibling's stock frame."""
	var previews: Array[PackedVector3Array] = []
	if not (pres.sel.context.begins_with("component:") or pres.sel.context.begins_with("row:")):
		return previews
	var source: Dictionary = pres.stock_frames.get(body, {})
	if not source.has("axes"): return previews
	var inverse := _stock_transform(source).affine_inverse()
	for b in pres.sel.siblings_of(body):
		if pres.sel.is_hidden(b) or pres.sel.body_hidden.has(b): continue
		var stock: Dictionary = pres.stock_frames.get(b, {})
		if stock.has("axes"):
			previews.append((_stock_transform(stock) * inverse) * tris)
	return previews


static func _stock_transform(stock: Dictionary) -> Transform3D:
	var v := func(a: Array) -> Vector3: return Vector3(a[0], a[1], a[2])
	var axes: Array = stock.axes
	return Transform3D(v.call(axes[0]), v.call(axes[1]), v.call(axes[2]), v.call(stock.origin))


func show_mirror_plane() -> void:
	"""Inside a mirror group: its plane, as a soft sheet a little bigger than the pair."""
	if plane_node == null: plane_node = _overlay_node()
	plane_node.mesh = null
	var plane: Array = pres.sel.mirror_plane_of_context()
	if plane.is_empty(): return
	var lo := Vector3(INF, INF, INF); var hi := -lo
	for b in pres.sel.members_of(pres.sel.context_assembly()):
		for q in pres.body_tris.get(b, PackedVector3Array()):
			lo = lo.min(q); hi = hi.max(q)
	var p0: Vector3 = plane[0]; var n: Vector3 = plane[1]
	var basis: Array = Geo.plane_basis(n)
	var c := (lo + hi) * 0.5
	c -= n * (c - p0).dot(n)                       # the middle of the pair, on the plane
	var r := maxf((hi - lo).length() * 0.6, 50.0)
	var u: Vector3 = basis[0] * r; var v: Vector3 = basis[1] * r
	var quad := PackedVector3Array()
	for q in [c - u - v, c + u - v, c + u + v, c - u - v, c + u + v, c - u + v]: quad.append(q)
	plane_node.mesh = pres.tri_mesh(quad, pres.m.mat_plane)


func show_selection() -> void:
	if _sel_overlay == null: _sel_overlay = _overlay_node()
	if _sel_edges == null:
		_sel_edges = _overlay_node()
		_sel_edges.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		_sel_edges.extra_cull_margin = 0.05
	var t := PackedVector3Array()
	var segments := PackedVector3Array()
	for b in pres.sel.selection:
		t.append_array(pres.body_tris.get(b, PackedVector3Array()))
		var drawing: Dictionary = pres.profiles.drawing(b)
		if not drawing.is_empty():
			t.append_array(drawing.tris)
			segments.append_array(drawing.segments)
	_sel_overlay.mesh = pres.tri_mesh(t, pres.m.mat_selected) if not t.is_empty() else null
	var line_color: Color = pres.m.mat_selected.get_shader_parameter("color")
	line_color.a = 0.95
	_sel_edges.mesh = pres.line_mesh(segments, line_color, 3.0) if not segments.is_empty() else null


func show_siblings(sib: Array) -> void:
	"""Linked copies of the board you're pointing at, tinted (T12)."""
	var key := ",".join(sib)
	if key == _sibling_key: return
	_sibling_key = key
	if _sibling_overlay == null: _sibling_overlay = _overlay_node()
	_sibling_overlay.mesh = null
	var tris := PackedVector3Array()
	for b in sib: tris.append_array(pres.body_tris.get(b, PackedVector3Array()))
	if not tris.is_empty():
		_sibling_overlay.mesh = pres.tri_mesh(tris, pres.m.mat_sibling)


func forget_siblings() -> void:
	_sibling_key = "-"

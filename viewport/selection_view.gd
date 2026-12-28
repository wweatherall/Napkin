extends RefCounted
## Selection, context and sibling highlights (A33b), `pres.selection_view`: how each board looks now (show_board), the
## selection, the mirror plane and siblings, from selection.gd.
##
## Entry points: show_board, apply_context, show_selection, show_siblings, forget_siblings.

const Palette := preload("res://palette.gd")
const Geo := preload("res://tool_geometry.gd")

var pres                            # presenter.gd
var plane_node: MeshInstance3D      # the mirror plane, shown inside an entered mirror group (A11b)
var _sel_overlay: MeshInstance3D
var _sel_edges: MeshInstance3D
var _cutter_overlay: MeshInstance3D
var _cutter_edges: MeshInstance3D
var _overlap_overlay: MeshInstance3D
var _overlap_edges: MeshInstance3D
var _mat_overlap: ShaderMaterial
var solid_preview: Dictionary = {}  # {kind, cutters, targets, overlap_tris, overlap_edges} (H694)
var _group_outline: MeshInstance3D
var _source_outline: MeshInstance3D
var empty_slots_node: MeshInstance3D
var _sibling_overlay: MeshInstance3D
var _sibling_key := ""              # the siblings now tinted ("-": out of date, draw again)
var mat_selected: ShaderMaterial
var _lit := {}                      # what the selection's tint covers now, and what of it was just picked (T578)
var _picked := {}
var mat_outside := see_through(Palette.OUTSIDE)            # boards outside the group you're in
var mat_hidden_shown := see_through(Palette.HIDDEN_SHOWN)   # hidden boards, with View > Hidden geometry on
var mat_sibling: ShaderMaterial                               # linked copies of the board you're in (main's)


func _init(p) -> void:
	pres = p


static func see_through(colour: Color) -> StandardMaterial3D:
	"""Every lit material that isn't a shader comes from here (H895): with Godot's own shading, Burley, an Intel HD 3000
	leaves many pixels unlit, a speckle. The boards' shaders ask for Lambert too."""
	var mat := StandardMaterial3D.new()
	mat.diffuse_mode = BaseMaterial3D.DIFFUSE_LAMBERT
	mat.albedo_color = colour
	mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	return mat


func show_board(node: MeshInstance3D) -> void:
	"""How this board looks now and whether it can be clicked: the one place that writes a board's material, its
	edges' and its picking (H821). A confirmed board or a draft of one; the first reason that applies wins:
	  gone (deleted, hidden, or a live draft stands in for it): not shown, not clicked
	  outside the group you're in: grey, no edges, not clicked
	  a linked sibling of the board you're in: teal, not clicked
	  hidden, with View > Hidden geometry on: pale, clicked (to unhide it)
	  otherwise: wood, clicked
	On top of the last two, for a while: a wave (wood only: a running wave, the board's or its edges', W01) and a
	fade that lets clicks through to what's behind (T378). A draft is never outside, a sibling or hidden; a hole's
	draft its shaft covers stays clickable while unseen. Call it again whenever one of those reasons changes."""
	var draft := not node.has_meta("body_mesh")
	var bid := board_of(node)
	var sel = pres.sel
	var hidden: bool = not draft and sel.body_hidden.has(bid)
	var gone: bool = sel.body_deleted.has(bid) or (hidden and not sel.show_hidden) or (not draft and pres.draft_layer.stands_in(bid))
	var outside: bool = not draft and not sel.in_context(bid)
	var sibling: bool = outside and sel.is_context_sibling(bid)
	var wave: Array = pres.waves.running(node)                     # [faces, edges] materials, or []
	var faded: Material = pres.faded_material(node)
	var mat: Material = null
	if outside: mat = faded if faded != null else (mat_sibling if sibling else mat_outside)
	elif hidden: mat = mat_hidden_shown
	elif not wave.is_empty(): mat = wave[0]
	else: mat = faded
	node.material_override = mat
	node.visible = not gone and not node.get_meta("covered", false)
	var edges: MeshInstance3D = node.get_meta("edges", null)
	if edges != null:
		edges.material_override = null if wave.is_empty() else wave[1]
		edges.visible = not outside or sibling
	var layer: int = 0 if gone or outside else (pres.FADED_LAYER if faded != null else 1)
	for c in node.get_children():
		if c is StaticBody3D and c.has_meta("body_id"): c.collision_layer = layer


static func board_of(node: MeshInstance3D) -> String:
	if node.has_meta("body_mesh"): return String(node.name)
	for c in node.get_children():
		if c is StaticBody3D: return String(c.get_meta("body_id", ""))
	return ""


func _overlay_node() -> MeshInstance3D:
	var mi := MeshInstance3D.new(); pres.m.add_child(mi)
	return mi


func apply_palette() -> void:
	mat_outside.albedo_color = Palette.OUTSIDE
	mat_hidden_shown.albedo_color = Palette.HIDDEN_SHOWN
	if _mat_overlap != null: _mat_overlap.set_shader_parameter("color", Color(Palette.CUT.r, Palette.CUT.g, Palette.CUT.b, 0.72))
	show_selection()
	show_source()
	show_empty_slots()


func apply_context() -> void:
	"""Every board's look and picking afresh (show_board), then drawn profiles and lines outside the group you're in
	greyed and unpickable."""
	pres.sel.refresh_hidden()
	for node in pres.bodies_root.get_children():
		if node.has_meta("body_mesh"): show_board(node)
	for collider in pres.drafts_root.find_children("*", "StaticBody3D", true, false):
		if collider.has_meta("body_id"): show_board(collider.get_parent())
	for id in pres.profiles.rects:
		var shape: MeshInstance3D = pres.draft_layer.drafts.get(id)
		if shape == null: continue
		var visible: bool = not pres.sel.is_hidden(id)
		var inside: bool = visible and pres.sel.in_context(id)
		shape.visible = visible
		shape.material_override = null if inside else mat_outside
		for child in shape.get_children():
			if child is StaticBody3D: child.collision_layer = 2 if inside else 0
	for id in pres.profiles.loose_lines:
		var line: Node3D = pres.draft_layer.drafts.get("line:" + id)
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
	_source_outline.mesh = pres.line_mesh(segments, Palette.LINKED_LINE, 2.0)


func show_empty_slots() -> void:
	if empty_slots_node != null: empty_slots_node.mesh = null
	if not pres.sel.context.begins_with("row:"): return
	var segments := PackedVector3Array()
	for board: Dictionary in pres.sel.shown_boards:
		var bid: String = board.id
		var offsets: Array = board.get("empty_slots", [])
		if offsets.is_empty() or not pres.sel.in_context(bid): continue
		var edges: PackedVector3Array = pres.body_edges.get(bid, PackedVector3Array())
		for offset: Array in offsets:
			var delta := Vector3(offset[0], offset[1], offset[2])
			for i in range(0, edges.size(), 2):
				_append_dashed_edge(segments, edges[i] + delta, edges[i + 1] + delta)
	if segments.is_empty(): return
	if empty_slots_node == null:
		empty_slots_node = _overlay_node()
		empty_slots_node.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	empty_slots_node.mesh = pres.line_mesh(segments, Palette.EMPTY_SLOT, 1.5)


func linked_push_geometry(body: String, tris: PackedVector3Array) -> Array[PackedVector3Array]:
	"""Place the shared Push/Pull prism in each visible sibling's stock frame."""
	var previews: Array[PackedVector3Array] = []
	var assembly: String = pres.sel.context_assembly()
	if not (pres.sel.context.begins_with("component:") or pres.sel.context.begins_with("row:")
			or pres.sel.assembly_kind.get(assembly, "") == "component"):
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


func set_solid_preview(preview: Dictionary) -> void:
	"""Highlight Trim / Subtract cutter(s) in teal, the boards losing material in violet, and their overlapping volume (H694, G13/G20)."""
	solid_preview = preview
	show_selection()


func clear_solid_preview() -> void:
	if solid_preview.is_empty(): return
	solid_preview = {}
	show_selection()


func show_selection() -> void:
	if _sel_overlay == null: _sel_overlay = _overlay_node()
	if _sel_edges == null:
		_sel_edges = _overlay_node()
		_sel_edges.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		_sel_edges.extra_cull_margin = 0.05
	if _cutter_overlay == null: _cutter_overlay = _overlay_node()
	if _cutter_edges == null:
		_cutter_edges = _overlay_node()
		_cutter_edges.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		_cutter_edges.extra_cull_margin = 0.05
	if _overlap_overlay == null: _overlap_overlay = _overlay_node()
	if _overlap_edges == null:
		_overlap_edges = _overlay_node()
		_overlap_edges.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		_overlap_edges.extra_cull_margin = 0.05
	if _group_outline == null:
		_group_outline = _overlay_node()
		_group_outline.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		_group_outline.extra_cull_margin = 0.05
	if not solid_preview.is_empty():
		var target_tris := PackedVector3Array()
		for b in solid_preview.get("targets", []):
			target_tris.append_array(pres.body_tris.get(b, PackedVector3Array()))
		var cutter_tris := PackedVector3Array()
		var cutter_segs := PackedVector3Array()
		for b in solid_preview.get("cutters", []):
			cutter_tris.append_array(pres.body_tris.get(b, PackedVector3Array()))
			cutter_segs.append_array(pres.body_edges.get(b, PackedVector3Array()))
		var overlap_tris: PackedVector3Array = solid_preview.get("overlap_tris", PackedVector3Array())
		var overlap_segs: PackedVector3Array = solid_preview.get("overlap_edges", PackedVector3Array())
		if _mat_overlap == null:
			_mat_overlap = pres.m.mat_cut_hl.duplicate()
			_mat_overlap.set_shader_parameter("color", Color(Palette.CUT.r, Palette.CUT.g, Palette.CUT.b, 0.72))
			_mat_overlap.render_priority = 3
		_sel_overlay.mesh = pres.tri_mesh(target_tris, pres.m.mat_cut_hl) if not target_tris.is_empty() else null
		var lit := PackedVector3Array()
		for b in solid_preview.get("hover", []):
			lit.append_array(pres.body_edges.get(b, PackedVector3Array()))
		_sel_edges.mesh = pres.line_mesh(lit, Palette.SELECTED_LINE, 4.5) if not lit.is_empty() else null
		_cutter_overlay.mesh = pres.tri_mesh(cutter_tris, pres.m.mat_sibling) if not cutter_tris.is_empty() else null
		var cut_line_color := Palette.LINKED_LINE   # teal: the cutter; violet is the board that loses material (H726)
		_cutter_edges.mesh = pres.line_mesh(cutter_segs, cut_line_color, 3.0) if not cutter_segs.is_empty() else null
		_overlap_overlay.mesh = pres.tri_mesh(overlap_tris, _mat_overlap) if not overlap_tris.is_empty() else null
		_overlap_edges.mesh = pres.line_mesh(overlap_segs, Color(Palette.CUT.r, Palette.CUT.g, Palette.CUT.b, 1.0), 3.5) if not overlap_segs.is_empty() else null
		var p_group_segments := _selected_group_outline_segments()
		var p_group_color := Color(Palette.SELECTED_LINE, 0.95)
		_group_outline.mesh = pres.line_mesh(p_group_segments, p_group_color, 2.5) if not p_group_segments.is_empty() else null
		return
	_cutter_overlay.mesh = null
	_cutter_edges.mesh = null
	_overlap_overlay.mesh = null
	_overlap_edges.mesh = null
	var lit := {}
	var picked := {}
	var t := PackedVector3Array()            # lit already, then what was just picked, which the light spreads over
	var fresh := PackedVector3Array()
	var segments := PackedVector3Array()
	for b in pres.sel.selection:
		var tris: PackedVector3Array = pres.body_tris.get(b, PackedVector3Array()).duplicate()
		var drawing: Dictionary = pres.profiles.drawing(b)
		if not drawing.is_empty():
			tris.append_array(drawing.tris)
			segments.append_array(drawing.segments)
		if _is_fresh(b): fresh.append_array(tris); picked[b] = b
		else: t.append_array(tris)
		lit[b] = true
	for edge in pres.sel.edges:
		if pres.sel.in_drawing(): segments.append_array([edge.a, edge.b])       # a side of a drawn rectangle (H884)
		elif not pres.sel.is_hidden(edge.body) and _has_edge(edge):
			segments.append_array(edge_segments(edge))
	for face in pres.sel.faces:
		if pres.sel.is_hidden(face.body): continue
		var regions: FaceRegions = pres.face_regions(face.body)
		var index := regions.find(face.normal, face.point)
		if index < 0: continue
		if _is_fresh(face): fresh.append_array(regions.faces[index].tris); picked[face] = face.body
		else: t.append_array(regions.faces[index].tris)
		lit[face] = true
	var kept := t.size()
	t.append_array(fresh)
	_sel_overlay.mesh = pres.tri_mesh(t, mat_selected, false, kept) if not t.is_empty() else null
	if not fresh.is_empty() and picked != _picked:
		pres.light.select(picked.values(), _sel_overlay.mesh.get_aabb() if kept == 0 else _box(fresh))
	_lit = lit
	_picked = picked
	var line_color := Color(Palette.SELECTED_LINE, 0.95)
	_sel_edges.mesh = pres.line_mesh(segments, line_color, 3.0) if not segments.is_empty() else null
	var group_segments := _selected_group_outline_segments()
	var group_color := Color(Palette.SELECTED_LINE, 0.95)
	_group_outline.mesh = pres.line_mesh(group_segments, group_color, 2.5) if not group_segments.is_empty() else null


func _is_fresh(key: Variant) -> bool:
	"""Just picked: not in the tint before, or still being spread over (the tint is drawn again for other reasons)."""
	return not _lit.has(key) or (_picked.has(key) and pres.light.selecting())


static func _box(tris: PackedVector3Array) -> AABB:
	var box := AABB(Geo.m2g(tris[0]), Vector3.ZERO)
	for q in tris: box = box.expand(Geo.m2g(q))
	return box


static func _append_dashed_edge(segments: PackedVector3Array, start: Vector3, finish: Vector3) -> void:
	var edge := finish - start
	var dashes := clampi(ceili(edge.length() / 20.0), 2, 30)
	for dash in dashes:
		segments.append(start + edge * (float(dash) / dashes))
		segments.append(start + edge * ((dash + 0.6) / dashes))


func _selected_group_outline_segments() -> PackedVector3Array:
	var groups := {}
	var inside: String = pres.sel.context_assembly()
	for b in pres.sel.selection:
		var unit: Dictionary = pres.sel.unit_of(b)
		if unit.get("kind", "") == "assembly":
			groups[unit.id] = unit.bodies
		elif inside == "" and pres.sel.body_assembly.get(b, "") != "":
			var aid: String = pres.sel.body_assembly[b]
			if aid != inside:
				groups[aid] = pres.sel.members_of(aid)
	var segments := PackedVector3Array()
	for aid in groups:
		var lo := Vector3(INF, INF, INF)
		var hi := -lo
		for m_id in groups[aid]:
			if pres.sel.is_hidden(m_id): continue
			for q in pres.body_tris.get(m_id, PackedVector3Array()):
				lo = lo.min(q)
				hi = hi.max(q)
		if lo.x > hi.x: continue
		var pad := Vector3(0.5, 0.5, 0.5)
		lo -= pad
		hi += pad
		var c000 := Vector3(lo.x, lo.y, lo.z); var c100 := Vector3(hi.x, lo.y, lo.z)
		var c010 := Vector3(lo.x, hi.y, lo.z); var c110 := Vector3(hi.x, hi.y, lo.z)
		var c001 := Vector3(lo.x, lo.y, hi.z); var c101 := Vector3(hi.x, lo.y, hi.z)
		var c011 := Vector3(lo.x, hi.y, hi.z); var c111 := Vector3(hi.x, hi.y, hi.z)
		for pair in [[c000, c100], [c100, c110], [c110, c010], [c010, c000],
				[c001, c101], [c101, c111], [c111, c011], [c011, c001],
				[c000, c001], [c100, c101], [c110, c111], [c010, c011]]:
			_append_dashed_edge(segments, pair[0], pair[1])
	return segments


func _has_edge(edge: Dictionary) -> bool:
	var segments: PackedVector3Array = pres.body_edges.get(edge.body, PackedVector3Array())
	var key := Geo.edge_key(edge.a, edge.b)
	for i in range(0, segments.size(), 2):
		if Geo.edge_key(segments[i], segments[i + 1]) == key: return true
	return false


func edge_segments(edge: Dictionary) -> PackedVector3Array:
	"""Every segment of the FreeCAD edge a {body, a, b} reference lies on (T282): a whole circle or arc, not one
	piece of it. Just its own segment when the board's edges aren't known (a draft)."""
	var regions: FaceRegions = pres.face_regions(edge.body)
	var index := regions.edge_index(edge.a, edge.b)
	return PackedVector3Array(regions.runs[index]) if index >= 0 else PackedVector3Array([edge.a, edge.b])


func whole_edge(edge: Dictionary) -> Dictionary:
	"""One reference per FreeCAD edge (T282): a click anywhere on a curved edge names it by the same segment (its
	first), so picking it twice is the same pick. Ends ordered as board_edge orders them."""
	var regions: FaceRegions = pres.face_regions(edge.body)
	var index := regions.edge_index(edge.a, edge.b)
	if index < 0: return edge
	var run: PackedVector3Array = regions.runs[index]
	var a := run[0]
	var b := run[1]
	if b < a:
		var swap := a
		a = b
		b = swap
	var out := edge.duplicate()
	out.a = a
	out.b = b
	return out


func face_at(body: String, normal: Vector3, point: Vector3, tri := -1) -> Dictionary:
	"""The face at a point; `tri`, the triangle a pick hit there, finds it at once. Not with a snapped point: a snap
	moves the point and leaves the triangle."""
	var regions: FaceRegions = pres.face_regions(body)
	var index := regions.face_of_triangle(tri)
	if index == -1: index = regions.find(normal, point)
	if index == -1: return {}
	return regions.face_ref(body, index, normal)


func adjacent_faces(part: Dictionary) -> Array:
	var regions: FaceRegions = pres.face_regions(part.body)
	var neighbors := {}
	var edge := regions.edge_index(part.a, part.b) if part.has("a") and regions.exact else -1      # whole FreeCAD faces only
	if edge >= 0:
		for index in regions.faces_along(edge): neighbors[index] = true
	elif part.has("a"):
		for key in regions.segments:
			var segment: Array = regions.segments[key]
			if not segment.all(func(p): return p.distance_to(Geometry3D.get_closest_point_to_segment(p, part.a, part.b)) < FaceRegions.TOL):
				continue
			for index in regions.by_edge[key]:
				neighbors[index] = true
	else:
		var face := regions.find(part.normal, part.point)
		if face == -1: return []
		for key in regions.edges_round(face):
			for index in regions.by_edge[key]:
				if index != face: neighbors[index] = true
	return neighbors.keys().map(func(index): return regions.face_ref(part.body, index))


class FaceRegions:
	## A board's faces as triangle regions. With FreeCAD's face runs (T282) each region is one FreeCAD face, curved
	## or flat, and each edge run one FreeCAD edge. Without them (a draft, an older worker's file) neighboring
	## coplanar triangles join across tessellation diagonals, a feature edge remaining a boundary.
	## Its parts are made when first asked for: with runs a face is a slice of the mesh, so finding one needs no edges;
	## `segments`, `by_edge` and each face's `edges` come with the first ask for neighbours (H810). Read a face through
	## `face(i)`: with runs, `faces[i]` is empty until then.
	## All indices here are temporary mesh lookups. References handed to tools contain only model geometry.
	const TOL := 0.001
	const COPLANAR_ANGLE_SQ := 1e-8
	const GRID_MM := 1.0               # the cell size for finding boundary pieces near an edge
	const CURVE_TOL := 0.11            # mm: a curved edge's segments and its faces' mesh both lie within FreeCAD's 0.1 mm deflection of it
	const COARSE_TOL := 0.51           # mm: the same along an edge between two big curved faces, meshed coarser (worker common.py MESH_SAG_MAX)
	const CURVED_HIT_MM := 0.51        # how far a curved face's interior anchor may sit from its triangles after a new mesh (the nearest wins)
	var faces: Array[Dictionary] = []
	var segments := {}:                # undirected mesh edge key -> endpoints
		get:
			_need_edges()
			return segments
	var by_edge := {}:                 # undirected mesh edge key -> incident faces
		get:
			_need_edges()
			return by_edge
	var exact := false                 # regions are FreeCAD's own faces
	var runs: Array[PackedVector3Array] = []   # FreeCAD's edges: each one's segments (pairs), in export order
	var run_of := {}                   # feature segment key -> its edge's index in runs
	var _tris: PackedVector3Array
	var _starts := PackedInt32Array()  # with runs: each face's first triangle, then the total
	var _by_anchor := {}               # a made face's anchor point -> its index
	var _has_edges := false
	var _run_faces := {}               # edge index -> faces along it (filled when first asked)
	var _linked := false
	var _at_node := {}                 # boundary node key -> the boundary pieces meeting there (once linked)
	var _grid := {}                    # cell -> boundary pieces whose middle is in it (made when first needed)

	func _init(tris: PackedVector3Array, feature_edges: PackedVector3Array, face_runs := PackedInt32Array(),
			edge_runs := PackedInt32Array()) -> void:
		_tris = tris
		_read_edge_runs(feature_edges, edge_runs)
		if _sums_to(face_runs, tris.size() / 3):
			exact = true
			var start := 0
			for count in face_runs:
				if count > 0:
					_starts.append(start)
					faces.append({})
				start += count
			_starts.append(start)
		else:
			_group(feature_edges)

	func _group(feature_edges: PackedVector3Array) -> void:
		"""Without runs: join neighbouring coplanar triangles, a feature edge staying a boundary."""
		_has_edges = true
		var features := {}
		for i in range(0, feature_edges.size(), 2):
			features[Geo.edge_key(feature_edges[i], feature_edges[i + 1])] = true
		var mesh_edges := {}
		var triangle_edges := []
		var normals := PackedVector3Array()
		for i in range(0, _tris.size(), 3):
			var keys := _triangle_keys(i / 3)
			for key in keys:
				if not mesh_edges.has(key): mesh_edges[key] = []
				mesh_edges[key].append(normals.size())
			triangle_edges.append(keys)
			normals.append(_normal(i / 3))
		var assigned := {}
		for seed in normals.size():
			if assigned.has(seed): continue
			var normal := normals[seed]
			var stack := [seed]
			var members := []
			assigned[seed] = true
			while not stack.is_empty():
				var i: int = stack.pop_back()
				members.append(i)
				for key in triangle_edges[i]:
					if features.has(key): continue
					for j in mesh_edges[key]:
						if assigned.has(j) or normals[j].cross(normal).length_squared() > COPLANAR_ANGLE_SQ: continue
						assigned[j] = true
						stack.append(j)
			var face := _make_face(members)
			face.edges = _bound(members, faces.size(), triangle_edges)
			faces.append(face)
		_drop_diagonals()

	func _need_edges() -> void:
		if _has_edges: return
		_has_edges = true                    # first: `segments` and `by_edge` ask again below
		for i in faces.size():
			face(i).edges = _bound(range(_starts[i], _starts[i + 1]), i)
		_drop_diagonals()

	func _triangle_keys(tri: int) -> Array:
		var a := _tris[tri * 3]
		var b := _tris[tri * 3 + 1]
		var c := _tris[tri * 3 + 2]
		var keys := []
		for pair in [[a, b], [b, c], [c, a]]:
			var key := Geo.edge_key(pair[0], pair[1])
			segments[key] = pair
			keys.append(key)
		return keys

	func _bound(members, index: int, triangle_edges := []) -> Dictionary:
		"""The mesh edges only one of these triangles has, noted as face `index`'s."""
		var boundary := {}
		for i in members:
			for key in (_triangle_keys(i) if triangle_edges.is_empty() else triangle_edges[i]):
				if not boundary.erase(key): boundary[key] = true
		for key in boundary:
			if not by_edge.has(key): by_edge[key] = []
			by_edge[key].append(index)
		return boundary

	func _drop_diagonals() -> void:
		"""Diagonals are useful during the grouping only."""
		for key in segments.keys():
			if not by_edge.has(key): segments.erase(key)

	static func _sums_to(counts: PackedInt32Array, total: int) -> bool:
		if counts.is_empty() or total == 0: return false
		var sum := 0
		for c in counts:
			if c < 0: return false
			sum += c
		return sum == total

	func _read_edge_runs(feature_edges: PackedVector3Array, edge_runs: PackedInt32Array) -> void:
		if not _sums_to(edge_runs, feature_edges.size() / 2): return
		var start := 0
		for count in edge_runs:
			var run := feature_edges.slice(start * 2, (start + count) * 2)
			for i in range(0, run.size(), 2):
				var key := Geo.edge_key(run[i], run[i + 1])
				if not run_of.has(key): run_of[key] = runs.size()
			runs.append(run)
			start += count

	func _normal(tri: int) -> Vector3:
		var a := _tris[tri * 3]
		return (_tris[tri * 3 + 2] - a).cross(_tris[tri * 3 + 1] - a).normalized()       # clockwise from outside

	func _make_face(members) -> Dictionary:
		var region := PackedVector3Array()
		var point := Vector3.ZERO
		var biggest := 0
		var largest := -1.0
		for i in members:
			var a := _tris[i * 3]
			var b := _tris[i * 3 + 1]
			var c := _tris[i * 3 + 2]
			region.append_array([a, b, c])
			var area := (b - a).cross(c - a).length_squared()
			if area > largest:
				largest = area
				point = (a + b + c) / 3.0
				biggest = i
		var normal := _normal(biggest)
		return {"normal": normal, "point": point, "tris": region, "curved": not Geo.flat(region, normal, point)}

	func face(index: int) -> Dictionary:
		if faces[index].is_empty():
			faces[index] = _make_face(range(_starts[index], _starts[index + 1]))
			_by_anchor[faces[index].point] = index
		return faces[index]

	func face_of_triangle(tri: int) -> int:
		"""The face a triangle of the mesh belongs to; -1 when FreeCAD's faces aren't known (a draft)."""
		if not exact or tri < 0 or tri * 3 >= _tris.size(): return -1
		return _starts.bsearch(tri, false) - 1

	func find(normal: Vector3, point: Vector3) -> int:
		var made: int = _by_anchor.get(point, -1)            # a face's own reference: no search
		if made >= 0 and (faces[made].curved or absf(normal.dot(faces[made].normal)) >= 0.999): return made
		var curved := -1
		var nearest := CURVED_HIT_MM
		for i in faces.size():
			var at := face(i)
			var tris: PackedVector3Array = at.tris
			if at.curved:
				# A curved face: the triangle under the anchor, wherever it faces (the anchor is on the mesh).
				for j in range(0, tris.size(), 3):
					var hit: Variant = Geometry3D.ray_intersects_triangle(point + normal, -normal, tris[j], tris[j + 1], tris[j + 2])
					if hit == null: continue
					var gap: float = (hit as Vector3).distance_to(point)
					if gap < nearest:
						nearest = gap
						curved = i
				continue
			if absf(normal.dot(at.normal)) < 0.999 or absf((point - at.point).dot(at.normal)) > TOL:
				continue
			for j in range(0, tris.size(), 3):
				var hit: Variant = Geometry3D.ray_intersects_triangle(point + normal, -normal, tris[j], tris[j + 1], tris[j + 2])
				if hit != null: return i
		return curved

	func face_ref(body: String, index: int, facing := Vector3.ZERO) -> Dictionary:
		var at := face(index)
		var normal: Vector3 = at.normal
		if normal.dot(facing) < 0.0 and not at.curved: normal = -normal
		return {"body": body, "normal": normal, "point": at.point}

	func edge_index(a: Vector3, b: Vector3) -> int:
		"""Which FreeCAD edge a feature segment is part of; -1 when the edges aren't known."""
		return run_of.get(Geo.edge_key(a, b), -1)

	func faces_along(edge: int) -> Array:
		"""The faces (indices) a FreeCAD edge bounds. The mesh's boundary pieces are chained between FreeCAD's
		vertices (every edge's two ends) and each chain is matched to the edge with the same ends, all edges at once
		on the first ask. A curved edge's segments and the mesh's own boundary are different chords of the same
		curve, so where ends alone don't tell edges apart, and for an edge no chain matched, the pieces are matched
		within FreeCAD's mesh deflection instead of by key."""
		if not _linked: _link_runs()
		if _run_faces.has(edge): return _run_faces[edge]
		var run := runs[edge]
		var near := {}
		if _run_length(run) > TOL:
			for tol in [CURVE_TOL, COARSE_TOL]:       # the looser one only for an edge nothing else fits
				near = _near_run(run, tol)
				if not near.is_empty(): break
		_run_faces[edge] = near.keys()
		return _run_faces[edge]

	func _near_run(run: PackedVector3Array, tol: float) -> Dictionary:
		"""The faces whose boundary runs along this edge within `tol`, or the one it runs through."""
		var near := {}
		for key in _pieces_near(run):
			var piece: Array = segments[key]
			if _along_run(run, piece[0], piece[1], tol):
				for f in by_edge[key]: near[f] = true
		if not near.is_empty(): return near
		# A seam (a hole wall's own join) is inside its face, not a boundary: of the faces at its ends (all of
		# them on a closed surface like a sphere), the one whose mesh it runs through.
		var mid := (run[0] + run[1]) / 2.0
		var at_end := {}
		for n in [_node(run[0]), _node(run[run.size() - 1])]:
			for key in _at_node.get(n, []):
				for f in by_edge[key]: at_end[f] = true
		if at_end.is_empty():
			for f in faces.size(): at_end[f] = true
		var order: Array = at_end.keys()
		order.sort_custom(func(f, g): return face(f).tris.size() < face(g).tris.size())    # one face holds a seam: try the small ones first
		for f in order:
			var tris: PackedVector3Array = face(f).tris
			for j in range(0, tris.size(), 3):
				if _gap_to_triangle(mid, tris[j], tris[j + 1], tris[j + 2]) <= tol: return {f: true}
		return near

	func _pieces_near(run: PackedVector3Array) -> Array:
		"""Boundary pieces whose middles lie within a grid cell of the edge (the grid is made on the first ask)."""
		if _grid.is_empty():
			for key in by_edge:
				var piece: Array = segments[key]
				var cell := Vector3i(((piece[0] + piece[1]) / (2.0 * GRID_MM)).floor())
				if not _grid.has(cell): _grid[cell] = []
				_grid[cell].append(key)
		var found := {}
		for i in range(0, run.size(), 2):
			var steps := maxi(1, ceili(run[i].distance_to(run[i + 1]) * 2.0 / GRID_MM))
			for k in steps + 1:
				var cell := Vector3i((run[i].lerp(run[i + 1], float(k) / steps) / GRID_MM).floor())
				for dx in [-1, 0, 1]:
					for dy in [-1, 0, 1]:
						for dz in [-1, 0, 1]:
							for key in _grid.get(cell + Vector3i(dx, dy, dz), []): found[key] = true
		return found.keys()

	func _link_runs() -> void:
		_linked = true
		var ends := {}                 # node key -> true: FreeCAD's vertices, every edge's two ends
		var runs_at := {}              # the two end keys -> edges with those ends
		for i in runs.size():
			var run := runs[i]
			if _run_length(run) <= TOL: continue      # a degenerate edge (a sphere's pole) bounds nothing to pick
			var pair := _pair(_node(run[0]), _node(run[run.size() - 1]))
			for n in pair.split("|"): ends[n] = true
			if not runs_at.has(pair): runs_at[pair] = []
			runs_at[pair].append(i)
		var at_node := _at_node
		var pieces := []               # boundary pieces with two distinct ends (a pole's zero-length piece is left out)
		for key in by_edge:
			var nodes: PackedStringArray = key.split("|")
			if nodes[0] == nodes[1]: continue
			pieces.append(key)
			for n in nodes:
				if not at_node.has(n): at_node[n] = []
				at_node[n].append(key)
		var seen := {}
		for key in pieces:
			if seen.has(key): continue
			seen[key] = true
			var chain := [key]
			var tips := []
			for first in key.split("|"):
				var n: String = first
				var prev: String = key
				while not ends.has(n) and at_node[n].size() == 2:
					var next: String = at_node[n][0] if at_node[n][1] == prev else at_node[n][1]
					if seen.has(next): break
					seen[next] = true
					chain.append(next)
					var nodes := next.split("|")
					n = nodes[0] if nodes[1] == n else nodes[1]
					prev = next
				tips.append(n)
			var candidates: Array = runs_at.get(_pair(tips[0], tips[1]), [])
			var found := -1
			if candidates.size() == 1:
				found = candidates[0]
			else:
				var mid: Array = segments[chain[chain.size() / 2]]
				for tol in [CURVE_TOL, COARSE_TOL]:
					for i in candidates:
						if found < 0 and _along_run(runs[i], mid[0], mid[1], tol): found = i
			if found < 0: continue
			var near := {}
			for f in _run_faces.get(found, []): near[f] = true
			for piece in chain:
				for f in by_edge[piece]: near[f] = true
			_run_faces[found] = near.keys()

	static func _gap_to_triangle(p: Vector3, a: Vector3, b: Vector3, c: Vector3) -> float:
		var n := (b - a).cross(c - a)
		if n.length_squared() > 0.0:
			var on := p - n.normalized() * (p - a).dot(n.normalized())
			if (b - a).cross(on - a).dot(n) >= 0.0 and (c - b).cross(on - b).dot(n) >= 0.0 and (a - c).cross(on - c).dot(n) >= 0.0:
				return p.distance_to(on)
		var gap := INF
		for edge in [[a, b], [b, c], [c, a]]:
			gap = minf(gap, p.distance_to(Geometry3D.get_closest_point_to_segment(p, edge[0], edge[1])))
		return gap

	static func _node(p: Vector3) -> String:
		return "%.2f,%.2f,%.2f" % [p.x, p.y, p.z]           # the same rounding as Geo.edge_key's ends

	static func _pair(a: String, b: String) -> String:
		return a + "|" + b if a < b else b + "|" + a

	func edges_round(index: int) -> Dictionary:
		"""The mesh edges bounding a face, as keys of `segments`."""
		_need_edges()
		return faces[index].edges

	func edges_of(face: int) -> Array:
		"""The FreeCAD edges (indices) bounding a face, holes included."""
		var out := []
		for edge in runs.size():
			if faces_along(edge).has(face): out.append(edge)
		return out

	static func _run_length(run: PackedVector3Array) -> float:
		var length := 0.0
		for i in range(0, run.size(), 2): length += run[i].distance_to(run[i + 1])
		return length

	static func _along_run(run: PackedVector3Array, p: Vector3, q: Vector3, tol := CURVE_TOL) -> bool:
		"""A mesh piece p-q is a chord of this edge: both ends within the mesh deflection of it, and running along
		it, not across it (a tiny piece of a hole's rim beside its seam is near the seam but crosses it)."""
		if p.distance_to(q) <= TOL or not _on_run(run, p, tol) or not _on_run(run, q, tol): return false
		var mid := (p + q) / 2.0
		var best := INF
		var along := Vector3.ZERO
		for i in range(0, run.size(), 2):
			var gap := mid.distance_to(Geometry3D.get_closest_point_to_segment(mid, run[i], run[i + 1]))
			if gap < best and run[i].distance_to(run[i + 1]) > TOL:
				best = gap
				along = (run[i + 1] - run[i]).normalized()
		return absf(along.dot((q - p).normalized())) > 0.9

	static func _on_run(run: PackedVector3Array, p: Vector3, tol: float) -> bool:
		for i in range(0, run.size(), 2):
			if p.distance_to(Geometry3D.get_closest_point_to_segment(p, run[i], run[i + 1])) <= tol: return true
		return false


func show_siblings(sib: Array) -> void:
	"""Linked copies of the board you're pointing at, tinted (T12)."""
	var shown := sib.filter(func(b): return not pres._faint_copies.has(b))
	var key := ",".join(shown)
	if key == _sibling_key: return
	_sibling_key = key
	if _sibling_overlay == null: _sibling_overlay = _overlay_node()
	_sibling_overlay.mesh = null
	var tris := PackedVector3Array()
	for b in shown: tris.append_array(pres.body_tris.get(b, PackedVector3Array()))
	if not tris.is_empty():
		_sibling_overlay.mesh = pres.tri_mesh(tris, pres.m.mat_sibling)


func forget_siblings() -> void:
	_sibling_key = "-"

extends Node3D
## Drawings inside a board, seen through its wood while a tool turns `drawings_in_wood` on (H884, H900): `pres.in_wood`.
##
## The stroke being drawn shows faint through whatever is in front of it; a saved line, arc or outline only where it runs
## inside a board, so what merely lies behind one stays hidden. What shows can be snapped to and clicked (inference.gd asks `board_of`).
## Entry points: show_saved, preview, board_of.
const Geo := preload("res://tool_geometry.gd")
const Palette := preload("res://palette.gd")
const WIDTH := 2.0

var pres                                # presenter.gd
var showing := false                    # a drawing tool is on
var _boards := {}                       # drawing id -> the board it runs inside, for those shown
var _found := {}                        # drawing id -> {pts, near, board}: worked out again when it or a board near it changes
var _saved := MeshInstance3D.new()
var _drawn := MeshInstance3D.new()


func _init(p) -> void:
	pres = p
	name = "InWood"
	for node in [_saved, _drawn]:
		node.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		add_child(node)


func show_saved(on: bool) -> void:
	"""A drawing tool is on (or something it draws among has changed), or off."""
	showing = on
	_boards = {}
	var segments := PackedVector3Array()
	if on:
		var kept := {}
		for id in pres.profiles.loose_lines.keys() + pres.profiles.rects.keys():
			if _boards.has(id) or pres.sel.is_hidden(id) or not pres.sel.in_context(id): continue
			var lines: PackedVector3Array = pres.profiles.outline(id)
			var board := _board_round(id, lines)
			kept[id] = _found[id]
			if board == "": continue
			_boards[id] = board
			segments.append_array(lines)
		_found = kept
	_saved.mesh = _faint(segments)


func preview(segments: PackedVector3Array) -> void:
	_drawn.mesh = _faint(segments)


func board_of(id: String) -> String:
	"""The board the drawing `id` shows through, "" for one that isn't inside a board or isn't shown."""
	return _boards.get(id, "")


func _faint(segments: PackedVector3Array) -> ArrayMesh:
	if segments.size() < 2: return null
	return pres.through(pres.line_mesh(segments, Palette.DRAWING_IN_WOOD, WIDTH))


func _board_round(id: String, lines: PackedVector3Array) -> String:
	var near := {}
	if lines.size() >= 2:
		var box := AABB(lines[0], Vector3.ZERO)
		for p in lines: box = box.expand(p)
		for bid in pres.body_tris:
			if pres.sel.is_hidden(bid): continue
			var tris: PackedVector3Array = pres.body_tris[bid]
			if Geo.box_of(tris).intersects(box.grow(0.1)): near[bid] = tris
	var was: Dictionary = _found.get(id, {})
	if not was.is_empty() and was.pts == lines and was.near == near: return was.board
	var board := ""
	for bid in near:
		if _runs_inside(near[bid], lines): board = bid; break
	_found[id] = {"pts": lines, "near": near, "board": board}
	return board


static func _runs_inside(tris: PackedVector3Array, lines: PackedVector3Array) -> bool:
	# A few places along it: a curve comes in many short pieces, and one of them says as much as its neighbours.
	var pieces := lines.size() / 2
	var steps := maxi(1, pieces / 6)
	for i in range(0, pieces, steps):
		for t in ([0.5] if pieces > 4 else [0.25, 0.5, 0.75, 1.0]):
			if Geo.inside(tris, lines[i * 2].lerp(lines[i * 2 + 1], t)): return true
	return false

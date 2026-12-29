extends Node
## Selection and context (A33b, T41): what a click stands for and what's picked.
## It owns the selection, the context you've entered (an assembly or an array row), which board belongs to which
## assembly / row / family / array / mirror pair (from FreeCAD's board list), which boards are hidden (from the ops),
## and the board under the cursor. Its actions (hide, unhide, make an assembly, make unique, detach) append ops to
## the document (document.gd) and sync. It draws nothing: main.gd (later the presenter) draws what the signals say.
##
## From outside, a board in an assembly stands for the whole assembly, and a copy in an array for its whole row
## (T20, I32). Double-click (Select) enters one: the rest greys out and can't be picked; new boards drawn inside
## join the assembly; inside an array a copy moves alone (it leaves the row). Esc or clicking empty space outside leaves.
## Hide (T28, I37) is an ordinary undoable op ("hide", saved as each board's SSHidden), so the hidden set follows
## from the ops at once: hide and its undo show at once.
##
## The worker reports the ancestry and display name of every board and drawing.
## Predicts deleted IDs from desired `delete` ops so presenter suppresses confirmed nodes and draft collisions at once.
## Entry points: set_boards, unit_of, in_context, is_context_sibling, edit_blocked, enter_context_of, leave_context,
## set_selection, select_all, whole_of, refresh_hidden, is_hidden, delete_selected, hide_selected, unhide, make_assembly,
## linked_op.

signal selection_changed            # board IDs or geometric parts were set
signal context_changed              # entered or left an assembly / array
signal hidden_changed(by_op: bool)  # the hidden set or View > Hidden geometry changed (by_op: a hide / unhide op)
signal links_changed                # a board left its family or array (the sibling highlight is out of date)
signal say(txt: String)             # a status-bar message

const Computer := preload("res://computer.gd")
const Commands := preload("res://commands.gd")
const LeftHand := preload("res://left_hand.gd")

var doc                             # document.gd: ops, counters, sync()
var drawing_owner: Callable = func(_id): return null
var drawing_with: Callable = func(id): return [id]     # every line and outline of the drawing `id` is part of (profiles.gd `touching`)
var sides_without: Callable = func(_id, _gone): return []     # a rectangle's or polygon's other sides, as line ops (profiles.gd)
var has_board: Callable = func(_b): return true   # is this board in the model (confirmed or drafted)
var everything: Callable = func(): return shown_boards.map(func(b): return b.id)     # every board and drawing on screen

var selection: Array = []
var edges: Array = []               # {body, a, b}: endpoints in model mm
var faces: Array = []               # {body, normal, point}: outward normal and interior point in model mm
var selection_from_box := false
var context := ""                   # "" outside; "assembly:<id>", "row:<original>", or "component:<bid>" inside
const MODEL_LEVEL := {"kind": "model", "id": "", "label": "Model"}
var _drawing := []                  # inside a drawing: all of it, the lines a deleted side left too (H884)
var _level_paths := {}              # picked board or drawing -> levels from Model to that object
var _paths_by_context := {}         # kind:id -> levels ending at that context
var _context_parent := ""           # fallback for a board list without paths
var assembly_kind := {}             # assembly id -> native kind
var _assembly_members := {}         # assembly id -> board IDs, including descendants
var _assembly_parents := {}         # nested assembly id -> its parent assembly
var _mirror_assemblies := {}        # assembly id -> true for a mirrored pair, by its level (H878)
var shown_boards: Array = []         # the export on screen, including a remembered undo state
var body_assembly := {}             # board id -> assembly id, "" if none
var body_row := {}                  # board id -> the original its array row was copied from, "" if none
var body_family := {}               # board id -> its family (shared definition), "" if it isn't linked
var body_array := {}                # board id -> the array it's a copy in, "" if none
var body_station := {}              # board id in a row -> {at: Transform3D, part}: where its row places its copy
var body_mirror_plane := {}         # mirrored board id -> [point, normal] of its plane (model mm)
var body_deleted := {}             # board ids removed by delete ops (immediate prediction)
var body_hidden := {}               # board id -> true while it's hidden (refresh_hidden() works it out from the ops)
var show_hidden := false            # View > Hidden geometry: hidden boards shown pale and pickable
var hover_body := ""                # the board under the cursor (Make unique / Detach / Hide act on it)
var right_clicked := ""             # while its right-click menu acts: a board that click picked out of a whole row (H697)


# ---------------- what FreeCAD says each board belongs to ----------------

func set_boards(data: Array) -> void:
	"""Each confirmed board's family, array, assembly, row and mirror plane."""
	shown_boards = data
	var previous := body_row.duplicate()
	body_family = {}; body_array = {}; body_assembly = {}; body_row = {}; assembly_kind = {}
	for b in data:
		var bid: String = b["id"]
		body_family[bid] = b.get("family", ""); body_array[bid] = b.get("array", "")
		body_assembly[bid] = b.get("assembly", ""); body_row[bid] = b.get("row", "")
		if b.has("assembly_kind"): assembly_kind[body_assembly[bid]] = b["assembly_kind"]
		var st: Array = b.get("station", [])
		if st.size() == 3:
			var q: Array = st[1]
			body_station[bid] = {"at": Transform3D(Basis(Quaternion(q[0], q[1], q[2], q[3]).normalized()), Vector3(st[0][0], st[0][1], st[0][2])), "part": st[2]}
		else: body_station.erase(bid)
		var mp: Array = b.get("mirror_plane", [])
		if mp.size() == 2: body_mirror_plane[bid] = [Vector3(mp[0][0], mp[0][1], mp[0][2]), Vector3(mp[1][0], mp[1][1], mp[1][2])]
		else: body_mirror_plane.erase(bid)

	if context.begins_with("row:"):
		var source := context.substr(4)
		if previous.values().has(source) and not body_row.values().has(source):
			var next := ""
			for b in body_row:
				if previous.get(b, "") == source and body_row[b] != "": next = "row:" + body_row[b]; break
			context = next
			context_changed.emit()
	elif context.begins_with("component:"):
		var entered := context.substr(10)
		if not _paths_by_context.has(context) and not body_family.has(entered):
			var next := _context_parent if (_context_parent != "" and body_assembly.values().has(_context_parent.substr(9))) else ""
			_context_parent = ""
			context = next
			if not edges.is_empty() or not faces.is_empty(): set_parts([], [])
			context_changed.emit()
	# A whole row selected stays whole when its Number changes (H292): the copies it gains join the selection.
	var whole_rows := {}
	for r in previous.values():
		if r != "" and not whole_rows.has(r):
			whole_rows[r] = previous.keys().all(func(b): return previous[b] != r or selection.has(b))
	for b in body_row:
		if whole_rows.get(body_row[b], false) and not selection.has(b): selection.append(b)
	selection = selection.filter(func(b): return body_family.has(b) or drawing_owner.call(b) != null)


func _level_key(level: Dictionary) -> String:
	return "" if level.kind == "model" else "%s:%s" % [level.kind, level.id]


func update_level_paths(paths: Dictionary) -> void:
	var previous := context_path()
	var paths_changed := _level_paths != paths
	var changed_inside := context != "" and paths_changed
	_level_paths = paths
	_paths_by_context.clear()
	_assembly_members.clear()
	_assembly_parents.clear()
	_mirror_assemblies.clear()
	for bid in paths:
		var path: Array = paths[bid]
		for i in range(1, path.size()):
			var level: Dictionary = path[i]
			var key := _level_key(level)
			if not _paths_by_context.has(key): _paths_by_context[key] = path.slice(0, i + 1)
			if level.kind != "assembly" or not body_assembly.has(bid): continue
			if not _assembly_members.has(level.id): _assembly_members[level.id] = []
			_assembly_members[level.id].append(bid)
			if level.get("mirror", false): _mirror_assemblies[level.id] = true
			if path[i - 1].kind == "assembly": _assembly_parents[level.id] = path[i - 1].id
	var next := context
	if next.begins_with("drawing:") and not _paths_by_context.has(next):      # the line entered by went; the rest of its drawing stays open
		for id in _drawing:
			if _paths_by_context.has("drawing:" + id) and drawing_owner.call(id) != null: next = "drawing:" + id; break
	if not next.is_empty() and not _paths_by_context.has(next):
		next = ""
		for i in range(previous.size() - 2, 0, -1):
			var ancestor := _level_key(previous[i])
			if not _paths_by_context.has(ancestor): continue
			next = ancestor
			break
	var selection_cleared := context != next
	if selection_cleared:
		context = next
		set_selection([])
	if changed_inside or previous != context_path(): context_changed.emit()
	if paths_changed and not selection_cleared and not selection.is_empty(): selection_changed.emit()


func reset_levels() -> void:
	shown_boards = []
	if not edges.is_empty() or not faces.is_empty(): set_parts([], [])
	_level_paths.clear()
	_paths_by_context.clear()
	_assembly_members.clear()
	_assembly_parents.clear()
	_mirror_assemblies.clear()
	context = ""
	_context_parent = ""
	context_changed.emit()


func context_path() -> Array:
	return _paths_by_context.get(context, [MODEL_LEVEL])


func go_to_level(index: int) -> void:
	var path := context_path()
	if index < 0 or index >= path.size(): return
	var next := _level_key(path[index])
	if next == context: return
	context = next
	set_selection([])
	context_changed.emit()


# ---------------- queries ----------------

func unit_of(bid: String, for_move := false) -> Dictionary:
	"""What a tool acts on when you point at this board from where you are."""
	if bid == "": return {}
	var path: Array = _level_paths.get(bid, [])
	var depth := context_path().size()
	var group := {}
	if body_assembly.has(bid) and path.size() > depth and path[depth].kind == "assembly": group = _assembly_unit(path[depth].id)
	if context == "":
		var assembly_row := _assembly_row(bid)
		if not assembly_row.is_empty() and not _holds(group, assembly_row): return _with_mirror_component(assembly_row, bid)
	if for_move and context.begins_with("row:") and body_row.get(bid, "") == bid:
		var whole_row := _assembly_row(bid)
		if not whole_row.is_empty(): return _with_mirror_component(whole_row, bid)
		return {"id": bid, "kind": "row", "bodies": body_row.keys().filter(func(b): return body_row[b] == bid)}
	if not group.is_empty(): return _with_mirror_component(group, bid)
	if context == "" or (context.begins_with("row:") and path.is_empty()):     # its path says a row in a group is entered
		var a: String = body_assembly.get(bid, "")
		if a != "":
			return _with_mirror_component(_assembly_unit(a), bid)
		var r: String = body_row.get(bid, "")
		if r != "" and context == "":
			return {"id": r, "kind": "row", "bodies": body_row.keys().filter(func(b): return body_row[b] == r)}
	if context == "":
		var family: String = body_family.get(bid, "")
		if family != "":
			var loose := body_family.keys().filter(func(b):
				return body_family[b] == family and body_row[b] == "" and body_assembly[b] == "")
			if loose.size() > 1:
				return {"id": loose[0], "kind": "component", "bodies": loose}
	return {"id": bid, "kind": "board", "bodies": [bid]}


static func _holds(group: Dictionary, unit: Dictionary) -> bool:
	return not group.is_empty() and unit.bodies.all(func(b): return group.bodies.has(b))


func whole_of(bid: String) -> Dictionary:
	"""What has to go with this board when many are taken at once, by a box or Group: its group or row, as a click takes.
	A loose copy's twins stand anywhere, so it goes alone."""
	var unit := unit_of(bid)
	return {"id": bid, "kind": "board", "bodies": [bid]} if unit.get("kind", "") == "component" else unit


func groups_of(bid: String) -> Array:
	"""Every group this board is in, the outermost first."""
	var path: Array = _level_paths.get(bid, [])
	if not path.is_empty(): return path.filter(func(level): return level.kind == "assembly").map(func(level): return level.id)
	return [body_assembly[bid]] if body_assembly.get(bid, "") != "" else []


func whole_groups(boards: Array) -> Array:
	"""Copy whole groups below the current level, keeping their nesting (I47)."""
	var out := []
	var inside := context_assembly()
	# Copy can start before FreeCAD has returned the new group's level paths.
	if doc != null and not doc.ops.is_empty():
		var last: Dictionary = doc.ops.back()
		if last.type == "make_assembly" and not doc.confirmed_ids.has(last.id) and last.get("assembly", "") == inside \
				and last.targets.all(func(b): return boards.has(b)):
			out.append(last.new_id)
	for b in boards:
		var groups := groups_of(b)
		if inside != "":
			if not groups.has(inside): continue
			groups = groups.slice(groups.find(inside) + 1)
		for aid in groups:
			if not out.has(aid) and members_of(aid).all(func(member): return boards.has(member)): out.append(aid)
	return out


func inspection_unit() -> Dictionary:
	"""One selected piece or one whole compound. A mixed selection has no common properties."""
	if selection.is_empty(): return {}
	var bid: String = selection[0]
	var unit := unit_of(bid)
	var members: Array = unit.bodies
	if unit.kind in ["assembly", "row", "component"]:
		var picked := members.filter(func(b): return not is_hidden(b) or selection.has(b))
		if picked.size() == selection.size() and picked.all(func(b): return selection.has(b)):
			return unit
	if selection.size() != 1: return {}
	var siblings := siblings_of(bid)
	if context == "" and unit.kind in ["board", "component"] and not siblings.is_empty():
		return {"id": bid, "kind": "component", "bodies": [bid] + siblings}
	return {"id": bid, "kind": "board", "bodies": [bid]}


func _assembly_row(bid: String) -> Dictionary:
	"""Join the parallel board rows through their assemblies, using existing worker metadata."""
	var members := [bid]
	var rows := []
	var assemblies := []
	var cursor := 0
	while cursor < members.size():
		var b: String = members[cursor]
		cursor += 1
		var row: String = body_row.get(b, "")
		var assembly: String = body_assembly.get(b, "")
		if row != "" and not rows.has(row): rows.append(row)
		if assembly != "" and not assemblies.has(assembly): assemblies.append(assembly)
		for other in body_row:
			if members.has(other): continue
			if (row != "" and body_row[other] == row) or (assembly != "" and body_assembly.get(other, "") == assembly):
				members.append(other)
	if rows.is_empty() or assemblies.size() < 2: return {}
	rows.sort()
	return {"id": rows[0], "kind": "row", "source": rows[0], "bodies": members}


func in_context(bid: String) -> bool:
	if context == "" or bid == "": return true
	if context.begins_with("drawing:"): return _drawing.has(bid)
	if context.begins_with("component:") and _is_component_piece(bid, context.substr(10)): return true
	if _paths_by_context.has(context):
		var path: Array = _level_paths.get(bid, [])
		if not path.is_empty(): return path.any(func(level): return _level_key(level) == context)
	var on = drawing_owner.call(bid)
	if on != null: return on != "" and in_context(on)
	if context.begins_with("assembly:"): return body_assembly.get(bid, "") == context.substr(9)
	if context.begins_with("component:"): return bid == context.substr(10)
	var row := _assembly_row(bid)
	return row.get("source", body_row.get(bid, "")) == context.substr(4)


func _is_component_piece(bid: String, entered: String) -> bool:
	if bid == entered: return true
	var aid: String = body_assembly.get(entered, "")
	if aid != "" and assembly_kind.get(aid, "") == "component" and body_assembly.get(bid, "") == aid:
		return true
	var cur := bid
	var seen := {}
	while cur != "" and not seen.has(cur):
		seen[cur] = true
		var sup := _support_of(cur)
		if sup == entered: return true
		cur = sup
	return false


func _support_of(bid: String) -> String:
	for b in shown_boards:
		if b.get("id", "") == bid: return String(b.get("support", ""))
	if doc != null:
		for i in range(doc.ops.size() - 1, -1, -1):
			var op: Dictionary = doc.ops[i]
			if doc.confirmed_ids.has(op.id): break
			if op.type == "new_board" and op.get("body", "") == bid and op.has("support"):
				return String(op.support)
	return ""


static func sits_on(board: Dictionary) -> String:
	"""The board under a ball that sits on it (H861, worker/sitting.py), or ""."""
	for tie in board.get("ties", []):
		if tie.get("how", "") == "sits": return String(tie.get("target_board", ""))
	return ""


func attached_descendants(sources: Array) -> Array:
	var children := {}
	for board in shown_boards:
		for under in [String(board.get("support", "")), sits_on(board)]:
			if under == "": continue
			if not children.has(under): children[under] = []
			children[under].append(board.id)
	# A newly pulled piece can still be waiting for its first worker answer.
	if doc != null:
		for i in range(doc.ops.size() - 1, -1, -1):
			var op: Dictionary = doc.ops[i]
			if doc.confirmed_ids.has(op.id): break
			if op.has("support") and (op.type == "new_board"
					or (op.type == "revolve" and op.get("ties", {}).get("drawn_on_face", true))):
				# A Draft array station owns the placement of pieces added inside its component.
				var assembly: String = op.get("assembly", "")
				if assembly_kind.get(assembly) == "component" and members_of(assembly).any(
						func(id): return body_row.get(id, "") != ""): continue
				if not children.has(op.support): children[op.support] = []
				children[op.support].append(op.body)
	var moving := sources.duplicate()
	var cursor := 0
	while cursor < moving.size():
		for child in children.get(moving[cursor], []):
			if not moving.has(child): moving.append(child)
		cursor += 1
	return moving.slice(sources.size())


func copies_in_row(picked: Array) -> Array:
	"""The picked boards of a row and the same boards of its every other copy: [{id, from}], `from` carrying the first
	picked board's copy onto that one. Empty when a picked board isn't in a row."""
	if picked.is_empty() or not picked.all(func(b): return body_station.has(b) and body_row.get(b, "") != ""): return []
	var home: Transform3D = body_station[picked[0]].at.affine_inverse()
	var out := []
	var seen := {}
	for p in picked:
		for b in [p] + body_station.keys():
			if seen.has(b) or body_row.get(b, "") != body_row[p] or body_station[b].part != body_station[p].part: continue
			seen[b] = true
			out.append({"id": b, "from": body_station[b].at * home})
	return out


func mirror_links(sources: Array) -> Array:
	var out := []
	var seen := {}
	for sid in sources:
		var aid: String = body_assembly.get(sid, "")
		if aid == "" or not is_mirror_group(aid): continue
		var is_mir: bool = body_mirror_plane.has(sid)
		var fam: String = body_family.get(sid, "")
		var members: Array = members_of(aid)
		var fam_match: bool = fam != "" and members.any(func(b):
			return b != sid and body_mirror_plane.has(b) != is_mir and body_family.get(b, "") == fam)
		for peer in members:
			if peer in sources or seen.has(peer) or body_mirror_plane.has(peer) == is_mir: continue
			if fam_match and body_family.get(peer, "") != fam: continue
			var plane: Array = body_mirror_plane[sid] if is_mir else body_mirror_plane[peer]
			seen[peer] = true
			out.append({"source": sid, "board": peer, "normal": plane[1], "point": plane[0]})
	return out


func is_context_sibling(bid: String) -> bool:
	if not context.begins_with("component:") or bid == "": return false
	var entered := context.substr(10)
	var family: String = body_family.get(entered, "")
	return bid != entered and family != "" and body_family.get(bid, "") == family


func context_source() -> String:
	"""The original to mark in an entered row or linked component."""
	if context.begins_with("row:"): return context.substr(4)
	if not context.begins_with("component:"): return ""
	var entered := context.substr(10)
	var family: String = body_family.get(entered, "")
	if family == "": return ""
	var source: String = body_row.get(entered, "")
	if body_family.get(source, "") == family: return source
	var first := ""
	for b in body_family:
		if body_family[b] != family: continue
		if body_row.get(b, "") == b: return b
		if first == "": first = b       # older, loose links arrive in native object order
	return first


func context_assembly() -> String:
	return context.substr(9) if context.begins_with("assembly:") else ""


func _assembly_unit(aid: String) -> Dictionary:
	return {"id": aid, "kind": "assembly", "bodies": members_of(aid)}


func _with_mirror_component(unit: Dictionary, bid: String) -> Dictionary:
	var aid: String = body_assembly.get(bid, "")
	if assembly_kind.get(aid) == "component" and aid != context_assembly():
		unit["mirror_component"] = members_of(aid)
		unit["starts_mirror_group"] = not _assembly_parents.has(aid)
	return unit


func members_of(assembly: String) -> Array:
	if _assembly_members.has(assembly): return _assembly_members[assembly]
	return body_assembly.keys().filter(func(b): return body_assembly[b] == assembly)


func mirror_plane_of_context() -> Array:
	"""Inside a mirror group: [point, normal] of its plane; else []."""
	var a := context_assembly()
	if a == "" or not is_mirror_group(a): return []
	for b in members_of(a):
		if body_mirror_plane.has(b): return body_mirror_plane[b]
	return []


func outside_push_scope(bid: String) -> bool:
	if bid == "" or context != "": return false
	if unit_of(bid).get("kind", "") == "row": return true
	var aid: String = body_assembly.get(bid, "")
	if aid == "": return false   # I103 (3): a loose linked copy has no outside
	if is_mirror_group(aid): return true    # each side of a mirrored pair takes an edit of its own (A11b, I103)
	return body_family.get(bid, "") != "" or assembly_kind.get(aid, "") == "component"


func edit_blocked(bid: String) -> bool:
	"""I103: groups can be drawn on and cut from outside; only out-of-context boards are blocked."""
	if bid != "" and not in_context(bid):
		say.emit("Press Esc to leave this group before editing outside it")
		return true
	return false


func cut_reach(bid: String) -> Array:
	"""I103: boards a Push/Pull cut on `bid` may reach (selected boards, else the outermost group under context)."""
	if bid == "": return []
	var selected := selection.filter(func(b): return drawing_owner.call(b) == null)
	if not selected.is_empty():
		return selected
	var path: Array = _level_paths.get(bid, [])
	var depth := context_path().size()
	if body_assembly.has(bid) and path.size() > depth:
		for i in range(depth, path.size()):
			if path[i].kind == "assembly":
				return members_of(path[i].id).duplicate()
	var aid: String = body_assembly.get(bid, "")
	if aid != "":
		if context == "" or context.begins_with("row:"):
			return members_of(aid).duplicate()
		return [bid]
	return []


func siblings_of(bid: String) -> Array:
	var fam: String = body_family.get(bid, "")
	if fam == "": return []
	return body_family.keys().filter(func(b): return b != bid and body_family[b] == fam)


func hidden_boards() -> Dictionary:
	var out := {}
	for op in doc.ops:
		if op["type"] != "hide": continue
		for b in op["targets"]:
			if op.get("hidden", true): out[b] = true
			else: out.erase(b)
	return out


func refresh_hidden() -> void:
	body_hidden = hidden_boards()
	body_deleted = {}
	for op in doc.ops:
		if op["type"] == "delete":
			for b in op["targets"]: body_deleted[b] = true


func is_hidden(bid: String) -> bool:
	"""Hidden and out of sight: not picked, not snapped to."""
	if body_deleted.has(bid) or (body_hidden.has(bid) and not show_hidden): return true
	var owner = drawing_owner.call(bid)
	return owner != null and owner != "" and (body_deleted.has(owner) or (body_hidden.has(owner) and not show_hidden))


func can_pick(id: String) -> bool:
	"""A board or drawing you can pick from where you are: at this level, and in sight."""
	return in_context(id) and not is_hidden(id)


# ---------------- selection and context ----------------

func set_selection(ids: Array, from_box := false) -> void:
	selection = ids
	edges = []
	faces = []
	selection_from_box = from_box
	selection_changed.emit()


func select_all() -> void:
	"""Edit > Select All: every board and drawing you can pick at the level you're in."""
	set_selection(everything.call().filter(can_pick))
	if selection.is_empty(): say.emit("There is nothing to select here")


func set_parts(edge_refs: Array, face_refs: Array) -> void:
	selection = []
	selection_from_box = false
	edges = edge_refs
	faces = face_refs
	selection_changed.emit()


func entered_board() -> String:
	"""A board's component level, including a linked instance isolated from its row."""
	if not context.begins_with("component:"): return ""
	return context.substr(10)


func in_drawing() -> bool:
	"""Inside a drawing: its lines, arcs and sides are picked one at a time (H884)."""
	return context.begins_with("drawing:")


func note_drawn(op: Dictionary) -> void:
	"""What is drawn inside a drawing is part of it."""
	if in_drawing() and op.type in ["rect", "circle", "polygon", "line", "arc", "curve"]: _drawing.append(op.id)


func enter_context_of(bid: String) -> void:
	if bid == "" or not in_context(bid): return
	var path: Array = _level_paths.get(bid, [])
	if not path.is_empty():
		var index := context_path().size()
		if index >= path.size(): return
		# A direct double-click on a linked copy isolates it (I69). Its row still appears in the trail.
		if path.size() == index + 2 and path[index].kind == "row" and path[index + 1].kind == "component" \
				and path[index].id != bid and body_family.get(bid, "") != "":
			index += 1
		context = _level_key(path[index])
		_drawing = drawing_with.call(bid) if context.begins_with("drawing:") else []
		set_selection([])
		context_changed.emit()
		return
	if context.begins_with("component:"): return
	if context.begins_with("assembly:"):
		if body_family.get(bid, "") == "" or body_assembly.get(bid, "") != context.substr(9): return
		_context_parent = context
		context = "component:" + bid
		set_selection([])
		context_changed.emit()
		return
	var row := _assembly_row(bid)
	if context == "" and not row.is_empty(): context = "row:" + row["source"]
	elif body_assembly.get(bid, "") != "": context = "assembly:" + body_assembly[bid]
	elif context == "" and body_row.get(bid, "") == bid: context = "row:" + bid
	elif body_family.get(bid, "") != "": context = "component:" + bid
	elif context == "" and body_row.get(bid, "") != "": context = "row:" + body_row[bid]
	else: return
	_context_parent = ""
	set_selection([])
	context_changed.emit()


func entered_depth() -> int:
	"""How many levels are entered (0 at Model). Without level paths (stand-ins) an entered context counts as one."""
	if context == "": return 0
	return maxi(context_path().size() - 1, 1)


func level_bodies(index: int) -> Array:
	"""The boards inside entered level `index` (1 = the outermost, entered_depth() = the current one): what a click
	outside it is measured against (T433). Without level paths, the current context's boards."""
	var path := context_path()
	if index < 1 or index >= path.size():
		if index != entered_depth(): return []
		return shown_boards.map(func(b): return String(b["id"])).filter(func(b): return in_context(b))
	var key := _level_key(path[index])
	if key.begins_with("drawing:"): return _drawing.duplicate()
	return _level_paths.keys().filter(func(b):
		var p: Array = _level_paths[b]
		return p.size() > index and _level_key(p[index]) == key)


func leave_levels(count: int) -> void:
	"""Leave `count` levels at once (a click outside them all, T433); Esc leaves one."""
	if count <= 0 or context == "": return
	if _paths_by_context.has(context):
		go_to_level(maxi(context_path().size() - 1 - count, 0))
		return
	for i in count:
		if context == "": return
		leave_context()


func leave_context() -> void:
	if _paths_by_context.has(context):
		go_to_level(context_path().size() - 2)
		return
	var parent := ""
	if context.begins_with("component:"):
		parent = _context_parent
		_context_parent = ""
	elif context.begins_with("assembly:"):
		var members := members_of(context.substr(9))
		if not members.is_empty():
			var row := _assembly_row(members[0])
			if not row.is_empty(): parent = "row:" + row["source"]
	context = parent
	if not edges.is_empty() or not faces.is_empty(): set_parts([], [])
	context_changed.emit()


# ---------------- actions (each one op) ----------------

func _hide_op(targets: Array, hidden: bool) -> void:
	doc.add_action("hide", {"targets": targets, "hidden": hidden})
	set_selection(selection.filter(func(b): return not hidden or not targets.has(b)))
	hidden_changed.emit(true)
	doc.flush_sync()


static func _boards_word(n: int) -> String:
	return "%d board%s" % [n, "" if n == 1 else "s"]


func hide_selected() -> void:
	"""Edit > Hide (H): the selection, else the board (or assembly) under the cursor."""
	var ids: Array = selection
	if ids.is_empty() and hover_body != "": ids = unit_of(hover_body).get("bodies", [])
	ids = ids.filter(func(b): return not body_hidden.has(b) and drawing_owner.call(b) == null)
	if ids.is_empty():
		say.emit("Select the boards to hide first (Select tool)"); return
	_hide_op(ids, true)
	say.emit("Hid %s. %s unhides all" % [_boards_word(ids.size()), LeftHand.key_of(Commands.find("unhide_all"))])


func unhide(which: String) -> void:
	"""Edit > Unhide selected / last / all."""
	var ids: Array = []
	match which:
		"selected":
			ids = selection.filter(func(b): return body_hidden.has(b))
			if ids.is_empty():
				say.emit("Select hidden boards first (View > Hidden geometry shows them)"); return
		"last":
			for i in range(doc.ops.size() - 1, -1, -1):
				var op: Dictionary = doc.ops[i]
				if op["type"] == "hide" and op.get("hidden", true):
					ids = op["targets"].filter(func(b): return body_hidden.has(b))
					if not ids.is_empty(): break
		"all":
			ids = body_hidden.keys().filter(func(b): return has_board.call(b))
	if ids.is_empty():
		say.emit("Nothing is hidden"); return
	_hide_op(ids, false)
	say.emit("Unhid %s" % _boards_word(ids.size()))


func toggle_hidden_geometry() -> void:
	show_hidden = not show_hidden
	if not show_hidden: set_selection(selection.filter(func(b): return not body_hidden.has(b)))
	hidden_changed.emit(false)


func group_block_reason() -> String:
	if selection.is_empty():
		return "Select boards to group first"
	var ids := boards_to_group()
	if ids.is_empty():
		return "Select boards (not drawings) to group"
	var inside := context_assembly()
	if inside != "":
		if ids.any(func(b): return not in_context(b)): return "Select boards inside the open group"
		if is_mirror_group(inside): return "A mirror group stays together"
		if context_path().any(func(level): return level.kind == "row") or _has_linked_group(inside):
			return "Can't group here because the other linked groups wouldn't change"
	elif context != "" and ids.any(func(b): return body_assembly.get(b, "") != ""):
		return "Open the group to group boards inside it"
	var unit := whole_of(ids[0])
	if unit.kind == "assembly" and ids.all(func(b): return unit.bodies.has(b)):
		return "Selected boards are already in a group"
	return ""


func _has_linked_group(inside: String) -> bool:
	var members := members_of(inside)
	var families := {}
	for b in members:
		var family: String = body_family.get(b, "")
		if family != "": families[family] = true
	for other in body_family:
		if families.has(body_family[other]) and body_assembly[other] != "" and not members.has(other): return true
	return false


func boards_to_group() -> Array:
	"""The boards Group takes: all that are selected, a mirrored pair, a row or a group whole, its hidden boards too (H878)."""
	var out := []
	for id in selection:
		if out.has(id) or drawing_owner.call(id) != null: continue
		var boards: Array = whole_of(id).bodies
		# Group takes a row whole even where a click can pick just one shelf.
		var path: Array = _level_paths.get(id, [])
		var depth := context_path().size()
		if context_assembly() != "" and path.size() > depth and path[depth].kind == "row":
			boards = members_of(context_assembly()).filter(func(b):
				var levels: Array = _level_paths.get(b, [])
				return levels.size() > depth and levels[depth] == path[depth])
		for b in boards:
			if not out.has(b) and not body_deleted.has(b): out.append(b)
	return out


func make_assembly() -> void:
	var reason := group_block_reason()
	if reason != "":
		say.emit(reason); return
	var ids := boards_to_group()
	var aid: String = doc.next_id("a")
	var op := {"targets": ids, "new_id": aid, "name": "Group %d" % doc.counters["a"]}
	if context_assembly() != "": op["assembly"] = context_assembly()
	if selection_from_box: op["box"] = true
	doc.add_action("make_assembly", op)
	set_selection(ids.duplicate())
	doc.flush_sync()
	say.emit("Group of %d board%s: double-click it to edit inside" % [ids.size(), "" if ids.size() == 1 else "s"])


func ungroup_targets() -> Array:
	"""Edit > Ungroup's boards (T238): inside an entered group the selected members, else every member of each
	selected group. Empty when nothing selected is in a group."""
	var inside := context_assembly()
	var ids := []
	for b in selection:
		var unit := unit_of(b)
		var members := []
		if unit.kind == "assembly":
			members = unit.bodies
		elif inside != "" and body_assembly.get(b, "") == inside:
			members = [b]
		elif inside == "" and body_assembly.get(b, "") != "":
			members = members_of(body_assembly[b])  # an assembly row
		for member in members:
			if not ids.has(member): ids.append(member)
	return ids


func is_mirror_group(assembly: String) -> bool:
	"""A mirror group contains mirror copies directly or in nested face-pull components."""
	if assembly_kind.has(assembly): return assembly_kind[assembly] == "mirror"
	if _assembly_members.has(assembly): return _mirror_assemblies.has(assembly)
	if _assembly_parents.values().has(assembly): return true
	return members_of(assembly).any(func(b): return body_mirror_plane.has(b))


func ungroup_block_reason() -> String:
	var ids := ungroup_targets()
	if ids.is_empty(): return "Select a group first (or boards inside one)"
	for b in ids:
		var unit := unit_of(b)
		if is_mirror_group(unit.id if unit.kind == "assembly" else body_assembly[b]):
			return "A mirror group stays together: delete the mirror instead"
	return ""


func can_ungroup() -> bool:
	return ungroup_block_reason() == ""


func ungroup() -> void:
	"""Edit > Ungroup (⇧⌘G): the boards leave their group where they are; one left alone leaves too. A group taken whole
	comes apart one level: a pair, a row or a group in it stays one (H878)."""
	var reason := ungroup_block_reason()
	if reason != "":
		say.emit(reason); return
	var ids := ungroup_targets()
	var apart := []
	for b in ids:
		var unit := unit_of(b)
		if unit.kind == "assembly" and not apart.has(unit.id): apart.append(unit.id)
	var inside := context_assembly()
	var exits := inside != "" and ids.all(func(b): return body_assembly[b] == inside) and members_of(inside).size() - ids.size() <= 1
	var whole := inside == "" or exits
	doc.add_action("ungroup", {"targets": ids, "apart": apart} if not apart.is_empty() else {"targets": ids})
	if exits: leave_context()
	set_selection(ids.duplicate())
	doc.flush_sync()
	say.emit("%d board%s left the group" % [ids.size(), "" if ids.size() == 1 else "s"] if not whole
			else "Ungrouped: %s" % _boards_word(ids.size()))


func _boards_for_unique() -> Array:
	"""The boards Make unique is about: the selected ones, else the one pointed at, as Hide's (G05)."""
	if right_clicked != "": return [right_clicked]
	var boards := selection.filter(func(b): return drawing_owner.call(b) == null)
	return [hover_body] if boards.is_empty() and hover_body != "" else boards


func _linked(boards: Array) -> Array:
	return boards.filter(func(b): return body_family.get(b, "") != "")


func make_unique_block_reason() -> String:
	var boards := _boards_for_unique()
	if boards.is_empty(): return "Select or point at a linked board first"
	if not _linked(boards).is_empty(): return ""
	return "%s has no copies" % doc.board_name(boards[0]) if boards.size() == 1 else "None of these boards has copies"


func _detach_block_reason() -> String:
	if hover_body == "": return "Point at a board first"
	return "%s isn't a copy in an array" % doc.board_name(hover_body) if body_array.get(hover_body, "") == "" else ""


func linked_op(kind: String) -> void:
	"""Edit > Make unique (U), on every linked board of the selection in one step (H878), or on the board under the cursor;
	Edit > Detach from array, on the board under the cursor."""
	var unique := kind == "make_unique"
	var reason := make_unique_block_reason() if unique else _detach_block_reason()
	if reason != "":
		say.emit(reason); return
	var boards := _linked(_boards_for_unique()) if unique else [hover_body]
	doc.add_action(kind, {"targets": boards})
	links_changed.emit()
	doc.flush_sync()
	if boards.size() > 1: say.emit("%d boards are their own now" % boards.size())
	else: say.emit(("%s is its own board now" if unique else "%s no longer follows its array") % doc.board_name(boards[0]))


func _delete_sides() -> void:
	"""Delete with sides of rectangles or polygons picked inside a drawing (H884): each one's other sides stay, as lines."""
	var gone := {}
	for edge in edges:
		if not gone.has(edge.body): gone[edge.body] = []
		gone[edge.body].append(edge)
	var n := edges.size()
	doc.begin_undo_group()
	for id in gone:
		for side in sides_without.call(id, gone[id]):
			doc.add_action("line", side.op, side.prediction)
	doc.add_action("delete", {"targets": gone.keys()})
	doc.end_undo_group()
	set_selection([])
	refresh_hidden()
	hidden_changed.emit(true)
	doc.flush_sync()
	say.emit(Computer.words("Deleted %d side%s (Delete key). {cmd}Z brings %s back") % [n, "" if n == 1 else "s", "it" if n == 1 else "them"])


func delete_selected() -> void:
	if in_drawing() and not edges.is_empty():
		_delete_sides()
		return
	var ids := selection.filter(func(b): return (has_board.call(b) or drawing_owner.call(b) != null) and in_context(b))
	if ids.is_empty(): return
	doc.add_action("delete", {"targets": ids})
	set_selection([])
	refresh_hidden()
	hidden_changed.emit(true)
	doc.flush_sync()
	# Said, as Hide is: Delete / Backspace acts at once, so the status names what went and how to get it back (T433)
	var n := ids.size()
	say.emit(Computer.words("Deleted %d %s (Delete key). {cmd}Z brings %s back") % [n, "piece" if n == 1 else "pieces", "it" if n == 1 else "them"])

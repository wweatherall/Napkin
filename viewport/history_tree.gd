extends RefCounted
## In-memory action tree (U01). The root represents Document's whole undo floor.
## New ops use their op ID as the node ID. Older journals can contain repeated op IDs, so their
## nodes receive distinct keys while their worker payloads retain the original IDs.

const ROOT := ""
var current := ROOT
var epoch := 0
var nodes := {ROOT: {"children": [], "preferred": ROOT}}
var _refusals := {}
var _sent_path := {}
var _revisions := {}
var _saved_rev := -1
var _saved := []


func reset(ops: Array, floor: int) -> void:
	epoch += 1
	_sent_path.clear()
	_refusals.clear()
	_revisions.clear()
	_saved_rev = -1
	_saved.clear()
	current = ROOT
	nodes = {ROOT: {"children": [], "preferred": ROOT}}
	for i in range(floor, ops.size()):
		append(ops[i])


func append(op: Dictionary) -> void:
	var id: String = op.id
	var suffix := 2
	while nodes.has(id):
		id = "%s@%d" % [op.id, suffix]
		suffix += 1
	nodes[id] = {"op": op.duplicate(true), "parent": current, "children": [], "preferred": ROOT}
	nodes[current].children.append(id)
	current = id


func amend(id: String, op: Dictionary) -> void:
	nodes[id].op = op.duplicate(true)


func path_to(id: String) -> Array:
	var path := []
	while id != ROOT:
		path.append(id)
		id = nodes[id].parent
	path.reverse()
	return path


func select(id: String) -> void:
	# Remember the way back when leaving a path, then the way chosen into the destination.
	var before := path_to(current)
	var after := path_to(id)
	_remember(before)
	_remember(after)
	current = id


func _remember(path: Array) -> void:
	var parent := ROOT
	for id in path:
		nodes[parent].preferred = id
		parent = id


func redo_child(id: String) -> String:
	var node: Dictionary = nodes[id]
	var kids: Array = node.children.filter(func(child): return not nodes[child].get("failed", false))
	if kids.has(node.preferred): return node.preferred
	return kids[0] if kids.size() == 1 else ROOT


func rail_path() -> Array:
	var path := [ROOT] + path_to(current)
	var child := redo_child(current)
	while child != ROOT:
		path.append(child)
		child = redo_child(child)
	return path


func restorable(id: String) -> bool:
	if not nodes.has(id): return false
	return path_to(id).all(func(step): return not nodes[step].get("failed", false))


func erase(id: String, next_on_path := ROOT) -> void:
	# The active suffix can survive cleanup (e.g. independent work after a rejection).
	# A fork below the removed action loses its basis; forks higher up keep theirs.
	var node: Dictionary = nodes[id]
	var parent: String = node.parent
	var siblings: Array = nodes[parent].children
	var index := siblings.find(id)
	siblings.remove_at(index)
	_remember_refusal(id, node, parent)
	if next_on_path != ROOT:
		siblings.insert(index, next_on_path)
		nodes[next_on_path].parent = parent
	if nodes[parent].preferred == id:
		nodes[parent].preferred = next_on_path
	if current == id: current = parent
	var discarded: Array = node.children.filter(func(child): return child != next_on_path)
	while not discarded.is_empty():
		var child: String = discarded.pop_back()
		discarded.append_array(nodes[child].children)
		_remember_refusal(child, nodes[child], parent)
		nodes.erase(child)
	nodes.erase(id)


func _remember_refusal(id: String, node: Dictionary, parent: String) -> void:
	if node.get("failed", false):
		_refusals[id] = {"op": node.op, "failed": true, "reason": node.get("reason", ""), "parent": parent,
			"labelled_object": node.get("labelled_object", ""), "object_label": node.get("object_label", "")}


func display_step(id: String) -> Dictionary:
	return nodes.get(id, _refusals.get(id, {}))


func redo_choices(id: String) -> Array:
	# Put the way last visited first. A caller still has to choose at a fork.
	var node: Dictionary = nodes[id]
	var choices: Array = node.children.filter(func(child): return not nodes[child].get("failed", false))
	if choices.has(node.preferred):
		choices.erase(node.preferred)
		choices.push_front(node.preferred)
	return choices


func browse_rows(expanded: Dictionary) -> Array:
	var on_path := {ROOT: true}
	for id in path_to(current): on_path[id] = true
	var counts := {}
	var scan := [ROOT]
	var next := 0
	while next < scan.size():
		scan.append_array(nodes[scan[next]].children)
		next += 1
	scan.reverse()
	for id in scan:
		var count := 1
		for child in nodes[id].children: count += int(counts[child])
		counts[id] = count
	var refusals_by_parent := {}
	for id in _refusals:
		var parent: String = _refusals[id].parent
		while _refusals.has(parent): parent = _refusals[parent].parent
		if not nodes.has(parent): parent = ROOT
		if not refusals_by_parent.has(parent): refusals_by_parent[parent] = []
		refusals_by_parent[parent].append(id)
	var rows := []
	var stack := [{"id": ROOT, "depth": 0, "branch": false}]
	while not stack.is_empty():
		var row: Dictionary = stack.pop_back()
		var id: String = row.id
		if row.get("diagnostic", false):
			rows.append(row)
			continue
		if row.branch:
			rows.append({"id": id, "depth": row.depth, "branch": true, "count": counts[id]})
			if not expanded.has(id): continue
		rows.append({"id": id, "depth": row.depth, "branch": false, "active": on_path.has(id)})
		var children: Array = nodes[id].children
		var continuation: Variant = null
		for child in children:
			if on_path.has(child): continuation = child
		if continuation == null and children.size() == 1 and not nodes[children[0]].get("failed", false):
			continuation = children[0]
		for i in range(children.size() - 1, -1, -1):
			if children[i] != continuation:
				stack.append({"id": children[i], "depth": row.depth + 1, "branch": true})
		var refused: Array = refusals_by_parent.get(id, [])
		for i in range(refused.size() - 1, -1, -1):
			stack.append({"id": refused[i], "depth": row.depth + 1, "branch": false, "diagnostic": true})
		if continuation != null:
			stack.append({"id": continuation, "depth": row.depth, "branch": false})
	return rows


func note_sent(seq: int, floor: int) -> void:
	var path := path_to(current)
	_sent_path = {"seq": seq, "floor": floor, "path": path.map(_version)}


func note_reply(seq: int, result: Dictionary) -> void:
	if _sent_path.get("seq", -1) != seq or not result.has("rev"): return
	var revision := int(result.rev)
	if revision < _saved_rev: return
	var accepted := _version(ROOT)
	var path: Array = _sent_path.path
	var statuses: Array = result.get("ops", [])
	for i in mini(path.size(), maxi(0, statuses.size() - _sent_path.floor)):
		var status: Dictionary = statuses[_sent_path.floor + i]
		if status.status != "ok" or status.id != path[i][1].id: continue
		accepted = path[i]
		var node: Dictionary = nodes.get(accepted[0], {})
		if is_same(node.get("op"), accepted[1]) and status.get("changed") is Array:
			node["changed_boards"] = status.changed
	_revisions[revision] = accepted
	if revision == _saved_rev:
		_saved = accepted
		_revisions.erase(revision)


func note_saved(revision: int) -> void:
	if revision < _saved_rev: return
	if _revisions.has(revision):
		_saved = _revisions[revision]
	# A save can contain only changed settings, or be acknowledged before its sync reply.
	_saved_rev = revision
	for rev in _revisions.keys():
		if rev <= revision: _revisions.erase(rev)


func note_saved_baseline(revision: int, id: String) -> void:
	_saved_rev = revision
	_saved = _version(id)


func saved_node() -> Variant:
	if _saved.is_empty(): return null
	var id: String = _saved[0]
	return id if nodes.has(id) and is_same(nodes[id].get("op"), _saved[1]) else null


func _version(id: String) -> Array:
	return [id, nodes[id].get("op")]

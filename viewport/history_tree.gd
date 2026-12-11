extends RefCounted
## In-memory action tree (U01). The root represents Document's whole undo floor.
## New ops use their op ID as the node ID. Older journals can contain repeated op IDs, so their
## nodes receive distinct keys while their worker payloads retain the original IDs.

const ROOT := ""
var current := ROOT
var nodes := {ROOT: {"children": [], "preferred": ROOT}}


func reset(ops: Array, floor: int) -> void:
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
		nodes.erase(child)
	nodes.erase(id)

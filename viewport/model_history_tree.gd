extends RefCounted
## Model history's action tree (U01, H438). The root is the wall where undo stops (Document's undo_floor; 0 when none).
## New ops use their op ID as the node ID. Older journals can contain repeated op IDs, so their
## nodes receive distinct keys while their worker payloads retain the original IDs.
## The worker records the tree and saves it with the model (H431, worker/journal_file.py `record_sync`): this one
## mirrors it. It predicts locally between replies by the same rules (undo keeps another path and remembers the way back,
## a new edit after undo forks, a typed correction replaces its node's op), `erased` collects what it took out for
## another reason so the next sync can tell the worker, and `reset(ops, floor, saved)` takes the worker's tree as is
## on open and reload. Paths from before FreeCAD's save come back `archived`: shown, never restorable.
## `export()` gives the tree in the journal's form, for the test that compares the two sides (P21).

const ROOT := ""
var current := ROOT
var epoch := 0
var nodes := {ROOT: {"children": [], "preferred": ROOT}}
var _refusals := {}
var _sent_path := {}
var _revisions := {}
var _saved_rev := -1
var _saved := []
var erased: Array = []      # node IDs taken out since the last sync (rejection, merged clicks, tidy-up): sent as `removed`
var labels := {}            # node -> {board ID: label} the worker recorded when the step was made


func reset(ops: Array, floor: int, saved: Dictionary = {}) -> void:
	epoch += 1
	_sent_path.clear()
	_refusals.clear()
	_revisions.clear()
	_saved_rev = -1
	_saved.clear()
	current = ROOT
	nodes = {ROOT: {"children": [], "preferred": ROOT}}
	erased.clear()
	labels = saved.get("labels", {}).duplicate(true)
	var keys: Array = saved.get("path", [])
	for i in range(floor, ops.size()):
		var key = keys[i - floor] if i - floor < keys.size() else ""
		append(ops[i], key if key is String else "")
	if saved.is_empty(): return
	var path_end := current
	for node in saved.get("branches", []):
		_attach(node, ROOT, "")
	var archived: Array = saved.get("archived", [])
	for e in archived.size():
		# Their keys get the epoch's prefix: an archived op ID can come back on the live tree.
		var prefix := "~%d/" % (e + 1)
		for node in archived[e].get("nodes", []):
			var added := _attach(node, ROOT, prefix)
			if added != "":
				nodes[added]["archived"] = true
				nodes[added]["archived_rev"] = archived[e].get("rev")
		for id in archived[e].get("groups", {}):
			if nodes.has(prefix + id): nodes[prefix + id]["group"] = prefix + archived[e].groups[id]
		var names: Dictionary = archived[e].get("labels", {})
		for id in names: labels[prefix + id] = names[id]
	var order: Dictionary = saved.get("order", {})
	for parent in order:
		if not nodes.has(parent): continue
		var kids: Array = nodes[parent].children
		var sorted: Array = order[parent].filter(func(k): return kids.has(k))
		for k in kids:
			if not sorted.has(k): sorted.append(k)
		nodes[parent].children = sorted
	var preferred: Dictionary = saved.get("preferred", {})
	for parent in preferred:
		if nodes.has(parent) and nodes[parent].children.has(preferred[parent]):
			nodes[parent].preferred = preferred[parent]
	for id in saved.get("from", {}):
		if nodes.has(id) and nodes.has(saved["from"][id]):
			nodes[id]["from"] = saved["from"][id]
	for id in saved.get("groups", {}):
		if nodes.has(id): nodes[id]["group"] = saved.groups[id]
	current = path_end


func _attach(saved: Dictionary, fallback: String, prefix: String) -> String:
	"""One saved node off the current path; a parent that isn't there takes `fallback` (never dropped, G09)."""
	if not (saved.get("op") is Dictionary and saved.get("id") is String): return ""
	var id: String = prefix + saved.id
	if nodes.has(id): return ""
	var parent := ROOT
	if saved.get("parent") is String and saved.parent != "":
		parent = prefix + saved.parent
	if not nodes.has(parent): parent = fallback
	nodes[id] = {"op": saved.op.duplicate(true), "parent": parent, "children": [], "preferred": ROOT}
	if saved.op.get("history_apply") is Dictionary and saved.op.history_apply.get("from") is String:
		nodes[id]["from"] = prefix + saved.op.history_apply["from"]
	nodes[parent].children.append(id)
	return id


func export() -> Dictionary:
	"""The tree in the journal's form (journal_file.py `tree`): the current path's node IDs (its ops are the op
	list), every other live node parents first, each node's redo choice and fork order. Archived trees left out."""
	var path := path_to(current)
	var on_path := {}
	for id in path: on_path[id] = true
	var sources := {}
	var branches := []
	var preferred := {}
	var order := {}
	var scan := [ROOT]
	var next := 0
	while next < scan.size():
		var id: String = scan[next]
		next += 1
		var node: Dictionary = nodes[id]
		if node.get("archived", false): continue
		if node.has("from") and nodes.has(node["from"]): sources[id] = node["from"]
		if id != ROOT and not on_path.has(id):
			branches.append({"id": id, "parent": node.parent, "op": node.op})
		var kids: Array = node.children.filter(func(k): return not nodes[k].get("archived", false))
		if kids.size() > 1: order[id] = kids
		if node.preferred != ROOT and kids.has(node.preferred): preferred[id] = node.preferred
		scan.append_array(kids)
	return {"path": path, "branches": branches, "preferred": preferred, "order": order, "from": sources, "groups": undo_groups()}


func append(op: Dictionary, key := "") -> void:
	var id: String = key if key != "" and not nodes.has(key) else op.id
	var suffix := 2
	while nodes.has(id):
		id = "%s@%d" % [op.id, suffix]
		suffix += 1
	nodes[id] = {"op": op.duplicate(true), "parent": current, "children": [], "preferred": ROOT}
	if op.get("history_apply") is Dictionary and op.history_apply.get("from") is String:
		nodes[id]["from"] = op.history_apply["from"]
	nodes[current].children.append(id)
	current = id


func selectable(id: String) -> bool:
	var node: Dictionary = nodes.get(id, {})
	return not node.get("failed", false) and not node.get("archived", false)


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


func group_of(id: String) -> String:
	"""The undo group a node belongs to ("" when ungrouped)."""
	return str(nodes.get(id, {}).get("group", ""))


func undo_groups() -> Dictionary:
	"""Live history membership, including kept branches. The group ID can outlive a refused head."""
	var groups := {}
	for id in nodes:
		if not nodes[id].get("archived", false) and group_of(id) != "":
			groups[id] = group_of(id)
	return groups


func group_with(id: String, head: String) -> void:
	"""Join `id` into the same undo group as `head` so Undo, Redo and history rows treat them as one step."""
	if id == ROOT or head == ROOT or id == head or not nodes.has(id) or not nodes.has(head): return
	var group := group_of(head)
	if group == "": group = head
	nodes[head]["group"] = group
	nodes[id]["group"] = group


func undo_target(id: String) -> String:
	"""The node Undo lands on from `id`, skipping non-restorable nodes and earlier ops in the same group."""
	if id == ROOT or not nodes.has(id): return ROOT
	var parent: String = nodes[id].parent
	var group := group_of(id)
	while parent != ROOT and (not restorable(parent) or (group != "" and group_of(parent) == group)):
		parent = nodes[parent].parent
	return parent


func _group_end(id: String) -> String:
	var group := group_of(id)
	if group == "": return id
	var tip := id
	var next := redo_child(tip)
	while next != ROOT and restorable(next) and group_of(next) == group:
		tip = next
		next = redo_child(tip)
	return tip


func redo_target(id: String) -> String:
	"""The node Redo lands on from `id`, stepping through the whole group when the next op belongs to one."""
	var child := redo_child(id)
	if child == ROOT or not restorable(child): return ROOT
	return _group_end(child)


func redo_child(id: String) -> String:
	var node: Dictionary = nodes[id]
	var kids: Array = node.children.filter(selectable)
	if kids.has(node.preferred): return node.preferred
	return kids[0] if kids.size() == 1 else ROOT


func rail_path() -> Array:
	var path := [ROOT] + path_to(current)
	var child := redo_child(current)
	while child != ROOT:
		path.append(child)
		child = redo_child(child)
	return path


func applied_sources() -> Dictionary:
	var copies := {}
	for id in path_to(current):
		var source: String = nodes[id].get("from", ROOT)
		if source != ROOT and nodes.has(source): copies[source] = id
	return copies


func merge_streams(copies: Dictionary) -> Dictionary:
	# Only the last surviving copy from each invocation closes its stream.
	var ends := {}
	for source in copies:
		var copy: String = copies[source]
		ends[nodes[copy].op.get("history_apply", {}).get("batch", copy)] = [source, copy]
	return ends


func branch_range(id: String) -> Array:
	if not restorable(id): return []
	var active := {ROOT: true}
	for key in path_to(current): active[key] = true
	var applied := applied_sources()
	var steps := []
	while not active.has(id):
		if not applied.has(id): steps.append(id)
		id = nodes[id].parent
	steps.reverse()
	return steps


func restorable(id: String) -> bool:
	if not nodes.has(id): return false
	return path_to(id).all(selectable)


func erase(id: String, next_on_path := ROOT) -> void:
	# The active suffix can survive cleanup (e.g. independent work after a rejection).
	# A fork below the removed action loses its basis; forks higher up keep theirs.
	var node: Dictionary = nodes[id]
	erased.append(id)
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
	var choices: Array = node.children.filter(selectable)
	if choices.has(node.preferred):
		choices.erase(node.preferred)
		choices.push_front(node.preferred)
	return choices.map(_group_end)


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
		var group := group_of(id)
		var is_interior: bool = group != "" and nodes[id].children.any(func(c): return group_of(c) == group)
		var count := 0 if is_interior else 1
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
		var children: Array = nodes[id].children
		var continuation: Variant = null
		for child in children:
			if on_path.has(child): continuation = child
		if continuation == null and children.size() == 1 and selectable(children[0]):
			continuation = children[0]
		var group := group_of(id)
		var interior := group != "" and continuation != null and group_of(continuation) == group
		if not interior:
			rows.append({"id": id, "depth": row.depth, "branch": false, "active": on_path.has(id)})
		if continuation != null:
			stack.append({"id": continuation, "depth": row.depth, "branch": false})
		for i in range(children.size() - 1, -1, -1):
			if children[i] != continuation:
				stack.append({"id": children[i], "depth": row.depth + 1, "branch": true})
		var refused: Array = refusals_by_parent.get(id, [])
		for i in range(refused.size() - 1, -1, -1):
			stack.append({"id": refused[i], "depth": row.depth + 1, "branch": false, "diagnostic": true})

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

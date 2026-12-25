extends RefCounted
## Delete step's draft (H867): what the boards are without a step, asked of FreeCAD (`without_step`) when the step's
## right-click menu opens, so the click shows it at once, or why it can't go. The window can't work it out: it has no
## solids to fill a hole with.
## Entry points: ask, refusal, prediction, fields.

const Document := preload("res://document.gd")
const BoardView := preload("res://board_view.gd")
const Palette := preload("res://palette.gd")

var _doc: Document
var _asked := {}               # the step asked about, as `fields`
var _answer := {}              # FreeCAD's reply about it, with each board's mesh read in; {} while it is out
var _seq := -1                 # the state of the model it is about


func _init(document: Document) -> void:
	_doc = document


static func fields(step: Dictionary) -> Dictionary:
	"""The step as the action names it: its board, its FreeCAD name, and the actions that made it (names can be reused)."""
	return {"body": str(step.get("body", "")), "object": str(step.feature), "of": step.get("made_by", [])}


func ask(step: Dictionary) -> void:
	_answer = {}
	if step.get("first", true) or _doc.busy() or not _doc.opened: return
	_asked = fields(step)
	_doc.requests.ask("without_step", _asked.merged({"outdir": _doc.out_dir}), _on_reply.bind(_asked))


func _on_reply(resp: Dictionary, counts: bool, about: Dictionary) -> void:
	if not counts or about != _asked or not resp.get("ok", false): return
	_answer = resp
	_seq = _doc.seq
	for board in resp.boards: board["parts"] = BoardView.read_mesh(_doc.out_dir, board.mesh)


func _of(step: Dictionary) -> Dictionary:
	return _answer if _seq == _doc.seq and fields(step) == _asked else {}


func refusal(step: Dictionary) -> String:
	return str(_of(step).get("refused", ""))


func prediction(step: Dictionary, triangles: Callable) -> Dictionary:
	"""Every board it changes as FreeCAD will make it (linked copies too), the wave from where the step was. With no answer
	yet, the wave alone, on the board as it is."""
	var body := str(step.get("body", ""))
	var now: PackedVector3Array = triangles.call(body) if triangles.is_valid() else PackedVector3Array()
	var answer := _of(step)
	if answer.is_empty() or answer.boards.is_empty() and answer.gone.is_empty():
		if now.is_empty(): return {}
		return {"pieces": [], "wave": {"origin": now[0], "tris": now, "is_new": false, "bodies": [body], "attach": "confirmed"}}
	var pieces := []
	var bodies := []
	var all := PackedVector3Array()
	var then := now
	for board in answer.boards:
		var tris: PackedVector3Array = board.parts[0]
		pieces.append({"body_id": board.id, "tris": tris, "edges": board.parts[2], "replace": true, "style": "draft",
			"line_color": Palette.DRAFT_EDGE, "volume_mm3": board.volume_mm3})
		bodies.append(board.id)
		all.append_array(tris)
		if board.id == body: then = tris
	for id in answer.gone: pieces.append({"body_id": id, "remove": true})
	return {"pieces": pieces, "wave": {"origin": _changed_at(now, then), "tris": all, "is_new": false, "bodies": bodies, "attach": "drafts"}}


static func _changed_at(was: PackedVector3Array, now: PackedVector3Array) -> Vector3:
	"""The middle of the corners that go; where none do (a rounding deleted gives the edge back), of those that come."""
	for pair in [[was, now], [now, was]]:
		var kept := {}
		for p in pair[1]: kept[p.snappedf(0.01)] = true
		var sum := Vector3.ZERO
		var n := 0
		for p in pair[0]:
			if kept.has(p.snappedf(0.01)): continue
			sum += p
			n += 1
		if n > 0: return sum / n
	return now[0] if not now.is_empty() else Vector3.ZERO

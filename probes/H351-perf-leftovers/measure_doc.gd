extends SceneTree
## Measures viewport/document.gd oplog() and reserve_values() on the 200-board op list (H351).

const Document := preload("res://document.gd")

func _build_200_ops() -> Array:
	var txt := FileAccess.get_file_as_string(ProjectSettings.globalize_path("res://../tests/scenario_fixture.json"))
	var fix: Array = JSON.parse_string(txt)["ops"]
	var out: Array = []
	for i in 40:
		var dx := 700.0 * i
		var sfx := "" if i == 0 else "_%d" % i
		for raw in fix:
			var op: Dictionary = raw.duplicate(true)
			op["id"] = str(op["id"]) + sfx
			if op.has("body"): op["body"] = str(op["body"]) + sfx
			if op.has("target") and op["target"].has("rect"):
				op["target"]["rect"] = str(op["target"]["rect"]) + sfx
			if op.has("targets"):
				var ts := []
				for t in op["targets"]: ts.append(str(t) + sfx)
				op["targets"] = ts
			if op.has("new_ids"):
				var ns := []
				for t in op["new_ids"]: ns.append(str(t) + sfx)
				op["new_ids"] = ns
			if op.has("group"): op["group"] = str(op["group"]) + sfx
			if op.has("cut"):
				op["cut"] = {"body": str(op["cut"]["body"]) + sfx, "op": str(op["cut"]["op"]) + sfx}
			if op.has("plane"):
				var pl: Dictionary = op["plane"]
				if pl.has("origin"): pl["origin"][0] += dx
				if pl.has("on"):
					pl["on"]["body"] = str(pl["on"]["body"]) + sfx
					pl["on"]["point"][0] += dx
				if pl.has("point"): pl["point"][0] += dx
			out.append(op)
		out.append({"id": "hide_shelf2" + sfx, "type": "hide", "targets": ["shelf2" + sfx], "hidden": true})
	return out

func _init() -> void:
	var ops := _build_200_ops()
	var doc := Document.new()
	doc.ops = ops
	doc.restore_counters()
	var first := doc.oplog()
	var res_count: int = first["reserved_ids"].size()
	var res_json := JSON.stringify(first["reserved_ids"])
	var payload_json := JSON.stringify(first)

	var t0 := Time.get_ticks_usec()
	for _i in 20:
		doc.oplog()
	var oplog_ms := (Time.get_ticks_usec() - t0) / 1000.0 / 20.0

	var t1 := Time.get_ticks_usec()
	for _i in 20:
		doc.next_id("pp")
	var next_id_ms := (Time.get_ticks_usec() - t1) / 1000.0 / 20.0

	print("DOC_BENCH ops=%d reserved=%d reserved_bytes=%d payload_bytes=%d oplog_ms=%.2f next_id_ms=%.2f" % [
		ops.size(), res_count, res_json.length(), payload_json.length(), oplog_ms, next_id_ms])
	quit(0)

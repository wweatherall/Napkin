extends RefCounted
## Pips level file I/O, validation, and atomic saves (H925, T672).
## Included in the Tutorial web build so levels.gd reads JSON from res://pips/levels/.
## Atomic writes write to a sibling temp file, verify the JSON reads back cleanly, and rename over the target so a
## half-written file or crash never corrupts an existing level.

const LEVELS_DIR := "res://pips/levels"
const ORDER_FILE := "order.json"
const STEP_MM := 50.0


static func load_order(dir: String = LEVELS_DIR) -> Array:
	var path := dir.path_join(ORDER_FILE)
	if not FileAccess.file_exists(path): return []
	var parsed = JSON.parse_string(FileAccess.get_file_as_string(path))
	if not (parsed is Array): return []
	var out: Array = []
	for item in parsed:
		var s := str(item).strip_edges()
		if not s.is_empty(): out.append(s)
	return out


static func load_level(dir: String, slug: String) -> Dictionary:
	var path := dir.path_join(slug + ".json")
	if not FileAccess.file_exists(path): return {}
	var parsed = JSON.parse_string(FileAccess.get_file_as_string(path))
	return parsed if parsed is Dictionary else {}


static func load_all_with_slugs(dir: String = LEVELS_DIR) -> Array:
	var out: Array = []
	for slug in load_order(dir):
		var data := load_level(dir, slug)
		if not data.is_empty():
			out.append({"slug": slug, "level": data})
	return out


static func load_all(dir: String = LEVELS_DIR) -> Array:
	var out: Array = []
	for entry in load_all_with_slugs(dir):
		out.append(entry["level"])
	return out


static func ground_at(ground: Array, col: int, row: int):
	"""Height in mm at tile (col, row), or null if the tile is a hole."""
	for g in ground:
		if g is Array and g.size() >= 5:
			if col >= int(g[0]) and col < int(g[2]) and row >= int(g[1]) and row < int(g[3]):
				return float(g[4])
	return null


static func validate_level(level: Dictionary) -> Dictionary:
	"""Checks required fields, yard size, and that both arrival (ent) and bowl (exit) stand over ground."""
	if level.is_empty():
		return {"ok": false, "error": "Level is empty."}
	var name := str(level.get("name", "")).strip_edges()
	if name.is_empty():
		return {"ok": false, "error": "Level needs a name."}
	var cols := int(level.get("cols", 0))
	var rows := int(level.get("rows", 0))
	if cols < 1 or rows < 1:
		return {"ok": false, "error": "Yard size must be at least 1×1."}
	var ground = level.get("ground", [])
	if not (ground is Array) or ground.is_empty():
		return {"ok": false, "error": "Level needs at least one ground tile."}
	var ent = level.get("ent", [])
	if not (ent is Array) or ent.size() < 2:
		return {"ok": false, "error": "Arrival tile is not set."}
	var ex = level.get("exit", [])
	if not (ex is Array) or ex.size() < 2:
		return {"ok": false, "error": "Bowl tile is not set."}
	var ec := int(ent[0]); var er := int(ent[1])
	var xc := int(ex[0]); var xr := int(ex[1])
	if ec < 0 or ec >= cols or er < 0 or er >= rows:
		return {"ok": false, "error": "Arrival (%d, %d) is outside the yard." % [ec, er]}
	if xc < 0 or xc >= cols or xr < 0 or xr >= rows:
		return {"ok": false, "error": "Bowl (%d, %d) is outside the yard." % [xc, xr]}
	var ent_h = ground_at(ground, ec, er)
	var exit_h = ground_at(ground, xc, xr)
	if ent_h == null and exit_h == null:
		return {"ok": false, "error": "Both arrival (%d, %d) and bowl (%d, %d) are over a hole." % [ec, er, xc, xr]}
	if ent_h == null:
		return {"ok": false, "error": "Arrival (%d, %d) is over a hole — place ground under it before saving." % [ec, er]}
	if exit_h == null:
		return {"ok": false, "error": "Bowl (%d, %d) is over a hole — place ground under it before saving." % [xc, xr]}
	return {"ok": true, "error": ""}


static func write_json_atomic(path: String, data, inject_fail := false) -> Dictionary:
	"""Write JSON whole-or-nothing: serialize to a temp file beside `path`, verify it parses back, then rename.
	`inject_fail` simulates a mid-write crash for tests (level_save_is_whole_or_nothing)."""
	var abs_path := _abs_path(path)
	var dir := abs_path.get_base_dir()
	if DirAccess.make_dir_recursive_absolute(dir) != OK:
		return {"ok": false, "error": "Could not create folder: " + dir}
	var tmp := dir.path_join(".%s.tmp-%d" % [abs_path.get_file(), OS.get_process_id()])
	var text := JSON.stringify(data, "\t") + "\n"
	var f := FileAccess.open(tmp, FileAccess.WRITE)
	if f == null:
		return {"ok": false, "error": "Could not open temporary file for writing: " + tmp}
	if inject_fail:
		# Simulate a crash after writing only half the JSON.
		f.store_string(text.substr(0, maxi(1, text.length() / 2)))
		f.flush()
		f.close()
		# Verify back fails -> remove temp, leave target untouched.
		var j := JSON.new()
		var parse_err := j.parse(FileAccess.get_file_as_string(tmp))
		DirAccess.remove_absolute(tmp)
		if parse_err != OK:
			return {"ok": false, "error": "Save interrupted before finishing; the previous file was kept."}
		return {"ok": false, "error": "Injected save failure."}
	f.store_string(text)
	f.flush()
	var err := f.get_error()
	f.close()
	if err != OK:
		DirAccess.remove_absolute(tmp)
		return {"ok": false, "error": "Write failed (error %d); the previous file was kept." % err}
	# Verify the written temp file parses cleanly as JSON before replacing the target.
	var back := FileAccess.get_file_as_string(tmp)
	var j := JSON.new()
	if j.parse(back) != OK or j.data == null:
		DirAccess.remove_absolute(tmp)
		return {"ok": false, "error": "Saved JSON could not be verified; the previous file was kept."}
	var ren := DirAccess.rename_absolute(tmp, abs_path)
	if ren != OK:
		DirAccess.remove_absolute(tmp)
		return {"ok": false, "error": "Could not replace level file (error %d); the previous file was kept." % ren}
	return {"ok": true, "error": "", "path": abs_path}


static func save_level(dir: String, slug: String, level: Dictionary, validator: Callable = Callable()) -> Dictionary:
	var v := validate_level(level)
	if not v.ok:
		return v
	if validator.is_valid():
		var rv = validator.call(level)
		if rv is Dictionary and not rv.get("ok", false):
			return rv
	var target := dir.path_join(slug + ".json")
	return write_json_atomic(target, _clean_level_for_save(level))


static func save_order(dir: String, order: Array) -> Dictionary:
	return write_json_atomic(dir.path_join(ORDER_FILE), order)


static func remove_level_file(dir: String, slug: String) -> int:
	var abs_path := _abs_path(dir.path_join(slug + ".json"))
	if not FileAccess.file_exists(abs_path): return OK
	return DirAccess.remove_absolute(abs_path)


static func slugify(level_name: String, existing: Array = []) -> String:
	var raw := level_name.to_lower().strip_edges()
	var out := ""
	var last_dash := false
	for i in raw.length():
		var ch := raw[i]
		if (ch >= "a" and ch <= "z") or (ch >= "0" and ch <= "9"):
			out += ch
			last_dash = false
		elif not last_dash and not out.is_empty():
			out += "-"
			last_dash = true
	while out.ends_with("-"): out = out.substr(0, out.length() - 1)
	if out.is_empty(): out = "level"
	var candidate := out
	var n := 2
	while candidate in existing:
		candidate = "%s-%d" % [out, n]
		n += 1
	return candidate


static func ground_to_tiles(ground: Array) -> Dictionary:
	"""Unpack [[c0, r0, c1, r1, h], ...] into {Vector2i(c, r): float(h)}."""
	var tiles := {}
	for g in ground:
		if not (g is Array) or g.size() < 5: continue
		var h := float(g[4])
		for c in range(int(g[0]), int(g[2])):
			for r in range(int(g[1]), int(g[3])):
				tiles[Vector2i(c, r)] = h
	return tiles


static func tiles_to_ground(tiles: Dictionary, cols: int, rows: int) -> Array:
	"""Pack {Vector2i(c, r): float(h)} into maximal horizontal/vertical rectangles [[c0, r0, c1, r1, h], ...]."""
	var done := {}
	var out: Array = []
	for r in rows:
		for c in cols:
			var t := Vector2i(c, r)
			if done.has(t) or not tiles.has(t): continue
			var h: float = float(tiles[t])
			# Extend horizontally along row r.
			var c1 := c + 1
			while c1 < cols and not done.has(Vector2i(c1, r)) and tiles.has(Vector2i(c1, r)) and is_equal_approx(float(tiles[Vector2i(c1, r)]), h):
				c1 += 1
			# Extend vertically while the whole span [c, c1) matches h.
			var r1 := r + 1
			while r1 < rows:
				var ok := true
				for cc in range(c, c1):
					var nt := Vector2i(cc, r1)
					if done.has(nt) or not tiles.has(nt) or not is_equal_approx(float(tiles[nt]), h):
						ok = false
						break
				if not ok: break
				r1 += 1
			for rr in range(r, r1):
				for cc in range(c, c1):
					done[Vector2i(cc, rr)] = true
			var h_val = int(h) if is_equal_approx(h, roundf(h)) else h
			out.append([c, r, c1, r1, h_val])
	return out


static func strip_ground_ops(ops: Array, ground_ids: Array, ground_op_count := -1) -> Array:
	"""Return all non-ground Napkin ops from `ops` verbatim (preserving every action type and ID)."""
	var out: Array = []
	if ground_op_count >= 0 and ground_op_count <= ops.size():
		for i in range(ground_op_count, ops.size()):
			out.append(ops[i].duplicate(true))
		return out
	# Fallback: skip leading ground ops whose body is in ground_ids or whose rect feeds one.
	var ground_rects := {}
	for op in ops:
		if op is Dictionary and op.get("body", "") in ground_ids:
			var t = op.get("target", {})
			if t is Dictionary and t.has("rect"):
				ground_rects[str(t["rect"])] = true
	for op in ops:
		if not (op is Dictionary): continue
		if op.get("body", "") in ground_ids: continue
		if ground_rects.has(str(op.get("id", ""))): continue
		out.append(op.duplicate(true))
	return out


static func _clean_level_for_save(level: Dictionary) -> Dictionary:
	var out: Dictionary = {
		"name": str(level.get("name", "")),
		"cols": int(level.get("cols", 14)),
		"rows": int(level.get("rows", 7)),
		"ent": [int(level.ent[0]), int(level.ent[1])],
		"exit": [int(level.exit[0]), int(level.exit[1])],
		"ground": level.get("ground", []).duplicate(true),
		"wood": level.get("wood", []).duplicate(true),
		"hint": str(level.get("hint", "")),
	}
	if level.has("tool") and str(level["tool"]) != "":
		out["tool"] = str(level["tool"])
	if level.has("camera") and level["camera"] is Dictionary and not level["camera"].is_empty():
		out["camera"] = level["camera"].duplicate(true)
	return out


static func _abs_path(path: String) -> String:
	return ProjectSettings.globalize_path(path) if path.begins_with("res://") or path.begins_with("user://") else path

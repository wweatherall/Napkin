extends RefCounted
## Pips's levels (spike, William 2026-12-27; moved to JSON files in H925): 3D yards on a grid of TILE mm squares,
## model millimetres, Z up.
## ground: [c0, r0, c1, r1, h]: the tiles c0 <= c < c1, r0 <= r < r1 are stone with grass at height h. Tiles that no
##   block covers are holes: a kitten that goes in is lost.
## wood: what's already built or drawn, as Napkin ops (either shorthand rect/new_board ops without IDs, or full ops
##   captured verbatim from Napkin by the level builder).
## ent / exit: tiles where the kittens drop in and where they go home.
## Optional: tool (starting tool id), camera ({target, yaw_deg, pitch_deg, dist}).

const LevelFiles := preload("res://pips/level_files.gd")

const TILE := 200.0
const GROUND_DEPTH := 100.0     # the ground's own boards (what tools snap to) go this far below the lowest grass


static func all() -> Array:
	return LevelFiles.load_all()


static func rect(x0: float, y0: float, x1: float, y1: float, z: float) -> Array:
	"""A drawn rectangle with nothing pulled from it yet (one op)."""
	return [{"type": "rect", "plane": {"normal": [0, 0, 1], "origin": [x0, y0, z]}, "size": [x1 - x0, y1 - y0]}]


static func plank(x0: float, x1: float, y0: float, y1: float, z0: float, z1: float) -> Array:
	"""A board, drawn as a rectangle on its bottom and pulled up, as a person would (two ops)."""
	return [{"type": "rect", "plane": {"normal": [0, 0, 1], "origin": [x0, y0, z0]}, "size": [x1 - x0, y1 - y0]},
		{"type": "new_board", "distance": z1 - z0}]


static func model_ops(level: Dictionary) -> Dictionary:
	"""The level's starting model: one board per ground block (its top is the grass, for snapping), then its wood.
	Wood ops that already carry an 'id' (saved by the level builder) are preserved verbatim so any Napkin action works.
	Returns {ops, ground_ids, ground_op_count}: ground_ids are the ground boards' body ids, which the game keeps tools off."""
	var ops: Array = []
	var ground_ids: Array = []
	var wood: Array = level.get("wood", [])
	var used_ids := _used_ids(wood)
	var n := 0
	var low: float = level.ground.map(func(g): return g[4]).min()      # a terrace is a board all the way down its side
	for g in level.ground:
		n += 1
		while used_ids.has("r%d" % n) or used_ids.has("pp%d" % n) or used_ids.has("b%d" % n): n += 1
		var r_op := {"type": "rect", "plane": {"normal": [0, 0, 1], "origin": [g[0] * TILE, g[1] * TILE, low - GROUND_DEPTH]},
			"size": [(g[2] - g[0]) * TILE, (g[3] - g[1]) * TILE], "id": "r%d" % n}
		var b_id := "b%d" % n
		var pp_op := {"type": "new_board", "distance": g[4] - (low - GROUND_DEPTH),
			"id": "pp%d" % n, "target": {"rect": r_op.id}, "body": b_id}
		ops.append(r_op)
		ops.append(pp_op)
		ground_ids.append(b_id)
	var ground_op_count := ops.size()
	var has_explicit_ids := false
	for op in wood:
		if op is Dictionary and op.has("id"):
			has_explicit_ids = true
			break
	if has_explicit_ids:
		# Preserve every wood op verbatim (any Napkin action: move, rotate, fillet, chamfer, hole, union, ...).
		for op in wood:
			ops.append(op.duplicate(true))
	else:
		for piece in _split(wood):
			var last_rect := ""
			for op in piece:
				var o: Dictionary = op.duplicate(true)
				if o.type == "rect":
					n += 1
					while used_ids.has("r%d" % n) or used_ids.has("pp%d" % n) or used_ids.has("b%d" % n): n += 1
					o["id"] = "r%d" % n
					last_rect = o.id
				else:
					o["id"] = "pp%d" % n
					o["target"] = {"rect": last_rect}
					o["body"] = "b%d" % n
				ops.append(o)
	return {"ops": ops, "ground_ids": ground_ids, "ground_op_count": ground_op_count}


static func _used_ids(wood: Array) -> Dictionary:
	var ids := {}
	for op in wood:
		if not (op is Dictionary): continue
		for key in ["id", "body"]:
			if op.has(key): ids[str(op[key])] = true
	return ids


static func _split(wood: Array) -> Array:
	"""wood is one flat list of ops: each rect starts a piece."""
	var out: Array = []
	for op in wood:
		if op.type == "rect" or out.is_empty(): out.append([])
		out.back().append(op)
	return out

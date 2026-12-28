extends RefCounted
## Pips's levels (spike, William 2026-12-27): 3D yards on a grid of TILE mm squares, model millimetres, Z up.
## ground: [c0, r0, c1, r1, h]: the tiles c0 <= c < c1, r0 <= r < r1 are stone with grass at height h. Tiles that no
##   block covers are holes: a kitten that goes in is lost.
## wood: what's already built or drawn, as Napkin ops (kitten_ops numbers them after the ground's own boards).
## ent / exit: tiles where the kittens drop in and where they go home.

const TILE := 200.0
const GROUND_DEPTH := 100.0     # the ground's own boards (what tools snap to) go this far below the lowest grass


static func all() -> Array:
	return [
		{"name": "Pull up the path", "cols": 14, "rows": 7, "count": 6, "need": 5, "ent": [1, 3], "exit": [12, 3],
		 "ground": [[0, 0, 6, 7, 0], [8, 0, 14, 7, 0]],
		 "wood": rect(1200, 400, 1600, 1000, 0),
		 "hint": "The kittens need a bridge. The rectangle across the gap is drawn already: Push/Pull (P) it up 50 and they'll walk over it. Hurry, they're on their way."},
		{"name": "Draw a bridge", "cols": 14, "rows": 9, "count": 6, "need": 5, "ent": [1, 1], "exit": [12, 7],
		 "ground": [[0, 0, 6, 9, 0], [8, 0, 14, 9, 0]],
		 "wood": [],
		 "hint": "Draw a Rectangle (R) on the grass across the gap, at least 400 wide, then Push/Pull (P) it up 50. The kittens find their own way over it, wherever you put it."},
		{"name": "Push/Pull a face", "cols": 14, "rows": 7, "count": 6, "need": 5, "ent": [1, 3], "exit": [12, 3],
		 "ground": [[0, 0, 6, 7, 0], [9, 0, 14, 7, 0]],
		 "wood": plank(1200, 1500, 500, 1000, 0, 50),
		 "hint": "This plank stops short. Push/Pull (P) its end face out until it reaches the far grass. It snaps to the grass edge, or type 300."},
		{"name": "Move a part", "cols": 14, "rows": 9, "count": 6, "need": 5, "ent": [1, 4], "exit": [12, 4],
		 "ground": [[0, 0, 6, 9, 0], [8, 0, 14, 9, 0]],
		 "wood": plank(1800, 2600, 1400, 1800, 0, 50),
		 "hint": "The plank you need is lying in the far corner. Move (M): grab one of its corners and drop it on the matching corner across the gap."},
		{"name": "Rotate into a ramp", "cols": 14, "rows": 7, "count": 6, "need": 5, "ent": [1, 3], "exit": [12, 3],
		 "ground": [[0, 0, 8, 7, 0], [8, 0, 14, 7, 300]],
		 "wood": plank(1600, 1650, 500, 1000, 300, 900),
		 "hint": "The terrace is too high to climb. Tip the board into a ramp: Rotate (Q), point at its side, click its bottom corner by the edge, click its top, then swing it down (it snaps every 15°) and click at 120°."},
		{"name": "Copy", "cols": 16, "rows": 7, "count": 6, "need": 5, "ent": [1, 3], "exit": [14, 3],
		 "ground": [[0, 0, 4, 7, 0], [6, 0, 9, 7, 0], [11, 0, 16, 7, 0]],
		 "wood": plank(800, 1200, 500, 1000, 0, 50),
		 "hint": "Two gaps and one plank. Move (M), tap Option (or Ctrl) for a copy, grab the plank's corner and drop the copy on the matching corner of the second gap, or type 1000."},
		{"name": "Array: stairs", "cols": 16, "rows": 7, "count": 6, "need": 5, "ent": [1, 3], "exit": [14, 3],
		 "ground": [[0, 0, 11, 7, 0], [11, 0, 16, 7, 300]],
		 "wood": plank(1000, 1200, 500, 1000, 0, 50),
		 "hint": "Kittens step up 50 at a time. Move (M), tap Option (or Ctrl) for a copy, grab the step's bottom corner and drop the copy on the step's own top corner on the far side, or type 200,0,50. Then type x5 for five more."},
		{"name": "Everything together", "cols": 16, "rows": 9, "count": 8, "need": 6, "ent": [1, 1], "exit": [14, 7],
		 "ground": [[0, 0, 5, 9, 0], [7, 0, 11, 9, 0], [11, 0, 16, 9, 300]],
		 "wood": [],
		 "hint": "A gap, then a terrace 300 high, and home is round the far corner. Bridge the gap, then build stairs or a ramp. Any tool you like."},
	]


static func rect(x0: float, y0: float, x1: float, y1: float, z: float) -> Array:
	"""A drawn rectangle with nothing pulled from it yet (one op)."""
	return [{"type": "rect", "plane": {"normal": [0, 0, 1], "origin": [x0, y0, z]}, "size": [x1 - x0, y1 - y0]}]


static func plank(x0: float, x1: float, y0: float, y1: float, z0: float, z1: float) -> Array:
	"""A board, drawn as a rectangle on its bottom and pulled up, as a person would (two ops)."""
	return [{"type": "rect", "plane": {"normal": [0, 0, 1], "origin": [x0, y0, z0]}, "size": [x1 - x0, y1 - y0]},
		{"type": "new_board", "distance": z1 - z0}]


static func model_ops(level: Dictionary) -> Dictionary:
	"""The level's starting model: one board per ground block (its top is the grass, for snapping), then its wood.
	Returns {ops, ground_ids}: ground_ids are the ground boards' body ids, which the game keeps tools off."""
	var ops: Array = []
	var ground_ids: Array = []
	var n := 0
	var pieces: Array = []
	var low: float = level.ground.map(func(g): return g[4]).min()      # a terrace is a board all the way down its side
	for g in level.ground:
		pieces.append(plank(g[0] * TILE, g[2] * TILE, g[1] * TILE, g[3] * TILE, low - GROUND_DEPTH, g[4]))
	var first_wood := pieces.size()
	pieces.append_array(_split(level.wood))
	for i in pieces.size():
		var last_rect := ""
		for op in pieces[i]:
			var o: Dictionary = op.duplicate(true)
			if o.type == "rect":
				n += 1
				o["id"] = "r%d" % n
				last_rect = o.id
			else:
				o["id"] = "pp%d" % n
				o["target"] = {"rect": last_rect}
				o["body"] = "b%d" % n
				if i < first_wood: ground_ids.append(o.body)
			ops.append(o)
	return {"ops": ops, "ground_ids": ground_ids}


static func _split(wood: Array) -> Array:
	"""wood is one flat list of ops: each rect starts a piece."""
	var out: Array = []
	for op in wood:
		if op.type == "rect" or out.is_empty(): out.append([])
		out.back().append(op)
	return out

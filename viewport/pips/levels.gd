extends RefCounted
## Pips's levels (spike, branch claude/pips-3d): model millimetres, Z up, the Pips walk along +X on the line y = 0.
## terrain: [x0, x1, z0, z1] stone blocks the full depth of the path (y -400..400). Not boards: no tool touches them.
## wood: Napkin ops already in the model when the level starts (planks the player changes).
## ent / exit: where the Pips drop in and where they go home. tools: the toolbar this level keeps.

const DEPTH := 400.0


static func plank(i: int, x0: float, x1: float, z0: float, z1: float) -> Array:
	"""A board x0..x1 by y -200..200 by z0..z1, drawn as a rectangle on its bottom and pulled up, as a person would."""
	return [{"id": "r%d" % i, "type": "rect", "plane": {"normal": [0, 0, 1], "origin": [x0, -200, z0]}, "size": [x1 - x0, 400]},
		{"id": "pp%d" % i, "type": "new_board", "target": {"rect": "r%d" % i}, "distance": z1 - z0, "body": "b%d" % i}]


static func all() -> Array:
	return [
		{"name": "Draw a plank", "tools": ["rect", "push"], "count": 6, "need": 5, "ent": [250, 0], "exit": [3300, 0],
		 "terrain": [[0, 1400, -600, -1], [2200, 3600, -600, -1]], "wood": [],
		 "hint": "The Pips walk right and drop into the gap. Draw a Rectangle (R) on the ground across the gap, covering the path. Then Push/Pull (P) it up 50 to make a plank. Press Go."},
		{"name": "Push/Pull a face", "tools": ["push"], "count": 6, "need": 5, "ent": [250, 0], "exit": [3300, 0],
		 "terrain": [[0, 1300, -600, -1], [2300, 3600, -600, -1]], "wood": plank(1, 1300, 1800, 0, 50),
		 "hint": "This plank stops halfway. Push/Pull (P) its right end face out until it reaches the far side, or click the face and type 500."},
		{"name": "Move a part", "tools": ["move"], "count": 6, "need": 5, "ent": [250, 0], "exit": [3420, 0],
		 "terrain": [[0, 1300, -600, -1], [2100, 3600, -600, -1]], "wood": plank(1, 2400, 3200, 0, 50),
		 "hint": "The plank you need is on the far side. Move (M): click the plank's left end, move left along the red axis and type 1100."},
		{"name": "Rotate into a ramp", "tools": ["rotate"], "count": 6, "need": 5, "ent": [250, 0], "exit": [3300, 600],
		 "terrain": [[0, 2200, -600, -1], [2200, 3600, -600, 599]], "wood": plank(1, 2200, 2250, 600, 1800),
		 "hint": "The ledge is too high to climb. Tip the board over into a ramp: Rotate (Q), point at the board's front face, click its bottom-left corner, click its top, then swing it down to the left (it snaps every 15°) and click at 120°."},
		{"name": "Copy", "tools": ["move"], "count": 6, "need": 5, "ent": [220, 0], "exit": [3560, 0],
		 "terrain": [[0, 1000, -600, -1], [1600, 2400, -600, -1], [3000, 3800, -600, -1]], "wood": plank(1, 1000, 1600, 0, 50),
		 "hint": "Two gaps and one plank. Move (M), tap Option (or Ctrl) to make it a copy, click the plank's left end, move right and type 1400."},
		{"name": "Array: stairs", "tools": ["move"], "count": 6, "need": 5, "ent": [220, 0], "exit": [3520, 300],
		 "terrain": [[0, 2400, -600, -1], [2400, 3800, -600, 299]], "wood": plank(1, 1500, 1650, 0, 50),
		 "hint": "Pips step up 50 at most. Move (M) with Option for a copy: click the tread, then type 150,0,50 for one step up and along. Then type x5 to make five."},
		{"name": "Everything together", "tools": ["rect", "push", "move", "rotate"], "count": 8, "need": 6, "ent": [220, 0], "exit": [3920, 450],
		 "terrain": [[0, 1100, -600, -1], [1800, 2600, -600, -1], [2600, 4200, -600, 449]], "wood": [],
		 "hint": "A gap, then a ledge 450 high. Bridge the gap, then build stairs (a 150 by 400 tread, 50 high, copied up with x8) or a ramp. Any tool you like."},
	]

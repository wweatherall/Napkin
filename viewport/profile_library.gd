extends RefCounted
## Edge profiles the Fillet tool's Profile cut / Profile add offer (T293, I98, H361): the five presets and the user's
## own library, and a profile's curve as points for the draft and the strip's glyphs.
##
## A profile is an open curve in the unit square, from (1, 0) on the reference face to (0, 1) on the side face: x runs
## along the reference face away from the edge, y into the board (cut) or out of it (add). Its segments are the
## worker's (worker/profiles.py PRESETS): `{"line": [[x, y], [x, y]]}`, `{"arc": {c, r, a0, a1}}` (degrees, counter-
## clockwise) or `{"spline": {"poles": [[x, y], ...]}}`. The op embeds its own copy of the segments, so a model never
## depends on this library. The user library is one JSON file, `{"profiles": [{"name", "segments"}]}`; the
## editor (H362) will write it, this file reads and writes it.

const Profiles := preload("res://profiles.gd")

const PRESET_NAMES := ["cove", "ogee", "roman ogee", "bead", "roundover"]
const ARC_STEPS := 12

static var user_path := ""          # tests point this at their own file; "" = the app's data folder


static func _line(a: Array, b: Array) -> Dictionary:
	return {"line": [a, b]}


static func _arc(cx: float, cy: float, r: float, a0: float, a1: float) -> Dictionary:
	return {"arc": {"c": [cx, cy], "r": r, "a0": a0, "a1": a1}}


static func preset_segments(name: String) -> Array:
	"""The preset's segments (the same five as worker/profiles.py PRESETS), or [] for a name that isn't one."""
	match name:
		"cove": return [_arc(0, 0, 1, 0, 90)]
		"ogee": return [_arc(0.5, 0, 0.5, 0, 90), _arc(0.5, 1, 0.5, 180, 270)]
		"roman ogee": return [_line([1, 0], [1, 0.2]), _arc(0.6, 0.2, 0.4, 0, 90), _arc(0.6, 1.0, 0.4, 180, 270), _line([0.2, 1], [0, 1])]
		"bead": return [_line([1, 0], [1, 0.2]), _arc(1, 1, 0.8, 180, 270), _line([0.2, 1], [0, 1])]
		"roundover": return [_arc(1, 1, 1, 180, 270)]
	return []


static func path() -> String:
	if user_path != "": return user_path
	return OS.get_data_dir().path_join("Napkin").path_join("profiles.json")


static func user_profiles() -> Array:
	"""The user's own profiles, [{name, segments}], oldest first; [] when there is no library or it can't be read."""
	if not FileAccess.file_exists(path()): return []
	var text := FileAccess.get_file_as_string(path())
	var data = JSON.parse_string(text)
	if not (data is Dictionary) or not (data.get("profiles") is Array): return []
	var out := []
	for p in data.profiles:
		if p is Dictionary and str(p.get("name", "")) != "" and p.get("segments") is Array and not p.segments.is_empty() \
				and not PRESET_NAMES.has(str(p.name).to_lower()):
			out.append({"name": str(p.name), "segments": p.segments})
	return out


static func save_user(profiles: Array) -> bool:
	"""Write the library atomically (a temp file renamed over it). False when it couldn't be written."""
	var file_path := path()
	DirAccess.make_dir_recursive_absolute(file_path.get_base_dir())
	var tmp := file_path + ".saving"
	var f := FileAccess.open(tmp, FileAccess.WRITE)
	if f == null: return false
	f.store_string(JSON.stringify({"profiles": profiles}, "\t"))
	f.close()
	return DirAccess.rename_absolute(tmp, file_path) == OK


static func entries() -> Array:
	"""What the strip offers: the five presets, then the user's own: [{name, segments, custom}]."""
	var out := []
	for n in PRESET_NAMES: out.append({"name": n, "segments": preset_segments(n), "custom": false})
	for p in user_profiles(): out.append({"name": p.name, "segments": p.segments, "custom": true})
	return out


static func find(name: String) -> Dictionary:
	for e in entries():
		if e.name.to_lower() == name.to_lower(): return e
	return {}


static func reflect(points: PackedVector2Array) -> PackedVector2Array:
	"""The curve turned half way round the square's centre, as the worker does for Profile add (moulding that faces the room)."""
	var out := PackedVector2Array()
	for p in points: out.append(Vector2(1.0 - p.x, 1.0 - p.y))
	return out


static func _segment_points(s: Dictionary) -> PackedVector2Array:
	var out := PackedVector2Array()
	if s.has("line"):
		for p in s.line: out.append(Vector2(p[0], p[1]))
	elif s.has("arc"):
		var a: Dictionary = s.arc
		var c := Vector2(a.c[0], a.c[1])
		for i in ARC_STEPS + 1:
			var t := deg_to_rad(lerpf(float(a.a0), float(a.a1), float(i) / ARC_STEPS))
			out.append(c + Vector2(cos(t), sin(t)) * float(a.r))
	elif s.has("spline"):
		var poles := PackedVector3Array()
		for q in s.spline.poles: poles.append(Vector3(q[0], q[1], 0))
		for p in Profiles.bspline_points(poles): out.append(Vector2(p.x, p.y))
	return out


static func points(segments: Array) -> PackedVector2Array:
	"""The curve as one polyline from (1, 0) to (0, 1): each segment sampled, then chained end to end (a segment
	drawn the other way round is turned over), starting from the end nearest (1, 0)."""
	var pieces: Array = []
	for s in segments:
		var p := _segment_points(s)
		if p.size() >= 2: pieces.append(p)
	var out := PackedVector2Array()
	var at := Vector2(1, 0)
	while not pieces.is_empty():
		var best := 0
		var best_d := INF
		var best_rev := false
		for i in pieces.size():
			var p: PackedVector2Array = pieces[i]
			if p[0].distance_to(at) < best_d: best = i; best_d = p[0].distance_to(at); best_rev = false
			if p[p.size() - 1].distance_to(at) < best_d: best = i; best_d = p[p.size() - 1].distance_to(at); best_rev = true
		var piece: PackedVector2Array = pieces[best]
		pieces.remove_at(best)
		if best_rev: piece.reverse()
		for p in piece:
			if out.is_empty() or out[out.size() - 1].distance_to(p) > 1e-6: out.append(p)
		at = out[out.size() - 1]
	return out


static func symmetric(segments: Array) -> bool:
	"""Whether the curve is the same with the two faces swapped (mirror across x = y): then a flip changes nothing."""
	var pts := points(segments)
	if pts.size() < 2: return true
	for p in pts:
		var q := Vector2(p.y, p.x)
		var near := INF
		for i in pts.size() - 1:
			near = minf(near, Geometry2D.get_closest_point_to_segment(q, pts[i], pts[i + 1]).distance_to(q))
		if near > 0.01: return false
	return true

extends RefCounted
## Cuts and fillets as FreeCAD reports them (H488, P4 of docs/proposals/presenter-split.md), `m.pres.cuts`: the holes and
## added pieces of each board (`body_cuts`) and its fillets (`body_fillets`), and the lookups over them. Moved unchanged
## from presenter.gd (group h); the presenter forwards the public names.

var body_cuts := {}                 # body id -> [{op, kind, lo, hi}] from FreeCAD: holes and added pieces
var body_fillets := {}              # body id -> [{feature, kind, radius|size, a, b, faces?}] from FreeCAD (H393)
var body_centre_lines := {}         # body id -> {object, a, b} for a spun board: its step and centre line (H864)


func load_cuts(data: Array) -> void:
	body_cuts = {}
	body_fillets = {}
	body_centre_lines = {}
	for b in data:
		var lst := []
		for c in b.get("cuts", []):
			lst.append({"op": c["op"], "kind": c["kind"],
				"lo": Vector3(c["lo"][0], c["lo"][1], c["lo"][2]), "hi": Vector3(c["hi"][0], c["hi"][1], c["hi"][2])})
		body_cuts[b["id"]] = lst
		body_fillets[b["id"]] = b.get("fillets", [])
		var line = b.get("centre_line")
		if line is Dictionary:
			body_centre_lines[b["id"]] = {"object": line.object, "a": Vector3(line.a[0], line.a[1], line.a[2]),
				"b": Vector3(line.b[0], line.b[1], line.b[2])}


func cut_at(bid: String, pt: Vector3) -> Dictionary:
	"""The hole (or added piece) of a board under this point: its walls, floor or top."""
	var best := {}
	var best_vol := INF
	for c in body_cuts.get(bid, []):
		var lo: Vector3 = c["lo"] - Vector3.ONE * 0.3
		var hi: Vector3 = c["hi"] + Vector3.ONE * 0.3
		if pt.x >= lo.x and pt.y >= lo.y and pt.z >= lo.z and pt.x <= hi.x and pt.y <= hi.y and pt.z <= hi.z:
			var sz: Vector3 = c["hi"] - c["lo"]
			if sz.x * sz.y * sz.z < best_vol:                # the smallest one wins (a pin hole inside a dado)
				best = c
				best_vol = sz.x * sz.y * sz.z
	return best


static func box_tris(lo: Vector3, hi: Vector3) -> PackedVector3Array:
	var c := [Vector3(lo.x, lo.y, lo.z), Vector3(hi.x, lo.y, lo.z), Vector3(hi.x, hi.y, lo.z), Vector3(lo.x, hi.y, lo.z),
		Vector3(lo.x, lo.y, hi.z), Vector3(hi.x, lo.y, hi.z), Vector3(hi.x, hi.y, hi.z), Vector3(lo.x, hi.y, hi.z)]
	var out := PackedVector3Array()
	for f in [[0, 1, 2, 3], [4, 5, 6, 7], [0, 1, 5, 4], [1, 2, 6, 5], [2, 3, 7, 6], [3, 0, 4, 7]]:
		out.append_array([c[f[0]], c[f[1]], c[f[2]], c[f[0]], c[f[2]], c[f[3]]])
	return out


func cut_tris(bid: String, op_id: String) -> PackedVector3Array:
	var out := PackedVector3Array()
	for c in body_cuts.get(bid, []):
		if c["op"] == op_id: out.append_array(box_tris(c["lo"], c["hi"]))
	return out

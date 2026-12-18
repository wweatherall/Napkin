extends SceneTree
## T280: the draft of a row's Number typed in Properties (array_number_draft.gd), with no window and no worker.
## Run: Godot --headless --path viewport --script res://test_array_number_draft.gd

const Draft := preload("res://array_number_draft.gd")
var passed := 0
var failed := 0


func check(label: String, condition: bool, detail = null) -> void:
	if condition:
		passed += 1
		print("PASS ", label)
	else:
		failed += 1
		print("FAIL ", label, "" if detail == null else "  " + str(detail))


static func box(at: Vector3, size := Vector3(50, 20, 300)) -> PackedVector3Array:
	var out := PackedVector3Array()
	var c := [Vector3(0, 0, 0), Vector3(1, 0, 0), Vector3(1, 1, 0), Vector3(0, 1, 0),
		Vector3(0, 0, 1), Vector3(1, 0, 1), Vector3(1, 1, 1), Vector3(0, 1, 1)]
	for f in [[0, 2, 1], [0, 3, 2], [4, 5, 6], [4, 6, 7], [0, 1, 5], [0, 5, 4], [2, 3, 7], [2, 7, 6],
			[1, 2, 6], [1, 6, 5], [3, 0, 4], [3, 4, 7]]:
		for i in f: out.append(at + c[i] * size)
	return out


static func boxes_of(prediction: Dictionary) -> Dictionary:
	var out := {}
	for piece in prediction.get("pieces", []):
		if piece.get("remove", false): out[piece.body_id] = "remove"
		else: out[piece.body_id] = [Draft._box(piece.tris).position, piece.replace]
	return out


static func near(a: Vector3, b: Vector3) -> bool:
	return a.distance_to(b) < 1e-3


func _initialize() -> void:
	var row := {"b1": box(Vector3.ZERO), "b2": box(Vector3(100, 0, 0)), "b3": box(Vector3(200, 0, 0))}
	var tris := func(id: String) -> PackedVector3Array: return row.get(id, PackedVector3Array())
	var members := ["b3", "b1", "b2"]

	var grow := Draft.predict("b1", members, 3, 5, ["n1", "n2"], false, tris)
	var got := boxes_of(grow)
	check("×N: Number 3 to 5 drafts two new copies one step on from the end",
		got.size() == 2 and near(got.n1[0], Vector3(300, 0, 0)) and near(got.n2[0], Vector3(400, 0, 0))
		and not got.n1[1] and grow.wave.is_new and grow.wave.bodies == ["n1", "n2"], got)

	var shrink := Draft.predict("b1", members, 3, 1, [], false, tris)
	check("×N: Number 3 to 1 drafts the last two copies gone",
		boxes_of(shrink) == {"b2": "remove", "b3": "remove"} and not shrink.wave.is_new
		and shrink.wave.bodies == ["b2", "b3"] and not shrink.wave.tris.is_empty(), boxes_of(shrink))

	got = boxes_of(Draft.predict("b1", members, 3, 5, ["n1", "n2"], true, tris))
	check("/N: Number 3 to 5 keeps the span: copies move in and the new ones fill to its end",
		got.size() == 4 and near(got.b2[0], Vector3(50, 0, 0)) and got.b2[1] and near(got.b3[0], Vector3(100, 0, 0))
		and near(got.n1[0], Vector3(150, 0, 0)) and near(got.n2[0], Vector3(200, 0, 0)), got)

	got = boxes_of(Draft.predict("b1", members, 3, 2, [], true, tris))
	check("/N: Number 3 to 2 moves the second board to the span's end and deletes the third",
		got.size() == 2 and near(got.b2[0], Vector3(200, 0, 0)) and got.b3 == "remove", got)

	got = boxes_of(Draft.predict("b1", members, 3, 1, [], true, tris))
	check("/N: Number 3 to 1 leaves only the first board", got == {"b2": "remove", "b3": "remove"}, got)

	var shuffled := row.duplicate()
	var flipped := PackedVector3Array(row.b2)
	flipped.reverse()
	shuffled.b2 = flipped
	got = boxes_of(Draft.predict("b1", members, 3, 4, ["n1"], false,
		func(id: String) -> PackedVector3Array: return shuffled.get(id, PackedVector3Array())))
	check("A copy meshed in another vertex order still reads as one step along the row",
		got.size() == 1 and near(got.n1[0], Vector3(300, 0, 0)), got)

	# A polar row: three boards turned 30° apart about Z through the origin.
	var ring := {}
	var arm := box(Vector3(100, 0, 0))
	for i in 3: ring["p%d" % (i + 1)] = Transform3D(Basis(Vector3.BACK, deg_to_rad(30.0 * i)), Vector3.ZERO) * arm
	var ring_tris := func(id: String) -> PackedVector3Array: return ring.get(id, PackedVector3Array())
	var polar := Draft.predict("p1", ["p1", "p2", "p3"], 3, 4, ["n1"], false, ring_tris)
	var want := Draft._box(Transform3D(Basis(Vector3.BACK, deg_to_rad(90.0)), Vector3.ZERO) * arm)
	got = boxes_of(polar)
	check("×N polar: the new copy is the next turn round", got.size() == 1 and near(got.n1[0], want.position), [got, want])
	check("/N polar draws nothing: its own rule spaces it",
		Draft.predict("p1", ["p1", "p2", "p3"], 3, 4, ["n1"], true, ring_tris).is_empty())

	var quarter := {}
	for i in 3: quarter["r%d" % (i + 1)] = Transform3D(Basis(Vector3.BACK, deg_to_rad(90.0 * i)), Vector3.ZERO) * arm
	check("A turn that reaches 360° draws nothing: FreeCAD spreads the copies round the ring",
		Draft.predict("r1", ["r1", "r2", "r3"], 3, 5, ["n1", "n2"], false,
			func(id: String) -> PackedVector3Array: return quarter.get(id, PackedVector3Array())).is_empty())

	var notched := row.duplicate()
	var cut := PackedVector3Array(row.b2)
	cut.append_array(box(Vector3(110, 5, 10), Vector3(10, 10, 10)))   # a made-unique copy with a cut inside its box
	notched.b2 = cut
	var spread := Draft.predict("b1", members, 3, 5, ["n1", "n2"], true,
		func(id: String) -> PackedVector3Array: return notched.get(id, PackedVector3Array()))
	var b2_piece: Dictionary = spread.get("pieces", []).filter(func(p): return p.body_id == "b2").front() \
		if not spread.is_empty() else {}
	check("/N moves each copy's own mesh, cuts and all, and marks it moved for its exact box",
		not b2_piece.is_empty() and b2_piece.tris.size() == cut.size()
		and b2_piece.moved == {"from": "b2", "by": [-50.0, 0.0, 0.0]}, b2_piece.get("moved"))

	var full := {}
	for i in 4: full["q%d" % (i + 1)] = Transform3D(Basis(Vector3.BACK, deg_to_rad(90.0 * i)), Vector3.ZERO) * arm
	check("A closed ring reads both ways round: no draft rather than a guess",
		Draft.predict("q1", ["q1", "q2", "q3", "q4"], 4, 5, ["n1"], false,
			func(id: String) -> PackedVector3Array: return full.get(id, PackedVector3Array())).is_empty())

	var moved := row.duplicate()
	moved.b3 = box(Vector3(250, 0, 0))
	check("A copy moved off its station: no draft",
		Draft.predict("b1", members, 3, 4, ["n1"], false,
			func(id: String) -> PackedVector3Array: return moved.get(id, PackedVector3Array())).is_empty())
	check("A row whose Number counts a gap (Number 4, three boards): no draft",
		Draft.predict("b1", members, 4, 5, ["n1"], false, tris).is_empty())
	check("A row of one board has no step to repeat: no draft",
		Draft.predict("b1", ["b1"], 1, 3, ["n1", "n2"], false, tris).is_empty())
	check("A board with no mesh on screen: no draft",
		Draft.predict("b1", ["b1", "b2", "b9"], 3, 4, ["n1"], false, tris).is_empty())
	check("New ids that don't match the count: no draft",
		Draft.predict("b1", members, 3, 5, ["n1"], false, tris).is_empty())

	print("ARRAY NUMBER DRAFT TESTS: %d passed, %d failed" % [passed, failed])
	quit(1 if failed > 0 else 0)

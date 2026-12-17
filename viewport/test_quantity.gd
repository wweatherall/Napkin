extends SceneTree
## Units probe: quantity.gd (the window's twin of worker/quantity.py): kinds from arithmetic, refusals that name what
## came and what was needed, typed text read with its kind (units.gd evaluate_quantity), evaluate_length unchanged,
## and the tagged wire form that worker/op_contracts.py checks against each op's contract units.
## Run: Godot --headless --path viewport --script res://test_quantity.gd
const Q = preload("res://quantity.gd")
const Units = preload("res://units.gd")
const WorkerData := preload("res://tests/worker_data.gd")
var passed := 0
var failed := 0


func check(name: String, ok: bool, detail: Variant = null) -> void:
	if ok: passed += 1
	else: failed += 1
	print(("PASS " if ok else "FAIL ") + name + ("" if ok or detail == null else " (%s)" % str(detail)))


func _init() -> void:
	var length = Q.of(150, "length")
	var area = Q.of(10, "length").times(Q.of(20, "length"))
	check("length x length is an area", area.kind() == "area" and area.value == 200.0, area)
	check("area x length is a volume", area.times(Q.of(3, "length")).kind() == "volume")
	check("length / length is a plain number", length.over(Q.of(50, "length")).kind() == "number")
	check("length / 2 stays a length (a T345 share)", length.over(2).kind() == "length" and length.over(2).value == 75.0)
	check("a negative share flips a length and keeps it a length", length.over(-4).value == -37.5 and length.over(-4).kind() == "length")
	check("scaled() keeps the kind", length.scaled(0.5).require("length").value == 75.0)
	var sum = length.plus(area)
	check("adding an area to a length is refused", not sum.is_ok() and sum.error.contains("Can't add"), sum)
	check("a refusal stays refused through later steps", not sum.times(2).plus(1).is_ok() and sum.times(2).error == sum.error)
	var need = area.require("length", "a pull")
	check("require names what came and what was needed",
		not need.ok and need.error == "That's an area (mm²), and a pull needs a length (mm)", need)
	check("require returns the value for the right kind", length.require("length").ok and length.require("length").value == 150.0)
	check("dividing by zero is refused", not length.over(0).is_ok() and length.over(0).error == "Can't divide by 0")
	check("an unnamed dimension describes itself", Q.describe_dim(Vector2i(4, 0)) == "a value in mm⁴"
		and Q.describe_dim(Vector2i(-1, 0)) == "a value in mm⁻¹")
	check("angle is its own kind", Q.of(30, "angle").describe() == "an angle (°)"
		and not Q.of(30, "angle").require("length").ok)
	check("an unknown kind is refused", not Q.of(1, "furlong").is_ok())
	check("a non-finite value is refused", not Q.of(INF, "length").is_ok())
	check("tag writes the wire form for its own kind", length.tag("length") == {"q": 150.0, "unit": "length"})
	check("tag gives null for another kind", area.tag("length") == null)

	if not WorkerData.load_facts():
		check("the viewport receives facts from the worker's hello", false)
		quit(1)
		return
	var typed = Q.from_text("10mm * 20mm")
	check("a typed area reads as an area", typed.kind() == "area" and typed.value == 200.0, typed)
	check("... and is refused as a pull's length", not typed.require("length", "a pull").ok)
	check("a typed volume reads as a volume", Q.from_text("2mm * 3mm * 4mm").kind() == "volume")
	check("a typed length reads as a length", Q.from_text("1' 6\"").kind() == "length"
		and absf(Q.from_text("1' 6\"").value - 457.2) < 1e-9)
	check("length / length reads as a plain number", Q.from_text("600mm / 3mm").kind() == "number")
	check("a bare number reads as a plain number", Q.from_text("3").kind() == "number")
	check("what the window can't read is left for FreeCAD", not Q.from_text("2mm^2").is_ok()
		and Q.from_text("2mm^2").error.begins_with("declined"))
	check("evaluate_length still reads lengths", absf(Units.evaluate_length("1' 6 1/2\"").mm - 469.9) < 1e-9)
	check("evaluate_length still scales a bare number", absf(Units.evaluate_length("2", "in").mm - 50.8) < 1e-9)
	check("evaluate_length still hands an area to FreeCAD", Units.evaluate_length("10mm * 20mm").declined)
	check("evaluate_length still reads sqrt of an area as a length",
		absf(Units.evaluate_length("sqrt(16mm*1mm)").mm - 4.0) < 1e-9)
	check("evaluate_length keeps the sign rule", absf(Units.evaluate_length("-1' 6\"").mm + 457.2) < 1e-9)
	# Challenger round 1
	var entry = Q.length_entry("2", "in")
	check("a bare number in a length entry is a length in the default unit", entry.kind() == "length"
		and absf(entry.value - 50.8) < 1e-9, entry)
	check("a typed area in a length entry is refused naming it",
		Q.length_entry("10mm * 20mm").error == "That's an area (mm²), and a length entry needs a length (mm)")
	check("equals compares values, not objects", Q.of(1, "length").equals(Q.of(1, "length"))
		and not Q.of(1, "length").equals(Q.of(1, "area")))
	# Challenger round 3: adding 0 agrees with quantity.py
	var five = Q.of(5, "length")
	check("adding or subtracting a bare 0 keeps the length", five.plus(0).equals(five) and five.plus(0.0).equals(five)
		and five.minus(0).equals(five))
	check("a computed plain-number 0 is still a plain number", not Q.number(0).plus(five).is_ok()
		and not five.plus(Q.number(0)).is_ok() and not five.over(five).minus(1).plus(Q.of(25, "area")).is_ok())
	check("a nonzero plain number still can't be added to a length", not five.plus(1).is_ok())
	# Challenger round 5: parity with quantity.py
	check("equals reads a bare number as a plain number", Q.number(5).equals(5) and not Q.number(5).equals(INF))
	check("plus(0) makes a new quantity", not is_same(five.plus(0), five))
	check("refusals read as in quantity.py", Q.of(INF, "length").error == "a quantity needs a finite number"
		and Q.of(5, "furlong").error == "unknown kind of value 'furlong'"
		and Q.of(INF, "furlong").error == "a quantity needs a finite number")
	# Trig (William: angle is its own kind; trig moves between kinds)
	var thirty = Q.of(30, "angle")
	var side = Q.of(10, "length").times(Q.sine(thirty))
	check("a length times sin(angle) stays a length", side.kind() == "length" and absf(side.value - 5.0) < 1e-9, side)
	check("sin of a length is refused", Q.sine(Q.of(10, "length")).error == "That's a length (mm), and sin needs an angle (°)")
	check("sin of a bare number is refused (no unit, no guess)", not Q.sine(30).is_ok())
	check("atan2 of two lengths is an angle", absf(Q.arctan2(Q.of(1, "length"), Q.of(1, "length")).require("angle").value - 45.0) < 1e-9)
	check("atan2 of a length and an area is refused", not Q.arctan2(Q.of(1, "length"), Q.of(1, "area")).is_ok())
	check("asin gives an angle", absf(Q.arcsin(0.5).require("angle").value - 30.0) < 1e-9 and not Q.arcsin(2).is_ok())
	check("tan of 90° is refused", not Q.tangent(Q.of(90, "angle")).is_ok() and not Q.tangent(Q.of(-270, "angle")).is_ok())
	check("degrees and radians convert", absf(Q.of(180, "angle").radians().value - PI) < 1e-12
		and absf(Q.from_radians(PI / 2).value - 90.0) < 1e-9 and not Q.of(1, "length").radians().ok)
	# challenger round 7 (trig)
	var all_refused := true
	for d in [90.0, -90.0, 269.9999999999, 270.0000000001, 449.9999999999, 89.9999999999]:
		all_refused = all_refused and Q.tangent(Q.of(d, "angle")).error == "tan of 90° has no value"
	check("tan is refused on both sides of every 90° step", all_refused)
	check("tan of a huge angle has a value", Q.tangent(Q.of(1e300, "angle")).is_ok())
	check("asin of nan says the range", Q.arcsin(NAN).error == "asin needs a number from -1 to 1"
		and Q.arccos(NAN).error == "acos needs a number from -1 to 1")
	check("from_radians takes a plain number and refuses an angle",
		absf(Q.from_radians(Q.number(1.0)).value - 57.29577951308232) < 1e-9
		and Q.from_radians(Q.of(1, "angle")).error == "That's an angle (°), and from_radians needs a plain number"
		and Q.from_radians(true).error == "from_radians needs a plain number")
	var big := Q.of(1e16, "angle")
	check("sin, cos and tan agree on a huge angle",
		absf(Q.sine(big).value / Q.cosine(big).value - Q.tangent(big).value) < 1e-9)
	print("QUANTITY TESTS: %d passed, %d failed" % [passed, failed])
	quit(1 if failed else 0)

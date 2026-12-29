extends SceneTree
## I51/P21: pure planar arrangement cases; optionally export predictions for the FreeCAD scenario.
const Regions := preload("res://regions.gd")
const Profiles := preload("res://profiles.gd")
const Geo := preload("res://tool_geometry.gd")
var passed := 0
var failed := 0
var predictions := []

func check(label: String, condition: bool, detail = "") -> void:
	if condition: passed += 1; print("PASS ", label)
	else: failed += 1; print("FAIL ", label, " ", detail)

static func points(values: Array, n := Vector3(0, 0, 1), offset := Vector3.ZERO) -> PackedVector3Array:
	var basis := Geo.plane_basis(n)
	var result := PackedVector3Array()
	for p in values: result.append(offset + basis[0] * p[0] + basis[1] * p[1])
	return result

static func tris(polygon: PackedVector3Array, n: Vector3) -> PackedVector3Array:
	var basis := Geo.plane_basis(n); var flat := PackedVector2Array()
	for p in polygon: flat.append(Vector2(p.dot(basis[0]), p.dot(basis[1])))
	var out := PackedVector3Array()
	for i in Geometry2D.triangulate_polygon(flat): out.append(polygon[i])
	return out

static func arr(p: Vector3) -> Array: return [p.x, p.y, p.z]
static func arrays(p: PackedVector3Array) -> Array:
	var out := []
	for v in p: out.append(arr(v))
	return out

func example(label: String, segments: Array, at: Array, area: float, polygon := [[0, 0], [100, 0], [100, 100], [0, 100]], n := Vector3(0, 0, 1), offset := Vector3.ZERO, source_hole := false) -> void:
	var outline := points(polygon, n, offset)
	var source := tris(outline, n)
	if source_hole:
		# A 20x20 hole at 40..60, with four surrounding rectangular strips.
		source = PackedVector3Array()
		for box in [[[0,0],[100,0],[100,40],[0,40]], [[0,60],[100,60],[100,100],[0,100]], [[0,40],[40,40],[40,60],[0,60]], [[60,40],[100,40],[100,60],[60,60]]]:
			source.append_array(tris(points(box, n, offset), n))
	var lines := []
	for pair in segments:
		var ps := points(pair, n, offset)
		lines.append({"a": ps[0], "b": ps[1]})
	var p := points([at], n, offset)[0]
	var result := Regions.find(source, lines, n, p)
	check(label + ": area", not result.is_empty() and absf(result.get("area", 0.0) - area) < 0.15, result.get("area", "empty"))
	if result.is_empty(): return
	var lo := Vector3(INF, INF, INF); var hi := -lo
	var measured := 0.0
	for i in range(0, result.tris.size(), 3):
		measured += (result.tris[i + 1] - result.tris[i]).cross(result.tris[i + 2] - result.tris[i]).length() * 0.5
	for v in result.tris: lo = lo.min(v); hi = hi.max(v)
	check(label + ": preview stays on plane and has the same area", absf(measured - area) < 0.15 and Array(result.tris).all(func(v): return absf((v - p).dot(n)) < 0.001))
	predictions.append({"name": label, "source": arrays(outline), "source_hole": source_hole, "normal": arr(n), "point": arr(p),
		"outline": arrays(result.outline), "holes": result.holes.map(func(h): return arrays(h)), "area": result.area, "lo": arr(lo), "hi": arr(hi)})

func _arc_example() -> Dictionary:
	var n := Vector3.BACK
	var start := Vector3(850, 0, 20)
	var mid := Vector3(870, 50, 20)
	var end := Vector3(850, 100, 20)
	var facets := Profiles.arc_points(start, mid, end)
	var small := Profiles.arc_points(start * 0.1, mid * 0.1, end * 0.1)
	check("a small arc uses the circle's angular density", small.size() == 17, small.size())
	check("a larger arc of the same angle gets finer chords", facets.size() > small.size(), facets.size())
	var stock := tris(PackedVector3Array([Vector3(800, 0, 20), Vector3(900, 0, 20),
		Vector3(900, 100, 20), Vector3(800, 100, 20)]), n)
	var line := {"a": start, "b": end, "pts": facets}
	var at := Vector3(830, 50, 20)
	var left := Regions.find(stock, [line], n, at)
	var right := Regions.find(stock, [line], n, Vector3(885, 50, 20))
	var left_outline: PackedVector3Array = left.get("outline", PackedVector3Array())
	var right_outline: PackedVector3Array = right.get("outline", PackedVector3Array())
	# Reconstructing on the source plane adds Float32 translation noise in the outlines.
	check("an arc polyline splits the square into two cells", left.get("area", 0.0) > 5000.0
		and right.get("area", 0.0) < 5000.0 and absf(left.get("area", 0.0) + right.get("area", 0.0) - 10000) < 0.1)
	var shared_facets := true
	for p in facets:
		var on_left := Array(left_outline).any(func(v): return v.distance_to(p) < 0.001)
		var on_right := Array(right_outline).any(func(v): return v.distance_to(p) < 0.001)
		shared_facets = shared_facets and on_left and on_right
	check("both cell outlines follow every arc facet", shared_facets)
	var inner_start := start + Vector3(0, 0.04, 0)
	var inner_end := end - Vector3(0, 0.04, 0)
	var inner_line := {"a": inner_start, "b": inner_end, "pts": Profiles.arc_points(inner_start, mid, inner_end)}
	var unsnapped := Regions.find(stock, [inner_line], n, at)
	inner_line.merge({"snap_start": true, "snap_end": true})
	var snapped := Regions.find(stock, [inner_line], n, at)
	check("only explicitly snapped arc ends bridge the source boundary", absf(unsnapped.get("area", 0.0) - 10000) < 0.1
		and absf(snapped.get("area", 0.0) - left.get("area", 0.0)) < 2.0 and snapped.get("area", 0.0) > 5000.0)
	return {"outline": arrays(left_outline), "holes": left.get("holes", []).map(func(h): return arrays(h)),
		"normal": arr(n), "area": left.get("area", 0.0)}


func _mixed_loop_examples() -> void:
	var n := Vector3.BACK
	# 1. Ground loop of 3 lines + 1 arc (arch/tombstone): 100x80 base + semicircle r=50
	var arch_pts := Profiles.arc_points(Vector3(0, 80, 0), Vector3(50, 130, 0), Vector3(100, 80, 0))
	var arch_lines := [
		{"a": Vector3(0, 0, 0), "b": Vector3(100, 0, 0)},
		{"a": Vector3(100, 0, 0), "b": Vector3(100, 80, 0)},
		{"a": Vector3(0, 0, 0), "b": Vector3(0, 80, 0)},
		{"a": Vector3(0, 80, 0), "b": Vector3(100, 80, 0), "pts": arch_pts},
	]
	var arch_expected := 8000.0 + 0.5 * PI * 2500.0
	var arch_found := Regions.find(PackedVector3Array(), arch_lines, n, Vector3(50, 50, 0))
	var arch_all := Regions.all_faces(arch_lines, n)
	check("ground 3-line + 1-arc loop: find and all_faces match area",
		not arch_found.is_empty() and arch_all.size() == 1
		and absf(arch_found.area - arch_expected) < 15.0
		and absf(arch_all[0].area - arch_found.area) < 0.01,
		[arch_found.get("area", 0.0), arch_all.size()])

	# 2. 2-arc lens: chord 100, sagitta 20 on both sides (r=72.5)
	var top_arc := Profiles.arc_points(Vector3(0, 0, 0), Vector3(50, 20, 0), Vector3(100, 0, 0))
	var bot_arc := Profiles.arc_points(Vector3(0, 0, 0), Vector3(50, -20, 0), Vector3(100, 0, 0))
	var lens_lines := [
		{"a": Vector3(0, 0, 0), "b": Vector3(100, 0, 0), "pts": top_arc},
		{"a": Vector3(0, 0, 0), "b": Vector3(100, 0, 0), "pts": bot_arc},
	]
	var sweep := 4.0 * atan2(20.0, 50.0)
	var lens_expected := 72.5 * 72.5 * (sweep - sin(sweep))
	var lens_found := Regions.find(PackedVector3Array(), lens_lines, n, Vector3(50, 0, 0))
	var lens_all := Regions.all_faces(lens_lines, n)
	check("ground 2-arc lens: find and all_faces match area",
		not lens_found.is_empty() and lens_all.size() == 1
		and absf(lens_found.area - lens_expected) < 15.0
		and absf(lens_all[0].area - lens_found.area) < 0.01,
		[lens_found.get("area", 0.0), lens_all.size()])

	# 3. Dangling tails pruned by all_faces
	var with_tails := arch_lines + [
		{"a": Vector3(100, 0, 0), "b": Vector3(140, 0, 0)},
		{"a": Vector3(200, 0, 0), "b": Vector3(240, 40, 0)},
	]
	var tails_all := Regions.all_faces(with_tails, n)
	check("all_faces prunes dangling tails and floating segments",
		tails_all.size() == 1 and absf(tails_all[0].area - arch_all[0].area) < 0.01, tails_all.size())

	# 4. Outer loop with inner mixed-loop hole: all_faces does not double-fill
	var outer := [
		{"a": Vector3(0, 0, 0), "b": Vector3(120, 0, 0)},
		{"a": Vector3(120, 0, 0), "b": Vector3(120, 120, 0)},
		{"a": Vector3(120, 120, 0), "b": Vector3(0, 120, 0)},
		{"a": Vector3(0, 120, 0), "b": Vector3(0, 0, 0)},
	]
	var inner_arc := Profiles.arc_points(Vector3(40, 30, 0), Vector3(70, 60, 0), Vector3(40, 90, 0))
	var inner := [
		{"a": Vector3(40, 30, 0), "b": Vector3(40, 90, 0)},
		{"a": Vector3(40, 30, 0), "b": Vector3(40, 90, 0), "pts": inner_arc},
	]
	var nested_lines := outer + inner
	var ring_found := Regions.find(PackedVector3Array(), nested_lines, n, Vector3(15, 15, 0))
	var hole_found := Regions.find(PackedVector3Array(), nested_lines, n, Vector3(50, 60, 0))
	var nested_all := Regions.all_faces(nested_lines, n)
	var total_area := 0.0
	for f in nested_all: total_area += f.area
	var inner_expected := 0.5 * PI * 900.0
	check("nested mixed loop: find isolates ring with hole and all_faces avoids double-fill",
		ring_found.get("holes", []).size() == 1
		and absf(ring_found.get("area", 0.0) - (14400.0 - inner_expected)) < 10.0
		and absf(hole_found.get("area", 0.0) - inner_expected) < 10.0
		and nested_all.size() == 2 and absf(total_area - 14400.0) < 0.05,
		[ring_found.get("area", 0.0), hole_found.get("area", 0.0), total_area, nested_all.size()])


static func _circle_line(cx: float, cy: float, r: float, sides := 64) -> Dictionary:
	var pts := PackedVector3Array()
	for i in sides + 1:
		var a := TAU * float(i % sides) / float(sides)
		pts.append(Vector3(cx + cos(a) * r, cy + sin(a) * r, 0.0))
	return {"a": pts[0], "b": pts[pts.size() - 1], "pts": pts}


func _touching_and_many_circle_examples() -> void:
	var n := Vector3.BACK
	var face := tris(points([[0, 0], [600, 0], [600, 400], [0, 400]]), n)
	# 1. Shapes just touching along x- and y-aligned box boundaries (exact and within EPS).
	var left_sq := [
		{"a": Vector3(10, 10, 0), "b": Vector3(50, 10, 0)},
		{"a": Vector3(50, 10, 0), "b": Vector3(50, 50, 0)},
		{"a": Vector3(50, 50, 0), "b": Vector3(10, 50, 0)},
		{"a": Vector3(10, 50, 0), "b": Vector3(10, 10, 0)},
	]
	for dx in [0.0, 0.0004]:
		var right_sq := [
			{"a": Vector3(50 + dx, 10, 0), "b": Vector3(90, 10, 0)},
			{"a": Vector3(90, 10, 0), "b": Vector3(90, 50, 0)},
			{"a": Vector3(90, 50, 0), "b": Vector3(50 + dx, 50, 0)},
			{"a": Vector3(50 + dx, 50, 0), "b": Vector3(50 + dx, 10, 0)},
		]
		var all_sq := Regions.all_faces(left_sq + right_sq, n)
		var f_l := Regions.find(face, left_sq + right_sq, n, Vector3(30, 30, 0))
		var f_r := Regions.find(face, left_sq + right_sq, n, Vector3(70, 30, 0))
		check("touching squares (dx=%.4f): both cells kept in all_faces and find" % dx,
			all_sq.size() == 2 and absf(f_l.get("area", 0.0) - 1600.0) < 0.1 and absf(f_r.get("area", 0.0) - 1600.0) < 0.1,
			[all_sq.size(), f_l.get("area", 0.0), f_r.get("area", 0.0)])
	# Two circles tangent at (50, 50), exact and separated by 0.0004 mm (within EPS), plus a third touching vertically.
	for gap in [0.0, 0.0004]:
		var touch_circles := [
			_circle_line(30.0, 50.0, 20.0, 64),
			_circle_line(70.0 + gap, 50.0, 20.0, 64),
			_circle_line(30.0, 90.0 + gap, 20.0, 64),
		]
		var expected_one := 64.0 * 400.0 * sin(TAU / 64.0) * 0.5
		var tc_all := Regions.all_faces(touch_circles, n)
		var tc_a := Regions.find(face, touch_circles, n, Vector3(30.0, 50.0, 0.0))
		var tc_b := Regions.find(face, touch_circles, n, Vector3(70.0 + gap, 50.0, 0.0))
		var tc_c := Regions.find(face, touch_circles, n, Vector3(30.0, 90.0 + gap, 0.0))
		check("tangent circles (gap=%.4f): all three cells kept with exact area" % gap,
			tc_all.size() == 3
			and absf(tc_a.get("area", 0.0) - expected_one) < 0.1
			and absf(tc_b.get("area", 0.0) - expected_one) < 0.1
			and absf(tc_c.get("area", 0.0) - expected_one) < 0.1,
			[tc_all.size(), tc_a.get("area", 0.0), tc_b.get("area", 0.0), tc_c.get("area", 0.0)])
	# 2. 10 and 20 circles on a face (separate and overlapping).
	var circle_area := 64.0 * 22.0 * 22.0 * sin(TAU / 64.0) * 0.5
	for count: int in [10, 20]:
		var rows := 2 if count == 10 else 4
		var cols: int = count / rows
		var sep := []
		var ovl := []
		for row in rows:
			for col in cols:
				sep.append(_circle_line(60.0 + col * 55.0, 60.0 + row * 55.0, 22.0, 64))
				ovl.append(_circle_line(60.0 + col * 35.0, 60.0 + row * 35.0, 25.0, 64))
		var sep_all := Regions.all_faces(sep, n)
		var sep_outer := Regions.find(face, sep, n, Vector3(5.0, 5.0, 0.0))
		var sep_total := 0.0
		for f in sep_all: sep_total += float(f.area)
		check("%d separate circles on a face: all_faces and outer find match exact area" % count,
			sep_all.size() == count and sep_outer.get("holes", []).size() == count
			and absf(sep_total - count * circle_area) < 0.5
			and absf(sep_outer.get("area", 0.0) - (240000.0 - count * circle_area)) < 0.5,
			[sep_all.size(), sep_outer.get("holes", []).size(), sep_total, sep_outer.get("area", 0.0)])
		var ovl_all := Regions.all_faces(ovl, n)
		var ovl_cell := Regions.find(face, ovl, n, Vector3(60.0, 60.0, 0.0))
		var want_cells := 43 if count == 10 else 110
		check("%d overlapping circles on a face: all_faces and inner find keep every cell" % count,
			ovl_all.size() == want_cells and ovl_cell.get("area", 0.0) > 100.0,
			[ovl_all.size(), ovl_cell.get("area", 0.0)])


func _round_wedge_examples() -> void:
	# H893: two arcs on a round face (r=12.7) whose rim ends sit 0.092 mm inside the true circle.
	var n := Vector3.BACK
	var r := 12.7
	var rim_poly := []
	for i in 64: rim_poly.append([r * cos(TAU * i / 64.0), r * sin(TAU * i / 64.0)])
	var disk := tris(points(rim_poly, n, Vector3(0, 0, 30)), n)
	var disk_area := 64.0 * r * r * sin(TAU / 64.0) * 0.5
	var c := Vector3(0.0, 0.0, 30.0)
	var e1 := Vector3(5.851, 11.168, 30.0)
	var m1 := Vector3(7.018, 3.44, 30.0)
	var e2 := Vector3(10.409, -7.114, 30.0)
	var m2 := Vector3(3.684, -5.781, 30.0)
	var a1 := {"a": c, "b": e1, "pts": Profiles.arc_points(c, m1, e1), "snap_start": false, "snap_end": true}
	var a2 := {"a": c, "b": e2, "pts": Profiles.arc_points(c, m2, e2), "snap_start": true, "snap_end": true}
	var at := Vector3(7.913, -2.523, 30.0)
	var wedge := Regions.find(disk, [a1, a2], n, at)
	check("H893: snapped arcs within snap_gap split a round face into a wedge",
		not wedge.is_empty() and wedge.area > 110.0 and wedge.area < 125.0, wedge.get("area", "empty"))
	var unsnapped := Regions.find(disk, [a1.merged({"snap_end": false}, true), a2.merged({"snap_end": false}, true)], n, at)
	check("H893: unsnapped arcs 0.092 mm short leave the round face unsplit",
		absf(unsnapped.get("area", 0.0) - disk_area) < 0.2, [unsnapped.get("area", 0.0), disk_area])
	var short_e1 := Vector3(5.851, 11.168, 30.0) * (12.45 / 12.608)
	short_e1.z = 30.0
	var short_a1 := {"a": c, "b": short_e1, "pts": Profiles.arc_points(c, m1, short_e1), "snap_start": false, "snap_end": true}
	var too_short := Regions.find(disk, [short_a1, a2], n, at)
	check("H893: snapped arc stopping > 0.1 mm short leaves the round face unsplit",
		absf(too_short.get("area", 0.0) - disk_area) < 0.2, [too_short.get("area", 0.0), disk_area])
	# Circle drawn over a round rim still isolates the overlap lens.
	var over_pts := PackedVector3Array()
	for i in 65:
		var th := TAU * float(i % 64) / 64.0
		over_pts.append(Vector3(r + 5.0 * cos(th), 5.0 * sin(th), 30.0))
	var lens := Regions.find(disk, [{"a": over_pts[0], "b": over_pts[64], "pts": over_pts}], n, Vector3(10.0, 0.0, 30.0))
	check("H893: circle drawn over a round rim isolates the lens",
		lens.get("area", 0.0) > 30.0 and lens.get("area", 0.0) < 42.0, lens.get("area", "empty"))


func _init() -> void:
	example("unsplit face", [], [20, 20], 10000)
	example("one crossing line left", [[[50, 0], [50, 100]]], [20, 20], 5000)
	example("one crossing line right", [[[50, 0], [50, 100]]], [80, 20], 5000)
	example("crossing lines", [[[50, 0], [50, 100]], [[0, 50], [100, 50]]], [20, 20], 2500)
	example("diagonal through corners", [[[0, 0], [100, 100]]], [80, 20], 5000)
	example("line stops partway", [[[50, 0], [50, 60]]], [20, 20], 10000)
	example("floating segment", [[[30, 30], [70, 70]]], [20, 20], 10000)
	example("two lines meeting at edge", [[[0, 0], [50, 100]], [[100, 0], [50, 100]]], [50, 40], 5000)
	example("two lines meeting inside", [[[0, 50], [50, 50]], [[50, 50], [100, 50]]], [20, 20], 5000)
	example("T junction", [[[50, 0], [50, 100]], [[0, 50], [50, 50]]], [20, 20], 2500)
	example("overlapping duplicate line", [[[50, 0], [50, 100]], [[50, 20], [50, 80]]], [20, 20], 5000)
	example("reversed duplicate", [[[50, 0], [50, 100]], [[50, 100], [50, 0]]], [20, 20], 5000)
	example("near overlapping within tolerance", [[[50, 0], [50, 100]], [[50.0004, 20], [50.0004, 80]]], [20, 20], 5000)
	example("endpoint within tolerance", [[[50, 0.0004], [50, 99.9996]]], [20, 20], 5000)
	example("endpoint outside tolerance stays dangling", [[[50, 0.01], [50, 99.99]]], [20, 20], 10000)
	example("line extends beyond face", [[[50, -50], [50, 150]]], [20, 20], 5000)
	var loop := [[[30, 30], [70, 30]], [[70, 30], [70, 70]], [[70, 70], [30, 70]], [[30, 70], [30, 30]]]
	example("closed island inside", loop, [50, 50], 1600)
	example("closed island outside has hole", loop, [20, 20], 8400)
	example("island with dangling bridge", loop + [[[0, 30], [30, 30]]], [20, 20], 8400)
	var small_loops := []
	for x in [15, 55]:
		var ps := [[x,30], [x+20,30], [x+20,50], [x,50]]
		for i in 4: small_loops.append([ps[i], ps[(i+1)%4]])
	example("two holes sharing a bridge ray", small_loops, [5,5], 9200)
	example("narrow distinct parallel lines", [[[50,0],[50,100]], [[50.01,0],[50.01,100]]], [50.005,50], 1.0)
	example("self crossing closed chain", [[[20,20],[80,80]], [[80,80],[20,80]], [[20,80],[80,20]], [[80,20],[20,20]]], [50,30], 900)
	example("face with existing hole", [], [20, 20], 9600, [[0,0],[100,0],[100,100],[0,100]], Vector3(0,0,1), Vector3.ZERO, true)
	example("concave outline", [[[40, 0], [40, 40]]], [20, 20], 4000, [[0,0],[100,0],[100,40],[40,40],[40,100],[0,100]])
	example("tilted normal", [[[50, 0], [50, 100]]], [20, 20], 5000, [[0,0],[100,0],[100,100],[0,100]], Vector3(1,2,3).normalized(), Vector3(700,300,200))
	example("reversed normal", [[[50, 0], [50, 100]]], [20, 20], 5000, [[0,0],[100,0],[100,100],[0,100]], Vector3(0,0,-1))
	var circle := []
	for i in 64: circle.append([50*cos(TAU*i/64), 50*sin(TAU*i/64)])
	example("circular boundary split", [[[0,-50],[0,50]]], [-20,0], 64*2500*sin(TAU/64)/4, circle, Vector3(0,0,1), Vector3(800,0,20))
	if not predictions.is_empty(): predictions.back()["circle_radius"] = 50
	var sq := tris(points([[0,0],[100,0],[100,100],[0,100]]), Vector3(0,0,1))
	var noisy: Dictionary = Regions.find(sq, [{"a":Vector3(50,0,0), "b":Vector3(50,100,0)}], Vector3(0,0,1), Vector3(20,20,0.0001))
	var snapped_edge: Dictionary = Regions.find(sq, [{"a":Vector3(50,0.02,0), "b":Vector3(50,99.98,0), "snap_start":true, "snap_end":true}], Vector3(0,0,1), Vector3(20,20,0))
	check("explicit curved-edge snaps bridge display tessellation only", absf(snapped_edge.get("area",0) - 5000) < 0.01)
	check("physics hit noise never moves the actual region plane", not noisy.is_empty() and Array(noisy.outline).all(func(p): return p.z == 0))
	check("outside face has no region", Regions.find(sq, [], Vector3(0,0,1), Vector3(200,200,0)).is_empty())
	check("off-plane lines do not divide face", absf(Regions.find(sq, [{"a":Vector3(50,0,1), "b":Vector3(50,100,1)}], Vector3(0,0,1), Vector3(20,20,0)).get("area",0) - 10000) < 0.01)
	var free := []
	for pair in loop:
		var ps := points(pair); free.append({"a":ps[0], "b":ps[1]})
	check("independent loose segments close into a free region", absf(Regions.find(PackedVector3Array(), free, Vector3(0,0,1), Vector3(50,50,0)).get("area",0) - 1600) < 0.01)
	var gap := Vector3(0, -0.0004, 0)
	free[0] = {"a": free[0].a + gap, "b": free[0].b + gap}
	var opposite_edge := points([[50, 70]])[0]
	check("a ground loop within endpoint tolerance keeps its fill and boundary",
		Regions.all_faces(free, Vector3.BACK).size() == 1
		and not Regions.find(PackedVector3Array(), free, Vector3.BACK, opposite_edge, true).is_empty())
	gap = Vector3(0, -0.01, 0)
	free[0] = {"a": free[0].a + gap, "b": free[0].b + gap}
	check("a gap outside endpoint tolerance removes the ground loop fill and boundary",
		Regions.all_faces(free, Vector3.BACK).is_empty()
		and Regions.find(PackedVector3Array(), free, Vector3.BACK, opposite_edge, true).is_empty())
	var divider := {"a": Vector3(50, 0, 0), "b": Vector3(50, 100, 0)}
	check("a drawing joined to the stock boundary can bound a pushable face",
		not Regions.find(sq, [divider], Vector3.BACK, Vector3(50, 50, 0), true).is_empty())
	divider.b = Vector3(50, 60, 0)
	check("a dangling drawing does not borrow the surrounding stock fill",
		Regions.find(sq, [divider], Vector3.BACK, Vector3(50, 30, 0), true).is_empty())
	_mixed_loop_examples()
	_touching_and_many_circle_examples()
	_round_wedge_examples()
	var arc_prediction := _arc_example()
	for arg in OS.get_cmdline_user_args():
		if arg.begins_with("--arc-output="):
			var f := FileAccess.open(arg.trim_prefix("--arc-output="), FileAccess.WRITE)
			f.store_string(JSON.stringify(arc_prediction))
		if arg.begins_with("--regions-output="):
			var f := FileAccess.open(arg.trim_prefix("--regions-output="), FileAccess.WRITE)
			f.store_string(JSON.stringify(predictions))
	print("REGION TESTS: %d passed, %d failed" % [passed, failed])
	quit(1 if failed else 0)

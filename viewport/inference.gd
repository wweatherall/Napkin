extends RefCounted
## The one snapping and inference engine every tool uses (T4, Q16): what's under the cursor (pick), point snaps
## (see SNAP_PRIORITY), axis inference with hysteresis, and moves along an axis
## or across a plane. Model space (Z-up mm) in and out.
##
## Never references Main; inputs (camera, physics world, read-only presenter caches, selection `is_hidden`, grid toggle)
## are wired once by Main. Owns built-in snap/grid constants and live preference static vars (`grid`, `snap_px`,
## `edge_px`, `infer_deg`, `release_deg`).
## Entry points: pick, snap, snap_point, edge_or_point, on_grid, on_curved_grid, point, axis, axis_dest, plane_dest, ray, project.

##
## Its inputs are explicit (T88 step 0), wired once by main.gd: the camera, the physics world, the presenter's
## geometry caches (read only: body_verts, body_edges, rects), selection's is_hidden and the grid toggle. It holds
## no reference to main.gd. The grid and snap settings are its own constants (main.gd keeps the old names).

const PreferenceDefaults := preload("res://preferences.gd").DEFAULTS["tuning"]
const Profiles := preload("res://profiles.gd")
const Geo := preload("res://tool_geometry.gd")
const Grid := preload("res://grid.gd")
const Guides := preload("res://guides.gd")
const GRID := PreferenceDefaults["GRID"]
const SNAP_PT := PreferenceDefaults["SNAP_PT"]
const EDGE_PT := PreferenceDefaults["EDGE_PT"]
const SNAP_PX := SNAP_PT
const EDGE_PX := EDGE_PT
const INFER_DEG := PreferenceDefaults["INFER_DEG"]
const RELEASE_DEG := PreferenceDefaults["RELEASE_DEG"]
const SNAP_PRIORITY := {
	"endpoint": 0,
	"midpoint": 1,
	"top": 1,                     # a ball's (H861): before its centre, which can lie right behind it
	"centre": 2,
	"bottom": 2,
	"guide crossing": 3,
	"intersection": 3,
	"on edge": 4,
	"on guide": 6,
	"grid": 7,
}
const CROSSING_TOL := 0.002     # mm: only intersecting geometry, with room for mesh/ray roundoff
const GRID_CATCH := 1.0 / 3.0   # tunable: How close, as a fraction of the grid step, a point must be to a grid line to snap to it. (T393)
const CURVED_GRID_FROM := "middle"  # tunable: where s is counted from on an open curved face: "middle" (the middle of the curve, T401) or "edge" (the worker's frame start)
const CURVED_TOL := 0.5         # mm: how far off a curved face's profile a point may sit and still be on that face
const NO_SNAP_KEY := KEY_J      # held: no inference snapping at all (T393; Napkin's own, SketchUp has no grid)
const PLANE_TOL := 0.5          # mm: how far off a plane a point may sit and still count as on it
static var grid := GRID         # mm, the snap step in use: what the grid shows, or the GRID preference (H439)
static var grid_shown := GRID   # the grid step visible at the current zoom
static var grid_pref := GRID    # the GRID preference (I63): other than the built-in 10 mm, it fixes the step
static var grid_pinned := 0.0   # test hook (P02): a section can pin a step; 0 follows the grid
static var cylinder_even := true   # view.cylinder_grid (H805): an even number of steps round a whole cylinder
static var snap_pt := SNAP_PT
static var edge_pt := EDGE_PT
static var line_scale := 1.0   # physical pixels per point (main sets it)
static func px(points: float) -> float:
	"""A distance in points as physical viewport pixels: what every point-valued preference is measured with (H682)."""
	return points * line_scale
static func pt(pixels: float) -> float:
	return pixels / maxf(line_scale, 1.0)
static var snap_px: float:
	get: return snap_pt * line_scale
	set(v): snap_pt = v / maxf(line_scale, 1.0)
static var edge_px: float:
	get: return edge_pt * line_scale
	set(v): edge_pt = v / maxf(line_scale, 1.0)
static var infer_deg := INFER_DEG
static var release_deg := RELEASE_DEG
## The closer the view is to square on to one of the three planes, the more a free move is a move on that plane (I173).
## The ground gives way to the upright plane you face once it's seen at under GROUND_EDGE_DEG, and comes back a little above
## that; an axis pointing away from you gets harder to catch, and can't be caught at all within AXIS_AWAY_DEG of straight
## away. Nor can a point far along an edge that runs away from you. `-- --ground-moves` turns it off, to compare.
static var view_planes := not OS.get_cmdline_user_args().has("--ground-moves")
const GROUND_EDGE_DEG := 20.0
const GROUND_BACK_DEG := 24.0
const AXIS_AWAY_DEG := 20.0
const AXIS_CLEAR_DEG := 40.0
const EDGE_AWAY_DEG := 10.0       # a board's own edge, which has an end
# live values (I63, preferences.gd) above; the constants stay the built-in defaults
var cam: Camera3D
var world: World3D                                  # the physics world the boards' collisions are in
var pres                                            # presenter.gd: body_verts, body_edges, rects (read only)
var sel                                             # selection.gd: is_hidden
var frames                                          # frame_meter.gd: what snapping costs a frame (H803)
var grid_enabled: Callable = func() -> bool: return true    # the window's grid toggle
var snap_held: Callable = func() -> bool: return Input.is_key_pressed(NO_SNAP_KEY)   # the held "no snapping" key
var _box_cache := {}                                # bid -> {"verts": PackedVector3Array, "edges": PackedVector3Array, "box": AABB}
var _ball_cache := {}           # bid -> {tris, ball}: `ball_of` is asked on every pointer move
var _curved_cache := {}                             # bid -> {"segs": PackedVector3Array, "curved": Dictionary}


static func show_grid_step(mm: float) -> void:
	"""The grid's zoom update gives the step of the grid lines you can see now (H439)."""
	grid_shown = mm
	_settle_grid()


static func set_grid_pref(mm: float) -> void:
	"""The GRID preference (I63). The built-in 10 mm means follow the grid you see; any other value fixes the step."""
	grid_pref = mm
	_settle_grid()


static func pin_grid(mm: float) -> void:
	"""Tests only (P02): the snap step in place of the grid shown (a GRID preference still wins); 0 follows again."""
	grid_pinned = mm
	_settle_grid()


static func _settle_grid() -> void:
	if not is_equal_approx(grid_pref, GRID): grid = grid_pref
	elif grid_pinned > 0.0: grid = grid_pinned
	else: grid = grid_shown


func pick_board(screen: Vector2) -> Dictionary:
	return pick(screen, false)


func pick(screen: Vector2, with_profiles := true) -> Dictionary:
	var o := cam.project_ray_origin(screen)
	var d := cam.project_ray_normal(screen)
	var space := world.direct_space_state
	var r := _nearest_hit(space, o, d, 1)
	var r2 := _nearest_hit(space, o, d, 2) if with_profiles else {}
	if not r2.is_empty() and (r.is_empty() or o.distance_to(r2["position"]) <= o.distance_to(r["position"]) + 0.002):
		r = r2   # a rectangle drawn on a face wins over the face itself
	if not r.is_empty():
		var n: Vector3 = r["normal"]
		if n.dot(d) > 0: n = -n                      # face toward the camera = outward
		var col: Object = r["collider"]
		var res := {"hit": true, "point": Geo.g2m(r["position"]), "normal": Geo.clean_normal(Geo.n_g2m(n)),
					"body": String(col.get_meta("body_id", "")), "rect": String(col.get_meta("rect_id", ""))}
		if res["body"] != "": res["tri"] = int(r.get("face_index", -1))      # its triangle, in body_tris' order
		if res["rect"] != "":
			res["normal"] = pres.profiles.rects[res["rect"]]["n"]
		return res
	if absf(d.y) > 1e-6:
		var t := -o.y / d.y
		if t > 0:
			return {"hit": true, "point": Geo.g2m(o + d * t), "normal": Vector3(0, 0, 1), "body": "", "rect": "", "ground": true}
	return {"hit": false}


func _nearest_hit(space: PhysicsDirectSpaceState3D, o: Vector3, d: Vector3, mask: int) -> Dictionary:
	"""The nearest hit along the ray. With back faces on, a trimesh's ray can answer with a face farther
	along (the bottom through the top, H344): cast again, ending just short of each answer, until nothing nearer.
	On an outline's corner or edge that can be the back of a hidden face, as near as the ones you see: then one of
	those is taken, looked for 0.01 mm to each side too, because rounding can miss them (H788)."""
	var best := {}
	var reach := 100.0
	for i in 8:
		var q := PhysicsRayQueryParameters3D.create(o, o + d * reach, mask)
		q.hit_back_faces = true
		var r := space.intersect_ray(q)
		if r.is_empty(): break
		best = r
		reach = o.distance_to(r["position"]) - 1e-5
		if reach <= 0.0: break
	if best.is_empty() or not _is_back(best, d): return best
	var u := d.cross(Vector3.UP if absf(d.y) < 0.9 else Vector3.RIGHT).normalized() * 1e-5
	var v := d.cross(u)
	var along := d * (o.distance_to(best["position"]) + 5e-5)
	for shift in [Vector3.ZERO, u, -u, v, -v]:
		var seen := PhysicsRayQueryParameters3D.create(o + shift, o + shift + along, mask)
		seen.hit_back_faces = false
		var front := space.intersect_ray(seen)
		if not front.is_empty(): return front
	return best


static func _is_back(r: Dictionary, d: Vector3) -> bool:
	"""Whether a ray along `d` hit a face from inside the board (its corners run clockwise seen from outside)."""
	var corners: PackedVector3Array = r["collider"].get_meta("faces", PackedVector3Array())
	var i: int = int(r.get("face_index", -1)) * 3
	if i < 0 or i + 2 >= corners.size(): return false
	var out: Vector3 = (corners[i + 2] - corners[i]).cross(corners[i + 1] - corners[i])
	return (r["collider"].global_transform.basis * out).dot(d) > 0.0


func drawing_hit(screen: Vector2, hit: Dictionary) -> Dictionary:
	"""A profile face or a visible loose edge near the cursor, including drawings shown through wood (H900)."""
	var best := {}
	var distance := minf(snap_px, 6.0)
	var in_wood: Variant = pres.get("in_wood")
	var showing_wood: bool = in_wood != null and in_wood.showing
	for id in pres.profiles.loose_lines:
		if not sel.in_context(id) or sel.is_hidden(id): continue
		var drawing: Dictionary = pres.profiles.drawing(id)
		var segments: PackedVector3Array = drawing.segments
		var through: String = in_wood.board_of(id) if showing_wood else ""
		for i in range(0, segments.size(), 2):
			var a := project(segments[i])
			var b := project(segments[i + 1])
			if a.behind or b.behind: continue
			var near := Geometry2D.get_closest_point_to_segment(screen, a.screen, b.screen)
			var d := near.distance_to(screen)
			if d >= distance: continue
			var ray_at_edge := ray(near)
			var point := closest_on_segment_to_ray(segments[i], segments[i + 1], ray_at_edge.origin, ray_at_edge.direction)
			if not _visible(point, through): continue
			distance = d
			best = {"hit": true, "body": id, "rect": "", "point": point, "normal": drawing.normal}
	if not best.is_empty(): return best
	var id: String = hit.get("rect", "")
	if id != "" and not pres.profiles.loose_lines.has(id) and sel.in_context(id) and not sel.is_hidden(id):
		best = hit.duplicate()
		best.body = id
		return best
	if showing_wood:
		var pointer := ray(screen)
		for rid in pres.profiles.rects:
			if pres.profiles.loose_lines.has(rid) or not sel.in_context(rid) or sel.is_hidden(rid): continue
			var through: String = in_wood.board_of(rid)
			if through == "": continue
			var profile: Dictionary = pres.profiles.rects[rid]
			var tris: PackedVector3Array = profile.tris
			for i in range(0, tris.size(), 3):
				var pt: Variant = Geometry3D.ray_intersects_triangle(pointer.origin, pointer.direction, tris[i], tris[i + 1], tris[i + 2])
				if pt != null and _visible(pt, through):
					return {"hit": true, "body": rid, "rect": rid, "point": pt, "normal": profile.n}
			var outline: PackedVector3Array = pres.profiles.outline(rid)
			for i in range(0, outline.size(), 2):
				var a := project(outline[i]); var b := project(outline[i + 1])
				if a.behind or b.behind: continue
				var near := Geometry2D.get_closest_point_to_segment(screen, a.screen, b.screen)
				var d := near.distance_to(screen)
				if d >= distance: continue
				var ray_at_edge := ray(near)
				var point := closest_on_segment_to_ray(outline[i], outline[i + 1], ray_at_edge.origin, ray_at_edge.direction)
				if not _visible(point, through): continue
				distance = d
				best = {"hit": true, "body": rid, "rect": rid, "point": point, "normal": profile.n}
	return best


func _surface_step(p: Dictionary) -> float:
	"""Keep the face overlay and its candidates on the same step, even if the snap moves the point in depth."""
	if p.get("body", "") == "" or grid_pinned > 0.0 or not is_equal_approx(grid_pref, GRID): return grid
	if pres == null or pres.get("grid") == null or cam == null or not cam.is_inside_tree(): return grid
	var depth := (Geo.m2g(p.point) - cam.global_position).dot(-cam.global_transform.basis.z)
	p["grid_step"] = pres.grid.surface_step(depth, grid)
	return p.grid_step


## The step a point on `on`'s face (or, "", off every board) snaps by.
func step_at(point: Vector3, on: String) -> float:
	return _surface_step({"body": on, "point": point})


func snap(p: Dictionary, screen: Vector2) -> Dictionary:
	if frames != null: frames.start("snap")
	var out := _snap(p, screen)
	if frames != null: frames.stop("snap")
	return out


func _snap(p: Dictionary, screen: Vector2) -> Dictionary:
	"""Snap on the picked face or drawing plane using one screen-space scorer across all visible providers.
	Visible guides can also be picked against open space."""
	if snap_held.call(): return p
	var picked: bool = p.get("hit", false)
	var guides: Array[Dictionary] = pres.guide_layer.visible_guides() if pres != null and pres.get("guide_layer") != null else []
	if not picked and guides.is_empty(): return p
	var plane := {"n": p.normal, "p": p.point} if picked else {}
	var curved: bool = picked and str(p.get("body", "")) != "" and _is_curved_face(p, screen)
	var step := _surface_step(p) if picked and _grid_on() else grid
	var grid_on: bool = picked and _grid_on() and (pres == null or pres.get("grid") == null or pres.grid.is_grid_visible(p.get("ground", false)))
	var cands := _collect_point_candidates(screen, "", plane, true, {}, p.get("ground", not picked), curved, step, grid_on)
	if grid_on:
		cands.append_array(_collect_grid_candidates(p, step))
	var winner := _score_candidates(cands, screen, true)
	if winner.is_empty(): return p
	if winner.get("curved_edge", false):
		var flat_n: Variant = _flat_face_normal_near(winner["point"], winner["edge_direction"])
		if flat_n != null: p["normal"] = flat_n
	if not picked:
		if winner.get("body", "") != "": return p
		p = {"hit": true, "normal": Vector3.BACK, "body": "", "rect": ""}
	if p.get("ground", not picked) and winner.has("edge_body") and pres.body_edges.has(winner.edge_body):
		# A guide reaches the rim of a face just outside its silhouette. Follow it a few
		# pixels back onto that face to recover the drawing plane lost by the ground pick.
		var support := _beside_crossing(winner)
		if not support.is_empty(): p = support
	p["point"] = winner["point"]; p["snap"] = winner["kind"]
	if winner.has("guide_direction"): p["guide_direction"] = winner.guide_direction
	if winner.has("edge_direction"): p["edge_direction"] = winner["edge_direction"]
	return p


func _beside_crossing(crossing: Dictionary) -> Dictionary:
	var at: Vector3 = crossing.point
	var here := project(at)
	var there := project(at + crossing.along)
	if here.behind or there.behind: return {}
	var way: Vector2 = (there.screen - here.screen).normalized()
	for side in [-1.0, 1.0]:
		var hit := pick_board(here.screen + way * (side * 2.0))
		if hit.get("body", "") != crossing.edge_body: continue
		if absf(hit.normal.dot(crossing.along)) > 0.001: continue
		if absf(hit.normal.dot(hit.point - at)) <= CROSSING_TOL: return hit
	return {}


func on_grid(p: Dictionary) -> Dictionary:
	"""A point on a plane put on the grid along that plane (when grid snap is on); no point snaps."""
	if not _grid_on() or (pres != null and pres.get("grid") != null and not pres.grid.is_grid_visible(p.get("ground", false))): return p
	return _snap_grid_cands(p, _collect_grid_candidates(p, _surface_step(p)))


# ---------------- the grid on a curved face (H627, T400, docs/proposals/T392-curved-face-grid.md) ----------------
# A face ruled by a straight direction (cylinder, extruded curve) has two real lengths: s along its profile, t along the
# extrusion. The worker's `face_grid` frame is {profile: PackedVector3Array, cum: PackedFloat64Array (arc length at each
# point), t_dir: Vector3, length_s, length_t, closed, round}: the point (s, t) is profile(s) + t_dir * t. Lines in t are
# the multiples of the grid step from the edge; lines in s follow `curved_rule`, which the snap and the drawing share.

static func curved_origin(frame: Dictionary) -> float:
	"""The s the grid counts from: a closed curve's start (on a model axis), else the middle of the curve or the board's
	edge (CURVED_GRID_FROM)."""
	if frame.get("closed", false) or CURVED_GRID_FROM != "middle": return 0.0
	return float(frame.length_s) * 0.5


static func curved_rule(frame: Dictionary, step: float, ground: float) -> Dictionary:
	"""Where the grid lines along s lie: {origin, step, wraps}, lines at origin + k * step. An open curve: the normal
	`step` from curved_origin. A closed one: a whole even number of equal steps (H805), so nothing is short. Round a
	circle of diameter d the half way, pi*r, has as many steps as d has on the `ground` grid; another closed curve's half
	way is cut nearest the ground step. With view.cylinder_grid on Normal units a circle keeps `step`, counted both ways."""
	var closed: bool = frame.get("closed", false)
	var is_round: bool = frame.get("round", false)
	if closed and (cylinder_even or not is_round):
		var half := float(frame.length_s) * 0.5
		var across := half * 2.0 / PI if is_round else half      # a circle's diameter; else half way round
		return {"origin": 0.0, "step": half / maxi(1, roundi(across / ground)), "wraps": true}
	return {"origin": curved_origin(frame), "step": step, "wraps": false}


static func curved_line(frame: Dictionary, rule: Dictionary, s: float) -> Dictionary:
	"""The grid line nearest arc length s -> {s: where it is, off: how far s is from it}."""
	var u := s - float(rule.origin)
	var closed: bool = frame.get("closed", false)
	if closed: u = wrapf(u, -frame.length_s * 0.5, frame.length_s * 0.5)
	var k := roundf(u / rule.step)
	if closed and not rule.wraps and absf(k * rule.step) > frame.length_s * 0.5 + 1e-9: k -= signf(k)
	var at: float = rule.origin + k * rule.step
	return {"s": fposmod(at, frame.length_s) if closed else clampf(at, 0.0, frame.length_s), "off": absf(u - k * rule.step)}


static func curved_point(frame: Dictionary, s: float, t: float) -> Vector3:
	"""The model point at arc length s and extrusion distance t (s goes round again on a closed curve)."""
	if frame.get("closed", false): s = fposmod(s, frame.length_s)
	var cum: PackedFloat64Array = frame.cum
	var i := clampi(cum.bsearch(s) - 1, 0, cum.size() - 2)
	var span := cum[i + 1] - cum[i]
	var u := clampf((s - cum[i]) / span, 0.0, 1.0) if span > 0.0 else 0.0
	var prof: PackedVector3Array = frame.profile
	return prof[i].lerp(prof[i + 1], u) + Vector3(frame.t_dir) * t


static func curved_normal(frame: Dictionary, s: float, toward: Vector3) -> Vector3:
	"""The face's normal at arc length s (square to the profile's tangent and the extrusion), the side `toward` looks."""
	if frame.get("closed", false): s = fposmod(s, frame.length_s)
	var cum: PackedFloat64Array = frame.cum
	var i := clampi(cum.bsearch(s) - 1, 0, cum.size() - 2)
	var prof: PackedVector3Array = frame.profile
	# The tangent runs smoothly between the chords' middles, so the plane at a point is the surface's, not a chord's.
	var last := prof.size() - 2
	var mid := (cum[i] + cum[i + 1]) * 0.5
	var j := i + (1 if s > mid else -1)
	if frame.get("closed", false): j = posmod(j, last + 1)
	j = clampi(j, 0, last)
	var span := absf((cum[j] + cum[j + 1]) * 0.5 - mid)
	if span > cum[last + 1] * 0.5: span = cum[last + 1] - span
	var u := clampf(absf(s - mid) / span, 0.0, 1.0) if span > 0.0 else 0.0
	var tangent: Vector3 = (prof[i + 1] - prof[i]).normalized().lerp((prof[j + 1] - prof[j]).normalized(), u)
	var n := tangent.cross(Vector3(frame.t_dir)).normalized()
	return n if n.dot(toward) >= 0.0 else -n


static func curved_st(frame: Dictionary, p: Vector3) -> Vector3:
	"""(s, t, gap) of the point on the face nearest p: gap is how far p is from the face (the profile slid along t)."""
	var prof: PackedVector3Array = frame.profile
	var cum: PackedFloat64Array = frame.cum
	var d: Vector3 = frame.t_dir
	var best := Vector3(0, 0, INF)
	for i in prof.size() - 1:
		var a := prof[i]
		var e := prof[i + 1] - a
		var ee := e.dot(e)
		if ee <= 0.0: continue
		var w := p - a
		var ed := e.dot(d)
		var det := ee - ed * ed
		var u := clampf((e.dot(w) - ed * d.dot(w)) / det, 0.0, 1.0) if det > 1e-12 else clampf(e.dot(w) / ee, 0.0, 1.0)
		var t := d.dot(w - e * u)
		var gap := (w - e * u - d * t).length()
		if gap < best.z: best = Vector3(cum[i] + u * (cum[i + 1] - cum[i]), t, gap)
	return best


func on_curved_grid(p: Dictionary, frame: Dictionary) -> Dictionary:
	"""A point on a curved face put on the face's grid, measured on the wood (when grid snap is on and `frame` is the
	worker's for that face); p {point, normal} comes back with the snapped point, the face's normal there and `frame`."""
	if frame.is_empty() or not _grid_on() or (pres != null and pres.get("grid") != null and not pres.grid.is_grid_visible(false)): return p
	var st := curved_st(frame, p["point"])
	if st.z > CURVED_TOL: return p
	var step := _surface_step(p)
	p["grid_step"] = step
	var rule := curved_rule(frame, step, grid)          # the ground grid's step, so a closed curve's count holds still
	p["grid_rule"] = rule
	var line := curved_line(frame, rule, st.x)
	var s_snap: float = line.s
	var t_snap := clampf(snappedf(st.y, step), 0.0, frame.length_t)
	var s_ok: bool = line.off <= rule.step * GRID_CATCH; var t_ok := absf(st.y - t_snap) <= step * GRID_CATCH
	var cands := []
	if s_ok and t_ok: cands.append({"point": curved_point(frame, s_snap, t_snap), "kind": "grid", "sub": 0, "normal": curved_normal(frame, s_snap, p["normal"])})
	if s_ok: cands.append({"point": curved_point(frame, s_snap, st.y), "kind": "grid", "sub": 1, "normal": curved_normal(frame, s_snap, p["normal"])})
	if t_ok: cands.append({"point": curved_point(frame, st.x, t_snap), "kind": "grid", "sub": 1, "normal": curved_normal(frame, st.x, p["normal"])})
	var out := _snap_grid_cands(p, cands)
	if out.get("snap", "") == "grid": out["frame"] = frame
	return out


func _snap_grid_cands(p: Dictionary, cands: Array) -> Dictionary:
	if cands.is_empty(): return p
	var screen: Variant = _screen_pos(p["point"])
	var winner: Dictionary = _score_candidates(cands, screen, false) if screen != null \
		else (cands[0] if cam == null or not is_instance_valid(cam) or not cam.is_inside_tree() else {})
	if winner.is_empty(): return p
	p["point"] = winner["point"]; p["snap"] = "grid"
	if winner.has("normal"): p["normal"] = winner["normal"]
	return p


func _grid_on() -> bool:
	return grid_enabled.call() and not snap_held.call()


static func _caught(v: float, cap := INF, step := grid) -> float:
	"""A coordinate on its grid line when within GRID_CATCH of a step of it, and within `cap` mm (EDGE_PX on screen,
	`_catch_mm`); farther out it stays where it is."""
	var g := snappedf(v, step)
	return g if absf(v - g) <= minf(step * GRID_CATCH, cap) else v


func _catch_mm(at: Vector3) -> float:
	"""I112: a grid line catches like an edge, within EDGE_PX of screen (here in model mm at this point's depth),
	however coarse the step (H655: a 1 ft step at 2 m caught from 50-150 px). INF with no camera (headless), as before."""
	if cam == null or not is_instance_valid(cam) or not cam.is_inside_tree(): return INF
	var vp := cam.get_viewport()
	var vp_h := maxf(1.0, vp.get_visible_rect().size.y) if vp != null else 720.0
	var world_h := cam.size
	if cam.projection != Camera3D.PROJECTION_ORTHOGONAL:
		var depth := (Geo.m2g(at) - cam.global_position).dot(-cam.global_transform.basis.z)
		if depth <= 0.0: return 0.0           # behind the camera: nothing on screen to be near
		world_h = 2.0 * depth * tan(deg_to_rad(cam.fov * 0.5))
	return edge_px * world_h / vp_h * 1000.0


func catch_along(t: float, at: Vector3) -> float:
	"""A distance travelled, put on a multiple of the grid step when it's near one (GRID_CATCH, EDGE_PX at `at`)."""
	return _caught(t, _catch_mm(at))


static func _on_plane(v: Vector3, plane: Dictionary) -> bool:
	return plane.is_empty() or absf((v - plane["p"]).dot(plane["n"])) <= PLANE_TOL


static func _on_other(v: Vector3, plane: Dictionary) -> bool:
	return not plane.is_empty() and absf((v - plane["p"]).dot(plane["n"])) <= PLANE_TOL


func _screen_pos(v: Vector3) -> Variant:
	if cam == null or not is_instance_valid(cam) or not cam.is_inside_tree(): return null
	var gv := Geo.m2g(v)
	return null if cam.is_position_behind(gv) else cam.unproject_position(gv)


func point(screen: Vector2, exclude: String, plane := {}, with_rects := false, not_on := {}, free_guides := false) -> Dictionary:
	"""Point snaps scored in screen pixels by priority then distance, only for visible, on-screen geometry."""
	return {} if snap_held.call() else _score_candidates(_collect_point_candidates(screen, exclude, plane, with_rects, not_on, free_guides), screen, true)


func free_point(screen: Vector2, exclude: String) -> Dictionary:
	"""`point` for a free move, which lets go of an axis or a straight edge that runs away from you."""
	if not view_planes: return point(screen, exclude)
	if snap_held.call(): return {}
	var cands := []
	for c in _collect_point_candidates(screen, exclude, {}, false, {}, false):
		var least: float = AXIS_AWAY_DEG if c["body"] == "" else EDGE_AWAY_DEG
		if c["kind"] != "on edge" or not c.has("edge_direction") or seen_at(screen, c["edge_direction"]) >= least: cands.append(c)
	return _score_candidates(cands, screen, true)


func drawn_end(screen: Vector2) -> Dictionary:
	"""The end of a drawn line, arc or curve under the pointer, whatever plane it is in (H884): {point, id}, or {}."""
	if snap_held.call(): return {}
	var cands := []
	for id in pres.profiles.loose_lines:
		var stroke: Dictionary = pres.profiles.loose_lines[id]
		if sel.is_hidden(id) or not sel.in_context(id) or stroke.a.is_equal_approx(stroke.b): continue
		for v in [stroke.a, stroke.b]: cands.append({"point": v, "kind": "endpoint", "id": id, "through": pres.in_wood.board_of(id)})
	var won := _score_candidates(cands, screen, true)
	return {} if won.is_empty() else {"point": won["point"], "id": won["id"]}


func _collect_point_candidates(screen: Vector2, exclude: String, plane: Dictionary, with_rects: bool, not_on: Dictionary, free_guides: bool, curved_face := false, step := grid, grid_on := false) -> Array:
	var cands := []
	var geom: Dictionary = pres.visible_snap_geometry(exclude, with_rects, sel)
	_drop_far_boards(geom, screen)
	var edges: Dictionary = geom.edges; var arc_midpoints: Dictionary = geom.arc_midpoints
	var keep := func(v: Vector3) -> bool: return _on_plane(v, plane) and not _on_other(v, not_on)
	var guide_plane: Dictionary = {} if free_guides else plane
	var guide_keep := func(v: Vector3) -> bool: return _on_plane(v, guide_plane) and not _on_other(v, not_on)
	var pointer := ray(screen); var o: Vector3 = pointer.origin; var d: Vector3 = pointer.direction

	for bid in geom.verts:
		if not ball_of(bid).is_empty(): continue        # its poles or facets' corners: `_ball_points` has its real ones
		for v in geom.verts[bid]:
			if keep.call(v): cands.append({"point": v, "kind": "endpoint", "body": bid})
	for bid in arc_midpoints:
		if keep.call(arc_midpoints[bid]): cands.append({"point": arc_midpoints[bid], "kind": "midpoint", "body": bid, "edge_point": arc_midpoints[bid]})
	var centre := _face_centre(screen, exclude, keep)
	if not centre.is_empty(): cands.append({"point": centre[0], "kind": "centre", "body": centre[1]})
	cands.append_array(_ball_points(geom.verts, exclude, keep))

	var guides: Array[Dictionary] = pres.guide_layer.visible_guides() if pres.get("guide_layer") != null else []
	var guide_lines: Array[Dictionary] = []
	var guide_nears: Array[Vector3] = []
	for guide in guides:
		if guide.direction == Vector3.ZERO:
			if guide_keep.call(guide.point): cands.append({"point": guide.point, "kind": "endpoint", "body": ""})
			continue
		var ext := Guides.GUIDE_EXTENT
		var near := closest_on_segment_to_ray(guide.point - guide.direction * ext, guide.point + guide.direction * ext, o, d)
		var sp: Variant = _screen_pos(near)
		if sp == null or (sp as Vector2).distance_to(screen) >= maxf(snap_px, edge_px): continue
		if not guide_plane.is_empty():
			var slope: float = guide.direction.dot(guide_plane.n)
			if absf(slope) > 1e-6: near = guide.point + guide.direction * clampf((guide_plane.p - guide.point).dot(guide_plane.n) / slope, -ext, ext)
		guide_lines.append(guide)
		guide_nears.append(near)
		if guide_keep.call(near): cands.append({"point": near, "kind": "on guide", "body": "", "guide_direction": guide.direction})
	if not guide_lines.is_empty():
		var crossing_edges := edges.duplicate()
		if not with_rects:
			for j in geom.rect_edges.size(): crossing_edges[j] = geom.rect_edges[j]
		cands.append_array(_collect_guide_crossing_candidates(guide_lines, crossing_edges, guide_keep, guide_nears, screen))
		if grid_on and not guide_plane.is_empty() and step > 0.0:
			cands.append_array(_collect_guide_grid_crossings(guide_lines, guide_nears, guide_plane, step, guide_keep))

	for bid in edges:
		var segs: PackedVector3Array = edges[bid]
		var is_body: bool = pres.body_edges.has(bid); var is_arc := arc_midpoints.has(bid)
		var runs: PackedInt32Array = pres.mesh_runs(bid)[1] if is_body else PackedInt32Array()
		var is_circle_rect: bool = bid.begins_with("rect ") and pres.profiles.rects.get(bid.trim_prefix("rect "), {}).get("kind", "") == "circle"
		var cached := _curves_of(bid, segs, runs, is_circle_rect, is_arc)
		var skip: Dictionary = cached["curved"]
		var circles: Dictionary = cached["circles"]
		for i in range(0, segs.size(), 2):
			var a := segs[i]; var b := segs[i + 1]; var is_curved := skip.has(i)
			if not is_arc and not is_curved:
				var mid := (a + b) * 0.5
				if keep.call(mid):
					var mc := {"point": mid, "kind": "midpoint", "body": bid, "edge_point": mid}
					if (b - a).length_squared() > 1e-10: mc["edge_direction"] = (b - a).normalized()
					cands.append(mc)
			var on_pl := _on_plane(a, plane) and _on_plane(b, plane)
			var curved_straight := curved_face and is_body and not is_curved and not on_pl
			var can_cross := is_body and not is_curved and edges.size() > 1
			if not on_pl and not curved_straight and not can_cross: continue
			var q := closest_on_segment_to_ray(a, b, o, d)
			if can_cross:
				var sp: Variant = _screen_pos(q)
				if sp != null and (sp as Vector2).distance_to(screen) < snap_px:
					_edge_hits(cands, edges, bid, q, a, b, plane, keep)
			if not on_pl and not curved_straight: continue
			var g := _on_circle(q, circles[i]) if circles.has(i) else (q if is_arc or is_curved else _grid_along(q, a, b, step))
			if _on_other(q, not_on) or _on_other(g, not_on): continue
			var cand := {"point": g, "kind": "on edge", "body": bid, "edge_point": q}
			if not is_curved: cand["edge_direction"] = (b - a).normalized()
			if curved_straight: cand["curved_edge"] = true
			cands.append(cand)

	var axes: Array[Dictionary] = pres.grid.visible_axes() if pres.get("grid") != null else []
	if not axes.is_empty() and keep.call(Vector3.ZERO): cands.append({"point": Vector3.ZERO, "kind": "endpoint", "body": ""})
	for ax in axes:
		var a: Vector3 = ax.a; var b: Vector3 = ax.b
		if not (_on_plane(a, plane) and _on_plane(b, plane)): continue
		var q := closest_on_segment_to_ray(a, b, o, d); var g := _grid_along(q, a, b, step)
		if not _on_other(q, not_on) and not _on_other(g, not_on):
			cands.append({"point": g, "kind": "on edge", "body": "", "edge_point": q, "edge_direction": ax.dir})
	if pres.get("in_wood") != null and pres.in_wood.showing:          # drawings seen through their board (H884)
		for c in cands:
			var on: String = c["body"]
			if not c.has("through") and (on.begins_with("line ") or on.begins_with("rect ")):
				c["through"] = pres.in_wood.board_of(on.get_slice(" ", 1))
	return cands


func _edge_hits(cands: Array, edges: Dictionary, source: String, near: Vector3, a: Vector3, b: Vector3,
		plane: Dictionary, keep: Callable) -> void:
	"""Look both ways along a straight edge near the pointer for the surface of another visible board.
	The crossing belongs to both faces. A crossing in the view alone has no hit along the edge."""
	var direction := (b - a).normalized()
	for end in [a, b]:
		var start := near - direction * CROSSING_TOL if end == b else near + direction * CROSSING_TOL
		var query := PhysicsRayQueryParameters3D.create(Geo.m2g(start), Geo.m2g(end), 1)
		query.hit_back_faces = true
		while true:
			var hit := world.direct_space_state.intersect_ray(query)
			if hit.is_empty(): break
			var other: String = hit.collider.get_meta("body_id", "")
			if other == source or not edges.has(other):
				query.exclude = query.exclude + [hit.rid]
				continue
			var pt := Geo.g2m(hit.position)
			if not plane.is_empty() and absf((pt - plane.p).dot(plane.n)) > CROSSING_TOL: break
			if not keep.call(pt): break
			# A triangle on a curve is only an approximation to the actual surface.
			var regions = pres.face_regions(other)
			var face: int = regions.face_of_triangle(hit.face_index)
			if face >= 0 and not regions.face(face).curved:
				cands.append({"point": pt, "kind": "intersection", "body": source})
			break


func _curves_of(bid: String, segs: PackedVector3Array, runs: PackedInt32Array, is_circle_rect: bool, is_arc: bool) -> Dictionary:
	"""A board's or drawing's curved segments and true circles, worked out once per shape of its edges."""
	var cached: Dictionary = _curved_cache.get(bid, {})
	if cached.is_empty() or cached["segs"] != segs or cached["runs"] != runs or cached["circle_rect"] != is_circle_rect:
		cached = {"segs": segs, "runs": runs, "circle_rect": is_circle_rect,
			"curved": _curved_edge_segments(segs),
			"circles": _circle_edges(segs, runs, is_circle_rect, is_arc)}
		_curved_cache[bid] = cached
	return cached


func _drop_far_boards(geom: Dictionary, screen: Vector2) -> void:
	"""Take out the boards with nothing the scorer could catch: first those whose ball the pointer's ray misses by more
	than the snap radius at its far side, then those whose box on screen does. A box with a corner behind the camera
	has no outline there, so its board stays. Drawings and guides always stay."""
	if cam == null or not cam.is_inside_tree(): return
	var reach := maxf(snap_px, edge_px) + 1.0           # a pixel over, for rounding
	var pointer := ray(screen)
	var o: Vector3 = pointer.origin; var d: Vector3 = pointer.direction
	var forward := Geo.n_g2m(-cam.global_transform.basis.z)
	var eye := Geo.g2m(cam.global_position)
	for bid in pres.body_edges:
		if not geom.edges.has(bid) and not geom.verts.has(bid): continue
		var box := _board_box(bid, geom)
		var centre := box.get_center(); var r := box.size.length() * 0.5
		var far := (centre - eye).dot(forward) + r
		var off := (centre - o).cross(d).length() / d.length()
		if far < 0.0 or off > r + _px_mm(far, reach) or _box_misses(box, screen, reach):
			geom.verts.erase(bid); geom.edges.erase(bid)


func _px_mm(depth: float, px: float) -> float:
	"""How many mm `px` pixels cover, square to the view, `depth` mm in front of the camera."""
	var across: float = cam.size if cam.projection == Camera3D.PROJECTION_ORTHOGONAL else 2.0 * depth * 0.001 * tan(deg_to_rad(cam.fov) * 0.5)
	return px * across / cam.get_viewport().get_visible_rect().size.y * 1000.0


func _box_misses(box: AABB, screen: Vector2, reach: float) -> bool:
	var lo := Vector2(INF, INF); var hi := -lo
	for i in 8:
		var sp: Variant = _screen_pos(box.get_endpoint(i))
		if sp == null: return false
		lo = lo.min(sp); hi = hi.max(sp)
	return not Rect2(lo, hi - lo).grow(reach).has_point(screen)


func _board_box(bid: String, geom: Dictionary) -> AABB:
	"""The box round a board's corners and edges, kept while its arrays are."""
	var verts: PackedVector3Array = geom.verts.get(bid, PackedVector3Array())
	var segs: PackedVector3Array = geom.edges.get(bid, PackedVector3Array())
	var c: Dictionary = _box_cache.get(bid, {})
	if not c.is_empty() and c["verts"] == verts and c["edges"] == segs: return c["box"]
	var box := AABB(); var first := true
	for arr in [verts, segs]:
		for v in arr:
			if first: box = AABB(v, Vector3.ZERO); first = false
			else: box = box.expand(v)
	_box_cache[bid] = {"verts": verts, "edges": segs, "box": box}
	return box


func _collect_grid_candidates(p: Dictionary, step: float) -> Array:
	if step <= 0.0: return []
	var n: Vector3 = p["normal"]; var orig: Vector3 = p["point"]
	var axes := 0; var snapped_axes := {}
	for i in Geo.grid_axes(n):
		axes += 1
		var g := snappedf(orig[i], step)
		if absf(orig[i] - g) <= step * GRID_CATCH: snapped_axes[i] = g
	if snapped_axes.is_empty(): return []
	var cands := []
	if snapped_axes.size() == axes: cands.append({"point": _project_grid_point(orig, n, snapped_axes), "kind": "grid", "sub": 0})
	for i in snapped_axes: cands.append({"point": _project_grid_point(orig, n, {i: snapped_axes[i]}), "kind": "grid", "sub": 1})
	return cands


static func _project_grid_point(orig: Vector3, n: Vector3, snapped_axes: Dictionary) -> Vector3:
	var pt := orig
	for i in snapped_axes: pt[i] = snapped_axes[i]
	var k := n.abs().max_axis_index()
	if absf(n[k]) > 1e-6:
		var drift := 0.0
		for i in 3:
			if i != k: drift += n[i] * (pt[i] - orig[i])
		pt[k] = orig[k] - drift / n[k]
	return pt


static func _curved_edge_segments(segs: PackedVector3Array) -> Dictionary:
	"""Segment indices (even) that belong to a tessellated curve rather than a straight edge."""
	var by_vert := {}
	for i in range(0, segs.size(), 2):
		var a := segs[i]
		var b := segs[i + 1]
		var ab := b - a
		if ab.length_squared() < 1e-10: continue
		var dir := ab.normalized()
		var ka := "%.2f,%.2f,%.2f" % [a.x, a.y, a.z]
		var kb := "%.2f,%.2f,%.2f" % [b.x, b.y, b.z]
		if not by_vert.has(ka): by_vert[ka] = []
		if not by_vert.has(kb): by_vert[kb] = []
		by_vert[ka].append([i, dir])
		by_vert[kb].append([i, -dir])
	var curved := {}
	for k in by_vert:
		var inc: Array = by_vert[k]
		if inc.size() != 2: continue
		var cos_turn: float = -inc[0][1].dot(inc[1][1])
		if cos_turn > 0.85 and cos_turn < 0.9998:
			curved[inc[0][0]] = true
			curved[inc[1][0]] = true
	return curved


static func _circle_edges(segs: PackedVector3Array, edge_runs: PackedInt32Array, is_circle_rect: bool, is_arc: bool) -> Dictionary:
	"""Segment index (even) -> {center, radius, normal} for true circular edges (FreeCAD curved edge runs, circle
	profiles, drawn arcs), so snapping onto a round rim lands on the true circle rather than its display chord (H893)."""
	var circles := {}
	var total := segs.size() / 2
	if total < 2: return circles
	if is_circle_rect or is_arc:
		var circ := _fit_circle_run(segs, 0, total)
		if not circ.is_empty():
			for i in range(0, segs.size(), 2): circles[i] = circ
		return circles
	if edge_runs.is_empty(): return circles
	var sum := 0
	for count in edge_runs: sum += count
	if sum != total: return circles
	var offset := 0
	for count in edge_runs:
		if count >= 3:
			var circ := _fit_circle_run(segs, offset, count)
			if not circ.is_empty():
				for k in count: circles[(offset + k) * 2] = circ
		offset += count
	return circles


static func _fit_circle_run(segs: PackedVector3Array, start_seg: int, count: int) -> Dictionary:
	var pts := PackedVector3Array()
	pts.resize(count + 1)
	pts[0] = segs[start_seg * 2]
	for k in count:
		var a := segs[(start_seg + k) * 2]
		if a.distance_to(pts[k]) > 0.002: return {}
		pts[k + 1] = segs[(start_seg + k) * 2 + 1]
	var closed := pts[0].distance_to(pts[count]) < 0.002
	var p0 := pts[0]
	var p1 := pts[count / 3] if closed else pts[count / 2]
	var p2 := pts[(2 * count) / 3] if closed else pts[count]
	var u := p1 - p0
	var v := p2 - p0
	var cross := u.cross(v)
	var denom := 2.0 * cross.length_squared()
	if denom < 1e-10: return {}
	var c_off := (v.cross(cross) * u.length_squared() + cross.cross(u) * v.length_squared()) / denom
	var center := p0 + c_off
	var radius := c_off.length()
	if not is_finite(radius) or radius < 0.01: return {}
	var normal := cross.normalized()
	for p in pts:
		if absf((p - center).dot(normal)) > 0.002 or absf((p - center).length() - radius) > 0.002:
			return {}
	return {"center": center, "radius": radius, "normal": normal, "closed": closed}


static func _on_circle(q: Vector3, circ: Dictionary) -> Vector3:
	var radial: Vector3 = (q - circ.center).slide(circ.normal)
	if radial.length_squared() < 1e-10: return q
	return circ.center + radial.normalized() * float(circ.radius)


func _is_curved_face(p: Dictionary, screen: Vector2) -> bool:
	"""True when the picked face's normal varies smoothly across adjacent facets (a curved face like a fillet)."""
	if p.get("rect", "") != "": return false
	var bid: String = p.get("body", "")
	var n: Vector3 = p.normal
	for d in [3.0, 7.0]:
		for off in [Vector2(d, 0), Vector2(-d, 0), Vector2(0, d), Vector2(0, -d)]:
			var q := pick_board(screen + off)
			if not q.get("hit", false) or q.get("ground", false) or q.get("body", "") != bid:
				continue
			var cos_a: float = n.dot(q.normal)
			if cos_a > 0.85 and cos_a < 0.9998:
				return true
	return false


func _flat_face_normal_near(edge_pt: Vector3, edge_dir: Vector3) -> Variant:
	"""The flat face normal adjacent to a straight edge, avoiding a curved fillet's local normal."""
	var es := project(edge_pt)
	var es2 := project(edge_pt + edge_dir)
	if es.behind or es2.behind: return null
	var s1: Vector2 = es.screen
	var s2: Vector2 = es2.screen
	var dir2 := (s2 - s1).normalized()
	if dir2.length_squared() < 0.5: return null
	var perp := Vector2(-dir2.y, dir2.x)
	for sign in [1.0, -1.0]:
		var p1 := pick_board(s1 + perp * (sign * 4.0))
		var p2 := pick_board(s1 + perp * (sign * 8.0))
		if not p1.get("hit", false) or not p2.get("hit", false): continue
		if p1.get("ground", false) or p2.get("ground", false): continue
		var n1: Vector3 = p1.normal
		var n2: Vector3 = p2.normal
		if absf(n1.dot(edge_dir)) < 0.05 and n1.dot(n2) > 0.999:
			return n1
	return null


func ball_of(bid: String) -> Dictionary:
	"""{centre, radius} of a board that is a whole ball (H845, H861), else {}: a draft or a confirmed one, moved or copied."""
	var tris: PackedVector3Array = pres.body_tris.get(bid, PackedVector3Array())
	var kept: Dictionary = _ball_cache.get(bid, {})
	if kept.is_empty() or kept["tris"] != tris:
		kept = {"tris": tris, "ball": ball_in(tris)}
		_ball_cache[bid] = kept
	return kept["ball"]


static func ball_in(tris: PackedVector3Array) -> Dictionary:
	var c: Variant = _sphere_centre_of(tris)
	return {} if c == null else {"centre": c, "radius": tris[0].distance_to(c)}


func _ball_points(bids, exclude: String, keep: Callable) -> Array:
	"""A ball's top, bottom and centre (H845, H861); the last two are caught through its own front."""
	var out := []
	for bid in bids:
		if bid == exclude or sel.is_hidden(bid): continue
		var ball := ball_of(bid)
		if ball.is_empty(): continue
		for part in [["top", Vector3(0, 0, 1)], ["bottom", Vector3(0, 0, -1)], ["centre", Vector3.ZERO]]:
			var at: Vector3 = ball["centre"] + part[1] * float(ball["radius"])
			if not keep.call(at): continue
			var cand := {"point": at, "kind": part[0], "body": bid}
			if part[1] != Vector3.ZERO: cand["normal"] = part[1]
			if part[0] != "top": cand["through"] = bid
			out.append(cand)
	return out


func _caught_ball_point(screen: Vector2, seen_only: bool) -> Dictionary:
	"""The ball's point at the pointer, as `pick` answers, or {}. It counts just outside the ball's outline too, where the
	pointer is really over what's behind: from low down its top is on that outline. `seen_only`: no centre, and nothing
	hidden by the ball itself."""
	if snap_held.call(): return {}
	var cands := _ball_points(pres.body_tris.keys().filter(func(bid): return sel.in_context(bid)), "", func(_v): return true)
	if seen_only:
		# Which side of the ball the camera is on says it: `_visible` lets a point a little behind a surface through.
		var eye := Geo.g2m(cam.global_position)
		cands = cands.filter(func(c): return c["kind"] != "centre" and (eye - c["point"]).dot(c["normal"]) > 0.0)
	var won := _score_candidates(cands, screen, true)
	if won.is_empty(): return {}
	return {"hit": true, "point": won["point"], "normal": won.get("normal", Vector3(0, 0, 1)), "body": won["body"], "rect": "", "snap": won["kind"]}


func round_end(screen: Vector2) -> Dictionary:
	"""The middle of a whole round edge that ends its board (a leg's foot, a tenon's end, a round top), as `pick`
	answers, or {}. It counts from any side: seen through its own board, as a ball's centre is (H876)."""
	if snap_held.call(): return {}
	var cands := []
	for bid in pres.body_edges:
		if sel.is_hidden(bid) or not sel.in_context(bid): continue
		var segs: PackedVector3Array = pres.body_edges[bid]
		var circles: Dictionary = _curves_of(bid, segs, pres.mesh_runs(bid)[1], false, false)["circles"]
		var seen := {}
		for circle in circles.values():
			if seen.has(circle) or not circle.closed: continue
			seen[circle] = true
			var at: Variant = _screen_pos(circle.center)
			if at == null or (at as Vector2).distance_to(screen) >= snap_px: continue
			var out := _end_normal(segs, circle)
			if out != Vector3.ZERO: cands.append({"point": circle.center, "kind": "centre", "body": bid, "through": bid, "normal": out})
	var won := _score_candidates(cands, screen, true)
	if won.is_empty(): return {}
	return {"hit": true, "point": won["point"], "normal": won["normal"], "body": won["body"], "rect": "", "snap": "centre"}


func _end_normal(segs: PackedVector3Array, circle: Dictionary) -> Vector3:
	"""Out of the board, if this circle is one of its ends: nothing lies beyond its plane, and nothing in the plane lies
	outside it (which rules out a hole in a wide face). Else zero. A flat disc's is the side that faces the camera."""
	var above := false
	var below := false
	for p in segs:
		var off: Vector3 = p - circle.center
		var d: float = off.dot(circle.normal)
		if d > 0.05: above = true
		elif d < -0.05: below = true
		elif off.length() > circle.radius + 0.05: return Vector3.ZERO
		if above and below: return Vector3.ZERO
	if above: return -circle.normal
	if below: return circle.normal
	return circle.normal * (1.0 if (Geo.g2m(cam.global_position) - circle.center).dot(circle.normal) >= 0.0 else -1.0)


func snap_point(screen: Vector2) -> Dictionary:
	"""What a tool that takes hold of a point catches with nothing begun: `snap` on what's under the pointer, and a ball's top,
	bottom or centre, which lie off the plane touching the ball there (H861). A corner or middle there comes first."""
	var p := snap(pick(screen), screen)
	if p.get("snap", "") in ["endpoint", "midpoint"]: return p
	var on_ball := _caught_ball_point(screen, false)
	return p if on_ball.is_empty() else on_ball


func edge_or_point(screen: Vector2) -> Dictionary:
	"""`snap_point` for a tool that measures from what's pressed (H879): where that catches no corner or edge of what's under
	the pointer, the edge or corner seen within reach is taken, whatever plane it's in. Just outside a board's outline
	the pointer is really over the ground, or another board, far behind it."""
	var p := snap_point(screen)
	if p.has("guide_direction"): p["edge_direction"] = p.guide_direction
	if p.get("snap", "") not in ["", "grid", "on guide"] and str(p.get("body", "")) != "": return p
	var near := point(screen, "", {}, true)
	var on: String = near.get("body", "")
	if on == "" or on == p.get("body", ""): return p           # on the board itself, its own face's edges were tried
	if p.get("hit", false) and Vector3(near["point"]).distance_to(p["point"]) < CROSSING_TOL: return p
	var along: Vector3 = near.get("edge_direction", Vector3.ZERO)
	var out := {"hit": true, "point": near["point"], "normal": _normal_beside(on, near["point"], along), "rect": "",
		"body": on if pres.body_edges.has(on) else "", "snap": near["kind"]}
	if along != Vector3.ZERO: out["edge_direction"] = along
	return out


func _normal_beside(on: String, at: Vector3, along: Vector3) -> Vector3:
	"""The way the drawing `on` faces, or the face of board `on` seen beside this point of its edge (`along`) or corner
	(zero): the one facing most upward. With none wide enough to see, square to the edge and toward the eye."""
	for kind in [["rect ", pres.profiles.rects], ["line ", pres.profiles.loose_lines]]:
		var drawn: Dictionary = kind[1].get(on.trim_prefix(kind[0]), {}) if on.begins_with(kind[0]) else {}
		if not drawn.is_empty(): return drawn["n"]
	var here: Vector2 = project(at)["screen"]
	var ways: Array[Vector2] = []
	var there := project(at + along)
	if along != Vector3.ZERO and not there["behind"]:
		var side: Vector2 = (Vector2(there["screen"]) - here).normalized().orthogonal()
		ways = [side, -side]
	else:
		for i in 8: ways.append(Vector2.from_angle(i * PI / 4.0))
	var best := Vector3.ZERO
	for reach in [4.0, 1.5]:
		for way in ways:
			var seen := pick_board(here + way * px(reach))
			if seen.get("body", "") != on or absf(Vector3(seen["normal"]).dot(along)) > 0.05: continue
			if best == Vector3.ZERO or seen["normal"].z > best.z: best = seen["normal"]
		if best != Vector3.ZERO: return best
	var eye := Geo.g2m(cam.global_position) - at
	return (eye - along * eye.dot(along)).normalized()


static func _on_ball(ball: Dictionary, p: Vector3) -> bool:
	"""Whether `p`, picked on the mesh, is on the ball: its facets lie a little inside it."""
	return absf(p.distance_to(ball["centre"]) - float(ball["radius"])) <= 0.04 * float(ball["radius"])


func seat_on_ball(screen: Vector2) -> Dictionary:
	"""Where something put down on a ball sits (H861), as `pick` answers, on the true surface: its top first (its bottom
	from below), else the point clicked. {} when the pointer isn't at a ball."""
	var caught := _caught_ball_point(screen, true)
	if not caught.is_empty(): return caught
	var raw := pick(screen)
	if not raw.get("hit", false) or raw.get("body", "") == "" or raw.get("rect", "") != "": return {}
	var ball := ball_of(raw["body"])
	if ball.is_empty() or not _on_ball(ball, raw["point"]): return {}
	var out: Vector3 = (raw["point"] - ball["centre"]).normalized()
	return {"hit": true, "point": ball["centre"] + out * float(ball["radius"]), "normal": out, "body": raw["body"], "rect": "",
		"snap": "on face"}


static func _sphere_centre_of(tris: PackedVector3Array) -> Variant:
	if tris.size() < 60: return null
	var lo := tris[0]
	var hi := tris[0]
	for p in tris:
		lo.x = minf(lo.x, p.x); lo.y = minf(lo.y, p.y); lo.z = minf(lo.z, p.z)
		hi.x = maxf(hi.x, p.x); hi.y = maxf(hi.y, p.y); hi.z = maxf(hi.z, p.z)
	var sz := hi - lo
	var r := (sz.x + sz.y + sz.z) / 6.0
	if r < 0.0005: return null
	if absf(sz.x - 2.0 * r) > 0.04 * r or absf(sz.y - 2.0 * r) > 0.04 * r or absf(sz.z - 2.0 * r) > 0.04 * r:
		return null
	var c := (lo + hi) * 0.5
	var check_step := maxi(1, tris.size() / 24)
	var i := 0
	while i < tris.size():
		if absf(tris[i].distance_to(c) - r) > 0.04 * r:
			return null
		i += check_step
	return _centre_through(tris, c)


static func _centre_through(tris: PackedVector3Array, near: Vector3) -> Vector3:
	"""The centre of the sphere the mesh's corners lie on, from four of them far apart: a big ball's facets stop short
	of its sides, so the middle of the mesh's box can be some tenths off (H855). `near` when they lie in one plane."""
	var far: Array[Vector3] = []
	for way in [Vector3(1, 1, 1), Vector3(1, -1, -1), Vector3(-1, 1, -1), Vector3(-1, -1, 1)]:
		var best := tris[0]
		for p in tris:
			if (p - near).dot(way) > (best - near).dot(way): best = p
		far.append(best - near)
	var rows := Basis(far[1] - far[0], far[2] - far[0], far[3] - far[0]).transposed()
	if absf(rows.determinant()) < 1e-6: return near
	var a := far[0].length_squared()
	return near + rows.inverse() * (0.5 * Vector3(far[1].length_squared() - a, far[2].length_squared() - a, far[3].length_squared() - a))


func _face_centre(screen: Vector2, exclude: String, keep: Callable) -> Array:
	var hit := pick(screen)
	if not hit.get("hit", false) or hit.get("ground", false): return []
	var rid: String = hit.get("rect", "")
	if rid != "":
		if rid == exclude or "rect " + rid == exclude or sel.is_hidden(rid): return []
		var rect: Dictionary = pres.profiles.rects.get(rid, {})
		var pts: PackedVector3Array = rect.get("pts", PackedVector3Array())
		if pts.size() < 3: return []
		var c: Variant = _polygon_centre(pts, hit["point"], hit["normal"])
		if c == null or not keep.call(c): return []
		return [c, "rect " + rid]
	var bid: String = hit.get("body", "")
	if bid == "" or bid == exclude or sel.is_hidden(bid): return []
	var edges: PackedVector3Array = pres.body_edges.get(bid, PackedVector3Array())
	if edges.size() < 6: return []
	var c: Variant = _board_face_centre(edges, hit["point"], hit["normal"])
	if c == null or not keep.call(c): return []
	return [c, bid]


static func _polygon_centre(pts: PackedVector3Array, origin: Vector3, normal: Vector3) -> Variant:
	var basis := Geo.plane_basis(normal)
	var bx: Vector3 = basis[0]
	var by: Vector3 = basis[1]
	var poly := PackedVector2Array()
	for pt in pts:
		var d := pt - origin
		poly.append(Vector2(d.dot(bx), d.dot(by)))
	var c2: Variant = _centroid_2d(poly)
	if c2 == null: return null
	return origin + bx * c2.x + by * c2.y


static func _board_face_centre(edges: PackedVector3Array, origin: Vector3, normal: Vector3) -> Variant:
	var basis := Geo.plane_basis(normal)
	var bx: Vector3 = basis[0]
	var by: Vector3 = basis[1]
	var segs_2d: Array[Array] = []
	for i in range(0, edges.size(), 2):
		var a := edges[i]
		var b := edges[i + 1]
		if absf((a - origin).dot(normal)) > 0.05 or absf((b - origin).dot(normal)) > 0.05:
			continue
		var a2 := Vector2((a - origin).dot(bx), (a - origin).dot(by))
		var b2 := Vector2((b - origin).dot(bx), (b - origin).dot(by))
		if a2.distance_squared_to(b2) < 1e-6:
			continue
		segs_2d.append([a2, b2])
	if segs_2d.size() < 3: return null
	var used := []
	used.resize(segs_2d.size())
	used.fill(false)
	var loops: Array[PackedVector2Array] = []
	for start_idx in segs_2d.size():
		if used[start_idx]: continue
		used[start_idx] = true
		var poly := PackedVector2Array([segs_2d[start_idx][0], segs_2d[start_idx][1]])
		var closed := false
		while true:
			var head := poly[poly.size() - 1]
			if head.distance_squared_to(poly[0]) < 4e-4 and poly.size() >= 3:
				poly.remove_at(poly.size() - 1)
				closed = true
				break
			var found := -1
			for j in segs_2d.size():
				if used[j]: continue
				if segs_2d[j][0].distance_squared_to(head) < 4e-4:
					used[j] = true
					poly.append(segs_2d[j][1])
					found = j
					break
				if segs_2d[j][1].distance_squared_to(head) < 4e-4:
					used[j] = true
					poly.append(segs_2d[j][0])
					found = j
					break
			if found < 0: break
		if closed and poly.size() >= 3:
			loops.append(poly)
	if loops.is_empty(): return null
	var chosen := PackedVector2Array()
	var best_area := INF
	for poly in loops:
		var area := absf(_signed_area2(poly))
		if area < 1e-3: continue
		if Geometry2D.is_point_in_polygon(Vector2.ZERO, poly) and area < best_area:
			best_area = area
			chosen = poly
	if chosen.is_empty():
		if loops.size() == 1 and absf(_signed_area2(loops[0])) >= 1e-3:
			chosen = loops[0]
		else:
			return null
	var c2: Variant = _centroid_2d(chosen)
	if c2 == null: return null
	return origin + bx * c2.x + by * c2.y


static func _signed_area2(poly: PackedVector2Array) -> float:
	var area2 := 0.0
	var n := poly.size()
	for i in n:
		var p0 := poly[i]
		var p1 := poly[(i + 1) % n]
		area2 += p0.x * p1.y - p1.x * p0.y
	return area2


static func _centroid_2d(poly: PackedVector2Array) -> Variant:
	var area2 := 0.0
	var cx := 0.0
	var cy := 0.0
	var n := poly.size()
	for i in n:
		var p0 := poly[i]
		var p1 := poly[(i + 1) % n]
		var cross := p0.x * p1.y - p1.x * p0.y
		area2 += cross
		cx += (p0.x + p1.x) * cross
		cy += (p0.y + p1.y) * cross
	if absf(area2) < 1e-6: return null
	return Vector2(cx / (3.0 * area2), cy / (3.0 * area2))


func _collect_guide_crossing_candidates(line_guides: Array[Dictionary], edges: Dictionary, keep: Callable, nears: Array[Vector3], screen: Vector2) -> Array:
	var candidates := []
	for i in line_guides.size():
		var line := line_guides[i]
		for j in i:
			var crossing: Variant = _line_crossing(line, line_guides[j].point, line_guides[j].direction)
			if crossing != null and keep.call(crossing): candidates.append({"point": crossing, "kind": "guide crossing", "body": ""})
		for id in edges:
			var segs: PackedVector3Array = edges[id]
			var low := -INF
			var high := INF
			for k in range(0, segs.size(), 2):
				var edge := segs[k + 1] - segs[k]; var length := edge.length()
				if length <= CROSSING_TOL: continue
				var crossing: Variant = _line_crossing(line, segs[k], edge / length, length)
				if crossing == null or not keep.call(crossing): continue
				candidates.append({"point": crossing, "kind": "guide crossing", "body": "",
					"edge_body": id, "along": line.direction})
				if not pres.body_edges.has(id): continue
				var t: float = (crossing - nears[i]).dot(line.direction)
				if t < 0: low = maxf(low, t)
				else: high = minf(high, t)
			# The two boundaries bracketing the pointer on this board, even with the grid off.
			if is_finite(low) and is_finite(high):
				var middle: Vector3 = nears[i] + line.direction * ((low + high) * 0.5)
				if keep.call(middle) and _on_board(middle, id, line.direction, screen):
					candidates.append({"point": middle, "kind": "midpoint", "body": id, "pri": 3, "sub": 1,
						"guide_direction": line.direction})
	return candidates


func _on_board(middle: Vector3, id: String, along: Vector3, screen: Vector2) -> bool:
	# Do not offer the middle of a gap or a guide passing through the wood.
	var here := project(middle)
	if here.behind or here.screen.distance_to(screen) >= snap_px: return false
	var hit := pick_board(here.screen)
	return hit.get("body", "") == id and absf(hit.normal.dot(along)) < 0.001 and hit.point.distance_to(middle) <= CROSSING_TOL


func _collect_guide_grid_crossings(line_guides: Array[Dictionary], nears: Array[Vector3], plane: Dictionary, step: float, keep: Callable) -> Array:
	"""Snap points where a nearby guide line crosses a nearby grid line on the picked plane (only k0±1 to avoid clutter)."""
	var candidates := []
	var n: Vector3 = plane.n
	for idx in line_guides.size():
		var line := line_guides[idx]
		var near := nears[idx]
		var dir: Vector3 = line.direction
		for i in 3:
			if absf(n[i]) >= 0.5 or absf(dir[i]) <= 1e-6: continue
			var k0 := roundf(near[i] / step)
			for dk in [-1.0, 0.0, 1.0]:
				var val: float = (k0 + dk) * step
				if absf(near[i] - val) > step * GRID_CATCH: continue
				var t: float = (val - line.point[i]) / dir[i]
				if absf(t) > Guides.GUIDE_EXTENT + CROSSING_TOL: continue
				var crossing: Vector3 = line.point + dir * t
				if keep.call(crossing):
					candidates.append({"point": crossing, "kind": "guide crossing", "body": "", "pri": 5, "is_point": true, "guide_direction": dir})
	return candidates


static func _line_crossing(guide: Dictionary, origin: Vector3, direction: Vector3, length := INF) -> Variant:
	var a: Vector3 = guide.direction; var cross := a.cross(direction); var den := cross.length_squared()
	if den < 1e-12: return null
	var delta: Vector3 = origin - guide.point
	if absf(delta.dot(cross)) / sqrt(den) > CROSSING_TOL: return null
	if absf(delta.cross(direction).dot(cross) / den) > Guides.GUIDE_EXTENT + CROSSING_TOL: return null
	var t := delta.cross(a).dot(cross) / den
	return null if length != INF and (t < -CROSSING_TOL or t > length + CROSSING_TOL) else origin + direction * t


func _score_candidates(cands: Array, screen: Vector2, check_occlusion: bool) -> Dictionary:
	"""Score every candidate in screen pixels (points: snap_px, lines: edge_px) and pick by (priority, sub, distance)."""
	var scored := []
	for c in cands:
		var vis_pt: Vector3 = c.get("edge_point", c["point"])
		var sp: Variant = _screen_pos(vis_pt)
		if sp == null: continue
		var pri: int = int(c.get("pri", SNAP_PRIORITY.get(c["kind"], 99)))
		var dd: float = (sp as Vector2).distance_to(screen)
		var is_point: bool = bool(c.get("is_point", pri <= 3))
		if dd < (snap_px if is_point else edge_px): scored.append([pri, int(c.get("sub", 0)), dd, c, vis_pt])
	scored.sort_custom(func(x, y): return x[0] < y[0] if x[0] != y[0] else (x[1] < y[1] if x[1] != y[1] else x[2] < y[2]))
	for item in scored:
		if not check_occlusion or _visible(item[4], item[3].get("through", "")): return item[3]
	return {}


func _visible(v: Vector3, through := "") -> bool:
	"""Nothing solid between the camera and this point (a point on a board's surface sees itself), looking through the board
	`through`: a ball's centre and bottom are behind its own front."""
	var o := cam.global_position
	var g := Geo.m2g(v)
	var dist := o.distance_to(g)
	var q := PhysicsRayQueryParameters3D.create(o, g, 1)       # boards only, not rectangles
	q.hit_back_faces = true
	var r := world.direct_space_state.intersect_ray(q)
	while through != "" and not r.is_empty() and String(r["collider"].get_meta("body_id", "")) == through:
		q.exclude = q.exclude + [r["rid"]]
		r = world.direct_space_state.intersect_ray(q)
	return r.is_empty() or o.distance_to(r["position"]) >= dist - (0.001 + dist * 0.003)


func _grid_along(q: Vector3, a: Vector3, b: Vector3, step: float) -> Vector3:
	"""With grid snap on, a point on a straight (axis-aligned) edge lands on the grid along it."""
	if not _grid_on(): return q
	var u := (b - a).normalized()
	for i in 3:
		if absf(absf(u[i]) - 1.0) < 1e-6:
			var lo := minf(a[i], b[i]); var hi := maxf(a[i], b[i])
			q[i] = clampf(_caught(q[i], _catch_mm(q), step), lo, hi)
	return q


static func closest_on_segment_to_ray(p0: Vector3, p1: Vector3, o: Vector3, d: Vector3) -> Vector3:
	var u := p1 - p0
	var w0 := p0 - o
	var a := u.dot(u); var b := u.dot(d); var c := d.dot(d); var dd := u.dot(w0); var e := d.dot(w0)
	var den := a * c - b * b
	var s := 0.0 if absf(den) < 1e-9 else clampf((b * e - c * dd) / den, 0.0, 1.0)
	return p0 + u * s


func axis(screen: Vector2, anchor: Vector3, axes: Array, current: int, free_move := false) -> int:
	var a2 := cam.unproject_position(Geo.m2g(anchor))
	var dv := screen - a2
	if dv.length() < 15.0: return -1
	var best := -1
	var best_ang := INF
	for ax in axes:
		var b2 := cam.unproject_position(Geo.m2g(anchor + Geo.axis_vector(ax) * 100.0))
		var dir := b2 - a2
		if dir.length() < 3.0: continue                 # axis points at the camera: nothing to follow on screen
		var ang := rad_to_deg(dv.angle_to(dir))
		ang = minf(absf(ang), 180.0 - absf(ang))        # either direction along the axis
		var limit := (release_deg if ax == current else infer_deg) * (_axis_ease(a2, ax) if free_move else 1.0)
		if ang < limit and ang < best_ang:
			best_ang = ang; best = ax
	return best


func seen_at(screen: Vector2, dir: Vector3) -> float:
	"""The angle in degrees between a line and the sight line through `screen`: 0 points straight away from you. For a
	plane's normal, 90 less this is how steeply you see the plane."""
	return rad_to_deg(acos(minf(1.0, absf(Geo.n_g2m(cam.project_ray_normal(screen)).normalized().dot(dir.normalized())))))


func _axis_ease(at: Vector2, ax: int) -> float:
	return clampf(inverse_lerp(AXIS_AWAY_DEG, AXIS_CLEAR_DEG, seen_at(at, Geo.axis_vector(ax))), 0.0, 1.0) if view_planes else 1.0


func free_plane(anchor: Vector3, current: int) -> int:
	"""Which plane a free move slides on, by its normal's axis: the ground, unless it's seen nearly edge on."""
	if not view_planes: return 2
	var at := cam.unproject_position(Geo.m2g(anchor))
	var steep := 90.0 - seen_at(at, Vector3(0, 0, 1))
	if steep > (GROUND_BACK_DEG if current in [0, 1] else GROUND_EDGE_DEG): return 2
	var x := seen_at(at, Vector3(1, 0, 0)); var y := seen_at(at, Vector3(0, 1, 0))
	if current in [0, 1] and absf(x - y) < 6.0: return current      # looking in between the two: stay on the one it's on
	return 0 if x < y else 1


func faces_you(screen: Vector2, normal: Vector3) -> bool:
	"""False for a face seen so edge on that the pointer runs along it to the far end."""
	return not view_planes or 90.0 - seen_at(screen, normal) > GROUND_EDGE_DEG


func dir_dest(screen: Vector2, ref: Vector3, dir: Vector3, exclude := "") -> Variant:
	var dir_v := dir.normalized()
	if dir_v.length_squared() < 0.5: return null
	var a := Geo.m2g(ref); var n := (Geo.m2g(ref + dir_v) - a).normalized()
	var o := cam.project_ray_origin(screen); var d := cam.project_ray_normal(screen)
	var bb := n.dot(d); var den := 1.0 - bb * bb
	var t := 0.0
	if den > 0.06:
		var w0 := a - o
		t = (bb * d.dot(w0) - n.dot(w0)) / den * 1000.0
	else:
		# looking almost straight down the direction: use the point under the cursor, projected onto it
		var under := pick(screen)
		if not under.get("hit", false) or under["body"] == exclude: return null
		t = (under["point"] - ref).dot(dir_v)
	return ref + dir_v * (catch_along(t, ref + dir_v * t) if _grid_on() else roundf(t))


func axis_dest(screen: Vector2, ref: Vector3, ax: int, exclude := "") -> Variant:
	return dir_dest(screen, ref, Geo.axis_vector(ax), exclude)


func plane_dest(screen: Vector2, ref: Vector3, n: Vector3) -> Variant:
	var o := Geo.g2m(cam.project_ray_origin(screen)); var d := Geo.n_g2m(cam.project_ray_normal(screen))
	var den := d.dot(n)
	if absf(den) < 1e-4: return null
	var t := (ref - o).dot(n) / den
	if t <= 0: return null
	var vec := o + d * t - ref
	if _grid_on():                                             # snap the distance travelled, not the position
		var cap := _catch_mm(ref + vec)
		var snapped_axes := {}
		for i in Geo.grid_axes(n): snapped_axes[i] = _caught(vec[i], cap)
		vec = _project_grid_point(vec, n, snapped_axes)
	return ref + vec


func ray(screen: Vector2) -> Dictionary:
	"""The camera ray through a screen point, in model space: {origin (mm), direction (unit)}."""
	return {"origin": Geo.g2m(cam.project_ray_origin(screen)), "direction": Geo.n_g2m(cam.project_ray_normal(screen))}


func project(p: Vector3) -> Dictionary:
	"""Where a model point lands on screen: {screen, behind} (behind: the point is behind the camera)."""
	var g := Geo.m2g(p)
	return {"screen": cam.unproject_position(g), "behind": cam.is_position_behind(g)}

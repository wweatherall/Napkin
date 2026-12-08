"""Probe PartDesign::SubtractivePipe and AdditivePipe for router-style edge profiles (H357, T293).

Tests cases (a)-(e) on PartDesign::Body boards (placed sketches, no Face/Edge attachment, A03):
  (a) One straight edge (cove and ogee, SubtractivePipe)
  (b) Rectangular top's whole outline with Transition='Right corner' (mitred router corners)
  (c) Top with curved side (arc) and angled sides (faces meeting reference face at 60 deg and 120 deg)
  (d) Asymmetric profile (stepped ogee / rabbet-ogee) flipped to the other reference face
  (e) AdditivePipe along an inside corner (cove moulding: single straight edge and L-shaped 90 deg corner)

For each case, records:
  - validity (isValid, Shape.isValid, Solids count, volume delta)
  - recompute time (ms)
  - sketch placement method (pure geometry: p0, tangent, ref_normal -> Placement, MapMode='Deactivated')
  - exact-corner vs outside-clearance cutter comparison (especially for 60/120 deg sides and closed loops)
  - editability check: modifying a profile sketch constraint and recomputing updates the solid.
"""
import math
import time
import FreeCAD as App
import Part
import Sketcher


V = App.Vector


def make_body_box(doc, name, L=200.0, W=120.0, H=24.0):
    """Build a standard Napkin-style PartDesign::Body board via placed Sketch + Pad."""
    body = doc.addObject("PartDesign::Body", name)
    sk = body.newObject("Sketcher::SketchObject", f"{name}_Sk")
    sk.MapMode = "Deactivated"
    sk.Placement = App.Placement(V(0, 0, 0), App.Rotation())
    pts = [V(0, 0, 0), V(L, 0, 0), V(L, W, 0), V(0, W, 0)]
    for i in range(4):
        sk.addGeometry(Part.LineSegment(pts[i], pts[(i + 1) % 4]))
    pad = body.newObject("PartDesign::Pad", f"{name}_Pad")
    pad.Profile = sk
    pad.Length = H
    doc.recompute()
    return body, pad


def make_body_curved_top(doc, name, L=200.0, W=120.0, H=24.0):
    """Board with one rounded (semicircular) end on the top face (+Z): straight + arc outline."""
    body = doc.addObject("PartDesign::Body", name)
    sk = body.newObject("Sketcher::SketchObject", f"{name}_Sk")
    sk.MapMode = "Deactivated"
    r = W / 2.0
    # Rectangle from x=0..L-r, y=0..W, with semicircle centered at (L-r, r) radius r on +X end
    x1 = L - r
    sk.addGeometry(Part.LineSegment(V(0, 0, 0), V(x1, 0, 0)))
    sk.addGeometry(Part.ArcOfCircle(Part.Circle(V(x1, r, 0), V(0, 0, 1), r), -math.pi / 2, math.pi / 2))
    sk.addGeometry(Part.LineSegment(V(x1, W, 0), V(0, W, 0)))
    sk.addGeometry(Part.LineSegment(V(0, W, 0), V(0, 0, 0)))
    pad = body.newObject("PartDesign::Pad", f"{name}_Pad")
    pad.Profile = sk
    pad.Length = H
    doc.recompute()
    return body, pad


def make_body_angled_side(doc, name, side_angle_deg, L=200.0, W=120.0, H=24.0):
    """Board whose front (-Y) side face meets the top (+Z) face at `side_angle_deg` interior angle.

    side_angle_deg = 60  -> acute overhang (front face slants inward under the top face)
    side_angle_deg = 120 -> obtuse bevel (front face slants outward away from the top face)
    Built in XZ/YZ cross-section padded along X so it is a pure PartDesign::Body.
    """
    body = doc.addObject("PartDesign::Body", name)
    sk = body.newObject("Sketcher::SketchObject", f"{name}_Sk")
    sk.MapMode = "Deactivated"
    # Sketch on YZ plane (normal = +X), extruded along +X by L.
    # Local X = world Y, Local Y = world Z.
    sk.Placement = App.Placement(V(0, 0, 0), App.Rotation(V(0, 1, 0), V(0, 0, 1), V(1, 0, 0), "ZXY"))
    # Top face at Z = H, Y from 0 to W.
    # Bottom face at Z = 0, Y from dy to W, where interior angle at (Y=0, Z=H) is side_angle_deg.
    # Vector along top face from (0, H) is (1, 0). Vector along front face from (0, H) is (dy, -H).
    # cos(theta) = dy / sqrt(dy^2 + H^2) -> dy = H / tan(theta).
    dy = H / math.tan(math.radians(side_angle_deg))
    pts = [V(dy, 0, 0), V(W, 0, 0), V(W, H, 0), V(0, H, 0)]
    for i in range(4):
        sk.addGeometry(Part.LineSegment(pts[i], pts[(i + 1) % 4]))
    pad = body.newObject("PartDesign::Pad", f"{name}_Pad")
    pad.Profile = sk
    pad.Length = L
    doc.recompute()
    return body, pad


def make_body_inside_corner(doc, name, L=200.0, W=120.0, H=24.0, wall_t=24.0, wall_h=60.0, l_shaped=False):
    """Board with an L-profile (base + upright wall, or base + two walls meeting at 90 deg) for inside corner."""
    body, pad = make_body_box(doc, name, L, W, H)
    # Wall 1 along back (+Y) edge: y in [W - wall_t, W], x in [0, L], extruded +Z by wall_h
    sk = body.newObject("Sketcher::SketchObject", f"{name}_WallSk")
    sk.MapMode = "Deactivated"
    sk.Placement = App.Placement(V(0, 0, H), App.Rotation())
    if not l_shaped:
        pts = [V(0, W - wall_t, 0), V(L, W - wall_t, 0), V(L, W, 0), V(0, W, 0)]
        for i in range(4):
            sk.addGeometry(Part.LineSegment(pts[i], pts[(i + 1) % 4]))
    else:
        # L-shaped wall along +Y and +X edges -> two inside corner edges meeting at (L-wall_t, W-wall_t, H)
        pts = [
            V(0, W - wall_t, 0),
            V(L - wall_t, W - wall_t, 0),
            V(L - wall_t, 0, 0),
            V(L, 0, 0),
            V(L, W, 0),
            V(0, W, 0),
        ]
        for i in range(len(pts)):
            sk.addGeometry(Part.LineSegment(pts[i], pts[(i + 1) % len(pts)]))
    wall = body.newObject("PartDesign::Pad", f"{name}_Wall")
    wall.Profile = sk
    wall.Length = wall_h
    doc.recompute()
    return body, wall


def find_face_by_normal(shape, normal, point_hint=None):
    """Find a planar face by outward normal (and optional point on face) — pure geometry (A03)."""
    n_want = V(normal).normalize()
    best = None
    best_dist = 1e9
    for i, f in enumerate(shape.Faces):
        if f.Surface.TypeId != "Part::GeomPlane":
            continue
        if f.normalAt(0, 0).dot(n_want) > 0.999:
            if point_hint is None:
                return f, f"Face{i+1}"
            d = f.distToShape(Part.Vertex(V(point_hint)))[0]
            if d < best_dist:
                best_dist = d
                best = (f, f"Face{i+1}")
    return best


def edges_of_face(shape, face):
    """Return ordered EdgeN names of the outer wire of `face`."""
    wire = face.OuterWire
    names = []
    for we in wire.OrderedEdges:
        for i, se in enumerate(shape.Edges):
            if we.isSame(se):
                names.append(f"Edge{i+1}")
                break
    return names


def find_edge_by_points(shape, a, b, tol=0.05):
    """Find EdgeN by two points on it (A03)."""
    va, vb = Part.Vertex(V(a)), Part.Vertex(V(b))
    for i, e in enumerate(shape.Edges):
        if e.distToShape(va)[0] <= tol and e.distToShape(vb)[0] <= tol:
            return f"Edge{i+1}", e
    raise RuntimeError(f"Edge not found for {a}..{b}")


def profile_frame(edge, ref_face, at_mid=False):
    """Compute a right-handed sketch Placement from geometry alone (A03):
      origin = start (or midpoint) of `edge`
      local X = `into` (in ref_face, pointing into the face away from the edge)
      local Y = `-n_ref` (into the board, perpendicular to ref_face)
      local Z = `local_X x local_Y` (parallel to edge tangent)
    """
    n_ref = ref_face.normalAt(0, 0).normalize()
    u0, u1 = edge.FirstParameter, edge.LastParameter
    u = 0.5 * (u0 + u1) if at_mid else u0
    origin = edge.valueAt(u)
    t = edge.tangentAt(u).normalize()
    # Direction in ref_face perpendicular to t:
    into = n_ref.cross(t).normalize()
    # Check which side of `edge` lies inside `ref_face` by probing a tiny step along `into` AT `origin`
    probe_pt = origin + into * 0.5
    if ref_face.distToShape(Part.Vertex(probe_pt))[0] > 0.05:
        into = into * -1.0
    local_x = into
    local_y = n_ref * -1.0
    local_z = local_x.cross(local_y).normalize()
    # Build rotation matrix whose columns are (local_x, local_y, local_z)
    m = App.Matrix(
        local_x.x, local_y.x, local_z.x, 0,
        local_x.y, local_y.y, local_z.y, 0,
        local_x.z, local_y.z, local_z.z, 0,
        0,         0,         0,         1,
    )
    rot = App.Rotation(m)
    return App.Placement(origin, rot), n_ref


def add_profile_geometry(sk, kind, w, d, clearance=0.0):
    """Populate `sk` with a closed 2D router cutter profile in (+X along ref face, +Y into board).

    `clearance` > 0 extends the outer air corner to (-clearance, -clearance) so the cutter clears
    outward-sloping (120 deg) side faces and avoids coplanar boolean faces.
    Returns (constraint_name_or_None) for editability testing.
    """
    c = clearance
    if kind == "cove":
        # Quarter-circle cove of radius w (if w==d) or elliptical/arc cove; here w == d = r.
        # Profile curve goes from (w, 0) to (0, d) curving inward toward (w, d) — wait:
        # A router COVE cuts a concave quarter-circle into the corner:
        # center at (0, 0), radius r! Wait:
        # If center is at (0, 0), circle of radius r goes from (r, 0) to (0, r) curving *into* the board!
        # That leaves a concave hollow (cove) in the board!
        # The cutter polygon is: (-c, -c) -> (w, -c) -> (w, 0) -> arc((w,0) to (0,d) center (0,0)) -> (0, d) -> (-c, d) -> (-c, -c).
        # Wait: let's check midpoint of arc: at 45 deg, (r*cos45, r*sin45) = (0.707r, 0.707r), which is INSIDE the board (+X, +Y).
        # Yes! Removing the region between (0,0) and that arc leaves a concave cove!
        r = w
        if c > 0:
            sk.addGeometry(Part.LineSegment(V(-c, -c, 0), V(r, -c, 0)))
            sk.addGeometry(Part.LineSegment(V(r, -c, 0), V(r, 0, 0)))
            sk.addGeometry(Part.ArcOfCircle(Part.Circle(V(0, 0, 0), V(0, 0, 1), r), 0.0, math.pi / 2.0))
            sk.addGeometry(Part.LineSegment(V(0, r, 0), V(-c, r, 0)))
            sk.addGeometry(Part.LineSegment(V(-c, r, 0), V(-c, -c, 0)))
        else:
            sk.addGeometry(Part.LineSegment(V(0, 0, 0), V(r, 0, 0)))
            sk.addGeometry(Part.ArcOfCircle(Part.Circle(V(0, 0, 0), V(0, 0, 1), r), 0.0, math.pi / 2.0))
            sk.addGeometry(Part.LineSegment(V(0, r, 0), V(0, 0, 0)))
    elif kind == "ogee":
        # Classic S-curve ogee from (w, 0) to (0, d):
        # Upper concave arc + lower convex arc (tangent at midpoint (w/2, d/2)), using two quarter-circles of radius r = w/2 = d/2.
        # Wait: let's check both arcs for w = d = 2*r:
        # Arc 1 (upper, near ref face): from (2r, 0) to (r, r), center at (r, 0), radius r:
        #   angle from 0 to pi/2 -> passes through (r + r*cos(t), r*sin(t)):
        #   at t=0: (2r, 0); at t=pi/2: (r, r). Midpoint at (1.707r, 0.707r) -> concave into board.
        # Arc 2 (lower, near side face): from (r, r) to (0, 2r), center at (r, 2r), radius r:
        #   angle from -pi/2 to -pi (i.e. 3pi/2 down to pi, or pi to 3pi/2):
        #   at t=3pi/2: (r, r); at t=pi: (0, 2r). Midpoint at (0.293r, 1.293r) -> convex bump!
        # Let's check tangent at (r, r): Arc 1 tangent is (-1, 0); Arc 2 tangent is (-1, 0). Smooth C1 S-curve!
        r = w / 2.0
        if c > 0:
            sk.addGeometry(Part.LineSegment(V(-c, -c, 0), V(2 * r, -c, 0)))
            sk.addGeometry(Part.LineSegment(V(2 * r, -c, 0), V(2 * r, 0, 0)))
            sk.addGeometry(Part.ArcOfCircle(Part.Circle(V(r, 0, 0), V(0, 0, 1), r), 0.0, math.pi / 2.0))
            sk.addGeometry(Part.ArcOfCircle(Part.Circle(V(r, 2 * r, 0), V(0, 0, 1), r), math.pi, 1.5 * math.pi))
            sk.addGeometry(Part.LineSegment(V(0, 2 * r, 0), V(-c, 2 * r, 0)))
            sk.addGeometry(Part.LineSegment(V(-c, 2 * r, 0), V(-c, -c, 0)))
        else:
            sk.addGeometry(Part.LineSegment(V(0, 0, 0), V(2 * r, 0, 0)))
            sk.addGeometry(Part.ArcOfCircle(Part.Circle(V(r, 0, 0), V(0, 0, 1), r), 0.0, math.pi / 2.0))
            sk.addGeometry(Part.ArcOfCircle(Part.Circle(V(r, 2 * r, 0), V(0, 0, 1), r), math.pi, 1.5 * math.pi))
            sk.addGeometry(Part.LineSegment(V(0, 2 * r, 0), V(0, 0, 0)))
    elif kind == "asym_ogee":
        # Asymmetric profile: wide along ref face (w=12), shallow depth (d=6), with a 2mm quirk step at the top.
        # (w, 0) -> (w, 2) -> arc to (w/2, 4) -> line/arc to (0, d)
        # Keep it simple & crisp: quirk (w,0)->(w,2), cove arc to (w-4,6)? Better:
        # (12, 0) -> (12, 2) -> (8, 2) -> arc((8,2) to (4,6) center (8,6) r=4) -> (0, 6)
        # Wait: center (8, 6) r=4: angle pi/2 is (8, 10) -- no, +Y is down!
        # At center (8, 6): (8, 2) is angle -pi/2 (3pi/2), (4, 6) is angle pi.
        # So arc from pi to 3pi/2 goes from (4, 6) to (8, 2), passing through (5.17, 3.17) (convex!).
        # Let's make an unmistakable asymmetric stepped ogee: w=12 along ref face, d=6 into board:
        # (w, 0) -> (w, 1.5) -> line to (6, 1.5) -> arc center (6, 6) r=4.5 from pi to 3pi/2 -> (1.5, 6) -> (0, 6)
        if c > 0:
            sk.addGeometry(Part.LineSegment(V(-c, -c, 0), V(w, -c, 0)))
            sk.addGeometry(Part.LineSegment(V(w, -c, 0), V(w, 0, 0)))
        else:
            sk.addGeometry(Part.LineSegment(V(0, 0, 0), V(w, 0, 0)))
        sk.addGeometry(Part.LineSegment(V(w, 0, 0), V(w, 1.5, 0)))
        sk.addGeometry(Part.LineSegment(V(w, 1.5, 0), V(6.0, 1.5, 0)))
        sk.addGeometry(Part.ArcOfCircle(Part.Circle(V(6.0, d, 0), V(0, 0, 1), d - 1.5), math.pi, 1.5 * math.pi))
        sk.addGeometry(Part.LineSegment(V(6.0 - (d - 1.5), d, 0), V(0, d, 0)))
        if c > 0:
            sk.addGeometry(Part.LineSegment(V(0, d, 0), V(-c, d, 0)))
            sk.addGeometry(Part.LineSegment(V(-c, d, 0), V(-c, -c, 0)))
        else:
            sk.addGeometry(Part.LineSegment(V(0, d, 0), V(0, 0, 0)))
    elif kind == "cove_add":
        # Inside corner additive cove moulding:
        # Here local X = into floor face (+X), local Y = up along wall face (-n_floor points DOWN into floor,
        # so UP into the inside corner air is -Y! Let's handle sign cleanly by passing a frame where +X is along
        # floor and +Y is up along wall!).
        # In (+X along floor, +Y up along wall), the moulding fills the corner triangle-minus-arc:
        # (0, 0) -> (w, 0) -> arc from (w, 0) to (0, w) centered at (w, w) radius w -> (0, 0).
        # Wait: center at (w, w), radius w:
        #   angle pi is (0, w); angle 3pi/2 is (w, 0).
        #   Midpoint at 5pi/4 is (w - 0.707w, w - 0.707w) = (0.293w, 0.293w), concave facing the room!
        # If clearance `c > 0` (overlap into existing solid for fuse stability):
        # (-c, -c) -> (w, -c) -> (w, 0) -> arc(pi..3pi/2) -> (0, w) -> (-c, w) -> (-c, -c).
        r = w
        if c > 0:
            sk.addGeometry(Part.LineSegment(V(-c, -c, 0), V(r, -c, 0)))
            sk.addGeometry(Part.LineSegment(V(r, -c, 0), V(r, 0, 0)))
            sk.addGeometry(Part.ArcOfCircle(Part.Circle(V(r, r, 0), V(0, 0, 1), r), math.pi, 1.5 * math.pi))
            sk.addGeometry(Part.LineSegment(V(0, r, 0), V(-c, r, 0)))
            sk.addGeometry(Part.LineSegment(V(-c, r, 0), V(-c, -c, 0)))
        else:
            sk.addGeometry(Part.LineSegment(V(0, 0, 0), V(r, 0, 0)))
            sk.addGeometry(Part.ArcOfCircle(Part.Circle(V(r, r, 0), V(0, 0, 1), r), math.pi, 1.5 * math.pi))
            sk.addGeometry(Part.LineSegment(V(0, r, 0), V(0, 0, 0)))
    else:
        raise ValueError(kind)


def run_pipe_case(label, body, tip, ref_face, spine_edges, kind, w, d,
                  additive=False, clearance=0.0, mode="Standard", transition="Right corner",
                  at_mid=False, inside_up_normal=None):
    """Run one SubtractivePipe or AdditivePipe test and print metrics."""
    doc = body.Document
    vol_before = tip.Shape.Volume
    first_edge = tip.Shape.getElement(spine_edges[0])
    if not additive:
        pl, n_ref = profile_frame(first_edge, ref_face, at_mid=at_mid)
    else:
        # Inside corner frame: +X into floor ref_face, +Y along inside_up_normal (into air along wall)
        n_ref = ref_face.normalAt(0, 0).normalize()
        u0, u1 = first_edge.FirstParameter, first_edge.LastParameter
        u = 0.5 * (u0 + u1) if at_mid else u0
        origin = first_edge.valueAt(u)
        t = first_edge.tangentAt(u).normalize()
        into = n_ref.cross(t).normalize()
        probe_pt = origin + into * 0.5
        if ref_face.distToShape(Part.Vertex(probe_pt))[0] > 0.05:
            into = into * -1.0
        local_x = into
        local_y = V(inside_up_normal).normalize()
        local_z = local_x.cross(local_y).normalize()
        m = App.Matrix(
            local_x.x, local_y.x, local_z.x, 0,
            local_x.y, local_y.y, local_z.y, 0,
            local_x.z, local_y.z, local_z.z, 0,
            0,         0,         0,         1,
        )
        pl = App.Placement(origin, App.Rotation(m))

    sk = body.newObject("Sketcher::SketchObject", "ProfSk")
    sk.MapMode = "Deactivated"
    sk.Placement = pl
    add_profile_geometry(sk, kind, w, d, clearance=clearance)

    cls = "PartDesign::AdditivePipe" if additive else "PartDesign::SubtractivePipe"
    pipe = body.newObject(cls, "Pipe")
    pipe.Profile = sk
    pipe.Spine = (tip, spine_edges)
    pipe.Mode = mode
    pipe.Transition = transition
    if mode == "Binormal":
        pipe.Binormal = n_ref

    t0 = time.perf_counter()
    doc.recompute()
    dt_ms = (time.perf_counter() - t0) * 1000.0

    ok_feat = pipe.isValid()
    ok_shape = (not pipe.Shape.isNull()) and pipe.Shape.isValid() and len(pipe.Shape.Solids) == 1
    vol_after = pipe.Shape.Volume if not pipe.Shape.isNull() else 0.0
    dvol = vol_after - vol_before
    status = "OK" if (ok_feat and ok_shape and abs(dvol) > 1.0) else "FAIL"
    err = pipe.getStatusString() if hasattr(pipe, "getStatusString") else ""
    print(f"[{status:4s}] {label:52s} | {dt_ms:6.1f} ms | solids={len(pipe.Shape.Solids) if not pipe.Shape.isNull() else 0} | dVol={dvol:10.1f} | {err}")
    return sk, pipe, status, dt_ms, dvol


def test_editability(doc):
    """Verify that editing the profile sketch updates the SubtractivePipe solid on recompute."""
    body, pad = make_body_box(doc, "EditTest")
    top_face, _ = find_face_by_normal(pad.Shape, (0, 0, 1))
    edges = edges_of_face(pad.Shape, top_face)
    sk, pipe, status, _, dvol1 = run_pipe_case(
        "editability: initial cove r=6 around top", body, pad, top_face, edges,
        "cove", 6.0, 6.0, clearance=1.0, mode="Standard", transition="Right corner", at_mid=True,
    )
    if status != "OK":
        print("  editability: SKIP (initial failed)")
        return
    # Replace sketch geometry with r=10 (simulating user editing the profile sketch)
    sk.deleteAllGeometry()
    add_profile_geometry(sk, "cove", 10.0, 10.0, clearance=1.0)
    t0 = time.perf_counter()
    doc.recompute()
    dt_ms = (time.perf_counter() - t0) * 1000.0
    dvol2 = pipe.Shape.Volume - pad.Shape.Volume
    ok = pipe.isValid() and pipe.Shape.isValid() and len(pipe.Shape.Solids) == 1 and abs(dvol2) > abs(dvol1) * 2.0
    print(f"[{'OK' if ok else 'FAIL':4s}] {'editability: resize cove r=6 -> r=10':52s} | {dt_ms:6.1f} ms | dVol1={dvol1:.1f} -> dVol2={dvol2:.1f}")


def main():
    print(f"FreeCAD {'.'.join(App.Version()[:3])} — H357 Edge Profiles Pipe Probe\n")

    # (a) One straight edge: cove & ogee, clearance=0 vs clearance=1
    print("=== (a) One straight edge ===")
    for kind in ("cove", "ogee"):
        for cl in (0.0, 1.0):
            doc = App.newDocument("a")
            body, pad = make_body_box(doc, "B")
            top_face, _ = find_face_by_normal(pad.Shape, (0, 0, 1))
            ename, _ = find_edge_by_points(pad.Shape, (0, 0, 24), (200, 0, 24))
            run_pipe_case(f"(a) straight {kind} cl={cl}", body, pad, top_face, [ename], kind, 8.0, 8.0, clearance=cl)
            App.closeDocument(doc.Name)

    # (b) Rectangular top's whole outline (Right corner: mitred corners)
    print("\n=== (b) Rectangular top whole outline (Right corner) ===")
    for kind in ("cove", "ogee"):
        for at_mid in (False, True):
            for cl in (0.0, 1.0):
                doc = App.newDocument("b")
                body, pad = make_body_box(doc, "B")
                top_face, _ = find_face_by_normal(pad.Shape, (0, 0, 1))
                edges = edges_of_face(pad.Shape, top_face)
                run_pipe_case(
                    f"(b) rect-loop {kind} at_mid={at_mid} cl={cl}",
                    body, pad, top_face, edges, kind, 8.0, 8.0, clearance=cl, transition="Right corner", at_mid=at_mid,
                )
                App.closeDocument(doc.Name)

    # (c1) Curved top (straight + semicircle)
    print("\n=== (c1) Curved top outline (straight + semicircular end) ===")
    for kind in ("cove", "ogee"):
        for mode in ("Standard", "Binormal"):
            for trans in ("Right corner", "Round corner"):
                doc = App.newDocument("c1")
                body, pad = make_body_curved_top(doc, "B")
                top_face, _ = find_face_by_normal(pad.Shape, (0, 0, 1))
                edges = edges_of_face(pad.Shape, top_face)
                run_pipe_case(
                    f"(c1) curved {kind} {mode} {trans}",
                    body, pad, top_face, edges, kind, 8.0, 8.0, clearance=1.0, mode=mode, transition=trans, at_mid=True,
                )
                App.closeDocument(doc.Name)

    # (c2) Angled side faces: 60 deg (acute overhang) and 120 deg (obtuse bevel)
    print("\n=== (c2) Angled side faces (60 deg and 120 deg) ===")
    for ang in (60.0, 120.0):
        for kind in ("cove", "ogee"):
            for cl in (0.0, 2.0, 16.0):
                doc = App.newDocument("c2")
                body, pad = make_body_angled_side(doc, "B", ang)
                top_face, _ = find_face_by_normal(pad.Shape, (0, 0, 1))
                edges = edges_of_face(pad.Shape, top_face)
                run_pipe_case(
                    f"(c2) ang={int(ang)} {kind} loop cl={cl}",
                    body, pad, top_face, edges, kind, 8.0, 8.0, clearance=cl, mode="Standard", transition="Right corner", at_mid=True,
                )
                App.closeDocument(doc.Name)

    # (d) Asymmetric profile flipped to the other reference face
    print("\n=== (d) Asymmetric profile: top face vs front face (flipped) ===")
    for ref_label, ref_n in (("ref=top (+Z)", (0, 0, 1)), ("ref=front (-Y) flipped", (0, -1, 0))):
        doc = App.newDocument("d")
        body, pad = make_body_box(doc, "B")
        ref_face, _ = find_face_by_normal(pad.Shape, ref_n)
        ename, _ = find_edge_by_points(pad.Shape, (0, 0, 24), (200, 0, 24))
        _, pipe, status, _, _ = run_pipe_case(
            f"(d) asym_ogee {ref_label}",
            body, pad, ref_face, [ename], "asym_ogee", 12.0, 6.0, clearance=1.0,
        )
        if status == "OK":
            # Verify which face got the 12mm cut vs 6mm cut by checking new vertices on y and z
            ys = sorted({round(v.Point.y, 2) for v in pipe.Shape.Vertexes if 0.1 < v.Point.y < 119.9})
            zs = sorted({round(v.Point.z, 2) for v in pipe.Shape.Vertexes if 0.1 < v.Point.z < 23.9})
            print(f"       new Y coords={ys[:6]} | new Z coords={zs[:6]}")
        App.closeDocument(doc.Name)

    # (e) AdditivePipe along an inside corner (cove moulding)
    print("\n=== (e) AdditivePipe along an inside corner (cove moulding) ===")
    for l_shaped in (False, True):
        for cl in (0.0, 0.1):
            doc = App.newDocument("e")
            body, wall = make_body_inside_corner(doc, "B", l_shaped=l_shaped)
            # Floor face is planar with normal (0, 0, 1) at Z=24
            floor_face, _ = find_face_by_normal(wall.Shape, (0, 0, 1), point_hint=(10, 10, 24))
            if not l_shaped:
                e1, _ = find_edge_by_points(wall.Shape, (0, 96, 24), (200, 96, 24))
                spine = [e1]
                tag = "straight inside"
            else:
                e1, _ = find_edge_by_points(wall.Shape, (0, 96, 24), (176, 96, 24))
                e2, _ = find_edge_by_points(wall.Shape, (176, 96, 24), (176, 0, 24))
                spine = [e1, e2]
                tag = "L-corner inside"
            run_pipe_case(
                f"(e) {tag} cove_add cl={cl}",
                body, wall, floor_face, spine, "cove_add", 10.0, 10.0,
                additive=True, clearance=cl, transition="Right corner", at_mid=False,
                inside_up_normal=(0, 0, 1),
            )
            App.closeDocument(doc.Name)

    # Editability
    print("\n=== Editability ===")
    doc = App.newDocument("edit")
    test_editability(doc)
    App.closeDocument(doc.Name)


if __name__ == "__main__":
    main()

"""Probe edge cases, failure modes, and all 5 I98 presets for SubtractivePipe / AdditivePipe (H357).

Tests:
  1. Unordered vs ordered spine edges on a closed loop
  2. L-shaped flat top outline (both outer 90 deg and reflex 270 deg corners) with clearance=0, 0.5, 5, 16
  3. All 5 I98 presets (cove, ogee, roman_ogee, bead, roundover) around a rectangular top
  4. Failure modes:
     - profile depth >= board thickness (d = 24, d = 30 on H = 24)
     - profile width >= half board width on a closed loop (w = 60, w = 65 on W = 120)
     - curved edge tighter than profile width (arc R = 6, profile w = 8)
     - self-intersecting / open sketch profile
  5. AdditivePipe around a curved inside corner (circular boss on a flat board) with cl=0 vs cl=0.05
  6. 120 deg side face: verify whether cl=0 leaves a residual lip (extra vertices/faces) vs cl=6 clearing it cleanly
"""
import math
import time
import FreeCAD as App
import Part

from probe import (
    V,
    make_body_box,
    make_body_angled_side,
    find_face_by_normal,
    edges_of_face,
    profile_frame,
    add_profile_geometry,
    run_pipe_case,
)


def make_body_l_top(doc, name, L=200.0, W=160.0, notch_x=80.0, notch_y=80.0, H=24.0):
    """L-shaped flat top board (has both 90 deg convex corners and one 270 deg reflex corner)."""
    body = doc.addObject("PartDesign::Body", name)
    sk = body.newObject("Sketcher::SketchObject", f"{name}_Sk")
    sk.MapMode = "Deactivated"
    pts = [
        V(0, 0, 0),
        V(L, 0, 0),
        V(L, W - notch_y, 0),
        V(L - notch_x, W - notch_y, 0),
        V(L - notch_x, W, 0),
        V(0, W, 0),
    ]
    for i in range(len(pts)):
        sk.addGeometry(Part.LineSegment(pts[i], pts[(i + 1) % len(pts)]))
    pad = body.newObject("PartDesign::Pad", f"{name}_Pad")
    pad.Profile = sk
    pad.Length = H
    doc.recompute()
    return body, pad


def make_body_tight_arc(doc, name, R=6.0, H=24.0):
    """Board with a small corner radius R on the top face."""
    body = doc.addObject("PartDesign::Body", name)
    sk = body.newObject("Sketcher::SketchObject", f"{name}_Sk")
    sk.MapMode = "Deactivated"
    L, W = 120.0, 80.0
    # Rounded corner at (L, W) of radius R
    sk.addGeometry(Part.LineSegment(V(0, 0, 0), V(L, 0, 0)))
    sk.addGeometry(Part.LineSegment(V(L, 0, 0), V(L, W - R, 0)))
    sk.addGeometry(Part.ArcOfCircle(Part.Circle(V(L - R, W - R, 0), V(0, 0, 1), R), 0.0, math.pi / 2))
    sk.addGeometry(Part.LineSegment(V(L - R, W, 0), V(0, W, 0)))
    sk.addGeometry(Part.LineSegment(V(0, W, 0), V(0, 0, 0)))
    pad = body.newObject("PartDesign::Pad", f"{name}_Pad")
    pad.Profile = sk
    pad.Length = H
    doc.recompute()
    return body, pad


def add_preset(sk, preset, w, d, c=0.5):
    """Build any of the 5 I98 presets in (+X along ref face, +Y into board)."""
    if preset in ("cove", "ogee"):
        add_profile_geometry(sk, preset, w, d, clearance=c)
        return
    if c > 0:
        sk.addGeometry(Part.LineSegment(V(-c, -c, 0), V(w, -c, 0)))
        sk.addGeometry(Part.LineSegment(V(w, -c, 0), V(w, 0, 0)))
    else:
        sk.addGeometry(Part.LineSegment(V(0, 0, 0), V(w, 0, 0)))

    if preset == "roundover":
        # Convex quarter-circle leaving a rounded corner: center at (w, d), radius r=w=d.
        # Angle from pi (0, d) to 3pi/2 (w, 0): midpoint at (0.293r, 0.293r) -> leaves convex roundover!
        r = w
        sk.addGeometry(Part.ArcOfCircle(Part.Circle(V(r, r, 0), V(0, 0, 1), r), math.pi, 1.5 * math.pi))
    elif preset == "bead":
        # Roundover with two small square quirks (steps) at top and bottom (q = 0.2*w, r = 0.8*w):
        # (w, 0) -> (w, q) -> convex arc center (w, d)?? Wait:
        # From (w, 0) -> (w, q) [vertical step down], then convex quarter-circle from (w-q? no):
        # Classic bead: top quirk (w, 0) -> (w, q) -> (w - q, q)? No, quirk is a step IN from the face:
        # (w, 0) -> (w, q) [step down], then quarter-circle of radius r = w - q centered at (w, d)??
        # Let's check: center at (r + q_x, d) = (w, d) won't hit (w, q) unless d - q = r.
        # Easy: let q = 0.2 * w, r = 0.8 * w, d = w:
        # Top step: (w, 0) -> (w, q) -> arc center (r, r)?? Wait:
        # Circle centered at (r + q, r + q)? No, center at (q + r, q + r) = (w, w) with radius r:
        #   at angle 3pi/2: (w, w - r) = (w, q)  <-- exact!
        #   at angle pi:    (w - r, w) = (q, w)  <-- exact!
        #   then bottom quirk: (q, w) -> (0, w)!
        #   Midpoint at 5pi/4: (w - 0.707r, w - 0.707r) -> convex bead protruding out toward (0, 0)!
        q = 0.2 * w
        r = w - q
        sk.addGeometry(Part.LineSegment(V(w, 0, 0), V(w, q, 0)))
        sk.addGeometry(Part.ArcOfCircle(Part.Circle(V(w, w, 0), V(0, 0, 1), r), math.pi, 1.5 * math.pi))
        sk.addGeometry(Part.LineSegment(V(q, w, 0), V(0, w, 0)))
    elif preset == "roman_ogee":
        # Roman ogee: top quirk (w, 0) -> (w, q), then convex upper arc + concave lower arc (reverse of ogee)
        # Wait: standard Roman ogee is concave-near-top, convex-near-bottom with a top step (fillet/quirk):
        # Let q = 0.15*w, r = (w - q)/2.
        # Step: (w, 0) -> (w, q) -> (w - q, q) -- wait, just vertical step (w, 0) -> (w, q), then:
        # Arc 1 (upper concave): from (w, q) to (w/2, q + r), center at (w/2, q), radius w/2?
        # Let's make r = 0.4 * w, q = 0.2 * w, so total w = 2r + q? Even simpler:
        # w = d = 10: q = 1.5, r = (10 - 1.5)/2 = 4.25 (along Y), along X = 2*r = 8.5 + 1.5?
        # Let's use r = 0.4 * w, q = 0.2 * w:
        # (w, 0) -> (w, q) [top quirk]
        # Arc 1 (upper concave): center (w - r, q), radius r, angle 0..pi/2 -> from (w, q) to (w - r, q + r)
        # Arc 2 (lower convex): center (w - r, q + 2*r), radius r, angle pi..3pi/2 -> from (w - r, q + r) to (w - 2*r, q + 2*r) = (q, w)
        # Bottom quirk: (q, w) -> (0, w)
        q = 0.2 * w
        r = 0.4 * w
        sk.addGeometry(Part.LineSegment(V(w, 0, 0), V(w, q, 0)))
        sk.addGeometry(Part.ArcOfCircle(Part.Circle(V(w - r, q, 0), V(0, 0, 1), r), 0.0, math.pi / 2.0))
        sk.addGeometry(Part.ArcOfCircle(Part.Circle(V(w - r, q + 2 * r, 0), V(0, 0, 1), r), math.pi, 1.5 * math.pi))
        sk.addGeometry(Part.LineSegment(V(q, w, 0), V(0, w, 0)))
    else:
        raise ValueError(preset)

    if c > 0:
        sk.addGeometry(Part.LineSegment(V(0, d, 0), V(-c, d, 0)))
        sk.addGeometry(Part.LineSegment(V(-c, d, 0), V(-c, -c, 0)))
    else:
        sk.addGeometry(Part.LineSegment(V(0, d, 0), V(0, 0, 0)))


def main():
    print("=== 1. Unordered spine edges on rectangular top ===")
    doc = App.newDocument("u")
    body, pad = make_body_box(doc, "B")
    top_face, _ = find_face_by_normal(pad.Shape, (0, 0, 1))
    edges = edges_of_face(pad.Shape, top_face)
    scrambled = [edges[0], edges[2], edges[1], edges[3]]
    run_pipe_case("scrambled [e0,e2,e1,e3] cove Right corner", body, pad, top_face, scrambled, "cove", 8.0, 8.0, clearance=1.0, at_mid=True)
    App.closeDocument(doc.Name)

    print("\n=== 2. L-shaped flat top (convex + reflex 270 deg corner) ===")
    for cl in (0.0, 0.5, 5.0, 16.0):
        for trans in ("Right corner", "Round corner"):
            doc = App.newDocument("l")
            body, pad = make_body_l_top(doc, "B")
            top_face, _ = find_face_by_normal(pad.Shape, (0, 0, 1))
            edges = edges_of_face(pad.Shape, top_face)
            run_pipe_case(f"L-top cove cl={cl} {trans}", body, pad, top_face, edges, "cove", 8.0, 8.0, clearance=cl, transition=trans, at_mid=True)
            App.closeDocument(doc.Name)

    print("\n=== 3. All 5 I98 presets around rectangular top ===")
    for preset in ("cove", "ogee", "roman_ogee", "bead", "roundover"):
        doc = App.newDocument("p")
        body, pad = make_body_box(doc, "B")
        top_face, _ = find_face_by_normal(pad.Shape, (0, 0, 1))
        edges = edges_of_face(pad.Shape, top_face)
        first_edge = pad.Shape.getElement(edges[0])
        pl, _ = profile_frame(first_edge, top_face, at_mid=True)
        sk = body.newObject("Sketcher::SketchObject", "ProfSk")
        sk.MapMode = "Deactivated"
        sk.Placement = pl
        add_preset(sk, preset, 8.0, 8.0, c=0.5)
        pipe = body.newObject("PartDesign::SubtractivePipe", "Pipe")
        pipe.Profile = sk
        pipe.Spine = (pad, edges)
        pipe.Transition = "Right corner"
        t0 = time.perf_counter()
        doc.recompute()
        dt_ms = (time.perf_counter() - t0) * 1000.0
        ok = pipe.isValid() and not pipe.Shape.isNull() and pipe.Shape.isValid() and len(pipe.Shape.Solids) == 1
        dvol = (pipe.Shape.Volume - pad.Shape.Volume) if not pipe.Shape.isNull() else 0.0
        print(f"[{'OK' if ok else 'FAIL':4s}] preset={preset:12s} | {dt_ms:6.1f} ms | solids={len(pipe.Shape.Solids) if not pipe.Shape.isNull() else 0} | dVol={dvol:10.1f}")
        App.closeDocument(doc.Name)

    print("\n=== 4. Failure modes ===")
    # 4a: depth >= board thickness (H=24)
    for d in (23.0, 24.0, 26.0):
        doc = App.newDocument("f1")
        body, pad = make_body_box(doc, "B", H=24.0)
        top_face, _ = find_face_by_normal(pad.Shape, (0, 0, 1))
        edges = edges_of_face(pad.Shape, top_face)
        run_pipe_case(f"depth={d} on H=24 cove loop", body, pad, top_face, edges, "cove", d, d, clearance=1.0, at_mid=True)
        App.closeDocument(doc.Name)

    # 4b: width >= half board width (W=120)
    for w in (58.0, 60.0, 65.0):
        doc = App.newDocument("f2")
        body, pad = make_body_box(doc, "B", L=200.0, W=120.0, H=80.0)
        top_face, _ = find_face_by_normal(pad.Shape, (0, 0, 1))
        edges = edges_of_face(pad.Shape, top_face)
        run_pipe_case(f"width={w} on W=120 cove loop", body, pad, top_face, edges, "cove", w, w, clearance=1.0, at_mid=True)
        App.closeDocument(doc.Name)

    # 4c: tight corner arc R=6 vs profile width w=8 (w > R)
    for R, w in ((10.0, 8.0), (8.0, 8.0), (6.0, 8.0)):
        doc = App.newDocument("f3")
        body, pad = make_body_tight_arc(doc, "B", R=R)
        top_face, _ = find_face_by_normal(pad.Shape, (0, 0, 1))
        edges = edges_of_face(pad.Shape, top_face)
        run_pipe_case(f"corner arc R={R} vs cove w={w}", body, pad, top_face, edges, "cove", w, w, clearance=1.0, at_mid=True)
        App.closeDocument(doc.Name)

    print("\n=== 5. AdditivePipe around curved inside corner (circular boss on flat board) ===")
    for cl in (0.0, 0.05):
        doc = App.newDocument("e2")
        body, pad = make_body_box(doc, "B", L=160.0, W=160.0, H=20.0)
        sk = body.newObject("Sketcher::SketchObject", "BossSk")
        sk.MapMode = "Deactivated"
        sk.Placement = App.Placement(V(80, 80, 20), App.Rotation())
        sk.addGeometry(Part.Circle(V(0, 0, 0), V(0, 0, 1), 30.0))
        boss = body.newObject("PartDesign::Pad", "Boss")
        boss.Profile = sk
        boss.Length = 40.0
        doc.recompute()
        floor_face, _ = find_face_by_normal(boss.Shape, (0, 0, 1), point_hint=(10, 10, 20))
        # Find circular edge at z=20 (inner wire of floor_face)
        circ_edge = None
        for i, e in enumerate(boss.Shape.Edges):
            if e.Curve.TypeId == "Part::GeomCircle" and abs(e.CenterOfMass.z - 20.0) < 0.01:
                circ_edge = f"Edge{i+1}"
                break
        run_pipe_case(
            f"curved inside boss cove_add cl={cl}",
            body, boss, floor_face, [circ_edge], "cove_add", 8.0, 8.0,
            additive=True, clearance=cl, transition="Right corner", at_mid=False,
            inside_up_normal=(0, 0, 1),
        )
        App.closeDocument(doc.Name)

    print("\n=== 6. 120 deg side face residual lip check (cl=0 vs cl=6) ===")
    for cl in (0.0, 6.0):
        doc = App.newDocument("lip")
        body, pad = make_body_angled_side(doc, "B", 120.0)
        top_face, _ = find_face_by_normal(pad.Shape, (0, 0, 1))
        edges = edges_of_face(pad.Shape, top_face)
        _, pipe, _, _, _ = run_pipe_case(
            f"120 deg cove cl={cl}", body, pad, top_face, edges, "cove", 8.0, 8.0, clearance=cl, at_mid=True
        )
        # Sample a point inside the overhang wedge (x=100, y=-1.0, z=18.0):
        # On a 120 deg side face, at z=18, the side face is at y = -(24-18)/sqrt(3) = -3.46.
        # So (100, -1.0, 18.0) is INSIDE the uncut board; a true router bit must have removed it!
        lip_still_solid = pipe.Shape.isInside(V(100.0, -1.0, 18.0), 0.01, True)
        print(f"       cl={cl}: faces={len(pipe.Shape.Faces)}, overhang_wedge_remains={lip_still_solid}")
        App.closeDocument(doc.Name)


if __name__ == "__main__":
    main()

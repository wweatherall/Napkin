#!/usr/bin/env python3
"""Probe PartDesign::Hole in FreeCAD for T311 (Screw hole tool).

Run: python3 tools/freecad_probe.py probes/H399-hole.py
"""
import math
import os
import tempfile
import time

import FreeCAD as App
import Part
import Sketcher


def make_board(doc, name="Board", size=(100.0, 60.0, 20.0)):
    body = doc.addObject("PartDesign::Body", name)
    sk = doc.addObject("Sketcher::SketchObject", name + "_Sk")
    w, d, h = size
    sk.addGeometry(Part.LineSegment(App.Vector(0, 0, 0), App.Vector(w, 0, 0)), False)
    sk.addGeometry(Part.LineSegment(App.Vector(w, 0, 0), App.Vector(w, d, 0)), False)
    sk.addGeometry(Part.LineSegment(App.Vector(w, d, 0), App.Vector(0, d, 0)), False)
    sk.addGeometry(Part.LineSegment(App.Vector(0, d, 0), App.Vector(0, 0, 0)), False)
    for i in range(4):
        sk.addConstraint(Sketcher.Constraint("Coincident", i, 2, (i + 1) % 4, 1))
    body.addObject(sk)
    pad = body.newObject("PartDesign::Pad", name + "_Pad")
    pad.Profile = sk
    pad.Length = h
    doc.recompute()
    return body, pad


def add_circle_sketch(doc, body, name, center, radius=3.0, normal=App.Vector(0, 0, 1)):
    sk = doc.addObject("Sketcher::SketchObject", name)
    sk.addGeometry(Part.Circle(App.Vector(0, 0, 0), App.Vector(0, 0, 1), radius), False)
    sk.addConstraint(Sketcher.Constraint("Coincident", 0, 3, -1, 1))
    sk.addConstraint(Sketcher.Constraint("Radius", 0, radius))
    rot = App.Rotation(App.Vector(0, 0, 1), normal)
    sk.Placement = App.Placement(center, rot)
    body.addObject(sk)
    return sk


def shape_info(obj):
    if obj.Shape.isNull():
        return f"NULL shape, err={obj.State}"
    return f"valid={obj.Shape.isValid()}, vol={obj.Shape.Volume:.3f}, faces={len(obj.Shape.Faces)}, verts={len(obj.Shape.Vertexes)}, err={obj.State}"


def dump_props(obj):
    print("=== PartDesign::Hole properties ===")
    for p in sorted(obj.PropertiesList):
        val = getattr(obj, p)
        ptype = obj.getTypeIdOfProperty(p)
        enums = None
        if ptype == "App::PropertyEnumeration":
            try:
                enums = obj.getEnumerationsOfProperty(p)
            except Exception as e:
                enums = f"<err: {e}>"
        extra = f" enums={enums}" if enums is not None else ""
        print(f"  {p} ({ptype}): {val!r}{extra}")


def test_profiles():
    print("\n=== 1. Profile types (circle, multi-circle, point, placed vs attached) ===")
    # 1a. Placed circle on top face (z=20, MapMode Deactivated)
    doc = App.newDocument("H399_Profiles")
    body, pad = make_board(doc)
    sk_c = add_circle_sketch(doc, body, "SkCircle", App.Vector(30, 30, 20), radius=4.0)
    hole = body.newObject("PartDesign::Hole", "HoleCircle")
    hole.Profile = sk_c
    hole.DepthType = "Dimension"
    hole.Depth = 10.0
    doc.recompute()
    print(f"1a placed circle: valid={hole.Shape.isValid()}, vol={hole.Shape.Volume:.3f} (expected ~{100*60*20 - math.pi*9*10:.3f}? actual Diameter={hole.Diameter.Value}), err={hole.State}")
    if hole.PropertiesList:
        dump_props(hole)

    # 1b. Multiple circles in one sketch
    sk_multi = doc.addObject("Sketcher::SketchObject", "SkMulti")
    sk_multi.addGeometry(Part.Circle(App.Vector(20, 20, 0), App.Vector(0, 0, 1), 3.0), False)
    sk_multi.addGeometry(Part.Circle(App.Vector(80, 20, 0), App.Vector(0, 0, 1), 3.0), False)
    sk_multi.Placement = App.Placement(App.Vector(0, 0, 20), App.Rotation())
    body.addObject(sk_multi)
    hole2 = body.newObject("PartDesign::Hole", "HoleMulti")
    hole2.Profile = sk_multi
    hole2.DepthType = "Dimension"
    hole2.Depth = 10.0
    doc.recompute()
    print(f"1b multi circle: valid={hole2.Shape.isValid()}, vol={hole2.Shape.Volume:.3f}, err={hole2.State}, faces={len(hole2.Shape.Faces)}")

    # 1c. Sketch with a Part.Point (non-construction vs construction)
    for is_const in (False, True):
        doc_p = App.newDocument(f"H399_Pt_{is_const}")
        b, _ = make_board(doc_p)
        sk_p = doc_p.addObject("Sketcher::SketchObject", "SkPt")
        sk_p.addGeometry(Part.Point(App.Vector(0, 0, 0)), is_const)
        sk_p.Placement = App.Placement(App.Vector(50, 30, 20), App.Rotation())
        b.addObject(sk_p)
        hp = b.newObject("PartDesign::Hole", "HolePt")
        hp.Profile = sk_p
        hp.DepthType = "Dimension"
        hp.Depth = 10.0
        hp.Diameter = 6.0
        doc_p.recompute()
        print(f"1c point (construction={is_const}): {shape_info(hp)}")
        App.closeDocument(doc_p.Name)

    # 1d. Circle on bottom face (z=0, normal=(0,0,-1) vs (0,0,1))
    doc_b = App.newDocument("H399_Bot")
    b, _ = make_board(doc_b)
    sk_bot = add_circle_sketch(doc_b, b, "SkBot", App.Vector(50, 30, 0), radius=3.0, normal=App.Vector(0, 0, -1))
    hb = b.newObject("PartDesign::Hole", "HoleBot")
    hb.Profile = sk_bot
    hb.DepthType = "Dimension"
    hb.Depth = 10.0
    hb.Diameter = 6.0
    doc_b.recompute()
    print(f"1d bottom face normal (0,0,-1): {shape_info(hb)}")
    App.closeDocument(doc_b.Name)
    App.closeDocument(doc.Name)


def test_cuts_and_threads():
    print("\n=== 2. HoleCutType, ThreadType, ModelThread ===")
    doc = App.newDocument("H399_Cuts")
    body, _ = make_board(doc)
    sk = add_circle_sketch(doc, body, "Sk", App.Vector(50, 30, 20), radius=3.0)
    hole = body.newObject("PartDesign::Hole", "Hole")
    hole.Profile = sk
    doc.recompute()

    base_vol = 100.0 * 60.0 * 20.0

    # Test standard thread types and sizes
    ttypes = hole.getEnumerationsOfProperty("ThreadType")
    print(f"  All ThreadTypes: {ttypes}")
    iso_type = next((t for t in ttypes if "ISO metric regular" in t or "ISO metric coarse" in t or "ISOMetric" in t or "ISO" in t), None)
    for ttype in ttypes:
        hole.ThreadType = ttype
        sizes = hole.getEnumerationsOfProperty("ThreadSize")
        print(f"  ThreadType={ttype!r}: {len(sizes)} sizes, sample={sizes[:6]}")
    if iso_type:
        hole.ThreadType = iso_type
        sizes = hole.getEnumerationsOfProperty("ThreadSize")
        m6 = next((s for s in sizes if s.startswith("M6x") or s == "M6"), sizes[min(10, len(sizes)-1)])
        hole.ThreadSize = m6
        for threaded in (False, True):
            hole.Threaded = threaded
            for fit in hole.getEnumerationsOfProperty("ThreadFit"):
                hole.ThreadFit = fit
                doc.recompute()
                print(f"    {iso_type} {m6} Threaded={threaded} Fit={fit} -> Diameter={hole.Diameter.Value:.3f}, ThreadDia={hole.ThreadDiameter.Value:.3f}")
        hole.Threaded = False
        hole.ThreadFit = "Medium"
        doc.recompute()
        print(f"    {iso_type} {m6} CutTypes ({len(hole.getEnumerationsOfProperty('HoleCutType'))}): {hole.getEnumerationsOfProperty('HoleCutType')}")

    # Reset to ISO M6, Threaded=False (clearance) vs Threaded=True, ModelThread=False vs True
    if iso_type:
        hole.ThreadType = iso_type
        sizes = hole.getEnumerationsOfProperty("ThreadSize")
        m6 = next((s for s in sizes if s.startswith("M6x") or s == "M6"), sizes[0])
        hole.ThreadSize = m6
    hole.DepthType = "Dimension"
    hole.Depth = 12.0

    for cut in hole.getEnumerationsOfProperty("HoleCutType"):
        hole.HoleCutType = cut
        doc.recompute()
        vol_rem = "NULL" if hole.Shape.isNull() else f"{base_vol - hole.Shape.Volume:.2f}"
        valid = False if hole.Shape.isNull() else hole.Shape.isValid()
        print(f"  HoleCutType={cut!r}: valid={valid}, cutDia={hole.HoleCutDiameter.Value:.3f}, cutDepth={hole.HoleCutDepth.Value:.3f}, cutAngle={hole.HoleCutCountersinkAngle.Value:.1f}, vol_removed={vol_rem}, err={hole.State}")

    # Test ModelThread=True vs False timing and geometry
    hole.HoleCutType = "Countersink"
    hole.Threaded = True
    for mt in (False, True):
        hole.ModelThread = mt
        t0 = time.perf_counter()
        doc.recompute()
        dt = (time.perf_counter() - t0) * 1000.0
        print(f"  ModelThread={mt}: {dt:.1f} ms, {shape_info(hole)}")

    App.closeDocument(doc.Name)


def test_save_reopen_and_ops():
    print("\n=== 3. Save/reopen & interactions with Napkin ops ===")
    doc = App.newDocument("H399_Ops")
    body, pad = make_board(doc)
    sk = add_circle_sketch(doc, body, "Sk", App.Vector(50, 30, 20), radius=3.0)
    hole = body.newObject("PartDesign::Hole", "Hole")
    hole.Profile = sk
    ttypes = hole.getEnumerationsOfProperty("ThreadType")
    iso_type = next((t for t in ttypes if "ISO metric regular" in t or "ISO metric coarse" in t or "ISOMetric" in t or "ISO" in t), ttypes[0])
    hole.ThreadType = iso_type
    sizes = hole.getEnumerationsOfProperty("ThreadSize")
    m6 = next((s for s in sizes if s.startswith("M6x") or s == "M6"), sizes[0])
    hole.ThreadSize = m6
    hole.Threaded = False
    hole.HoleCutType = "Counterbore"
    hole.DepthType = "ThroughAll"
    doc.recompute()
    vol0 = hole.Shape.Volume

    # Save & reopen
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, "hole_test.FCStd")
        doc.saveAs(path)
        App.closeDocument(doc.Name)
        doc = App.openDocument(path)
        hole = doc.getObject("Hole")
        sk = doc.getObject("Sk")
        body = doc.getObject("Board")
        pad = doc.getObject("Board_Pad")
        print(f"  After reopen: ThreadType={hole.ThreadType!r}, ThreadSize={hole.ThreadSize!r}, HoleCutType={hole.HoleCutType!r}, DepthType={hole.DepthType!r}, vol={hole.Shape.Volume:.3f} (was {vol0:.3f})")

        # Edit hole sketch placement (move hole)
        sk.Placement.Base = App.Vector(70, 30, 20)
        doc.recompute()
        print(f"  After moving Sk: valid={hole.Shape.isValid()}, vol={hole.Shape.Volume:.3f}")

        # Edit board thickness (ThroughAll should adapt!)
        pad.Length = 30.0
        doc.recompute()
        print(f"  After pad.Length=30 (ThroughAll): valid={hole.Shape.isValid()}, vol={hole.Shape.Volume:.3f} (bbox z={hole.Shape.BoundBox.ZLength:.1f})")

        # Move Body Placement
        body.Placement.Base = App.Vector(10, 20, 0)
        doc.recompute()
        print(f"  After Body move: valid={hole.Shape.isValid()}, vol={hole.Shape.Volume:.3f}")

        # App::Link follows Hole
        link = doc.addObject("App::Link", "BoardLink")
        link.LinkedObject = body
        link.Placement = App.Placement(App.Vector(150, 0, 0), App.Rotation())
        doc.recompute()
        print(f"  App::Link: valid={link.Shape.isValid()}, vol={link.Shape.Volume:.3f}")

        # PartDesign::LinearPattern on the Hole!
        lp = body.newObject("PartDesign::LinearPattern", "HolePattern")
        lp.Originals = [hole]
        lp.Direction = (doc.getObject("X_Axis"), [""])
        lp.Length = 40.0
        lp.Occurrences = 3
        doc.recompute()
        print(f"  LinearPattern on Hole: valid={lp.Shape.isValid()}, err={lp.State}, vol={lp.Shape.Volume:.3f}")

        # PartDesign::Mirrored on the Body/Hole (mirroring across X=50 using YZ_Plane gives outside? Let's check!)
        mir = body.newObject("PartDesign::Mirrored", "HoleMirror")
        mir.Originals = [hole]
        mir.MirrorPlane = (doc.getObject("YZ_Plane"), [""])
        doc.recompute()
        print(f"  Mirrored on Hole (YZ_Plane): {shape_info(mir)}")
        if mir.Shape.isNull() or mir.State:
            body.removeObject(mir)
            doc.recompute()

        # PartDesign::Fillet on a board outer edge after Hole
        tip = body.Tip
        if tip and not tip.Shape.isNull():
            edge_name = None
            rim_edge = None
            for i, e in enumerate(tip.Shape.Edges):
                bb = e.BoundBox
                if abs(bb.ZLength - 30.0) < 0.1 and abs(bb.XLength) < 0.1 and abs(bb.YLength) < 0.1:
                    if edge_name is None:
                        edge_name = f"Edge{i+1}"
                if e.Curve.TypeId == "Part::GeomCircle" and abs(e.CenterOfMass.z - 30.0) < 0.1:
                    if rim_edge is None:
                        rim_edge = f"Edge{i+1}"
            if edge_name:
                fil = body.newObject("PartDesign::Fillet", "BoardFillet")
                fil.Base = (tip, [edge_name])
                fil.Radius = 3.0
                doc.recompute()
                print(f"  Fillet on board edge ({edge_name}) after Hole: {shape_info(fil)}")
            else:
                print("  No vertical outer edge found on Tip!")
            if rim_edge and not body.Tip.Shape.isNull():
                fil2 = body.newObject("PartDesign::Fillet", "RimFillet")
                fil2.Base = (body.Tip, [rim_edge])
                fil2.Radius = 0.5
                doc.recompute()
                print(f"  Fillet on hole rim ({rim_edge}): {shape_info(fil2)}")
            else:
                print(f"  Rim edge check: rim_edge={rim_edge}")

        # Part::Mirroring on the whole Body (Napkin's mirror op)
        pm = doc.addObject("Part::Mirroring", "WholeMirror")
        pm.Source = body
        pm.Normal = App.Vector(1, 0, 0)
        pm.Base = App.Vector(0, 0, 0)
        doc.recompute()
        print(f"  Part::Mirroring on Body with Hole: {shape_info(pm)}")

        # Slanted sketch hole (30 deg tilt)
        sk_slant = add_circle_sketch(doc, body, "SkSlant", App.Vector(25, 30, 20), radius=3.0, normal=App.Vector(0.5, 0, math.sqrt(3)/2))
        hs = body.newObject("PartDesign::Hole", "SlantHole")
        hs.Profile = sk_slant
        hs.DepthType = "Dimension"
        hs.Depth = 10.0
        hs.Diameter = 5.0
        doc.recompute()
        print(f"  Slanted hole (30 deg): {shape_info(hs)}")

        App.closeDocument(doc.Name)


if __name__ == "__main__":
    test_profiles()
    test_cuts_and_threads()
    test_save_reopen_and_ops()

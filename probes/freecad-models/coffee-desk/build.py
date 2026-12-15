#!/usr/bin/env python3
"""Build a parametric FreeCAD 1.1.4 reference model of the Coffee Desk with Lee Valley Legs.

Source: /Users/Will/Documents/Blender/coffee desk lee valley legs.blend
Run:
    /Applications/FreeCAD.app/Contents/Resources/bin/freecadcmd probes/freecad-models/coffee-desk/build.py
"""

import math
import os
from pathlib import Path
import sys

import FreeCAD as App
import Part
import Sketcher


OUT_DIR = Path(__file__).resolve().parent
OUT_FCSTD = OUT_DIR / "coffee-desk.FCStd"


def _add_varset(doc):
    """Create the driving App::VarSet with all desk and leg parameters."""
    vs = doc.addObject("App::VarSet", "Parameters")

    specs = [
        ("App::PropertyLength", "DeskLength", "Tabletop", "Overall tabletop length (X)", 2000.0),
        ("App::PropertyLength", "DeskWidth", "Tabletop", "Overall tabletop width (Y)", 600.0),
        ("App::PropertyLength", "TopThickness", "Tabletop", "Tabletop slab thickness (Z)", 50.0),
        ("App::PropertyLength", "TopBevel", "Tabletop", "45-deg edge chamfer size", 5.0),
        ("App::PropertyLength", "LegHeight", "Legs", "Floor to tabletop underside (Z)", 868.7),
        ("App::PropertyLength", "LegInsetX", "Legs", "Leg top center inset from X edge", 185.5),
        ("App::PropertyLength", "LegInsetY", "Legs", "Leg top center inset from Y edge", 129.0),
        ("App::PropertyLength", "LegSplayX", "Legs", "Outward X splay from top to foot", 116.2),
        ("App::PropertyLength", "LegSplayY", "Legs", "Outward Y splay from top to foot", 203.2),
        ("App::PropertyLength", "LegRodDiameter", "Legs", "Hairpin steel rod diameter", 15.0),
        ("App::PropertyLength", "LegTopSpread", "Legs", "Center-to-center rod spread at top", 121.0),
        ("App::PropertyLength", "LegFootRadius", "Legs", "Bottom U-bend centerline radius", 22.0),
        ("App::PropertyAngle", "LegYawAngle", "Legs", "Hairpin plane yaw in XY (deg)", -41.9),
    ]
    for prop_type, name, group, tip, val in specs:
        vs.addProperty(prop_type, name, group, tip)
        setattr(vs, name, val)
    return vs


def _add_master_sketch(doc):
    """Create a master/skeleton XY sketch showing tabletop footprint and leg attachment/foot points."""
    sk = doc.addObject("Sketcher::SketchObject", "MasterSkeleton")
    sk.Placement = App.Placement(App.Vector(0, 0, 0), App.Rotation(0, 0, 0, 1))

    # Centered tabletop rectangle (indices 0..3)
    p0 = App.Vector(-1000, -300, 0)
    p1 = App.Vector(1000, -300, 0)
    p2 = App.Vector(1000, 300, 0)
    p3 = App.Vector(-1000, 300, 0)
    sk.addGeometry(Part.LineSegment(p0, p1), False)
    sk.addGeometry(Part.LineSegment(p1, p2), False)
    sk.addGeometry(Part.LineSegment(p2, p3), False)
    sk.addGeometry(Part.LineSegment(p3, p0), False)

    sk.addConstraint(Sketcher.Constraint("Coincident", 0, 2, 1, 1))
    sk.addConstraint(Sketcher.Constraint("Coincident", 1, 2, 2, 1))
    sk.addConstraint(Sketcher.Constraint("Coincident", 2, 2, 3, 1))
    sk.addConstraint(Sketcher.Constraint("Coincident", 3, 2, 0, 1))
    sk.addConstraint(Sketcher.Constraint("Horizontal", 0))
    sk.addConstraint(Sketcher.Constraint("Horizontal", 2))
    sk.addConstraint(Sketcher.Constraint("Vertical", 1))
    sk.addConstraint(Sketcher.Constraint("Vertical", 3))
    sk.addConstraint(Sketcher.Constraint("Symmetric", 0, 1, 2, 1, -1, 1))

    c_len = sk.addConstraint(Sketcher.Constraint("DistanceX", 0, 1, 0, 2, 2000.0))
    c_wid = sk.addConstraint(Sketcher.Constraint("DistanceY", 1, 1, 1, 2, 600.0))
    sk.setExpression(f"Constraints[{c_len}]", "Parameters.DeskLength")
    sk.setExpression(f"Constraints[{c_wid}]", "Parameters.DeskWidth")

    # Construction line in -X,-Y quadrant from leg top center (idx 4 start) to leg foot center (idx 4 end)
    l_leg = sk.addGeometry(Part.LineSegment(App.Vector(-814.5, -171.0, 0), App.Vector(-930.7, -374.2, 0)), True)
    c_ix = sk.addConstraint(Sketcher.Constraint("DistanceX", 0, 1, l_leg, 1, 185.5))
    c_iy = sk.addConstraint(Sketcher.Constraint("DistanceY", 0, 1, l_leg, 1, 129.0))
    c_sx = sk.addConstraint(Sketcher.Constraint("DistanceX", l_leg, 2, l_leg, 1, 116.2))
    c_sy = sk.addConstraint(Sketcher.Constraint("DistanceY", l_leg, 2, l_leg, 1, 203.2))
    sk.setExpression(f"Constraints[{c_ix}]", "Parameters.LegInsetX")
    sk.setExpression(f"Constraints[{c_iy}]", "Parameters.LegInsetY")
    sk.setExpression(f"Constraints[{c_sx}]", "Parameters.LegSplayX")
    sk.setExpression(f"Constraints[{c_sy}]", "Parameters.LegSplayY")

    return sk


def _build_tabletop(doc):
    """Build the beveled 2000 x 600 x 50 mm tabletop as a PartDesign::Body."""
    body = doc.addObject("PartDesign::Body", "Tabletop")

    sk = body.newObject("Sketcher::SketchObject", "TabletopSketch")
    sk.AttachmentSupport = [(doc.getObject("XY_Plane"), "")]
    sk.MapMode = "FlatFace"
    sk.setExpression("AttachmentOffset.Base.z", "Parameters.LegHeight")

    p0 = App.Vector(-1000, -300, 0)
    p1 = App.Vector(1000, -300, 0)
    p2 = App.Vector(1000, 300, 0)
    p3 = App.Vector(-1000, 300, 0)
    sk.addGeometry(Part.LineSegment(p0, p1), False)
    sk.addGeometry(Part.LineSegment(p1, p2), False)
    sk.addGeometry(Part.LineSegment(p2, p3), False)
    sk.addGeometry(Part.LineSegment(p3, p0), False)

    sk.addConstraint(Sketcher.Constraint("Coincident", 0, 2, 1, 1))
    sk.addConstraint(Sketcher.Constraint("Coincident", 1, 2, 2, 1))
    sk.addConstraint(Sketcher.Constraint("Coincident", 2, 2, 3, 1))
    sk.addConstraint(Sketcher.Constraint("Coincident", 3, 2, 0, 1))
    sk.addConstraint(Sketcher.Constraint("Horizontal", 0))
    sk.addConstraint(Sketcher.Constraint("Horizontal", 2))
    sk.addConstraint(Sketcher.Constraint("Vertical", 1))
    sk.addConstraint(Sketcher.Constraint("Vertical", 3))
    sk.addConstraint(Sketcher.Constraint("Symmetric", 0, 1, 2, 1, -1, 1))

    c_len = sk.addConstraint(Sketcher.Constraint("DistanceX", 0, 1, 0, 2, 2000.0))
    c_wid = sk.addConstraint(Sketcher.Constraint("DistanceY", 1, 1, 1, 2, 600.0))
    sk.setExpression(f"Constraints[{c_len}]", "Parameters.DeskLength")
    sk.setExpression(f"Constraints[{c_wid}]", "Parameters.DeskWidth")

    pad = body.newObject("PartDesign::Pad", "TabletopPad")
    pad.Profile = sk
    pad.setExpression("Length", "Parameters.TopThickness")
    doc.recompute()

    chamfer = body.newObject("PartDesign::Chamfer", "TabletopBevel")
    chamfer.Base = (pad, [])
    chamfer.UseAllEdges = True
    chamfer.setExpression("Size", "Parameters.TopBevel")
    doc.recompute()
    return body


def _build_master_leg(doc):
    """Build the -X, -Y Lee Valley hairpin leg as a PartDesign::Body."""
    body = doc.addObject("PartDesign::Body", "Leg_FL")

    # Position and orient the leg body:
    # - Origin of Leg_FL is at the foot center on the floor (Z=0):
    #   (-DeskLength/2 + LegInsetX - LegSplayX, -DeskWidth/2 + LegInsetY - LegSplayY, 0)
    # - Local X is along the hairpin spread (yawed by LegYawAngle).
    # - Local Z points from foot center toward top center at Z = LegHeight.
    # Let's compute the rotation using a Local_CS / Placement expressions on the Body,
    # or keep Body at origin and place a DatumPlane/Sketch parametrically.
    # Placing Leg_FL at the foot center with expressions is super clean and readable!
    body.setExpression("Placement.Base.x", "-Parameters.DeskLength / 2 + Parameters.LegInsetX - Parameters.LegSplayX")
    body.setExpression("Placement.Base.y", "-Parameters.DeskWidth / 2 + Parameters.LegInsetY - Parameters.LegSplayY")
    body.Placement.Base.z = 0.0

    # We want local Z of the leg sketch to tilt from (0,0,0) toward (LegSplayX, LegSplayY, LegHeight).
    # Instead of complex quaternion expressions on Body.Placement, we build the hairpin in a DatumPlane
    # or Sketch attached to XZ_Plane of the Body, tilted by the splay angle, and rotated by LegYawAngle!
    # Even cleaner: build the 2D U-path on a Sketch with AttachmentOffset driven by expressions:
    # 1. Yaw around world Z by LegYawAngle.
    # 2. Tilt by atan2(hypot(LegSplayX, LegSplayY), LegHeight) around local X?
    # Let's check: if the leg's splay vector is (LegSplayX, LegSplayY, LegHeight),
    # its elevation tilt from vertical Z is:
    #   splay_horiz = hypot(LegSplayX, LegSplayY)
    #   tilt_deg = atan2(splay_horiz, LegHeight)
    #   splay_azim_deg = atan2(LegSplayY, LegSplayX)
    # If we orient a DatumPlane or Sketch:
    # Actually, FreeCAD Sketcher supports 2D sketches, and we can simply attach `LegPathSketch`
    # to `XZ_Plane` (so local X is horizontal spread, local Y is up along the leg!), and
    # set Body's Placement yaw/pitch/roll? Wait: FreeCAD Rotation.toEuler() is ZYX (Yaw, Pitch, Roll).
    # Let's verify in freecadcmd that expressions on Placement.Rotation.Yaw/Pitch/Roll or
    # AttachmentOffset work cleanly, OR use a Part::LineSegment from foot to top?
    # Better yet: let's set LegPathSketch on XZ_Plane, with AttachmentOffset:
    # First tilt, then yaw? No, in Body.Placement we can set Yaw = atan2(LegSplayY, LegSplayX) - 90 deg,
    # and Pitch/Roll! Let's check exact Euler angles:
    # If yaw = atan2(LegSplayY, LegSplayX) - 90 deg (or LegYawAngle), then tilting around local X
    # tilts the leg toward the splay direction!
    # Let's use LegYawAngle for the hairpin spread orientation, and compute the exact 3D top point
    # in the Body's local coordinates? No, if Body.Placement has:
    #   Yaw = atan2(Parameters.LegSplayY, Parameters.LegSplayX) + 90 deg (Wait: let's check!)
    # Let's keep Body.Placement at origin? No, setting Body.Placement at the foot center and
    # rotating around Z by `atan2(LegSplayY, LegSplayX)` means local +X points directly along the splay!
    # Then tilting around local Y by `atan2(hypot(LegSplayX, LegSplayY), LegHeight)` tilts local +Z
    # directly toward the top attachment point!
    # Let's double-check that!
    # Start with world axes (X, Y, Z).
    # 1. Rotate around Z by azim = atan2(LegSplayY, LegSplayX). Now local X' points along (LegSplayX, LegSplayY, 0).
    # 2. Rotate around local Y' by tilt = atan2(hypot(LegSplayX, LegSplayY), LegHeight).
    #    Rotating +Z toward +X' around +Y' is a positive rotation by +tilt!
    #    Let's check: R_y(tilt) * (0, 0, 1)^T = (sin(tilt), 0, cos(tilt))^T.
    #    Multiplied by R_z(azim): (cos(azim)*sin(tilt), sin(azim)*sin(tilt), cos(tilt))^T
    #    = (LegSplayX, LegSplayY, LegHeight) / L_leg! EXACT!
    # And in ZYX intrinsic Euler angles (which FreeCAD's Yaw, Pitch, Roll uses):
    #   Yaw (Z) = atan2(LegSplayY, LegSplayX)
    #   Pitch (Y') = atan2(hypot(LegSplayX, LegSplayY), LegHeight)
    #   Roll (X'') = 0
    # Wait: in that frame, local Y'' is perpendicular to the splay direction (tangent to the corner, ~-45 deg)!
    # That's EXACTLY how a hairpin leg is mounted on a corner: the two rods spread along the corner tangent (local Y''),
    # and lean inward toward the tabletop along local Z''!
    body.setExpression("Placement.Rotation.Yaw", "atan2(Parameters.LegSplayY, Parameters.LegSplayX)")
    body.setExpression("Placement.Rotation.Pitch", "atan2(hypot(Parameters.LegSplayX, Parameters.LegSplayY), Parameters.LegHeight)")
    body.Placement.Rotation.Roll = 0.0

    # Now in Leg_FL's local frame:
    # - Origin (0, 0, 0) is the foot center at Z_world = 0.
    # - Local +Z axis points straight up the leg centerline to the tabletop attachment point at
    #   z_local = hypot(LegHeight, hypot(LegSplayX, LegSplayY)).
    # - Local Y axis is the spread direction of the two hairpin rods!
    # So we draw the U-shaped hairpin centerline on YZ_Plane of Leg_FL!
    sk_path = body.newObject("Sketcher::SketchObject", "LegPathSketch")
    sk_path.AttachmentSupport = [(body.Origin.OriginFeatures[5], "")]  # YZ_Plane
    sk_path.MapMode = "FlatFace"

    # In YZ_Plane sketch coordinates:
    # - Sketch X = local Y (rod spread, symmetric about X=0)
    # - Sketch Y = local Z (height along leg, from 0 at foot to leg_len + 25 mm overshoot for clean trim)
    # Hairpin shape:
    # - Bottom U-arc centered at (0, r_foot) with radius r_foot, from 180 deg to 360 deg (so lowest point is at Y=0!)
    # - Left rod from (-r_foot, r_foot) up to (-spread/2, leg_len + 25)
    # - Right rod from (+r_foot, r_foot) up to (+spread/2, leg_len + 25)
    r_foot = 22.0
    half_spread = 60.5
    leg_len_nom = math.hypot(868.7, math.hypot(116.2, 203.2)) + 25.0

    # Arc (idx 0): center (0, r_foot), radius r_foot, angle pi to 2*pi
    arc = Part.ArcOfCircle(Part.Circle(App.Vector(0, r_foot, 0), App.Vector(0, 0, 1), r_foot), math.pi, 2 * math.pi)
    sk_path.addGeometry(arc, False)
    # Left line (idx 1): from top-left (-half_spread, leg_len) down to arc start (-r_foot, r_foot)
    sk_path.addGeometry(Part.LineSegment(App.Vector(-half_spread, leg_len_nom, 0), App.Vector(-r_foot, r_foot, 0)), False)
    # Right line (idx 2): from arc end (r_foot, r_foot) up to top-right (half_spread, leg_len)
    sk_path.addGeometry(Part.LineSegment(App.Vector(r_foot, r_foot, 0), App.Vector(half_spread, leg_len_nom, 0)), False)

    # Tangent constraints at arc ends + coincident
    sk_path.addConstraint(Sketcher.Constraint("Coincident", 1, 2, 0, 1))
    sk_path.addConstraint(Sketcher.Constraint("Coincident", 0, 2, 2, 1))
    sk_path.addConstraint(Sketcher.Constraint("PointOnObject", 0, 3, -2))  # arc center on Y axis (X=0)

    # Radius of U-bend
    c_rad = sk_path.addConstraint(Sketcher.Constraint("Radius", 0, r_foot))
    sk_path.setExpression(f"Constraints[{c_rad}]", "Parameters.LegFootRadius")

    # Lowest point of arc at Y = LegRodDiameter / 2 (so outer surface of rod touches Z=0 floor!)
    # Arc center Y = LegFootRadius + LegRodDiameter / 2
    c_cy = sk_path.addConstraint(Sketcher.Constraint("DistanceY", -1, 1, 0, 3, r_foot + 7.5))
    sk_path.setExpression(f"Constraints[{c_cy}]", "Parameters.LegFootRadius + Parameters.LegRodDiameter / 2")

    # Top ends symmetric about Y axis, at Y = leg_len + 25 mm, separated by LegTopSpread
    sk_path.addConstraint(Sketcher.Constraint("Symmetric", 1, 1, 2, 2, -2))
    c_spr = sk_path.addConstraint(Sketcher.Constraint("DistanceX", 1, 1, 2, 2, 121.0))
    sk_path.setExpression(f"Constraints[{c_spr}]", "Parameters.LegTopSpread")

    c_len = sk_path.addConstraint(Sketcher.Constraint("DistanceY", -1, 1, 2, 2, leg_len_nom))
    sk_path.setExpression(
        f"Constraints[{c_len}]",
        "hypot(Parameters.LegHeight, hypot(Parameters.LegSplayX, Parameters.LegSplayY)) + 25 mm",
    )
    doc.recompute()

    # Rod cross-section sketch attached NormalToEdge at start of Left line (idx 1, vertex 1)
    sk_prof = body.newObject("Sketcher::SketchObject", "LegProfileSketch")
    sk_prof.AttachmentSupport = [(sk_path, "Edge2")]
    sk_prof.MapMode = "NormalToEdge"
    sk_prof.MapReversed = False
    sk_prof.addGeometry(Part.Circle(App.Vector(0, 0, 0), App.Vector(0, 0, 1), 7.5), False)
    sk_prof.addConstraint(Sketcher.Constraint("Coincident", 0, 3, -1, 1))
    c_dia = sk_prof.addConstraint(Sketcher.Constraint("Diameter", 0, 15.0))
    sk_prof.setExpression(f"Constraints[{c_dia}]", "Parameters.LegRodDiameter")

    pipe = body.newObject("PartDesign::AdditivePipe", "LegSweep")
    pipe.Profile = sk_prof
    pipe.Spine = (sk_path, ["Edge2", "Edge1", "Edge3"])
    pipe.Transition = "Round corner"
    doc.recompute()

    # Trim the top of the leg flush against the tabletop underside (Z_world = LegHeight).
    # Create a horizontal datum/sketch at Z_world = LegHeight inside Leg_FL?
    # Wait: a Sketch inside Leg_FL has its coordinates in Leg_FL's local frame.
    # Instead, we can attach a Pocket sketch to Tabletop's bottom face? No, cross-body attachment
    # creates external links; better to use a PartDesign::Boolean (Cut) or Part::Cut with a trim box,
    # OR orient a TrimSketch inside Leg_FL using the inverse pitch so it's horizontal in world Z!
    # Even simpler: in Leg_FL, attach TrimSketch to XY_Plane with:
    #   AttachmentOffset.Rotation.Pitch = -atan2(hypot(LegSplayX, LegSplayY), LegHeight)
    #   AttachmentOffset.Base.z = hypot(LegHeight, hypot(LegSplayX, LegSplayY))
    #Wait: let's check! At Leg_FL's top center, local Z = L_leg = hypot(LegHeight, splay_horiz).
    # Rotating by -Pitch around local Y makes the sketch plane horizontal in world Z at Z_world = LegHeight!
    sk_trim = body.newObject("Sketcher::SketchObject", "LegTopTrimSketch")
    sk_trim.AttachmentSupport = [(body.Origin.OriginFeatures[3], "")]  # XY_Plane
    sk_trim.MapMode = "FlatFace"
    sk_trim.setExpression(
        "AttachmentOffset.Base.z",
        "hypot(Parameters.LegHeight, hypot(Parameters.LegSplayX, Parameters.LegSplayY))",
    )
    sk_trim.setExpression(
        "AttachmentOffset.Rotation.Pitch",
        "-atan2(hypot(Parameters.LegSplayX, Parameters.LegSplayY), Parameters.LegHeight)",
    )
    # Large rectangle covering the top of the hairpin leg
    sk_trim.addGeometry(Part.LineSegment(App.Vector(-250, -250, 0), App.Vector(250, -250, 0)), False)
    sk_trim.addGeometry(Part.LineSegment(App.Vector(250, -250, 0), App.Vector(250, 250, 0)), False)
    sk_trim.addGeometry(Part.LineSegment(App.Vector(250, 250, 0), App.Vector(-250, 250, 0)), False)
    sk_trim.addGeometry(Part.LineSegment(App.Vector(-250, 250, 0), App.Vector(-250, -250, 0)), False)
    sk_trim.addConstraint(Sketcher.Constraint("Coincident", 0, 2, 1, 1))
    sk_trim.addConstraint(Sketcher.Constraint("Coincident", 1, 2, 2, 1))
    sk_trim.addConstraint(Sketcher.Constraint("Coincident", 2, 2, 3, 1))
    sk_trim.addConstraint(Sketcher.Constraint("Coincident", 3, 2, 0, 1))

    pocket = body.newObject("PartDesign::Pocket", "LegTopTrim")
    pocket.Profile = sk_trim
    pocket.Type = "ThroughAll"
    pocket.Reversed = True  # Cut upward (+Z) above the tabletop underside plane!
    doc.recompute()

    return body


def _mirror_legs(doc, leg_fl):
    """Mirror Leg_FL across YZ and XZ planes to produce the other 3 corner legs."""
    leg_fr = doc.addObject("Part::Mirroring", "Leg_FR")
    leg_fr.Source = leg_fl
    leg_fr.Normal = (1, 0, 0)
    leg_fr.Base = (0, 0, 0)

    leg_rl = doc.addObject("Part::Mirroring", "Leg_RL")
    leg_rl.Source = leg_fl
    leg_rl.Normal = (0, 1, 0)
    leg_rl.Base = (0, 0, 0)

    leg_rr = doc.addObject("Part::Mirroring", "Leg_RR")
    leg_rr.Source = leg_fr
    leg_rr.Normal = (0, 1, 0)
    leg_rr.Base = (0, 0, 0)

    doc.recompute()
    return [leg_fl, leg_fr, leg_rl, leg_rr]


def verify_model(doc, objects):
    """Check recompute errors and solid validity."""
    errs = [o.Name for o in doc.Objects if "Invalid" in o.State or "Error" in o.State]
    if errs:
        raise RuntimeError(f"Objects in error state: {errs}")
    for obj in objects:
        shape = obj.Shape
        if shape.isNull():
            raise RuntimeError(f"{obj.Name} has null shape")
        if not shape.isValid():
            raise RuntimeError(f"{obj.Name} shape is invalid")
        if len(shape.Solids) != 1:
            raise RuntimeError(f"{obj.Name} expected 1 solid, got {len(shape.Solids)}")


def verify_parametricity(doc, tabletop, legs):
    """Tweak DeskLength temporarily, verify dependent geometry updates, and restore."""
    vs = doc.getObject("Parameters")
    orig_len = float(vs.DeskLength)
    orig_bb = tabletop.Shape.BoundBox
    orig_leg_bb = legs[0].Shape.BoundBox

    vs.DeskLength = orig_len + 400.0
    doc.recompute()
    verify_model(doc, [tabletop, *legs])

    new_bb = tabletop.Shape.BoundBox
    new_leg_bb = legs[0].Shape.BoundBox
    assert abs(new_bb.XLength - (orig_bb.XLength + 400.0)) < 1e-3, (
        f"Tabletop XLength did not update: {orig_bb.XLength} -> {new_bb.XLength}"
    )
    assert abs(new_leg_bb.XMin - (orig_leg_bb.XMin - 200.0)) < 1e-3, (
        f"Leg_FL XMin did not follow DeskLength: {orig_leg_bb.XMin} -> {new_leg_bb.XMin}"
    )

    # Restore nominal
    vs.DeskLength = orig_len
    doc.recompute()
    verify_model(doc, [tabletop, *legs])


def build():
    doc = App.newDocument("CoffeeDesk")
    _add_varset(doc)
    _add_master_sketch(doc)
    tabletop = _build_tabletop(doc)
    leg_fl = _build_master_leg(doc)
    legs = _mirror_legs(doc, leg_fl)

    verify_model(doc, [tabletop, *legs])
    verify_parametricity(doc, tabletop, legs)

    # Summary print
    for obj in [tabletop, *legs]:
        bb = obj.Shape.BoundBox
        print(
            f"{obj.Name:10s} valid={obj.Shape.isValid()} "
            f"X=[{bb.XMin:.1f}..{bb.XMax:.1f}] Y=[{bb.YMin:.1f}..{bb.YMax:.1f}] Z=[{bb.ZMin:.1f}..{bb.ZMax:.1f}]"
        )

    doc.saveAs(str(OUT_FCSTD))
    print(f"Saved: {OUT_FCSTD}")

    if App.GuiUp:
        import FreeCADGui as Gui
        from PySide6 import QtCore
        for name in ("MasterSkeleton", "TabletopSketch", "LegPathSketch", "LegProfileSketch", "LegTopTrimSketch"):
            obj = doc.getObject(name)
            if obj and getattr(obj, "ViewObject", None):
                obj.ViewObject.Visibility = False
        if getattr(tabletop, "ViewObject", None):
            tabletop.ViewObject.ShapeColor = (0.58, 0.36, 0.18)  # Warm walnut wood tone
            tabletop.ViewObject.Visibility = True
            tip = tabletop.Tip
            if tip and getattr(tip, "ViewObject", None):
                tip.ViewObject.ShapeColor = (0.58, 0.36, 0.18)
        for leg in legs:
            if getattr(leg, "ViewObject", None):
                leg.ViewObject.ShapeColor = (0.28, 0.30, 0.34)  # Powder-coated steel
                leg.ViewObject.Visibility = True
                tip = getattr(leg, "Tip", None)
                if tip and getattr(tip, "ViewObject", None):
                    tip.ViewObject.ShapeColor = (0.28, 0.30, 0.34)
        for _ in range(5):
            QtCore.QCoreApplication.processEvents()
        gdoc = Gui.ActiveDocument
        if gdoc and gdoc.ActiveView:
            view = gdoc.ActiveView
            view.setCameraType("Orthographic")
            view.viewIsometric()
            view.fitAll()
            for _ in range(5):
                QtCore.QCoreApplication.processEvents()

    return doc


if __name__ == "__main__":
    build()

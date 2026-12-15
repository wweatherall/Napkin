#!/usr/bin/env python3
"""Parametric FreeCAD 1.1.4 reference model for Garage Japanese Insulation Under Rafters.

Source: /Users/Will/Documents/SketchUp/AutoSave_garage japanese insulation under rafters_2.skp

Coordinate convention (building centered on Y=0 ridge, X=0..BuildingLength):
  X: 0 .. BuildingLength (6705.6 mm = 22 ft), with 406.4 mm (16 in) gable overhangs
  Y: -BuildingWidth/2 .. +BuildingWidth/2 (±2133.6 mm = 14 ft), with 406.4 mm eave overhangs
  Z: 0 (floor) .. PostHeight (2311.4 mm) .. RidgePeak (~3022.6 mm + roof buildup)
"""

import math
import os
import time
import FreeCAD as App
import Draft
import Part
import Sketcher


OUT_DIR = os.path.dirname(os.path.abspath(__file__))
FCSTD_PATH = os.path.join(OUT_DIR, "garage-japanese-insulation.FCStd")


def add_varset(doc):
    """Create App::VarSet 'Parameters' driving all dimensions, pitches, and counts."""
    vs = doc.addObject("App::VarSet", "Parameters")

    lengths = [
        ("BuildingLength", 6705.6, "22 ft clear length between end post outer faces"),
        ("BuildingWidth", 4267.2, "14 ft clear width between side post outer faces"),
        ("PostHeight", 2311.4, "7 ft 7 in post height to top of wall plate"),
        ("PostSize", 139.7, "5.5 in nominal 6x6 post"),
        ("PlateHeight", 190.5, "7.5 in nominal 6x8 wall plate"),
        ("PlateOverhangX", 406.4, "16 in gable-end roof overhang"),
        ("EaveOverhangY", 406.4, "16 in eave overhang"),
        ("RidgeSize", 139.7, "5.5 in nominal 6x6 ridge beam"),
        ("PurlinSize", 139.7, "5.5 in nominal 6x6 secondary purlin"),
        ("QueenPostSize", 101.6, "4 in nominal 4x4 queen post"),
        ("PlankPitchX", 139.7, "5.5 in T&G 1x6 coverage width"),
        ("PlankWidth", 144.5, "1x6 T&G plank overall width incl. tongue"),
        ("PlankThickness", 19.1, "3/4 in T&G plank thickness"),
        ("InsulationThickness", 139.7, "5.5 in (2x6) roof insulation cavity depth"),
        ("BuildoutWidth", 38.1, "1.5 in (2x6) perimeter sleeper width"),
        ("VapourBarrierThickness", 2.0, "Vapour barrier membrane thickness (visual)"),
        ("RafterWidth", 76.2, "3 in rafter width"),
        ("RafterDepth", 88.9, "3.5 in rafter depth perpendicular to slope"),
        ("RafterSpacing", 609.6, "24 in OC rafter spacing"),
        ("SheathingThickness", 12.7, "1/2 in exterior roof sheathing / shingle layer"),
        ("WallFoamThickness", 70.0, "Exterior Thermax/Styrofoam wall insulation thickness"),
        ("WallCladdingThickness", 12.7, "Exterior vertical vinyl/wood siding thickness"),
        ("BeamWidth", 139.7, "5.5 in ceiling beam width"),
        ("BeamHeight", 149.8, "Ceiling beam depth"),
        ("LogBeamWidth", 165.0, "Hexagonal log tie beam width"),
        ("LogBeamHeight", 190.5, "Hexagonal log tie beam height"),
        ("GDWidth", 3352.8, "11 ft garage door width"),
        ("GDHeight", 2133.6, "7 ft garage door height"),
        ("GDThickness", 76.2, "3 in garage door thickness"),
        ("GDHeaderWidth", 88.9, "3.5 in garage door header width"),
        ("GDHeaderHeight", 177.8, "7 in garage door header height"),
    ]
    for name, val, tip in lengths:
        vs.addProperty("App::PropertyLength", name, "Dimensions", tip)
        setattr(vs, name, val)

    floats = [
        ("RoofPitch", 4.0 / 12.0, "4:12 roof pitch (rise / run)"),
    ]
    for name, val, tip in floats:
        vs.addProperty("App::PropertyFloat", name, "Roof", tip)
        setattr(vs, name, val)

    ints = [
        ("PlankCount", 54, "Number of 1x6 T&G planks per roof slope"),
        ("RafterCount", 13, "Number of arrayed rafters per roof slope (24 in OC)"),
        ("WallPlankRows", 18, "Number of horizontal 1x6 plank rows on South wall"),
    ]
    for name, val, tip in ints:
        vs.addProperty("App::PropertyInteger", name, "Arrays", tip)
        setattr(vs, name, val)

    return vs


def make_master_cross_section(doc):
    """Create MasterCrossSection sketch on YZ_Plane driving roof pitch and buildup layers."""
    sk = doc.addObject("Sketcher::SketchObject", "MasterCrossSection")
    sk.Placement = App.Placement(
        App.Vector(0, 0, 0),
        App.Rotation(App.Vector(0.57735, 0.57735, 0.57735), 120),  # YZ_Plane: X_sk=Y, Y_sk=Z
    )

    # Half-width and eave run
    # 0: Floor line (-BuildingWidth/2 to +BuildingWidth/2 at Z=0)
    l_floor = sk.addGeometry(Part.LineSegment(App.Vector(-2133.6, 0, 0), App.Vector(2133.6, 0, 0)), False)
    sk.addConstraint(Sketcher.Constraint("PointOnObject", l_floor, 1, -1))
    sk.addConstraint(Sketcher.Constraint("Symmetric", l_floor, 1, l_floor, 2, -2))
    c_w = sk.addConstraint(Sketcher.Constraint("DistanceX", l_floor, 1, l_floor, 2, 4267.2))
    sk.setExpression(f"Constraints[{c_w}]", "Parameters.BuildingWidth")

    # 1, 2: South & North wall vertical reference lines (Z = 0 to PostHeight)
    l_swall = sk.addGeometry(Part.LineSegment(App.Vector(-2133.6, 0, 0), App.Vector(-2133.6, 2311.4, 0)), False)
    l_nwall = sk.addGeometry(Part.LineSegment(App.Vector(2133.6, 0, 0), App.Vector(2133.6, 2311.4, 0)), False)
    sk.addConstraint(Sketcher.Constraint("Coincident", l_swall, 1, l_floor, 1))
    sk.addConstraint(Sketcher.Constraint("Coincident", l_nwall, 1, l_floor, 2))
    sk.addConstraint(Sketcher.Constraint("Vertical", l_swall))
    sk.addConstraint(Sketcher.Constraint("Vertical", l_nwall))
    sk.addConstraint(Sketcher.Constraint("Equal", l_swall, l_nwall))
    c_ph = sk.addConstraint(Sketcher.Constraint("DistanceY", l_swall, 1, l_swall, 2, 2311.4))
    sk.setExpression(f"Constraints[{c_ph}]", "Parameters.PostHeight")

    # 3, 4: Roof decking datum lines (from top of wall outer corner to ridge peak)
    ridge_z = 2311.4 + 2133.6 * (4.0 / 12.0)
    l_sroof = sk.addGeometry(Part.LineSegment(App.Vector(-2133.6, 2311.4, 0), App.Vector(0, ridge_z, 0)), False)
    l_nroof = sk.addGeometry(Part.LineSegment(App.Vector(2133.6, 2311.4, 0), App.Vector(0, ridge_z, 0)), False)
    sk.addConstraint(Sketcher.Constraint("Coincident", l_sroof, 1, l_swall, 2))
    sk.addConstraint(Sketcher.Constraint("Coincident", l_nroof, 1, l_nwall, 2))
    sk.addConstraint(Sketcher.Constraint("Coincident", l_sroof, 2, l_nroof, 2))
    sk.addConstraint(Sketcher.Constraint("PointOnObject", l_sroof, 2, -2))
    c_pitch = sk.addConstraint(Sketcher.Constraint("Angle", l_floor, 1, l_sroof, 1, math.atan(4.0 / 12.0)))
    sk.setExpression(f"Constraints[{c_pitch}]", "atan(Parameters.RoofPitch)")

    # 5: Construction line for eave overhang on South side
    l_eave = sk.addGeometry(Part.LineSegment(App.Vector(-2540.0, 2175.9, 0), App.Vector(-2133.6, 2311.4, 0)), True)
    sk.addConstraint(Sketcher.Constraint("Coincident", l_eave, 2, l_sroof, 1))
    sk.addConstraint(Sketcher.Constraint("Parallel", l_eave, l_sroof))
    c_ov = sk.addConstraint(Sketcher.Constraint("DistanceX", l_eave, 1, l_eave, 2, 406.4))
    sk.setExpression(f"Constraints[{c_ov}]", "Parameters.EaveOverhangY")

    return sk


def make_master_plan(doc):
    """Create MasterPlan sketch on XY_Plane showing the 22x14 ft structural footprint."""
    sk = doc.addObject("Sketcher::SketchObject", "MasterPlan")
    pts = [
        App.Vector(0, -2133.6, 0),
        App.Vector(6705.6, -2133.6, 0),
        App.Vector(6705.6, 2133.6, 0),
        App.Vector(0, 2133.6, 0),
    ]
    lines = []
    for i in range(4):
        lines.append(sk.addGeometry(Part.LineSegment(pts[i], pts[(i + 1) % 4]), False))
    for i in range(4):
        sk.addConstraint(Sketcher.Constraint("Coincident", lines[i], 2, lines[(i + 1) % 4], 1))
    sk.addConstraint(Sketcher.Constraint("Horizontal", lines[0]))
    sk.addConstraint(Sketcher.Constraint("Horizontal", lines[2]))
    sk.addConstraint(Sketcher.Constraint("Vertical", lines[1]))
    # lines[3] is vertical automatically because p0 is on Y axis and symmetric to p3 across X axis
    sk.addConstraint(Sketcher.Constraint("PointOnObject", lines[0], 1, -2))
    sk.addConstraint(Sketcher.Constraint("Symmetric", lines[0], 1, lines[3], 1, -1))
    c_len = sk.addConstraint(Sketcher.Constraint("DistanceX", lines[0], 1, lines[0], 2, 6705.6))
    sk.setExpression(f"Constraints[{c_len}]", "Parameters.BuildingLength")
    c_wid = sk.addConstraint(Sketcher.Constraint("DistanceY", lines[0], 1, lines[3], 1, 4267.2))
    sk.setExpression(f"Constraints[{c_wid}]", "Parameters.BuildingWidth")
    return sk


def make_box_body(doc, name, dx_expr, dy_expr, dz_expr, origin=(0, 0, 0)):
    """Create a PartDesign::Body with a parametric rectangular Pad centered or cornered at origin."""
    body = doc.addObject("PartDesign::Body", name)
    sk = body.newObject("Sketcher::SketchObject", f"{name}Sketch")
    sk.AttachmentSupport = [(body.Origin.OriginFeatures[3], "")]  # XY_Plane
    sk.MapMode = "FlatFace"

    ox, oy, oz = origin
    p0 = App.Vector(ox, oy, 0)
    p1 = App.Vector(ox + 100.0, oy, 0)
    p2 = App.Vector(ox + 100.0, oy + 100.0, 0)
    p3 = App.Vector(ox, oy + 100.0, 0)
    l0 = sk.addGeometry(Part.LineSegment(p0, p1), False)
    l1 = sk.addGeometry(Part.LineSegment(p1, p2), False)
    l2 = sk.addGeometry(Part.LineSegment(p2, p3), False)
    l3 = sk.addGeometry(Part.LineSegment(p3, p0), False)
    sk.addConstraint(Sketcher.Constraint("Coincident", l0, 2, l1, 1))
    sk.addConstraint(Sketcher.Constraint("Coincident", l1, 2, l2, 1))
    sk.addConstraint(Sketcher.Constraint("Coincident", l2, 2, l3, 1))
    sk.addConstraint(Sketcher.Constraint("Coincident", l3, 2, l0, 1))
    sk.addConstraint(Sketcher.Constraint("Horizontal", l0))
    sk.addConstraint(Sketcher.Constraint("Horizontal", l2))
    sk.addConstraint(Sketcher.Constraint("Vertical", l1))
    sk.addConstraint(Sketcher.Constraint("Vertical", l3))

    if ox == 0 and oy == 0:
        sk.addConstraint(Sketcher.Constraint("Coincident", l0, 1, -1, 1))
    else:
        cx = sk.addConstraint(Sketcher.Constraint("DistanceX", -1, 1, l0, 1, ox))
        cy = sk.addConstraint(Sketcher.Constraint("DistanceY", -1, 1, l0, 1, oy))
        if isinstance(ox, str):
            sk.setExpression(f"Constraints[{cx}]", ox)
        if isinstance(oy, str):
            sk.setExpression(f"Constraints[{cy}]", oy)

    cdx = sk.addConstraint(Sketcher.Constraint("DistanceX", l0, 1, l0, 2, 100.0))
    sk.setExpression(f"Constraints[{cdx}]", dx_expr)
    cdy = sk.addConstraint(Sketcher.Constraint("DistanceY", l1, 1, l1, 2, 100.0))
    sk.setExpression(f"Constraints[{cdy}]", dy_expr)

    pad = body.newObject("PartDesign::Pad", f"{name}Pad")
    pad.Profile = sk
    pad.Length = 100.0
    pad.setExpression("Length", dz_expr)
    if oz != 0:
        body.Placement.Base.z = oz
    return body


def make_beveled_timber_body(doc, name, width_expr, height_expr, length_expr, x_offset_expr=None):
    """Create a ridge/purlin timber on YZ_Plane extruded along X with 4:12 top bevels."""
    body = doc.addObject("PartDesign::Body", name)
    sk = body.newObject("Sketcher::SketchObject", f"{name}Sketch")
    sk.AttachmentSupport = [(body.Origin.OriginFeatures[5], "")]  # YZ_Plane
    sk.MapMode = "FlatFace"

    # Profile symmetric in Y (-w/2 .. +w/2), bottom at Z_sk=0, top peak at Z_sk=h
    w = 139.7
    h = 139.7
    drop = (w / 2.0) * (4.0 / 12.0)
    pts = [
        App.Vector(-w / 2, 0, 0),
        App.Vector(w / 2, 0, 0),
        App.Vector(w / 2, h - drop, 0),
        App.Vector(0, h, 0),
        App.Vector(-w / 2, h - drop, 0),
    ]
    segs = [sk.addGeometry(Part.LineSegment(pts[i], pts[(i + 1) % 5]), False) for i in range(5)]
    for i in range(5):
        sk.addConstraint(Sketcher.Constraint("Coincident", segs[i], 2, segs[(i + 1) % 5], 1))
    sk.addConstraint(Sketcher.Constraint("Vertical", segs[1]))
    sk.addConstraint(Sketcher.Constraint("Vertical", segs[4]))
    sk.addConstraint(Sketcher.Constraint("Symmetric", segs[0], 1, segs[0], 2, -2))
    sk.addConstraint(Sketcher.Constraint("PointOnObject", segs[0], 1, -1))
    sk.addConstraint(Sketcher.Constraint("PointOnObject", segs[2], 2, -2))
    sk.addConstraint(Sketcher.Constraint("Equal", segs[1], segs[4]))

    cw = sk.addConstraint(Sketcher.Constraint("DistanceX", segs[0], 1, segs[0], 2, w))
    sk.setExpression(f"Constraints[{cw}]", width_expr)
    ch = sk.addConstraint(Sketcher.Constraint("DistanceY", -1, 1, segs[2], 2, h))
    sk.setExpression(f"Constraints[{ch}]", height_expr)
    c_ang = sk.addConstraint(Sketcher.Constraint("Angle", segs[0], 1, segs[3], 2, math.atan(4.0 / 12.0)))
    sk.setExpression(f"Constraints[{c_ang}]", "atan(Parameters.RoofPitch)")

    pad = body.newObject("PartDesign::Pad", f"{name}Pad")
    pad.Profile = sk
    pad.Length = 7518.4
    pad.setExpression("Length", length_expr)
    if x_offset_expr:
        body.setExpression("Placement.Base.x", x_offset_expr)
    return body


def make_sloped_plank_body(doc, name, width_expr, thick_expr, run_y_expr, z_base_expr=None):
    """Create a 1x6 T&G sloped roof plank on YZ_Plane extruded along X by PlankPitchX."""
    body = doc.addObject("PartDesign::Body", name)
    sk = body.newObject("Sketcher::SketchObject", f"{name}Sketch")
    sk.AttachmentSupport = [(body.Origin.OriginFeatures[5], "")]  # YZ_Plane
    sk.MapMode = "FlatFace"

    # Sloped rectangle on South slope: from Y = -BuildingWidth/2 to Y = 0
    # In YZ_Plane sketch: X_sk = Y, Y_sk = Z
    l_bot = sk.addGeometry(Part.LineSegment(App.Vector(-2133.6, 0, 0), App.Vector(0, 711.2, 0)), False)
    l_top = sk.addGeometry(Part.LineSegment(App.Vector(-2139.9, 19.1, 0), App.Vector(-6.3, 730.3, 0)), False)
    l_eave = sk.addGeometry(Part.LineSegment(App.Vector(-2133.6, 0, 0), App.Vector(-2139.9, 19.1, 0)), False)
    l_ridge = sk.addGeometry(Part.LineSegment(App.Vector(0, 711.2, 0), App.Vector(-6.3, 730.3, 0)), False)

    sk.addConstraint(Sketcher.Constraint("Coincident", l_bot, 1, l_eave, 1))
    sk.addConstraint(Sketcher.Constraint("Coincident", l_eave, 2, l_top, 1))
    sk.addConstraint(Sketcher.Constraint("Coincident", l_top, 2, l_ridge, 2))
    sk.addConstraint(Sketcher.Constraint("Coincident", l_ridge, 1, l_bot, 2))
    sk.addConstraint(Sketcher.Constraint("Parallel", l_bot, l_top))
    sk.addConstraint(Sketcher.Constraint("Perpendicular", l_bot, l_eave))
    sk.addConstraint(Sketcher.Constraint("Perpendicular", l_bot, l_ridge))

    # Pin bottom-right corner at X_sk=0, Y_sk=BuildingWidth/2 * RoofPitch
    sk.addConstraint(Sketcher.Constraint("PointOnObject", l_bot, 2, -2))
    c_rx = sk.addConstraint(Sketcher.Constraint("DistanceX", l_bot, 1, l_bot, 2, 2133.6))
    sk.setExpression(f"Constraints[{c_rx}]", run_y_expr)
    c_ang = sk.addConstraint(Sketcher.Constraint("Angle", -1, 1, l_bot, 1, math.atan(4.0 / 12.0)))
    sk.setExpression(f"Constraints[{c_ang}]", "atan(Parameters.RoofPitch)")
    c_rz = sk.addConstraint(Sketcher.Constraint("DistanceY", -1, 1, l_bot, 2, 711.2))
    sk.setExpression(f"Constraints[{c_rz}]", "Parameters.BuildingWidth / 2 * Parameters.RoofPitch")
    c_th = sk.addConstraint(Sketcher.Constraint("Distance", l_eave, 1, l_eave, 2, 19.1))
    sk.setExpression(f"Constraints[{c_th}]", thick_expr)

    pad = body.newObject("PartDesign::Pad", f"{name}Pad")
    pad.Profile = sk
    pad.Length = 139.7
    pad.setExpression("Length", width_expr)
    if z_base_expr:
        body.setExpression("Placement.Base.z", z_base_expr)
    return body


def make_sloped_slab_body(doc, name, length_expr, thick_expr, run_y_expr,
                          y_end_expr="0", z_offset_expr="Parameters.PostHeight",
                          x_offset_expr="-Parameters.PlateOverhangX",
                          eave_vertical=False):
    """Create a sloped roof layer (vapour barrier, insulation, rafter, sheathing) on YZ_Plane."""
    body = doc.addObject("PartDesign::Body", name)
    sk = body.newObject("Sketcher::SketchObject", f"{name}Sketch")
    sk.AttachmentSupport = [(body.Origin.OriginFeatures[5], "")]  # YZ_Plane
    sk.MapMode = "FlatFace"

    l_bot = sk.addGeometry(Part.LineSegment(App.Vector(-2133.6, 0, 0), App.Vector(0, 711.2, 0)), False)
    l_top = sk.addGeometry(Part.LineSegment(App.Vector(-2133.6, 100.0, 0), App.Vector(0, 811.2, 0)), False)
    l_eave = sk.addGeometry(Part.LineSegment(App.Vector(-2133.6, 0, 0), App.Vector(-2133.6, 100.0, 0)), False)
    l_ridge = sk.addGeometry(Part.LineSegment(App.Vector(0, 711.2, 0), App.Vector(0, 811.2, 0)), False)

    sk.addConstraint(Sketcher.Constraint("Coincident", l_bot, 1, l_eave, 1))
    sk.addConstraint(Sketcher.Constraint("Coincident", l_eave, 2, l_top, 1))
    sk.addConstraint(Sketcher.Constraint("Coincident", l_top, 2, l_ridge, 2))
    sk.addConstraint(Sketcher.Constraint("Coincident", l_ridge, 1, l_bot, 2))
    sk.addConstraint(Sketcher.Constraint("Parallel", l_bot, l_top))

    if eave_vertical:
        sk.addConstraint(Sketcher.Constraint("Vertical", l_eave))
        sk.addConstraint(Sketcher.Constraint("Vertical", l_ridge))
    else:
        sk.addConstraint(Sketcher.Constraint("Perpendicular", l_bot, l_eave))
        sk.addConstraint(Sketcher.Constraint("Vertical", l_ridge))

    # Top-right / bottom-right X_sk position
    c_ye = sk.addConstraint(Sketcher.Constraint("DistanceX", -1, 1, l_bot, 2, 0.0))
    sk.setExpression(f"Constraints[{c_ye}]", y_end_expr)
    c_run = sk.addConstraint(Sketcher.Constraint("DistanceX", l_bot, 1, l_bot, 2, 2133.6))
    sk.setExpression(f"Constraints[{c_run}]", run_y_expr)
    c_ang = sk.addConstraint(Sketcher.Constraint("Angle", -1, 1, l_bot, 1, math.atan(4.0 / 12.0)))
    sk.setExpression(f"Constraints[{c_ang}]", "atan(Parameters.RoofPitch)")
    c_rz = sk.addConstraint(Sketcher.Constraint("DistanceY", -1, 1, l_bot, 2, 711.2))
    sk.setExpression(f"Constraints[{c_rz}]", "Parameters.BuildingWidth / 2 * Parameters.RoofPitch")

    if eave_vertical:
        c_th = sk.addConstraint(Sketcher.Constraint("DistanceY", l_eave, 1, l_eave, 2, 100.0))
        sk.setExpression(f"Constraints[{c_th}]", f"{thick_expr} / cos(atan(Parameters.RoofPitch))")
    else:
        c_th = sk.addConstraint(Sketcher.Constraint("Distance", l_eave, 1, l_eave, 2, 100.0))
        sk.setExpression(f"Constraints[{c_th}]", thick_expr)

    pad = body.newObject("PartDesign::Pad", f"{name}Pad")
    pad.Profile = sk
    pad.Length = 100.0
    pad.setExpression("Length", length_expr)

    body.setExpression("Placement.Base.x", x_offset_expr)
    body.setExpression("Placement.Base.z", z_offset_expr)
    return body


def add_link(doc, name, target, x_expr=None, y_expr=None, z_expr=None, rot_z=0.0):
    """Create an App::Link to target with optional expression-driven placement."""
    lnk = doc.addObject("App::Link", name)
    lnk.LinkedObject = target
    if x_expr is not None:
        if isinstance(x_expr, str):
            lnk.setExpression("Placement.Base.x", x_expr)
        else:
            lnk.Placement.Base.x = x_expr
    if y_expr is not None:
        if isinstance(y_expr, str):
            lnk.setExpression("Placement.Base.y", y_expr)
        else:
            lnk.Placement.Base.y = y_expr
    if z_expr is not None:
        if isinstance(z_expr, str):
            lnk.setExpression("Placement.Base.z", z_expr)
        else:
            lnk.Placement.Base.z = z_expr
    if rot_z:
        lnk.Placement.Rotation = App.Rotation(App.Vector(0, 0, 1), rot_z)
    return lnk


def build_model(doc):
    """Construct the full Garage Japanese Insulation Under Rafters model."""
    add_varset(doc)
    make_master_cross_section(doc)
    make_master_plan(doc)

    # Layer containers (App::Part) for clean peel-back visibility
    grp_struct = doc.addObject("App::Part", "01_Structure")
    grp_planks = doc.addObject("App::Part", "02_Planks_Decking")
    grp_vapour = doc.addObject("App::Part", "03_Vapour_Barrier")
    grp_insul = doc.addObject("App::Part", "04_Insulation_BuildUp")
    grp_rafters = doc.addObject("App::Part", "05_Rafters")
    grp_clad = doc.addObject("App::Part", "06_Exterior_Cladding")

    # =========================================================================
    # 01_Structure: Posts, Plates, Beams, Queen Posts, Purlins, Ridge, Door
    # =========================================================================
    post_tpl = make_box_body(doc, "PostTemplate", "Parameters.PostSize", "Parameters.PostSize", "Parameters.PostHeight")
    grp_struct.addObject(post_tpl)

    # South wall posts (6) & North wall posts (6) matching SKP X-bays
    post_x_exprs = [
        "0mm",
        "1641.5mm",
        "3282.9mm",
        "4533.9mm",
        "5486.4mm",
        "Parameters.BuildingLength - Parameters.PostSize",
    ]
    for i, x_ex in enumerate(post_x_exprs, 1):
        p_s = add_link(doc, f"Post_South_{i}", post_tpl, x_ex, "-Parameters.BuildingWidth / 2", 0.0)
        p_n = add_link(doc, f"Post_North_{i}", post_tpl, x_ex, "Parameters.BuildingWidth / 2 - Parameters.PostSize", 0.0)
        grp_struct.addObject(p_s)
        grp_struct.addObject(p_n)

    # West wall intermediate posts (2) + East wall garage-door jamb posts (2)
    for idx, y_ex in enumerate(["-757.8", "618.1"], 1):
        pw = add_link(doc, f"Post_West_{idx}", post_tpl, "0", y_ex, 0.0)
        grp_struct.addObject(pw)
    for idx, y_ex in enumerate(["-1650.0", "1510.3"], 1):
        pe = add_link(doc, f"Post_East_Jamb_{idx}", post_tpl, "Parameters.BuildingLength - Parameters.PostSize", y_ex, 0.0)
        grp_struct.addObject(pe)

    if App.GuiUp:
        post_tpl.ViewObject.Visibility = False

    # Wall Plates (South & North)
    plate_s = make_box_body(
        doc, "WallPlate_South",
        "Parameters.BuildingLength + 2 * Parameters.PlateOverhangX",
        "Parameters.PostSize",
        "Parameters.PlateHeight",
    )
    plate_s.setExpression("Placement.Base.x", "-Parameters.PlateOverhangX")
    plate_s.setExpression("Placement.Base.y", "-Parameters.BuildingWidth / 2")
    plate_s.setExpression("Placement.Base.z", "Parameters.PostHeight - Parameters.PlateHeight")
    grp_struct.addObject(plate_s)

    plate_n = add_link(
        doc, "WallPlate_North", plate_s,
        "-Parameters.PlateOverhangX",
        "Parameters.BuildingWidth / 2 - Parameters.PostSize",
        "Parameters.PostHeight - Parameters.PlateHeight",
    )
    grp_struct.addObject(plate_n)

    # Garage Door Headers (East & West)
    gdh_e = make_box_body(
        doc, "GDHeader_East",
        "Parameters.GDHeaderWidth",
        "Parameters.BuildingWidth",
        "Parameters.GDHeaderHeight",
    )
    gdh_e.setExpression("Placement.Base.x", "Parameters.BuildingLength - Parameters.GDHeaderWidth")
    gdh_e.setExpression("Placement.Base.y", "-Parameters.BuildingWidth / 2")
    gdh_e.setExpression("Placement.Base.z", "Parameters.PostHeight - Parameters.GDHeaderHeight")
    grp_struct.addObject(gdh_e)

    gdh_w = add_link(
        doc, "GDHeader_West", gdh_e,
        "0",
        "-Parameters.BuildingWidth / 2",
        "Parameters.PostHeight - Parameters.GDHeaderHeight",
    )
    grp_struct.addObject(gdh_w)

    # Ceiling Beams (x2) and Log Tie Beams (x2)
    cbeam = make_box_body(
        doc, "CeilingBeam_1",
        "Parameters.BeamWidth",
        "Parameters.BuildingWidth - 2 * Parameters.PostSize",
        "Parameters.BeamHeight",
    )
    cbeam.setExpression("Placement.Base.x", "4533.9")
    cbeam.setExpression("Placement.Base.y", "-Parameters.BuildingWidth / 2 + Parameters.PostSize")
    cbeam.setExpression("Placement.Base.z", "Parameters.PostHeight - Parameters.BeamHeight")
    grp_struct.addObject(cbeam)

    cbeam2 = add_link(
        doc, "CeilingBeam_2", cbeam,
        "5486.4",
        "-Parameters.BuildingWidth / 2 + Parameters.PostSize",
        "Parameters.PostHeight - Parameters.BeamHeight",
    )
    grp_struct.addObject(cbeam2)

    lbeam = make_box_body(
        doc, "LogBeam_1",
        "Parameters.LogBeamWidth",
        "Parameters.BuildingWidth - 2 * Parameters.PostSize",
        "Parameters.LogBeamHeight",
    )
    lbeam.setExpression("Placement.Base.x", "1628.8")
    lbeam.setExpression("Placement.Base.y", "-Parameters.BuildingWidth / 2 + Parameters.PostSize")
    lbeam.setExpression("Placement.Base.z", "Parameters.PostHeight - 95.3mm")
    grp_struct.addObject(lbeam)

    lbeam2 = add_link(
        doc, "LogBeam_2", lbeam,
        "3270.3",
        "-Parameters.BuildingWidth / 2 + Parameters.PostSize",
        "Parameters.PostHeight - 95.3mm",
    )
    grp_struct.addObject(lbeam2)

    # Garage Door
    gdoor = make_box_body(
        doc, "GarageDoor",
        "Parameters.GDThickness",
        "Parameters.GDWidth",
        "Parameters.GDHeight",
    )
    gdoor.setExpression("Placement.Base.x", "Parameters.BuildingLength - Parameters.GDThickness")
    gdoor.setExpression("Placement.Base.y", "-Parameters.GDWidth / 2")
    grp_struct.addObject(gdoor)

    # Ridge & Secondary Purlins (beveled at 4:12)
    ridge = make_beveled_timber_body(
        doc, "RidgeBeam",
        "Parameters.RidgeSize",
        "Parameters.RidgeSize",
        "Parameters.BuildingLength + 2 * Parameters.PlateOverhangX",
        "-Parameters.PlateOverhangX",
    )
    ridge.setExpression(
        "Placement.Base.z",
        "Parameters.PostHeight + Parameters.BuildingWidth / 2 * Parameters.RoofPitch - Parameters.RidgeSize",
    )
    grp_struct.addObject(ridge)

    purlin_s = make_beveled_timber_body(
        doc, "SecondaryPurlin_South",
        "Parameters.PurlinSize",
        "Parameters.PurlinSize",
        "Parameters.BuildingLength + 2 * Parameters.PlateOverhangX",
        "-Parameters.PlateOverhangX",
    )
    purlin_s.setExpression("Placement.Base.y", "-Parameters.BuildingWidth / 4")
    purlin_s.setExpression(
        "Placement.Base.z",
        "Parameters.PostHeight + Parameters.BuildingWidth / 4 * Parameters.RoofPitch - Parameters.PurlinSize",
    )
    grp_struct.addObject(purlin_s)

    purlin_n = add_link(
        doc, "SecondaryPurlin_North", purlin_s,
        "-Parameters.PlateOverhangX",
        "Parameters.BuildingWidth / 4",
        "Parameters.PostHeight + Parameters.BuildingWidth / 4 * Parameters.RoofPitch - Parameters.PurlinSize",
    )
    grp_struct.addObject(purlin_n)

    # Queen Posts (6 along ridge, 6 along South purlin, 6 along North purlin)
    qp_ridge_tpl = make_box_body(
        doc, "QueenPost_Ridge_Tpl",
        "Parameters.QueenPostSize",
        "Parameters.QueenPostSize",
        "Parameters.BuildingWidth / 2 * Parameters.RoofPitch - Parameters.RidgeSize",
    )
    qp_purlin_tpl = make_box_body(
        doc, "QueenPost_Purlin_Tpl",
        "Parameters.QueenPostSize",
        "Parameters.QueenPostSize",
        "Parameters.BuildingWidth / 4 * Parameters.RoofPitch - Parameters.PurlinSize",
    )
    grp_struct.addObject(qp_ridge_tpl)
    grp_struct.addObject(qp_purlin_tpl)
    if App.GuiUp:
        qp_ridge_tpl.ViewObject.Visibility = False
        qp_purlin_tpl.ViewObject.Visibility = False

    for i, x_ex in enumerate(post_x_exprs, 1):
        qr = add_link(
            doc, f"QueenPost_Ridge_{i}", qp_ridge_tpl,
            f"{x_ex} + 19.0mm", "-Parameters.QueenPostSize / 2", "Parameters.PostHeight",
        )
        qs = add_link(
            doc, f"QueenPost_South_{i}", qp_purlin_tpl,
            f"{x_ex} + 19.0mm", "-Parameters.BuildingWidth / 4 - Parameters.QueenPostSize / 2", "Parameters.PostHeight",
        )
        qn = add_link(
            doc, f"QueenPost_North_{i}", qp_purlin_tpl,
            f"{x_ex} + 19.0mm", "Parameters.BuildingWidth / 4 - Parameters.QueenPostSize / 2", "Parameters.PostHeight",
        )
        grp_struct.addObject(qr)
        grp_struct.addObject(qs)
        grp_struct.addObject(qn)

    # =========================================================================
    # 02_Planks_Decking: 54x2 = 108 T&G roof planks + 36 South wall planks
    # =========================================================================
    plank_tpl = make_sloped_plank_body(
        doc, "RoofPlankTemplate",
        "Parameters.PlankPitchX",
        "Parameters.PlankThickness",
        "Parameters.BuildingWidth / 2",
        "Parameters.PostHeight",
    )
    plank_tpl.setExpression("Placement.Base.x", "-Parameters.PlateOverhangX - 30.2mm")
    grp_planks.addObject(plank_tpl)
    if App.GuiUp:
        plank_tpl.ViewObject.Visibility = False

    arr_planks_s = Draft.make_ortho_array(
        plank_tpl,
        v_x=App.Vector(139.7, 0, 0),
        v_y=App.Vector(0, 0, 0),
        v_z=App.Vector(0, 0, 0),
        n_x=54, n_y=1, n_z=1,
        use_link=True,
    )
    arr_planks_s.Label = "RoofPlanks_South_Array"
    arr_planks_s.setExpression("NumberX", "Parameters.PlankCount")
    arr_planks_s.setExpression("IntervalX.x", "Parameters.PlankPitchX")
    grp_planks.addObject(arr_planks_s)

    # North slope planks: rotated 180 deg around Z, shifted in X to cover same range
    plank_n_tpl = add_link(
        doc, "RoofPlankNorthBase", plank_tpl,
        "Parameters.BuildingLength + Parameters.PlateOverhangX + 30.2mm",
        0.0,
        "Parameters.PostHeight",
        rot_z=180.0,
    )
    grp_planks.addObject(plank_n_tpl)
    if App.GuiUp:
        plank_n_tpl.ViewObject.Visibility = False

    arr_planks_n = Draft.make_ortho_array(
        plank_n_tpl,
        v_x=App.Vector(-139.7, 0, 0),
        v_y=App.Vector(0, 0, 0),
        v_z=App.Vector(0, 0, 0),
        n_x=54, n_y=1, n_z=1,
        use_link=True,
    )
    arr_planks_n.Label = "RoofPlanks_North_Array"
    arr_planks_n.setExpression("NumberX", "Parameters.PlankCount")
    arr_planks_n.setExpression("IntervalX.x", "-Parameters.PlankPitchX")
    grp_planks.addObject(arr_planks_n)

    # South Wall 1x6 T&G Horizontal Planks (2 bays x 18 rows = 36 planks)
    wplank_tpl = make_box_body(
        doc, "WallPlankTemplate",
        "Parameters.BuildingLength / 2",
        "Parameters.PlankThickness",
        "Parameters.PlankPitchX",
    )
    wplank_tpl.setExpression("Placement.Base.y", "-Parameters.BuildingWidth / 2 - Parameters.PlankThickness")
    grp_planks.addObject(wplank_tpl)
    if App.GuiUp:
        wplank_tpl.ViewObject.Visibility = False

    arr_wplanks = Draft.make_ortho_array(
        wplank_tpl,
        v_x=App.Vector(3352.8, 0, 0),
        v_y=App.Vector(0, 0, 0),
        v_z=App.Vector(0, 0, 139.7),
        n_x=2, n_y=1, n_z=18,
        use_link=True,
    )
    arr_wplanks.Label = "SouthWallPlanks_Array"
    arr_wplanks.setExpression("IntervalX.x", "Parameters.BuildingLength / 2")
    arr_wplanks.setExpression("NumberZ", "Parameters.WallPlankRows")
    arr_wplanks.setExpression("IntervalZ.z", "Parameters.PlankPitchX")
    grp_planks.addObject(arr_wplanks)

    # =========================================================================
    # 03_Vapour_Barrier: Thin membrane directly above 1x6 roof planks
    # =========================================================================
    vb_s = make_sloped_slab_body(
        doc, "VapourBarrier_South",
        "Parameters.BuildingLength + 2 * Parameters.PlateOverhangX",
        "Parameters.VapourBarrierThickness",
        "Parameters.BuildingWidth / 2",
        z_offset_expr="Parameters.PostHeight + Parameters.PlankThickness / cos(atan(Parameters.RoofPitch))",
    )
    grp_vapour.addObject(vb_s)
    vb_n = add_link(
        doc, "VapourBarrier_North", vb_s,
        "Parameters.BuildingLength + Parameters.PlateOverhangX", "0",
        "Parameters.PostHeight + Parameters.PlankThickness / cos(atan(Parameters.RoofPitch))",
        rot_z=180.0,
    )
    grp_vapour.addObject(vb_n)

    # =========================================================================
    # 04_Insulation_BuildUp: 2x6 roof sleepers + 5.5" roof insulation + wall Thermax
    # =========================================================================
    ins_z_expr = (
        "Parameters.PostHeight + (Parameters.PlankThickness + Parameters.VapourBarrierThickness) "
        "/ cos(atan(Parameters.RoofPitch))"
    )
    gable_2x6_s_w = make_sloped_slab_body(
        doc, "Slope2x6BuildUp_South_West",
        "Parameters.BuildoutWidth",
        "Parameters.InsulationThickness",
        "Parameters.BuildingWidth / 2",
        z_offset_expr=ins_z_expr,
        x_offset_expr="-Parameters.PlateOverhangX",
    )
    grp_insul.addObject(gable_2x6_s_w)
    grp_insul.addObject(add_link(
        doc, "Slope2x6BuildUp_South_East", gable_2x6_s_w,
        "Parameters.BuildingLength + Parameters.PlateOverhangX - Parameters.BuildoutWidth",
        "0", ins_z_expr,
    ))
    grp_insul.addObject(add_link(
        doc, "Slope2x6BuildUp_North_West", gable_2x6_s_w,
        "-Parameters.PlateOverhangX + Parameters.BuildoutWidth",
        "0", ins_z_expr, rot_z=180.0,
    ))
    grp_insul.addObject(add_link(
        doc, "Slope2x6BuildUp_North_East", gable_2x6_s_w,
        "Parameters.BuildingLength + Parameters.PlateOverhangX",
        "0", ins_z_expr, rot_z=180.0,
    ))

    # Roof Insulation (between the gable 2x6 sleepers)
    roof_ins_s = make_sloped_slab_body(
        doc, "RoofInsulation_South",
        "Parameters.BuildingLength + 2 * Parameters.PlateOverhangX - 2 * Parameters.BuildoutWidth",
        "Parameters.InsulationThickness",
        "Parameters.BuildingWidth / 2",
        z_offset_expr=ins_z_expr,
        x_offset_expr="-Parameters.PlateOverhangX + Parameters.BuildoutWidth",
    )
    grp_insul.addObject(roof_ins_s)
    grp_insul.addObject(add_link(
        doc, "RoofInsulation_North", roof_ins_s,
        "Parameters.BuildingLength + Parameters.PlateOverhangX - Parameters.BuildoutWidth",
        "0", ins_z_expr, rot_z=180.0,
    ))

    # South Wall Thermax / Styrofoam 4x8 panels (6 sheets: 3 across x 2 high, 2400x70x1200 mm)
    thermax_tpl = make_box_body(
        doc, "WallThermaxTemplate",
        "2400.0",
        "Parameters.WallFoamThickness",
        "1200.0",
    )
    thermax_tpl.setExpression("Placement.Base.x", "-494.4")
    thermax_tpl.setExpression("Placement.Base.y", "-Parameters.BuildingWidth / 2 - Parameters.PlankThickness - Parameters.WallFoamThickness")
    grp_insul.addObject(thermax_tpl)
    if App.GuiUp:
        thermax_tpl.ViewObject.Visibility = False

    arr_thermax = Draft.make_ortho_array(
        thermax_tpl,
        v_x=App.Vector(2400.0, 0, 0),
        v_y=App.Vector(0, 0, 0),
        v_z=App.Vector(0, 0, 1200.0),
        n_x=3, n_y=1, n_z=2,
        use_link=True,
    )
    arr_thermax.Label = "WallThermaxPanels_Array"
    grp_insul.addObject(arr_thermax)

    # =========================================================================
    # 05_Rafters: 28 rafters (13 arrayed at 24" OC + 1 end rafter per slope)
    # =========================================================================
    rafter_z_expr = (
        "Parameters.PostHeight + (Parameters.PlankThickness + Parameters.VapourBarrierThickness "
        "+ Parameters.InsulationThickness) / cos(atan(Parameters.RoofPitch))"
    )
    rafter_tpl = make_sloped_slab_body(
        doc, "RafterTemplate",
        "Parameters.RafterWidth",
        "Parameters.RafterDepth",
        "Parameters.BuildingWidth / 2 + Parameters.EaveOverhangY",
        z_offset_expr=rafter_z_expr,
        x_offset_expr="-Parameters.PlateOverhangX",
        eave_vertical=True,
    )
    grp_rafters.addObject(rafter_tpl)
    if App.GuiUp:
        rafter_tpl.ViewObject.Visibility = False

    arr_rafters_s = Draft.make_ortho_array(
        rafter_tpl,
        v_x=App.Vector(609.6, 0, 0),
        v_y=App.Vector(0, 0, 0),
        v_z=App.Vector(0, 0, 0),
        n_x=13, n_y=1, n_z=1,
        use_link=True,
    )
    arr_rafters_s.Label = "Rafters_South_Array"
    arr_rafters_s.setExpression("NumberX", "Parameters.RafterCount")
    arr_rafters_s.setExpression("IntervalX.x", "Parameters.RafterSpacing")
    grp_rafters.addObject(arr_rafters_s)

    rafter_s_end = add_link(
        doc, "Rafter_South_EastGable", rafter_tpl,
        "Parameters.BuildingLength + Parameters.PlateOverhangX - Parameters.RafterWidth",
        "0", rafter_z_expr,
    )
    grp_rafters.addObject(rafter_s_end)

    rafter_n_tpl = add_link(
        doc, "RafterNorthBase", rafter_tpl,
        "Parameters.BuildingLength + Parameters.PlateOverhangX",
        "0", rafter_z_expr, rot_z=180.0,
    )
    grp_rafters.addObject(rafter_n_tpl)
    if App.GuiUp:
        rafter_n_tpl.ViewObject.Visibility = False

    arr_rafters_n = Draft.make_ortho_array(
        rafter_n_tpl,
        v_x=App.Vector(-609.6, 0, 0),
        v_y=App.Vector(0, 0, 0),
        v_z=App.Vector(0, 0, 0),
        n_x=13, n_y=1, n_z=1,
        use_link=True,
    )
    arr_rafters_n.Label = "Rafters_North_Array"
    arr_rafters_n.setExpression("NumberX", "Parameters.RafterCount")
    arr_rafters_n.setExpression("IntervalX.x", "-Parameters.RafterSpacing")
    grp_rafters.addObject(arr_rafters_n)

    rafter_n_end = add_link(
        doc, "Rafter_North_WestGable", rafter_tpl,
        "-Parameters.PlateOverhangX + Parameters.RafterWidth",
        "0", rafter_z_expr, rot_z=180.0,
    )
    grp_rafters.addObject(rafter_n_end)

    # =========================================================================
    # 06_Exterior_Cladding: Roof Shingle Sheathing + South Wall Siding
    # =========================================================================
    clad_z_expr = (
        "Parameters.PostHeight + (Parameters.PlankThickness + Parameters.VapourBarrierThickness "
        "+ Parameters.InsulationThickness + Parameters.RafterDepth) / cos(atan(Parameters.RoofPitch))"
    )
    roof_clad_s = make_sloped_slab_body(
        doc, "RoofShingles_South",
        "Parameters.BuildingLength + 2 * Parameters.PlateOverhangX",
        "Parameters.SheathingThickness",
        "Parameters.BuildingWidth / 2 + Parameters.EaveOverhangY",
        z_offset_expr=clad_z_expr,
        x_offset_expr="-Parameters.PlateOverhangX",
        eave_vertical=True,
    )
    grp_clad.addObject(roof_clad_s)
    grp_clad.addObject(add_link(
        doc, "RoofShingles_North", roof_clad_s,
        "Parameters.BuildingLength + Parameters.PlateOverhangX",
        "0", clad_z_expr, rot_z=180.0,
    ))

    wall_clad = make_box_body(
        doc, "SouthWallSiding",
        "Parameters.BuildingLength",
        "Parameters.WallCladdingThickness",
        "Parameters.PostHeight",
    )
    wall_clad.setExpression(
        "Placement.Base.y",
        "-Parameters.BuildingWidth / 2 - Parameters.PlankThickness - Parameters.WallFoamThickness - Parameters.WallCladdingThickness",
    )
    grp_clad.addObject(wall_clad)


def apply_gui_styles(doc):
    """Apply clean architectural colours and hide construction sketches for preview."""
    if not App.GuiUp:
        return
    import FreeCADGui as Gui

    for name in ("MasterCrossSection", "MasterPlan"):
        obj = doc.getObject(name)
        if obj and obj.ViewObject:
            obj.ViewObject.Visibility = False

    color_map = {
        "PostTemplate": (0.76, 0.56, 0.34),
        "WallPlate_South": (0.72, 0.52, 0.30),
        "GDHeader_East": (0.72, 0.52, 0.30),
        "CeilingBeam_1": (0.68, 0.48, 0.28),
        "LogBeam_1": (0.58, 0.38, 0.22),
        "GarageDoor": (0.85, 0.86, 0.88),
        "RidgeBeam": (0.72, 0.52, 0.30),
        "SecondaryPurlin_South": (0.72, 0.52, 0.30),
        "QueenPost_Ridge_Tpl": (0.76, 0.56, 0.34),
        "QueenPost_Purlin_Tpl": (0.76, 0.56, 0.34),
        "RoofPlankTemplate": (0.88, 0.72, 0.48),
        "WallPlankTemplate": (0.86, 0.70, 0.46),
        "VapourBarrier_South": (0.35, 0.65, 0.85),
        "Slope2x6BuildUp_South_West": (0.80, 0.64, 0.42),
        "RoofInsulation_South": (0.92, 0.72, 0.74),
        "WallThermaxTemplate": (0.82, 0.84, 0.86),
        "RafterTemplate": (0.82, 0.62, 0.38),
        "RoofShingles_South": (0.36, 0.38, 0.42),
        "SouthWallSiding": (0.52, 0.56, 0.60),
    }
    for obj_name, rgb in color_map.items():
        obj = doc.getObject(obj_name)
        if obj and obj.ViewObject:
            obj.ViewObject.ShapeColor = rgb

    # Semi-transparent vapour barrier and cladding so peel-back layers read clearly
    for name, trans in [("VapourBarrier_South", 50), ("RoofShingles_South", 60), ("SouthWallSiding", 65)]:
        obj = doc.getObject(name)
        if obj and obj.ViewObject:
            obj.ViewObject.Transparency = trans

    doc.recompute()
    view = Gui.ActiveDocument.ActiveView
    view.setCameraType("Orthographic")
    view.viewIsometric()
    view.fitAll()


def verify_solids(doc):
    """Verify every solid shape in the document is valid and non-empty."""
    checked = 0
    invalid = []
    for obj in doc.Objects:
        if obj.TypeId in ("App::Part", "App::VarSet", "Sketcher::SketchObject", "App::Origin", "App::Line", "App::Plane"):
            continue
        shape = getattr(obj, "Shape", None)
        if shape is None or shape.isNull():
            continue
        checked += 1
        if not shape.isValid():
            invalid.append(obj.Name)
    return checked, invalid


def test_parametricity(doc):
    """Tweak RoofPitch and RafterSpacing, recompute, verify updates, then restore."""
    vs = doc.getObject("Parameters")
    ridge = doc.getObject("RidgeBeam")
    rafters = doc.getObjectsByLabel("Rafters_South_Array")[0]
    planks = doc.getObjectsByLabel("RoofPlanks_South_Array")[0]

    z0 = ridge.Placement.Base.z
    x_max0 = rafters.Shape.BoundBox.XMax
    p_zmax0 = planks.Shape.BoundBox.ZMax

    # Tweak to 6:12 pitch and 700 mm rafter spacing
    vs.RoofPitch = 6.0 / 12.0
    vs.RafterSpacing = 700.0
    t0 = time.perf_counter()
    doc.recompute()
    dt_tweak = (time.perf_counter() - t0) * 1000.0

    z1 = ridge.Placement.Base.z
    x_max1 = rafters.Shape.BoundBox.XMax
    p_zmax1 = planks.Shape.BoundBox.ZMax
    assert z1 > z0 + 300.0, f"Expected Ridge Z to rise with 6:12 pitch: {z0} -> {z1}"
    assert x_max1 > x_max0 + 900.0, f"Expected Rafters array XMax to grow: {x_max0} -> {x_max1}"
    assert p_zmax1 > p_zmax0 + 300.0, f"Expected RoofPlanks ZMax to rise with 6:12 pitch: {p_zmax0} -> {p_zmax1}"

    # Restore nominal 4:12 pitch and 609.6 mm (24 in) spacing
    vs.RoofPitch = 4.0 / 12.0
    vs.RafterSpacing = 609.6
    t1 = time.perf_counter()
    doc.recompute()
    dt_restore = (time.perf_counter() - t1) * 1000.0

    assert abs(ridge.Placement.Base.z - z0) < 1e-4
    assert abs(rafters.Shape.BoundBox.XMax - x_max0) < 1e-4
    assert abs(planks.Shape.BoundBox.ZMax - p_zmax0) < 1e-4
    return dt_tweak, dt_restore


def main():
    doc = App.newDocument("GarageJapaneseInsulation")
    build_model(doc)

    t0 = time.perf_counter()
    doc.recompute()
    dt_ms = (time.perf_counter() - t0) * 1000.0

    errors = [(o.Name, o.getStatusString()) for o in doc.Objects if "Invalid" in o.State or getattr(o, "State", []) == ["Invalid"]]
    checked, invalid = verify_solids(doc)
    print(f"Initial recompute: {dt_ms:.1f} ms | objects={len(doc.Objects)} | shapes_checked={checked} | invalid={invalid} | errors={errors}")
    assert not invalid, f"Invalid shapes: {invalid}"
    assert not errors, f"Object errors: {errors}"

    dt_tweak, dt_restore = test_parametricity(doc)
    print(f"Parametricity check passed: tweak_recompute={dt_tweak:.1f} ms, restore_recompute={dt_restore:.1f} ms")

    doc.saveAs(FCSTD_PATH)
    print(f"Saved: {FCSTD_PATH}")

    apply_gui_styles(doc)


if __name__ == "__main__":
    main()
